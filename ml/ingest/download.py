"""
Step 2 — download and extract source distributions (sdists) from PyPI.

An "sdist" is the .tar.gz of a package's actual source code. That is what
griffe reads. What an sdist does not say is which of its folders is the
package: that is asked of the wheel, whose list of files is what pip
installs, and where the sdist does not have those files the wheel's own
are read (NOTES §45).

Try it on one package:

    python ml/ingest/download.py click
"""

import errno
import io
import pathlib
import re
import sys
import tarfile
import zipfile

import httpx
from packaging.tags import compatible_tags, cpython_tags
from packaging.utils import InvalidWheelFilename, parse_wheel_filename
from packaging.version import InvalidVersion, Version
from tenacity import (RetryError, retry, stop_after_attempt,
                      wait_exponential)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
def get_json(url: str) -> dict:
    """GET a JSON URL, retrying up to 3 times with increasing waits."""
    r = httpx.get(url, timeout=30, follow_redirects=True)
    r.raise_for_status()
    return r.json()


GITHUB = re.compile(
    r"https?://(?:www\.)?github\.com/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)",
    re.IGNORECASE,
)

# Keys most likely to hold the real source repo, best first. A project can
# list a dozen URLs and several may point at github — "Changelog" often
# points at a release page, "Funding" at a sponsor page.
REPO_KEYS = ("source", "source code", "repository", "code", "github",
             "homepage", "home")


def find_github_repo(info: dict) -> str | None:
    """Best-effort https://github.com/owner/repo from PyPI metadata.

    Nullable and never raises. This is the input to changelog and
    deprecation mining later — a signal griffe cannot give us, because
    "deprecated since 2.1" lives in prose, not in the API surface. But it
    is a nice-to-have, so it must never be able to fail an ingest.
    """
    urls = dict(info.get("project_urls") or {})
    if info.get("home_page"):
        urls.setdefault("home_page", info["home_page"])

    ordered = sorted(
        urls.items(),
        key=lambda kv: next((i for i, k in enumerate(REPO_KEYS)
                             if k in kv[0].lower().strip()), len(REPO_KEYS)),
    )
    for _, url in ordered:
        m = GITHUB.match(str(url or ""))
        if m:
            owner, repo = m.group(1), m.group(2)
            if repo.lower().endswith(".git"):
                repo = repo[:-4]
            # Skip github's own non-repo paths (/sponsors/x, /orgs/x).
            if owner.lower() in {"sponsors", "orgs", "users", "apps"}:
                continue
            return f"https://github.com/{owner}/{repo}"
    return None


# What pip takes on Linux, x86_64, with Python 3.12, best first. Written
# out and not asked of the machine a run is on: every machine then reads
# the same wheel of a release.
_LINUX = ([f"manylinux_2_{n}_x86_64" for n in range(40, 4, -1)]
          + ["manylinux2014_x86_64", "manylinux2010_x86_64",
             "manylinux1_x86_64", "linux_x86_64"])
_PIP_TAKES = {tag: i for i, tag in enumerate([
    *cpython_tags((3, 12), abis=["cp312"], platforms=_LINUX),
    *compatible_tags((3, 12), interpreter="cp312", platforms=_LINUX)])}


def choose_wheel(files: list[dict]) -> dict | None:
    """
    The wheel that says what a release installs, out of the release's
    files as PyPI lists them: {"url", "size", "filename"}, or None when
    it has none for Python 3.

    It is the one pip takes on Linux (x86_64) with Python 3.12. If pip
    would take none of them (an old release has wheels for older Pythons
    only, a package may be for another system), it is the one for the
    newest Python 3, Linux before any other system. The wheels of a
    release mostly differ in their compiled files, and only the Python
    files are read. But not always: multiprocess has other code for each
    Python, and its 0.70.12.1 has wheels for Python 2 alone. Those are
    left out: held against the release before, they showed 45 changes
    where there was none.
    """
    best, best_rank = None, None
    for f in files:
        if f["packagetype"] != "bdist_wheel" or f.get("yanked"):
            continue
        try:
            tags = parse_wheel_filename(f["filename"])[3]
        except InvalidWheelFilename:
            continue
        threes = [int(m.group(1) or 0) for t in tags
                  if (m := re.fullmatch(r"(?:py|cp|pp)3(\d*)", t.interpreter))]
        if not threes:
            continue
        takes = [_PIP_TAKES[t] for t in tags if t in _PIP_TAKES]
        rank = ((1, -min(takes)) if takes else
                (0, max(threes), any(t.platform in _LINUX for t in tags),
                 f["filename"]))
        if best is None or rank > best_rank:
            best, best_rank = f, rank
    return best and {k: best[k] for k in ("url", "size", "filename")}


