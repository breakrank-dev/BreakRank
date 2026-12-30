"""
Does the loader write what it should to the database, on a RE-load too?

    python scripts/test_db_loader.py

No database, no network, a few seconds. It builds four tiny packages,
runs the real release_plan() and write_all() against a stand-in database
connection that records every SQL statement, and checks both.

WHY THIS FILE EXISTS. Measured on Neon on 25 Sep 2026:

    breakage rows with inherited_by > 0     18     (changes.csv: 647)
    release.analysis_status                 'analysed' on all 2,236 rows

Two loader bugs, both silent. A re-load only updated `detail`, so every
value computed after a row's first load (inherited_by above all) never
reached the database. And releases.csv (NOTES §14) was never loaded, so a
release that changed nothing either read "analysed, 0 changes" or was not
in the database at all, and the site answered "not tracked" for it.

And a third, found the same day: the API's sentences read `old_value`,
`new_value` and `was_deprecated_in` from `detail`, and the loader never
wrote any of them, so those sentences always fell back to "X changed in
this release."

Eight cases:

  1. A package where releases.csv agrees with changes.csv gets every
     status, including the clean newest release that used to be missing.
  2. A package where they DISAGREE gets none of releases.csv's statuses:
     one run's verdict is never stamped onto another run's data, and
     nothing unknown is ever written as analysed_clean.
  3. Statuses the database does not accept (pre_release, dev_release, and
     no_baseline before migration 006) are skipped, not forced.
  4. Without releases.csv, only releases that changed something get a
     status, with the count changes.csv gives.
  5. The SQL itself: a re-load refreshes every column it writes, and the
     release upsert carries the status only when the database has it.
  6. The sentence fields, from the real ingest differ: a changed default's
     two values (even a default that contains " -> "), and the version
     where a deprecation marker was seen.
  7. A package with changes but no row in packages.csv still gets written,
     with all its rows. The first dry run on the real data would have
     written 10,006 of 23,268 breakage rows, because packages.csv listed
     187 of the 314 packages.
  8. A --scores load replaces the version's scores whole: the earlier
     ones are deleted and the new ones written in one transaction. Until
     1 Oct a re-load only overwrote the rows it scored, and on Neon 5,686
     of a version's 27,184 scores were an earlier model's. A run that
     would leave the version with no scores, or under half of them, is
     refused before anything is deleted.

Three more from 12 Oct (NOTES §33.5), on a second fixture:

  9. The rows that are not changes are not written: a version constant
     or a package-metadata string whose value changed (F1, F39), by
     build.py's own two rules; a removed one, or one changed to `unset`,
     is written. A release left with nothing is analysed_clean with 0
     changes, and n_changes counts the rows written, while the agreement
     check against releases.csv still compares the ingest's own counts.
     The dry run says the same.
 10. A release the files cannot establish is written `unknown` where the
     database accepts the value, and its upsert gives up only 'analysed'
     with 0 changes on a row already there; without migration 007 it is
     written with no status, as before, and the load says why.
 11. check_schema reads which statuses the database accepts from its own
     CHECK constraint, and assumes `unknown` only when it names it.

Four more from 26 Dec (NOTES §43), for migrations 008 and 009. What the
new detail keys hold is checked in scripts/test_ingest_fields.py, on rows
from the real differ; here it is what the loader sends:

 13. release.version_from goes with the verdict: sent with every release
     today's files compared, from changes.csv where the release has rows
     and from releases.csv's own column where it is clean, and as NULL
     where the files do not say. A release whose status is an earlier
     run's (rule B) or that was not compared today keeps the value the
     table has. The `unknown` upsert never names the column, and on a
     database without migration 009 no statement does.
 14. The parameter lists are sent after the breakage rows, one per
     release and function, only for a function with a PARAMETER_* row in
     this load, as JSON; a list already there is replaced. The load
     deletes none. Without migration 008, or without signatures.csv,
     none is sent.
 15. check_schema finds the table of 008 and the column of 009 when they
     are there, and says so when they are not.
 16. The dry run counts the lists and the releases that name their
     older version, and says how many of the places in moved_to it
     sends and how many it does not (NOTES §48).

Five more from 26 Dec (NOTES §44), for a run that starts from the
published data and is loaded by a role that may not delete:

 17. Rule C: a release the table holds as analysis_failed, with no rows,
     stays analysis_failed when today's files call it analysed_clean or
     no_baseline, and nothing of the file's finding is written for it,
     unless the reviewed list names it. One that comes with rows, one
     the table holds as anything else, and one the table does not hold
     are written as they come. The load names the ones it kept.
 18. --no-usage: usage_index is not written, and usage.csv need not be
     there. Without the option a missing usage.csv still stops the load.
 19. --path-scores: path length's scores for this load's rows, computed
     from the rows (minus the public depth; a row with no depth as the
     deepest of its release; the first row of a key; no row that is not
     a change), equal to the scores scripts/build_bundle.py gives the
     same rows. They are added and updated under the model_run row that
     is there: no model_run row is written, a score that is the same is
     left alone, and the load has no DELETE in it. Without that row the
     load stops before any score is written.
 20. A run in which nothing broke has a releases.csv and no changes.csv:
     its releases are loaded, with no change among them, and the dry run
     counts them. A run that analysed no release at all is said to have
     nothing to load, and no database is asked.
 21. --scores and --path-scores together are refused.
 22. The command hands all of it to the load: with --no-usage
     --path-scores no usage row is sent, the scores are added, the
     reviewed list kept in the repository is the one rule C reads, and
     a list that cannot be read stops the load before the database is
     asked. Without the two options the load is the one it was.

One more from 27 Dec (NOTES §44.5):

 23. Rule D: files written before the columns of §43 are refused by a
     table that holds what only newer files can have given it: a
     parameter list, a moved parameter's positions, or the version a
     clean release was compared with, when these files would empty it.
     Each of the three is enough. Nothing is sent before the refusal.
     Such files are still loaded, as often as wanted, into a table that
     holds none of the three, and files with the columns are loaded
     without a question.

One more from 30 Dec (NOTES §46):

 24. The counts of a usage scan that says what it followed (usage.json):
     every name in the table that has a count and that the scan did not
     find is set to 0, by an update. The load says how many, and names
     the module names among them that the scan did not follow. A scan
     that is not finished, or was made for another changes.csv, is
     refused before the database is asked. So is a usage.csv that is not
     the file the scan wrote, by its sha256, and a run's counts without a
     usage.json (NOTES §48). Counts from before there were runs have
     none: they are written as before, and nothing else changes.

The same fixture was also loaded into a real Postgres built from the API side's
migrations 001-006, 001-005 and 001-004, first with the old loader
(reproducing both bugs exactly as Neon shows them) and then with this
one; on 12 Oct the second fixture went the same way through 001-007. That
needs a Postgres server, so it is not part of this file.
"""

import contextlib
import hashlib
import io
import json
import pathlib
import re
import shutil
import sys
import tempfile

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import build_bundle as bb  # noqa: E402
import ml.db as db  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name: str, got, want) -> None:
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}")
        print(f"          want {want!r}")
        failures.append(name)


# ------------------------------------------------------------------ fixture

def _row(pkg, vf, vt, sym, when, inherited=0, private=False):
    return {"package": pkg, "package_rank": 1, "version_from": vf,
            "version_to": vt, "symbol": sym, "kind": "OBJECT_REMOVED",
            "sub_target": "", "is_private": private, "in_dunder_all": False,
            "module_depth": sym.count("."),
            "is_top_level": sym.count(".") == 1,
            "released_at": when, "inherited_by": inherited,
            "explanation": f"x.py:3: {sym}: Public object was removed",
            "was_deprecated_before": False}


def changes() -> pd.DataFrame:
    """alpha: releases.csv agrees.  beta: it disagrees.  gamma: it has no
    rows for it.  delta (below): changed nothing, releases.csv only."""
    return pd.DataFrame([
        _row("alpha", "1.0.0", "1.1.0", "alpha.f1", "2026-03-01"),
        _row("alpha", "1.0.0", "1.1.0", "alpha.f2", "2026-03-01"),
        _row("alpha", "1.0.0", "1.1.0", "alpha.core.C.m", "2026-03-01",
             private=True),
        _row("alpha", "1.2.0", "1.3.0", "alpha.base.Mixin.go", "2026-05-01",
             inherited=5),
        _row("alpha", "1.2.0", "1.3.0", "alpha.g", "2026-05-01"),
        _row("beta", "2.0.0", "2.1.0", "beta.a", "2026-04-01"),
        _row("beta", "2.0.0", "2.1.0", "beta.b", "2026-04-01"),
        _row("beta", "2.1.0", "2.2.0", "beta.c", "2026-06-01"),
        _row("gamma", "0.1", "0.2", "gamma.base.B.run", "2026-02-01",
             inherited=3),
    ])


RELEASES_CSV = """package,version,released_at,status,n_changes
alpha,1.4.1.dev1,,dev_release,
alpha,1.5.0rc1,,pre_release,
alpha,1.3.5,,yanked,
alpha,1.0.0,2026-02-01,no_baseline,
alpha,1.1.0,2026-03-01,analysed,3
alpha,1.2.0,2026-04-01,analysed_clean,0
alpha,1.3.0,2026-05-01,analysed,2
alpha,1.4.0,2026-06-01,analysed_clean,0
beta,2.0.0,2026-03-01,no_baseline,
beta,2.1.0,2026-04-01,analysed,2
beta,2.2.0,2026-06-01,analysed,4
delta,3.0.0,2026-01-01,no_baseline,
delta,3.1.0,2026-02-01,analysed_clean,0
delta,3.2.0,2026-03-01,analysed_clean,0
delta,3.2.0,2026-03-01,analysed_clean,0
"""


