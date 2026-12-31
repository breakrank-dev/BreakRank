"""
The real ingest pipeline — Track A at scale.

day1_demo.py proved the idea on 6 packages. This is the version for the 500
of the list: it resumes after a crash, cleans up after itself so your disk
does not fill, and records every failure with a reason instead of losing it.

    python ml/ingest/run_ingest.py --packages 50
    python ml/ingest/run_ingest.py --packages 500 --workers 3 --out data/catchup
    python ml/ingest/run_ingest.py --packages 300 --restart
    python ml/ingest/run_ingest.py --packages 500 --catchup --workers 4
    python ml/ingest/run_ingest.py --packages 500 --new-only --held latest.sqlite

The packages are the first N of the list kept in the repository
(ml/ingest/top_packages.txt), so every run works on the same packages
with the same ranks.

Outputs, all in one folder (--out; by default data/, which is gitignored).
A folder that holds the sealed holdout, or a file the published data was
built from, is refused: a run never writes into the frozen dataset.

    changes.csv           one row per candidate breaking change
    releases.csv          one row per release CONSIDERED, with a status —
                          including the ones where nothing broke, which
                          changes.csv cannot express
    packages.csv          one row per package: its rank, its repository,
                          and the releases that came out later under a
                          lower version and are not picked up
    signatures.csv        one row per function with a changed parameter:
                          its parameter list before and after
    failures.csv          one row per thing that went wrong, with a reason
    held_left.csv         --catchup only: one row per release the dataset
                          holds that this run did not analyse again, with
                          the reason
    run.json              how the run was started
    done.txt              packages already processed — this is the resume file
    written.json          how long each of these files was when the last
                          finished package was whole in them
    run.lock              held by the run that is writing to the folder

Four design decisions are worth understanding, because they explain why
a data pipeline looks like this:

1. RESUMABLE. 300 packages is over an hour. Laptops sleep, wifi drops,
   Ctrl-C happens. Every finished package is appended to done.txt, and a
   rerun skips those. You never redo an hour of work. A run that was
   killed while it wrote a package's rows leaves them without the
   package's line in done.txt, and the rerun would write them a second
   time: so a rerun first takes out what was written after the last
   finished package (cut_back). And one run at a time writes to a
   folder: a second one is refused while the first is alive (run.lock).

2. CLEANS UP. Six packages cost 210 MB of extracted source. Three hundred
   would be several GB. Each package's source is deleted the moment its
   diffs are written, so peak disk stays at roughly one package.

3. PARALLEL, ONE PROCESS PER PACKAGE. Packages do not depend on each
   other, and each one is part waiting on PyPI and part burning CPU in
   griffe. Separate processes (not threads — griffe parsing holds the GIL)
   cut a 300-package run from about an hour to well under twenty minutes.
   That was the shared pool of before 24 Dec 2026; how long this runner
   takes for the 500 has not been measured.
   Each package gets a process of its own, started for it alone. When
   that process is killed, only that package is lost: the run goes on,
   tries the package once more at the end with nothing running beside
   it, and records a failure if it is killed again. This is shown for a
   kill by hand (signal 9); the kernel's kill for lack of memory is the
   same signal to one process. No child outlives the run: a run that is
   stopped or fails stops its children, and the child of a run that was
   killed ends by itself. With the shared pool a kill broke the pool for
   the packages still in it: the 149 `BrokenProcessPool` failures of
   NOTES §20. Workers return rows; only the parent writes files, so the
   CSVs can never interleave.

4. LOGS FAILURES AS DATA. Not printed and forgotten — written to a CSV with
   a stage and an error type, so you can group them and find the single fix
   that recovers the most packages. That table is week 2's real work.

STARTING FROM THE PUBLISHED DATA (NOTES §44). Without --catchup or
--new-only a run takes the last --versions releases of each package as
they are today, and knows nothing of what was analysed before. The two
options start from a data file instead (--held; by default the one in
the repository), so that what a run adds joins what is held:

  --catchup    a package the file holds: its held releases are analysed
               again, as one chain in version order, and every release
               after the newest of them follows. A package it does not
               hold: the last --versions releases that were there on the
               file's last day, and every release after them.
  --new-only   a package the file holds: its newest held release is the
               baseline and only the releases after it are analysed. A
               package it does not hold: as with --catchup.

A HELD RELEASE GETS A ROW IN releases.csv ONLY WHEN THIS RUN HAS A
RESULT FOR IT. A load writes what releases.csv says, so a release that
could not be had or compared this time (gone from PyPI, a download that
failed, the release before it missing) gets no row, and the table goes
on saying what it said. With --catchup each such release is a row in
held_left.csv instead, with the reason, and scripts/check_run.py
decides from the two files whether the run may be loaded. With
--new-only a held release is never analysed again and never gets a row.

A NEW RELEASE WHOSE FILE COULD NOT BE FETCHED GETS NO ROW EITHER, and
nor does any release after it: they wait for the next run, which starts
from the same place and tries again. Written as analysis_failed, the
release would be one the dataset holds from then on, never tried again,
and the release after it would be compared with nothing. A file that
came and cannot be used is analysis_failed, as in any run: the same file
gives the same result tomorrow.

A release named on the reviewed list (ml/ingest/accepted_releases.txt)
that the data file holds with a verdict is not analysed again by
--catchup either: what is held for it stays. It is read as the release
the next one is compared with, and it is in held_left.csv with the
reason `reviewed` (NOTES §44.11). A release whose held verdict both
sides have taken back (ml/ingest/taken_back.txt) is one the data file
holds as unknown, or as analysis_failed: a run takes it as that, and
finds a verdict for it anew (NOTES §45).

A chain longer than --versions is worked through one window of
--versions releases at a time, so that no more than a window and one
release are unpacked at once (NOTES §44.8).

WHAT IS COMPARED IS WHAT PIP INSTALLS (NOTES §45). The modules of a
release are read off its wheel's list of files, and looked for in its
source archive. Where the archive does not have them, the wheel's own
Python files are read in its place. A release without a wheel is read
from its archive, by what its folders are called.

Both need the griffe and the Python the data file was made with
(PINNED_GRIFFE, PINNED_PYTHON): another griffe words some rows another
way, and a held row would change.
"""

import argparse
import concurrent.futures as cf
import fcntl
import hashlib
import importlib.metadata
import json
import math
import os
import pathlib
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import typing

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ml.ingest.api_extract import (Layout, diff_series,  # noqa: E402
                                   holds_installed, installed_modules,
                                   module_at, resolve_layout)
from ml.ingest.download import (HELD_CHAIN, NotReached,  # noqa: E402
                                download_and_extract, held_chain,
                                installed_files, list_releases_with_meta,
                                open_wheel, plan_releases)
from ml.ingest.packages import (get_accepted_releases,   # noqa: E402
                                get_fixed_packages, get_taken_back)

# Where a run writes when no --out is given.
DATA = pathlib.Path("data")


class RunFiles:
    """The files of one run. They all live in one folder (--out)."""

    def __init__(self, out: pathlib.Path):
        out = pathlib.Path(out)
        # A path with .. in it is taken for the folder it will be. As
        # typed, data/new/.. names nothing while data/new is missing,
        # and names data/ as soon as the first file written has made
        # data/new. The folder that is checked has to be the folder
        # that is then written to (NOTES 42.4).
        self.out = out.resolve() if ".." in out.parts else out
        self.changes = self.out / "changes.csv"
        self.releases = self.out / "releases.csv"
        self.failures = self.out / "failures.csv"
        self.packages = self.out / "packages.csv"
        self.signatures = self.out / "signatures.csv"
        self.held_left = self.out / "held_left.csv"
        self.info = self.out / "run.json"
        self.done = self.out / "done.txt"
        self.written = self.out / "written.json"
        self.lock = self.out / "run.lock"
        self.sdists = self.out / "sdists"

    def appended(self) -> list[pathlib.Path]:
        """The files a run appends to, package by package."""
        return [self.changes, self.releases, self.failures, self.packages,
                self.signatures, self.held_left, self.done]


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
    # Added 26 Dec 2026 (NOTES §38.11, §43). Three values that were in
    # griffe's answer all along and were thrown away with it.
    #
    # old_position, new_position: where a moved parameter stood and
    # stands, PARAMETER_MOVED only. griffe's index: the first parameter
    # is 0 and self is counted.
    #
    # moved_to: where a removed name seems to have gone, OBJECT_REMOVED
    # only, and only for a name code imports of which there was one and
    # there is one, under the same top-level module (the rule is
    # api_extract.moved_to_of). A guess from names.
    "old_position",
    "new_position",
    "moved_to",
    # Added 30 Dec 2026 (NOTES §48). Is the name declared at moved_to
    # word for word as it was, in more than one line
    # (api_extract.same_definition)? True or False beside a moved_to,
    # empty without one. The loader sends a moved_to only with a True.
    "moved_to_same_text",
]
# Maps one-to-one onto the API's `package` table.
# not_picked_up (28 Dec 2026): the releases that came out since the
# dataset's last day under a lower version than the newest one a run
# takes, with a space between; empty in a run that starts from no
# dataset. The loader does not read it.
PACKAGE_COLS = ["package", "download_rank", "github_repo", "not_picked_up"]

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
#
# version_from (26 Dec 2026) is the older side of that pair, written for
# a release that was compared (analysed, analysed_clean) and left empty
# for every other. Until then the pair of a release where nothing broke
# was written nowhere.
RELEASE_COLS = ["package", "version", "released_at", "status", "n_changes",
                "version_from"]
FAILURE_COLS = ["package", "stage", "detail", "error_type", "message"]
# One row per function that has a PARAMETER_* row in a pair: its
# parameter list in the older and in the newer release, each a JSON
# array of {"name", "kind", "default"} in signature order
# (api_extract.parameter_list). One row however many of its parameters
# changed: redis.client.Redis.__init__ has 49 PARAMETER_* rows in one
# release of the published data file (7.4.1 to 8.0.0), and would have
# one row here.
SIGNATURE_COLS = ["package", "version_from", "version_to", "symbol",
                  "old_parameters", "new_parameters"]

