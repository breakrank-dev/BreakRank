"""
Does scripts/eval_verdicts.py turn the filled sheet into §38.18's
record and its counts over counts, and refuse a sheet that is not fully
or not validly filled?

    python scripts/test_eval_verdicts.py

Expected, written BEFORE the code ran. A sheet of five read calls:
  1 rewritten, R1 and R2 both acted, verdict correct   (sample pa, pkg x)
  2 rewritten, R1 withheld and R2 pinned, verdict no-op (pa, x)
  3 rewritten, R1 alone, verdict wrong, with a note     (pb, y)
  4 withheld, verdict justified                          (pa, x)
  5 withheld, verdict nothing needed                     (pb, y)
Counts: rewritten read 3 of a total of 10 (7 unread): correct 1, no-op
1, unsafe 0, wrong 1; by rule, R1 on calls 1 and 3: correct 1, wrong 1;
R2 on calls 1 and 2: correct 1, no-op 1; by sample package, pa: 2 read,
correct 1, no-op 1; pb: 1 read, wrong 1. Withheld read 2 of 4:
justified 1, not justified 0, nothing needed 1. A verdict outside the
four (or the three) is refused with the call's id; an empty verdict is
refused as unread; a verdict is read whatever its case and spacing
("No-Op", "nothing  needed"). The record written has one row per read
call and no context column. 6 checks.

Since 23 Nov the record names the reader, carries the suggestion's
reason and says which pins add a warning (NOTES §38.18). Expected,
written BEFORE that code ran. The reader is the split's: sheet numbers
1, 100, 201 and 215 are Reader A's, 101, 200, 216 and 230 Reader B's, 0
and 231 nobody's (refused by number). A reason holding the mark
"[ADDS A WARNING" marks a pin that adds one; the same words without
the mark do not. A second sheet of six read calls:
  100 rewritten, no-op, reason with the mark      (Reader A)
  101 rewritten, no-op, reason with the mark      (Reader B)
  102 rewritten, unsafe, reason with the mark     (Reader B)
  103 rewritten, correct, reason without it       (Reader B)
  215 withheld, nothing needed                    (Reader A)
  216 withheld, justified                         (Reader B)
By reader: Reader A rewritten 1 read (no-op 1), withheld 1 read (nothing
needed 1); Reader B rewritten 3 read (correct 1, no-op 1, unsafe 1),
withheld 1 read (justified 1). Warnings: 3 of the 4 rewritten calls
read add one, no-op 2 and unsafe 1. The record's rows carry reader,
reason and adds_warning ("yes" or empty). A sheet with call 231 is
refused with its number. 5 checks more, 11 in all.

Since 21 Dec the script reads a second sheet as well, the 60 calls of
NOTES §41.8, and that reading has a split of its own (§41.12).
Expected, written BEFORE that code ran. A split has a name: "19nov" is
the one above and the default, so every check above runs as it did;
under "19dec" sheet numbers 1 and 30 are Reader A's, 31 and 60 Reader
B's, and 0, 61 and 101 nobody's, refused by number in words that give
that split's own range (1 to 60, where the first split's give 1 to
230). Number 31 is Reader A's under the first split and Reader B's
under the second. A third sheet of three read calls, all rewritten:
  30 no-op     (Reader A under either split)
  31 correct   (Reader B under the second split, Reader A under the first)
  60 no-op     (the same)
By reader under the second split: Reader A rewritten 1 read (no-op 1),
Reader B rewritten 2 read (correct 1, no-op 1), no withheld call and no
warning; under the first, Reader A 3 read and Reader B none. The record
written under the second split names Reader A, Reader B, Reader B;
under the first, Reader A three times. With call 61 added the sheet is
refused with its number under the second split and read under the
first. On the command line `--split 19dec` gives the second split's
lines and record and no `--split` the first's; a sheet with call 61
under `--split 19dec` ends with exit code 2 and no record; and a split
nobody fixed (`--split 19jan`) is refused before anything is read,
exit code 2 and no record again. 5 checks more, 16 in all. (Added
after the code, when one guard broken on purpose went unnoticed: the
counts by reader carry the names of the split they are given, so a
split that names one Reader C for 1 to 60 gives Reader C's line alone.)
"""