def releases() -> pd.DataFrame:
    """Through the real load_releases(), duplicate row and all."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-loader-"))
    path = tmp / "releases.csv"
    path.write_text(RELEASES_CSV)
    original = db.RELEASES
    db.RELEASES = path
    try:
        return db.load_releases()
    finally:
        db.RELEASES = original
        shutil.rmtree(tmp, ignore_errors=True)


def by_key(rows: list) -> dict:
    return {(r["package"], r["version"]): r for r in rows}


# -------------------------------------------------------------------- cases

def case_agree(known: dict, unknown: dict, report: dict) -> None:
    print("\n1. WHERE THE FILES AGREE, EVERY STATUS IS LOADED")
    check("alpha is the package the files agree on (and delta, which "
          "changed nothing)", report["agree"], ["alpha", "delta"])
    check("alpha's releases, oldest to newest",
          [(v, known[("alpha", v)]["analysis_status"],
            known[("alpha", v)]["n_changes"])
           for v in ("1.0.0", "1.1.0", "1.2.0", "1.3.0", "1.3.5", "1.4.0")],
          [("1.0.0", "no_baseline", 0), ("1.1.0", "analysed", 3),
           ("1.2.0", "analysed_clean", 0), ("1.3.0", "analysed", 2),
           ("1.3.5", "yanked", 0), ("1.4.0", "analysed_clean", 0)])
    check("the clean NEWEST release is now written, with its date and bump",
          {k: known[("alpha", "1.4.0")][k]
           for k in ("released_at", "bump_type")},
          {"released_at": "2026-06-01", "bump_type": "minor"})
    check("a yanked release is not anyone's predecessor: 1.4.0's bump is "
          "measured from 1.3.0", known[("alpha", "1.4.0")]["bump_type"],
          "minor")
    check("delta, a package that changed nothing, gets its releases "
          "(the duplicate row is collapsed)",
          sorted((v, r["analysis_status"]) for (p, v), r in known.items()
                 if p == "delta"),
          [("3.0.0", "no_baseline"), ("3.1.0", "analysed_clean"),
           ("3.2.0", "analysed_clean")])


def case_disagree(known: dict, unknown: dict, report: dict) -> None:
    print("\n2. WHERE THEY DISAGREE, releases.csv IS NOT USED")
    check("beta is named, with what differs (only in changes, only in "
          "releases, recounted)", report["disagree"], {"beta": (0, 0, 1)})
    check("beta 2.2.0 keeps the count changes.csv gives, not releases.csv's",
          (known[("beta", "2.2.0")]["analysis_status"],
           known[("beta", "2.2.0")]["n_changes"]), ("analysed", 1))
    check("beta 2.0.0 and gamma 0.1 get NO status, not a guessed one",
          sorted(k for k in unknown), [("beta", "2.0.0"), ("gamma", "0.1")])
    check("gamma is listed as having no releases.csv rows at all",
          report["uncovered"], ["gamma"])
    check("nothing whose status is unknown is ever written as analysed_clean",
          [k for k, r in known.items() if r["analysis_status"] ==
           "analysed_clean" and k[0] not in report["agree"]], [])


def case_skipped(chg: pd.DataFrame, rel: pd.DataFrame) -> None:
    print("\n3. STATUSES THE DATABASE DOES NOT ACCEPT ARE SKIPPED")
    known, unknown, report = db.release_plan(chg, rel)
    check("pre_release and dev_release are skipped and counted",
          report["skipped"], {"dev_release": 1, "pre_release": 1})
    no_006 = db.DB_STATUSES - {"no_baseline"}
    known, unknown, report = db.release_plan(chg, rel, no_006)
    statuses = {r["analysis_status"] for r in known}
    # 2, not 3: beta's no_baseline row is never considered at all, because
    # releases.csv disagrees with changes.csv about beta (case 2).
    check("before migration 006, no_baseline is skipped too, never written",
          ("no_baseline" in statuses, report["skipped"].get("no_baseline")),
          (False, 2))


def case_no_releases(chg: pd.DataFrame) -> None:
    print("\n4. WITHOUT releases.csv, ONLY WHAT changes.csv PROVES")
    known, unknown, report = db.release_plan(chg, None)
    check("the releases that changed something are analysed, with counts",
          sorted((r["package"], r["version"], r["n_changes"]) for r in known),
          [("alpha", "1.1.0", 3), ("alpha", "1.3.0", 2), ("beta", "2.1.0", 2),
           ("beta", "2.2.0", 1), ("gamma", "0.2", 1)])
    check("and the report says nothing else is claimed",
          "Nothing else is claimed" in db.describe_plan(known, unknown,
                                                        report), True)


class FakeConn:
    """Records every statement write_all sends, and answers its two
    read-backs with ids for the rows it was given."""

    def __init__(self):
        self.sql, self.pkg, self.rel, self.brk = [], {}, [], []

    def execute(self, stmt, params=None):
        sql = str(stmt)
        self.sql.append(sql)
        if "INSERT INTO package" in sql:
            self.pkg[params["name"]] = len(self.pkg) + 1
            return _Result([(self.pkg[params["name"]],)])
        if "INSERT INTO release" in sql:
            self.rel += params
        if "INSERT INTO breakage" in sql:
            self.brk += params
        if "SELECT r.id, p.name, r.version" in sql:
            names = {i: n for n, i in self.pkg.items()}
            return _Result([(i, names[r["package_id"]], r["version"])
                            for i, r in enumerate(self.rel, 1)])
        return _Result([])


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def scalar(self):
        return self.rows[0][0] if self.rows else None

    def fetchall(self):
        return self.rows


def case_sql(chg: pd.DataFrame, rel: pd.DataFrame) -> None:
    print("\n5. THE SQL: A RE-LOAD REFRESHES EVERY COLUMN IT WRITES")
    caps = {"sub_target": True, "inherited_by": True, "positive_rate": True,
            "analysis_status": True, "statuses": set(db.DB_STATUSES)}
    usage = pd.DataFrame({"symbol": ["alpha.f1"], "user_count": [4]})
    conn = FakeConn()
    with contextlib.redirect_stdout(io.StringIO()):
        db.write_all(conn, chg, usage, None, caps, None, rel)
    brk = next(s for s in conn.sql if "INSERT INTO breakage" in s)
    update = brk.split("DO UPDATE", 1)[1]
    check("on conflict, a breakage row refreshes every non-key column",
          sorted(c for c in ("inherited_by", "is_private", "module_depth",
                             "is_top_level", "in_dunder_all", "detail")
                 if f"{c} = EXCLUDED.{c}" in update),
          ["detail", "in_dunder_all", "inherited_by", "is_private",
           "is_top_level", "module_depth"])
    check("and never rewrites the key it matched on",
          [c for c in ("release_id", "symbol_path", "kind", "sub_target")
           if f"{c} = EXCLUDED.{c}" in update], [])
    rels = [s for s in conn.sql if "INSERT INTO release" in s]
    check("releases with a known status carry it outright; the rest go "
          "through the `unknown` upsert (case 10)",
          [("analysis_status = EXCLUDED.analysis_status" in s,
            "analysis_status = CASE" in s) for s in rels],
          [(True, False), (False, True)])

    caps_old = {**caps, "analysis_status": False, "inherited_by": False}
    conn = FakeConn()
    with contextlib.redirect_stdout(io.StringIO()):
        db.write_all(conn, chg, usage, None, caps_old, None, rel)
    brk = next(s for s in conn.sql if "INSERT INTO breakage" in s)
    check("before migration 005 neither column is named at all",
          ("inherited_by" in brk,
           any("analysis_status" in s for s in conn.sql)), (False, False))


OLD_SRC = '''\
def f(a, b=1, sep=", "):
    pass


def old_api():
    """The old entry point.

    .. deprecated:: 1.0
       Use f instead.
    """
'''

NEW_SRC = '''\
def f(a, b=2, sep=" -> "):
    pass
'''


def case_detail() -> None:
    print("\n6. THE SENTENCE FIELDS THE API READS ARE WRITTEN")
    # Through the REAL ingest differ, so this is pinned to the text griffe
    # actually writes, not to a copy of it typed into a test.
    from ml.ingest.api_extract import diff_series

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-detail-"))
    try:
        for label, src in (("v0", OLD_SRC), ("v1", NEW_SRC)):
            (tmp / label / "pkg").mkdir(parents=True)
            (tmp / label / "pkg" / "__init__.py").write_text(src)
        rows = []
        for vf, vt, found in diff_series(
                "pkg", [("1.0", tmp / "v0"), ("1.1", tmp / "v1")], ["pkg"]):
            if isinstance(found, Exception):
                raise found
            rows += [{**r, "version_from": vf, "version_to": vt}
                     for r in found]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    detail = {(r.symbol, r.sub_target): db.detail_of(r)
              for r in pd.DataFrame(rows).fillna("").itertuples(index=False)}

    got = detail.get(("pkg.f", "b"), {})
    check("a changed default carries old_value and new_value",
          (got.get("old_value"), got.get("new_value")), ("1", "2"))
    got = detail.get(("pkg.f", "sep"), {})
    check("even when the default itself contains ' -> '",
          (got.get("old_value"), got.get("new_value")), ("', '", "' -> '"))
    got = detail.get(("pkg.old_api", ""), {})
    check("a removal the maintainer had marked deprecated says where",
          (got.get("deprecated_before"), got.get("was_deprecated_in")),
          (True, "1.0"))
    check("a removal carries no default values",
          "old_value" in got, False)

    text_false = pd.DataFrame([{**rows[0], "was_deprecated_before": "False"}])
    check('a CSV cell reading "False" is not a deprecation',
          "was_deprecated_in" in db.detail_of(
              next(text_false.itertuples(index=False))), False)
    check("an unsplittable message claims nothing (no guessed values)",
          db.default_change(
              "f(x): Parameter default was changed: a -> b -> c"), None)


def case_unlisted(chg: pd.DataFrame, rel: pd.DataFrame) -> None:
    print("\n7. A PACKAGE MISSING FROM packages.csv STILL GETS ITS ROWS")
    # The real shape on 25 Sep: packages.csv from one ingest run (here it
    # lists alpha and delta), changes.csv from two (beta and gamma have
    # changes but no packages.csv row).
    listed = pd.DataFrame({"package": ["alpha", "delta", "alpha"],
                           "download_rank": [1, 4, 1],
                           "github_repo": ["o/alpha", None, "o/alpha"]})
    rows = db.package_rows(chg, listed)
    check("every package with a change gets a row, listed or not",
          sorted(r["name"] for r in rows), ["alpha", "beta", "delta", "gamma"])
    check("a listed package keeps its packages.csv metadata",
          next(r for r in rows if r["name"] == "alpha")["github_repo"],
          "o/alpha")
    caps = {"sub_target": True, "inherited_by": True, "positive_rate": True,
            "analysis_status": True, "statuses": set(db.DB_STATUSES)}
    usage = pd.DataFrame({"symbol": ["alpha.f1"], "user_count": [4]})
    conn = FakeConn()
    with contextlib.redirect_stdout(io.StringIO()):
        db.write_all(conn, chg, usage, listed, caps, None, rel)
    check("and every one of its changes is sent to the database",
          len(conn.brk), len(chg))


class ScoringConn(FakeConn):
    """FakeConn that also reads the breakage ids back, of the releases it
    is asked for, says how many scores the version already holds and how
    many rows the table has, and records what each DELETE was for."""

    def __init__(self, held: int):
        super().__init__()
        self.held, self.deleted, self.of = held, [], []

    def execute(self, stmt, params=None):
        sql = str(stmt)
        if "SELECT count(*) FROM prediction" in sql:
            self.sql.append(sql)
            return _Result([(self.held,)])
        if sql == "SELECT count(*) FROM breakage":
            self.sql.append(sql)
            return _Result([(4321,)])
        if "DELETE FROM prediction" in sql:
            self.sql.append(sql)
            self.deleted.append(params["v"])
            return _Result([])
        if "SELECT b.id, r.package_id" in sql:
            self.sql.append(sql)
            names = {i: n for n, i in self.pkg.items()}
            rel = {i: (r["package_id"], r["version"])
                   for i, r in enumerate(self.rel, 1)}
            asked = params["loaded"] if "= ANY(:loaded)" in sql else rel
            self.of = [(names[rel[i][0]], rel[i][1]) for i in asked]
            return _Result([(bid, rel[b["release_id"]][0],
                             names[rel[b["release_id"]][0]],
                             rel[b["release_id"]][1], b["symbol_path"],
                             b["kind"], b.get("sub_target", ""))
                            for bid, b in enumerate(self.brk, 1)
                            if b["release_id"] in asked])
        return super().execute(stmt, params)


def case_scores(chg: pd.DataFrame, rel: pd.DataFrame) -> None:
    print("\n8. A LOAD REPLACES THE VERSION'S SCORES, WHOLE")
    # Measured on Neon on 1 Oct: after a re-load, lambdarank-label_alias
    # held 27,184 scores, 5,686 of them an earlier model's, on rows the
    # new one does not score (the version strings among them).
    caps = {"sub_target": True, "inherited_by": True, "positive_rate": True,
            "analysis_status": True, "statuses": set(db.DB_STATUSES)}
    usage = pd.DataFrame({"symbol": ["alpha.f1"], "user_count": [4]})
    scores = {(r.package, r.version_to, r.symbol, r.kind, ""): 0.5
              for r in chg.itertuples()}
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-scores-"))
    metrics = tmp / "metrics.json"
    metrics.write_text('{"version": "lambdarank-test", "pr_auc": 0.2, '
                       '"precision_at_10": 0.1, "ndcg_at_20": 0.3, '
                       '"positive_rate": 0.05, "notes": "x"}')
    original = db.METRICS
    db.METRICS = metrics

    def load(held: int, score_map: dict):
        conn, out, code = ScoringConn(held), io.StringIO(), None
        try:
            with contextlib.redirect_stdout(out):
                db.write_all(conn, chg, usage, None, caps, score_map, rel)
        except SystemExit as e:
            code = str(e.code)
        order = [("DELETE FROM prediction" in q, "INSERT INTO prediction" in q)
                 for q in conn.sql]
        first = (next((i for i, (d, _) in enumerate(order) if d), None),
                 next((i for i, (_, w) in enumerate(order) if w), None))
        return conn, out.getvalue(), code, first

    try:
        conn, out, code, (dele, ins) = load(12, scores)
        check("the version's earlier scores are deleted, then this run's "
              "written: one transaction, never a mix",
              (code, conn.deleted, dele is not None and ins is not None
               and dele < ins), (None, ["lambdarank-test"], True))
        check("and the load says how many it replaced",
              "replacing 12 from earlier loads" in out, True)
        with_rows = [("alpha", "1.1.0"), ("alpha", "1.3.0"),
                     ("beta", "2.1.0"), ("beta", "2.2.0"), ("gamma", "0.2")]
        check("the ids come back of the five releases with rows in this "
              "load and of no other, and how many rows the table has is "
              "asked as a number",
              (sorted(conn.of), "9 sent, 4,321 in table" in out),
              (with_rows, True))
        extra = {("alpha", "1.2.0", "alpha.x", "OBJECT_REMOVED", ""): 0.5,
                 ("nobody", "0.0", "x", "OBJECT_REMOVED", ""): 0.5}
        conn, out, code, _ = load(0, {**scores, **extra})
        check("without scores too: a load says when two changes had one "
              "key, and needs the ids for that",
              sorted(load(0, None)[0].of), with_rows)
        check("and of a release that this load only has a score for; a "
              "release the table does not have is not asked for",
              (sorted(conn.of), code),
              (sorted([*with_rows, ("alpha", "1.2.0")]), None))
        conn, out, code, (dele, ins) = load(19, scores)
        check("under half the scores the version holds: refused, before "
              "any delete or write",
              (code is not None and "under half" in code, conn.deleted,
               ins), (True, [], None))
        nothing = {("nobody", "0.0", "x", "OBJECT_REMOVED", ""): 0.5}
        conn, out, code, (dele, ins) = load(0, nothing)
        check("no score matching any row: refused, the version left as it "
              "was", (code is not None and "with none" in code,
                      conn.deleted, ins), (True, [], None))
    finally:
        db.METRICS = original
        shutil.rmtree(tmp, ignore_errors=True)


# ------------------------------------------- the second fixture (12 Oct)

def _attr(pkg, vf, vt, sym, old, new, when, kind="ATTRIBUTE_CHANGED_VALUE",
          title=None):
    """A changed attribute, with griffe's explanation as the ingest writes
    it: the file and line, the object's path inside its module (its bare
    name for a module-level attribute, Class.name for a class's), and the
    sentence. build.py's rules read the explanation, so the fixture has to
    carry the real shape of it."""
    title = title or sym.rsplit(".", 1)[-1]
    msg = {"ATTRIBUTE_CHANGED_VALUE":
           f"Attribute value was changed: {old} -> {new}",
           "OBJECT_REMOVED": "Public object was removed"}[kind]
    row = _row(pkg, vf, vt, sym, when)
    row.update(kind=kind, explanation=f"x/y.py:7: {title}: {msg}")
    return row


def changes_versions() -> pd.DataFrame:
    """epsilon: 1.0.0 -> 1.1.0 changed only its version string; 1.1.0 ->
    1.2.0 changed the version string twice over (`__version__` and
    `_version.version`), a copyright line, and removed a function; 1.2.0
    -> 1.3.0 removed __version__, set a module's `version` to unset and
    changed a class's VERSION, three changes that stay, the last reported
    twice under one database key as griffe does now and then (§8). zeta:
    one release whose only two rows are a version string and an author
    line."""
    return pd.DataFrame([
        _attr("epsilon", "1.0.0", "1.1.0", "epsilon.__version__",
              "'1.0.0'", "'1.1.0'", "2026-03-01"),
        _attr("epsilon", "1.1.0", "1.2.0", "epsilon.__version__",
              "'1.1.0'", "'1.2.0'", "2026-04-01"),
        _attr("epsilon", "1.1.0", "1.2.0", "epsilon._version.version",
              "'1.1.0'", "'1.2.0'", "2026-04-01"),
        _attr("epsilon", "1.1.0", "1.2.0", "epsilon.__about__.__copyright__",
              "'2025'", "'2026'", "2026-04-01"),
        _row("epsilon", "1.1.0", "1.2.0", "epsilon.core.run", "2026-04-01"),
        _attr("epsilon", "1.2.0", "1.3.0", "epsilon.__version__", "", "",
              "2026-05-01", kind="OBJECT_REMOVED"),
        _attr("epsilon", "1.2.0", "1.3.0", "epsilon._version.version",
              "'1.2.0'", "unset", "2026-05-01"),
        _attr("epsilon", "1.2.0", "1.3.0", "epsilon.core.Config.VERSION",
              "1", "2", "2026-05-01", title="Config.VERSION"),
        _attr("epsilon", "1.2.0", "1.3.0", "epsilon.core.Config.VERSION",
              "'a'", "'b'", "2026-05-01", title="Config.VERSION"),
        _attr("zeta", "0.9", "1.0", "zeta.__version__", "'0.9'", "'1.0'",
              "2026-06-01"),
        _attr("zeta", "0.9", "1.0", "zeta.__author__", "'A'", "'B'",
              "2026-06-01"),
    ])


RELEASES_VERSIONS_CSV = """package,version,released_at,status,n_changes
epsilon,1.0.0,2026-02-01,no_baseline,
epsilon,1.1.0,2026-03-01,analysed,1
epsilon,1.2.0,2026-04-01,analysed,4
epsilon,1.3.0,2026-05-01,analysed,4
epsilon,1.4.0,2026-06-01,analysed_clean,0
"""


def releases_versions() -> pd.DataFrame:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-loader-"))
    path = tmp / "releases.csv"
    path.write_text(RELEASES_VERSIONS_CSV)
    original = db.RELEASES
    db.RELEASES = path
    try:
        return db.load_releases()
    finally:
        db.RELEASES = original
        shutil.rmtree(tmp, ignore_errors=True)


CAPS_007 = {"sub_target": True, "inherited_by": True, "positive_rate": True,
            "analysis_status": True, "statuses": set(db.DB_STATUSES)}
CAPS_006 = {**CAPS_007, "statuses": set(db.DB_STATUSES) - {db.UNKNOWN}}


def _load(conn, chg, rel, caps, packages=None):
    usage = pd.DataFrame({"symbol": ["epsilon.core.run"], "user_count": [4]})
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        db.write_all(conn, chg, usage, packages, caps, None, rel)
    return out.getvalue()


def case_not_changes() -> None:
    print("\n9. THE ROWS THAT ARE NOT CHANGES ARE NOT WRITTEN; A RELEASE LEFT "
          "WITH NOTHING IS CLEAN")
    chg, rel = changes_versions(), releases_versions()
    check("build.py's two rules mark the four changed values and nothing "
          "else (the removal, the `unset` and the class's stay changes)",
          [r.symbol for r, m in zip(chg.itertuples(), db.not_a_change(chg))
           if m and r.package == "epsilon"],
          ["epsilon.__version__", "epsilon.__version__",
           "epsilon._version.version", "epsilon.__about__.__copyright__"])

    known, unknown, report = db.release_plan(chg, rel)
    known = by_key(known)
    check("a release whose only row was its version string is "
          "analysed_clean with 0 changes",
          (known[("epsilon", "1.1.0")]["analysis_status"],
           known[("epsilon", "1.1.0")]["n_changes"]), ("analysed_clean", 0))
    check("a release with a real change beside them is analysed, and "
          "n_changes counts the rows written",
          (known[("epsilon", "1.2.0")]["analysis_status"],
           known[("epsilon", "1.2.0")]["n_changes"]), ("analysed", 1))
    check("a removed __version__, a `version` changed to unset and a class's "
          "VERSION are changes: analysed, 3, counted once per database key "
          "(the second Config.VERSION row is dropped before insert)",
          (known[("epsilon", "1.3.0")]["analysis_status"],
           known[("epsilon", "1.3.0")]["n_changes"]), ("analysed", 3))
    check("the agreement check compares the ingest's own counts (1, 4, 4), "
          "so releases.csv's statuses are still used",
          (report["agree"], report["disagree"],
           known.get(("epsilon", "1.0.0"), {}).get("analysis_status"),
           known.get(("epsilon", "1.4.0"), {}).get("analysis_status")),
          (["epsilon"], {}, "no_baseline", "analysed_clean"))
    known_none, _, _ = db.release_plan(chg, None)
    check("without releases.csv the same: clean, not `analysed` with a count "
          "of rows the table will not hold",
          sorted((r["version"], r["analysis_status"], r["n_changes"])
                 for r in known_none if r["package"] == "epsilon"),
          [("1.1.0", "analysed_clean", 0), ("1.2.0", "analysed", 1),
           ("1.3.0", "analysed", 3)])
    check("zeta 1.0, a version string and an author line, is clean too",
          [(r["analysis_status"], r["n_changes"]) for r in known_none
           if r["package"] == "zeta"], [("analysed_clean", 0)])

    conn = FakeConn()
    out = _load(conn, chg, rel, CAPS_007)
    sent = sorted((b["symbol_path"], b["kind"]) for b in conn.brk)
    check("the load sends the four changes, once each, and none of the six "
          "others",
          sent, [("epsilon.__version__", "OBJECT_REMOVED"),
                 ("epsilon._version.version", "ATTRIBUTE_CHANGED_VALUE"),
                 ("epsilon.core.Config.VERSION", "ATTRIBUTE_CHANGED_VALUE"),
                 ("epsilon.core.run", "OBJECT_REMOVED")])
    check("and says how many it did not write",
          bool(re.search(r"not written\s+6\s+version strings and package "
                         r"metadata \(F1, F39\)", out)), True)
    check("and that a release left with nothing is clean; not on a database "
          "without the status column",
          ("left with nothing is analysed_clean" in out,
           "left with nothing is analysed_clean" in
           _load(FakeConn(), chg, rel,
                 {**CAPS_007, "analysis_status": False})),
          (True, False))
    check("the release rows it sends carry the written counts",
          sorted((r["version"], r["analysis_status"], r["n_changes"])
                 for r in conn.rel if r["package"] == "epsilon"
                 and r["version"] in ("1.1.0", "1.2.0")),
          [("1.1.0", "analysed_clean", 0), ("1.2.0", "analysed", 1)])

    out = io.StringIO()
    usage = pd.DataFrame({"symbol": ["epsilon.core.run"], "user_count": [4]})
    with contextlib.redirect_stdout(out):
        db.dry_run(chg, usage, None, rel)
    text = out.getvalue()
    check("the dry run counts the same rows by rule, and the releases left "
          "with nothing",
          ("4 version-string rows (F1) and 2 package-metadata" in text,
           "2 release(s) with" in text,
           bool(re.search(r"breakage\s+4\s", text))), (True, True, True))
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            db.dry_run(chg[db.not_a_change(chg)], usage, None, None)
        crashed = None
    except Exception as e:  # noqa: BLE001 - a crash here is the finding
        crashed = repr(e)
    check("a file of nothing but version strings previews without crashing: "
          "every release clean, no row to show",
          (crashed, "statuses written: analysed_clean 3" in out.getvalue(),
           bool(re.search(r"breakage\s+0\s", out.getvalue()))),
          (None, True, True))


def case_unknown() -> None:
    print("\n10. A RELEASE THE FILES CANNOT ESTABLISH IS WRITTEN `unknown`, "
          "WHERE THE DATABASE ACCEPTS IT")
    chg, rel = changes(), releases()
    conn = FakeConn()
    out = _load(conn, chg, rel, CAPS_007)
    unknown_rows = [r for r in conn.rel if (r["package"], r["version"]) in
                    {("beta", "2.0.0"), ("gamma", "0.1")}]
    check("beta 2.0.0 and gamma 0.1 are sent as unknown with 0 changes",
          sorted((r["package"], r["analysis_status"], r["n_changes"])
                 for r in unknown_rows),
          [("beta", "unknown", 0), ("gamma", "unknown", 0)])
    rels = [s for s in conn.sql if "INSERT INTO release" in s]
    case = next((s for s in rels if "analysis_status = CASE" in s), "")
    check("their upsert replaces only 'analysed' with 0 changes, and keeps "
          "any other status the row has",
          ("WHEN release.analysis_status = 'analysed' AND release.n_changes "
           "= 0" in case, "THEN EXCLUDED.analysis_status" in case,
           "ELSE release.analysis_status END" in case,
           "n_changes = EXCLUDED.n_changes" in case),
          (True, True, True, False))
    check("the known releases' upsert still sets the status outright",
          sum("analysis_status = EXCLUDED.analysis_status" in s
              and "CASE" not in s for s in rels), 1)
    check("the load says so, and counts what the old default left behind",
          ("written as unknown, the files establish no status for them: 2"
           in out, "releases still reading 'analysed' with 0 changes: 0"
           in out), (True, True))

    conn = FakeConn()
    out = _load(conn, chg, rel, CAPS_006)
    unknown_rows = [r for r in conn.rel if (r["package"], r["version"]) in
                    {("beta", "2.0.0"), ("gamma", "0.1")}]
    check("without migration 007 they are sent with no status, as before",
          (sorted(set(k for r in unknown_rows for k in r) &
                  {"analysis_status", "n_changes"}),
           any("CASE" in s for s in conn.sql)), ([], False))
    check("and the load says why",
          "does not accept 'unknown': migration 007 is not applied" in out,
          True)
    caps_005 = {**CAPS_007, "analysis_status": False}
    conn = FakeConn()
    out = _load(conn, chg, rel, caps_005)
    check("without migration 005 no status is named at all, and nothing is "
          "counted", (any("analysis_status" in s for s in conn.sql),
                      "still reading" in out), (False, False))


class SchemaConn:
    """Answers check_schema's two questions: which columns exist, and what
    the release table's CHECK constraint says."""

    def __init__(self, constraint):
        self.constraint = constraint

    def execute(self, stmt, params=None):
        sql = str(stmt)
        if "information_schema.columns" in sql:
            cols = [("package", "name"), ("release", "analysis_status"),
                    ("release", "n_changes"), ("breakage", "sub_target"),
                    ("breakage", "inherited_by"), ("breakage", "detail"),
                    ("usage_index", "symbol_path"),
                    ("model_run", "positive_rate"), ("prediction", "score")]
            return _Result(cols)
        if "pg_get_constraintdef" in sql:
            return _Result([(self.constraint,)] if self.constraint else [])
        return _Result([])


