"""
Step 3 — read a package's API with griffe, and diff two versions.

This is the step that produces your CANDIDATE CHANGES: every difference
griffe considers potentially breaking between version A and version B.
There will be roughly 200 per major release and about 5 will actually
matter — ranking them is the entire project.

Nothing here is machine learning yet. This is the machine that makes the data.
"""

import contextlib
import logging
import pathlib
import re
import sys
import textwrap
import typing
import warnings

import griffe

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from ml.contract import is_private_symbol  # noqa: E402  (frozen 3 Sep 2026)

# Real packages produce a torrent of harmless noise, and in a 500-package run
# it buries the progress output completely — the 33-minute run this was added
# after printed thousands of these around 500 lines that actually mattered.
#
# Two separate sources, and silencing one leaves the other:
#
#   1. griffe's logger. "Failed to get annotation expression", "Could not
#      resolve alias", whole tracebacks for Python-2-era files it cannot
#      parse. ERROR was not high enough — that is the level most of them
#      use. Every one of these is a per-file detail we already capture
#      properly: if a package genuinely fails, it lands in failures.csv
#      with a stage and a reason, which is the record worth keeping.
#
#   2. Python's own SyntaxWarning, raised while compiling source that
#      predates a syntax rule ("invalid escape sequence '\d'" in an old
#      regex). We are reading other people's code, much of it a decade
#      old. Their warnings are not our warnings.
logging.getLogger("griffe").setLevel(logging.CRITICAL)
warnings.filterwarnings("ignore", category=SyntaxWarning)

# b.explain() returns text with terminal colour codes baked in. Those look
# like garbage in a CSV, so strip them.
ANSI = re.compile(r"\x1b\[[0-9;]*m")


# Folders that live next to the real code in an sdist but are not the library.
NOT_THE_LIBRARY = {
    "test", "tests", "testing", "doc", "docs", "example", "examples",
    "benchmark", "benchmarks", "script", "scripts", "tools", "build", "dist",
    "setup", "conftest", "noxfile", "tasks",
    # Scaffolding that sits beside the library in a compiled project and,
    # once the src/lib layout fix let us look inside these sdists, started
    # being mistaken for the library itself: shapely offered `versioneer`,
    # orjson `include` and `pysrc`, uuid-utils `python`. Diffing those
    # produces rows for symbols no downstream package can import — the
    # pandas.tests problem again, guaranteed negatives padding the dataset.
    #
    # Safe to keep extending this list ONLY because of the exemption below:
    # a folder whose name matches the distribution is never treated as
    # noise, which is what `build` needed.
    "versioneer", "include", "pysrc", "python", "bindings", "binding",
    "native", "csrc", "vendor", "vendored", "third_party",
}


def _normalise(name: str) -> str:
    """`typing-extensions` and `typing_extensions` are the same thing."""
    return re.sub(r"[-_.]", "", name).lower()


# Compared against NORMALISED names, below. Written however reads best.
_NOISE_NORMALISED = {re.sub(r"[-_.]", "", n).lower() for n in NOT_THE_LIBRARY}


def _is_noise(stem: str) -> bool:
    """Test suites, docs and build scaffolding that sit beside the real code.

    NORMALISE BEFORE COMPARING. This used to test the raw lowercased stem
    against a set holding normalised entries, so `py_src` sailed past a
    filter that literally contains `pysrc` — and the set's own
    `third_party` entry could never have matched anything either. The
    comparison and the data it compared against were in different formats.

    Measured cost of that (NOTES §9.5): 129 tokenizers rows recorded as
    `py_src.tokenizers.models.BPE.from_file`, a path nobody can import, so
    every one was a guaranteed negative no matter how used the function is.
    """
    low = stem.lower()
    return (
        _normalise(stem) in _NOISE_NORMALISED
        or low.startswith(("test_", "tests_", "_test"))
        or low.endswith(("_test", "_tests"))
        or stem.startswith(".")
    )


def find_import_names(search_path, package_name: str = "") -> list[str]:
    """
    What can you actually `import` from this folder?

    You cannot derive this from the PyPI package name, and the failure is
    silent if you try. The name on PyPI is the DISTRIBUTION name; the name
    you import is the MODULE name, and they disagree constantly:

        typing-extensions  ->  typing_extensions      (hyphen)
        python-dateutil    ->  dateutil               (nothing like it)
        pyyaml             ->  yaml
        beautifulsoup4     ->  bs4
        pillow             ->  PIL
        scikit-learn       ->  sklearn
        attrs              ->  attr AND attrs         (two of them)

    30% of the top 300 PyPI packages have a hyphen alone, and hyphens are
    not even legal in Python identifiers — so guessing the import name from
    the distribution name loses roughly a third of the dataset before you
    start.

    So don't guess. Look. Read the extracted source tree and report what is
    importable: directories holding an __init__.py, plus top-level .py files.

    Returns candidates BEST FIRST. "Best" means: the one whose name matches
    the distribution name once you ignore hyphens and underscores; failing
    that, the one with the most Python files, on the theory that the library
    is bigger than whatever else is sitting next to it (a vendored
    dependency, an `exercises/` folder).
    """
    root = pathlib.Path(search_path)
    if not root.is_dir():
        return []

    target = _normalise(package_name)

    real, namespace, scripts = [], [], []
    for p in sorted(root.iterdir()):
        stem = p.stem
        # The noise filter must never fire on the package we came for.
        # pypa's packaging tool is DISTRIBUTED AS `build`, and "build" was
        # in the folders-that-are-not-the-library list — so `build/` was
        # discarded as a build artefact and the package reported "no
        # importable module". The same trap is set for anything published
        # as tools, tasks, docs, scripts, dist or testing.
        if _is_noise(stem) and _normalise(stem) != target:
            continue

        if p.is_dir():
            if (p / "__init__.py").is_file():
                real.append((p.name, len(list(p.rglob("*.py")))))
            elif any(p.rglob("*.py")):
                # PEP 420 namespace package — no __init__.py, still importable.
                # `protobuf` ships google/protobuf/ exactly like this.
                namespace.append((p.name, len(list(p.rglob("*.py")))))
        elif p.suffix == ".py" and not stem.startswith("_"):
            scripts.append((stem, 1))   # six.py — or a build helper

    # A STRAY TOP-LEVEL SCRIPT IS ONLY THE LIBRARY WHEN NOTHING ELSE IS.
    # `six.py` and `typing_extensions.py` really are single-file libraries
    # and must keep working. But `version.py` (dill, multiprocess),
    # `runtests.py` (cython), `make_cffi.py` (zstandard), `grpc_version.py`
    # and `protoc_lib_deps.py` (grpcio-tools) are build helpers sitting at
    # the sdist root beside a perfectly good package directory, and every
    # row they produced was a symbol nobody can import (NOTES §9.5).
    #
    # The rule that separates them without a blocklist: when a package
    # directory exists, a loose script only counts if its name matches the
    # distribution. When none exists, accept them all — that is the
    # single-file case, and it is also how jsonref keeps `proxytypes.py`.
    if scripts and (real or namespace):
        scripts = [c for c in scripts if _normalise(c[0]) == target]
    real += scripts

    candidates = real or namespace
    candidates.sort(key=lambda c: (_normalise(c[0]) != target, -c[1]))
    return [name for name, _ in candidates]


class Layout(typing.NamedTuple):
    """The folder one release is imported from, and its modules in it."""
    root: pathlib.Path
    modules: list[str]


