"""
Is the next data file the one a load leaves in the table, and does the
tool fetch it whole or not at all? (NOTES §47)

    python scripts/test_next_bundle.py

No database and no network. The six packages and the runs are those of
scripts/test_check_run.py; the table is the stand-in of
scripts/test_check_table.py; GitHub's answers are the files of a folder.
What is expected was written down first:

  long values   A changed attribute value of more than 1,000 characters is
                1,000 characters long in the file: its beginning, how many
                there are, the sha256 of all. Shortened again it stays as
                it is, and two that differ in their last character stay
                two. A changed default is never touched.
  a catch-up    The data file of September holds 23 releases and 10 rows.
                The run finds 12 new releases and 7 new rows, one of them
                in urllib3 1.1, which is reviewed. The next file has 35
                releases and 17 rows: 17 analysed, 11 clean, 5 without a
                baseline and 2 failed. The two that had failed stay so,
                though the run has a result for them: they are not
                reviewed. The row of a release the run left alone comes
                from the older file. Every row has the count of the new
                scan, the older ones too.
  a night       From that file, with one more release of each package and
                no scan of its own: 6 releases and 6 rows more, whose
                counts come from the list in the file it started from.
                When nothing came out, no file is made.
  refused       A run that check_run.py stops, a scan that is not finished
                or was made for other rows, counts that are not the file
                the scan wrote, no counts at all, the folder
                with the frozen data: no data file, and nothing written.
  the table     The table as a load leaves it holds the new file. With one
                row changed it does not, and the file is not published.
  the fetch     What is put in place is the file that was made, byte for
                byte. A file that was cut off, one that is another one, one
                the tool cannot read, a connection that breaks off, a
                latest.json that is none: the older file stays, nothing
                else is left in the folder, and the exit code is 2. An
                error of the server is tried again.
  which one     The tool reads the fetched file when it was built later
                than its own, its own when it was not or when the fetched
                one is broken, and before both the one that
                BREAKRANK_BUNDLE names.
"""

import collections
import contextlib
import copy
import gzip
import hashlib
import http.client
import io
import json
import os
import pathlib
import shutil
import sqlite3
import sys
import tempfile
import urllib.error

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_bundle as bb  # noqa: E402
import check_run as cr  # noqa: E402
import check_table as ct  # noqa: E402
import fixer.bundle as fb  # noqa: E402
import fixer.cli as cli  # noqa: E402
import fixer.update as fu  # noqa: E402
import ml.ingest.run_ingest as ri  # noqa: E402
import next_bundle as nb  # noqa: E402
import test_check_run as tc  # noqa: E402
import test_check_table as tt  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []
VALUE, DEFAULT = "ATTRIBUTE_CHANGED_VALUE", "PARAMETER_CHANGED_DEFAULT"


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


# ------------------------------------------------------------ long values

def case_long():
    print("\n1. LONG VALUES")
    words = "x: Attribute value was changed: " + "1" * 968
    check("1,000 characters stay as they are",
          (len(words), fb.short_message(VALUE, words) == words), (1000, True))
    long = words + "2"
    got = fb.short_message(VALUE, long)
    end = ("... [1001 characters, sha256 "
           + hashlib.sha256(long.encode()).hexdigest() + "]")
    check("one more, and it is its beginning, how many there are and the "
          "sha256 of all, 1,000 characters again",
          (len(got), got == long[:1000 - len(end)] + end), (1000, True))
    check("shortened again it stays as it is; one that differs in the last "
          "character alone is another one",
          (fb.short_message(VALUE, got) == got,
           fb.short_message(VALUE, words + "3") == got), (True, False))
    check("characters are counted, not bytes",
          "[1001 characters," in fb.short_message(VALUE, "\u00e9" * 1001),
          True)
    check("a changed default is never shortened, its value neither",
          (len(fb.short_message(DEFAULT, "d" * 5000)),
           len(fb.short_value(DEFAULT, "d" * 5000))), (5000, 5000))
    check("a value for the eye: 200 characters stay, of 201 the first 197 "
          "and three points; none stays none",
          (fb.short_value(VALUE, "v" * 200), fb.short_value(VALUE, "v" * 201),
           fb.short_value(VALUE, None)),
          ("v" * 200, "v" * 197 + "...", None))
    check("the database is asked to shorten at the same length",
          (ct.SHORT_DETAIL.count(str(fb.LONG_MESSAGE)), fb.LONG_MESSAGE),
          (2, 1000))