def case_check_schema() -> None:
    print("\n11. WHICH STATUSES THE DATABASE ACCEPTS IS READ FROM ITS CHECK")
    c007 = ("CHECK ((analysis_status = ANY (ARRAY['analysed'::text, "
            "'analysed_clean'::text, 'analysis_failed'::text, "
            "'no_source'::text, 'yanked'::text, 'no_baseline'::text, "
            "'unknown'::text])))")
    c006 = c007.replace(", 'unknown'::text", "")

    def caps(constraint):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            got = db.check_schema(SchemaConn(constraint), False)
        return got["statuses"], out.getvalue()

    got, out = caps(c007)
    check("after 007 the constraint names unknown, so the loader may write it",
          (db.UNKNOWN in got, "007" in out), (True, False))
    got, out = caps(c006)
    check("before 007 it does not, and the loader says so",
          (db.UNKNOWN in got, "migration 007 is\n        not applied" in out),
          (False, True))
    got, out = caps(None)
    check("with no constraint to read, unknown is not assumed",
          (db.UNKNOWN in got, got == db.DB_STATUSES - {db.UNKNOWN}),
          (False, True))


class StateConn(FakeConn):
    """A FakeConn whose release table already holds something: answers
    table_state's query with the (name, version, status, n_changes, rows)
    it was given."""

    def __init__(self, state):
        super().__init__()
        self.state = state

    def execute(self, stmt, params=None):
        if "SELECT p.name, r.version, r.analysis_status" in str(stmt):
            self.sql.append(str(stmt))
            return _Result(self.state)
        return super().execute(stmt, params)


