# The catch-up run and its two loads

The pipeline analyses new releases of the 500 packages, and the result is
loaded into the rehearsal database first and then into production. The
analysis and the load are two workflows, both started by hand:

| | |
|---|---|
| `.github/workflows/data-run.yml` | **Data run** — the ingest, its check, the usage scan, the next data file, and the SQL for the owner |
| `.github/workflows/data-load.yml` | **Data load** — one run into one database, and the table held to the new data file afterwards |

They are two workflows and not one because **both loads must use the same
files**. The run produces one artifact; each load downloads that same
artifact by the run's ID. Nothing is analysed twice, so the rehearsal
proves something about production.

They share one `concurrency` group, `breakrank-data`, with
`cancel-in-progress: false`. A second start waits; it never runs beside
the first and never cuts a load off half way.

---

## The order

Start **Data run** once. Then, for **each** database, in this order:

1. **A backup branch — production only.** The owner makes a Neon branch of
   production just before the load, as the restore point (decision 25). The
   rehearsal is already a copy and needs none.
2. **The SQL, by the owner.** `data/taken_back.sql` from the run's artifact,
   run by hand with the owner's connection. It takes the withdrawn verdicts
   out of that table. No workflow runs it, and the load role may not delete.
3. **A dry run.** Data load with `dry_run: true`. It reads the table,
   validates everything and writes nothing.
4. **The real load.** The same inputs with `dry_run: false`. Its last step
   holds the table to the new data file.

So, in full: the run, then (2) (3) (4) on the rehearsal, then (1) (2) (3) (4)
on production. Then, once and not per database:

5. **Publishing the new data file — a step by hand.** Data run made it, as
   `data/next/breakrank.sqlite` in the artifact, and no workflow publishes
   it. It may be published **only after the real load into production has
   run and its last step, `check_table.py --no-run`, has passed there.**
   Until then the file is a candidate: the rehearsal passing says nothing
   about production's table, and it is production's table the site reads.
   The load's summary says in so many words whether the file may be
   published or must not be — and when the check could not be made at all,
   it says that instead of either, because then nothing is known yet. The
   file waits until the check has been repeated with `only_last_check` and
   has passed. What publishing is — one GitHub release with
   the tag `data`, `latest.json` replaced — is NOTES §47.4, the API side's.

**A dry run of a trial has to come before the first real load into that
database.** Rehearsing the workflow on a small run is only possible while
the table still matches the published data file. Once a real load has been
written there, **no run that started from the old published file gets past
Check the run against the table in that database any more** — the trial's
rows carry the old counts and the table has the new ones, so it stops with
`row_differs`, exactly as a second start of the real run does. That stays
so until a new data file is published and runs start from it. So: rehearse
first, load second. There is nothing to undo if you find out the other way
round; you simply cannot rehearse there again until then.

Step 2 is per database, not per catch-up: each table holds its own rows and
each has to have the withdrawn verdicts taken out of it before anything is
loaded into it. `check_table.py` refuses to go on while a table still holds
one of them, so a forgotten step 2 stops the job rather than loading over it.

**Nothing under `ml/`, `scripts/` or `fixer/`, and not `requirements.txt`,
changes between the rehearsal and production.** The point of the rehearsal is
that the second load runs the same code over the same files; a change in
between makes it a rehearsal of something else. `fixer/` is in that list
because the published data file both jobs start from is in `fixer/data/`, and
`requirements.txt` because it is what pins griffe and everything else the two
jobs install. If the pipeline must change, the catch-up starts again from
a new Data run. Workflow B's summary compares the run's commit with the
loader's and says so in bold when any of those differs — when it does, the
rehearsal proved nothing.

---

## Starting Data run

Actions → **Data run** → Run workflow, from `main`.

| input | |
|---|---|
| `packages` | how many packages of `ml/ingest/top_packages.txt`. `500` is the whole list. A smaller number is a trial |

It takes a few hours: a trial took 77 minutes for the ingest and 9 to 21 for
the scan. The job stops itself at 330 minutes.

**Every start begins from zero.** The job gets a fresh runner with an empty
`data/`, so nothing a previous start did is there to carry on from: a run that
failed half way is done again whole, the ingest included. The pipeline's own
resuming — `done.txt`, `written.json`, `usage_packages.csv` — works inside one
job, which is what lets the scan's retry ask only for the packages it is still
missing. It does nothing between two starts.

