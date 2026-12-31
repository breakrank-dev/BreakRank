"""
Load the pipeline's CSVs into Postgres. The last piece before the site works.

    python ml/db.py --dry-run          # validate everything, touch nothing
    python ml/db.py                    # package, release, breakage, usage_index
    python ml/db.py --scores           # also model_run + prediction
    python ml/db.py --scores --ranker model   # the model's, the fallback
    python ml/db.py --no-usage --path-scores  # a run that started from the
                                              # published data (the workflow)
    python ml/db.py --path-scores             # the same, with the counts of
                                              # a usage scan of its rows

Reads  data/packages.csv        -> package
       data/changes.csv         -> release, breakage (minus the rows that
                                   are not changes; see not_a_change)
       data/releases.csv        -> release.analysis_status, n_changes,
                                   version_from, and the releases that
                                   changed nothing (optional; see
                                   release_plan)
       data/signatures.csv      -> signature_change (optional; migration
                                   008)
       data/usage.csv           -> usage_index, by what data/usage.json
                                   says of the scan (optional)
       with --scores, the ranker that ships (NOTES §36.2), path length:
       artifacts/path_metrics.json -> model_run
       data/features.csv, holdout.csv -> prediction, minus public_depth
       or with --ranker model, the model, kept as the fallback:
       artifacts/metrics.json   -> model_run
       artifacts/ranker.txt     -> prediction

WHICH SCORES (--ranker, from 11 Oct). Item 15's rule (NOTES §36.1) found
that no learned ranker beats path length alone, so --scores loads path
length's under its own name (ml/model/ship.py), and the model's stay in
the table as the fallback. A load under a new name is served only after
the API restarts (§28.5). path_metrics.json is written by train.py, with
path length's numbers on the single split and across the sweeps' dates.

WHAT IS NOT WRITTEN, and what is written as unknown (NOTES §33.5, from
12 Oct). A version constant or a package-metadata string that changed
value describes a release; it does not change it (F1, F39), so those rows
are not sent, by build.py's own two rules, and a release left with nothing
is analysed_clean with 0 changes. A release the files cannot establish,
one changes.csv names only as the older side of a pair, is written
`unknown` where the database accepts the value (migration 007), in place
of taking the column's default. scripts/db_drop_versions.py removes the
rows of the first kind that earlier loads wrote.

WHICH VERDICT WINS (NOTES §33.9, from 18 Oct). A status in releases.csv
that says today's run did not compare a release (no_baseline,
analysis_failed, no_source) does not replace a verdict a run before it
made: a release the table holds as analysed_clean stays so, and one the
table holds rows for is written `analysed` with those rows as its count
(shield_verdicts). Until then each load wrote no_baseline over the verdict
of the release a package's window had rolled its start onto. The same
section gives db_prune the loader's reading of which releases today
re-analysed (live_releases): changes.csv's version_to releases and the
analysed_clean ones of a releases.csv that agrees.

A RUN THAT STARTED FROM THE PUBLISHED DATA (NOTES §44, from 26 Dec) is
loaded with --no-usage --path-scores, and that load only adds and
updates: nothing is deleted, by any statement, so the role it runs
under needs no right to delete. --no-usage leaves usage_index alone (a
run makes no usage counts, and data/usage.csv need not be there).
--path-scores writes path length's score for the rows of this load,
computed from the rows themselves (path_score_map), under the model_run
row that is already there; a score that is there and the same is left as
it is. Two more rules guard what the table holds, in every load:

  RULE C. A release the table holds as analysis_failed is not made
  clean, or no_baseline, on a run's word: it stays analysis_failed
  until it has been looked at and named in
  ml/ingest/accepted_releases.txt (keep_failed). sniffio 1.0.0 once
  came out clean where it had to fail (NOTES 42.2), and a wrong
  "nothing broke" is the worst thing the site can show.

  RULE D. Files written before 26 Dec 2026 lack the columns of NOTES
  §43, and a load of them would empty what a newer run gave: a moved
  parameter's two positions, and the version each clean release was
  compared with. A table that holds such values refuses them (lacking,
  given_by_newer), so nobody has to remember which files are older.

COUNTS OF A USAGE SCAN (NOTES §46, from 30 Dec 2026). Without --no-usage the
counts in data/usage.csv are written. data/usage.json says which scan
they are from, and the load refuses one that is not finished or was made
for another changes.csv, and a usage.csv that is not the file the scan
wrote (load_scan, NOTES §48). A name that has a count in the table
from an earlier scan, and that this scan did not find, is set to 0, so
that no count of another scan stands beside its own. Nothing is deleted
for that.

The database is the boundary between the two halves of this project. The
pipeline writes, the API reads, neither calls the other's code — which
makes the column meanings the interface. So this follows the frozen
contract (docs/api-contract.md, ml/contract.py) rather than doing whatever
looks reasonable.

FOUR RULES, all from the contract, all load-bearing.

1. EVERY WRITE IS IDEMPOTENT. A nightly job that dies at package 300 must
   be safe to rerun from the top, so every insert carries ON CONFLICT and
   a rerun is a no-op rather than an error or a duplicate.

2. model_run BEFORE prediction. prediction.model_version is a foreign key
   to model_run.version; the other order is rejected.

3. FACTS, NOT SENTENCES. The pipeline used to compose "pandas.DataFrame.
   append was removed. 412 packages call it." That is presentation, and
   storing it means rewording costs a re-ingest across thousands of
   releases instead of a two-minute API redeploy. griffe's message goes
   into `detail` as data; the API assembles the sentence.

4. PRIVATE SYMBOLS ARE STORED, NEVER DROPPED. The API hides them behind
   ?include_private=true. They are also the negative training examples —
   the "changed but nobody cares" rows the model exists to rank low.
   Dropping them here deletes the majority class.

This file never creates or alters a table. Migrations belong to the web
side (db/migrations). If the schema is not what the contract says, it
stops and explains.
"""

import argparse
import ast
import hashlib
import json
import os
import pathlib
import re
import sys

import pandas as pd
from packaging.version import InvalidVersion, Version

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from ml.contract import bump_type  # noqa: E402
from ml.features.build import metadata_strings, version_strings  # noqa: E402
from ml.holdout import HOLDOUT_FILE, HOLDOUT_START  # noqa: E402
from ml.ingest.packages import get_accepted_releases  # noqa: E402
from ml.model.ship import (PATH_METRICS, RANKERS,  # noqa: E402
                           SHIPPED_LABEL, SHIPPED_RANKER, path_scores,
                           path_version)

DATA = pathlib.Path("data")
ART = pathlib.Path("artifacts")
CHANGES, PACKAGES, USAGE = (DATA / "changes.csv", DATA / "packages.csv",
                            DATA / "usage.csv")
RELEASES = DATA / "releases.csv"
SIGNATURES = DATA / "signatures.csv"
# What the usage scan says of itself (ml/ingest/run_usage.py), and what a
# run says of itself: a folder that has the second is from Dec 2026 or
# later, and then counts have the first beside them.
SCAN = DATA / "usage.json"
RUN = DATA / "run.json"

# moved_to IS NOT LOADED YET. It says where a removed object seems to
# have gone, and it is a guess from names (api_extract.moved_to_of). The
# API puts it into the sentence the site shows as soon as it is in
# `detail`. The guess alone missed its mark when it was checked by hand
# (NOTES §48.1), so the rule is narrower now: a place is sent only when
# the object is declared there word for word as it was, in more than one
# line, which is a True in the file's moved_to_same_text. A file from
# before that column says it of none. The narrower rule has to pass a
# check of its own first, on terms written down before anyone read for
# it (NOTES §48.3). That decision is this line, changed in a pull
# request of its own.
LOAD_MOVED_TO = False

# The values release.analysis_status accepts, from the API side's migrations 005,
# 006 and 007. releases.csv also records `pre_release` and `dev_release`:
# the ingest filtered those out before analysing anything, and the
# database has no value for them, so they are skipped and counted rather
# than forced into a value that means something else.
UNKNOWN = "unknown"
DB_STATUSES = {"analysed", "analysed_clean", "analysis_failed", "no_source",
               "yanked", "no_baseline", UNKNOWN}
# Releases that were part of a diffed chain. Only these can be a clean
# release's predecessor, which is what its bump_type is measured from.
CHAIN_STATUSES = {"analysed", "analysed_clean", "no_baseline",
                  "analysis_failed"}
# Which statuses are a VERDICT, the pair (previous -> V) having been run,
# and which say only that today's run did not compare V: the window
# started at it, its download or diff failed, no sdist today (NOTES
# §33.9). `yanked` is in neither set on purpose: it is PyPI's statement
# about the release, not about our run, and is written as it comes.
COMPARED = {"analysed", "analysed_clean"}
NOT_COMPARED = {"no_baseline", "analysis_failed", "no_source"}
# The API side's hand-written rows, for the API to be built against before the
# pipeline produced any (NOTES §8.1). No changes.csv names this package,
# and nothing on this side deletes or counts its rows as its own.
FIXTURE_PACKAGE = "breakrank-fixture"
FEATURES = DATA / "features.csv"
METRICS, RANKER = ART / "metrics.json", ART / "ranker.txt"

BATCH = 2000
BREAKAGE_COLS = ["release_id", "symbol_path", "kind", "sub_target",
                 "is_private", "module_depth", "is_top_level",
                 "in_dunder_all", "inherited_by", "detail"]

# Columns that exist only after a migration. Each is dropped from the
# insert when the database does not have it, so one loader serves both
# schemas and the two halves of this project deploy on their own
# schedules rather than in lockstep.
OPTIONAL_COLS = ("sub_target", "inherited_by")


# ------------------------------------------------------------ shaping rows

def load_frames(no_usage: bool = False):
    """data/changes.csv, data/usage.csv and data/packages.csv.

    With `no_usage` the usage file is not asked for and an empty one is
    returned. And a run in which nothing broke is still a run: it wrote
    releases.csv and no changes.csv, since a file is written with its
    first row, and its releases are loaded with no change among them."""
    quiet = not CHANGES.exists() and RELEASES.exists()
    for p in (CHANGES, USAGE):
        if p.exists() or (p == USAGE and no_usage) or (p == CHANGES
                                                       and quiet):
            continue
        sys.exit(f"{p} not found — run the pipeline first.")
    packages = pd.read_csv(PACKAGES) if PACKAGES.exists() else None
    if packages is None:
        print(f"note: {PACKAGES} missing, so github_repo will be null. "
              "Rerun ml/ingest/run_ingest.py to produce it.\n")
    if quiet:
        from ml.ingest.run_ingest import CHANGE_COLS

        print(f"note: no {CHANGES}, and {RELEASES} is there: a run in "
              "which nothing broke. Its releases are loaded.\n")
        changes = pd.DataFrame(columns=CHANGE_COLS)
    else:
        # Version columns read as text: a file whose versions all look
        # like numbers ("2.10") would otherwise come back as floats,
        # "2.1", and match nothing in the table (score_everything reads
        # features.csv the same way; load_releases too).
        changes = pd.read_csv(CHANGES, dtype={"version_from": str,
                                              "version_to": str})
    usage = (pd.DataFrame({"symbol": pd.Series(dtype=str),
                           "user_count": pd.Series(dtype=int)})
             if no_usage else pd.read_csv(USAGE))
    return changes, usage, packages


