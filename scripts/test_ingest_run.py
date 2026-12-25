"""
Does the ingest run the way NOTES §42 says: on the list kept in the
repository, each package in a process of its own, into the folder it is
given, never into the frozen dataset, and with no child left behind?

    python scripts/test_ingest_run.py

No network. The children here are stand-ins: small programs that take
the same eight arguments as the real child (run_ingest.WORKER) and then
do one thing each, by the package's name:
  ok-*          one row, one release, the package's metadata
  kill-always   kills itself, every time
  kill-once     kills itself the first time and is fine the second
  kill-dirty    leaves unpacked source behind, then kills itself
  boom          prints an error and exits with code 3
  alarm         reports that the package's own alarm went off
  stuck*        sleeps past the parent's limit
Each stand-in also writes one line to a log when it starts, so the test
can count the tries and see their order, and leaves a note with its
process number, so a second try can write down what runs beside it.

What is expected:
  the list     500 names, each once; rank is the line's place; the first
               three, ranks 225 and 348, the last name and the sha256 of
               the names are those of the list of 1 Sep 2026; every one
               of the 351 packages in the published data file has the
               rank the file gives it; asking for 0 or 501 is refused.
  one run      eight packages, three at once. A killed package is not
               recorded in the first pass: it runs once more after all
               the others, alone, lowest rank first. kill-once then
               gives its row; kill-always and kill-dirty are failures of
               stage `killed` with the signal's number; boom is
               `pipeline` with the last line it printed; alarm and stuck
               are `timeout`. Every package is marked done, the parent
               wrote its five files and nothing else, no child is left
               running, the source the dirty child left is gone, every
               child was told which process started it, each second
               try had nothing running beside it, what the child that
               ended with an error printed is shown, and Ctrl-C,
               SIGTERM and SIGHUP are afterwards handled as before.
  the command  more packages than the list holds are refused. main()
               on three packages writes them; run again it has nothing
               to do and changes no file; with --restart it writes them
               again. On a Mac the blocked package is recorded as
               skipped and never started; on Linux it runs.
  the refusal  a folder with the holdout's manifest, and a folder whose
               changes.csv is the one a data file names as its source,
               are refused before anything is written or deleted, with
               --restart too, and by run() as well as by the command.
               Each of the six conditions is a reason by itself:
               holdout.csv or holdout_manifest.csv being there, and
               changes.csv, releases.csv, packages.csv or usage.csv
               having the sha256 the data file names. A folder of its
               own is free; a changes.csv with an older header is
               refused. A data file that is missing or cannot be read
               is told apart from one that names nothing, and the
               command says so. process_package has no default folder.
               The command is called here with stand-in children, so
               that a refusal that failed could not start an ingest.
  the row      one package of two tiny versions, unpacked under a folder
               that is not data/sdists: the row's explanation still
               starts with data/sdists/, the unpacked source is deleted,
               no folder named data appears, and the working directory
               is afterwards where it was. The row is the same when the
               run is started outside its folder, when the folder is
               reached through a link, with .. in its path, and from
               inside the unpack folder. A namespace package that loses
               an inner one gives a row whose place is a folder, from
               outside the run's folder too. A version that has no
               module named like the package makes its pair fail, and
               the package's folder is not taken for that module. Only
               a path that lies in the unpack folder is rewritten.
  stopping     no child outlives the run. A run with two children that
               never end is stopped with Ctrl-C (twice), with SIGTERM
               and with SIGHUP: each time it ends within seconds, says
               so, reports that it was stopped, leaves no child
               running, and has marked the package that had finished
               done and the two that ran not. Ctrl-C while a second try
               runs stops that child too. Stopped while a killed
               package waits for its second try, the run ends and does
               not mark that package done. A SIGHUP that was being
               ignored when the run began, as under nohup, does not
               stop it. A run that fails itself while it writes ends
               with that error, at once, and leaves no child. run_child
               interrupted where it waits stops its child first. A run
               that is killed outright can stop nothing: its children
               notice within seconds, delete what they unpacked and
               end. kill_group sends nothing to a child that has ended.
               The command says that its run was stopped and ends with
               code 130. At its end the test stops any stand-in that is
               still running, so a failed case leaves none behind.

The stand-ins take two more names for the stopping cases:
  kill-then-stuck  kills itself the first time, never ends the second
  watch-*          watches for its run as the real child does, then
                   never ends
"""

import contextlib
import csv
import errno
import hashlib
import inspect
import io
import os
import pathlib
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import ml.ingest.run_ingest as ri  # noqa: E402
from ml.ingest.packages import FIXED_LIST, get_fixed_packages  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


