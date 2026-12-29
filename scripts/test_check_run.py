"""
Does scripts/check_run.py let a run through only when it adds to the
published data and changes nothing of it (NOTES §44)?

    python scripts/test_check_run.py

No network, about a minute. A small dataset is made here the way the
real one was: six packages (the first six of the list kept in the
repository), each the small package of scripts/test_ingest_held.py with
its releases 1.0 to 2.0, analysed by the real per-package stages and
built into a data file by the real builder. Then it is made to hold what
the published file holds too: a release that failed (typing-extensions
1.1), one known only as the older side of a pair (certifi 1.0, unknown),
one without a verdict in the middle of a chain (urllib3 1.1, unknown)
and one that failed there (urllib3 1.2). That is 23 held releases in
six chains.

Each case is a run that starts from that file (two more releases have
come out since), written to a folder as the runner writes it, and what
the check has to say of it.

What is expected:

  all can be had   every release held with a verdict comes out with the
                   same rows: 18 releases are as held. Four differ and
                   are allowed: unknown is no_baseline now, no_baseline
                   is compared and clean, and the two that failed come
                   out without rows (a load keeps them failed). One
                   stops the run: urllib3 1.1, held as unknown, now has
                   a row. Named in the reviewed list, it does not.
  not analysed     a download that fails, a release yanked since, and
  again            the releases beside them are listed with the reason.
                   One that could not be had is under the 5% (1.15 of
                   23) and the run may be loaded; two are over it and it
                   may not. A yanked one is not counted, and neither is
                   one that was held as failed.
  a held row       changed in any compared column, missing, or one too
  differs          many; rows where the data file holds a clean release;
                   another date: each stops the run and says what
                   differs.
  no verdict any   a comparison that raises now, or a package with no
  more             module now, where the data file has a verdict: the
                   run stops.
  the run itself   no run.json, another data file, another griffe or
                   Python, a package not done, packages of the data
                   file left out (unless --partial), two files that do
                   not agree, a held release in both files, in neither,
                   named twice, a release left that is not held, a
                   reason nobody knows, a status a run does not write:
                   each stops the run.
  --new-only       the run may be loaded when no held release is in its
                   files, and stops when one is. A night on which
                   nothing broke, or nothing came out, is fine.
  the command      exit code 0 or 1, the report printed, and every list
                   in check_run.json.
"""

import contextlib
import io
import json
import pathlib
import shutil
import sqlite3
import sys
import tempfile

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_bundle as bb  # noqa: E402
import check_run as cr  # noqa: E402
import ml.ingest.run_ingest as ri  # noqa: E402
import test_ingest_held as th  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


NAMES = ["boto3", "packaging", "typing-extensions", "certifi", "idna",
         "urllib3"]
HELD_ONLY = {v: (th.DAYS[v], "sdist") for v in th.HELD}        # 1.0 .. 2.0
TODAY = {v: (th.DAYS[v], "sdist") for v in th.BODIES}          # 1.0 .. 2.2
REVIEWED = {("urllib3", "1.1")}


def write_run(folder, results, info=None):
    """A run's folder, written as the runner writes it. `results` is
    {package: what th.one gave}."""
    files = ri.RunFiles(folder)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for name, got in results.items():
        rows, fails, meta, rels, sigs, left = got["raw"]
        ri.append_rows(files.changes, rows, ri.CHANGE_COLS)
        ri.append_rows(files.releases, rels, ri.RELEASE_COLS)
        ri.append_rows(files.failures, fails, ri.FAILURE_COLS)
        ri.append_rows(files.packages, meta, ri.PACKAGE_COLS)
        ri.append_rows(files.signatures, sigs, ri.SIGNATURE_COLS)
        ri.append_rows(files.held_left, left, ri.HELD_LEFT_COLS)
        ri.mark_done(files.done, name)
    if info is not None:
        files.info.write_text(json.dumps(info))
    return files


def september(tmp):
    """The data file: six packages as an ingest of September left them."""
    results = {}
    for rank, name in enumerate(NAMES, 1):
        results[name] = th.one(
            None, today=HELD_ONLY, name=name, rank=rank,
            cannot_download={"1.1"} if name == "typing-extensions" else ())
    files = write_run(tmp / "september", results)
    # certifi's first release as runs before releases.csv left it: named
    # only as the older side of a pair.
    edit(files.releases, lambda r: not (r["package"] == "certifi"
                                        and r["version"] == "1.0"))
    run = cr.read_run(files)
    path = tmp / "held.sqlite"
    bb.write(path, cr.records(run), {})
    con = sqlite3.connect(path)
    con.execute("DELETE FROM change WHERE package = 'urllib3' "
                "AND version_to = '1.1'")
    con.execute("UPDATE release SET analysis_status = 'unknown', "
                "n_changes = 0 WHERE package = 'urllib3' AND version = '1.1'")
    con.execute("UPDATE release SET analysis_status = 'analysis_failed' "
                "WHERE package = 'urllib3' AND version = '1.2'")
    con.commit()
    con.close()
    return path


