"""
Does the ingest run the way NOTES §42 says: on the list kept in the
repository, each package in a process of its own, into the folder it is
given, never into the frozen dataset, and with no child left behind?

    python scripts/test_ingest_run.py

No network. The children here are stand-ins, except in case 7: small
programs that take the real child's arguments (run_ingest.WORKER; the
ninth, what the dataset holds of the package, is empty here and has its
own test, scripts/test_ingest_held.py) and then do one thing each, by
the package's name:
  ok-*          one row, one release with the version it was compared
                with, one parameter list, the package's metadata
  kill-always   kills itself, every time
  kill-once     kills itself the first time and is fine the second
  kill-dirty    leaves unpacked source behind, then kills itself
  boom          prints an error and exits with code 3
  boom-path     the same, and the error names the folder the source is
                unpacked into
  slow-told     tells the run that its limit is 6 seconds now, and takes 3
  slow-untold   takes 3 seconds and tells the run nothing
  slow-past     tells the run that its limit is 2 seconds, and takes 8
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
               wrote its six files, how long each was at the last
               finished package, and nothing else (signatures.csv
               among them, with the pipeline's header and one list
               for each of the three; releases.csv with the version
               each release was compared with), no child is left
               running, the source the dirty child left is gone, every
               child was told which process started it, each second
               try had nothing running beside it, what the child that
               ended with an error printed is shown, and Ctrl-C,
               SIGTERM and SIGHUP are afterwards handled as before.
               They are also left as they were by a run that cannot
               make its temp folder.
  the command  more packages than the list holds are refused. main()
               on three packages writes them; run again it has nothing
               to do and changes no file, also when the folder is typed
               through one that does not exist (cmd/new/..); with
               --restart it writes them again, the parameter lists
               too, and the earlier ones are gone. On a Mac the blocked
               package is recorded as skipped and never started; on
               Linux it runs.
  the refusal  a folder with the holdout's manifest is refused before
               anything is written or deleted: by the command, with
               --restart too, and by run(). It is refused as well when
               it is typed through a folder that does not exist yet
               (frozen/new/..), and that folder is not made. A folder
               whose changes.csv is the one a data file names as its
               source is a reason for frozen_reasons(), with the
               test's own data file. Each of the six conditions is a
               reason by itself: holdout.csv or holdout_manifest.csv
               being there, and changes.csv, releases.csv,
               packages.csv or usage.csv having the sha256 the data
               file names. A folder of its own is free; a changes.csv
               with an older header is refused, and so is a
               releases.csv from before it had version_from and a
               signatures.csv with other columns, each named and each
               kept as it was, with nothing beside it but the lock. A
               data file that is
               missing or cannot be read is told apart from one that
               names no file, and the command says so.
               process_package has no default folder. The command is
               never called here with the real child: the test's own
               call of it refuses to, so that a refusal that failed
               could not start an ingest.
  the row      one package of two tiny versions, unpacked under a folder
               that is not data/sdists and is not there yet: the row's
               explanation still starts with data/sdists/, the unpacked
               source is deleted, no folder named data appears, and the
               working directory is afterwards where it was. Its second
               release says it was compared with the first; the first,
               which has no baseline, names none. No parameter changed,
               so there is no parameter list. A folder
               that a killed try of the package left is in no one's
               way. The row is the same when the
               run is started outside its folder, when the folder is
               reached through a link, with .. in its path, and from
               inside the unpack folder. A namespace package that loses
               an inner one gives a row whose place is a folder, from
               outside the run's folder too. A version that has no
               module named like the package makes its pair fail, and
               the package's folder is not taken for that module. Only
               a path that lies in the unpack folder is rewritten.
  stopping     no child outlives the run. A run with two children that
               never end is stopped with Ctrl-C (twice, 0.05 seconds
               apart), with SIGTERM and with SIGHUP: each time it ends
               within seconds, says so, reports that it was stopped,
               leaves no child running, has marked the package that had
               finished done and the two that ran not, has started no
               child for the fourth, and has put the three signals back.
               The same when the run's output is gone at that moment: a
               pipe whose reader has ended (as with | tee after Ctrl-C)
               and a terminal that was closed. The run can then not say
               that it was stopped, and still stops its children and
               returns that it was. Ctrl-C while a second try runs
               stops that child too. Stopped while a killed package
               waits for its second try, the run ends, does not mark
               that package done and does not hand it to the pool
               again. A SIGHUP that was being ignored when the run
               began, as under nohup, does not stop it. A run that
               fails itself while it writes ends with that error, at
               once, and leaves no child; so does a run whose pool
               cannot take a second package. run_child interrupted
               where it waits stops its child first. A run that is
               killed outright can stop nothing: its children notice
               within seconds, delete what they unpacked and end.
               kill_group sends nothing to a child that has ended. The
               command, stopped with SIGTERM, says that its run was
               stopped and ends with code 130; with its output gone it
               ends with another code that is not 0. At its end the
               test stops every run and stand-in that is still going,
               and counts that as a failure.
  the real     the text of the real child (run_ingest.WORKER) is started
  child        as a run starts it, in a pretend repository where the two
               functions that use the network are replaced by an unpack
               of two tiny versions, and with the folder for the source
               named relative to the working directory. It gives the
               row, was told which process started it, worked in the
               package's own folder and had no entry for the working
               directory on its import path. When the process that
               started it is killed outright, it ends by itself within
               seconds and deletes what it had unpacked.

  a kill's     a run that is killed after it wrote a package's rows and
  leftovers    before it wrote the package's name, and one killed after
               the name and before the files' lengths: the rerun takes
               out what was written after the last finished package,
               says so, and ends with every package's rows once, byte
               for byte what a run that was never killed leaves. Half a
               line at the end of a file goes the same way, and a file
               that was not there at the last finished package is
               removed. The lengths are written down also when the
               only thing a run did was to leave a package out on a
               Mac. A folder with a file shorter than written down,
               one of its files gone, or lengths that cannot be read is
               refused and left as it is. A folder without the lengths
               is carried on as before.
  one run at   while a run is alive in a folder, a second one is
  a time       refused there and changes nothing, with --restart too;
               when the first has ended the folder is free again.
  the          a failure's message does not name this machine's
  machine's    folders: the unpack folder is data/sdists, the repository
  folders      and the home folder are named as such, the longest first.
               So for a download that fails and for a child that broke.
  a long       the limit is for one window of releases: a chain of 7
  chain        with windows of 6 gets two limits, 136 get 23. The
               package's own alarm is set again once its chain is
               known, and the run is told. A child that told the run of
               a longer limit is not killed at the first one; one that
               did not, or that runs past the longer one too, is, and
               the failure names the limit that held. The real child
               does tell: the same package finishes with windows of 2,
               under a run that would have killed it at the first
               limit, and times out with a window of 6.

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
import json
import os
import pathlib
import pty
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
if name == "boom-path":
    print("FileNotFoundError: " + str(sdists.resolve() / name / "x.py")
          + " under " + sys.argv[1])
    sys.exit(3)
if name.startswith("slow-"):
    told, takes = {"slow-told": (6, 3), "slow-untold": (0, 3),
                   "slow-past": (2, 8)}[name]
    if told:
        with open(result + ".limit", "w") as f:
            f.write(str(told))
    time.sleep(takes)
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
               "meta": [{"package": name, "not_picked_up": "",
                         "download_rank": rank,
                         "github_repo": None}],
               "rels": [{"package": name, "version": "2.0",
                         "released_at": "2026-12-01", "status": "analysed",
                         "n_changes": 1, "version_from": "1.0"}],
               "sigs": [{"package": name, "version_from": "1.0",
                         "version_to": "2.0", "symbol": name + ".f",
                         "old_parameters": "[]", "new_parameters": "[]"}]}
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


def contents(folder):
    """What a folder holds: each file's bytes, and "a folder" for a folder."""
    return {p.name: p.read_bytes() if p.is_file() else "a folder"
            for p in folder.iterdir()}