def case_verdicts() -> None:
    print("\n12. WHICH VERDICT WINS (§33.9, RULE B): A NOT-COMPARED STATUS "
          "DOES NOT REPLACE A COMPARED ONE")
    row = {"package": "p", "released_at": None, "bump_type": None}
    known = [{**row, "version": v, "analysis_status": s, "n_changes": n}
             for v, s, n in [("1.0", "no_baseline", 0),
                             ("1.1", "no_baseline", 0),
                             ("1.2", "analysis_failed", 0),
                             ("1.3", "no_source", 0),
                             ("1.4", "no_baseline", 0),
                             ("1.5", "no_baseline", 0),
                             ("1.6", "yanked", 0),
                             ("1.7", "analysed_clean", 0),
                             ("1.8", "analysed", 2),
                             ("1.9", "no_source", 0),
                             ("2.0", "no_baseline", 0),
                             ("2.1", "analysed_clean", 0)]]
    state = {("p", "1.0"): ("analysed_clean", 0, 0),
             ("p", "1.1"): ("no_baseline", 0, 3),
             ("p", "1.2"): ("analysed", 5, 5),
             ("p", "1.3"): ("unknown", 0, 2),
             ("p", "1.4"): ("analysed", 0, 0),
             ("p", "1.6"): ("analysed_clean", 0, 0),
             ("p", "1.7"): ("analysed", 4, 4),
             ("p", "1.8"): ("no_baseline", 0, 0),
             ("p", "1.9"): ("analysed_clean", 2, 0),
             ("p", "2.0"): ("analysed_clean", 0, 2),
             ("p", "2.1"): ("analysed_clean", 0, 1)}
    out, shielded, clean_rows = db.shield_verdicts(known, state)
    check("the table's analysed_clean stays; rows in the table, under "
          "whatever status, make it `analysed` with their count",
          [(r["version"], r["analysis_status"], r["n_changes"])
           for r in out[:4]],
          [("1.0", "analysed_clean", 0), ("1.1", "analysed", 3),
           ("1.2", "analysed", 5), ("1.3", "analysed", 2)])
    check("the old default (`analysed`, 0, no rows), a release not in the "
          "table, yanked, and today's own verdicts are written as they come",
          [(r["version"], r["analysis_status"], r["n_changes"])
           for r in out[4:]],
          [("1.4", "no_baseline", 0), ("1.5", "no_baseline", 0),
           ("1.6", "yanked", 0), ("1.7", "analysed_clean", 0),
           ("1.8", "analysed", 2), ("1.9", "analysed_clean", 2),
           ("2.0", "analysed_clean", 0), ("2.1", "analysed_clean", 0)])
    by_ver = {r["version"]: r for r in out}
    check("a kept analysed_clean keeps its count as it stands, even a stale "
          "one (the repair step's to fix, §33.7 rule 1), not the rows",
          (by_ver["1.9"]["analysis_status"], by_ver["1.9"]["n_changes"]),
          ("analysed_clean", 2))
    check("the table's analysed_clean stands over its rows too: a §33.7 rule "
          "3 hold stays one, not `analysed` with the rows' count (the "
          "review's finding, pinned)",
          (by_ver["2.0"]["analysis_status"], by_ver["2.0"]["n_changes"]),
          ("analysed_clean", 0))
    check("the ones kept are reported with what the file said, what was "
          "written and the rows",
          shielded, [("p", "1.0", "no_baseline", "analysed_clean", 0, 0),
                     ("p", "1.1", "no_baseline", "analysed", 3, 3),
                     ("p", "1.2", "analysis_failed", "analysed", 5, 5),
                     ("p", "1.3", "no_source", "analysed", 2, 2),
                     ("p", "1.9", "no_source", "analysed_clean", 2, 0),
                     ("p", "2.0", "no_baseline", "analysed_clean", 0, 2)])
    check("today's analysed_clean over rows is reported as db_prune's, "
          "whatever the table's status reads (2.1 is Neon's two rule A "
          "holds' shape); the table's analysed_clean over a not-compared "
          "status is not (it is not today's)",
          clean_rows, [("p", "1.7", 4), ("p", "2.1", 1)])
    check("the plan's own rows are not changed in place",
          [r["analysis_status"] for r in known[:2]],
          ["no_baseline", "no_baseline"])
    check("nothing known, nothing to shield",
          db.shield_verdicts([], state), ([], [], []))
    check("the two sets are what §33.9 says, and yanked is in neither",
          (db.COMPARED, db.NOT_COMPARED,
           "yanked" in db.COMPARED | db.NOT_COMPARED),
          ({"analysed", "analysed_clean"},
           {"no_baseline", "analysis_failed", "no_source"}, False))

    chg, rel = changes(), releases()
    # delta is in releases.csv only, so packages.csv has to list it for
    # its releases to be written at all (case 7)
    listed = pd.DataFrame({"package": ["alpha", "delta"],
                           "download_rank": [1, 4],
                           "github_repo": [None, None]})
    conn = StateConn([("alpha", "1.0.0", "analysed", 2, 2),
                      ("delta", "3.0.0", "analysed_clean", 0, 0),
                      ("alpha", "1.3.5", "analysed_clean", 0, 0),
                      ("alpha", "1.2.0", "analysed", 4, 4)])
    out = _load(conn, chg, rel, CAPS_007, listed)
    sent = {(r["package"], r["version"]): (r["analysis_status"],
                                           r["n_changes"]) for r in conn.rel}
    check("through the load: alpha 1.0.0 (no_baseline in the file, 2 rows) "
          "goes in analysed with 2, delta 3.0.0 keeps analysed_clean, alpha "
          "1.3.5 is yanked as the file says, alpha 1.2.0 is today's clean",
          (sent[("alpha", "1.0.0")], sent[("delta", "3.0.0")],
           sent[("alpha", "1.3.5")], sent[("alpha", "1.2.0")]),
          (("analysed", 2), ("analysed_clean", 0), ("yanked", 0),
           ("analysed_clean", 0)))
    asked = [i for i, s in enumerate(conn.sql)
             if "SELECT p.name, r.version, r.analysis_status" in s]
    first = next(i for i, s in enumerate(conn.sql)
                 if "INSERT INTO release" in s)
    check("the table is read once, after the packages and before the "
          "release upsert",
          (len(asked), asked[0] + 1 == first), (1, True))
    check("and the load says what it kept, by name, and what db_prune has "
          "to remove",
          ("earlier run's verdict: 2" in out,
           "alpha 1.0.0: no_baseline in the file; written analysed, "
           "n_changes 2 (2 row(s) in the table)" in out,
           "delta 3.0.0: no_baseline in the file; written analysed_clean, "
           "n_changes 0 (0 row(s) in the table)" in out,
           "analysed_clean today with rows still in the table: 1   (an "
           "earlier run's rows, db_prune's to remove; its dry run classes "
           "them, rule A)" in out, "alpha 1.2.0: 4 row(s)" in out),
          (True, True, True, True, True))
    conn = StateConn([("alpha", "1.0.0", "analysed", 2, 2)])
    out = _load(conn, chg, rel, {**CAPS_007, "analysis_status": False},
                listed)
    check("without the status column (before 005) the table is not asked "
          "and nothing is said",
          (any("r.analysis_status" in s for s in conn.sql), "rule B" in out),
          (False, False))
    out = io.StringIO()
    usage = pd.DataFrame({"symbol": ["alpha.f1"], "user_count": [4]})
    with contextlib.redirect_stdout(out):
        db.dry_run(chg, usage, listed, rel)
    check("the dry run states the rule over the not-compared releases of "
          "the plan (alpha 1.0.0, delta 3.0.0) and leaves the names to the "
          "load", "rule B (NOTES §33.9): of the 2 release(s) above that "
          "releases.csv calls not compared" in out.getvalue(), True)


CAPS_009 = {**CAPS_007, "signatures": True, "version_from": True}

# The version each compared release of RELEASES_CSV was compared with, as
# a run now writes it into the file's sixth column (NOTES §43).
COMPARED_WITH = {("alpha", "1.1.0"): "1.0.0", ("alpha", "1.2.0"): "1.1.0",
                 ("alpha", "1.3.0"): "1.2.0", ("alpha", "1.4.0"): "1.3.0",
                 ("beta", "2.1.0"): "2.0.0", ("beta", "2.2.0"): "2.1.0",
                 ("delta", "3.1.0"): "3.0.0", ("delta", "3.2.0"): "3.1.0"}


def releases_with_from() -> pd.DataFrame:
    rel = releases().copy()
    rel["version_from"] = [COMPARED_WITH.get((p, v)) for p, v
                           in zip(rel["package"], rel["version"])]
    return rel


def flat(sql: str) -> str:
    return " ".join(sql.split())