# One row per release the dataset holds that a --catchup run did not
# analyse again. `held_status` is what the data file says of the release,
# and stays what the table says: the release has no row in releases.csv.
# `reason` is one of
#   not_listed       PyPI does not list the version any more
#   yanked           its source distribution is yanked now
#   no_sdist         it has no source distribution any more
#   download_failed  the download failed after its tries, or what came
#                    could not be unpacked
#   no_module        no importable module was found in the package
#   griffe           the comparison with the release before it raised
#   no_predecessor   the release before it could not be had, so the pair
#                    the dataset has for it could not be run
#   alone            no release beside it could be had
#   list_releases    PyPI's list of the package's releases could not be read
#   timeout, killed, pipeline, skipped
#                    the package as a whole: it ran past its limit, its
#                    process was killed twice, the pipeline itself
#                    failed, or it is left out on this system
#   reviewed         the release is on the reviewed list and held with a
#                    verdict: it is not analysed again (process_package)
# and `detail` is the error's text where there is one.
HELD_LEFT_COLS = ["package", "version", "held_status", "reason", "detail"]

# The reasons a reviewed release would be left for that say nothing
# about PyPI: it is written down as `reviewed` in their place. One that
# could not be had (download_failed, not_listed, yanked, no_sdist) keeps
# that reason. (A comparison that raises is not among them: a reviewed
# release's comparison is not looked at.)
AS_REVIEWED = ("alone", "no_predecessor", "no_module")

# The two held statuses that are verdicts: the release was compared with
# the one before it.
VERDICTS = ("analysed", "analysed_clean")

# What the published data file was made with. A run that analyses held
# releases again has to be made with the same, or rows the dataset holds
# come out worded another way (old_value and new_value are source text
# as this Python's ast writes it back, and griffe's messages changed
# between its versions). requirements.txt pins the same griffe;
# scripts/test_ingest_held.py checks that the two agree.
PINNED_GRIFFE = "2.3.0"
PINNED_PYTHON = (3, 12)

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
# The list applies on macOS only. Until 24 Dec 2026 it applied on every
# system unless BREAKRANK_NO_SKIP=1 was set, so a Linux run that forgot
# the variable left transformers out. BREAKRANK_NO_SKIP=1 still switches
# the list off on a Mac.
XPROTECT_BLOCKED = {"transformers"}


def xprotect_skip() -> set[str]:
    """The packages to leave out on this system."""
    if sys.platform != "darwin" or os.environ.get("BREAKRANK_NO_SKIP"):
        return set()
    return set(XPROTECT_BLOCKED)


# The files that mark a folder as the frozen dataset: the sealed holdout,
# written by ml/features/build.py, and the list of its version pairs,
# written once by ml/holdout.py when build.py calls it. The guard goes by
# the two names and opens neither file.
SEALED_FILES = ("holdout.csv", "holdout_manifest.csv")

# The published data file. Its manifest records the sha256 of the four
# files it was built from (scripts/build_bundle.py).
BUNDLE = ROOT / "fixer" / "data" / "breakrank.sqlite"


# --------------------------------------------------------------- small helpers

def append_rows(path: pathlib.Path, rows: list[dict], columns: list[str]) -> None:
    """Append to a CSV, writing the header only if the file is new."""
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)[columns]
    df.to_csv(path, mode="a", header=not path.exists(), index=False)


def not_picked_up(path: pathlib.Path) -> dict[str, list[str]]:
    """The releases a run named as not picked up, by package: the
    column of packages.csv. {} for a file without one."""
    if not path.exists():
        return {}
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    if "not_picked_up" not in frame.columns:
        return {}
    return {p: v.split() for p, v in sorted(
        zip(frame["package"], frame["not_picked_up"])) if v}


def load_done(done: pathlib.Path) -> set[str]:
    if not done.exists():
        return set()
    return {line.strip() for line in done.read_text().splitlines() if line.strip()}


def mark_done(done: pathlib.Path, package: str) -> None:
    done.parent.mkdir(parents=True, exist_ok=True)
    with done.open("a") as f:
        f.write(package + "\n")


def note_written(files: RunFiles) -> None:
    """Write down how long each of the run's files is, now that every
    package named in done.txt is whole in them. One small file, put in
    place whole, so it is never half of an old state and half of a new
    one."""
    sizes = {p.name: p.stat().st_size for p in files.appended()
             if p.exists()}
    tmp = files.written.with_name(files.written.name + ".tmp")
    tmp.write_text(json.dumps(sizes) + "\n", encoding="utf-8")
    os.replace(tmp, files.written)


def cut_back(files: RunFiles) -> dict[str, int]:
    """
    Take out of the run's files what was written after the last package
    that is whole in them. Returns {file name: bytes taken out}.

    WHAT A HARD KILL LEAVES. A package's rows are appended to the run's
    files and then its name to done.txt. A run that is killed outright
    in between (signal 9, the power) leaves the rows without the name:
    the rerun does the package again and its rows are in the files
    twice. Killed in the middle of a row, it leaves half a line, and the
    next row written is joined to it. The files alone do not say where
    the last whole package ends. So after every package the run writes
    down how long each file is (note_written), done.txt among them, and
    a rerun cuts each file back to that length before it reads done.txt.
    Whatever was written later goes: at most one package's rows, and
    its name if the kill came after the name and before the lengths.
    That package is then simply not done.

    A file that was not there at the last finished package is removed,
    not emptied: its header comes with its first row.

    A folder with no written.json is left as it is: a run from before
    26 Dec 2026, or one that finished no package. A file that is
    SHORTER than written down was changed by something else, a line
    taken out of done.txt by hand for one, and the rows that belong to
    it are still in the other files. That is refused (ValueError).
    """
    if not files.written.exists():
        return {}
    try:
        sizes = json.loads(files.written.read_text(encoding="utf-8"))
        sizes = {str(name): int(size) for name, size in sizes.items()}
    except (ValueError, AttributeError, TypeError):
        raise ValueError(f"{files.written} cannot be read") from None
    have = {p: p.stat().st_size for p in files.appended() if p.exists()}
    for p, size in have.items():
        if size < sizes.get(p.name, 0):
            raise ValueError(
                f"{p} is shorter than the run left it ({size:,} bytes, "
                f"{sizes[p.name]:,} written down)")
    for name in sizes:
        if not (files.out / name).exists():
            raise ValueError(f"{files.out / name} is gone, and the run "
                             "left it there")
    cut = {}
    for p, size in have.items():
        whole = sizes.get(p.name, 0)
        if size == whole:
            continue
        if whole:
            with p.open("r+b") as f:
                f.truncate(whole)
        else:
            p.unlink()
        cut[p.name] = size - whole
    return cut


# For how many seconds a run asks again for a folder that is taken.
LOCK_WAIT_S = 2


def lock_folder(files: RunFiles):
    """
    Take the folder for this run. Returns (the open lock file, "") or
    (None, what the file says of the run that has it).

    ONE RUN AT A TIME IN A FOLDER. Two runs appending to the same files
    write their rows into each other's, and each skips what the other
    has marked done while its rows are half written. The lock is on a
    file in the folder and is held for as long as that file is open:
    the life of the process. It needs no clearing up: a run that is
    killed lets go of it with its last breath, and the file that stays
    behind says nothing by being there. Only a child that was being
    started in that moment has it open a little longer, until it is a
    program of its own. So the folder is asked for again for a moment.
    """
    files.out.mkdir(parents=True, exist_ok=True)
    f = open(files.lock, "a+", encoding="utf-8")
    until = time.monotonic() + LOCK_WAIT_S
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.monotonic() < until:
                time.sleep(0.05)
                continue
        f.seek(0)
        holder = f.read().strip()
        f.close()
        return None, holder or "another process"
    f.seek(0)
    f.truncate()
    f.write(f"process {os.getpid()}\n")
    f.flush()
    return f, ""


def local_free(text: str, sdists: pathlib.Path | None = None) -> str:
    """
    `text` without this machine's folders: the folder the source was
    unpacked into is written data/sdists, as in a row's explanation
    (canonical_location), the repository's folder <repository>, and the
    home folder ~.

    A failure's message is data: failures.csv is read, compared between
    runs, and leaves the machine with the run's other files. The same
    failure has to give the same row wherever the run was made, and a
    row is no place for the name of somebody's home folder.
    """
    swaps = [(str(ROOT), "<repository>"), (str(pathlib.Path.home()), "~")]
    if sdists is not None:
        swaps.insert(0, (str(sdists), CANONICAL_SDISTS))
    # The longest folder first: one of them can lie inside another.
    for folder, name in sorted(swaps, key=lambda x: -len(x[0])):
        if len(folder) > 1:
            text = text.replace(folder, name)
    return text


def published_hashes(bundle: pathlib.Path | None = None) -> dict[str, str] | None:
    """
    sha256 -> file name, for the files the published data was built from.

    None when the data file is not there or cannot be read. Then no file
    can be compared with it, only the holdout's two names protect a
    folder, and main() says so.
    """
    bundle = BUNDLE if bundle is None else pathlib.Path(bundle)
    if not bundle.exists():
        return None
    # Read-only, and as a URI so that a path with a space in it still opens.
    uri = bundle.resolve().as_uri() + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        return None
    try:
        rows = dict(con.execute("SELECT key, value FROM manifest").fetchall())
    except sqlite3.Error:
        return None
    finally:
        con.close()
    return {value: rows.get("source_" + key[len("sha256_"):], key)
            for key, value in rows.items() if key.startswith("sha256_")}


def frozen_reasons(out: pathlib.Path,
                   bundle: pathlib.Path | None = None) -> list[str]:
    """
    Why `out` must not be written to: one line per reason, none if it is free.

    THE FROZEN DATASET IS NOT A PLACE TO RUN. The sealed holdout and every
    number in the write-up are counted on one set of files, which exists
    on one machine and is not in git. A run appends to changes.csv, and
    --restart deletes it. So a folder is refused when it holds the
    holdout's files, or a file whose sha256 the published data file names
    as its source. Checked before anything is written or deleted, by
    main() and again by run().

    Only the folder itself is looked at, not a folder above it: a new
    folder inside the frozen one (data/catchup) is free, and a run there
    touches no file that was in data/ before. A folder typed with .. in
    its path is looked at as the folder it names once every folder on
    the way exists (RunFiles), so data/new/.. is data/ here too.
    """
    bundle = BUNDLE if bundle is None else pathlib.Path(bundle)
    files = RunFiles(out)
    reasons = [f"{files.out / name} is there: this folder holds the sealed "
               f"holdout" for name in SEALED_FILES
               if (files.out / name).exists()]
    known = published_hashes(bundle) or {}
    for path in (files.changes, files.releases, files.packages,
                 files.out / "usage.csv"):
        if known and path.exists():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in known:
                reasons.append(f"{path} is a file the published data was "
                               f"built from ({bundle.name}: {known[digest]})")
    return reasons