def quiet(fn, *args, **kw):
    """Call fn with its printing swallowed. Returns (result, what it printed)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = fn(*args, **kw)
    return result, out.getvalue()


def run_main(argv):
    """main() with these arguments. Returns (exit message or None, printed)."""
    if ri.WORKER is not STAND_IN:
        # Whatever a case lets through or gets wrong, the command is not
        # to start an ingest from here.
        raise RuntimeError("the test calls the command with stand-in "
                           "children only")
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
    check("releases.csv has the pipeline's header, and each release says "
          "which version it was compared with",
          (lines(files.releases)[0].split(","),
           sorted(column(files.releases, "version_from"))),
          (ri.RELEASE_COLS, ["1.0", "1.0", "1.0"]))
    check("signatures.csv has the pipeline's header and the parameter list "
          "of each of the three",
          (lines(files.signatures)[0].split(","),
           sorted((r["package"], r["symbol"], r["old_parameters"])
                  for r in table(files.signatures))),
          (ri.SIGNATURE_COLS,
           [("kill-once", "kill-once.f", "[]"), ("ok-a", "ok-a.f", "[]"),
            ("ok-b", "ok-b.f", "[]")]))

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
    check("the source a killed child left is gone, the run knows of no "
          "child any more, and none of the eleven processes is alive",
          ((files.sdists / "kill-dirty").exists(), len(ri._children),
           len(pids_of(files.out)), none_alive(pids_of(files.out))),
          (False, 0, 11, True))
    check("the parent wrote its six files, how long each was at the last "
          "finished package, and nothing else",
          sorted(p.name for p in files.out.iterdir()
                 if p.suffix not in (".log", ".flag")
                 and p.name not in ("sdists", "running")),
          ["changes.csv", "done.txt", "failures.csv", "packages.csv",
           "releases.csv", "signatures.csv", "written.json"])
    check("and the lengths written down are the files' own",
          json.loads((files.out / "written.json").read_text()),
          {name: (files.out / name).stat().st_size
           for name in ("changes.csv", "done.txt", "failures.csv",
                        "packages.csv", "releases.csv", "signatures.csv")})
    check("every child is told which process started it, and the run "
          "does not report that it was stopped",
          (set(lines(files.out / "parents.log")), counts["interrupted"]),
          ({str(os.getpid())}, False))
    check("the run leaves Ctrl-C, SIGTERM and SIGHUP as it found them",
          [signal.getsignal(sig) for sig in three], handlers)

    def no_room(*args, **kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")

    real_temp, ri.tempfile.TemporaryDirectory = (
        ri.tempfile.TemporaryDirectory, no_room)
    try:
        ri.run(packages[:1], ri.RunFiles(tmp / "no-temp"), worker=STAND_IN)
        raised = None
    except OSError as e:
        raised = e.errno
    finally:
        ri.tempfile.TemporaryDirectory = real_temp
    check("a run that cannot make its temp folder ends with that error, "
          "starts no child, and leaves the three signals as it found them",
          (raised, (tmp / "no-temp").exists(),
           [signal.getsignal(sig) for sig in three] == handlers),
          (errno.ENOSPC, False, True))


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
        check("and the parameter lists of all three are written",
              sorted(column(out / "signatures.csv", "package")),
              ["ok-a", "ok-b", "transformers"])
        before = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
        stop, printed = run_main(args)
        after = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
        check("run again: nothing to do, no file changed",
              (stop, "3 already done, 0 to go" in printed, after == before),
              (None, True, True))
        # The same folder, typed through one that is not there. As typed
        # it cannot be read, and the first file written would make it
        # this folder: the three packages would be done a second time.
        stop, printed = run_main(args[:-1] + [str(out / "new" / "..")])
        after = {p.name: p.read_bytes() for p in out.iterdir() if p.is_file()}
        check("the folder typed with .. through one that does not exist: "
              "it is the same folder, nothing to do, and no folder is made",
              (stop, "3 already done, 0 to go" in printed, after == before,
               (out / "new").exists()),
              (None, True, True, False))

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
        check("--restart writes the parameter lists again and the earlier "
              "ones are gone: two packages' lists, not five",
              sorted(column(out / "signatures.csv", "package")),
              ["ok-a", "ok-b"])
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
    # let through, the children it starts must be stand-ins, not an
    # ingest; run_main() does not call the command otherwise.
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
    before = contents(frozen)
    stops = [run_main(["--packages", "2", "--out", str(frozen)] + extra)[0]
             for extra in ([], ["--restart"])]
    check("a folder with the holdout's manifest: refused, with --restart too",
          [s is not None and "frozen dataset" in s
           and "holdout_manifest.csv" in s and "--out" in s for s in stops],
          [True, True])
    check("and nothing in it was written or deleted",
          contents(frozen), before)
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
           contents(frozen) == before),
          (True, True))
    check("process_package has no default folder to unpack into",
          inspect.signature(ri.process_package).parameters["sdists"].default
          is inspect.Parameter.empty, True)

    # The same folder, typed through one that does not exist yet. As
    # typed, nothing can be read through it; the first file written
    # would make frozen/new, and from then on the path is frozen/.
    spelled = frozen / "new" / ".."
    stops = [run_main(["--packages", "2", "--out", str(spelled)] + extra)[0]
             for extra in ([], ["--restart"])]
    try:
        ri.run([{"name": "ok-a", "rank": 1}], ri.RunFiles(spelled),
               worker=STAND_IN)
        raised = None
    except ValueError as e:
        raised = str(e)
    check("the frozen folder typed with .. through a folder that does not "
          "exist: refused by frozen_reasons(), by the command, with "
          "--restart too, and by run()",
          ([r.split(" ")[0].rsplit("/", 1)[-1]
            for r in ri.frozen_reasons(spelled)],
           [s is not None and "holdout_manifest.csv" in s for s in stops],
           raised is not None and "holdout_manifest.csv" in raised),
          (["holdout_manifest.csv"], [True, True], True))
    check("and nothing in it was written, deleted or made",
          contents(frozen), before)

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

    # A data file that is not there, or is not a database, and one that
    # can be read and names no file.
    missing = tmp / "no such file.sqlite"
    broken = tmp / "not a database.sqlite"
    broken.write_text("this is not a database\n")
    empty = tmp / "names nothing.sqlite"
    con = sqlite3.connect(empty)
    con.execute("CREATE TABLE manifest (key TEXT PRIMARY KEY, value TEXT)")
    con.execute("INSERT INTO manifest VALUES ('n_packages', '0')")
    con.commit()
    con.close()
    check("a data file that is missing or cannot be read is told apart "
          "from one that names no file",
          [ri.published_hashes(missing), ri.published_hashes(broken),
           ri.published_hashes(empty)],
          [None, None, {}])
    # These two calls of the command are let through on purpose, and
    # each starts a child for the first package of the real list.
    stop_read, printed_read = run_main(
        ["--packages", "1", "--out", str(tmp / "with-data-file")])
    real_bundle, ri.BUNDLE = ri.BUNDLE, missing
    try:
        stop_unread, printed_unread = run_main(
            ["--packages", "1", "--out", str(tmp / "without-data-file")])
    finally:
        ri.BUNDLE = real_bundle
    check("the command says that the data file could not be read, and "
          "only when it could not; the child it starts each time is a "
          "stand-in",
          (stop_read, "could not be read" in printed_read,
           stop_unread, "could not be read" in printed_unread,
           [lines(tmp / folder / "tries.log")
            for folder in ("with-data-file", "without-data-file")]),
          (None, False, None, True, [["boto3"], ["boto3"]]))

    older = tmp / "older"
    older.mkdir()
    (older / "changes.csv").write_text("package,symbol,kind\nx,x.f,OBJECT_REMOVED\n")
    stop, _ = run_main(["--packages", "2", "--out", str(older)])
    check("a changes.csv with an older header is refused, and kept",
          (stop is not None and "older version" in stop,
           lines(older / "changes.csv")[0]),
          (True, "package,symbol,kind"))

    # The two other files a run adds rows to. releases.csv had five
    # columns until 26 Dec 2026; signatures.csv is new, so any other
    # header is not this pipeline's.
    headers = {"releases.csv": "package,version,released_at,status,n_changes",
               "signatures.csv": "package,symbol"}
    got = {}
    for name, header in headers.items():
        folder = tmp / ("older-" + name)
        folder.mkdir()
        (folder / name).write_text(header + "\n")
        stop, _ = run_main(["--packages", "2", "--out", str(folder)])
        got[name] = (stop is not None and "older version" in stop,
                     stop is not None and stop.split(" was written")[0]
                     .endswith(name),
                     (folder / name).read_text(),
                     sorted(q.name for q in folder.iterdir()))
    check("a releases.csv from before version_from and a signatures.csv "
          "with other columns are refused too: each is named, kept as it "
          "was, and nothing is written beside it but the lock",
          got,
          {name: (True, True, header + "\n", sorted([name, "run.lock"]))
           for name, header in headers.items()})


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
    (tmp / "link").symlink_to(tmp / "elsewhere", target_is_directory=True)
    (tmp / "work" / "deep").mkdir(parents=True)
    cwd = os.getcwd()
    try:
        # Started outside the run's folder, which is not there yet: a
        # new run folder has no sdists folder in it.
        there_before = (tmp / "elsewhere").exists()
        outside = ri.process_package("tiny", 7, 6, 60, sdists)[0]
        back = os.getcwd()
        # What a try of the package can leave when its process is killed
        # and nothing has cleared up after it.
        (sdists / "tiny" / "0.9" / "tiny-0.9").mkdir(parents=True)
        (sdists / "tiny" / "0.9" / "tiny-0.9" / "old.py").write_text("x = 1\n")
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
        rows, fails, meta, rels, sigs, _left = ri.process_package(
            "tiny", 7, 6, 60, sdists)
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
    check("the second says it was compared with the first, the first names "
          "no version, and no parameter changed, so there is no list",
          ([r["version_from"] for r in rels], sigs),
          (["", "1.0"], []))
    check("no failure, the unpacked source is deleted, no folder named data, "
          "and the working directory is where it was",
          (fails, (sdists / "tiny").exists(), (tmp / "data").exists(),
           back == cwd),
          ([], False, False, True))
    check("the folder to unpack into was made by the first call, and the "
          "folder a killed try had left was no obstacle to the next",
          (there_before, sdists.is_dir(), linked == rows),
          (False, True, True))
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
    check("a pair that failed names no version it was compared with, and "
          "has no parameter list",
          [([r["version_from"] for r in found[3]], found[4])
           for found in missing],
          [(["", ""], [])] * 2)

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


THREE = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)

# Every run that start_run has started, so that the end of the test can
# stop one that a failed case left going.
_runs = []


def start_run(tmp, label, mode, names, output="pipe"):
    """
    Start a run of `names` in a process of its own (see `driver`).

    What it prints goes to a pipe that this test reads, or, with
    output="terminal", to a terminal of its own that the case can close.
    """
    out = tmp / label
    out.mkdir()
    cmd = [sys.executable, __file__, "--driver", mode, str(out),
           ",".join(names)]
    # Its temp folder is put inside `out`: a run that is killed cannot
    # delete it, and this way it goes when the test's own folder goes.
    env = dict(os.environ, TMPDIR=str(out))
    if output == "terminal":
        ours, its = pty.openpty()
        run = subprocess.Popen(cmd, stdout=its, stderr=its, env=env)
        os.close(its)
        run.terminal = ours
    else:
        run = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, env=env)
    _runs.append(run)
    return out, run


def wait_until(ready, what, seconds=30):
    """Wait for `ready`. A wait that runs out is a failure of its own."""
    deadline = time.time() + seconds
    while time.time() < deadline and not ready():
        time.sleep(0.1)
    if not ready():
        print(f"{FAIL}  waited {seconds} seconds in vain for {what}")
        failures.append("waiting for " + what)


def end_of(run, seconds=30):
    """(what the run printed, its exit code, the seconds until its end)"""
    begin = time.time()
    try:
        printed = run.communicate(timeout=seconds)[0]
        return printed, run.returncode, time.time() - begin
    except subprocess.TimeoutExpired:
        run.kill()
        return run.communicate()[0], None, None


def end_unread(run, seconds=30):
    """
    (the run's exit code, the seconds until its end), for a run whose
    output this test has closed and can no longer read.
    """
    begin = time.time()
    try:
        return run.wait(timeout=seconds), time.time() - begin
    except subprocess.TimeoutExpired:
        run.kill()
        run.wait()
        return None, None


def pids_of(out):
    return [int(x) for x in lines(out / "pids.log")]


def sweep(folder):
    """
    Kill every child that wrote its number into a pids.log under
    `folder` and is still running, and return how many there were. Each
    leads a session of its own. A number is not looked at more closely
    than that: it is taken for the child's own for as long as the test
    runs, which holds unless tens of thousands of processes are started
    on the machine in that time.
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


def clean_up(folder):
    """
    Stop what a failed case, or a stop of the test itself, has left
    going: first every run that start_run started and that has not
    ended, so that it starts nothing more, then every child that wrote
    its number into a pids.log under `folder`. Returns how many of each
    there were. A test that is killed outright does not get here; the
    stand-ins it leaves end by themselves within a minute.
    """
    runs = 0
    for run in _runs:
        if run.poll() is None:
            run.kill()
            run.wait()
            runs += 1
    return runs, sweep(folder)


def none_alive(pids, within=0.0):
    """True when no process of `pids` is alive, looking for `within` seconds."""
    deadline = time.time() + within
    while any(alive(pid) for pid in pids) and time.time() < deadline:
        time.sleep(0.2)
    return not any(alive(pid) for pid in pids)


def case_stopped(tmp):
    print("\n6. NO CHILD OUTLIVES THE RUN")
    four = ["ok-a", "stuck-1", "stuck-2", "stuck-3"]
    stopped = ["interrupted=True", "handlers_back=True"]

    def two_stuck(out):         # ok-a is through, two that never end run
        return lambda: (lines(out / "done.txt") == ["ok-a"]
                        and len(lines(out / "pids.log")) == 3)

    for label, sigs in (("Ctrl-C, twice", (signal.SIGINT, signal.SIGINT)),
                        ("SIGTERM, a plain kill", (signal.SIGTERM,)),
                        ("SIGHUP", (signal.SIGHUP,))):
        out, run = start_run(tmp, "stop-" + sigs[0].name, "run", four)
        wait_until(two_stuck(out), "two children that never end")
        pids = pids_of(out)
        for sig in sigs:
            run.send_signal(sig)
            time.sleep(0.05)
        printed, code, seconds = end_of(run)
        check(f"{label}: the run ends within 10 seconds, says that it was "
              f"stopped and returns that it was, with no error, and the "
              f"three signals are handled as before it",
              (seconds is not None and seconds < 10, "Stopped: " in printed,
               lines(out / "ended.txt"), "Traceback" in printed, code),
              (True, True, stopped, False, 0))
        check(f"{label}: no child is left, the finished package is done, "
              f"the two that ran are not, and no child was started for "
              f"the fourth",
              (none_alive(pids, 1), lines(out / "done.txt"),
               sorted(lines(out / "started.log"))),
              (True, ["ok-a"], ["ok-a", "stuck-1", "stuck-2"]))

    # The same stop when nothing can be printed any more. The line that
    # says the run was stopped then fails, and that must not take the
    # stopping of the children with it.
    for label, output, sig in (
            ("Ctrl-C when the run's output is a pipe whose reader has "
             "ended, as with | tee", "pipe", signal.SIGINT),
            ("SIGHUP when the terminal the run prints to has been closed",
             "terminal", signal.SIGHUP)):
        out, run = start_run(tmp, "gone-" + output, "run", four, output)
        wait_until(two_stuck(out), "two children that never end")
        pids = pids_of(out)
        if output == "pipe":
            run.stdout.close()
        else:
            os.close(run.terminal)
        run.send_signal(sig)
        code, seconds = end_unread(run)
        check(f"{label}: the run still ends within 10 seconds and returns "
              f"that it was stopped, no child is left, the finished "
              f"package is done, and no child was started for the fourth",
              (seconds is not None and seconds < 10, lines(out / "ended.txt"),
               none_alive(pids, 1), lines(out / "done.txt"),
               sorted(lines(out / "started.log"))),
              (True, stopped, True, ["ok-a"],
               ["ok-a", "stuck-1", "stuck-2"]))

    out, run = start_run(tmp, "stop-second", "run", ["ok-a", "kill-then-stuck"])
    wait_until(lambda: len(lines(out / "pids.log")) == 3,
               "the second try of the killed package")
    run.send_signal(signal.SIGINT)
    printed, code, seconds = end_of(run)
    pids = pids_of(out)
    check("Ctrl-C while a second try runs: the run ends, and that child "
          "is stopped too",
          (seconds is not None and seconds < 10, lines(out / "ended.txt"),
           lines(out / "started.log").count("kill-then-stuck"), len(pids),
           none_alive(pids, 1), lines(out / "done.txt")),
          (True, stopped, 2, 3, True, ["ok-a"]))

    out, run = start_run(tmp, "stop-first", "run",
                         ["kill-always", "ok-a", "stuck-1"])
    wait_until(lambda: lines(out / "done.txt") == ["ok-a"]
               and len(lines(out / "pids.log")) == 3,
               "one package done, one killed and one that never ends")
    time.sleep(0.5)     # the run has taken note of the kill by now
    run.send_signal(signal.SIGTERM)
    printed, code, seconds = end_of(run)
    check("stopped while a killed package waits for its second try: the "
          "run ends, no child is left, that package is not marked done "
          "and is not handed to the pool a second time",
          (seconds is not None and seconds < 10, lines(out / "ended.txt"),
           printed.count("it runs once more at the end, alone"),
           none_alive(pids_of(out), 1), lines(out / "done.txt"),
           sorted(lines(out / "handed.log"))),
          (True, stopped, 1, True, ["ok-a"],
           ["kill-always", "ok-a", "stuck-1"]))

    out, run = start_run(tmp, "stop-nohup", "nohup", four)
    wait_until(two_stuck(out), "two children that never end")
    pids = pids_of(out)
    run.send_signal(signal.SIGHUP)
    time.sleep(1.5)
    after_hup = (run.poll(), sum(alive(pid) for pid in pids))
    run.send_signal(signal.SIGTERM)
    printed, code, seconds = end_of(run)
    check("a SIGHUP that was being ignored when the run began (nohup) does "
          "not stop it or its two children; SIGTERM then does, and SIGHUP "
          "is ignored afterwards as it was before",
          (after_hup, lines(out / "ended.txt"), none_alive(pids, 1)),
          ((None, 2), stopped, True))

    out, run = start_run(tmp, "stop-error", "error", four)
    printed, code, seconds = end_of(run)
    pids = pids_of(out)
    check("the run itself fails while it writes: it ends with the error "
          "and not after its children, none of them is left, and the "
          "three signals are handled as before it",
          (seconds is not None and seconds < 10, code,
           "No space left on device" in printed, lines(out / "ended.txt"),
           none_alive(pids, 1), "stuck-3" in lines(out / "started.log")),
          (True, 1, True, ["raised=OSError", "handlers_back=True"], True,
           False))

    # A pool that takes one package and cannot take a second, as when
    # the system lets no more threads be started. It says so only once
    # the first package's child runs, so that there is a child to stop.
    out = tmp / "no-thread"

    class OnePackage(ri.cf.ThreadPoolExecutor):
        def submit(self, fn, *args, **kwargs):
            if getattr(self, "taken", False):
                wait_until(lambda: lines(out / "tries.log") == ["stuck-1"],
                           "the first package's child")
                raise RuntimeError("can't start new thread")
            self.taken = True
            return super().submit(fn, *args, **kwargs)

    real_pool, ri.cf.ThreadPoolExecutor = ri.cf.ThreadPoolExecutor, OnePackage
    begin = time.time()
    try:
        quiet(ri.run, [{"name": "stuck-1", "rank": 1},
                       {"name": "stuck-2", "rank": 2}], ri.RunFiles(out),
              workers=2, timeout_s=50, worker=STAND_IN)
        raised = None
    except RuntimeError as e:
        raised = str(e)
    finally:
        ri.cf.ThreadPoolExecutor = real_pool
    check("the run's pool cannot take its second package: the run ends "
          "with that error within 10 seconds, and the child of the first "
          "is stopped",
          (raised, time.time() - begin < 10, lines(out / "tries.log"),
           none_alive(pids_of(out), 1)),
          ("can't start new thread", True, ["stuck-1"], True))

    out, run = start_run(tmp, "stop-one", "one-child", ["stuck-1"])
    wait_until(lambda: len(lines(out / "pids.log")) == 1, "the one child")
    pids = pids_of(out)
    run.send_signal(signal.SIGINT)
    printed, code, seconds = end_of(run)
    check("run_child interrupted where it waits: its child is stopped "
          "before the interrupt is passed on",
          (len(pids), "KeyboardInterrupt" in printed, none_alive(pids, 1)),
          (1, True, True))

    out, run = start_run(tmp, "stop-killed", "run", ["watch-1", "watch-2"])
    wait_until(lambda: len(lines(out / "watching.log")) == 2,
               "two children that watch for their run")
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
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]
    still = subprocess.Popen(sleeper, start_new_session=True)
    (left / "pids.log").write_text(f"{still.pid}\n")
    going = subprocess.Popen(sleeper)
    _runs.append(going)
    found = clean_up(left)
    still.wait()
    check("the test's own clean-up stops a run and a child that a failed "
          "case left going",
          (found, going.returncode, still.returncode, clean_up(left)),
          ((1, 1), -9, -9, (0, 0)))

    out, run = start_run(tmp, "stop-command", "command", four)
    wait_until(two_stuck(out), "two children that never end")
    pids = pids_of(out)
    run.send_signal(signal.SIGTERM)
    printed, code, seconds = end_of(run)
    check("the command, stopped with SIGTERM: it says that its run was "
          "stopped, ends with code 130 and leaves no child",
          ("Stopped: " in printed,
           "The run was stopped: 1 of 4 packages were finished in it."
           in printed, code, none_alive(pids, 1)),
          (True, True, 130, True))

    out, run = start_run(tmp, "gone-command", "command", four)
    wait_until(two_stuck(out), "two children that never end")
    pids = pids_of(out)
    run.stdout.close()
    run.send_signal(signal.SIGINT)
    code, seconds = end_unread(run)
    check("the command, stopped when its output is gone: it ends within "
          "10 seconds with a code that is not 0, and leaves no child",
          (seconds is not None and seconds < 10, code not in (0, None),
           none_alive(pids, 1), lines(out / "done.txt")),
          (True, True, True, ["ok-a"]))


