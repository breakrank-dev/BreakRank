# BreakRank

**Ranks Python dependency breaking changes by real-world impact.**

[![CI](https://github.com/breakrank-dev/BreakRank/actions/workflows/ci.yml/badge.svg)](https://github.com/breakrank-dev/BreakRank/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![Latest release](https://img.shields.io/github/v/tag/breakrank-dev/BreakRank?label=release)](https://github.com/breakrank-dev/BreakRank/tags)

A tool such as griffe (a static analyser that compares two versions of a
Python package) can list every API change of a release: 134 for redis 8.0.0
alone. Most of them concern names a given project never uses. BreakRank
ranks them, and checks its ranking against labels derived automatically by
statically analysing 1,500 downstream packages, with no hand labelling.

- **Website:** https://break-rank.vercel.app
- **API docs:** https://breakrank.onrender.com/docs

## The problem

Your project imports forty libraries you did not write. They get updated.
Sometimes an update deletes a function, or makes an optional parameter
required, and your code breaks at 3 a.m. with a red CI run and nobody
knowing why.

[Dependabot](https://docs.github.com/code-security/dependabot) tells you a new
version exists. It does not tell you whether that version will break you.

[griffe](https://mkdocstrings.github.io/griffe/) goes further: give it two
versions of a library and it lists every difference in the public API. That
is accurate and useful. The problem is the volume: 134 differences for redis
8.0.0, and 2,296 for one release of sglang. In BreakRank's data, 3.6% of
changes in the training period (605 of 16,580) are labelled used, meaning
they touch a name that a scanned package uses. When a tool warns you two
hundred times, you stop reading it.

**BreakRank is the ranking layer on top.**

### Why it matters

Release notes and API-diff tools list many changes, and most of them do not
affect a given project. Developers cannot easily tell which few matter, so
upgrades are delayed or break in production. Ranking the changes by how
likely they are to affect real code puts the few that matter first.

## How it works

```
Track A: the 500 most-downloaded packages, their newest releases
         → download sdists → griffe → candidate changes
Track B: top 1,500 packages, latest version
         → AST scan → which symbols the ecosystem actually uses

A + B → automatic labels → rankers compared on a time split → live API
                                                            → offline fixer
```

The label is computed, not hand-written: *does any downstream package in the
top 1,500 import or call this symbol?* That is a **proxy** for "this broke
someone", not the same thing (see Limitations). Rankers are compared on a
time split: they are fitted on older releases and tested on newer ones.

**What ships:** each release's changes are listed by how short their public
import path is, shortest first. On releases published before 28 July 2026,
that rule beats a popularity baseline at every evaluation date. A learned
ranker (LightGBM LambdaRank, a model trained to order lists) did not beat
the rule, so the rule ships. Changes at the same depth are listed in no
particular order. Releases from 28 July 2026 on are held back, unseen, for
the final evaluation.

## Results

| Measure | Result |
|---|---|
| Offline dataset | 21,452 changes in 3,204 releases of 351 packages |
| Usage index | 39,154 names from about 1,500 packages |
| Live database (as of 18 Oct 2026) | 25,490 changes; 3,851 releases held |
| Shipped rule against the popularity baseline | Ahead at 13 of 13 cut dates, by 2.42× to 4.19× (median 3.58×) |
| Learned LambdaRank model (17 features) against the rule | PR-AUC 0.289 against 0.265; ahead at 4 of 7 dates; the pre-set bar (6 of 7 dates and 1.25×) was not met |
| Boosted trees against logistic regression | Median 1.2499×, against a pre-set bar of 1.25× |
| Fixer, locating uses (10 projects) | 230 of 230 calls read by hand named the right library function |
| Fixer 0.1, rewrites (200 of 643 read by hand) | 6 correct, 164 no-op, 19 unsafe, 11 wrong |
| Fixer 0.2, rewrites (97 of 105 read by hand) | 7 correct, 90 no-op, 0 unsafe, 0 wrong |

PR-AUC is the area under the precision-recall curve; higher is better. The
full method and every run are in the [research notebook](docs/NOTES.md)
(sections 34 to 36, 38.18 and 41), and the hand-read verdicts are in
[docs/eval/verdicts.csv](docs/eval/verdicts.csv) and
[docs/eval/verdicts_41.csv](docs/eval/verdicts_41.csv). The 7 correct
rewrites of 0.2 are one pin with a known limit (see Limitations).

## Quick start

**Website.** Pick a package and version at https://break-rank.vercel.app to
see its breaking changes in order, or paste a `requirements.txt` on the
[/analyse](https://break-rank.vercel.app/analyse) page to check every pinned
(`==`) package at once.

**Command line.** `breakrank-fix` lists the lines of your project that use a
changed name and prints the mechanical fixes as a diff. It works offline and
writes nothing unless you add `--apply`.

```bash
pipx install "git+https://github.com/breakrank-dev/BreakRank.git@v0.2.0"
breakrank-fix redis --to 8.0.0 --env .venv   # run inside your project; --env is its virtual environment
breakrank-fix --list                         # the packages the tool holds
```

**GitHub Action.** It comments on pull requests that change a pinned version.
It suggests edits and never changes the branch. The full workflow file and
its limits are in [bot/README.md](bot/README.md).

```yaml
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: breakrank-dev/BreakRank/bot@v0.2.0
```

## Architecture

```mermaid
flowchart LR
    PyPI --> Pipeline["Pipeline: griffe diff + usage index"]
    Pipeline --> DB[(PostgreSQL)]
    DB --> API[FastAPI]
    API --> Web[Website]
    Pipeline --> Bundle["Offline data bundle"]
    Bundle --> CLI["CLI: breakrank-fix"]
    CLI --> Action["GitHub Action"]
```

## Design and decisions

Key trade-offs:

- Static analysis instead of running package code: safe and fast, but it misses behaviour that only shows at runtime.
- A simple, explainable rule ships, because the learned models did not clear a bar fixed before the run.
- Evaluation is split by time, with a sealed holdout: an honest test of the future, at the cost of less training data.
- The fixer shows a diff by default, and the Action never runs package code and never fails a build.

Reviewer feedback that shaped the project:

- Asked for the tool to change code, not only rank changes. The response was `breakrank-fix`, with a reviewable diff as its safety design.
- Asked why LambdaRank and what else was tried. The response was a comparison under rules fixed before each run; the rule ships.
- Asked whether it runs locally and offline. The response was an offline data bundle, used by the CLI and the GitHub Action.

What testing caught:

- Migration 004: about 7% of rows were being merged silently; a `sub_target` column now keeps them apart.
- Migration 007: 232 releases read "analysed" without proof; `unknown` is now the default status.

More in [docs/design.md](docs/design.md) and the [decision log](docs/decisions.md).

## Limitations

- The training label is a proxy: "a downstream package references this
  symbol", not "this change actually broke a build".
- Usage counts come from import statements, so the scan sees module-level
  symbols far better than methods called on objects. It follows only the
  module names that had a change in the data on the day it was made (early
  September 2026): `attr` was one of them and `attrs` was not. A count of
  zero means "not seen in the scan", not "nobody uses it" (NOTES §45.8).
- Coverage is limited to packages that publish source distributions. Code
  that is only there compiled is compared by its stub files; a package
  without them (hf-xet) is marked as not analysed.
- In the data up to 19 Sep 2026, 67 releases of 22 packages have a wrong or
  incomplete result, most of them because the files that were compared are
  not the ones pip installs (ruff, pymupdf and pycryptodome among them). The
  next data update corrects them; they are listed in
  `ml/ingest/taken_back.txt` (NOTES §45).
- Some changes in classes that inherit are missed. The comparison looks at
  each object of the old version once, at the first place it is reached by.
  If a class that inherited a method or a setting has its own now, that is
  found only when this class comes first. A second run over 5,850 releases,
  with the files read in reverse order, found 70 true changes that the data
  lacks: 48 are new values of class attributes, 14 are about the parameters
  of a function (NOTES §45.8). Others may be missed in both orders.
- Python only, for now.
- 149 of the 500 packages failed in the ingest for lack of memory, and the
  usage scan covers the latest release of about 1,500 packages only.
- A release for an older line, published under a lower version than the
  newest one in the data, is not analysed: pydantic 1.10.27 came out when
  the data already had 2.13.5. The run that updates the data lists them; on
  28 December 2026 there were 68, of 13 of the 500 packages.
- The usage labels of the releases before 28 July 2026 have gaps: 123
  changes had a user in September 2026 that the scan of that month did not
  find, beside 605 that carry the label. The range under Results counts the
  123 as used. With the labels as they are it is 2.53× to 4.82× (median
  4.05×), and the rule is ahead at 13 of 13 dates either way (NOTES §50.4).
- The ranking figures are measured on releases before 28 July 2026. Later
  releases are held back for one final evaluation, so no figure on unseen
  data is given yet.
- The path-length rule cannot order changes at the same depth, and it fails
  for a name that is deep but widely used. The cryptography 47.0.0 preset on
  the site shows such a case.
- `breakrank-fix`: in all 230 calls that were read by hand, the tool had
  named the right library function. Since 0.2.0 it rewrites much less: on the
  10 evaluation projects, 105 calls where 0.1 rewrote 643. Most of the others
  are left to you, with the old and the new default listed. Of the 105, 97
  were read by hand: 90 change nothing, 7 keep the old behaviour, and none
  changes the meaning of the call or fails (NOTES §41.12). All 7 are one pin,
  and it shows a limit: the tool cannot tell an intended change of a default
  from one in which the library takes back its own mistake (tqdm 4.68.2, its
  issue 1760), and there the pin keeps the mistaken behaviour. It only prints
  a diff, and nothing is written without `--apply`.

## Data freshness

The data runs up to 19 Sep 2026: the newest release in the offline bundle
has that date.

## Roadmap

- A check that flags or skips a pin when the new default is a return to an earlier one (see Limitations).
- A separate exit code for unreadable files.
- Nightly data updates, with a "data updated on" date on the site.
- A catch-up run for the packages that failed in the ingest.
- Releases for older lines, published under a lower version than the newest one in the data (see Limitations).
- Compare an inherited member in every class that has it, so that no change depends on the order the files are read in (see Limitations).
- A new usage scan that follows every module name in the data.
- The GitHub Action downloading fresh data from a release asset.
- Later: GitHub Marketplace listing, more than 500 packages, lock-file support and an always-on API.

## Local development

On Windows, use Git Bash. You need Python 3.12 and Node.js.

**Pipeline**

```bash
git clone https://github.com/breakrank-dev/BreakRank.git && cd BreakRank
python -m venv .venv && source .venv/bin/activate   # Windows: source .venv/Scripts/activate
python -m pip install -r requirements.txt
python scripts/day1_check.py       # verify the environment
python scripts/day1_demo.py        # end to end on 6 packages
```

On macOS, LightGBM needs `brew install libomp` first.

**API and website**

```bash
python -m pip install -r requirements-dev.txt
cp .env.example .env               # then put your DATABASE_URL in .env
uvicorn api.main:app --reload      # http://127.0.0.1:8000/docs
cd web && npm install
cp .env.example .env.local         # points the site at the live API
npm run dev                        # http://localhost:3000
```

`python -m pytest` runs the tests against the database in `DATABASE_URL`;
CI uses a throwaway PostgreSQL instead. `python -m db.apply_migrations`
changes the database, so run it only when you mean to.

## Deployment

- Website: Vercel (deploys from `main`)
- API: Render free tier (deploys from `main`)
- Database: PostgreSQL on Neon

A Dockerfile is kept in the repository root for local container runs.

## Credit

The candidate changes come from [**griffe**](https://mkdocstrings.github.io/griffe/),
an open-source tool by the mkdocstrings project. BreakRank does not detect
API changes; griffe does. BreakRank decides **which of those changes matter**.

## Licence and security

Package sources are downloaded from PyPI, analysed and discarded; only
derived signatures and counts are stored. No third-party source code is
redistributed. The project is MIT licensed: see [LICENSE](LICENSE). To
report a vulnerability, see [SECURITY.md](SECURITY.md). Release notes are in [CHANGELOG.md](CHANGELOG.md).