The job summary ends with the **run ID**. That is what workflow B is given.

A **trial** (fewer than 500) is checked with `--partial`, so only its own
packages are judged against the published data file. The artifact carries
the same name as a full run's, so a dry load of it is possible — but a real
load refuses it, for both databases.

This job has no environment, no `DATABASE_URL`, `contents: read`, and a
checkout that keeps no credentials. It downloads and unpacks 2,000 foreign
source archives, so there is deliberately nothing in it to take.

### What comes out

One artifact, `data-run`, kept 30 days: every csv and json of the run,
`done.txt`, the four usage files, `taken_back.sql` and the folder `next`.
The unpacked archives, the holdout and the features are left out.

`next` is the **next data file**, made by `scripts/next_bundle.py` from the
run's files and the published file the run started from (NOTES §47): the
file itself, its packed copy, `latest.json`, and the packages the scan read.
No database is asked for it and no secret is needed. It is made **for the
whole list only** — `next_bundle.py` judges a run as `check_run.py` does
without `--partial`, which a trial never passes — and it is not made when
nothing came out since the file the run started from. The summary says
which of the three happened, and the size when there is a file.

The root of the artifact is still `data/`, because `data/*.csv` keeps the
common parent there. So Data load, which downloads into `data/`, finds the
file again at `data/next/breakrank.sqlite`.

A run that fails or is cancelled uploads what there is as
**`INCOMPLETE-do-not-load`**. Workflow B asks for `data-run` alone, so that
one can never be loaded by mistake.

---

## Starting Data load

Actions → **Data load** → Run workflow, from `main`.

| input | |
|---|---|
| `run_id` | the run ID from Data run's summary, digits only |
| `target` | `rehearsal` or `production` |
| `dry_run` | `true` first, then `false` |
| `only_last_check` | `false` for both of those. `true` only to **repeat the last check** of a load that was already written — see below |

Each of the two environments holds its own secrets, made by hand:

| | |
|---|---|
| `DATABASE_URL` | the load role's connection, `postgresql://breakrank_load:…@…?sslmode=require` |
| `EXPECTED_DB_HOST` | the host that URL must name |

`EXPECTED_DB_HOST` is a **secret and not a variable**: a step's `env` values
are printed in the log, and a variable is not masked.

The secret is on four steps — the guard, the check of the run against the
table, the load, and the check of the table against the new data file — and
on none of the others, and never on the job. The requirements are installed
before any of the four.

### Repeating the last check on its own: `only_last_check`

The last step of a real load asks `check_table.py --no-run` whether the
table holds `data/next/breakrank.sqlite`, row for row and release for
release. That is the one answer step 5 waits on. **Use
`only_last_check: true` when that step failed without reaching the
database** — the summary says so in so many words — and for nothing else.

A start with `only_last_check: true` **writes nothing at all**, whatever
`dry_run` says:

- **Check the run against the table** and **Load** are both skipped. The
  load is the only step of the job that can write, and it does not run.
- Everything before them stays: main only, the run ID, the download, the
  file check, the guard for the host and the user, and the environment with
  its approval. The same `run_id` and the same `target` as the load being
  repeated, always.
- The file check asks for exactly what a real load asks for, including
  `next/breakrank.sqlite` and `next/latest.json`, and a trial is refused.
  A trial is never loaded into anything, so no table can hold its data file.
- The last step then runs and says what it finds. The summary says at the
  top that nothing was written in this start.

It may be started as often as you like: it only asks a question.

**Why the ordinary way does not work.** Starting Data load again with
`dry_run: true` stops earlier, at **Check the run against the table** —
that check asks whether the run *may be loaded*, and once it has been, the
answer is no. The table now holds this scan's usage counts instead of the
published file's, so it stops with about 400 `row_differs`. Nothing is
wrong; it is the guard that keeps a load from being written twice by
accident. `only_last_check` skips that question because it is not asking it.

---

## What each failure means

### Data run