# What the pretend repository has in the place of ml/ingest/run_ingest.py:
# the real module, loaded from its own file, with the two functions that
# use the network replaced before the child's text can call anything.
PRETEND = r"""
import importlib.util, json, os, pathlib, sys, time

spec = importlib.util.spec_from_file_location("run_ingest_itself", %(real)r)
real = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = real
spec.loader.exec_module(real)

box = pathlib.Path(sys.argv[6]).resolve().parent
box.mkdir(parents=True, exist_ok=True)
with open(box / "pids.log", "a") as f:
    f.write(str(os.getpid()) + "\n")

BODIES = {"1.0": "def keep():\n    return 1\n\n\ndef gone():\n    return 2\n",
          "2.0": "def keep():\n    return 1\n"}


def releases(name, last_n):
    # `long` has six releases whatever window is asked for, as a package
    # has in a run that starts from the published data.
    versions = (("1.0", "2.0", "3.0", "4.0", "5.0", "6.0") if name == "long"
                else ("1.0", "2.0"))
    found = [{"version": v, "url": "local:" + v,
              "uploaded": "2026-12-0%%dT00:00:00" %% (i + 1)}
             for i, v in enumerate(versions)]
    return found, {"github_repo": None}, []


def unpack(url, dest):
    dest = pathlib.Path(dest)
    name, version = dest.parent.name, dest.name
    root = dest / (name + "-" + version)
    (root / name).mkdir(parents=True)
    (root / name / "__init__.py").write_text(
        BODIES.get(version, BODIES["2.0"]))
    if name == "long":
        time.sleep(3)
    with open(box / "child.log", "a") as f:
        f.write(json.dumps({
            "cwd": os.getcwd(), "parent": sys.argv[8],
            "blank": "" in sys.path or "." in sys.path}) + "\n")
    if name == "hold":
        time.sleep(60)
    return root


real.list_releases_with_meta = releases
real.download_and_extract = unpack
PackageTimeout = real.PackageTimeout
process_package = real.process_package
watch_parent = real.watch_parent
"""


