"""
Does scripts/check_table.py let a load through only when it changes
nothing the table already has (NOTES §44)?

    python scripts/test_check_table.py

No database, no network, under a minute. The dataset is the small one of
scripts/test_check_run.py: six packages, 23 held releases, built into a
data file by the real builder. The table is what a load of the same
files left: its rows are made by the loader's own functions, without the
keys the loader has added to `detail` since, and its statuses are the
data file's. One release that has aged out of the data file is in the
table too, with two rows.

What is expected:

  the table against  the table holds every row of the file, the same,
  the data file      and every release with its status. Then, one thing
                     at a time: a row that is missing, a message, a
                     column, a score or a usage count that differs, an
                     export path or an older version that the table has
                     and has otherwise, a release that is missing, has
                     another date, another verdict or another count, a
                     row too many under a release the file compared:
                     each stops the load. What the table holds beyond
                     the file does not: the aged-out rows, a row with
                     no score yet, and another run's verdict, with its
                     rows, on a release the file did not compare. Each
                     is counted or listed.
  the run against    a run in which every release can be had: the ten
  the table          rows that are there are the same, seven are new,
                     and the one release that now has rows where the
                     table has none stops the load unless it is
                     reviewed. Then, one thing at a time: a column, a
                     score, a detail value that would change, a detail
                     key that would be lost, a verdict or a count that
                     would change, another older version or none where
                     the table names one, a row left behind under a
                     release of the data file, two files that do not
                     agree, files the loader refuses as older than the
                     table (rule D): each stops the load. A key the
                     load adds to `detail` does not, a first score does
                     not, and a row left behind outside the data file is
                     counted.
  after the load     the table as that load leaves it still holds the
                     data file (what became of the releases without a
                     verdict is listed), and the same run again changes
                     nothing.
  verdicts that      ml/ingest/taken_back.txt names two releases: while
  are taken back     the table has one of them as the data file does, the
                     load stops. It does not once they are taken back,
                     nor when a load has made something else of them
                     since. The statement that takes them back names each
                     with what the file has for it, and how many rows and
                     releases it must find.
  the command        reads the table in a read-only transaction, sends
                     nothing but SELECTs after that, and ends with 0 or
                     1 and check_table.json. The same run written
                     without the columns of NOTES §43 ends with 1 when
                     the table holds parameter lists, and with 0 when it
                     holds nothing that only newer files give.
  what is read       (NOTES §49) one line of every release, and whole
                     only the releases whose fingerprint is not the data
                     file's, that a run sends, or that are taken back.
                     Every judgement of this script is made twice, with
                     all rows read and with what is read now, and the
                     two answers are the same. With a PostgreSQL named
                     in CHECK_TABLE_TEST_DATABASE every table of this
                     script is put into it too, and read there: that
                     tests the SQL. Without one this is left out.
"""

import collections
import contextlib
import copy
import hashlib
import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import urllib.parse

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import check_run as cr  # noqa: E402
import check_table as ct  # noqa: E402
import ml.db as db  # noqa: E402
import ml.ingest.run_ingest as ri  # noqa: E402
import test_check_run as tc  # noqa: E402
from fixer.bundle import short_message  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


REVIEWED = {("urllib3", "1.1")}
# The keys the loader has added to `detail` since the table was loaded.
ADDED_SINCE = ("export_paths", "old_position", "new_position", "old_kind",
               "new_kind")


def stops(result):
    return sorted((s["why"], s["package"], s["version"])
                  for s in result["stops"])


CAPS = {"version_from": True, "sub_target": True, "inherited_by": True,
        "signatures": True}
# How the command begins: nothing is written, and what is read is the
# table as it was at one moment.
BEGINS = "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
# What says how much was read, and not what was found.
READING = ("releases_the_same_by_fingerprint", "releases_read_whole",
           "rows_read")
# Every table that was judged here, with what it was held to, and the
# judgements for which the two ways of reading did not agree.
JUDGED, apart = [], []


def both_ways(how, table, data, send):
    """`how` on the table with every row of it read, and on what
    read_table reads: one line for each release, and whole only some of
    them (NOTES §49). The answer has to be the same."""
    whole = {**table, "same": set(),
             "counts": collections.Counter(k[:2] for k in table["rows"])}
    some = ct.read_table(Conn(table), CAPS, data, send)
    a, b = how(whole), how(some)
    JUDGED.append((table, data, send))
    if ({k: v for k, v in a.items() if k not in READING}
            != {k: v for k, v in b.items() if k not in READING}):
        apart.append((stops(a), stops(b)))
    return a


def first(table, data, send=None):
    return both_ways(lambda t: ct.table_against_file(t, data), table, data,
                     send)


def second(table, send, data, accepted, newer=()):
    first(table, data, send)
    return both_ways(lambda t: ct.run_against_table(t, send, data, accepted,
                                                    newer),
                     table, data, send)


def september_table(tmp, data):
    """The table as the load of September left it."""
    send = ct.sending(cr.read_run(ri.RunFiles(tmp / "september")))
    rows = {}
    for key, row in send["rows"].items():
        if key[:2] == ("urllib3", "1.1"):
            continue                    # as in the data file: no rows
        rows[key] = {**row, "score": send["scores"][key],
                     "detail": {k: v for k, v in row["detail"].items()
                                if k not in ADDED_SINCE}}
    releases = {key: {"status": status, "n_changes": n, "day": day,
                      "version_from": None}
                for key, (status, n, day) in data["releases"].items()}
    # A release that has aged out of the data file, with its two rows.
    releases[("boto3", "0.9")] = {"status": "analysed", "n_changes": 2,
                                  "day": "2025-12-01", "version_from": None}
    for symbol in ("boto3.old_one", "boto3.old_two"):
        rows[("boto3", "0.9", symbol, "OBJECT_REMOVED", "")] = {
            "is_private": False, "module_depth": 1, "is_top_level": True,
            "in_dunder_all": False, "inherited_by": 0, "score": -1.0,
            "detail": {"griffe_message": "Public object was removed",
                       "griffe_kind": "OBJECT_REMOVED"}}
    return {"releases": releases, "rows": rows, "usage": {}}


