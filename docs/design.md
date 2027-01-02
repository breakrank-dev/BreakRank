# Design

This page explains why BreakRank exists, the trade-offs behind its design,
the feedback that shaped it and what testing taught. Every number here comes
from the [research notebook](NOTES.md), the migrations in `db/migrations/`
or the evaluation records in [eval/verdicts.csv](eval/verdicts.csv) and
[eval/verdicts_41.csv](eval/verdicts_41.csv).

## Why this problem

When developers upgrade a dependency, release notes and API-diff tools list
many changes. Most of those changes do not affect a given project. In
BreakRank's data, 3.6% of changes in the training period (605 of 16,580) are
labelled used, meaning they touch a name that a scanned package uses.

Developers cannot easily tell which few changes matter. Upgrades are then
delayed, or they break in production. BreakRank ranks the changes of a
release by how likely they are to affect real code, so the few that matter
come first.

## Approach and trade-offs

**Static analysis instead of running package code.** BreakRank uses
[griffe](https://mkdocstrings.github.io/griffe/), a tool that reads Python
source as text and compares the public API of two versions. Nothing
downloaded from PyPI is ever imported or run. This is safe and fast, but it
misses behaviour that only shows at runtime.

**Import-based usage as the label.** A change is labelled "used" when one of
about 1,500 scanned packages imports or calls the changed name. Deriving
labels from existing data in this way, with no hand labelling, is called
distant supervision. It is cheap and it scales: the usage index holds 39,154
names. It is also a proxy, not proof that a build broke, and it misses many
method calls on objects.

**A simple rule ships instead of a machine-learning model.** The shipped
ranking lists the changes of a release by public import path, shortest
first. The rule is explainable and needs no retraining. The learned models
did not clear a pass mark fixed before the run, as described under
"Reviewer feedback" below.

**Time-based splits and a sealed holdout instead of random splits.** Models
are fitted on older releases and tested on newer ones, at several cut dates.
Releases from 28 July 2026 on are held back, unseen, for one final
evaluation. This is an honest test of how the ranking behaves on future
releases. The cost is less training data.

**Store facts, not sentences.** The pipeline writes structured facts about
each change into a JSONB column (`breakage.detail`), and the API composes
the sentence a user reads. The wording can change with an API deploy and
without rerunning the pipeline.

**A cautious fixer.** `breakrank-fix` shows a diff by default and writes
files only with `--apply`. It rewrites two kinds of change and only flags
the rest. It makes few rewrites, and the evaluation below shows why caution
is needed.

**A GitHub Action that is safe to add to any repository.** The Action never
runs code from the pull request or from the package being upgraded. The
example workflow skips pull requests from forks and asks only for read
access to contents and write access to pull request comments. The Action
never fails a build: its result is a comment.

**Free hosting tiers.** The website, API and database run on free tiers, so
the service costs nothing to run. The API sleeps when idle, and the first
request after a quiet period is slow.

## Reviewer feedback and what changed

A reviewer asked three questions in September 2026. Each one changed the
project.

### 1. Can the tool change the code, not only rank the changes?

The request was for a tool that changes code. The safety design was the
project's own response, not part of the request.

The response is `breakrank-fix`. It finds every line of a project that uses
a changed name and rewrites two kinds of change: a moved parameter and a
changed default. It rewrites code with libcst, a library that edits Python
source while keeping its formatting. It shows a reviewable diff by default,
changes files only with `--apply` and never edits silently. It works offline
and never runs package code.

The fixer was evaluated on 10 open-source projects, and two readers read 230
of its calls by hand. In all 230, the tool had named the right library
function. Of the 200 rewrites read, 6 were correct, 164 changed nothing, 19
changed the meaning of the call and 11 would fail under the new version.

Because of these numbers, version 0.2.0 has a stricter rule for rewriting
changed defaults. It pins an old default only when the call relied on that
value, the new default is a plain value too and the two differ, and it pins
all of a call's changed defaults or none. On the same projects it rewrites
105 calls where the first version rewrote 643. Most of the others are left
to the user, with the old and the new default listed. The two readers read
97 of the 105 by hand: 90 change nothing, 7 are correct, and none is unsafe
or wrong. For the last 60 of them the pass mark, at most 3 unsafe or wrong,
was written down before they were read.

One limit remains, and the pass rests on how it is read. All 7 correct
rewrites are one pin: tqdm's `ascii=False` against 4.68.2. The rule cannot
tell an intended change of a default from one in which the library takes
back its own mistake (tqdm 4.68.2, its issue 1760), and there the pin keeps
the mistaken behaviour. Under the criterion, which was fixed before the
reading, that is correct: the edited call does what the call did before the
upgrade. Counted as wrong, the four such calls among the last 60 would have
missed the mark by one. The research notebook (section 41.12) sets out both
readings. A check that flags or skips such a pin is on the roadmap.

### 2. Why LambdaRank, what else was tried, and what are the other models' metrics?

The response was a comparison under a rule fixed before each run. Every
comparison used seven cut dates and three metrics with 95% bootstrap
intervals:

- PR-AUC, the area under the precision-recall curve;
- precision@10, the share of the top 10 changes that are used;
- nDCG@20, a score for how well the top 20 are ordered.

The learned models were LightGBM LambdaRank (a model trained to order
lists), a LightGBM classifier and a logistic regression on the same 17
features. The simple baselines were every change alike, semantic-version
level, popularity, a prior by kind of change, and import path length.

Results:

- The path-length rule beats the popularity baseline at 13 of 13 cut dates,
  by 2.42× to 4.19× (median 3.58×). This counts 123 changes as used whose
  user the scan of September 2026 had missed. With the labels as they are
  it is 2.53× to 4.82× (median 4.05×) (NOTES §50.4).
- The 17-feature LambdaRank model reaches PR-AUC 0.289 against the rule's
  0.265 on the main time split. It is ahead at 4 of 7 dates. The pre-set
  bar (6 of 7 dates and 1.25×) was not met.
- Boosted trees are ahead of the logistic regression by a median of 1.2499×,
  against a pre-set bar of 1.25×, so no claim is made that trees capture
  structure a linear model cannot.

The rule ships, and the learned model is the fallback.

### 3. Does it run locally, offline or online, or only in a browser?

At the time, BreakRank ran only in a browser with a network connection. The
response was to ship the fixer with an offline data bundle: 21,452 changes
in 3,204 releases of 351 packages. The fixer runs as a command-line tool on
a developer's machine and as a GitHub Action on a pull request. The website
remains the online view.

## What testing taught us

**Migration 004: rows were merged silently.** A function that lost two
parameters produced two records with the same release, symbol and kind. The
unique constraint collapsed them and the second record was dropped without
an error. This affected about 7% of rows. Migration 004 added a `sub_target`
column, which holds the parameter or base-class name, and widened the unique
key.

**Migration 007: releases were marked analysed without proof.** A release
that the loader could not classify read "analysed" with zero changes, which
looks the same as "checked, and nothing broke". There were 232 such releases
on 9 Oct 2026. Migration 007 added an `unknown` status and made it the
default, and the site now says that such a release was not compared.

## Key decisions

The full log, with reasons and dates, is in [decisions.md](decisions.md).
The most important decisions are:

- Deploy in the first week, so that every later change is tested on a live system.
- Use numbered SQL migrations instead of a migration framework.
- Enforce idempotency in the database, so that a repeated load cannot duplicate rows.
- Store structured facts in the pipeline and compose sentences in the API (decision 4).
- Keep `/analyze` synchronous, and never run the model inside the API process (decision 6).
- Let the pipeline decide when a release is all clear (decision 15).
- Make `unknown` the default analysis status (decision 16).
- Ship the path-length rule, and list ties by name (decision 19).
- Run CI against a throwaway PostgreSQL, never the live database (decision 24).
- Release with fixed version tags that are never moved (decision 26).
