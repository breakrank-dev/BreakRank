"""
A run that starts from the published data (NOTES §44): which releases it
analyses for a package the dataset already holds, what it writes for
them, and how it is started.

    python scripts/test_ingest_held.py

No network, a few seconds. Cases 1 to 6 are the choice of releases
(ml/ingest/download.plan_releases): each gives the function what the
dataset holds for one package ({version: status}) and what PyPI says
today, and states the chain it has to give back. Case 7 runs the real
per-package stages on a small package written here, with PyPI's answer
and the downloads stood in for. Cases 8 and 9 are the run and the
command, with stand-in children.

What is expected of the choice:

  a held package    its held releases that were in a chain, in version
                    order, then every release with a higher version that
                    the lister takes today. Not a release older than the
                    held ones, not one published later under a lower
                    version, not a release held as yanked, not a
                    pre-release of a package with stable releases, never
                    a dev release. Each release says what the dataset
                    holds it as, and a new one says "".
  new only          the newest held release, as the baseline, and the
                    releases after it. Nothing older is looked at.
  cannot be had     a held release PyPI no longer lists, one whose source
                    distribution is yanked now, and one with no source
                    distribution any more stay in the chain with no
                    address, so that the chain breaks there, and are
                    returned with the reason. They are not reported as
                    skipped. With new_only only the baseline can be one.
  pre-releases      a package analysed when it had only pre-releases has
                    them analysed again, though it has stable releases
                    now and the lister would skip them.
  another spelling  a held "1.0" is found under PyPI's "1.0.0", and keeps
                    the dataset's spelling. It is not reported as
                    skipped under PyPI's spelling either: not a held
                    pre-release that is analysed again, and not a held
                    release that is yanked now.
  not held          the last six releases that were there on the day the
                    dataset ends, and every release with a higher
                    version: not one published after that day under a
                    lower version. If nothing was there on that day, the
                    last six. A package held only as yanked or without
                    source is not held.
  skipped           only inside the span that is analysed, as the lister
                    reports them.
  not picked up     the releases left out because they came out under a
                    lower version than the newest one of the chain, on
                    the dataset's last day or later, are named with the
                    package's metadata. Not a release the dataset holds
                    in any way, not an older one, not one the lister
                    does not take.
  the old lister    list_releases_with_meta gives what it gave before its
                    filter was moved into a function of its own.

What is expected of one package (case 7; `tiny` has six releases, of
which the dataset holds 1.0 to 2.0 and two came after it; 1.1, 2.0 and
2.2 each break one thing):

  --catchup         the held releases are compared again in their chain
                    and the new ones follow: six rows among the
                    releases, the same verdicts as held, nothing left.
  --new-only        only 2.1 and 2.2 get a row. 2.0 is downloaded as
                    the baseline and gets none.
  a held release    is never written as analysis_failed and never loses
  without a result  a verdict to no_baseline. It gets no row, and with
                    --catchup it is in the sixth list with the reason:
                    download_failed (the download failed), not_listed,
                    yanked or no_sdist (PyPI today), no_predecessor
                    (held with a verdict, and the release before it
                    could not be had), alone (none beside it could be
                    had), griffe (the comparison raised), no_module,
                    list_releases. The first reason found is the one
                    written. A new release that fails is
                    analysis_failed, as in any run, with one exception:
  not fetched       (case 7e) a new release whose file could not be
                    fetched gets no row, and neither does any release
                    after it: they wait for the next run, which starts
                    from the same place. The same when the held release
                    before the first new one could not be fetched. What
                    comes back is what a run finds when none of the
                    waiting releases has come out yet: for each of the
                    63 ways six files can fail to come, four of them held
                    or three, with windows of two, three, four and six.
                    The failure's row says how
                    many wait. A run without the dataset has no next
                    run: there it is analysis_failed.
  held without a    unknown, analysis_failed and no_baseline are written
  verdict           as what the run finds: the check and the loader
                    decide what becomes of it.
  --new-only and    the baseline that PyPI no longer has is one failure
  the baseline      row (stage `baseline`); the first release after it
                    is no_baseline. Nothing new: nothing is downloaded
                    and nothing written, and that is no failure.
  not held          the window of the dataset's last day and what came
                    after it, written as in any run.
  without the       the sixth list is empty and everything else is as
  dataset           it was.
  window by         (case 7b) a chain longer than --versions is fetched,
  window            compared and deleted one window at a time, and the
                    last release of a window stays for the next one's
                    first to be compared with. What comes back is what
                    one window of the whole chain gives: for each of the
                    63 ways the six downloads can fail, with windows of
                    two, three and four. On disk at one time: a window
                    and one release. The count of earlier breakages in
                    a module goes on across windows. A window whose
                    newest release has no module is left, and the
                    windows around it are compared.

What is expected of the run and the command (cases 8 and 9):

  the child         is given, in a file of its own, what the dataset
                    holds of its package and nothing of any other; a
                    run without the dataset gives it an empty argument.
  the real child    (the text of run_ingest.WORKER, with the network
                    taken out) reads that file, analyses its package
                    from it and hands back the releases it left.
  held_left.csv     holds what the children left, and with --catchup
                    every held release of a package that timed out, was
                    killed twice or broke the pipeline, or that is left
                    out on a Mac. With --new-only and without the
                    dataset it is not written, whatever a child hands
                    back.
  the pin           --catchup and --new-only are refused with another
                    griffe or another Python than the data file was
                    made with, and requirements.txt pins that griffe.
  the start         the two options together, --held without one of
                    them, a data file that is not there, is not one or
                    holds no dated release: refused, nothing written.
  run.json          says how the run was started. A folder is carried
                    on only the way it was begun: not with the other
                    option, not without one, not from another data
                    file; --restart begins again. Without --held the
                    data file is the one in the repository.
"""

import contextlib
import csv
import hashlib
import importlib.metadata
import io
import json
import os
import pathlib
import sqlite3
import sys
import tempfile
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ml.ingest.download as dl  # noqa: E402
import ml.ingest.packages as pk  # noqa: E402
import ml.ingest.run_ingest as ri  # noqa: E402

PASS, FAIL = "  ok  ", "  FAIL"
failures = []


def check(name, got, want):
    ok = got == want
    print(f"{PASS if ok else FAIL}  {name}")
    if not ok:
        print(f"          got  {got!r}\n          want {want!r}")
        failures.append(name)


AS_OF = "2026-09-19"


def pypi(releases: dict) -> dict:
    """PyPI's JSON for one package. `releases` is {version: (upload day,
    what is there)}, where what is there is one of
      sdist    a source distribution and no wheel (releases that have
               one are what scripts/test_ingest_wheel.py is about)
      wheel    a wheel only
      yanked   both, both yanked
    """
    out = {}
    for version, (day, what) in releases.items():
        files = []
        if what in ("sdist", "yanked"):
            files.append({"packagetype": "sdist", "yanked": what == "yanked",
                          "url": f"https://files.example/p-{version}.tar.gz",
                          "upload_time_iso_8601": f"{day}T10:00:00.000000Z"})
        if what in ("wheel", "yanked"):
            wheel = f"p-{version}-py3-none-any.whl"
            files.append({"packagetype": "bdist_wheel",
                          "yanked": what == "yanked", "filename": wheel,
                          "size": 1000, "url": f"https://files.example/{wheel}",
                          "upload_time_iso_8601": f"{day}T10:00:00.000000Z"})
        out[version] = files
    return {"info": {"project_urls": {"Source": "https://github.com/o/p"}},
            "releases": out}


def plan(held, today, **more):
    chain, meta, skipped, left = dl.plan_releases(
        "p", held, AS_OF, data=pypi(today), **more)
    return ([(r["version"], r["held"], r["url"] is not None) for r in chain],
            sorted((s["version"], s["status"]) for s in skipped),
            [(x["version"], x["held"], x["reason"]) for x in left], meta)


def case_held():
    print("\n1. A PACKAGE THE DATASET HOLDS")
    held = {"1.0": "no_baseline", "1.1": "analysed", "1.2": "analysed_clean",
            "1.3": "yanked", "2.0": "analysed"}
    today = {"0.9": ("2025-01-01", "sdist"), "1.0": ("2025-02-01", "sdist"),
             "1.1": ("2025-03-01", "sdist"), "1.2": ("2025-04-01", "sdist"),
             "1.3": ("2025-05-01", "yanked"), "2.0": ("2026-08-01", "sdist"),
             "1.2.1": ("2026-10-01", "sdist"), "2.1": ("2026-10-05", "sdist"),
             "2.2rc1": ("2026-11-01", "sdist"),
             "2.2.dev1": ("2026-11-02", "sdist"),
             "2.2": ("2026-11-10", "sdist")}
    chain, skipped, left, meta = plan(held, today)
    check("the four held releases of the chain in version order, then the "
          "two new ones; nothing older, no later release under a lower "
          "version, not the yanked one, no pre-release, no dev release",
          chain,
          [("1.0", "no_baseline", True), ("1.1", "analysed", True),
           ("1.2", "analysed_clean", True), ("2.0", "analysed", True),
           ("2.1", "", True), ("2.2", "", True)])
    check("skipped inside that span: the yanked release, the pre-release "
          "and the dev release",
          skipped, [("1.3", "yanked"), ("2.2.dev1", "dev_release"),
                    ("2.2rc1", "pre_release")])
    check("none that cannot be had, and the package's metadata as before",
          (left, {k: meta[k] for k in ("package", "github_repo")}),
          ([], {"package": "p", "github_repo": "https://github.com/o/p"}))
    check("the release that came out later under a lower version is "
          "named, by --catchup and by --new-only; the older ones, the "
          "yanked one and the pre-releases are not",
          (meta["not_picked_up"],
           plan(held, today, new_only=True)[3]["not_picked_up"]),
          (["1.2.1"], ["1.2.1"]))
    line = {"1.0": ("2025-02-01", "sdist"), "2.0": ("2026-08-01", "sdist"),
            "2.1": ("2026-09-18", "sdist"), "3.0": ("2026-09-19", "sdist"),
            "0.8": ("2026-09-18", "sdist"), "0.9": ("2026-09-19", "sdist"),
            "2.2": ("2026-09-20", "sdist"), "1.1": ("2026-11-01", "sdist")}
    check("from the dataset's last day on, that day among them, below the "
          "oldest held release or between two, in version order; a release "
          "the dataset holds as yanked and PyPI lists again is held, not "
          "new",
          plan({"1.0": "analysed", "2.0": "analysed", "3.0": "analysed",
                "2.2": "yanked"}, line)[3]["not_picked_up"],
          ["0.9", "1.1"])

    chain, skipped, left, _ = plan(held, today, new_only=True)
    check("new only: the newest held release as the baseline, and the two "
          "after it",
          chain, [("2.0", "analysed", True), ("2.1", "", True),
                  ("2.2", "", True)])
    check("and skipped only from the baseline on",
          skipped, [("2.2.dev1", "dev_release"), ("2.2rc1", "pre_release")])

    chain, _, _, _ = plan({"1.0": "unknown", "1.1": "analysis_failed",
                           "1.2": "yanked", "1.3": "no_source"},
                          {"1.0": ("2025-02-01", "sdist"),
                           "1.1": ("2025-03-01", "sdist"),
                           "1.2": ("2025-04-01", "sdist"),
                           "1.3": ("2025-05-01", "sdist")})
    check("unknown and analysis_failed are in the chain; a release held as "
          "yanked or without source that can be had today, above the newest "
          "of the chain, comes as a new one and says what it was held as",
          chain, [("1.0", "unknown", True), ("1.1", "analysis_failed", True),
                  ("1.2", "yanked", True), ("1.3", "no_source", True)])
    chain, _, _, _ = plan({"1.0": "analysed", "1.1": "yanked",
                           "1.2": "analysed"},
                          {"1.0": ("2025-02-01", "sdist"),
                           "1.1": ("2025-03-01", "sdist"),
                           "1.2": ("2025-04-01", "sdist")})
    check("the same below the newest of the chain is left out: between two "
          "held releases it would change what the later one is compared "
          "with",
          chain, [("1.0", "analysed", True), ("1.2", "analysed", True)])
    chain, skipped, left, _ = plan({"1.0": "no_baseline"},
                                   {"1.0": ("2025-02-01", "sdist")})
    check("one held release and nothing new: a chain of one",
          (chain, skipped, left), ([("1.0", "no_baseline", True)], [], []))


