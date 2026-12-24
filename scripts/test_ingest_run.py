"""
Does the ingest run the way NOTES §42.1 says: on the list kept in the
repository, each package in a process of its own, into the folder it is
given, and never into the frozen dataset?

    python scripts/test_ingest_run.py

No network. The children here are stand-ins: small programs that take
the same seven arguments as the real child (run_ingest.WORKER) and then
do one thing each, by the package's name:
  ok-*          one row, one release, the package's metadata
  kill-always   kills itself, every time
  kill-once     kills itself the first time and is fine the second
  kill-dirty    leaves unpacked source behind, then kills itself
  boom          prints an error and exits with code 3
  alarm         reports that the package's own alarm went off
  stuck         sleeps past the parent's limit
Each stand-in also writes one line to a log when it starts, so the test
can count the tries and see their order.

What is expected:
  the list     500 names, each once; rank is the line's place; the first
               three, ranks 225 and 348, the last name and the sha256 of
               the names are those of the list of 1 Sep 2026; every one
               of the 351 packages in the published data file has the
               rank the file gives it; asking for 0 or 501 is refused.
  one run      seven packages, three at once. A killed package is not
               recorded in the first pass: it runs once more after all
               the others, alone, lowest rank first. kill-once then
               gives its row; kill-always and kill-dirty are failures of
               stage `killed` with the signal's number; boom is
               `pipeline` with the last line it printed; alarm and stuck
               are `timeout`. Every package is marked done, the parent
               wrote four files and nothing else, no child is left
               running, and the source the dirty child left is gone.
  the command  more packages than the list holds are refused. main()
               on three packages writes them; run again it has nothing
               to do and changes no file; with --restart it writes them
               again. On a Mac the blocked package is recorded as
               skipped and never started; on Linux it runs.
  the refusal  a folder with the holdout's manifest, and a folder whose
               changes.csv is the one a data file names as its source,
               are refused before anything is written or deleted, with
               --restart too; a folder of its own is free; a changes.csv
               with an older header is refused.
  the row      one package of two tiny versions, unpacked under a folder
               that is not data/sdists: the row's explanation still
               starts with data/sdists/, the unpacked source is deleted,
               and no folder named data appears.
  Ctrl-C       a run with two children that never end is interrupted:
               it stops within seconds, says so, leaves no child
               running, and has marked the package that had finished
               done and the two interrupted ones not.
"""

import contextlib
import csv
import hashlib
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
# the folder for unpacked source, and the file the result goes to.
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

def die():
    os.kill(os.getpid(), signal.SIGKILL)

if name == "kill-always":
    die()
if name == "kill-dirty":
    (sdists / name / "1.0").mkdir(parents=True)
    (sdists / name / "1.0" / "left.py").write_text("x = 1\n")
    die()
if name == "kill-once":
    flag = box / "kill-once.flag"
    if not flag.exists():
        flag.write_text("")
        die()
if name == "boom":
    print("Traceback (most recent call last):")
    print("ValueError: the stand-in broke on purpose")
    sys.exit(3)