def _collect(data: dict,
             allow_prerelease: bool) -> tuple[list[dict], list[dict]]:
    """(releases with a source distribution, releases skipped and why),
    out of PyPI's JSON for one package. The first oldest first."""
    # SKIPPED RELEASES ARE RECORDED, NOT DISCARDED. A release we chose
    # not to analyse is not the same thing as a release that does not
    # exist, and until 16 Sep the difference was unrecoverable — the
    # filter dropped them on the floor and the only way to find out
    # what had been skipped was to ask PyPI again from a separate
    # script (scripts/window_gaps.py). That script stays as an
    # independent audit; this makes the ingest able to answer for
    # itself, which is what analysis_status needs.
    found, skipped = [], []

    def skip(version, reason):
        skipped.append({"version": version, "status": reason})

    for version, files in data["releases"].items():
        try:
            v = Version(version)
        except InvalidVersion:
            skip(version, "unparseable_version")
            continue
        # DEV FIRST. `is_devrelease` implies `is_prerelease`, so
        # testing prerelease first files 1.2.3.dev4 as "pre_release" —
        # measured on requests, which reported its one dev build under
        # the wrong reason. Same trap as the fallback itself: one flag
        # covers two ideas.
        #
        # A dev build is never "what users upgraded to", even in the
        # fallback. 0.65b0 is OpenTelemetry's release; 1.2.3.dev4 is
        # nobody's.
        if v.is_devrelease:
            skip(version, "dev_release")
            continue
        if not allow_prerelease and v.is_prerelease:
            skip(version, "pre_release")
            continue

        sdist = next(
            (f for f in files
             if f["packagetype"] == "sdist" and not f.get("yanked")),
            None,
        )
        if not sdist:
            # Order matters: a release whose every file is yanked is
            # YANKED, not source-less. Both end up unanalysed, but only
            # one of them is a limitation of reading source.
            skip(version, "yanked" if files and
                 all(f.get("yanked") for f in files) else "no_source")
        if sdist:
            found.append({
                "version": version,
                "parsed": v,
                "url": sdist["url"],
                "uploaded": sdist["upload_time_iso_8601"],
                "is_prerelease": bool(v.is_prerelease),
                "wheel": choose_wheel(files),
            })
    found.sort(key=lambda r: r["parsed"])
    return found, skipped


def _stable_or_all(data: dict) -> tuple[list[dict], list[dict]]:
    """The releases this pipeline analyses, and the ones it skips: stable
    releases, or pre-releases too for a package that has fewer than two
    stable ones."""
    # STABLE FIRST, PRE-RELEASES ONLY IF THERE IS NOTHING ELSE.
    #
    # The plain filter is right almost everywhere: nobody upgrades to
    # 2.0.0rc1, so diffing it would describe a change no user ever
    # experienced. But `packaging` calls 0.65b0 a pre-release, and that
    # beta suffix IS OpenTelemetry's release — their instrumentation line
    # has shipped that way for years and never left beta.
    #
    # Measured 14 Sep: 9 of 13 TooFewReleases failures were
    # opentelemetry-*, every one of which publishes a real, non-yanked
    # sdist on every release. The pipeline threw all of them away and then
    # reported the package as having no releases.
    #
    # So: take stable releases when a package has enough of them, and fall
    # back to including pre-releases ONLY when it does not. A package with
    # real releases never sees its rc builds; a package that only ships
    # betas stops being invisible. `is_prerelease` rides along on every row
    # so the fallback is visible in the data rather than inferred from it.
    out, skipped = _collect(data, allow_prerelease=False)
    if len(out) < 2:
        widened, w_skipped = _collect(data, allow_prerelease=True)
        if len(widened) > len(out):
            out, skipped = widened, w_skipped
    return out, skipped


