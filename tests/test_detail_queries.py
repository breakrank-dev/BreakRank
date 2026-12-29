"""Both endpoints fetch only the detail a sentence needs (decision 29).

Everything here needs a real Postgres, because what is under test is SQL:
jsonb_build_object, jsonb_strip_nulls, left(), and the join that brings
detail back for the rows that survived the limit. None of it has a local
equivalent, so CI is the only place these run.

These tests write rows, which is why the first thing in the file is a check
on the database host. On a laptop whose DATABASE_URL points at the live
database they skip; they never insert.
"""

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from api.db import engine
from api.main import app
from api.services.explanation import MAX_VALUE, render

client = TestClient(app)

# The only hosts these tests may write to: a developer's own Postgres, and
# the throwaway service CI starts (decision 24), which is reached on
# localhost:5432. Anything else is taken to be the live database.
DISPOSABLE_HOSTS = frozenset({"localhost", "127.0.0.1"})


def _host_is_disposable() -> bool:
    return (engine.url.host or "") in DISPOSABLE_HOSTS


# Evaluated before any fixture is set up, so a skipped run opens no
# connection and writes nothing. The reason deliberately does not name the
# host it found.
pytestmark = pytest.mark.skipif(
    not _host_is_disposable(),
    reason="this module inserts rows; it runs only against a local or CI database",
)

# A value longer than anything a sentence shows, and longer than the 201
# characters the queries fetch. Values this long are real: seven changed
# values of ghapi in the December trial run passed a million characters.
LONG = 1_000_000


@pytest.fixture(scope="module", autouse=True)
def _run_lifespan():
    # As in test_breakages.py: without this config.MODEL_VERSION stays None
    # for the whole run and the queries are executed with a different
    # model_version bind than production uses.
    with TestClient(app):
        yield


class _Rows:
    """The rows one test owns, inserted in the order they are asked for.

    A breakage gets its id when it is added, so call order is id order.
    The newest-copy test needs that: it adds the newer release's row first
    so the older release's row carries the higher id.
    """

    def __init__(self, package_name: str):
        self.name = package_name
        self._package_id = None
        self._release_ids: dict[str, int] = {}

    def add(self, version, symbol, kind, sub_target="", detail=None) -> int:
        """Insert one breakage, creating the package and release if needed."""
        # Checked again here, at the line that writes, and not only at the
        # module-level skip: this is the assertion a future refactor of the
        # skip has to get past.
        assert _host_is_disposable(), "refusing to write to a live database"

        with engine.begin() as conn:
            if self._package_id is None:
                self._package_id = conn.execute(
                    text("INSERT INTO package (name) VALUES (:n) RETURNING id"),
                    {"n": self.name},
                ).scalar()

            if version not in self._release_ids:
                self._release_ids[version] = conn.execute(
                    text("""
                        INSERT INTO release (package_id, version, analysis_status)
                        VALUES (:p, :v, 'analysed')
                        RETURNING id
                    """),
                    {"p": self._package_id, "v": version},
                ).scalar()

            return conn.execute(
                text("""
                    INSERT INTO breakage
                        (release_id, symbol_path, kind, sub_target, detail)
                    VALUES (:r, :s, :k, :sub, CAST(:d AS JSONB))
                    RETURNING id
                """),
                {
                    "r": self._release_ids[version],
                    "s": symbol,
                    "k": kind,
                    "sub": sub_target,
                    "d": json.dumps(detail if detail is not None else {}),
                },
            ).scalar()


@pytest.fixture
def rows(request):
    """Rows this test owns, deleted again when it ends.

    The package name is built from the test's own name, so no two tests can
    see each other's rows, and the delete removes that one package. release,
    breakage and prediction go with it through ON DELETE CASCADE. No
    usage_index row is written, so nothing outside this package is touched —
    usage_index is keyed on symbol alone and is shared.
    """
    name = "breakrank-detail-" + request.node.name.replace("_", "-")
    try:
        yield _Rows(name)
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM package WHERE name = :n"), {"n": name})


def from_release(name, version, **params):
    """The breakages the release endpoint returns."""
    response = client.get(
        f"/packages/{name}/releases/{version}/breakages", params=params
    )
    assert response.status_code == 200, response.text
    return response.json()["breakages"]


def analyzed(name, **body):
    """The one package result POST /analyze returns for this package.

    Pinned at 0.0.1, which is older than every version these tests insert,
    so every release of the package is in range.
    """
    response = client.post(
        "/analyze", json={"requirements": f"{name}==0.0.1", **body}
    )
    assert response.status_code == 200, response.text
    packages = response.json()["packages"]
    return next(p for p in packages if p["package"] == name)


def from_analyze(name, version, **body):
    """The breakages POST /analyze returns for one release."""
    releases = analyzed(name, **body)["releases"]
    return next(r for r in releases if r["version"] == version)["breakages"]


def test_a_long_value_gives_the_sentence_the_whole_value_gives(rows):
    """The point of the whole change.

    griffe_message is the million characters that made the column too big to
    select, and no sentence has ever read it. old_value is read, and the 201
    characters fetched for it have to produce the sentence shorten() gives
    for the stored million.
    """
    stored = {
        "old_value": "y" * LONG,
        "new_value": "z" * LONG,
        "griffe_message": "g" * LONG,
    }
    rows.add("1.0.0", "pkg.f", "PARAMETER_CHANGED_DEFAULT", "verify", stored)

    expected = render("PARAMETER_CHANGED_DEFAULT", "pkg.f", 0, stored, "verify")
    # Guard: expected must be the shortened sentence. If shorten() ever
    # stopped cutting, the comparisons below would hold for the wrong reason.
    assert expected.endswith(" to " + "z" * (MAX_VALUE - 1) + "….")
    assert len(expected) < 500

    [one] = from_release(rows.name, "1.0.0")
    [other] = from_analyze(rows.name, "1.0.0")
    assert one["explanation"] == expected
    assert other["explanation"] == expected