def short(e: Exception, limit: int = 200) -> str:
    """One-line error message, no newlines, safe for a CSV cell."""
    return " ".join(str(e).split())[:limit]


def left_row(package: str, version: str, held_status: str, reason: str,
             detail: str = "") -> dict:
    return {"package": package, "version": version,
            "held_status": held_status, "reason": reason, "detail": detail}


def unpinned(griffe: str | None = None,
             python: tuple[int, int] | None = None) -> str | None:
    """
    Why this interpreter must not start from the published data, or None
    when it may. The two arguments are for a test; left out, they are
    what is installed and what runs.
    """
    if griffe is None:
        try:
            griffe = importlib.metadata.version("griffe")
        except importlib.metadata.PackageNotFoundError:
            griffe = "not installed"
    if python is None:
        python = tuple(sys.version_info[:2])
    wrong = []
    if griffe != PINNED_GRIFFE:
        wrong.append(f"griffe is {griffe}, and has to be {PINNED_GRIFFE} "
                     f"(pip install griffe=={PINNED_GRIFFE})")
    if tuple(python) != PINNED_PYTHON:
        wrong.append("Python is " + ".".join(str(n) for n in python)
                     + ", and has to be "
                     + ".".join(str(n) for n in PINNED_PYTHON))
    return "; ".join(wrong) or None


def read_held(path: pathlib.Path) -> dict:
    """
    What a data file holds, for a run that starts from it:

        {"path": the file, "sha256": of its bytes,
         "as_of": the newest release date in it, YYYY-MM-DD,
         "statuses": {package: {version: status}},
         "taken_back": the lines of ml/ingest/taken_back.txt for this
                       file, "package version status", sorted}

    A release on that list has the status the list gives it, not the one
    in the file.

    Raises ValueError, with a sentence, when the file is not there, is
    not such a file, or holds no dated release, and when the list takes
    back a verdict the file does not hold.
    """
    path = pathlib.Path(path)
    if not path.is_file():
        raise ValueError(f"{path} is not there")
    uri = path.resolve().as_uri() + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
        try:
            rows = con.execute("SELECT package, version, analysis_status, "
                               "released_at FROM release").fetchall()
        finally:
            con.close()
    except sqlite3.Error as e:
        raise ValueError(f"{path} could not be read as a data file "
                         f"({short(e)})") from None
    statuses: dict[str, dict[str, str]] = {}
    for package, version, status, _ in rows:
        statuses.setdefault(package, {})[version] = status
    as_of = max((str(day)[:10] for _, _, _, day in rows if day), default="")
    if not as_of:
        raise ValueError(f"{path} holds no release with a date")
    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    taken_back = get_taken_back(sha256)
    for (package, version), now in taken_back.items():
        if statuses.get(package, {}).get(version) not in VERDICTS:
            raise ValueError(f"taken_back.txt names {package} {version}, "
                             f"and {path} holds no verdict for it")
        statuses[package][version] = now
    return {"path": str(path), "sha256": sha256, "as_of": as_of,
            "statuses": statuses, "taken_back": taken_back_lines(taken_back)}


def taken_back_lines(taken_back: dict) -> list[str]:
    """The list (packages.get_taken_back) as run.json has it."""
    return sorted(" ".join((*release, now))
                  for release, now in taken_back.items())


def reviewed_by_package(accepted, statuses: dict | None = None) -> dict:
    """
    The reviewed list (ml/ingest/accepted_releases.txt, as
    get_accepted_releases reads it) by package: {package: [versions]},
    the versions sorted as text.

    With `statuses` (what read_held gives), only the releases the
    dataset holds with a verdict. Those are the lines a run reads: such
    a release is not analysed again (process_package). For any other
    release the list is read by the checks after the run and by the
    load, not by the run.
    """
    out: dict[str, list[str]] = {}
    for package, version in sorted(accepted):
        if (statuses is None
                or statuses.get(package, {}).get(version) in VERDICTS):
            out.setdefault(package, []).append(version)
    return out


def reviewed_lines(held: dict) -> list[str]:
    """The lines of the reviewed list this run reads, as run.json has
    them: "package version", sorted."""
    return sorted(f"{package} {version}"
                  for package, versions in held.get("reviewed", {}).items()
                  for version in versions)


def run_info(held: dict, packages: int, versions: int) -> dict:
    """What run.json says of a run that starts from the published data."""
    return {"mode": "new_only" if held["new_only"] else "catchup",
            "held": pathlib.Path(held["path"]).name,
            "held_sha256": held["sha256"], "as_of": held["as_of"],
            "packages": packages, "versions": versions,
            "griffe": importlib.metadata.version("griffe"),
            "python": ".".join(str(n) for n in sys.version_info[:3]),
            "reviewed": reviewed_lines(held),
            "taken_back": held["taken_back"]}


def begun_otherwise(files: RunFiles, held: dict | None) -> str | None:
    """
    Why the run begun in this folder cannot be carried on as it is
    started now, or None when it can (or none was begun).

    A RUN IS FINISHED THE WAY IT WAS BEGUN. Packages that are done are
    not done again, so a folder begun without the published data and
    carried on with --catchup would hold, side by side, packages whose
    held releases were left alone and packages whose held releases were
    analysed again, and nothing in its files would say which. The same
    for a folder begun from one data file and carried on from another.
    run.json is written only by a run that starts from the published
    data; a folder with finished packages and no run.json was begun
    without it.

    The same for the reviewed list: a release named there that the
    dataset holds with a verdict is not analysed again, so a folder
    begun before a line was added and carried on after it would hold
    packages done under both lists. And for the list of verdicts that
    are taken back.
    """
    if not files.done.exists():
        return None
    try:
        before = json.loads(files.info.read_text(encoding="utf-8"))
        begun = (before.get("mode", ""), before.get("held_sha256", ""))
        lines = before.get("reviewed", [])
        taken = before.get("taken_back", [])
    except (OSError, ValueError):
        begun, lines, taken = ("", ""), [], []
    now = ("", "") if held is None else (
        "new_only" if held["new_only"] else "catchup", held["sha256"])
    if begun == now:
        if held is not None and lines != reviewed_lines(held):
            return (f"the reviewed list (ml/ingest/accepted_releases.txt) "
                    f"has changed since the run in {files.out} was begun "
                    f"(lines a run reads: {len(lines)} then, "
                    f"{len(reviewed_lines(held))} now)")
        if held is not None and taken != held["taken_back"]:
            return (f"the list of verdicts that are taken back "
                    f"(ml/ingest/taken_back.txt) has changed since the run "
                    f"in {files.out} was begun ({len(taken)} then, "
                    f"{len(held['taken_back'])} now)")
        return None
    said = {"": "without --catchup or --new-only", "catchup": "with --catchup",
            "new_only": "with --new-only"}
    if begun[0] != now[0]:
        return (f"the run in {files.out} was begun "
                f"{said.get(begun[0], begun[0])}, and this one is started "
                f"{said[now[0]]}")
    return (f"the run in {files.out} was begun from another data file "
            f"(sha256 {begun[1][:12]}, now {now[1][:12]})")


def held_for(held: dict | None, package: str) -> dict | None:
    """What process_package is given for one package: its own releases only."""
    if held is None:
        return None
    return {"statuses": held["statuses"].get(package, {}),
            "as_of": held["as_of"], "new_only": held["new_only"],
            "reviewed": list(held.get("reviewed", {}).get(package, []))}


# griffe starts every explanation with the file it found the change in,
# and that path starts with the folder the source was unpacked into:
#   data/sdists/requests/2.34.0/.../adapters.py:193: HTTPAdapter.max_retries: ...
# With --out the folder is no longer always data/sdists, and the same
# release would give a different row in every run folder. So the stored
# text names the folder the way every run before 24 Dec 2026 did, and a
# row does not depend on where the run wrote. ml/db.py takes the place
# off before the site shows the sentence when the place is a .py or
# .pyi file. A place that is a folder (below) stays in the sentence:
# the loader's pattern does not know it yet.
CANONICAL_SDISTS = "data/sdists"

# The location at the start of an explanation: a path, a colon, the line
# number, a colon. The path is a .py or .pyi file, or a folder when the
# change is on a namespace package (a folder with no __init__.py).
LOCATION = re.compile(r"(.*?):\d+: ")


def canonical_location(explanation: str, sdists: pathlib.Path,
                       cwd: pathlib.Path) -> str:
    """
    `explanation` with the unpack folder written as data/sdists.

    `sdists` is the unpack folder, resolved, and `cwd` the working
    directory. griffe resolves the folder it reads from: a link is
    followed and `..` is taken out. It then writes a file that lies
    below the working directory relative to it, and any other file in
    full. So the path is made whole again first. If the file then lies
    in the unpack folder, data/sdists is written in the folder's place.
    Any other text is returned as it came.
    """
    found = LOCATION.match(explanation)
    if not found:
        return explanation
    try:
        inside = (cwd / found.group(1)).relative_to(sdists)
    except ValueError:
        return explanation
    return (CANONICAL_SDISTS + "/" + inside.as_posix()
            + explanation[found.end(1):])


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