def case_table_against_file(table, data):
    print("\n1. THE TABLE AGAINST THE DATA FILE")
    got = first(table, data)
    check("the table holds each of the file's ten rows, the same, and "
          "each of its 23 releases with its status",
          (got["stops"], got["file_rows"], got["file_rows_the_same"],
           got["file_rows_differ"], got["releases_same"],
           got["releases_became"]),
          ([], 10, 10, {},
           {"analysed, the same": 10, "analysed_clean, the same": 4,
            "analysis_failed, the same": 2, "no_baseline, the same": 5,
            "unknown, the same": 2}, {}))
    check("the two rows of the release that aged out of the file are "
          "counted, and stop nothing",
          (got["table_rows"], got["table_releases"],
           got["rows_on_releases_the_file_does_not_hold"],
           got["releases_the_file_does_not_hold_with_rows"],
           got["releases_the_file_does_not_hold"]),
          (12, 24, 2, 1, 1))

    row = ("boto3", "1.1", "boto3.gone", "OBJECT_REMOVED", "")
    rel = ("boto3", "1.1")

    def changed(how, what=None):
        other = copy.deepcopy(table)
        how(other)
        got = first(other, data)
        if what is not None:
            return stops(got), got[what]
        return stops(got), got["file_rows_differ"]

    def at(key, **values):
        return lambda t: t["rows"][key].update(values)

    def detail(key, **values):
        return lambda t: t["rows"][key]["detail"].update(values)

    def release(key, **values):
        return lambda t: t["releases"][key].update(values)

    check("a row of the file that the table does not have stops the load",
          changed(lambda t: t["rows"].pop(row)),
          ([("row_missing", "boto3", "1.1")],
           {"the row is not in the table": 1}))
    check("another message, another is_private, module depth, "
          "inherited_by or score: each stops it and is named",
          [changed(detail(row, griffe_message="something else"))[1],
           changed(at(row, is_private=True))[1],
           changed(at(row, module_depth=5))[1],
           changed(at(row, inherited_by=2))[1],
           changed(at(row, score=-2.0))[1]],
          [{"message": 1}, {"is_private": 1}, {"module_depth": 1},
           {"inherited_by": 1}, {"score": 1}])
    check("two scores are the same as numbers, with a point or without; "
          "a score and no score are not, and no score twice is",
          [ct.same_number(a, b) for a, b in (
              (-1, -1.0), (-1.0, -1.0 + 1e-12), (-1.0, -2.0), (None, -1.0),
              (-1.0, None), (None, None))],
          [True, True, False, False, False, True])
    check("a row with no score in the table yet stops nothing and is "
          "counted: the load gives it its first",
          changed(at(row, score=None),
                  "file_rows_without_a_score_in_the_table"), ([], 1))
    check("export paths in the table that are not the file's stop it; "
          "the file's own do not",
          [changed(detail(row, export_paths=["boto3.other"]))[0],
           changed(detail(row, export_paths=[]))[0]],
          [[("row_differs", "boto3", "1.1")], []])
    check("an older version in the table that is not the file's stops "
          "it; the file's own does not",
          [changed(release(rel, version_from="0.9"))[0],
           changed(release(rel, version_from="1.0"))[0]],
          [[("row_differs", "boto3", "1.1")], []])
    check("a usage count in the table where the file has none stops it, "
          "for the symbol's own count and for the most over its paths",
          changed(lambda t: t["usage"].update({"boto3.gone": 3}))[1],
          {"user_count": 1, "alias_user_count": 1})

    check("a release of the file that the table does not have; another "
          "date; another verdict; another count: each stops the load",
          [changed(lambda t: t["releases"].pop(("idna", "1.2")))[0],
           changed(release(("idna", "1.2"), day="2026-03-11"))[0],
           changed(release(("idna", "1.2"), status="analysed"))[0],
           changed(release(("idna", "1.1"), n_changes=2))[0]],
          [[("release_missing", "idna", "1.2")],
           [("date_differs", "idna", "1.2")],
           [("verdict_differs", "idna", "1.2")],
           [("verdict_differs", "idna", "1.1")]])

    def one_more(t):
        t["rows"][("boto3", "1.1", "boto3.extra", "OBJECT_REMOVED", "")] = (
            copy.deepcopy(t["rows"][row]))

    check("a row too many under a release the file compared stops it",
          changed(one_more)[0], [("rows_not_in_file", "boto3", "1.1")])

    def rows_under(key):
        def how(t):
            t["rows"][(*key, "x.y", "OBJECT_REMOVED", "")] = copy.deepcopy(
                t["rows"][row])
        return how

    check("rows under a release the table holds without a verdict are "
          "the table's own affair: counted, and no stop",
          [changed(rows_under(("boto3", "1.0")), key) for key in
           ("rows_under_releases_without_a_verdict",
            "releases_without_a_verdict_with_rows")],
          [([], 1), ([], [("boto3", "1.0")])])

    def became(key, status, rows=0):
        def how(t):
            t["releases"][key].update(status=status, n_changes=rows)
            if rows:
                rows_under(key)(t)
        return how

    def all_of(*hows):
        def how(t):
            for h in hows:
                h(t)
        return how

    check("a release the file did not compare may have any status in the "
          "table, another run's verdict with its rows among them (the "
          "first release of a window, whose verdict an earlier run "
          "made): none stops the load, each is listed by what it is in "
          "the file and in the table",
          changed(all_of(became(("boto3", "1.0"), "analysed", 1),
                         became(("packaging", "1.0"), "analysed_clean"),
                         became(("certifi", "1.0"), "no_baseline"),
                         became(("urllib3", "1.1"), "analysed", 1),
                         became(("urllib3", "1.2"), "analysed_clean")),
                  "releases_became"),
          ([], {"analysis_failed, analysed_clean in the table":
                    [("urllib3", "1.2")],
                "no_baseline, analysed in the table": [("boto3", "1.0")],
                "no_baseline, analysed_clean in the table":
                    [("packaging", "1.0")],
                "unknown, analysed in the table": [("urllib3", "1.1")],
                "unknown, no_baseline in the table": [("certifi", "1.0")]}))
    check("and the rows under such a verdict are not rows without one",
          changed(all_of(became(("boto3", "1.0"), "analysed", 1),
                         became(("urllib3", "1.1"), "analysed", 1)),
                  "rows_under_releases_without_a_verdict"), ([], 0))