| it stops at | what it means |
|---|---|
| **Check the input** | `packages` is not digits, or is below 1. `run_ingest.py` also refuses anything above the list's length |
| **The ingest** | the run itself failed, or hit its 200-minute limit. `data/failures.csv` in the incomplete artifact says per package what went wrong. A new start begins from zero: the whole ingest again, however far this one got |
| **Check the run** — `not_pinned` | the runner has the wrong griffe or Python. A `--catchup` run must word rows as the published file did |
| **Check the run** — more than 5% could not be had | **a PyPI outage, not the packages.** `check_run.py`'s own limit. Wait, then start the workflow again from zero — the whole ingest included |
| **Check the run** — `row_differs`, `verdict_differs` | the run disagrees with the published data file about a release it already holds. **Not a workflow problem.** Both sides look at it, and keeping what is held means naming it in `ml/ingest/accepted_releases.txt` |
| **Check the run** — `not_every_package` | should not happen: a trial is checked with `--partial` automatically. If it does, `top_packages.txt` and the run disagree about the list |
| **The usage scan** — exit 1, twice | more than 5% of the 1,500 could not be had, on the first try and again five minutes later. An outage. The counts would be missing users, so the job fails. The retry inside the job asked only for the packages it was still missing; a new start repeats everything, the ingest included, so wait until PyPI is well |
| **The usage scan** — "Could not download the package list" | `hugovk.dev` and `raw.githubusercontent.com` are both unreachable, so the scan has no list of packages to work on. Not the 5% rule, but an uncaught error ends with code 1 too, so the job does wait five minutes and ask once more before it fails |
| **The next data file** | `scripts/next_bundle.py` could not make it. It asks `check_run.py`'s questions again, so a run that got past the check step should get past this too; what is left is the usage scan (no `usage.json`, a scan made for other rows, or a `usage.csv` that is not the file the scan wrote), and the file it writes not reading back as what it wrote, which it then deletes. The step is before the upload, so **there is no `data-run` artifact**: what there is goes up as `INCOMPLETE-do-not-load`, and nothing can be loaded from it. The ingest and the scan were fine, but a new start repeats them, as it repeats everything |
| **The next data file** — nothing is made, on a trial | not a failure. The step says so in one line and the job goes on. A trial is for rehearsing the workflow, not for publishing |

### Data load

| it stops at | what it means |
|---|---|
| **Refuse anything but main** | the workflow was started from a branch |
| **Check run_id** | `run_id` is not digits |
| **Check the run is a successful Data run on main** | the ID is not a Data run, did not finish, did not succeed, or did not run on main |
| **Download the run** | that run has no `data-run` artifact: it failed, or its 30 days are up |
| **Check the files are there** | the artifact is not whole. A missing usage file is the one that matters most: without `usage.json` the loader would load the counts and *not* set to 0 the names this scan did not find, leaving an older scan's numbers in the table beside the new ones, and say nothing about it |
| **Check the files are there** — `next/breakrank.sqlite`, `next/latest.json` | a real load, or `only_last_check`. The run made no next data file: it was a trial, or nothing came out since the published file, or that step failed. Asked for here so that a missing file stops the job **before** the write, and not after it. A plain dry run does not ask for them |
| **Refuse a partial run for a real load or the last check** | the run was a trial. Dry-run it if you like; a real load takes the whole list, and so does `only_last_check` — a trial is never loaded, so no table holds its data file |
| **Guard** — "the host did not match" | `DATABASE_URL` and `EXPECTED_DB_HOST` disagree: the wrong environment, or the wrong URL in it |
| **Guard** — "the user did not match" | the URL is not `breakrank_load`'s. The owner's connection is for step 2 by hand, never for a workflow |
| **Guard** — "could not be read as a URL" | the secret is not a URL. Nothing of its value is printed, by design |
| **Check the run against the table** — `not_taken_back` | **step 2 was not run on this database.** The table still holds a verdict `taken_back.txt` withdraws |
| **Check the run against the table** — `row_differs` on `user_count` | **this run has already been loaded into this database.** The table now holds this scan's counts, which are not the published file's, so the check refuses until a new data file is published. Expected, and the reason a load cannot be repeated by accident |
| **Check the run against the table** — about 400 `row_differs`, every one of them in `user_count` and `alias_user_count` alone | the same thing, and what a second start of the same run looks like: **"already loaded", not damage.** The counts are the only thing a load writes that the published data file does not carry, so they are the only thing that can differ. Nothing is to be mended and nothing is to be reloaded. If you are here to repeat the **last** check, start again with `only_last_check: true`, which does not ask this question. A `row_differs` in anything else, or a `release_missing`, is the row below and not this |
| **Check the run against the table** — `release_missing`, `verdict_differs` | the table is not the one the published data file was built from. The wrong database, or rows changed outside the pipeline |
| **Load** — "the table has no model_run row 'path-length'" | the target is not a real copy of production. `--path-scores` writes scores under a `model_run` row that has to be there; it is written once, from the machine that trains |
| **Load** — "the usage scan is not finished" | `usage.json` has no `finished_at`: the scan ended on the 5% rule. That run cannot be loaded |
| **Load** — "the usage scan was made for another changes.csv" | the scan and the run in the artifact are not one pair |
| **Load** — "this is not the file the usage scan wrote", and `usage.json` "says None" | **a run made before `usage_sha256` existed cannot be loaded any more** (NOTES §48). Its `usage.json` has no `usage_sha256`, so nobody can say whether `usage.csv` is whole, and every name a cut-off file lacks would be set to 0 — which reads as "nobody imports it". `ml/db.py` (`load_scan`) refuses it: `None` is not the sha256 it computes. `--no-usage` would load it without any counts, and this workflow never passes that. There is nothing to mend; the run is made again |
| **Check the table against the new data file** | **THE LOAD IS ALREADY WRITTEN.** This step runs after it, on a real load or on its own with `only_last_check`, and it asks `check_table.py --no-run` whether the table holds `data/next/breakrank.sqlite`, row for row and release for release. **It fails for two different reasons, and they are not the same thing at all** — the next section tells them apart. Either way **the data file must not be published.** The reasons are in the step's log, and in full in `check_table_after.json`, which a failed job uploads as the artifact **`table-check`**, kept 30 days — with `check_table.json` from the check before the load beside it, when that one got that far |

