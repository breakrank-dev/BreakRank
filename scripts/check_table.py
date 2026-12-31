"""
May this run be loaded into this table? (NOTES §44)

    python scripts/check_table.py                     the run in data/
    python scripts/check_table.py --out data/catchup --held latest.sqlite
    python scripts/check_table.py --taken-back        print SQL, and end
    python scripts/check_table.py --no-run --held data/next/breakrank.sqlite
                                                      after the load

The second check of a run that starts from the published data, made in
the job that loads it, just before the load. scripts/check_run.py held
the run against the data file. This one holds both against the table,
which has what the data file does not: in_dunder_all, the deprecation
keys, the usage counts, and the rows of releases that have aged out of
the file. It reads DATABASE_URL as the loader does and never prints it.
It only reads: its transaction is opened read-only, and the database
itself refuses a write in it. Exit code:

    0   the load may run
    1   it may not, and every reason is printed

check_table.json in the run's folder has every list in full.

1. THE TABLE AGAINST THE DATA FILE. The data file was built from the
   files the table was loaded from, so the table has to hold it:

     every row of the file is in the table, the same on what both
     have: the message, is_private, the module depth, inherited_by,
     the export paths (once the table has them), the version it was
     compared with (once the table has it), and path length's score
     (a row with no score in the table yet is counted: the load gives
     it its first);
     the file's user_count is the table's usage_index count of the
     symbol, 0 where the table has none, and its alias_user_count the
     most over the symbol and its export paths;
     a release the file holds with a verdict has that verdict in the
     table, the same count, the same date, and NO OTHER ROW.

   The table holds more than the file, and that is no reason to stop.
   It is the union of every run: rows on releases the file does not
   hold (the aged-out rows of §8), and a verdict, with its rows, on a
   release the file did not compare. The first release of a package's
   window is no_baseline in the file, and the table keeps the verdict
   an earlier run made of it when its window began earlier (rule B,
   §33.9). Both are counted and listed. What a run may make of such a
   release is the other part's, and scripts/check_run.py's.

   A VERDICT THAT IS TAKEN BACK (ml/ingest/taken_back.txt, NOTES §45)
   has to be gone from the table before anything is loaded: a load adds
   and updates and removes no row, so the old rows would stay beside the
   new ones. That is done once, by hand, with the owner's connection and
   the statement --taken-back prints. It changes exactly those releases
   and their rows, or, if it does not find each of them as the data file
   has it, nothing. While the table still has one of them as it was,
   this check stops. Afterwards the release is in the table as the list
   says, or as a load has made it since.

2. THE RUN AGAINST THE TABLE. What the load would send is built by the
   loader's own functions, and for everything of it that the table
   already has:

     a row that is there is the same in every column, and every key of
     its detail is there in the new one with the same value. ONLY ADDED
     KEYS MAY DIFFER;
     its path-length score, if it has one, is the same;
     a release that has a verdict keeps it, with the same count, and the
     version it was compared with stays what the table says;
     a release the table holds without a verdict that now comes with
     rows stops the load unless it is reviewed
     (ml/ingest/accepted_releases.txt);
     files written before the columns of NOTES §43 stop it when the
     table holds what only newer files give. The load would refuse them
     (ml/db.py, rule D), and this check asks the loader's own question
     first.

   Rows the table has under a release the run compared that the run
   does not send would be left behind as superseded. On a release of the
   data file that stops the load. On any other it is counted: those are
   scripts/db_prune.py's to remove, by hand, with the owner's connection.

AFTER THE LOAD. scripts/next_bundle.py makes the next data file from the
run's files and the one the run started from, and does not ask the
table. Before that file is published, --no-run makes part 1 alone, with
--held naming it: the table has to hold it, row for row.

WHAT IS READ. Neon's free plan stops a project that has sent 5 GB in a
month, so rows are read only where they are needed (NOTES §49). The
database sends one line for every release: what it says of it, how many
rows it has, and one fingerprint, a sha256 over all that the data file
has of those rows too (prints_sql). The same is made here from the data
file (print_of). Where the two are the same, the table has the file's
rows and no other, and none of them is read. A release is read whole
when they differ, when the run sends it, and when it is on
taken_back.txt; it is then judged row by row, as every release was
before. So a fingerprint decides only what need not be looked at. Long
attribute values are shortened by the database, as the data file has
them (SHORT_DETAIL).
"""