def case_cannot_be_had():
    print("\n2. A HELD RELEASE THAT CANNOT BE HAD TODAY")
    held = {"1.0": "no_baseline", "1.1": "analysed", "1.2": "analysed",
            "1.3": "analysed_clean", "1.4": "analysed"}
    today = {"1.0": ("2025-02-01", "sdist"), "1.2": ("2025-04-01", "yanked"),
             "1.3": ("2025-05-01", "wheel"), "1.4": ("2025-06-01", "sdist"),
             "1.5": ("2026-10-01", "sdist")}
    chain, skipped, left, _ = plan(held, today)
    check("not listed any more, yanked now, and no source distribution any "
          "more: each stays in the chain with no address, where the chain "
          "breaks",
          chain,
          [("1.0", "no_baseline", True), ("1.1", "analysed", False),
           ("1.2", "analysed", False), ("1.3", "analysed_clean", False),
           ("1.4", "analysed", True), ("1.5", "", True)])
    check("each is returned with its reason, and none is reported as "
          "skipped",
          (left, skipped),
          ([("1.1", "analysed", "not_listed"), ("1.2", "analysed", "yanked"),
            ("1.3", "analysed_clean", "no_sdist")], []))
    chain, skipped, left, _ = plan(held, today, new_only=True)
    check("new only: the older ones are not looked at, so nothing is "
          "returned as missing",
          (chain, left),
          ([("1.4", "analysed", True), ("1.5", "", True)], []))
    chain, _, left, _ = plan({"1.0": "analysed", "1.1": "analysed"},
                             {"1.0": ("2025-02-01", "sdist"),
                              "1.2": ("2026-10-01", "sdist")},
                             new_only=True)
    check("new only, and the baseline itself is gone: it stays in the "
          "chain with no address, so the new release has nothing to be "
          "compared with",
          (chain, left),
          ([("1.1", "analysed", False), ("1.2", "", True)],
           [("1.1", "analysed", "not_listed")]))


def case_pre_releases():
    print("\n3. PRE-RELEASES THAT WERE ANALYSED ARE ANALYSED AGAIN")
    held = {"0.9b1": "no_baseline", "0.9b2": "analysed"}
    today = {"0.9b1": ("2025-02-01", "sdist"), "0.9b2": ("2025-03-01", "sdist"),
             "1.0": ("2026-10-01", "sdist"), "1.1": ("2026-11-01", "sdist"),
             "1.2b1": ("2026-12-01", "sdist")}
    chain, skipped, left, _ = plan(held, today)
    check("the two held pre-releases, then the two stable releases; the new "
          "pre-release is not in the chain, and the held ones are not "
          "reported as skipped",
          (chain, skipped, left),
          ([("0.9b1", "no_baseline", True), ("0.9b2", "analysed", True),
            ("1.0", "", True), ("1.1", "", True)], [], []))
    chain, _, _, _ = plan({"0.9b1": "no_baseline", "0.9b2": "analysed"},
                          {"0.9b1": ("2025-02-01", "sdist"),
                           "0.9b2": ("2025-03-01", "sdist"),
                           "0.9b3": ("2026-10-01", "sdist")})
    check("a package that still has only pre-releases gets its new one",
          chain, [("0.9b1", "no_baseline", True), ("0.9b2", "analysed", True),
                  ("0.9b3", "", True)])


def case_spelling():
    print("\n4. A VERSION PyPI SPELLS ANOTHER WAY")
    chain, _, left, _ = plan({"1.0": "no_baseline", "1.1": "analysed"},
                             {"1.0.0": ("2025-02-01", "sdist"),
                              "1.1": ("2025-03-01", "sdist")})
    check("the held 1.0 is found under 1.0.0 and keeps the dataset's "
          "spelling",
          (chain, left),
          ([("1.0", "no_baseline", True), ("1.1", "analysed", True)], []))
    chain, skipped, left, _ = plan(
        {"0.9b1": "no_baseline", "0.9b2": "analysed", "1.0": "analysed",
         "1.1": "analysed"},
        {"0.9.0b1": ("2025-01-01", "sdist"), "0.9.0b2": ("2025-01-05", "sdist"),
         "1.0.0": ("2025-02-01", "yanked"), "1.1": ("2025-03-01", "sdist"),
         "1.2": ("2026-10-01", "sdist")})
    check("held pre-releases and a held release that is yanked now, each "
          "under another spelling on PyPI: in the chain as the dataset "
          "spells them, the yanked one returned with its reason, and none "
          "of them reported as skipped under PyPI's spelling",
          (chain, left, skipped),
          ([("0.9b1", "no_baseline", True), ("0.9b2", "analysed", True),
            ("1.0", "analysed", False), ("1.1", "analysed", True),
            ("1.2", "", True)],
           [("1.0", "analysed", "yanked")], []))
    check("the held releases of a chain, in version order, without those "
          "that were never in one and without a version that does not parse",
          dl.held_chain({"1.10": "analysed", "1.9": "no_baseline",
                         "1.2": "yanked", "2.0": "no_source",
                         "1.11": "unknown", "not-a-version": "analysed",
                         "1.9.1": "analysis_failed", "1.9.2": "analysed_clean"}),
          ["1.9", "1.9.1", "1.9.2", "1.10", "1.11"])


def case_not_held():
    print("\n5. A PACKAGE THE DATASET DOES NOT HOLD")
    today = {f"{n}.0": (f"2026-0{n}-01", "sdist") for n in range(1, 9)}
    today.update({"7.1": ("2026-10-01", "sdist"), "9.0": ("2026-10-05", "sdist"),
                  "10.0": ("2026-11-01", "sdist"),
                  "8.5rc1": ("2026-09-10", "sdist")})
    chain, skipped, left, _ = plan({}, today)
    check("the last six that were there on the day the dataset ends, then "
          "the two with a higher version; not the one published after that "
          "day under a lower version",
          (chain, left),
          ([(f"{n}.0", "", True) for n in (3, 4, 5, 6, 7, 8, 9, 10)], []))
    check("skipped inside that span", skipped, [("8.5rc1", "pre_release")])
    check("and that one is named as not picked up; the two before the "
          "window are not, which is a window's length and no later release",
          plan({}, today)[3]["not_picked_up"], ["7.1"])
    check("a release of the dataset's last day is one the window could "
          "take, so it is no later one, in the window or below it",
          plan({}, {**today, "1.5": ("2026-09-19", "sdist"),
                    "7.5": ("2026-09-19", "sdist")})[3]["not_picked_up"],
          ["7.1"])
    check("new only is the same for a package that is not held",
          plan({}, today, new_only=True)[0], chain)
    check("a window of another length",
          plan({}, today, last_n=2)[0],
          [(f"{n}.0", "", True) for n in (7, 8, 9, 10)])
    late = {f"{n}.0": (f"2026-1{n % 3}-0{n}", "sdist") for n in range(1, 9)}
    check("nothing was there on that day: the last six",
          plan({}, late)[0], [(f"{n}.0", "", True) for n in range(3, 9)])
    check("and what the window leaves out there is not later under a "
          "lower version", plan({}, late)[3]["not_picked_up"], [])
    chain, _, left, _ = plan({"2.0": "yanked", "3.0": "no_source"}, today)
    check("held only as yanked or without source is not held: the same "
          "window, and nothing is returned as missing",
          ([c[0] for c in chain], left),
          ([f"{n}.0" for n in (3, 4, 5, 6, 7, 8, 9, 10)], []))
    check("and a release of that window says what it was held as",
          [c[1] for c in chain if c[1]], ["no_source"])
    chain, skipped, _, _ = plan({}, {"1.0": ("2025-01-01", "wheel"),
                                     "1.1": ("2025-02-01", "wheel")})
    check("a package with no source distribution at all: an empty chain, "
          "and its releases as skipped",
          (chain, skipped), ([], [("1.0", "no_source"), ("1.1", "no_source")]))


def case_old_lister():
    print("\n6. THE LISTER FOR A RUN WITHOUT A DATASET IS AS IT WAS")
    today = {"1.0": ("2025-02-01", "sdist"), "1.1": ("2025-03-01", "yanked"),
             "1.2": ("2025-04-01", "sdist"), "1.3rc1": ("2025-05-01", "sdist"),
             "1.3": ("2025-06-01", "sdist"), "1.4": ("2025-07-01", "wheel"),
             "1.5": ("2025-08-01", "sdist")}
    real = dl.get_json
    dl.get_json = lambda url: pypi(today)
    try:
        kept, meta, skipped = dl.list_releases_with_meta("p", last_n=3)
        only_pre = pypi({"0.1b1": ("2025-01-01", "sdist"),
                         "0.1b2": ("2025-02-01", "sdist")})
        dl.get_json = lambda url: only_pre
        widened, _, _ = dl.list_releases_with_meta("p", last_n=3)
    finally:
        dl.get_json = real
    check("the last three with a source distribution, and what was skipped "
          "between them",
          ([r["version"] for r in kept],
           sorted((s["version"], s["status"]) for s in skipped), meta),
          (["1.2", "1.3", "1.5"],
           [("1.3rc1", "pre_release"), ("1.4", "no_source")],
           {"package": "p", "github_repo": "https://github.com/o/p"}))
    check("a package with only pre-releases gets them",
          [(r["version"], r["is_prerelease"]) for r in widened],
          [("0.1b1", True), ("0.1b2", True)])


# --------------------------------------------------------------- one package

# `tiny`, release by release. 1.1 loses a function, 2.0 and 2.2 each add
# a parameter without a default; 1.2 and 2.1 change nothing.
BODIES = {"1.0": "def keep():\n    return 1\n\n\ndef gone():\n    return 2\n",
          "1.1": "def keep():\n    return 1\n",
          "1.2": "def keep():\n    return 1\n",
          "2.0": "def keep(a):\n    return a\n",
          "2.1": "def keep(a):\n    return a\n",
          "2.2": "def keep(a, b):\n    return a\n"}
DAYS = {"1.0": "2026-01-10", "1.1": "2026-02-10", "1.2": "2026-03-10",
        "2.0": "2026-08-10", "2.1": "2026-10-10", "2.2": "2026-11-10"}
HELD = {"1.0": "no_baseline", "1.1": "analysed", "1.2": "analysed_clean",
        "2.0": "analysed"}
REMOVED, ADDED = "OBJECT_REMOVED", "PARAMETER_ADDED_REQUIRED"