import csv
import io
import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import scripts.eval_verdicts as ev  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


R1 = "R1, pass by name: port 6380 -> port=6380"
R1W = "R1 withheld: b was positional-only in the old version"
R2 = "R2, pin the old default: retries=3 (now 5); delete an argument"


def row(i, kind, sample, pkg, rules, verdict, note=""):
    return {"id": str(i), "kind": kind, "sample": sample, "changed": pkg,
            "from": "1", "to": "2", "file": "f.py", "line": str(i),
            "column": "1", "confidence": "resolved", "symbol": "x.f",
            "before": "f()", "after": "f(a=1)", "rules": rules,
            "old_signature": "f(a=1)", "new_signature": "f(a=2)",
            "context": "ctx", "suggested": "correct", "reason": "r",
            "verdict": verdict, "note": note}


SHEET = [row(1, "rewritten", "pa", "x", f"{R1} || {R2}", "correct"),
         row(2, "rewritten", "pa", "x", f"{R1W} || {R2}", "No-Op"),
         row(3, "rewritten", "pb", "y", R1, "wrong", "pins a sentinel"),
         row(4, "withheld", "pa", "x", R1W, "justified"),
         row(5, "withheld", "pb", "y", R1W, "nothing  needed")]


def write(rows, path):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    with tempfile.TemporaryDirectory() as t:
        tmp = pathlib.Path(t)
        sheet = tmp / "sheet.csv"
        write(SHEET, sheet)
        rows = ev.read_sheet(sheet)
        check("the rules a rewritten call carries: the lines that say the "
              "rule acted, not the withheld ones",
              [ev.rules_applied(r) for r in rows],
              [["R1", "R2"], ["R2"], ["R1"], [], []])
        counts = ev.summarise(rows, total_rewritten=10, total_withheld=4)
        check("the counts over counts: overall, by rule, by sample package, "
              "the withheld three, the unread",
              counts,
              {"rewritten": {"read": 3, "total": 10, "unread": 7,
                             "correct": 1, "no-op": 1, "unsafe": 0,
                             "wrong": 1},
               "by_rule": {"R1": {"read": 2, "correct": 1, "no-op": 0,
                                  "unsafe": 0, "wrong": 1},
                           "R2": {"read": 2, "correct": 1, "no-op": 1,
                                  "unsafe": 0, "wrong": 0}},
               "by_sample": {"pa": {"read": 2, "correct": 1, "no-op": 1,
                                    "unsafe": 0, "wrong": 0},
                             "pb": {"read": 1, "correct": 0, "no-op": 0,
                                    "unsafe": 0, "wrong": 1}},
               "withheld": {"read": 2, "total": 4, "unread": 2,
                            "justified": 1, "not justified": 0,
                            "nothing needed": 1}})
        out = io.StringIO()
        ev.print_summary(counts, out)
        text = out.getvalue()
        check("the summary says counts over counts, never a rate alone",
              ("rewritten calls read: 3 of 10" in text,
               "correct 1, no-op 1, unsafe 0, wrong 1" in text,
               "R1: 2 read" in text and "R2: 2 read" in text,
               "withheld calls read: 2 of 4" in text,
               "%" in text),
              (True, True, True, True, False))
        record = tmp / "verdicts.csv"
        ev.write_record(rows, record)
        with record.open(encoding="utf-8", newline="") as f:
            back = list(csv.DictReader(f))
        check("the record: one row per read call, the verdict as written in "
              "the four or three words, no context column",
              ([(r["id"], r["verdict"], r["note"]) for r in back],
               "context" in back[0], "rules" in back[0]),
              ([("1", "correct", ""), ("2", "no-op", ""),
                ("3", "wrong", "pins a sentinel"), ("4", "justified", ""),
                ("5", "nothing needed", "")], False, True))
        bad = tmp / "bad.csv"
        write(SHEET[:2] + [row(3, "rewritten", "pb", "y", R1, "ok")], bad)
        try:
            ev.read_sheet(bad)
            refused = None
        except ev.SheetError as e:
            refused = str(e)
        empty = tmp / "empty.csv"
        write(SHEET[:1] + [row(2, "withheld", "pa", "x", R1W, "")], empty)
        try:
            ev.read_sheet(empty)
            unread = None
        except ev.SheetError as e:
            unread = str(e)
        check("a verdict outside the words is refused with the call's id; an "
              "empty one is refused as unread",
              (refused is not None and "#3" in refused and "ok" in refused,
               unread is not None and "#2" in unread and "unread" in unread),
              (True, True))
        check("a withheld call cannot take a rewritten call's verdict",
              ev.valid("withheld", "correct"), False)

        print("\nTHE READER, THE REASON AND THE WARNINGS (23 Nov)")

        def refused_by_number(i):
            try:
                ev.reader_of(i)
            except ev.SheetError as e:
                return f"#{i}" in str(e)
            return False

        check("the reader of a call is the split's: 1, 100, 201 and 215 the "
              "first reader's, 101, 200, 216 and 230 the second's; 0 and 231 "
              "have none and are refused by number",
              ([ev.reader_of(i)
                for i in (1, 100, 201, 215, 101, 200, 216, 230)],
               refused_by_number(0), refused_by_number(231),
               ev.reader_of("101")),
              (["Reader A"] * 4 + ["Reader B"] * 4, True, True, "Reader B"))
        mark = ("3.0 warns when copy is passed "
                "[ADDS A WARNING: pandas 3.0 warns]")
        check("a pin that adds a warning is told by the mark in its reason "
              "and by nothing else",
              (ev.adds_warning({"reason": mark}),
               ev.adds_warning({"reason": "it adds a warning, in words"}),
               ev.adds_warning({"reason": ""}), ev.adds_warning({})),
              (True, False, False, False))
        two = [row(100, "rewritten", "pa", "x", R2, "no-op"),
               row(101, "rewritten", "pa", "x", R2, "no-op"),
               row(102, "rewritten", "pb", "y", R2, "unsafe"),
               row(103, "rewritten", "pb", "y", R2, "correct"),
               row(215, "withheld", "pa", "x", R1W, "nothing needed"),
               row(216, "withheld", "pb", "y", R1W, "justified")]
        for r in two[:3]:
            r["reason"] = mark
        sheet2 = tmp / "sheet2.csv"
        write(two, sheet2)
        rows2 = ev.read_sheet(sheet2)
        by = ev.summarise_readers(rows2)
        check("the counts by reader, and the warnings beside the verdicts: "
              "3 of the 4 rewritten calls read add one",
              by,
              {"by_reader": {
                  "Reader A": {
                      "rewritten": {"read": 1, "correct": 0, "no-op": 1,
                                    "unsafe": 0, "wrong": 0},
                      "withheld": {"read": 1, "justified": 0,
                                   "not justified": 0,
                                   "nothing needed": 1}},
                  "Reader B": {
                      "rewritten": {"read": 3, "correct": 1, "no-op": 1,
                                    "unsafe": 1, "wrong": 0},
                      "withheld": {"read": 1, "justified": 1,
                                   "not justified": 0,
                                   "nothing needed": 0}}},
               "warnings": {"read": 4, "adding": 3, "correct": 0,
                            "no-op": 2, "unsafe": 1, "wrong": 0}})
        out2 = io.StringIO()
        ev.print_readers(by, out2)
        text2 = out2.getvalue()
        check("the summary names each reader with his counts and gives the "
              "warnings as counts over counts",
              ("Reader A: rewritten 1 read: correct 0, no-op 1, unsafe 0, "
               "wrong 0" in text2,
               "Reader B: rewritten 3 read: correct 1, no-op 1, unsafe 1, "
               "wrong 0" in text2,
               "withheld 1 read: justified 1, not justified 0, nothing "
               "needed 0" in text2,
               "add a warning under the new version: 3 of the 4 rewritten "
               "calls read" in text2,
               "%" in text2),
              (True, True, True, True, False))
        record2 = tmp / "verdicts2.csv"
        ev.write_record(rows2, record2)
        with record2.open(encoding="utf-8", newline="") as f:
            back2 = list(csv.DictReader(f))
        outside = tmp / "outside.csv"
        write(two + [row(231, "rewritten", "pa", "x", R2, "no-op")], outside)
        try:
            ev.read_sheet(outside)
            no_reader = None
        except ev.SheetError as e:
            no_reader = str(e)
        check("the record names the reader, carries the reason and says "
              "which calls add a warning; a call outside the split is "
              "refused with its number",
              ([(r["id"], r["reader"], r["adds_warning"], r["reason"] == mark)
                for r in back2],
               no_reader is not None and "#231" in no_reader),
              ([("100", "Reader A", "yes", True), ("101", "Reader B", "yes", True),
                ("102", "Reader B", "yes", True), ("103", "Reader B", "", False),
                ("215", "Reader A", "", False), ("216", "Reader B", "", False)],
               True))

        print("\nA SECOND SPLIT, FOR THE 60 CALLS OF §41.8 (21 Dec)")

        dec = ev.SPLITS["19dec"]

        def refusal(i, readers=None):
            try:
                if readers is None:
                    ev.reader_of(i)
                else:
                    ev.reader_of(i, readers)
            except ev.SheetError as e:
                return str(e)
            return ""

        check("under the split of 19 Dec 1 and 30 are the first reader's, 31 "
              "and 60 the second's; 0, 61 and 101 have none and are refused "
              "by number, in words that give that split's own range",
              ([ev.reader_of(i, dec) for i in (1, 30, 31, 60, "31")],
               [(f"#{i}" in refusal(i, dec), "(1 to 60)" in refusal(i, dec))
                for i in (0, 61, 101)],
               "(1 to 230)" in refusal(231), "(1 to 230)" in refusal(61, dec)),
              (["Reader A", "Reader A", "Reader B", "Reader B", "Reader B"],
               [(True, True)] * 3, True, False))
        check("a split has a name and the default is 19 Nov's: the same "
              "number has one reader under each split",
              (sorted(ev.SPLITS), ev.READERS == ev.SPLITS["19nov"],
               ev.reader_of(31), ev.reader_of(31, dec),
               ev.reader_of(101), refusal(101)),
              (["19dec", "19nov"], True, "Reader A", "Reader B",
               "Reader B", ""))
        three = [row(30, "rewritten", "pa", "x", R2, "no-op"),
                 row(31, "rewritten", "pa", "x", R2, "correct"),
                 row(60, "rewritten", "pb", "y", R2, "no-op")]
        sheet3 = tmp / "sheet3.csv"
        write(three, sheet3)
        rows3 = ev.read_sheet(sheet3, dec)
        none_withheld = {"read": 0, "justified": 0, "not justified": 0,
                         "nothing needed": 0}
        no_warning = {"read": 3, "adding": 0, "correct": 0, "no-op": 0,
                      "unsafe": 0, "wrong": 0}
        out3 = io.StringIO()
        ev.print_readers(ev.summarise_readers(rows3, dec), out3)
        text3 = out3.getvalue()
        check("the counts by reader follow the split asked for: one call "
              "the first reader's and two the second's under 19 Dec, all "
              "three the first reader's under 19 Nov",
              (ev.summarise_readers(rows3, dec),
               ev.summarise_readers(ev.read_sheet(sheet3)),
               "Reader A: rewritten 1 read: correct 0, no-op 1, unsafe 0, "
               "wrong 0" in text3,
               "Reader B: rewritten 2 read: correct 1, no-op 1, unsafe 0, "
               "wrong 0" in text3,
               list(ev.summarise_readers(
                   rows3, (("Reader C", ((1, 60),)),))["by_reader"])),
              ({"by_reader": {
                  "Reader A": {
                      "rewritten": {"read": 1, "correct": 0, "no-op": 1,
                                    "unsafe": 0, "wrong": 0},
                      "withheld": none_withheld},
                  "Reader B": {
                      "rewritten": {"read": 2, "correct": 1, "no-op": 1,
                                    "unsafe": 0, "wrong": 0},
                      "withheld": none_withheld}},
                "warnings": no_warning},
               {"by_reader": {
                   "Reader A": {
                       "rewritten": {"read": 3, "correct": 1, "no-op": 2,
                                     "unsafe": 0, "wrong": 0},
                       "withheld": none_withheld},
                   "Reader B": {
                       "rewritten": {"read": 0, "correct": 0, "no-op": 0,
                                     "unsafe": 0, "wrong": 0},
                       "withheld": none_withheld}},
                "warnings": no_warning},
               True, True, ["Reader C"]))

        def readers_in(path):
            with path.open(encoding="utf-8", newline="") as f:
                return [(r["id"], r["reader"]) for r in csv.DictReader(f)]

        record3, record3_nov = tmp / "verdicts3.csv", tmp / "verdicts3n.csv"
        ev.write_record(rows3, record3, dec)
        ev.write_record(ev.read_sheet(sheet3), record3_nov)
        outside3 = tmp / "outside3.csv"
        write(three + [row(61, "rewritten", "pa", "x", R2, "no-op")], outside3)
        try:
            ev.read_sheet(outside3, dec)
            no_reader3 = ""
        except ev.SheetError as e:
            no_reader3 = str(e)
        check("the record names the reader the split asked for gives; call "
              "61 is refused with its number under 19 Dec and read under "
              "19 Nov",
              (readers_in(record3), readers_in(record3_nov),
               "#61" in no_reader3, len(ev.read_sheet(outside3))),
              ([("30", "Reader A"), ("31", "Reader B"), ("60", "Reader B")],
               [("30", "Reader A"), ("31", "Reader A"), ("60", "Reader A")],
               True, 4))
        counts3 = tmp / "counts3.csv"
        counts3.write_text("rewritten,withheld\n5,2\n", encoding="utf-8")

        def run(*argv):
            done = subprocess.run(
                [sys.executable, ev.__file__] + [str(a) for a in argv],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, universal_newlines=True)
            return done.returncode, done.stdout, done.stderr

        cli_dec, cli_nov = tmp / "cli_dec.csv", tmp / "cli_nov.csv"
        cli_out, cli_bad = tmp / "cli_out.csv", tmp / "cli_bad.csv"
        common = ("--sheet", sheet3, "--counts", counts3)
        code_dec, said_dec, _ = run("--split", "19dec", *common,
                                    "--record", cli_dec)
        code_nov, said_nov, _ = run(*common, "--record", cli_nov)
        code_out, _, err_out = run("--split", "19dec", "--sheet", outside3,
                                   "--counts", counts3, "--record", cli_out)
        code_bad, _, _ = run("--split", "19jan", *common,
                             "--record", cli_bad)
        check("on the command line --split 19dec gives the second split's "
              "lines and record and no --split the first's; a call outside "
              "the split, and a split nobody fixed, end with exit code 2 "
              "and no record",
              ((code_dec, "rewritten calls read: 3 of 5 (2 unread)" in said_dec,
                "Reader B: rewritten 2 read: correct 1, no-op 1" in said_dec,
                readers_in(cli_dec)),
               (code_nov, "Reader A: rewritten 3 read: correct 1, no-op 2"
                in said_nov, readers_in(cli_nov)),
               (code_out, "#61" in err_out, cli_out.exists()),
               (code_bad, cli_bad.exists())),
              ((0, True, True,
                [("30", "Reader A"), ("31", "Reader B"), ("60", "Reader B")]),
               (0, True,
                [("30", "Reader A"), ("31", "Reader A"), ("60", "Reader A")]),
               (2, True, False),
               (2, False)))

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. The verdicts are read, counted and recorded")
    print("as §38.18 says.")


if __name__ == "__main__":
    main()