def resolve_layout(search_path, package_name: str = "", max_depth: int = 3):
    """(directory to import FROM, importable names in it), descending if needed.

    Given a Layout, that Layout: the release has been looked at already.

    download_and_extract knows about `src/` and `lib/`. It does not know
    about `py_src/`, and tokenizers ships its Python at
    `tokenizers-0.23.2/py_src/tokenizers/` — two levels below the root,
    behind a directory the noise filter is right to reject as a MODULE but
    wrong to reject as a CONTAINER.

    Before the filter was fixed, that produced `py_src.tokenizers.models.
    BPE.from_file`. After the fix and without this, the top level yields
    nothing at all and tokenizers becomes a NoPythonModule failure — 129
    rows traded for zero. The name and the path have to move together.

    DESCEND ONLY WHEN THE TOP LEVEL IS EMPTY, never merely when it fails to
    match the distribution name. protobuf is the case that rule protects:
    it ships `google/protobuf/` with no __init__.py on `google`, so the top
    level offers `google`, which does not match `protobuf` — and descending
    would report `protobuf.*` for symbols the world imports as
    `google.protobuf.*`.

    Breadth-first, so the shallowest copy wins. tokenizers ships the same
    package twice (`py_src/tokenizers` and `bindings/python/py_src/
    tokenizers`), which is how one release once produced two rows for every
    change under two different wrong roots.

    THIS IS A GUESS FROM THE NAMES OF FOLDERS, and for 23 of the 500
    packages it is wrong: it took cbor2's docs/conf.py and grpcio's
    boringssl/gen_build_yaml.py for the library. So a run holds what is
    found here against what the release's wheel installs
    (installed_modules, holds_installed; NOTES §45).
    """
    if isinstance(search_path, Layout):
        return search_path
    root = pathlib.Path(search_path)
    names = find_import_names(root, package_name)
    if names or not root.is_dir():
        return root, names

    queue, seen = [(root, 0)], {root}
    while queue:
        here, depth = queue.pop(0)
        if depth >= max_depth:
            continue
        try:
            children = sorted(c for c in here.iterdir() if c.is_dir())
        except OSError:
            continue
        for child in children:
            if child in seen:
                continue
            seen.add(child)
            try:
                if not any(child.rglob("*.py")):
                    continue
            except OSError:
                continue
            found = find_import_names(child, package_name)
            if found:
                return child, found
            queue.append((child, depth + 1))
    return root, []


def _is_test_file(place: str) -> bool:
    """A file of a package's tests: some wheels have them, some have not."""
    *folders, leaf = place.split("/")
    return (any(f.lower() in ("test", "tests") for f in folders)
            or leaf.startswith(("test_", "conftest.")))


def module_at(place: str) -> str:
    """The module a file belongs to, `place` being its place below the
    folder it is imported from: `six` of six.py, `yaml` of yaml/nodes.py."""
    name, *inside = place.split("/", 1)
    return name if inside else name.rsplit(".", 1)[0]


def installed_modules(files, package_name: str) -> tuple[list[str], list[str]]:
    """
    What a release installs, from the Python files of its wheel (`files`,
    the places below site-packages, as download.installed_files gives
    them): the modules, and the files of these modules that say whether
    another folder holds the same package.

    THE MODULES ARE WHAT CAN BE IMPORTED AFTER `pip install`, best first
    as in find_import_names. Not a folder of stubs for another package
    (yaml-stubs), and not what is no library: some wheels put their
    `tests` or `docs` beside the package by mistake.

    The files are without the tests, which one of the two archives of a
    release may have and the other not.
    """
    target = _normalise(package_name)
    modules: dict[str, list[str]] = {}
    for place in files:
        name = module_at(place)
        if name.isidentifier() and (_normalise(name) == target
                                    or not _is_noise(name)):
            modules.setdefault(name, []).append(place)
    ordered = sorted(modules, key=lambda m: (_normalise(m) != target,
                                             -len(modules[m]), m))
    own = [p for m in ordered for p in modules[m] if not _is_test_file(p)]
    return ordered, sorted(own)


def holds_installed(root, files: list[str]) -> bool:
    """
    Does this folder hold what the release installs: at least half of
    `files` (installed_modules), each at its place?

    Half, because a wheel can have files that were written while it was
    built. Nothing hangs on the number: of 6,239 releases 5,987 have half
    of them or more, most of those nearly all, and the other 252 have not
    one (NOTES §45). No files at all, and the answer is no: nothing is
    installed that could be read.
    """
    there = sum((pathlib.Path(root) / place).is_file() for place in files)
    return bool(files) and 2 * there >= len(files)


def load_api(package_name: str, search_path) -> griffe.Module:
    """
    Read one version of a single module into a griffe object tree.

    Raises on failure. That is deliberate: an earlier version of this
    swallowed the error and returned None, which made diff_versions return
    an empty list — so a package that CRASHED looked identical to a package
    with no changes. `attrs` silently reported "0 candidate changes" for
    three version pairs when in fact griffe never loaded it at all.

    A failure you cannot see is worse than a failure. Let it raise; the
    caller decides whether to log and continue.
    """
    # allow_inspection=False IS A SECURITY BOUNDARY, NOT A TUNING KNOB.
    # See the long note on load_all_modules below. griffe defaults it to
    # True, which means "if you cannot parse this file, import it and look
    # at the live objects" — and importing a module runs it.
    return griffe.load(package_name, search_paths=[str(search_path)],
                       allow_inspection=False)


def load_order(found) -> list:
    """
    The order one package's files are read in: the same on every disk.

    `found` is what griffe's finder lists for a package, one item a
    file: (the parts of the module's name below the package, the file).
    Returned: level by level, and on each level the modules by name and
    after them the stub files (.pyi) by name.

    GRIFFE READS THE FILES IN THE ORDER THE DISK LISTS THEM, AND WHAT IT
    FINDS DEPENDS ON THAT ORDER. Its finder walks the folder with
    os.walk and sorts by depth only, and a disk lists a folder as it
    likes: by a hash of the names, by when the files were made, by name.
    So the same pair of releases gave different rows on different
    machines. rapidfuzz 3.11.0 -> 3.12.1, where nothing was removed:
    0, 8, 14 or 64 rows saying a function was removed, by the order
    alone; the dataset holds 8 (NOTES §44).

    Two things make the order matter. A change is reported once, under
    the first name griffe reaches the object by, so a re-exported
    object's row lands on whichever module was read first. And a stub
    file is joined to the module of the same name at the moment the
    second of the two is read: what the module imports from a module
    not read yet cannot be followed then, the joining stops half way,
    and the stub is left standing in the module's place, without the
    functions that have overloads. That is rapidfuzz's 64 rows.

    So every module of a level is read before any stub file of it: when
    a stub is joined, what its module imports from its neighbours is
    there. Within that, by name, because some order has to be the one,
    and this one can be said in a word.
    """
    return sorted(found, key=lambda item: (
        len(item[0]), pathlib.Path(item[1]).suffix == ".pyi", item[0],
        str(item[1])))


def _mend_stub_overloads(merger=griffe._internal.merger) -> None:
    """
    Join a stub file that gives a function in several ways (@overload).

    griffe 2.3.0 raises there when the module only imports the name, from
    a compiled module or from one that is not loaded yet. The stub file
    was then all there was of the module. So cbor2 6.0.0 seemed to have
    lost cbor2.tool, a file beside it, and attrs 24.1.0 attrs.define and
    attrs.field, which its stub file gives in several ways (NOTES §45).
    In every other case griffe leaves an imported name alone, and so does
    this.

    A function the module does not have at all, and the stub file only in
    several ways, griffe drops without a word. It is kept where griffe
    keeps such a function of a module that is a stub file and nothing
    else; still_given asks there.

    Put in place of griffe's own function, because griffe offers no other
    way in. The run is pinned to the version this was written for.
    """
    join = merger._merge_stubs_overloads

    def mended(obj, stubs):
        lacks = {name: ways for name, ways in stubs.overloads.items()
                 if name not in obj.members}
        for name in list(stubs.overloads):
            try:
                getattr(obj.members.get(name), "is_function", None)
            except (griffe.AliasResolutionError, griffe.CyclicAliasError):
                del stubs.overloads[name]
        join(obj, stubs)
        obj.overloads.update(lacks)

    merger._merge_stubs_overloads = mended


_mend_stub_overloads()


def still_given(b, col) -> bool:
    """
    Is a name that seems removed still in the new version, given only in
    several ways (@overload)?

    griffe does not count such a function among the members of its class
    or module, so it looked as if pydantic-core 2.47.0 had lost
    MultiHostUrl.build, whose stub file gives it in two ways since
    (NOTES §45). Asked is the class the name was removed from, and those
    it is made from now, not the class that had the function before: a
    class that lost its base lost what it had from it. The entry has to
    hold a way. griffe makes an empty one for every function it reads.
    """
    if b.kind.name != "OBJECT_REMOVED":
        return False
    place, _, name = b.obj.path.rpartition(".")
    try:
        here = col[place]
        return any(k.overloads.get(name) for k in
                   [here, *(here.mro() if here.is_class else [])])
    except Exception:       # no such place, or one that cannot be followed
        return False


def _packages(col, modules: list[str]):
    """The packages among the loaded modules: each of `modules`, or, of a
    folder without an __init__ (snowflake, google), those inside it."""
    stack = [col[m] for m in modules if m in col]
    while stack:
        module = stack.pop()
        if module.is_namespace_package or module.is_namespace_subpackage:
            stack.extend(m for m in module.members.values()
                         if not m.is_alias and m.is_module)
        else:
            yield module