def package_rows(changes: pd.DataFrame, packages) -> list[dict]:
    """packages.csv, plus every package in changes.csv it does not list.

    EVERY PACKAGE WITH A CHANGE GETS A ROW. Releases and breakages are only
    written for packages in the package table, so until 25 Sep a package
    missing from packages.csv lost every row it had, and nothing said so.
    Measured by the dry run on 25 Sep: packages.csv listed 187 packages
    against 314 in changes.csv (the two files came from different ingest
    runs, NOTES F32), and the load would have written 10,006 of 23,268
    breakage rows. A package known only from changes.csv takes its download
    rank from there; its github_repo stays whatever the database has.
    """
    from_changes = (changes[["package", "package_rank"]]
                    .drop_duplicates("package", keep="last")
                    .rename(columns={"package": "name",
                                     "package_rank": "download_rank"}))
    from_changes["github_repo"] = None
    if packages is None:
        p = from_changes
    else:
        p = packages.rename(columns={"package": "name"})
        p = pd.concat([p.drop_duplicates("name", keep="last"),
                       from_changes[~from_changes["name"].isin(p["name"])]],
                      ignore_index=True)
    # DEDUPLICATE ON NAME, for exactly the reason breakage_rows() does.
    # data/packages.csv is APPEND-ONLY: every resumed or retried run adds
    # its packages again, so after one 500-package run plus a 36-package
    # retry the file holds 532 rows for 500 names. Two rows with the same
    # name inside one multi-row INSERT ... ON CONFLICT DO UPDATE raise
    # "cannot affect row a second time" and take the whole transaction
    # with them — it is not a silent last-one-wins.
    #
    # keep="last" because a later run saw the package more recently: its
    # github_repo and download_rank come from the fresher PyPI response.
    p = p.drop_duplicates("name", keep="last")

    p = p[["name", "download_rank", "github_repo"]].astype(object)
    return p.where(pd.notna(p), None).to_dict("records")


def not_a_change(changes: pd.DataFrame) -> pd.Series:
    """True for the rows the database does not get (NOTES §33.5): F1's
    version strings and F39's package-metadata strings, decided by
    build.py's own two functions, the ones it drops rows by before any
    feature is computed and scripts/db_model_check.py counts by. They read
    the symbol, the kind and griffe's explanation: a version constant or a
    copyright line whose VALUE changed describes the release and breaks
    nobody; a removed one, or one changed to `unset`, is a change and
    stays (§33.1, §32.1). One function, so the loader, the dry run, the
    deletion step and db_prune's count cannot drift apart.
    """
    return (version_strings(changes) | metadata_strings(changes)).astype(bool)


def written_counts(changes: pd.DataFrame) -> pd.Series:
    """Rows the table will hold, per (package, version_to): the rows that
    are changes, counted once per database key, since breakage_rows drops
    the second of two rows with one key before the insert (griffe reports
    pygments' CppLexer.tokens twice for one release, §8). This is what
    release.n_changes is set to, so it equals the rows a load leaves in
    the table, and what scripts/db_drop_versions.py recounts to."""
    kept = changes[~not_a_change(changes)]
    sub = (kept["sub_target"].map(lambda v: "" if v is None or v != v
                                  else str(v))
           if "sub_target" in kept.columns
           else pd.Series("", index=kept.index))
    key = ["package", "version_to", "symbol", "kind", "_sub"]
    return (kept.assign(_sub=sub).drop_duplicates(key)
            .groupby(["package", "version_to"]).size())


def release_rows(changes: pd.DataFrame) -> list[dict]:
    """Every version seen, not only the ones that broke something.

    /analyze walks the range (current, latest] and needs a row for each
    release in it, including quiet ones. A version appearing only as a
    `version_from` still happened, so it goes in with a null date and null
    bump — an honest gap rather than an invented value.

    version_from is the older side of the pair a release's rows came
    from (migration 009). A version seen only as an older side has none,
    and neither has a release whose rows name two older sides, which a
    file put together from two runs can hold: which of the two the rows
    in the table came from is then not on record.
    """
    later = (changes.groupby(["package", "version_to"])
             .agg(released_at=("released_at", "max"),
                  version_from=("version_from", "first"),
                  older_sides=("version_from", "nunique"))
             .reset_index().rename(columns={"version_to": "version"}))
    later["bump_type"] = [bump_type(a, b) for a, b
                          in zip(later["version_from"], later["version"])]
    later["version_from"] = later["version_from"].where(
        later["older_sides"] == 1, None)
    later = later[["package", "version", "released_at", "bump_type",
                   "version_from"]]

    seen = set(zip(later["package"], later["version"]))
    earlier = [{"package": p, "version": v, "released_at": None,
                "bump_type": None, "version_from": None}
               for p, v in set(zip(changes["package"], changes["version_from"]))
               if (p, v) not in seen]

    out = pd.concat([later, pd.DataFrame(earlier)], ignore_index=True)
    return out.astype(object).where(pd.notna(out), None).to_dict("records")


def load_scan() -> dict | None:
    """What the usage scan behind data/usage.csv says of itself, or None
    for counts from before 30 Dec 2026, when it said nothing.

    Stops when the scan is not finished, or was made for other rows than
    today's: the scan follows the module names of the rows it is given,
    so for a name that is new since there would be no count, and a count
    that is not there reads as "nobody imports it" (NOTES §45.8, §46).

    Stops too when usage.csv is not the file the scan wrote, by its
    sha256, and when a run's folder has counts and no usage.json: a file
    that was cut off on its way has fewer names, and every name it lacks
    would be set to 0 (NOTES §48)."""
    if not SCAN.exists():
        if RUN.exists():
            sys.exit(f"{SCAN} is not there, and {USAGE} belongs to a run "
                     f"({RUN}): without it nobody can say whether the counts "
                     "are whole. Fetch the run's files again, or load with "
                     "--no-usage.")
        return None
    scan = json.loads(SCAN.read_text(encoding="utf-8"))
    if not scan.get("finished_at"):
        sys.exit(f"{SCAN}: the usage scan is not finished. Run "
                 "ml/ingest/run_usage.py again, or load with --no-usage.")
    digest = hashlib.sha256(CHANGES.read_bytes() if CHANGES.exists()
                            else b"").hexdigest()
    if scan.get("changes_sha256") != digest:
        sys.exit(f"{SCAN}: the usage scan was made for another changes.csv "
                 f"(sha256 {str(scan.get('changes_sha256'))[:12]}, now "
                 f"{digest[:12]}). Make it again, or load with --no-usage.")
    digest = hashlib.sha256(USAGE.read_bytes() if USAGE.exists()
                            else b"").hexdigest()
    if scan.get("usage_sha256") != digest:
        sys.exit(f"{USAGE}: this is not the file the usage scan wrote "
                 f"(sha256 {digest[:12]}, {SCAN} says "
                 f"{str(scan.get('usage_sha256'))[:12]}). It was cut off or "
                 "changed since. Fetch the run's files again, or load with "
                 "--no-usage.")
    return scan


def load_releases() -> pd.DataFrame | None:
    """data/releases.csv, or None for a dataset made before it existed."""
    if not RELEASES.exists():
        return None
    rel = pd.read_csv(RELEASES, dtype={"package": str, "version": str,
                                       "released_at": str, "status": str,
                                       "version_from": str})
    # APPEND-ONLY, like packages.csv: a resumed or retried run writes its
    # packages again. The later row is the newer verdict, and two rows for
    # one release inside one upsert would abort the whole transaction.
    return rel.drop_duplicates(["package", "version"], keep="last")


def load_signatures() -> pd.DataFrame | None:
    """data/signatures.csv, or None for a run made before it existed. One
    row per function with a changed parameter in a pair (run_ingest's
    SIGNATURE_COLS). Read as text throughout: the two lists are JSON."""
    if not SIGNATURES.exists():
        return None
    sig = pd.read_csv(SIGNATURES, dtype=str, keep_default_na=False)
    # Append-only, like the other files of a run: the later row is the
    # newer one.
    return sig.drop_duplicates(["package", "version_to", "symbol"],
                               keep="last")


def _version_order(v: str):
    try:
        return (0, Version(v))
    except InvalidVersion:
        return (1, v)


def release_plan(changes: pd.DataFrame, releases: pd.DataFrame | None,
                 allowed: set[str] = DB_STATUSES) -> tuple[list, list, dict]:
    """Every release row to write: (status known, status unknown, report).

    TWO SOURCES, trusted for different things.

      changes.csv   is the authority on every release that CHANGED
                    something: its status is `analysed` and n_changes is
                    its row count. That needs nothing but this file.
      releases.csv  is the only record of the releases that changed
                    nothing (analysed_clean) or were never compared
                    (no_baseline, analysis_failed, yanked, no_source).
                    NOTES §14 built it for this, and until 25 Sep nothing
                    loaded it: every release in the database read
                    `analysed` with n_changes 0, and a clean newest release
                    was not in the database at all.

    releases.csv is used for a package ONLY WHERE THE TWO FILES AGREE on
    it: the same analysed releases, with the same number of changes each.
    One ingest run writes both files, so a package they disagree on means
    releases.csv came from a DIFFERENT run, and loading its statuses would
    stamp one run's verdict onto another run's data. Those packages keep
    what the loader always did, and the report names them.

    A release with no known status goes in as `unknown` where the database
    accepts the value (migration 007; write_all decides), and otherwise
    without one. Never `analysed_clean` by guesswork, which would have the
    site say "safe to upgrade" about a release nobody compared (NOTES
    §13.4).

    TWO COUNTS PER RELEASE (§33.5). The ingest's own, every row changes.csv
    has, is what releases.csv's n_changes was written from, so it is the
    one the agreement check compares. What is WRITTEN counts only the rows
    that are changes (not_a_change), one per database key, as
    breakage_rows sends them: a release whose rows were all its version
    string was diffed and found nothing, so it is analysed_clean with 0
    changes, not `analysed` with a count of rows the table will not hold.

    This plan is the files' reading only. What the table already holds
    has a say in write_all, through shield_verdicts (§33.9, rule B), and
    db_prune reads its live set from this plan (live_releases, rule A).
    """
    base = {(r["package"], r["version"]): r for r in release_rows(changes)}
    counts = changes.groupby(["package", "version_to"]).size()
    written = written_counts(changes)
    known, unknown = {}, {}
    for key, r in base.items():
        if key in counts.index:
            n = int(written.get(key, 0))
            known[key] = {**r, "analysis_status": "analysed" if n
                          else "analysed_clean", "n_changes": n}
        else:
            unknown[key] = r

    in_changes = {p: dict(zip(g["version_to"], g["n"]))
                  for p, g in counts.rename("n").reset_index()
                  .groupby("package")}
    report = {"rows": 0, "agree": [], "disagree": {}, "skipped": {},
              "uncovered": sorted(in_changes)}
    if releases is None:
        return list(known.values()), list(unknown.values()), report

    analysed = releases[releases["status"] == "analysed"]
    n_said = pd.to_numeric(analysed["n_changes"], errors="coerce")
    in_releases = {p: dict(zip(g["version"], n_said.loc[g.index]))
                   for p, g in analysed.groupby("package")}
    agree, disagree = [], {}
    for p in sorted(set(releases["package"])):
        a, b = in_changes.get(p, {}), in_releases.get(p, {})
        only_a, only_b = set(a) - set(b), set(b) - set(a)
        recount = [v for v in set(a) & set(b) if b[v] != a[v]]
        if only_a or only_b or recount:
            disagree[p] = (len(only_a), len(only_b), len(recount))
        else:
            agree.append(p)

    use = releases[releases["package"].isin(agree)]
    storable = use["status"].isin(allowed)
    # The older side of a clean release's pair is written by the run
    # itself (run_ingest's RELEASE_COLS, NOTES §43). A file from before
    # that has no such column, and then nothing is claimed: the next
    # lower release of the chain is what `prev` below is, and that is a
    # reading of the file, not the run's own record.
    said = "version_from" in use.columns
    for p, g in use[storable].groupby("package"):
        chain = sorted(g.loc[g["status"].isin(CHAIN_STATUSES), "version"],
                       key=_version_order)
        before = dict(zip(chain[1:], chain[:-1]))
        for r in g.itertuples(index=False):
            key = (p, r.version)
            if key in known:
                continue
            prev = (before.get(r.version) if r.status == "analysed_clean"
                    else None)
            older = (r.version_from if said and r.status == "analysed_clean"
                     and isinstance(r.version_from, str) and r.version_from
                     else None)
            known[key] = {"package": p, "version": r.version,
                          "released_at": (r.released_at
                                          if isinstance(r.released_at, str)
                                          and r.released_at else None),
                          "bump_type": bump_type(prev, r.version) if prev
                          else None,
                          "analysis_status": r.status, "n_changes": 0,
                          "version_from": older}
            unknown.pop(key, None)

    skipped = use.loc[~storable, "status"].value_counts().to_dict()
    report.update(rows=len(releases), agree=agree, disagree=disagree,
                  skipped=skipped,
                  uncovered=sorted(set(in_changes) - set(releases["package"])))
    return list(known.values()), list(unknown.values()), report