def one(held, mode="catchup", today=None, cannot_download=(),
        griffe_raises=(), no_module=False, no_list=False, last_n=6,
        name="tiny", rank=7, reviewed=None, cannot_fetch=()):
    # no_module: True for every version, or the versions that have none.
    # reviewed: the package's versions on the reviewed list, or None for
    # a caller that gives no list at all.
    # cannot_download: the file came and is of no use.
    # cannot_fetch: the file did not come.
    """The per-package stages for `tiny`, with PyPI's answer and the
    downloads stood in for. `held` is {version: status} or None for a
    run without the dataset. Returns what came back, in short, and as
    it came ("raw": the six lists). Another `name` gives the same
    package under that name (scripts/test_check_run.py builds its runs
    from several)."""
    module = name.replace("-", "_")
    on_disk = []
    if today is None:
        today = {v: (DAYS[v], "sdist") for v in BODIES}
    unpacked = []

    def answer(url):
        if no_list:
            raise RuntimeError("no answer from PyPI")
        return pypi(today)

    def unpack(url, dest):
        dest = pathlib.Path(dest)
        version = dest.name
        if version in cannot_fetch:
            raise dl.NotReached("ConnectError: no route to host")
        if version in cannot_download:
            raise RuntimeError("no such file")
        unpacked.append(version)
        root = dest / f"{name}-{version}"
        (root / module).mkdir(parents=True)
        # How many versions are unpacked at this moment, this one among
        # them.
        on_disk.append(sum(1 for d in dest.parent.iterdir() if d.is_dir()))
        if no_module is True or version in (no_module or ()):
            (root / module).rmdir()
            (root / "README").write_text("nothing to import\n")
        else:
            (root / module / "__init__.py").write_text(BODIES[version])
        return root

    real_diff = ri.diff_series

    def diff(package, segment, **more):
        for vf, vt, found in real_diff(package, segment, **more):
            yield vf, vt, (RuntimeError("the comparison broke")
                           if vt in griffe_raises else found)

    given = None if held is None else {
        "statuses": held, "as_of": AS_OF, "new_only": mode == "new_only"}
    if given is not None and reviewed is not None:
        given["reviewed"] = sorted(reviewed)
    real = (dl.get_json, ri.download_and_extract, ri.diff_series)
    dl.get_json, ri.download_and_extract, ri.diff_series = answer, unpack, diff
    try:
        with tempfile.TemporaryDirectory() as tmp:
            rows, fails, meta, rels, sigs, left = ri.process_package(
                name, rank, last_n, 60, pathlib.Path(tmp) / "sdists", given)
    finally:
        dl.get_json, ri.download_and_extract, ri.diff_series = real
    return {
        "releases": [(r["version"], r["status"], r["n_changes"],
                      r["version_from"]) for r in rels],
        "rows": [(r["version_from"], r["version_to"], r["kind"])
                 for r in rows],
        "left": sorted((x["version"], x["held_status"], x["reason"])
                       for x in left),
        "failures": sorted((f["stage"], f["detail"], f["error_type"])
                           for f in fails),
        "unpacked": sorted(unpacked),
        "left_rows": left, "meta": meta, "sigs": sigs,
        "raw": (rows, fails, meta, rels, sigs, left),
        "most_on_disk": max(on_disk, default=0),
        "history": [(r["version_to"], r["prior_breaks_in_module"])
                    for r in rows],
    }


def short(got, *keys):
    return tuple(got[k] for k in keys)


ALL_SIX = [("1.0", "no_baseline", "", ""), ("1.1", "analysed", 1, "1.0"),
           ("1.2", "analysed_clean", 0, "1.1"), ("2.0", "analysed", 1, "1.2"),
           ("2.1", "analysed_clean", 0, "2.0"), ("2.2", "analysed", 1, "2.1")]
ALL_ROWS = [("1.0", "1.1", REMOVED), ("1.2", "2.0", ADDED),
            ("2.1", "2.2", ADDED)]


def case_one_package():
    print("\n7. ONE PACKAGE, STARTING FROM THE DATASET")
    got = one(HELD)
    check("--catchup: the four held releases are compared again in their "
          "chain and the two new ones follow; the verdicts are the held "
          "ones, and no release is left",
          short(got, "releases", "rows", "left", "failures"),
          (ALL_SIX, ALL_ROWS, [], []))
    check("each left row would name its package, and the package's "
          "metadata and parameter lists come as in any run",
          (got["meta"], [(g["version_from"], g["version_to"], g["symbol"])
                         for g in got["sigs"]]),
          ([{"package": "tiny", "download_rank": 7,
             "github_repo": "https://github.com/o/p", "not_picked_up": ""}],
           [("1.2", "2.0", "tiny.keep"), ("2.1", "2.2", "tiny.keep")]))
    later = {**{v: (DAYS[v], "sdist") for v in BODIES},
             "1.2.1": ("2026-10-01", "sdist"), "0.9": ("2026-11-02", "sdist")}
    check("releases that came out later under a lower version are named "
          "in the package's row, with a space between, and nothing else "
          "changes; without the dataset the cell is empty",
          (one(HELD, today=later)["meta"][0]["not_picked_up"],
           short(one(HELD, today=later), "releases", "rows", "unpacked"),
           one(None, today=later)["meta"][0]["not_picked_up"]),
          ("0.9 1.2.1",
           (ALL_SIX, ALL_ROWS, ["1.0", "1.1", "1.2", "2.0", "2.1", "2.2"]),
           ""))

    got = one(HELD, "new_only")
    check("--new-only: only the two new releases get a row; 2.0 is "
          "downloaded as the baseline and gets none, and nothing older is "
          "downloaded",
          short(got, "releases", "rows", "left", "failures", "unpacked"),
          ([("2.1", "analysed_clean", 0, "2.0"), ("2.2", "analysed", 1, "2.1")],
           [("2.1", "2.2", ADDED)], [], [], ["2.0", "2.1", "2.2"]))

    got = one(HELD, cannot_download={"1.1"})
    check("--catchup, and the download of the held 1.1 fails: it gets no "
          "row and is not analysis_failed; 1.2, held with a verdict, is "
          "not written as no_baseline; 1.0 has none beside it; the chain "
          "goes on from 1.2",
          short(got, "releases", "rows", "left", "failures"),
          ([("2.0", "analysed", 1, "1.2"), ("2.1", "analysed_clean", 0, "2.0"),
            ("2.2", "analysed", 1, "2.1")],
           [("1.2", "2.0", ADDED), ("2.1", "2.2", ADDED)],
           [("1.0", "no_baseline", "alone"),
            ("1.1", "analysed", "download_failed"),
            ("1.2", "analysed_clean", "no_predecessor")],
           [("download", "1.1", "RuntimeError")]))
    check("a left row names the package, the version, what the dataset "
          "holds it as, and the reason",
          [x for x in got["left_rows"] if x["version"] == "1.1"],
          [{"package": "tiny", "version": "1.1", "held_status": "analysed",
            "reason": "download_failed", "detail": ""}])

    today = {v: (DAYS[v], "sdist") for v in BODIES if v != "1.1"}
    today["1.2"] = (DAYS["1.2"], "yanked")
    got = one(HELD, today=today)
    check("--catchup, and PyPI no longer lists 1.1 and has 1.2 yanked: "
          "neither is downloaded, each is left with that reason and only "
          "that one, and 2.0 after them keeps its verdict",
          short(got, "releases", "left", "failures", "unpacked"),
          ([("2.1", "analysed_clean", 0, "2.0"), ("2.2", "analysed", 1, "2.1")],
           [("1.0", "no_baseline", "alone"), ("1.1", "analysed", "not_listed"),
            ("1.2", "analysed_clean", "yanked"),
            ("2.0", "analysed", "no_predecessor")],
           [], ["1.0", "2.0", "2.1", "2.2"]))

    gone = {v: (DAYS[v], "sdist") for v in BODIES if v != "2.0"}
    got = one(HELD, "new_only", today=gone)
    check("--new-only, and PyPI no longer lists the baseline: one failure "
          "row says so, the first new release has no baseline, and nothing "
          "is written as left",
          short(got, "releases", "left", "failures", "unpacked"),
          ([("2.1", "no_baseline", "", ""), ("2.2", "analysed", 1, "2.1")],
           [], [("baseline", "2.0", "HeldReleaseGone")], ["2.1", "2.2"]))
    got = one(HELD, "new_only", cannot_download={"2.0"})
    check("--new-only, and the baseline's download fails: the held 2.0 is "
          "not written as analysis_failed",
          short(got, "releases", "left", "failures"),
          ([("2.1", "no_baseline", "", ""), ("2.2", "analysed", 1, "2.1")],
           [], [("download", "2.0", "RuntimeError")]))
    held_only = {v: (DAYS[v], "sdist") for v in HELD}
    got = one(HELD, "new_only", today=held_only)
    check("--new-only, and nothing came after the baseline: nothing is "
          "downloaded, nothing written, and that is no failure",
          short(got, "releases", "rows", "left", "failures", "unpacked"),
          ([], [], [], [], []))

    got = one({"1.0": "unknown", "1.1": "analysis_failed", "1.2": "unknown",
               "2.0": "analysed"})
    check("--catchup, held without a verdict (unknown, analysis_failed): "
          "written as what the run finds, rows included",
          short(got, "releases", "rows", "left"),
          (ALL_SIX, ALL_ROWS, []))
    got = one({"1.0": "no_baseline", "1.1": "analysis_failed",
               "1.2": "unknown", "2.0": "analysed"}, cannot_download={"1.0"})
    check("the same at the start of a segment: held as analysis_failed, "
          "with the release before it missing, it is no_baseline",
          short(got, "releases", "left"),
          ([("1.1", "no_baseline", "", "")] + ALL_SIX[2:],
           [("1.0", "no_baseline", "download_failed")]))

    got = one(HELD, griffe_raises={"1.2", "2.1"})
    check("the comparison raises for a held release and for a new one: "
          "the held one gets no row and is left, the new one is "
          "analysis_failed, and each has its failure row",
          short(got, "releases", "left", "failures"),
          ([("1.0", "no_baseline", "", ""), ("1.1", "analysed", 1, "1.0"),
            ("2.0", "analysed", 1, "1.2"), ("2.1", "analysis_failed", "", ""),
            ("2.2", "analysed", 1, "2.1")],
           [("1.2", "analysed_clean", "griffe")],
           [("griffe", "1.1 -> 1.2", "RuntimeError"),
            ("griffe", "2.0 -> 2.1", "RuntimeError")]))
    check("and the left row keeps the error's text",
          [x["detail"] for x in got["left_rows"]], ["the comparison broke"])

    new_failed = [("2.1", "analysis_failed", "", ""),
                  ("2.2", "analysis_failed", "", "")]
    got = one(HELD, cannot_download=set(BODIES))
    check("every download fails: the four held releases are left, the two "
          "new ones are analysis_failed",
          short(got, "releases", "left"),
          (new_failed, [(v, HELD[v], "download_failed") for v in HELD]))
    got = one(HELD, no_module=True)
    check("no module to import: the same, with that reason",
          short(got, "releases", "left", "failures"),
          (new_failed, [(v, HELD[v], "no_module") for v in HELD],
           [("resolve_module", "2.2", "NoPythonModule")]))
    got = one(HELD, no_list=True)
    check("PyPI's list of releases cannot be read: every held release is "
          "left, and nothing is downloaded",
          short(got, "releases", "left", "failures", "unpacked"),
          ([], [(v, HELD[v], "list_releases") for v in HELD],
           [("list_releases", "", "RuntimeError")], []))
    got = one(HELD, "new_only", no_list=True)
    check("the same with --new-only: nothing is written as left",
          short(got, "releases", "left", "failures"),
          ([], [], [("list_releases", "", "RuntimeError")]))

    got = one({}, last_n=2)
    check("a package the dataset does not hold, with --catchup: the last "
          "two of the dataset's last day and the two after it, written as "
          "in any run",
          short(got, "releases", "left", "unpacked"),
          ([("1.2", "no_baseline", "", "")] + ALL_SIX[3:], [],
           ["1.2", "2.0", "2.1", "2.2"]))
    got = one({}, cannot_download={"2.1"}, last_n=2)
    check("and its release that cannot be downloaded is analysis_failed, "
          "as in any run (it is in the chain's second window of two, so "
          "its row comes after the first window's)",
          short(got, "releases", "left"),
          ([("1.2", "no_baseline", "", ""), ("2.0", "analysed", 1, "1.2"),
            ("2.1", "analysis_failed", "", "")], []))

    alone = {"1.0": (DAYS["1.0"], "sdist")}
    got = one({"1.0": "no_baseline"}, today=alone)
    check("one held release and nothing after it: left as alone, no "
          "failure, nothing downloaded",
          short(got, "releases", "left", "failures", "unpacked"),
          ([], [("1.0", "no_baseline", "alone")], [], []))
    got = one({}, today=alone)
    check("one release of a package that is not held: too few, as in any "
          "run",
          short(got, "releases", "left", "failures"),
          ([], [], [("list_releases", "1 sdist releases", "TooFewReleases")]))

    got = one(None)
    check("without the dataset: the last six as they are today, and "
          "nothing left",
          short(got, "releases", "rows", "left", "failures"),
          (ALL_SIX, ALL_ROWS, [], []))
    got = one(None, cannot_download={"1.1"})
    check("and there a release that cannot be downloaded is "
          "analysis_failed, held by the dataset or not",
          short(got, "releases", "left"),
          ([("1.1", "analysis_failed", "", ""), ("1.2", "no_baseline", "", ""),
            ("2.0", "analysed", 1, "1.2"), ("2.1", "analysed_clean", 0, "2.0"),
            ("2.2", "analysed", 1, "2.1")], []))


