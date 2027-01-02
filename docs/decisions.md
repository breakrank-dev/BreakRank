# Engineering decisions

A running log of choices made on the web/backend side of BreakRank, with the
reasoning behind each one. Written at the time the decision was made, not
reconstructed afterwards.

The point of this file is that when someone later asks "why Render?" or "why
isn't that an ORM?", the answer is here with a date on it instead of being
reconstructed from memory.

Decisions that code comments and reviews refer to by number are numbered: 1 to
8 are in the contract section below, 9 to 14 are in `docs/api-contract.md`, and
15 onwards are at the end of this file.

---

## 1 September 2026 — Day 1

### Deployment moved from week 6 to week 1

The original plan had deployment happening in week 6, after the model existed.
We moved it to week 1 and shipped a live URL on day one, with hardcoded
placeholder numbers on the page.

The project started two weeks behind schedule and the demo date (30 October)
can't move. Deployment is the risk that most commonly kills student projects,
because it's left until the end and then turns out to take days. Getting a
public HTTPS URL working immediately — even one showing invented data — removes
that risk entirely and means October can be spent on the model instead of on
infrastructure.

The principle: ship the pipe before the payload. Every layer of the
architecture should exist and talk to the next one before any of it does
anything useful.

### Migrated from Hugging Face Spaces to Render

The plan specified Hugging Face Spaces with the Docker SDK, on the free tier.
When we went to create the Space, Docker was marked as paid — Hugging Face moved
the Docker SDK behind a paid plan around July 2026, without an announcement or
a documentation update.

We switched the API to Render's free tier. Same code, one configuration change:
Render supplies the port via a `$PORT` environment variable rather than
requiring the hardcoded 7860 that Hugging Face expects.

The tradeoff we accepted: Render's free instances sleep after roughly 15 minutes
idle and take 30–60 seconds to wake. That matters for the demo, so the plan is
to ping the service shortly before presenting, and possibly add a scheduled
keep-alive job later. It's a known cost, not a surprise.

### Kept the Dockerfile even though Render doesn't use it

Render builds from a build command and a start command, so the Dockerfile in
`api/` is not part of the deployment path. We kept it anyway, updated to use
`$PORT` so the container behaves the same way the deployment does.

Reasons: it documents exactly how to run the API, it's an escape hatch if
Render's free tier changes the way Hugging Face's did, and it keeps the service
portable to any container host.

### Repository moved to a GitHub organisation

The repo was originally under one member's personal account. GitHub Apps
(Vercel, and later anything else) can only be installed by the account that owns
the repository, which meant every integration needed the owner to be online.

Moving to an organisation makes both members owners, so either can install
integrations independently. This matters most in November, when the GitHub bot
in Phase 6 is itself a GitHub App that will need installing and reinstalling
during development.

---

## 3 September 2026 — Day 2

### Numbered SQL migrations instead of a migration framework

The schema is six tables. We applied it with numbered `.sql` files
(`001_initial_schema.sql`, `002_indexes.sql`, ...) run by a small Python script,
rather than adding Alembic.

Six tables doesn't justify the dependency, and raw SQL is easier to read, audit
and explain than generated migration code. If the schema grows substantially,
revisiting this is cheap.

The runner records applied filenames in a `schema_migration` table, so running
it repeatedly is a no-op. That's the same idempotency principle used in the
ingestion jobs — one idea applied in two places.

### Idempotency enforced at the database level

`release` has `UNIQUE (package_id, version)`. `breakage` has
`UNIQUE (release_id, symbol_path, kind)`.

These aren't just data-hygiene constraints. The ingestion pipeline processes
thousands of packages and will be interrupted — by timeouts, rate limits, a
crashed job, a manual Ctrl+C. It has to be safe to re-run from the start.
Putting uniqueness in the schema means a re-run cannot silently create duplicate
rows, regardless of what the application code does or fails to do.

The database is the last line of defence for correctness. Constraints there hold
even when the code above them is wrong.

### `prediction` uses a composite primary key

`prediction` is keyed on `(breakage_id, model_version)` rather than having its
own `SERIAL id`.

One breakage can be scored by several model versions, and we want to keep all of
them — comparing v1 against v3 on the same rows is how we'll show the model
improved. The pair is the natural key, so making it the primary key is both
correct and free of an extra index.