def case_run_against_table(tmp, table, data, held):
    print("\n2. THE RUN AGAINST THE TABLE")
    files = tc.catchup(tmp, "all", held)
    send = ct.sending(cr.read_run(files))
    got = second(table, send, data, set())
    check("a run in which every release can be had: the ten rows that "
          "are there are the same and seven are new; fourteen verdicts "
          "and four first releases are as they were, twelve releases are "
          "new",
          got["counts"],
          {"rows that are there, the same": 10, "rows that are new": 7,
           "releases with a verdict, the same": 14,
           "releases held as no_baseline, the same": 4,
           "releases that are new: analysed": 6,
           "releases that are new: analysed_clean": 6})
    check("what becomes of the releases the table holds without a verdict "
          "is listed: two that had failed are kept by the loader",
          got["listed"],
          {"analysis_failed in the table, analysed_clean in the run: the "
           "load keeps analysis_failed (rule C)": [("urllib3", "1.2")],
           "analysis_failed in the table, no_baseline in the run: the "
           "load keeps analysis_failed (rule C)":
               [("typing-extensions", "1.1")],
           "no_baseline in the table, analysed_clean in the run":
               [("typing-extensions", "1.2")],
           "unknown in the table, no_baseline in the run":
               [("certifi", "1.0")]})
    check("the release that has rows now and none in the table stops the "
          "load, and does not when it is reviewed",
          (stops(got),
           stops(second(table, send, data, REVIEWED)),
           second(table, send, data, REVIEWED)["listed"]
           ["unknown in the table, now with rows, reviewed"]),
          ([("first_rows", "urllib3", "1.1")], [], [("urllib3", "1.1")]))
    check("it would send 17 rows and 35 releases",
          (got["rows_sent"], got["releases_sent"]), (17, 35))
    check("and it says what each row that is there was held to: every "
          "key of its detail in the table, and how many of the rows are "
          "in __all__",
          (got["detail_keys_held_to"], got["rows_there_in_dunder_all"],
           got["detail_keys_added"]),
          ({"griffe_kind": 10, "griffe_message": 10, "parameter": 6}, 0, {}))

    row = ("boto3", "1.1", "boto3.gone", "OBJECT_REMOVED", "")

    def changed(how, what="stops"):
        other = copy.deepcopy(table)
        how(other)
        got = second(other, send, data, REVIEWED)
        return stops(got) if what == "stops" else got[what]

    def at(key, **values):
        return lambda t: t["rows"][key].update(values)

    def detail(key, **values):
        return lambda t: t["rows"][key]["detail"].update(values)

    def release(key, **values):
        return lambda t: t["releases"][key].update(values)

    check("a column the load would change (in_dunder_all, is_top_level, "
          "is_private, the module depth, inherited_by), or a score: each "
          "stops it",
          [changed(at(row, **{c: v})) for c, v in (
              ("in_dunder_all", True), ("is_top_level", False),
              ("is_private", True), ("module_depth", 4),
              ("inherited_by", 3), ("score", -3.0))],
          [[("row_would_change", "boto3", "1.1")]] * 6)
    said = second(
        (lambda t: (at(row, in_dunder_all=True)(t), t)[1])(
            copy.deepcopy(table)), send, data, REVIEWED)["stops"][0]
    check("and the stop says what the table has and what the load brings",
          (said["text"], said["was"], said["now"]),
          ("boto3.gone OBJECT_REMOVED: another in_dunder_all",
           {"in_dunder_all": True}, {"in_dunder_all": False}))
    both = copy.deepcopy(table)
    both["rows"][row]["in_dunder_all"] = True
    sent = copy.deepcopy(send)
    sent["rows"][row]["in_dunder_all"] = True
    got = second(both, sent, data, REVIEWED)
    check("a row that is in __all__ in the table and in the run is the "
          "same, and is counted as such",
          (stops(got), got["rows_there_in_dunder_all"]), ([], 1))
    check("a value of `detail` that would change, and a key that would be "
          "lost (the deprecation keys among them): each stops it",
          [changed(detail(row, griffe_message="worded otherwise")),
           changed(detail(row, deprecated_before=True,
                          was_deprecated_in="1.0"))],
          [[("row_would_change", "boto3", "1.1")]] * 2)

    def without_kind(t):
        del t["rows"][row]["detail"]["griffe_kind"]

    check("a key the load adds to `detail` stops nothing and is counted; "
          "a row with no score yet gets its first",
          [changed(without_kind), changed(without_kind, "detail_keys_added"),
           changed(at(row, score=None)),
           changed(at(row, score=None), "counts").get(
               "rows that are there and get their first score")],
          [[], {"griffe_kind": 1}, [], 1])

    check("a verdict that would change, a count that would, and another "
          "older version than the table says: each stops it",
          [changed(release(("boto3", "1.2"), status="analysed", n_changes=1)),
           changed(release(("boto3", "1.1"), n_changes=2)),
           changed(release(("boto3", "2.0"), version_from="1.1")),
           changed(release(("boto3", "2.0"), version_from="1.2"))],
          [[("verdict_would_change", "boto3", "1.2")],
           [("verdict_would_change", "boto3", "1.1")],
           [("older_version_would_change", "boto3", "2.0")], []])

    silent, named = copy.deepcopy(send), copy.deepcopy(table)
    silent["releases"][("boto3", "1.2")]["version_from"] = None
    release(("boto3", "1.2"), version_from="1.1")(named)
    got = second(named, silent, data, REVIEWED)
    check("a run that does not say what a release was compared with, where "
          "the table does: the load would empty it, and that stops it. "
          "Where the table does not say either, nothing does",
          (stops(got), got["stops"][0]["text"],
           stops(second(table, silent, data, REVIEWED))),
          ([("older_version_would_change", "boto3", "1.2")],
           "the table says the release was compared with 1.1, the run does "
           "not say with what", []))

    def one_more(key):
        def how(t):
            t["rows"][(*key, "boto3.extra", "OBJECT_REMOVED", "")] = (
                copy.deepcopy(t["rows"][row]))
        return how

    check("a row the table has under a release of the data file that the "
          "run does not find stops it",
          changed(one_more(("boto3", "1.1"))),
          [("rows_left_behind", "boto3", "1.1")])

    def outside(t):
        # A release the data file does not hold, already in the table
        # with the run's verdict and one row more than the run finds.
        t["releases"][("boto3", "2.2")] = {
            "status": "analysed", "n_changes": 1, "day": "2026-11-10",
            "version_from": None}
        one_more(("boto3", "2.2"))(t)

    check("under a release outside the data file it is counted and stops "
          "nothing",
          [changed(outside),
           changed(outside, "rows_left_behind_outside_the_file"),
           changed(outside, "releases_with_rows_left_behind")],
          [[], 1, [("boto3", "2.2")]])

    apart = dict(send, disagree={"idna": (1, 0, 0)})
    check("a run whose two files do not agree on a package stops it",
          stops(second(table, apart, data, REVIEWED)),
          [("files_disagree", "idna", "")])
    older = dict(send, lacks=["releases.csv has no column version_from"])
    newer = ["the two positions of 2 moved parameter(s)",
             "3 parameter list(s)"]
    got = second(table, older, data, REVIEWED, newer)
    check("files from before the columns of §43, over a table that holds "
          "what only newer files give: the load would refuse them (rule "
          "D), and the check says so first. Over a table that holds none "
          "of it they stop nothing. The run of this test lacks no column",
          (stops(got), got["stops"][0]["text"],
           stops(second(table, older, data, REVIEWED, [])),
           send["lacks"]),
          ([("older_files", "", "")],
           "releases.csv has no column version_from. The table holds the "
           "two positions of 2 moved parameter(s); 3 parameter list(s), "
           "and the load refuses such files (rule D, NOTES §44.5)",
           [], []))
    check("a verdict the table has and the run's files call not compared "
          "is listed as kept, and stops nothing",
          (lambda got: (stops(got), got["listed"].get(
              "a verdict the table keeps (rule B)")))(
              second(table, dict(send, releases={
                  **send["releases"], ("boto3", "1.2"): {
                      "status": "no_baseline", "n_changes": 0,
                      "version_from": None, "day": "2026-03-10"}}), data,
                  REVIEWED)),
          ([], [("boto3", "1.2")]))
    return send