def edit(path, keep=None, change=None, add=None):
    """Rewrite one CSV file of a run: drop rows, change rows, add rows."""
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    rows = frame.to_dict("records")
    if keep is not None:
        rows = [r for r in rows if keep(r)]
    if change is not None:
        rows = [change(dict(r)) for r in rows]
    if add is not None:
        rows += add(rows)
    pd.DataFrame(rows, columns=list(frame.columns)).to_csv(path, index=False)


def catchup(tmp, label, held, conditions=None, mode="catchup", names=NAMES,
            today=TODAY, **info):
    """A run that starts from the data file, in a folder of its own."""
    conditions = conditions or {}
    results = {}
    for rank, name in enumerate(names, 1):
        more = dict(conditions.get(name, {}))
        results[name] = th.one(held["statuses"].get(name, {}), mode,
                               today=more.pop("today", today), name=name,
                               rank=rank, **more)
    said = {**ri.run_info({**held, "new_only": mode == "new_only"},
                          len(names), 6),
            "griffe": ri.PINNED_GRIFFE, "python": "3.12.9", **info}
    return write_run(tmp / label, results, said)


def judged(files, held_path, reviewed=REVIEWED, **more):
    run = cr.read_run(files)
    return cr.judge(cr.read_data_file(held_path), run, cr.records(run),
                    cr.sha256(held_path), reviewed, **more)


def stops(result):
    return sorted((s["why"], s["package"], s["version"])
                  for s in result["stops"])


def case_all_can_be_had(tmp, held_path, held):
    print("\n1. EVERY HELD RELEASE CAN BE HAD")
    check("the data file made here holds what the published one holds: "
          "verdicts, a failed release, one known only as the older side "
          "of a pair, and two without a verdict in the middle of a chain",
          {p: held["statuses"][p] for p in ("boto3", "typing-extensions",
                                            "certifi", "urllib3")},
          {"boto3": th.HELD,
           "typing-extensions": {"1.1": "analysis_failed",
                                 "1.2": "no_baseline", "2.0": "analysed"},
           "certifi": {"1.0": "unknown", "1.1": "analysed",
                       "1.2": "analysed_clean", "2.0": "analysed"},
           "urllib3": {"1.0": "no_baseline", "1.1": "unknown",
                       "1.2": "analysis_failed", "2.0": "analysed"}})
    files = catchup(tmp, "all", held)
    got = judged(files, held_path, reviewed=set())
    check("six packages, 23 held releases; 18 are as held: every release "
          "held with a verdict has the same rows",
          (got["packages_judged"], got["held_releases"], got["same"]),
          (6, 23, {"analysed, the same rows": 10,
                   "analysed_clean, the same": 4,
                   "no_baseline, the same": 4}))
    check("four differ and are allowed, each under what it was and what "
          "it is now",
          got["listed"],
          {"analysis_failed, now analysed_clean: a load keeps "
           "analysis_failed until it is reviewed": [("urllib3", "1.2")],
           "analysis_failed, now no_baseline: a load keeps "
           "analysis_failed until it is reviewed":
               [("typing-extensions", "1.1")],
           "no_baseline, now analysed_clean": [("typing-extensions", "1.2")],
           "unknown, now no_baseline": [("certifi", "1.0")]})
    check("one stops the run: held as unknown, and now a change is found",
          (got["may_be_loaded"], stops(got),
           [s["text"] for s in got["stops"]]),
          (False, [("first_rows", "urllib3", "1.1")],
           ["held as unknown, and the run now finds 1 change(s). Not "
            "loaded until the release has been looked at and named in "
            "ml/ingest/accepted_releases.txt"]))
    check("the new releases and the run's rows are counted",
          (got["new_releases"], got["rows_in_the_run"],
           got["not_analysed_again"], got["counted"]),
          ({"analysed": 6, "analysed_clean": 6}, 17, {}, []))
    later = {**TODAY, "1.2.1": ("2026-10-01", "sdist"),
             "0.9": ("2026-11-02", "sdist")}
    more = judged(catchup(tmp, "later", held, {"idna": {"today": later}}),
                  held_path)
    text = cr.describe(more)
    check("releases that came out later under a lower version are listed "
          "by package, and stop nothing; a run with none says nothing",
          (more["may_be_loaded"], more["not_picked_up"],
           "NOT PICKED UP: 2 release(s) of 1 package(s)" in text,
           "      idna: 0.9 1.2.1" in text,
           got["not_picked_up"], "NOT PICKED UP" in cr.describe(got)),
          (True, {"idna": ["0.9", "1.2.1"]}, True, True, {}, False))

    got = judged(files, held_path, reviewed={("urllib3", "1.1"),
                                             ("idna", "9.9")})
    check("named in the reviewed list, that release does not stop the "
          "run; a name the run did not need is said",
          (got["may_be_loaded"], got["stops"],
           got["listed"]["unknown, now with rows, reviewed"],
           got["reviewed_used"], got["reviewed_unused"]),
          (True, [], [("urllib3", "1.1")], [("urllib3", "1.1")],
           [("idna", "9.9")]))
    got = judged(files, held_path, reviewed={("urllib3", "1.1"),
                                             ("urllib3", "1.2")})
    check("a failed release that comes out clean and is reviewed is "
          "listed as reviewed, and no longer as one a load keeps failed",
          (got["listed"].get("analysis_failed, now analysed_clean, reviewed"),
           "analysis_failed, now analysed_clean: a load keeps "
           "analysis_failed until it is reviewed" in got["listed"]),
          ([("urllib3", "1.2")], False))
    return files