def case_version_from() -> None:
    print("\n13. release.version_from GOES WITH THE VERDICT (MIGRATION 009)")
    chg = changes()
    listed = pd.DataFrame({"package": ["alpha", "delta"],
                           "download_rank": [1, 4],
                           "github_repo": [None, None]})
    # The table already holds a verdict for two releases today's file
    # calls no_baseline: rule B keeps both.
    state = [("alpha", "1.0.0", "analysed", 2, 2),
             ("delta", "3.0.0", "analysed_clean", 0, 0)]

    def sent(conn):
        return {(r["package"], r["version"]):
                (r["analysis_status"], r.get("version_from"),
                 r.get("write_from")) for r in conn.rel}

    conn = StateConn(state)
    out = _load(conn, chg, releases_with_from(), CAPS_009, listed)
    check("every release compared today is sent with the version it was "
          "compared with, from changes.csv (alpha 1.1.0, 1.3.0, beta, "
          "gamma) or from releases.csv (the clean ones); one whose verdict "
          "is an earlier run's, a yanked one and the two the files cannot "
          "establish are sent with none and are not to be overwritten",
          sent(conn),
          {("alpha", "1.0.0"): ("analysed", None, False),
           ("alpha", "1.1.0"): ("analysed", "1.0.0", True),
           ("alpha", "1.2.0"): ("analysed_clean", "1.1.0", True),
           ("alpha", "1.3.0"): ("analysed", "1.2.0", True),
           ("alpha", "1.3.5"): ("yanked", None, False),
           ("alpha", "1.4.0"): ("analysed_clean", "1.3.0", True),
           ("beta", "2.0.0"): ("unknown", None, None),
           ("beta", "2.1.0"): ("analysed", "2.0.0", True),
           ("beta", "2.2.0"): ("analysed", "2.1.0", True),
           ("delta", "3.0.0"): ("analysed_clean", None, False),
           ("delta", "3.1.0"): ("analysed_clean", "3.0.0", True),
           ("delta", "3.2.0"): ("analysed_clean", "3.1.0", True),
           ("gamma", "0.1"): ("unknown", None, None),
           ("gamma", "0.2"): ("analysed", "0.1", True)})
    rels = [flat(q) for q in conn.sql if "INSERT INTO release" in q]
    check("the upsert of the known releases names the column, and on a "
          "row already there writes it only where it was told to",
          ("INSERT INTO release (package_id, version, released_at, "
           "bump_type, analysis_status, n_changes, version_from) VALUES "
           "(:package_id, :version, :released_at, :bump_type, "
           ":analysis_status, :n_changes, :version_from)" in rels[0],
           "version_from = CASE WHEN CAST(:write_from AS boolean) THEN "
           "EXCLUDED.version_from ELSE release.version_from END" in rels[0]),
          (True, True))
    check("the upsert of the releases the files cannot establish never "
          "names it: a value an earlier load wrote stays",
          (len(rels), "version_from" in rels[1]), (2, False))
    check("and the load says how many it wrote",
          "version_from        9   of the 9 release(s) compared today"
          in out, True)

    conn = StateConn(state)
    out = _load(conn, chg, releases(), CAPS_009, listed)
    check("a releases.csv from before the column: the clean releases are "
          "sent with none, to be written as NULL, and the load counts them",
          ({key: got[1:] for key, got in sent(conn).items()
            if got[0] == "analysed_clean"},
           "version_from        5   of the 9 release(s) compared today"
           in out, "the other 4 with none" in out),
          ({("alpha", "1.2.0"): (None, True),
            ("alpha", "1.4.0"): (None, True),
            ("delta", "3.0.0"): (None, False),
            ("delta", "3.1.0"): (None, True),
            ("delta", "3.2.0"): (None, True)}, True, True))

    conn = StateConn(state)
    out = _load(conn, chg, releases_with_from(), CAPS_007, listed)
    check("a database without migration 009: no statement names the "
          "column, and nothing is said of it",
          (any("version_from" in q for q in conn.sql),
           "version_from" in out), (False, False))


def _par(pkg, vf, vt, sym, kind, parameter, when="2026-07-01"):
    return {**_row(pkg, vf, vt, sym, when), "kind": kind,
            "sub_target": parameter,
            "explanation": f"x.py:3: {sym.rsplit('.', 1)[-1]}({parameter}): "
                           "changed"}


class ListConn(FakeConn):
    """A FakeConn that also keeps the parameter lists it is sent."""

    def __init__(self):
        super().__init__()
        self.sig = []

    def execute(self, stmt, params=None):
        sql = str(stmt)
        if "INSERT INTO signature_change" in sql:
            self.sql.append(sql)
            self.sig += params
            return _Result([])
        if "SELECT count(*) FROM signature_change" in sql:
            self.sql.append(sql)
            return _Result([(len(self.sig),)])
        return super().execute(stmt, params)


def case_lists() -> None:
    print("\n14. THE PARAMETER LISTS ARE SENT BESIDE THEIR ROWS "
          "(MIGRATION 008)")
    chg = pd.DataFrame([
        _par("eta", "1.0", "1.1", "eta.f", "PARAMETER_MOVED", "b"),
        _par("eta", "1.0", "1.1", "eta.f", "PARAMETER_MOVED", "c"),
        _row("eta", "1.0", "1.1", "eta.g", "2026-07-01"),
        _par("eta", "1.1", "1.2", "eta.f", "PARAMETER_REMOVED", "b",
             "2026-08-01"),
    ])
    a, b, c = ({"name": n, "kind": "positional or keyword", "default": None}
               for n in "abc")
    lists = {("1.1", "eta.f"): ([a, b, c], [a, c, b]),
             ("1.2", "eta.f"): ([a, c, b], [a, c])}
    sig = pd.DataFrame(
        [{"package": sym.split(".")[0], "version_from": vf,
          "version_to": vt, "symbol": sym,
          "old_parameters": db.json.dumps(old),
          "new_parameters": db.json.dumps(new)}
         for vf, vt, sym, old, new in (
             ("1.0", "1.1", "eta.f", *lists[("1.1", "eta.f")]),
             ("1.1", "1.2", "eta.f", *lists[("1.2", "eta.f")]),
             # eta.g was removed: it has a row, but no PARAMETER_* row.
             ("1.0", "1.1", "eta.g", [a], [a]),
             # a package this load does not write at all
             ("0.9", "1.0", "theta.f", [a], [a, b]))])
    usage = pd.DataFrame({"symbol": ["eta.f"], "user_count": [1]})

    def load(caps, signatures):
        conn, out = ListConn(), io.StringIO()
        with contextlib.redirect_stdout(out):
            db.write_all(conn, chg, usage, None, caps, None, None,
                         signatures=signatures)
        return conn, out.getvalue()

    conn, out = load(CAPS_009, sig)
    release = {i: r["version"] for i, r in enumerate(conn.rel, 1)}
    check("two lists are sent, one per release and function, each the two "
          "signatures as JSON; the removed function's and the unwritten "
          "package's are not",
          {(release[r["release_id"]], r["symbol_path"]):
           (db.json.loads(r["old_parameters"]),
            db.json.loads(r["new_parameters"])) for r in conn.sig}, lists)
    check("and the load says what it sent and what it left out, and why",
          ("signatures          2 sent, 2 in table" in out,
           "left out, release not written: 1" in out,
           "left out, no PARAMETER_* row: 1" in out), (True, True, True))
    writes = [flat(q) for q in conn.sql if q.lstrip().startswith("INSERT")]
    check("the statement: an upsert on the table's key that replaces both "
          "lists, sent after the breakage rows",
          ([q.split(" (")[0] for q in writes][-3:-1],
           writes[-2]),
          (["INSERT INTO breakage", "INSERT INTO signature_change"],
           "INSERT INTO signature_change (release_id, symbol_path, "
           "old_parameters, new_parameters) VALUES (:release_id, "
           ":symbol_path, CAST(:old_parameters AS jsonb), "
           "CAST(:new_parameters AS jsonb)) ON CONFLICT (release_id, "
           "symbol_path) DO UPDATE SET old_parameters = "
           "EXCLUDED.old_parameters, new_parameters = "
           "EXCLUDED.new_parameters"))
    check("the load deletes nothing: no list, no row",
          [q for q in conn.sql if "DELETE" in q], [])

    conn, out = load(CAPS_009, None)
    check("no signatures.csv (a run made before that file existed): none "
          "is sent, and the load says which kind of run that is",
          (conn.sig, "signatures          0 sent, 0 in table   (no "
           "data/signatures.csv: a run made before that file existed)"
           in out),
          ([], True))
    conn, out = load(CAPS_007, sig)
    check("a database without migration 008: no statement names the "
          "table, and nothing is said of lists",
          (any("signature_change" in q for q in conn.sql),
           "signatures" in out), (False, False))


class SchemaConn009(SchemaConn):
    """The same answers with the table of 008 and the column of 009."""

    def __init__(self, constraint, drop=()):
        super().__init__(constraint)
        self.drop = set(drop)

    def execute(self, stmt, params=None):
        got = super().execute(stmt, params)
        if "information_schema.columns" in str(stmt):
            more = [("release", "version_from"),
                    ("signature_change", "release_id"),
                    ("signature_change", "symbol_path"),
                    ("signature_change", "old_parameters"),
                    ("signature_change", "new_parameters")]
            return _Result(got.rows + [c for c in more if c not in self.drop])
        return got


def case_schema_009() -> None:
    print("\n15. check_schema FINDS MIGRATIONS 008 AND 009, OR SAYS THEY "
          "ARE NOT THERE")

    def caps(conn):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            got = db.check_schema(conn, False)
        return (got["signatures"], got["version_from"],
                "migration 008 is not applied" in out.getvalue(),
                "migration 009 is not applied" in out.getvalue())

    check("with both: both are written, and nothing is said",
          caps(SchemaConn009(None)), (True, True, False, False))
    check("without either, as before the two migrations: neither is "
          "written, and the load says so for each",
          caps(SchemaConn(None)), (False, False, True, True))
    check("a signature_change table that lacks one of its four columns is "
          "not written to",
          caps(SchemaConn009(None, [("signature_change", "new_parameters")])),
          (False, True, True, False))
    check("008 without 009: the lists are written, the column is not",
          caps(SchemaConn009(None, [("release", "version_from")])),
          (True, False, False, True))


def case_dry_run_009() -> None:
    print("\n16. THE DRY RUN COUNTS THE NEW THINGS")
    chg = pd.DataFrame([
        {**_par("eta", "1.0", "1.1", "eta.f", "PARAMETER_MOVED", "b"),
         "old_position": 1, "new_position": 2, "moved_to": "",
         "moved_to_same_text": "", "export_paths": "eta.api.f"},
        *({**_row("eta", "1.0", "1.1", f"eta.{name}", "2026-07-01"),
           "old_position": "", "new_position": "",
           "moved_to": f"eta.sub.{name}", "moved_to_same_text": same,
           "export_paths": ""}
          for name, same in (("g", "True"), ("h", "False"), ("i", "False"))),
    ])
    sig = pd.DataFrame([{"package": "eta", "version_from": "1.0",
                         "version_to": "1.1", "symbol": "eta.f",
                         "old_parameters": "[]", "new_parameters": "[]"}])
    usage = pd.DataFrame({"symbol": ["eta.f"], "user_count": [1]})
    out, on = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out):
        db.dry_run(chg, usage, None, None, sig)
    text = out.getvalue()
    check("one list, one compared release that names its older version, "
          "the keys by count, and moved_to counted as not loaded, with "
          "the one of the three whose text is the same",
          ("signatures          1   parameter lists (migration 008)" in text,
           "version_from        1   of the 1 compared release(s) say what "
           "they were compared" in text,
           "export_paths on 1 rows, positions on 1, kinds on 0" in text,
           "moved_to on 0 (3 in the file, 1 of them with the same text; "
           "not\n                loaded: LOAD_MOVED_TO is False)" in text),
          (True, True, True, True))
    db.LOAD_MOVED_TO = True
    try:
        with contextlib.redirect_stdout(on):
            db.dry_run(chg, usage, None, None, sig)
    finally:
        db.LOAD_MOVED_TO = False
    check("with the switch on that one is sent, and the others are said",
          "moved_to on 1; 2 more in the file are not sent: no True in\n"
          "                moved_to_same_text beside them (NOTES §48)"
          in on.getvalue(), True)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        db.dry_run(changes(), usage, None, releases())
    check("files made before these columns preview as they did, and the "
          "new lines say there is nothing of theirs",
          ("signatures          0   parameter lists (migration 008); no "
           "data/signatures.csv" in out.getvalue(),
           "export_paths on 0 rows, positions on 0, kinds on 0" in
           out.getvalue(),
           "moved_to on 0 (0 in the file, 0 of them with the same text; "
           "not" in out.getvalue()),
          (True, True, True))


