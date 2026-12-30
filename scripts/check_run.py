"""
May this run be loaded? (NOTES §44)

    python scripts/check_run.py                       the run in data/
    python scripts/check_run.py --out data/catchup
    python scripts/check_run.py --held latest.sqlite

A run that starts from the published data (ml/ingest/run_ingest.py
--catchup) analyses again the releases the data file holds. This script
reads the run's files and the data file, no database and no secret, and
answers with its exit code:

    0   the run may be loaded
    1   it may not, and every reason is printed

It writes one file, check_run.json in the run's folder, with every list
in full. What is printed shows the first lines of each.

WHAT IS COMPARED. The run's files are turned into the records a data
file would hold, by the data file's own builder (scripts/build_bundle.py,
which goes through the loader's functions), and then, for every release
the data file holds in a chain:

    held as           the run finds               then
    ---------------   -------------------------   ---------------------
    analysed          the same rows               the same
                      other rows, or none         STOP
    analysed_clean    nothing changed             the same
                      rows                        STOP
    either of the     nothing: it is on the       kept as held, and
    two               reviewed list, and the      named
                      run left it alone
    no_baseline       no_baseline                 the same
                      compared, nothing changed   listed
                      compared, rows              STOP unless reviewed
    unknown           no_baseline, or compared
                      and nothing changed         listed
                      compared, rows              STOP unless reviewed
    analysis_failed   no_baseline, or compared    listed for a look by
                      and nothing changed         hand; a load keeps
                                                  analysis_failed unless
                                                  reviewed (ml/db.py)
                      compared, rows              STOP unless reviewed
    any of them       not analysed again          listed with the reason

"The same rows" is every row of the release, on every column the data
file has for a change but its two usage counts, which a run does not
make: the version it was compared with, the symbol, its export paths,
kind and sub-target, the message, the old and the new value, is_private,
the module depth, the public depth, inherited_by and the score. The
release's date has to be the same too. "Reviewed" is a line in
ml/ingest/accepted_releases.txt.

Releases that came out since the data file's last day under a lower
version than the newest one a run takes are not in the run. They are
listed (NOT PICKED UP) and stop nothing.

HELD ROWS THAT COME OUT ANOTHER WAY. Some do, whatever this run does:
griffe's rows depend on the order a package's files are read in, the
data file was made on more than one machine, each with its disk's
order, and a few rows were made by earlier code (NOTES §44). Such a
release STOPS the run. Both sides look at it, and to keep what is held
they name it on the reviewed list. A run started after that does not
analyse it again (it leaves it with the reason `reviewed`), and this
check names it as kept. The list is read again here: a release a run
left as reviewed has to be on it still, and held with a verdict.

A VERDICT THAT IS TAKEN BACK. ml/ingest/taken_back.txt names releases
the data file holds with a verdict that was made from other code than
the package's own (NOTES §45). Each is held here as that list says,
unknown or analysis_failed, and without the rows the file has for it, as
the run held it. The list has been looked at by both sides, so what a
run finds for a release it calls unknown is taken as reviewed. The run
must have read the same list.

NOT ANALYSED AGAIN. A held release the run has no result for has no row
in releases.csv and one in held_left.csv, with the reason. Nothing
changes for it in a load. Three kinds:

    it could not be had      not_listed, no_sdist, download_failed, and
                             the package as a whole: list_releases,
                             timeout, killed, pipeline, skipped. These
                             are counted, and MORE THAN 5% of the held
                             releases STOPS the run: that many at once
                             is an outage, not the releases.
    yanked                   listed on its own and not counted: it says
                             nothing about the run.
    beside one of those      no_predecessor, alone: the release itself
                             was there, the one before it was not.
                             Listed, not counted.

A release held as analysis_failed that is not analysed again is as it
was, whatever the reason, and is not counted. A release held with a
verdict whose comparison now raises (griffe), or whose package has no
module to import now (no_module), STOPS the run: that is not the
network, it is a comparison that worked and no longer does.

THE RUN ITSELF is checked first: it was started with --catchup from this
data file, with the griffe and the Python the data file was made with;
every package it was started on is done, and every package the data file
holds is among them (--partial takes a run on fewer packages and judges
only those); its two files agree with each other; and every held release
of a finished package is in releases.csv or in held_left.csv, never in
both and never in neither.

A --new-only run analyses no held release again, so for it the check is
only that: no release the data file holds in a chain has a status or a
row in the run's files.
"""

