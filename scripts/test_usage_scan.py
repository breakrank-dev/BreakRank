"""
Does the usage scan count who uses a name, and no package as a user of
its own names (NOTES §46)?

    python scripts/test_usage_scan.py

No network, no database, a few seconds. A small PyPI is written to a temp
folder: packages with a source archive and, most of them, a wheel. The
functions that ask PyPI are replaced by ones that read that folder, and
the pool of processes by one that does the work here, one after the
other. Everything else is the real scan (ml/ingest/run_usage.py), up to
the files it writes.

What is expected:

  own names     A name in a module that pip installs with the package is
                its own, and no use. That is asked of the wheel's files:
                cloud-deep's archive also has a folder `helper`, which is
                taken for the package when one looks at folders, and it
                is still no user of cloud.deep. `cloud` is a folder that
                four packages share: each is a user of the others' names
                in it, also `declared`, whose own cloud/__init__.py says
                that others may put their modules there. A compiled
                module is a package's own as well. A package without a
                wheel is asked by its archive.
  shared below  (NOTES §48) `cloud.shelf` is shared like `cloud`, one
  the top       folder down: shelf-one and shelf-two are users of each
                other's names in it. `plugs` is one package's, and its
                folder `plugs.ext` is open to others: a name of another
                module in it is a use. The nearest folder decides. What
                an __init__.py says is read in the archive that is here,
                and from the wheel only where the archive has no such
                file, or one of another size.
  a deep file   A file whose expressions are nested too deep to be walked
                is skipped, and the package's other files are read.
  what is       the module names of the run's rows, and those of the data
  followed      file the run started from: `cloud` is in that file only.
                `utils` is there too, in a release whose verdict is taken
                back, and is not followed.
  the files     The pairs, the counts (the most used first, then by
                name), the list of the packages with the version of each
                and what became of it, and usage.json: when the scan was
                made, from which list, for which rows, what was followed,
                how many packages were read, have nothing to read, or
                could not be had, and the sha256 of the counts.
  could not     Tried once more at the end. One of twenty lost is 5% and
  be had        the scan is finished; two are not, the exit code is 1 and
                usage.json says so. The same command then asks only for
                the lost ones.
  one set       A scan is not carried on after changes.csv has changed,
  of rows       nor for another data file, another number of packages or
                another list of them. --restart begins it again. A data
                file that is not the one the run started from is refused.
  frozen data   A folder that holds the holdout is refused, and nothing
                is written in it.
  the alarm     goes through a download's `except Exception`.
"""

import concurrent.futures as cf
import contextlib
import hashlib
import io
import json
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import ml.ingest.run_usage as ru  # noqa: E402
from ml.ingest.usage_index import is_own, modules_at  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


# ---------------------------------------------------------- a small PyPI

SHARES = "__path__ = __import__('pkgutil').extend_path(__path__, __name__)\n"
DECLARES = "__import__('pkg_resources').declare_namespace(__name__)\n"
USES_BETA = "import beta\n\nbeta.f()\n"
# 700 additions: Python reads the line, and a walk down its tree does not
# reach the end.
TOO_DEEP = "import beta\nbeta.lost()\nx = " + " + ".join(["1"] * 700) + "\n"