def pretend_repository(root):
    """
    A folder the real child can be started in, in the repository's place.

    Its ml.ingest.run_ingest is the real module with the network taken
    out (PRETEND); everything else of ml is the real code, found through
    the two packages' search paths. Were the replacing ever to fail, the
    import would fail with it and the child would end: there is no way
    from here to PyPI.
    """
    real = pathlib.Path(ri.__file__).resolve()
    (root / "ml" / "ingest").mkdir(parents=True)
    (root / "ml" / "__init__.py").write_text(
        f"__path__.append({str(real.parents[1])!r})\n")
    (root / "ml" / "ingest" / "__init__.py").write_text(
        f"__path__.append({str(real.parent)!r})\n")
    (root / "ml" / "ingest" / "run_ingest.py").write_text(
        PRETEND % {"real": str(real)})


def case_real_child(tmp):
    print("\n7. THE REAL CHILD'S TEXT, WITH THE NETWORK TAKEN OUT")
    pretend_repository(tmp / "pretend")

    out, run = start_run(tmp, "real-child", "real-child", ["tiny"])
    printed, code, seconds = end_of(run, 60)
    try:
        said = json.loads(printed.strip().splitlines()[-1])
    except (ValueError, IndexError):
        said = {"not a result": printed}
    seen = [json.loads(line) for line in lines(out / "child.log")]
    check("the real child, started as a run starts it, with the folder for "
          "the source named relative to the working directory: it gives "
          "the row, what each release was compared with and its parameter "
          "lists (none here), and leaves nothing unpacked",
          (code, said, (out / "sdists" / "tiny").exists()),
          (0, {"status": "ok", "symbols": ["tiny.gone"],
               "places": ["data/sdists/tiny/1.0/tiny-1.0/tiny/__init__.py"],
               "failures": [], "compared_with": ["", "1.0"], "lists": []},
           False))
    check("it was told which process started it, worked in the package's "
          "own folder, and had no entry for the working directory on its "
          "import path",
          (len(seen), sorted({(s["parent"], s["cwd"], s["blank"])
                              for s in seen})),
          (2, [(str(run.pid), os.path.realpath(out / "sdists" / "tiny"),
                False)]))

    said = {}
    for mode in ("real-long", "real-short"):
        out, run = start_run(tmp, mode, mode, ["long"])
        printed, code, seconds = end_of(run, 60)
        try:
            got = json.loads(printed.strip().splitlines()[-1])
        except (ValueError, IndexError):
            got = {"not a result": printed}
        said[mode] = (code, got.get("status"), got.get("failures"),
                      len(got.get("compared_with", [])))
    check("the real child with a chain of six releases that take six "
          "seconds to fetch and a limit of four: with windows of two it "
          "gives itself three limits and tells the run, which would have "
          "killed it at five seconds, and finishes with its six "
          "releases; with a window of six the limit holds and it times "
          "out, and says which limit",
          said,
          {"real-long": (0, "ok", [], 6),
           "real-short": (0, "timeout", {"limit": 4}, 0)})

    out, run = start_run(tmp, "real-killed", "real-child", ["hold"])
    wait_until(lambda: len(lines(out / "child.log")) == 2,
               "the real child to have unpacked both versions")
    pids = pids_of(out)
    unpacked = (out / "sdists" / "hold" / "1.0" / "hold-1.0").exists()
    run.send_signal(signal.SIGKILL)
    printed, code, seconds = end_of(run)
    check("the real child of a run that is killed outright: it ends by "
          "itself within 10 seconds and deletes what it had unpacked, "
          "though it has left the working directory the folder was named in",
          (code, unpacked, len(pids), none_alive(pids, 10),
           (out / "sdists" / "hold").exists()),
          (-9, True, 1, True, False))