import argparse
import collections
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import check_run as cr  # noqa: E402
import ml.db as db  # noqa: E402
from fixer.bundle import LONG_MESSAGE, short_message  # noqa: E402
from ml.ingest.packages import get_accepted_releases  # noqa: E402
from ml.ingest.run_ingest import BUNDLE, VERDICTS, RunFiles  # noqa: E402
from ml.model.ship import SHIPPED_LABEL, path_version  # noqa: E402

# The typed columns of a breakage row, beside its key.
COLUMNS = ["is_private", "module_depth", "is_top_level", "in_dunder_all",
           "inherited_by"]

# The statuses that are no verdict: the release was not compared.
NO_VERDICT = ("no_baseline", "unknown", "analysis_failed")

# A row's detail with its message as fixer/bundle.py's short_message has
# it. The two have to agree to the character. length() and left() count
# characters, as Python does.
SHORT_DETAIL = f"""
    CASE WHEN b.kind = 'ATTRIBUTE_CHANGED_VALUE'
              AND length(b.detail->>'griffe_message') > {LONG_MESSAGE}
         THEN (SELECT jsonb_set(b.detail, '{{griffe_message}}', to_jsonb(
                          left(x.words, {LONG_MESSAGE} - length(x.ending))
                          || x.ending))
                 FROM (SELECT b.detail->>'griffe_message' AS words,
                              '... ['
                              || length(b.detail->>'griffe_message')
                              || ' characters, sha256 '
                              || encode(sha256(convert_to(
                                     b.detail->>'griffe_message', 'UTF8')),
                                     'hex')
                              || ']' AS ending) AS x)
         ELSE b.detail END"""


def same_number(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) < 1e-9


# ------------------------------------------------------------------ reading

def one_text(values: list) -> str:
    """Each value with its length before it, so that two different rows
    cannot give one text."""
    return "".join(f"{len(v)}:{v}" for v in values)


def print_of(rows: dict) -> str:
    """The fingerprint of one release of the data file: a sha256 over
    everything differs_in() holds the table to, but for the version the
    release was compared with, which stands on the release. `rows` is
    what read_data_file gives for the release."""
    return hashlib.sha256("".join(one_text([
        row["symbol"], row["kind"], row["sub_target"] or "", row["message"],
        "1" if row["is_private"] else "0", str(int(row["module_depth"])),
        str(int(row["inherited_by"] or 0)), row["export_paths"] or "",
        f"{float(row['score']) + 0.0:.9f}", str(int(row["user_count"] or 0)),
        str(int(row["alias_user_count"] or 0))])
        for _, row in sorted(rows.items())).encode("utf-8")).hexdigest()


def prints_sql(caps: dict) -> str:
    """The database's side of print_of(), for every release with rows:
    its id, how many it has, and the fingerprint. The two have to agree
    to the character. Where they do not, by a mistake here or because the
    table is another, the release is read whole and judged by its rows.
    A row without export paths in the table, or without a score, gives
    another fingerprint than the file's: that is allowed, and is seen in
    the rows."""
    sub = "b.sub_target" if caps.get("sub_target") else "''"
    inherited = "b.inherited_by" if caps.get("inherited_by") else "0"
    return f"""
        SELECT b.release_id, count(*),
               encode(sha256(convert_to(string_agg(w.words, ''
                          ORDER BY b.symbol_path COLLATE "C",
                                   b.kind COLLATE "C", {sub} COLLATE "C"),
                      'UTF8')), 'hex')
        FROM breakage b
        LEFT JOIN prediction pr ON pr.breakage_id = b.id
                               AND pr.model_version = :v
        LEFT JOIN usage_index u ON u.symbol_path = b.symbol_path
        LEFT JOIN LATERAL (
            SELECT string_agg(x.path, ';' ORDER BY x.n) AS paths,
                   max(a.user_count) AS most
            FROM jsonb_array_elements_text(
                     CASE WHEN jsonb_typeof(b.detail->'export_paths')
                               = 'array'
                          THEN b.detail->'export_paths' END)
                 WITH ORDINALITY AS x (path, n)
            LEFT JOIN usage_index a ON a.symbol_path = x.path) AS e ON true
        CROSS JOIN LATERAL (
            SELECT string_agg(length(coalesce(v.said, '')) || ':'
                              || coalesce(v.said, ''), '' ORDER BY v.n)
                   AS words
            FROM unnest(ARRAY[
                b.symbol_path, b.kind, {sub},
                ({SHORT_DETAIL})->>'griffe_message',
                CASE WHEN b.is_private THEN '1' ELSE '0' END,
                b.module_depth::text, ({inherited})::text, e.paths,
                to_char(pr.score::numeric, 'FM9999999990.000000000'),
                coalesce(u.user_count, 0)::text,
                greatest(u.user_count, e.most, 0)::text])
                 WITH ORDINALITY AS v (said, n)) AS w
        GROUP BY b.release_id"""