def case_long_rows(tmp, held_path):
    old, new = "[" + "1, " * 700 + "1]", "[" + "2, " * 700 + "2]"
    words = f"big: Attribute value was changed: {old} -> {new}"
    frame = tc.pd.DataFrame([{
        "package": "boto3", "version_from": "1.0", "version_to": "1.1",
        "symbol": "boto3.big", "kind": VALUE, "sub_target": "",
        "explanation": words, "export_paths": "", "is_private": False,
        "module_depth": 1, "inherited_by": 0}])
    none = tc.pd.DataFrame({"symbol": [], "user_count": []})
    row = bb.change_records(frame, {("boto3", "1.1"): 1}, none)[0]
    check("the builder reads both values from the whole message and then "
          "shortens all three",
          (row["message"] == fb.short_message(VALUE, words),
           row["old_value"], row["new_value"]),
          (True, old[:197] + "...", new[:197] + "..."))
    # The same row, in a data file from before: in full.
    whole = tmp / "whole.sqlite"
    shutil.copy(held_path, whole)
    con = sqlite3.connect(whole)
    con.execute("INSERT INTO change (package, version_from, version_to, "
                "symbol, kind, message, old_value, new_value, is_private, "
                "module_depth, public_depth, inherited_by, user_count, "
                "alias_user_count, score) VALUES ('boto3', '1.0', '1.1', "
                f"'boto3.big', '{VALUE}', ?, ?, ?, 0, 1, 1, 0, 0, 0, -1)",
                (words, old, new))
    con.commit()
    con.close()
    held = cr.read_data_file(whole)["changes"][("boto3", "1.1")][
        ("boto3", "1.1", "boto3.big", VALUE, "")]
    check("read from an older data file, which has it in full, the row is "
          "the same as the run's",
          [held[k] == row[k] for k in ("message", "old_value", "new_value")],
          [True] * 3)


# ----------------------------------------------------- the next data file

REVIEWED = {("urllib3", "1.1"), ("idna", "1.1")}
USED = {"boto3.gone": 3, "idna.gone": 2, "urllib3.gone": 5, "idna.keep": 7,
        "elsewhere.name": 9}


def scan(files, used=None, **more):
    """The files of a usage scan of the run's rows."""
    rows = files.changes.read_bytes()
    counts = "symbol,user_count\n" + "".join(
        f"{s},{n}\n" for s, n in (used or USED).items())
    said = {"finished_at": "2027-01-05T03:00:00Z", "list_of": "2027-01-01",
            "packages": 1500, "scanned": 1465,
            "changes_sha256": hashlib.sha256(rows).hexdigest(),
            "usage_sha256": hashlib.sha256(counts.encode()).hexdigest(),
            **more}
    (files.out / "usage.json").write_text(json.dumps(said))
    (files.out / "usage.csv").write_text(counts)
    (files.out / "usage_packages.csv").write_text("rank,package\n1,boto3\n")


def make(files, held_path, reviewed=REVIEWED):
    """(exit code or message, what was printed) of the real command."""
    real, listed = sys.argv, nb.get_accepted_releases
    sys.argv = ["next_bundle.py", "--out", str(files.out), "--held",
                str(held_path)]
    nb.get_accepted_releases = lambda: set(reviewed)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            nb.main()
        code = 0
    except SystemExit as e:
        code = e.code
    finally:
        sys.argv, nb.get_accepted_releases = real, listed
    return code, out.getvalue()


