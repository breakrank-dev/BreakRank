# BreakRank's pull request bot

A GitHub Action. When a pull request changes a pinned version in a
requirements file (`redis==7.4.1` becomes `redis==8.0.0`), it runs
[`breakrank-fix`](../README.md#quick-start) for that upgrade on the pull
request's code and posts the result as one comment: which packages your code
is affected by, the fixer's report, and the edits it proposes as a diff.

It is released with the repository's version tags. Pin it to a tag such as
`v0.2.0`, never to `main` or a branch. What was tried on GitHub is under
"Tested" at the end.

## What it does

1. Reads the pull request's diff of the files matching `requirements-glob`
   and finds every package whose `name==X` line became `name==Y`.
2. For each one, makes a throwaway virtual environment and installs the old
   version `X` into it, from a wheel only and without its dependencies. The
   fixer reads the old signatures from there; no code of the package runs.
3. Runs `breakrank-fix <name> . --from X --to Y --env <that environment>
   --diff <a temporary file>`.
4. Posts one comment with a table (package, versions, file, result) and, for
   each package the fixer ran on, its report in a collapsed block, with the
   proposed edits in a second one when there are any. Later runs on the same pull request
   update that comment; a second one is never posted. Only a comment
   written by `github-actions[bot]` is updated, never a person's. If a later
   push removes every pin change, the comment is updated to say so.

The result of each package is one of four:

| Result | Meaning |
|---|---|
| no uses of the changed names found | the fixer found no line that names something the upgrade changes; its report is shown, since a file it could not read is listed there and is not checked |
| some lines in your code use changed names, see below | the report lists them, and the diff holds the edits the fixer can make |
| not fully checked: no wheel for the old version | the fixer found no use, but ran without the old version's signatures, so it can miss uses; its report is shown |
| could not run | with the reason: for example the package is not in BreakRank's data, or the new version is newer than the data holds |

## What it does not do

- It never changes your branch. The edits are suggestions to review and
  apply by hand. Applying them from the Action is possible future work, as
  a separate opt-in; it is not built.
- It never fails the check. Lines that use changed names are information,
  and an error of the bot itself goes to the job's log (and, where it can,
  into a short comment); the step always succeeds.
- It does not comment on pull requests from forks: their token cannot
  write. The example workflow below skips them.
- It sends your code nowhere. Everything runs inside your repository's own
  GitHub Actions run; the fixer works offline from a data file. The only
  network use is fetching the newest data file from this repository's
  releases (the one it carries is used when that fails), pip downloading
  the old version's wheel from your package index, and the GitHub API call
  that posts the comment.

## Limits

- Only `==` pins in requirements files are read. Ranges (`>=`, `~=`),
  `==1.*`, URLs, `-r`/`-c` and other option lines are ignored, and so are
  `pyproject.toml`, `poetry.lock`, `uv.lock` and other lock files.
- A requirements file lists what you wrote in it: if it is the output of
  `pip-compile` or `pip freeze`, pins of indirect dependencies are checked
  too, up to `max-packages`.
- Environment markers are not evaluated. A line with a marker is read as a
  plain pin; a package pinned to two versions in one file (one per marker)
  is skipped.
- A pin that moves to another file in the same pull request is seen as one
  pin removed and one added, not as a change.
- Only packages in BreakRank's data can be checked (`breakrank-fix --list`),
  and only up to the newest release it holds. Others get "could not run".
- The old version is installed from a wheel only, never built from source.
  When no wheel exists for the runner's Python, the fixer still runs but
  without the old signatures: the comment says edits may be missing, and a
  run that finds no use is reported as "not fully checked", never as clean.
- At most `max-packages` changed pins are checked in one run (10 unless you
  change it); the rest are named in the comment.
- The comment is kept under 60,000 characters. Longer reports and diffs are
  cut, the longest first, and say where.
- Each `breakrank-fix` run has five minutes; a longer one is "could not run".
- Linux runners only (`ubuntu-latest`).
- The fixer's own limits apply: see
  [Limitations](../README.md#limitations) in the main README.

## Using it

Copy this to `.github/workflows/breakrank.yml` in your repository:

```yaml
name: BreakRank

on:
  pull_request:
    paths:
      - "**/requirements*.txt"

permissions:
  contents: read
  pull-requests: write

concurrency:
  group: breakrank-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  breakrank:
    # No comment on pull requests from forks: their token cannot write.
    if: github.event.pull_request.head.repo.full_name == github.repository
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - uses: breakrank-dev/BreakRank/bot@v0.2.0
```

The tag is fixed: it is never moved, so the same workflow always runs the same code.

`fetch-depth: 0` is needed: the bot compares the pull request's head with
the commit it branched from, and a shallow checkout does not have it.

### Inputs

All optional.

| Input | Default | What it is |
|---|---|---|
| `requirements-glob` | `**/requirements*.txt` | The files read from the diff. Several globs may be given, separated by commas. Keep the workflow's `paths` in step with it. |
| `max-packages` | `10` | The most changed pins checked in one run. |
| `python-version` | `3.12` | The Python the old versions' wheels are chosen for. Use your project's. |
| `update-data` | `true` | Whether the newest data file is fetched before the run. Set it to `"false"` if you pin the action to a commit and want the data fixed as well: the run then reads the data file that version carries, and the same pull request gives the same answer however often it is run. |

For example:

```yaml
      - uses: breakrank-dev/BreakRank/bot@v0.2.0
        with:
          requirements-glob: "**/requirements*.txt, requirements/*.txt"
          python-version: "3.11"
```

## Trying it without GitHub

The script runs on any git repository and prints the comment instead of
posting it:

```bash
pipx install .        # in a clone of this repository: installs breakrank-fix
cd /path/to/your/project
python /path/to/BreakRank/bot/breakrank_bot.py --dry-run --base <commit> --head <commit>
```

`--fixer-command "python -m fixer"` names another way to start the fixer,
for a machine where the `breakrank-fix` launcher cannot run.

## How it is built

- `action.yml` is a composite action: it sets up Python, installs
  `breakrank-fix` with pipx from the action's own checkout (so the fixer and
  the bot are always the same version), and runs `breakrank_bot.py`.
- `breakrank_bot.py` uses the Python standard library only, and calls git,
  pip, `breakrank-fix` and `gh`.
- It never reads meaning from the fixer's printed report, whose wording is
  not a fixed format. The result comes from the exit code (0, 1 or 2), the
  proposed edits from the file `--diff` writes, and the report is shown as
  it is.
- The workflow must trigger on `pull_request`, never `pull_request_target`:
  the latter would run with write rights on code from a fork.
- Its tests are in `tests/test_bot.py` and cover the pure functions: reading
  pins from a diff, exit codes to results, building and cutting the comment.

## Tested

On the test repository `breakrank-bot-demo`:

- A pin change posted one comment with the report and the proposed edits.
- The next push updated the same comment.
- A pull request changing only code did not trigger a run.
- django 4.2 -> 5.0 gave "could not run": django is not in the data.
- A Dependabot pull request (redis 7.4.1 -> 8.2.0) got its comment with the
  default token permissions. The result was "could not run", because 8.2.0
  is newer than the data holds.
- The check stayed green every time.