def case_after_the_load(table, data, send):
    print("\n3. AFTER THE LOAD")
    after = copy.deepcopy(table)
    for key, row in send["rows"].items():
        after["rows"][key] = {**row, "score": send["scores"][key]}
    kept_failed = {("typing-extensions", "1.1"), ("urllib3", "1.2")}
    for key, r in send["releases"].items():
        if key in kept_failed:
            continue                    # rule C
        after["releases"][key] = {
            "status": r["status"], "n_changes": r["n_changes"],
            "day": r["day"], "version_from": r["version_from"]}
    got = first(after, data)
    check("the table as the load leaves it still holds the data file, "
          "and what became of the releases without a verdict is listed",
          (got["stops"], got["file_rows_the_same"], got["releases_became"]),
          ([], 10,
           {"no_baseline, analysed_clean in the table":
                [("typing-extensions", "1.2")],
            "unknown, analysed in the table": [("urllib3", "1.1")],
            "unknown, no_baseline in the table": [("certifi", "1.0")]}))
    got = second(after, send, data, REVIEWED)
    check("the same run again: every row is there and the same, nothing "
          "is new, and nothing stops",
          (got["stops"], got["counts"], got["detail_keys_added"]),
          ([], {"rows that are there, the same": 17,
                "releases with a verdict, the same": 28,
                "releases held as no_baseline, the same": 5}, {}))


class Answer(list):
    """Rows, with the two ways the loader's own questions read them."""

    def scalar(self):
        return self[0][0] if self else None

    def fetchall(self):
        return list(self)