def load_all_modules(search_path, modules: list[str]) -> griffe.ModulesCollection:
    """
    Load every top-level module of one distribution into ONE collection.

    This matters more than it looks. `attrs` ships two importable modules,
    `attrs` and `attr`, and attrs/__init__.py does `from attr import field`.
    Load `attrs` on its own and that alias points into a module griffe has
    never seen, so the first attempt to follow it raises AliasResolutionError
    and the whole package yields nothing. Loading both into a shared
    collection lets the alias resolve, and attrs goes from 0 rows to real data.

    Note we deliberately do NOT call loader.resolve_aliases() here. That
    walks and resolves everything eagerly, so one unresolvable alias
    anywhere kills the package. Leaving resolution lazy means aliases are
    followed only when something actually asks for them, which is all
    find_breaking_changes needs.
    """
    # ---------------------------------------------------------------
    # allow_inspection=False. THE MOST IMPORTANT ARGUMENT IN THIS FILE.
    #
    # griffe has two ways to read a package. STATIC analysis parses the
    # .py files as text and never runs them. DYNAMIC analysis imports the
    # module and inspects the live objects — and importing a module runs
    # every line at its top level.
    #
    # griffe defaults `allow_inspection` to **True**, so when a module
    # cannot be parsed statically it silently falls back to importing it.
    # That fallback is a sensible default for griffe's own use case,
    # where you are documenting your own code. It is the wrong default
    # here, where the input is 500 strangers' source archives downloaded
    # from PyPI minutes earlier.
    #
    # This was missing until 16 Sep 2026. Two runs over the top 500
    # therefore had permission to import arbitrary downloaded code
    # whenever a module failed to parse — which is exactly the case where
    # you least want it, because unparseable often means generated,
    # obfuscated, or not really Python. macOS XProtect raised "Malicious
    # Script Blocked" during both runs. NOTES §17.
    #
    # The cost of turning it off is small and known: a module that cannot
    # be parsed statically produces no rows instead of inspected ones.
    # That is the correct trade. A missing row is a gap in coverage; an
    # executed setup.py is a different category of problem, and no
    # dataset is worth it.
    #
    # Do not remove this argument. Do not "temporarily" flip it to debug
    # a package that will not load.
    # ---------------------------------------------------------------
    loader = griffe.GriffeLoader(search_paths=[str(search_path)],
                                 allow_inspection=False)
    # ONE ORDER ON EVERY DISK (load_order). The loader asks its finder
    # for a package's files; the finder's answer is put in order before
    # the loader has it.
    listed = loader.finder.submodules
    loader.finder.submodules = lambda module: load_order(listed(module))
    for module in modules:
        try:
            loader.load(module)
        except Exception:
            # One module of several failed to load. Keep the others —
            # a partly-loaded distribution still produces honest rows for
            # the modules that did load. A partly-loaded MODULE does not:
            # what griffe had of this one when it raised is taken out.
            loader.modules_collection.members.pop(module, None)
    # A star import is followed when its module is loaded, and only into
    # what is loaded by then. attrs/validators.py is `from attr.validators
    # import *`, and attr comes after attrs, so attrs.validators had no
    # name in it. The last module found all the others there. If griffe
    # raises here, what it had followed until then is compared.
    for module in modules[:-1]:
        if module in loader.modules_collection:
            with contextlib.suppress(Exception):
                loader.expand_wildcards(loader.modules_collection[module],
                                        external=False)
    # A PACKAGE'S __all__ THAT CANNOT BE READ SAYS NOTHING. rpds and jiter
    # have `from .rpds import *` and `__all__ = rpds.__all__` in their
    # __init__.py, and mean the compiled module rpds/rpds. griffe cannot
    # work that out and keeps the expression as the package's one public
    # name. So every name in it was a private one, and no change of it was
    # ever reported: "nothing broke", for each release (NOTES §45). Without
    # that __all__ a name is public, as in any module that has none, unless
    # it begins with an underscore. The name __all__ goes with it: how the
    # expression is written is nothing anyone imports.
    for package in _packages(loader.modules_collection, modules):
        if package.exports and not any(isinstance(e, str)
                                       for e in package.exports):
            package.exports = None
            package.members.pop("__all__", None)
    return loader.modules_collection


def module_exports(mod: griffe.Module) -> set[str]:
    """The names a module declares in __all__, as plain strings.

    __all__ is a package's official signboard: "these names are my public
    API, everything else is my business." The contract's is_private rule
    honours it — a leading-underscore name the package explicitly exports
    is public — so we have to read the signboard while the source is still
    on disk. It cannot be recovered from the CSV later.

    Empty set when there is no __all__, which is most packages. griffe
    parses `__all__ = [...]` statically, without running any code; entries
    built dynamically (`__all__ = submodule.__all__ + [...]`) come back as
    expression objects, so take .name off anything that is not already a
    string and drop what cannot be read statically. Missing a dynamic entry
    makes in_dunder_all False where a human might argue True — wrong in the
    honest direction (a public thing treated as private is hidden, not
    invented), and recorded here so week 4 can measure it if it matters.
    """
    try:
        raw = mod.exports
    except Exception:
        return set()
    if not raw:
        return set()
    out: set[str] = set()
    for entry in raw:
        if isinstance(entry, str):
            out.add(entry)
        else:
            name = getattr(entry, "name", None)
            if isinstance(name, str) and name:
                out.add(name)
    return out


# ------------------------------------------------------- the re-export gap

def alias_hops(obj, seen: set[int] | None = None,
               hops: dict[str, str] | None = None, depth: int = 0
               ) -> dict[str, str]:
    """Every `alias path -> the path it names`, ONE hop, for one tree.

    THE PROBLEM THIS SOLVES. griffe reports a breaking change at the
    DEFINITION: `pandas.io.parsers.readers.read_csv`. Downstream code
    imports `from pandas import read_csv` and our usage index records
    `pandas.read_csv`. The two never join, so the most heavily used symbols
    in the ecosystem are labelled negative, and `module_depth` ends up
    predicting our own measurement error (NOTES §5.3).

    NO RESOLUTION HAPPENS HERE, deliberately. `alias.target_path` is a
    plain string built from the import statement; reading it does not make
    griffe go and find the target, so none of the AliasResolutionError /
    CyclicAliasError machinery can fire. That is the whole reason this is
    cheap enough to run on every version.

    Never recurse INTO an alias. Touching an alias's `.members` is what
    triggers resolution, which is exactly what we are avoiding — and it is
    the same cyclic-alias hazard that already truncates numpy's diff
    (see diff_collections).
    """
    hops = {} if hops is None else hops
    seen = set() if seen is None else seen
    if id(obj) in seen or depth > 12:
        return hops
    seen.add(id(obj))
    try:
        members = getattr(obj, "members", {}) or {}
    except Exception:
        return hops
    for member in members.values():
        try:
            if getattr(member, "is_alias", False):
                target = getattr(member, "target_path", None)
                if isinstance(target, str) and target:
                    hops[member.path] = target
            else:
                alias_hops(member, seen, hops, depth + 1)
        except Exception:
            continue
    return hops


def resolve_alias_chains(hops: dict[str, str],
                         max_hops: int = 10) -> dict[str, str]:
    """Follow alias -> alias -> ... -> the real object.

    ONE HOP IS NOT ENOUGH, and this is the trap. Measured on a fixture:

        fakepkg.read_csv     -> fakepkg.io.read_csv           (still an alias)
        fakepkg.io.read_csv  -> fakepkg.io.parsers.read_csv   (the function)

    which is exactly pandas: `pandas.read_csv` -> `pandas.io.parsers.read_csv`
    -> `pandas.io.parsers.readers.read_csv`. A one-hop map would join
    against a path griffe never reports and SILENTLY DO NOTHING — no error,
    no crash, just a fix that appears not to work.

    Cycles are real, not theoretical: `a` imports from `b` while `b`
    imports from `a` is legal Python, and numpy's cyclic aliases already
    crash griffe's own diff walker partway through. A cycle contributes
    nothing rather than raising.
    """
    out: dict[str, str] = {}
    for start in hops:
        current, walked, n = start, {start}, 0
        while current in hops and n < max_hops:
            current = hops[current]
            n += 1
            if current in walked:
                current = None
                break
            walked.add(current)
        if current and current != start:
            out[start] = current
    return out