def read_table(conn, caps: dict, data: dict, send: dict | None) -> dict:
    """What the table holds, as far as it has to be read.

    {"releases": {(package, version): {status, n_changes, day,
                                       version_from}},
     "counts": {(package, version): how many rows it has},
     "same": the releases whose rows are the data file's, by their
             fingerprint, and that were not read,
     "rows": {(package, version, symbol, kind, sub_target): {the typed
              columns, "detail": dict, "score": path length's or None}},
             of the releases that were read whole,
     "usage": {symbol: count}, of what those are held to}

    `data` is the data file, `send` what the run would load, or None."""
    from sqlalchemy import text

    older = ", r.version_from" if caps.get("version_from") else ", NULL"
    scores = {"v": path_version(SHIPPED_LABEL)}
    releases, ids = {}, {}
    for i, name, version, status, n, at, vf in conn.execute(text(f"""
            SELECT r.id, p.name, r.version, r.analysis_status, r.n_changes,
                   r.released_at{older}
            FROM release r JOIN package p ON p.id = r.package_id""")):
        ids[int(i)] = (str(name), str(version))
        releases[(str(name), str(version))] = {
            "status": None if status is None else str(status),
            "n_changes": int(n or 0), "day": cr.day(at),
            "version_from": None if vf is None else str(vf)}
    counts, prints = collections.Counter(), {}
    for i, n, said in conn.execute(text(prints_sql(caps)), scores):
        counts[ids[int(i)]], prints[ids[int(i)]] = int(n), str(said)

    # Which releases need not be read: the file's rows and no other, by
    # the fingerprint, and compared with the version the file says.
    same = {key for key, said in prints.items()
            if key in data["changes"]
            and said == print_of(data["changes"][key])
            and all(releases[key]["version_from"] in (None,
                                                      row["version_from"])
                    for row in data["changes"][key].values())}
    whole = {key for key in counts
             if key in data["taken_back"]
             or (send is not None and key in send["releases"])
             or (key not in same and key in data["releases"]
                 and data["releases"][key][0] in VERDICTS)}
    same -= whole

    sub = "b.sub_target" if caps.get("sub_target") else "''"
    inherited = "b.inherited_by" if caps.get("inherited_by") else "0"
    rows = {}
    for (name, version, symbol, kind, sub_target, private, depth, top, in_all,
         inherited_by, detail, score) in conn.execute(text(f"""
            SELECT p.name, r.version, b.symbol_path, b.kind, {sub},
                   b.is_private, b.module_depth, b.is_top_level,
                   b.in_dunder_all, {inherited}, {SHORT_DETAIL}, pr.score
            FROM breakage b
            JOIN release r ON r.id = b.release_id
            JOIN package p ON p.id = r.package_id
            LEFT JOIN prediction pr ON pr.breakage_id = b.id
                                   AND pr.model_version = :v
            WHERE b.release_id = ANY(:whole)"""),
            {**scores, "whole": sorted(i for i, key in ids.items()
                                       if key in whole)}):
        if isinstance(detail, str):
            detail = json.loads(detail)
        rows[(str(name), str(version), str(symbol), str(kind),
              sub_target or "")] = {
            "is_private": bool(private), "module_depth": int(depth),
            "is_top_level": bool(top), "in_dunder_all": bool(in_all),
            "inherited_by": int(inherited_by or 0), "detail": detail or {},
            "score": None if score is None else float(score)}
    # The counts those rows are held to: of the symbols and the export
    # paths the data file has for them.
    names = {s for key in whole
             for held in (data["changes"].get(key, {}),
                          data["taken_back"].get(key, (None, 0, {}))[2])
             for row in held.values()
             for s in [row["symbol"], *paths_of(row)]}
    usage = {str(s): int(n or 0) for s, n in conn.execute(text(
        "SELECT symbol_path, user_count FROM usage_index "
        "WHERE symbol_path = ANY(:names)"), {"names": sorted(names)})}
    return {"releases": releases, "counts": counts, "same": same,
            "rows": rows, "usage": usage}