# --------------------------------------------- from the published data (§44)

def case_keep_failed() -> None:
    print("\n17. RULE C (§44): A RELEASE THAT HAD FAILED IS NOT MADE CLEAN "
          "ON A RUN'S WORD")
    row = {"package": "p", "released_at": "2026-10-01", "bump_type": "minor",
           "version_from": "0.9"}
    known = [{**row, "version": v, "analysis_status": s, "n_changes": n}
             for v, s, n in [("1.0", "analysed_clean", 0),
                             ("1.1", "no_baseline", 0),
                             ("1.2", "analysed", 2),
                             ("1.3", "analysed_clean", 0),
                             ("1.4", "analysed_clean", 0),
                             ("1.5", "analysed_clean", 0),
                             ("1.6", "analysis_failed", 0),
                             ("1.7", "analysed_clean", 0),
                             ("1.8", "yanked", 0)]]
    state = {("p", "1.0"): ("analysis_failed", 0, 0),
             ("p", "1.1"): ("analysis_failed", 0, 0),
             ("p", "1.2"): ("analysis_failed", 0, 0),
             ("p", "1.3"): ("analysis_failed", 0, 0),
             ("p", "1.4"): ("unknown", 0, 0),
             ("p", "1.6"): ("analysis_failed", 0, 0),
             ("p", "1.7"): ("analysis_failed", 0, 3),
             ("p", "1.8"): ("analysis_failed", 0, 0)}
    out, kept = db.keep_failed(known, state, {("p", "1.3"), ("q", "1.0")})
    check("held as analysis_failed and now clean, or no_baseline: it stays "
          "analysis_failed. With rows, on the reviewed list, held as "
          "anything else, not held, failed again, held with rows, or "
          "yanked now: written as it comes",
          [(r["version"], r["analysis_status"]) for r in out],
          [("1.0", "analysis_failed"), ("1.1", "analysis_failed"),
           ("1.2", "analysed"), ("1.3", "analysed_clean"),
           ("1.4", "analysed_clean"), ("1.5", "analysed_clean"),
           ("1.6", "analysis_failed"), ("1.7", "analysed_clean"),
           ("1.8", "yanked")])
    check("the two it kept are named with what the file said",
          kept, [("p", "1.0", "analysed_clean"), ("p", "1.1", "no_baseline")])
    check("nothing of the file's finding is written for a release that "
          "is kept: no count, no older version, no bump type; the date is",
          {k: out[0][k] for k in ("n_changes", "version_from", "bump_type",
                                  "kept", "released_at")},
          {"n_changes": 0, "version_from": None, "bump_type": None,
           "kept": True, "released_at": "2026-10-01"})
    check("and a release that is not kept is the row it was",
          (out[3] is known[3], out[2] is known[2]), (True, True))

    # Through a load: delta 3.1.0 had failed and is clean in today's
    # files, delta 3.2.0 likewise and reviewed.
    chg = changes()
    listed = pd.DataFrame({"package": ["alpha", "delta"],
                           "download_rank": [1, 4],
                           "github_repo": [None, None]})
    state = [("delta", "3.1.0", "analysis_failed", 0, 0),
             ("delta", "3.2.0", "analysis_failed", 0, 0)]

    def load(accepted):
        conn, out = StateConn(state), io.StringIO()
        usage = pd.DataFrame({"symbol": ["alpha.f1"], "user_count": [4]})
        with contextlib.redirect_stdout(out):
            db.write_all(conn, chg, usage, listed, CAPS_009,
                         None, releases_with_from(), accepted=accepted)
        sent = {(r["package"], r["version"]):
                (r["analysis_status"], r.get("version_from"),
                 r.get("write_from")) for r in conn.rel}
        return sent, out.getvalue()

    sent, out = load({("delta", "3.2.0")})
    check("in a load the kept release is sent as analysis_failed, with no "
          "older version and not to overwrite the one the table has; the "
          "reviewed one is sent clean, with the version it was compared "
          "with",
          (sent[("delta", "3.1.0")], sent[("delta", "3.2.0")]),
          (("analysis_failed", None, False),
           ("analysed_clean", "3.1.0", True)))
    check("and the load names it",
          ("kept as analysis_failed until they are reviewed: 1" in out,
           "    delta 3.1.0: analysed_clean in the file" in out),
          (True, True))
    sent, out = load(frozenset())
    check("with nothing reviewed both are kept",
          (sent[("delta", "3.1.0")][0], sent[("delta", "3.2.0")][0],
           "kept as analysis_failed until they are reviewed: 2" in out),
          ("analysis_failed", "analysis_failed", True))


class FilesAt:
    """The loader's data files, pointed at a folder for one case."""

    NAMES = {"DATA": "", "CHANGES": "changes.csv", "USAGE": "usage.csv",
             "PACKAGES": "packages.csv", "RELEASES": "releases.csv",
             "SIGNATURES": "signatures.csv", "SCAN": "usage.json",
             "RUN": "run.json"}

    def __init__(self, folder):
        self.folder, self.saved = pathlib.Path(folder), {}

    def __enter__(self):
        for name, file in self.NAMES.items():
            self.saved[name] = getattr(db, name)
            setattr(db, name, self.folder / file if file else self.folder)
        return self.folder

    def __exit__(self, *exc):
        for name, value in self.saved.items():
            setattr(db, name, value)


def case_no_usage() -> None:
    print("\n18. --no-usage: usage_index IS LEFT ALONE")
    chg, rel = changes(), releases()
    usage = pd.DataFrame({"symbol": ["alpha.f1"], "user_count": [4]})

    def load(**more):
        conn, out = FakeConn(), io.StringIO()
        with contextlib.redirect_stdout(out):
            db.write_all(conn, chg, usage, None, CAPS_009, None, rel, **more)
        return (sum("INSERT INTO usage_index" in q for q in conn.sql),
                "usage_index   not written (--no-usage)" in out.getvalue(),
                len(conn.brk))

    check("a load writes usage_index; with --no-usage it sends no "
          "statement for it and says so; the rows are sent either way",
          (load(), load(write_usage=False)),
          ((1, False, len(chg)), (0, True, len(chg))))

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-nousage-"))
    try:
        chg.to_csv(tmp / "changes.csv", index=False)
        with FilesAt(tmp), contextlib.redirect_stdout(io.StringIO()):
            got, usage_read, _ = db.load_frames(no_usage=True)
            try:
                db.load_frames()
                stop = None
            except SystemExit as e:
                stop = str(e.code)
        check("with --no-usage a folder with no usage.csv is read, with "
              "no used symbol; without it the load stops there, as before",
              (len(got), list(usage_read.columns), len(usage_read),
               stop is not None and stop.endswith(
                   "usage.csv not found — run the pipeline first.")),
              (len(chg), ["symbol", "user_count"], 0, True))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class AddingConn(ScoringConn):
    """A ScoringConn that says whether the model_run row is there."""

    def __init__(self, there: int):
        super().__init__(0)
        self.there, self.preds = there, []

    def execute(self, stmt, params=None):
        sql = str(stmt)
        if "SELECT count(*) FROM model_run" in sql:
            self.sql.append(sql)
            self.asked = params["v"]
            return _Result([(self.there,)])
        if "INSERT INTO prediction" in sql:
            self.preds += params
        return super().execute(stmt, params)


def case_path_scores() -> None:
    print("\n19. --path-scores: THIS LOAD'S SCORES, ADDED AND UPDATED, "
          "NOTHING DELETED")
    chg = changes().copy()
    chg["export_paths"] = ""
    chg.loc[chg["symbol"] == "alpha.core.C.m", "export_paths"] = "alpha.C.m;alpha.m"
    chg.loc[chg["symbol"] == "alpha.base.Mixin.go", "module_depth"] = None
    more = chg[chg["symbol"] == "alpha.f1"].copy()
    more["module_depth"] = 9                    # a second row of one key
    version = dict(chg.iloc[0], symbol="alpha.__version__",
                   kind="ATTRIBUTE_CHANGED_VALUE",
                   explanation="x.py:1: alpha.__version__: Attribute value "
                               "was changed: '1.0.0' -> '1.1.0'")
    chg = pd.concat([chg, more, pd.DataFrame([version])], ignore_index=True)
    got = db.path_score_map(chg)
    check("minus the public depth: the module depth, or the depth of the "
          "shortest export path when that is less; a row with no depth "
          "scores as the deepest of its release; the first row of a key "
          "counts; a row that is not a change gets none",
          {k[2]: v for k, v in got.items()},
          {"alpha.f1": -1.0, "alpha.f2": -1.0, "alpha.core.C.m": -1.0,
           "alpha.base.Mixin.go": -1.0, "alpha.g": -1.0, "beta.a": -1.0,
           "beta.b": -1.0, "beta.c": -1.0, "gamma.base.B.run": -3.0})
    deep = changes().copy()
    deep["export_paths"] = ""
    deep.loc[deep["symbol"] == "alpha.g", "module_depth"] = 4
    deep.loc[deep["symbol"] == "alpha.base.Mixin.go", "module_depth"] = None
    check("no depth, and the deepest of its own release is 4 deep",
          {k[2]: v for k, v in db.path_score_map(deep).items()
           if k[1] == "1.3.0"},
          {"alpha.base.Mixin.go": -4.0, "alpha.g": -4.0})

    # The loader sends no row without a module depth (breakage_rows
    # needs the number), so from here on every row has one.
    chg.loc[chg["symbol"] == "alpha.base.Mixin.go", "module_depth"] = 3
    chg["module_depth"] = chg["module_depth"].astype(int)
    got = db.path_score_map(chg)
    usage = pd.DataFrame({"symbol": pd.Series(dtype=str),
                          "user_count": pd.Series(dtype=int)})
    listed = pd.DataFrame({"package": ["alpha", "beta", "gamma"],
                           "download_rank": [1, 2, 3],
                           "github_repo": [None, None, None]})
    with contextlib.redirect_stdout(io.StringIO()):
        plan = bb.plan(chg, usage, listed, None)
    check("the same scores as scripts/build_bundle.py gives these rows, "
          "nine of them",
          (got, len(got)),
          ({tuple(c[k] for k in bb.KEY): c["score"]
            for c in plan["changes"]}, 9))
    check("nothing scored in a frame with no row",
          db.path_score_map(chg.iloc[0:0]), {})

    rel = releases()

    def load(there):
        conn, out, code = AddingConn(there), io.StringIO(), None
        try:
            with contextlib.redirect_stdout(out):
                db.write_all(conn, chg, usage, None, CAPS_009, got, rel,
                             write_usage=False, add_scores=True)
        except SystemExit as e:
            code = str(e.code)
        return conn, out.getvalue(), code

    conn, out, code = load(1)
    pred = [flat(q) for q in conn.sql if "INSERT INTO prediction" in q]
    check("the load asks for path length's model_run row, sends one score "
          "for each row it sent, under that version, and says so",
          (code, conn.asked, len(conn.preds), len(conn.brk),
           {p["model_version"] for p in conn.preds},
           "prediction          9   path length's, added or updated under "
           "path-length; none deleted" in out),
          (None, "path-length", 9, 9, {"path-length"}, True))
    check("a score that is there is updated only if it is another one",
          (len(pred), "ON CONFLICT (breakage_id, model_version) DO UPDATE "
           "SET score = EXCLUDED.score, computed_at = now() WHERE "
           "prediction.score IS DISTINCT FROM EXCLUDED.score" in pred[0]),
          (1, True))
    check("no statement of the load deletes, none writes a model_run row, "
          "and none writes usage_index",
          [any(word in q for q in conn.sql)
           for word in ("DELETE", "INSERT INTO model_run",
                        "INSERT INTO usage_index")],
          [False, False, False])
    conn, out, code = load(0)
    check("without that row the load stops before any score is sent, and "
          "says how the row is written",
          (code is not None and "has no model_run row 'path-length'" in code
           and "python ml/db.py --scores --ranker path" in code
           and code.endswith("Nothing was written."), conn.preds),
          (True, []))