def rows_of(data):
    return {(*key[:2], full[2]): (row["user_count"], row["alias_user_count"])
            for key, some in data["changes"].items()
            for full, row in some.items()}


def case_catch_up(tmp, held_path, held):
    print("\n2. THE DATA FILE AFTER A CATCH-UP")
    files = tc.catchup(tmp, "next-all", held,
                       {"idna": {"reviewed": {"1.1"}}})
    scan(files)
    code, said = make(files, held_path)
    folder = files.out / "next"
    check("it says what is new", (code, [line.split(None, 1) for line in
                                         said.splitlines()[1:6]]),
          (0, [["12", "releases that are new"],
               ["3", "releases with another verdict"],
               ["7", "rows that are new"], ["0", "rows that are gone"],
               ["3", "rows with other counts"]]))
    made = sorted(p.name for p in folder.iterdir())
    built = json.loads((folder / "latest.json").read_text())["built_at"]
    stamp = built.replace("-", "").replace(":", "")
    check("the files: the data file, packed, what it is, and the packages "
          "that were scanned",
          made, sorted(["breakrank.sqlite", f"breakrank-{stamp}.sqlite.gz",
                        "latest.json", "usage-packages-20270105.csv"]))
    path = folder / "breakrank.sqlite"
    data = cr.read_data_file(path)
    check("35 releases, by what each is",
          (len(data["releases"]), collections.Counter(
              r[0] for r in data["releases"].values())),
          (35, {"analysed": 17, "analysed_clean": 11, "no_baseline": 5,
                "analysis_failed": 2}))
    check("the two that had failed stay so until they are reviewed; the "
          "reviewed one, one without a baseline and one that was unknown "
          "have what the run found",
          [data["releases"][k][:2] for k in (
              ("urllib3", "1.2"), ("typing-extensions", "1.1"),
              ("urllib3", "1.1"), ("typing-extensions", "1.2"),
              ("certifi", "1.0"))],
          [("analysis_failed", 0), ("analysis_failed", 0), ("analysed", 1),
           ("analysed_clean", 0), ("no_baseline", 0)])
    rows = rows_of(data)
    older = cr.read_data_file(held_path)["changes"][("idna", "1.1")]
    key = ("idna", "1.1", "idna.gone", "OBJECT_REMOVED", "")
    check("17 rows. idna 1.1 was left alone, and its row is the older "
          "file's",
          (len(rows), {k: v for k, v in data["changes"][("idna", "1.1")][
              key].items() if "count" not in k and k != "id"}
           == {k: v for k, v in older[key].items()
               if "count" not in k and k != "id"}), (17, True))
    check("every row has its count from the new scan: the older rows, the "
          "new ones, and 0 where nobody uses the name",
          [rows[k][0] for k in (
              ("boto3", "1.1", "boto3.gone"), ("idna", "1.1", "idna.gone"),
              ("urllib3", "1.1", "urllib3.gone"), ("idna", "2.0", "idna.keep"),
              ("idna", "2.2", "idna.keep"), ("boto3", "2.2", "boto3.keep"))],
          [3, 2, 5, 7, 7, 0])
    rest = nb.read_rest(path)
    check("all names in use are in the file with their counts, also those "
          "that are in no row", rest["usage"], USED)
    check("the manifest says from what it was made, how far it goes, and "
          "when the scan was and from which list",
          {k: rest["manifest"].get(k) for k in (
              "schema_version", "started_from_sha256", "run_mode",
              "newest_release", "usage_scanned_at", "usage_list_of",
              "usage_packages", "usage_packages_read", "n_changes")},
          {"schema_version": "2", "started_from_sha256": cr.sha256(held_path),
           "run_mode": "catchup", "newest_release": "2026-11-10",
           "usage_scanned_at": "2027-01-05T03:00:00Z",
           "usage_list_of": "2027-01-01", "usage_packages": "1500",
           "usage_packages_read": "1465", "n_changes": "17"})
    again = tmp / "reviewed"
    shutil.copytree(files.out, again)
    make(ri.RunFiles(again), held_path, REVIEWED | {("urllib3", "1.2")})
    check("once one of the two is reviewed, it is what the run found",
          [cr.read_data_file(again / "next" / "breakrank.sqlite")[
              "releases"][k][0] for k in (("urllib3", "1.2"),
                                          ("typing-extensions", "1.1"))],
          ["analysed_clean", "analysis_failed"])
    with fb.Bundle(path) as b:
        check("the tool reads it",
              (b.counts(), [r.version for r in b.releases("idna")]),
              ({"packages": 6, "releases": 35, "changes": 17},
               ["1.0", "1.1", "1.2", "2.0", "2.1", "2.2"]))
    check("a row's second count is the most over its paths",
          (bb.used_by("a.b.C", "a.C;a.D", {"a.b.C": 1, "a.C": 4}),
           bb.used_by("a.b.C", "", {})), ((1, 4), (0, 0)))
    return files, path