# name -> (the archive's files, the wheel's files or None)
PYPI = {
    "alpha": ({"alpha/__init__.py": "import alpha\nimport beta\n"
                                    "alpha.own()\nbeta.f()\nbeta.g()\n"},
              {"alpha/__init__.py": ""}),
    "beta": ({"beta/__init__.py": "from beta.core import f\n"
                                  "import alpha\nalpha.start()\n",
              "beta/core.py": "def f():\n    return 1\n"},
             {"beta/__init__.py": "", "beta/core.py": ""}),
    "cloud-base": ({"cloud/base/__init__.py":
                    "from cloud.base import Client\n"
                    "from cloud.deep.io import read\n"},
                   {"cloud/base/__init__.py": ""}),
    "cloud-deep": ({"helper/__init__.py": "from cloud.deep.io import write\n",
                    "cloud/deep/__init__.py": "from cloud.deep.io import "
                    "read\nfrom cloud.base import Client\n",
                    "cloud/deep/io.py": ""},
                   {"cloud/deep/__init__.py": "", "cloud/deep/io.py": ""}),
    "declared": ({"cloud/__init__.py": SHARES,
                  "cloud/decl/__init__.py": "from cloud.decl import x\n"
                  "from cloud.base import Client\n"},
                 {"cloud/__init__.py": SHARES,
                  "cloud/decl/__init__.py": ""}),
    "compiled": ({"setup.py": "", "tests/test_fast.py":
                  "import fast\nfast.go()\n" + USES_BETA},
                 {"fast.cpython-312-x86_64-linux-gnu.so": ""}),
    "no-wheel": ({"nowheel/__init__.py": "import nowheel\nnowheel.x()\n"
                  + USES_BETA}, None),
    "no-wheel-declared": ({"cloud/__init__.py": DECLARES,
                           "cloud/nw/__init__.py": "from cloud.nw import y\n"
                           "from cloud.base import Client\n"}, None),
    "deep": ({"deep/__init__.py": USES_BETA, "deep/table.py": TOO_DEEP},
             {"deep/__init__.py": "", "deep/table.py": ""}),
    # Its archive has the shelf's __init__.py as it was before the build.
    "shelf-one": ({"cloud/__init__.py": SHARES,
                   "cloud/shelf/__init__.py": "# made by the build\n",
                   "cloud/shelf/one.py": "from cloud.shelf.one import mine\n"
                   "from cloud.shelf.two import theirs\n"},
                  {"cloud/__init__.py": SHARES,
                   "cloud/shelf/__init__.py": SHARES,
                   "cloud/shelf/one.py": ""}),
    "shelf-two": ({"cloud/__init__.py": DECLARES,
                   "cloud/shelf/__init__.py": DECLARES,
                   "cloud/shelf/two.py": "from cloud.shelf.two import theirs"
                   "\nfrom cloud.shelf.one import mine\n"}, None),
    "plugs": ({"plugs/__init__.py": "from plugs import A\n"
               "from plugs.ext.mine import B\n"
               "from plugs.ext.store import Store\n"},
              {"plugs/__init__.py": "", "plugs/ext/__init__.py": SHARES,
               "plugs/ext/mine.py": ""}),
}
# Who uses what. Of its own names nobody.
USED = {
    "alpha": ["beta", "beta.f", "beta.g"],
    "beta": ["alpha", "alpha.start"],
    "cloud-base": ["cloud.deep.io.read"],
    "cloud-deep": ["cloud.base.Client"],
    "declared": ["cloud.base.Client"],
    "compiled": ["beta", "beta.f"],
    "no-wheel": ["beta", "beta.f"],
    "no-wheel-declared": ["cloud.base.Client"],
    "deep": ["beta", "beta.f"],
    "shelf-one": ["cloud.shelf.two.theirs"],
    "shelf-two": ["cloud.shelf.one.mine"],
    "plugs": ["plugs.ext.store.Store"],
}
FOLLOWED = {"alpha", "beta", "cloud", "fast", "nowheel", "plugs"}
CHANGES = "package,symbol\n" + "".join(
    f"{root},{root}.name\n" for root in sorted(FOLLOWED - {"cloud"}))
HELD = [("cloud-base", "1.1", "cloud.base.Client"),
        ("cloud-deep", "1.1", "cloud.deep.io.read"),
        ("beta", "1.1", "beta.f"), ("wrong", "1.1", "utils.f")]
# The verdict that is taken back: what was compared was not the package.
TAKEN_BACK = {("wrong", "1.1"): "unknown"}
MORE = [f"more{i:02}" for i in range(5)]
for one in MORE:
    PYPI[one] = ({f"{one}.py": USES_BETA}, {f"{one}.py": ""})
    USED[one] = ["beta", "beta.f"]
