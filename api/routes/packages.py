from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text

from api import config
from api.db import engine
from api.schemas.breakages import Breakage, BreakagesResponse
from api.services import explanation
from api.services.detail import DETAIL_JSON, VALUE_CHARS

router = APIRouter(prefix="/packages", tags=["packages"])


RELEASE_SQL = """
SELECT r.analysis_status
FROM release r
JOIN package pk ON pk.id = r.package_id
WHERE pk.name = :name AND r.version = :version
"""

COUNT_SQL = """
SELECT count(*) AS total,
       count(*) FILTER (WHERE COALESCE(u.user_count, 0) > 0) AS n_imported
FROM breakage b
JOIN release r  ON r.id = b.release_id
JOIN package pk ON pk.id = r.package_id
LEFT JOIN usage_index u ON u.symbol_path = b.symbol_path
WHERE pk.name = :name
  AND r.version = :version
  AND (:include_private OR b.is_private = FALSE)
"""

# The limit is applied first, over the columns that rank the rows, and the
# detail each sentence needs is built only for the rows that survived it
# (decision 29). Selecting b.detail here would read a million characters
# per row for a page that shows twenty.
BREAKAGES_SQL = """
WITH top AS (
    SELECT
        b.id,
        b.symbol_path,
        b.kind,
        b.sub_target,
        b.is_private,
        b.inherited_by,
        COALESCE(u.user_count, 0) AS user_count,
        p.score
    FROM breakage b
    JOIN release r  ON r.id = b.release_id
    JOIN package pk ON pk.id = r.package_id
    LEFT JOIN prediction  p ON p.breakage_id = b.id
                           AND p.model_version = :model_version
    LEFT JOIN usage_index u ON u.symbol_path = b.symbol_path
    WHERE pk.name = :name
      AND r.version = :version
      AND (:include_private OR b.is_private = FALSE)
    ORDER BY p.score DESC NULLS LAST,
             CASE WHEN p.score IS NULL THEN COALESCE(u.user_count, 0) END DESC,
             b.symbol_path ASC,
             b.sub_target ASC,
             b.kind ASC
    LIMIT :limit
)
SELECT
    t.symbol_path,
    t.kind,
    t.sub_target,
    t.is_private,
    t.inherited_by,
    t.user_count,
    t.score,
    """ + DETAIL_JSON + """
FROM top t
JOIN breakage b ON b.id = t.id
-- A join does not keep the order a CTE was written in, so the ordering is
-- restated here over the rows the limit left. Both copies must stay
-- identical, and kind is the last key in both so that two changes of
-- different kind on one symbol cannot sort one way inside and another way
-- outside.
ORDER BY t.score DESC NULLS LAST,
         CASE WHEN t.score IS NULL THEN t.user_count END DESC,
         t.symbol_path ASC,
         t.sub_target ASC,
         t.kind ASC
"""


@router.get(
    "/{name}/releases/{version}/breakages",
    response_model=BreakagesResponse,
)
def get_breakages(
    name: str,
    version: str,
    limit: int = Query(config.DEFAULT_LIMIT, ge=1, le=config.MAX_LIMIT),
    include_private: bool = False,
):
    params = {
        "name": name,
        "version": version,
        "model_version": config.MODEL_VERSION,
        "include_private": include_private,
        "limit": limit,
        "value_chars": VALUE_CHARS,
    }

    with engine.connect() as conn:
        # Decision 1: "we don't have this" and "we have it and it's empty"
        # are different answers and must not both be an empty list.
        status = conn.execute(
            text(RELEASE_SQL), {"name": name, "version": version}
        ).scalar()

        if status is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "not_tracked",
                    "message": f"BreakRank has no record of {name}=={version}.",
                },
            )

        # Two numbers now: all changes, and how many of them any scanned
        # package imports (for the "none imported" note).
        counts = conn.execute(text(COUNT_SQL), params).one()
        rows = conn.execute(text(BREAKAGES_SQL), params).mappings().all()

    # Decision 2: if nothing is scored we ranked by usage, and we say so
    # rather than implying a model ordered this.
    has_scores = any(r["score"] is not None for r in rows)

    return BreakagesResponse(
        package=name,
        version=version,
        model_version=config.MODEL_VERSION,
        ranking="model" if has_scores else "usage_fallback",
        analysis_status=status,
        total=counts.total,
        n_imported=counts.n_imported,
        breakages=[
            Breakage(
                symbol=r["symbol_path"],
                kind=r["kind"],
                sub_target=r["sub_target"],
                score=r["score"],
                user_count=r["user_count"],
                inherited_by=r["inherited_by"],
                is_private=r["is_private"],
                explanation=explanation.render(
                    r["kind"],
                    r["symbol_path"],
                    r["user_count"],
                    r["detail"] or {},
                    r["sub_target"],
                    r["inherited_by"],
                ),
            )
            for r in rows
        ],
    )