def export_index(collection, modules: list[str]) -> dict[str, list[str]]:
    """`definition path -> [the paths users actually write]`, reversed.

    Targets outside this distribution are dropped. Every `import` inside a
    package registers as an alias, so the raw map is mostly stdlib —
    measured on requests 2.34.1: 221 targets, of which the great majority
    were things like `collections.OrderedDict` and `base64.b64encode`.
    griffe only ever reports breakages at paths inside the modules being
    diffed, so those entries can never be looked up. Dropping them is free
    and keeps the index small on packages the size of pandas.
    """
    roots = {m.split(".")[0] for m in modules}
    hops: dict[str, str] = {}
    for m in modules:
        if m in collection:
            alias_hops(collection[m], hops=hops)
    rev: dict[str, list[str]] = {}
    for alias, target in resolve_alias_chains(hops).items():
        if target.split(".")[0] in roots:
            rev.setdefault(target, []).append(alias)
    return rev


def user_paths(symbol: str, rev: dict[str, list[str]]) -> list[str]:
    """Every way downstream code could name `symbol`.

    LONGEST-PREFIX REWRITING, because the alias is rarely on the thing that
    changed. griffe reports `pandas.io.formats.style.Styler.where`; the
    re-export is on `Styler`, not on `.where`. Matching only whole symbols
    would catch re-exported functions and miss every method on a
    re-exported class — and classes are where the methods are.

    So each prefix of the symbol is checked and the remainder carried over:
    `fakepkg.io.parsers.Frame.append` becomes `fakepkg.Frame.append`.

    A symbol with no alias returns [] — this never invents a path.

    ONLY SHORTER NAMES SURVIVE, and this filter is the whole difference
    between signal and noise. Aliases run in both directions:

        requests/__init__.py:  from .api import get
            -> requests.get           names requests.api.get       SHORTER
        packaging/metadata.py: from . import utils
            -> packaging.metadata.utils names packaging.utils      LONGER

    Both are real aliases and Python resolves both, but only the first is
    a name a human writes. Without this filter the column fills with paths
    like `packaging.metadata.utils.BuildTag` — measured at 55% of rows on
    a 3-package run, which looks like coverage and is nothing of the kind.

    Equal depth is kept only when the ROOT differs, which is the
    `attr` / `attrs` case: attrs.exceptions.FrozenError.msg is a genuine
    second name for the same thing, while attr.validators.attrib is just
    _make.attrib imported into a sibling module.
    """
    out: set[str] = set()
    parts = symbol.split(".")
    depth, root = len(parts), parts[0]
    for i in range(len(parts), 0, -1):
        aliases = rev.get(".".join(parts[:i]))
        if not aliases:
            continue
        tail = parts[i:]
        for alias in aliases:
            candidate = ".".join([alias, *tail])
            cparts = candidate.split(".")
            if len(cparts) < depth or (len(cparts) == depth
                                       and cparts[0] != root):
                out.add(candidate)
    out.discard(symbol)
    return sorted(out)


def diff_versions(package_name: str, old_path, new_path,
                  module: str | None = None) -> list[dict]:
    """
    Return one row per candidate breaking change between two versions.

    `package_name` is the PyPI name and is what lands in the `package`
    column. `module` is what you actually import — pass it explicitly, or
    leave it None and it is detected from the new version's source tree.
    Those two are different for about a third of PyPI; see find_import_names.

    Each row already carries the cheap structural features from Part 4 —
    these are free, and several of them turn out to be strong signals.

    Raises if either version fails to load. Callers running in bulk should
    catch, record the reason, and move on — see ml/ingest/run_ingest.py.
    """
    new_path, found = resolve_layout(new_path, package_name)
    old_path, _ = resolve_layout(old_path, package_name)
    modules = [module] if module else found
    if not modules:
        raise RuntimeError(
            f"no importable Python module found in {new_path} — "
            "probably a compiled-only or non-Python distribution"
        )

    old_col = load_all_modules(old_path, modules)
    new_col = load_all_modules(new_path, modules)
    return diff_collections(package_name, old_col, new_col, modules)


def drop_griffe_caches() -> None:
    """
    Empty every cache griffe keeps for the life of the process.

    A VERSION THAT IS DROPPED HAS TO BE LET GO OF. griffe 2.3.0
    remembers, for every class it was ever asked about, what its
    dataclasses extension worked out for it (functools.cache on
    _dataclass_parameters). The class is the key, so it is never freed,
    and a class holds its module, the module its package, the package
    the whole loaded version. A package with one dataclass in it
    therefore kept every version of a chain in memory to the end. Over
    six versions nobody saw it. A run that starts from the published
    data makes a chain of every release since: 136 versions of litellm
    at some 130 MB each, and the process was killed at 4.7 GB after
    forty of them (NOTES §44).

    Not by the function's name, which is griffe's own and private: by
    looking, in every griffe module that is loaded, for anything that
    can be cleared. A cache only saves work, so clearing one changes no
    row; what it held for the version still in use is worked out again
    when asked for.
    """
    for name, module in list(sys.modules.items()):
        if name == "griffe" or name.startswith("griffe."):
            for value in list(vars(module).values()):
                clear = getattr(value, "cache_clear", None)
                if callable(clear):
                    clear()


def diff_series(package_name: str, versions: list[tuple[str, object]],
                modules: list[str] | None = None,
                signatures: dict | None = None,
                module_history: dict | None = None):
    """
    Diff a whole chain of versions, loading each one EXACTLY ONCE.

    `versions` is [(version_label, search_path), ...] oldest first. Yields
    (version_from, version_to, rows) per consecutive pair.

    `signatures`, when the caller passes a dict, is filled as the pairs
    are diffed: {(version_from, version_to): [the parameter lists of the
    functions that pair's PARAMETER_* rows are on]}. The caller owns it,
    as it owns nothing else here, so what is yielded stays as it was.

    `module_history`, when the caller passes a dict, is the count of
    breakages per module that this chain goes on from, and is added to
    as the pairs are diffed. A caller that gives a long chain in pieces
    (run_ingest, one window at a time) passes the same dict for each
    piece of one unbroken run. Without it the count starts at nothing,
    as it always did.

    Why this exists, measured rather than assumed. Profiling the pipeline:
    griffe is 96% of the runtime, downloads are 4%. And inside griffe,
    PARSING the source is 66-97% of the cost — walking the diff is cheap.

    Calling diff_versions once per pair parses every middle version twice,
    once as the "new" side of one pair and once as the "old" side of the
    next. Six versions in five pairs = ten parses where six would do. This
    keeps a rolling window of two collections — same peak memory as before,
    40% fewer parses of the most expensive thing in the pipeline.

    pandas is the case that makes it worth the code: 365 seconds of griffe
    for six versions, against 8 seconds of downloading.
    """
    if len(versions) < 2:
        return

    # The module list is the UNION across every version in the chain, not
    # just the newest one's. Packages rename and split their modules
    # mid-history, and taking only the newest version's names would stop
    # us finding the old name in the older pairs — the pipeline would run
    # clean and quietly cover less than it reports.
    #
    # Safe to load every version against the whole union: find_import_names
    # is a directory listing (cheap), load_all_modules skips modules that
    # are not there, and each pair re-filters to what actually loaded in
    # both. So a name that only exists in half the chain simply produces
    # no rows for the other half.
    #
    # RESOLVE THE PATH PER VERSION, not just the names. A package nested
    # under a build directory (tokenizers ships py_src/tokenizers) has to
    # be imported FROM that directory, and the nesting can differ between
    # releases of the same package, so this cannot be decided once.
    seen: dict[str, None] = {}
    resolved = []
    for label, path in versions:
        here, names = resolve_layout(path, package_name)
        resolved.append((label, here))
        for m in names:
            seen.setdefault(m, None)
    versions = resolved

    if modules is None:
        modules = list(seen)
    if not modules:
        # Said of each pair and not raised: what else the caller has of
        # this package is not lost with it.
        for (older, _), (newer, path) in zip(versions, versions[1:]):
            yield older, newer, RuntimeError(
                f"no importable Python module found in {path} — "
                "probably a compiled-only or non-Python distribution")
        return

    # Breakages per module, accumulated OLDEST FIRST across the chain, so
    # a pair only ever sees what happened before it. Built here rather than
    # in diff_collections because only this function knows the chain
    # exists — and building it anywhere else would need the history passed
    # in from somewhere, which is the same thing with more steps.
    #
    # The ordering is the whole feature. diff_series walks oldest to
    # newest, so at pair k the counter holds pairs 0..k-1. Filling it from
    # the complete run and then reading it back per row would leak the
    # future into every row — the same class of error as a random split.
    if module_history is None:
        module_history = {}

    prev_label, prev_path = versions[0]
    prev_col = load_all_modules(prev_path, modules)
    for label, path in versions[1:]:
        col = load_all_modules(path, modules)
        found = [] if signatures is not None else None
        try:
            rows = diff_collections(package_name, prev_col, col, modules,
                                    module_history, found)
            if signatures is not None:
                signatures[(prev_label, label)] = found
            for r in rows:
                m = module_of(r["symbol"])
                module_history[m] = module_history.get(m, 0) + 1
        except Exception as e:
            # One bad pair must not kill the rest of the chain; the caller
            # records it and we carry on from the version we just loaded.
            rows = e
        yield prev_label, label, rows
        prev_label, prev_col = label, col   # the old side is dropped here
        drop_griffe_caches()                # ... and only now let go of