# A stand-in child. Same arguments as run_ingest.WORKER: the repository's
# root, the package's name and rank, the number of versions, the timeout,
# the folder for unpacked source, the file the result goes to, and the
# number of the process that started it.
STAND_IN = r'''
import json, os, pathlib, signal, sys, time
name, rank = sys.argv[2], int(sys.argv[3])
sdists, result = pathlib.Path(sys.argv[6]), sys.argv[7]
box = sdists.parent
box.mkdir(parents=True, exist_ok=True)
with open(box / "tries.log", "a") as f:
    f.write(name + "\n")
with open(box / "pids.log", "a") as f:
    f.write(str(os.getpid()) + "\n")
with open(box / "parents.log", "a") as f:
    f.write(sys.argv[8] + "\n")

# Every stand-in leaves a note with its process number, so that another
# one can see what runs beside it. A second try stays a moment and then
# writes down what it saw.
running = box / "running"
running.mkdir(exist_ok=True)
mine = running / str(os.getpid())
mine.write_text(name)

def beside():
    found = []
    for other in running.iterdir():
        try:
            os.kill(int(other.name), 0)
            if other != mine:
                found.append(other.read_text())
        except (ProcessLookupError, FileNotFoundError):
            pass
    return sorted(found)

with open(box / "tries.log") as f:
    if f.read().split().count(name) >= 2:
        time.sleep(0.3)
        with open(box / "beside.log", "a") as g:
            g.write(name + ":" + ",".join(beside()) + "\n")

def die():
    os.kill(os.getpid(), signal.SIGKILL)

if name == "kill-always":
    die()
if name == "kill-dirty":
    (sdists / name / "1.0").mkdir(parents=True)
    (sdists / name / "1.0" / "left.py").write_text("x = 1\n")
    die()
if name in ("kill-once", "kill-then-stuck"):
    flag = box / (name + ".flag")
    if not flag.exists():
        flag.write_text("")
        die()
if name == "boom":
    print("Traceback (most recent call last):")
    print("ValueError: the stand-in broke on purpose")
    sys.exit(3)
if name.startswith("stuck") or name == "kill-then-stuck":
    time.sleep(60)
if name.startswith("watch"):
    # as the real child does: end when the run that started this is gone
    sys.path.insert(0, sys.argv[1])
    from ml.ingest.run_ingest import watch_parent
    (sdists / name).mkdir(parents=True)
    watch_parent(int(sys.argv[8]), sdists / name)
    with open(box / "watching.log", "a") as f:
        f.write(name + "\n")
    time.sleep(60)
if name == "alarm":
    payload = {"status": "timeout"}
else:
    row = dict.fromkeys(%r, "")
    row.update(package=name, package_rank=rank, version_from="1.0",
               version_to="2.0", symbol=name + ".f", kind="OBJECT_REMOVED",
               released_at="2026-12-01")
    payload = {"status": "ok", "rows": [row], "failures": [],
               "meta": [{"package": name, "download_rank": rank,
                         "github_repo": None}],
               "rels": [{"package": name, "version": "2.0",
                         "released_at": "2026-12-01", "status": "analysed",
                         "n_changes": 1}]}
with open(result, "w") as f:
    json.dump(payload, f)
''' % (ri.CHANGE_COLS,)


def lines(path):
    return path.read_text().splitlines() if path.exists() else []


def table(path):
    """The rows of a CSV file, each a dict."""
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def column(path, name):
    return [r[name] for r in table(path)]