def planned_statuses(changes: pd.DataFrame, releases) -> dict:
    """(package, version) -> the status today's files establish for it, as
    the loader's plan reads them (release_plan's `known`: changes.csv's
    version_to releases and, for the packages the two files agree on,
    releases.csv's rows). A release not here is one today's files do not
    name, or name only in a package the files disagree on, or name only as
    the older side of a pair: the loader writes it no status of today's.
    The API side's fixture package is left out whatever a file says (NOTES §8.1).
    The reading db_prune's live set and the repair step's hold notes share
    with the loader (§33.9)."""
    known, _unknown, _report = release_plan(changes, releases)
    return {(str(r["package"]), str(r["version"])): r["analysis_status"]
            for r in known if r["package"] != FIXTURE_PACKAGE}


def live_releases(changes: pd.DataFrame, releases) -> set:
    """(package, version) for every release today's files say was
    RE-ANALYSED: the pair (previous -> V) was run today, so a row of V in
    the table that today did not produce is superseded (NOTES §33.9, rule
    A; db_prune's live set).

    That is every version_to of changes.csv, as it always was, and every
    release releases.csv gives `analysed_clean` in a package the two files
    agree on: the ingest writes analysed_clean only after diff_series ran
    the pair and returned nothing (run_ingest.py, stage 4), which is
    §13.2's definition of superseded. Nothing else: a version_from-only
    release, one releases.csv calls no_baseline, analysis_failed,
    no_source or yanked, or one in a package the files disagree on, was
    not re-analysed today, and its rows are aged out (§8, §13.2). Read
    from release_plan, so this is the same reading of the files the
    loader writes from."""
    return {key for key, status in planned_statuses(changes, releases).items()
            if status in COMPARED}


def table_state(conn) -> dict:
    """What the release table holds now, before this load writes to it:
    (package, version) -> (analysis_status, n_changes, rows in the
    breakage table). One query, for rule B (NOTES §33.9)."""
    from sqlalchemy import text

    found = conn.execute(text("""
        SELECT p.name, r.version, r.analysis_status, r.n_changes,
               (SELECT count(*) FROM breakage b WHERE b.release_id = r.id)
        FROM release r
        JOIN package p ON p.id = r.package_id""")).fetchall()
    return {(str(n), str(v)): (None if s is None else str(s),
                               int(c or 0), int(k or 0))
            for n, v, s, c, k in found}


def shield_verdicts(known: list, state: dict) -> tuple[list, list, list]:
    """RULE B (NOTES §33.9): a status that says today's run did not
    compare a release (NOT_COMPARED) does not replace a verdict from a
    run that did. Returns the release rows to write, the ones changed
    here as (package, version, status in the file, status written,
    n_changes written, rows in the table), and the analysed_clean
    releases of today's files that still hold rows (rule A's, db_prune's
    to remove), as (package, version, rows).

    For a release the table holds as analysed_clean, the status and
    count stay, rows or no rows (with rows it is §33.7's rule 3 hold, and
    which of the two is stale cannot be read from the table, so it stays
    listed). For any other release the table holds rows for, whatever its
    status reads, `analysed` with n_changes equal to those rows: rows
    under a release are the findings of a comparison and `analysed` is
    what they mean; the status there is whatever a load since stamped
    over it. Otherwise the file's status is written as before. `yanked`
    and today's own verdicts (analysed, analysed_clean) are written as
    they come: rows under today's analysed_clean are an earlier run's,
    and rule A removes them. The rows counted are every row of the
    release, so this assumes scripts/db_drop_versions.py has run (it
    has, §33.6): on a table still holding version-string rows a release
    with nothing else would read `analysed` until the deletion step
    emptied it."""
    out, shielded, clean_with_rows = [], [], []
    for r in known:
        key = (str(r["package"]), str(r["version"]))
        status, count, rows = state.get(key, (None, 0, 0))
        incoming = r["analysis_status"]
        if incoming == "analysed_clean" and rows > 0:
            clean_with_rows.append((key[0], key[1], rows))
        if incoming in NOT_COMPARED and (status == "analysed_clean"
                                         or rows > 0):
            kept = (("analysed_clean", count) if status == "analysed_clean"
                    else ("analysed", rows))
            # kept=True: the verdict written is an earlier run's, so the
            # older side the table holds for it stays too (write_all).
            r = {**r, "analysis_status": kept[0], "n_changes": kept[1],
                 "version_from": None, "kept": True}
            shielded.append((key[0], key[1], incoming, kept[0], kept[1],
                             rows))
        out.append(r)
    return out, shielded, clean_with_rows


def keep_failed(known: list, state: dict, accepted) -> tuple[list, list]:
    """RULE C (NOTES §44): a release the table holds as analysis_failed,
    with no rows, is not made analysed_clean or no_baseline by today's
    files unless it is on the reviewed list (`accepted`, pairs of package
    and version). Returns the release rows to write and the ones kept
    here, as (package, version, status in the file).

    Nothing of the file's finding is written for a release that is kept:
    not the status, not the count, not the version it was compared with,
    not the bump type. The date still is: it is PyPI's, not the run's.
    A release that comes with rows is not this rule's: the rows are
    there to be read, and the checks before a load stop on them
    (scripts/check_run.py, scripts/check_table.py)."""
    out, kept = [], []
    for r in known:
        key = (str(r["package"]), str(r["version"]))
        status, _count, rows = state.get(key, (None, 0, 0))
        incoming = r["analysis_status"]
        if (status == "analysis_failed" and rows == 0
                and incoming in ("analysed_clean", "no_baseline")
                and key not in accepted):
            r = {**r, "analysis_status": "analysis_failed", "n_changes": 0,
                 "version_from": None, "bump_type": None, "kept": True}
            kept.append((key[0], key[1], incoming))
        out.append(r)
    return out, kept


def describe_kept_failed(kept: list) -> str:
    """Rule C's line of the load, in words."""
    lines = [f"  rule C (NOTES §44): releases the table holds as "
             f"analysis_failed that today's files give\n  no changes "
             f"for, kept as analysis_failed until they are reviewed: "
             f"{len(kept):,}"]
    for name, ver, incoming in kept[:12]:
        lines.append(f"    {name} {ver}: {incoming} in the file")
    if len(kept) > 12:
        lines.append(f"    ... and {len(kept) - 12:,} more")
    return "\n".join(lines)


def lacking(changes: pd.DataFrame, releases) -> list[str]:
    """Which of the columns that came on 26 Dec 2026 (NOTES §43) today's
    files do not have, in words; [] for the files of a run made since.

    A file is written with its whole header, so a column that is not
    there was never written. A column with nothing in its cells is there:
    the run looked and had nothing to say."""
    out = []
    if releases is not None and "version_from" not in releases.columns:
        out.append("releases.csv has no column version_from")
    if not {"old_position", "new_position"} <= set(changes.columns):
        out.append("changes.csv has no columns old_position and "
                   "new_position")
    return out


def given_by_newer(conn, known: list, caps: dict) -> list[str]:
    """RULE D (NOTES §44.5): what the table holds that only files with
    those columns can have given it, in words; [] for a table that has
    only ever been loaded from older files. `known` is the releases
    today's files have a status for, as they would be written.

    Three things, and each is enough: the older version of a release
    today's files call clean without saying what it was compared with
    (the load would empty it); a row with a moved parameter's positions;
    a parameter list. That a release names its older version is no sign
    by itself: changes.csv has always had it, so a load of older files
    fills it for every release with changes, and their second load would
    be refused."""
    from sqlalchemy import text

    def count(sql: str) -> int:
        return int(conn.execute(text(sql)).scalar() or 0)

    holds = []
    if caps.get("version_from"):
        named = {(str(n), str(v)) for n, v in conn.execute(text("""
            SELECT p.name, r.version FROM release r
            JOIN package p ON p.id = r.package_id
            WHERE r.analysis_status = 'analysed_clean'
              AND r.version_from IS NOT NULL""")).fetchall()}
        emptied = sum(1 for r in known
                      if r["analysis_status"] == "analysed_clean"
                      and not r.get("version_from")
                      and (str(r["package"]), str(r["version"])) in named)
        if emptied:
            holds.append(f"the version that {emptied:,} clean release(s) of "
                         "these files were compared with")
    moved = count("SELECT count(*) FROM breakage "
                  "WHERE (detail -> 'old_position') IS NOT NULL")
    if moved:
        holds.append(f"the two positions of {moved:,} moved parameter(s)")
    if caps.get("signatures"):
        lists = count("SELECT count(*) FROM signature_change")
        if lists:
            holds.append(f"{lists:,} parameter list(s)")
    return holds


def path_score_map(changes: pd.DataFrame) -> dict:
    """Path length's score (ml/model/ship.py) for every row of `changes`
    that is sent to the table, from the rows themselves:
    (package, version_to, symbol, kind, sub_target) -> score.

    --scores reads data/features.csv, which the model's training builds
    and a run that only adds releases does not have. The score needs
    none of it: it is minus the public depth, the fewer of the symbol's
    module depth and the depth of its shortest export path (labels.py),
    and a row with no depth scores as the deepest of its own release.
    Both are in changes.csv. The rows are the ones breakage_rows sends:
    not the rows that are not changes, and the first of each key. This
    is how scripts/build_bundle.py scores the data file's rows, and
    scripts/test_db_loader.py holds the two against each other."""
    kept = changes[~not_a_change(changes)]
    seen, records = set(), []
    for r in kept.itertuples(index=False):
        key = (r.package, str(r.version_to), r.symbol, r.kind,
               _text(r, "sub_target"))
        if key in seen:
            continue
        seen.add(key)
        paths = [p for p in _text(r, "export_paths").split(";") if p]
        records.append({"key": key, "package": r.package,
                        "version_from": str(r.version_from),
                        "version_to": str(r.version_to),
                        "public_depth": min([r.module_depth]
                                            + [p.count(".") for p in paths])})
    if not records:
        return {}
    frame = pd.DataFrame(records)
    frame["score"] = path_scores(frame, within=["package", "version_from",
                                                "version_to"])
    return dict(zip(frame["key"], frame["score"]))