# The bare stem. It covers "deprecated", "deprecation", "deprecate" and
# "DeprecationWarning" at once, which is right for asking "does this NAME
# mean deprecation" — and badly wrong for asking "is this SYMBOL
# deprecated", which is what the feature needs. Both uses are below; see
# NOTES §16.6 for the measurement that separated them.
_DEPRECATED = re.compile(r"deprecat", re.IGNORECASE)

# A DOCSTRING THAT DECLARES ITSELF DEPRECATED, as opposed to one that
# merely says the word. Measured across nine packages: the bare stem fired
# on 168 symbols, of which 82 were declarations. The other half were
# things like `sqlalchemy.exc.SADeprecationWarning` ("Issued for usage of
# deprecated APIs" — the warning class itself), `click.core.Command`
# (documents a parameter *named* deprecated) and `numpy.linalg.qr`
# ("'economic' mode is deprecated" — a mode, not the function).
#
# A feature the book expects to be the strongest in the set cannot be
# 50% noise, so this matches the forms maintainers use to DECLARE it.
_DEPRECATED_DOC = re.compile(
    r"""(?mix)
      ^\s*\.\.\s*deprecated                   # Sphinx: .. deprecated:: 1.4
    | ^\s*:deprecated:                        # reST field
    | ^\s*\*{0,2}deprecated\*{0,2}\s*(?:::|:|$)   # "Deprecated:" section
      # A plain shout, and CASE-SENSITIVE on purpose — (?-i:) turns the
      # pattern-wide (?i) back off for this branch alone. Written as
      # ^\s*DEPRECATED\b under (?i) it matched any line merely BEGINNING
      # with the lowercase word, which is what a wrapped `:param flag:`
      # description does the moment "deprecated" lands at the start of a
      # continuation line. That is the click.core.Command false positive,
      # reproduced by a case-insensitivity I put there myself.
    | ^\s*(?-i:DEPRECATED)\b
    | ^\s*warning:\s*deprecated\b             # pydantic's "Warning: Deprecated"
    | !!!\s*\w+\s+"?\s*deprecated             # MkDocs: !!! warning "Deprecated"
    | \bdeprecated\s+(?:since|in|as\s+of)\b   # "deprecated since version 1.4"
      # Plain prose, but SELF-scoped. "This class is deprecated" counts;
      # "This parameter is deprecated" does not, because the symbol the
      # row is about is still there. rich.align.VerticalCenter is the case
      # that earns this branch — a real deprecation with no directive.
    | \bthis\s+(?:class|function|method|module|decorator|property
        |attribute|constant|exception|type|helper|object|subclass|mixin)\s+
        (?:is|has\s+been|was)\s+deprecated\b
    """)

# Decorator names that deprecate a CALLING CONVENTION rather than the
# symbol. pandas ships `@deprecate_nonkeyword_arguments`, `@deprecate_kwarg`
# and `@deprecate_posargs`; sqlalchemy ships `@util.deprecated_params`.
# The function is not going anywhere — one way of calling it is. A row
# about the function should not read True.
_PARAM_SCOPED = re.compile(r"param|arg|kwarg|posarg|nonkeyword", re.IGNORECASE)


def _decorator_name(dec) -> str:
    """The callable a decorator names, without its arguments.

    THE ARGUMENTS ARE NOT THE DECLARATION, and reading them was the
    single worst source of false positives in this feature. Surveyed over
    sqlalchemy, pydantic, numpy, django and pandas: 297 decorators
    contained the stem, and 181 of them were
    `@pytest.mark.filterwarnings("ignore::DeprecationWarning")` — a test
    saying "ignore deprecation noise", which is close to the opposite of
    the symbol being deprecated. `@pytest.mark.parametrize(...,
    DeprecationWarning)` and `@pytest.mark.xfail(...)` matched the same
    way. Matching the name alone drops all 181 without a rule about
    pytest, because none of those names contains the word.
    """
    text = str(getattr(dec, "value", dec) or "")
    return text.split("(", 1)[0].strip()


def was_deprecated(obj) -> bool:
    """Was the author already signalling this was going away?

    The project book calls this "probably your single strongest feature",
    and the reasoning is sound: a maintainer who wrote "deprecated since
    2.1" and then removed it in 3.0 gave downstream a year of warning, so
    the removal is far less likely to break anyone who was paying
    attention. A removal with no prior warning is the dangerous kind.

    THREE SIGNALS, BECAUSE griffe'S OWN FLAG IS NOT ONE. Measured on
    griffe 2.2.0 against a fixture with a `.. deprecated::` docstring, a
    `Deprecated:` docstring and an `@deprecated` decorator: `obj.deprecated`
    was **None in every case**. Shipping `is_deprecated` alone would have
    produced a column that is False on every row — a feature that looks
    implemented and measures nothing. So:

      1. griffe's flag, if it is ever populated. Free, and correct when set.
      2. The DECORATOR's NAME, read as a string. `@deprecated("use x")`
         from typing_extensions / PEP 702 reads back as
         `deprecated('use x')`, so the name is the part before the paren
         — never the arguments, for the reason in _decorator_name.
      3. The DOCSTRING, matched against _DEPRECATED_DOC rather than the
         bare stem — `.. deprecated:: 1.2` in Sphinx, "Deprecated: use X"
         in Google style, "DEPRECATED" in a shout, "This class is
         deprecated" in plain prose.

    BOTH of the string matches are DECLARATION-SHAPED, and that is the
    correction that matters most in this function. The first version
    searched for the stem anywhere in the decorator text and anywhere in
    the docstring, which made the feature fire on any symbol that
    *mentioned* deprecation: the exception class raised to report one, a
    test suppressing the warning, a docstring explaining that some
    parameter is going away. Measured, that was roughly half the docstring
    hits and about 60% of the decorator hits. NOTES §16.6.

    NEVER TOUCHES AN ALIAS, and this is not caution for its own sake.
    Reading `.docstring` on an alias resolves it, and resolution is where
    AliasResolutionError lives (§9.1) — the probe that established the
    behaviour above crashed on exactly that, on a two-line fixture. An
    alias is a name for something defined elsewhere; the definition is
    where a deprecation marker would be, and the definition gets its own
    row.

    What this MISSES, stated rather than discovered: a bare
    `warnings.warn(..., DeprecationWarning)` inside a function body with
    nothing in the docstring. Catching that needs the function's source,
    not its signature. Measured on the fixture: not detected. It is a
    false negative, never a false positive, so the feature under-claims.
    """
    if getattr(obj, "is_alias", False):
        return False

    if getattr(obj, "deprecated", None):
        return True

    for dec in getattr(obj, "decorators", None) or []:
        name = _decorator_name(dec)
        if _DEPRECATED.search(name) and not _PARAM_SCOPED.search(name):
            return True

    try:
        doc = obj.docstring
    except Exception:
        # Any resolution problem at all means "we do not know", and we
        # say False rather than guessing. A crash here would fail a whole
        # version pair over a feature that is a nice-to-have.
        return False
    if doc and _DEPRECATED_DOC.search(doc.value or ""):
        return True
    return False