def case_windows():
    print("\n7b. A LONG CHAIN IS WORKED THROUGH ONE WINDOW AT A TIME")
    got = {n: one(HELD, last_n=n) for n in (6, 3, 2)}
    check("the six releases with windows of six, of three and of two: "
          "the same releases, rows and lists, in the same order",
          [short(got[n], "releases", "rows", "left", "failures")
           + ([(g["version_from"], g["version_to"], g["symbol"])
               for g in got[n]["sigs"]],) for n in (3, 2)],
          [(ALL_SIX, ALL_ROWS, [], [],
            [("1.2", "2.0", "tiny.keep"), ("2.1", "2.2", "tiny.keep")])] * 2)
    check("what is unpacked at one time: all six with a window of six, "
          "and one window and one release with a smaller one",
          {n: got[n]["most_on_disk"] for n in (6, 3, 2)},
          {6: 6, 3: 4, 2: 3})
    check("the count of earlier breakages in the module goes on across "
          "the windows of one unbroken run",
          {n: got[n]["history"] for n in (6, 2)},
          {n: [("1.1", 0), ("2.0", 1), ("2.2", 2)] for n in (6, 2)})

    # Every way the six downloads can fail, with every window. What
    # comes back has to be what one window of six gives: the window is
    # how the work is cut up, not what is found.
    versions = list(BODIES)

    def result(cannot, window, held=HELD, mode="catchup", today=None):
        r = one(held, mode, today=today, cannot_download=cannot,
                last_n=window)
        return (sorted(r["releases"], key=str), sorted(r["rows"]), r["left"],
                r["failures"], sorted(r["unpacked"]))

    differ, tried = [], 0
    for mask in range(1, 2 ** len(versions)):
        cannot = {v for i, v in enumerate(versions) if mask >> i & 1}
        whole = result(cannot, 6)
        for window in (2, 3, 4):
            tried += 1
            if result(cannot, window) != whole:
                differ.append((sorted(cannot), window))
    check("each of the 63 ways for downloads to fail, with windows of two, "
          "three and four: the same as with one window of six, 189 times "
          "of 189",
          (tried, differ), (189, []))
    other = {"1.0": "unknown", "1.1": "analysis_failed", "1.2": "unknown",
             "2.0": "analysed"}
    differ = [(sorted(cannot), mode) for mode, held in (
        ("new_only", HELD), ("catchup", other))
        for cannot in ({"1.1"}, {"1.2"}, {"2.0"}, {"2.1"}, {"1.1", "2.0"},
                       {"1.0", "1.2"}, {"1.2", "2.1", "2.2"}, {"2.0", "2.1"})
        if result(cannot, 2, held, mode) != result(cannot, 6, held, mode)]
    check("the same with --new-only, and with releases held without a "
          "verdict", differ, [])
    # Nothing has come out since: the chain ends on a held release, and
    # the last window's last release is one the dataset holds.
    held_only = {v: (DAYS[v], "sdist") for v in HELD}
    differ, tried = [], 0
    for mask in range(1, 2 ** len(held_only)):
        cannot = {v for i, v in enumerate(held_only) if mask >> i & 1}
        whole = result(cannot, 6, today=held_only)
        for window in (2, 3):
            tried += 1
            if result(cannot, window, today=held_only) != whole:
                differ.append((sorted(cannot), window))
    check("the same when the chain ends on a held release: each of the 15 "
          "ways for its four downloads to fail, with windows of two and "
          "three, 30 times of 30",
          (tried, differ), (30, []))
    check("the chain's last release with nothing beside it is left as "
          "alone, with one window and with windows of two: after the last "
          "window there is no next one to wait for",
          [short(one(HELD, today=held_only, cannot_download={"1.2"},
                     last_n=n), "releases", "left") for n in (6, 2)],
          [([("1.0", "no_baseline", "", ""), ("1.1", "analysed", 1, "1.0")],
            [("1.2", "analysed_clean", "download_failed"),
             ("2.0", "analysed", "alone")])] * 2)
    got = {n: one(HELD, cannot_download={"1.2"}, last_n=n) for n in (6, 2)}
    check("after a gap in the chain the count of earlier breakages starts "
          "again: 1.2 cannot be had, and what broke in 1.1 is not before "
          "2.2, with one window as with windows of two",
          {n: got[n]["history"] for n in (6, 2)},
          {n: [("1.1", 0), ("2.2", 0)] for n in (6, 2)})
    got = one(HELD, no_module={"2.0"}, last_n=2)
    check("the module is looked for in a window's newest release: 2.0 has "
          "none, so its window, 1.2 and 2.0, is left, though 1.2 has one",
          short(got, "releases", "left", "failures"),
          ([("1.0", "no_baseline", "", ""), ("1.1", "analysed", 1, "1.0"),
            ("2.1", "no_baseline", "", ""), ("2.2", "analysed", 1, "2.1")],
           [("1.2", "analysed_clean", "no_module"),
            ("2.0", "analysed", "no_module")],
           [("resolve_module", "2.0", "NoPythonModule")]))

    got = one(HELD, cannot_download={"1.0", "1.2"}, last_n=2)
    check("a window's last release with nothing before it in its own "
          "window is not judged there: 1.1 and 2.0 each wait for the next "
          "window. 1.1 finds nothing beside it and is left as alone; 2.0 "
          "finds the two new releases and starts their segment",
          short(got, "releases", "left"),
          ([("2.1", "analysed_clean", 0, "2.0"), ("2.2", "analysed", 1, "2.1")],
           [("1.0", "no_baseline", "download_failed"),
            ("1.1", "analysed", "alone"),
            ("1.2", "analysed_clean", "download_failed"),
            ("2.0", "analysed", "no_predecessor")]))
    got = one(HELD, griffe_raises={"1.2"}, last_n=2)
    check("a comparison that raises across two windows (1.1 kept, 1.2 "
          "the next window's first): the held 1.2 is left, and the chain "
          "goes on from it",
          short(got, "releases", "left"),
          ([r for r in ALL_SIX if r[0] != "1.2"],
           [("1.2", "analysed_clean", "griffe")]))

    got = one(HELD, no_module={"1.2", "2.0"}, last_n=2)
    check("a window whose newest release has no module to import: its "
          "releases are left with that reason, one failure row says so, "
          "and the windows before and after it are compared",
          short(got, "releases", "left", "failures"),
          ([("1.0", "no_baseline", "", ""), ("1.1", "analysed", 1, "1.0"),
            ("2.1", "no_baseline", "", ""), ("2.2", "analysed", 1, "2.1")],
           [("1.2", "analysed_clean", "no_module"),
            ("2.0", "analysed", "no_module")],
           [("resolve_module", "2.0", "NoPythonModule")]))