def process_package(
        name: str, rank: int, n_versions: int, timeout_s: int,
        sdists: pathlib.Path, held: dict | None = None, longer=None,
) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict],
           list[dict]]:
    """
    Diff every consecutive version pair of one package.

    Returns (rows, failures, package metadata, releases, signatures,
    held releases left as they are) and writes no
    output file. The caller does all the file I/O, which is what lets
    several of these run in parallel processes without two workers
    appending to the same CSV at the same time. The downloaded source goes
    under `sdists` and is deleted before this returns. The folder has to
    be named: there is no default, so that a direct call cannot unpack
    into the frozen dataset's data/sdists and delete there.

    THE WORKING DIRECTORY IS THE PACKAGE'S OWN FOLDER, sdists/<name>,
    while the package is analysed, and is put back afterwards. griffe
    depends on the working directory in three ways. It writes the place
    of a change relative to it when the place lies below it, and for a
    namespace package (a folder with no __init__.py) it can do nothing
    else: outside the working directory it raises, and the whole version
    pair is lost. It takes a module's name for a path when a file or
    folder of that name is in the working directory. And it looks there
    for what a relative line of a .pth file names. sdists/<name> is
    above all of the package's source, so nothing raises, and it holds
    one folder per version and nothing else, so a module's name or a
    .pth line finds something there only if a version is named exactly
    like it. One level up, in sdists, the folder <name> was taken for
    the module <name> in any version that has no such module: sniffio
    0.0.0 has none, and its pair 0.0.0 -> 1.0.0 came out analysed and
    clean where it has to fail (NOTES 42.2).

    A package that explodes is recorded and the run continues: nothing
    that goes wrong inside the package is raised here, except the
    timeout. That is the whole point. What can raise is the package's
    folder itself, when it cannot be made or entered, or the folder the
    call was made in, when that is gone.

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

    `held` (see held_for) makes the run start from the published data:
    the releases are chosen by download.plan_releases, and a release the
    dataset holds gets a row among the releases only when there is a
    result for it. The sixth list is the held releases without one.
    Without `held` it is empty.

    THE LIMIT IS FOR A WINDOW OF `n_versions` RELEASES, which is all a
    run without the dataset ever takes. A run that starts from it takes
    a chain of every release since: 136 of litellm on 26 Dec 2026, at
    some 16 seconds each. So once the releases are known, a chain longer
    than one window is given as many limits as it has windows (limit_for)
    and the alarm is set again from that moment. `longer`, when given,
    is called with the new number of seconds: the child tells the run
    that started it, which would otherwise kill it at the first limit.
    """
    unpacked = pathlib.Path(sdists).resolve()
    own = unpacked / name
    own.mkdir(parents=True, exist_ok=True)
    before = os.getcwd()
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(timeout_s)
    try:
        os.chdir(own)
        return _process_package(name, rank, n_versions, unpacked, held,
                                timeout_s, longer)
    finally:
        signal.alarm(0)
        os.chdir(before)
        shutil.rmtree(own, ignore_errors=True)


class Unpacked(typing.NamedTuple):
    """
    One release on disk, as a comparison can read it.

    `archive` is its source archive, `wheel` the Python files of its
    wheel, or None when they were not fetched. `fits` says that the
    archive holds what pip installs; of a release that has no wheel
    nothing else is known, and it fits.
    """
    archive: Layout
    wheel: Layout | None
    fits: bool

    def read(self, installed: bool) -> Layout | None:
        """Where it is read from: its archive or, when the files as
        `installed` are wanted, its wheel. None if it has none."""
        return self.wheel if installed else self.archive


def fetch_wheel(r: dict, dest: pathlib.Path, name: str) -> Layout:
    """The Python files of a release's wheel, unpacked below `dest` as
    pip installs them: only those, and only of the modules that are
    compared. Raises NotReached when a piece of it did not come."""
    root = dest / r["wheel"]["filename"].removesuffix(".whl")
    with open_wheel(r["wheel"]) as wheel:
        files = installed_files(wheel.namelist())
        modules, _ = installed_modules(files, name)
        for place, inside in files.items():
            if module_at(place) in modules:
                (root / place).parent.mkdir(parents=True, exist_ok=True)
                (root / place).write_bytes(wheel.read(inside))
    return Layout(root, modules)


def with_wheel(had: Unpacked, r: dict, dest: pathlib.Path,
               name: str) -> Unpacked:
    """The same release with its wheel's files beside its archive."""
    return had._replace(wheel=fetch_wheel(r, dest, name))


def fetch_release(r: dict, dest: pathlib.Path, name: str) -> Unpacked:
    """
    One release, downloaded and unpacked below `dest`, and what to
    compare of it (NOTES §45).

    THE WHEEL SAYS WHAT IS COMPARED, THE ARCHIVE IS WHERE IT IS READ. An
    archive does not say which of its folders is the package, and
    resolve_layout can only guess it from their names. So the guess is
    held against the wheel's list of files. If the folder holds what is
    installed, it is the package, and the modules read in it are those
    that pip installs. If it does not, the wheel's own files are read.

    Raises NotReached when the archive or the wheel did not come: what
    this release is compared by cannot be known then.
    """
    path = download_and_extract(r["url"], dest)
    if path is None:
        raise RuntimeError("could not work out the sdist layout")
    archive = Layout(*resolve_layout(path, name))
    if not r.get("wheel"):
        return Unpacked(archive, None, True)
    with open_wheel(r["wheel"]) as wheel:
        modules, own = installed_modules(installed_files(wheel.namelist()),
                                         name)
    if holds_installed(archive.root, own):
        return Unpacked(Layout(archive.root, modules), None, True)
    return Unpacked(archive, fetch_wheel(r, dest, name), False)


class NotOfOneKind(RuntimeError):
    """A pair that cannot be read from two archives nor from two wheels."""


def one_kind(segment: list[tuple[str, Unpacked]]
             ) -> list[list[tuple[str, Layout | None]]]:
    """
    A run of neighbouring releases in pieces, for diff_series: in each
    piece every release is read from its source archive, or every one
    from its wheel.

    LIKE IS COMPARED WITH LIKE. A pair is read from the two wheels when
    one of its releases needs that. An archive beside a wheel would show
    files as gone that no release ever installed, or that are only
    written when a wheel is built. So where the kind changes, the
    release between is in both pieces, read once from each.

    A pair that needs the wheels and lacks one of them is a piece of its
    own, and there is nothing to read in it: two times None.
    """
    pieces: list[tuple[bool | None, list]] = []
    for (older, a), (newer, b) in zip(segment, segment[1:]):
        installed = not (a.fits and b.fits)
        old, new = a.read(installed), b.read(installed)
        if old is None or new is None:
            pieces.append((None, [(older, None), (newer, None)]))
            continue
        if not pieces or pieces[-1][0] != installed:
            pieces.append((installed, [(older, old)]))
        pieces[-1][1].append((newer, new))
    return [piece for _, piece in pieces]


def compare(name: str, segment: list[tuple[str, Unpacked]],
            signatures: dict, history: dict):
    """The pairs of a run of neighbouring releases, as diff_series
    yields them: the two versions, and the rows or the error."""
    for piece in one_kind(segment):
        (older, old), (newer, _) = piece[:2]
        if old is None:
            yield older, newer, NotOfOneKind(
                "one of the two has no wheel, and the source archive of "
                "the other does not hold what pip installs")
        else:
            yield from diff_series(name, piece, signatures=signatures,
                                   module_history=history)


def limit_for(timeout_s: int, n_releases: int, n_versions: int) -> int:
    """The seconds a package may take: `timeout_s` for every window of
    `n_versions` releases its chain holds, a begun window counting as a
    whole one."""
    return timeout_s * max(1, math.ceil(n_releases / max(1, n_versions)))


