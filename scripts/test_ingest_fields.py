"""
Do the fields added on 26 Dec 2026 come out of the ingest as NOTES §43
says: where a moved parameter stood and stands, where a removed name
went, the parameter lists of a changed function, and the version each
release was compared with? And does the loader read them out of the
run's files as the table is to hold them?

    python scripts/test_ingest_fields.py

No network, no database, a few seconds. A package of four small versions
is written to a temp folder and goes through the real differ
(api_extract.diff_series), the real per-package function of the runner
(run_ingest.process_package, with the list of releases and the download
replaced by the temp folder), the runner's own writing of its files, and
the loader's own reading of them (ml/db.py), up to the rows it would
send. What the loader then sends is in scripts/test_db_loader.py.

The package, pkg. Version 2.0 changes, against 1.0:

  core.Client.__init__   port and timeout change places
  core.helper            b and c change places
  core.swap              first and second change places
  core.Base.send         timeout becomes keyword-only, and a required
                         keyword-only parameter verify is added
  core.only_added        a required parameter b is added
  core.spread            the default of flag changes, beside *args and
                         **extra
  core.ponly             b becomes positional-only
  core.quoted            a default that is a string changes
  api.relay              in 1.0 another name for core._relay_impl(a), in
                         2.0 a function of its own with a required b
  core.LIMIT             now declared in settings
  core.gone              now declared in sub.tools, and sub imports it
  legacy                 the module is now sub.legacy
  core.Old.create_time   the method is gone, and another class, Fresh,
                         has a method of that name
  a.twin, b.twin         both gone; c declares a twin
  core.split             gone; x and y each declare a split
  core.fixture_helper    gone; only the package's tests declare one
  core.maker             a function, gone; other declares a CLASS maker
  core.solo              gone; a second top-level package that 2.0
                         brings, pkg_async, declares a solo
  core.tucked            now declared in _internal, a private module
  core.shown             now declared in _shown, a private module, and
                         pkg exports it (from ._shown import shown, and
                         in __all__)
  stay                   pkg no longer re-exports it; core still has it

Version 3.0 changes nothing in the API. Version 4.0 drops helper's b.

What is expected:

  the rows     the 26 rows of the first pair, by symbol, kind and
               parameter, and the one row of the last.
  positions    griffe's index, before and after: the first parameter is
               0 and self is counted. swap: 0 and 1. helper: b 1 to 2, c
               2 to 1. Client.__init__: port 2 to 3, timeout 3 to 2. No
               other row has a position.
  moved_to     LIMIT, gone and legacy are named where they are now.
               Nothing is said of the method (a member of a class), of
               the twins (two of the name before), of split (two after),
               of fixture_helper (only under tests), of maker (another
               kind), of solo (the one there is now is under another
               top-level module), of tucked and shown (the place is a
               private path, which nobody is to be sent to, exported or
               not), or of stay (a re-export; the object did not move).
               No row of another kind has one.
  the same     (NOTES §48) beside each of the three: is it declared
  text         there word for word as it was, in more than one line?
               gone and legacy are, LIMIT is one line. A package of its
               own, kin, has thirteen more: see case_same_text.
  the lists    one per function that has a PARAMETER_* row, nine in the
               first pair, however many of its parameters changed, each
               the whole signature before and after: name, kind (griffe's
               five names) and default (source text, None without one,
               None for *args and **extra). A function with only an
               added parameter has its old list from the old version, an
               alias followed. No list for a function that was removed.
               The chain's lists are filed per pair: none for the clean
               pair, one for the last. The rows are the same with and
               without the lists being asked for.
  the runner   every compared release names the version it was compared
               with, the clean one too; the first, which has no
               baseline, names none. The lists come back as JSON text,
               with their pair. The files it writes have the pipeline's
               headers.
  the loader   reads those files back: positions as whole numbers, 0
               among them; the two kinds of a parameter that changed
               kind, out of griffe's message; export_paths as a list;
               moved_to not at all while LOAD_MOVED_TO is False, and
               only where the text there is the same when it is True.
               Each release's version_from: from changes.csv where it
               has rows, from releases.csv where it is clean, none
               where it was not compared. The lists to send: the ten,
               each a JSON list.
  the guards   each one alone, on stand-in objects: a position is read
               only off PARAMETER_MOVED and only from griffe's words; a
               move is said only of a removal; a parameter without a
               kind, or an object without parameters, gives no list; a
               pair whose old function cannot be found gives none; in
               the loader, positions only on PARAMETER_MOVED, kinds only
               on PARAMETER_CHANGED_KIND and only griffe's five, a
               moved_to only on OBJECT_REMOVED and only beside a True,
               and a file from before these columns gives none of the
               keys and no error.
  a long       (NOTES §44) a chain of six versions of a package with a
  chain        dataclass: while it is compared, the two versions of the
               pair in hand are in memory and no earlier one, at every
               pair, and none when it is done. griffe 2.3.0 remembers
               every dataclass it was asked about for the life of the
               process, and with the class its whole version; the chain
               empties what griffe remembers each time it drops a
               version.
"""

import contextlib
import gc
import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import types

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import ml.db as db  # noqa: E402
import ml.ingest.api_extract as ax  # noqa: E402
import ml.ingest.run_ingest as ri  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


# ---------------------------------------------------------------- the package

CORE_1 = '''\
LIMIT = 10


class Base:
    def send(self, data, timeout=5, *, retries=3):
        return data


class Client(Base):
    def __init__(self, host, port=80, timeout=5):
        self.host = host


class Old:
    def create_time(self):
        return 0

    def keep(self):
        return 1


def helper(a, b=1, c=2):
    return a


def swap(first, second):
    return first


def only_added(a):
    return a


def spread(a, *args, flag=False, **extra):
    return a


def ponly(a, /, b):
    return a


def quoted(sep=", "):
    return sep


def _relay_impl(a):
    return a


def gone(x):
    return x


def split(x):
    return x


def fixture_helper():
    return 1


def maker():
    return 1


def solo():
    return 1


def tucked(a):
    return a


def shown(a):
    return a


def stay():
    return 1
'''

CORE_2 = '''\
class Base:
    def send(self, data, *, timeout=5, retries=3, verify):
        return data


class Client(Base):
    def __init__(self, host, timeout=5, port=80):
        self.host = host


class Old:
    def keep(self):
        return 1


class Fresh:
    def create_time(self):
        return 0


def helper(a, c=2, b=1):
    return a


def swap(second, first):
    return first


def only_added(a, b):
    return a


def spread(a, *args, flag=True, **extra):
    return a


def ponly(a, b, /):
    return a


def quoted(sep=" -> "):
    return sep


def _relay_impl(a):
    return a


def stay():
    return 1
'''

