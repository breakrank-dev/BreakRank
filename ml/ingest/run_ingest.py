"""
The real ingest pipeline — Track A at scale.

day1_demo.py proved the idea on 6 packages. This is the version that survives
300 packages: it resumes after a crash, cleans up after itself so your disk
does not fill, and records every failure with a reason instead of losing it.

    python ml/ingest/run_ingest.py --packages 50
    python ml/ingest/run_ingest.py --packages 300 --workers 8
    python ml/ingest/run_ingest.py --packages 300 --restart

Outputs, all under data/ (which is gitignored):

    changes.csv           one row per candidate breaking change
    releases.csv          one row per release CONSIDERED, with a status —
                          including the ones where nothing broke, which
                          changes.csv cannot express
    failures.csv          one row per thing that went wrong, with a reason
    done.txt              packages already processed — this is the resume file

Three design decisions worth understanding, because an interviewer will ask
why a data pipeline looks like this:

1. RESUMABLE. 300 packages is over an hour. Laptops sleep, wifi drops,
   Ctrl-C happens. Every finished package is appended to done.txt, and a
   rerun skips those. You never redo an hour of work.

2. CLEANS UP. Six packages cost 210 MB of extracted source. Three hundred
   would be several GB. Each package's source is deleted the moment its
   diffs are written, so peak disk stays at roughly one package.

3. PARALLEL. Packages do not depend on each other, and each one is part
   waiting on PyPI and part burning CPU in griffe. Separate processes
   (not threads — griffe parsing holds the GIL) cut a 300-package run
   from about an hour to well under twenty minutes. Workers return rows;
   only the parent writes files, so the CSVs can never interleave.

4. LOGS FAILURES AS DATA. Not printed and forgotten — written to a CSV with
   a stage and an error type, so you can group them and find the single fix
   that recovers the most packages. That table is week 2's real work.
"""

import argparse
import concurrent.futures as cf
import os
import pathlib
import shutil
import signal
import sys
import time
import traceback

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from ml.ingest.api_extract import diff_series, resolve_layout  # noqa: E402
from ml.ingest.download import (download_and_extract,  # noqa: E402
                                list_releases_with_meta)
from ml.ingest.packages import get_top_packages          # noqa: E402

DATA = pathlib.Path("data")
CHANGES = DATA / "changes.csv"
RELEASES = DATA / "releases.csv"
FAILURES = DATA / "failures.csv"
PACKAGES = DATA / "packages.csv"
DONE = DATA / "done.txt"
SDISTS = DATA / "sdists"

CHANGE_COLS = [
    "package", "package_rank", "version_from", "version_to", "symbol", "kind",
    "sub_target", "is_private", "in_dunder_all", "module_depth", "is_top_level",
    "name_length", "released_at", "explanation",
    # Added 6 Sep 2026. Every path downstream code could write for this
    # symbol, from the old version's alias graph (api_extract.export_index).
    # Adding a column changes the header, so the resume guard below will
    # refuse to append to an older changes.csv — which is correct: a file
    # half-written with this column and half without would silently label
    # the older half wrong.
    "export_paths",
    # Added 12 Sep 2026. How many other classes inherit this exact change.
    # griffe diffs `all_members`, so a method removed from a base class is
    # reported once per subclass — 3,243 times for three ModuleUtilsMixin
    # methods in transformers 5.17.0, which was 30% of the dataset. The
    # rows are folded onto the defining class at extract time and the count
    # lands here instead. NOTES §10.2.
    "inherited_by",
    # Added 16 Sep 2026. The two HISTORY features — the only ones in the
    # set that need more than one release to compute, which is why they
    # are written here at extract time rather than derived in build.py.
    #
    # was_deprecated_before: did the OLD version carry a deprecation
    # marker for this symbol (decorator, docstring, or griffe's own flag)?
    # The project book calls this "probably your single strongest
    # feature". It cannot be recovered later — once the release is diffed
    # and thrown away the marker is gone with it.
    #
    # prior_breaks_in_module: how many breakages this module already
    # produced EARLIER in the same version chain. Accumulated oldest-first
    # in api_extract.diff_series, so a row never counts itself and never
    # sees a release that shipped after it.
    "was_deprecated_before",
    "prior_breaks_in_module",
]
# Maps one-to-one onto the API's `package` table.
PACKAGE_COLS = ["package", "download_rank", "github_repo"]