# Twenty: those above, one that has no archive, one that comes at the
# second try, one that never comes.
ASKED = list(PYPI) + ["gone", "slow", "down"]
PYPI["slow"] = PYPI["down"] = ({"solo.py": "import beta\nbeta.h()\n"},
                               {"solo.py": ""})


class Refused(Exception):
    """The network said no."""


class Server:
    """The stand-ins for the functions that ask PyPI."""

    def __init__(self, down=("down",), slow=("slow",)):
        self.asked, self.down, self.slow = [], set(down), set(slow)
        self.read = []

    def list_releases(self, name, last_n):
        self.asked.append(name)
        if name in self.down:
            raise Refused(f"{name}: no answer")
        if name in self.slow:
            self.slow.remove(name)
            raise Refused(f"{name}: no answer yet")
        if name == "gone":
            return []
        return [{"version": "1.0", "url": name, "uploaded": "2026-12-01",
                 "wheel": PYPI[name][1] and {"name": name}}]

    def download_and_extract(self, name, dest):
        root = pathlib.Path(dest) / f"{name}-1.0"
        for place, text in PYPI[name][0].items():
            (root / place).parent.mkdir(parents=True, exist_ok=True)
            (root / place).write_text(text)
        return root

    def open_wheel(self, wheel):
        held = io.BytesIO()
        with zipfile.ZipFile(held, "w") as z:
            for place, text in PYPI[wheel["name"]][1].items():
                z.writestr(place, text)
            z.writestr(f"{wheel['name']}-1.0.dist-info/RECORD", "")
        said = self.read

        class Wheel(zipfile.ZipFile):
            def read(self, inside, pwd=None):
                said.append((wheel["name"], inside))
                return super().read(inside, pwd)

        return Wheel(held)


class Here:
    """In place of the pool of processes: does the work at once. (On
    macOS a process of a pool starts afresh and would not know the
    stand-ins.)"""

    def __init__(self, max_workers):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def submit(self, function, *args):
        future = cf.Future()
        try:
            future.set_result(function(*args))
        except BaseException as e:
            future.set_exception(e)
        return future


def data_file(path, rows=HELD):
    """A data file with these rows, as far as the scan reads one."""
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE change (package TEXT, version_to TEXT, "
                "symbol TEXT)")
    con.executemany("INSERT INTO change VALUES (?, ?, ?)", rows)
    con.commit()
    con.close()
    return hashlib.sha256(path.read_bytes()).hexdigest()


@contextlib.contextmanager
def served(server, asked=ASKED, day="2026-12-01"):
    names = ("list_releases", "download_and_extract", "open_wheel",
             "get_top_packages", "top_list_date", "get_taken_back")
    real = {n: getattr(ru, n) for n in names}
    pool = ru.cf.ProcessPoolExecutor
    for n in names[:3]:
        setattr(ru, n, getattr(server, n))
    ru.get_top_packages = lambda limit: [{"name": n} for n in asked[:limit]]
    ru.top_list_date = lambda: day
    ru.get_taken_back = lambda sha256: TAKEN_BACK
    ru.cf.ProcessPoolExecutor = Here
    try:
        yield
    finally:
        for n, function in real.items():
            setattr(ru, n, function)
        ru.cf.ProcessPoolExecutor = pool


def scan(out, server, *options, packages=len(ASKED), held="held.sqlite",
         day="2026-12-01"):
    """(exit code or message, what was printed) of the real command."""
    argv, text = sys.argv, io.StringIO()
    sys.argv = ["run_usage.py", "--packages", str(packages), "--out",
                str(out), "--held", str(out.parent / held), "--timeout",
                "20", *options]
    try:
        with served(server, day=day), contextlib.redirect_stdout(text):
            ru.main()
        code = 0
    except SystemExit as e:
        code = e.code
    finally:
        sys.argv = argv
    return code, text.getvalue()


def lines(path):
    return path.read_text().splitlines()