def sending(run: dict) -> dict:
    """What a load of the run's files would send, by the loader's own
    functions: the releases it has a status for, the rows with their
    detail, and path length's score of each row; and, for rule D, which
    of the newer columns the files lack."""
    changes = run["changes"]
    known, _unknown, report = db.release_plan(changes, run["releases"])
    known = [r for r in known if r["package"] != db.FIXTURE_PACKAGE]
    fake = {(r["package"], str(r["version"])): i
            for i, r in enumerate(known, 1)}
    back = {i: key for key, i in fake.items()}
    kept = changes[~db.not_a_change(changes)]
    sent, _keys, dropped = db.breakage_rows(kept, fake)
    rows = {}
    for r in sent:
        package, version = back[r["release_id"]]
        detail = json.loads(r["detail"])
        detail["griffe_message"] = short_message(r["kind"],
                                                 detail["griffe_message"])
        rows[(package, version, r["symbol_path"], r["kind"],
              r["sub_target"])] = {
            **{c: r[c] for c in COLUMNS}, "detail": detail}
    scores = {(k[0], str(k[1]), k[2], k[3], k[4]): float(s)
              for k, s in db.path_score_map(changes).items()}
    releases = {(r["package"], str(r["version"])): {
        "status": r["analysis_status"], "n_changes": int(r["n_changes"]),
        "version_from": r.get("version_from") or None,
        "day": cr.day(r.get("released_at"))} for r in known}
    return {"releases": releases, "rows": rows, "scores": scores,
            "dropped": dropped, "disagree": report["disagree"],
            "known": known, "lacks": db.lacking(changes, run["releases"])}


# ------------------------------------------------------------------ judging

def paths_of(row: dict) -> list[str]:
    """The export paths of a row of the data file."""
    return [p for p in str(row["export_paths"] or "").split(";") if p]


def differs_in(table: dict, full: tuple, row: dict) -> list[str] | None:
    """In what the table's row for one row of the data file is not that
    row: [] when it is the same, None when the table has none."""
    have = table["rows"].get(full)
    if have is None:
        return None
    detail = have["detail"]
    older = (table["releases"].get(full[:2]) or {}).get("version_from")
    paths = paths_of(row)
    counts = [table["usage"].get(s, 0) for s in [row["symbol"]] + paths]
    words = short_message(row["kind"], detail.get("griffe_message") or "")
    return [what for what, wrong in (
        ("message", words != row["message"]),
        ("is_private", have["is_private"] != bool(row["is_private"])),
        ("module_depth", have["module_depth"] != int(row["module_depth"])),
        ("inherited_by", have["inherited_by"]
         != int(row["inherited_by"] or 0)),
        ("export_paths", "export_paths" in detail
         and detail["export_paths"] != paths),
        ("version_from", older is not None and older != row["version_from"]),
        ("score", have["score"] is not None
         and not same_number(have["score"], row["score"])),
        ("user_count", counts[0] != int(row["user_count"] or 0)),
        ("alias_user_count", max(counts) != int(row["alias_user_count"] or 0)),
    ) if wrong]