def deprecated_paths(obj, seen: set[int] | None = None,
                     out: set[str] | None = None, depth: int = 0) -> set[str]:
    """Every DEFINITION path in one tree that carries a deprecation marker.

    WHY A WHOLE WALK AND NOT JUST THE BREAKING OBJECT. Measured on a
    three-version fixture: a symbol deprecated at its definition
    (`pkg.core.a`) and re-exported at a shorter path (`pkg.a`) produces
    TWO breakage rows, and only the definition one carries the marker —
    because was_deprecated() refuses to touch an alias, correctly (§9.1).

    That is the worst possible place to lose the signal. The alias path is
    the SHORT one, the one downstream code actually writes, the one most
    likely to be labelled positive. Reading the flag only off the object
    griffe hands us would give the strongest feature a false negative on
    exactly the rows that matter most.

    So collect the marked definitions once per version, and let an alias
    row look its target up by `target_path` — a plain string, no
    resolution, same rule as alias_hops.

    Walks like alias_hops and for the same reasons: never recurse into an
    alias, guard against cycles by object id, cap the depth.
    """
    seen = set() if seen is None else seen
    out = set() if out is None else out
    if depth > 12 or id(obj) in seen:
        return out
    seen.add(id(obj))

    if getattr(obj, "is_alias", False):
        return out
    if was_deprecated(obj):
        out.add(obj.path)

    for member in (getattr(obj, "members", {}) or {}).values():
        deprecated_paths(member, seen, out, depth + 1)
    return out


def module_of(symbol: str) -> str:
    """The module a symbol lives in — everything before the leaf.

    `pandas.io.parsers.readers.read_csv` -> `pandas.io.parsers.readers`.
    Crude for a method (it returns the class path, not the module) and
    deliberately so: "how much has this NEIGHBOURHOOD been churning" is
    the question, and a class is a neighbourhood.
    """
    return symbol.rsplit(".", 1)[0] if "." in symbol else symbol


def sub_target_of(b) -> str:
    """WHAT INSIDE the symbol changed, or "" for whole-symbol breakages.

    griffe reports one breakage per changed parameter, all sharing the
    function's path, so without this the rows are indistinguishable — and
    the database's uniqueness key (release_id, symbol_path, kind,
    sub_target) would quietly keep only the last one.

    Gate on the KIND, not on "does old_value have a .name". Every griffe
    breakage carries an old_value with a name of some sort: for
    OBJECT_REMOVED it is the removed object itself, and reading it here
    would file `_exported` under sub_target, which is a lie a NOT NULL
    column would happily store forever.

    Pulled out of the row loop on 12 Sep so fold_inherited() can key on the
    same value the row will carry. Two parameters removed from one
    inherited method are two changes, and a fold that ignored sub_target
    would merge their counts.
    """
    if b.kind.name.startswith("PARAMETER"):
        p = (getattr(b.old_value, "name", None)
             or getattr(b.new_value, "name", None))
        return p if isinstance(p, str) else ""
    if b.kind.name == "CLASS_REMOVED_BASE":
        # MEASURED, and it contradicts the assumption this column was asked
        # for: griffe does NOT emit one breakage per dropped base.
        # old_value/new_value are the WHOLE base lists, so a class dropping
        # two bases produces exactly one row and cannot collide with
        # itself. Filled in anyway — it is real information, it costs
        # nothing, and it keeps the key correct if griffe ever switches to
        # per-base reporting.
        olds = b.old_value or []
        news = {getattr(x, "name", None) for x in (b.new_value or [])}
        return ",".join(
            str(getattr(x, "name", x)) for x in olds
            if getattr(x, "name", None) not in news
        )
    return ""


# Where griffe says a moved parameter went, in the breakage's details:
#   position: from 2 to 3 (+1)
# The index is griffe's. The first parameter is 0 and self is counted.
_POSITION = re.compile(r"position: from (\d+) to (\d+)")


def positions_of(b) -> tuple[int, int] | None:
    """(old index, new index) of a moved parameter, or None.

    Only PARAMETER_MOVED carries them, and only when griffe's details
    read as above: a value that is not there is not made up.
    """
    if b.kind.name != "PARAMETER_MOVED":
        return None
    found = _POSITION.search(str(getattr(b, "details", "") or ""))
    return (int(found.group(1)), int(found.group(2))) if found else None


# The two kinds that take whatever is left over: *args and **kwargs.
_VARIADIC = {"variadic positional", "variadic keyword"}


def parameter_list(function) -> list[dict] | None:
    """A function's parameters in signature order: name, kind (one of
    griffe's five names) and default (its source text, None without one).
    self and cls are in the list, as griffe has them.

    *args and **kwargs have no default in any source. griffe gives them
    "()" and "{}", and those are written as None here, as for any other
    parameter without one.

    None, and so no list at all, if the object has no parameters to read
    or one of them has no kind: a list is written whole or not written.
    """
    try:
        out = []
        for q in function.parameters:
            kind = str(q.kind.value)
            out.append({"name": str(q.name), "kind": kind,
                        "default": (None if q.default is None
                                    or kind in _VARIADIC else str(q.default))})
        return out
    except Exception:
        return None


def signature_pair(b, old_col) -> tuple[list[dict], list[dict]] | None:
    """(old parameter list, new parameter list) of the function behind a
    PARAMETER_* breakage, or None when one of the two cannot be read.

    griffe hands over the NEW function as the breakage's object and the
    old PARAMETER as its old value, and a parameter knows its function.
    A breakage with no old parameter (one that was only added) has
    nothing of the old function on it, so the old function is then
    looked up by the same path in the old version. If the old version
    only re-exported the function there, what is found is griffe's
    alias, which answers for its target.
    """
    old = getattr(getattr(b, "old_value", None), "function", None)
    if old is None:
        try:
            old = old_col[b.obj.path]
        except Exception:
            return None
    before, after = parameter_list(old), parameter_list(b.obj)
    if before is None or after is None:
        return None
    return before, after


def _in_tests(path: str) -> bool:
    return any(q == "tests" or q.startswith("test_") for q in path.split("."))


def importable_names(col, modules: list[str]
                     ) -> dict[tuple[str, str], list[str]]:
    """What the modules declare at module level: {(name, kind): [path, ...]}.

    These are the names code imports: a function, a class, an attribute
    or a submodule that sits directly in a module. Members of classes
    are not walked, and neither is anything under the package's tests.
    No alias is followed and none is listed: an alias is another name
    for an object that is listed where it is declared, and following one
    can raise (NOTES §9.1). Built for moved_to, once per side of a pair
    and only for a pair that removed something.
    """
    out: dict[tuple[str, str], list[str]] = {}
    stack = [col[m] for m in modules if m in col]
    while stack:
        module = stack.pop()
        for member in (getattr(module, "members", {}) or {}).values():
            if getattr(member, "is_alias", False):
                continue
            try:
                key = (str(member.name), str(member.kind.value))
                path = str(member.path)
                inner = bool(member.is_module)
            except Exception:
                continue
            if _in_tests(path):
                continue
            out.setdefault(key, []).append(path)
            if inner:
                stack.append(member)
    return out


def moved_to_of(b, old_names: dict, new_names: dict) -> str:
    """Where a removed name seems to have gone, or "".

    Said only of a name code imports (the removed object sits directly
    in a module), and only when there was one and there is one: the old
    version declares exactly one object of that name and kind at module
    level, the removed one, and the new version declares exactly one,
    under the same top-level module. Two of the name on either side, or
    none in the new version, and nothing is said.

    The same top-level module, because a distribution can ship two trees
    with the same names side by side: kubernetes 36.0.0 has kubernetes
    and kubernetes_asyncio, and a module the first dropped is still in
    the second. That is not a move (NOTES §43.3).

    Never a private path (is_private_symbol, the contract's rule, asked
    of the path alone): a reader would be sent to pkg._internal.gone,
    which the package does not mean anyone to import. That the package
    exports the name somewhere makes the name public, not that path. A
    private place counts as a place all the same: with a public one
    beside it there are two.

    What is not in importable_names() can never be given one: a member
    of a class, since a method's name alone (create_time, __repr__) is
    shared by classes that have nothing to do with each other (§43.3); a
    removed re-export, whose object is still declared where it was;
    anything under the package's tests.

    This is a guess from names, and a name can come back for another
    thing. So same_definition() is asked as well, and only a place it
    says yes to can ever be sent. The loader keeps them all out until
    that rule has been checked by hand (ml/db.py, LOAD_MOVED_TO).
    """
    if b.kind.name != "OBJECT_REMOVED":
        return ""
    try:
        key = (str(b.obj.name), str(b.obj.kind.value))
        path = str(b.obj.path)
    except Exception:
        return ""
    if old_names.get(key) != [path]:
        return ""
    now = new_names.get(key, [])
    if len(now) != 1 or now[0].split(".")[0] != path.split(".")[0]:
        return ""
    if is_private_symbol(now[0]):
        return ""
    return now[0]


