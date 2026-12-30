"""
Track B at scale — scan the top N packages and build the usage index.

    python ml/ingest/run_usage.py --packages 1500
    python ml/ingest/run_usage.py --packages 1500 --out data/catchup
    python ml/ingest/run_usage.py --packages 1500 --restart

Reads  changes.csv        (Track A — defines which module roots we track)
       the data file      the run started from (--held): its rows are in the
                          table too, so their module names are tracked as well
Writes usage_pairs.csv    one row per (scanning package, symbol it uses)
       usage.csv          one row per symbol: how many DISTINCT packages use it
       usage_packages.csv the packages that were asked for, by rank: which
                          version was read and how many names it uses, or why
                          it was not read. It is the resume file too
       usage.json         when the scan was made, from which list of packages,
                          for which rows, which module names were followed,
                          whether it is finished, and the sha256 of usage.csv.
                          The loader reads it, and refuses a usage.csv that is
                          not the one named there.

all of them in one folder, data/ or the one --out names: the folder of
the run whose rows the counts are for. They belong to that run, and every
load of it uses the same ones. A folder that holds the frozen dataset is
refused, as the ingest refuses it.

The exit code is 0 when the scan is finished and may be loaded, and 1 when
it is not: more than 5% of the packages could not be had. That many at
once is an outage, and their users would be missing in every count. Run
the same command again: what is done is not done again.

Design notes, learned the hard way on Day 2:

* RESUMABLE and PARALLEL, same as run_ingest. Only the parent writes files.

* PER-PACKAGE TIMEOUT. In the Track A run, cython alone burned 26 minutes
  and eight packages ate over half the wall clock. Here every worker gets a
  hard alarm (default 120s); a package that blows it is logged as a failure
  and the run moves on. Bounding the unit of work is what makes the nightly
  job's runtime predictable.

* SELF-USE IS EXCLUDED. pandas's own source says `import pandas` hundreds of
  times. Count that and every package "uses" its own symbols, every symbol of
  a scanned package gets labelled important, and the labels are quietly
  wrecked. A package is not downstream of itself. What is its own is asked
  of the files pip installs (own_modules).

* We count DISTINCT PACKAGES per symbol, never call sites. One package
  calling requests.get a thousand times is still ONE package that breaks.
  Per-call-site counts make popular symbols look absurdly important, and
  nothing errors to tell you so.

* Latest version only. The question is "who depends on this symbol TODAY?",
  so history is irrelevant here — that is Track A's job.
"""

import argparse
import collections
import concurrent.futures as cf
import csv
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import sqlite3
import sys
import time

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from ml.ingest.api_extract import resolve_layout             # noqa: E402
from ml.ingest.download import (download_and_extract,  # noqa: E402
                                installed_files, list_releases, open_wheel)
from ml.ingest.packages import (get_taken_back,  # noqa: E402
                                get_top_packages, top_list_date)
from ml.ingest.run_ingest import BUNDLE, frozen_reasons  # noqa: E402
from ml.ingest.usage_index import (is_own, modules_at,  # noqa: E402
                                   scan_package)

DATA = pathlib.Path("data")
PACKAGE_COLS = ["rank", "package", "version", "names", "result", "reason"]
# What became of a package: its source was read, it has none to read, or
# it could not be had. Only the last is asked for again.
READ, NOTHING, LOST = "read", "nothing to read", "not had"

# More packages than this that could not be had, and the scan is not
# finished. The same share as the ingest's own check (scripts/check_run.py).
MAX_LOST = 0.05


class ScanFiles:
    """The files of one scan. They all live in one folder (--out)."""

    def __init__(self, out: pathlib.Path):
        out = pathlib.Path(out)
        self.out = out.resolve() if ".." in out.parts else out
        self.changes = self.out / "changes.csv"
        self.pairs = self.out / "usage_pairs.csv"
        self.usage = self.out / "usage.csv"
        self.packages = self.out / "usage_packages.csv"
        self.info = self.out / "usage.json"
        self.run = self.out / "run.json"
        self.sdists = self.out / "usage_sdists"