def describe_shield(shielded: list, clean_with_rows: list) -> str:
    """The two rule B lines of the load, in words."""
    lines = [f"  rule B (NOTES §33.9): releases today's releases.csv calls "
             f"not compared that keep an\n  earlier run's verdict: "
             f"{len(shielded):,}"]
    for name, ver, incoming, kept, n, rows in shielded[:12]:
        lines.append(f"    {name} {ver}: {incoming} in the file; written "
                     f"{kept}, n_changes {n} ({rows} row(s) in the table)")
    if len(shielded) > 12:
        lines.append(f"    ... and {len(shielded) - 12:,} more")
    lines.append(f"  analysed_clean today with rows still in the table: "
                 f"{len(clean_with_rows):,}"
                 + ("" if not clean_with_rows else
                    "   (an earlier run's rows, db_prune's to remove; its "
                    "dry run classes them, rule A)"))
    for name, ver, rows in clean_with_rows[:12]:
        lines.append(f"    {name} {ver}: {rows} row(s)")
    if len(clean_with_rows) > 12:
        lines.append(f"    ... and {len(clean_with_rows) - 12:,} more")
    return "\n".join(lines)


def describe_unknown(n: int, unknown_ok: bool | None) -> str:
    """The line for the releases the files cannot establish (§33.5).
    unknown_ok is whether this database accepts `unknown`, or None when
    nothing has asked it yet (the dry run)."""
    if unknown_ok is None:
        return (f"  written as unknown, the files establish no status for "
                f"them: {n:,}\n  (where the database accepts the value, "
                "migration 007; else with no status)")
    if unknown_ok:
        return (f"  written as unknown, the files establish no status for "
                f"them: {n:,}\n  (a row already there keeps a real status; "
                "'analysed' with 0 changes, the old\n  default on a row "
                "written without one, becomes unknown)")
    return (f"  written with no status (existing rows keep theirs): {n:,}\n"
            "  ** this database does not accept 'unknown': migration 007 is "
            "not applied, so a\n  ** new row takes the column's default and "
            "the old rows stay as they are.")


def describe_plan(known: list, unknown: list, report: dict,
                  unknown_ok: bool | None = None) -> str:
    """The release-status part of the load, in words, for both run modes."""
    statuses = pd.Series([r["analysis_status"] for r in known]).value_counts()
    if not report["rows"] and not report["agree"]:
        return ("  release status: no data/releases.csv, so only releases "
                "that changed something\n  get one (analysed with their "
                "count, or analysed_clean when every row was\n  its version "
                "string). Nothing else is claimed.\n  statuses written: "
                + "   ".join(f"{s} {n:,}" for s, n in statuses.items())
                + "\n" + describe_unknown(len(unknown), unknown_ok))
    lines = [
        f"  release status: releases.csv has {report['rows']:,} rows. It "
        f"agrees with changes.csv on {len(report['agree']):,} package(s),",
        f"  disagrees on {len(report['disagree']):,}, and "
        f"{len(report['uncovered']):,} package(s) with changes have no row "
        "in it.",
        "  statuses written: " + "   ".join(
            f"{s} {n:,}" for s, n in statuses.items()),
        describe_unknown(len(unknown), unknown_ok),
    ]
    if report["skipped"]:
        lines.append("  skipped, the database has no value for them: " +
                     "   ".join(f"{s} {n:,}" for s, n in
                                report["skipped"].items()))
    if report["disagree"]:
        eg = list(report["disagree"].items())[:5]
        lines += [
            f"  ** releases.csv and changes.csv disagree on "
            f"{len(report['disagree']):,} package(s), so releases.csv is from",
            "  ** a different ingest run for those, and none of its statuses "
            "are used for them.",
            "  ** e.g. (analysed only in changes.csv, only in releases.csv, "
            "different counts):",
        ] + [f"  **   {p}: {a}, {b}, {c}" for p, (a, b, c) in eg]
    return "\n".join(lines)


def _text(row, field: str) -> str:
    """A CSV cell as a plain string, with pandas' NaN meaning empty.

    `x or ""` does NOT work here: an empty CSV cell reads back as float
    NaN, and NaN is TRUTHY, so `nan or ""` is nan and str() makes it the
    four-character word "nan". That shipped into a detail payload as
    {"removed_bases": "nan"} before the dry-run caught it, which would
    have put the word "nan" on the website.
    """
    v = getattr(row, field, "")
    return "" if v is None or v != v else str(v)


# griffe prefixes every explanation with where it found the change:
#   data/sdists/requests/2.34.0/.../adapters.py:193: HTTPAdapter.max_retries: ...
# That is a path on whichever laptop ran the ingest, inside a temp
# directory deleted seconds later. The API builds its user-facing sentence
# out of griffe_message, so left alone this puts a stranger's filesystem
# layout on the website and tells the reader nothing. Strip it at the
# boundary rather than at ingest: changes.csv keeps griffe's whole
# sentence, and no re-ingest is needed to fix data already collected.
# (Since 25 Dec 2026 the ingest writes the unpack folder as data/sdists
# in every run, wherever it unpacked: run_ingest.canonical_location.)
GRIFFE_LOCATION = re.compile(r"^\S*?\.pyi?:\d+:\s*")

# griffe's sentence for a changed default, as the ingest stores it:
#   f(b): Parameter default was changed: 1 -> 2
DEFAULT_CHANGED = re.compile(r"Parameter default was changed: (.*)\Z", re.S)


def _is_expression(text: str) -> bool:
    try:
        ast.parse(text, mode="eval")
    except (SyntaxError, ValueError):
        return False
    return True


def default_change(message: str) -> tuple[str, str] | None:
    """(old, new) out of griffe's "Parameter default was changed: OLD -> NEW".

    The API's sentence for PARAMETER_CHANGED_DEFAULT needs both values, and
    until 25 Sep the loader never wrote them, so every such change fell
    back to "X changed in this release." The values are already inside
    griffe's message; no re-ingest is needed to get them out.

    griffe joins the two with " -> ", and a default can contain that text
    itself: sep=" -> " is a real default, and its message reads
    ', ' -> ' -> '. So every split point is tried, and one is kept only if
    BOTH sides parse as Python expressions. Exactly one must survive;
    otherwise nothing is claimed and the site keeps its generic sentence.
    """
    found = DEFAULT_CHANGED.search(message)
    if not found:
        return None
    parts = found.group(1).strip().split(" -> ")
    splits = [(" -> ".join(parts[:i]), " -> ".join(parts[i:]))
              for i in range(1, len(parts))]
    valid = [(a, b) for a, b in splits
             if _is_expression(a) and _is_expression(b)]
    return valid[0] if len(valid) == 1 else None


# griffe's sentence for a parameter that changed kind:
#   f(b): Parameter kind was changed: positional or keyword -> keyword-only
KIND_CHANGED = re.compile(r"Parameter kind was changed: (.*) -> (.*)\Z", re.S)
# The five names griffe has for a parameter's kind (its ParameterKind).
PARAMETER_KINDS = {"positional-only", "positional or keyword",
                   "variadic positional", "keyword-only", "variadic keyword"}


def kind_change(message: str) -> tuple[str, str] | None:
    """(old, new) out of griffe's "Parameter kind was changed: OLD -> NEW",
    as default_change does for a default. Both have to be one of griffe's
    five names; anything else and nothing is claimed. Read from the
    message, so rows ingested before these keys existed get both on
    their next load with no re-ingest."""
    found = KIND_CHANGED.search(message)
    if not found:
        return None
    old, new = found.group(1).strip(), found.group(2).strip()
    if old in PARAMETER_KINDS and new in PARAMETER_KINDS:
        return old, new
    return None


def _int(row, field: str) -> int | None:
    """A CSV cell as a whole number, or None for an empty one. A column
    with empty cells reads back as floats, so 2 comes as 2.0."""
    text = _text(row, field).strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    return int(number) if number == int(number) else None


def detail_of(row) -> dict:
    """The variable payload — the keys the API renders sentences from.

    Queryable attributes are typed columns; everything else lives here.
    `parameter` appears in both because sub_target is part of what makes a
    breakage unique AND the API wants it for the sentence.
    """
    d = {"griffe_message": GRIFFE_LOCATION.sub("", _text(row, "explanation")),
         "griffe_kind": str(row.kind)}
    sub = _text(row, "sub_target")
    if sub:
        d["parameter" if str(row.kind).startswith("PARAMETER")
          else "removed_bases"] = sub
    if str(row.kind) == "PARAMETER_CHANGED_DEFAULT":
        values = default_change(d["griffe_message"])
        if values:
            d["old_value"], d["new_value"] = values
    # FOUR KEYS FROM 26 DEC 2026 (NOTES §38.11, §43), each written only when
    # the file has the value, as with the deprecation marker below: a row
    # without the key says nothing, it does not say no.
    #
    # export_paths: every path downstream code could write for the
    # symbol, as a list. It is the column the shipped score is computed
    # from (public_depth), copied here so that the table holds what the
    # data file is built from.
    paths = [q for q in _text(row, "export_paths").split(";") if q]
    if paths:
        d["export_paths"] = paths
    # old_position, new_position: griffe's index of a moved parameter,
    # before and after. The first parameter is 0 and self is counted, so
    # this is not a number to show as it is.
    if str(row.kind) == "PARAMETER_MOVED":
        old, new = _int(row, "old_position"), _int(row, "new_position")
        if old is not None and new is not None:
            d["old_position"], d["new_position"] = old, new
    # old_kind, new_kind: out of griffe's message.
    if str(row.kind) == "PARAMETER_CHANGED_KIND":
        kinds = kind_change(d["griffe_message"])
        if kinds:
            d["old_kind"], d["new_kind"] = kinds
    # moved_to: only once LOAD_MOVED_TO says so (see there), and only
    # with a True in moved_to_same_text beside it.
    if (LOAD_MOVED_TO and str(row.kind) == "OBJECT_REMOVED"
            and _flag(row, "moved_to_same_text")):
        d["moved_to"] = _text(row, "moved_to")
    # ONLY WHEN TRUE, and that is the whole design. `detail` is already a
    # JSON column, so this adds no column and needs no migration — but a
    # key written on every row would be a claim on every row, and a
    # changes.csv from before 16 Sep cannot tell "we looked and found no
    # marker" apart from "we never looked". Writing the key only when the
    # answer is yes makes its ABSENCE mean nothing, which is honest for
    # both files. The API can render "the maintainer marked this
    # deprecated in {version_from}" when it is there and say nothing when
    # it is not.
    if _flag(row, "was_deprecated_before"):
        d["deprecated_before"] = True
        # The API reads `was_deprecated_in` and renders "It was deprecated
        # in {version}"; until 25 Sep nothing wrote it, so that sentence
        # never appeared. The fact the pipeline has is that the OLD release,
        # version_from, already carried the marker. The deprecation itself
        # may be older, so "already marked deprecated in" is the accurate
        # wording on the API side.
        d["was_deprecated_in"] = _text(row, "version_from")
    # An empty value is left out. A position of 0 is a value, not an
    # empty one: the first parameter stands at 0.
    return {k: v for k, v in d.items()
            if v or (isinstance(v, int) and not isinstance(v, bool))}