FUNCTION = "def {name}({args}):\n    return {value}\n"

VERSION_1 = {
    "__init__.py": 'from .core import helper, stay\n\n'
                   '__all__ = ["helper", "stay"]\n',
    "core.py": CORE_1,
    # The function behind relay is private on purpose. The differ walks
    # each object once, by its old path: were relay another name for a
    # PUBLIC function of core, it would be compared only if api happened
    # to be walked before core.
    "api.py": 'from .core import _relay_impl as relay\n\n'
              '__all__ = ["relay"]\n',
    "a.py": FUNCTION.format(name="twin", args="", value=1),
    "b.py": FUNCTION.format(name="twin", args="", value=2),
    "legacy.py": FUNCTION.format(name="old_api", args="", value=1),
}

VERSION_2 = {
    "__init__.py": 'from ._shown import shown\nfrom .core import helper\n\n'
                   '__all__ = ["helper", "shown"]\n',
    "core.py": CORE_2,
    "api.py": FUNCTION.format(name="relay", args="a, b", value="a")
              + '\n\n__all__ = ["relay"]\n',
    "a.py": "X = 1\n",
    "b.py": "Y = 1\n",
    "c.py": FUNCTION.format(name="twin", args="", value=3),
    "x.py": FUNCTION.format(name="split", args="x", value="x"),
    "y.py": FUNCTION.format(name="split", args="x", value="x"),
    "other.py": "class maker:\n    pass\n",
    "settings.py": "LIMIT = 10\n",
    "_internal.py": FUNCTION.format(name="tucked", args="a", value="a"),
    "_shown.py": FUNCTION.format(name="shown", args="a", value="a"),
    "tests/__init__.py": "",
    "tests/util.py": FUNCTION.format(name="fixture_helper", args="",
                                     value=1),
    "sub/__init__.py": "from .tools import gone\n",
    "sub/tools.py": FUNCTION.format(name="gone", args="x", value="x"),
    "sub/legacy.py": FUNCTION.format(name="old_api", args="", value=1),
    # A second top-level package, beside pkg, from 2.0 on.
    "../pkg_async/__init__.py": "",
    "../pkg_async/core.py": FUNCTION.format(name="solo", args="", value=1),
}

# 3.0: the same API, one function body changed. 4.0: helper loses b.
VERSION_3 = {**VERSION_2,
             "core.py": CORE_2.replace("def stay():\n    return 1\n",
                                       "def stay():\n    return 2\n")}
VERSION_4 = {**VERSION_3,
             "core.py": VERSION_3["core.py"].replace(
                 "def helper(a, c=2, b=1):", "def helper(a, c=2):")}

VERSIONS = {"1.0": VERSION_1, "2.0": VERSION_2, "3.0": VERSION_3,
            "4.0": VERSION_4}


def write_version(root: pathlib.Path, files: dict) -> pathlib.Path:
    """One version's source under root/pkg, as an unpacked sdist has it."""
    for name, text in files.items():
        path = root / "pkg" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


# ------------------------------------------------------- what is expected

MOVED, KIND, DEFAULT = ("PARAMETER_MOVED", "PARAMETER_CHANGED_KIND",
                        "PARAMETER_CHANGED_DEFAULT")
ADDED, REMOVED_P, GONE = ("PARAMETER_ADDED_REQUIRED", "PARAMETER_REMOVED",
                          "OBJECT_REMOVED")

# (symbol, kind, parameter) of every row of 1.0 -> 2.0.
ROWS_FIRST_PAIR = sorted([
    ("pkg.core.Client.__init__", MOVED, "port"),
    ("pkg.core.Client.__init__", MOVED, "timeout"),
    ("pkg.core.helper", MOVED, "b"),
    ("pkg.core.helper", MOVED, "c"),
    ("pkg.core.swap", MOVED, "first"),
    ("pkg.core.swap", MOVED, "second"),
    ("pkg.core.Base.send", KIND, "timeout"),
    ("pkg.core.Base.send", ADDED, "verify"),
    ("pkg.core.only_added", ADDED, "b"),
    ("pkg.core.spread", DEFAULT, "flag"),
    ("pkg.core.ponly", KIND, "b"),
    ("pkg.core.quoted", DEFAULT, "sep"),
    ("pkg.api.relay", ADDED, "b"),
    ("pkg.core.LIMIT", GONE, ""),
    ("pkg.core.gone", GONE, ""),
    ("pkg.legacy", GONE, ""),
    ("pkg.core.Old.create_time", GONE, ""),
    ("pkg.a.twin", GONE, ""),
    ("pkg.b.twin", GONE, ""),
    ("pkg.core.split", GONE, ""),
    ("pkg.core.fixture_helper", GONE, ""),
    ("pkg.core.maker", GONE, ""),
    ("pkg.core.solo", GONE, ""),
    ("pkg.core.tucked", GONE, ""),
    ("pkg.core.shown", GONE, ""),
    ("pkg.stay", GONE, ""),
    # 26 rows. Client inherits send from Base, and the differ folds what
    # a subclass inherits into the row of the class that defines it
    # (NOTES §10.2), so send has its two rows once, above, and Client has
    # none for it.
])

POSITIONS = {
    ("pkg.core.swap", "first"): (0, 1),
    ("pkg.core.swap", "second"): (1, 0),
    ("pkg.core.helper", "b"): (1, 2),
    ("pkg.core.helper", "c"): (2, 1),
    ("pkg.core.Client.__init__", "port"): (2, 3),
    ("pkg.core.Client.__init__", "timeout"): (3, 2),
}

MOVED_TO = {
    "pkg.core.LIMIT": "pkg.settings.LIMIT",
    "pkg.core.gone": "pkg.sub.tools.gone",
    "pkg.legacy": "pkg.sub.legacy",
    "pkg.core.Old.create_time": "",
    "pkg.a.twin": "",
    "pkg.b.twin": "",
    "pkg.core.split": "",
    "pkg.core.fixture_helper": "",
    "pkg.core.maker": "",
    "pkg.core.solo": "",
    "pkg.core.tucked": "",
    "pkg.core.shown": "",
    "pkg.stay": "",
}
# moved_to_same_text of the same rows. LIMIT = 10 is one line, which can
# stand in two modules by chance; gone, and the module legacy, are two
# lines and the same. Nothing where no place is named.
SAME_TEXT = {**{symbol: "" for symbol in MOVED_TO},
             "pkg.core.LIMIT": False, "pkg.core.gone": True,
             "pkg.legacy": True}
