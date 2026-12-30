"""
The newest data file, from BreakRank's releases on GitHub (NOTES §47).

    breakrank-fix --update                 into the user's cache folder,
                                           where the tool finds it from
                                           then on (bundle.fetched_path)
    python -m fixer.update held.sqlite     into that file: what a run of
                                           the pipeline starts from

This is the one part of the tool that uses the network, and only when it
is asked to. Nothing is sent but the two requests themselves:

  latest.json                        which data file is the newest, how
                                     long it is, and its sha256
  breakrank-<day>T<time>Z.sqlite.gz  that file, packed

scripts/next_bundle.py makes both. The new file is put in place whole,
and only when it is, byte for byte, the one latest.json names and this
version of the tool can read it. When anything goes wrong the file that
was there stays, and UpdateError says what it was.

The standard library is enough here too.
"""

from __future__ import annotations

import gzip
import hashlib
import http.client
import json
import os
import pathlib
import re
import sqlite3
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zlib

from fixer import __version__
from fixer.bundle import (DEFAULT_PATH, SCHEMA_VERSION, Bundle, BundleError,
                          fetched_path)

URL = ("https://github.com/breakrank-dev/BreakRank/releases/download/data/"
       "latest.json")
URL_VAR = "BREAKRANK_DATA_URL"      # another place to ask

# What latest.json says, and of which type each is.
SAID = {"schema_version": str, "built_at": str, "file": str, "bytes": int,
        "sha256": str, "data_bytes": int, "data_sha256": str}
_FILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.sqlite\.gz\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")

MOST = 1 << 30          # bytes; a data file has about 30 million
PIECE = 1 << 20
TIMEOUT = 60            # seconds without a byte
WAITS = (2, 5)          # seconds before the second and the third try


class UpdateError(Exception):
    """The newest data could not be fetched. What was there is still."""


def _open(url: str):
    """The answer to one request, tried three times. A 404 is an answer."""
    request = urllib.request.Request(
        url, headers={"User-Agent": f"breakrank-fix/{__version__}"})
    for wait in (*WAITS, None):
        try:
            return urllib.request.urlopen(request, timeout=TIMEOUT)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise UpdateError(f"there is no data file at {url}") from None
            why = f"{e.code} {e.reason}"
        except (OSError, http.client.HTTPException) as e:
            why = str(getattr(e, "reason", None) or e or type(e).__name__)
        if wait is None:
            raise UpdateError(f"{url} could not be fetched: {why}")
        time.sleep(wait)


def newest(url: str) -> dict:
    """What latest.json says, once it has everything it should."""
    try:
        with _open(url) as answer:
            said = json.loads(answer.read(PIECE))
    except (ValueError, OSError, http.client.HTTPException) as e:
        raise UpdateError(f"{url} cannot be read: {e}") from None
    if not isinstance(said, dict) or any(
            type(said.get(k)) is not kind for k, kind in SAID.items()):
        raise UpdateError(f"{url} does not name a data file")
    if said["schema_version"] != SCHEMA_VERSION:
        raise UpdateError(
            f"the newest data has schema {said['schema_version']!r}, and "
            f"breakrank-fix {__version__} reads schema {SCHEMA_VERSION}: a "
            "newer version of the tool is needed for it")
    if not (_FILE.match(said["file"]) and _DIGEST.match(said["sha256"])
            and _DIGEST.match(said["data_sha256"])
            and 0 < said["bytes"] <= MOST and 0 < said["data_bytes"] <= MOST):
        raise UpdateError(f"{url} does not name a data file")
    return said


def _copy(source, target, size: int, digest: str, what: str) -> None:
    """The bytes with this sha256 from one open file to another; no more
    than `size` of them are taken."""
    had, sha = 0, hashlib.sha256()
    while True:
        piece = source.read(PIECE)
        if not piece:
            break
        had += len(piece)
        if had > size:
            break
        sha.update(piece)
        target.write(piece)
    if sha.hexdigest() != digest:
        raise UpdateError(f"{what} is not the file that latest.json names: "
                          "it was cut off or changed on the way")


def _sha256(path: pathlib.Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as f:
        while piece := f.read(PIECE):
            sha.update(piece)
    return sha.hexdigest()


def fetch(target: pathlib.Path, said: dict, url: str) -> None:
    """Put the data file `said` names at `target`, or leave `target` as it
    is and raise UpdateError."""
    target.parent.mkdir(parents=True, exist_ok=True)
    parts = []
    try:
        for end in (".gz.part", ".part"):
            handle, name = tempfile.mkstemp(dir=target.parent, suffix=end,
                                            prefix=target.name + ".")
            os.close(handle)
            parts.append(pathlib.Path(name))
        packed, data = parts
        place = url.rsplit("/", 1)[0] + "/" + said["file"]
        try:
            with _open(place) as answer, packed.open("wb") as f:
                _copy(answer, f, said["bytes"], said["sha256"], place)
            with gzip.open(packed) as answer, data.open("wb") as f:
                _copy(answer, f, said["data_bytes"], said["data_sha256"],
                      f"what is packed in {said['file']}")
        except (OSError, EOFError, zlib.error,
                http.client.HTTPException) as e:
            raise UpdateError(f"{place} could not be fetched: "
                              f"{str(e) or type(e).__name__}") from None
        try:
            with Bundle(data) as b:
                b.counts()
        except (BundleError, sqlite3.Error) as e:
            raise UpdateError(f"{said['file']} cannot be read: {e}") from None
        # mkstemp makes a file only its owner can read.
        os.chmod(data, 0o644)
        os.replace(data, target)
    finally:
        for part in parts:
            part.unlink(missing_ok=True)


def update(target: pathlib.Path | None = None, url: str | None = None) -> str:
    """Fetch the newest data file to `target`, or for the tool itself.
    Returned: one line on what is in use now. Raises UpdateError."""
    url = url or os.environ.get(URL_VAR) or URL
    said = newest(url)
    where = fetched_path() if target is None else pathlib.Path(target)
    for path in (where,) if target is not None else (where, DEFAULT_PATH):
        if path.is_file() and _sha256(path) == said["data_sha256"]:
            return (f"nothing newer: {path} is the data built "
                    f"{said['built_at']}, the newest there is")
    fetch(where, said, url)
    with Bundle(where) as b:
        n = b.counts()
    return (f"data built {said['built_at']}: {n['packages']:,} packages, "
            f"{n['releases']:,} releases, {n['changes']:,} changes, in "
            f"{where}")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0].startswith("-"):
        print("python -m fixer.update FILE: fetch the newest data file to "
              "FILE", file=sys.stderr)
        return 2
    try:
        print(update(pathlib.Path(args[0])))
    except (UpdateError, OSError) as e:
        print(e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