def case_leftovers(tmp):
    print("\n8. WHAT A KILL LEAVES, ONE RUN AT A TIME, THE MACHINE'S FOLDERS, "
          "A LONG CHAIN")
    three = ["ok-a", "ok-b", "ok-c"]
    fixed = [{"name": n, "rank": i + 1}
             for i, n in enumerate(three + ["ok-d"])]
    real = (ri.get_fixed_packages, ri.WORKER, sys.platform, ri.GRACE_S)
    ri.get_fixed_packages = lambda limit=None: fixed[:limit]
    ri.WORKER = STAND_IN
    sys.platform = "linux"
    data = ("changes.csv", "releases.csv", "packages.csv", "signatures.csv",
            "done.txt")

    def kept(out):
        return {name: (out / name).read_bytes() for name in data
                if (out / name).exists()}

    def command(out, n=3, *more):
        return run_main(["--packages", str(n), "--workers", "1", "--out",
                         str(out), *more])

    try:
        never = tmp / "never-killed"
        command(never)
        whole = kept(never)

        out, run = start_run(tmp, "kill-mark", "kill-mark", three)
        _, code, _ = end_of(run)
        check("a run killed when it had written its second package's rows "
              "and not yet its name: the rows are there, the name is not",
              (code, lines(out / "done.txt"),
               column(out / "changes.csv", "package"),
               json.loads((out / "written.json").read_text())["changes.csv"]
               < (out / "changes.csv").stat().st_size),
              (-9, ["ok-a"], ["ok-a", "ok-b"], True))
        stop, printed = command(out)
        check("the rerun takes out what was written after the last "
              "finished package, says so, and ends with every package's "
              "rows once: byte for byte what a run that was never killed "
              "leaves",
              (stop, "is taken out again" in printed,
               "  changes.csv: " in printed, "  done.txt: " in printed,
               "1 already done, 2 to go" in printed, kept(out) == whole),
              (None, True, True, False, True, True))

        out, run = start_run(tmp, "kill-noted", "kill-noted", three)
        _, code, _ = end_of(run)
        check("a run killed when it had written the name and not yet how "
              "long the files are: the name is there",
              (code, lines(out / "done.txt")), (-9, ["ok-a", "ok-b"]))
        stop, printed = command(out)
        check("the rerun takes the name out with the rows, does the "
              "package again, and ends the same way",
              (stop, "  done.txt: 5 bytes" in printed,
               "1 already done, 2 to go" in printed, kept(out) == whole),
              (None, True, True, True))

        half = tmp / "half-a-line"
        command(half)
        with (half / "changes.csv").open("a") as f:
            f.write("ok-d,4,1.0")                       # half a row
        with (half / "releases.csv").open("a") as f:
            f.write("ok-d,2.0,2026-12-01,analysed,1,1.0\n")
        with (half / "failures.csv").open("a") as f:    # a file begun
            f.write("package,stage,detail,error_type,message\n"
                    "ok-d,killed,,KilledBySignal,x\n")
        stop, printed = command(half, 4)
        four = tmp / "never-killed-four"
        command(four, 4)
        check("half a line at the end of a file, a whole row with no name "
              "behind it, and a file that was not there at the last "
              "finished package: all taken out, and the fourth package's "
              "rows are written once, as in a run that was never killed",
              (stop, kept(half) == kept(four),
               (half / "failures.csv").exists(),
               column(half / "changes.csv", "package")),
              (None, True, False, ["ok-a", "ok-b", "ok-c", "ok-d"]))

        def refused(label, damage):
            folder = tmp / label
            command(folder)
            damage(folder)
            before = contents(folder)
            stop, _ = command(folder, 4)
            return ((stop or "").replace(str(folder) + "/", "")
                    .split(".\n")[0], contents(folder) == before)

        check("a folder with a name taken out of done.txt by hand, with a "
              "file gone, or with lengths that cannot be read is refused "
              "and left as it is",
              [refused("shorter", lambda f: (f / "done.txt").write_text(
                  "ok-a\nok-c\n")),
               refused("gone", lambda f: (f / "packages.csv").unlink()),
               refused("unread", lambda f: (f / "written.json").write_text(
                   "not lengths"))],
              [("done.txt is shorter than the run left it (10 bytes, 15 "
                "written down)", True),
               ("packages.csv is gone, and the run left it there", True),
               ("written.json cannot be read", True)])
        older = tmp / "no-lengths"
        command(older)
        (older / "written.json").unlink()
        with (older / "changes.csv").open("a") as f:
            f.write("ok-d,4,1.0")
        before = kept(older)
        stop, printed = command(older)
        check("a folder without the lengths, as a run before 26 Dec left "
              "it: nothing is taken out, and it is carried on as before",
              (stop, "taken out" in printed, kept(older) == before,
               "3 already done, 0 to go" in printed),
              (None, False, True, True))
        stop, _ = command(older, 3, "--restart")
        check("--restart begins again there, lengths and all",
              (stop, kept(older) == whole,
               (older / "written.json").exists()), (None, True, True))

        mac = tmp / "mac-only"
        ri.get_fixed_packages = lambda limit=None: [
            {"name": "transformers", "rank": 1}][:limit]
        sys.platform = "darwin"
        os.environ.pop("BREAKRANK_NO_SKIP", None)
        try:
            stop, _ = command(mac, 1)
        finally:
            ri.get_fixed_packages = lambda limit=None: fixed[:limit]
            sys.platform = "linux"
        check("on a Mac, a run whose only package is the one left out "
              "there: no child is started, and the lengths of what the "
              "run wrote for it are written down all the same",
              (stop, lines(mac / "done.txt"), lines(mac / "tries.log"),
               json.loads((mac / "written.json").read_text())),
              (None, ["transformers"], [],
               {"done.txt": 13,
                "failures.csv": (mac / "failures.csv").stat().st_size}))

        # One run at a time.
        out, run = start_run(tmp, "locked", "command",
                             ["ok-a", "stuck-1", "stuck-2"])
        wait_until(lambda: lines(out / "done.txt") == ["ok-a"]
                   and len(lines(out / "pids.log")) == 3,
                   "a run with two children that never end")
        before = kept(out)
        stops = [command(out)[0], command(out, 3, "--restart")[0]]
        check("while a run is alive in a folder, a second one is refused "
              "there, with --restart too, and changes nothing",
              ([s.split(". ")[0] if s else s for s in stops],
               kept(out) == before, (out / "run.lock").read_text()),
              ([f"Another run is writing to {out} (process {run.pid})"] * 2,
               True, f"process {run.pid}\n"))
        run.send_signal(signal.SIGTERM)
        end_of(run)
        stop, printed = command(out, 1)
        check("when the first has ended the folder is free again",
              (stop, "1 already done, 0 to go" in printed), (None, True))

        # The machine's folders.
        sdists = (tmp / "elsewhere" / "sdists").resolve()
        home = str(pathlib.Path.home())
        check("a message is written without this machine's folders: the "
              "unpack folder as data/sdists, the repository and the home "
              "folder by what they are",
              ri.local_free(f"no such file: '{sdists}/pkg/1.0/x.py', see "
                            f"{ri.ROOT}/ml/db.py and {home}/.cache/y",
                            sdists),
              "no such file: 'data/sdists/pkg/1.0/x.py', see "
              "<repository>/ml/db.py and ~/.cache/y")
        inside = ri.ROOT / "data" / "sdists"
        check("an unpack folder inside the repository is still "
              "data/sdists: the longest folder is taken first; and "
              "without one, only the other two are",
              (ri.local_free(f"{inside}/pkg/x.py", inside),
               ri.local_free(f"{inside}/pkg/x.py")),
              ("data/sdists/pkg/x.py", "<repository>/data/sdists/pkg/x.py"))

        releases = [{"version": v, "url": f"local:{v}",
                     "uploaded": f"2026-12-0{i + 1}T00:00:00"}
                    for i, v in enumerate(("1.0", "2.0", "3.0", "4.0", "5.0"))]

        def unpack(url, dest):
            raise RuntimeError(f"cannot unpack {pathlib.Path(dest)}")

        alarms, told = [], []
        real_two = (ri.list_releases_with_meta, ri.download_and_extract,
                    ri.signal.alarm)
        ri.list_releases_with_meta = lambda name, last_n: (
            releases[:last_n], {"github_repo": None}, [])
        ri.download_and_extract = unpack
        ri.signal.alarm = alarms.append
        try:
            fails = ri.process_package("tiny", 7, 2, 50, sdists)[1]
            ri.list_releases_with_meta = lambda name, last_n: (
                releases, {"github_repo": None}, [])
            ri.process_package("tiny", 7, 2, 50, sdists, None, told.append)
        finally:
            (ri.list_releases_with_meta, ri.download_and_extract,
             ri.signal.alarm) = real_two
        check("a download that fails with the unpack folder in its "
              "message: the failure row names data/sdists",
              sorted(f["message"] for f in fails),
              ["cannot unpack data/sdists/tiny/1.0",
               "cannot unpack data/sdists/tiny/2.0"])

        # A long chain.
        check("the limit is for one window of releases: up to 6 with "
              "windows of 6 one limit, 7 two, 136 twenty-three",
              [ri.limit_for(1800, n, 6) for n in (0, 2, 6, 7, 12, 13, 136)],
              [1800, 1800, 1800, 3600, 3600, 5400, 41400])
        check("the package's alarm is set at its start, set again once a "
              "chain longer than one window is known (5 releases, windows "
              "of 2: three limits), and the run is told; a chain of one "
              "window is left at the first limit and nothing is told",
              (alarms, told), ([50, 0, 50, 150, 0], [150]))

        ri.GRACE_S = 1
        slow = [{"name": n, "rank": i + 1} for i, n in enumerate(
            ["slow-told", "slow-untold", "slow-past", "boom-path"])]
        files = ri.RunFiles(tmp / "slow")
        began = time.time()
        counts, _ = quiet(ri.run, slow, files, workers=4, timeout_s=1,
                          worker=STAND_IN)
        took = time.time() - began
        said = {r["package"]: (r["stage"], r["message"])
                for r in table(files.failures)}
        check("a child that told the run of a longer limit is not killed "
              "at the first one and gives its row; one that told nothing "
              "is; one that runs past the longer limit is killed at that "
              "one; each failure names the limit that held",
              (column(files.changes, "package"), counts["timeout"],
               said["slow-untold"], said["slow-past"], took < 7.5),
              (["slow-told"], ["slow-untold", "slow-past"],
               ("timeout", "exceeded 1s"), ("timeout", "exceeded 2s"), True))
        check("and a child that broke with this machine's folders in its "
              "last line: the failure row names neither",
              said["boom-path"],
              ("pipeline", "FileNotFoundError: data/sdists/boom-path/x.py "
                           "under <repository>"))
    finally:
        (ri.get_fixed_packages, ri.WORKER, sys.platform, ri.GRACE_S) = real


