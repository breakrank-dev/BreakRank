"""
The next data file: the one a run started from, and the run (NOTES §47).

    python scripts/next_bundle.py                       the run in data/
    python scripts/next_bundle.py --out data/catchup --held held.sqlite

For a run that started from a published data file (ml/ingest/run_ingest.py
--catchup or --new-only) and may be loaded: scripts/check_run.py's
questions are asked again here, and a run that does not pass makes no
data file. Reads that data file and the run's files, no database and no
secret, and writes into the folder `next` in the run's folder:

  breakrank.sqlite                    the new data file (fixer/bundle.py
                                      has its tables)
  breakrank-<day>T<time>Z.sqlite.gz   the same, packed, and
  latest.json                         what it is: these two are for the
                                      release on GitHub from which
                                      fixer/update.py fetches
  usage-packages-<day>.csv            the packages that were scanned, when
                                      the run has a usage scan of its own

When nothing came out since, there is nothing to publish: it says so and
makes no folder.

WHAT IS IN IT. The releases of the file the run started from and those of
the run, with their rows. A held release that the run left alone is as
the older file has it: the run's files have nothing on it, and the table
lacks the export paths of those that are on the reviewed list. One that
both have is what the run found, as a load writes it, with the loader's
one exception: a release held as analysis_failed in which the run found
nothing changed stays analysis_failed until it is reviewed (ml/db.py,
rule C). Verdicts that are taken back (ml/ingest/taken_back.txt) are out
of the older file already, as everywhere.

The table is not asked. After the load, scripts/check_table.py --no-run
holds it to the new file, row for row, before that is published.

THE COUNTS are those of the run's own usage scan (ml/ingest/run_usage.py),
or, for a night without one, those of the scan before: the data file has
the count of every name in use, not only of its rows. All rows get them
anew, the older ones too, as the site joins them.
"""

import argparse
import collections
import gzip
import hashlib
import json
import pathlib
import shutil
import sqlite3
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_bundle as bb  # noqa: E402
import check_run as cr  # noqa: E402
import ml.db as db  # noqa: E402
from ml.ingest.packages import get_accepted_releases  # noqa: E402
from ml.ingest.run_ingest import (BUNDLE, RunFiles,  # noqa: E402
                                  frozen_reasons)

FOLDER = "next"


def read_rest(path: pathlib.Path) -> dict:
    """What check_run.read_data_file leaves out of a data file: the ranks,
    the counts of all names (None in a file from before January 2027) and
    the manifest."""
    uri = pathlib.Path(path).resolve().as_uri() + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        ranks = dict(con.execute("SELECT name, download_rank FROM package"))
        manifest = dict(con.execute("SELECT key, value FROM manifest"))
        there = con.execute("SELECT 1 FROM sqlite_master WHERE type = "
                            "'table' AND name = 'usage'").fetchone()
        usage = (dict(con.execute("SELECT symbol, user_count FROM usage"))
                 if there else {})
    finally:
        con.close()
    return {"ranks": ranks, "manifest": manifest, "usage": usage or None}


def counts_of(files: RunFiles, rest: dict) -> tuple[dict, dict]:
    """How many packages use each name, and what the manifest says of the
    scan that counted them."""
    said = files.out / "usage.json"
    if said.exists():
        scan = json.loads(said.read_text(encoding="utf-8"))
        rows = files.changes.read_bytes() if files.changes.exists() else b""
        if not scan.get("finished_at"):
            sys.exit(f"{said}: the usage scan is not finished.")
        if scan.get("changes_sha256") != hashlib.sha256(rows).hexdigest():
            sys.exit(f"{said}: the usage scan was made for other rows than "
                     "the run's.")
        counts = files.out / "usage.csv"
        if not counts.exists() or scan.get("usage_sha256") != (
                hashlib.sha256(counts.read_bytes()).hexdigest()):
            sys.exit(f"{counts} is not the file the usage scan wrote, by the "
                     f"sha256 in {said}.")
        usage = pd.read_csv(counts, dtype={"symbol": str},
                            keep_default_na=False)
        return bb.counts_in(usage), {
            "usage_scanned_at": scan["finished_at"],
            "usage_list_of": scan["list_of"],
            "usage_packages": str(scan["packages"]),
            "usage_packages_read": str(scan["scanned"])}
    if rest["usage"] is None:
        sys.exit(f"There is no usage scan in {files.out} (usage.json), and "
                 "the data file the run started from has no list of counts: "
                 "the new rows would have none. Run ml/ingest/run_usage.py "
                 "first.")
    return rest["usage"], {k: v for k, v in rest["manifest"].items()
                           if k.startswith("usage_")}