def fingerprint(table, key):
    """What the database answers for a release's rows (ct.prints_sql),
    written here a second time: eleven values of a row, each with its
    length before it, the rows in the order of their keys."""
    said = []
    for full, r in sorted(((k, r) for k, r in table["rows"].items()
                           if k[:2] == key), key=lambda kr: kr[0]):
        paths = r["detail"].get("export_paths") or []
        used = [table["usage"].get(s, 0) for s in (full[2], *paths)]
        for v in (full[2], full[3], full[4],
                  short_message(full[3], r["detail"]["griffe_message"]),
                  "1" if r["is_private"] else "0", str(r["module_depth"]),
                  str(r["inherited_by"]), ";".join(paths),
                  "" if r["score"] is None else "%.9f" % r["score"],
                  str(used[0]), str(max(used))):
            said.append("%d:%s" % (len(v), v))
    return hashlib.sha256("".join(said).encode()).hexdigest()


class Conn:
    """A connection that answers the four reads and records what it is
    sent. `lists` is how many parameter lists its table holds, for the
    loader's rule D."""

    def __init__(self, table, lists=0):
        self.table, self.sql, self.lists = table, [], lists
        self.ids = {key: i for i, key in enumerate(table["releases"], 1)}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, stmt, params=None):
        sql = " ".join(str(stmt).split())
        self.sql.append(sql)
        if "FROM signature_change" in sql:
            return Answer([(self.lists,)])
        if "'old_position'" in sql:
            return Answer([(sum("old_position" in r["detail"] for r in
                                self.table["rows"].values()),)])
        if "r.version_from IS NOT NULL" in sql:
            return Answer(k for k, r in self.table["releases"].items()
                          if r["status"] == "analysed_clean"
                          and r["version_from"] is not None)
        if "FROM release r JOIN package p" in sql:
            return [(self.ids[k], k[0], k[1], r["status"], r["n_changes"],
                     r["day"] or None, r["version_from"])
                    for k, r in self.table["releases"].items()]
        if "GROUP BY b.release_id" in sql:
            n = collections.Counter(k[:2] for k in self.table["rows"])
            return [(self.ids[k], n[k], fingerprint(self.table, k))
                    for k in n]
        if "FROM breakage b" in sql:
            self.version, self.whole = params["v"], params["whole"]
            return [(k[0], k[1], k[2], k[3], k[4] or None, r["is_private"],
                     r["module_depth"], r["is_top_level"], r["in_dunder_all"],
                     r["inherited_by"],
                     json.dumps(r["detail"]) if i % 2 else r["detail"],
                     r["score"])
                    for i, (k, r) in enumerate(self.table["rows"].items())
                    if "= ANY(:whole)" not in sql
                    or self.ids[k[:2]] in params["whole"]]
        if "FROM usage_index" in sql:
            return [(s, n) for s, n in self.table["usage"].items()
                    if "= ANY(:names)" not in sql or s in params["names"]]
        return []


class Engine:
    def __init__(self, conn):
        self.conn = conn

    def connect(self):
        return self.conn


def run_command(held_path, folder, table, lists=0, options=()):
    """The command on a run's folder, with `table` for the database:
    (exit code, what was printed, the connection)."""
    conn = Conn(table, lists)
    real = (db.connect, db.check_schema, sys.argv)
    db.connect = lambda: Engine(conn)
    db.check_schema = lambda c, lossy: CAPS
    sys.argv = ["check_table.py", "--out", str(folder), "--held",
                str(held_path), *options]
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            ct.main()
        code = None
    except SystemExit as e:
        code = e.code
    finally:
        db.connect, db.check_schema, sys.argv = real
    return code, out.getvalue(), conn


def case_command(tmp, table, held_path):
    print("\n4. THE COMMAND")

    def run(folder, table, lists=0):
        return run_command(held_path, folder, table, lists)

    code, printed, conn = run(tmp / "all", table)
    said = json.loads((tmp / "all" / "check_table.json").read_text())
    check("the run of case 2 with the repository's reviewed list: exit "
          "code 1, the reason printed, and every list in check_table.json",
          (code, "STOP: 1 reason(s) not to load (1 first_rows)" in printed,
           "[first_rows] urllib3 1.1: the table holds unknown" in printed,
           "Nothing is to be loaded." in printed, said["may_be_loaded"],
           [s["why"] for s in said["run_against_table"]["stops"]],
           said["table_against_file"]["file_rows_the_same"]),
          (1, True, True, True, False, ["first_rows"], 10))
    check("the transaction is made read-only before anything is read, "
          "and nothing but SELECTs follows",
          (conn.sql[0], [q.split()[0] for q in conn.sql[1:]]),
          (BEGINS, ["SELECT"] * 4))
    check("the report names what was compared, in_dunder_all and the "
          "keys of detail among it",
          "  each row that is there was held to the table in is_private, "
          "module_depth, is_top_level, in_dunder_all, inherited_by (0 of "
          "them are in __all__),\n  and in every key its detail has in the "
          "table: griffe_kind (10), griffe_message (10), parameter (6)"
          in printed, True)
    check("both parts are printed",
          ["10 of the data file's 10 rows are in the table and the same"
           in printed,
           "       0  releases have the file's rows by their fingerprint; "
           "the 10 rows\n          of 10 others were read" in printed,
           "2 rows on 1 releases the data file does not hold" in printed,
           "the load would send 17 rows and 35 releases" in printed,
           "      10  rows that are there, the same" in printed],
          [True] * 5)

    code, printed, _ = run(tmp / "three", table)
    check("the run on three packages, which has nothing to stop on: exit "
          "code 0",
          (code, "THE LOAD MAY RUN." in printed,
           json.loads((tmp / "three" / "check_table.json").read_text())
           ["may_be_loaded"]),
          (0, True, True))

    # The same run, written the way a run before 26 Dec wrote it.
    old = tmp / "older"
    shutil.copytree(tmp / "three", old)
    for name, gone in (("changes.csv", ["old_position", "new_position",
                                        "moved_to"]),
                       ("releases.csv", ["version_from"])):
        pd.read_csv(old / name, dtype=str, keep_default_na=False).drop(
            columns=gone).to_csv(old / name, index=False)
    code, printed, conn = run(old, table, lists=3)
    check("without the columns of §43, over a table with three parameter "
          "lists: exit code 1, and the reason is the loader's; the three "
          "questions are asked after the transaction was made read-only, "
          "and are SELECTs",
          (code, "STOP: 1 reason(s) not to load (1 older_files)" in printed,
           "[older_files] releases.csv has no column version_from; "
           "changes.csv has no columns old_position and new_position. The "
           "table holds 3 parameter list(s), and the load refuses such "
           "files" in printed,
           conn.sql[0], [q.split()[0] for q in conn.sql[1:]]),
          (1, True, True, BEGINS, ["SELECT"] * 7))
    code, printed, _ = run(old, table)
    check("over a table that holds nothing only newer files give: exit "
          "code 0", (code, "THE LOAD MAY RUN." in printed), (0, True))


