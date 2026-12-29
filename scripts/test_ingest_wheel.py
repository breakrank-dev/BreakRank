"""
Is a package compared by what pip installs (NOTES §45)?

    python scripts/test_ingest_wheel.py

No network, under a minute. PyPI is stood in for in memory: source
archives and wheels are made here, in the shape of real ones, and go
through the functions a run uses. What is expected was read from the
real archives by hand, before the code ran on them.

  1. which of a release's wheels is asked
  2. a wheel is read where it lies, only the pieces that are needed
  3. what a wheel installs, and whether a folder holds it
  4. one release: read from its archive or from its wheel, and which
     modules
  5. a pair is read from two archives or from two wheels
  6. what griffe does not see by itself: that all names come from a
     compiled module, which names are public when __all__ cannot be read,
     a function a stub file gives in several ways, a star import from a
     module that is loaded later
  7. a chain whose layout changes half way, through the whole of one
     package's analysis; and what happens when a file does not come
"""

import contextlib
import io
import os
import pathlib
import random
import sys
import tarfile
import tempfile
import types
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import griffe  # noqa: E402
import httpx  # noqa: E402
import tenacity  # noqa: E402

import ml.ingest.api_extract as ax  # noqa: E402
import ml.ingest.download as dl  # noqa: E402
import ml.ingest.run_ingest as ri  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