def table_against_file(table: dict, data: dict) -> dict:
    """Part 1: does the table hold the data file? A release whose rows
    are the file's by their fingerprint was not read: nothing of it is in
    table["rows"], and all of it is the same."""
    stops, same = [], collections.Counter()
    became = collections.defaultdict(list)
    loose = {}

    def stop(why, text, package="", version="", **more):
        stops.append({"why": why, "package": package, "version": version,
                      "text": text, **more})

    by_release = collections.defaultdict(set)
    for key in table["rows"]:
        by_release[key[:2]].add(key)

    for key, (status, n_changes, held_day) in sorted(data["releases"].items()):
        have = table["releases"].get(key)
        if have is None:
            stop("release_missing", f"the data file holds this release "
                 f"({status}) and the table does not", *key)
            continue
        now = have["status"]
        file_rows = data["changes"].get(key, {})
        table_keys = by_release.get(key, set())
        if held_day and have["day"] != held_day:
            stop("date_differs", f"the release's date is {held_day} in the "
                 f"data file and {have['day'] or 'none'} in the table", *key)
        if status in VERDICTS:
            if now != status or have["n_changes"] != n_changes:
                stop("verdict_differs", f"the data file holds {status} with "
                     f"{n_changes} change(s), the table {now} with "
                     f"{have['n_changes']}", *key)
                continue
            extra = sorted(k[2:] for k in table_keys if k not in file_rows)
            if extra:
                stop("rows_not_in_file", f"the table has {len(extra)} "
                     "row(s) under this release that the data file does "
                     "not: " + "; ".join(" ".join(x for x in e if x)
                                         for e in extra[:3]), *key)
            same[f"{status}, the same"] += 1
        else:
            # Not compared in the file (no_baseline, unknown,
            # analysis_failed), or PyPI's word (yanked, no source). The
            # table may hold another run's verdict for it, with rows.
            if now == status:
                same[f"{status}, the same"] += 1
            else:
                became[f"{status}, {now} in the table"].append(key)
            if table["counts"][key] and now != "analysed":
                loose[key] = table["counts"][key]

    for key, (was, n_changes, old_rows) in sorted(data["taken_back"].items()):
        have = table["releases"].get(key) or {}
        if ((have.get("status"), have.get("n_changes")) == (was, n_changes)
                and all(differs_in(table, full, row) == []
                        for full, row in old_rows.items())):
            stop("not_taken_back", f"the table has the verdict {was} with "
                 f"{n_changes} change(s), which ml/ingest/taken_back.txt "
                 "takes back: run what --taken-back prints first", *key)

    rows_same = no_score = 0
    differ = collections.Counter()
    for key, file_rows in sorted(data["changes"].items()):
        if key in table["same"]:
            rows_same += len(file_rows)
            continue
        for full, row in sorted(file_rows.items()):
            bad = differs_in(table, full, row)
            if bad is None:
                differ["the row is not in the table"] += 1
                if len(stops) < 400:
                    stop("row_missing", "a row of the data file is not in "
                         f"the table: {row['symbol']} {row['kind']} "
                         f"{row['sub_target'] or ''}".rstrip(), *key)
                continue
            no_score += table["rows"][full]["score"] is None
            if bad:
                differ.update(bad)
                if len(stops) < 400:
                    stop("row_differs", f"{row['symbol']} {row['kind']}: "
                         "the table and the data file differ in "
                         + ", ".join(bad), *key)
            else:
                rows_same += 1

    held = set(data["releases"])
    outside = {key: n for key, n in table["counts"].items()
               if key not in held}
    return {
        "stops": stops, "releases_same": dict(same),
        "releases_became": {k: sorted(v) for k, v in sorted(became.items())},
        "file_rows": sum(len(v) for v in data["changes"].values()),
        "file_rows_the_same": rows_same, "file_rows_differ": dict(differ),
        "file_rows_without_a_score_in_the_table": no_score,
        "rows_under_releases_without_a_verdict": sum(loose.values()),
        "releases_without_a_verdict_with_rows": sorted(loose),
        "releases_the_same_by_fingerprint": len(table["same"]),
        "releases_read_whole": len(by_release),
        "rows_read": len(table["rows"]),
        "table_rows": sum(table["counts"].values()),
        "table_releases": len(table["releases"]),
        "rows_on_releases_the_file_does_not_hold": sum(outside.values()),
        "releases_the_file_does_not_hold_with_rows": len(outside),
        "releases_the_file_does_not_hold": len(set(table["releases"]) - held),
    }