def _process_package(
        name: str, rank: int, n_versions: int, sdists: pathlib.Path,
        held: dict | None = None, timeout_s: int | None = None, longer=None,
) -> tuple[list[dict], list[dict], list[dict], list[dict], list[dict],
           list[dict]]:
    failures: list[dict] = []
    meta: list[dict] = []
    rels: list[dict] = []
    sigs: list[dict] = []
    left: list[dict] = []
    base = sdists / name
    cwd = pathlib.Path.cwd()

    # What the dataset holds of this package, when the run starts from it.
    statuses = held["statuses"] if held else {}
    catchup = held is not None and not held["new_only"]
    # ON THE REVIEWED LIST AND HELD WITH A VERDICT: NOT ANALYSED AGAIN.
    # Both sides looked at such a release and decided that what the
    # dataset holds for it stays (NOTES §44: its rows come out another
    # way now, because of the order an earlier machine read its files
    # in, or because of earlier code). It is still downloaded and read,
    # as the release the next one is compared with; its own comparison
    # is not written, and it is left with the reason `reviewed`.
    # (With --new-only no held release is ever the newer side of a pair,
    # and the run is given no line of the list.)
    reviewed = {v for v in ((held or {}).get("reviewed") or ())
                if statuses.get(v) in VERDICTS}

    def said(e) -> str:
        """An error's text for a row: one line, without this machine's
        folders."""
        return short(local_free(str(e), sdists))

    def kept(version: str) -> bool:
        """Does the dataset hold this release in a chain?"""
        return statuses.get(version) in HELD_CHAIN

    def leave(version: str, reason: str, detail: str = "") -> None:
        """A held release this run has no result for. It gets no row
        among the releases, so a load leaves it as the table has it, and
        with --catchup it is written down with the reason: the first
        reason found, which is the cause. With --new-only nothing is
        written down: a held release is not analysed again there."""
        if catchup and all(x["version"] != version for x in left):
            if version in reviewed and reason in AS_REVIEWED:
                reason, detail = "reviewed", ""
            left.append(left_row(name, version, statuses[version], reason,
                                 detail))

    def failed(r: dict, reason: str) -> None:
        """A release of the chain that could not be analysed: a new one
        is analysis_failed, a held one keeps what the dataset says."""
        if kept(r["version"]):
            leave(r["version"], reason)
        else:
            rels.append({"package": name, "version": r["version"],
                         "released_at": (r.get("uploaded") or "")[:10],
                         "status": "analysis_failed", "n_changes": "",
                         "version_from": ""})

    # --- stage 1: what versions exist? -------------------------------------
    # One PyPI request gives both the release list and the package metadata
    # (github_repo). Fetching them separately would double the request count
    # for a field already in the response.
    try:
        if held is None:
            releases, info, skipped = list_releases_with_meta(
                name, last_n=n_versions)
            gone: list[dict] = []
        else:
            releases, info, skipped, gone = plan_releases(
                name, statuses, held["as_of"], last_n=n_versions,
                new_only=held["new_only"])
        meta = [{"package": name, "download_rank": rank,
                 "github_repo": info.get("github_repo"),
                 "not_picked_up": " ".join(info.get("not_picked_up", []))}]
        # Recorded even when the package goes on to fail: "we saw this
        # release and did not analyse it, here is why" is exactly the
        # answer that was missing, and it is most valuable for packages
        # that produce nothing at all (torch and friends ship wheels only).
        rels = [{"package": name, "version": s["version"], "released_at": "",
                 "status": s["status"], "n_changes": "", "version_from": ""}
                for s in skipped]
    except Exception as e:
        failures.append({"package": name, "stage": "list_releases", "detail": "",
                         "error_type": type(e).__name__, "message": said(e)})
        for version in held_chain(statuses):
            leave(version, "list_releases", said(e))
        return [], failures, meta, rels, sigs, left

    # A chain longer than one window: as many limits as it has windows,
    # counted from here, and the run is told (process_package).
    if timeout_s is not None:
        limit = limit_for(timeout_s, len(releases), n_versions)
        if limit > timeout_s:
            signal.alarm(limit)
            if longer is not None:
                longer(limit)

    # A held release that PyPI no longer has, as plan_releases found it.
    # It stays in `releases` with no address, so the chain breaks there.
    for g in gone:
        leave(g["version"], g["reason"])
        if not catchup:
            # The baseline of a --new-only run. Nothing is compared with
            # it, and the first release after it has no baseline.
            failures.append({"package": name, "stage": "baseline",
                             "detail": g["version"],
                             "error_type": "HeldReleaseGone",
                             "message": "the newest release the dataset "
                                        "holds cannot be had from PyPI "
                                        f"({g['reason']})"})

    if len(releases) < 2:
        if any(kept(r["version"]) for r in releases):
            # A package the dataset holds, with nothing after its one
            # release in the chain (and with --new-only the usual case:
            # nothing new). Nothing to compare, and nothing went wrong.
            for r in releases:
                leave(r["version"], "alone")
            return [], failures, meta, rels, sigs, left
        failures.append({"package": name, "stage": "list_releases",
                         "detail": f"{len(releases)} sdist releases",
                         "error_type": "TooFewReleases",
                         "message": "needs at least 2 versions with a source distribution"})
        return [], failures, meta, rels, sigs, left

    # --- stages 2 to 4, one window of releases at a time -------------------
    # A RUN WITHOUT THE DATASET HAS ONE WINDOW, its --versions releases,
    # and what follows is then what it always was: fetch them all, find
    # the module, compare the pairs. A run that starts from the dataset
    # has a chain of every release since, and a chain fetched whole does
    # not fit a disk: litellm's 137 releases unpack to 156 MB each, 21 GB
    # at once, and botocore's 74 to 12 GB (NOTES §44). So a chain is
    # worked through window by window. Each window is fetched, compared
    # and deleted before the next is fetched, and the last release of a
    # window stays on disk as the one the next window's first release is
    # compared with. On disk at any time: one window and one release.
    uploaded = {r["version"]: r["uploaded"] for r in releases}
    rows: list[dict] = []

    def rel(version, status, n_changes="", version_from=""):
        rels.append({"package": name, "version": version,
                     "released_at": uploaded.get(version, "")[:10],
                     "status": status, "n_changes": n_changes,
                     "version_from": version_from})

    def collect(futures: dict, have: dict, not_reached: dict) -> None:
        """What the futures bring, by release, into `have`. A release for
        which one raises is not had, and gets a failure row."""
        for future in cf.as_completed(futures):
            version = futures[future]["version"]
            try:
                have[version] = future.result()
            except Exception as e:
                have.pop(version, None)
                failures.append({"package": name, "stage": "download",
                                 "detail": version,
                                 "error_type": type(e).__name__,
                                 "message": said(e)})
                if isinstance(e, NotReached):
                    not_reached[version] = failures[-1]

    window = max(2, n_versions)
    carry = None                # the last release of the window before,
    carried_as = None           # when it was had, and what it was read from
    paired = False              # whether it was compared there
    no_file: dict = {}          # the failure row of the release before,
                                # when its file could not be fetched
    history: dict = {}          # breakages per module so far in this
    history_end = None          # unbroken run, and the version it ends at
    for at in range(0, len(releases), window):
        chunk = releases[at:at + window]
        last_window = at + window >= len(releases)

        # --- stage 2: download the window's versions, all at the same time
        # Six versions used to download one after another, and a download is
        # almost entirely waiting on PyPI — the CPU sits idle through all of
        # it. Threads are right here even though the outer pool needs
        # processes: the GIL is released during network I/O, so six waits
        # overlap. griffe parsing later is the part that needs real cores.
        #
        # Kept deliberately small. Twelve worker processes each opening six
        # connections is 72 at once, and the Day-3 usage scan showed a burst
        # of failures late in a 1,500-package run that looked a lot like PyPI
        # throttling. Four is a speedup; seventy-two is a rate limit.
        have: dict[str, Unpacked] = {}
        if carry is not None:
            have[carry["version"]] = carried_as
        not_reached: dict[str, dict] = {}
        dl = cf.ThreadPoolExecutor(max_workers=DOWNLOAD_THREADS)
        try:
            collect({dl.submit(fetch_release, r, base / r["version"],
                               name): r for r in chunk if r["url"]},
                    have, not_reached)
            # A pair one of whose releases is read from its wheel is read
            # from two (one_kind), so the other one's is fetched as well.
            line = ([carry] if carry is not None else []) + chunk
            beside = {r["version"]: r for pair in zip(line, line[1:])
                      if all(x["version"] in have for x in pair)
                      and not all(have[x["version"]].fits for x in pair)
                      for r in pair
                      if r.get("wheel") and have[r["version"]].wheel is None}
            collect({dl.submit(with_wheel, have[r["version"]], r,
                               base / r["version"], name): r
                     for r in beside.values()}, have, not_reached)
        finally:
            # wait=False so a package timeout is not held up by in-flight
            # downloads finishing on their own schedule.
            dl.shutdown(wait=False, cancel_futures=True)

        # The release kept from the window before, whose wheel was wanted
        # now and did not come: the pair with it cannot be compared, as
        # if the window had begun after a release that was not had.
        if carry is not None and carry["version"] not in have:
            no_file = not_reached.get(carry["version"], {})
            shutil.rmtree(base / carry["version"], ignore_errors=True)
            carry = None

        # WHERE THE CHAIN STOPS FOR THIS RUN (NOTES §44.2). A new release
        # whose file could not be fetched is not a failed one: the next
        # run tries it again, if this one leaves no word of it. Nor may
        # anything after it be written: the dataset would hold a later
        # release then, and a run never looks below the newest one it
        # holds. So the first new release that did not come, or whose
        # predecessor in the chain did not, ends the chain here, and it
        # and everything after it wait. Only in a run that starts from
        # the dataset: that is the kind another one follows.
        ends = False
        for i, r in enumerate(chunk if held is not None else []):
            before, no_file = no_file, not_reached.get(r["version"], {})
            if not kept(r["version"]) and (no_file or before):
                waiting = releases[at + i:]
                (no_file or before)["message"] += (
                    f"; {len(waiting)} new release(s) wait for the next run")
                for w in chunk[i:]:
                    have.pop(w["version"], None)
                chunk, last_window, ends = chunk[:i], True, True
                break

        # A version we could not download is analysis_failed, and it is the
        # reason the chain is split below — recorded here so the gap in the
        # chain has a stated cause rather than being inferred from a silence.
        # When every download failed, that is each version of the window.
        for r in chunk:
            if r["version"] not in have:
                failed(r, "download_failed")

        # --- stage 3: what is this thing actually called when you import it?
        # The PyPI name and the import name disagree for ~30% of packages
        # (typing-extensions -> typing_extensions, pyyaml -> yaml), so it
        # was looked up when the release was fetched. Asked here of the
        # newest version of the window we managed to download. If that
        # one has no module, nothing of the window can be compared.
        came = [r for r in chunk if r["version"] in have]
        if came:
            newest = have[came[-1]["version"]]
            if not newest.read(not newest.fits).modules:
                failures.append({"package": name, "stage": "resolve_module",
                                 "detail": came[-1]["version"],
                                 "error_type": "NoPythonModule",
                                 "message": "no importable module in the "
                                            "sdist — compiled-only or not a "
                                            "Python package"
                                 if newest.fits else
                                 "pip installs no Python module of this "
                                 "release that can be imported"})
                for r in came:
                    failed(r, "no_module")
                    del have[r["version"]]
                    shutil.rmtree(base / r["version"], ignore_errors=True)

        # --- stage 4: diff consecutive pairs ------------------------------
        # One pass down the version chain, parsing each version once instead
        # of twice. Parsing is ~70% of the pipeline's total runtime
        # (measured), so this is where the wall clock actually lives.
        #
        # A version we failed to download BREAKS THE CHAIN. Simply dropping
        # it would leave 2.1.0 sitting next to 2.1.2 and we would diff those
        # as if they were neighbours — a pair that never existed, and a
        # direct violation of the consecutive-pairs rule the whole project
        # rests on (anything introduced in 2.1.1 would be misattributed to
        # 2.1.2). So split the releases into unbroken runs and diff each run
        # separately. The release kept from the window before stands first.
        segments, alone, current = [], [], []
        for r in ([carry] if carry is not None else []) + chunk + [None]:
            if r is not None and r["version"] in have:      # None closes
                current.append((r["version"], have[r["version"]]))
                continue
            if len(current) >= 2:
                segments.append(current)
            elif current:
                alone.append(current[0][0])
            current = []
        carried = carry["version"] if carry is not None else None
        last = chunk[-1]["version"] if chunk else None
        waits = last in have and not last_window

        # A release with none beside it is compared with nothing and has
        # no row, as before. A held one is written down as left. Two of
        # them are not judged here: the release kept from the window
        # before, if it had its pair there, and this window's last
        # release, which the next window may still give a neighbour.
        for version in alone:
            if (version == carried and paired) or (version == last and waits):
                continue
            if kept(version):
                leave(version, "alone")

        # modules=None so diff_series takes the union across the run rather
        # than only the newest version's names (see its docstring).
        for segment in segments:
            # THE OLDEST VERSION IN A SEGMENT HAS NO PREDECESSOR TO DIFF
            # AGAINST. It is not clean — nothing was compared. Calling it
            # analysed_clean would have the site say "safe to upgrade" about
            # a release we never examined, which is the one failure mode
            # this feature must not have. The API side added `no_baseline`
            # for exactly this and was right to.
            #
            # A HELD RELEASE THAT STARTS A SEGMENT. With --new-only it is
            # the baseline and gets no row. With --catchup it gets none
            # either when the dataset has a verdict for it: it starts the
            # segment only because the release before it could not be had,
            # and the pair behind its verdict was not run again. Held as
            # anything else, nothing is compared with it now either, and
            # no_baseline says so.
            #
            # The release kept from the window before starts nothing if
            # it was compared there: its segment only goes on.
            first = segment[0][0]
            if first == carried and paired:
                pass
            elif kept(first) and (not catchup or statuses[first] in VERDICTS):
                leave(first, "no_predecessor")
            else:
                rel(first, "no_baseline")
            if history_end != first:
                history = {}            # a new run: nothing happened before it

            lists: dict = {}
            for vf, vt, found in compare(name, segment, lists, history):
                if vt in reviewed:
                    leave(vt, "reviewed")
                    continue
                if isinstance(found, Exception):
                    failures.append({"package": name, "stage": "griffe",
                                     "detail": f"{vf} -> {vt}",
                                     "error_type": type(found).__name__,
                                     "message": said(found)})
                    if kept(vt):
                        leave(vt, "griffe", said(found))
                    else:
                        rel(vt, "analysis_failed")
                    continue

                for r in found:
                    r["package_rank"] = rank
                    r["version_from"] = vf
                    r["version_to"] = vt
                    r["released_at"] = uploaded[vt][:10]
                    r["explanation"] = canonical_location(r["explanation"],
                                                          sdists, cwd)
                rows.extend(found)
                # The parameter lists of this pair's changed functions, as
                # JSON text: a CSV cell holds one string.
                sigs.extend(
                    {"package": name, "version_from": vf, "version_to": vt,
                     "symbol": g["symbol"],
                     "old_parameters": json.dumps(g["old_parameters"]),
                     "new_parameters": json.dumps(g["new_parameters"])}
                    for g in lists.get((vf, vt), []))
                # n_changes belongs to the PAIR (vf -> vt) and is filed
                # under vt: "what breaks if you upgrade TO this". The pair's
                # older side goes with it, also when nothing broke.
                rel(vt, "analysed" if found else "analysed_clean",
                    len(found), vf)
            history_end = segment[-1][0]

        # The window is done. Its source goes now, all but its last
        # release when another window follows: that one is the release
        # the next window's first is compared with.
        for version in have:
            if not (waits and version == last):
                shutil.rmtree(base / version, ignore_errors=True)
        if waits:
            carry, carried_as = chunk[-1], have[last]
            paired = any(segment[-1][0] == last for segment in segments)
        else:
            carry, carried_as, paired = None, None, False
        if ends:
            break

    # --- stage 5: clean up -------------------------------------------------
    # Delete the source now, while we still know it is safe to. Skipping this
    # is how a 300-package run fills a laptop and dies at package 180.
    shutil.rmtree(base, ignore_errors=True)

    return rows, failures, meta, rels, sigs, left


