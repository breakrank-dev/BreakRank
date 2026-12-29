# BreakRank API contract (frozen 3 Sep 2026)

Base URL: https://breakrank.onrender.com
All timestamps: ISO 8601, UTC, e.g. "2024-01-19T00:00:00Z"
All errors: {"error": {"code": "not_found", "message": "..."}}

## GET /health
{"ok": true, "model_version": "v0-fake"}

## GET /packages/{name}/releases
404 with code "not_tracked" if the package is not in our index.
200 with an empty array if tracked but not yet analysed.
{
  "package": "pandas",
  "releases": [
    {"version": "2.2.0", "released_at": "2024-01-19T00:00:00Z",
     "bump_type": "minor", "breakage_count": 5}
  ]
}

## GET /packages/{name}/releases/{version}/breakages?limit=20
limit: default 20, max 100.
Private symbols excluded unless ?include_private=true.
ranking is "model" when scores exist, "usage_fallback" when they don't.
total is the count BEFORE limit, so the UI can show "20 of 2296".
analysis_status says why an empty list is empty.
404 with code "not_tracked" if the release is unknown.
{
  "package": "sglang",
  "version": "0.5.10",
  "model_version": "lambdarank-label_alias",
  "ranking": "model",
  "analysis_status": "analysed",
  "total": 2296,
  "breakages": [
    {
      "symbol": "sglang.bench_serving.get_model",
      "kind": "OBJECT_REMOVED",
      "sub_target": "",
      "score": -0.6179313,
      "user_count": 0,
      "inherited_by": 0,
      "explanation": "sglang.bench_serving.get_model was removed.",
      "is_private": false
    }
  ]
}

## POST /analyze
body: {"requirements": "pandas==2.1.0\nrequests==2.31.0"}
Synchronous. Reads precomputed scores; never runs the model per request.
Aggregates breakages across all releases in (current, latest], deduplicated
by symbol keeping the highest score.
Input capped at 100 packages.
{
  "model_version": "v0-fake",
  "ranking": "usage_fallback",
  "results": [
    {"package": "pandas", "current": "2.1.0", "latest": "2.2.0",
     "breakages": [
       {"symbol": "pandas.DataFrame.append", "kind": "OBJECT_REMOVED",
        "score": null, "user_count": 412, "via_version": "2.1.2",
        "explanation": "..."}
     ]}
  ],
  "ignored": [
    {"line": "-r dev.txt", "reason": "unparseable"},
    {"line": "pandas", "reason": "no_version_pinned"}
  ]
}

## GET /stats
{"model_version": "v0-fake", "pr_auc": 0.0, "precision_at_10": 0.0,
 "ndcg_at_20": 0.0, "trained_at": "...", "baselines": {}}

## What the loader stores, and what the API returns

The schema is seven tables, applied by nine numbered migrations in
`db/migrations/`.

**None of what follows reaches a client today.** No endpoint returns
`breakage.detail`, and nothing reads `signature_change` or
`release.version_from`. The only place any of it shows is the wording of
`explanation`, which the API composes (decision 4). It is written down here
because the response fields above are the contract and these are not: a
later endpoint may expose them, and until one does, a client must not
expect them.

### `breakage.detail` (JSONB, migration 003)

Every key is written **only when it is known**. A missing key means "not
known"; it never means "no". A `changes.csv` from before a key existed
cannot tell "we looked and found nothing" apart from "we never looked", so
absence is left meaningless on purpose.

- `export_paths`: a list of strings, on a row of any kind. The shorter
  names the symbol can be imported by. The shipped score is computed from
  these same values (decision 19).
- `old_position`, `new_position`: whole numbers, on `PARAMETER_MOVED` only.
  griffe's index of the parameter before and after. The first parameter is
  0 and `self` is counted, so neither number is ever shown to a user as it
  stands.
- `old_kind`, `new_kind`: on `PARAMETER_CHANGED_KIND` only. One of griffe's
  five names: `positional-only`, `positional or keyword`,
  `variadic positional`, `keyword-only`, `variadic keyword`. The API says
  what changed when both are there and understood, and otherwise says only
  that the kind changed.
- `moved_to`: on `OBJECT_REMOVED` only, and never a private path. **Not
  loaded yet** — it waits for a check by hand.

Older keys, unchanged: `griffe_message`, `griffe_kind`, `parameter` or
`removed_bases`, `old_value` and `new_value` (`PARAMETER_CHANGED_DEFAULT`),
`deprecated_before` and `was_deprecated_in`.