def case_not_fetched():
    print("\n7e. A NEW RELEASE WHOSE FILE COULD NOT BE FETCHED WAITS FOR "
          "THE NEXT RUN")
    until_2_0 = ALL_SIX[:4]
    got = one(HELD, cannot_fetch={"2.1"})
    check("--catchup, and the new 2.1 could not be fetched: the held "
          "releases have their rows, and 2.1 and 2.2 after it have none",
          short(got, "releases", "rows", "left", "failures"),
          (until_2_0, ALL_ROWS[:2], [], [("download", "2.1", "NotReached")]))
    check("the failure's row says why, and how many wait",
          [f["message"] for f in got["raw"][1]],
          ["ConnectError: no route to host; 2 new release(s) wait for the "
           "next run"])
    got = one(HELD, "new_only", cannot_fetch={"2.2"})
    check("--new-only, and 2.2 could not be fetched: 2.1 has its row, and "
          "only 2.2 waits",
          short(got, "releases", "left", "failures")
          + ([f["message"] for f in got["raw"][1]],),
          ([("2.1", "analysed_clean", 0, "2.0")], [],
           [("download", "2.2", "NotReached")],
           ["ConnectError: no route to host; 1 new release(s) wait for the "
            "next run"]))
    got = one(HELD, "new_only", cannot_fetch={"2.0"})
    check("--new-only, and the baseline could not be fetched: the two new "
          "releases wait, and neither is written as no_baseline",
          short(got, "releases", "left", "failures")
          + ([f["message"] for f in got["raw"][1]],),
          ([], [], [("download", "2.0", "NotReached")],
           ["ConnectError: no route to host; 2 new release(s) wait for the "
            "next run"]))
    got = one(HELD, cannot_fetch={"2.0"})
    check("--catchup, and the newest held release could not be fetched: "
          "it is left, as any held one, and what came after it waits",
          short(got, "releases", "left"),
          (ALL_SIX[:3], [("2.0", "analysed", "download_failed")]))
    got = one(HELD, cannot_fetch={"1.1"})
    check("--catchup, and a held release further back could not be "
          "fetched: as when its download fails in any other way",
          short(got, "releases", "rows", "left"),
          short(one(HELD, cannot_download={"1.1"}), "releases", "rows",
                "left"))
    got = one({}, cannot_fetch={"2.1"}, last_n=2)
    check("a package the dataset does not hold: what came before the "
          "release is written, and the rest waits",
          short(got, "releases", "left"),
          ([("1.2", "no_baseline", "", ""), ("2.0", "analysed", 1, "1.2")],
           []))
    got = one({}, cannot_fetch={"1.2"}, last_n=2)
    check("and when it is the first of its window, the whole package "
          "waits", short(got, "releases", "rows", "left"), ([], [], []))
    got = one(None, cannot_fetch={"1.1"})
    check("without the dataset it is analysis_failed and the chain goes "
          "on, as before",
          short(got, "releases")
          + ([f["message"] for f in got["raw"][1]],),
          (one(None, cannot_download={"1.1"})["releases"],
           ["ConnectError: no route to host"]))
    got = one(HELD, cannot_download={"2.1"})
    check("a file that came and is of no use is no reason to wait: 2.1 is "
          "analysis_failed, and 2.2 is not compared",
          short(got, "releases"),
          ([("2.1", "analysis_failed", "", "")] + until_2_0,))

    # Every way six files can fail to come, with every window. What
    # comes back has to be what a run finds that ends before the first
    # release that waits: the first new one that was not fetched itself,
    # or whose predecessor in the chain was not.
    versions = list(BODIES)

    def expected(held, mode, lost, chain):
        waits = next((i for i, v in enumerate(chain) if v not in held
                      and (v in lost or (i and chain[i - 1] in lost))),
                     len(chain))
        today = {v: (DAYS[v], "sdist") for v in versions
                 if v not in chain[waits:]}
        return (one(held, mode, today=today, cannot_download=lost),
                len(chain) - waits)

    def found(r):
        return (sorted(r["releases"], key=str), sorted(r["rows"]), r["left"])

    three = {v: HELD[v] for v in ("1.0", "1.1", "1.2")}
    differ, tried, said = [], 0, []
    for held in (HELD, three):
        for mask in range(1, 2 ** len(versions)):
            lost = {v for i, v in enumerate(versions) if mask >> i & 1}
            whole, wait = expected(held, "catchup", lost, versions)
            whole = found(whole)
            for window in (2, 3, 4, 6):
                tried += 1
                r = one(held, cannot_fetch=lost, last_n=window)
                if found(r) != whole:
                    differ.append((len(held), sorted(lost), window))
                words = [f["message"].split("; ")[1] for f in r["raw"][1]
                         if ";" in f["message"]]
                if words != ([f"{wait} new release(s) wait for the next run"]
                             if wait else []):
                    said.append((len(held), sorted(lost), window, words))
    check("each of the 63 ways for the six files not to come, with four "
          "of them held and with three, and windows of two, three, four "
          "and six: what a run finds that ends before the first release "
          "that waits, 504 times of 504; and one failure row says how "
          "many wait, when some do",
          (tried, differ, said), (504, [], []))
    differ, tried = [], 0
    for mask in range(1, 8):
        lost = {v for i, v in enumerate(("2.0", "2.1", "2.2"))
                if mask >> i & 1}
        whole = found(expected(HELD, "new_only", lost,
                               ["2.0", "2.1", "2.2"])[0])
        for window in (2, 3):
            tried += 1
            if found(one(HELD, "new_only", cannot_fetch=lost,
                         last_n=window)) != whole:
                differ.append((sorted(lost), window))
    check("the same with --new-only, 14 times of 14", (tried, differ),
          (14, []))

    # What the real fetch raises, with the network refused.
    import httpx
    import tenacity
    tries = []

    def refuse(url, **kw):
        tries.append(url)
        raise httpx.ConnectError("refused on purpose")

    def broken(url, **kw):
        return httpx.Response(200, content=b"not an archive",
                              request=httpx.Request("GET", url))

    real_get, real_wait = httpx.get, dl._fetch_bytes.retry.wait
    dl._fetch_bytes.retry.wait = tenacity.wait_none()
    raised = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for i, stand_in in enumerate((refuse, broken)):
                httpx.get = stand_in
                try:
                    dl.download_and_extract("https://x/p-1.0.tar.gz",
                                            pathlib.Path(tmp) / str(i))
                    raised.append(None)
                except Exception as e:
                    raised.append((type(e) is dl.NotReached, str(e)))
    finally:
        httpx.get, dl._fetch_bytes.retry.wait = real_get, real_wait
    check("the real download, with the network refused: tried three "
          "times, and what it raises is that error, with the network's "
          "own words",
          (len(tries), raised[0]),
          (3, (True, "ConnectError: refused on purpose")))
    check("and with a file that came and is no archive: another error",
          raised[1] is not None and raised[1][0], False)


def case_reviewed():
    print("\n7c. A HELD RELEASE ON THE REVIEWED LIST STAYS AS IT IS HELD")
    got = one(HELD, reviewed={"2.0"})
    check("2.0 is held as analysed and is on the list: the run writes no "
          "row, no status and no parameter list for it and leaves it as "
          "reviewed; the releases around it are compared as always, 2.1 "
          "with 2.0",
          short(got, "releases", "rows", "left", "failures")
          + ([(g["version_from"], g["version_to"]) for g in got["sigs"]],),
          ([r for r in ALL_SIX if r[0] != "2.0"],
           [("1.0", "1.1", REMOVED), ("2.1", "2.2", ADDED)],
           [("2.0", "analysed", "reviewed")], [], [("2.1", "2.2")]))
    check("what broke in 2.0 still counts as having happened before 2.2",
          got["history"], [("1.1", 0), ("2.2", 2)])
    got = one(HELD, reviewed={"1.2"})
    check("the same for a release held as analysed_clean",
          short(got, "releases", "rows", "left"),
          ([r for r in ALL_SIX if r[0] != "1.2"], ALL_ROWS,
           [("1.2", "analysed_clean", "reviewed")]))
    got = one(HELD, reviewed={"1.0", "2.2", "9.9"})
    check("a release held without a verdict (1.0, no_baseline), one the "
          "dataset does not hold (2.2) and one that does not exist are "
          "analysed as if the list were empty: for them the list is read "
          "by the checks, not by the run",
          short(got, "releases", "rows", "left"), (ALL_SIX, ALL_ROWS, []))
    other = {"1.0": "unknown", "1.1": "analysis_failed", "1.2": "unknown",
             "2.0": "analysed"}
    got = one(other, reviewed={"1.0", "1.1", "1.2"})
    check("and so are releases held as unknown and analysis_failed",
          short(got, "releases", "rows", "left"), (ALL_SIX, ALL_ROWS, []))
    got = one(HELD, reviewed=set())
    check("an empty list and no list at all are the same run",
          (short(got, "releases", "rows", "left"),
           short(one(HELD), "releases", "rows", "left")),
          ((ALL_SIX, ALL_ROWS, []), (ALL_SIX, ALL_ROWS, [])))

    got = one(HELD, reviewed={"1.1"}, griffe_raises={"1.1"})
    check("a reviewed release whose comparison raises is left as reviewed "
          "and no failure is written: nothing was asked of that pair",
          short(got, "left", "failures"),
          ([("1.1", "analysed", "reviewed")], []))
    got = one(HELD, reviewed={"1.1"}, cannot_download={"1.0"})
    check("a reviewed release with nothing before it (1.0 cannot be "
          "downloaded) is left as reviewed, not as without a predecessor",
          short(got, "releases", "left"),
          ([r for r in ALL_SIX if r[0] not in ("1.0", "1.1")],
           [("1.0", "no_baseline", "download_failed"),
            ("1.1", "analysed", "reviewed")]))
    got = one(HELD, reviewed={"1.1"}, cannot_download={"1.0", "1.2"})
    check("and one with nothing on either side as reviewed, not as alone",
          short(got, "left"),
          ([("1.0", "no_baseline", "download_failed"),
            ("1.1", "analysed", "reviewed"),
            ("1.2", "analysed_clean", "download_failed"),
            ("2.0", "analysed", "no_predecessor")],))
    got = one(HELD, reviewed={"1.1"}, cannot_download={"1.1"})
    check("a reviewed release that cannot be downloaded says so: that is "
          "about PyPI, and it is counted like any other",
          short(got, "left"),
          ([("1.0", "no_baseline", "alone"),
            ("1.1", "analysed", "download_failed"),
            ("1.2", "analysed_clean", "no_predecessor")],))
    got = one(HELD, reviewed={"1.1"}, no_module={"1.0", "1.1"}, last_n=2)
    check("a window with no module to import (1.0 and 1.1, windows of "
          "two): its reviewed release is left as reviewed and the other "
          "with that reason; 1.2 starts again after it",
          short(got, "left"),
          ([("1.0", "no_baseline", "no_module"),
            ("1.1", "analysed", "reviewed"),
            ("1.2", "analysed_clean", "no_predecessor")],))

    got = one(HELD, "new_only", reviewed={"2.0", "1.1"})
    check("--new-only analyses no held release, so the list changes "
          "nothing there",
          short(got, "releases", "rows", "left", "failures", "unpacked"),
          ([("2.1", "analysed_clean", 0, "2.0"), ("2.2", "analysed", 1, "2.1")],
           [("2.1", "2.2", ADDED)], [], [], ["2.0", "2.1", "2.2"]))

    def result(listed, cannot, window):
        r = one(HELD, reviewed=listed, cannot_download=cannot, last_n=window)
        return (sorted(r["releases"], key=str), sorted(r["rows"]), r["left"],
                r["failures"], sorted(r["unpacked"]))

    differ, tried = [], 0
    for listed in ({"1.1"}, {"1.2"}, {"2.0"}, {"1.1", "1.2", "2.0"}):
        for cannot in (set(), {"1.0"}, {"1.2"}, {"2.1"}, {"1.0", "1.2"}):
            whole = result(listed, cannot, 6)
            for window in (2, 3):
                tried += 1
                if result(listed, cannot, window) != whole:
                    differ.append((sorted(listed), sorted(cannot), window))
    check("with windows of two and of three as with one of six, for four "
          "lists and five ways for downloads to fail: 40 times of 40",
          (tried, differ), (40, []))

    statuses = {"tiny": {"1.1": "analysed"}, "other": {"3.0": "analysed"}}
    whole = {"statuses": statuses, "as_of": AS_OF, "new_only": False,
             "reviewed": {"tiny": ["1.1", "1.2"]}}
    check("each package is told its own lines of the list, and none when "
          "it has none or the run was given no list",
          [ri.held_for(whole, "tiny")["reviewed"],
           ri.held_for(whole, "other")["reviewed"],
           ri.held_for({k: v for k, v in whole.items() if k != "reviewed"},
                       "tiny")["reviewed"]],
          [["1.1", "1.2"], [], []])
    check("the list by package, as a run keeps it: versions in the "
          "list's own spelling, sorted",
          ri.reviewed_by_package({("b", "2.0"), ("a", "1.10"), ("a", "1.9")}),
          {"a": ["1.10", "1.9"], "b": ["2.0"]})


def archive(names) -> bytes:
    """A .tar.gz with these files in it, each holding one line."""
    import io
    import tarfile
    blob = io.BytesIO()
    with tarfile.open(fileobj=blob, mode="w:gz") as tar:
        for n in names:
            body = b"x = 1\n"
            info = tarfile.TarInfo(n)
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
    return blob.getvalue()