# One row per release we CONSIDERED, which is the file that did not exist
# until 16 Sep and is the whole point of the API side's analysis_status.
#
# A pair with zero breaking changes writes zero rows to changes.csv, so
# until now "we analysed this release and nothing broke" and "we never
# looked at this release" were the same absence. `scripts/window_gaps.py`
# found 27 releases in that hole from the outside; this closes it from
# the inside, and the true number is larger because it counts PAIRS.
#
# n_changes belongs to the PAIR (previous -> version), not to the release:
# "what breaks if I upgrade TO this" is the product question, and it is
# also the distinction behind no_baseline and behind the superseded bug
# in §13.2. A release is not a unit of analysis.
RELEASE_COLS = ["package", "version", "released_at", "status", "n_changes"]
FAILURE_COLS = ["package", "stage", "detail", "error_type", "message"]

# Concurrent sdist downloads inside ONE package's worker. See stage 2.
DOWNLOAD_THREADS = 4

# Packages whose sdist makes macOS XProtect block "scripted malware" and
# kill the whole run. NOT a judgement that the package is malicious — it is
# almost certainly a benign file (a test fixture or sample) that matches an
# antivirus signature. It is excluded here only so one flagged file cannot
# take down a 500-package run on a Mac.
#
# transformers: confirmed 17 Sep 2026 by scripts/find_culprit.py, which
# processes packages one at a time and died the instant it reached it, with
# every earlier package clean. On Linux (the ingest sandbox) it processes
# fine — XProtect is macOS-only — so its rows are backfilled from there and
# the two are concatenated. Recorded as a `skipped` failure row so the
# omission is visible in the data, never a silent gap. NOTES §18.
#
# Set BREAKRANK_NO_SKIP=1 to ignore this list (e.g. when running on Linux,
# where nothing here applies and transformers should be processed normally).
XPROTECT_BLOCKED = {"transformers"}


# --------------------------------------------------------------- small helpers

def append_rows(path: pathlib.Path, rows: list[dict], columns: list[str]) -> None:
    """Append to a CSV, writing the header only if the file is new."""
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)[columns]
    df.to_csv(path, mode="a", header=not path.exists(), index=False)


def load_done() -> set[str]:
    if not DONE.exists():
        return set()
    return {line.strip() for line in DONE.read_text().splitlines() if line.strip()}


def mark_done(package: str) -> None:
    DONE.parent.mkdir(parents=True, exist_ok=True)
    with DONE.open("a") as f:
        f.write(package + "\n")


def short(e: Exception, limit: int = 200) -> str:
    """One-line error message, no newlines, safe for a CSV cell."""
    return " ".join(str(e).split())[:limit]


# ------------------------------------------------------------------ one package

class PackageTimeout(BaseException):
    """Deliberately NOT an Exception subclass.

    The alarm can fire anywhere, including inside the download loop that
    wraps every version in `except Exception`. As a normal Exception the
    timeout was caught there, logged as one version's download failure,
    and then the loop carried on to the next version — with the alarm
    already spent, so the package ran unbounded afterwards. A timeout that
    a generic handler can swallow is not a timeout.

    Inheriting from BaseException is exactly how KeyboardInterrupt and
    SystemExit solve the same problem: control-flow signals must pass
    through `except Exception` untouched.
    """


def _alarm(_sig, _frame):
    raise PackageTimeout()