A failed **Summary** step fails nothing: both are `continue-on-error`, because
a mistake in a summary must not turn a good run or a good load into a failed
one.

**A failed load leaves its reasons behind.** Both checks write every list in
full — `data/check_table.json` before the load, `data/check_table_after.json`
after it — and the runner is thrown away with them, so a job that failed
uploads whichever of the two exists as the artifact **`table-check`**, kept
30 days. The step holds no secret, and neither file carries anything of the
database but its answers.

When the last check **passes**, the summary says that the data file may be
published. On production that is the go-ahead for step 5 of the order above.

### The two reasons a last check fails

`check_table.py --no-run` writes `data/check_table_after.json` **only once
it has really compared the table with the file**: it connects first, reads
the table, and writes the file after. So an ended-in-1 with no file means
it never got as far as comparing. The step deletes any older one before it
runs, so the file that is there is this start's or there is none.

The summary reads exactly that, and says which of the two happened:

| | **the file and the table disagree** | **the check could not be made** |
|---|---|---|
| `check_table_after.json` | written, and in the **`table-check`** artifact | not written, and nothing to upload |
| what is known | the comparison was made, and the answer is no | **nothing.** Nobody yet knows whether they agree |
| why | the table does not hold what the file says was loaded into it | the script stopped before comparing — the database out of reach, most likely; an unreadable data file otherwise |
| what to do | **both sides look at it** before anything else is loaded or published. The lists are in `check_table_after.json` | **ask again**: start Data load with `only_last_check: true`, the same `run_id`, the same `target`. Then read the answer |

In both cases **the data file must not be published**, and in both cases a
real load's write stands: this check runs after the load and undoes nothing.
What is different is what you have learnt. A disagreement is a finding and
wants two people; a check that could not be made is an unanswered question
and wants one more start. Until `only_last_check` has passed, nothing is
known either way, and the file stays a candidate.

---

## What no step ever prints

The database URL, or any part of it. The guard says `ok`, or which of the
host and the user did not match, and never a value. `ml/db.py` and
`check_table.py` never print the URL themselves, but psycopg names the host
in its own text when a connection fails, and `ml/` is not this workflow's to
change — so the output of the two checks and the load is passed through the
same filter, which replaces the host, and the loader's log is filtered before
it is written, so the job summary carries no host either.