def _flag(row, field: str) -> bool:
    """A CSV boolean, where "False", an empty cell and NaN all mean false.

    bool("False") is True and bool(float("nan")) is True, so a plain bool()
    on a cell that came back as text or empty claims the opposite of what
    the file says (build.py guards against the same trap). Here that claim
    would put "It was deprecated in ..." on the site.
    """
    v = getattr(row, field, False)
    if isinstance(v, str):
        return v.strip().lower() in {"true", "1", "yes", "t"}
    try:
        return bool(v == v and v)
    except (TypeError, ValueError):
        return False


def breakage_rows(changes: pd.DataFrame, release_id: dict):
    """Rows to insert, their natural keys, and what we dropped to get there.

    DEDUPLICATED ON THE DATABASE'S KEY, deliberately, because leaving it to
    Postgres does not do what it looks like it does. Two rows with the same
    key inside one multi-row INSERT ... ON CONFLICT DO UPDATE raise
    "ON CONFLICT DO UPDATE command cannot affect row a second time" — the
    whole transaction dies. It is not a silent last-one-wins.

    Measured on this dataset: exactly one collision in 23,025 rows.
    pygments.lexers.c_cpp.CppLexer.tokens is reported twice for the same
    release, once describing the 'keywords' part of that dict and once the
    'statements' part — CppLexer inherits `tokens` from CFamilyLexer, so
    griffe resolves it through two paths and reports both. They are
    genuinely different messages about the same attribute, and the schema
    has nowhere to put that distinction.

    So one of them is dropped, the count is printed, and nobody has to
    wonder later why the row count moved. Keeping the first is arbitrary
    and safe here: a lexer's internal token table is not something
    downstream code imports, so both rows are guaranteed negatives.
    """
    rows, keys, seen, dropped = [], [], set(), 0
    for r in changes.itertuples(index=False):
        rid = release_id.get((r.package, r.version_to))
        if rid is None:
            continue
        sub = _text(r, "sub_target")
        dbkey = (rid, r.symbol, r.kind, sub)
        if dbkey in seen:
            dropped += 1
            continue
        seen.add(dbkey)
        rows.append({
            "release_id": rid, "symbol_path": r.symbol, "kind": r.kind,
            "sub_target": sub, "is_private": bool(r.is_private),
            "module_depth": int(r.module_depth),
            "is_top_level": bool(r.is_top_level),
            "in_dunder_all": bool(getattr(r, "in_dunder_all", False)),
            # How many other classes inherit this exact change (NOTES
            # §10.2). Zero for ~97% of rows. A DISPLAY signal, not a model
            # feature — it has literally zero gain (§11.6) — but "this
            # change affects 3,242 inheriting classes" is exactly what a
            # human scanning a diff wants to know.
            "inherited_by": int(getattr(r, "inherited_by", 0) or 0),
            "detail": json.dumps(detail_of(r)),
        })
        keys.append((r.package, r.version_to, r.symbol, r.kind, sub))
    return rows, keys, dropped


def signature_rows(signatures, release_id: dict, breakages: list[dict]):
    """The parameter lists to write, and what was left out and why.

    One row per release and function, and only for a function that has a
    PARAMETER_* row among the breakage rows of this load: a list with no
    such row beside it is a list about nothing (migration 008). Left out
    and counted: a list whose release is not written, a list whose
    function has no PARAMETER_* row here, and a list whose text is not a
    JSON array. A second list for one function in one release is the same
    function reached twice, and the first is kept, as breakage_rows does.
    """
    left = {"release not written": 0, "no PARAMETER_* row": 0,
            "not a JSON list": 0}
    if signatures is None:
        return [], {}
    wanted = {(r["release_id"], r["symbol_path"]) for r in breakages
              if str(r["kind"]).startswith("PARAMETER_")}
    rows, seen = [], set()
    for g in signatures.itertuples(index=False):
        rid = release_id.get((g.package, g.version_to))
        if rid is None:
            left["release not written"] += 1
            continue
        key = (rid, g.symbol)
        if key not in wanted:
            left["no PARAMETER_* row"] += 1
            continue
        if key in seen:
            continue
        try:
            old = json.loads(g.old_parameters)
            new = json.loads(g.new_parameters)
        except (TypeError, ValueError):
            old = new = None
        if not isinstance(old, list) or not isinstance(new, list):
            left["not a JSON list"] += 1
            continue
        seen.add(key)
        rows.append({"release_id": rid, "symbol_path": g.symbol,
                     "old_parameters": json.dumps(old),
                     "new_parameters": json.dumps(new)})
    return rows, {k: n for k, n in left.items() if n}


# ----------------------------------------------------------------- schema

def connect():
    """Engine from DATABASE_URL. The URL is a secret and is never printed."""
    from dotenv import load_dotenv
    from sqlalchemy import create_engine

    load_dotenv()
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set.\n"
                 "Put it in .env, which is gitignored. Get it from a maintainer over "
                 "a private channel — never in a commit, an issue, or a "
                 "screenshot.")

    # Neon hands out "postgresql://...", and SQLAlchemy reads a bare
    # "postgresql://" as "use psycopg2" — the OLD driver, which we do not
    # install. The failure is ModuleNotFoundError: psycopg2, which reads
    # like a missing dependency rather than a URL-scheme mismatch and
    # sends you off installing the wrong package. Name the driver instead.
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
            break

    return create_engine(url, pool_pre_ping=True)


def check_schema(conn, allow_lossy: bool) -> dict[str, bool]:
    from sqlalchemy import text

    have: dict[str, set[str]] = {}
    for t, c in conn.execute(text("""
            SELECT table_name, column_name FROM information_schema.columns
            WHERE table_schema = 'public'""")).fetchall():
        have.setdefault(t, set()).add(c)

    missing = {"package", "release", "breakage", "usage_index", "model_run",
               "prediction"} - have.keys()
    if missing:
        sys.exit(f"missing tables: {sorted(missing)}\n"
                 "Run db/apply_migrations.py, or ask the API side which migrations "
                 "are applied.")
    if "explanation" in have["breakage"]:
        sys.exit("breakage still has an `explanation` column — migration 003 "
                 "is not applied. This writer produces `detail` JSONB.")

    has_sub = "sub_target" in have["breakage"]
    if not has_sub:
        msg = ("breakage has no `sub_target` column — migration 004 is not "
               "applied.\nWithout it the key is (release_id, symbol_path, "
               "kind), and griffe emits\none row per changed PARAMETER, so "
               "rows sharing a symbol collapse.\nMeasured on this dataset: "
               "6.8% of rows silently lost, including 6 of\nthe 7 "
               "typing_extensions.TypedDict parameter removals.\n")
        if not allow_lossy:
            sys.exit(msg + "\nAsk the API side to land migration 004, or rerun with "
                     "--allow-missing-sub-target\nto load a knowingly lossy "
                     "copy for testing.")
        print("!" * 68 + f"\n{msg}Loading anyway because you asked.\n"
              + "!" * 68 + "\n")

    # Migration 005 (15 Sep) added inherited_by to breakage and
    # positive_rate to model_run. DETECTED, NOT ASSUMED: this loader runs
    # against whatever is deployed, and naming a column that does not
    # exist fails the whole transaction. Writing them when they are there
    # and staying quiet when they are not is what lets the two halves of
    # this project deploy on their own schedules.
    caps = {
        "sub_target": has_sub,
        "inherited_by": "inherited_by" in have["breakage"],
        "positive_rate": "positive_rate" in have["model_run"],
        "analysis_status": {"analysis_status", "n_changes"} <= have["release"],
        # Migrations 008 and 009 (26 Dec 2026): the table of parameter
        # lists, and the older side of a release's pair.
        "signatures": {"release_id", "symbol_path", "old_parameters",
                       "new_parameters"} <= have.get("signature_change",
                                                     set()),
        "version_from": "version_from" in have["release"],
    }
    for name in ("inherited_by", "positive_rate", "analysis_status"):
        if not caps[name]:
            print(f"  note: {name} not present — migration 005 is not applied,"
                  f"\n        so that value is not written. Everything else "
                  "loads normally.")

    if not caps["signatures"]:
        print("  note: no signature_change table — migration 008 is not "
              "applied, so the\n        parameter lists are not written. "
              "Everything else loads normally.")
    if not caps["version_from"]:
        print("  note: release has no version_from column — migration 009 "
              "is not applied,\n        so the older side of a pair is not "
              "written. Everything else loads normally.")

    # WHICH STATUSES THIS DATABASE ACCEPTS, read from its own CHECK
    # constraint rather than assumed. Migration 006 added no_baseline and
    # 007 `unknown`; a database without them would reject the whole load on
    # the first such row, so the loader writes only what the constraint
    # allows, and `unknown` only when the constraint was read and names it.
    caps["statuses"] = set(DB_STATUSES) - {UNKNOWN}
    found = conn.execute(text("""
        SELECT pg_get_constraintdef(oid) FROM pg_constraint
        WHERE conrelid = 'release'::regclass
          AND pg_get_constraintdef(oid) LIKE '%analysis_status%'""")).scalar()
    if found:
        caps["statuses"] = set(re.findall(r"'([a-z_]+)'", found))
    if caps["analysis_status"] and UNKNOWN not in caps["statuses"]:
        print("  note: this database does not accept the status 'unknown' — "
              "migration 007 is\n        not applied, so releases the files "
              "cannot establish are written with no\n        status, as "
              "before (NOTES §33.5).")
    return caps


# ------------------------------------------------------------------ writes

def upsert_ids(conn, sql: str, rows: list[dict]) -> list:
    """One row at a time, RETURNING id. Fine for hundreds, not thousands."""
    from sqlalchemy import text

    stmt = text(sql)
    return [(conn.execute(stmt, r).fetchone() or [None])[0] for r in rows]


def executemany(conn, sql: str, rows: list[dict]) -> None:
    from sqlalchemy import text

    stmt = text(sql)
    for i in range(0, len(rows), BATCH):
        conn.execute(stmt, rows[i:i + BATCH])