def case_unpack():
    print("\n7d. WHERE A RELEASE IS IMPORTED FROM IS THE SAME ON EVERY DISK")
    import ml.ingest.api_extract as ax
    cases = [
        ("the package at the top",
         ["p-1.0/p/__init__.py", "p-1.0/setup.py"], "p-1.0"),
        ("in src, as before",
         ["p-1.0/src/p/__init__.py"], "p-1.0/src"),
        ("src with no Python in it and lib with the package (matplotlib), "
         "as before",
         ["p-1.0/src/x.c", "p-1.0/lib/p/__init__.py"], "p-1.0/lib"),
        ("in Lib (fonttools)",
         ["p-1.0/Lib/p/__init__.py", "p-1.0/setup.py"], "p-1.0/Lib"),
        ("in Src", ["p-1.0/Src/p/__init__.py"], "p-1.0/Src"),
        ("SRC with no Python and LIB with the package",
         ["p-1.0/SRC/x.c", "p-1.0/LIB/p/__init__.py"], "p-1.0/LIB"),
        ("src before lib when both hold Python",
         ["p-1.0/lib/q/__init__.py", "p-1.0/src/p/__init__.py"], "p-1.0/src"),
        ("two folders at the top: the first by name, whatever the archive "
         "and the disk put first",
         ["z-1.0/z/__init__.py", "a-1.0/a/__init__.py"], "a-1.0"),
        ("a folder called library is not lib",
         ["p-1.0/library/p/__init__.py", "p-1.0/p.py"], "p-1.0"),
    ]
    got = []
    real = dl._fetch_bytes
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for i, (_, names, _) in enumerate(cases):
                dl._fetch_bytes = lambda url, names=names: archive(names)
                dest = pathlib.Path(tmp) / str(i)
                path = dl.download_and_extract("https://x/p-1.0.tar.gz", dest)
                got.append(path.relative_to(dest).as_posix())
            dl._fetch_bytes = lambda url: archive(
                ["fonty-4.0/Lib/fonty/__init__.py", "fonty-4.0/setup.py",
                 "fonty-4.0/Tests/t_test.py"])
            dest = pathlib.Path(tmp) / "fonty"
            path = dl.download_and_extract("https://x/fonty-4.0.tar.gz", dest)
            here, names = ax.resolve_layout(path, "fonty")
            found = (here.relative_to(dest).as_posix(), names)
    finally:
        dl._fetch_bytes = real
    for (what, _, want), have in zip(cases, got):
        check("unpacked, the folder to import from: " + what, have, want)
    check("so a package that ships in Lib is imported by its own name, on "
          "a disk that tells Lib from lib as on one that does not",
          found, ("fonty-4.0/Lib", ["fonty"]))


# ------------------------------------------------------- the run, the command

# A stand-in child: the real child's arguments (run_ingest.WORKER). It
# writes down what it was given and then does one thing, by its name.
STAND_IN = r'''
import json, os, pathlib, signal, sys
name, rank = sys.argv[2], int(sys.argv[3])
box = pathlib.Path(sys.argv[6]).parent
given = sys.argv[9] if len(sys.argv) > 9 else None
held = json.loads(pathlib.Path(given).read_text()) if given else None
box.mkdir(parents=True, exist_ok=True)
with open(box / "given.log", "a") as f:
    f.write(json.dumps({"name": name, "arguments": len(sys.argv) - 1,
                        "file": pathlib.Path(given).name if given else given,
                        "held": held}) + "\n")
if name == "boom":
    print("ValueError: the stand-in broke on purpose")
    sys.exit(3)
if name == "kill-always":
    os.kill(os.getpid(), signal.SIGKILL)
if name == "alarm":
    payload = {"status": "timeout"}
else:
    left = []
    if name == "ok-left":
        left = [{"package": name, "version": "1.0", "held_status": "analysed",
                 "reason": "download_failed", "detail": ""}]
    payload = {"status": "ok", "rows": [], "failures": [],
               "meta": [{"package": name, "download_rank": rank,
                         "github_repo": None,
                         "not_picked_up": {"packaging": "4.1 4.0.9",
                                           "boto3": "1.0.1"}.get(name, "")
                                          if held else ""}],
               "rels": [{"package": name, "version": "9.0",
                         "released_at": "2026-12-01", "status": "no_baseline",
                         "n_changes": "", "version_from": ""}],
               "sigs": [], "left": left}
with open(sys.argv[7], "w") as f:
    json.dump(payload, f)
'''


def table(path):
    if not path.exists():
        return None
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def given_log(folder):
    path = folder / "given.log"
    if not path.exists():
        return {}
    return {g["name"]: g for g in map(json.loads,
                                      path.read_text().splitlines())}


def quiet(fn, *args, **kw):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = fn(*args, **kw)
    return result, out.getvalue()


def case_run(tmp):
    print("\n8. THE RUN: WHAT A CHILD IS GIVEN, AND held_left.csv")
    statuses = {
        "ok-left": {"0.9": "no_baseline", "1.0": "analysed"},
        "boom": {"1.0": "no_baseline", "1.1": "analysed", "1.2": "yanked"},
        "alarm": {"2.0": "analysed_clean"},
        "kill-always": {"3.0": "unknown", "3.1": "no_source"},
    }
    names = ["ok-left", "boom", "alarm", "kill-always", "ok-new"]
    packages = [{"name": n, "rank": i + 1} for i, n in enumerate(names)]

    def held(new_only):
        return {"path": "a.sqlite", "sha256": "0" * 64, "as_of": AS_OF,
                "statuses": statuses, "new_only": new_only}

    files = ri.RunFiles(tmp / "catchup")
    quiet(ri.run, packages, files, workers=2, timeout_s=30,
          worker=STAND_IN, held=held(False))
    log = given_log(files.out)
    check("each child gets nine arguments, the ninth a file of its own "
          "with what the dataset holds of its package and of no other",
          {n: (log[n]["arguments"], log[n]["file"], log[n]["held"])
           for n in ("ok-left", "ok-new")},
          {"ok-left": (9, "ok-left held.json",
                       {"statuses": statuses["ok-left"], "as_of": AS_OF,
                        "new_only": False, "reviewed": []}),
           "ok-new": (9, "ok-new held.json",
                      {"statuses": {}, "as_of": AS_OF, "new_only": False,
                       "reviewed": []})})
    left = table(files.held_left)
    check("held_left.csv: what a child left, and every held release of "
          "the chain for a package that broke the pipeline, timed out or "
          "was killed twice; not a release held as yanked or without "
          "source",
          sorted((r["package"], r["version"], r["held_status"], r["reason"])
                 for r in left),
          [("alarm", "2.0", "analysed_clean", "timeout"),
           ("boom", "1.0", "no_baseline", "pipeline"),
           ("boom", "1.1", "analysed", "pipeline"),
           ("kill-always", "3.0", "unknown", "killed"),
           ("ok-left", "1.0", "analysed", "download_failed")])
    check("with the pipeline's header, and the failure's text as the "
          "detail",
          (list(left[0]), {r["package"]: r["detail"] for r in left}),
          (ri.HELD_LEFT_COLS,
           {"ok-left": "", "alarm": "exceeded 30s",
            "boom": "ValueError: the stand-in broke on purpose",
            "kill-always": "the package's process was killed twice, the "
                           "second time with nothing running beside it"}))
    done = set((files.done).read_text().split())
    rows = {r["package"] for r in table(files.releases)}
    check("every package is done, and the two that came through have "
          "their release",
          (done, rows), (set(names), {"ok-left", "ok-new"}))

    files = ri.RunFiles(tmp / "new-only")
    quiet(ri.run, packages, files, workers=2, timeout_s=30,
          worker=STAND_IN, held=held(True))
    check("--new-only: the child is told so, and no held_left.csv is "
          "written: not for the packages that failed, and not for what a "
          "child hands back as left",
          (given_log(files.out)["boom"]["held"]["new_only"],
           files.held_left.exists(),
           sorted(r["package"] for r in table(files.failures))),
          (True, False, ["alarm", "boom", "kill-always"]))

    files = ri.RunFiles(tmp / "plain")
    quiet(ri.run, packages[:2], files, workers=2, timeout_s=30,
          worker=STAND_IN)
    log = given_log(files.out)
    check("a run without the dataset: the ninth argument is empty, and "
          "neither held_left.csv nor run.json is written",
          ({n: (log[n]["arguments"], log[n]["file"], log[n]["held"])
            for n in log},
           files.held_left.exists(), files.info.exists()),
          ({"ok-left": (9, "", None), "boom": (9, "", None)}, False, False))


# ml.ingest.run_ingest for the real child, in a pretend repository: the
# real module, with PyPI's answer and the downloads stood in for. As in
# scripts/test_ingest_run.py, case 7: were the replacing to fail, the
# import would fail with it, and there is no way from here to PyPI.
PRETEND = r"""
import importlib.util, json, pathlib, sys

spec = importlib.util.spec_from_file_location("run_ingest_itself", %(real)r)
real = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = real
spec.loader.exec_module(real)
import ml.ingest.download as dl

ANSWER = json.loads(%(answer)r)
BODIES = %(bodies)r
CANNOT = %(cannot)r


def answer(url):
    return ANSWER


def unpack(url, dest):
    dest = pathlib.Path(dest)
    name, version = dest.parent.name, dest.name
    if version in CANNOT:
        raise RuntimeError("no such file")
    root = dest / (name + "-" + version)
    (root / name).mkdir(parents=True)
    (root / name / "__init__.py").write_text(BODIES[version])
    return root


dl.get_json = answer
real.download_and_extract = unpack
PackageTimeout = real.PackageTimeout
process_package = real.process_package
watch_parent = real.watch_parent
"""


def case_real_child(tmp):
    print("\n8b. THE REAL CHILD'S TEXT, WITH THE NETWORK TAKEN OUT")
    root = tmp / "pretend"
    real = pathlib.Path(ri.__file__).resolve()
    (root / "ml" / "ingest").mkdir(parents=True)
    (root / "ml" / "__init__.py").write_text(
        f"__path__.append({str(real.parents[1])!r})\n")
    (root / "ml" / "ingest" / "__init__.py").write_text(
        f"__path__.append({str(real.parent)!r})\n")
    today = pypi({v: (DAYS[v], "sdist") for v in BODIES})
    (root / "ml" / "ingest" / "run_ingest.py").write_text(PRETEND % {
        "real": str(real), "answer": json.dumps(today), "bodies": BODIES,
        "cannot": ["1.1"]})

    def child(held):
        box = tmp / "real-child"
        box.mkdir(exist_ok=True)
        real_root, ri.ROOT = ri.ROOT, root
        try:
            status, payload = ri.run_child(
                {"name": "tiny", "rank": 7}, 6, 60, box / "sdists", box,
                held=held)
        finally:
            ri.ROOT = real_root
        if status != "ok":
            return status, payload
        return (status,
                [(r["version"], r["status"], r["n_changes"],
                  r["version_from"]) for r in payload["rels"]],
                sorted((x["version"], x["held_status"], x["reason"])
                       for x in payload["left"]),
                sorted(p.name for p in box.iterdir()))

    check("the real child with --catchup, when the download of the held "
          "1.1 fails: it read what it was given, and hands back the "
          "releases it has a result for and the three it left; the file "
          "it was given is gone afterwards",
          child({"statuses": HELD, "as_of": AS_OF, "new_only": False}),
          ("ok",
           [("2.0", "analysed", 1, "1.2"), ("2.1", "analysed_clean", 0, "2.0"),
            ("2.2", "analysed", 1, "2.1")],
           [("1.0", "no_baseline", "alone"),
            ("1.1", "analysed", "download_failed"),
            ("1.2", "analysed_clean", "no_predecessor")],
           ["sdists"]))
    check("with --new-only: the two new releases, and nothing left",
          child({"statuses": HELD, "as_of": AS_OF, "new_only": True}),
          ("ok",
           [("2.1", "analysed_clean", 0, "2.0"), ("2.2", "analysed", 1, "2.1")],
           [], ["sdists"]))
    check("without the dataset: the last six as they are today, the one "
          "that cannot be downloaded analysis_failed, and nothing left",
          child(None),
          ("ok",
           [("1.1", "analysis_failed", "", ""), ("1.2", "no_baseline", "", ""),
            ("2.0", "analysed", 1, "1.2"), ("2.1", "analysed_clean", 0, "2.0"),
            ("2.2", "analysed", 1, "2.1")],
           [], ["sdists"]))