def together(data: dict, plan: dict, accepted: set) -> tuple[dict, dict]:
    """The releases {(package, version): (status, n_changes, day)} and
    their rows {(package, version): [row, ...]} as a load of the run
    leaves them. `data` is check_run.read_data_file's, `plan`
    check_run.records'."""
    releases = dict(data["releases"])
    rows = {key: list(held.values()) for key, held in data["changes"].items()}
    found = collections.defaultdict(list)
    for c in plan["changes"]:
        found[(c["package"], c["version_to"])].append(c)
    for r in plan["releases"]:
        key = (r["package"], str(r["version"]))
        was = releases[key][0] if key in releases else None
        now = r["analysis_status"]
        if was is not None and now == db.UNKNOWN:
            continue        # named only as the older side of a pair
        if (was == "analysis_failed" and key not in accepted
                and now in ("analysed_clean", "no_baseline")):
            continue                                            # rule C
        releases[key] = (now, int(r["n_changes"]),
                         cr.day(r.get("released_at")))
        rows[key] = found.get(key, [])
    return releases, {key: some for key, some in rows.items() if some}


def the_plan(releases: dict, rows: dict, ranks: dict, counts: dict,
             plan: dict) -> dict:
    """The records build_bundle.write takes, each row with today's counts.
    What was left out is the run's (`plan`)."""
    changes = []
    for key in sorted(rows):
        for c in sorted(rows[key], key=lambda c: [c[k] for k in bb.KEY]):
            exact, most = bb.used_by(c["symbol"], c["export_paths"] or "",
                                     counts)
            changes.append({**c, "export_paths": c["export_paths"] or "",
                            "user_count": exact, "alias_user_count": most})
    names = sorted({p for p, _ in releases}, key=lambda n: (ranks[n], n))
    return {"packages": [{"name": n, "download_rank": ranks[n]}
                         for n in names],
            "releases": [{"package": p, "version": v, "released_at": at
                          or None, "analysis_status": status, "n_changes": n}
                         for (p, v), (status, n, at)
                         in sorted(releases.items())],
            "changes": changes, "dropped": plan["dropped"],
            "not_changes": plan["not_changes"]}


def news(data: dict, releases: dict, rows: dict, plan: dict) -> dict:
    """What is other than in the data file the run started from."""
    held = {tuple(row[k] for k in bb.KEY): row
            for some in data["changes"].values() for row in some.values()}
    now = {tuple(c[k] for k in bb.KEY): c for c in plan["changes"]}
    return {
        "releases that are new": len(set(releases) - set(data["releases"])),
        "releases with another verdict": sum(
            releases[k] != data["releases"][k]
            for k in set(releases) & set(data["releases"])),
        "rows that are new": len(set(now) - set(held)),
        "rows that are gone": len(set(held) - set(now)),
        "rows with other counts": sum(
            (now[k]["user_count"], now[k]["alias_user_count"])
            != (held[k]["user_count"], held[k]["alias_user_count"])
            for k in set(now) & set(held)),
    }


def unlike(path: pathlib.Path, releases: dict, rows: dict) -> str:
    """Read the file again: "" when it holds just this."""
    got = cr.read_data_file(path)
    if got["releases"] != releases:
        return "the releases"
    if {k: len(v) for k, v in got["changes"].items()} != {
            k: len(v) for k, v in rows.items()}:
        return "the number of rows of a release"
    for key, some in rows.items():
        for c in some:
            back = got["changes"][key].get(tuple(c[k] for k in bb.KEY))
            if back is None or any(cr.norm(back[x], x) != cr.norm(c[x], x)
                                   for x in cr.COLS):
                return f"{key[0]} {key[1]} {c['symbol']}"
    return ""