# So the loader sends two of the three.
SENT_TO = {symbol: MOVED_TO[symbol] if same is True else None
           for symbol, same in SAME_TEXT.items()}

POS, KW, VAR_POS, VAR_KW, POS_ONLY = (
    "positional or keyword", "keyword-only", "variadic positional",
    "variadic keyword", "positional-only")


def par(name, kind=POS, default=None):
    return {"name": name, "kind": kind, "default": default}


# symbol -> (the parameters before, the parameters after), 1.0 -> 2.0.
LISTS = {
    "pkg.core.Base.send": (
        [par("self"), par("data"), par("timeout", POS, "5"),
         par("retries", KW, "3")],
        [par("self"), par("data"), par("timeout", KW, "5"),
         par("retries", KW, "3"), par("verify", KW)]),
    "pkg.core.Client.__init__": (
        [par("self"), par("host"), par("port", POS, "80"),
         par("timeout", POS, "5")],
        [par("self"), par("host"), par("timeout", POS, "5"),
         par("port", POS, "80")]),
    "pkg.core.helper": (
        [par("a"), par("b", POS, "1"), par("c", POS, "2")],
        [par("a"), par("c", POS, "2"), par("b", POS, "1")]),
    "pkg.core.swap": ([par("first"), par("second")],
                      [par("second"), par("first")]),
    "pkg.core.only_added": ([par("a")], [par("a"), par("b")]),
    "pkg.core.spread": (
        [par("a"), par("args", VAR_POS), par("flag", KW, "False"),
         par("extra", VAR_KW)],
        [par("a"), par("args", VAR_POS), par("flag", KW, "True"),
         par("extra", VAR_KW)]),
    "pkg.core.ponly": ([par("a", POS_ONLY), par("b")],
                       [par("a", POS_ONLY), par("b", POS_ONLY)]),
    "pkg.core.quoted": ([par("sep", POS, "', '")],
                        [par("sep", POS, "' -> '")]),
    "pkg.api.relay": ([par("a")], [par("a"), par("b")]),
}
LIST_LAST_PAIR = {
    "pkg.core.helper": (
        [par("a"), par("c", POS, "2"), par("b", POS, "1")],
        [par("a"), par("c", POS, "2")]),
}


# ------------------------------------------------------------------ cases

def by_key(rows):
    return {(r["symbol"], r["sub_target"]): r for r in rows}


def case_rows(pairs):
    print("\n1. THE ROWS")
    check("three pairs, oldest first",
          [(vf, vt) for vf, vt, _ in pairs],
          [("1.0", "2.0"), ("2.0", "3.0"), ("3.0", "4.0")])
    check("the first pair's rows, by symbol, kind and parameter",
          sorted((r["symbol"], r["kind"], r["sub_target"])
                 for r in pairs[0][2]), ROWS_FIRST_PAIR)
    check("the second pair changed nothing, and the last has the one "
          "removed parameter",
          ([(r["symbol"], r["kind"], r["sub_target"]) for r in pairs[1][2]],
           [(r["symbol"], r["kind"], r["sub_target"]) for r in pairs[2][2]]),
          ([], [("pkg.core.helper", REMOVED_P, "b")]))


def case_positions(rows, last):
    print("\n2. WHERE A MOVED PARAMETER STOOD, AND STANDS")
    got = {key: (r["old_position"], r["new_position"])
           for key, r in by_key(rows).items() if r["kind"] == MOVED}
    check("griffe's index before and after: the first parameter is 0, and "
          "self is counted", got, POSITIONS)
    check("no row of another kind has a position, in either pair",
          sorted({(r["old_position"], r["new_position"])
                  for r in rows + last if r["kind"] != MOVED}), [("", "")])


def case_moved(rows, last):
    print("\n3. WHERE A REMOVED NAME WENT")
    check("a function, a constant and a module are named where they are "
          "now; a method, a name there were two of, a name there are two "
          "of, one only the tests have, one of another kind, one that is "
          "now under another top-level module, two that are now in a "
          "private module (one of them exported) and a re-export are not",
          {r["symbol"]: r["moved_to"] for r in rows if r["kind"] == GONE},
          MOVED_TO)
    check("beside each place, whether the text there is the same and "
          "more than one line: yes for the function and the module, no "
          "for the constant, and nothing where no place is named",
          {r["symbol"]: r["moved_to_same_text"] for r in rows
           if r["kind"] == GONE}, SAME_TEXT)
    check("no row of another kind says where anything went",
          sorted({(r["moved_to"], r["moved_to_same_text"])
                  for r in rows + last if r["kind"] != GONE}), [("", "")])


def case_lists(lists, pairs):
    print("\n4. THE PARAMETER LISTS")
    first = lists.get(("1.0", "2.0"), [])
    check("one list per function with a changed parameter, nine of them, "
          "and none for a function that was removed",
          sorted(g["symbol"] for g in first), sorted(LISTS))
    check("each names its package",
          {g["package"] for g in first}, {"pkg"})
    got = {g["symbol"]: (g["old_parameters"], g["new_parameters"])
           for g in first}
    for symbol, want in LISTS.items():
        check(f"{symbol.removeprefix('pkg.')}: the whole signature, before "
              "and after", got.get(symbol), want)
    check("the lists are filed per pair: none for the pair that changed "
          "nothing, one for the last",
          ({pair: sorted(g["symbol"] for g in found)
            for pair, found in lists.items() if pair != ("1.0", "2.0")},
           [(g["old_parameters"], g["new_parameters"])
            for g in lists.get(("3.0", "4.0"), [])]),
          ({("2.0", "3.0"): [], ("3.0", "4.0"): ["pkg.core.helper"]},
           [LIST_LAST_PAIR["pkg.core.helper"]]))
    return pairs


def case_same_rows(pairs, plain):
    check("the rows are the same whether or not the lists are asked for",
          [(vf, vt, found) for vf, vt, found in plain],
          [(vf, vt, found) for vf, vt, found in pairs])