def case_taken_back(tmp, table, held_path):
    print("\n5. VERDICTS THAT ARE TAKEN BACK (NOTES §45)")
    check("nothing on the list: the statement says so",
          ct.taking_back(cr.read_data_file(held_path)),
          "-- Nothing is taken back from this data file.")
    with tc.taking_back(held_path):
        data = cr.read_data_file(held_path)
        files = tc.catchup(tmp, "taken-table", ri.read_held(held_path),
                           {"idna": {"griffe_raises": {"1.2"}}})
        accepted = REVIEWED | cr.looked_at(data)
        text = ct.taking_back(data)
    send = ct.sending(cr.read_run(files))
    row = ("boto3", "1.1", "boto3.gone", "OBJECT_REMOVED", "")

    def judged(how=lambda t: None):
        other = copy.deepcopy(table)
        how(other)
        return (stops(first(other, data)),
                stops(second(other, send, data, accepted)))

    def taken(t):
        t["rows"].pop(row)
        t["releases"][("boto3", "1.1")].update(status="unknown", n_changes=0)
        t["releases"][("idna", "1.2")].update(status="analysis_failed")

    def loaded(t):
        taken(t)
        t["releases"][("boto3", "1.1")].update(
            status="analysed", n_changes=1, version_from="1.0")
        t["rows"][row] = {**send["rows"][row], "score": send["scores"][row],
                          "detail": {**send["rows"][row]["detail"]}}

    both = [("not_taken_back", "boto3", "1.1"),
            ("not_taken_back", "idna", "1.2")]
    check("the table has both as the data file has them: each stops the "
          "load", judged()[0], both)
    check("one of the two is taken back, the other still stops it",
          judged(lambda t: t["releases"][("idna", "1.2")].update(
              status="analysis_failed"))[0], both[:1])
    check("both are: the table holds what the file does, and the run may "
          "be loaded", judged(taken), ([], []))
    used, counted = copy.deepcopy(data), copy.deepcopy(table)
    used["taken_back"][row[:2]][2][row].update(user_count=3,
                                               alias_user_count=3)
    counted["usage"]["boto3.gone"] = 3
    check("a row with a usage count, in the file and in the table: as the "
          "file has it, so that stops the load too",
          stops(first(counted, used)), both)

    def other_row(t):
        loaded(t)
        t["rows"][(*row[:2], "boto3.other", *row[3:])] = t["rows"].pop(row)

    def one_more_row(t):
        loaded(t)
        t["releases"][("boto3", "1.1")]["n_changes"] = 2
        t["rows"][(*row[:2], "boto3.other", *row[3:])] = t["rows"][row]

    def other_value(t):
        loaded(t)
        t["rows"][row]["inherited_by"] = 3

    def clean(t):
        taken(t)
        t["releases"][("boto3", "1.1")]["status"] = "analysed_clean"

    check("a load has given the release a verdict since: with a row under "
          "another name, with the row and one more, with the row and another "
          "value in it, or none. It is not as it was, and nothing stops here",
          [judged(how)[0] for how in (other_row, one_more_row, other_value,
                                      clean)],
          [[], [], [], []])
    before, after = copy.deepcopy(table), copy.deepcopy(table)
    taken(after)
    with tc.taking_back(held_path):
        said = []
        for t in (before, after):
            code, _, _ = run_command(held_path, files.out, t)
            said.append((code, sorted({
                (s["why"], s["package"]) for part in json.loads(
                    (files.out / "check_table.json").read_text()).values()
                if isinstance(part, dict) for s in part["stops"]})))
    check("the command takes the list by itself: once the verdicts are "
          "taken back only urllib3 1.1, which is on no list, stops it",
          said, [(1, [("first_rows", "urllib3"), ("not_taken_back", "boto3"),
                      ("not_taken_back", "idna")]),
                 (1, [("first_rows", "urllib3")])])
    lines = [x.strip().rstrip(",") for x in text.splitlines()
             if x.strip().startswith("(")]
    check("the statement: each release with what the file has for it and "
          "what it becomes, and what has to be found",
          (lines, text.splitlines()[0],
           "IF rows_gone <> 1 OR releases_changed <> 2 THEN" in text,
           text.count("r.analysis_status = t.was AND r.n_changes = "
                      "t.n_changes")),
          (["('boto3', '1.1', 'analysed', 1, 'unknown')",
            "('idna', '1.2', 'analysed_clean', 0, 'analysis_failed')"],
           "-- 2 releases, 1 rows. A restore point first.", True, 2))
    real, sys.argv = sys.argv, ["check_table.py", "--held", str(held_path),
                                "--out", str(tmp / "nowhere"), "--taken-back"]
    connect, db.connect = db.connect, None
    out = io.StringIO()
    try:
        with tc.taking_back(held_path), contextlib.redirect_stdout(out):
            ct.main()
    finally:
        sys.argv, db.connect = real, connect
    check("--taken-back prints it, and asks for no run and no database",
          out.getvalue(), text + "\n")