def process_package(name: str, rank: int, n_versions: int,
                    timeout_s: int = 1800) -> tuple[list[dict], list[dict]]:
    """
    Diff every consecutive version pair of one package.

    Returns (rows, failures) and writes nothing. The caller does all the
    file I/O, which is what lets several of these run in parallel processes
    without two workers appending to the same CSV at the same time.

    Never raises except on timeout — a package that explodes is recorded
    and the run continues. That is the whole point.

    THE TIMEOUT, added after the Day-2 300-package run. cython alone burned
    26 minutes and transformers 25, and because they were still going after
    everything else had finished, seven of eight workers sat idle waiting
    for them. Wall clock was 162 minutes for maybe 140 minutes of work.
    A hard alarm bounds the unit of work, which is what makes the nightly
    job's runtime something you can promise rather than hope for.

    RAISED 600s -> 1800s ON 16 SEP, and the reason it was too low is not
    the one the number suggests. transformers was recorded as a 600s
    timeout and then finished in 3.1 MINUTES on retry. Nothing about the
    package changed; what changed was that it ran alone instead of
    alongside nine siblings, and its sdists were already extracted.
    Loading a 2,680-module tree needs real memory, and ten workers doing
    that at once on a laptop means swapping.

    So the old limit was excluding the biggest packages for being
    contended, not for being slow — and the biggest packages are the
    most-depended-on ones, which is a sampling decision nobody made on
    purpose. 1800s is generous enough that a package has to be genuinely
    stuck to hit it, and still bounded enough that one bad package cannot
    hold a worker all night.

    A package that blows the alarm is discarded WHOLE, not kept partially.
    Half a package means its oldest version pairs and not its newest —
    and released_at is a model feature, so a systematic lean towards old
    releases in exactly the biggest packages would quietly bias the
    temporal split. Same principle as the numpy alphabetical-prefix bug:
    missing data is honest, a biased subset that looks like coverage is not.
    The failure row records it, so the loss is visible in failures.csv
    rather than invisible in changes.csv.
    """
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(timeout_s)
    try:
        return _process_package(name, rank, n_versions)
    finally:
        signal.alarm(0)
        shutil.rmtree(SDISTS / name, ignore_errors=True)