def pack(data_file: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """The packed file and latest.json, beside the data file."""
    built_at = read_rest(data_file)["manifest"]["built_at"]
    stamp = built_at.replace("-", "").replace(":", "")
    packed = data_file.with_name(f"breakrank-{stamp}.sqlite.gz")
    with data_file.open("rb") as f, packed.open("wb") as out, gzip.GzipFile(
            filename="", mode="wb", fileobj=out, mtime=0) as z:
        shutil.copyfileobj(f, z)
    latest = data_file.with_name("latest.json")
    latest.write_text(json.dumps({
        "schema_version": bb.SCHEMA_VERSION, "built_at": built_at,
        "file": packed.name, "bytes": packed.stat().st_size,
        "sha256": cr.sha256(packed), "data_bytes": data_file.stat().st_size,
        "data_sha256": cr.sha256(data_file)}, indent=1) + "\n",
        encoding="utf-8")
    return packed, latest


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Make the next data file from the one a run started "
                    "from and the run.")
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("data"),
                    help="the run's folder (default: data)")
    ap.add_argument("--held", type=pathlib.Path, default=None,
                    help="the data file the run started from (default: "
                         "fixer/data/breakrank.sqlite)")
    args = ap.parse_args()

    files = RunFiles(args.out)
    held_path = BUNDLE if args.held is None else args.held
    if not held_path.is_file():
        sys.exit(f"--held: {held_path} is not there")
    reasons = frozen_reasons(files.out)
    if reasons:
        sys.exit("Refusing to write there:\n  " + "\n  ".join(reasons))
    if not files.done.exists():
        sys.exit(f"{files.done} is not there: no run was made in "
                 f"{files.out}")
    try:
        data = cr.read_data_file(held_path)
        accepted = get_accepted_releases() | cr.looked_at(data)
    except ValueError as e:
        sys.exit(str(e))
    run = cr.read_run(files)
    plan = cr.records(run)
    held_sha256 = cr.sha256(held_path)
    stops = cr.judge(data, run, plan, held_sha256, accepted)["stops"]
    if stops:
        sys.exit(f"The run in {files.out} may not be loaded: {len(stops)} "
                 "reason(s), scripts/check_run.py has them. No data file "
                 "was made.")
    rest = read_rest(held_path)
    counts, of_the_scan = counts_of(files, rest)

    releases, rows = together(data, plan, accepted)
    ranks = {**rest["ranks"], **{p["name"]: p["download_rank"]
                                 for p in plan["packages"]}}
    new = the_plan(releases, rows, ranks, counts, plan)
    other = news(data, releases, rows, new)
    print(f"{held_path}, built {rest['manifest'].get('built_at')}, and the "
          f"run in {files.out}:")
    for what, n in other.items():
        print(f"  {n:>7,}  {what}")
    if not any(other.values()):
        print("Nothing came out since. There is no new data file.")
        return

    folder = files.out / FOLDER
    folder.mkdir(exist_ok=True)
    for old in [*folder.glob("breakrank*"), *folder.glob("usage-packages-*"),
                folder / "latest.json"]:
        old.unlink(missing_ok=True)
    out = folder / "breakrank.sqlite"
    bb.write(out, new, {"changes": files.changes, "releases": files.releases,
                        "usage": files.out / "usage.csv",
                        "packages": files.packages},
             usage=counts, more={
                 "started_from": rest["manifest"].get("built_at", ""),
                 "started_from_sha256": held_sha256,
                 "run_mode": run["info"]["mode"],
                 "newest_release": max(at for _, _, at in releases.values()),
                 **of_the_scan})
    wrong = unlike(out, releases, rows)
    if wrong:
        out.unlink()
        sys.exit(f"REFUSING: what was written is not what was read again "
                 f"({wrong}). No data file was made.")
    packed, latest = pack(out)
    made = [out, packed, latest]
    listed = files.out / "usage_packages.csv"
    if (files.out / "usage.json").exists() and listed.exists():
        day = of_the_scan["usage_scanned_at"][:10].replace("-", "")
        made.append(folder / f"usage-packages-{day}.csv")
        shutil.copyfile(listed, made[-1])
    print(f"\n{len(new['packages']):,} packages, {len(releases):,} releases, "
          f"{len(new['changes']):,} changes, newest release "
          f"{max(at for _, _, at in releases.values())}; counts of "
          f"{len(counts):,} names, from the scan of "
          f"{of_the_scan.get('usage_scanned_at', '')[:10]}")
    for path in made:
        print(f"  {path.stat().st_size:>12,}  {path}")


if __name__ == "__main__":
    main()