def case_not_analysed_again(tmp, held_path, held):
    print("\n2. HELD RELEASES THAT ARE NOT ANALYSED AGAIN")
    yanked = dict(TODAY)
    yanked["1.2"] = (th.DAYS["1.2"], "yanked")
    one_gone = {"boto3": {"cannot_download": {"1.1"}},
                "packaging": {"today": yanked}}
    files = catchup(tmp, "one-gone", held, one_gone)
    got = judged(files, held_path)
    check("a download that fails and a release yanked since: each is "
          "listed with its reason, and so are the releases beside them",
          got["not_analysed_again"],
          {"alone": [("boto3", "1.0", "no_baseline")],
           "download_failed": [("boto3", "1.1", "analysed")],
           "no_predecessor": [("boto3", "1.2", "analysed_clean"),
                              ("packaging", "2.0", "analysed")],
           "yanked": [("packaging", "1.2", "analysed_clean")]})
    check("one release could not be had: under 5% of 23 (1.15), so the "
          "run may be loaded; the yanked one and the releases beside "
          "them are not counted",
          (got["may_be_loaded"], got["counted"], round(got["limit"], 2)),
          (True, [("boto3", "1.1", "analysed", "download_failed")], 1.15))

    two_gone = dict(one_gone, idna={"cannot_download": {"2.0"}})
    files = catchup(tmp, "two-gone", held, two_gone)
    got = judged(files, held_path)
    check("two could not be had: over the 5%, and the run stops",
          (got["may_be_loaded"], stops(got), len(got["counted"])),
          (False, [("too_many_not_had", "", "")], 2))
    check("with a wider limit the same run passes: the limit is a share "
          "of the held releases",
          judged(files, held_path, share=0.10)["may_be_loaded"], True)

    failed_again = {"typing-extensions": {"cannot_download": {"1.1"}}}
    files = catchup(tmp, "failed-again", held, failed_again)
    got = judged(files, held_path)
    check("a release held as failed that cannot be downloaded now is as "
          "it was: listed, and not counted",
          (got["may_be_loaded"], got["counted"],
           got["not_analysed_again"],
           got["same"]["analysis_failed, and not analysed again"]),
          (True, [],
           {"download_failed": [("typing-extensions", "1.1",
                                 "analysis_failed")]}, 1))

    whole = {"idna": {"no_list": True}}
    files = catchup(tmp, "no-list", held, whole)
    got = judged(files, held_path)
    check("a package whose list of releases cannot be read: its four "
          "held releases are counted, and that is over the limit",
          (stops(got), len(got["counted"]),
           sorted(got["not_analysed_again"])),
          ([("too_many_not_had", "", "")], 4, ["list_releases"]))