def run_against_table(table: dict, send: dict, data: dict,
                      accepted: set, newer=()) -> dict:
    """Part 2: does the load change anything the table already has?
    `newer` is what the table holds that only files with the columns of
    NOTES §43 can have given it (db.given_by_newer)."""
    stops = []
    said = collections.Counter()
    added_keys = collections.Counter()
    held_keys = collections.Counter()
    in_all = 0
    listed = collections.defaultdict(list)

    def stop(why, text, package="", version="", **more):
        stops.append({"why": why, "package": package, "version": version,
                      "text": text, **more})

    for package, counts in sorted(send["disagree"].items()):
        stop("files_disagree", "releases.csv and changes.csv do not agree "
             "on this package: they are not one run's files", package)
    if newer:
        stop("older_files", "; ".join(send["lacks"]) + ". The table holds "
             + "; ".join(newer) + ", and the load refuses such files (rule "
             "D, NOTES §44.5)")

    for key, new in sorted(send["rows"].items()):
        have = table["rows"].get(key)
        if have is None:
            said["rows that are new"] += 1
            continue
        bad = [c for c in COLUMNS if have[c] != new[c]]
        gone = sorted(k for k in have["detail"] if k not in new["detail"])
        other = sorted(k for k in have["detail"] if k in new["detail"]
                       and have["detail"][k] != new["detail"][k])
        score = send["scores"].get(key)
        if have["score"] is not None and not same_number(have["score"],
                                                         score):
            bad.append("score")
        if bad or gone or other:
            stop("row_would_change", f"{key[2]} {key[3]}"
                 + (f" {key[4]}" if key[4] else "") + ": "
                 + "; ".join(x for x in (
                     "another " + ", ".join(bad) if bad else "",
                     "detail would lose " + ", ".join(gone) if gone else "",
                     "detail would change in " + ", ".join(other)
                     if other else "") if x), key[0], key[1],
                 was={**{c: have[c] for c in bad if c != "score"},
                      **{k: have["detail"][k] for k in gone + other}},
                 now={**{c: new[c] for c in bad if c != "score"},
                      **{k: new["detail"].get(k) for k in other}})
            continue
        said["rows that are there, the same"] += 1
        held_keys.update(list(have["detail"]))
        in_all += bool(have["in_dunder_all"])
        for k in new["detail"]:
            if k not in have["detail"]:
                added_keys[k] += 1
        if have["score"] is None and score is not None:
            said["rows that are there and get their first score"] += 1

    by_release = collections.defaultdict(set)
    for key in table["rows"]:
        by_release[key[:2]].add(key)
    left_behind = collections.Counter()
    for key, new in sorted(send["releases"].items()):
        have = table["releases"].get(key)
        if have is None:
            said[f"releases that are new: {new['status']}"] += 1
            continue
        was, now = have["status"], new["status"]
        if was in VERDICTS:
            if now in db.NOT_COMPARED:
                listed["a verdict the table keeps (rule B)"].append(key)
                continue
            if now in VERDICTS and (now != was or new["n_changes"]
                                    != have["n_changes"]):
                stop("verdict_would_change", f"the table holds {was} with "
                     f"{have['n_changes']} change(s), the run {now} with "
                     f"{new['n_changes']}", *key)
                continue
            if (now in VERDICTS and have["version_from"] is not None
                    and have["version_from"] != new["version_from"]):
                # Another one, or none: the load writes the column with
                # the verdict, also as empty.
                stop("older_version_would_change", "the table says the "
                     f"release was compared with {have['version_from']}, "
                     + (f"the run with {new['version_from']}"
                        if new["version_from"] is not None else
                        "the run does not say with what"), *key)
                continue
            if now in VERDICTS:
                behind = [k for k in by_release.get(key, ())
                          if k not in send["rows"]]
                if behind and key in data["releases"]:
                    stop("rows_left_behind", f"{len(behind)} row(s) the "
                         "table has under this release are not found by "
                         "the run", *key)
                elif behind:
                    left_behind[key] = len(behind)
                said["releases with a verdict, the same"] += 1
            else:
                listed[f"{was} in the table, {now} in the run"].append(key)
        elif was in NO_VERDICT:
            if now == "analysed":
                if key in accepted:
                    listed[f"{was} in the table, now with rows, reviewed"
                           ].append(key)
                else:
                    stop("first_rows", f"the table holds {was}, and the run "
                         f"now finds {new['n_changes']} change(s). Not "
                         "loaded until the release has been looked at and "
                         "named in ml/ingest/accepted_releases.txt", *key)
            elif was == now:
                said[f"releases held as {was}, the same"] += 1
            elif was == "analysis_failed" and now in ("analysed_clean",
                                                      "no_baseline"):
                listed["analysis_failed in the table, " + now + " in the "
                       "run" + (", reviewed" if key in accepted else
                                ": the load keeps analysis_failed (rule C)")
                       ].append(key)
            else:
                listed[f"{was} in the table, {now} in the run"].append(key)
        else:
            listed[f"{was} in the table, {now} in the run"].append(key)

    return {
        "stops": stops, "counts": dict(said),
        "detail_keys_added": dict(added_keys),
        "detail_keys_held_to": dict(held_keys),
        "rows_there_in_dunder_all": in_all,
        "listed": {k: sorted(v) for k, v in sorted(listed.items())},
        "rows_left_behind_outside_the_file": sum(left_behind.values()),
        "releases_with_rows_left_behind": sorted(left_behind),
        "rows_sent": len(send["rows"]),
        "releases_sent": len(send["releases"]),
    }


# ----------------------------------------------------------------- printing