def data_file(path, releases):
    """A data file with only what a run reads of it: the releases."""
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE release (package TEXT, version TEXT, "
                "released_at TEXT, analysis_status TEXT, n_changes INTEGER)")
    con.executemany("INSERT INTO release VALUES (?, ?, ?, ?, 0)", releases)
    con.commit()
    con.close()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_main(argv):
    """main() with these arguments. Returns (exit message or None, printed)."""
    if ri.WORKER is not STAND_IN:
        raise RuntimeError("the test calls the command with stand-in "
                           "children only")
    old = sys.argv
    sys.argv = ["run_ingest.py"] + argv
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            ri.main()
        return None, out.getvalue()
    except SystemExit as e:
        return str(e), out.getvalue()
    finally:
        sys.argv = old


def snapshot(folder):
    return {p.name: p.read_bytes() for p in sorted(folder.iterdir())
            if p.is_file()} if folder.exists() else None


def case_taken_back(tmp):
    print("\n8c. VERDICTS THAT ARE TAKEN BACK (NOTES §45)")
    small = tmp / "taken.sqlite"
    sha = data_file(small, [
        ("boto3", "1.0", "2026-09-01", "no_baseline"),
        ("boto3", "1.1", "2026-09-19", "analysed"),
        ("boto3", "1.2", "2026-09-19", "analysed_clean")])
    path = tmp / "taken_back.txt"

    def listed(*lines, of=None):
        path.write_text("# why\n\n" + "\n".join(
            [f"data-file {of or sha}", *lines]) + "\n")
        try:
            return pk.get_taken_back(sha, path)
        except ValueError as e:
            return str(e).split(": ", 1)[0], str(e).rsplit(" is ", 1)[1]

    check("the list for this data file: each release and what it is held "
          "as now",
          listed("boto3 1.1 unknown", "# more", "boto3 1.2 analysis_failed"),
          {("boto3", "1.1"): "unknown", ("boto3", "1.2"): "analysis_failed"})
    check("made for another data file, it says nothing",
          listed("boto3 1.1 unknown", of="0" * 64), {})
    check("a line without a status, with one that is a verdict, a second "
          "line for a release, a line above the file it is for: an error "
          "with its number, also when the list is for another file",
          [listed("boto3 1.1"), listed("boto3 1.1 analysed_clean"),
           listed("boto3 1.1 unknown", "boto3 1.1 analysis_failed"),
           listed("boto3 1.1", of="0" * 64)],
          [("taken_back.txt, line 4", "'boto3 1.1'"),
           ("taken_back.txt, line 4", "'boto3 1.1 analysed_clean'"),
           ("taken_back.txt, line 5", "'boto3 1.1 analysis_failed'"),
           ("taken_back.txt, line 4", "'boto3 1.1'")])
    path.write_text("boto3 1.1 unknown\n")
    try:
        got = pk.get_taken_back(sha, path)
    except ValueError as e:
        got = str(e).split(": ", 1)[0]
    check("and a list that does not say which file it is for",
          got, "taken_back.txt, line 1")

    of_file = {line.split()[1] for line in pk.TAKEN_BACK_LIST.read_text(
        encoding="utf-8").splitlines() if line.startswith("data-file ")}
    taken = ri.read_held(ri.BUNDLE)["taken_back"]
    check("the repository's own list is for the data file in the "
          "repository, takes back only verdicts that file holds, and none "
          "that the reviewed list keeps",
          (of_file, sorted(x for x in taken if tuple(x.split()[:2])
                           in pk.get_accepted_releases())),
          ({hashlib.sha256(ri.BUNDLE.read_bytes()).hexdigest()}, []))

    real = (ri.get_taken_back, ri.WORKER, ri.unpinned)
    ri.WORKER, ri.unpinned = STAND_IN, lambda: None
    ri.get_taken_back = lambda of: ({("boto3", "1.1"): "unknown"}
                                    if of == sha else {})
    try:
        read = ri.read_held(small)
        check("a run holds the release as the list says",
              (read["statuses"]["boto3"], read["taken_back"]),
              ({"1.0": "no_baseline", "1.1": "unknown",
                "1.2": "analysed_clean"}, ["boto3 1.1 unknown"]))
        out = tmp / "taken-run"
        start = ["--packages", "2", "--catchup", "--held", str(small),
                 "--out", str(out)]
        stop, _ = run_main(start)
        check("its child is told so, and run.json has the line",
              (stop, given_log(out)["boto3"]["held"]["statuses"]["1.1"],
               json.loads((out / "run.json").read_text())["taken_back"]),
              (None, "unknown", ["boto3 1.1 unknown"]))
        before = snapshot(out)
        ri.get_taken_back = lambda of: {}
        stop, _ = run_main(["--packages", "3"] + start[2:])
        check("the list has changed since: the folder is not carried on, "
              "and no file changes",
              ((stop or "").split(": ", 1)[-1].split(".\n")[0]
               .replace(str(out), "OUT"), snapshot(out) == before),
              ("the list of verdicts that are taken back (ml/ingest/"
               "taken_back.txt) has changed since the run in OUT was begun "
               "(1 then, 0 now)", True))
        ri.get_taken_back = lambda of: {("boto3", "1.0"): "unknown"}
        stop, _ = run_main(start[:-1] + [str(tmp / "taken-none")])
        check("a line for a release the file holds without a verdict: "
              "refused before anything is written",
              (stop, (tmp / "taken-none").exists()),
              ("--held: taken_back.txt names boto3 1.0, and "
               f"{small} holds no verdict for it", False))
    finally:
        ri.get_taken_back, ri.WORKER, ri.unpinned = real


def case_lock(tmp):
    print("\n8d. A FOLDER THAT ANOTHER PROCESS STILL HOLDS")
    files, real = ri.RunFiles(tmp / "still-held"), ri.LOCK_WAIT_S

    def asked(wait):
        ri.LOCK_WAIT_S = wait
        began = time.monotonic()
        lock, holder = ri.lock_folder(files)
        return lock, holder, time.monotonic() - began

    try:
        first, _ = ri.lock_folder(files)
        threading.Timer(0.3, first.close).start()
        lock, holder, took = asked(20)
        check("it lets go of it a moment later, as a child does that was "
              "being started when its run was killed: the folder is had",
              (lock is not None, holder, took < 10), (True, "", True))
        again, holder, took = asked(0.3)
        check("it does not: the run is refused, and says who has it",
              (again, holder, 0.3 <= took < 10),
              (None, f"process {os.getpid()}", True))
        lock.close()
    finally:
        ri.LOCK_WAIT_S = real