def definition_text(obj) -> str:
    """The lines an object is declared with, as one text: of a function
    or a class from its first decorator to its last line, of a module
    the whole file. Spaces at the end of a line are taken off, and the
    indentation that all the lines share.

    "" where griffe has no lines for it, and for an empty file.
    """
    try:
        lines = [line.rstrip() for line in obj.lines]
    except Exception:
        return ""
    return textwrap.dedent("\n".join(lines)).strip("\n")


def same_definition(old, new_col, path: str) -> bool:
    """Is what the new version has at `path` declared word for word as
    `old` was, in more than one line of code?

    For moved_to: it holds a name that is gone against the one place
    that name has now. A name alone does not say that the thing is the
    same. litellm 1.112.0 has a module `tracing` in another folder than
    1.111.1 had, and it is another module (NOTES §48).

    More than one line, because `T = TypeVar("T")` can stand in two
    modules by chance. Empty lines and lines that are only a comment do
    not count: a file with nothing but a licence in it is the same in
    every folder.

    A definition that was changed on its way gives False, though it did
    move: nothing is said of it then. That is the price of never sending
    a reader to the wrong place. So does a place that cannot be read: a
    hint is not worth losing the pair for.
    """
    try:
        new = new_col[path]
    except Exception:
        return False
    text = definition_text(old)
    code = [line for line in text.split("\n")
            if line.strip() and not line.lstrip().startswith("#")]
    return len(code) > 1 and text == definition_text(new)


def defining_path(obj) -> str | None:
    """Where an INHERITED member is actually defined, or None if declared.

    MEASURED on griffe 2.2.0, not assumed. griffe's diff walks
    `old_obj.all_members`, and for a class that is
    `{**inherited_members, **members}` — so every method a subclass
    inherits is compared as if the subclass declared it. A member reached
    that way comes back as an Alias whose `target_path` names the base
    class's method and whose own `.path` has been re-parented onto the
    subclass:

        pkg.base.Mixin.gone     Function  declared
        pkg.models.m0.M0.gone   Alias     target_path=pkg.base.Mixin.gone
        pkg.models.m1.M1.gone   Alias     target_path=pkg.base.Mixin.gone
        ... one per subclass

    Reading `.target_path` is safe for the same reason the alias resolver
    reads it (NOTES §9.1): it is a plain string filled in at parse time,
    so nothing resolves and nothing can raise AliasResolutionError.

    The `name in parent.members` test is what keeps a genuine re-export
    inside a class body from being mistaken for inheritance — that member
    is an Alias too, but it is declared where it sits.
    """
    if not getattr(obj, "is_alias", False):
        return None
    parent = getattr(obj, "parent", None)
    if parent is None or not getattr(parent, "is_class", False):
        return None
    if obj.name in (getattr(parent, "members", {}) or {}):
        return None
    target = getattr(obj, "target_path", None)
    return target if isinstance(target, str) and target else None


def fold_inherited(breakages) -> tuple[list, dict[tuple[str, str, str], int]]:
    """One logical change, one row — plus how many classes inherited it.

    WHY THIS EXISTS, in one number: transformers 5.16.1 -> 5.17.0 produced
    9,863 rows, 30% of the entire 32,405-row dataset, and 9,729 of them
    were THREE methods. 5.17.0 dropped invert_attention_mask,
    get_extended_attention_mask and create_extended_attention_mask_for_decoder
    from ModuleUtilsMixin, and 3,242 model classes inherit that mixin, so
    griffe reported each removal 3,243 times.

    Every one of those rows is TRUE. None of them is a separate event. Left
    alone they would have been 30% of the training data, all with near
    identical features and all labelled 0 — one library's refactor setting
    the positive rate for the whole dataset.

    So fold them onto the class that defines the method and keep the count.
    The count is not bookkeeping: a method 3,242 classes inherit is a
    bigger break than one on a leaf class, and `inherited_by` gives the
    ranker that in one number instead of 3,242 duplicate rows.

    THE GUARD MATTERS MORE THAN THE FOLD. If the defining class is private
    or lives in a module we never diffed, no row for the target exists and
    folding onto it would delete a real public breakage. In that case keep
    the SHALLOWEST inheriting path as the stand-in — a public subclass of a
    private base is exactly the case where the subclass's name is the one
    users wrote.

    Returns (breakages to keep, {(path, kind, sub_target): inherited_by}).
    """
    declared = {(b.obj.path, b.kind.name, sub_target_of(b))
                for b in breakages if defining_path(b.obj) is None}

    counts: dict[tuple[str, str, str], int] = {}
    orphans: dict[tuple[str, str, str], object] = {}
    kept = []
    for b in breakages:
        target = defining_path(b.obj)
        if target is None:
            kept.append(b)
            continue
        key = (target, b.kind.name, sub_target_of(b))
        counts[key] = counts.get(key, 0) + 1
        if key in declared:
            continue
        prev = orphans.get(key)
        # Tie-break on the path, not on iteration order, and this is not
        # tidiness. griffe walks members in a dict order that is stable
        # within a run but not across them, and when ten subclasses sit at
        # the same depth "whichever came first" can pick a different one
        # next time. The database keys breakage on the symbol path, so an
        # unstable choice here writes a SECOND row on the next load instead
        # of upserting the first. Sorting makes the stand-in reproducible.
        if prev is None or ((b.obj.path.count("."), b.obj.path)
                            < (prev.obj.path.count("."), prev.obj.path)):
            orphans[key] = b
    kept.extend(orphans.values())

    # Re-key the counts onto the row that actually survives, so the row
    # loop can look them up by its own (symbol, kind, sub_target).
    inherited_by: dict[tuple[str, str, str], int] = {}
    for key, n in counts.items():
        if key in declared:
            inherited_by[key] = n
        else:
            b = orphans[key]
            inherited_by[(b.obj.path, b.kind.name, sub_target_of(b))] = n
    return kept, inherited_by


def all_compiled(col, modules: list[str]) -> bool:
    """
    Do the modules show nothing of their own but a star import from a
    module that is not there to be read?

    hf-xet's one Python file is `from .hf_xet import *`, and the module
    it means is compiled and has no stub file. Two versions of that look
    the same whatever happened to the package, and its releases said
    "nothing broke" (NOTES §45). The dunder names any module may have
    are not counted. A star import griffe could follow has become the
    names it brings, so one that is still there could not be followed.
    An empty module is not meant: nothing can break where nothing was.
    """
    star = False
    stack = [col[m] for m in modules if m in col]
    while stack:
        for name, member in stack.pop().members.items():
            if name.endswith("*"):
                star = True
            elif (not getattr(member, "is_alias", False)
                  and getattr(member, "is_module", False)):
                stack.append(member)
            elif not (name.startswith("__") and name.endswith("__")):
                return False
    return star