def write_all(conn, changes, usage, packages, caps, score_map,
              releases=None, metrics=None, signatures=None,
              accepted=frozenset(), write_usage=True,
              add_scores=False, scan=None) -> None:
    """Every write, in one transaction. `metrics` is the model_run row the
    scores go under: artifacts/metrics.json (METRICS) unless given, or
    path length's, PATH_METRICS (NOTES §36.2). `signatures` is
    data/signatures.csv as load_signatures reads it, or None.

    `accepted` is the reviewed list, for rule C. `write_usage` False
    leaves usage_index alone (--no-usage). `add_scores` True makes
    `score_map` path length's scores for this load's rows, added and
    updated under the model_run row that is there, with nothing deleted
    and no model_run row written (--path-scores). `scan` is what the
    usage scan says of itself (load_scan), or None."""
    from sqlalchemy import text

    pkgs = package_rows(changes, packages)
    known, unknown, plan = release_plan(changes, releases, caps["statuses"])
    gaps = lacking(changes, releases)
    if gaps:
        # RULE D (NOTES §44.5), before anything is written.
        names = {p["name"] for p in pkgs}
        newer = given_by_newer(
            conn, [r for r in known if r["package"] in names], caps)
        if newer:
            sys.exit("\n".join(
                ["These files are older than what the table holds (rule D, "
                 "NOTES §44.5):"] + [f"  {g}" for g in gaps]
                + ["The table has been loaded from newer files. It holds"]
                + [f"  {h}" for h in newer]
                + ["and this load would empty what these files do not have. "
                   "Nothing was written.",
                   "Load the files of a run made since 26 Dec 2026, when "
                   "those columns came."]))
        print("  rule D (NOTES §44.5): these files are from before 26 Dec "
              "2026, and the table\n  holds nothing that only newer files "
              "give, so they are loaded")
    ids = upsert_ids(conn, """
        INSERT INTO package (name, download_rank, github_repo)
        VALUES (:name, :download_rank, :github_repo)
        ON CONFLICT (name) DO UPDATE
            SET download_rank = EXCLUDED.download_rank,
                github_repo = COALESCE(EXCLUDED.github_repo,
                                       package.github_repo)
        RETURNING id""", pkgs)
    pkg_id = {r["name"]: i for r, i in zip(pkgs, ids) if i}
    print(f"  package       {len(pkg_id):>7,}")

    known = [r for r in known if r["package"] in pkg_id]
    unknown = [r for r in unknown if r["package"] in pkg_id]
    shielded, clean_with_rows = [], []
    if caps["analysis_status"]:
        # RULE B (NOTES §33.9): read what the table holds BEFORE writing
        # to it, and let no not-compared status from releases.csv replace
        # a verdict an earlier run made (analysed_clean, or rows in the
        # table). Until 18 Oct every load wrote no_baseline over the
        # verdict of the release the window's start had moved onto.
        state = table_state(conn)
        known, shielded, clean_with_rows = shield_verdicts(known, state)
        # RULE C (NOTES §44), after rule B and from the same reading of
        # the table.
        known, kept_failed = keep_failed(known, state, accepted)
    for r in known + unknown:
        r["package_id"] = pkg_id[r["package"]]
    upsert = """
        INSERT INTO release (package_id, version, released_at, bump_type{c})
        VALUES (:package_id, :version, :released_at, :bump_type{v})
        ON CONFLICT (package_id, version) DO UPDATE
            SET released_at = COALESCE(EXCLUDED.released_at,
                                       release.released_at),
                bump_type = COALESCE(EXCLUDED.bump_type, release.bump_type){s}
    """
    with_status = dict(c=", analysis_status, n_changes",
                       v=", :analysis_status, :n_changes")
    unknown_ok = bool(caps["analysis_status"]) and UNKNOWN in caps["statuses"]
    if caps["analysis_status"]:
        verdict = dict(with_status)
        set_status = (",\n                analysis_status = "
                      "EXCLUDED.analysis_status,"
                      "\n                n_changes = EXCLUDED.n_changes")
        if caps.get("version_from"):
            # THE OLDER SIDE OF THE PAIR GOES WITH THE VERDICT (migration
            # 009). It is written when today's files compared the release
            # (analysed, analysed_clean), also as NULL when they do not
            # say what with. It is left as the table has it when the
            # status written is an earlier run's (rule B kept it) or says
            # only that today's run did not compare the release: the
            # verdict the table holds is then still that earlier run's,
            # and so is its older side.
            for r in known:
                r["write_from"] = (r["analysis_status"] in COMPARED
                                   and not r.get("kept"))
                if not r["write_from"]:
                    r["version_from"] = None
                r.setdefault("version_from", None)
            verdict = dict(c=with_status["c"] + ", version_from",
                           v=with_status["v"] + ", :version_from")
            set_status += (",\n                version_from = CASE"
                           "\n                    WHEN CAST(:write_from AS "
                           "boolean)"
                           "\n                    THEN EXCLUDED.version_from"
                           "\n                    ELSE release.version_from "
                           "END")
        executemany(conn, upsert.format(**verdict, s=set_status), known)
        if caps.get("version_from"):
            compared = [r for r in known if r["write_from"]]
            named = sum(1 for r in compared if r["version_from"])
            print(f"  version_from  {named:>7,}   of the {len(compared):,} "
                  "release(s) compared today, written with the version\n"
                  f"{'':25}they were compared with; the other "
                  f"{len(compared) - named:,} with none, the files\n"
                  f"{'':25}do not say (migration 009)")
        rest = unknown
        if unknown_ok:
            # THE RELEASES THE FILES CANNOT ESTABLISH ARE WRITTEN AS
            # `unknown` (NOTES §33.5), not left to the column's default,
            # which was `analysed` before migration 007 and made 232
            # releases read "diffed, changes found, 0 changes". A row
            # already in the table keeps a real status, since an earlier
            # load's files established it and today's merely do not; it
            # gives up only `analysed` with 0 changes, which was never a
            # verdict but that old default on a row written without one.
            for r in unknown:
                r["analysis_status"], r["n_changes"] = UNKNOWN, 0
            executemany(conn, upsert.format(
                **with_status,
                s=",\n                analysis_status = CASE"
                  "\n                    WHEN release.analysis_status = "
                  "'analysed' AND release.n_changes = 0"
                  "\n                    THEN EXCLUDED.analysis_status"
                  "\n                    ELSE release.analysis_status END"),
                unknown)
            rest = []
    else:
        rest = known + unknown
    executemany(conn, upsert.format(c="", v="", s=""), rest)
    # Read the ids back in one query instead of one RETURNING per row: with
    # the clean releases added this is thousands of rows, and each round
    # trip to Neon costs tens of milliseconds.
    rel_id = {(name, ver): rid for rid, name, ver in conn.execute(text("""
        SELECT r.id, p.name, r.version FROM release r
        JOIN package p ON p.id = r.package_id""")).fetchall()}
    print(f"  release       {len(known) + len(unknown):>7,}")
    print(describe_plan(known, unknown, plan, unknown_ok)
          if caps["analysis_status"] else
          "  release status: none written, this database has no "
          "analysis_status column\n  (migration 005).")
    if caps["analysis_status"]:
        print(describe_shield(shielded, clean_with_rows))
        print(describe_kept_failed(kept_failed))
        # What the old default left behind, after this load: a release
        # reading `analysed` with 0 changes was written without a status
        # before 007. With 007 every such row in today's files has just
        # become unknown, so whatever is left is outside them, and each is
        # looked at (§33.5), not guessed about.
        stale = conn.execute(text("""
            SELECT p.name, r.version FROM release r
            JOIN package p ON p.id = r.package_id
            WHERE r.analysis_status = 'analysed' AND r.n_changes = 0
            ORDER BY p.name, r.version""")).fetchall()
        print(f"  releases still reading 'analysed' with 0 changes: "
              f"{len(stale):,}"
              + ("" if not stale else
                 (", none of them in today's files:" if unknown_ok else
                  " (migration 007 is not applied, so they stay):")
                 + "".join(f"\n    {n} {v}" for n, v in stale[:8])
                 + (f"\n    ... and {len(stale) - 8:,} more"
                    if len(stale) > 8 else "")))

    has_sub = caps["sub_target"]
    # THE ROWS THAT ARE NOT CHANGES ARE NOT SENT (§33.5): build.py's two
    # rules, through not_a_change(). Until 12 Oct every row went in, and
    # the site listed a package's own version string as its first change.
    kept = changes[~not_a_change(changes)]
    print(f"  not written   {len(changes) - len(kept):>7,}   version strings "
          f"and package metadata (F1, F39), by\n{'':25}build.py's rules"
          + ("; a release left with nothing is analysed_clean"
             if caps["analysis_status"] else ""))
    rows, keys, dropped = breakage_rows(kept, rel_id)
    # Drop any optional column this database does not have, from both the
    # column list and the row dicts — a bound parameter with no column to
    # land in is as fatal as a column with no parameter.
    cols = [c for c in BREAKAGE_COLS
            if c not in OPTIONAL_COLS or caps.get(c)]
    for c in OPTIONAL_COLS:
        if not caps.get(c):
            for r in rows:
                r.pop(c, None)
    conflict = "release_id, symbol_path, kind" + (", sub_target" if has_sub
                                                  else "")
    # A RE-LOAD REFRESHES EVERY COLUMN IT WROTE, not only `detail`. Until
    # 25 Sep only detail was updated, so any value computed after a row's
    # first load never reached the database: inherited_by (the fold came
    # on 12 Sep, after the 6 Sep load, and migration 005 then set every
    # existing row to 0), and is_private, module_depth, is_top_level and
    # in_dunder_all whenever their rules change. Measured on Neon on 25 Sep:
    # 18 rows with inherited_by > 0 against 647 in changes.csv.
    key_cols = {"release_id", "symbol_path", "kind", "sub_target"}
    refresh = ",\n                ".join(
        f"{c} = EXCLUDED.{c}" for c in cols if c not in key_cols)
    # executemany, not RETURNING per row: 23,000 round trips is minutes of
    # latency for data we can read back in one SELECT.
    executemany(conn, f"""
        INSERT INTO breakage ({', '.join(cols)})
        VALUES ({', '.join(':' + c for c in cols)})
        ON CONFLICT ({conflict}) DO UPDATE
            SET {refresh}
    """, rows)

    # Only of the releases this load has rows or scores for. Until 30 Dec
    # every row of the table came back, 9 MB on a night that adds 160
    # (NOTES §49).
    sub_sel = "sub_target" if has_sub else "''"
    loaded = {r["release_id"] for r in rows} | {
        rel_id[k[:2]] for k in score_map or {} if k[:2] in rel_id}
    found = conn.execute(text(f"""
        SELECT b.id, r.package_id, p.name, r.version, b.symbol_path, b.kind,
               {sub_sel}
        FROM breakage b
        JOIN release r ON r.id = b.release_id
        JOIN package p ON p.id = r.package_id
        WHERE b.release_id = ANY(:loaded)
    """), {"loaded": sorted(loaded)}).fetchall()
    br_id = {(name, ver, sym, kind, sub or ""): bid
             for bid, _, name, ver, sym, kind, sub in found}
    in_table = conn.execute(text("SELECT count(*) FROM breakage")).scalar()
    print(f"  breakage      {len(rows):>7,} sent, {in_table or 0:,} in table")
    if len(br_id) < len(set(keys)):
        print(f"  ** {len(set(keys)) - len(br_id):,} distinct changes did not "
              "survive the uniqueness key.\n  ** That is the sub_target "
              "problem — see migration 004.")

    if caps.get("signatures"):
        # The parameter lists of the functions whose PARAMETER_* rows were
        # just sent (migration 008). A list already there is replaced by
        # today's. None is deleted here, as no breakage row is: a list
        # whose rows are gone is db_prune's to remove.
        srows, left = signature_rows(signatures, rel_id, rows)
        executemany(conn, """
            INSERT INTO signature_change (release_id, symbol_path,
                                          old_parameters, new_parameters)
            VALUES (:release_id, :symbol_path,
                    CAST(:old_parameters AS jsonb),
                    CAST(:new_parameters AS jsonb))
            ON CONFLICT (release_id, symbol_path) DO UPDATE
                SET old_parameters = EXCLUDED.old_parameters,
                    new_parameters = EXCLUDED.new_parameters
        """, srows)
        held = int(conn.execute(text(
            "SELECT count(*) FROM signature_change")).scalar() or 0)
        print(f"  signatures    {len(srows):>7,} sent, {held:,} in table"
              + ("" if signatures is not None else
                 "   (no data/signatures.csv: a run made before that "
                 "file existed)")
              + "".join(f"\n{'':25}left out, {why}: {n:,}"
                        for why, n in left.items()))

    if write_usage:
        # Same guard, same reason. usage.csv has never carried a duplicate
        # symbol, but it is written by a resumable scanner and nothing in
        # the schema stops it, so this costs nothing and removes a way for
        # one transaction to die at row 38,000.
        urows = (usage.rename(columns={"symbol": "symbol_path"})
                 [["symbol_path", "user_count"]]
                 .drop_duplicates("symbol_path", keep="last")
                 .to_dict("records"))
        executemany(conn, """
            INSERT INTO usage_index (symbol_path, user_count, computed_at)
            VALUES (:symbol_path, :user_count, now())
            ON CONFLICT (symbol_path) DO UPDATE
                SET user_count = EXCLUDED.user_count, computed_at = now()
        """, urows)
        print(f"  usage_index   {len(urows):>7,}")
        if scan:
            # A NAME THIS SCAN DID NOT FIND HAS THE COUNT 0. An earlier
            # scan's count would stay beside the new ones and look like
            # them. The scan follows the module names of the run and of
            # the data file it started from, so nearly every name in the
            # table was looked for. The few that were not are counted
            # apart: there the 0 means that nobody has looked. An update,
            # as the load role may delete nothing.
            gone = [s for s, in conn.execute(text("""
                UPDATE usage_index SET user_count = 0, computed_at = now()
                WHERE user_count <> 0 AND NOT symbol_path = ANY(:found)
                RETURNING symbol_path
            """), {"found": [r["symbol_path"] for r in urows]}).fetchall()]
            print(f"                {len(gone):>7,}   an earlier scan had "
                  "counted and this one did not find: 0 now")
            unseen = {s.split(".")[0] for s in gone} - set(scan["followed"])
            if unseen:
                n = sum(s.split(".")[0] in unseen for s in gone)
                print(" " * 26 + f"{n:,} of them under module names it did "
                      "not follow:\n" + " " * 26
                      + ", ".join(sorted(unseen)[:12])
                      + (", ..." if len(unseen) > 12 else ""))
    else:
        print("  usage_index   not written (--no-usage)")

    if add_scores:
        # PATH LENGTH'S SCORES FOR THIS LOAD'S ROWS, ADDED AND UPDATED
        # (NOTES §44). No model_run row is written: the numbers in it are
        # measured ones (artifacts/path_metrics.json, on the machine that
        # trains), and a run that only adds releases has measured
        # nothing. So the row has to be there. Nothing is deleted: a
        # score of an earlier load on a row this load does not send
        # stays, as the row does, and a score that is there and the same
        # is not written again, so computed_at goes on saying when it
        # was first that value.
        version = path_version(SHIPPED_LABEL)
        there = conn.execute(text(
            "SELECT count(*) FROM model_run WHERE version = :v"),
            {"v": version}).scalar() or 0
        if not there:
            sys.exit(f"--path-scores: the table has no model_run row "
                     f"{version!r}. It is written once, from the machine "
                     f"that has {PATH_METRICS}, with\n  python ml/db.py "
                     "--scores --ranker path\nNothing was written.")
        preds = [{"breakage_id": br_id[k], "model_version": version,
                  "score": float(s)}
                 for k, s in (score_map or {}).items() if k in br_id]
        executemany(conn, """
            INSERT INTO prediction (breakage_id, model_version, score,
                                    computed_at)
            VALUES (:breakage_id, :model_version, :score, now())
            ON CONFLICT (breakage_id, model_version) DO UPDATE
                SET score = EXCLUDED.score, computed_at = now()
                WHERE prediction.score IS DISTINCT FROM EXCLUDED.score
        """, preds)
        unmatched = len(score_map or {}) - len(preds)
        print(f"  prediction    {len(preds):>7,}   path length's, added or "
              f"updated under {version}; none deleted"
              + (f"   ({unmatched:,} scores had no breakage row)"
                 if unmatched else ""))
        return

    if score_map is None:
        print("\nNo predictions written (rerun with --scores). The API falls "
              "back to\nordering by user_count, so the site still works — it "
              "ranks by\npopularity instead of by the model.")
        return

    # RULE 2: model_run must exist before anything references its version.
    run = json.loads((metrics or METRICS).read_text())

    # THE FLOOR, AS A COLUMN. PR-AUC's floor is the positive rate, so a
    # stored pr_auc without it cannot be read by anyone who was not in the
    # room (§1, day 5). It has been inside the `notes` string since then,
    # recoverable only by parsing prose. Migration 005 gave it a column.
    # The API contract (decision 13) now forbids displaying one without
    # the other, so this is the value that rule depends on.
    # A metrics.json written before 16 Sep has the floor only inside the
    # notes prose. Parse it out rather than writing NULL — a file produced
    # by an older train.py is still a valid model run, and silently
    # storing an unreadable score is the exact failure this column exists
    # to end.
    if run.get("positive_rate") is None:
        found = re.search(r"positive_rate=([0-9.]+)", run.get("notes", "") or "")
        run["positive_rate"] = float(found.group(1)) if found else None
        if found:
            print(f"  note: positive_rate recovered from the notes string "
                  f"({run['positive_rate']}).\n        Re-run "
                  "ml/model/train.py to write it as a field.")
        elif caps.get("positive_rate"):
            print("  ** metrics.json has no positive_rate and none could be "
                  "parsed from\n  ** notes. pr_auc will be stored without its "
                  "floor, which makes it\n  ** unreadable. Re-run "
                  "ml/model/train.py before serving this run.")
    extra = ", positive_rate" if caps.get("positive_rate") else ""
    extra_val = ", :positive_rate" if caps.get("positive_rate") else ""
    extra_set = ("\n                positive_rate = EXCLUDED.positive_rate,"
                 if caps.get("positive_rate") else "")

    # trained_at IS NOT TOUCHED ON CONFLICT, and that is a fix rather than
    # an omission. It used to be set to now() on every update, so
    # re-running --scores against an OLDER model version would stamp it as
    # the newest — and the API picks the current model with
    # `ORDER BY trained_at DESC LIMIT 1`. One re-score of a superseded run
    # would have put it back on the site.
    #
    # This is the mirror of the bug found on the API side: the seed used
    # DEFAULT now(), so the fixture silently became newest on every reseed.
    # Same bug, opposite direction, both fixed before there were two real
    # models to confuse.
    conn.execute(text(f"""
        INSERT INTO model_run (version, pr_auc, precision_at_10, ndcg_at_20,
                               notes{extra})
        VALUES (:version, :pr_auc, :precision_at_10, :ndcg_at_20,
                :notes{extra_val})
        ON CONFLICT (version) DO UPDATE
            SET pr_auc = EXCLUDED.pr_auc,
                precision_at_10 = EXCLUDED.precision_at_10,
                ndcg_at_20 = EXCLUDED.ndcg_at_20,{extra_set}
                notes = EXCLUDED.notes
    """), run)
    pr = run.get("positive_rate")
    print(f"  model_run     {run['version']}"
          + (f"   positive_rate {pr}" if caps.get("positive_rate") and pr
             else ""))

    preds = [{"breakage_id": br_id[k], "model_version": run["version"],
              "score": float(s)}
             for k, s in score_map.items() if k in br_id]

    # ONE VERSION, ONE MODEL'S SCORES. The insert below only reaches the
    # rows this run scored, and until 1 Oct every other row kept whatever
    # an earlier load had given it under the same version. Measured on
    # Neon after the 1 Oct load: lambdarank-label_alias held 27,184
    # scores, 21,498 of them from that run. The other 5,686 came from an
    # earlier model, on rows the new one does not score, the version-
    # string rows F1 took out of the model among them, and the site
    # served them beside the new scores as if one model had ranked them
    # all. Two models' scores are not on one scale.
    #
    # So this run's scores replace the version's, whole: the old ones are
    # deleted and the new ones written in the same transaction, which a
    # reader sees as one step, never a mix and never a moment with none.
    # A run that would leave the version with no scores, or with under
    # half as many as it had, stops before anything is written: that is a
    # smaller dataset loaded under a name already serving the site, and it
    # needs a name of its own.
    before = conn.execute(text(
        "SELECT count(*) FROM prediction WHERE model_version = :v"),
        {"v": run["version"]}).scalar() or 0
    if not preds:
        sys.exit(f"No score matched a breakage row, so this load would leave "
                 f"{run['version']} with none.\nNothing was written.")
    if len(preds) < before / 2:
        sys.exit(f"{run['version']} holds {before:,} scores, and this run has "
                 f"{len(preds):,}, under half. Nothing was written.\nA smaller "
                 "dataset under a name the site already serves would wipe the "
                 "rest of its scores.\nGive it its own name: for the model, "
                 "python ml/model/train.py --version <name>; path\nlength's "
                 "row is named by ml/model/ship.py (path_version). Then this "
                 "again.")
    conn.execute(text("DELETE FROM prediction WHERE model_version = :v"),
                 {"v": run["version"]})
    executemany(conn, """
        INSERT INTO prediction (breakage_id, model_version, score, computed_at)
        VALUES (:breakage_id, :model_version, :score, now())
        ON CONFLICT (breakage_id, model_version) DO UPDATE
            SET score = EXCLUDED.score, computed_at = now()
    """, preds)
    unmatched = len(score_map) - len(preds)
    print(f"  prediction    {len(preds):>7,}"
          + (f"   (replacing {before:,} from earlier loads of this version)"
             if before else "")
          + (f"   ({unmatched:,} scores had no breakage row)"
             if unmatched else ""))