def tracked_roots(changes: pathlib.Path, held: pathlib.Path) -> set[str]:
    """
    The module roots our candidate changes live in — derived from Track A.

    We never wrote the import names down during ingest, but we do not need
    to: every symbol in changes.csv STARTS with its module name.
    "click.utils.LazyFile" -> "click". Free, and always in sync with the
    data it will be joined against.

    AND THOSE OF THE DATA FILE the run started from. The table keeps its
    rows of a release the run left alone, and they are not in changes.csv:
    `cython.exceptval` of cython 3.3.0, on the reviewed list, is imported
    by two packages. After a load a name that was not found has the count
    0 (ml/db.py), so every name the table holds has to be looked for. Not
    those of the verdicts that are taken back (NOTES §45): their rows are
    out of the table before a load, and with them module names such as
    `utils`, which many a package gives to a folder of its own.
    """
    if not changes.exists():
        sys.exit(f"{changes} not found — run ml/ingest/run_ingest.py first. "
                 "Track B labels Track A's rows; without them there is "
                 "nothing to track.")
    symbols = pd.read_csv(changes, usecols=["symbol"])["symbol"]
    gone = get_taken_back(hashlib.sha256(held.read_bytes()).hexdigest())
    con = sqlite3.connect(held.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        there = [s for p, v, s in con.execute(
            "SELECT DISTINCT package, version_to, symbol FROM change")
            if (p, v) not in gone]
    finally:
        con.close()
    return {s.split(".")[0] for s in [*symbols, *there]}


class ScanTimeout(BaseException):
    """NOT an Exception, as run_ingest.PackageTimeout is not: the alarm can
    go off inside a download, whose retries catch every Exception and
    would go on with the alarm already spent (NOTES F34)."""


class NothingToScan(Exception):
    """There is no source to read, today or tomorrow: not a failure of
    this scan."""


class ScanError(Exception):
    """A worker failure that is guaranteed to survive the trip home.

    Diagnosed after 'cannot pickle _thread.RLock object' appeared six times
    in one run and three times across earlier runs, always on slow runs and
    always on packages that were fine the next time.

    A worker is a separate PROCESS. When it raises, the exception object is
    pickled and sent to the parent — and some exceptions cannot be pickled.
    tenacity's RetryError carries the failed Attempt, which carries the httpx
    objects, which carry a thread lock. So a package that merely lost its
    downloads to a slow network died with a confusing TypeError about locks,
    and the real cause (the network) was never recorded.

    The fix is not to catch less; it is to never send a live exception across
    a process boundary. Flatten it to type-name plus text first. `from None`
    matters too: the original stays attached as __cause__ otherwise, and
    pickling it fails exactly the same way.
    """


def _alarm(_sig, _frame):
    raise ScanTimeout()


# A compiled module's file: `_speedups` of _speedups.cpython-312-....so
_COMPILED = re.compile(r"([^/.]+)(?:\.[^/]+)?\.(?:so|pyd)$")
# What an __init__.py says when other packages put their modules beside
# its own (databricks, dbt, dbt/include, backports). Such a file is short.
_SHARED = re.compile(rb"\b(?:declare_namespace|extend_path)\s*\(")
_SHORT = 4096


def _folder(place: str) -> str:
    """The dotted name of the folder a file lies in."""
    return ".".join(place.split("/")[:-1])


def _is_shared(text: bytes) -> bool:
    return len(text) <= _SHORT and _SHARED.search(text) is not None


def _text_of(inside: str, place: str, wheel, unpacked: dict) -> bytes:
    """The text of one __init__.py of a wheel. The wheel is on PyPI's
    server, and a big package has hundreds of these. The archive is
    here already, so it is asked first: a file with that place at the end
    of its path, and of that size, is the same file."""
    size = wheel.getinfo(inside).file_size
    for path in unpacked.get(size, ()):
        if path.as_posix().endswith("/" + place):
            return path.read_bytes()
    return wheel.read(inside)


def own_modules(r: dict, path: pathlib.Path, name: str,
                dest: pathlib.Path) -> tuple[set[str], set[str]]:
    """
    The modules the release `r` of `name` brings, by dotted name: a use of
    a name in one of them is a package using itself. And the folders that
    it shares with other packages, which are not its own (is_own).

    ASKED OF THE FILES PIP INSTALLS, ONE BY ONE. Two things go wrong when
    it is asked of the folders of the source archive, as it was until 30
    Dec 2026 (NOTES §46):

      the folder that is found is not the package. google-cloud-aiplatform
      was taken for `vertexai` and `agentplatform`, and so its own 1,397
      files under `google.cloud.aiplatform` made it a user of itself;

      many packages share one top folder, and none of them owns it.
      google-cloud-storage is a user of `google.api_core`, and with
      `google` taken for its own that was not counted.

    A FOLDER CAN BE SHARED AT ANY DEPTH, and its __init__.py says so:
    `dbt` and, below it, `dbt.include`. Until 31 Dec only the top one was
    asked, so dbt-core was no user of dbt-adapters' names there (§48).

    A release without a wheel is asked by its archive, `path`. `dest` is
    the folder the archive was unpacked into.
    """
    if r.get("wheel"):
        unpacked = collections.defaultdict(list)
        for f in dest.rglob("__init__.py"):
            unpacked[f.stat().st_size].append(f)
        with open_wheel(r["wheel"]) as wheel:
            names = wheel.namelist()
            own = modules_at(installed_files(
                [_COMPILED.sub(r"\1.py", n) for n in names]))
            shared = {_folder(place)
                      for place, inside in installed_files(names).items()
                      if place.endswith("/__init__.py")
                      and 0 < wheel.getinfo(inside).file_size <= _SHORT
                      and _is_shared(_text_of(inside, place, wheel,
                                              unpacked))}
        return own - shared, shared
    root, modules = resolve_layout(path, name)
    places = [f.relative_to(root).as_posix()
              for m in modules for f in [root / f"{m}.py", root / f"{m}.pyi",
                                         *(root / m).rglob("*.py"),
                                         *(root / m).rglob("*.pyi")]
              if f.is_file()]
    shared = {_folder(place) for place in places
              if place.endswith("/__init__.py")
              and _is_shared((root / place).read_bytes())}
    return modules_at(places) - shared, shared


def scan_one(name: str, tracked: set[str], timeout_s: int,
             sdists: pathlib.Path) -> tuple[str, list[str]]:
    """
    Worker: download one package's latest sdist, scan it, clean up.
    Returns its version and the names it uses, sorted. Raises on failure —
    the parent records why. The alarm turns a pathological package into a
    logged failure instead of a stuck run.
    """
    dest = sdists / name
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(timeout_s)
    try:
        try:
            releases = list_releases(name, last_n=1)
            if not releases:
                raise NothingToScan("no sdist releases")
            path = download_and_extract(releases[-1]["url"], dest)
            if path is None:
                raise NothingToScan("could not work out the sdist layout")
            own, shared = own_modules(releases[-1], path, name, dest)
            return releases[-1]["version"], [
                s for s in sorted(scan_package(path, tracked))
                if not is_own(s, own, shared)]
        except Exception as e:
            # Flatten before crossing the process boundary. See ScanError.
            raise ScanError(
                f"{type(e).__name__}: {' '.join(str(e).split())[:180]}"
            ) from None
    finally:
        signal.alarm(0)
        shutil.rmtree(dest, ignore_errors=True)


def aggregate(files: ScanFiles) -> None:
    """usage_pairs -> usage.csv: distinct scanners per symbol, the most
    used first, and by name where the count is the same."""
    if not files.pairs.exists():
        print("no pairs recorded; nothing to aggregate")
        return
    pairs = pd.read_csv(files.pairs).drop_duplicates()
    usage = (pairs.groupby("symbol")["scanner"].nunique()
                  .rename("user_count").reset_index()
                  .sort_values(["user_count", "symbol"],
                               ascending=[False, True]))
    usage.to_csv(files.usage, index=False)

    print(f"\n{files.usage}: {len(usage):,} distinct symbols used by someone")
    print("\nMost-used symbols in the ecosystem:")
    for _, r in usage.head(12).iterrows():
        print(f"  {r.user_count:>5}  {r.symbol}")


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _outcome(name: str, e: BaseException, timeout_s: int) -> dict:
    """The line of a package that was not read, from what a worker raised."""
    if isinstance(e, ScanTimeout):
        reason = f"Timeout: exceeded {timeout_s}s"
    else:
        reason = " ".join(str(e).split())[:200]
        if not isinstance(e, ScanError):
            reason = f"{type(e).__name__}: {reason}"
    nothing = NothingToScan.__name__ + ": "
    return {"package": name, "version": "", "names": "",
            "result": NOTHING if reason.startswith(nothing) else LOST,
            "reason": reason.removeprefix(nothing)}


def read_packages(path: pathlib.Path) -> dict[str, dict]:
    """The packages an earlier part of this scan is done with. A line that
    was cut off by a kill is no line: that package is read again."""
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        return {r["package"]: r for r in csv.DictReader(f)
                if r["result"] in (READ, NOTHING) and r["reason"] is not None}


def write_packages(path: pathlib.Path, rows) -> None:
    pd.DataFrame(rows, columns=PACKAGE_COLS).to_csv(path, index=False)


def scan_all(names: list[str], tracked: set[str], files: ScanFiles,
             workers: int, timeout_s: int) -> dict[str, dict]:
    """
    Scan these packages and write what is found, package by package.
    Returned: what became of each. A package has its line in
    usage_packages.csv as soon as it was read or has nothing to read. One
    that could not be had has none yet, and is asked for again.
    """
    came: dict[str, dict] = {}
    started, n_pairs = time.time(), 0
    with cf.ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(scan_one, name, tracked, timeout_s,
                               files.sdists): name for name in names}
        try:
            for i, fut in enumerate(cf.as_completed(futures), 1):
                name, used = futures[fut], []
                try:
                    version, used = fut.result()
                    came[name] = {"package": name, "version": version,
                                  "names": len(used), "result": READ,
                                  "reason": ""}
                except (ScanTimeout, Exception) as e:
                    came[name] = _outcome(name, e, timeout_s)
                if used:
                    pd.DataFrame({"scanner": name, "symbol": used}).to_csv(
                        files.pairs, mode="a",
                        header=not files.pairs.exists(), index=False)
                if came[name]["result"] != LOST:
                    pd.DataFrame([came[name]], columns=PACKAGE_COLS).to_csv(
                        files.packages, mode="a",
                        header=not files.packages.exists(), index=False)

                n_pairs += len(used)
                rate = i / max(time.time() - started, 1e-9)
                eta = (len(names) - i) / rate / 60
                why = came[name]["reason"]
                print(f"[{i:>4}/{len(names)}] {name:<30} {len(used):>5} "
                      f"symbols   eta {eta:>5.1f} min"
                      + (f"  ({why[:60]})" if why else ""), flush=True)
        except KeyboardInterrupt:
            print("\nStopping — progress is saved. Rerun to resume.")
            pool.shutdown(wait=False, cancel_futures=True)
            sys.exit(130)
    print(f"\n{n_pairs:,} usage pairs recorded in "
          f"{(time.time() - started) / 60:.1f} minutes")
    return came


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the Track B usage index.")
    ap.add_argument("--packages", type=int, default=1500,
                    help="scan the top N PyPI packages")
    ap.add_argument("--timeout", type=int, default=120,
                    help="seconds allowed per package before it is skipped")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 1))
    ap.add_argument("--out", type=pathlib.Path, default=DATA,
                    help="the folder with the run's changes.csv, where the "
                         "counts are written too (default: data)")
    ap.add_argument("--held", type=pathlib.Path, default=BUNDLE,
                    help="the data file the run started from (default: "
                         "fixer/data/breakrank.sqlite)")
    ap.add_argument("--restart", action="store_true")
    args = ap.parse_args()

    files = ScanFiles(args.out)
    reasons = frozen_reasons(files.out)
    if reasons:
        sys.exit("Refusing to write there:\n  " + "\n  ".join(reasons)
                 + "\nName another folder with --out.")
    if not args.held.is_file():
        sys.exit(f"{args.held} is not there. Name the data file the run "
                 "started from with --held.")
    held = hashlib.sha256(args.held.read_bytes()).hexdigest()
    if files.run.exists():
        began = json.loads(files.run.read_text(encoding="utf-8"))
        if began.get("held_sha256") != held:
            sys.exit(f"The run in {files.out} started from another data file "
                     f"than {args.held}. Name that one with --held: the "
                     "module names in it are followed too.")
    if args.restart:
        for p in (files.pairs, files.usage, files.packages, files.info):
            p.unlink(missing_ok=True)
        shutil.rmtree(files.sdists, ignore_errors=True)
        print("cleared previous usage run\n")

    tracked = tracked_roots(files.changes, args.held)
    print(f"tracking {len(tracked)} module roots from {files.changes} and "
          f"{args.held.name}")
    asked = [p["name"] for p in get_top_packages(args.packages)]

    # ONE SCAN, ONE SET OF ROWS, ONE LIST. A scan that is carried on after
    # the rows have changed would have followed a new module name in some
    # of the packages and not in the others, and its count would look
    # like any other.
    info = {"packages": args.packages, "list_of": top_list_date(),
            "changes_sha256": hashlib.sha256(
                files.changes.read_bytes()).hexdigest(),
            "held_sha256": held, "followed": sorted(tracked),
            "begun_at": _now(), "finished_at": None, "usage_sha256": None}
    came: dict[str, dict] = {}
    if files.packages.exists():
        try:
            before = json.loads(files.info.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            before = {}
        if any(before.get(k) != info[k] for k in (
                "packages", "list_of", "changes_sha256", "held_sha256")):
            sys.exit(f"The scan in {files.out} was begun for another "
                     "changes.csv or data file, or for another list of "
                     "packages. --restart begins it again.")
        info["begun_at"] = before["begun_at"]
        came = read_packages(files.packages)
        write_packages(files.packages, came.values())
    files.info.write_text(json.dumps(info, indent=1) + "\n",
                          encoding="utf-8")

    todo = [n for n in asked if n not in came]
    workers = max(1, min(args.workers, len(todo) or 1))
    print(f"{args.packages} packages requested, {len(came)} done, "
          f"{len(todo)} to go, {workers} in parallel, "
          f"{args.timeout}s timeout each\n")
    if todo:
        came.update(scan_all(todo, tracked, files, workers, args.timeout))
        again = [n for n in todo if came[n]["result"] == LOST]
        if again:
            print(f"\n{len(again)} could not be had; once more:\n")
            came.update(scan_all(again, tracked, files,
                                 min(workers, len(again)), args.timeout))
    write_packages(files.packages, [
        {**came[n], "rank": rank} for rank, n in enumerate(asked, 1)])
    aggregate(files)

    of = {r: [n for n in asked if came[n]["result"] == r]
          for r in (READ, NOTHING, LOST)}
    finished = len(of[LOST]) <= MAX_LOST * len(asked)
    info.update(scanned=len(of[READ]), nothing_to_read=len(of[NOTHING]),
                not_had=of[LOST], finished_at=_now() if finished else None,
                usage_sha256=(hashlib.sha256(
                    files.usage.read_bytes()).hexdigest()
                    if files.usage.exists() else None))
    files.info.write_text(json.dumps(info, indent=1) + "\n",
                          encoding="utf-8")
    print(f"\n{len(of[READ]):,} of {len(asked):,} packages read; "
          f"{len(of[NOTHING])} have no source to read; {len(of[LOST])} could "
          "not be had" + (f" ({', '.join(of[LOST][:8])}"
                          + (", ..." if len(of[LOST]) > 8 else "") + ")"
                          if of[LOST] else ""))
    if not finished:
        sys.exit(f"NOT FINISHED: more than {MAX_LOST:.0%} of the packages "
                 "could not be had. Run the same command again.")


if __name__ == "__main__":
    main()