def case_runner(tmp):
    print("\n5. THE RUNNER: WHAT EACH RELEASE WAS COMPARED WITH, AND THE "
          "LISTS AS TEXT")
    releases = [{"version": v, "url": f"local:{v}",
                 "uploaded": f"2026-12-0{i + 1}T00:00:00"}
                for i, v in enumerate(VERSIONS)]

    def unpack(url, dest):
        # As download_and_extract does: under the folder it is given.
        dest = pathlib.Path(dest)
        return write_version(dest / f"pkg-{dest.name}", VERSIONS[dest.name])

    real = (ri.list_releases_with_meta, ri.download_and_extract)
    ri.list_releases_with_meta = lambda name, last_n: (
        releases, {"github_repo": None}, [])
    ri.download_and_extract = unpack
    cwd = pathlib.Path.cwd()
    try:
        rows, fails, meta, rels, sigs, _left = ri.process_package(
            "pkg", 3, 6, 60, tmp / "run" / "sdists")
    finally:
        ri.list_releases_with_meta, ri.download_and_extract = real
        # process_package puts the working directory back itself; this
        # keeps the rest of the test where it was if it ever did not.
        import os
        os.chdir(cwd)

    check("no failure", fails, [])
    check("every compared release names the version it was compared with, "
          "the clean one too; the first names none",
          [(r["version"], r["status"], r["n_changes"], r["version_from"])
           for r in rels],
          [("1.0", "no_baseline", "", ""),
           ("2.0", "analysed", len(ROWS_FIRST_PAIR), "1.0"),
           ("3.0", "analysed_clean", 0, "2.0"),
           ("4.0", "analysed", 1, "3.0")])
    check("the lists come back with their pair, ten in all",
          sorted((g["version_from"], g["version_to"], g["symbol"])
                 for g in sigs),
          sorted([("1.0", "2.0", s) for s in LISTS]
                 + [("3.0", "4.0", "pkg.core.helper")]))
    check("as JSON text that reads back as the same lists",
          {(g["version_to"], g["symbol"]):
           (json.loads(g["old_parameters"]), json.loads(g["new_parameters"]))
           for g in sigs},
          {**{("2.0", s): want for s, want in LISTS.items()},
           ("4.0", "pkg.core.helper"): LIST_LAST_PAIR["pkg.core.helper"]})
    check("its rows carry the four new columns with the values above",
          ({key: (r["old_position"], r["new_position"])
            for key, r in by_key([r for r in rows
                                  if r["version_to"] == "2.0"]).items()
            if r["kind"] == MOVED},
           {r["symbol"]: r["moved_to"] for r in rows if r["kind"] == GONE},
           {r["symbol"]: r["moved_to_same_text"] for r in rows
            if r["kind"] == GONE}),
          (POSITIONS, MOVED_TO, SAME_TEXT))

    out = tmp / "files"
    ri.append_rows(out / "changes.csv", rows, ri.CHANGE_COLS)
    ri.append_rows(out / "releases.csv", rels, ri.RELEASE_COLS)
    ri.append_rows(out / "signatures.csv", sigs, ri.SIGNATURE_COLS)
    check("the files it writes have the pipeline's headers: four columns "
          "more in changes.csv, one more in releases.csv, six in "
          "signatures.csv",
          [(out / name).read_text().splitlines()[0].split(",")[-n:]
           for name, n in (("changes.csv", 4), ("releases.csv", 1),
                           ("signatures.csv", 6))],
          [["old_position", "new_position", "moved_to",
            "moved_to_same_text"], ["version_from"],
           ["package", "version_from", "version_to", "symbol",
            "old_parameters", "new_parameters"]])
    return out


NEW_KEYS = ("export_paths", "old_position", "new_position", "old_kind",
            "new_kind", "moved_to")


def new_keys(detail: dict) -> dict:
    return {k: detail[k] for k in NEW_KEYS if k in detail}


def case_loader(out):
    print("\n6. THE LOADER READS THE RUN'S FILES BACK")
    (out / "usage.csv").write_text("symbol,user_count\n")
    saved = (db.CHANGES, db.USAGE, db.PACKAGES, db.RELEASES, db.SIGNATURES)
    db.CHANGES, db.USAGE, db.PACKAGES = (
        out / "changes.csv", out / "usage.csv", out / "packages.csv")
    db.RELEASES, db.SIGNATURES = out / "releases.csv", out / "signatures.csv"
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            changes, _usage, _packages = db.load_frames()
        releases, signatures = db.load_releases(), db.load_signatures()
    finally:
        (db.CHANGES, db.USAGE, db.PACKAGES, db.RELEASES,
         db.SIGNATURES) = saved

    first = changes[changes["version_to"] == "2.0"]
    detail = {(r.symbol, r.sub_target if isinstance(r.sub_target, str)
               else ""): db.detail_of(r)
              for r in first.itertuples(index=False)}
    check("positions come back as whole numbers, 0 among them",
          {key: (d.get("old_position"), d.get("new_position"))
           for key, d in detail.items() if "old_position" in d
           or "new_position" in d}, POSITIONS)
    check("and are whole numbers by type, not 2.0 and not text",
          {type(d[k]) for d in detail.values() for k in
           ("old_position", "new_position") if k in d}, {int})
    check("a parameter that changed kind carries both kinds, out of "
          "griffe's message",
          {key: (d.get("old_kind"), d.get("new_kind"))
           for key, d in detail.items() if "old_kind" in d or "new_kind" in d},
          {("pkg.core.Base.send", "timeout"): (POS, KW),
           ("pkg.core.ponly", "b"): (POS, POS_ONLY)})
    check("export_paths is a list, on the rows of the function pkg "
          "re-exports and on no other",
          {key: d["export_paths"] for key, d in detail.items()
           if "export_paths" in d},
          {("pkg.core.helper", "b"): ["pkg.helper"],
           ("pkg.core.helper", "c"): ["pkg.helper"]})
    check("moved_to is in no row's detail: LOAD_MOVED_TO is False",
          (db.LOAD_MOVED_TO,
           [key for key, d in detail.items() if "moved_to" in d]),
          (False, []))
    db.LOAD_MOVED_TO = True
    try:
        switched = {(r.symbol, r.kind): db.detail_of(r).get("moved_to")
                    for r in first.itertuples(index=False)
                    if r.kind == GONE or "moved_to" in db.detail_of(r)}
    finally:
        db.LOAD_MOVED_TO = False
    check("with the switch on, the two of the three places in the file "
          "whose text is the same, and no key on any other row",
          switched, {(s, GONE): to for s, to in SENT_TO.items()})
    check("the new keys of every row, and nothing else new",
          {key: new_keys(d) for key, d in detail.items() if new_keys(d)},
          {**{key: {"old_position": a, "new_position": b}
              for key, (a, b) in POSITIONS.items()
              if key[0] != "pkg.core.helper"},
           ("pkg.core.helper", "b"): {"export_paths": ["pkg.helper"],
                                      "old_position": 1, "new_position": 2},
           ("pkg.core.helper", "c"): {"export_paths": ["pkg.helper"],
                                      "old_position": 2, "new_position": 1},
           ("pkg.core.Base.send", "timeout"): {"old_kind": POS,
                                               "new_kind": KW},
           ("pkg.core.ponly", "b"): {"old_kind": POS,
                                     "new_kind": POS_ONLY}})

    known, unknown, _report = db.release_plan(changes, releases)
    check("each release's version_from: from changes.csv where it has "
          "rows, from releases.csv where it is clean, none where nothing "
          "was compared",
          (sorted((r["version"], r["analysis_status"], r["version_from"])
                  for r in known), unknown),
          ([("1.0", "no_baseline", None), ("2.0", "analysed", "1.0"),
            ("3.0", "analysed_clean", "2.0"), ("4.0", "analysed", "3.0")],
           []))
    old_file = releases.drop(columns=["version_from"])
    known, _unknown, _report = db.release_plan(changes, old_file)
    check("a releases.csv from before the column: the clean release names "
          "none, and nothing is guessed from its neighbours",
          sorted((r["version"], r["version_from"]) for r in known),
          [("1.0", None), ("2.0", "1.0"), ("3.0", None), ("4.0", "3.0")])
    two_runs = pd.concat([changes, changes[changes["version_to"] == "4.0"]
                          .assign(version_from="2.0")], ignore_index=True)
    check("a release whose rows name two older versions is given none",
          {r["version"]: r["version_from"]
           for r in db.release_rows(two_runs)},
          {"1.0": None, "2.0": "1.0", "3.0": None, "4.0": None})

    fake = {("pkg", v): i for i, v in enumerate(VERSIONS, 1)}
    kept = changes[~db.not_a_change(changes)]
    rows, _keys, _dropped = db.breakage_rows(kept, fake)
    srows, left = db.signature_rows(signatures, fake, rows)
    check("the lists to send: the ten, by release and function, each a "
          "JSON list, and none left out",
          (sorted((r["release_id"], r["symbol_path"]) for r in srows),
           {(r["release_id"], r["symbol_path"]):
            (json.loads(r["old_parameters"]), json.loads(r["new_parameters"]))
            for r in srows}, left),
          (sorted([(2, s) for s in LISTS] + [(4, "pkg.core.helper")]),
           {**{(2, s): want for s, want in LISTS.items()},
            (4, "pkg.core.helper"): LIST_LAST_PAIR["pkg.core.helper"]}, {}))
    return changes, signatures, fake, rows