A stored value put into a sentence is shortened to 200 characters there,
ending in "…", and kept whole in the database. A changed default is source
text of any length, and stored values of more than a million characters do
occur (seven changed values of ghapi in the December trial run). Names and
import paths are never shortened.

### `signature_change` (migration 008)

One row per release and function that has a `PARAMETER_*` change — one row
for the function, not one per change. `old_parameters` and `new_parameters`
are arrays in signature order of `{"name", "kind", "default"}`. `kind` is
one of the five names above. `default` is the source text of the default,
or `null` when there is none; `*args` and `**kwargs` always have `null`.
`self` and `cls` are included, as griffe has them.

### `release.version_from` (migration 009)

The version this release was compared with, for `analysed` and
`analysed_clean`. NULL means the release was not compared, or that the
comparison predates the column and has not been made again — never
"compared with nothing".

## Decisions

1. Unknown package → 404 with code `not_tracked` (we can't tell "doesn't exist"
   from "not in our index" without a live PyPI call, so we don't claim to).
   Tracked package with no analysed releases → 200 with an empty array.
2. Unscored breakage → `score: null`. Fallback ordering is `user_count DESC,
   symbol_path ASC`, and the response carries `"ranking": "usage_fallback"`
   or `"model"` so the client knows which it got.
3. Private symbols excluded unless `?include_private=true`. Definition:
   a symbol is private if ANY dot-separated component starts with a single
   underscore, excluding dunders; membership in `__all__` overrides to public.
4. Pipeline stores structured facts in `breakage.detail` (JSONB). The API
   composes the display sentence and returns it as `explanation`. Wording is
   presentation, and changing presentation must not require re-running ingestion.
5. Unparseable/unusable requirements lines are skipped, returned in `ignored`
   with a reason: `unparseable`, `not_tracked`, `no_version_pinned`,
   `limit_exceeded`. Input capped at 100 packages.
6. `/analyze` is synchronous and reads precomputed scores only. The model is
   never loaded in the API process. Cache miss → null scores, usage fallback.
7. `/analyze` aggregates breakages across every release in `(current, latest]`,
   deduplicated by symbol keeping the highest score, with `via_version`
   naming the release that introduced each one.
8. The API serves the newest `model_run` by `trained_at`, resolved at startup
   and cached. `MODEL_VERSION` env var pins a specific version for rollback.
9.  `breakage` is keyed on (release_id, symbol_path, kind, sub_target).
    Only PARAMETER_* kinds genuinely collide: two parameters removed from one
    function produce two records sharing (release_id, symbol_path, kind).
    CLASS_REMOVED_BASE does not collide — griffe emits one record with the full
    base lists — but populates sub_target anyway for template use and
    future-proofing. Empty string for all other kinds.
10. `is_private` __all__ override uses the ROOT package's __all__, matched
    against the symbol's leaf name. Known limitation: a leaf-name collision
    between an exported symbol and an unrelated private one will false-positive.
    Planned fix once the re-export resolver exists: a symbol is public if
    reachable by any path with no private components.
11. /analyze dedupes on (symbol_path, kind, sub_target), keeping the record
    from the LATEST release in the range — not the highest-scoring one.
    A symbol deprecated in 2.1.1 and removed in 2.2.0 is a removal to someone
    upgrading from 2.1.0; the deprecation is history. Ordering across symbols
    still uses the score. Two separate operations: latest release decides
    which row survives, score decides where it sits in the list.
12. package.github_repo is populated by the pipeline from PyPI's JSON
    info.project_urls. Best-effort, nullable, never fails ingest. Retained as
    the input to changelog/deprecation mining later.
13. /stats and the About page never display pr_auc without positive_rate
    beside it. PR-AUC's floor is the positive rate (0.0356), not 0.5 —
    alone, 0.514 reads as poor; against its floor it is 14x.
    precision@10 is never quoted without its n.
    Preferred page copy: "Beats a popularity baseline at 6 of 7 evaluation
    cut dates, by a median of 2.59x and never less than 2.32x."
14. The usage index is built from import statements, so it observes
    module-level symbols far better than methods called on instances.
    Measured: 12.34% positive rate for module-level rows vs 1.12% for
    methods, across 6,748 and 12,373 rows. This is a limit of observation,
    not of impact — DataFrame.append being removed broke thousands of
    codebases and our label barely registers it.

    The ranker still works inside the blind spot (methods PR-AUC 0.3021
    against a floor of 0.0120), so the model orders changes rather than
    sorting symbol kinds. But the About page must name this limitation
    rather than let a reviewer find it, and no page may claim coverage
    of method-level changes equal to module-level. 