def quiet(fn, *args, **kw):
    """Call fn with its printing swallowed. Returns (result, what it printed)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = fn(*args, **kw)
    return result, out.getvalue()


def run_main(argv):
    """main() with these arguments. Returns (exit message or None, printed)."""
    old = sys.argv
    sys.argv = ["run_ingest.py"] + argv
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            ri.main()
        return None, out.getvalue()
    except SystemExit as e:
        return str(e), out.getvalue()
    finally:
        sys.argv = old


def case_list():
    print("\n1. THE LIST KEPT IN THE REPOSITORY")
    packages = get_fixed_packages()
    names = [p["name"] for p in packages]
    check("500 names", len(names), 500)
    check("each once", len(set(names)), 500)
    check("rank is the line's place",
          [p["rank"] for p in packages], list(range(1, 501)))
    check("the first three, ranks 225 and 348, the last",
          (names[:3], names[224], names[347], names[-1]),
          (["boto3", "packaging", "typing-extensions"], "transformers",
           "weaviate-client", "google-cloud-bigquery-datatransfer"))
    check("the names are those of the list of 1 Sep 2026 (sha256)",
          hashlib.sha256(("\n".join(names) + "\n").encode()).hexdigest(),
          "b7591cbad7eab3b333a09846c7d2d1a6a235bec6ac8bc975657c10c599022b59")
    check("the first N are the first N",
          get_fixed_packages(3),
          [{"name": "boto3", "rank": 1}, {"name": "packaging", "rank": 2},
           {"name": "typing-extensions", "rank": 3}])

    refused = []
    for n in (0, 501):
        try:
            get_fixed_packages(n)
            refused.append(False)
        except ValueError:
            refused.append(True)
    check("0 and 501 are refused", refused, [True, True])
    check("the file is not one git ignores by its name",
          FIXED_LIST.suffix, ".txt")

    con = sqlite3.connect(ri.BUNDLE.resolve().as_uri() + "?mode=ro", uri=True)
    held = con.execute("SELECT name, download_rank FROM package").fetchall()
    con.close()
    rank = {p["name"]: p["rank"] for p in packages}
    check("every package of the published data file has the same rank here",
          (len(held), sum(1 for n, r in held if rank.get(n) == r)),
          (351, 351))


def case_run(tmp):
    print("\n2. ONE RUN: EACH PACKAGE IN A PROCESS OF ITS OWN")
    files = ri.RunFiles(tmp / "run")
    files.out.mkdir()
    names = ["ok-a", "kill-always", "ok-b", "kill-once", "boom", "alarm",
             "kill-dirty", "stuck"]
    packages = [{"name": n, "rank": i + 1} for i, n in enumerate(names)]
    three = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    handlers = [signal.getsignal(sig) for sig in three]
    grace, ri.GRACE_S = ri.GRACE_S, 2
    try:
        counts, printed = quiet(ri.run, packages, files, n_versions=6,
                                workers=3, timeout_s=2, worker=STAND_IN)
    finally:
        ri.GRACE_S = grace

    check("all eight are finished and marked done",
          (counts["finished"], sorted(lines(files.done))),
          (8, sorted(names)))
    check("three rows: the two that were fine, and kill-once on its second try",
          (counts["rows"], sorted(column(files.changes, "package"))),
          (3, ["kill-once", "ok-a", "ok-b"]))
    check("the header of changes.csv is the pipeline's",
          lines(files.changes)[0].split(","), ri.CHANGE_COLS)
    check("releases.csv and packages.csv hold the same three",
          (sorted(column(files.releases, "package")),
           sorted(column(files.packages, "package"))),
          (["kill-once", "ok-a", "ok-b"], ["kill-once", "ok-a", "ok-b"]))

    fail = {r["package"]: [r[c] for c in ri.FAILURE_COLS[1:]]
            for r in table(files.failures)}
    check("five failures",
          sorted(fail), ["alarm", "boom", "kill-always", "kill-dirty", "stuck"])
    check("killed twice: stage killed, with the signal's number",
          [fail[n][:3] for n in ("kill-always", "kill-dirty")],
          [["killed", "signal 9", "KilledBySignal"]] * 2)
    check("an error: stage pipeline, with the last line the child printed",
          fail["boom"],
          ["pipeline", "", "UnexpectedError",
           "ValueError: the stand-in broke on purpose"])
    check("the package's own alarm, and the parent's limit: both timeout",
          [fail[n] for n in ("alarm", "stuck")],
          [["timeout", "", "Timeout", "exceeded 2s"]] * 2)
    check("what run() reports",
          {k: sorted(counts[k]) for k in
           ("timeout", "killed", "error", "second_try")},
          {"timeout": ["alarm", "stuck"],
           "killed": ["kill-always", "kill-dirty"],
           "error": ["boom"], "second_try": ["kill-once"]})

    tries = lines(files.out / "tries.log")
    check("a killed package is tried twice, every other once",
          {n: tries.count(n) for n in names},
          {"ok-a": 1, "kill-always": 2, "ok-b": 1, "kill-once": 2,
           "boom": 1, "alarm": 1, "kill-dirty": 2, "stuck": 1})
    check("the second tries come after all the first ones, lowest rank first",
          (sorted(tries[:8]), tries[8:]),
          (sorted(names), ["kill-always", "kill-once", "kill-dirty"]))
    check("the run says so as it goes",
          printed.count("it runs once more at the end, alone"), 3)
    check("what the child that ended with an error printed is shown, "
          "its first line too",
          ("Traceback (most recent call last):" in printed,
           printed.count("ValueError: the stand-in broke on purpose")),
          (True, 1))
    check("each second try had nothing running beside it",
          lines(files.out / "beside.log"),
          ["kill-always:", "kill-once:", "kill-dirty:"])
    check("the source a killed child left is gone, and no child is running",
          ((files.sdists / "kill-dirty").exists(), len(ri._children)),
          (False, 0))
    check("the parent wrote its five files and nothing else",
          sorted(p.name for p in files.out.iterdir()
                 if p.suffix not in (".log", ".flag")
                 and p.name not in ("sdists", "running")),
          ["changes.csv", "done.txt", "failures.csv", "packages.csv",
           "releases.csv"])
    check("every child is told which process started it; the real child "
          "watches for it and imports nothing from the working directory",
          (set(lines(files.out / "parents.log")), counts["interrupted"],
           "watch_parent(int(sys.argv[8]), sdists / name)" in ri.WORKER,
           'sys.path[:] = [sys.argv[1]] + [p for p in sys.path '
           'if p not in ("", ".")]' in ri.WORKER),
          ({str(os.getpid())}, False, True, True))
    check("the run leaves Ctrl-C, SIGTERM and SIGHUP as it found them",
          [signal.getsignal(sig) for sig in three], handlers)


def case_command(tmp):
    print("\n3. THE COMMAND: RESUME, --restart, AND THE MAC'S BLOCKED PACKAGE")
    out = tmp / "cmd"
    fixed = [{"name": "ok-a", "rank": 1}, {"name": "transformers", "rank": 2},
             {"name": "ok-b", "rank": 3}]
    real = (ri.get_fixed_packages, ri.WORKER, sys.platform)
    ri.WORKER = STAND_IN
    os.environ.pop("BREAKRANK_NO_SKIP", None)
    args = ["--packages", "3", "--workers", "2", "--out", str(out)]
    try:
        # With the real list, and still no real child: were this let
        # through, the stand-ins would run, not an ingest.
        stop, _ = run_main(["--packages", "501", "--out", str(tmp / "none")])
        check("more packages than the list holds: refused, nothing written",
              (stop, (tmp / "none").exists()),
              ("--packages: the fixed list holds 500 packages; 501 were "
               "asked for", False))

        ri.get_fixed_packages = lambda limit=None: fixed[:limit]
        sys.platform = "linux"
        stop, printed = run_main(args)
        check("on Linux all three run, transformers too",
              (stop, sorted(column(out / "changes.csv", "package")),
               (out / "failures.csv").exists()),
              (None, ["ok-a", "ok-b", "transformers"], False))
        before = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
        stop, printed = run_main(args)
        after = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
        check("run again: nothing to do, no file changed",
              (stop, "3 already done, 0 to go" in printed, after == before),
              (None, True, True))

        sys.platform = "darwin"
        stop, printed = run_main(args + ["--restart"])
        check("on a Mac, with --restart: the blocked package is recorded as "
              "skipped and never started",
              (stop, sorted(column(out / "changes.csv", "package")),
               [[r[c] for c in ri.FAILURE_COLS[:4]]
                for r in table(out / "failures.csv")],
               lines(out / "tries.log").count("transformers")),
              (None, ["ok-a", "ok-b"],
               [["transformers", "skipped", "", "XProtectBlocked"]], 1))
        check("the list is for a Mac only, and BREAKRANK_NO_SKIP switches it off",
              (ri.xprotect_skip(), _with_env(ri.xprotect_skip),
               _on("linux", ri.xprotect_skip)),
              ({"transformers"}, set(), set()))
    finally:
        ri.get_fixed_packages, ri.WORKER, sys.platform = real


def _with_env(fn):
    os.environ["BREAKRANK_NO_SKIP"] = "1"
    try:
        return fn()
    finally:
        del os.environ["BREAKRANK_NO_SKIP"]


def _on(platform, fn):
    old, sys.platform = sys.platform, platform
    try:
        return fn()
    finally:
        sys.platform = old


def case_refusal(tmp):
    print("\n4. THE FROZEN DATASET IS REFUSED")
    # The command is called here with the real list. Were a refusal ever
    # let through, the children it starts must be stand-ins, not an ingest.
    real_worker, ri.WORKER = ri.WORKER, STAND_IN
    try:
        refusal(tmp)
    finally:
        ri.WORKER = real_worker


def refusal(tmp):
    frozen = tmp / "frozen"
    frozen.mkdir()
    (frozen / "holdout_manifest.csv").write_text("package,version_from\n")
    (frozen / "changes.csv").write_text("kept\n")
    (frozen / "done.txt").write_text("boto3\n")
    before = {p.name: p.read_bytes() for p in frozen.iterdir()}
    stops = [run_main(["--packages", "2", "--out", str(frozen)] + extra)[0]
             for extra in ([], ["--restart"])]
    check("a folder with the holdout's manifest: refused, with --restart too",
          [s is not None and "frozen dataset" in s
           and "holdout_manifest.csv" in s and "--out" in s for s in stops],
          [True, True])
    check("and nothing in it was written or deleted",
          {p.name: p.read_bytes() for p in frozen.iterdir()}, before)
    try:
        ri.run([{"name": "ok-a", "rank": 1}], ri.RunFiles(frozen),
               worker=STAND_IN)
        raised = None
    except ValueError as e:
        raised = str(e)
    check("run() refuses the folder too, called without the command: no "
          "child is started and nothing is written",
          (raised is not None and "frozen dataset" in raised
           and "holdout_manifest.csv" in raised,
           {p.name: p.read_bytes() for p in frozen.iterdir()} == before),
          (True, True))
    check("process_package has no default folder to unpack into",
          inspect.signature(ri.process_package).parameters["sdists"].default
          is inspect.Parameter.empty, True)

    # A data file that names a changes.csv as its source, by sha256.
    source = tmp / "copy"
    source.mkdir()
    (source / "changes.csv").write_text("these,are,the,frozen,rows\n")
    digest = hashlib.sha256((source / "changes.csv").read_bytes()).hexdigest()
    bundle = tmp / "a folder with spaces" / "bundle #1.sqlite"
    bundle.parent.mkdir()
    con = sqlite3.connect(bundle)
    con.execute("CREATE TABLE manifest (key TEXT PRIMARY KEY, value TEXT)")
    con.executemany("INSERT INTO manifest VALUES (?, ?)",
                    [("source_changes", "data/changes.csv"),
                     ("sha256_changes", digest), ("n_packages", "1")])
    con.commit()
    con.close()
    reasons = ri.frozen_reasons(source, bundle)
    check("a copy of a file the data file was built from: refused, by its sha256",
          (len(reasons), "data/changes.csv" in " ".join(reasons)), (1, True))
    (source / "changes.csv").write_text("these,are,other,rows\n")
    check("the same folder with another changes.csv is free",
          ri.frozen_reasons(source, bundle), [])

    # Each of the six conditions alone, in a folder that holds nothing else.
    alone = {}
    sealed = ("holdout.csv", "holdout_manifest.csv")
    for name in sealed:
        folder = tmp / ("only-" + name)
        folder.mkdir()
        (folder / name).write_text("x\n")
        alone[name] = [r.split(" ")[0].rsplit("/", 1)[-1]
                       for r in ri.frozen_reasons(folder, bundle)]
    four = ("changes.csv", "releases.csv", "packages.csv", "usage.csv")
    con = sqlite3.connect(bundle)
    for name in four:
        text = f"the frozen {name}\n"
        con.execute("INSERT OR REPLACE INTO manifest VALUES (?, ?)",
                    ("source_" + name[:-4], "data/" + name))
        con.execute("INSERT OR REPLACE INTO manifest VALUES (?, ?)",
                    ("sha256_" + name[:-4],
                     hashlib.sha256(text.encode()).hexdigest()))
    con.commit()
    con.close()
    for name in four:
        folder = tmp / ("only-" + name)
        folder.mkdir()
        (folder / name).write_text(f"the frozen {name}\n")
        alone[name] = [r.split(" ")[0].rsplit("/", 1)[-1]
                       for r in ri.frozen_reasons(folder, bundle)]
    check("each of the six alone is a reason: the holdout's two files by "
          "being there, the four source files by their sha256",
          alone,
          {name: [name] for name in sealed + four})
    check("a folder that does not exist yet is free",
          ri.frozen_reasons(tmp / "fresh"), [])
    check("the published data file names four source files",
          sorted(ri.published_hashes().values()),
          ["data/changes.csv", "data/packages.csv", "data/releases.csv",
           "data/usage.csv"])

    # A data file that is not there, or is not a database.
    missing = tmp / "no such file.sqlite"
    broken = tmp / "not a database.sqlite"
    broken.write_text("this is not a database\n")
    check("a data file that is missing or cannot be read is told apart "
          "from one that names no file",
          [ri.published_hashes(missing), ri.published_hashes(broken)],
          [None, None])
    stop_read, printed_read = run_main(
        ["--packages", "1", "--out", str(tmp / "with-data-file")])
    real_bundle, ri.BUNDLE = ri.BUNDLE, missing
    try:
        stop_unread, printed_unread = run_main(
            ["--packages", "1", "--out", str(tmp / "without-data-file")])
    finally:
        ri.BUNDLE = real_bundle
    check("the command says that the data file could not be read, and "
          "only when it could not",
          (stop_read, "could not be read" in printed_read,
           stop_unread, "could not be read" in printed_unread),
          (None, False, None, True))

    older = tmp / "older"
    older.mkdir()
    (older / "changes.csv").write_text("package,symbol,kind\nx,x.f,OBJECT_REMOVED\n")
    stop, _ = run_main(["--packages", "2", "--out", str(older)])
    check("a changes.csv with an older header is refused, and kept",
          (stop is not None and "older version" in stop,
           lines(older / "changes.csv")[0]),
          (True, "package,symbol,kind"))


def case_row(tmp):
    print("\n5. THE ROW DOES NOT DEPEND ON THE RUN'S FOLDER")
    sdists = tmp / "elsewhere" / "sdists"

    releases = [{"version": v, "url": f"local:{v}",
                 "uploaded": f"2026-12-0{i + 1}T00:00:00"}
                for i, v in enumerate(("1.0", "2.0"))]
    bodies = {"local:1.0": "def keep():\n    return 1\n\n\n"
                           "def gone():\n    return 2\n",
              "local:2.0": "def keep():\n    return 1\n"}

    def unpack(url, dest):
        # As download_and_extract does: under the folder it is given.
        dest = pathlib.Path(dest)
        name, version = dest.parent.name, dest.name
        root = dest / f"{name}-{version}"
        (root / name).mkdir(parents=True)
        if name == "tiny":
            (root / name / "__init__.py").write_text(bodies[url])
        elif name == "nest":
            # A namespace package (no __init__.py) that holds another
            # one, nest/ns2, which the second version no longer has.
            (root / name / "mod.py").write_text("def stay():\n    return 1\n")
            if version == "1.0":
                (root / name / "ns2").mkdir()
                (root / name / "ns2" / "x.py").write_text(
                    "def gone():\n    return 2\n")
        elif version == {"late": "1.0", "left": "2.0"}[name]:
            # late: the module named like the package comes with 2.0 only
            # (as sniffio 0.0.0). left: it is there in 1.0 only.
            (root / name).rmdir()
            (root / "other.py").write_text("def placeholder():\n    return 0\n")
        else:
            (root / name / "__init__.py").write_text(bodies["local:1.0"])
        return root

    real = (ri.list_releases_with_meta, ri.download_and_extract)
    ri.list_releases_with_meta = lambda name, last_n: (
        releases, {"github_repo": None}, [])
    ri.download_and_extract = unpack
    sdists.mkdir(parents=True)
    (tmp / "link").symlink_to(tmp / "elsewhere", target_is_directory=True)
    (tmp / "work" / "deep").mkdir(parents=True)
    cwd = os.getcwd()
    try:
        # Started outside the run's folder.
        outside = ri.process_package("tiny", 7, 6, 60, sdists)[0]
        back = os.getcwd()
        # A namespace package, from outside the run's folder: there griffe
        # cannot write the folder's place and the whole pair was lost.
        nest_outside = ri.process_package("nest", 9, 6, 60, sdists)
        # The folder reached through a link.
        linked = ri.process_package("tiny", 7, 6, 60,
                                    tmp / "link" / "sdists")[0]
        # The folder named with .. in its path.
        os.chdir(tmp / "work" / "deep")
        dotted = ri.process_package(
            "tiny", 7, 6, 60, pathlib.Path("../../elsewhere/sdists"))[0]
        # Started inside the unpack folder.
        os.chdir(sdists)
        within = ri.process_package("tiny", 7, 6, 60, pathlib.Path("."))[0]
        # Started in a folder above it.
        os.chdir(tmp)
        rows, fails, meta, rels = ri.process_package("tiny", 7, 6, 60, sdists)
        nest_above = ri.process_package("nest", 9, 6, 60, sdists)
        # A version that has no module named like the package.
        missing = [ri.process_package(name, 3, 6, 60, sdists)
                   for name in ("late", "left")]
    finally:
        os.chdir(cwd)
        ri.list_releases_with_meta, ri.download_and_extract = real

    check("one row, for the function that went",
          [(r["symbol"], r["kind"], r["package_rank"], r["version_from"],
            r["version_to"], r["released_at"]) for r in rows],
          [("tiny.gone", "OBJECT_REMOVED", 7, "1.0", "2.0", "2026-12-02")])
    text = rows[0]["explanation"]
    check("its explanation names the source under data/sdists, not under "
          "the run's folder",
          (text.startswith("data/sdists/tiny/1.0/tiny-1.0/tiny/__init__.py:"),
           "gone" in text, "elsewhere" in text),
          (True, True, False))
    check("the same row when the run is started outside its folder, when "
          "the folder is reached through a link, with .. in its path, and "
          "from inside the unpack folder",
          [outside == rows, linked == rows, dotted == rows, within == rows],
          [True, True, True, True])
    check("the releases: the first has no baseline, the second was analysed",
          [(r["version"], r["status"], r["n_changes"]) for r in rels],
          [("1.0", "no_baseline", ""), ("2.0", "analysed", 1)])
    check("no failure, the unpacked source is deleted, no folder named data, "
          "and the working directory is where it was",
          (fails, (sdists / "tiny").exists(), (tmp / "data").exists(),
           back == cwd),
          ([], False, False, True))
    check("a namespace package that loses an inner one: a row whose place "
          "is a folder under data/sdists, and no failure, from outside the "
          "run's folder as from above it",
          [([(r["symbol"], r["kind"]) for r in found[0]],
            [r["explanation"].split(":")[0] for r in found[0]], found[1])
           for found in (nest_outside, nest_above)],
          [([("nest.ns2", "OBJECT_REMOVED")],
            ["data/sdists/nest/1.0/nest-1.0/nest/ns2"], [])] * 2)

    check("a version with no module named like the package: the pair fails "
          "as it must, and the package's folder is not taken for the module",
          [(found[0], [(f["stage"], f["detail"], f["error_type"])
                       for f in found[1]],
            [(r["version"], r["status"]) for r in found[3]])
           for found in missing],
          [([], [("griffe", "1.0 -> 2.0", "RuntimeError")],
            [("1.0", "no_baseline"), ("2.0", "analysis_failed")])] * 2)

    P = pathlib.Path
    check("only a file in the unpack folder is rewritten, however its path "
          "is written",
          [ri.canonical_location(text, P(folder), P(cwd)) for text, folder, cwd in (
              ("/r/sdists/p/1/x.py:3: f: gone", "/r/sdists", "/somewhere"),
              ("sdists/p/1/x.py:3: f: gone", "/r/sdists", "/r"),
              ("1/x.py:3: f: gone", "/r/sdists", "/r/sdists/p"),
              ("/r/my run/sdists/p/1/x.pyi:3: f: gone", "/r/my run/sdists", "/r"),
              ("data/sdists/p/1/x.py:3: f: gone", "/r/data/sdists", "/r"),
              ("/r/sdists2/p/1/x.py:3: f: gone", "/r/sdists", "/r"),
              ("sdists/p/1/x.py:3: f: gone", "/r/sdists", "/other"),
              ("/r/sdists/p/1/ns:0: <module>: gone", "/r/sdists", "/r"),
              ("see /r/sdists/p/1/x.py:3", "/r/sdists", "/r"),
              ("no location in this text", "/r/sdists", "/r"))],
          ["data/sdists/p/1/x.py:3: f: gone",
           "data/sdists/p/1/x.py:3: f: gone",
           "data/sdists/p/1/x.py:3: f: gone",
           "data/sdists/p/1/x.pyi:3: f: gone",
           "data/sdists/p/1/x.py:3: f: gone",
           "/r/sdists2/p/1/x.py:3: f: gone",
           "sdists/p/1/x.py:3: f: gone",
           "data/sdists/p/1/ns:0: <module>: gone",
           "see /r/sdists/p/1/x.py:3",
           "no location in this text"])


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def start_run(tmp, label, mode, names):
    """Start a run of `names` in a process of its own (see `driver`)."""
    out = tmp / label
    out.mkdir()
    # Its temp folder is put inside `out`: a run that is killed cannot
    # delete it, and this way it goes when the test's own folder goes.
    run = subprocess.Popen(
        [sys.executable, __file__, "--driver", mode, str(out), ",".join(names)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        env=dict(os.environ, TMPDIR=str(out)))
    return out, run


def wait_until(ready, seconds=30):
    deadline = time.time() + seconds
    while time.time() < deadline and not ready():
        time.sleep(0.1)
    return ready()


def end_of(run, seconds=30):
    """(what the run printed, its exit code, the seconds until its end)"""
    begin = time.time()
    try:
        printed = run.communicate(timeout=seconds)[0]
        return printed, run.returncode, time.time() - begin
    except subprocess.TimeoutExpired:
        run.kill()
        return run.communicate()[0], None, None


def pids_of(out):
    return [int(x) for x in lines(out / "pids.log")]


def sweep(folder):
    """
    Kill every stand-in that wrote its number into a pids.log under
    `folder` and is still running, and return how many there were. Each
    leads a session of its own. After a check that fails, or a stop of
    the test itself, nothing started here is to stay behind.
    """
    killed = 0
    for log in pathlib.Path(folder).rglob("pids.log"):
        for pid in pids_of(log.parent):
            if alive(pid):
                try:
                    os.killpg(pid, signal.SIGKILL)
                    killed += 1
                except (ProcessLookupError, PermissionError):
                    pass
    return killed


def none_alive(pids, within=0.0):
    """True when no process of `pids` is alive, looking for `within` seconds."""
    deadline = time.time() + within
    while any(alive(pid) for pid in pids) and time.time() < deadline:
        time.sleep(0.2)
    return not any(alive(pid) for pid in pids)


def case_stopped(tmp):
    print("\n6. NO CHILD OUTLIVES THE RUN")
    four = ["ok-a", "stuck-1", "stuck-2", "stuck-3"]

    def two_stuck(out):         # ok-a is through, two that never end run
        return lambda: (lines(out / "done.txt") == ["ok-a"]
                        and len(lines(out / "pids.log")) == 3)

    for label, sigs in (("Ctrl-C, twice", (signal.SIGINT, signal.SIGINT)),
                        ("SIGTERM, a kill", (signal.SIGTERM,)),
                        ("SIGHUP, the terminal closed", (signal.SIGHUP,))):
        out, run = start_run(tmp, "stop-" + sigs[0].name, "run", four)
        wait_until(two_stuck(out))
        pids = pids_of(out)
        for sig in sigs:
            run.send_signal(sig)
            time.sleep(0.05)
        printed, code, seconds = end_of(run)
        check(f"{label}: the run ends within 10 seconds, says that it is "
              f"stopping and that it was stopped, with no error",
              (seconds is not None and seconds < 10, "Stopping" in printed,
               "interrupted=True" in printed, "Traceback" in printed, code),
              (True, True, True, False, 0))
        check(f"{label}: no child is left, the finished package is done, "
              f"the two that ran are not, the fourth never started",
              (none_alive(pids, 1), lines(out / "done.txt"),
               sorted(lines(out / "tries.log"))),
              (True, ["ok-a"], ["ok-a", "stuck-1", "stuck-2"]))

    out, run = start_run(tmp, "stop-second", "run", ["ok-a", "kill-then-stuck"])
    wait_until(lambda: lines(out / "tries.log").count("kill-then-stuck") == 2)
    pids = pids_of(out)
    run.send_signal(signal.SIGINT)
    printed, code, seconds = end_of(run)
    check("Ctrl-C while a second try runs: the run ends, and that child "
          "is stopped too",
          (seconds is not None and seconds < 10, "interrupted=True" in printed,
           none_alive(pids, 1), lines(out / "done.txt")),
          (True, True, True, ["ok-a"]))

    out, run = start_run(tmp, "stop-first", "run",
                         ["kill-always", "ok-a", "stuck-1"])
    wait_until(lambda: lines(out / "done.txt") == ["ok-a"]
               and len(lines(out / "pids.log")) == 3)
    pids = pids_of(out)
    run.send_signal(signal.SIGTERM)
    printed, code, seconds = end_of(run)
    check("stopped while a killed package waits for its second try: the "
          "run ends, no child is left, and that package is not marked done",
          (seconds is not None and seconds < 10, "interrupted=True" in printed,
           none_alive(pids_of(out), 1), lines(out / "done.txt")),
          (True, True, True, ["ok-a"]))

    out, run = start_run(tmp, "stop-nohup", "nohup", four)
    wait_until(two_stuck(out))
    pids = pids_of(out)
    run.send_signal(signal.SIGHUP)
    time.sleep(1.5)
    after_hup = (run.poll(), sum(alive(pid) for pid in pids))
    run.send_signal(signal.SIGTERM)
    printed, code, seconds = end_of(run)
    check("a SIGHUP that was being ignored when the run began (nohup) does "
          "not stop it or its two children; SIGTERM then does",
          (after_hup, "interrupted=True" in printed, none_alive(pids, 1)),
          ((None, 2), True, True))

    out, run = start_run(tmp, "stop-error", "error", four)
    printed, code, seconds = end_of(run)
    pids = pids_of(out)
    check("the run itself fails while it writes: it ends with the error "
          "and not after its children, and none of them is left",
          (seconds is not None and seconds < 10, code,
           "No space left on device" in printed, "interrupted" in printed,
           none_alive(pids, 1), "stuck-3" in lines(out / "tries.log")),
          (True, 1, True, False, True, False))

    out, run = start_run(tmp, "stop-one", "one-child", ["stuck-1"])
    wait_until(lambda: len(lines(out / "pids.log")) == 1)
    pids = pids_of(out)
    run.send_signal(signal.SIGINT)
    printed, code, seconds = end_of(run)
    check("run_child interrupted where it waits: its child is stopped "
          "before the interrupt is passed on",
          (len(pids), "KeyboardInterrupt" in printed, none_alive(pids, 1)),
          (1, True, True))

    out, run = start_run(tmp, "stop-killed", "run", ["watch-1", "watch-2"])
    wait_until(lambda: len(lines(out / "watching.log")) == 2)
    pids = pids_of(out)
    run.send_signal(signal.SIGKILL)
    printed, code, seconds = end_of(run)
    check("the run killed outright: its children end by themselves within "
          "10 seconds and leave no source behind",
          (code, len(pids), none_alive(pids, 10),
           [(out / "sdists" / n).exists() for n in ("watch-1", "watch-2")]),
          (-9, 2, True, [False, False]))

    sent = []
    real_killpg = os.killpg
    ri.os.killpg = lambda pid, sig: sent.append(pid) or real_killpg(pid, sig)
    try:
        ended = subprocess.Popen([sys.executable, "-c", "pass"],
                                 start_new_session=True)
        ended.wait()
        ri.kill_group(ended)
        to_ended = list(sent)
        living = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(60)"],
            start_new_session=True)
        ri.kill_group(living)
        living.wait()
    finally:
        ri.os.killpg = real_killpg
    check("kill_group sends nothing to a child that has ended, whose number "
          "may be another process's by then, and kills one that runs",
          (to_ended, sent == [living.pid], living.returncode),
          ([], True, -9))

    left = tmp / "left"
    left.mkdir()
    still = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        start_new_session=True)
    (left / "pids.log").write_text(f"{still.pid}\n")
    swept = sweep(left)
    still.wait()
    check("the test's own sweep stops a process that a failed case left",
          (swept, still.returncode, sweep(left)), (1, -9, 0))

    real_run = ri.run
    ri.run = lambda *a, **k: {"finished": 1, "rows": 0, "timeout": [],
                              "killed": [], "error": [], "second_try": [],
                              "interrupted": True, "minutes": 0.0}
    try:
        stop, printed = run_main(["--packages", "2", "--out", str(tmp / "code")])
    finally:
        ri.run = real_run
    check("the command says that its run was stopped and ends with code 130",
          (stop, "The run was stopped: 1 of 2 packages" in printed),
          ("130", True))


def driver(mode, out, names):
    """
    What case_stopped starts, in a process of its own: a run of these
    packages, two at once.
      run        nothing else
      nohup      SIGHUP is being ignored when the run begins
      error      the run fails itself when it marks its first package done
      one-child  no run: one child, waited for in the main thread
    """
    # This script may itself have been started with Ctrl-C or SIGHUP
    # ignored (in the background of a script, under nohup), and a process
    # passes that on. The cases send these signals, so they are set here.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGHUP, signal.SIG_DFL)
    files = ri.RunFiles(pathlib.Path(out))
    packages = [{"name": n, "rank": i + 1}
                for i, n in enumerate(names.split(","))]
    if mode == "one-child":
        ri.run_child(packages[0], 6, 50, files.sdists, files.out, STAND_IN)
        return
    if mode == "nohup":
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    if mode == "error":
        def full(done, package):
            raise OSError(errno.ENOSPC, "No space left on device")
        ri.mark_done = full
    counts = ri.run(packages, files, workers=2, timeout_s=50, worker=STAND_IN)
    print(f"interrupted={counts['interrupted']}")


def main():
    if sys.argv[1:2] == ["--driver"]:
        return driver(*sys.argv[2:5])
    case_list()
    with tempfile.TemporaryDirectory() as name:
        # Not resolved: on a Mac the temp folder is behind a link, and
        # the cases are to meet it the way a run would.
        tmp = pathlib.Path(name)
        try:
            case_run(tmp)
            case_command(tmp)
            case_refusal(tmp)
            case_row(tmp)
            case_stopped(tmp)
        finally:
            left = sweep(tmp)
            if left:
                print(f"\n{left} stand-in process(es) were still running "
                      f"at the end and were stopped.")

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. A run uses the list in the repository, loses "
          "only the package\nwhose process is killed, does not write into "
          "the frozen dataset, and leaves\nno child behind.")


if __name__ == "__main__":
    main()