# ---------------------------------------------- one package, in its own process

# What a child runs: process_package for ONE package, and the six result
# lists written to a file as JSON. The parent reads that file. A child
# never touches the run's CSVs. Its ninth argument, when it has one and
# it is not empty, is a file with what the dataset holds of the package
# (held_for), written by the parent for this child.
WORKER = r'''
import json, os, pathlib, sys
# No import from the working directory: process_package moves it to
# where downloaded source is unpacked.
sys.path[:] = [sys.argv[1]] + [p for p in sys.path if p not in ("", ".")]
from ml.ingest.run_ingest import PackageTimeout, process_package, watch_parent
name, rank = sys.argv[2], int(sys.argv[3])
n_versions, timeout_s = int(sys.argv[4]), int(sys.argv[5])
sdists, result = pathlib.Path(sys.argv[6]).resolve(), sys.argv[7]
watch_parent(int(sys.argv[8]), sdists / name)
held = None
if len(sys.argv) > 9 and sys.argv[9]:
    held = json.loads(pathlib.Path(sys.argv[9]).read_text(encoding="utf-8"))
limit = [timeout_s]
def longer(seconds):
    # A long chain: the limit that now holds, for the run to read
    # (run_child). Put in place whole, so it is never read half written.
    limit[0] = seconds
    pathlib.Path(result + ".limit.tmp").write_text(str(seconds))
    os.replace(result + ".limit.tmp", result + ".limit")
try:
    rows, failures, meta, rels, sigs, left = process_package(
        name, rank, n_versions, timeout_s, sdists, held, longer)
    payload = {"status": "ok", "rows": rows, "failures": failures,
               "meta": meta, "rels": rels, "sigs": sigs, "left": left}
except PackageTimeout:
    payload = {"status": "timeout", "limit": limit[0]}
with open(result, "w", encoding="utf-8") as f:
    json.dump(payload, f)
'''

# How long past its own alarm a child may live before the parent kills it.
# The alarm inside the child (process_package) is the real limit. This one
# only catches a child stuck where the alarm cannot reach it.
GRACE_S = 120

_children: set[subprocess.Popen] = set()
_children_lock = threading.Lock()


def kill_group(p: subprocess.Popen) -> None:
    """Kill one child that still runs, and whatever it started."""
    if p.returncode is not None:        # ended and collected: its number
        return                          # may belong to another process now
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def kill_children() -> None:
    """
    Kill every child still running. For a run that is stopped.

    The children are those of this process: one run at a time.
    """
    with _children_lock:
        running = list(_children)
    for p in running:
        kill_group(p)


def watch_parent(parent: int, leftover: pathlib.Path) -> None:
    """
    Called by a child: end this process when the run that started it is
    gone.

    A child has a session of its own, so what ends the run does not end
    the child with it: not Ctrl-C, not a closed terminal, not a kill.
    The run stops its children itself when it can (see `run`). When it
    cannot, because it was killed outright, the child notices here that
    its parent is no longer the process that started it, deletes what
    it had unpacked and exits. It looks every two seconds, from the
    moment the child's imports are done.

    `leftover` is the package's folder as a full path, because the
    child changes its working directory while it works. The deleting
    is one attempt: a download that is still being unpacked at that
    moment can leave a file. The temp folder of the dead run stays
    too; nothing reads it again.
    """
    def watch() -> None:
        while os.getppid() == parent:
            time.sleep(2)
        shutil.rmtree(leftover, ignore_errors=True)
        os._exit(1)

    threading.Thread(target=watch, daemon=True).start()


def run_child(pkg: dict, n_versions: int, timeout_s: int,
              sdists: pathlib.Path, tmp: pathlib.Path,
              worker: str = WORKER, held: dict | None = None,
              ) -> tuple[str, dict]:
    """
    Run one package in a process of its own. Returns (status, payload).
    `held` is what the dataset holds of this package (held_for), for a
    run that starts from it.

    status is one of
        ok       payload holds rows, failures, meta, rels, sigs and left
        timeout  the package ran past its limit; payload["limit"] is
                 the limit that held, in seconds
        killed   the system killed the process; payload["signal"] is the
                 signal's number
        error    the process ended without a result; payload["message"]
                 is the last line it printed

    THE CHILD GETS A SESSION OF ITS OWN, as it had in
    scripts/ingest_resilient.py. NOTES §18 has XProtect's kill on a Mac
    as a signal 9 to the whole process group, and a session of its own
    puts the child in a group of its own. What is shown: when the
    child's process is killed (signal 9, by hand, in a real run on
    Linux), the run goes on and only that package is tried again
    (NOTES 42.1, and 42.4 for the runner as it is now, where the second
    try goes through the pool). The kernel's kill for lack of memory is
    that same signal to one process. A kill by XProtect has not been
    tried with this runner: transformers, the package that set it off,
    is still left out on a Mac. The other side of a session of its own
    is that nothing sent to the run reaches the child, so the run has
    to stop its children itself (see `run`).
    """
    name = pkg["name"]
    result = tmp / f"{name}.json"
    result.unlink(missing_ok=True)
    # A name of its own, which no package's result can have: a result is
    # <package>.json, and a package's name has no space in it.
    given = tmp / f"{name} held.json"
    if held is not None:
        given.write_text(json.dumps(held), encoding="utf-8")
    cmd = [sys.executable, "-c", worker, str(ROOT), name, str(pkg["rank"]),
           str(n_versions), str(timeout_s), str(sdists), str(result),
           str(os.getpid()), str(given) if held is not None else ""]
    p = subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors="replace")
    with _children_lock:
        _children.add(p)
    started = time.time()
    limit = timeout_s
    longer = pathlib.Path(str(result) + ".limit")
    longer.unlink(missing_ok=True)
    try:
        try:
            while True:
                left_s = started + limit + GRACE_S - time.time()
                try:
                    printed, _ = p.communicate(timeout=max(left_s, 0.1))
                    break
                except subprocess.TimeoutExpired:
                    # Past the limit. A child with a long chain has given
                    # itself a longer one and written it down (WORKER);
                    # then that is the limit, counted from the start, a
                    # little more than the child's own count. Otherwise,
                    # or past that one too, the child is stuck where its
                    # own alarm cannot reach it.
                    try:
                        told = int(longer.read_text())
                    except (OSError, ValueError):
                        told = 0
                    if told > limit:
                        limit = told
                        continue
                    kill_group(p)
                    p.communicate()
                    return "timeout", {"limit": limit}
        except BaseException:
            # An interrupt reached this thread while it waited. That is a
            # direct call from the main thread: in a run this is a pool
            # thread, and the run's handlers only leave a note. The child
            # did not get the interrupt, having a session of its own, so
            # it is stopped here, before it is taken off the list of
            # running children below.
            kill_group(p)
            p.communicate()
            raise
        if p.returncode < 0:
            return "killed", {"signal": -p.returncode}
        if p.returncode == 0 and result.exists():
            payload = json.loads(result.read_text(encoding="utf-8"))
            return payload.pop("status"), payload
        lines = [line for line in printed.splitlines() if line.strip()]
        return "error", {"message": lines[-1] if lines else
                         f"exit code {p.returncode}, nothing printed",
                         "printed": printed}
    finally:
        with _children_lock:
            _children.discard(p)
        result.unlink(missing_ok=True)
        given.unlink(missing_ok=True)
        longer.unlink(missing_ok=True)
        # A child that was killed never reached its own clean-up.
        shutil.rmtree(sdists / name, ignore_errors=True)


def failure(name: str, stage: str, error_type: str, message: str,
            detail: str = "") -> dict:
    return {"package": name, "stage": stage, "detail": detail,
            "error_type": error_type, "message": message}