# ------------------------------------------------------------------ cases

def case_own(tmp):
    print("\n1. WHAT IS A PACKAGE'S OWN")
    check("the modules at some places, by their dotted names",
          modules_at(["six.py", "a/__init__.py", "a/b/__init__.pyi",
                      "a/b/c.py", "__init__.py"]),
          {"six", "a", "a.b", "a.b.c"})
    check("a name lies in a module when the module's whole name begins it",
          [is_own(s, {"a.b", "six"}) for s in
           ("a.b", "a.b.C.m", "a", "a.bc.x", "a.c", "six.moves", "sixth")],
          [True, True, False, False, False, True, False])
    check("the nearest folder decides: a shared one inside a package, and "
          "a module of the package's own inside that",
          [is_own(s, {"a", "a.ext.mine"}, {"a.ext"}) for s in
           ("a.B", "a.ext.mine.x", "a.ext.other.x", "a.ext", "a.extra")],
          [True, True, False, False, True])
    check("an __init__.py says that others may add modules, in one way or "
          "the other. One that says nothing does not, nor does a long one, "
          "which is a package's own whatever stands in it",
          [ru._is_shared(text.encode()) for text in
           (SHARES, DECLARES, "", "import pkgutil\n",
            SHARES + "# more\n" * 700)],
          [True, True, False, False, False])
    server = Server(slow=(), down=())
    with served(server):
        got = {name: ru.scan_one(name, FOLLOWED, 20, tmp / "sdists")
               for name in USED}
    check("each package's uses: its own names are none, by what the wheel "
          "installs and not by the folder that is found; names of other "
          "packages in a shared folder are; without a wheel the archive "
          "says it; a file nested too deep is left out alone",
          got, {name: ("1.0", names) for name, names in USED.items()})
    check("what an __init__.py says is read from the wheel on PyPI only "
          "where the archive has no such file, or one of another size",
          server.read, [("shelf-one", "cloud/shelf/__init__.py"),
                        ("plugs", "plugs/ext/__init__.py")])
    check("nothing is left of what was unpacked",
          list((tmp / "sdists").iterdir()), [])


def packages(out):
    """usage_packages.csv, without its header, by its first column."""
    return dict(line.split(",", 1) for line in
                lines(out / "usage_packages.csv")[1:])