def case_signature_rows(signatures, fake, rows):
    print("\n7. WHICH LISTS ARE SENT")
    no_rows = [r for r in rows if not (r["symbol_path"] == "pkg.core.swap")]
    srows, left = db.signature_rows(signatures, fake, no_rows)
    check("a list whose function has no PARAMETER_* row in this load is "
          "left out, and counted",
          (sorted(r["symbol_path"] for r in srows if r["release_id"] == 2),
           left),
          (sorted(s for s in LISTS if s != "pkg.core.swap"),
           {"no PARAMETER_* row": 1}))
    only_removals = [r for r in rows if r["kind"] == GONE]
    srows, left = db.signature_rows(signatures, fake, only_removals)
    check("a function that only has rows of another kind gets no list",
          (srows, left), ([], {"no PARAMETER_* row": 10}))
    fewer = {key: i for key, i in fake.items() if key != ("pkg", "4.0")}
    srows, left = db.signature_rows(signatures, fewer, rows)
    check("a list for a release that is not written is left out, and "
          "counted",
          (len(srows), left), (9, {"release not written": 1}))
    bad = signatures.copy()
    bad.loc[bad["symbol"] == "pkg.core.swap", "old_parameters"] = "{}"
    bad.loc[bad["symbol"] == "pkg.core.quoted", "new_parameters"] = "[1, 2"
    srows, left = db.signature_rows(bad, fake, rows)
    check("text that is not a JSON list (an object, a cut-off list) is "
          "not sent",
          (sorted(s for s in LISTS if s not in
                  {r["symbol_path"] for r in srows if r["release_id"] == 2}),
           left),
          (["pkg.core.quoted", "pkg.core.swap"], {"not a JSON list": 2}))
    twice = pd.concat([signatures, signatures], ignore_index=True)
    srows, left = db.signature_rows(twice, fake, rows)
    check("a list given twice is sent once",
          (len(srows), left), (10, {}))
    check("no signatures.csv: nothing to send, nothing left out",
          db.signature_rows(None, fake, rows), ([], {}))


def stand_in(kind, details="", obj=None, old_value=None):
    return types.SimpleNamespace(
        kind=types.SimpleNamespace(name=kind), details=details, obj=obj,
        old_value=old_value)


def thing(name, kind, path):
    return types.SimpleNamespace(name=name, path=path,
                                 kind=types.SimpleNamespace(value=kind))


def row_of(**cells):
    """One row as the loader gets it from a CSV: every cell text."""
    cells = {"kind": "", "explanation": "", "sub_target": "", **cells}
    return next(pd.DataFrame([cells]).itertuples(index=False))