def run(packages: list[dict], files: RunFiles, n_versions: int = 6,
        workers: int = 1, timeout_s: int = 1800,
        worker: str | None = None, held: dict | None = None) -> dict:
    """
    Process `packages`, each in a process of its own, and write the run's
    files. Returns what happened: the number of packages finished, the
    rows written, the names that timed out, were killed, ended in an
    error, or were killed once and fine on the second try, and whether
    the run was stopped before its end.

    A KILLED PACKAGE IS TRIED ONCE MORE, ALONE. This is reasoned, not
    measured: if the kill was for lack of memory, the package has the
    most room when nothing runs beside it. The like case for time is
    measured: transformers timed out beside nine others and finished in
    3.1 minutes by itself (the note on the timeout above). So a killed
    package is not written off in the first pass. It waits until every
    other package is through and runs again with nothing beside it.
    Killed a second time, it is a failure row with the signal's number,
    and the run still ends normally.

    NO CHILD OUTLIVES THE RUN. A run that is stopped (Ctrl-C, SIGTERM,
    SIGHUP) or that fails itself kills the children that are running
    before it ends, and before it says that it was stopped: the output
    may be gone by then. A run that is killed outright cannot do that,
    and then each child ends by itself (watch_parent). The three
    signals are taken over only when run() is called in the main
    thread, the one place where Python lets a handler be set; called
    from another thread, a signal does what it did before. While a run
    stops, more of the three are only noted: one that hangs there is
    ended with Ctrl-backslash or kill -9, and its children then end by
    themselves.

    The frozen dataset is refused here too, not only by main(), so that
    a call from other code cannot write into it either.

    `held` makes the run start from the published data: what read_held
    gives, and "new_only" (True for --new-only, False for --catchup).
    With --catchup a package that ends without a result (timeout,
    killed twice, an error of the pipeline) has each of its held
    releases written to held_left.csv: every held release of a finished
    package is then in releases.csv or in held_left.csv, never in both
    and never in neither.
    """
    reasons = frozen_reasons(files.out)
    if reasons:
        raise ValueError("a run does not write into the frozen dataset: "
                         + "; ".join(reasons))
    total = len(packages)
    # held_left.csv is a --catchup file: nothing is written to it by a
    # run that does not analyse held releases again, whatever a child
    # hands back.
    catching_up = held is not None and not held["new_only"]
    counts = {"finished": 0, "rows": 0, "left": 0, "timeout": [],
              "killed": [], "error": [], "second_try": [],
              "interrupted": False}
    started = time.time()

    def record(pkg: dict, status: str, payload: dict) -> None:
        name = pkg["name"]
        rows, failures, meta, rels, sigs, left = [], [], [], [], [], []
        if status == "ok":
            rows, failures = payload["rows"], payload["failures"]
            meta, rels = payload["meta"], payload["rels"]
            sigs = payload.get("sigs", [])
            if catching_up:
                left = payload.get("left", [])
        elif status == "timeout":
            # Expected for a handful of giants. Data, not a crash.
            failures = [failure(
                name, "timeout", "Timeout",
                f"exceeded {payload.get('limit', timeout_s)}s")]
        elif status == "killed":
            failures = [failure(
                name, "killed", "KilledBySignal",
                "the package's process was killed twice, the second time "
                "with nothing running beside it",
                detail=f"signal {payload['signal']}")]
        else:
            # A bug in our own code, not in the package. What the child
            # printed, its traceback, is shown; the row keeps the last line.
            if payload.get("printed", "").strip():
                print(payload["printed"].rstrip("\n"), flush=True)
            failures = [failure(
                name, "pipeline", "UnexpectedError",
                short(local_free(payload["message"],
                                 files.sdists.resolve())))]
        if status != "ok":
            counts[status].append(name)
            if catching_up:
                mine = held["statuses"].get(name, {})
                left = [left_row(name, version, mine[version],
                                 "pipeline" if status == "error" else status,
                                 failures[0]["message"])
                        for version in held_chain(mine)]

        append_rows(files.changes, rows, CHANGE_COLS)
        append_rows(files.releases, rels, RELEASE_COLS)
        append_rows(files.failures, failures, FAILURE_COLS)
        append_rows(files.packages, meta, PACKAGE_COLS)
        append_rows(files.signatures, sigs, SIGNATURE_COLS)
        append_rows(files.held_left, left, HELD_LEFT_COLS)
        mark_done(files.done, name)
        # The package is whole in the files: from here a rerun keeps it
        # (cut_back).
        note_written(files)
        counts["finished"] += 1
        counts["rows"] += len(rows)
        counts["left"] += len(left)

        n = counts["finished"]
        flag = "" if not failures else f"  ({len(failures)} failure(s))"
        rate = n / max(time.time() - started, 1e-9)
        eta = (total - n) / rate / 60 if rate else 0
        print(f"[{n:>4}/{total}] {name:<26} "
              f"{len(rows):>5} rows   eta {eta:>5.1f} min{flag}", flush=True)

    def child(pkg: dict, tmp: pathlib.Path) -> tuple[str, dict]:
        try:
            return run_child(pkg, n_versions, timeout_s, files.sdists, tmp,
                             worker or WORKER, held_for(held, pkg["name"]))
        except Exception as e:      # the child could not be started or read
            return "error", {"message": f"{type(e).__name__}: {e}"}

    # STOPPING IS ASKED FOR, NOT FORCED. Ctrl-C, SIGTERM (a plain kill)
    # and SIGHUP (the terminal is closed) only leave a note that the run
    # is to stop. This thread looks for the note between packages, so
    # none of the three interrupts the writing of a package's rows, and
    # then it stops the children itself: they have sessions of their own
    # and none of the three reaches them. A signal that was being
    # ignored when the run began stays ignored; that is how nohup keeps
    # a run alive after the terminal is closed. The note is a list
    # because appending to one takes no lock, and a second signal can
    # arrive while the first is being noted.
    stop: list[int] = []

    def note(signum, _frame) -> None:
        stop.append(signum)

    previous = {}
    again: list[dict] = []
    started_futures: list[cf.Future] = []
    whole = False
    with tempfile.TemporaryDirectory(prefix="breakrank-ingest-") as tmp_name:
        tmp = pathlib.Path(tmp_name)
        pool = cf.ThreadPoolExecutor(max_workers=max(1, workers))

        def through(batch: list[dict], second: bool) -> None:
            """Run `batch` and handle each result as it comes in."""
            pending: dict[cf.Future, dict] = {}
            for pkg in batch:
                # Noted one by one. If the pool cannot take a package
                # (no thread can be started, say), the children already
                # running are known below and are stopped.
                fut = pool.submit(child, pkg, tmp)
                pending[fut] = pkg
                started_futures.append(fut)
            while pending and not stop:
                finished, _ = cf.wait(pending, timeout=0.5,
                                      return_when=cf.FIRST_COMPLETED)
                for fut in finished:
                    pkg = pending.pop(fut)
                    status, payload = fut.result()
                    if status == "killed" and not second:
                        again.append(pkg)
                        print(f"[ ...] {pkg['name']:<26} killed (signal "
                              f"{payload['signal']}); it runs once more at "
                              f"the end, alone", flush=True)
                        continue
                    if status == "ok" and second:
                        counts["second_try"].append(pkg["name"])
                    record(pkg, status, payload)

        try:
            # Taken over here, inside the try, so that they are put back
            # whatever happens from this line on.
            if threading.current_thread() is threading.main_thread():
                for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
                    if signal.getsignal(sig) != signal.SIG_IGN:
                        previous[sig] = signal.signal(sig, note)
            # Threads here, processes below them: a thread only starts a
            # child and waits for it. Results are handled in this thread
            # alone, so only one writer ever touches the CSVs.
            through(packages, second=False)
            for pkg in sorted(again, key=lambda p: p["rank"]):
                if stop:        # told to stop: no second try is begun
                    break
                through([pkg], second=True)
            whole = counts["finished"] == total
        finally:
            if not whole:
                # THE CHILDREN FIRST, AND NOTHING BEFORE THEM THAT CAN
                # FAIL OR WAIT. The run was stopped, or it failed itself
                # (a full disk, say, while a package's rows were
                # written). Either way no child may outlive it. What
                # still waits is taken off the pool, and the children
                # that run are killed, again and again until none is
                # left. A thread whose child ended after the note was
                # left may have taken the next waiting package and
                # started a child for it: that child is killed with
                # the others. The line that says the run was stopped
                # comes after all this. The output may be gone (a
                # terminal that was closed, a pipe whose reader has
                # ended), and a line that cannot be printed must not
                # keep a child alive (NOTES 42.4).
                pool.shutdown(wait=False, cancel_futures=True)
                while any(not fut.done() for fut in started_futures):
                    kill_children()
                    time.sleep(0.2)
            pool.shutdown(wait=True)
            for sig, handler in previous.items():
                signal.signal(sig, handler)

    if stop and not whole:
        counts["interrupted"] = True
        try:
            print("\n\nStopped: finished packages are saved. Rerun the same "
                  "command to pick up where you left off.", flush=True)
        except (OSError, ValueError):
            pass        # the output is gone; what is returned still says it
    counts["minutes"] = (time.time() - started) / 60
    return counts


# ------------------------------------------------------------------------ main