def case_files(tmp):
    print("\n2. THE FILES OF A SCAN")
    out = tmp / "run"
    out.mkdir()
    (out / "changes.csv").write_text(CHANGES)
    held = data_file(tmp / "held.sqlite")
    code, said = scan(out, Server())
    info = json.loads((out / "usage.json").read_text())
    check("one of twenty could not be had: 5%, and the scan is finished",
          (code, len(ASKED), info["finished_at"] is not None), (0, 20, True))
    check("usage.json: from which list, for which rows, what was followed "
          "(the run's names and those of the data file), what came of it, "
          "and the sha256 of the counts",
          {k: v for k, v in info.items() if k not in ("begun_at",
                                                      "finished_at")},
          {"packages": 20, "list_of": "2026-12-01",
           "changes_sha256": hashlib.sha256(CHANGES.encode()).hexdigest(),
           "held_sha256": held, "followed": sorted(FOLLOWED),
           "scanned": 18, "nothing_to_read": 1, "not_had": ["down"],
           "usage_sha256": hashlib.sha256(
               (out / "usage.csv").read_bytes()).hexdigest()})
    check("and when it was made",
          [len(info[k]) == 20 and info[k][4::3] == "--T::Z"
           for k in ("begun_at", "finished_at")], [True, True])
    check("the counts: a package once for each name it uses, the most used "
          "first and by name where the count is the same",
          lines(out / "usage.csv"),
          ["symbol,user_count", "beta,10", "beta.f,9",
           "cloud.base.Client,3", "alpha,1", "alpha.start,1", "beta.g,1",
           "beta.h,1", "cloud.deep.io.read,1", "cloud.shelf.one.mine,1",
           "cloud.shelf.two.theirs,1", "plugs.ext.store.Store,1"])
    listed = packages(out)
    check("the list of the packages: every one that was asked for, by "
          "rank, with the version that was read and how many names it "
          "uses, or why it was not read",
          (lines(out / "usage_packages.csv")[0],
           [line.split(",")[0] for line in listed.values()],
           listed["1"], listed["9"], listed["18"], listed["19"],
           listed["20"]),
          ("rank,package,version,names,result,reason", ASKED,
           "alpha,1.0,3,read,", "deep,1.0,2,read,",
           "gone,,,nothing to read,no sdist releases",
           "slow,1.0,2,read,", "down,,,not had,Refused: down: no answer"))
    again = ru.ScanFiles(tmp / "twice")
    again.out.mkdir()
    again.pairs.write_text("scanner,symbol\nalpha,beta.f\ndeep,beta.f\n"
                           "alpha,beta.f\n")
    with contextlib.redirect_stdout(io.StringIO()):
        ru.aggregate(again)
    check("a pair that is there twice, as a scan that was killed leaves "
          "it, counts once",
          lines(again.usage), ["symbol,user_count", "beta.f,2"])
    files = ru.ScanFiles(tmp / "at-once")
    files.out.mkdir()
    with served(Server()), contextlib.redirect_stdout(io.StringIO()):
        ru.scan_all(["gone", "alpha", "down"], FOLLOWED, files, 1, 20)
    check("a package has its line as soon as it is done with, so that a "
          "scan that was stopped goes on after it; one that could not be "
          "had has none",
          sorted(lines(files.packages)[1:]),
          [",alpha,1.0,3,read,", ",gone,,,nothing to read,no sdist releases"])
    files.packages.write_text(files.packages.read_text() + ",beta,1.0,")
    check("a line that was cut off is none",
          sorted(ru.read_packages(files.packages)), ["alpha", "gone"])
    check("what is said at the end",
          "18 of 20 packages read; 1 have no source to read; 1 could not "
          "be had (down)" in said, True)


def case_lost(tmp):
    print("\n3. TOO MANY COULD NOT BE HAD")
    out = tmp / "lost"
    out.mkdir()
    (out / "changes.csv").write_text(CHANGES)
    server = Server(down=("down", "alpha"))
    code, _ = scan(out, server)
    info = json.loads((out / "usage.json").read_text())
    check("two of twenty: not finished, and the command says so",
          (str(code).startswith("NOT FINISHED: more than 5%"),
           info["finished_at"], info["not_had"]),
          (True, None, ["alpha", "down"]))
    check("each of them was asked for twice, the others once",
          {n: server.asked.count(n) for n in ("alpha", "down", "slow",
                                              "beta", "gone")},
          {"alpha": 2, "down": 2, "slow": 2, "beta": 1, "gone": 1})
    server = Server(down=())
    info["begun_at"] = begun = "2026-12-29T00:00:00Z"
    (out / "usage.json").write_text(json.dumps(info))
    code, _ = scan(out, server)
    info = json.loads((out / "usage.json").read_text())
    listed = packages(out)
    check("the same command again asks for those two alone, and is "
          "finished; the one without an archive is still named",
          (code, sorted(server.asked), info["scanned"], info["not_had"],
           info["nothing_to_read"], info["finished_at"] is not None,
           info["begun_at"] == begun, len(listed), listed["1"],
           listed["18"]),
          (0, ["alpha", "down"], 19, [], 1, True, True, 20,
           "alpha,1.0,3,read,", "gone,,,nothing to read,no sdist releases"))
    check("the counts are those of one scan of all",
          lines(out / "usage.csv")[1:5],
          ["beta,11", "beta.f,9", "cloud.base.Client,3", "beta.h,2"])