def driver(mode, out, names):
    """
    What cases 6 and 7 start, in a process of its own: a run of these
    packages, two at once.
      run         nothing else
      nohup       SIGHUP is being ignored when the run begins
      error       the run fails itself when it marks its first package done
      command     the run is started by the command, main()
      kill-mark   the command, one package at a time, killed outright
                  when it has written the rows of its second package
                  and is about to write its name
      kill-noted  the same, killed when it has written the name and is
                  about to write down how long the files are
      one-child   no run: one child, waited for in the main thread
      real-child  no run: one child with the real child's text, in the
                  pretend repository beside `out`
      real-long   the same with windows of 2 releases and a limit of 4
                  seconds, and a run that waits one second past a limit
                  before it kills
      real-short  the same with a window of 6 releases and that limit,
                  and a run that leaves the child time to say so itself
    Three files are written for the cases to read, because some of them
    take the run's output away: handed.log, a package's name each time
    it is handed to the pool; started.log, its name each time a child
    is started for it; and ended.txt, what run() returned or raised and
    whether the three signals are handled as they were before it.
    """
    # This script may itself have been started with Ctrl-C or SIGHUP
    # ignored (in the background of a script, under nohup), and a process
    # passes that on. The cases send these signals, so they are set here.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGHUP, signal.SIG_DFL)
    out = pathlib.Path(out)
    files = ri.RunFiles(out)
    packages = [{"name": n, "rank": i + 1}
                for i, n in enumerate(names.split(","))]

    def write_down(log, name):
        with open(out / log, "a") as f:
            f.write(name + "\n")

    real_submit, real_child = ri.cf.ThreadPoolExecutor.submit, ri.run_child

    def submit(pool, fn, pkg, *args, **kwargs):
        write_down("handed.log", pkg["name"])
        return real_submit(pool, fn, pkg, *args, **kwargs)

    def run_child(pkg, *args, **kwargs):
        write_down("started.log", pkg["name"])
        return real_child(pkg, *args, **kwargs)

    ri.cf.ThreadPoolExecutor.submit, ri.run_child = submit, run_child

    if mode == "one-child":
        ri.run_child(packages[0], 6, 50, files.sdists, files.out, STAND_IN)
        return
    if mode in ("real-child", "real-long", "real-short"):
        # As with a relative --out: the folder for the source is named
        # from the working directory, which the child then leaves.
        os.chdir(out)
        ri.ROOT = out.parent / "pretend"
        window, limit, ri.GRACE_S = {
            "real-child": (6, 50, ri.GRACE_S), "real-long": (2, 4, 1),
            "real-short": (6, 4, 20)}[mode]
        status, payload = ri.run_child(packages[0], window, limit,
                                       pathlib.Path("sdists"), out, ri.WORKER)
        rows = payload.get("rows", [])
        print(json.dumps({
            "status": status, "symbols": [r["symbol"] for r in rows],
            "places": [r["explanation"].split(":")[0] for r in rows],
            "failures": payload.get("failures", payload),
            "compared_with": [r.get("version_from", "no such key")
                              for r in payload.get("rels", [])],
            "lists": payload.get("sigs", "no such key")}))
        return
    if mode in ("kill-mark", "kill-noted"):
        real_mark, real_note = ri.mark_done, ri.note_written
        second = packages[1]["name"]

        def die():
            os.kill(os.getpid(), signal.SIGKILL)

        def mark(done, package):
            if package == second and mode == "kill-mark":
                die()
            real_mark(done, package)

        def note(run_files):
            if mode == "kill-noted" and second in ri.load_done(run_files.done):
                die()
            real_note(run_files)

        ri.mark_done, ri.note_written = mark, note
    if mode in ("command", "kill-mark", "kill-noted"):
        ri.get_fixed_packages = lambda limit=None: packages[:limit]
        ri.WORKER = STAND_IN
        sys.argv = ["run_ingest.py", "--packages", str(len(packages)),
                    "--workers", "2" if mode == "command" else "1",
                    "--out", str(out)]
        ri.main()
        return
    if mode == "nohup":
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
    if mode == "error":
        def full(done, package):
            raise OSError(errno.ENOSPC, "No space left on device")
        ri.mark_done = full
    before = [signal.getsignal(sig) for sig in THREE]
    said = "nothing"
    try:
        counts = ri.run(packages, files, workers=2, timeout_s=50,
                        worker=STAND_IN)
        said = f"interrupted={counts['interrupted']}"
    except BaseException as e:
        said = f"raised={type(e).__name__}"
        raise
    finally:
        back = [signal.getsignal(sig) for sig in THREE] == before
        (out / "ended.txt").write_text(f"{said}\nhandlers_back={back}\n")
    print(said)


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
            case_real_child(tmp)
            case_leftovers(tmp)
        finally:
            runs, children = clean_up(tmp)
            if runs or children:
                print(f"\n{FAIL}  {runs} run(s) and {children} child "
                      f"process(es) were still going at the end and were "
                      f"stopped")
                failures.append("something was still going at the end")

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. A run uses the list in the repository, loses "
          "only the package\nwhose process is killed, does not write into "
          "the frozen dataset, and leaves\nno child behind.")


if __name__ == "__main__":
    main()