def test_two_hundred_characters_is_not_cut_and_two_hundred_and_one_is(rows):
    """The boundary VALUE_CHARS exists for.

    Fetching MAX_VALUE characters instead of MAX_VALUE + 1 would show the
    over-limit value whole and uncut, because shorten() would see exactly
    200 characters and leave them alone.
    """
    at_limit = "a" * MAX_VALUE
    over_limit = "b" * (MAX_VALUE + 1)
    rows.add("1.0.0", "pkg.f", "PARAMETER_CHANGED_DEFAULT", "at_limit",
             {"old_value": at_limit, "new_value": "None"})
    rows.add("1.0.0", "pkg.f", "PARAMETER_CHANGED_DEFAULT", "over_limit",
             {"old_value": over_limit, "new_value": "None"})

    for breakages in (from_release(rows.name, "1.0.0"),
                      from_analyze(rows.name, "1.0.0")):
        sentences = {b["sub_target"]: b["explanation"] for b in breakages}
        assert sentences["at_limit"] == (
            f"The default for at_limit in pkg.f changed from {at_limit} to None."
        )
        assert sentences["over_limit"] == (
            "The default for over_limit in pkg.f changed from "
            + "b" * (MAX_VALUE - 1) + "… to None."
        )


def test_a_changed_kind_pair_reaches_the_sentence(rows):
    """old_kind and new_kind survive the trip through jsonb_build_object,
    and a row carrying neither still keeps the sentence it had before those
    keys existed rather than falling to the generic one."""
    rows.add("1.0.0", "pkg.Client.request", "PARAMETER_CHANGED_KIND", "timeout",
             {"old_kind": "positional or keyword", "new_kind": "keyword-only",
              "griffe_message": "g" * LONG})
    rows.add("1.0.0", "pkg.Client.send", "PARAMETER_CHANGED_KIND", "retries",
             {"griffe_message": "g" * LONG})

    for breakages in (from_release(rows.name, "1.0.0"),
                      from_analyze(rows.name, "1.0.0")):
        sentences = {b["symbol"]: b["explanation"] for b in breakages}
        assert sentences["pkg.Client.request"] == (
            "The timeout parameter of pkg.Client.request must now be passed by name."
        )
        assert sentences["pkg.Client.send"] == (
            "The retries parameter of pkg.Client.send changed kind."
        )


def test_an_empty_detail_works_in_both(rows):
    """A row with no detail at all. jsonb_strip_nulls leaves {} behind, and
    both endpoints have to read that the same way."""
    rows.add("1.0.0", "pkg.gone", "OBJECT_REMOVED", "", {})

    expected = "pkg.gone was removed."
    [one] = from_release(rows.name, "1.0.0")
    [other] = from_analyze(rows.name, "1.0.0")
    assert one["explanation"] == expected
    assert other["explanation"] == expected


def test_the_newest_release_copy_decides_the_detail(rows):
    """Decision 11, now that /analyze joins detail back by id.

    The newer release's row is added first, so the older release's row
    carries the higher id. A join-back that reached for the greatest id, or
    for whichever row the join met first, would read "old-copy" here.
    """
    newer = rows.add("2.0.0", "pkg.f", "PARAMETER_CHANGED_DEFAULT", "verify",
                     {"old_value": "new-copy", "new_value": "None"})
    older = rows.add("1.0.0", "pkg.f", "PARAMETER_CHANGED_DEFAULT", "verify",
                     {"old_value": "old-copy", "new_value": "None"})
    assert older > newer, "the older release's row must carry the higher id"

    releases = {r["version"]: r for r in analyzed(rows.name)["releases"]}
    [shown] = releases["2.0.0"]["breakages"]
    assert shown["explanation"] == (
        "The default for verify in pkg.f changed from new-copy to None."
    )
    # The change is shown once, under the newest release that carries it.
    assert releases["1.0.0"]["breakages"] == []
    assert releases["1.0.0"]["total"] == 0


def test_a_tie_is_broken_by_kind_in_both_endpoints(rows):
    """Two changes of different kind on one symbol.

    Neither is scored, both hang off the same symbol_path with the same
    sub_target, so the four keys the ranking used to end on cannot separate
    them. kind is now the last key in both queries, because the release
    query sorts twice — once inside the limit and once after the join — and
    the two endpoints have to agree with each other as well.
    """
    rows.add("1.0.0", "pkg.thing", "OBJECT_REMOVED", "", {})
    rows.add("1.0.0", "pkg.thing", "OBJECT_CHANGED_KIND", "", {})

    expected = ["OBJECT_CHANGED_KIND", "OBJECT_REMOVED"]
    assert [b["kind"] for b in from_release(rows.name, "1.0.0")] == expected
    assert [b["kind"] for b in from_analyze(rows.name, "1.0.0")] == expected

    # And the same row is the one kept when only one may be shown.
    assert [b["kind"] for b in from_release(rows.name, "1.0.0", limit=1)] == expected[:1]
    assert [
        b["kind"] for b in from_analyze(rows.name, "1.0.0", per_release=1)
    ] == expected[:1]