def case_night(tmp, held_path, first):
    print("\n3. A NIGHT AFTER IT")
    before = {v: d for v, d in tc.TODAY.items() if v != "2.2"}
    day = tc.catchup(tmp, "next-day", ri.read_held(held_path),
                     {"idna": {"reviewed": {"1.1"}}}, today=before)
    scan(day)
    code, _ = make(day, held_path)
    start = day.out / "next" / "breakrank.sqlite"
    held = ri.read_held(start)
    night = tc.catchup(tmp, "night", held, mode="new_only")
    code2, said = make(night, start)
    data = cr.read_data_file(night.out / "next" / "breakrank.sqlite")
    rows = rows_of(data)
    check("one more release of each package, with a row each; their counts "
          "come from the list in the file the night started from",
          (code, code2, len(cr.read_data_file(start)["releases"]),
           len(data["releases"]), len(rows), rows[("idna", "2.2",
                                                   "idna.keep")][0]),
          (0, 0, 29, 35, 17, 7))
    rest = nb.read_rest(night.out / "next" / "breakrank.sqlite")
    check("the counts and what is said of their scan go on to the next "
          "file, and no list of packages is made again",
          (rest["usage"], rest["manifest"]["usage_scanned_at"],
           rest["manifest"]["run_mode"],
           [p.name for p in (night.out / "next").glob("usage*")]),
          (USED, "2027-01-05T03:00:00Z", "new_only", []))
    check("it is the file the catch-up makes in one go",
          (data["releases"], rows),
          (cr.read_data_file(first)["releases"],
           rows_of(cr.read_data_file(first))))
    quiet = tc.catchup(tmp, "quiet", ri.read_held(first), mode="new_only")
    code, said = make(quiet, first)
    check("a night in which nothing came out makes no file and says so",
          (code, "Nothing came out since. There is no new data file." in said,
           (quiet.out / "next").exists()), (0, True, False))


def case_refused(tmp, held_path, held, good):
    print("\n4. NO DATA FILE")

    def tried(files, held_path=held_path, reviewed=REVIEWED):
        shutil.rmtree(files.out / "next", ignore_errors=True)
        code, _ = make(files, held_path, reviewed)
        return str(code), (files.out / "next").exists()

    code, there = tried(good, reviewed={("idna", "1.1")})
    check("a run that check_run.py stops: urllib3 1.1 has a row and is not "
          "reviewed",
          ("may not be loaded: 1 reason(s)" in code, there), (True, False))
    files = tc.catchup(tmp, "next-none", held,
                       {"idna": {"reviewed": {"1.1"}}})
    code, there = tried(files)
    check("no scan, and the older data file has no list of counts",
          ("the new rows would have none" in code, there), (True, False))
    scan(files, finished_at=None)
    first = tried(files)
    scan(files, changes_sha256="0" * 64)
    second = tried(files)
    scan(files)
    counts = files.out / "usage.csv"
    counts.write_bytes(counts.read_bytes()[:-20])
    cut = tried(files)
    counts.unlink()
    gone = tried(files)
    check("a scan that is not finished, and one that was made for other "
          "rows; counts that were cut off, and none",
          (["is not finished" in first[0], "for other rows" in second[0],
            *("is not the file the usage scan wrote" in c
              for c, _ in (cut, gone))],
           [there for _, there in (first, second, cut, gone)]),
          ([True] * 4, [False] * 4))
    scan(files)
    real = bb.write
    bb.write = lambda out, plan, *a, **k: real(
        out, {**plan, "changes": plan["changes"][:-1]}, *a, **k)
    try:
        code, _ = tried(files)
    finally:
        bb.write = real
    check("a file that does not hold what it should: read again, it is "
          "refused and gone",
          ("what was written is not what was read again" in code,
           list((files.out / "next").iterdir())), (True, []))
    (files.out / "holdout.csv").write_text("sealed\n")
    code, there = tried(files)
    check("the folder with the frozen data",
          (code.startswith("Refusing to write there:"), there),
          (True, False))