def list_releases_with_meta(
        package: str, last_n: int = 15,
) -> tuple[list[dict], dict, list[dict]]:
    """
    Releases plus the package-level metadata, from ONE PyPI request.

    The metadata half feeds the API side's `package` table. Split out rather than
    fetched separately because we already have the JSON in hand — a second
    request per package would be 400 extra round trips for a field that is
    sitting right there in the response.

    Returns (releases to analyse, package metadata, releases SKIPPED inside
    the same window with the reason each was skipped).
    """
    data = get_json(f"https://pypi.org/pypi/{package}/json")
    info = data.get("info") or {}
    meta = {"package": package, "github_repo": find_github_repo(info)}

    out, skipped = _stable_or_all(data)

    # Only releases inside the analysed window are reported as skipped.
    # Everything older is not "skipped", it is out of scope, and counting
    # it would make the number grow with a package's age rather than with
    # anything we did.
    kept = out[-last_n:]

    def parsed(s):
        try:
            return Version(s["version"])
        except InvalidVersion:
            return None

    if kept:
        lo, hi = kept[0]["parsed"], kept[-1]["parsed"]
        skipped = [s for s in skipped
                   if (v := parsed(s)) is not None and lo <= v <= hi]
    else:
        # NOTHING KEPT IS THE CASE no_source EXISTS FOR. torch, triton,
        # onnxruntime and playwright publish wheels only, so every release
        # is skipped and there is no window to bound them with — and
        # emptying the list here would silently drop the reason for the
        # packages the reason matters most for. Report the newest last_n
        # instead, so "we analysed nothing, and here is why" is recorded
        # rather than inferred from an absence.
        skipped = sorted((s for s in skipped if parsed(s) is not None),
                         key=parsed)[-last_n:]

    return kept, meta, skipped


def list_releases(package: str, last_n: int = 15) -> list[dict]:
    """
    The last N real releases of `package` that ship an sdist, oldest first.

    Skips dev releases and yanked files always. Skips pre-releases too —
    UNLESS the package has fewer than two stable ones, in which case they
    come back rather than the package vanishing. See the note above.
    """
    return list_releases_with_meta(package, last_n)[0]


# The statuses of a release that was part of a diffed chain when it was
# analysed: everything the dataset holds except `yanked` and `no_source`,
# which were never downloaded. `unknown` is in, as a release the files of
# its day could not establish (NOTES §33.5): it was in a chain too.
HELD_CHAIN = ("analysed", "analysed_clean", "analysis_failed", "no_baseline",
              "unknown")


def held_chain(held: dict[str, str]) -> list[str]:
    """The releases of one package that the dataset holds in a chain
    (HELD_CHAIN), in version order. `held` is {version: status}."""
    def parses(version: str) -> bool:
        try:
            Version(version)
        except InvalidVersion:
            return False
        return True

    return sorted((v for v, status in held.items()
                   if status in HELD_CHAIN and parses(v)), key=Version)


def _held_release(data: dict, version: str) -> tuple[dict | None, str]:
    """One release the dataset holds, as PyPI has it today: (the release
    as _collect gives one, "") or (None, why it cannot be had).

    not_listed  PyPI's JSON has no such version any more
    yanked      it is there, and its source distribution is yanked now
    no_sdist    it is there, with no source distribution at all

    The filter for pre-releases is not asked: a release that was analysed
    is analysed again, whatever a later look at the package's releases
    would make of it.
    """
    files = data["releases"].get(version)
    if files is None:
        # The same release under another spelling of its version (PyPI's
        # keys are the strings as they were published).
        try:
            want = Version(version)
        except InvalidVersion:
            return None, "not_listed"
        for other, found in data["releases"].items():
            try:
                same = Version(other) == want
            except InvalidVersion:
                continue
            if same:
                files = found
                break
        if files is None:
            return None, "not_listed"
    sdists = [f for f in files if f["packagetype"] == "sdist"]
    live = next((f for f in sdists if not f.get("yanked")), None)
    if live is None:
        return None, "yanked" if sdists else "no_sdist"
    parsed = Version(version)
    return {"version": version, "parsed": parsed, "url": live["url"],
            "uploaded": live["upload_time_iso_8601"],
            "is_prerelease": bool(parsed.is_prerelease),
            "wheel": choose_wheel(files)}, ""