def case_guards():
    print("\n8. THE GUARDS, EACH ALONE")
    words = "position: from 10 to 0 (-10)"
    check("a position is read only off PARAMETER_MOVED, and only from "
          "griffe's words",
          [ax.positions_of(stand_in(MOVED, words)),
           ax.positions_of(stand_in(REMOVED_P, words)),
           ax.positions_of(stand_in(MOVED, "")),
           ax.positions_of(stand_in(MOVED, None)),
           ax.positions_of(stand_in(MOVED, "moved from 1 to 2"))],
          [(10, 0), None, None, None, None])

    gone = thing("gone", "function", "pkg.core.gone")
    before = {("gone", "function"): ["pkg.core.gone"]}
    after = {("gone", "function"): ["pkg.sub.tools.gone"]}
    check("a move is said only of a removal, only when there was one of "
          "the name and it is the removed one, and only when there is one "
          "now, under the same top-level module",
          [ax.moved_to_of(stand_in(GONE, obj=gone), before, after),
           ax.moved_to_of(stand_in("ATTRIBUTE_CHANGED_VALUE", obj=gone),
                          before, after),
           ax.moved_to_of(stand_in(GONE, obj=gone),
                          {("gone", "function"): ["pkg.core.gone",
                                                  "pkg.other.gone"]}, after),
           ax.moved_to_of(stand_in(GONE, obj=gone),
                          {("gone", "function"): ["pkg.other.gone"]}, after),
           ax.moved_to_of(stand_in(GONE, obj=gone), {}, after),
           ax.moved_to_of(stand_in(GONE, obj=gone), before,
                          {("gone", "function"): ["pkg.x.gone",
                                                  "pkg.y.gone"]}),
           ax.moved_to_of(stand_in(GONE, obj=gone), before, {}),
           ax.moved_to_of(stand_in(GONE, obj=gone), before,
                          {("gone", "class"): ["pkg.sub.tools.gone"]}),
           ax.moved_to_of(stand_in(GONE, obj=gone), before,
                          {("gone", "function"): ["pkg_async.core.gone"]}),
           ax.moved_to_of(stand_in(GONE, obj=object()), before, after)],
          ["pkg.sub.tools.gone", "", "", "", "", "", "", "", "", ""])

    check("a private place is not named: a private module, a private "
          "package further up, a private name; a dunder module is not "
          "private, by the contract's rule; and a private place beside a "
          "public one makes two, so neither is named",
          [ax.moved_to_of(stand_in(GONE, obj=gone), before,
                          {("gone", "function"): places})
           for places in (["pkg._internal.gone"], ["pkg._vendor.tools.gone"],
                          ["pkg.__main__.gone"],
                          ["pkg._internal.gone", "pkg.sub.tools.gone"])]
          + [ax.moved_to_of(
              stand_in(GONE, obj=thing("_gone", "function",
                                       "pkg.core._gone")),
              {("_gone", "function"): ["pkg.core._gone"]},
              {("_gone", "function"): ["pkg.tools._gone"]})],
          ["", "", "pkg.__main__.gone", "", ""])

    def parameter(name, kind, default=None):
        return types.SimpleNamespace(
            name=name, default=default,
            kind=None if kind is None else types.SimpleNamespace(value=kind))

    def function(*parameters):
        return types.SimpleNamespace(parameters=list(parameters))

    check("a list is written whole or not at all: None for an object "
          "without parameters and for a parameter without a kind; *args "
          "and **kwargs have no default, whatever griffe gives them",
          [ax.parameter_list(object()),
           ax.parameter_list(function(parameter("a", POS),
                                      parameter("b", None))),
           ax.parameter_list(function(parameter("a", POS, "1"),
                                      parameter("args", VAR_POS, "()"),
                                      parameter("kw", VAR_KW, "{}")))],
          [None, None,
           [par("a", POS, "1"), par("args", VAR_POS), par("kw", VAR_KW)]])

    new = function(parameter("a", POS))
    new.path = "pkg.missing"
    check("a pair whose old function cannot be found, or cannot be read, "
          "gives no list",
          [ax.signature_pair(stand_in(ADDED, obj=new), {}),
           ax.signature_pair(stand_in(ADDED, obj=new),
                             {"pkg.missing": object()}),
           ax.signature_pair(stand_in(ADDED, obj=new),
                             {"pkg.missing": function(parameter("a", POS))})],
          [None, None, ([par("a")], [par("a")])])

    kind_words = "f(b): Parameter kind was changed: {} -> {}"
    check("the two kinds are read only where both are one of griffe's five",
          [db.kind_change(kind_words.format(POS, KW)),
           db.kind_change(kind_words.format(POS_ONLY, VAR_POS)),
           db.kind_change(kind_words.format(POS, "keyword only")),
           db.kind_change(kind_words.format("positional", KW)),
           db.kind_change("f(b): Parameter default was changed: 1 -> 2"),
           db.kind_change("")],
          [(POS, KW), (POS_ONLY, VAR_POS), None, None, None, None])

    check("in the loader: positions only on PARAMETER_MOVED and only when "
          "both are there; a cell read as 2.0 is 2; text that is no whole "
          "number gives none",
          [new_keys(db.detail_of(row_of(kind=MOVED, old_position="0",
                                        new_position="2.0"))),
           new_keys(db.detail_of(row_of(kind=REMOVED_P, old_position="0",
                                        new_position="2"))),
           new_keys(db.detail_of(row_of(kind=MOVED, old_position="1",
                                        new_position=""))),
           new_keys(db.detail_of(row_of(kind=MOVED, old_position="1.5",
                                        new_position="2"))),
           new_keys(db.detail_of(row_of(kind=MOVED, old_position="one",
                                        new_position="2")))],
          [{"old_position": 0, "new_position": 2}, {}, {}, {}, {}])
    message = "x.py:3: f(b): Parameter kind was changed: {} -> {}".format(
        POS, KW)
    check("kinds only on PARAMETER_CHANGED_KIND",
          [new_keys(db.detail_of(row_of(kind=KIND, explanation=message))),
           new_keys(db.detail_of(row_of(kind=MOVED, explanation=message)))],
          [{"old_kind": POS, "new_kind": KW}, {}])
    same = {"moved_to": "pkg.x.f", "moved_to_same_text": "True"}
    db.LOAD_MOVED_TO = True
    try:
        got = [new_keys(db.detail_of(row_of(**cells))) for cells in (
            {"kind": GONE, **same},
            {"kind": MOVED, **same, "old_position": "1",
             "new_position": "2"},
            {"kind": GONE, **same, "moved_to": ""},
            {"kind": GONE, **same, "moved_to_same_text": "False"},
            {"kind": GONE, **same, "moved_to_same_text": ""},
            {"kind": GONE, "moved_to": "pkg.x.f"})]
    finally:
        db.LOAD_MOVED_TO = False
    check("with the switch on, moved_to only on OBJECT_REMOVED, only when "
          "the file names a place, and only beside a True: not beside a "
          "False or an empty cell, and not from a file that lacks the "
          "column",
          got, [{"moved_to": "pkg.x.f"},
                {"old_position": 1, "new_position": 2}, {}, {}, {}, {}])
    check("export_paths: a list of the paths, none for an empty cell",
          [new_keys(db.detail_of(row_of(kind=GONE,
                                        export_paths="pkg.f;pkg.api.f"))),
           new_keys(db.detail_of(row_of(kind=GONE, export_paths="")))],
          [{"export_paths": ["pkg.f", "pkg.api.f"]}, {}])
    old_file = next(pd.DataFrame([{
        "kind": MOVED, "sub_target": "b",
        "explanation": "x.py:3: f(b): Positional parameter was moved"}])
        .itertuples(index=False))
    check("a row from a file made before these columns: none of the new "
          "keys, the earlier ones as they were, and no error",
          db.detail_of(old_file),
          {"griffe_message": "f(b): Positional parameter was moved",
           "griffe_kind": MOVED, "parameter": "b"})


DATACLASS = """from dataclasses import dataclass


@dataclass
class Point:
    x: int = 0
    y: int = {y}
"""