def loaded(table, files, kept_failed):
    """The table as the load of the run leaves it (test_check_table.py,
    case 3), with the counts of its scan."""
    after = copy.deepcopy(table)
    send = ct.sending(cr.read_run(files))
    for key, row in send["rows"].items():
        after["rows"][key] = {**row, "score": send["scores"][key]}
    for key, r in send["releases"].items():
        if key not in kept_failed and r["status"] != "unknown":
            after["releases"][key] = {
                "status": r["status"], "n_changes": r["n_changes"],
                "day": r["day"], "version_from": r["version_from"]}
    after["usage"] = dict(USED)
    return after


def case_table(tmp, held_path, files, path):
    print("\n5. THE TABLE AFTER THE LOAD HOLDS THE NEW FILE")
    table = loaded(tt.september_table(tmp, cr.read_data_file(held_path)),
                   files, {("typing-extensions", "1.1"), ("urllib3", "1.2")})
    empty = tmp / "no-run-here"
    empty.mkdir()
    code, said, conn = tt.run_command(path, empty, table,
                                      options=("--no-run",))
    wrote = json.loads((empty / "check_table_after.json").read_text())
    check("--no-run: the 17 rows and 35 releases of the file are in the "
          "table and the same; nothing is said of a run, and none has to "
          "be there",
          (code, "17 of the data file's 17 rows are in the table and the "
           "same" in said, said.rstrip().endswith(
               "THE TABLE HOLDS THE DATA FILE."),
           "THE RUN AGAINST" in said, wrote["may_be_published"],
           conn.sql[0], {q.split()[0] for q in conn.sql[1:]}),
          (0, True, True, False, True, "SET TRANSACTION READ ONLY",
           {"SELECT"}))
    table["usage"]["idna.keep"] = 6
    code, said, _ = tt.run_command(path, files.out, table,
                                   options=("--no-run",))
    check("with another count in the table it stops, and says that the "
          "file is not to be published",
          (code, "STOP: 2 reason(s) not to publish the data file "
           "(2 row_differs)" in said,
           said.rstrip().endswith("It is not to be published.")),
          (1, True, True))
    real, sys.argv = sys.argv, ["check_table.py", "--no-run"]
    try:
        with contextlib.redirect_stderr(io.StringIO()) as err:
            ct.main()
        code = None
    except SystemExit as e:
        code = e.code
    finally:
        sys.argv = real
    check("--no-run without the file that was made is an error, and not a "
          "check of the published one",
          (code, "--no-run needs --held" in err.getvalue()), (2, True))
    long = "x: Attribute value was changed: " + "1" * 2000
    run = cr.read_run(files)
    run["changes"].loc[0, ["kind", "explanation"]] = [VALUE, long]
    sent = [r["detail"]["griffe_message"] for r in ct.sending(run)["rows"]
            .values() if r["detail"]["griffe_kind"] == VALUE]
    check("what a load would send is held to the table with its long values "
          "shortened, as the database sends them",
          sent, [fb.short_message(VALUE, long)])