def case_rows(tmp):
    print("\n4. ONE SCAN, ONE SET OF ROWS")
    out = tmp / "rows"
    out.mkdir()
    (out / "changes.csv").write_text(CHANGES)
    check("a first scan", scan(out, Server())[0], 0)
    before = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
    data_file(tmp / "other.sqlite", [("delta", "1.1", "delta.f")])
    server = Server()
    (out / "changes.csv").write_text(CHANGES + "delta,delta.name\n")
    refused = [scan(out, server)[0]]
    (out / "changes.csv").write_text(CHANGES)
    refused += [scan(out, server, packages=19)[0],
                scan(out, server, held="other.sqlite")[0],
                scan(out, server, day="2027-01-01")[0]]
    check("it is not carried on when the rows have changed since, for "
          "another number of packages, with another data file, or from "
          "another month's list: nothing is asked for, and no file is "
          "touched",
          ([str(code)[-79:] for code in refused], server.asked,
           {n: (out / n).read_bytes() == b for n, b in before.items()}),
          (["changes.csv or data file, or for another list of packages. "
            "--restart begins it again."[-79:]] * 4, [],
           {n: True for n in before}))
    (out / "changes.csv").write_text(CHANGES + "delta,delta.name\n")
    code, _ = scan(out, Server(), "--restart")
    info = json.loads((out / "usage.json").read_text())
    check("--restart begins it again, for the rows there are now",
          (code, "delta" in info["followed"], info["scanned"]),
          (0, True, 18))

    out = tmp / "began"
    out.mkdir()
    (out / "changes.csv").write_text(CHANGES)
    held = hashlib.sha256((tmp / "held.sqlite").read_bytes()).hexdigest()
    (out / "run.json").write_text(json.dumps({"held_sha256": held}))
    server = Server()
    code, _ = scan(out, server, held="other.sqlite")
    check("a run says from which data file it started: another one is "
          "refused, and so is one that is not there",
          ("started from another data file" in str(code),
           "is not there. Name the data file" in str(
               scan(out, server, held="none.sqlite")[0]),
           server.asked, sorted(p.name for p in out.iterdir())),
          (True, True, [], ["changes.csv", "run.json"]))
    check("with the right one the scan runs", scan(out, server)[0], 0)


def case_frozen(tmp):
    print("\n5. THE FROZEN DATA IS NOT A PLACE TO SCAN IN")
    out = tmp / "frozen"
    out.mkdir()
    (out / "changes.csv").write_text(CHANGES)
    (out / "holdout.csv").write_text("sealed\n")
    server = Server()
    code, _ = scan(out, server, "--restart")
    check("a folder with the holdout is refused, nothing is asked for and "
          "nothing is written",
          (str(code).startswith("Refusing to write there:"), server.asked,
           sorted(p.name for p in out.iterdir())),
          (True, [], ["changes.csv", "holdout.csv"]))
    code, _ = scan(tmp / "empty", server)
    check("a folder without changes.csv: the scan says what is missing",
          "changes.csv not found" in str(code), True)


def case_alarm(tmp):
    print("\n6. THE ALARM")

    class Stuck(Server):
        def list_releases(self, name, last_n):
            for _ in range(3):              # as a download is tried again
                try:
                    time.sleep(20)
                except Exception:
                    continue
            return []

    started = time.time()
    with served(Stuck()):
        try:
            ru.scan_one("alpha", FOLLOWED, 1, tmp / "sdists")
            came = "nothing"
        except ru.ScanTimeout as e:
            came = ru._outcome("alpha", e, 1)
    check("it goes through a retry that catches every Exception, at the "
          "first try, and the package is one that could not be had",
          (came, time.time() - started < 10),
          ({"package": "alpha", "version": "", "names": "",
            "result": "not had", "reason": "Timeout: exceeded 1s"}, True))


def main() -> None:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-usage-"))
    try:
        for case in (case_own, case_files, case_lost, case_rows,
                     case_frozen, case_alarm):
            case(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. No package counts as a user of its own "
          "names, and a scan says\nwhat it followed, for which rows, and "
          "whether it is finished.")


if __name__ == "__main__":
    main()