def case_nothing_broke() -> None:
    print("\n20. A RUN IN WHICH NOTHING BROKE, AND ONE THAT ANALYSED NOTHING")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-quiet-"))
    try:
        (tmp / "releases.csv").write_text(
            "package,version,released_at,status,n_changes,version_from\n"
            "delta,3.3.0,2026-10-01,analysed_clean,0,3.2.0\n"
            "delta,3.4.0,2026-11-01,analysed_clean,0,3.3.0\n")
        (tmp / "packages.csv").write_text(
            "package,download_rank,github_repo\ndelta,4,\nalpha,1,\n")
        with FilesAt(tmp):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                chg, usage, packages = db.load_frames(no_usage=True)
                rel = db.load_releases()
            conn = AddingConn(1)
            with contextlib.redirect_stdout(io.StringIO()):
                db.write_all(conn, chg, usage, packages, CAPS_009,
                             db.path_score_map(chg), rel, write_usage=False,
                             add_scores=True)
            dry = io.StringIO()
            with contextlib.redirect_stdout(dry):
                db.dry_run(chg, usage, packages, rel, None,
                           write_usage=False, add_scores=True)
        check("releases.csv and no changes.csv: read as a run with no "
              "change, and said so",
              (len(chg), "version_to" in chg.columns,
               "a run in which nothing broke" in out.getvalue()),
              (0, True, True))
        check("its two clean releases are sent with the version each was "
              "compared with, both packages are, and no row and no score",
              (sorted((r["version"], r["analysis_status"], r["version_from"])
                      for r in conn.rel), sorted(conn.pkg), conn.brk,
               conn.preds),
              ([("3.3.0", "analysed_clean", "3.2.0"),
                ("3.4.0", "analysed_clean", "3.3.0")], ["alpha", "delta"],
               [], []))
        check("the dry run counts the same",
              ("  release             2" in dry.getvalue(),
               "  breakage            0" in dry.getvalue(),
               "  prediction          0" in dry.getvalue(),
               "usage_index   not written (--no-usage)" in dry.getvalue()),
              (True, True, True, True))

        (tmp / "releases.csv").unlink()
        (tmp / "run.json").write_text("{}")
        (tmp / "done.txt").write_text("alpha\ndelta\n")

        def no_database():
            raise AssertionError("a database was asked for")

        real_connect, real_argv = db.connect, sys.argv
        db.connect, sys.argv = no_database, ["db.py", "--no-usage",
                                              "--path-scores"]
        try:
            with FilesAt(tmp):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    db.main()
                (tmp / "run.json").unlink()
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        db.main()
                    stop = None
                except SystemExit as e:
                    stop = str(e.code)
        finally:
            db.connect, sys.argv = real_connect, real_argv
        check("a run that started from the published data and analysed no "
              "release: nothing to load, and no database is asked; a "
              "folder that is not such a run stops as before",
              (out.getvalue().strip().endswith(
                  "analysed no release: nothing to load."),
               stop is not None and stop.endswith(
                   "changes.csv not found — run the pipeline first.")),
              (True, True))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def case_two_score_options() -> None:
    print("\n21. --scores AND --path-scores ARE TWO WAYS, NOT ONE")
    real_argv = sys.argv
    sys.argv = ["db.py", "--scores", "--path-scores"]
    try:
        db.main()
        stop = None
    except SystemExit as e:
        stop = str(e.code)
    finally:
        sys.argv = real_argv
    check("given together they are refused before anything is read",
          stop is not None and stop.endswith("Give one of the two."), True)


class Engine:
    """What db.connect() gives, with a stand-in connection inside."""

    def __init__(self, conn):
        self.conn = conn

    def begin(self):
        return self

    def __enter__(self):
        return self.conn

    def __exit__(self, *exc):
        return False


class LoadConn(AddingConn):
    """An AddingConn whose release table holds two failed releases."""

    def execute(self, stmt, params=None):
        if "SELECT p.name, r.version, r.analysis_status" in str(stmt):
            self.sql.append(str(stmt))
            return _Result([("delta", "3.1.0", "analysis_failed", 0, 0),
                            ("delta", "3.2.0", "analysis_failed", 0, 0)])
        return super().execute(stmt, params)


def case_command() -> None:
    print("\n22. THE COMMAND HANDS IT ALL TO THE LOAD")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-command-"))
    real = (db.connect, db.check_schema, db.get_accepted_releases, sys.argv)
    try:
        changes().to_csv(tmp / "changes.csv", index=False)
        releases_with_from().to_csv(tmp / "releases.csv", index=False)
        pd.DataFrame({"symbol": ["alpha.f1"], "user_count": [4]}).to_csv(
            tmp / "usage.csv", index=False)
        pd.DataFrame({"package": ["alpha", "delta"], "download_rank": [1, 4],
                      "github_repo": [None, None]}).to_csv(
            tmp / "packages.csv", index=False)

        def load(argv, accepted={("delta", "3.2.0")}):
            conn = LoadConn(1)
            db.connect = lambda: Engine(conn)
            db.check_schema = lambda c, lossy: CAPS_009

            def reviewed():
                if isinstance(accepted, Exception):
                    raise accepted
                return accepted

            db.get_accepted_releases = reviewed
            sys.argv = ["db.py"] + argv
            out, stop = io.StringIO(), None
            try:
                with FilesAt(tmp), contextlib.redirect_stdout(out):
                    db.main()
            except SystemExit as e:
                stop = str(e.code)
            status = {r["version"]: r["analysis_status"] for r in conn.rel
                      if r["package"] == "delta"}
            return (stop, sum("INSERT INTO usage_index" in q
                              for q in conn.sql), len(conn.preds),
                    status.get("3.1.0"), status.get("3.2.0"),
                    any("DELETE" in q for q in conn.sql), len(conn.sql),
                    "usage_index   not written (--no-usage)"
                    in out.getvalue())

        got = load(["--no-usage", "--path-scores"])
        check("--no-usage --path-scores: no usage row, and the load says "
              "that it wrote none; a score for each of the nine rows, "
              "nothing deleted; the release that had failed and is "
              "reviewed is written clean, the other one stays failed",
              got[:6] + got[7:],
              (None, 0, 9, "analysis_failed", "analysed_clean", False, True))
        got = load([])
        check("without the two options: usage is written, no score is, "
              "and rule C holds all the same",
              got[:6] + got[7:],
              (None, 1, 0, "analysis_failed", "analysed_clean", False,
               False))
        check("with nothing on the reviewed list both stay failed",
              load(["--no-usage"], accepted=set())[3:5],
              ("analysis_failed", "analysis_failed"))
        got = load(["--no-usage", "--path-scores"],
                   accepted=ValueError("accepted_releases.txt, line 9: a "
                                       "package and a version are expected"))
        check("a reviewed list that cannot be read stops the load before "
              "the database is asked",
              (got[0], got[6]),
              ("accepted_releases.txt, line 9: a package and a version are "
               "expected", 0))
        (tmp / "usage.csv").unlink()
        got, plain = load(["--no-usage", "--path-scores"]), load([])
        check("the folder of a run has no usage.csv: with --no-usage the "
              "command loads it all the same, without it the command stops "
              "there, as before, and the database is not asked",
              (got[0], got[1], got[2], plain[0] is not None
               and plain[0].endswith("usage.csv not found — run the "
                                     "pipeline first."), plain[6]),
              (None, 0, 9, True, 0))
    finally:
        db.connect, db.check_schema, db.get_accepted_releases, sys.argv = real
        shutil.rmtree(tmp, ignore_errors=True)


class NewerConn(AddingConn):
    """A table that a run with the columns of §43 has been loaded into:
    how many parameter lists it holds, how many rows with positions, and
    the clean releases that name the version they were compared with."""

    def __init__(self, lists=0, moved=0, clean=()):
        super().__init__(1)
        self.lists, self.moved, self.clean = lists, moved, list(clean)

    def execute(self, stmt, params=None):
        sql = flat(str(stmt))
        for mark, answer in (
                ("SELECT count(*) FROM signature_change", [(self.lists,)]),
                ("old_position", [(self.moved,)]),
                ("version_from IS NOT NULL", self.clean)):
            if sql.startswith("SELECT") and mark in sql:
                self.sql.append(sql)
                return _Result(answer)
        return super().execute(stmt, params)

    def questions(self):
        """Which of the three things rule D asked the table for before
        the first row was sent."""
        first = next((i for i, q in enumerate(self.sql)
                      if q.lstrip().startswith("INSERT")), len(self.sql))
        return [name for name, mark in (
            ("lists", "FROM signature_change"), ("positions", "old_position"),
            ("older versions", "version_from IS NOT NULL"))
            if any(mark in q for q in self.sql[:first])]


def with_positions(chg: pd.DataFrame) -> pd.DataFrame:
    """The same rows as a run writes them now: the four columns are
    there, and these rows have nothing to say in them."""
    return chg.assign(old_position="", new_position="", moved_to="",
                      moved_to_same_text="")