### All timestamps are `TIMESTAMPTZ`

Release dates come from PyPI in UTC and we're developing in IST. Storing without
a timezone would mean "released yesterday" is quietly wrong by five and a half
hours, in a project where release ordering is the basis of the temporal
train/test split.

### Indexes: what exists and what deliberately doesn't

The hot query is: *given a package name and a version, return that release's
breakages joined to their model score and downstream usage count, ordered by
score, limited to 20.* Every index exists to serve that, or the homepage query.

Added explicitly:

- `breakage (symbol_path)` — for the join to `usage_index`
- `release (released_at DESC)` — for "most recent releases" on the homepage
- `breakage (release_id) WHERE is_private = FALSE` — a partial index, because
  almost every query excludes private symbols, and a partial index stays smaller
  and faster than a full one
- `prediction (model_version)` — the nightly scoring job filters on it

Deliberately absent: indexes on `package.name`, `release (package_id, version)`,
`usage_index.symbol_path`, and `prediction (breakage_id, model_version)`.
PostgreSQL creates indexes automatically to enforce `PRIMARY KEY` and `UNIQUE`
constraints, so declaring them again would waste storage and slow every write
for no benefit.

Performance was not measured today. With five seed rows PostgreSQL will scan the
table regardless of what indexes exist, so any `EXPLAIN ANALYZE` numbers would
be meaningless. This gets measured in week 5 against real data, with before and
after figures recorded here.

### Seed data added so the API can be built before real data exists

`db/seed.py` inserts one package, one release, and five breakages spanning the
full range: a high-usage removal (412 downstream callers), a mid one, a low one,
a private symbol with zero usage, and a parameter removal.

This is the same principle as deploying early. The API endpoints and the
frontend pages can be built and tested now, weeks before the ingestion pipeline
delivers anything, and every piece of real data that arrives later lights up
something that already works.

Every insert uses `ON CONFLICT`, so the seed script is safe to re-run. It is
clearly labelled as fake and gets removed before the demo.

---

## 3 September 2026 — API contract frozen

The contract lives in `docs/api-contract.md`. Eight questions came up while
writing it. All eight are decisions about what the system says when it doesn't
know something — and in every case the choice was between an honest answer and a
confident-looking wrong one.

**1. Unknown package returns 404 with the code `not_tracked`, not `not_found`.**

There are three different situations: the package doesn't exist on PyPI, it
exists but isn't in our index, or it's tracked but has no analysed releases yet.
We can't distinguish the first two without making a live PyPI call from a read
endpoint, which we won't do. So we don't claim to. `not_found` would assert the
package doesn't exist; `not_tracked` says only what we actually know.

The third case is genuinely different — the row exists — so it returns 200 with
an empty array. An empty collection is not the same as a missing resource.

**2. An unscored breakage returns `score: null`, and the list falls back to
ordering by usage.**

Until a model is trained, every score is null. Returning `0.0` would render as
"0% risk" in the UI, which is a lie — we don't know the risk, we haven't
measured it.

The consequence is that a "ranked" list with all-null scores isn't ranked at
all, so the fallback ordering is `user_count DESC, symbol_path ASC` (the second
term only for stable ordering). The response carries `"ranking": "model"` or
`"ranking": "usage_fallback"` so the client knows which it got.

This has a useful side effect: the product is genuinely useful before the model
exists, and that fallback ordering is exactly the baseline the model has to beat
in the evaluation. The comparison is built into the system rather than bolted on
at the end.

**3. Private symbols are excluded by default, with `?include_private=true` to
opt in — and the definition of "private" is written down.**

Roughly 40% of what griffe finds are internal symbols nobody outside the package
can call. Returning them by default would make the ranked list mostly noise,
which is the exact problem the project claims to solve. But they aren't deleted,
because the model needs them as negative training examples.

The definition matters more than the default. `is_private` is computed by the
pipeline and filtered on by the API, so if the two sides disagree about what it
means, roughly 40% of rows are wrongly shown or hidden and nobody notices for
weeks. The agreed rule:

> A symbol is private if any dot-separated component of its path begins with a
> single underscore, excluding dunder names. Membership in the module's
> `__all__` overrides this and marks it public.

"Any component" matters because `pandas.core._internals.Block` has a
public-looking leaf but sits under a private module. The `__all__` override
matters because a package that deliberately exports `_foo` has said it's public.