def taking_back(data: dict) -> str:
    """The SQL that takes back in the table what ml/ingest/taken_back.txt
    takes back. One statement, so it is done whole or not at all."""
    if not data["taken_back"]:
        return "-- Nothing is taken back from this data file."
    lines = [(*key, was, n, data["releases"][key][0])
             for key, (was, n, _) in sorted(data["taken_back"].items())]
    rows = sum(line[3] for line in lines)
    values = ",\n".join(
        "      (" + ", ".join(str(x) if isinstance(x, int) else
                              "'" + x.replace("'", "''") + "'"
                              for x in line) + ")" for line in lines)
    return f"""\
-- {len(lines)} releases, {rows} rows. A restore point first.
DO $$
DECLARE
  rows_gone integer;
  releases_changed integer;
BEGIN
  CREATE TEMPORARY TABLE taken_back ON COMMIT DROP AS
    SELECT * FROM (VALUES
{values}
    ) AS t (name, version, was, n_changes, now);
  DELETE FROM breakage b
   USING release r, package p, taken_back t
   WHERE b.release_id = r.id AND r.package_id = p.id
     AND p.name = t.name AND r.version = t.version
     AND r.analysis_status = t.was AND r.n_changes = t.n_changes;
  GET DIAGNOSTICS rows_gone = ROW_COUNT;
  UPDATE release r
     SET analysis_status = t.now, n_changes = 0
    FROM package p, taken_back t
   WHERE r.package_id = p.id
     AND p.name = t.name AND r.version = t.version
     AND r.analysis_status = t.was AND r.n_changes = t.n_changes;
  GET DIAGNOSTICS releases_changed = ROW_COUNT;
  IF rows_gone <> {rows} OR releases_changed <> {len(lines)} THEN
    RAISE EXCEPTION '% rows and % releases were found where {rows} and \
{len(lines)} were expected. Nothing was changed.',
      rows_gone, releases_changed;
  END IF;
  RAISE NOTICE '% rows are gone, % releases have no verdict now.',
    rows_gone, releases_changed;
END $$;"""


def describe(first: dict, second: dict | None, show: int = 12) -> str:
    lines = ["1. THE TABLE AGAINST THE DATA FILE",
             f"  {first['file_rows_the_same']:,} of the data file's "
             f"{first['file_rows']:,} rows are in the table and the same",
             f"  {first['releases_the_same_by_fingerprint']:>6,}  releases "
             "have the file's rows by their fingerprint; the "
             f"{first['rows_read']:,} rows\n          of "
             f"{first['releases_read_whole']:,} others were read"]
    for what, n in sorted(first["file_rows_differ"].items()):
        lines.append(f"  {n:>6,}  differ in {what}" if what != "the row is "
                     "not in the table" else f"  {n:>6,}  are not in the "
                     "table")
    for what, n in sorted(first["releases_same"].items()):
        lines.append(f"  {n:>6,}  releases {what}")
    if first["file_rows_without_a_score_in_the_table"]:
        lines.append(f"  {first['file_rows_without_a_score_in_the_table']:>6,}"
                     "  of them have no path-length score in the table "
                     "yet; the load gives each its first")
    for what, keys in first["releases_became"].items():
        lines.append(f"  {len(keys):>6,}  releases {what}")
        for k in keys[:show]:
            lines.append(f"      {k[0]} {k[1]}")
        if len(keys) > show:
            lines.append(f"      ... and {len(keys) - show:,} more")
    if first["rows_under_releases_without_a_verdict"]:
        lines.append(f"  {first['rows_under_releases_without_a_verdict']:,} "
                     "row(s) in the table are under "
                     f"{len(first['releases_without_a_verdict_with_rows']):,}"
                     " release(s) the table holds without a verdict")
    lines.append(f"  The table holds {first['table_rows']:,} rows and "
                 f"{first['table_releases']:,} releases: "
                 f"{first['rows_on_releases_the_file_does_not_hold']:,} rows "
                 f"on {first['releases_the_file_does_not_hold_with_rows']:,}"
                 " releases the data file does not hold.")
    if second is None:
        return "\n".join(lines + ending(
            first["stops"], show, "THE TABLE HOLDS THE DATA FILE.",
            "STOP: {} reason(s) not to publish the data file",
            "It is not to be published."))
    lines += ["", "2. THE RUN AGAINST THE TABLE",
              f"  the load would send {second['rows_sent']:,} rows and "
              f"{second['releases_sent']:,} releases"]
    for what, n in sorted(second["counts"].items()):
        lines.append(f"  {n:>6,}  {what}")
    if second["detail_keys_held_to"]:
        lines.append("  each row that is there was held to the table in "
                     + ", ".join(COLUMNS)
                     + f" ({second['rows_there_in_dunder_all']:,} of them "
                     "are in __all__),\n  and in every key its detail has "
                     "in the table: " + ", ".join(
                         f"{k} ({n:,})" for k, n in
                         sorted(second["detail_keys_held_to"].items())))
    if second["detail_keys_added"]:
        lines.append("  keys the load adds to the detail of rows that are "
                     "there: " + ", ".join(
                         f"{k} ({n:,})" for k, n in
                         sorted(second["detail_keys_added"].items())))
    for what, keys in second["listed"].items():
        lines.append(f"  {len(keys):>6,}  {what}")
        for k in keys[:show]:
            lines.append(f"      {k[0]} {k[1]}")
        if len(keys) > show:
            lines.append(f"      ... and {len(keys) - show:,} more")
    if second["rows_left_behind_outside_the_file"]:
        lines.append(f"  {second['rows_left_behind_outside_the_file']:,} "
                     "row(s) on "
                     f"{len(second['releases_with_rows_left_behind']):,} "
                     "release(s) outside the data file would be left "
                     "behind as superseded:\n  scripts/db_prune.py's to "
                     "remove, with the owner's connection.")
    return "\n".join(lines + ending(
        first["stops"] + second["stops"], show, "THE LOAD MAY RUN.",
        "STOP: {} reason(s) not to load", "Nothing is to be loaded."))