def _process_package(
        name: str, rank: int, n_versions: int,
) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    failures: list[dict] = []
    meta: list[dict] = []
    rels: list[dict] = []
    base = SDISTS / name

    # --- stage 1: what versions exist? -------------------------------------
    # One PyPI request gives both the release list and the package metadata
    # (github_repo). Fetching them separately would double the request count
    # for a field already in the response.
    try:
        releases, info, skipped = list_releases_with_meta(
            name, last_n=n_versions)
        meta = [{"package": name, "download_rank": rank,
                 "github_repo": info.get("github_repo")}]
        # Recorded even when the package goes on to fail: "we saw this
        # release and did not analyse it, here is why" is exactly the
        # answer that was missing, and it is most valuable for packages
        # that produce nothing at all (torch and friends ship wheels only).
        rels = [{"package": name, "version": s["version"], "released_at": "",
                 "status": s["status"], "n_changes": ""} for s in skipped]
    except Exception as e:
        failures.append({"package": name, "stage": "list_releases", "detail": "",
                         "error_type": type(e).__name__, "message": short(e)})
        return [], failures, meta, rels

    if len(releases) < 2:
        failures.append({"package": name, "stage": "list_releases",
                         "detail": f"{len(releases)} sdist releases",
                         "error_type": "TooFewReleases",
                         "message": "needs at least 2 versions with a source distribution"})
        return [], failures, meta, rels

    # --- stage 2: download every version once, all at the same time --------
    # Six versions used to download one after another, and a download is
    # almost entirely waiting on PyPI — the CPU sits idle through all of it.
    # Threads are right here even though the outer pool needs processes:
    # the GIL is released during network I/O, so six waits overlap. griffe
    # parsing later is the part that needs real cores.
    #
    # Kept deliberately small. Twelve worker processes each opening six
    # connections is 72 at once, and the Day-3 usage scan showed a burst of
    # failures late in a 1,500-package run that looked a lot like PyPI
    # throttling. Four is a speedup; seventy-two is a rate limit.
    paths: dict[str, pathlib.Path] = {}
    dl = cf.ThreadPoolExecutor(max_workers=DOWNLOAD_THREADS)
    try:
        futs = {dl.submit(download_and_extract, rel["url"], base / rel["version"]): rel
                for rel in releases}
        for fut in cf.as_completed(futs):
            rel = futs[fut]
            try:
                p = fut.result()
                if p is None:
                    raise RuntimeError("could not work out the sdist layout")
                paths[rel["version"]] = p
            except Exception as e:
                failures.append({"package": name, "stage": "download",
                                 "detail": rel["version"],
                                 "error_type": type(e).__name__, "message": short(e)})
    finally:
        # wait=False so a package timeout is not held up by in-flight
        # downloads finishing on their own schedule.
        dl.shutdown(wait=False, cancel_futures=True)

    if not paths:
        # Every download failed. Each version is analysis_failed — recorded
        # so the package is not simply absent from releases.csv.
        rels.extend({"package": name, "version": r["version"],
                     "released_at": (r.get("uploaded") or "")[:10],
                     "status": "analysis_failed", "n_changes": ""}
                    for r in releases)
        return [], failures, meta, rels

    # --- stage 3: what is this thing actually called when you import it? ---
    # The PyPI name and the import name disagree for ~30% of packages
    # (typing-extensions -> typing_extensions, pyyaml -> yaml). Resolve it
    # once, from the newest version we managed to download.
    newest = max(paths, key=lambda v: [r["version"] for r in releases].index(v))
    _root, modules = resolve_layout(paths[newest], name)
    if not modules:
        failures.append({"package": name, "stage": "resolve_module",
                         "detail": newest, "error_type": "NoPythonModule",
                         "message": "no importable module in the sdist — "
                                    "compiled-only or not a Python package"})
        shutil.rmtree(base, ignore_errors=True)
        rels.extend({"package": name, "version": r["version"],
                     "released_at": (r.get("uploaded") or "")[:10],
                     "status": "analysis_failed", "n_changes": ""}
                    for r in releases)
        return [], failures, meta, rels
    # --- stage 4: diff consecutive pairs -----------------------------------
    # One pass down the version chain, parsing each version once instead of
    # twice. Parsing is ~70% of the pipeline's total runtime (measured), so
    # this is where the wall clock actually lives.
    uploaded = {r["version"]: r["uploaded"] for r in releases}

    # A version we failed to download BREAKS THE CHAIN. Simply dropping it
    # would leave 2.1.0 sitting next to 2.1.2 and we would diff those as if
    # they were neighbours — a pair that never existed, and a direct
    # violation of the consecutive-pairs rule the whole project rests on
    # (anything introduced in 2.1.1 would be misattributed to 2.1.2).
    # So split the releases into unbroken runs and diff each run separately.
    segments, current = [], []
    for r in releases:
        if r["version"] in paths:
            current.append((r["version"], paths[r["version"]]))
        else:
            if len(current) >= 2:
                segments.append(current)
            current = []
    if len(current) >= 2:
        segments.append(current)

    # modules=None so diff_series takes the union across the chain rather
    # than only the newest version's names (see its docstring).
    rows: list[dict] = []

    def rel(version, status, n_changes=""):
        rels.append({"package": name, "version": version,
                     "released_at": uploaded.get(version, "")[:10],
                     "status": status, "n_changes": n_changes})

    # A version we could not download is analysis_failed, and it is the
    # reason the chain was split above — recorded here so the gap in the
    # chain has a stated cause rather than being inferred from a silence.
    for r in releases:
        if r["version"] not in paths:
            rel(r["version"], "analysis_failed")

    for segment in segments:
        # THE OLDEST VERSION IN A SEGMENT HAS NO PREDECESSOR TO DIFF
        # AGAINST. It is not clean — nothing was compared. Calling it
        # analysed_clean would have the site say "safe to upgrade" about a
        # release we never examined, which is the one failure mode this
        # feature must not have. The API side added `no_baseline` for exactly
        # this and was right to.
        rel(segment[0][0], "no_baseline")

        for vf, vt, found in diff_series(name, segment):
            if isinstance(found, Exception):
                failures.append({"package": name, "stage": "griffe",
                                 "detail": f"{vf} -> {vt}",
                                 "error_type": type(found).__name__,
                                 "message": short(found)})
                rel(vt, "analysis_failed")
                continue

            for r in found:
                r["package_rank"] = rank
                r["version_from"] = vf
                r["version_to"] = vt
                r["released_at"] = uploaded[vt][:10]
            rows.extend(found)
            # n_changes belongs to the PAIR (vf -> vt) and is filed under
            # vt: "what breaks if you upgrade TO this".
            rel(vt, "analysed" if found else "analysed_clean", len(found))

    # --- stage 5: clean up -------------------------------------------------
    # Delete the source now, while we still know it is safe to. Skipping this
    # is how a 300-package run fills a laptop and dies at package 180.
    shutil.rmtree(base, ignore_errors=True)

    return rows, failures, meta, rels