# -------------------------------------------------------------- the fetch

class Broken(io.BytesIO):
    """An answer whose connection breaks off after the first piece."""

    def read(self, size=-1):
        got = super().read(size)
        if not got:
            raise http.client.IncompleteRead(b"")
        return got


class Site:
    """GitHub's answers: the files of a folder, by the last part of the
    address. A name in `fails` gives a 503 as many times as it says, one
    in `broken` breaks off, and one that is not there gives a 404."""

    def __init__(self, folder):
        self.folder, self.asked = folder, []
        self.fails, self.broken = {}, set()

    def urlopen(self, request, timeout):
        self.asked.append(request.full_url)
        name = request.full_url.rsplit("/", 1)[1]
        code = 0 if (self.folder / name).is_file() else 404
        if self.fails.get(name, 0) > 0:
            self.fails[name] -= 1
            code = 503
        if code:
            raise urllib.error.HTTPError(request.full_url, code,
                                         http.client.responses[code], {},
                                         None)
        kind = Broken if name in self.broken else io.BytesIO
        return kind((self.folder / name).read_bytes())


@contextlib.contextmanager
def served(folder):
    """(the address of latest.json, what answers there)."""
    site, real = Site(folder), (fu.urllib.request.urlopen, fu.WAITS)
    fu.urllib.request.urlopen, fu.WAITS = site.urlopen, (0, 0)
    try:
        yield "https://example.invalid/data/latest.json", site
    finally:
        fu.urllib.request.urlopen, fu.WAITS = real