# ----------------------------------------------------------------- scoring

def score_everything(ranker: str = "model") -> dict:
    """Score EVERY row, not just the test half.

    Training measures on held-out data; serving needs a score for every
    breakage in the database, including rows the model trained on. Those
    are different things, and conflating them is how training scores end
    up being reported as results. The metrics in model_run come from the
    test half; these scores cover everything.

    ranker "path" scores by path length alone (NOTES §36.2): minus
    public_depth, nothing fitted, and a change with no depth scores as
    the deepest in its own release (ship.path_scores). "model" scores by
    artifacts/ranker.txt, the model.
    """
    need = ((FEATURES, PATH_METRICS) if ranker == "path"
            else (FEATURES, RANKER, METRICS))
    for p in need:
        if not p.exists():
            sys.exit(f"{p} not found — run ml/model/train.py first.")

    # Version columns read as text. They are half of every prediction key,
    # and a file whose versions all look like numbers ("2.10", "3.1") would
    # otherwise come back as floats and match nothing, silently.
    as_text = {"version_from": str, "version_to": str}
    df = pd.read_csv(FEATURES, dtype=as_text)
    # SERVING IS NOT EVALUATING. Since the holdout froze (ml/holdout.py),
    # features.csv holds only rows released before HOLDOUT_START, and the
    # newest releases, the ones a visitor most wants ranked, live in
    # holdout.csv. Scoring them reads no label, so the site keeps them.
    # What must not happen is the reverse: joining these scores to the
    # usage table to compute a metric before the final report.
    if HOLDOUT_FILE.exists():
        held = pd.read_csv(HOLDOUT_FILE, dtype=as_text)
        # An EMPTY holdout.csv (an older dataset) is header-only, and
        # concatenating it turns every feature column to object dtype,
        # which LightGBM refuses. Nothing to add, so add nothing.
        if len(held):
            df = pd.concat([df, held], ignore_index=True)
    else:
        print(f"note: {HOLDOUT_FILE} not found, so releases from "
              f"{HOLDOUT_START.date()} on get no score this run. "
              "Rebuild with ml/features/build.py.")
    if ranker == "path":
        # The site's lists are releases, so a change with no depth goes
        # where the deepest of its own release goes (§36.1). public_depth
        # is missing only where the module depth is (ship.py), so the
        # count printed here should read 0.
        none = int(pd.to_numeric(df["public_depth"], errors="coerce")
                   .isna().sum())
        df["score"] = path_scores(df, within=["package", "version_from",
                                              "version_to"])
        print(f"  path length alone: {len(df):,} rows scored, {none:,} with "
              "no depth (scored as the deepest in their release)")
    else:
        import lightgbm as lgb

        from ml.features.build import BOOLEAN, CATEGORICAL, NUMERIC

        for c in CATEGORICAL:
            df[c] = df[c].astype("category")
        raw = lgb.Booster(model_file=str(RANKER)).predict(
            df[NUMERIC + BOOLEAN + CATEGORICAL])
        df["score"] = raw[:, 1] if getattr(raw, "ndim", 1) > 1 else raw

    return {(r.package, r.version_to, r.symbol, r.kind,
             _text(r, "sub_target")): r.score
            for r in df.itertuples(index=False)}