def case_rows_differ(tmp, held_path, held, base):
    print("\n3. A HELD ROW THAT DIFFERS")

    def variant(label, **edits):
        folder = tmp / label
        shutil.rmtree(folder, ignore_errors=True)
        shutil.copytree(base.out, folder)
        files = ri.RunFiles(folder)
        for name, how in edits.items():
            edit(getattr(files, name), **how)
        return judged(files, held_path)

    def at(r, package, version):
        return r["package"] == package and r.get(
            "version_to", r.get("version")) == version

    def reword(r):
        if at(r, "boto3", "1.1"):
            r["explanation"] = r["explanation"].replace("removed", "taken out")
        return r

    got = variant("reworded", changes={"change": reword})
    check("the message of one held row is worded another way: the run "
          "stops and names the column",
          (stops(got), got["stops"][0]["text"]),
          ([("rows_differ", "boto3", "1.1")],
           "held as analysed with 1 row(s), and the run finds 1: rows on "
           "both sides differ in message (1)"))

    def reexport(r):
        if at(r, "boto3", "2.0"):
            r["export_paths"] = "b.keep"
        return r

    got = variant("reexported", changes={"change": reexport})
    check("another export path on a held row: the export paths differ, "
          "and nothing else is said to",
          (stops(got), got["stops"][0]["text"].split(": ", 1)[1]),
          ([("rows_differ", "boto3", "2.0")],
           "rows on both sides differ in export_paths (1)"))

    def deeper(r):
        if at(r, "boto3", "2.0"):
            r["module_depth"] = "3"
        return r

    got = variant("deeper", changes={"change": deeper})
    check("another module depth: the depth, the public depth and the "
          "score differ",
          got["stops"][0]["text"].split(": ", 1)[1],
          "rows on both sides differ in module_depth (1), public_depth "
          "(1), score (1)")

    def clean_now(r):
        if at(r, "boto3", "1.1"):
            r["status"], r["n_changes"] = "analysed_clean", "0"
        return r

    got = variant("row-gone",
                  changes={"keep": lambda r: not at(r, "boto3", "1.1")},
                  releases={"change": clean_now})
    check("a held row that the run does not find: the run stops",
          (stops(got), got["stops"][0]["text"]),
          ([("rows_differ", "boto3", "1.1")],
           "held as analysed with 1 row(s), and the run finds 0: 1 held "
           "row(s) are not found"))

    def one_more(rows):
        row = dict(next(r for r in rows if at(r, "boto3", "1.1")))
        row["symbol"] = "boto3.another"
        return [row]

    def two_now(r):
        if at(r, "boto3", "1.1"):
            r["n_changes"] = "2"
        return r

    got = variant("row-more", changes={"add": one_more},
                  releases={"change": two_now})
    check("a row too many on a held release: the run stops",
          (stops(got), got["stops"][0]["text"]),
          ([("rows_differ", "boto3", "1.1")],
           "held as analysed with 1 row(s), and the run finds 2: 1 row(s) "
           "are not held"))

    def onto_clean(rows):
        row = dict(next(r for r in rows if at(r, "boto3", "1.1")))
        row["version_from"], row["version_to"] = "1.1", "1.2"
        return [row]

    def broken_now(r):
        if at(r, "boto3", "1.2"):
            r["status"], r["n_changes"] = "analysed", "1"
        return r

    got = variant("clean-with-rows", changes={"add": onto_clean},
                  releases={"change": broken_now})
    check("a row where the data file holds a clean release: the run stops",
          (stops(got), got["stops"][0]["text"]),
          ([("rows_differ", "boto3", "1.2")],
           "held as analysed_clean with 0 row(s), and the run finds 1: 1 "
           "row(s) are not held"))

    held_row = dict.fromkeys(cr.COLS)
    held_row.update(message="m", score=-1)
    run_row = dict(held_row, old_value=float("nan"), new_value=float("nan"),
                   score=-1.0)
    check("an empty cell is one value, whether it comes as nothing or as "
          "not-a-number, and a score is a number, with a point or without",
          (cr.compare({("k",): held_row}, {("k",): run_row}),
           cr.norm(float("nan"), "old_value"), cr.norm(None, "score"),
           cr.norm(-1, "score"), cr.norm("x", "message")),
          (None, None, None, -1.0, "x"))

    def another_day(r):
        if at(r, "boto3", "2.0"):
            r["released_at"] = "2026-08-11"
        return r

    got = variant("another-day", releases={"change": another_day},
                  changes={"change": lambda r: {**r, "released_at":
                           "2026-08-11"} if at(r, "boto3", "2.0") else r})
    check("another date for a held release: the run stops",
          (stops(got), got["stops"][0]["text"]),
          ([("date_differs", "boto3", "2.0")],
           "the release's date is 2026-08-10 in the data file and "
           "2026-08-11 in the run"))


