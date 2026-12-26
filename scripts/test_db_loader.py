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
     older version, and says that moved_to is not loaded.

The same fixture was also loaded into a real Postgres built from the API side's
migrations 001-006, 001-005 and 001-004, first with the old loader
(reproducing both bugs exactly as Neon shows them) and then with this
one; on 12 Oct the second fixture went the same way through 001-007. That
needs a Postgres server, so it is not part of this file.
"""

import contextlib
import io
import pathlib
import re
import shutil
import sys
import tempfile

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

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
    """FakeConn that also reads the breakage ids back, says how many scores
    the version already holds, and records what each DELETE was for."""

    def __init__(self, held: int):
        super().__init__()
        self.held, self.deleted = held, []

    def execute(self, stmt, params=None):
        sql = str(stmt)
        if "SELECT count(*) FROM prediction" in sql:
            self.sql.append(sql)
            return _Result([(self.held,)])
        if "DELETE FROM prediction" in sql:
            self.sql.append(sql)
            self.deleted.append(params["v"])
            return _Result([])
        if "SELECT b.id, r.package_id" in sql:
            self.sql.append(sql)
            names = {i: n for n, i in self.pkg.items()}
            rel = {i: (r["package_id"], r["version"])
                   for i, r in enumerate(self.rel, 1)}
            return _Result([(bid, rel[b["release_id"]][0],
                             names[rel[b["release_id"]][0]],
                             rel[b["release_id"]][1], b["symbol_path"],
                             b["kind"], b.get("sub_target", ""))
                            for bid, b in enumerate(self.brk, 1)])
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
         "export_paths": "eta.api.f"},
        {**_row("eta", "1.0", "1.1", "eta.g", "2026-07-01"),
         "old_position": "", "new_position": "",
         "moved_to": "eta.sub.g", "export_paths": ""},
    ])
    sig = pd.DataFrame([{"package": "eta", "version_from": "1.0",
                         "version_to": "1.1", "symbol": "eta.f",
                         "old_parameters": "[]", "new_parameters": "[]"}])
    usage = pd.DataFrame({"symbol": ["eta.f"], "user_count": [1]})
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        db.dry_run(chg, usage, None, None, sig)
    text = out.getvalue()
    check("one list, one compared release that names its older version, "
          "the keys by count, and moved_to counted as not loaded",
          ("signatures          1   parameter lists (migration 008)" in text,
           "version_from        1   of the 1 compared release(s) say what "
           "they were compared" in text,
           "export_paths on 1 rows, positions on 1, kinds on 0" in text,
           "moved_to on 0 (1 in the file are not loaded: LOAD_MOVED_TO is "
           "False)" in text),
          (True, True, True, True))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        db.dry_run(changes(), usage, None, releases())
    check("files made before these columns preview as they did, and the "
          "new lines say there is nothing of theirs",
          ("signatures          0   parameter lists (migration 008); no "
           "data/signatures.csv" in out.getvalue(),
           "export_paths on 0 rows, positions on 0, kinds on 0" in
           out.getvalue(),
           "moved_to on 0 (0 in the file are not loaded" in out.getvalue()),
          (True, True, True))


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

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        print("\nDo not run ml/db.py against Neon until this passes.")
        sys.exit(1)
    print("All checks passed. A re-load refreshes what it wrote, and every")
    print("release status comes from a file that agrees with changes.csv.")


if __name__ == "__main__":
    main()