def case_long_chain(tmp):
    print("\n8. A LONG CHAIN LETS GO OF THE VERSIONS IT IS DONE WITH")
    chain = [(f"{n}.0", write_version(tmp / "chain" / f"{n}.0", {
        "__init__.py": "from pkg.shapes import Point\n",
        "shapes.py": DATACLASS.format(y=n)})) for n in range(1, 7)]

    def modules():
        """griffe's loaded modules that are alive in this process."""
        gc.collect()
        return sum(1 for o in gc.get_objects()
                   if type(o).__name__ == "Module"
                   and type(o).__module__.startswith("griffe"))

    def remembered():
        """What griffe's process-wide caches hold."""
        return sum(v.cache_info().currsize
                   for name, m in list(sys.modules.items())
                   if name == "griffe" or name.startswith("griffe.")
                   for v in list(vars(m).values())
                   if callable(getattr(v, "cache_info", None)))

    ax.drop_griffe_caches()
    before = modules()
    one = ax.load_all_modules(chain[0][1], ["pkg"])
    held_by_griffe = remembered()
    del one
    still = modules() - before
    ax.drop_griffe_caches()
    check("griffe remembers a loaded version's dataclass after the "
          "version is dropped, and with it the version's two modules; "
          "once what griffe remembers is emptied, they are gone",
          (held_by_griffe > 0, still, remembered(), modules() - before),
          (True, 2, 0, 0))

    alive, rows = [], []
    for _vf, _vt, found in ax.diff_series("pkg", chain):
        alive.append(modules() - before)
        rows.append([(r["symbol"], r["kind"]) for r in found])
    check("six versions, five pairs: at every pair the two versions in "
          "hand are in memory, four modules, and no earlier one",
          alive, [4, 4, 4, 4, 4])
    check("when the chain is done none is, and griffe remembers nothing",
          (modules() - before, remembered()), (0, 0))
    # griffe 2.2.0 and 2.3.0 also give a row for the attribute's value
    # (pkg.shapes.Point.y, ATTRIBUTE_CHANGED_VALUE); griffe 2.5.0 does
    # not. One reason more for the pin (NOTES §44); this test runs under
    # all three, so it asks for the row they share.
    check("and each pair gave the row for the default of the parameter "
          "the dataclass makes of its attribute",
          [("pkg.shapes.Point.__init__", "PARAMETER_CHANGED_DEFAULT") in found
           for found in rows], [True] * 5)


# `ordpkg`: a function with two overloads in a stub file. In 1.0 its
# body is in api.py. In 2.0 the body has moved to impl.py and api.py
# imports it back under the same name, so `ordpkg.api.run` is there as
# before: nothing a caller wrote breaks.
ORDER_STUB = ("from typing import overload\n\n\n"
              "@overload\ndef run(x: int) -> int: ...\n"
              "@overload\ndef run(x: str) -> str: ...\n")
ORDER_VERSIONS = {
    "1.0": {"__init__.py": "", "api.py": "def run(x):\n    return x\n",
            "api.pyi": ORDER_STUB,
            "impl.py": "def helper():\n    return 1\n"},
    "2.0": {"__init__.py": "",
            "api.py": "from ordpkg.impl import run_impl as run\n",
            "api.pyi": ORDER_STUB,
            "impl.py": "def helper():\n    return 1\n\n\n"
                       "def run_impl(x):\n    return x\n"},
}


def case_order(tmp):
    print("\n9. ONE PACKAGE'S FILES ARE READ IN ONE ORDER ON EVERY DISK")
    P = pathlib.Path
    found = [(("zeta",), P("p/zeta.py")), (("sub", "b"), P("p/sub/b.py")),
             (("mid",), P("p/mid.pyi")), (("sub",), P("p/sub/__init__.pyi")),
             (("alpha",), P("p/alpha.py")), (("sub", "a"), P("p/sub/a.pyi")),
             (("mid",), P("p/mid.py")), (("sub",), P("p/sub/__init__.py")),
             (("sub", "a"), P("p/sub/a.py")), (("Beta",), P("p/Beta.py")),
             (("mid",), P("p/mid/__init__.py"))]
    want = ["p/Beta.py", "p/alpha.py", "p/mid.py", "p/mid/__init__.py",
            "p/sub/__init__.py", "p/zeta.py", "p/mid.pyi",
            "p/sub/__init__.pyi", "p/sub/a.py", "p/sub/b.py", "p/sub/a.pyi"]
    check("the order: level by level, on each level the modules by name "
          "and after them the stub files by name; a module and a folder "
          "of one name by their paths",
          [path.as_posix() for _, path in ax.load_order(found)], want)
    check("whatever order they are listed in",
          [[path.as_posix() for _, path in ax.load_order(listed)]
           for listed in (found[::-1], sorted(found, key=str))],
          [want, want])

    # The disk's order, stood in for: griffe's finder walks the folder
    # with os.walk, and here os.walk lists every folder by name, or by
    # name backwards.
    paths = {}
    for label, files in ORDER_VERSIONS.items():
        root = tmp / "order" / label
        (root / "ordpkg").mkdir(parents=True)
        for name, body in files.items():
            (root / "ordpkg" / name).write_text(body)
        paths[label] = root
    real_walk = os.walk

    def walk_as(backwards):
        def walk(top, *args, **kw):
            for root, dirs, names in real_walk(top, *args, **kw):
                dirs.sort(reverse=backwards)
                names.sort(reverse=backwards)
                yield root, dirs, names
        return walk

    read, rows = {}, {}
    try:
        for disk, backwards in (("by name", False), ("backwards", True)):
            os.walk = walk_as(backwards)
            col = ax.load_all_modules(paths["2.0"], ["ordpkg"])
            read[disk] = [P(f).name for f in col["ordpkg"].lines_collection.keys()]
            rows[disk] = [
                [(r["symbol"], r["kind"]) for r in found_rows]
                for _vf, _vt, found_rows in ax.diff_series(
                    "ordpkg", [(v, paths[v]) for v in ("1.0", "2.0")])]
    finally:
        os.walk = real_walk
    check("the files of ordpkg 2.0 as griffe read them, on a disk that "
          "lists by name and on one that lists backwards: the package, "
          "its two modules by name, then the stub file",
          read, {disk: ["__init__.py", "api.py", "impl.py", "api.pyi"]
                 for disk in ("by name", "backwards")})
    check("a function whose body moves to another module and is imported "
          "back under its name, with overloads in a stub file: no row, "
          "on either disk. Read by name alone (api.py, api.pyi, impl.py) "
          "griffe 2.3.0 cannot follow the import when it joins the stub, "
          "leaves the stub in the module's place, and the function reads "
          "as removed",
          rows, {"by name": [[]], "backwards": [[]]})