def case_reading(table, data):
    print("\n6. WHAT IS READ (NOTES §49)")
    row = ("boto3", "1.1", "boto3.gone", "OBJECT_REMOVED", "")
    held = data["changes"][("boto3", "1.1")]

    def read(how=lambda t: None, send=None, data=data):
        other = copy.deepcopy(table)
        how(other)
        JUDGED.append((other, data, send))
        conn = Conn(other)
        got = ct.read_table(conn, CAPS, data, send)
        return got, {k[:2] for k in got["rows"]}, conn

    got, _, conn = read(send={"releases": table["releases"]})
    check("of releases a run sends the table is read as it is: the rows "
          "with their detail (as text or as an object) and path length's "
          "score",
          (got["releases"] == table["releases"], got["rows"]
           == table["rows"], got["same"], conn.version, len(conn.sql)),
          (True, True, set(), "path-length", 4))
    got, _, conn = read()
    check("a table that has the file's ten rows: their ten releases are "
          "the same by the fingerprint, and no row and no count is read. "
          "How many rows a release has is known of each, of the one that "
          "aged out too",
          (got["same"] == set(data["changes"]), got["rows"], conn.whole,
           got["usage"], len(got["counts"]), got["counts"][("boto3", "0.9")]),
          (True, {}, [], {}, 11, 2))

    def other_depth(t):
        t["rows"][row]["module_depth"] = 5

    def counted(t):
        t["usage"].update({"boto3.gone": 3, "boto3.api.gone": 7, "x.y": 9})

    got, whole, conn = read(other_depth)
    check("one row that is another: its release is read whole, and no "
          "other",
          (whole, len(got["same"]), len(conn.whole)),
          ({("boto3", "1.1")}, 9, 1))
    check("and only the counts it is held to are asked for",
          read(counted)[0]["usage"], {"boto3.gone": 3})

    # A row of the file that has an export path, and the table with and
    # without it.
    path = copy.deepcopy(data)
    path["changes"][("boto3", "1.1")][row].update(
        export_paths="boto3.api.gone", user_count=3, alias_user_count=7)

    def with_path(t):
        counted(t)
        t["rows"][row]["detail"]["export_paths"] = ["boto3.api.gone"]

    check("the table has the file's export path and the counts of both "
          "names: the same by the fingerprint. While the table has no "
          "export paths the release is read, and nothing stops",
          [(whole, stops(ct.table_against_file(got, path))) for got, whole, _
           in (read(with_path, data=path), read(counted, data=path))],
          [(set(), []), ({("boto3", "1.1")}, [])])

    # A release with six rows: two that differ in the parameter alone,
    # names that a dictionary sorts otherwise than their characters'
    # numbers do, a long value, and a row with two export paths. The table
    # gives them in another order than the file.
    more, grown = copy.deepcopy(data), copy.deepcopy(table)
    for symbol, kind, sub, said, paths in (
            ("boto3.a", "PARAMETER_REMOVED", "b", "1", []),
            ("boto3.a", "PARAMETER_REMOVED", "C", "2", []),
            ("boto3._a", "OBJECT_REMOVED", "", "3",
             ["boto3.pub.a", "boto3.api.a"]),
            ("boto3.Zed", "ATTRIBUTE_CHANGED_VALUE", "",
             "Attribute value was changed: " + "\u00e9" * 3000, []),
            ("boto3.\u00e9", "OBJECT_REMOVED", "", "5", [])):
        key = ("boto3", "1.1", symbol, kind, sub)
        more["changes"][key[:2]][key] = {
            **held[row], "symbol": symbol, "kind": kind, "sub_target": sub,
            "message": short_message(kind, said),
            "export_paths": ";".join(paths)}
        grown["rows"][key] = copy.deepcopy(table["rows"][row])
        grown["rows"][key]["detail"].update(
            griffe_message=said, griffe_kind=kind,
            **({"export_paths": paths} if paths else {}))
    more["releases"][("boto3", "1.1")] = (
        "analysed", 6, data["releases"][("boto3", "1.1")][2])
    grown["releases"][("boto3", "1.1")]["n_changes"] = 6
    grown["rows"] = dict(reversed(grown["rows"].items()))
    check("a release with six rows that the table gives in another order, "
          "a long value and two export paths among them: the same by the "
          "fingerprint, and nothing stops",
          (read(lambda t: t.update(grown), data=more)[1],
           stops(first(grown, more))), (set(), []))

    def without_verdict(t):
        t["rows"][("boto3", "1.0", *row[2:])] = copy.deepcopy(t["rows"][row])

    check("rows under a release the file has no verdict for are counted "
          "and not read",
          (lambda got: (got[1], got[0]["counts"][("boto3", "1.0")]))(
              read(without_verdict)), (set(), 1))

    def older(version):
        return lambda t: t["releases"][("boto3", "1.1")].update(
            version_from=version)

    check("the version a release was compared with stands on the release: "
          "the file's own or none is the same, and another is read",
          [read(older(v))[1] for v in (None, "1.0", "0.9")],
          [set(), set(), {("boto3", "1.1")}])

    plain = ct.print_of(held)

    def altered(**values):
        return ct.print_of({row: {**held[row], **values}})

    got = {name: altered(**{name: value}) for name, value in (
        ("symbol", "boto3.gone2"), ("kind", "OBJECT_CHANGED_KIND"),
        ("sub_target", "x"), ("message", "another"), ("is_private", 1),
        ("module_depth", 7), ("inherited_by", 7),
        ("export_paths", "boto3.api.gone"), ("score", -7.0),
        ("user_count", 7), ("alias_user_count", 7))}
    check("each of the eleven values of a row changes the fingerprint, "
          "each to another one, and so does a second row",
          (len({plain, *got.values()}),
           ct.print_of({**held, (*row[:2], "z", *row[3:]): held[row]})
           == plain), (12, False))
    check("a letter that goes over from one value to the next changes it, "
          "a minus before a zero does not",
          (altered(kind="xy", sub_target="z") == altered(kind="x",
                                                         sub_target="yz"),
           altered(score=-0.0) == altered(score=0.0)), (False, True))
    check("every judgement of this script but those of this case was made "
          "twice, with every row read and with what is read now: the same "
          "answer, each time", (apart, len(JUDGED) > 100), ([], True))