def case_reviewed(tmp, held_path, held, base):
    print("\n3b. A RELEASE ON THE REVIEWED LIST THAT IS HELD WITH A VERDICT")
    both = {("boto3", "1.1"), ("boto3", "1.2")}
    kept = {**held, "reviewed": {"boto3": ["1.1", "1.2"]}}
    files = catchup(tmp, "kept", kept, {"boto3": {"reviewed": {"1.1", "1.2"}}})
    # urllib3 1.1 is on the list in every case of this test: it is held
    # as unknown and comes out with rows (case 1).
    got = judged(files, held_path, reviewed=both | REVIEWED)
    check("the run left boto3 1.1 (analysed) and 1.2 (analysed_clean) as "
          "reviewed, and both are on the list: the run may be loaded, the "
          "two are named as kept and are not counted as not to be had",
          (got["may_be_loaded"], stops(got), got["not_analysed_again"],
           got["counted"], got["same"]["kept as held: on the reviewed list"],
           got["reviewed_used"]),
          (True, [], {"reviewed": [("boto3", "1.1", "analysed"),
                                   ("boto3", "1.2", "analysed_clean")]},
           [], 2, sorted(both | REVIEWED)))
    check("run.json of that run names the two lines it read",
          cr.read_run(files)["info"]["reviewed"], ["boto3 1.1", "boto3 1.2"])
    check("and the printed result says what they are",
          "       2  reviewed\n      boto3 1.1  (held as analysed)\n"
          "      boto3 1.2  (held as analysed_clean)" in cr.describe(got)
          and "2  kept as held: on the reviewed list" in cr.describe(got),
          True)

    published = cr.read_data_file(ri.BUNDLE)["releases"]
    check("every line of the repository's own list names a release the "
          "published data file holds, spelled as it is there",
          sorted(set(cr.get_accepted_releases()) - set(published)), [])

    got = judged(files, held_path, reviewed={("boto3", "1.2")} | REVIEWED)
    check("the same run, and 1.1 is not on the list now: it stops. A "
          "release is kept only as long as the list says so",
          (stops(got), got["stops"][0]["text"]),
          ([("not_reviewed", "boto3", "1.1")],
           "the run left this release as reviewed, and it is not named in "
           "ml/ingest/accepted_releases.txt now"))

    folder = tmp / "kept-unknown"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(base.out, folder)
    files = ri.RunFiles(folder)
    edit(files.releases, keep=lambda r: not (r["package"] == "urllib3"
                                             and r["version"] == "1.1"))
    edit(files.changes, keep=lambda r: not (r["package"] == "urllib3"
                                            and r["version_to"] == "1.1"))
    ri.append_rows(files.held_left, [
        {"package": "urllib3", "version": "1.1", "held_status": "unknown",
         "reason": "reviewed", "detail": ""}], ri.HELD_LEFT_COLS)
    got = judged(files, held_path)
    check("a release held without a verdict that a run's files leave as "
          "reviewed: there is nothing held to keep, and it stops",
          (stops(got), got["stops"][0]["text"]),
          ([("not_reviewed", "urllib3", "1.1")],
           "the run left this release as reviewed, and it is held as "
           "unknown: there is no verdict to keep"))

    def reword(r):
        if r["package"] == "boto3" and r["version_to"] == "1.1":
            r["explanation"] = r["explanation"].replace("removed", "taken out")
        return r

    folder = tmp / "listed-after"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(base.out, folder)
    files = ri.RunFiles(folder)
    edit(files.changes, change=reword)
    got = judged(files, held_path, reviewed=both | REVIEWED)
    check("a run made before the line was added compared the release, "
          "and its rows differ: the files hold those rows, so it stops, "
          "and says a new run would not",
          (stops(got), got["stops"][0]["text"]),
          ([("rows_differ", "boto3", "1.1")],
           "held as analysed with 1 row(s), and the run finds 1: rows on "
           "both sides differ in message (1). It is on the reviewed list "
           "now: a run started now leaves it as it is held"))
    way_out = "To keep what the data file holds for it, both sides\nname it"
    check("what is printed for rows that differ says how a release is "
          "kept; for another stop it does not",
          (way_out in cr.describe(got),
           way_out in cr.describe(judged(
               ri.RunFiles(tmp / "kept"), held_path,
               reviewed={("boto3", "1.2")} | REVIEWED))),
          (True, False))
    got = judged(base, held_path, reviewed=both | REVIEWED)
    check("the same with rows that are the same: as held, no stop, and "
          "the two lines are named as not needed by that run",
          (got["may_be_loaded"], got["reviewed_unused"]),
          (True, sorted(both)))


def case_no_verdict_any_more(tmp, held_path, held):
    print("\n4. A COMPARISON THAT WORKED AND NO LONGER DOES")
    files = catchup(tmp, "raises", held,
                    {"idna": {"griffe_raises": {"1.2"}},
                     "typing-extensions": {"griffe_raises": {"1.2"}}})
    got = judged(files, held_path)
    check("the comparison raises for a release held as clean: the run "
          "stops. For one held without a verdict it does not",
          (stops(got), got["stops"][0]["text"],
           got["not_analysed_again"]["griffe"]),
          ([("worked_before", "idna", "1.2")],
           "held as analysed_clean, and now the comparison raises: the "
           "comparison broke",
           [("idna", "1.2", "analysed_clean"),
            ("typing-extensions", "1.2", "no_baseline")]))
    files = catchup(tmp, "no-module", held, {"idna": {"no_module": True}})
    got = judged(files, held_path)
    check("a package with no module to import now: each release the "
          "data file has a verdict for stops the run, the one without "
          "does not",
          (stops(got), got["counted"]),
          ([("worked_before", "idna", v) for v in ("1.1", "1.2", "2.0")],
           []))


