"""
Step 1 — get the list of the most-downloaded Python packages.

This is the top of the whole pipeline. Everything else works on the packages
this file hands back:

  * the top ~300 become "Track A" — we download every version and diff them
  * the top ~1,500 become "Track B" — we scan their source to see which
    symbols the ecosystem actually uses

Run it on its own to see the top 20:

    python ml/ingest/packages.py
"""

import json
import pathlib

import httpx

# The dataset is a monthly dump of PyPI download counts, published by hugovk.
# Two URLs for the same file. The first is the official home; the second is the
# raw file in the GitHub repo behind it. Some networks block one but not the
# other, so we try them in order.
TOP_URLS = [
    "https://hugovk.dev/top-pypi-packages/top-pypi-packages.min.json",
    "https://raw.githubusercontent.com/hugovk/top-pypi-packages/main/top-pypi-packages.min.json",
]

# Where we keep a local copy, so you are not re-downloading 5 MB every run.
CACHE = pathlib.Path("data/top-pypi-packages.json")


def _fetch_raw(use_cache: bool = True) -> dict:
    """Download the raw JSON (or read the cached copy)."""
    if use_cache and CACHE.exists():
        return json.loads(CACHE.read_text())

    last_error = None
    for url in TOP_URLS:
        try:
            r = httpx.get(url, timeout=60, follow_redirects=True)
            r.raise_for_status()
            data = r.json()
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps(data))
            print(f"downloaded from {url}")
            return data
        except Exception as e:  # network error, 403, DNS failure...
            print(f"could not fetch {url}: {type(e).__name__}: {e}")
            last_error = e

    raise RuntimeError(
        "Could not download the package list from any URL. "
        "Check your internet connection, or try a phone hotspot."
    ) from last_error


def get_top_packages(limit: int = 2000, use_cache: bool = True) -> list[dict]:
    """
    Return the `limit` most-downloaded PyPI packages, rank 1 first.

    Each item looks like:
        {"name": "boto3", "downloads": 3206668324, "rank": 1}
    """
    data = _fetch_raw(use_cache=use_cache)

    # RULE FROM THE BOOK: always print the first item of any JSON you fetch
    # before writing code against it. Field names change without warning.
    # Verified 1 September 2026: rows are {"download_count": int, "project": str}
    rows = data["rows"]

    return [
        {"name": r["project"], "downloads": r["download_count"], "rank": i + 1}
        for i, r in enumerate(rows[:limit])
    ]


def top_list_date() -> str:
    """The day the list get_top_packages() gives was made, as the list
    itself says it, or "" when it does not. The list changes every month,
    and which one a scan was made from is a part of its result."""
    return str(_fetch_raw().get("last_update") or "")[:10]


# The list the ingest runs on. Its own first lines say where it comes from.
FIXED_LIST = pathlib.Path(__file__).with_name("top_packages.txt")


def get_fixed_packages(limit: int | None = None) -> list[dict]:
    """
    Return the first `limit` packages of the list kept in the repository,
    rank 1 first, or all of them when no limit is given.

    Each item looks like:
        {"name": "boto3", "rank": 1}

    The ingest (run_ingest.py) uses this list and not get_top_packages().
    The live list changes every month, so two runs a month apart would
    work on different packages and give one package two different ranks.
    The usage scan keeps get_top_packages(), which reads the copy in
    data/ when there is one and the live list only when there is none.
    """
    lines = FIXED_LIST.read_text(encoding="utf-8").splitlines()
    names = [line.strip() for line in lines]
    names = [n for n in names if n and not n.startswith("#")]
    if limit is not None and not 1 <= limit <= len(names):
        raise ValueError(f"the fixed list holds {len(names)} packages; "
                         f"{limit} were asked for")
    return [{"name": n, "rank": i + 1} for i, n in enumerate(names[:limit])]


# The releases looked at by hand. The file's own first lines say what
# for.
ACCEPTED_LIST = pathlib.Path(__file__).with_name("accepted_releases.txt")


def get_accepted_releases(path: pathlib.Path | None = None
                          ) -> set[tuple[str, str]]:
    """
    The (package, version) pairs of the reviewed list kept in the
    repository (NOTES §44): the releases for which a run's finding is
    taken although the dataset holds them without a verdict.

    A line that is not a package and a version is an error, with the
    line's number: a list that is half read would let a release through
    or hold one back, and nobody would see which.
    """
    path = ACCEPTED_LIST if path is None else pathlib.Path(path)
    found = set()
    for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"{path.name}, line {number}: a package and a "
                             f"version are expected, and this is {line!r}")
        found.add((parts[0], parts[1]))
    return found


# The held verdicts both sides have taken back. The file's own first
# lines say what for.
TAKEN_BACK_LIST = pathlib.Path(__file__).with_name("taken_back.txt")

# What a release can be held as in place of the verdict it lost.
HELD_AS = ("unknown", "analysis_failed")


def get_taken_back(sha256: str, path: pathlib.Path | None = None
                   ) -> dict[tuple[str, str], str]:
    """
    {(package, version): what it is held as now}: the held releases whose
    verdict is taken back (NOTES §45), for the data file with this
    sha256. For any other data file the list says nothing, and this is
    {}: its lines take back what one file holds, and the file built
    after the next load holds something else.

    A line that is not as the file's first lines say is an error, with
    its number, as in the reviewed list.
    """
    path = TAKEN_BACK_LIST if path is None else pathlib.Path(path)
    data_file, found = None, {}
    for number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1):
        parts = line.split()
        if not parts or parts[0].startswith("#"):
            continue
        if data_file is None and len(parts) == 2 and parts[0] == "data-file":
            data_file = parts[1]
        elif (data_file is None or len(parts) != 3 or parts[2] not in HELD_AS
                or tuple(parts[:2]) in found):
            raise ValueError(
                f"{path.name}, line {number}: a package, a version and one "
                f"of {', '.join(HELD_AS)} are expected, each release once, "
                "below the line data-file and the file's sha256, and this "
                f"is {line.strip()!r}")
        else:
            found[(parts[0], parts[1])] = parts[2]
    return found if data_file == sha256 else {}


if __name__ == "__main__":
    packages = get_top_packages(2000)

    print(f"\nGot {len(packages)} packages. Top 20:\n")
    print(f"{'rank':>5}  {'package':<28} downloads")
    print("-" * 52)
    for p in packages[:20]:
        print(f"{p['rank']:>5}  {p['name']:<28} {p['downloads']:,}")

    print(f"\nTrack A (diff every version):  top 300, ending at "
          f"'{packages[299]['name']}'")
    print(f"Track B (scan for usage):      top 1500, ending at "
          f"'{packages[1499]['name']}'")