# The package kin: thirteen names that are gone from one place and are in
# one other, each in another way. Of all thirteen the place is named; the
# text there is the same, in more than one line, for the five marked *.
#
#   kept      *  a function; spaces at the ends of its lines came with it
#   wrapped   *  a function with its decorator
#   shifted   *  a function that stands in a try: at the new place, so it
#                is indented there
#   TABLE     *  a constant over four lines
#   tool      *  a module
#   edited       a function whose last line changed
#   bare         a function that lost its decorator
#   Renewed      a class; another class has the name now
#   short        a function of one line, the same
#   ONE          a constant of one line, the same
#   note         a module in which one import line changed
#   licence      a module of three comment lines and nothing else
#   space        a folder whose __init__.py is empty: no text to compare
KEPT = 'def kept(a, b=1):\n    """Add them."""\n    return a + b\n'
WRAPPED = "@cache\ndef wrapped(n):\n    return n\n"
TABLE = 'TABLE = {\n    "a": 1,\n    "b": 2,\n}\n'
TOOL = "import abc\n\n\nclass Tool(abc.ABC):\n    size = 1\n"
LICENCE = "# Copyright the kin authors.\n#\n# Do what you like with it.\n"
KIN_1 = {
    "__init__.py": "",
    "old.py": "from functools import cache\n\n\n" + "\n\n".join([
        KEPT, WRAPPED, "def shifted(x):\n    return x\n", TABLE,
        "def edited(a):\n    return a\n",
        "@cache\ndef bare(x):\n    return x\n",
        "class Renewed:\n    size = 1\n",
        "def short(): return 1\n", "ONE = 10\n"]),
    "tool.py": TOOL,
    "note.py": "from kin.old import kept\n\nresult = kept(1)\n",
    "licence.py": LICENCE,
    "space/__init__.py": "",
    "space/inner.py": "def f():\n    return 1\n",
}
KIN_2 = {
    "__init__.py": "",
    "old.py": '"""What was here is in new.py."""\n',
    "new.py": "from functools import cache\n\n\n" + "\n\n".join([
        KEPT.replace("\n", "  \n"), WRAPPED,
        "try:\n    def shifted(x):\n        return x\nfinally:\n    pass\n",
        TABLE, "def edited(a):\n    return a + 0\n",
        "def bare(x):\n    return x\n",
        "class Renewed:\n    colour = 1\n",
        "def short(): return 1\n", "ONE = 10\n"]),
    "sub/__init__.py": "",
    "sub/tool.py": TOOL,
    "sub/note.py": "from kin.new import kept\n\nresult = kept(1)\n",
    "sub/licence.py": LICENCE,
    "sub/space/__init__.py": "",
    "sub/space/inner.py": "def f():\n    return 1\n",
}
KIN_SAME = {"kin.old.kept": ("kin.new.kept", True),
            "kin.old.wrapped": ("kin.new.wrapped", True),
            "kin.old.shifted": ("kin.new.shifted", True),
            "kin.old.TABLE": ("kin.new.TABLE", True),
            "kin.tool": ("kin.sub.tool", True),
            "kin.old.edited": ("kin.new.edited", False),
            "kin.old.bare": ("kin.new.bare", False),
            "kin.old.Renewed": ("kin.new.Renewed", False),
            "kin.old.short": ("kin.new.short", False),
            "kin.old.ONE": ("kin.new.ONE", False),
            "kin.note": ("kin.sub.note", False),
            "kin.licence": ("kin.sub.licence", False),
            "kin.space": ("kin.sub.space", False)}


def case_same_text(tmp):
    print("\n10. IS IT THE SAME THING AT THE NEW PLACE (NOTES §48)")
    chain = []
    for label, files in (("1.0", KIN_1), ("2.0", KIN_2)):
        root = tmp / "kin" / label
        for name, body in files.items():
            path = root / "kin" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
        chain.append((label, root))
    [(_vf, _vt, rows)] = ax.diff_series("kin", chain)
    if isinstance(rows, Exception):
        raise rows
    check("thirteen names are gone, one place is named for each, and for "
          "five of them the text there is the same: with the decorator, "
          "whatever the indentation and the spaces at the ends of lines; "
          "not when a line changed or the decorator went, not for one "
          "line, not for a file of comments, not for an empty one",
          {r["symbol"]: (r["moved_to"], r["moved_to_same_text"])
           for r in rows}, KIN_SAME)

    def text(*lines):
        return types.SimpleNamespace(lines=list(lines))

    def same(old, new):
        return ax.same_definition(old, {"kin.new.f": new}, "kin.new.f")

    two = text("def f():", "    return 1")
    check("the comparison alone: two lines that are the same; one line; "
          "one line under a comment and an empty line; one line with a "
          "comment inside; two that differ in the last; an empty line "
          "before or after is no difference; nothing to read on one side, "
          "on both, or an error; and a place that is not there",
          [same(two, text("def f():", "    return 1")),
           same(text("X = 1"), text("X = 1")),
           same(text("# kin", "", "X = 1"), text("# kin", "", "X = 1")),
           same(text("X = (  ", "  # one"), text("X = (  ", "  # one")),
           same(two, text("def f():", "    return 2")),
           same(two, text("", "def f():", "    return 1", "")),
           same(two, text()), same(text(), two), same(text(), text()),
           same(two, object()), ax.same_definition(two, {}, "kin.new.f")],
          [True, False, False, False, False, True, False, False, False,
           False, False])


def main() -> None:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-fields-"))
    try:
        chain = [(label, write_version(tmp / "src" / label, files))
                 for label, files in VERSIONS.items()]
        lists: dict = {}
        pairs = list(ax.diff_series("pkg", chain, signatures=lists))
        for _vf, _vt, found in pairs:
            if isinstance(found, Exception):
                raise found
        plain = list(ax.diff_series("pkg", chain))

        case_rows(pairs)
        rows, last = pairs[0][2], pairs[2][2]
        case_positions(rows, last)
        case_moved(rows, last)
        case_lists(lists, pairs)
        case_same_rows(pairs, plain)
        out = case_runner(tmp)
        _changes, signatures, fake, sent = case_loader(out)
        case_signature_rows(signatures, fake, sent)
        case_guards()
        case_long_chain(tmp)
        case_order(tmp)
        case_same_text(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. A moved parameter has its two positions, a "
          "moved name its\nnew place, a changed function its two parameter "
          "lists, and each compared\nrelease the version it was compared "
          "with; the loader reads all four back.")


if __name__ == "__main__":
    main()