import argparse
import collections
import hashlib
import json
import pathlib
import sqlite3
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_bundle as bb  # noqa: E402
from fixer.bundle import short_message, short_value  # noqa: E402
from ml.ingest.download import HELD_CHAIN, held_chain  # noqa: E402
from ml.ingest.packages import (get_accepted_releases,  # noqa: E402
                                get_fixed_packages, get_taken_back)
from ml.ingest.run_ingest import (BUNDLE, CHANGE_COLS,  # noqa: E402
                                  HELD_LEFT_COLS, PINNED_GRIFFE,
                                  PINNED_PYTHON, VERDICTS, RunFiles,
                                  load_done, not_picked_up,
                                  taken_back_lines)

# The columns of a change that are compared, beside the key (bb.KEY:
# package, version_to, symbol, kind, sub_target). Not user_count and
# alias_user_count: a run makes no usage counts.
COLS = ["version_from", "export_paths", "message", "old_value", "new_value",
        "is_private", "module_depth", "public_depth", "inherited_by", "score"]

# The reasons of held_left.csv, by what they say (run_ingest's
# HELD_LEFT_COLS has the list).
COUNTED = ("not_listed", "no_sdist", "download_failed", "list_releases",
           "timeout", "killed", "pipeline", "skipped")
BESIDE = ("no_predecessor", "alone")
NOT_THE_NETWORK = ("griffe", "no_module")
YANKED = "yanked"
REVIEWED = "reviewed"

# More than this share of the held releases not to be had: an outage.
SHARE = 0.05

# What the run can find for a held release.
FOUND = ("analysed", "analysed_clean", "no_baseline")


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def norm(value, column: str):
    """None and NaN are one value (an empty cell); a score is a number."""
    if value is None or value != value:
        return None
    return float(value) if column == "score" else value


def day(value) -> str:
    return "" if value is None or value != value else str(value)[:10]


# ------------------------------------------------------------------ reading

def read_data_file(path: pathlib.Path) -> dict:
    """The data file: {"statuses": {package: {version: status}},
    "releases": {(package, version): (status, n_changes, day)},
    "changes": {(package, version_to): {key: row}},
    "taken_back": {(package, version): (status, n_changes, {key: row})}}.

    The last is what the file has for the releases whose verdict is
    taken back (packages.get_taken_back). In the other three they are as
    that list says, without a change. Raises ValueError when the list
    names a release the file does not hold with a verdict."""
    uri = pathlib.Path(path).resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        releases, statuses = {}, collections.defaultdict(dict)
        for r in con.execute("SELECT * FROM release"):
            releases[(r["package"], r["version"])] = (
                r["analysis_status"], int(r["n_changes"] or 0),
                day(r["released_at"]))
            statuses[r["package"]][r["version"]] = r["analysis_status"]
        changes = collections.defaultdict(dict)
        for r in con.execute("SELECT * FROM change"):
            row = dict(r)
            row["sub_target"] = row["sub_target"] or ""
            # A file from before January 2027 has long values in full.
            row["message"] = short_message(row["kind"], row["message"])
            for side in ("old_value", "new_value"):
                row[side] = short_value(row["kind"], row[side])
            changes[(row["package"], row["version_to"])][
                tuple(row[k] for k in bb.KEY)] = row
    finally:
        con.close()
    taken_back = {}
    for key, now in get_taken_back(sha256(path)).items():
        status, n, at = releases.get(key, (None, 0, ""))
        if status not in VERDICTS:
            raise ValueError(f"taken_back.txt names {' '.join(key)}, and "
                             f"{path} holds no verdict for it")
        taken_back[key] = (status, n, changes.pop(key, {}))
        releases[key] = (now, 0, at)
        statuses[key[0]][key[1]] = now
    return {"statuses": dict(statuses), "releases": releases,
            "changes": dict(changes), "taken_back": taken_back}