def diff_collections(package_name: str, old_col, new_col,
                     modules: list[str],
                     module_history: dict[str, int] | None = None,
                     signatures: list | None = None) -> list[dict]:
    """Rows for one pair of already-loaded griffe collections.

    `module_history` counts breakages already seen in each module EARLIER
    IN THIS CHAIN, and the caller owns it because only the caller knows
    the chain. Passing None gives every row 0, which is the honest value
    for a pair diffed on its own.

    `signatures`, when the caller passes a list, gets one entry per
    function that has a PARAMETER_* row in this pair: its symbol, and its
    parameter list in the old and in the new version (signature_pair).
    One per function, however many of its parameters changed.
    """
    module_history = module_history if module_history is not None else {}
    shared = [m for m in modules if m in old_col and m in new_col]
    if not shared:
        raise RuntimeError(
            f"griffe could not load any of {modules} in both versions"
        )
    if any(all_compiled(col, shared) for col in (old_col, new_col)):
        raise RuntimeError(
            f"{', '.join(shared)}: all its names come from a compiled "
            "module that has no stub file, so there is nothing to compare")

    breakages = []
    errors = []
    for m in shared:
        try:
            # list() BEFORE extend(), and this is not a style choice.
            # find_breaking_changes is a generator that walks members in
            # alphabetical order. numpy's cyclic aliases crash it partway,
            # and `breakages.extend(generator)` keeps everything yielded
            # before the crash — which for numpy 2.4.6 -> 2.5.0 meant 33
            # rows running acos, acosh, all ... block, and then nothing.
            # Not a sample of numpy: the first 3% of the alphabet.
            # Building the list separately means a crash discards the whole
            # pair. Missing data is honest; a biased prefix that looks like
            # coverage is not.
            found = list(griffe.find_breaking_changes(old_col[m], new_col[m]))
        except Exception as e:
            errors.append(f"{m}: {type(e).__name__}")
            continue
        breakages.extend(found)

    if errors and not breakages:
        raise RuntimeError("; ".join(errors))
    breakages = [b for b in breakages if not still_given(b, new_col)]

    # Collapse inherited-member repeats BEFORE anything reads a path. Done
    # here rather than in labels.py on purpose: a fold at label time would
    # leave the raw rows in changes.csv and in the database, so the site
    # would still show one removal 3,243 times.
    breakages, inherited_by = fold_inherited(breakages)

    # The OLD version's __all__ per top-level module — old because that is
    # the version the changed symbol lived in. Keyed by module name, which
    # is the first part of every symbol path that module's diff produces.
    exports_by_root = {m: module_exports(old_col[m])
                       for m in modules if m in old_col}

    # The OLD version's alias map, for exactly the reason __all__ is taken
    # from the old version: it is how downstream code referred to the
    # symbol BEFORE the upgrade removed it. Built once per pair, off a
    # collection that is already in memory — no extra parsing.
    aliases = export_index(old_col, modules)

    # Deprecation markers in the OLD version, by definition path. Built
    # once per pair off a tree already in memory, and consulted for alias
    # rows whose own object cannot be inspected safely.
    deprecated: set[str] = set()
    for m in modules:
        if m in old_col:
            deprecated_paths(old_col[m], out=deprecated)

    # The names each side declares at module level, for moved_to. Walked
    # only if this pair removed something, and then once per side.
    declared: tuple[dict, dict] | None = None
    with_lists: set[str] = set()

    rows = []
    seen: set[tuple[str, str, str]] = set()
    for b in breakages:
        symbol = b.obj.path              # e.g. "click.decorators.HelpOption"
        parts = symbol.split(".")
        explanation = ANSI.sub("", b.explain())

        sub_target = sub_target_of(b)

        # Big packages ship their test suite inside the installed package —
        # numpy.random.tests.test_extending.required_version turned up in a
        # 50-package run. Test code is not public API, nobody downstream
        # imports it, so every such row would be a guaranteed negative
        # padding out the dataset. Drop them at the source.
        if any(p == "tests" or p.startswith("test_") for p in parts):
            continue

        # An alias can resolve into a sibling module (attrs.field lives in
        # attr._make), so look the signboard up by the symbol's OWN root.
        # A root we never loaded gets an empty set — no override, honestly.
        dunder_all = exports_by_root.get(parts[0], set())

        # A distribution can ship several top-level modules that alias into
        # one another — pytest ships `pytest` AND `_pytest`, and `pytest`
        # re-exports from `_pytest`. We diff both, so griffe walks the same
        # underlying change twice and reports it twice under the SAME
        # _pytest.* path. Measured: 17 of 1,140 rows in a 40-package run,
        # all pytest. Identical explanation means identical change, so the
        # second sighting is a double-count, not a second event.
        fingerprint = (symbol, b.kind.name, sub_target, explanation)
        if fingerprint in seen:
            continue
        seen.add(fingerprint)

        position = positions_of(b)
        moved_to, same_text = "", ""
        if b.kind.name == "OBJECT_REMOVED":
            if declared is None:
                declared = (importable_names(old_col, modules),
                            importable_names(new_col, modules))
            moved_to = moved_to_of(b, *declared)
            if moved_to:
                same_text = same_definition(b.obj, new_col, moved_to)
        if (signatures is not None and b.kind.name.startswith("PARAMETER_")
                and symbol not in with_lists):
            pair = signature_pair(b, old_col)
            if pair is not None:
                with_lists.add(symbol)
                signatures.append({"package": package_name, "symbol": symbol,
                                   "old_parameters": pair[0],
                                   "new_parameters": pair[1]})

        rows.append(
            {
                "package": package_name,
                "symbol": symbol,
                # .name gives "OBJECT_REMOVED", not "BreakageKind.OBJECT_REMOVED"
                "kind": b.kind.name,
                # "" for kinds that target the whole symbol (OBJECT_REMOVED
                # and friends) — empty string, never null, because Postgres
                # treats NULLs as distinct inside a UNIQUE key and that
                # would silently break idempotent re-runs.
                "sub_target": sub_target,
                "explanation": explanation,
                # --- structural features (Part 4) ---
                # THE definition of private, frozen in the API contract
                # (change 1, 3 Sep 2026 — see ml/contract.py): any component
                # with a single leading underscore, dunders excluded, and
                # membership in the module's __all__ overrides to public.
                # The API hides is_private rows by default, so this exact
                # rule decides what ~40% of the shared table means. The old
                # any-underscore version of this line lumped __version__ in
                # with true _internals; Day 3 measured the damage and the
                # contract settled the fix.
                "is_private": is_private_symbol(symbol, dunder_all),
                # Was the leaf name on the module's export list? False also
                # covers "module has no __all__ at all", which is most
                # packages. Postgres column of the same name.
                "in_dunder_all": parts[-1] in dunder_all,
                # click.echo (depth 1) is used far more than
                # click.parser._OptionParser.add (depth 3).
                "module_depth": symbol.count("."),
                "is_top_level": symbol.count(".") == 1,
                # Longer names tend to be more obscure.
                "name_length": len(parts[-1]),
                # EVERY path downstream code could have written for this
                # symbol, from the old version's alias graph. This is the
                # exact join that replaces the leaf-name heuristic in
                # labels.py: `pandas.read_csv` for a change griffe reports
                # at `pandas.io.parsers.readers.read_csv`.
                #
                # Semicolon-joined because a CSV cell holds one string, and
                # ";" cannot appear in a dotted Python path. Empty for most
                # rows — a symbol that is never re-exported has no other
                # name, and this column does not invent one.
                "export_paths": ";".join(user_paths(symbol, aliases)),
                # THE BOOK'S "probably your single strongest feature".
                # Read off the OLD side of the pair — the release the
                # symbol still existed in — because that is where a
                # maintainer's warning would have been sitting when
                # somebody upgraded past it.
                "was_deprecated_before": (
                    was_deprecated(b.obj)
                    or (getattr(b.obj, "target_path", None) or "") in deprecated
                ),
                # How many breakages this module has already produced
                # EARLIER in this version chain. Some modules churn
                # constantly and their users know it; a first break in a
                # quiet module is a different event. Counted before this
                # pair's own rows are added, so a row never counts itself.
                "prior_breaks_in_module": int(
                    module_history.get(module_of(symbol), 0)),
                # How many OTHER classes inherit this exact change. 0 for
                # the overwhelming majority — a plain function or a method
                # nobody subclasses. 3,242 for the three ModuleUtilsMixin
                # methods transformers 5.17.0 dropped.
                #
                # This is the number that replaces 3,242 duplicate rows, so
                # it is a feature, not a diagnostic: breadth of blast
                # radius inside the library, which is the one thing a
                # single row could not otherwise say.
                "inherited_by": inherited_by.get(
                    (symbol, b.kind.name, sub_target), 0),
                # griffe's index of a moved parameter, before and after:
                # the first parameter is 0 and self is counted. Empty for
                # every other kind.
                "old_position": position[0] if position else "",
                "new_position": position[1] if position else "",
                # Where a removed name seems to have gone (moved_to_of): a
                # guess from names, empty unless there was one of the name
                # and there is one, somewhere else.
                "moved_to": moved_to,
                # Is it declared there word for word as it was, in more
                # than one line (same_definition)? True or False beside a
                # moved_to, empty without one.
                "moved_to_same_text": same_text,
            }
        )

    return rows


if __name__ == "__main__":
    import sys

    from download import download_and_extract, list_releases

    package = sys.argv[1] if len(sys.argv) > 1 else "click"

    releases = list_releases(package, last_n=6)
    old_rel, new_rel = releases[-2], releases[-1]

    base = pathlib.Path(f"data/sdists/{package}")
    old_path = download_and_extract(old_rel["url"], base / old_rel["version"])
    new_path = download_and_extract(new_rel["url"], base / new_rel["version"])

    new_path, modules = resolve_layout(new_path, package)
    print(f"\nPyPI name '{package}' -> importable as {modules or 'NOTHING FOUND'}")

    rows = diff_versions(package, old_path, new_path)

    print(f"{old_rel['version']} -> {new_rel['version']}: "
          f"{len(rows)} candidate breaking changes\n")
    for r in rows[:15]:
        flag = "private" if r["is_private"] else "PUBLIC "
        sub = f"  ({r['sub_target']})" if r["sub_target"] else ""
        star = "   <- in __all__" if r["in_dunder_all"] else ""
        print(f"  [{flag}] {r['kind']:<26} {r['symbol']}{sub}{star}")