def main() -> None:
    ap = argparse.ArgumentParser(description="Run the Track A ingest pipeline.")
    ap.add_argument("--packages", type=int, default=50,
                    help="how many packages to process: the first N of "
                         "ml/ingest/top_packages.txt")
    ap.add_argument("--versions", type=int, default=6,
                    help="how many recent releases per package")
    ap.add_argument("--restart", action="store_true",
                    help="wipe previous output and start from scratch")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 1),
                    help="packages to process at once, each in a process of "
                         "its own (default: CPU cores - 1)")
    ap.add_argument("--timeout", type=int, default=1800,
                    help="seconds allowed per package before it is skipped "
                         "(default 1800)")
    ap.add_argument("--out", type=pathlib.Path, default=DATA,
                    help="the folder the run writes to (default: data)")
    ap.add_argument("--catchup", action="store_true",
                    help="start from the published data: analyse its held "
                         "releases again and every release after them")
    ap.add_argument("--new-only", action="store_true",
                    help="start from the published data: analyse only the "
                         "releases after the newest held one")
    ap.add_argument("--held", type=pathlib.Path, default=None,
                    help="the data file --catchup and --new-only start "
                         "from (default: fixer/data/breakrank.sqlite)")
    args = ap.parse_args()

    # Starting from the published data. Settled before anything else, so
    # that a wrong start writes nothing.
    held = None
    if args.catchup and args.new_only:
        sys.exit("--catchup and --new-only are two ways to start: give one.")
    if args.held is not None and not (args.catchup or args.new_only):
        sys.exit("--held names the data file for --catchup or --new-only: "
                 "give one of the two with it.")
    if args.catchup or args.new_only:
        why = unpinned()
        if why:
            sys.exit(
                "A run that starts from the published data needs what the "
                "data was made with:\n  " + why.replace("; ", "\n  ") + "\n"
                "With anything else a row the dataset holds can come out "
                "worded another way.")
        try:
            held = read_held(BUNDLE if args.held is None else args.held)
        except ValueError as e:
            sys.exit(f"--held: {e}")
        held["new_only"] = args.new_only
        held["reviewed"] = {}
        if not args.new_only:
            try:
                held["reviewed"] = reviewed_by_package(
                    get_accepted_releases(), held["statuses"])
            except (OSError, ValueError) as e:
                sys.exit(f"The reviewed list could not be read: {short(e)}")

    files = RunFiles(args.out)

    # Before anything is written or deleted. See frozen_reasons.
    reasons = frozen_reasons(files.out)
    if reasons:
        sys.exit(
            "A run does not write into the frozen dataset:\n"
            + "".join(f"  {r}\n" for r in reasons)
            + "Give the run a folder of its own, for example "
              "--out data/catchup"
        )
    if published_hashes() is None:
        # Not a refusal, but not passed over either: half of the check
        # above needs the data file.
        print(f"Note: {BUNDLE} could not be read, so {files.out} was "
              f"compared with no published file.\nOnly the holdout's two "
              f"files were looked for.\n")

    try:
        packages = get_fixed_packages(args.packages)
    except ValueError as e:
        sys.exit(f"--packages: {e}")

    # From here the folder is written to: by one run at a time.
    lock, holder = lock_folder(files)
    if lock is None:
        sys.exit(f"Another run is writing to {files.out} ({holder}). Two "
                 "runs in one folder would write their rows into each "
                 "other's.\nWait for it, stop it, or give this run a "
                 "folder of its own (--out).")
    try:
        _run_from(args, files, packages, held)
    finally:
        lock.close()


def _run_from(args, files: RunFiles, packages: list[dict],
              held: dict | None) -> None:
    """main(), from the moment the folder is this run's alone."""
    if args.restart:
        for p in (files.changes, files.releases, files.failures,
                  files.packages, files.signatures, files.held_left,
                  files.info, files.written, files.done):
            p.unlink(missing_ok=True)
        shutil.rmtree(files.sdists, ignore_errors=True)
        print("cleared previous run\n")

    # Schema guard. The API contract added in_dunder_all (3 Sep 2026), so a
    # changes.csv from before then has a different header. Appending
    # 13-column rows to a 12-column file would not error — pandas would
    # write them and every later read would be quietly misaligned. Refuse
    # loudly instead. Mixed schemas in one CSV are worse than redoing a run.
    # The same for releases.csv and signatures.csv since 26 Dec 2026, when
    # the first gained a column and the second was new: each file a run
    # appends rows to has to have today's header.
    for path, columns in ((files.changes, CHANGE_COLS),
                          (files.releases, RELEASE_COLS),
                          (files.packages, PACKAGE_COLS),
                          (files.signatures, SIGNATURE_COLS),
                          (files.held_left, HELD_LEFT_COLS)):
        if not path.exists():
            continue
        with path.open() as f:
            have = f.readline().strip().split(",")
        if have != columns:
            missing = [c for c in columns if c not in have]
            sys.exit(
                f"{path} was written by an older version of this pipeline.\n"
                f"  on disk: {len(have)} columns\n"
                f"  now:     {len(columns)} columns"
                + (f" (new: {', '.join(missing)})" if missing else "") + "\n"
                "Appending to it would misalign every later row without "
                "raising an error. Rerun with --restart for one uniform dataset."
            )

    # What a run that was killed left after its last finished package.
    try:
        cut = cut_back(files)
    except ValueError as e:
        sys.exit(f"{e}.\nThe folder is not as the run before this one "
                 "left it, so it cannot be carried on. Begin again with "
                 "--restart, or give this run a folder of its own (--out).")
    if cut:
        print("The run before this one was ended while it wrote a "
              "package. What it wrote after its last finished package "
              "is taken out again:\n"
              + "".join(f"  {name}: {n:,} bytes\n"
                        for name, n in sorted(cut.items())))

    why = begun_otherwise(files, held)
    if why:
        sys.exit(f"A run is finished the way it was begun: {why}.\n"
                 "Start it as it was begun, give this run a folder of its "
                 "own (--out), or begin again with --restart.")
    if held is not None:
        files.out.mkdir(parents=True, exist_ok=True)
        files.info.write_text(
            json.dumps(run_info(held, args.packages, args.versions),
                       indent=1) + "\n", encoding="utf-8")
        n_held = sum(1 for p in packages
                     if held_chain(held["statuses"].get(p["name"], {})))
        print(f"Starting from {held['path']} (releases up to "
              f"{held['as_of']}): it holds {n_held} of these "
              f"{len(packages)} packages.\n"
              + ("Only the releases after the newest held one are "
                 "analysed (--new-only).\n" if held["new_only"] else
                 "Their held releases are analysed again, and every "
                 "release after them (--catchup).\n"))

    done = load_done(files.done)

    # Exclude the XProtect-blocked packages up front, on a Mac. Recorded as
    # skipped failures (below) and marked done, so a resume does not keep
    # re-hitting them and the CSVs show the omission plainly.
    skip = xprotect_skip()
    blocked = [p for p in packages
               if p["name"] in skip and p["name"] not in done]
    if blocked:
        append_rows(files.failures, [
            failure(p["name"], "skipped", "XProtectBlocked",
                    "excluded on macOS: sdist trips XProtect; "
                    "backfilled from the Linux ingest")
            for p in blocked], FAILURE_COLS)
        if held is not None and not held["new_only"]:
            # Their held releases are not analysed again here either.
            append_rows(files.held_left, [
                left_row(p["name"], version,
                         held["statuses"][p["name"]][version], "skipped",
                         "excluded on macOS")
                for p in blocked
                for version in held_chain(
                    held["statuses"].get(p["name"], {}))], HELD_LEFT_COLS)
        for p in blocked:
            mark_done(files.done, p["name"])
        note_written(files)
        done = load_done(files.done)
        print(f"skipping {len(blocked)} XProtect-blocked package(s): "
              f"{', '.join(p['name'] for p in blocked)}")

    todo = [p for p in packages
            if p["name"] not in done and p["name"] not in skip]

    workers = max(1, min(args.workers, len(todo) or 1))
    print(f"{len(packages)} packages requested, {len(done)} already done, "
          f"{len(todo)} to go")
    print(f"{args.versions} versions each, {workers} at once, each in a "
          f"process of its own, {args.timeout}s timeout each. "
          f"Output -> {files.changes}\n")

    counts = run(todo, files, args.versions, workers, args.timeout,
                 held=held)

    # ------------------------------------------------------------- summary
    print(f"\n{'=' * 62}")
    print(f"  {counts['rows']:,} new rows in {counts['minutes']:.1f} minutes")
    print(f"{'=' * 62}")
    if counts["interrupted"]:
        print(f"\nThe run was stopped: {counts['finished']} of {len(todo)} "
              f"packages were finished in it.")
    if counts["second_try"]:
        print(f"\nKilled once and fine when run alone: "
              f"{', '.join(counts['second_try'])}")
    if counts["killed"]:
        print(f"\nKilled twice, recorded as failures: "
              f"{', '.join(counts['killed'])}")

    if files.changes.exists():
        df = pd.read_csv(files.changes)
        print(f"\n{files.changes}: {len(df):,} rows total, "
              f"{df['package'].nunique()} packages")
        print("\nTop kinds:")
        for kind, n in df["kind"].value_counts().head(6).items():
            print(f"  {n:>6}  ({n / len(df):>4.0%})  {kind}")

    if files.failures.exists():
        f = pd.read_csv(files.failures)
        print(f"\n{files.failures}: {len(f)} failures across "
              f"{f['package'].nunique()} packages")
        print("\nFailures by stage and error type — THIS is the table to read:")
        grouped = (f.groupby(["stage", "error_type"])
                    .agg(failures=("package", "size"),
                         packages=("package", "nunique"))
                    .sort_values("packages", ascending=False))
        print(grouped.to_string())
        print("\nThe row costing you the most PACKAGES is the one worth fixing first.")

    later = not_picked_up(files.packages)
    if later:
        print(f"\n{sum(map(len, later.values()))} release(s) of "
              f"{len(later)} package(s) came out since the dataset's last "
              "day under a lower version\nthan the newest one this run "
              "takes, and are not picked up:")
        for name, versions in later.items():
            print(f"  {name}: {' '.join(versions)}")

    if held is not None and not held["new_only"]:
        if files.held_left.exists():
            left = pd.read_csv(files.held_left, keep_default_na=False)
            print(f"\n{files.held_left}: {len(left)} held releases were "
                  f"not analysed again and stay as the dataset has them:")
            for reason, n in left["reason"].value_counts().items():
                print(f"  {n:>6}  {reason}")
        else:
            print("\nEvery held release of these packages was analysed "
                  "again.")
        print(f"\nWhether this run may be loaded: "
              f"python scripts/check_run.py --out {files.out}")

    size = sum(p.stat().st_size for p in files.out.rglob('*') if p.is_file())
    print(f"\nDisk now, in {files.out}: {size / 1e6:,.0f} MB")

    # A run that was stopped is not a run that finished. Whatever comes
    # after it in a script or a workflow must not go on as if it had, so
    # the exit code is not 0. 130 is what a shell reports after Ctrl-C.
    # A stopped run whose output is gone does not end with 130. Python
    # ends with 120 when text it could not write is left in its buffer,
    # and with 1, at the first of the lines above, when it runs
    # unbuffered (NOTES 42.6). Neither is 0.
    if counts["interrupted"]:
        sys.exit(130)


if __name__ == "__main__":
    main()