**4. The pipeline stores structured facts; the API composes the sentence.**

`explanation` is the human-readable line shown next to each row. The initial
plan had the pipeline writing it into the database. We changed that.

Wording is presentation, and presentation belongs to the layer that presents.
If the sentence lives in the database, rewording it — which we will want to do,
probably the week before the demo — means re-running ingestion across thousands
of releases instead of redeploying the API in two minutes.

So `breakage.explanation TEXT` became `breakage.detail JSONB` in migration 003.
The pipeline writes facts only the pipeline knows (which parameter changed, what
griffe's own message said, whether it was deprecated in an earlier release), and
the API renders the display string from `kind`, `symbol_path`, `user_count` and
`detail`.

JSONB rather than more columns because the useful facts differ by breakage kind
— a `PARAMETER_REMOVED` has a parameter name, an `OBJECT_REMOVED` doesn't.
Typed columns for every possible field would be mostly nulls. The rule we
settled on: queryable attributes are typed columns, the variable payload is
JSONB.

**5. Unparseable requirements lines are skipped and reported with a reason.**

Real `requirements.txt` files contain `-r dev.txt`, `-e .`, git URLs, comments,
and unpinned packages. Rejecting the whole file over two odd lines means a user
pastes a real file, gets an error, and leaves.

There are four distinct reasons a line produces no result, and lumping them
together loses the meaning: `unparseable`, `not_tracked`, `no_version_pinned`,
`limit_exceeded`. Each ignored line is returned as an object with its reason.

Input is capped at 100 packages. A public endpoint with no input bound is a
denial-of-service waiting to happen on a free tier.

*Update (October 2026): the code allows 200 pinned packages and 20,000
characters per request, and refuses anything bigger with a 422. Lines it can't
use come back in `skipped` with a plain-English reason, and packages we don't
track come back in `not_tracked`. See 17.*

**6. `/analyze` is synchronous, and the model never runs in the API process.**

Scores are precomputed nightly, so a 40-package request is one database query
with an `IN` clause — well under 100ms. Async would add complexity and buy
nothing; the real latency is Render's cold start, which async doesn't fix.

The corollary is the load-bearing part: on a cache miss (a version pair with no
precomputed prediction), the API returns null scores with usage fallback
ordering rather than loading the model and scoring on demand. This means the API
never imports LightGBM, never loads a model file, and never holds model memory
on a free tier. Its only job is to read from PostgreSQL and shape JSON.

**7. `/analyze` aggregates across intermediate releases, not just current to
latest.**

Someone on `pandas 2.1.0` upgrading to `2.2.0` passes through `2.1.1`, `2.1.2`
and `2.1.3`. Breaking changes hide in patch releases — that is the entire
premise of the project. Diffing `2.1.0` against `2.2.0` directly would miss
anything introduced and then re-exported, and would contradict our own thesis.

So the response aggregates every release in the range `(current, latest]`,
deduplicated by symbol keeping the highest score, with a `via_version` field
naming the release that introduced each change.

This affects the pipeline too: it needs a breakage row per consecutive release
pair, not one row per package.

*Superseded by 17 (October 2026): results are now grouped by package and then
by release instead of merged into one list, so there is no `via_version`.*

**8. The API serves the newest model, with an environment variable to pin an
older one.**

`prediction` holds scores from every model version, so the API has to choose.
It resolves the newest `model_run` by `trained_at` once at startup and caches
it. A `MODEL_VERSION` environment variable overrides that.

The override costs five minutes and means that if a retrain goes badly the night
before the demo, we set the variable on Render and roll back in thirty seconds
without touching code or data.

*Decisions 9 to 14 are in `docs/api-contract.md`. The numbering continues at
15, at the end of this file.*

---

## Notes for later

- Narrow CORS from `allow_origins=["*"]` to the Vercel domain before the demo.
  *Done in October 2026: see 23.*
- Add an Ignored Build Step on Vercel so ML branches don't trigger frontend
  builds and generate failure emails.
- Measure the hot query with `EXPLAIN ANALYZE` in week 5, once there's real
  data, and record before/after index figures here.
- Remove the seed data before the demo.

### Rotated DATABASE_URL
Connection string was pasted into a chat log while coordinating with the
pipeline side. No evidence of misuse, but rotated the neondb_owner password
and updated .env, the GitHub Actions secret, Render's environment, and the
pipeline side. Secrets move over direct message only, never in a commit,
issue, PR comment, or chat.

## 15 September 2026 — Migration 005 and the fixture rename

### release.analysis_status is an enum, not a boolean
A release can be absent from our data for five different reasons, and
"analysed and found nothing" is a useful answer the schema could not express.
Collapsing it to present/absent would make "safe to upgrade" indistinguishable
from "we never looked".

### n_changes denormalised onto release
The homepage ranks releases by how much changed. A GROUP BY over 19,000
breakage rows per request is wasteful when the value only changes when the
pipeline runs.

### positive_rate is nullable
Older model runs genuinely do not have one. NOT NULL DEFAULT 0 would assert a
floor of zero, which is false — same principle as returning null for an
unscored breakage rather than 0.0.

### Fixtures moved to a 'breakrank-fixture' package
They were under 'pandas', which the real pipeline also loads. Worse, the
fixture claims DataFrame.append was removed in 2.2.0 — it went in 2.0. On a
site whose claim is "we tell you which release broke you", a fixture leaking
into a demo must not make a false statement about a real package. Renamed
rather than deleted so the migration-004 regression case survives.

### Fixture model_run trained_at pinned to 2020-01-01
Seeded with DEFAULT now(), the fixture became the newest model run on every
re-seed and silently won ORDER BY trained_at DESC. Pinning makes it
structurally incapable of being selected rather than relying on care.

### Tests were passing vacuously because lifespan never ran
TestClient only runs startup handlers inside a context manager. Created at
module level, it does not — so config.MODEL_VERSION was None throughout the
test run. Two tests passed for the wrong reason: a None model version matches
no predictions, which makes the usage fallback look correct whether or not it
is. Fixed with an autouse module-scoped fixture that enters the client's
context, plus an explicit `is not None` assertion so it can't regress silently.

## 18 September 2026 — API structure and tests

### API split into routes / services / schemas
Routes handle HTTP, services hold logic, schemas define shape. The explanation
renderer sits in services because it's business logic unrelated to HTTP, which
means it can be tested without a request.

### The API has its own engine, separate from db/ and ml/
ml/db.py grew a pandas import during Day 2 and broke the migration runner. If
the API imported from there, one pip install on the pipeline side would take
the Render service down. Three engines, three consumers, no shared failure.

### Connection pool bounded to 5 with 2 overflow
Neon's free tier caps concurrent connections and Render may run multiple
workers. An unbounded pool exhausts the database under any real load.

### Model resolved by trained_at, never by version
'v0-fake' sorts after the real model name as text, so ORDER BY version DESC
would have served the fixture — 0.0 PR-AUC with six predictions behind it, and
nothing would have looked like an error.

### analysis_status is in the response, not just the schema
An empty breakages list means at least six different things. Without the status
the page would say "no breaking changes" when the truth is "we couldn't analyse
this" — the exact dishonesty the contract exists to prevent.

### Explanation rendering degrades rather than fails
If detail lacks a key a template expects, or contains stray braces from a real
griffe message, fall back to a generic sentence. A 500 over a dict key is the
wrong failure for a user who wanted a ranked list.

### Ordering has explicit tiebreakers
score DESC NULLS LAST, then usage, then symbol_path, then sub_target. The last
two exist only for determinism — an API returning the same rows in different
orders across requests is very hard to debug.

*Changed by 19 (12 Oct 2026): usage now breaks ties only between unscored rows;
scored rows that tie are listed by name.*

### Tests assert contract decisions, not implementation
Each of the 17 tests maps to a numbered decision. If someone changes the code
and breaks a promise we made, a test fails.

### Known limitation: tests hit the real database
They assume fixture rows exist and break if the table is truncated. Deliberate
trade for real integration coverage now; the proper fix is a per-run test
database.

*Update (October 2026): CI now builds its own throwaway database (24). Local
test runs still use whatever `DATABASE_URL` points at.*

---

## October 2026 — Decisions 15 to 25

**15. The all-clear is decided by the pipeline (12 Oct 2026)**

A version constant or package-metadata string whose value changed (`pkg.__version__`, `pkg.__author__`, ...) is not a change: build.py's rule (NOTES §33.1), which the model and the loader share, so no such row is written and the 2,336 already in the table were deleted on 15 Oct (§33.5). A removed one, or one changed to `unset`, stays a change; the bare names version, VERSION and version_tuple count only directly in a module. A release left with nothing reads analysed_clean.
Why: one source of truth, and the API needs no list of names.

**16. 'unknown' analysis status, and it is the default (migration 007)**

A release the data can't establish as compared reads 'unknown', and the site says "We hold this release, but we can't confirm it was compared with the one before it."
Why: "not measured" must not look like "measured, nothing found".

**17. POST /analyze**

Only exact pins (==) are used; every other line comes back in "skipped" with a reason. Results are grouped by package, then release, newest first, and each release is ranked on its own. Releases are never merged into one list, because a score only orders changes within one release. A change that appears in several releases is shown once, under the newest. At most 10 releases per package and 5 changes per release by default. Packages are listed by name.

**18. A mistyped MODEL_VERSION stops the API at startup**

Why: otherwise a typo on Render quietly ranks every list by usage, and nobody notices until a demo.

**19. Path length ships; ties are listed by name (F45, 12 Oct 2026)**

Each release's changes are ranked by shortest public import path, because neither learned ranker beat that rule. Changes at the same depth tie, and ties are listed by name, not by usage count, because a usage order was never measured and the label is built from those counts. Unscored rows keep the usage order. The site says "shortest import path first; changes at one depth are in no particular order." The model's scores stay in the table under their own model_run as the fallback.

**20. The "none imported" note**

The release endpoint returns n_imported. When a release has changes but none is imported by any scanned package, the site says so. Zero imports is not zero use: the scanner reads imports, not method calls.

**21. Explanation wording**

"N of the ~1,500 scanned packages import it", not "N packages in the ecosystem call it". The count covers the scan, not the whole ecosystem, and it measures imports, not calls.

**22. One error shape**

Every error is {"error": {"code", "message"}}; an untracked release is 404 with code not_tracked.

**23. CORS limited to the site**

Only https://break-rank.vercel.app and http://localhost:3000 may call the API from a browser. Vercel preview links are blocked, which is acceptable.

**24. CI runs against a throwaway Postgres**

CI builds an empty database from the migrations, loads the test package with db/seed.py, and adds a stand-in "live" model (newer than v0-fake, with no scores) so tests see the same model selection as production. The stand-in exists only in CI and must never be added to seed.py or Neon.
Why: CI can't touch real data and no longer needs the database secret.

**25. Deleting data: dry run, exact count, restore point (15 Oct 2026)**

Every step that deletes or rewrites rows has a read-only dry run, and the two new steps (the version/metadata delete, the repair) apply only with --expect <the dry run's count> and refuse if the table changed in between; db_prune applies with --yes behind its 5% guard and recounts the releases it deletes from. A Neon branch is made just before as the restore point. Run on 15 Oct: 2,336 version/metadata rows deleted, 316 releases repaired, 72 rows pruned, 5 more releases repaired after the prune. The rules are NOTES §33.5 and §33.7, the runs §33.6 and §33.8.

---

## December 2026 — Decisions 26 to 29

**26. Releases use fixed version tags (v0.1.0 first)**

Releases use fixed version tags, starting with v0.1.0. Users pin the action and the CLI to a tag, never to main or a branch. Tags are never moved or force-pushed.
Why: a pinned tag always resolves to the same code, so a workflow or an install that worked yesterday works the same way today.

**27. Parameter lists get their own table, the compared version sits on release (migrations 008 and 009, 26 Dec 2026)**

A function with a PARAMETER_* change in a release has its old and new parameter lists stored once for the function, in signature_change, not copied into each of its change rows: redis.client.Redis.__init__ has 49 such rows in one release and one pair of lists. The version a release was compared with is a column on release, version_from, and not a key in breakage.detail.
Why: a release where nothing broke has no change rows to hold it, so detail cannot answer "what was this compared with?" for the releases where that question is the whole answer.

**28. Long stored values are shortened in the sentence, not in the database (29 Dec 2026)**

A stored value the API puts into a sentence is cut to 200 characters at the point the sentence is built, ending in "…". The database keeps the whole value. Names and import paths are never cut, because half an import path is wrong rather than short.
Why: a changed default is source text of any length, and nothing limited it, so one long default could fill a release page. Stored values of more than a million characters do occur (seven changed values of ghapi in the December trial run). Shortening on the way out leaves the data intact for the pipeline and the fixer, and needs no re-ingest if the limit changes.

**29. The API fetches the six detail keys a sentence reads, for the rows it returns (29 Dec 2026)**

Neither query selects breakage.detail. Both build an object holding only old_value, new_value, old_kind, new_kind, was_deprecated_in and moved_to, with jsonb_strip_nulls so a key the row does not have stays missing rather than becoming null. The two values are cut to 201 characters in SQL — MAX_VALUE + 1, derived from the renderer's limit and never written out a second time — which is what shorten() needs to give the same sentence it gives for the whole value. The release endpoint applies its limit first and builds the object for the rows that survived; /analyze carries only the row id through the newest-copy and ranking steps and joins back to breakage after the per_release cut. Ranking in both now ends on kind, because two changes of different kind on one symbol can share a score, a symbol_path and a sub_target, and the release query sorts twice.
Why: the coming catch-up load brings rows with more than a million characters in detail, and most of what detail holds — griffe_message above all — is never read for a sentence. /analyze was carrying that through every step for rows it then threw away. This needs no migration and no index, and the responses are unchanged apart from the order of rows that were previously tied on all four keys.

---

## December 2026 — Decision 30

**30. The catch-up is two workflows, and the run never holds a secret (30 Dec 2026)**

The catch-up run and its load are two hand-started workflows, `data-run.yml` and `data-load.yml`, sharing one concurrency group with `cancel-in-progress: false`. The run produces one artifact; each load downloads that same artifact by the run's ID, so the rehearsal and production are loaded from the same files and nothing is analysed twice. The run has no environment, no `DATABASE_URL` and a checkout that keeps no credentials; the load holds the secret on four steps only — the guard, the check of the run against the table, the load, and the check of the table against the new data file that follows a real load — never on the job, and always after the requirements are installed. Each environment carries `DATABASE_URL` and `EXPECTED_DB_HOST` as secrets, both of them, because a step's env values are printed in the log and a variable is not masked. Inputs reach a shell only through `env:`, `run_id` is digits or nothing happens, and the order for each database is: a Neon branch (production only), the `taken_back.sql` statement by the owner, a dry run, the real load. Nothing under `ml/`, `scripts/` or `fixer/`, and not `requirements.txt`, changes between the two loads — `fixer/` because the published data file both jobs start from is in `fixer/data/`, and `requirements.txt` because it pins what they install; the load's summary compares the two commits over all four and says so when any differs. `docs/data-runs.md` has the steps and what each failure means.
Why: both loads must use the same files, which one workflow cannot promise — a single job would have to analyse again or keep state between two manual starts. And the run downloads and unpacks 2,000 foreign source archives, which is the one job in this repository that must never be able to reach the database at all.

**Added 2 Jan 2027, after the review of #64.** The last step of a real load — `check_table.py --no-run`, the table held to the new data file — fails for two reasons that must not be read as one, and it could not be repeated. So: the script writes `data/check_table_after.json` only once it has really compared the table with the file, and the step deletes any older one before it runs, which makes the file's presence afterwards the answer to "was the check made at all?". **The summary says "the file and the table disagree" only when that file is there; when it is not, it says the check could NOT be made, that nothing is yet known either way, and that the data file must not be published until it has been repeated.** Repeating it is a fourth input, `only_last_check` (boolean, default false): the two steps that could write — the check of the run against the table, and the load — are skipped, so such a start writes nothing whatever `dry_run` says, and the last check runs on its own. It is needed because the ordinary way back is closed: after a real load the table holds that scan's usage counts and not the published file's, so a second start stops at the check of the run against the table with about 400 `row_differs`. Everything before stays, the file check and the refusal of a trial are a real load's, and the secret is still on the same four steps and no others.
Why: "the table does not hold the file" and "nobody could ask the table" are a finding and an unanswered question, and only the first is about the data. Reading the second as the first sends two people looking for a disagreement that may not exist; reading it as harmless would publish a file nothing has vouched for. And the check that decides whether a file may be published has to be repeatable without writing anything, or the answer is out of reach for exactly as long as the database is.