# ------------------------------------------------------------------------ main

def main() -> None:
    ap = argparse.ArgumentParser(description="Run the Track A ingest pipeline.")
    ap.add_argument("--packages", type=int, default=50,
                    help="how many of the top PyPI packages to process")
    ap.add_argument("--versions", type=int, default=6,
                    help="how many recent releases per package")
    ap.add_argument("--restart", action="store_true",
                    help="wipe previous output and start from scratch")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 1),
                    help="packages to process at once (default: CPU cores - 1)")
    ap.add_argument("--timeout", type=int, default=1800,
                    help="seconds allowed per package before it is skipped "
                         "(default 1800)")
    args = ap.parse_args()

    if args.restart:
        for p in (CHANGES, RELEASES, FAILURES, PACKAGES, DONE):
            p.unlink(missing_ok=True)
        shutil.rmtree(SDISTS, ignore_errors=True)
        print("cleared previous run\n")

    # Schema guard. The API contract added in_dunder_all (3 Sep 2026), so a
    # changes.csv from before then has a different header. Appending
    # 13-column rows to a 12-column file would not error — pandas would
    # write them and every later read would be quietly misaligned. Refuse
    # loudly instead. Mixed schemas in one CSV are worse than redoing a run.
    if CHANGES.exists():
        with CHANGES.open() as f:
            have = f.readline().strip().split(",")
        if have != CHANGE_COLS:
            missing = [c for c in CHANGE_COLS if c not in have]
            sys.exit(
                f"{CHANGES} was written by an older version of this pipeline.\n"
                f"  on disk: {len(have)} columns\n"
                f"  now:     {len(CHANGE_COLS)} columns"
                + (f" (new: {', '.join(missing)})" if missing else "") + "\n"
                "Appending to it would misalign every later row without "
                "raising an error. Rerun with --restart for one uniform dataset."
            )

    packages = get_top_packages(args.packages)
    done = load_done()

    # Exclude the XProtect-blocked packages up front, unless told not to.
    # Recorded as skipped failures (below) and marked done, so a resume
    # does not keep re-hitting them and the CSVs show the omission plainly.
    skip = set() if os.environ.get("BREAKRANK_NO_SKIP") else XPROTECT_BLOCKED
    blocked = [p for p in packages
               if p["name"] in skip and p["name"] not in done]
    if blocked:
        append_rows(FAILURES, [
            {"package": p["name"], "stage": "skipped", "detail": "",
             "error_type": "XProtectBlocked",
             "message": "excluded on macOS: sdist trips XProtect; "
                        "backfilled from the Linux ingest"}
            for p in blocked], FAILURE_COLS)
        for p in blocked:
            mark_done(p["name"])
        done = load_done()
        print(f"skipping {len(blocked)} XProtect-blocked package(s): "
              f"{', '.join(p['name'] for p in blocked)}")

    todo = [p for p in packages
            if p["name"] not in done and p["name"] not in skip]

    workers = max(1, min(args.workers, len(todo) or 1))
    print(f"{len(packages)} packages requested, {len(done)} already done, "
          f"{len(todo)} to go")
    print(f"{args.versions} versions each, {workers} in parallel, "
          f"{args.timeout}s timeout each. Output -> {CHANGES}\n")

    started = time.time()
    total_rows = 0
    all_failures: list[dict] = []

    # Packages are independent of each other, and each one is a mix of
    # waiting on PyPI and burning CPU in griffe. Separate processes give
    # real parallelism for both halves — threads would only help the
    # downloads, because griffe parsing holds the GIL.
    #
    # Workers return their rows; only this parent process writes files.
    # Two processes appending to one CSV would interleave and corrupt it.
    done_count = 0
    with cf.ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(process_package, p["name"], p["rank"], args.versions,
                        args.timeout): p
            for p in todo
        }
        try:
            for fut in cf.as_completed(futures):
                pkg = futures[fut]
                name = pkg["name"]
                try:
                    rows, failures, meta, rels = fut.result()
                except PackageTimeout:
                    # Expected for a handful of giants. Data, not a crash.
                    rows, meta, rels = [], [], []
                    failures = [{"package": name, "stage": "timeout", "detail": "",
                                 "error_type": "Timeout",
                                 "message": f"exceeded {args.timeout}s"}]
                except Exception:
                    # A bug in our own code, not in the package. Show it.
                    traceback.print_exc()
                    rows, meta, rels = [], [], []
                    failures = [{"package": name, "stage": "pipeline", "detail": "",
                                 "error_type": "UnexpectedError",
                                 "message": "see traceback above"}]

                append_rows(CHANGES, rows, CHANGE_COLS)
                append_rows(RELEASES, rels, RELEASE_COLS)
                append_rows(FAILURES, failures, FAILURE_COLS)
                append_rows(PACKAGES, meta, PACKAGE_COLS)
                all_failures.extend(failures)
                total_rows += len(rows)
                mark_done(name)

                done_count += 1
                flag = "" if not failures else f"  ({len(failures)} failure(s))"
                rate = done_count / max(time.time() - started, 1e-9)
                eta = (len(todo) - done_count) / rate / 60 if rate else 0
                print(f"[{done_count:>4}/{len(todo)}] {name:<26} "
                      f"{len(rows):>5} rows   eta {eta:>5.1f} min{flag}",
                      flush=True)
        except KeyboardInterrupt:
            print("\n\nStopping — finished packages are saved. "
                  "Rerun the same command to pick up where you left off.")
            pool.shutdown(wait=False, cancel_futures=True)

    # ------------------------------------------------------------- summary
    elapsed = time.time() - started
    print(f"\n{'=' * 62}")
    print(f"  {total_rows:,} new rows in {elapsed / 60:.1f} minutes")
    print(f"{'=' * 62}")

    if CHANGES.exists():
        df = pd.read_csv(CHANGES)
        print(f"\n{CHANGES}: {len(df):,} rows total, "
              f"{df['package'].nunique()} packages")
        print("\nTop kinds:")
        for kind, n in df["kind"].value_counts().head(6).items():
            print(f"  {n:>6}  ({n / len(df):>4.0%})  {kind}")

    if FAILURES.exists():
        f = pd.read_csv(FAILURES)
        print(f"\n{FAILURES}: {len(f)} failures across "
              f"{f['package'].nunique()} packages")
        print("\nFailures by stage and error type — THIS is the table to read:")
        grouped = (f.groupby(["stage", "error_type"])
                    .agg(failures=("package", "size"),
                         packages=("package", "nunique"))
                    .sort_values("packages", ascending=False))
        print(grouped.to_string())
        print("\nThe row costing you the most PACKAGES is the one worth fixing first.")

    print(f"\nDisk now: {sum(p.stat().st_size for p in DATA.rglob('*') if p.is_file()) / 1e6:,.0f} MB")


if __name__ == "__main__":
    main()