def case_the_run_itself(tmp, held_path, held, base):
    print("\n5. THE RUN ITSELF")

    def variant(label, info=None, drop_info=False, done=None, **edits):
        folder = tmp / label
        shutil.rmtree(folder, ignore_errors=True)
        shutil.copytree(base.out, folder)
        files = ri.RunFiles(folder)
        said = json.loads(files.info.read_text())
        if info:
            files.info.write_text(json.dumps({**said, **info}))
        if drop_info:
            files.info.unlink()
        if done is not None:
            files.done.write_text("".join(n + "\n" for n in done))
        for name, how in edits.items():
            edit(getattr(files, name), **how)
        return files

    got = [stops(judged(variant("no-info", drop_info=True), held_path)),
           stops(judged(variant("other-file", info={"held_sha256": "0" * 64}),
                        held_path)),
           stops(judged(variant("griffe", info={"griffe": "2.5.0"}),
                        held_path)),
           stops(judged(variant("python", info={"python": "3.13.1"}),
                        held_path)),
           stops(judged(variant("mode", info={"mode": ""}), held_path))]
    check("no run.json, another data file, another griffe, another "
          "Python, no mode: each stops the run",
          [[s[0] for s in g] for g in got],
          [["not_every_package", "not_from_the_data"], ["another_data_file"],
           ["not_pinned"], ["not_pinned"], ["not_from_the_data"]])
    check("Python 3.12 with any last number is the pinned one",
          stops(judged(variant("python-ok", info={"python": "3.12.16"}),
                       held_path)), [])

    got = judged(variant("not-done", done=NAMES[:4]), held_path)
    check("two packages are not done: the run is not finished, and only "
          "the finished ones are judged",
          (stops(got), got["stops"][0]["text"], got["packages_judged"]),
          ([("not_finished", "", "")],
           "the run is not finished: 2 of its 6 packages are not done "
           "(idna, urllib3)", 4))

    three = catchup(tmp, "three", held, names=NAMES[:3])
    got = judged(three, held_path)
    check("a run on three of the six packages: the data file's other "
          "three are left out, and the run stops",
          (stops(got), got["stops"][0]["text"]),
          ([("not_every_package", "", "")],
           "3 package(s) the data file holds are not among the run's 3 "
           "(certifi, idna, urllib3); with --partial only the run's "
           "packages are judged"))
    got = judged(three, held_path, partial=True)
    check("with --partial it is judged on its three packages and their "
          "11 held releases, and may be loaded",
          (got["may_be_loaded"], got["packages_judged"],
           got["held_releases"]), (True, 3, 11))

    got = judged(variant("disagree", changes={
        "keep": lambda r: not (r["package"] == "idna"
                               and r["version_to"] == "2.0")}), held_path)
    check("a row taken out of changes.csv only: the run's two files do "
          "not agree, and the run stops",
          [s[:2] for s in stops(got) if s[0] == "files_disagree"],
          [("files_disagree", "idna")])

    yanked = dict(TODAY)
    yanked["1.2"] = (th.DAYS["1.2"], "yanked")
    gone = catchup(tmp, "gone", held, {"packaging": {"today": yanked}})

    def left_variant(label, **how):
        folder = tmp / label
        shutil.rmtree(folder, ignore_errors=True)
        shutil.copytree(gone.out, folder)
        files = ri.RunFiles(folder)
        edit(files.held_left, **how)
        return stops(judged(files, held_path))

    def row(version, reason="download_failed", package="packaging",
            held_status="analysed"):
        return {"package": package, "version": version,
                "held_status": held_status, "reason": reason, "detail": ""}

    check("that run as it is may be loaded",
          stops(judged(gone, held_path)), [])
    check("a held release with no row and no reason; one with a row and "
          "a reason; one named twice; a release that is not held; a "
          "reason nobody knows: each stops the run",
          [left_variant("neither", keep=lambda r: r["version"] != "2.0"),
           left_variant("both", add=lambda rows: [row("1.1")]),
           left_variant("twice", add=lambda rows: [row("1.2", "yanked")]),
           left_variant("not-held", add=lambda rows: [row("2.1")]),
           left_variant("reason", change=lambda r: {
               **r, "reason": "weather"} if r["version"] == "1.2" else r)],
          [[("in_neither", "packaging", "2.0")],
           [("in_both", "packaging", "1.1")],
           [("left_twice", "packaging", "1.2")],
           [("left_not_held", "packaging", "2.1")],
           [("unknown_reason", "packaging", "1.2")]])

    def status(version, to):
        def change(r):
            if r["package"] == "idna" and r["version"] == version:
                r["status"], r["n_changes"], r["version_from"] = to, "", ""
            return r
        return change

    check("a held clean release written as no_baseline, or as "
          "analysis_failed: a run that starts from the data writes "
          "neither, and the run stops",
          [stops(judged(variant("lost", releases={
              "change": status("1.2", "no_baseline")}), held_path)),
           stops(judged(variant("failed", releases={
               "change": status("1.2", "analysis_failed")}), held_path))],
          [[("verdict_lost", "idna", "1.2")],
           [("not_a_result", "idna", "1.2")]])