def raised(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except Exception as e:
        return f"{type(e).__name__}: {e}"
    return None


# --------------------------------------------------------------- PyPI, here

def tar(folder, files) -> bytes:
    """A source archive with everything below `folder`."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as t:
        for place, text in files.items():
            info = tarfile.TarInfo(f"{folder}/{place}")
            info.size = len(text.encode())
            t.addfile(info, io.BytesIO(text.encode()))
    return out.getvalue()


def zipped(files) -> bytes:
    """A wheel. A value is text or, for a compiled file, bytes."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for place, text in files.items():
            z.writestr(place, text)
    return out.getvalue()


def named(files):
    """A list of names as files with nothing in them, a dict as it is."""
    return files if isinstance(files, dict) else dict.fromkeys(files, "")


class Server:
    """PyPI for one package. `releases` is {version: (archive, wheel)},
    each {place: text} or a list of places; the wheel may be None. What
    `lost` names (a file's name) does not come."""

    def __init__(self, name, releases, lost=()):
        self.lost, self.files, self.asked = set(lost), {}, []
        self.json = {"info": {}, "releases": {}}
        stem = name.replace("-", "_")
        for day, (version, (archive, wheel)) in enumerate(releases.items(), 1):
            listed = []
            for kind, leaf, blob in (
                    ("sdist", f"{stem}-{version}.tar.gz",
                     tar(f"{stem}-{version}", named(archive))),
                    ("bdist_wheel", f"{stem}-{version}-py3-none-any.whl",
                     None if wheel is None else zipped(
                         {f"{stem}-{version}.dist-info/METADATA": "",
                          **named(wheel)}))):
                if blob is not None:
                    self.files[f"https://x/{leaf}"] = blob
                    listed.append({
                        "packagetype": kind, "filename": leaf,
                        "url": f"https://x/{leaf}", "size": len(blob),
                        "yanked": False, "upload_time_iso_8601":
                        f"2026-10-{day:02}T10:00:00.000000Z"})
            self.json["releases"][version] = listed

    def get(self, url):
        leaf = url.rsplit("/", 1)[1]
        self.asked.append(leaf)
        if leaf in self.lost:
            tried = tenacity.Future(3)
            tried.set_exception(httpx.ConnectError("no route to host"))
            raise tenacity.RetryError(tried)
        return self.files[url]

    @contextlib.contextmanager
    def stands_in(self):
        real = dl.get_json, dl._fetch_bytes, dl._fetch_range
        dl.get_json = lambda url: self.json
        dl._fetch_bytes = self.get
        dl._fetch_range = lambda url, a, b: self.get(url)[a:b + 1]
        try:
            yield
        finally:
            dl.get_json, dl._fetch_bytes, dl._fetch_range = real


# ------------------------------------------------------------- 1. which wheel

def case_choice():
    print("1. WHICH WHEEL")

    def chosen(*names, kind="bdist_wheel", yanked=()):
        got = dl.choose_wheel([
            {"packagetype": kind, "filename": f"p-1.0-{n}.whl", "url": n,
             "size": i, "yanked": n in yanked} for i, n in enumerate(names)])
        return got and got["url"]

    linux = "manylinux_2_17_x86_64.manylinux2014_x86_64"
    check("the one pip takes on Linux with Python 3.12, whatever the "
          "order and whatever else there is",
          chosen("cp313-cp313-" + linux, "cp312-cp312-win_amd64",
                 "cp312-cp312-" + linux, "cp311-cp311-" + linux,
                 "cp312-cp312-musllinux_1_2_x86_64",
                 "cp312-cp312-macosx_11_0_arm64", "py3-none-any"),
          "cp312-cp312-" + linux)
    check("one for the stable ABI before a pure one, a pure one before "
          "one for another Python",
          (chosen("py3-none-any", "cp39-abi3-" + linux),
           chosen("cp313-cp313-" + linux, "py3-none-any")),
          ("cp39-abi3-" + linux, "py3-none-any"))
    check("none for 3.12: the newest Python 3, and 3.10 is newer than 3.9; "
          "Linux before another system",
          (chosen("cp39-cp39-" + linux, "cp310-cp310-win_amd64",
                  "cp310-cp310-" + linux, "cp310-cp310-macosx_10_9_x86_64"),
           chosen("cp39-cp39-win_amd64", "cp310-cp310-win_amd64")),
          ("cp310-cp310-" + linux, "cp310-cp310-win_amd64"))
    check("a wheel for Python 2 and 3 is one; those for Python 2 alone are "
          "none (multiprocess 0.70.12.1)",
          (chosen("py2.py3-none-any"),
           chosen("cp27-cp27m-win32", "py2-none-any")),
          ("py2.py3-none-any", None))
    check("a yanked wheel, a source archive and a name that is no wheel's "
          "are none",
          (chosen("py3-none-any", yanked=["py3-none-any"]),
           chosen("py3-none-any", kind="sdist"), chosen("py3-none"),
           chosen()), (None, None, None, None))
    check("what is kept of it",
          dl.choose_wheel([{"packagetype": "bdist_wheel", "yanked": False,
                            "filename": "p-1.0-py3-none-any.whl", "size": 7,
                            "url": "u", "digests": {}}]),
          {"url": "u", "size": 7, "filename": "p-1.0-py3-none-any.whl"})
    data = Server("p", {"1.0": (["p.py"], ["p.py"]), "1.1": (["p.py"], None)}
                  ).json
    entries, _ = dl._collect(data, False)
    check("a release carries it, or None: listed, and as one the dataset "
          "holds",
          ([e["wheel"] and e["wheel"]["filename"] for e in entries],
           [dl._held_release(data, v)[0]["wheel"] == e["wheel"]
            for v, e in zip(("1.0", "1.1"), entries)]),
          (["p-1.0-py3-none-any.whl", None], [True, True]))


# -------------------------------------------------------- 2. read where it is

def case_remote():
    print("\n2. A WHEEL IS READ WHERE IT LIES")
    piece = dl.RemoteFile.PIECE
    compiled = random.Random(1).randbytes(5 * piece)
    blob = zipped({"p/_c.so": compiled, "p/__init__.py": "x = 1\n",
                   "p-1.0.dist-info/RECORD": ""})
    asked = []

    def part(url, first, last):
        asked.append((first // piece, last))
        return blob[first:last + 1]

    real, dl._fetch_range = dl._fetch_range, part
    try:
        z = dl.open_wheel({"url": "u", "size": len(blob)})
        names = z.namelist()
        after_list = list(asked)
        text = z.read("p/__init__.py")
        after_text = list(asked)
        same = z.read("p/_c.so") == compiled
    finally:
        dl._fetch_range = real
    check("its list of files comes with its last piece, and so does a file "
          "that lies there",
          (names, after_list, text, after_text),
          (["p/_c.so", "p/__init__.py", "p-1.0.dist-info/RECORD"],
           [(5, len(blob) - 1)], b"x = 1\n", [(5, len(blob) - 1)]))
    check("a file across pieces is whole, and no piece is fetched twice",
          (same, sorted(first for first, _ in asked)),
          (True, sorted({first for first, _ in asked})))
    f = dl.RemoteFile("u", 10)
    f.pieces[0] = b"0123456789"
    check("it reads like a file: from the start, from here, from the end, "
          "past the end",
          (f.read(3), f.seek(2, 1), f.read(2), f.seek(-1, 2), f.read(),
           f.read(5), f.seek(20), f.read()),
          (b"012", 5, b"56", 9, b"9", b"", 20, b""))
    full = dl.RemoteFile("u", piece)
    full.pieces[0] = bytes(piece)
    check("and past the end of one that fills its last piece",
          (full.seek(0, 2), full.read(4)), (piece, b""))
    check("a place before the start is an error, as in a file",
          raised(f.seek, -11, 2),
          "OSError: [Errno 22] a place before the file's start")

    class Answer:
        def __init__(self, code):
            self.status_code = code
            self.content = b"456" if code == 206 else b"0123456789"

        def raise_for_status(self):
            if self.status_code >= 400:
                raise httpx.HTTPError(f"status {self.status_code}")

    sent = []

    def get(url, headers, **more):
        sent.append(headers)
        return Answer(codes.pop(0))

    real_get, real_wait = httpx.get, dl._fetch_range.retry.wait
    httpx.get, dl._fetch_range.retry.wait = get, tenacity.wait_none()
    try:
        codes = [206, 200, 503, 206, 503, 503, 503]
        got = [dl._fetch_range("u", 4, 6) for _ in range(3)]
        lost = raised(dl.RemoteFile("u", 10).read, 1)
    finally:
        httpx.get, dl._fetch_range.retry.wait = real_get, real_wait
    check("the server is asked for a range; one that sends the whole file "
          "is understood; one that fails is asked again",
          (sent[0], got), ({"Range": "bytes=4-6"}, [b"456"] * 3))
    check("three failures: the file was not reached",
          (lost, codes), ("NotReached: HTTPError: status 503", []))


# ------------------------------------------------- 3. what a wheel installs

def case_installed():
    print("\n3. WHAT A WHEEL INSTALLS")
    check("the Python and stub files, at their place; what a wheel keeps "
          "apart for site-packages too; not its scripts, its metadata, its "
          "compiled files or a place outside",
          dl.installed_files([
              "p/__init__.py", "p/_c.pyi", "p/_c.cpython-312.so", "six.py",
              "p-1.0.data/purelib/q/__init__.py",
              "p-1.0.data/platlib/r.py", "p-1.0.data/scripts/run.py",
              "p-1.0.dist-info/licenses/x.py", "p/../../out.py",
              "p/data.json"]),
          {"p/__init__.py": "p/__init__.py", "p/_c.pyi": "p/_c.pyi",
           "six.py": "six.py",
           "q/__init__.py": "p-1.0.data/purelib/q/__init__.py",
           "r.py": "p-1.0.data/platlib/r.py"})
    check("the module of a file",
          [ax.module_at(p) for p in ("yaml/nodes.py", "six.py", "rpds.pyi",
                                     "google/cloud/x/__init__.py")],
          ["yaml", "six", "rpds", "google"])
    check("the module of the package's own name first, then the larger; a "
          "namespace folder is one like any other",
          ax.installed_modules(
              ["b/x.py", "a/__init__.py", "b/y.py", "google/cloud/p/z.py",
               "my_p.py"], "my-p")[0], ["my_p", "b", "a", "google"])
    check("no module: stubs for another package, tests and documentation "
          "beside it, a name that cannot be imported",
          ax.installed_modules(
              ["yaml-stubs/__init__.pyi", "tests/test_a.py", "docs/conf.py",
               "scripts/__init__.py", "3d/__init__.py"], "types-yaml"),
          ([], []))
    check("but a package may be called so",
          ax.installed_modules(["build/__init__.py"], "build")[0], ["build"])
    check("the files it is known by are without its tests",
          ax.installed_modules(
              ["p/__init__.py", "p/tests/test_a.py", "p/test/b.py",
               "p/test_c.py", "p/conftest.py", "p/testing.py"], "p")[1],
          ["p/__init__.py", "p/testing.py"])
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "p").mkdir()
        for leaf in ("a.py", "b.py", "c.pyi"):
            (root / "p" / leaf).write_text("")
        check("a folder holds what is installed when at least half of it "
              "is there, each at its place",
              [ax.holds_installed(root, files) for files in (
                  ["p/a.py", "p/b.py", "p/c.pyi"], ["p/a.py", "p/x.py"],
                  ["p/a.py", "p/x.py", "p/y.py"], ["a.py", "b.py"],
                  ["p/c.py"], [])],
              [True, True, False, False, False, False])


# ------------------------------------------------------------ 4. one release

ARCHIVE = [
    ("click: in src", "click",
     ["src/click/__init__.py", "src/click/core.py", "docs/conf.py"],
     ["click/__init__.py", "click/core.py"], "src", ["click"]),
    ("six: one loose file", "six",
     ["six.py", "setup.py", "test_six.py"], ["six.py"], "", ["six"]),
    ("google-cloud-storage: google, three folders above its first "
     "__init__.py", "google-cloud-storage",
     ["google/cloud/storage/__init__.py", "tests/unit/test_a.py"],
     ["google/cloud/storage/__init__.py"], "", ["google"]),
    ("a file that is written when the wheel is built, and tests that are "
     "in only one of the two, change nothing", "p",
     ["p/__init__.py", "p/a.py", "p/tests/test_a.py"],
     ["p/__init__.py", "p/a.py", "p/_version.py"], "", ["p"]),
    ("matplotlib: mpl_toolkits and pylab are installed, and read beside it",
     "matplotlib",
     ["src/path.h", "lib/matplotlib/__init__.py",
      "lib/mpl_toolkits/mplot3d/__init__.py", "lib/pylab.py", "tools/a.py"],
     ["matplotlib/__init__.py", "mpl_toolkits/mplot3d/__init__.py",
      "pylab.py"], "lib", ["matplotlib", "mpl_toolkits", "pylab"]),
    ("langsmith: bench is not installed, and not read", "langsmith",
     ["langsmith/__init__.py", "langsmith/run.py", "bench/__init__.py"],
     ["langsmith/__init__.py", "langsmith/run.py"], "", ["langsmith"]),
    ("a release without a wheel: by the names of its folders, as before",
     "langsmith",
     ["langsmith/__init__.py", "langsmith/run.py", "bench/__init__.py"],
     None, "", ["langsmith", "bench"]),
]

WHEEL = [
    ("cbor2 6: docs/conf.py was read, the package is in python/", "cbor2",
     ["docs/conf.py", "python/cbor2/__init__.py", "scripts/b.py"],
     ["cbor2/__init__.py"], ["cbor2"]),
    ("langgraph: its benchmarks were read", "langgraph",
     ["bench/__init__.py", "bench/a.py", "langgraph/graph/__init__.py",
      "langgraph/types.py", "langgraph/version.py"],
     ["langgraph/graph/__init__.py", "langgraph/types.py",
      "langgraph/version.py"], None),
    ("grpcio: a build script of boringssl was read", "grpcio",
     ["src/boringssl/gen_build_yaml.py", "src/python/grpcio/grpc/__init__.py"],
     ["grpc/__init__.py", "grpc/aio/__init__.py"], ["grpc"]),
    ("psycopg2: its files are in lib/, and pip puts them into psycopg2/",
     "psycopg2", ["lib/__init__.py", "lib/extras.py", "lib/sql.py"],
     ["psycopg2/__init__.py", "psycopg2/extras.py", "psycopg2/sql.py"],
     ["psycopg2"]),
    ("google-cloud-aiplatform: google has no __init__.py and was passed "
     "over for vertexai", "google-cloud-aiplatform",
     ["vertexai/__init__.py", "google/cloud/aiplatform/__init__.py",
      "google/cloud/aiplatform/a.py"],
     ["vertexai/__init__.py", "google/cloud/aiplatform/__init__.py",
      "google/cloud/aiplatform/a.py"], None),
    ("rpds-py: one stub file, which pip puts into rpds/", "rpds-py",
     ["docs/conf.py", "rpds.pyi", "tests/test_a.py"],
     ["rpds/__init__.py", "rpds/__init__.pyi"], ["rpds"]),
    ("jiter: test code in crates/ was read", "jiter",
     ["crates/jiter/bench.py", "crates/jiter-python/jiter.pyi"],
     ["jiter/__init__.py", "jiter/__init__.pyi"], ["jiter"]),
    ("only the modules that are compared are taken out of the wheel", "q",
     ["docs/conf.py"],
     ["q/__init__.py", "tests/test_q.py", "docs/conf.py", "q-stubs/a.pyi"],
     ["q"]),
    ("fastmcp 4: the archive has code, pip installs none of it", "fastmcp",
     ["fastmcp_slim/fastmcp/__init__.py", "setup.py"], [], []),
    ("types-pyyaml: stubs for another package are no module", "types-pyyaml",
     ["yaml-stubs/__init__.pyi"], ["yaml-stubs/__init__.pyi"], []),
]


def fetched(package, archive, wheel):
    """What fetch_release makes of one release: (from which of the two,
    the folder below it, the modules, the files a wheel left there)."""
    server = Server(package, {"1.0": (archive, wheel)})
    with tempfile.TemporaryDirectory() as tmp, server.stands_in():
        r, _ = dl._held_release(server.json, "1.0")
        got = ri.fetch_release(r, pathlib.Path(tmp), package)
        read = got.read(not got.fits)
        inside = read.root.relative_to(tmp).parts
        files = (sorted(p.relative_to(read.root).as_posix()
                        for p in read.root.rglob("*") if p.is_file())
                 if read is got.wheel else None)
        return (inside[0], "/".join(inside[1:]), read.modules, files,
                got.fits, got.wheel is not None)


def case_release():
    print("\n4. ONE RELEASE")
    for what, package, archive, wheel, folder, modules in ARCHIVE:
        stem = package.replace("-", "_")
        check(what, fetched(package, archive, wheel),
              (f"{stem}-1.0", folder, modules, None, True, False))
    print("   ... and packages whose archive was read wrong before")
    for what, package, archive, wheel, modules in WHEEL:
        stem = package.replace("-", "_")
        got = fetched(package, archive, wheel)
        if modules is None:         # the whole archive is the package, too
            continue
        check(what, got,
              (f"{stem}-1.0-py3-none-any", "", modules,
               sorted(p for p in wheel if p.split("/")[0] in modules),
               False, True))
    check("langgraph: a folder without __init__.py beside one that has it. "
          "The archive holds what is installed, so it is read, and by the "
          "wheel's word it is langgraph and not bench",
          fetched("langgraph", *WHEEL[1][2:4]),
          ("langgraph-1.0", "", ["langgraph"], None, True, False))
    check("google-cloud-aiplatform: the same, for google beside vertexai",
          fetched("google-cloud-aiplatform", *WHEEL[4][2:4]),
          ("google_cloud_aiplatform-1.0", "", ["google", "vertexai"], None,
           True, False))
    server = Server("p", {"1.0": (["p.py"], ["p.py"])})
    r, _ = dl._held_release(server.json, "1.0")
    for lost in server.json["releases"]["1.0"]:
        server.lost = {lost["filename"]}
        with tempfile.TemporaryDirectory() as tmp, server.stands_in():
            check(f"{lost['filename']} does not come: the release was not "
                  "reached",
                  raised(ri.fetch_release, r, pathlib.Path(tmp), "p"),
                  "NotReached: ConnectError: no route to host")


# -------------------------------------------------------------- 5. the pairs

def case_pairs():
    print("\n5. A PAIR IS READ FROM TWO OF ONE KIND")

    def pieces(line):
        """`a` fits, `w` does not, `n` fits and has no wheel."""
        segment = [(str(i), ri.Unpacked(
            f"archive {i}", None if c == "n" else f"wheel {i}", c != "w"))
            for i, c in enumerate(line)]
        return [[(v, x and x.split()[0]) for v, x in piece]
                for piece in ri.one_kind(segment)]

    def want(*runs):
        return [[(v, kind) for v in versions] for kind, versions in runs]

    check("every release fits its archive: one piece, read from archives",
          pieces("aaaa"), want(("archive", "0123")))
    check("none does: one piece, read from wheels",
          pieces("www"), want(("wheel", "012")))
    check("where the kind changes, the release between is in both pieces",
          pieces("aaawwaaa"),
          want(("archive", "012"), ("wheel", "2345"), ("archive", "567")))
    check("one that does not fit takes both its neighbours with it",
          pieces("aawaa"),
          want(("archive", "01"), ("wheel", "123"), ("archive", "34")))
    check("at the ends of a run", pieces("waw"), want(("wheel", "012")))
    check("without a wheel, beside one that fits: two archives",
          pieces("ana"), want(("archive", "012")))
    check("without a wheel, beside one that does not fit: neither two "
          "archives nor two wheels, so there is nothing to read",
          (pieces("nw"), pieces("wn"), pieces("wnw")),
          (want((None, "01")), want((None, "01")),
           want((None, "01"), (None, "12"))))
    check("the pairs before and after it are read as they would be",
          pieces("aanwwaa"),
          want(("archive", "012"), (None, "23"), ("wheel", "345"),
               ("archive", "56")))
    check("two releases, and one alone",
          (pieces("aa"), pieces("aw"), pieces("a")),
          (want(("archive", "01")), want(("wheel", "01")), []))


# ------------------------------------------ 6. what griffe does not see

def case_unseen():
    print("\n6. WHAT GRIFFE DOES NOT SEE BY ITSELF")
    star = ("from .hf import *\n\n__doc__ = hf.__doc__\n"
            "if hasattr(hf, '__all__'):\n    __all__ = hf.__all__\n")

    def compared(old, new, modules=("hf",)):
        with tempfile.TemporaryDirectory() as tmp:
            versions = []
            for label, files in (("1.0", old), ("1.1", new)):
                for place, text in files.items():
                    p = pathlib.Path(tmp, label, place)
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(text)
                versions.append((label, ax.Layout(pathlib.Path(tmp, label),
                                                  list(modules))))
            before = os.getcwd()
            os.chdir(tmp)       # as a run does, for griffe
            try:
                (_, _, found), = ax.diff_series("hf", versions)
            finally:
                os.chdir(before)
            return (f"{type(found).__name__}: {found}"
                    if isinstance(found, Exception)
                    else [(r["kind"], r["symbol"]) for r in found])

    nothing = ("RuntimeError: hf: all its names come from a compiled module "
               "that has no stub file, so there is nothing to compare")
    shown = {"hf/__init__.py": star}
    stub = {**shown, "hf/__init__.pyi": "def f(a: int) -> int: ...\n"}
    check("hf-xet: its one Python file is a star import of it, in both "
          "versions, or in one of the two",
          [compared(shown, shown), compared(stub, shown),
           compared(shown, stub)], [nothing] * 3)
    check("with a stub file there is something to compare, and what is gone "
          "is seen",
          (compared(stub, stub),
           compared(stub, {**shown, "hf/__init__.pyi":
                           "def g(a: int) -> int: ...\n"})),
          ([], [("OBJECT_REMOVED", "hf.f")]))
    check("a name of its own beside the star import, also in a module below",
          (compared({"hf/__init__.py": star + "\nx = 1\n"}, shown | {
              "hf/a.py": "def h():\n    pass\n"})),
          [("OBJECT_REMOVED", "hf.x")])
    check("a star import griffe can follow is the names it brings",
          sorted(compared({**shown, "hf/hf.py": "def f():\n    pass\n"},
                          {**shown, "hf/hf.py": "def g():\n    pass\n"})),
          [("OBJECT_REMOVED", "hf.f"), ("OBJECT_REMOVED", "hf.hf.f")])
    two = "def f(): ...\ndef g(): ...\n"
    check("its __all__ says which names are public and cannot be read, so "
          "it is no __all__: a name that begins with an underscore is "
          "private, and no other",
          compared({**stub, "hf/__init__.pyi": two + "def _h(): ...\n"},
                   {**stub, "hf/__init__.pyi": "def g(): ...\n"}),
          [("OBJECT_REMOVED", "hf.f")])
    check("the same of a package in folders that are none (snowflake)",
          compared({"ns/in/hf/__init__.py": star,
                    "ns/in/hf/__init__.pyi": two},
                   {"ns/in/hf/__init__.py": star,
                    "ns/in/hf/__init__.pyi": "def g(): ...\n"}, ("ns",)),
          [("OBJECT_REMOVED", "ns.in.hf.f")])
    check("and how it is written may change",
          compared(stub, {**stub, "hf/__init__.py": star.replace(
              "__all__ = hf.__all__", "__all__ = [*hf.__all__]")}), [])
    more = "more = ['x']\n"
    check("one with a name in it, alone or beside what cannot be read, is "
          "read as before: what it leaves out is private",
          [compared({"hf/__init__.py": line + two}, {"hf/__init__.py": line})
           for line in ("__all__ = ['f']\n",
                        more + "__all__ = ['f', *more]\n")],
          [[("OBJECT_REMOVED", "hf.f")]] * 2)
    check("and so is one of a module below",
          compared({"hf/__init__.py": "", "hf/a.py": more + "__all__ = more\n"
                    + two}, {"hf/__init__.py": "", "hf/a.py": more
                             + "__all__ = more\n"}), [])
    check("an empty module is not meant: nothing broke where nothing was",
          compared({"hf/__init__.py": ""}, {"hf/__init__.py": "x = 1\n"}), [])

    print("   ... and a stub file that gives a function in several ways")
    ways = ("from typing import overload\n@overload\n"
            "def f(a: int) -> int: ...\n@overload\ndef f(a: str) -> str: ...\n")
    tool = {"hf/tool.py": "def run(): ...\n"}
    brings = {"hf/__init__.py": "from ._c import f as f\n",
              "hf/__init__.pyi": ways}
    check("cbor2 6, where the module has the function from a compiled one: "
          "what it still has is not said to be gone, and what is gone is",
          (compared({**tool, "hf/__init__.py": "def f(a): ...\n"
                     "def g(a): ...\n"}, {**tool, **brings}),
           compared({**tool, **brings}, {"hf/tool.py": "", **brings})),
          ([("OBJECT_REMOVED", "hf.g")], [("OBJECT_REMOVED", "hf.tool.run")]))
    two_modules = {"aa/__init__.py": "from bb import f as f\n",
                   "bb/__init__.py": "def f(a): ...\n"}
    check("attrs, where it has the function from a module loaded after it: "
          "the same, with what its stub file says and what is below it",
          sorted(compared({**two_modules, "aa/more.py": "def g(): ...\n",
                           "aa/__init__.pyi": ways + "def h(): ...\n"},
                          {**two_modules, "aa/more.py": "",
                           "aa/__init__.pyi": ways}, ("aa", "bb"))),
          [("OBJECT_REMOVED", "aa.h"), ("OBJECT_REMOVED", "aa.more.g")])
    once = "def f(a: int | str) -> int | str: ...\n"

    def inside(text, more=""):
        return ("from typing import overload\nclass A:\n    x: int\n"
                + "".join(f"    {line}\n" for line in
                          text.replace("from typing import overload\n", "")
                          .splitlines()) + more)

    below = "class B(A):\n    y: int\n"
    check("a function given in one way before, and in several since, is not "
          "gone: in a module that is a stub file, in one that has a stub "
          "file, in a class and in a class made from it",
          [compared({"hf/__init__.py": "", place: old},
                    {"hf/__init__.py": "", place: new})
           for place in ("hf/c.pyi", "hf/__init__.pyi")
           for old, new in ((once, ways),
                            (inside(once, below), inside(ways, below)))],
          [[]] * 4)
    check("a class that lost its base lost what it had from it, in "
          "whichever way the base still gives it",
          [sorted(compared({"hf/__init__.py": "", "hf/c.pyi":
                            inside(once, below)},
                           {"hf/__init__.py": "", "hf/c.pyi":
                            inside(new, below.replace("(A)", ""))}))
           for new in (once, ways)],
          [[("CLASS_REMOVED_BASE", "hf.c.B"), ("OBJECT_REMOVED", "hf.c.B.f"),
            ("OBJECT_REMOVED", "hf.c.B.x")]] * 2)
    here = griffe.Module("m")
    here.overloads["f"]         # as griffe asks, for every function it reads
    gone = types.SimpleNamespace(kind=griffe.BreakageKind.OBJECT_REMOVED,
                                 obj=types.SimpleNamespace(path="m.f"))
    check("an entry that holds no way is none",
          (list(here.overloads), ax.still_given(gone, {"m": here})),
          (["f"], False))
    check("it is gone when it is given in no way",
          [compared({"hf/__init__.py": "", place: old},
                    {"hf/__init__.py": "", place: new})
           for place in ("hf/c.pyi", "hf/__init__.pyi")
           for old, new in ((once, ways.replace("f(", "g(")),
                            (inside(once, below),
                             inside(ways.replace("f(", "g("), below)))],
          [[("OBJECT_REMOVED", at)] for at in (
              "hf.c.f", "hf.c.A.f", "hf.f", "hf.A.f")])

    print("   ... and a package of two modules")
    both = ("aa", "bb")
    star = {"aa/__init__.py": "", "aa/v.py": "from bb.v import *\n",
            "bb/__init__.py": ""}
    check("attrs: a star import from the module loaded after it is followed, "
          "so what is gone there is gone here, too",
          sorted(compared({**star, "bb/v.py": two},
                          {**star, "bb/v.py": "def f(): ...\n"}, both)),
          [("OBJECT_REMOVED", "aa.v.g"), ("OBJECT_REMOVED", "bb.v.g")])
    look = griffe.GriffeLoader.expand_wildcards

    def raises(self, obj, **kwargs):
        look(self, obj, **kwargs)
        if len(self.modules_collection.members) == 2 and obj.name == "aa":
            raise ValueError("a star it cannot follow")

    griffe.GriffeLoader.expand_wildcards = raises
    try:
        check("griffe raises there: what it had by then is compared",
              sorted(compared({**star, "bb/v.py": two}, {**star, "bb/v.py":
                                                         ""}, both)),
              [("OBJECT_REMOVED", f"{m}.v.{x}") for m in both for x in "fg"])
    finally:
        griffe.GriffeLoader.expand_wildcards = look
    load = griffe.GriffeLoader.load

    def half(self, module, *args, **kwargs):
        load(self, module, *args, **kwargs)
        if module == "aa":
            raise ValueError("half way")

    griffe.GriffeLoader.load = half
    try:
        got = [compared({"aa/__init__.py": two, "bb/__init__.py": two},
                        {"aa/__init__.py": "", "bb/__init__.py": ""}, names)
               for names in (both, ("aa",))]
    finally:
        griffe.GriffeLoader.load = load
    check("griffe raises half way through one: nothing is said of it, and "
          "the other is compared; no other, and there is no result",
          (sorted(got[0]), got[1]),
          ([("OBJECT_REMOVED", "bb.f"), ("OBJECT_REMOVED", "bb.g")],
           "RuntimeError: griffe could not load any of ['aa'] in both "
           "versions"))


# ---------------------------------------------------- 7. a chain, all through

KEEP = "def keep():\n    return 1\n"


def tiny(version, inside, extra=(), body=""):
    """One release of `tiny`: its package in the archive's folder
    `inside`. The archive has documentation and benchmarks beside it,
    whose functions change with every release. Every archive has
    _build.py, which is not installed, and every wheel _version.py,
    which is written when it is built."""
    names = {f"f{n}": f"def f{n}():\n    return {n}\n" for n in extra}
    code = KEEP + body + "".join(names.values())
    where = f"{inside}/tiny" if inside else "tiny"
    return ({f"{where}/__init__.py": code, f"{where}/_build.py": "B = 1\n",
             f"{where}/more.py": "M = 1\n",
             "docs/conf.py": f"def doc{version[0]}{version[2]}(): ...\n",
             "bench/__init__.py":
             f"def bench{version[0]}{version[2]}(): ...\n"},
            {"tiny/__init__.py": code, "tiny/_version.py": "V = 1\n",
             "tiny/more.py": "M = 1\n"})


# Up to 1.2 the package is at the top, with bench/ beside it; from 2.0 it
# is in python/, and by the folders' names bench/ alone would be read.
# 1.1, 2.0 and 2.2 lose a function each.
CHAIN = {"1.0": tiny("1.0", "", (1, 2, 3)), "1.1": tiny("1.1", "", (2, 3)),
         "1.2": tiny("1.2", "", (2, 3)), "2.0": tiny("2.0", "python", (3,)),
         "2.1": tiny("2.1", "python", (3,)), "2.2": tiny("2.2", "python"),
         "3.0": tiny("3.0", ""), "3.1": tiny("3.1", "", (), "X = 1\n")}
HELD = {"1.0": "no_baseline", "1.1": "analysed", "1.2": "analysed_clean"}


def analysed(releases, last_n=6, held=None, lost=(), once=None):
    """One package's analysis. The file named `once` comes the first time
    it is asked for and no more."""
    server = Server("tiny", releases, lost)
    get = server.get

    def as_said(url):
        if once and server.asked.count(once):
            server.lost = {once}
        return get(url)

    server.get = as_said
    given = None if held is None else {
        "statuses": held, "as_of": "2026-10-03", "new_only": False}
    with tempfile.TemporaryDirectory() as tmp, server.stands_in():
        rows, fails, _, rels, _, left = ri.process_package(
            "tiny", 1, last_n, 60, pathlib.Path(tmp) / "sdists", given)
    return {"releases": [(r["version"], r["status"], r["version_from"])
                         for r in rels],
            "rows": [(r["version_to"], r["kind"], r["symbol"]) for r in rows],
            "places": sorted({r["explanation"].split(":")[0] for r in rows}),
            "failures": [(f["stage"], f["detail"], f["message"])
                         for f in fails],
            "left": sorted((x["version"], x["reason"]) for x in left),
            "asked": server.asked}


ALL = [("1.0", "no_baseline", ""), ("1.1", "analysed", "1.0"),
       ("1.2", "analysed_clean", "1.1"), ("2.0", "analysed", "1.2"),
       ("2.1", "analysed_clean", "2.0"), ("2.2", "analysed", "2.1"),
       ("3.0", "analysed_clean", "2.2"), ("3.1", "analysed_clean", "3.0")]
GONE = [("1.1", "OBJECT_REMOVED", "tiny.f1"),
        ("2.0", "OBJECT_REMOVED", "tiny.f2"),
        ("2.2", "OBJECT_REMOVED", "tiny.f3")]


def case_chain():
    print("\n7. A CHAIN WHOSE LAYOUT CHANGES HALF WAY")
    got = analysed(CHAIN, last_n=8)
    check("every pair is compared by the package, across both changes, and "
          "nothing is said of _build.py and _version.py, which one of the "
          "two files of a release lacks",
          (got["releases"], got["rows"], got["failures"]), (ALL, GONE, []))
    check("a row says where it was found: in the source archive before the "
          "change, in the wheel at it and after",
          got["places"],
          ["data/sdists/tiny/1.0/tiny-1.0/tiny/__init__.py",
           "data/sdists/tiny/1.2/tiny-1.2-py3-none-any/tiny/__init__.py",
           "data/sdists/tiny/2.1/tiny-2.1-py3-none-any/tiny/__init__.py"])
    held = {**HELD, "2.0": "analysed", "2.1": "analysed_clean",
            "2.2": "analysed", "3.0": "analysed_clean",
            "3.1": "analysed_clean"}
    for window in (2, 3, 4, 5):
        got = analysed(CHAIN, last_n=window, held=held)
        check(f"the same in windows of {window}, where a change can fall "
              "between two windows",
              (got["releases"], got["rows"], got["failures"], got["left"]),
              (ALL, GONE, [], []))

    print("   ... when a file does not come")
    w = "tiny-{}-py3-none-any.whl".format
    lost = "NotReached: ConnectError: no route to host"
    lost = lost.split(": ", 1)[1]
    got = analysed(CHAIN, held=HELD, lost=[w("2.1")])
    check("the wheel of a new release: it and every one after it wait, as "
          "for a source archive",
          (got["releases"], got["failures"]),
          (ALL[:4], [("download", "2.1", lost
                      + "; 4 new release(s) wait for the next run")]))
    # Windows of three: 1.0 to 1.2, then 2.0 to 2.2, which are read from
    # their wheels, so the kept 1.2 is wanted from its own.
    got = analysed(CHAIN, last_n=3, held=HELD, once=w("1.2"))
    check("the wheel of the release kept from the window before, wanted "
          "beside one that is read from its wheel: what it was compared "
          "with stands, and the new ones wait",
          (got["releases"], got["failures"], got["asked"].count(w("1.2"))),
          (ALL[:3], [("download", "1.2", lost
                      + "; 5 new release(s) wait for the next run")], 2))
    got = analysed(CHAIN, last_n=3, held={**HELD, "2.0": "analysed",
                                          "2.1": "analysed_clean",
                                          "2.2": "analysed"}, once=w("1.2"))
    check("the same before a held release: that one has nothing to be "
          "compared with and is left, and the chain goes on from it",
          (got["releases"], got["rows"], got["left"]),
          ([*ALL[:3], *ALL[4:]], [GONE[0], GONE[2]],
           [("2.0", "no_predecessor")]))
    got = analysed(CHAIN, held={**HELD, "2.0": "analysed",
                                "2.1": "analysed_clean"},
                   lost=[w("2.0")])
    check("the wheel of a held release: it is left as it is held, so is the "
          "one after it, and the chain goes on",
          (got["releases"], got["left"]),
          ([*ALL[:3], *ALL[5:]],
           [("2.0", "download_failed"), ("2.1", "no_predecessor")]))
    alone = ("one of the two has no wheel, and the source archive of the "
             "other does not hold what pip installs")
    bare = {**CHAIN, "2.1": (tiny("2.1", "", (3,))[0], None)}
    failed = [("griffe", "2.0 -> 2.1", alone), ("griffe", "2.1 -> 2.2", alone)]
    got = analysed(bare, last_n=8)
    check("a release without a wheel between two that are read from theirs: "
          "its archive has the package, and is not held against a wheel. "
          "The two pairs fail and say why, and the others are compared",
          (got["releases"], got["rows"], got["failures"]),
          ([*ALL[:4], ("2.1", "analysis_failed", ""),
            ("2.2", "analysis_failed", ""), *ALL[6:]], GONE[:2], failed))
    got = analysed(bare, held={**HELD, "2.0": "analysed",
                               "2.1": "analysed_clean", "2.2": "analysed"})
    check("the same two held: they stay as they are held",
          (got["releases"], got["failures"], got["left"]),
          ([*ALL[:4], *ALL[6:]], failed, [("2.1", "griffe"),
                                          ("2.2", "griffe")]))
    nothing = {**CHAIN, "3.1": (CHAIN["3.1"][0], [])}
    got = analysed(nothing, last_n=2)
    check("the newest release of a window installs no module: nothing of "
          "the window is compared, and the row says so",
          (got["releases"], got["failures"]),
          ([("3.0", "analysis_failed", ""), ("3.1", "analysis_failed", "")],
           [("resolve_module", "3.1", "pip installs no Python module of this "
             "release that can be imported")]))
    got = analysed({"1.0": ({"docs/conf.py": ""}, []),
                    "1.1": ({"docs/conf.py": ""}, []),
                    "1.2": CHAIN["1.2"]}, last_n=3)
    check("two older ones do, and a third that has it: the pairs fail, the "
          "package does not",
          (got["releases"], [f[:2] for f in got["failures"]]),
          ([("1.0", "no_baseline", ""), ("1.1", "analysis_failed", ""),
            ("1.2", "analysis_failed", "")],
           [("griffe", "1.0 -> 1.1"), ("griffe", "1.1 -> 1.2")]))
    got = analysed({"1.0": ({"docs/conf.py": ""}, []),
                    "1.1": ({"docs/conf.py": ""}, []),
                    "1.2": CHAIN["1.2"], "2.0": CHAIN["2.0"]},
                   last_n=4, lost=[w("1.2")])
    check("nor when nothing beside the two has one",
          (sorted(got["releases"]), sorted(f[:2] for f in got["failures"])),
          ([("1.0", "no_baseline", ""), ("1.1", "analysis_failed", ""),
            ("1.2", "analysis_failed", "")],
           [("download", "1.2"), ("griffe", "1.0 -> 1.1")]))


def main() -> None:
    case_choice()
    case_remote()
    case_installed()
    case_release()
    case_pairs()
    case_unseen()
    case_chain()
    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: " + "; ".join(failures))
        sys.exit(1)
    print("Every package is compared by what pip installs of it.")


if __name__ == "__main__":
    main()