class NotReached(Exception):
    """A file that did not come: PyPI or the network, after every try.
    It says nothing about the release, and the next run may well get it.
    A file that came and cannot be unpacked raises something else."""


def plan_releases(
        package: str, held: dict[str, str], as_of: str, last_n: int = 6,
        new_only: bool = False, data: dict | None = None,
) -> tuple[list[dict], dict, list[dict], list[dict]]:
    """
    The releases to analyse for a package of which the dataset already
    holds some (NOTES §44): the chain, oldest first.

    `held` is {version: status} for this package, from the published data
    file; `as_of` is the newest release date in that file (YYYY-MM-DD).

    A PACKAGE THE DATASET HOLDS. Its held releases that were in a chain
    (HELD_CHAIN), in version order, and after them every release with a
    higher version than the newest of those that the lister would take
    today. So every pair the dataset has is run again between the same
    two versions, and the new releases follow. With `new_only` the chain
    starts at the newest held release, which is then only the baseline
    for what came after it.

    A held release that cannot be had today is still in the chain, with
    url None, so that the chain BREAKS there: the release after it is
    not compared with the one before it, a pair that never existed. It
    is also returned in `left` with the reason (see _held_release).

    "Newer" is by version, not by date. A release published later under
    a lower version than the newest held one (a fix for an older line) is
    not picked up: between two held releases it would change which
    version the later one is compared with. It is named instead, in the
    metadata: `not_picked_up`, the versions the lister would take that
    came out on `as_of` or later, are lower than the newest of the
    chain's start, and are not in the dataset. On that day too, because
    the dataset's last day is the day of its newest release and may not
    have been over: named twice is better than never.

    A PACKAGE THE DATASET DOES NOT HOLD (none of its releases in a
    chain): the last `last_n` releases that were there on `as_of`, the
    window an ingest of that day would have taken, and every release with
    a higher version. If nothing was there on that day, the last `last_n`.

    Returns (chain, package metadata, releases skipped inside the chain's
    span and why, held releases that cannot be had). Each release of the
    chain carries `held`: its status in the dataset, "" for a new one.
    `data` is PyPI's JSON for the package, for a test; without it, it is
    fetched (one request).
    """
    if data is None:
        data = get_json(f"https://pypi.org/pypi/{package}/json")
    info = data.get("info") or {}
    meta = {"package": package, "github_repo": find_github_repo(info)}
    base, base_skipped = _stable_or_all(data)

    def parsed(version):
        try:
            return Version(version)
        except InvalidVersion:
            return None

    known = {parsed(version) for version in held}
    in_chain = held_chain(held)
    left: list[dict] = []
    if in_chain:
        entries = []
        # With new_only the older held releases are not looked at at all:
        # one that is gone from PyPI is no news every night.
        for version in (in_chain[-1:] if new_only else in_chain):
            entry, why = _held_release(data, version)
            if entry is None:
                left.append({"version": version, "held": held[version],
                             "reason": why})
                v = Version(version)
                entry = {"version": version, "parsed": v, "url": None,
                         "uploaded": "", "is_prerelease": bool(v.is_prerelease)}
            entries.append(entry)
        newest = entries[-1]["parsed"]
        chain = entries + [r for r in base if r["parsed"] > newest]
        later = [r for r in base if r["uploaded"][:10] >= as_of
                 and r["parsed"] < newest and r["parsed"] not in known]
    else:
        old = [r for r in base if r["uploaded"][:10] <= as_of]
        window = old[-last_n:]
        chain = (window + [r for r in base
                           if r["parsed"] > window[-1]["parsed"]]
                 if window else base[-last_n:])
        later = [r for r in base if window and r["uploaded"][:10] > as_of
                 and r["parsed"] < window[-1]["parsed"]]
    meta["not_picked_up"] = [r["version"] for r in later]
    chain = [dict(r, held=held.get(r["version"], "")) for r in chain]

    # Skipped releases, as list_releases_with_meta reports them: only
    # inside the span that is analysed. A release of the chain is never
    # among them, whatever the lister makes of it today, and however
    # PyPI spells its version: the versions are compared, not their
    # strings. A held release that cannot be had is in the chain too.
    if chain:
        lo, hi = chain[0]["parsed"], chain[-1]["parsed"]
        mine = {r["parsed"] for r in chain}
        skipped = [s for s in base_skipped
                   if (v := parsed(s["version"])) is not None
                   and lo <= v <= hi and v not in mine]
    else:
        skipped = sorted((s for s in base_skipped
                          if parsed(s["version"]) is not None),
                         key=lambda s: parsed(s["version"]))[-last_n:]
    return chain, meta, skipped, left


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
def _fetch_bytes(url: str) -> bytes:
    """Download one file, retrying on transient network failures.

    This retry is not optional politeness — it changes your data. A 50-package
    run dropped `packaging 25.0` to a one-off connection error, which silently
    removed the whole 25.0 -> 26.0 version pair and two real rows from the
    dataset. Two runs of identical code produced different CSVs. The analysis
    is deterministic; the network is not, and without a retry that noise ends
    up in your training data.
    """
    r = httpx.get(url, timeout=120, follow_redirects=True)
    r.raise_for_status()
    return r.content


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
def _fetch_range(url: str, first: int, last: int) -> bytes:
    """The bytes `first` to `last` of one file, both counted in, retrying
    as above."""
    r = httpx.get(url, timeout=120, follow_redirects=True,
                  headers={"Range": f"bytes={first}-{last}"})
    r.raise_for_status()
    # 206 is the part that was asked for; a server that knows no ranges
    # answers 200 and sends the whole file.
    return r.content if r.status_code == 206 else r.content[first:last + 1]