if name.startswith("stuck"):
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
    try:
        _, printed = quiet(ri.main)
        return None, printed
    except SystemExit as e:
        return str(e), ""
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
    check("the source a killed child left is gone, and no child is running",
          ((files.sdists / "kill-dirty").exists(), len(ri._children)),
          (False, 0))
    check("the parent wrote its five files and nothing else",
          sorted(p.name for p in files.out.iterdir()
                 if p.name not in ("tries.log", "pids.log", "kill-once.flag",
                                   "sdists")),
          ["changes.csv", "done.txt", "failures.csv", "packages.csv",
           "releases.csv"])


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
    check("a folder that does not exist yet is free",
          ri.frozen_reasons(tmp / "fresh"), [])
    check("the published data file names four source files",
          sorted(ri.published_hashes().values()),
          ["data/changes.csv", "data/packages.csv", "data/releases.csv",
           "data/usage.csv"])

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

    def write(version, body):
        root = sdists / "tiny" / version / f"tiny-{version}"
        (root / "tiny").mkdir(parents=True)
        (root / "tiny" / "__init__.py").write_text(body)
        return root

    releases = [{"version": v, "url": f"local:{v}",
                 "uploaded": f"2026-12-0{i + 1}T00:00:00"}
                for i, v in enumerate(("1.0", "2.0"))]
    bodies = {"local:1.0": "def keep():\n    return 1\n\n\n"
                           "def gone():\n    return 2\n",
              "local:2.0": "def keep():\n    return 1\n"}
    real = (ri.list_releases_with_meta, ri.download_and_extract)
    ri.list_releases_with_meta = lambda name, last_n: (
        releases, {"github_repo": None}, [])
    ri.download_and_extract = lambda url, dest: write(
        pathlib.Path(dest).name, bodies[url])
    cwd = os.getcwd()
    try:
        # From outside the run's folder griffe writes the path in full.
        outside = ri.process_package("tiny", 7, 6, 60, sdists)[0]
        # From a folder above it griffe writes the path relative to that.
        os.chdir(tmp)
        rows, fails, meta, rels = ri.process_package("tiny", 7, 6, 60, sdists)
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
    check("the same row whether the run is started above its folder or "
          "outside it",
          outside, rows)
    check("the releases: the first has no baseline, the second was analysed",
          [(r["version"], r["status"], r["n_changes"]) for r in rels],
          [("1.0", "no_baseline", ""), ("2.0", "analysed", 1)])
    check("no failure, the unpacked source is deleted, no folder named data",
          (fails, (sdists / "tiny").exists(), (tmp / "data").exists()),
          ([], False, False))
    check("only the unpack folder at the start is rewritten",
          [ri.canonical_location(text, ["/r/sdists", "r/sdists"]) for text in
           ("/r/sdists/p/1/x.py:3: f: gone", "r/sdists/p/1/x.py:3: f: gone",
            "/r/sdists2/p/1/x.py:3: f: gone", "see /r/sdists/p/1/x.py:3")]
          + [ri.canonical_location("data/sdists/p/1/x.py:3: f: gone",
                                   ri.unpack_forms(pathlib.Path("data/sdists")))],
          ["data/sdists/p/1/x.py:3: f: gone", "data/sdists/p/1/x.py:3: f: gone",
           "/r/sdists2/p/1/x.py:3: f: gone", "see /r/sdists/p/1/x.py:3",
           "data/sdists/p/1/x.py:3: f: gone"])


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def case_interrupt(tmp):
    print("\n6. CTRL-C STOPS THE CHILDREN TOO")
    out = tmp / "interrupted"
    out.mkdir()
    driver = subprocess.Popen(
        [sys.executable, __file__, "--driver", str(out)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    deadline = time.time() + 30
    # ok-a is through and the two that never end have both started.
    while time.time() < deadline and not (
            lines(out / "done.txt") == ["ok-a"]
            and len(lines(out / "pids.log")) == 3):
        time.sleep(0.1)
    started = lines(out / "tries.log")
    pids = [int(x) for x in lines(out / "pids.log")]
    driver.send_signal(signal.SIGINT)
    begin = time.time()
    try:
        printed, _ = driver.communicate(timeout=30)
        seconds = time.time() - begin
    except subprocess.TimeoutExpired:
        driver.kill()
        printed, seconds = driver.communicate()[0], None
    time.sleep(0.3)
    check("the three had started, and the run ends within 10 seconds of Ctrl-C",
          (sorted(started), seconds is not None and seconds < 10),
          (["ok-a", "stuck-1", "stuck-2"], True))
    check("it says that it is stopping, and ends without an error",
          ("Stopping" in printed, "Traceback" in printed, driver.returncode),
          (True, False, 0))
    check("no child is left running",
          [alive(pid) for pid in pids], [False, False, False])
    check("the finished package is marked done, the interrupted two are not, "
          "and the third stuck one never started",
          (lines(out / "done.txt"), lines(out / "tries.log").count("stuck-3")),
          (["ok-a"], 0))


def driver(out):
    """What case_interrupt starts: a run of four packages, two at once."""
    files = ri.RunFiles(pathlib.Path(out))
    packages = [{"name": n, "rank": i + 1} for i, n in
                enumerate(["ok-a", "stuck-1", "stuck-2", "stuck-3"])]
    ri.run(packages, files, workers=2, timeout_s=50, worker=STAND_IN)


def main():
    if sys.argv[1:2] == ["--driver"]:
        return driver(sys.argv[2])
    case_list()
    with tempfile.TemporaryDirectory() as name:
        # Resolved, so that a folder inside it is below the working
        # directory on a Mac too, where the temp folder is behind a link.
        tmp = pathlib.Path(name).resolve()
        case_run(tmp)
        case_command(tmp)
        case_refusal(tmp)
        case_row(tmp)
        case_interrupt(tmp)

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. A run uses the list in the repository, loses "
          "only the package\nwhose process is killed, and does not write "
          "into the frozen dataset.")


if __name__ == "__main__":
    main()