def case_older_files() -> None:
    print("\n23. RULE D (§44.5): FILES FROM BEFORE THE COLUMNS OF §43 ARE NOT "
          "LOADED OVER WHAT NEWER ONES GAVE")
    from ml.ingest.run_ingest import CHANGE_COLS

    no_from = "releases.csv has no column version_from"
    no_pos = "changes.csv has no columns old_position and new_position"
    check("what the files lack: both of September's lack their columns; a "
          "run made now lacks none, with nothing in the cells too, and with "
          "no row at all; with no releases.csv only changes.csv is asked "
          "about",
          [db.lacking(changes(), releases()),
           db.lacking(with_positions(changes()), releases_with_from()),
           db.lacking(pd.DataFrame(columns=CHANGE_COLS),
                      releases_with_from()),
           db.lacking(changes(), None),
           db.lacking(with_positions(changes()), None)],
          [[no_from, no_pos], [], [], [no_pos], []])

    def load(conn, chg, rel, caps=CAPS_009, packages=None):
        try:
            return None, _load(conn, chg, rel, caps, packages)
        except SystemExit as e:
            return str(e.code), ""

    def sent(conn):
        return sum(q.lstrip().startswith("INSERT") for q in conn.sql)

    # alpha 1.2.0 and 1.4.0 are clean in these files. delta 3.1.0 is too,
    # and delta is in no packages.csv here, so the load does not write
    # it. omega is in none of the files.
    clean = [("alpha", "1.2.0"), ("alpha", "1.4.0"), ("delta", "3.1.0"),
             ("omega", "1.0")]
    conn = NewerConn(lists=3, moved=2, clean=clean)
    stop, _ = load(conn, changes(), releases())
    check("over a table that holds all three the load stops, with what the "
          "files lack, what the table holds and what the load would do",
          stop,
          "These files are older than what the table holds (rule D, NOTES "
          "§44.5):\n"
          "  releases.csv has no column version_from\n"
          "  changes.csv has no columns old_position and new_position\n"
          "The table has been loaded from newer files. It holds\n"
          "  the version that 2 clean release(s) of these files were "
          "compared with\n"
          "  the two positions of 2 moved parameter(s)\n"
          "  3 parameter list(s)\n"
          "and this load would empty what these files do not have. Nothing "
          "was written.\n"
          "Load the files of a run made since 26 Dec 2026, when those "
          "columns came.")
    check("and the three questions are all the table was sent",
          conn.sql,
          ["SELECT p.name, r.version FROM release r JOIN package p ON "
           "p.id = r.package_id WHERE r.analysis_status = "
           "'analysed_clean' AND r.version_from IS NOT NULL",
           "SELECT count(*) FROM breakage WHERE (detail -> "
           "'old_position') IS NOT NULL",
           "SELECT count(*) FROM signature_change"])

    def only(stop):
        return [] if stop is None else [
            line.strip() for line in stop.split("It holds\n")[1].split(
                "\nand this load")[0].splitlines()]

    check("each of the three is enough by itself, and is named alone",
          [only(load(NewerConn(**held), changes(), releases())[0])
           for held in ({"lists": 1}, {"moved": 1},
                        {"clean": [("alpha", "1.4.0")]})],
          [["1 parameter list(s)"],
           ["the two positions of 1 moved parameter(s)"],
           ["the version that 1 clean release(s) of these files were "
            "compared with"]])

    listed = pd.DataFrame({"package": ["alpha", "delta"],
                           "download_rank": [1, 4],
                           "github_repo": [None, None]})
    check("delta's clean release counts once the load writes delta",
          only(load(NewerConn(clean=[("delta", "3.1.0")]), changes(),
                    releases(), packages=listed)[0]),
          ["the version that 1 clean release(s) of these files were "
           "compared with"])

    # The second fixture: epsilon 1.1.0 changed its version string only,
    # so it is clean, and changes.csv names the version it was compared
    # with, as it always has. epsilon 1.4.0 is clean in releases.csv
    # alone. epsilon 1.2.0 has rows.
    chg, rel = changes_versions(), releases_versions()
    conn = NewerConn(clean=[("epsilon", "1.1.0"), ("epsilon", "1.0.0"),
                            ("omega", "1.0")])
    stop, out = load(conn, chg, rel)
    check("a table that holds none of the three is loaded from the older "
          "files as before, the second time too: the version of a clean "
          "release that these files give themselves is no sign, nor is one "
          "on a release they do not call clean, or do not hold",
          (stop, sent(conn) > 0, len(conn.brk),
           "rule D (NOTES §44.5): these files are from before 26 Dec 2026"
           in out, "holds nothing that only newer files give" in out),
          (None, True, 4, True, True))
    check("and the one these files would empty is",
          only(load(NewerConn(clean=[("epsilon", "1.1.0"),
                                     ("epsilon", "1.4.0")]), chg, rel)[0]),
          ["the version that 1 clean release(s) of these files were "
           "compared with"])

    full = NewerConn(lists=3, moved=2, clean=clean)
    stop, out = load(full, with_positions(changes()), releases_with_from())
    check("files with the columns are loaded over all of it, and the table "
          "is asked none of the three questions",
          (stop, len(full.brk), full.questions(), "rule D" in out),
          (None, 9, [], False))

    def lacks(stop):
        return [] if stop is None else [
            line.strip() for line in stop.split("§44.5):\n")[1].split(
                "\nThe table has")[0].splitlines()]

    check("one of the two files older is enough, and it alone is named",
          [lacks(load(NewerConn(lists=3), chg, rel)[0])
           for chg, rel in ((with_positions(changes()), releases()),
                            (changes(), releases_with_from()))],
          [[no_from], [no_pos]])

    bare = NewerConn(lists=3, moved=0, clean=clean)
    stop, _ = load(bare, changes(), releases(), CAPS_007)
    moved = NewerConn(lists=3, moved=2, clean=clean)
    check("a database without migrations 008 and 009 is asked only for the "
          "positions, which need neither, and stops on them",
          (stop, bare.questions(),
           only(load(moved, changes(), releases(), CAPS_007)[0])),
          (None, ["positions"],
           ["the two positions of 2 moved parameter(s)"]))

    # Through the command, and in the dry run.
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-older-"))
    real = (db.connect, db.check_schema, db.get_accepted_releases, sys.argv)
    try:
        pd.DataFrame({"symbol": ["alpha.f1"], "user_count": [4]}).to_csv(
            tmp / "usage.csv", index=False)

        def command(argv, chg, rel):
            chg.to_csv(tmp / "changes.csv", index=False)
            rel.to_csv(tmp / "releases.csv", index=False)
            conn = NewerConn(lists=3, moved=2, clean=clean)
            db.connect = lambda: Engine(conn)
            db.check_schema = lambda c, lossy: CAPS_009
            db.get_accepted_releases = set
            sys.argv = ["db.py"] + argv
            out, stop = io.StringIO(), None
            try:
                with FilesAt(tmp), contextlib.redirect_stdout(out):
                    db.main()
            except SystemExit as e:
                stop = str(e.code)
            return stop, sent(conn), len(conn.sql), out.getvalue()

        old = (changes(), releases())
        new = (with_positions(changes()), releases_with_from())
        stop, n, _, out = command([], *old)
        check("the command stops the same way: nothing sent, and the word "
              "done is not said",
              (stop is not None and stop.startswith("These files are older"),
               n, "done." in out), (True, 0, False))
        stop, n, _, out = command([], *new)
        check("and loads a run's files made now",
              (stop, n > 0, "done." in out), (None, True, True))
        line = ("rule D (NOTES §44.5): these files are from before 26 Dec "
                "2026")
        got = [command(["--dry-run"], *files) for files in (old, new)]
        check("the dry run asks no database, and says of the older files "
              "only that the load may refuse them",
              [(stop, asked, line in out) for stop, _, asked, out in got],
              [(None, 0, True), (None, 0, False)])
    finally:
        db.connect, db.check_schema, db.get_accepted_releases, sys.argv = real
        shutil.rmtree(tmp, ignore_errors=True)


class Counting:
    """A stand-in whose table has counts for four names that a scan did
    not find: its update of usage_index sets them to 0."""

    emptied, had = None, ["alpha.gone", "beta.gone", "old.x", "old.y"]

    def execute(self, stmt, params=None):
        if "UPDATE usage_index" in str(stmt):
            self.sql.append(str(stmt))
            self.emptied = params
            return _Result([(s,) for s in self.had])
        return super().execute(stmt, params)


class CountingConn(Counting, FakeConn):
    pass


class CountingLoad(Counting, LoadConn):
    pass


def case_scan() -> None:
    print("\n24. THE COUNTS OF A SCAN THAT SAYS WHAT IT FOLLOWED (§46)")
    chg, rel = changes(), releases()
    usage = pd.DataFrame({"symbol": ["alpha.f1", "zeta.x"],
                          "user_count": [4, 1]})
    said = {"followed": ["alpha", "beta"], "scanned": 1467,
            "finished_at": "2026-12-30T06:00:00Z"}

    def load(**more):
        conn, out = CountingConn(), io.StringIO()
        with contextlib.redirect_stdout(out):
            db.write_all(conn, chg, usage, None, CAPS_009, None, rel, **more)
        return conn, out.getvalue()

    conn, text = load(scan=said)
    mine = [q for q in conn.sql if "usage_index" in q]
    check("the counts are sent, and then one update for every name that "
          "has a count and was not found",
          ([q.split()[0] for q in mine], conn.emptied,
           " ".join(mine[1].split())),
          (["INSERT", "UPDATE"], {"found": ["alpha.f1", "zeta.x"]},
           "UPDATE usage_index SET user_count = 0, computed_at = now() "
           "WHERE user_count <> 0 AND NOT symbol_path = ANY(:found) "
           "RETURNING symbol_path"))
    check("the load says how many, names the module names among them that "
          "the scan did not follow, and deletes nothing",
          ("      4   an earlier scan had counted and this one did not "
           "find: 0 now\n" + " " * 26 + "2 of them under module names it "
           "did not follow:\n" + " " * 26 + "old\n" in text,
           [q for q in conn.sql if "DELETE" in q.upper()]), (True, []))
    conn, text = load(scan={**said, "followed": ["alpha", "beta", "old"]})
    check("when all of them were followed it names none",
          ("      4   an earlier scan" in text, "did not follow" in text),
          (True, False))
    conn, text = load()
    check("counts without a usage.json are written as before, and no other "
          "count is touched",
          ([q.split()[0] for q in conn.sql if "usage_index" in q],
           "an earlier scan" in text), (["INSERT"], False))
    conn, _ = load(scan=said, write_usage=False)
    check("with --no-usage neither is sent",
          [q for q in conn.sql if "usage_index" in q], [])

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="breakrank-scan-"))
    try:
        with FilesAt(tmp):
            (tmp / "changes.csv").write_text("package,symbol\n")
            digest = hashlib.sha256(b"package,symbol\n").hexdigest()
            whole = "symbol,user_count\nalpha.f1,4\nzeta.x,1\n"
            (tmp / "usage.csv").write_text(whole)
            counts = hashlib.sha256(whole.encode()).hexdigest()

            def read(**scan):
                if scan:
                    (tmp / "usage.json").write_text(json.dumps(scan))
                try:
                    return db.load_scan()
                except SystemExit as e:
                    return str(e.code).split(": ", 1)[1][:52]

            good = {**said, "changes_sha256": digest,
                    "usage_sha256": counts}
            check("load_scan: none without the file; the finished scan of "
                  "these rows; not one that is not finished, nor one that "
                  "was made for other rows",
                  [read(), read(**good), read(**{**good,
                                                 "finished_at": None}),
                   read(**{**good, "changes_sha256": "0" * 64})],
                  [None, good,
                   "the usage scan is not finished. Run ml/ingest/run_us",
                   "the usage scan was made for another changes.csv (sha"])
            no_sum = {k: v for k, v in good.items() if k != "usage_sha256"}
            got = [read(**no_sum)]
            (tmp / "usage.csv").write_text(whole[:-9])
            got.append(read(**good))
            (tmp / "usage.csv").unlink()
            got.append(read(**good))
            check("nor one whose counts are not the file it wrote: a scan "
                  "that does not say, a file that was cut off, and none",
                  [c[:50] for c in got],
                  ["this is not the file the usage scan wrote (sha256 "] * 3)
            (tmp / "usage.json").unlink()
            (tmp / "run.json").write_text("{}")
            check("a run's counts without a usage.json: nobody can say "
                  "whether they are whole",
                  read(), "without it nobody can say whether the counts are "
                  "who")
            (tmp / "run.json").unlink()
            (tmp / "usage.json").write_text(json.dumps(
                {**good, "changes_sha256": "0" * 64}))

            chg.to_csv(tmp / "changes.csv", index=False)
            rel.to_csv(tmp / "releases.csv", index=False)
            usage.to_csv(tmp / "usage.csv", index=False)

            def command(*options):
                """main(): how it ended, what it said, and what the
                stand-in for the database was sent."""
                real = db.connect, db.check_schema, sys.argv
                conn, out, code = CountingLoad(1), io.StringIO(), 0
                db.connect = lambda: Engine(conn)
                db.check_schema = lambda c, lossy: CAPS_009
                sys.argv = ["db.py", *options]
                try:
                    with contextlib.redirect_stdout(out):
                        db.main()
                except SystemExit as e:
                    code = str(e.code)
                finally:
                    db.connect, db.check_schema, sys.argv = real
                return code, out.getvalue(), conn

            code, _, conn = command()
            check("the command refuses such a scan before the database is "
                  "asked, also in a dry run, and not with --no-usage",
                  ("was made for another changes.csv" in code, conn.sql,
                   "was made for another" in command("--dry-run")[0],
                   command("--no-usage", "--dry-run")[0]),
                  (True, [], True, 0))
            digest = hashlib.sha256(
                (tmp / "changes.csv").read_bytes()).hexdigest()
            (tmp / "usage.json").write_text(json.dumps(
                {**said, "changes_sha256": digest, "usage_sha256":
                 hashlib.sha256((tmp / "usage.csv").read_bytes())
                 .hexdigest()}))
            code, text, _ = command("--dry-run")
            check("the dry run of a good one says what the counts are from",
                  (code, "  usage_index         2   from a scan of 1,467 "
                   "packages for 2 module names;" in text), (0, True))
            code, _, conn = command()
            check("and the load is told of it",
                  (code, conn.emptied),
                  (0, {"found": ["alpha.f1", "zeta.x"]}))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    chg, rel = changes(), releases()
    check("load_releases collapses the duplicate delta 3.2.0 row",
          len(rel), 14)
    known, unknown, report = db.release_plan(chg, rel)
    known, unknown = by_key(known), by_key(unknown)
    case_agree(known, unknown, report)
    case_disagree(known, unknown, report)
    case_skipped(chg, rel)
    case_no_releases(chg)
    case_sql(chg, rel)
    case_detail()
    case_unlisted(chg, rel)
    case_scores(chg, rel)
    case_not_changes()
    case_unknown()
    case_check_schema()
    case_verdicts()
    case_version_from()
    case_lists()
    case_schema_009()
    case_dry_run_009()
    case_keep_failed()
    case_no_usage()
    case_path_scores()
    case_nothing_broke()
    case_two_score_options()
    case_command()
    case_older_files()
    case_scan()

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        print("\nDo not run ml/db.py against Neon until this passes.")
        sys.exit(1)
    print("All checks passed. A re-load refreshes what it wrote, and every")
    print("release status comes from a file that agrees with changes.csv.")


if __name__ == "__main__":
    main()