def _come(fetch, *args) -> bytes:
    """What `fetch` brings, or NotReached when it was tried in vain."""
    try:
        return fetch(*args)
    except RetryError as e:
        why = e.last_attempt.exception()
        raise NotReached(f"{type(why).__name__}: {why}") from e


class RemoteFile(io.RawIOBase):
    """
    A file on PyPI's server, read where it lies: only the pieces that are
    asked for are fetched, each once.

    A wheel is a zip, and a zip has its list of files at its end. So what
    a wheel of 20 MB installs is known after one or two pieces, and its
    Python files can be read without its compiled ones.
    """

    PIECE = 1 << 17

    def __init__(self, url: str, size: int):
        self.url, self.size, self.at = url, size, 0
        self.pieces: dict[int, bytes] = {}

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.at

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        at = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self.at,
                       io.SEEK_END: self.size}[whence]
        if at < 0:
            raise OSError(errno.EINVAL, "a place before the file's start")
        self.at = at
        return at

    def read(self, n: int = -1) -> bytes:
        end = self.size if n is None or n < 0 else min(self.at + n, self.size)
        if end <= self.at:
            return b""
        numbers = range(self.at // self.PIECE, (end - 1) // self.PIECE + 1)
        lacking = [i for i in numbers if i not in self.pieces]
        if lacking:
            first = lacking[0] * self.PIECE
            last = min((lacking[-1] + 1) * self.PIECE, self.size) - 1
            got = _come(_fetch_range, self.url, first, last)
            for i in range(lacking[0], lacking[-1] + 1):
                self.pieces[i] = got[i * self.PIECE - first:][:self.PIECE]
        start = numbers[0] * self.PIECE
        out = b"".join(self.pieces[i] for i in numbers)[self.at - start:
                                                        end - start]
        self.at += len(out)
        return out


def open_wheel(wheel: dict) -> zipfile.ZipFile:
    """A wheel (as choose_wheel gives it), opened on PyPI's server.
    Raises NotReached when a piece did not come."""
    return zipfile.ZipFile(RemoteFile(wheel["url"], wheel["size"]))


# What a wheel keeps apart and pip puts beside everything else.
_PUT_BESIDE = re.compile(r"[^/]+\.data/(?:purelib|platlib)/(.+)")


def installed_files(names) -> dict[str, str]:
    """
    {the place below site-packages: the name in the wheel}, for the
    Python and stub files a wheel installs where they can be imported.
    `names` are the wheel's own names.
    """
    out = {}
    for name in names:
        beside = _PUT_BESIDE.fullmatch(name)
        place = beside.group(1) if beside else name
        folders = place.split("/")
        if (place.endswith((".py", ".pyi")) and ".." not in folders
                and not folders[0].endswith((".dist-info", ".data"))):
            out[place] = name
    return out


def download_and_extract(url: str, dest: pathlib.Path) -> pathlib.Path | None:
    """
    Download an sdist, extract it into `dest`, and return the folder that
    Python would import the package FROM (not the package folder itself).

    Returns None if the layout can't be worked out — log it and move on.
    Raises NotReached when the file did not come.
    """
    dest = pathlib.Path(dest)
    dest.mkdir(parents=True, exist_ok=True)

    blob = io.BytesIO(_come(_fetch_bytes, url))

    if url.endswith(".zip"):
        with zipfile.ZipFile(blob) as zf:
            zf.extractall(dest)
    else:
        # filter="data" refuses tar entries that would write outside dest.
        # Needs Python 3.11.4+ — another reason for the version check.
        with tarfile.open(fileobj=blob, mode="r:*") as tar:
            tar.extractall(dest, filter="data")

    # By name: with more than one folder the first is the same on every
    # disk, not whichever the disk lists first.
    roots = sorted(p for p in dest.iterdir() if p.is_dir())
    if not roots:
        return None
    root = roots[0]  # sdists unpack into a single folder like click-8.2.0/

    # Three layouts in the wild, and you have to check for all of them:
    #   click-8.2.0/src/click/__init__.py   ->  search path is .../src
    #   PyYAML-6.0.2/lib/yaml/__init__.py   ->  search path is .../lib
    #   six-1.16.0/six.py                   ->  search path is the root itself
    #
    # "Non-empty" is not the test — "contains Python" is. matplotlib ships
    # BOTH: src/ holds its C++ extension sources (_backend_agg.cpp, _path.h,
    # _macosx.m — not one .py file) and lib/ holds the actual library. The
    # old check took src/ because it existed and had files in it, found no
    # Python, and logged matplotlib as "compiled-only or not a Python
    # package". A top-30 package, silently dropped from the dataset by a
    # directory name.
    #
    # WHATEVER THE FOLDER'S CAPITALS. fonttools ships Lib/fontTools. The
    # first machine's disk does not tell Lib from lib, so there `root /
    # "lib"` was that folder and the rows read fontTools.ttLib...; on a
    # disk that does tell them apart it was not there, the root was
    # taken, and the same release gave Lib.fontTools.ttLib..., a name
    # nobody can import (NOTES §44). The folder is looked for by its
    # name in small letters, and the path returned is the folder as it
    # is spelled; of two that differ only in capitals, which only such a
    # disk can hold, the first by name.
    inside = sorted(p for p in root.iterdir() if p.is_dir())
    for nested in ("src", "lib"):
        for candidate in inside:
            if (candidate.name.lower() == nested
                    and any(candidate.rglob("*.py"))):
                return candidate
    return root


if __name__ == "__main__":
    package = sys.argv[1] if len(sys.argv) > 1 else "click"

    releases = list_releases(package, last_n=10)
    print(f"\nLast {len(releases)} sdist releases of '{package}':\n")
    for r in releases:
        print(f"  {r['version']:<12} uploaded {r['uploaded'][:10]}")

    newest = releases[-1]
    print(f"\nDownloading {package} {newest['version']} ...")
    path = download_and_extract(newest["url"], pathlib.Path(f"data/sdists/{package}/{newest['version']}"))
    print(f"Extracted. Import search path: {path}")
    print(f"Python files found: {len(list(path.rglob('*.py')))}")