def case_command(tmp):
    print("\n9. THE COMMAND: THE PIN, THE START, run.json")
    check("the pin is the griffe and the Python of the data file",
          (ri.PINNED_GRIFFE, ri.PINNED_PYTHON), ("2.3.0", (3, 12)))
    pinned = [line.split("#")[0].strip()
              for line in (ROOT / "requirements.txt").read_text().splitlines()
              if line.split("#")[0].strip().lower().startswith("griffe")]
    check("requirements.txt pins that griffe, exactly",
          pinned, ["griffe==" + ri.PINNED_GRIFFE])
    said = [ri.unpinned("2.3.0", (3, 12)), ri.unpinned("2.5.0", (3, 12)),
            ri.unpinned("2.3.0", (3, 13)), ri.unpinned("2.2.0", (3, 11))]
    check("with that griffe and that Python a run may start from the "
          "data; another griffe, another Python, or both are named",
          [None if x is None else ("griffe is" in x, "Python is" in x)
           for x in said],
          [None, (True, False), (False, True), (True, True)])
    check("and the sentence says what is there and what it has to be",
          said[1:3],
          ["griffe is 2.5.0, and has to be 2.3.0 (pip install griffe==2.3.0)",
           "Python is 3.13, and has to be 3.12"])

    small = tmp / "small.sqlite"
    sha = data_file(small, [
        ("boto3", "1.0", "2026-09-01", "no_baseline"),
        ("boto3", "1.1", "2026-09-19", "analysed"),
        ("packaging", "5.0", "2026-08-30", "yanked"),
        ("typing-extensions", "4.0", "", "unknown"),
        ("not-on-the-list", "0.9", None, "unknown"),
        ("not-on-the-list", "1.0", "2026-12-01", "yanked")])
    read = ri.read_held(small)
    check("what a run reads of a data file: each package's releases, the "
          "newest dated day among the releases, and the file's sha256",
          (read["statuses"]["boto3"], sorted(read["statuses"]),
           read["as_of"], read["sha256"], read["path"]),
          ({"1.0": "no_baseline", "1.1": "analysed"},
           ["boto3", "not-on-the-list", "packaging", "typing-extensions"],
           "2026-12-01", sha, str(small)))
    not_one = tmp / "notes.sqlite"
    not_one.write_text("not a database\n")
    no_day = tmp / "no-day.sqlite"
    data_file(no_day, [("boto3", "1.0", "", "unknown")])
    refused = []
    for path in (tmp / "missing.sqlite", not_one, no_day):
        try:
            ri.read_held(path)
            refused.append(None)
        except ValueError as e:
            refused.append(str(e).replace(str(tmp) + "/", ""))
    check("a file that is not there, is not a data file, or holds no "
          "dated release is refused with a sentence",
          [r if r is None else r.split(" (")[0] for r in refused],
          ["missing.sqlite is not there",
           "notes.sqlite could not be read as a data file",
           "no-day.sqlite holds no release with a date"])

    real = (ri.WORKER, ri.unpinned)
    ri.WORKER = STAND_IN
    try:
        ri.unpinned = lambda: ("griffe is 2.5.0, and has to be 2.3.0 (pip "
                               "install griffe==2.3.0)")
        out = tmp / "unpinned"
        stops = [run_main(["--packages", "2", "--out", str(out)] + more)[0]
                 for more in (["--catchup", "--held", str(small)],
                              ["--new-only", "--held", str(small)])]
        plain, _ = run_main(["--packages", "1", "--out", str(tmp / "any")])
        check("with another griffe --catchup and --new-only are refused "
              "before anything is written, and a run without the dataset "
              "is not",
              ([s is not None and "griffe is 2.5.0" in s
                and "needs what the data was made with" in s for s in stops],
               out.exists(), plain, (tmp / "any" / "done.txt").exists()),
              ([True, True], False, None, True))

        ri.unpinned = lambda: None
        out = tmp / "wrong-start"
        stops = [run_main(["--packages", "2", "--out", str(out)] + more)[0]
                 for more in (["--catchup", "--new-only"],
                              ["--held", str(small)],
                              ["--catchup", "--held", str(tmp / "missing.sqlite")],
                              ["--new-only", "--held", str(not_one)])]
        check("both options, --held without one, a data file that is not "
              "there or is not one: refused, and nothing is written",
              ([s.split(":")[0] if s else s for s in stops], out.exists()),
              (["--catchup and --new-only are two ways to start",
                "--held names the data file for --catchup or --new-only",
                "--held", "--held"], False))

        out = tmp / "begun-catchup"
        stop, printed = run_main(["--packages", "3", "--catchup", "--held",
                                  str(small), "--out", str(out)])
        info = json.loads((out / "run.json").read_text())
        check("--catchup on three packages: run.json says how the run was "
              "started",
              (stop, info),
              (None, {"mode": "catchup", "held": "small.sqlite",
                      "held_sha256": sha, "as_of": "2026-12-01",
                      "packages": 3, "versions": 6,
                      "griffe": importlib.metadata.version("griffe"),
                      "python": ".".join(map(str, sys.version_info[:3])),
                      "reviewed": [], "taken_back": []}))
        log = given_log(out)
        check("each child was given its own package's releases, and the "
              "command says how many of the packages the file holds in a "
              "chain",
              ({n: log[n]["held"]["statuses"] for n in sorted(log)},
               "it holds 2 of these 3 packages" in printed,
               "analysed again" in printed),
              ({"boto3": {"1.0": "no_baseline", "1.1": "analysed"},
                "packaging": {"5.0": "yanked"},
                "typing-extensions": {"4.0": "unknown"}}, True, True))
        check("and it names the check that decides whether the run may be "
              "loaded",
              f"python scripts/check_run.py --out {out}" in printed, True)

        before = snapshot(out)
        stop, printed = run_main(["--packages", "3", "--catchup", "--held",
                                  str(small), "--out", str(out)])
        check("started the same way again: nothing to do, no file changed",
              (stop, "3 already done, 0 to go" in printed,
               snapshot(out) == before),
              (None, True, True))

        other = tmp / "other.sqlite"
        data_file(other, [("boto3", "1.0", "2026-09-01", "no_baseline")])
        tries = {
            "without": [],
            "new-only": ["--new-only", "--held", str(small)],
            "another file": ["--catchup", "--held", str(other)],
        }
        stops = {k: run_main(["--packages", "4", "--out", str(out)] + more)[0]
                 for k, more in tries.items()}
        check("carried on another way it is refused, each time with the "
              "reason, and no file changes: without the dataset, with the "
              "other option, from another data file",
              ({k: (s or "").split(": ", 1)[-1].split(".\n")[0]
                .replace(str(out), "OUT") for k, s in stops.items()},
               snapshot(out) == before),
              ({"without": "the run in OUT was begun with --catchup, and "
                           "this one is started without --catchup or "
                           "--new-only",
                "new-only": "the run in OUT was begun with --catchup, and "
                            "this one is started with --new-only",
                "another file": "the run in OUT was begun from another data "
                                f"file (sha256 {sha[:12]}, now "
                                + hashlib.sha256(other.read_bytes())
                                .hexdigest()[:12] + ")"}, True))

        real_list = ri.get_accepted_releases
        try:
            # boto3 1.1 is held as analysed. The other three lines are
            # for releases held without a verdict or not held at all.
            ri.get_accepted_releases = lambda: {
                ("boto3", "1.1"), ("boto3", "1.0"),
                ("typing-extensions", "4.0"), ("nowhere", "1.0")}
            listed = tmp / "begun-listed"
            start = ["--packages", "3", "--catchup", "--held", str(small),
                     "--out", str(listed)]
            stop, _ = run_main(start)
            log = given_log(listed)
            check("with lines on the reviewed list: run.json has the ones "
                  "a run reads, those for releases held with a verdict, "
                  "and each child is given its own package's",
                  (stop, json.loads((listed / "run.json").read_text())
                   ["reviewed"],
                   {n: log[n]["held"]["reviewed"] for n in sorted(log)}),
                  (None, ["boto3 1.1"],
                   {"boto3": ["1.1"], "packaging": [],
                    "typing-extensions": []}))
            before_listed = snapshot(listed)
            ri.get_accepted_releases = lambda: {("boto3", "1.1")}
            stop, printed = run_main(start)
            check("the list changed only in lines a run does not read: "
                  "the folder is carried on",
                  (stop, "3 already done, 0 to go" in printed), (None, True))
            ri.get_accepted_releases = lambda: set()
            stop, _ = run_main(["--packages", "4"] + start[2:])
            check("a line a run reads is taken off the list: the folder is "
                  "not carried on, the reason is given, and no file "
                  "changes",
                  ((stop or "").split(": ", 1)[-1].split(".\n")[0]
                   .replace(str(listed), "OUT"),
                   snapshot(listed) == before_listed),
                  ("the reviewed list (ml/ingest/accepted_releases.txt) "
                   "has changed since the run in OUT was begun (lines a "
                   "run reads: 1 then, 0 now)", True))

            def broken():
                raise ValueError("accepted_releases.txt, line 9: a package "
                                 "and a version are expected, and this is "
                                 "'x'")

            ri.get_accepted_releases = broken
            bad = tmp / "bad-list"
            stop, _ = run_main(["--packages", "2", "--catchup", "--held",
                                str(small), "--out", str(bad)])
            check("a list that cannot be read: --catchup is refused before "
                  "anything is written",
                  (stop, bad.exists()),
                  ("The reviewed list could not be read: "
                   "accepted_releases.txt, line 9: a package and a version "
                   "are expected, and this is 'x'", False))
            fine = tmp / "new-only-no-list"
            stop, _ = run_main(["--packages", "2", "--new-only", "--held",
                                str(small), "--out", str(fine)])
            check("--new-only does not read the list at all",
                  (stop, json.loads((fine / "run.json").read_text())
                   ["reviewed"]), (None, []))
        finally:
            ri.get_accepted_releases = real_list

        plain = tmp / "begun-plain"
        run_main(["--packages", "2", "--out", str(plain)])
        before_plain = snapshot(plain)
        stop, _ = run_main(["--packages", "3", "--catchup", "--held",
                            str(small), "--out", str(plain)])
        check("a folder begun without the dataset is not carried on with "
              "--catchup, and gets no run.json",
              ((stop or "").split(": ", 1)[-1].split(".\n")[0]
               .replace(str(plain), "OUT"),
               snapshot(plain) == before_plain, "run.json" in before_plain),
              ("the run in OUT was begun without --catchup or --new-only, "
               "and this one is started with --catchup", True, False))
        stop, printed = run_main(["--packages", "3", "--out", str(plain)])
        check("and is carried on as it was begun",
              (stop, "2 already done, 1 to go" in printed), (None, True))

        (out / "held_left.csv").write_text(
            "package,version,held_status,reason,detail\n"
            "boto3,1.1,analysed,download_failed,\n")
        stop, printed = run_main(["--packages", "3", "--restart", "--new-only",
                                  "--held", str(small), "--out", str(out)])
        check("--restart begins again, the other way: run.json says so, "
              "and the held_left.csv of the run before is gone",
              (stop, json.loads((out / "run.json").read_text())["mode"],
               (out / "held_left.csv").exists(),
               "Only the releases after the newest held one" in printed,
               "check_run.py" in printed),
              (None, "new_only", False, True, False))

        stop, _ = run_main(["--packages", "3", "--restart", "--out", str(out)])
        check("--restart without the dataset, in that folder: run.json is "
              "gone, so the folder can be carried on as it now was begun",
              (stop, (out / "run.json").exists(),
               run_main(["--packages", "3", "--out", str(out)])[0]),
              (None, False, None))

        real_platform, real_blocked = sys.platform, ri.XPROTECT_BLOCKED
        sys.platform, ri.XPROTECT_BLOCKED = "darwin", {"boto3"}
        try:
            out = tmp / "on-a-mac"
            stop, printed = run_main(["--packages", "3", "--catchup",
                                      "--held", str(small), "--out", str(out)])
        finally:
            sys.platform, ri.XPROTECT_BLOCKED = real_platform, real_blocked
        check("--catchup on a Mac: the package that is left out there is "
              "never started, and its held releases are written as left; "
              "the command counts them by reason",
              (stop, sorted(given_log(out)),
               [(r["package"], r["version"], r["held_status"], r["reason"])
                for r in table(out / "held_left.csv")],
               "2 held releases were not analysed again" in printed,
               "       2  skipped" in printed),
              (None, ["packaging", "typing-extensions"],
               [("boto3", "1.0", "no_baseline", "skipped"),
                ("boto3", "1.1", "analysed", "skipped")], True, True))

        out = tmp / "later-ones"
        stop, printed = run_main(["--packages", "3", "--new-only", "--held",
                                  str(small), "--out", str(out)])
        text = printed.split("under a lower version", 1)
        check("the command ends with the releases that came out later "
              "under a lower version, by package; packages.csv has them",
              (stop, text[0].splitlines()[-1] if len(text) == 2 else None,
               [line for line in printed.splitlines()
                if line.startswith("  boto3") or line.startswith(
                    "  packaging")],
               ri.not_picked_up(out / "packages.csv")),
              (None, "3 release(s) of 2 package(s) came out since the "
                     "dataset's last day ",
               ["  boto3: 1.0.1", "  packaging: 4.1 4.0.9"],
               {"boto3": ["1.0.1"], "packaging": ["4.1", "4.0.9"]}))
        bare = tmp / "bare.csv"
        bare.write_text("package,download_rank,github_repo\np,1,\n")
        check("a packages.csv that is not there, or was written before "
              "that column came, names none",
              (ri.not_picked_up(tmp / "no-such.csv"),
               ri.not_picked_up(bare)), ({}, {}))
        plain_out = tmp / "later-plain"
        stop, printed = run_main(["--packages", "3", "--out",
                                  str(plain_out)])
        check("a run without the dataset says nothing of the kind",
              (stop, "lower version" in printed), (None, False))
        columns = tmp / "older-packages"
        columns.mkdir()
        (columns / "packages.csv").write_text(
            "package,download_rank,github_repo\n")
        stop, _ = run_main(["--packages", "2", "--catchup", "--held",
                            str(small), "--out", str(columns)])
        check("a packages.csv with other columns is refused and kept",
              (stop is not None and "older version" in stop
               and "not_picked_up" in stop,
               (columns / "packages.csv").read_text()),
              (True, "package,download_rank,github_repo\n"))

        older = tmp / "older-left"
        older.mkdir()
        (older / "held_left.csv").write_text("package,version,reason\n")
        stop, _ = run_main(["--packages", "2", "--catchup", "--held",
                            str(small), "--out", str(older)])
        check("a held_left.csv with other columns is refused and kept",
              (stop is not None and "older version" in stop,
               (older / "held_left.csv").read_text()),
              (True, "package,version,reason\n"))

        out = tmp / "default-file"
        stop, printed = run_main(["--packages", "3", "--catchup", "--out",
                                  str(out)])
        info = json.loads((out / "run.json").read_text())
        con = sqlite3.connect(ri.BUNDLE.resolve().as_uri() + "?mode=ro",
                              uri=True)
        day = con.execute("SELECT max(substr(released_at, 1, 10)) "
                          "FROM release").fetchone()[0]
        con.close()
        check("without --held the run starts from the data file in the "
              "repository",
              (stop, info["held"], info["held_sha256"], info["as_of"]),
              (None, "breakrank.sqlite",
               hashlib.sha256(ri.BUNDLE.read_bytes()).hexdigest(), day))
    finally:
        ri.WORKER, ri.unpinned = real


def main() -> None:
    case_held()
    case_cannot_be_had()
    case_pre_releases()
    case_spelling()
    case_not_held()
    case_old_lister()
    case_one_package()
    case_windows()
    case_not_fetched()
    case_reviewed()
    case_unpack()
    with tempfile.TemporaryDirectory() as tmp_name:
        tmp = pathlib.Path(tmp_name).resolve()
        case_run(tmp)
        case_real_child(tmp)
        case_taken_back(tmp)
        case_lock(tmp)
        case_command(tmp)
    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {', '.join(failures)}")
        sys.exit(1)
    print("All checks passed. A held package gets its held chain and what "
          "came after it,\nand a release that cannot be had breaks the "
          "chain and is named.")


if __name__ == "__main__":
    main()