def case_new_only(tmp, held_path, held):
    print("\n6. A --new-only RUN")
    files = catchup(tmp, "new-only", held, mode="new_only")
    got = judged(files, held_path)
    check("no held release is in its files: it may be loaded, with its "
          "twelve new releases",
          (got["may_be_loaded"], got["same"], got["new_releases"],
           files.held_left.exists()),
          (True, {"not looked at": 23}, {"analysed": 6, "analysed_clean": 6},
           False))

    folder = tmp / "new-only-touched"
    shutil.copytree(files.out, folder)
    touched = ri.RunFiles(folder)
    edit(touched.releases, add=lambda rows: [{
        "package": "boto3", "version": "2.0", "released_at": "2026-08-10",
        "status": "no_baseline", "n_changes": "", "version_from": ""}])
    got = judged(touched, held_path)
    check("a held release with a status in its files: it stops",
          (stops(got), got["stops"][0]["text"]),
          ([("held_touched", "boto3", "2.0")],
           "a --new-only run analyses no held release again, and this one "
           "has the status no_baseline in the run's files"))

    quiet = {v: TODAY[v] for v in list(th.HELD) + ["2.1"]}
    files = catchup(tmp, "quiet-night", held, mode="new_only", today=quiet)
    got = judged(files, held_path)
    check("a night on which nothing broke: no changes.csv, six clean "
          "releases, and the run may be loaded",
          (files.changes.exists(), got["may_be_loaded"], got["new_releases"],
           got["rows_in_the_run"]),
          (False, True, {"analysed_clean": 6}, 0))
    files = catchup(tmp, "nothing-new", held, mode="new_only",
                    today=HELD_ONLY)
    got = judged(files, held_path)
    check("a night on which nothing came out: only the packages, the "
          "list of the finished ones and run.json, and the run may be "
          "loaded",
          (sorted(p.name for p in files.out.iterdir()), got["may_be_loaded"],
           got["new_releases"]),
          (["done.txt", "packages.csv", "run.json"], True, {}))


# Two verdicts taken back: boto3 1.1 is analysed with one row, idna 1.2
# is analysed_clean.
TAKEN = {("boto3", "1.1"): "unknown", ("idna", "1.2"): "analysis_failed"}


@contextlib.contextmanager
def taking_back(held_path, taken=None):
    """The repository's list names `taken`, for this data file."""
    real = cr.get_taken_back, ri.get_taken_back
    sha = cr.sha256(held_path)
    cr.get_taken_back = ri.get_taken_back = lambda of: (
        dict(TAKEN if taken is None else taken) if of == sha else {})
    try:
        yield
    finally:
        cr.get_taken_back, ri.get_taken_back = real


def case_taken_back(tmp, held_path, base):
    print("\n6b. VERDICTS THAT ARE TAKEN BACK (NOTES §45)")
    with taking_back(held_path):
        data = cr.read_data_file(held_path)
        check("the two are read as the list says and without a change, and "
              "what the file has for them is kept apart",
              ([data["releases"][k] for k in sorted(TAKEN)],
               [data["statuses"][p][v] for p, v in sorted(TAKEN)],
               [k in data["changes"] for k in sorted(TAKEN)],
               {k: (was, n, len(rows)) for k, (was, n, rows)
                in data["taken_back"].items()}, cr.looked_at(data)),
              ([("unknown", 0, "2026-02-10"),
                ("analysis_failed", 0, "2026-03-10")],
               ["unknown", "analysis_failed"], [False, False],
               {("boto3", "1.1"): ("analysed", 1, 1),
                ("idna", "1.2"): ("analysed_clean", 0, 0)},
               {("boto3", "1.1")}))
        held = ri.read_held(held_path)
        # idna 1.2 cannot be compared, as it should not be.
        files = catchup(tmp, "taken", held,
                        {"idna": {"griffe_raises": {"1.2"}}})
        got = judged(files, held_path, reviewed=REVIEWED | cr.looked_at(data))
        check("a run finds a change in the first and none for the second: "
              "it may be loaded, the first is named as reviewed, and the "
              "second is as it is held",
              (stops(got), got["listed"]["unknown, now with rows, reviewed"],
               got["not_analysed_again"],
               got["same"]["analysis_failed, and not analysed again"]),
              ([], [("boto3", "1.1"), ("urllib3", "1.1")],
               {"griffe": [("idna", "1.2", "analysis_failed")]}, 1))
        check("the command takes the list by itself: only urllib3 1.1, "
              "which is on no list, stops it",
              (run_main(["--out", str(files.out), "--held",
                         str(held_path)])[0],
               [(s["why"], s["package"]) for s in json.loads(
                   (files.out / "check_run.json").read_text())["stops"]]),
              (1, [("first_rows", "urllib3")]))
        found = judged(catchup(tmp, "taken-found", held), held_path,
                       reviewed=REVIEWED | cr.looked_at(data))
        check("one taken back as failed that comes out clean: listed, and a "
              "load keeps it failed",
              (stops(found), ("idna", "1.2") in found["listed"][
                  "analysis_failed, now analysed_clean: a load keeps "
                  "analysis_failed until it is reviewed"]), ([], True))
        none = judged(catchup(tmp, "taken-none", held,
                              {"boto3": {"griffe_raises": {"1.1"}}}),
                      held_path, reviewed=REVIEWED | cr.looked_at(data)
                      | {("idna", "9.9")})
        check("one the run finds no verdict for stays unknown, and is not "
              "said to be a line of the reviewed list that nothing needed",
              (stops(none), ("boto3", "1.1", "unknown") in
               none["not_analysed_again"]["griffe"],
               none["reviewed_unused"]), ([], True, [("idna", "9.9")]))
        early = judged(base, held_path, reviewed=REVIEWED | cr.looked_at(data))
        check("a run that did not read the list stops",
              [s["text"] for s in early["stops"]
               if s["why"] == "another_list"],
              ["the run read another list of verdicts that are taken back "
               "than ml/ingest/taken_back.txt is now (0 lines then, 2 now)"])
    late = judged(files, held_path)
    check("and so does one that read a list which is gone",
          [s["why"] for s in late["stops"] if not s["package"]],
          ["another_list"])
    with taking_back(held_path, {("boto3", "1.0"): "unknown"}):
        code, _ = run_main(["--out", str(base.out), "--held", str(held_path)])
        check("a line for a release the file holds without a verdict: the "
              "command says so and ends",
              code, f"taken_back.txt names boto3 1.0, and {held_path} holds "
                    "no verdict for it")