def looked_at(data: dict) -> set[tuple[str, str]]:
    """The releases whose verdict was taken back and that a run may find
    a new one for: they are on both sides' list already."""
    return {key for key in data["taken_back"]
            if data["releases"][key][0] == "unknown"}


def read_run(files: RunFiles) -> dict:
    """The run's files, read as the loader reads them."""
    try:
        info = json.loads(files.info.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        info = None
    text = {"version_from": str, "version_to": str}
    if files.changes.exists():
        changes = pd.read_csv(files.changes, dtype=text)
    else:
        # A run in which nothing broke writes no changes.csv.
        changes = pd.DataFrame(columns=CHANGE_COLS)
    releases = None
    if files.releases.exists():
        releases = pd.read_csv(files.releases, dtype={
            "package": str, "version": str, "released_at": str,
            "status": str, "version_from": str}).drop_duplicates(
                ["package", "version"], keep="last")
    packages = (pd.read_csv(files.packages) if files.packages.exists()
                else None)
    left = []
    if files.held_left.exists():
        left = pd.read_csv(files.held_left, dtype=str,
                           keep_default_na=False)[HELD_LEFT_COLS].to_dict(
                               "records")
    return {"info": info, "done": load_done(files.done), "changes": changes,
            "releases": releases, "packages": packages, "left": left,
            "not_picked_up": not_picked_up(files.packages)}


def records(run: dict) -> dict:
    """What a data file built from the run's files would hold
    (build_bundle.plan), with no usage counts."""
    usage = pd.DataFrame({"symbol": pd.Series(dtype=str),
                          "user_count": pd.Series(dtype=int)})
    return bb.plan(run["changes"], usage, run["packages"], run["releases"])


# ------------------------------------------------------------------ judging

def judge(data: dict, run: dict, plan: dict, held_sha256: str,
          accepted: set, partial: bool = False,
          share: float = SHARE) -> dict:
    """Everything the check finds, as plain lists. `stops` is empty when
    the run may be loaded."""
    stops: list[dict] = []
    same = collections.Counter()
    listed = collections.defaultdict(list)
    left_by = collections.defaultdict(list)
    used = set()

    def stop(why: str, text: str, package: str = "", version: str = "",
             **more) -> None:
        stops.append({"why": why, "package": package, "version": version,
                      "text": text, **more})

    info = run["info"] or {}
    mode = info.get("mode", "")
    if run["info"] is None:
        stop("not_from_the_data", "the run's folder has no run.json: the "
             "run was not started from the published data (--catchup or "
             "--new-only)")
    else:
        if mode not in ("catchup", "new_only"):
            stop("not_from_the_data", f"run.json names the mode {mode!r}")
        if info.get("held_sha256") != held_sha256:
            stop("another_data_file", "the run was started from another "
                 "data file than the one it is compared with here (sha256 "
                 f"{str(info.get('held_sha256'))[:12]}, here "
                 f"{held_sha256[:12]})")
        taken_back = {key: data["releases"][key][0]
                      for key in data["taken_back"]}
        if info.get("taken_back", []) != taken_back_lines(taken_back):
            stop("another_list", "the run read another list of verdicts "
                 "that are taken back than ml/ingest/taken_back.txt is now "
                 f"({len(info.get('taken_back', []))} lines then, "
                 f"{len(taken_back)} now)")
        python = str(info.get("python", ""))
        wanted = ".".join(str(n) for n in PINNED_PYTHON)
        if info.get("griffe") != PINNED_GRIFFE:
            stop("not_pinned", f"the run was made with griffe "
                 f"{info.get('griffe')}, and the data file with "
                 f"{PINNED_GRIFFE}")
        if python != wanted and not python.startswith(wanted + "."):
            stop("not_pinned", f"the run was made with Python {python}, "
                 f"and the data file with {wanted}")

    # The packages the run was started on, and which of them are done.
    try:
        asked = [p["name"] for p in
                 get_fixed_packages(int(info.get("packages", 0)))]
    except (ValueError, TypeError):
        asked = []
        if run["info"] is not None:
            stop("not_from_the_data", "run.json does not say how many "
                 f"packages the run was started on ({info.get('packages')!r})")
    todo = [name for name in asked if name not in run["done"]]
    if todo:
        stop("not_finished", f"the run is not finished: {len(todo)} of its "
             f"{len(asked)} packages are not done ({', '.join(todo[:5])}"
             + (", ..." if len(todo) > 5 else "") + ")")
    holds = {p: held_chain(s) for p, s in data["statuses"].items()}
    holds = {p: chain for p, chain in holds.items() if chain}
    outside = sorted(p for p in holds if p not in set(asked))
    if outside and not partial:
        stop("not_every_package", f"{len(outside)} package(s) the data file "
             f"holds are not among the run's {len(asked)} "
             f"({', '.join(outside[:5])}" + (", ..." if len(outside) > 5
                                             else "") + "); with --partial "
             "only the run's packages are judged")
    judged = sorted(p for p in holds if p in run["done"] and p in set(asked))

    for package, counts in sorted(plan["report"]["disagree"].items()):
        stop("files_disagree", "releases.csv and changes.csv do not agree "
             "on this package (releases that changed something only in "
             f"changes.csv: {counts[0]}, only in releases.csv: {counts[1]}, "
             f"with another count: {counts[2]}): they are not one run's "
             "files", package)

    found = {(r["package"], str(r["version"])): r for r in plan["releases"]}
    rows = collections.defaultdict(dict)
    for c in plan["changes"]:
        rows[(c["package"], c["version_to"])][
            tuple(c[k] for k in bb.KEY)] = c
    left = {}
    for x in run["left"]:
        key = (x["package"], x["version"])
        if key in left:
            stop("left_twice", "held_left.csv names this release twice",
                 *key)
        left[key] = x
    for (package, version), x in sorted(left.items()):
        if data["statuses"].get(package, {}).get(version) not in HELD_CHAIN:
            stop("left_not_held", "held_left.csv names a release the data "
                 "file does not hold in a chain", package, version)

    n_held = sum(len(holds[p]) for p in judged)
    counted = []
    for package in judged:
        for version in holds[package]:
            key = (package, version)
            status = data["statuses"][package][version]
            plan_row = found.get(key)
            now = plan_row["analysis_status"] if plan_row else None
            if now == "unknown":        # named only as the older side
                now = None
            gone = left.get(key)

            if mode == "new_only":
                if now is not None or gone is not None:
                    stop("held_touched", "a --new-only run analyses no "
                         "held release again, and this one has "
                         + (f"the status {now}" if now else "a row in "
                            "held_left.csv") + " in the run's files",
                         package, version, held=status)
                else:
                    same["not looked at"] += 1
                continue

            if now is not None and gone is not None:
                stop("in_both", f"the release is in releases.csv ({now}) "
                     f"and in held_left.csv ({gone['reason']})", package,
                     version, held=status)
                continue
            if now is None and gone is None:
                stop("in_neither", "the release has no result in "
                     "releases.csv and no reason in held_left.csv", package,
                     version, held=status)
                continue

            if gone is not None:
                reason = gone["reason"]
                left_by[reason].append((package, version, status))
                if reason == REVIEWED:
                    # The run did not analyse it again because the list
                    # named it. The list is read again here.
                    if status not in VERDICTS:
                        stop("not_reviewed", "the run left this release "
                             f"as reviewed, and it is held as {status}: "
                             "there is no verdict to keep", package,
                             version, held=status)
                    elif key not in accepted:
                        stop("not_reviewed", "the run left this release "
                             "as reviewed, and it is not named in "
                             "ml/ingest/accepted_releases.txt now", package,
                             version, held=status)
                    else:
                        used.add(key)
                        same["kept as held: on the reviewed list"] += 1
                elif status == "analysis_failed":
                    same["analysis_failed, and not analysed again"] += 1
                elif reason in NOT_THE_NETWORK and status in VERDICTS:
                    stop("worked_before", f"held as {status}, and now "
                         + ("the comparison raises" if reason == "griffe"
                            else "the package has no module to import")
                         + (f": {gone['detail']}" if gone["detail"] else ""),
                         package, version, held=status)
                elif reason in COUNTED:
                    counted.append((package, version, status, reason))
                elif reason not in BESIDE + NOT_THE_NETWORK + (YANKED,):
                    stop("unknown_reason", "held_left.csv gives a reason "
                         f"this check does not know: {reason!r}", package,
                         version, held=status)
                continue

            if now not in FOUND:
                stop("not_a_result", f"the run's files give this held "
                     f"release the status {now}, which a run that starts "
                     "from the data does not write for one", package,
                     version, held=status)
                continue

            held_rows = data["changes"].get(key, {})
            new_rows = rows.get(key, {})
            if status in VERDICTS:
                if now == "no_baseline":
                    stop("verdict_lost", f"held as {status}, and the run "
                         "writes no_baseline", package, version, held=status)
                    continue
                differ = compare(held_rows, new_rows)
                if differ:
                    stop("rows_differ", f"held as {status} with "
                         f"{len(held_rows)} row(s), and the run finds "
                         f"{len(new_rows)}: {differ['text']}"
                         + (". It is on the reviewed list now: a run "
                            "started now leaves it as it is held"
                            if key in accepted else ""), package,
                         version, held=status, examples=differ["examples"])
                    continue
                held_day = data["releases"][key][2]
                if held_day and day(plan_row.get("released_at")) != held_day:
                    stop("date_differs", f"the release's date is "
                         f"{held_day} in the data file and "
                         f"{day(plan_row.get('released_at')) or 'none'} in "
                         "the run", package, version, held=status)
                    continue
                same[f"{status}, the same"
                     + (" rows" if status == "analysed" else "")] += 1
                continue

            # Held without a verdict: no_baseline, unknown, analysis_failed.
            if now == "analysed":
                if key in accepted:
                    used.add(key)
                    listed[f"{status}, now with rows, reviewed"].append(key)
                else:
                    stop("first_rows", f"held as {status}, and the run now "
                         f"finds {len(new_rows)} change(s). Not loaded "
                         "until the release has been looked at and named in "
                         "ml/ingest/accepted_releases.txt", package, version,
                         held=status, rows=len(new_rows))
                continue
            if status == now == "no_baseline":
                same["no_baseline, the same"] += 1
            elif status == "analysis_failed":
                if key in accepted:
                    used.add(key)
                    listed[f"analysis_failed, now {now}, reviewed"
                           ].append(key)
                else:
                    listed[f"analysis_failed, now {now}: a load keeps "
                           "analysis_failed until it is reviewed"
                           ].append(key)
            else:
                listed[f"{status}, now {now}"].append(key)

    limit = share * n_held
    if len(counted) > limit:
        stop("too_many_not_had", f"{len(counted)} held releases could not "
             f"be had, more than {share:.0%} of the {n_held:,} held "
             f"({limit:.1f}): that many at once looks like an outage")

    # What the data file holds outside a chain (yanked, no source) and
    # what it does not hold at all: nothing to compare, counted only.
    other, new = collections.Counter(), collections.Counter()
    for key, r in found.items():
        status = r["analysis_status"]
        held_as = data["statuses"].get(key[0], {}).get(key[1])
        if held_as is None:
            if status != "unknown":
                new[status] += 1
        elif held_as not in HELD_CHAIN and status not in (held_as, "unknown"):
            other[f"held as {held_as}, now {status}"] += 1

    return {
        "mode": mode, "may_be_loaded": not stops, "stops": stops,
        "packages_judged": len(judged), "held_releases": n_held,
        "same": dict(same),
        "listed": {k: sorted(v) for k, v in sorted(listed.items())},
        "not_analysed_again": {k: sorted(v) for k, v in
                               sorted(left_by.items())},
        "counted": sorted(counted), "limit": limit, "share": share,
        "new_releases": dict(new), "held_outside_a_chain": dict(other),
        "reviewed_used": sorted(used),
        "reviewed_unused": sorted(set(accepted) - used
                                  - set(data["taken_back"])),
        "not_picked_up": run["not_picked_up"],
        "rows_in_the_run": len(plan["changes"]),
        "rows_dropped_as_duplicates": int(plan["dropped"]),
    }


def compare(held: dict, new: dict) -> dict | None:
    """How the rows of one release differ, or None when they do not."""
    only_held = sorted(set(held) - set(new))
    only_new = sorted(set(new) - set(held))
    columns = collections.Counter()
    examples = []
    for key in sorted(set(held) & set(new)):
        bad = [c for c in COLS if norm(held[key][c], c) != norm(new[key][c], c)]
        columns.update(bad)
        if bad and len(examples) < 3:
            examples.append({"symbol": key[2], "kind": key[3],
                             "sub_target": key[4],
                             "differs": {c: [held[key][c], new[key][c]]
                                         for c in bad}})
    if not (only_held or only_new or columns):
        return None
    parts = []
    if only_held:
        parts.append(f"{len(only_held)} held row(s) are not found")
    if only_new:
        parts.append(f"{len(only_new)} row(s) are not held")
    if columns:
        parts.append("rows on both sides differ in " + ", ".join(
            f"{c} ({n})" for c, n in sorted(columns.items())))
    for key in only_held[:2]:
        examples.append({"only_held": list(key[2:])})
    for key in only_new[:2]:
        examples.append({"only_in_the_run": list(key[2:])})
    return {"text": "; ".join(parts), "examples": examples}


# ----------------------------------------------------------------- printing

def describe(result: dict, show: int = 12) -> str:
    lines = []

    def some(items, fmt):
        for x in items[:show]:
            lines.append("      " + fmt(x))
        if len(items) > show:
            lines.append(f"      ... and {len(items) - show:,} more "
                         "(check_run.json has them all)")

    lines.append(f"{result['packages_judged']:,} packages the data file "
                 f"holds, {result['held_releases']:,} held releases in "
                 "their chains.")
    if result["mode"] == "new_only":
        lines.append("A --new-only run: no held release may be in its "
                     "files.")
    lines.append("")
    lines.append("AS HELD")
    for what, n in sorted(result["same"].items()):
        lines.append(f"  {n:>6,}  {what}")
    if result["listed"]:
        lines.append("")
        lines.append("DIFFERENT FROM HELD, AND ALLOWED")
        for what, keys in result["listed"].items():
            lines.append(f"  {len(keys):>6,}  {what}")
            some(keys, lambda k: f"{k[0]} {k[1]}")
    if result["not_analysed_again"]:
        lines.append("")
        lines.append("NOT ANALYSED AGAIN (they stay as the data file has "
                     "them)")
        for reason, items in result["not_analysed_again"].items():
            lines.append(f"  {len(items):>6,}  {reason}")
            some(items, lambda x: f"{x[0]} {x[1]}  (held as {x[2]})")
        lines.append(f"  counted as not to be had: {len(result['counted'])}"
                     f"; the run stops above {result['limit']:.1f} "
                     f"({result['share']:.0%} of the held releases)")
    lines.append("")
    lines.append("NOT IN THE DATA FILE: "
                 + (", ".join(f"{n:,} {s}" for s, n in
                              sorted(result["new_releases"].items()))
                    or "no release"))
    for what, n in sorted(result["held_outside_a_chain"].items()):
        lines.append(f"  {n:>6,}  {what}")
    lines.append(f"{result['rows_in_the_run']:,} rows in the run"
                 + (f" ({result['rows_dropped_as_duplicates']} more dropped "
                    "as duplicates of a key)"
                    if result["rows_dropped_as_duplicates"] else "") + ".")
    if result["not_picked_up"]:
        later = result["not_picked_up"]
        lines.append("")
        lines.append(f"NOT PICKED UP: {sum(map(len, later.values()))} "
                     f"release(s) of {len(later)} package(s) came out since "
                     "the data file's last day under a lower version than "
                     "the newest one this run takes")
        some(list(later.items()), lambda x: f"{x[0]}: {' '.join(x[1])}")
    if result["reviewed_unused"]:
        lines.append("")
        lines.append("Named in accepted_releases.txt and not needed by this "
                     "run: " + ", ".join(f"{p} {v}" for p, v in
                                         result["reviewed_unused"][:show]))
    lines.append("")
    if result["may_be_loaded"]:
        lines.append("THE RUN MAY BE LOADED.")
        return "\n".join(lines)
    by = collections.Counter(s["why"] for s in result["stops"])
    lines.append(f"STOP: {len(result['stops'])} reason(s) not to load this "
                 "run (" + ", ".join(f"{n} {w}" for w, n in sorted(
                     by.items())) + ")")
    shown = collections.Counter()
    for s in result["stops"]:
        shown[s["why"]] += 1
        if shown[s["why"]] > show:
            continue
        where = " ".join(x for x in (s["package"], s["version"]) if x)
        lines.append(f"  [{s['why']}] " + (where + ": " if where else "")
                     + s["text"])
        for e in s.get("examples", [])[:3]:
            lines.append("        " + json.dumps(e, default=str)[:300])
    for why, n in sorted(shown.items()):
        if n > show:
            lines.append(f"  [{why}] ... and {n - show:,} more "
                         "(check_run.json has them all)")
    if by.get("rows_differ"):
        lines.append("A held release whose rows differ is looked at by "
                     "hand. To keep what the data file holds for it, both "
                     "sides\nname it in ml/ingest/accepted_releases.txt; a "
                     "run started after that leaves it alone.")
    lines.append("Nothing of this run is to be loaded.")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Check a run that started from the published data "
                    "against the data file, before it is loaded.")
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("data"),
                    help="the run's folder (default: data)")
    ap.add_argument("--held", type=pathlib.Path, default=None,
                    help="the data file the run started from (default: "
                         "fixer/data/breakrank.sqlite)")
    ap.add_argument("--partial", action="store_true",
                    help="the run was made on fewer packages than the data "
                         "file holds: judge only those")
    args = ap.parse_args()

    files = RunFiles(args.out)
    held_path = BUNDLE if args.held is None else args.held
    if not held_path.is_file():
        sys.exit(f"--held: {held_path} is not there")
    if not files.done.exists():
        sys.exit(f"{files.done} is not there: no run was made in "
                 f"{files.out}")
    try:
        data = read_data_file(held_path)
        accepted = get_accepted_releases() | looked_at(data)
    except ValueError as e:
        sys.exit(str(e))
    run = read_run(files)
    plan = records(run)
    result = judge(data, run, plan, sha256(held_path), accepted,
                   partial=args.partial)
    print(f"The run in {files.out} against {held_path}\n")
    print(describe(result))
    (files.out / "check_run.json").write_text(
        json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
    sys.exit(0 if result["may_be_loaded"] else 1)


if __name__ == "__main__":
    main()