def case_postgres():
    """The tables of this script in a real PostgreSQL, when one is
    named: is what read_table reads there what it reads of the stand-in?
    That is the test of the SQL. Only temporary tables are made, in a
    transaction that is taken back."""
    print("\n7. THE SAME ON A REAL POSTGRESQL")
    url = os.environ.get("CHECK_TABLE_TEST_DATABASE", "")
    if not url:
        print("  not run: CHECK_TABLE_TEST_DATABASE names no database. It "
              "can be any local one,\n  "
              "postgresql://postgres:postgres@localhost:5432/breakrank for "
              "one.")
        return
    if urllib.parse.urlsplit(url).hostname not in ("localhost", "127.0.0.1"):
        sys.exit("CHECK_TABLE_TEST_DATABASE is for a database on this "
                 "machine")
    from sqlalchemy import create_engine, text

    engine = create_engine(url.replace("postgresql://",
                                       "postgresql+psycopg://", 1))
    tables = {
        "package": "id integer, name text",
        "release": "id integer, package_id integer, version text, "
                   "analysis_status text, n_changes integer, released_at "
                   "timestamptz, version_from text",
        "breakage": "id integer, release_id integer, symbol_path text, "
                    "kind text, sub_target text, is_private boolean, "
                    "module_depth integer, is_top_level boolean, "
                    "in_dunder_all boolean, inherited_by integer, detail "
                    "jsonb",
        "prediction": "breakage_id integer, model_version text, score real",
        "usage_index": "symbol_path text, user_count integer"}
    other = []
    with engine.connect() as conn:
        conn.execute(text("SET LOCAL TIME ZONE 'UTC'"))
        for name, columns in tables.items():
            conn.execute(text(f"CREATE TEMPORARY TABLE {name} ({columns})"))

        def fill(name, rows):
            conn.execute(text(f"DELETE FROM pg_temp.{name}"))
            if rows:
                n = len(rows[0])
                conn.execute(
                    text(f"INSERT INTO pg_temp.{name} VALUES ("
                         + ", ".join(f":c{i}" for i in range(n)) + ")"),
                    [{f"c{i}": v for i, v in enumerate(r)} for r in rows])

        for at, (table, data, send) in enumerate(JUDGED):
            there = Conn(table)
            fill("package", [(i, k[0]) for k, i in there.ids.items()])
            fill("release", [(i, i, k[1], r["status"], r["n_changes"],
                              r["day"] or None, r["version_from"])
                             for (k, i), r in zip(there.ids.items(),
                                                  table["releases"].values())])
            rows = list(enumerate(table["rows"].items(), 1))
            fill("breakage", [
                (i, there.ids[k[:2]], k[2], k[3], k[4], r["is_private"],
                 r["module_depth"], r["is_top_level"], r["in_dunder_all"],
                 r["inherited_by"], json.dumps(r["detail"]))
                for i, (k, r) in rows])
            fill("prediction", [
                (i, v, s) for i, (_, r) in rows if r["score"] is not None
                for v, s in (("path-length", r["score"]), ("other", 5.0))])
            fill("usage_index", list(table["usage"].items()))
            if (ct.read_table(conn, CAPS, data, send)
                    != ct.read_table(there, CAPS, data, send)):
                other.append(at)
        conn.rollback()
    check(f"each of the {len(JUDGED)} tables of this script: the same is "
          "read of it there", other, [])


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = pathlib.Path(tmp_name).resolve()
        held_path = tc.september(tmp)
        held = ri.read_held(held_path)
        data = cr.read_data_file(held_path)
        table = september_table(tmp, data)
        case_table_against_file(table, data)
        send = case_run_against_table(tmp, table, data, held)
        case_after_the_load(table, data, send)
        tc.catchup(tmp, "three", held, names=tc.NAMES[:3])
        case_command(tmp, table, held_path)
        case_taken_back(tmp, table, held_path)
        case_reading(table, data)
        case_postgres()
    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. A load is let through only when the table "
          "holds the data\nfile and the run changes nothing that is there.")


if __name__ == "__main__":
    main()