def dry_run(changes, usage, packages, releases=None,
            signatures=None, write_usage=True, add_scores=False,
            scan=None) -> None:
    # Filtered to the packages the writer will create, as write_all does,
    # so the preview counts the same rows the load will write.
    names = {p["name"] for p in package_rows(changes, packages)}
    known, unknown, plan = release_plan(changes, releases)
    known = [r for r in known if r["package"] in names]
    unknown = [r for r in unknown if r["package"] in names]
    rels = known + unknown
    # A DISTINCT id per release. It was `: 1` for every one of them, which
    # was harmless until breakage_rows started deduplicating on release_id
    # — then all 2,061 releases shared an id, every symbol that changed in
    # two releases looked like a collision, and the preview reported 2,702
    # drops against a true figure of 1. A stub that stops being a stub is
    # worse than no stub.
    fake = {(r["package"], r["version"]): i for i, r in enumerate(rels, 1)}
    kept = changes[~not_a_change(changes)]
    rows, keys, dropped = breakage_rows(kept, fake)

    # Must go through package_rows(), not changes['package'].nunique().
    # Those two numbers are different and the difference is the point: the
    # writer loads every package in packages.csv, INCLUDING the ones that
    # produced no breaking change, because the package table's job is to
    # record that we looked. Counting distinct packages in changes.csv
    # gave 410 here against a real write of 500, so the preview quietly
    # disagreed with the thing it exists to preview.
    pkgs = package_rows(changes, packages)
    analysed, broke = len(pkgs), changes["package"].nunique()
    raw = 0 if packages is None else len(packages)
    if raw > analysed:
        print(f"note: data/packages.csv holds {raw:,} rows for {analysed:,} "
              f"packages — {raw - analysed} duplicate(s) from resumed or\n"
              "retried runs, collapsed before insert. Left in place they "
              "would abort the\nwhole transaction, not overwrite quietly.\n")

    print("would write (no database touched):")
    print(f"  package       {analysed:>7,}")
    print(f"  release       {len(rels):>7,}")
    print(describe_plan(known, unknown, plan))
    absent = sum(1 for r in known if r["analysis_status"] in NOT_COMPARED)
    print(f"  rule B (NOTES §33.9): of the {absent:,} release(s) above that "
          "releases.csv calls not compared\n  (no_baseline, analysis_failed, "
          "no_source), one the table holds a verdict for keeps it:\n  "
          "analysed_clean stays, rows in the table make it `analysed` with "
          "their count. That\n  needs the table; the load names them.")
    vs, meta = version_strings(changes), metadata_strings(changes)
    diffed = set(zip(changes["package"], changes["version_to"]))
    clean = sum(1 for r in known if r["analysis_status"] == "analysed_clean"
                and (r["package"], r["version"]) in diffed)
    n_vs, n_meta = int(vs.sum()), int((meta & ~vs).sum())
    print(f"  not written   {len(changes) - len(kept):>7,}   {n_vs:,} "
          f"version-string rows (F1) and {n_meta:,} package-metadata\n"
          f"{'':25}rows (F39), by build.py's rules (NOTES §33.5); "
          f"{clean:,} release(s) with\n{'':25}changes.csv rows are left with "
          "nothing and written analysed_clean")
    print(f"  breakage      {len(rows):>7,}   (a row already in the database "
          "gets every column\n                         refreshed, "
          "inherited_by included)")
    srows, left = signature_rows(signatures, fake, rows)
    print(f"  signatures    {len(srows):>7,}   parameter lists (migration 008)"
          + ("" if signatures is not None else
             "; no data/signatures.csv,\n" + " " * 25 + "a run made before "
             "that file existed")
          + "".join(f"\n{'':25}left out, {why}: {n:,}"
                    for why, n in left.items()))
    compared = [r for r in known if r["analysis_status"] in COMPARED]
    with_from = sum(1 for r in compared if r.get("version_from"))
    print(f"  version_from  {with_from:>7,}   of the {len(compared):,} "
          "compared release(s) say what they were compared\n"
          f"{'':25}with (migration 009)")
    keys_new = {"export_paths": 0, "old_position": 0, "old_kind": 0,
                "moved_to": 0}
    for r in rows:
        d = json.loads(r["detail"])
        for k in keys_new:
            keys_new[k] += k in d
    placed = (kept[kept["kind"].eq("OBJECT_REMOVED")
                   & kept["moved_to"].fillna("").astype(str).ne("")]
              if "moved_to" in kept.columns else kept[:0])
    moved = len(placed)
    same_text = sum(_flag(r, "moved_to_same_text")
                    for r in placed.itertuples(index=False))
    print(f"  detail keys   export_paths on {keys_new['export_paths']:,} "
          f"rows, positions on {keys_new['old_position']:,}, kinds on "
          f"{keys_new['old_kind']:,},\n{'':16}moved_to on "
          f"{keys_new['moved_to']:,}"
          + (f"; {moved - keys_new['moved_to']:,} more in the file are "
             "not sent: no True in\n" + " " * 16 + "moved_to_same_text "
             "beside them (NOTES §48)" if LOAD_MOVED_TO else
             f" ({moved:,} in the file, {same_text:,} of them with the "
             "same text; not\n" + " " * 16 + "loaded: LOAD_MOVED_TO is "
             "False)"))
    print(f"  usage_index   {len(usage):>7,}" + (
              f"   from a scan of {scan['scanned']:,} packages for "
              f"{len(scan['followed']):,} module names;\n" + " " * 26
              + "a count of an earlier scan that it did not find again "
              "is set to 0" if scan else "") if write_usage else
          "  usage_index   not written (--no-usage)")
    if add_scores:
        print(f"  prediction    {len(path_score_map(changes)):>7,}   path "
              "length's scores for the rows above, added or updated\n"
              f"{'':25}under {path_version(SHIPPED_LABEL)}; none deleted "
              "(--path-scores)")
    print("  rule C (NOTES §44): a release the table holds as "
          "analysis_failed stays so when the files\n  give no changes for "
          "it, unless it is named in ml/ingest/accepted_releases.txt. "
          "That\n  needs the table; the load names them.")
    gaps = lacking(changes, releases)
    if gaps:
        print("  rule D (NOTES §44.5): these files are from before 26 Dec "
              "2026: " + ";\n  ".join(gaps) + ".\n  A table that holds what "
              "only newer files give refuses them. That needs the table.")

    if analysed > broke:
        print(f"\n{analysed - broke} of those {analysed} packages produced no "
              f"breaking change at all.\nThey are written anyway: 'analysed, "
              "found nothing' has to be\ndistinguishable from 'never "
              "analysed' (decision 1).")

    print(f"\ndistinct (release, symbol, kind, sub_target): {len(rows):,}")
    if dropped:
        print(f"{dropped:,} row(s) dropped as duplicate keys before insert — "
              "griffe\nreported the same symbol twice for one release with no "
              "sub_target to\ntell them apart. Left to Postgres this is an "
              "error, not an overwrite,\nso it is resolved here and counted. "
              "See breakage_rows().")
    else:
        print("no key collisions — every change survives the insert.")

    priv = int(kept["is_private"].sum()) if len(kept) else 0
    print(f"private rows kept: {priv:,} ({priv / max(len(kept), 1):.1%}) — "
          "stored and hidden, never dropped")
    if len(kept):
        print(f"\nexample detail payload:\n  "
              f"{json.dumps(detail_of(next(kept.itertuples(index=False))))}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Load the pipeline into Postgres.")
    ap.add_argument("--dry-run", action="store_true",
                    help="validate and report, connect to nothing")
    ap.add_argument("--scores", action="store_true",
                    help="also write model_run and prediction")
    ap.add_argument("--allow-missing-sub-target", action="store_true",
                    help="load a knowingly lossy copy before migration 004")
    ap.add_argument("--ranker", choices=RANKERS, default=SHIPPED_RANKER,
                    help="whose scores --scores loads: path, path length "
                         "alone, the ranker that ships (NOTES §36.2); or "
                         "model, the model, kept as the fallback")
    ap.add_argument("--no-usage", action="store_true",
                    help="leave usage_index alone; data/usage.csv need "
                         "not be there")
    ap.add_argument("--path-scores", action="store_true",
                    help="add and update path length's scores for this "
                         "load's rows, from the rows themselves, under "
                         "the model_run row that is there; nothing is "
                         "deleted (NOTES §44)")
    args = ap.parse_args()
    if args.scores and args.path_scores:
        sys.exit("--scores replaces a version's scores whole, from "
                 "data/features.csv; --path-scores adds this load's. "
                 "Give one of the two.")

    if (not CHANGES.exists() and not RELEASES.exists()
            and (DATA / "run.json").exists() and (DATA / "done.txt").exists()):
        # A run that started from the published data and found nothing
        # to analyse: a night on which no release came out.
        print(f"The run in {DATA} analysed no release: nothing to load.")
        return

    # Asked for as it always was unless --no-usage is given: other
    # scripts and tests put their own function in load_frames's place,
    # one that takes nothing (scripts/test_path_ships.py).
    changes, usage, packages = (load_frames(no_usage=True) if args.no_usage
                                else load_frames())
    scan = None if args.no_usage else load_scan()
    releases = load_releases()
    signatures = load_signatures()
    print(f"{len(changes):,} changes   {len(usage):,} used symbols   "
          f"{changes['package'].nunique()} packages\n")
    if packages is not None:
        unlisted = set(changes["package"]) - set(packages["package"])
        if unlisted:
            print(f"note: {len(unlisted)} of {changes['package'].nunique()} "
                  "packages in changes.csv have no row in packages.csv,\n"
                  "most likely because it came from a different ingest run "
                  "(NOTES F32). They are\nwritten from changes.csv instead. "
                  "Until 25 Sep they were dropped, with every\nrow they "
                  "had.\n")

    if args.dry_run:
        dry_run(changes, usage, packages, releases, signatures,
                write_usage=not args.no_usage, add_scores=args.path_scores,
                scan=scan)
        return

    try:
        accepted = get_accepted_releases()
    except ValueError as e:
        sys.exit(str(e))
    score_map = score_everything(args.ranker) if args.scores else None
    metrics = PATH_METRICS if args.ranker == "path" else METRICS
    if args.scores:
        print(f"scores: {args.ranker}, under the model_run row in {metrics}\n")
    if args.path_scores:
        score_map = path_score_map(changes)
        print(f"scores: path length's, for this load's {len(score_map):,} "
              "rows, added and updated\n")
    engine = connect()
    with engine.begin() as conn:
        caps = check_schema(conn, args.allow_missing_sub_target)
        write_all(conn, changes, usage, packages, caps, score_map, releases,
                  metrics=metrics, signatures=signatures, accepted=accepted,
                  write_usage=not args.no_usage, add_scores=args.path_scores,
                  scan=scan)
    print("\ndone. Every write above is idempotent — rerun it any time.")


if __name__ == "__main__":
    main()