def ending(stops: list, show: int, good: str, bad: str, last: str) -> list:
    """The last lines of what is printed: may it go on, or why not."""
    if not stops:
        return ["", good]
    by = collections.Counter(s["why"] for s in stops)
    lines = ["", bad.format(len(stops)) + " ("
             + ", ".join(f"{n} {w}" for w, n in sorted(by.items())) + ")"]
    shown = collections.Counter()
    for s in stops:
        shown[s["why"]] += 1
        if shown[s["why"]] > show:
            continue
        where = " ".join(x for x in (s["package"], s["version"]) if x)
        lines.append(f"  [{s['why']}] " + (where + ": " if where else "")
                     + s["text"])
    for why, n in sorted(shown.items()):
        if n > show:
            lines.append(f"  [{why}] ... and {n - show:,} more "
                         "(check_table.json has them all)")
    return lines + [last]


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Check the table against the data file, and a run "
                    "against the table, before the run is loaded. Reads "
                    "only.")
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("data"),
                    help="the run's folder (default: data)")
    ap.add_argument("--held", type=pathlib.Path, default=None,
                    help="the data file the run started from (default: "
                         "fixer/data/breakrank.sqlite)")
    ap.add_argument("--taken-back", action="store_true",
                    help="print the SQL that takes back in the table what "
                         "ml/ingest/taken_back.txt takes back, and end: no "
                         "run is looked at and no database is asked")
    ap.add_argument("--no-run", action="store_true",
                    help="after a load: only whether the table holds the "
                         "data file --held names, the one that "
                         "scripts/next_bundle.py made from the run; the "
                         "run's files are not read")
    args = ap.parse_args()
    if args.no_run and args.held is None:
        ap.error("--no-run needs --held, the data file made from the run")

    files = RunFiles(args.out)
    held_path = BUNDLE if args.held is None else args.held
    if not held_path.is_file():
        sys.exit(f"--held: {held_path} is not there")
    try:
        data = cr.read_data_file(held_path)
        accepted = get_accepted_releases() | cr.looked_at(data)
    except ValueError as e:
        sys.exit(str(e))
    if args.taken_back:
        print(taking_back(data))
        return
    from sqlalchemy import text

    if not (args.no_run or files.done.exists()):
        sys.exit(f"{files.done} is not there: no run was made in "
                 f"{files.out}")
    send = None if args.no_run else sending(cr.read_run(files))

    engine = db.connect()
    with engine.connect() as conn:
        # Nothing this script sends may write. The database holds it to
        # that: a write in a read-only transaction is an error. And all
        # it reads is the table as it was at one moment.
        conn.execute(text(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        caps = db.check_schema(conn, False)
        table = read_table(conn, caps, data, send)
        newer = (db.given_by_newer(conn, send["known"], caps)
                 if send and send["lacks"] else [])

    first = table_against_file(table, data)
    if args.no_run:
        print(f"The data file {held_path} and the table\n")
        print(describe(first, None))
        (files.out / "check_table_after.json").write_text(json.dumps(
            {"may_be_published": not first["stops"],
             "table_against_file": first}, indent=1, default=str) + "\n",
            encoding="utf-8")
        sys.exit(1 if first["stops"] else 0)
    second = run_against_table(table, send, data, accepted, newer)
    print(f"The run in {files.out}, the data file {held_path}, and the "
          "table\n")
    print(describe(first, second))
    may = not (first["stops"] or second["stops"])
    (files.out / "check_table.json").write_text(json.dumps(
        {"may_be_loaded": may, "table_against_file": first,
         "run_against_table": second}, indent=1, default=str) + "\n",
        encoding="utf-8")
    sys.exit(0 if may else 1)


if __name__ == "__main__":
    main()