def run_main(argv):
    old = sys.argv
    sys.argv = ["check_run.py"] + argv
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            cr.main()
        return None, out.getvalue()
    except SystemExit as e:
        return e.code, out.getvalue()
    finally:
        sys.argv = old


def case_command(tmp, held_path, held, base):
    print("\n7. THE COMMAND")
    code, printed = run_main(["--out", str(base.out), "--held",
                              str(held_path)])
    said = json.loads((base.out / "check_run.json").read_text())
    check("the run of case 1, with the repository's reviewed list (which "
          "does not name urllib3 1.1): exit code 1, the reason printed, "
          "and every list in check_run.json",
          (code, "STOP: 1 reason(s) not to load this run (1 first_rows)"
           in printed, "[first_rows] urllib3 1.1: held as unknown" in printed,
           "Nothing of this run is to be loaded." in printed,
           said["may_be_loaded"], [s["why"] for s in said["stops"]],
           said["held_releases"]),
          (1, True, True, True, False, ["first_rows"], 23))
    check("and what is as held, what differs and is allowed, and what is "
          "new are printed",
          ["      10  analysed, the same rows" in printed,
           "       1  unknown, now no_baseline" in printed,
           "      certifi 1.0" in printed,
           "NOT IN THE DATA FILE: 6 analysed, 6 analysed_clean" in printed],
          [True] * 4)

    three = tmp / "three"
    code, printed = run_main(["--out", str(three), "--held", str(held_path),
                              "--partial"])
    check("the run on three packages with --partial: exit code 0",
          (code, "THE RUN MAY BE LOADED." in printed,
           json.loads((three / "check_run.json").read_text())
           ["may_be_loaded"]),
          (0, True, True))
    code, printed = run_main(["--out", str(three), "--held", str(held_path)])
    check("and without it: exit code 1",
          (code, "[not_every_package]" in printed), (1, True))

    code, _ = run_main(["--out", str(tmp / "nowhere"), "--held",
                        str(held_path)])
    check("a folder with no run in it, and a data file that is not "
          "there: refused with a sentence",
          (str(code).endswith("no run was made in " + str(tmp / "nowhere")),
           run_main(["--out", str(three), "--held",
                     str(tmp / "missing.sqlite")])[0]),
          (True, f"--held: {tmp / 'missing.sqlite'} is not there"))


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = pathlib.Path(tmp_name).resolve()
        held_path = september(tmp)
        held = ri.read_held(held_path)
        base = case_all_can_be_had(tmp, held_path, held)
        case_not_analysed_again(tmp, held_path, held)
        case_rows_differ(tmp, held_path, held, base)
        case_reviewed(tmp, held_path, held, base)
        case_no_verdict_any_more(tmp, held_path, held)
        case_the_run_itself(tmp, held_path, held, base)
        case_new_only(tmp, held_path, held)
        case_taken_back(tmp, held_path, base)
        case_command(tmp, held_path, held, base)
    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. A run is let through only when what the "
          "data file holds\ncomes out of it as it is held.")


if __name__ == "__main__":
    main()