def case_fetch(tmp, made):
    print("\n6. THE FETCH")
    site = tmp / "site"
    shutil.copytree(made.parent, site)
    latest = site / "latest.json"
    good = json.loads(latest.read_text())
    target = tmp / "cache" / "breakrank.sqlite"

    def tried(url, **other):
        """fetch with latest.json changed: what it says, and what lies in
        the folder afterwards."""
        latest.write_text(json.dumps({**good, **other}))
        try:
            said = fu.update(target, url)
        except fu.UpdateError as e:
            said = str(e)
        finally:
            latest.write_text(json.dumps(good))
        return said

    with served(site) as (url, server):
        said = tried(url)
        place = url.rsplit("/", 1)[0]
        check("latest.json is asked for, and then the file it names, in the "
              "same place",
              server.asked, [url, f"{place}/{good['file']}"])
        check("the file that was made, byte for byte, and nothing beside it",
              (target.read_bytes() == made.read_bytes(),
               [p.name for p in target.parent.iterdir()],
               said.startswith(f"data built {good['built_at']}: 6 packages, "
                               "35 releases, 17 changes, in ")),
              (True, ["breakrank.sqlite"], True))
        server.asked.clear()
        said = tried(url)
        check("asked again: nothing newer, and only latest.json is fetched",
              (said.startswith("nothing newer: "), server.asked),
              (True, [url]))
        old = b"the file that was there"
        target.write_bytes(old)
        packed = (site / good["file"]).read_bytes()
        (site / "cut.sqlite.gz").write_bytes(packed[:-100])
        (site / "text.sqlite.gz").write_bytes(b"no archive")
        text = gzip.compress(b"no data file", mtime=0)
        (site / "words.sqlite.gz").write_bytes(text)
        sha = {n: cr.sha256(site / n) for n in ("cut.sqlite.gz",
                                                "text.sqlite.gz",
                                                "words.sqlite.gz")}
        bad = [
            tried(url, file="cut.sqlite.gz"),
            tried(url, sha256="0" * 64),
            tried(url, data_sha256="0" * 64),
            tried(url, bytes=good["bytes"] - 1),
            tried(url, file="cut.sqlite.gz", bytes=len(packed) - 100,
                  sha256=sha["cut.sqlite.gz"]),
            tried(url, file="text.sqlite.gz", bytes=10,
                  sha256=sha["text.sqlite.gz"]),
            tried(url, file="words.sqlite.gz", bytes=len(text),
                  sha256=sha["words.sqlite.gz"], data_bytes=12,
                  data_sha256=hashlib.sha256(b"no data file").hexdigest()),
            tried(url, file="gone.sqlite.gz"),
            tried(url, schema_version="3"),
        ]
        server.broken.add(good["file"])
        bad.append(tried(url))
        server.broken.clear()
        check("one that was cut off or changed, one that is no archive or "
              "no data file, one that is not there, one for a later version "
              "of the tool, and one whose connection breaks off: each is "
              "refused for what it is",
              [next((w for w in ("is not the file that latest.json names",
                                 "could not be fetched", "cannot be read",
                                 "there is no data file at",
                                 "a newer version of the tool") if w in said),
                    said) for said in bad],
              ["is not the file that latest.json names"] * 4
              + ["could not be fetched"] * 2
              + ["cannot be read", "there is no data file at",
                 "a newer version of the tool", "could not be fetched"])
        wrong = [tried(url, file="../breakrank.sqlite.gz"),
                 tried(url, file="breakrank.sqlite"),
                 tried(url, bytes="12"), tried(url, bytes=0),
                 tried(url, data_bytes=1 << 40), tried(url, sha256="none")]
        check("a latest.json with a name that leads elsewhere, a wrong kind "
              "of value or an impossible size names no data file",
              [w.endswith("does not name a data file") for w in wrong],
              [True] * 6)
        latest.write_text("<html>")
        try:
            fu.update(target, url)
            said = ""
        except fu.UpdateError as e:
            said = str(e)
        latest.write_text(json.dumps(good))
        check("nor is a page that is no latest.json; all the while the "
              "older file stayed, and nothing was left beside it",
              ("cannot be read" in said, target.read_bytes() == old,
               [p.name for p in target.parent.iterdir()]),
              (True, True, ["breakrank.sqlite"]))
        server.fails.update({"latest.json": 2, good["file"]: 1})
        said = tried(url)
        check("an error of the server is tried again, three times in all",
              (said.startswith("data built "),
               target.read_bytes() == made.read_bytes()), (True, True))
        server.fails["latest.json"] = 3
        check("and then it is said",
              "could not be fetched: 503" in tried(url), True)
        server.asked.clear()
        said = os.environ.pop(fu.URL_VAR, None)
        try:
            fu.update(target)
        finally:
            if said is not None:
                os.environ[fu.URL_VAR] = said
        check("with no other address given it asks the release `data` of "
              "this repository",
              server.asked,
              ["https://github.com/breakrank-dev/BreakRank/releases/download/"
               "data/latest.json"])

    print("\n7. THE COMMAND, AND WHICH FILE THE TOOL READS")
    own = tmp / "own.sqlite"
    shutil.copy(made, own)
    cache = tmp / "users-cache" / "breakrank.sqlite"
    real = fb.DEFAULT_PATH, fu.DEFAULT_PATH, fb.fetched_path, fu.fetched_path
    fb.DEFAULT_PATH = fu.DEFAULT_PATH = own
    fb.fetched_path = fu.fetched_path = lambda: cache
    keep = {k: os.environ.pop(k, None) for k in (fb.ENV_VAR, fu.URL_VAR)}

    def command(*argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(list(argv))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def built(path, when):
        path.parent.mkdir(exist_ok=True)
        shutil.copy(made, path)
        con = sqlite3.connect(path)
        con.execute("UPDATE manifest SET value = ? WHERE key = 'built_at'",
                    (when,))
        con.commit()
        con.close()

    def read():
        with fb.Bundle.default() as b:
            return b.path

    try:
        with served(site) as (url, server):
            os.environ[fu.URL_VAR] = url
            code, out, _ = command("--update")
            check("the tool's own file is the newest already: nothing is "
                  "fetched",
                  (code, out.startswith(f"nothing newer: {own} is"),
                   cache.exists()), (0, True, False))
            built(own, "2026-10-20T17:03:32Z")
            code, out, _ = command("--update")
            check("--update puts it into the user's cache folder, and the "
                  "tool reads it from there",
                  (code, out.startswith("data built "), read() == cache),
                  (0, True, True))
            code, out, _ = command("--list")
            check("the next command says when its data was built",
                  (code, f"built {good['built_at']}" in out), (0, True))
            code, _, _ = command("--update", "--bundle",
                                 str(tmp / "to.sqlite"))
            check("with --bundle it goes to that file",
                  (code, (tmp / "to.sqlite").read_bytes()
                   == made.read_bytes()), (0, True))
            built(cache, "2026-12-01T00:00:00Z")
            server.fails["latest.json"] = 3
            code, _, err = command("--update")
            check("a fetch that fails: exit code 2, and what was in use "
                  "stays in use",
                  (code, err.rstrip().endswith("stays in use."),
                   read() == cache), (2, True, True))
            check("--update with a package is refused: it stands alone",
                  (command("idna", "--update")[0],
                   command("--list", "--update")[0]), (2, 2))
            check("the module alone, for the pipeline: the file it is given, "
                  "0; no file, 2",
                  (quietly(fu.main, [str(tmp / "held.sqlite2")]),
                   (tmp / "held.sqlite2").read_bytes() == made.read_bytes(),
                   quietly(fu.main, []), quietly(fu.main, ["--help"])),
                  (0, True, 2, 2))
        built(cache, "2026-10-01T00:00:00Z")
        older = read()
        built(cache, "2027-02-01T00:00:00Z")
        newer = read()
        cache.write_bytes(b"broken")
        broken = read()
        cache.unlink()
        none = read()
        os.environ[fb.ENV_VAR] = str(tmp / "to.sqlite")
        named = read()
        check("the later one of the two is read; the tool's own when the "
              "fetched one is older, broken or not there; the one that "
              "BREAKRANK_BUNDLE names before both",
              [p.name for p in (older, newer, broken, none, named)],
              ["own.sqlite", "breakrank.sqlite", "own.sqlite", "own.sqlite",
               "to.sqlite"])
    finally:
        (fb.DEFAULT_PATH, fu.DEFAULT_PATH, fb.fetched_path,
         fu.fetched_path) = real
        for k, v in keep.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v

    platform, xdg = sys.platform, os.environ.pop("XDG_CACHE_HOME", None)
    home = pathlib.Path.home()
    try:
        got = []
        for sys.platform, os.environ["XDG_CACHE_HOME"] in (
                ("darwin", "/elsewhere"), ("linux", "/elsewhere"),
                ("linux", "not/absolute"), ("linux", "")):
            got.append(fb.fetched_path().parent)
    finally:
        sys.platform = platform
        os.environ.pop("XDG_CACHE_HOME", None)
        if xdg is not None:
            os.environ["XDG_CACHE_HOME"] = xdg
    check("the user's cache folder: Library/Caches on macOS, on Linux what "
          "XDG_CACHE_HOME names, or .cache",
          got, [home / "Library" / "Caches" / "breakrank",
                pathlib.Path("/elsewhere/breakrank"),
                home / ".cache" / "breakrank", home / ".cache" / "breakrank"])


def quietly(function, *args):
    with contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        return function(*args)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = pathlib.Path(tmp_name).resolve()
        held_path = tc.september(tmp)
        held = ri.read_held(held_path)
        case_long()
        case_long_rows(tmp, held_path)
        files, path = case_catch_up(tmp, held_path, held)
        made = tmp / "made" / "breakrank.sqlite"
        shutil.copytree(path.parent, made.parent)
        case_night(tmp, held_path, made)
        case_refused(tmp, held_path, held, files)
        case_table(tmp, held_path, files, made)
        case_fetch(tmp, made)
    print("\n" + "=" * 60)
    if failures or tc.failures or tt.failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. The next data file is what a load leaves in "
          "the table, and it\nis fetched whole or not at all.")


if __name__ == "__main__":
    main()
