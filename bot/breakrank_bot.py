"""
BreakRank's pull request bot (NOTES §38.5): when a pull request changes a
`name==X` pin to `name==Y` in a requirements file, run `breakrank-fix` for
that upgrade on the project and post the result as ONE comment.

    python bot/breakrank_bot.py
        inside a `pull_request` run of GitHub Actions: the base and head
        commits, the pull request's number and the repository are read
        from GITHUB_EVENT_PATH and GITHUB_REPOSITORY; the comment is
        posted or updated with `gh api` (GH_TOKEN).
    python bot/breakrank_bot.py --dry-run --base <commit> --head <commit>
        in any git repository: the comment is printed, nothing is posted.

Three rules this file keeps:

  * The fixer's printed report is never read for meaning. The result is
    the exit code (0 no use of a changed name found, 1 lines flagged or
    rewritten, 2 could not run), the proposed edits are the file written
    by `--diff`, and the report is shown as it is in a code block.
  * The old version is installed for `--env` from a wheel only, without
    dependencies (`pip install --only-binary=:all: --no-deps`), so no
    code of the package runs. When that fails the fixer runs without
    `--env` and the comment says edits may be missing.
  * It always exits 0. Nothing is written to the branch.

Standard library only; it calls git, pip, breakrank-fix and gh. Python 3.9
or later, since it runs with the project's interpreter.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import traceback

MARKER = "<!-- breakrank-bot -->"
BOT_LOGIN = "github-actions[bot]"   # who comments with github.token
COMMENT_LIMIT = 60_000          # GitHub refuses a comment over 65,536
DEFAULT_GLOB = "**/requirements*.txt"
DEFAULT_MAX_PACKAGES = 10
FIXER = "breakrank-fix"
FIXER_TIMEOUT = 300             # seconds, per breakrank-fix run
INSTALL_TIMEOUT = 300           # seconds, per venv and per pip install
REASON_CUT = 300                # the "could not run" reason in the table

CLEAN, FLAGGED, FAILED = "clean", "flagged", "failed"
RESULT_TEXT = {
    CLEAN: "no uses of the changed names found",
    FLAGGED: "some lines in your code use changed names, see below",
    FAILED: "could not run",
}
# Exit code 0 without the old version read is not a clean result: the
# fixer finds fewer uses without the old signatures.
NOT_FULLY_CHECKED = "not fully checked: no wheel for the old version"
UNREAD_NOTE = ("Files the fixer could not read are listed in the report and "
               "are not checked.")
NO_ENV_NOTE = ("the old version could not be installed from a wheel, so its "
               "signatures were not read and edits may be missing")


# --------------------------------------------------------------- the pins

@dataclasses.dataclass(frozen=True)
class Change:
    name: str                   # normalised, as pip compares names
    old: str
    new: str
    files: tuple[str, ...]      # every requirements file with this change


def normalise(name: str) -> str:
    """PEP 503: lower case, runs of `-`, `_` and `.` as one `-`."""
    return re.sub(r"[-_.]+", "-", name).lower()


_PIN = re.compile(
    r"^([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)"   # the name
    r"\s*(?:\[[^\]]*\])?"                                # extras
    r"\s*==\s*([A-Za-z0-9][A-Za-z0-9.!+_-]*)$")          # one exact version


def parse_pin(line: str) -> tuple[str, str] | None:
    """(normalised name, version) of a `name==version` line, or None for
    everything else: comments, -r/-c and other option lines, URLs, other
    specifiers (`>=`, `~=`, `===`, `==1.*`, `==1.0,<2`). A trailing
    comment, `--hash` options, a line continuation and an environment
    marker are dropped before the line is read."""
    text = line.strip()
    if not text or text[0] in "#-":
        return None
    text = re.sub(r"(^|\s)#.*$", "", text)        # a comment
    text = re.split(r"\s--", text)[0]             # --hash=... and the like
    text = text.rstrip("\\").partition(";")[0]    # continuation, marker
    found = _PIN.match(text.strip())
    if not found:
        return None
    return normalise(found.group(1)), found.group(2)


def glob_regex(glob: str) -> re.Pattern[str]:
    """A path glob as git and GitHub read it: `**/` any directories or
    none, `*` and `?` inside one path component."""
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def matches(path: str, globs: str) -> bool:
    """Whether the path matches one of the globs (separated by commas or
    new lines)."""
    path = path.replace("\\", "/")
    return any(glob_regex(g.strip()).match(path)
               for g in re.split(r"[,\n]", globs) if g.strip())


_HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")


def _path(header: str) -> str | None:
    """The path of a `--- a/x` or `+++ b/x` line; None for /dev/null."""
    text = header[4:].rstrip("\t\r")
    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1]
    if text == "/dev/null":
        return None
    return text[2:] if text[:2] in ("a/", "b/") else text


def parse_diff(diff: str) -> list[tuple[str, list[str], list[str]]]:
    """A unified diff as (path, removed lines, added lines) per file.
    Hunks are walked by the line counts of their `@@` headers, so a
    removed line that itself starts with `--` is never taken for a file
    header."""
    files: list[tuple[str, list[str], list[str]]] = []
    old_path = new_path = None
    removed: list[str] = []
    added: list[str] = []
    left = right = 0            # lines still owed by the current hunk

    def close() -> None:
        path = new_path or old_path
        if path and (removed or added):
            files.append((path, list(removed), list(added)))

    for line in diff.split("\n"):
        line = line.rstrip("\r")
        if left > 0 or right > 0:
            if line.startswith("-") and left > 0:
                removed.append(line[1:])
                left -= 1
                continue
            if line.startswith("+") and right > 0:
                added.append(line[1:])
                right -= 1
                continue
            if line.startswith(" ") or line == "":
                left, right = max(left - 1, 0), max(right - 1, 0)
                continue
            if line.startswith("\\"):   # "\ No newline at end of file"
                continue
            left = right = 0            # not a hunk line: the hunk is over
        if line.startswith("diff --git "):
            close()
            old_path = new_path = None
            removed, added = [], []
        elif line.startswith("--- "):
            old_path = _path(line)
        elif line.startswith("+++ "):
            new_path = _path(line)
        else:
            hunk = _HUNK.match(line)
            if hunk:
                left = int(hunk.group(1) or 1)
                right = int(hunk.group(2) or 1)
    close()
    return files


def changed_pins(diff: str, globs: str = DEFAULT_GLOB) -> list[Change]:
    """The packages whose `name==X` became `name==Y`, X and Y different,
    in a file matching the globs; in the diff's order. A pin only added
    or only removed is no change. A name pinned to more than one version
    on either side of one file (two markers, say) is left out: the bot
    cannot tell which line became which. The same change in several files
    is one Change listing them all."""
    merged: dict[tuple[str, str, str], list[str]] = {}
    for path, removed, added in parse_diff(diff):
        if not matches(path, globs):
            continue
        before: dict[str, set[str]] = {}
        after: dict[str, set[str]] = {}
        for lines, pins in ((removed, before), (added, after)):
            for line in lines:
                pin = parse_pin(line)
                if pin:
                    pins.setdefault(pin[0], set()).add(pin[1])
        for name, old in before.items():
            new = after.get(name)
            if new is None or len(old) != 1 or len(new) != 1 or old == new:
                continue
            key = (name, next(iter(old)), next(iter(new)))
            files = merged.setdefault(key, [])
            if path not in files:
                files.append(path)
    return [Change(name, old, new, tuple(files))
            for (name, old, new), files in merged.items()]


# -------------------------------------------------------------- one result

@dataclasses.dataclass
class Result:
    change: Change
    status: str                 # CLEAN, FLAGGED or FAILED
    reason: str = ""            # why, when FAILED
    stdout: str = ""            # the fixer's report, shown as it is
    diff: str = ""              # the file --diff wrote
    env_installed: bool = True  # False: run without --env


def last_line(text: str) -> str:
    """The last non-empty line of a text, or ''."""
    for line in reversed(text.splitlines()):
        if line.strip():
            return line.strip()
    return ""


def classify(exit_code: int | None, stderr: str = "") -> tuple[str, str]:
    """(status, reason) from the fixer's exit code alone. 2, any other
    code and no code at all (a crash, a timeout) are "could not run"; the
    reason is the last non-empty line of stderr."""
    if exit_code == 0:
        return CLEAN, ""
    if exit_code == 1:
        return FLAGGED, ""
    reason = last_line(stderr)
    if exit_code != 2:
        code = "no exit code" if exit_code is None else f"exit code {exit_code}"
        reason = f"{code}: {reason}" if reason else code
    return FAILED, reason or "breakrank-fix gave no reason"


# -------------------------------------------------------------- the comment

def fence(text: str, language: str = "") -> str:
    """The text in a code block whose fence is longer than any run of
    backticks inside it, so nothing in the text can close the block."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    ticks = "`" * max(3, longest + 1)
    return f"{ticks}{language}\n{text.rstrip()}\n{ticks}"


def cell(text: str) -> str:
    """Text made safe for one cell of a Markdown table."""
    text = " ".join(text.split())
    for char in "\\`|<>*_[]":
        text = text.replace(char, "\\" + char)
    return text


def cut(text: str, keep: int) -> str:
    """The text cut to about `keep` characters at a line end, with a line
    saying how much was cut; unchanged when it already fits."""
    if len(text) <= keep:
        return text
    notice = ("[cut here by breakrank-bot to keep the comment under GitHub's "
              "size limit: {} of {:,} characters shown; run the command at "
              "the end of this comment for all of it]")
    room = max(keep - len(notice) - 20, 0)
    head = text[:room]
    if "\n" in head:
        head = head[:head.rindex("\n")]
    return (head + "\n" if head else "") + notice.format(f"{len(head):,}",
                                                         len(text))


def caps(lengths: list[int], budget: int) -> int:
    """The length every block is cut to so that all fit in the budget:
    the longest blocks are shortened first, the short ones stay whole."""
    budget = max(budget, 0)
    if sum(lengths) <= budget:
        return max(lengths, default=0)
    ordered = sorted(lengths)
    used = 0
    for i, length in enumerate(ordered):
        remaining = len(ordered) - i
        if used + length * remaining > budget:
            return (budget - used) // remaining
        used += length
    return ordered[-1]


def local_command(change: Change) -> str:
    return (f"{FIXER} {change.name} . --from {change.old} --to {change.new} "
            "--env .venv")


def _render(results: list[Result], skipped: list[Change], max_packages: int,
            cap: int | None) -> str:
    def block(text: str) -> str:
        return text if cap is None else cut(text, cap)

    lines = [MARKER, "## BreakRank: pinned upgrades in this pull request", "",
             "| Package | Version | Requirements file(s) | Result |",
             "|---|---|---|---|"]
    for r in results:
        c = r.change
        result = RESULT_TEXT[r.status]
        if r.status == FAILED:
            reason = r.reason if len(r.reason) <= REASON_CUT \
                else r.reason[:REASON_CUT - 1] + "…"
            result += f": {cell(reason)}"
        elif not r.env_installed:
            result = NOT_FULLY_CHECKED if r.status == CLEAN \
                else f"{result} ({NO_ENV_NOTE})"
        files = ", ".join(cell(f) for f in c.files)
        lines.append(f"| {cell(c.name)} | {cell(c.old)} -> {cell(c.new)} | "
                     f"{files} | {result} |")
    if skipped:
        names = ", ".join(cell(c.name) for c in skipped[:30])
        if len(skipped) > 30:
            names += f" and {len(skipped) - 30} more"
        lines += ["", f"{len(skipped)} more changed pin(s) were skipped, "
                      f"since max-packages is {max_packages}: {names}."]
    if any(r.status != FAILED for r in results):
        lines += ["", UNREAD_NOTE]
    for r in results:
        if r.status == FAILED:      # no report: the reason is in the table
            continue
        c = r.change
        lines += ["", f"### {cell(c.name)} {cell(c.old)} -> {cell(c.new)}", ""]
        if not r.env_installed:
            lines += [f"Note: {NO_ENV_NOTE}.", ""]
        lines += ["<details>", "<summary>Report</summary>", "",
                  fence(block(r.stdout), "text"), "", "</details>"]
        if r.diff.strip():
            lines += ["", "<details>",
                      "<summary>Proposed edits (not applied, review each one)"
                      "</summary>", "",
                      fence(block(r.diff), "diff"), "", "</details>"]
    lines += ["", "---",
              "The edits are suggestions: nothing was changed in this branch. "
              "To run the same check locally, install `breakrank-fix` "
              "(`pipx install .` in a clone of "
              "[BreakRank](https://github.com/breakrank-dev/BreakRank)) and "
              "run it in the project, where `--env` is a virtual environment "
              "that still has the old version installed:", "",
              fence("\n".join(local_command(r.change) for r in results)
                    or f"{FIXER} <package> . --from <old> --to <new> "
                       "--env .venv", "bash")]
    return "\n".join(lines) + "\n"


def build_comment(results: list[Result], skipped: list[Change] | None = None,
                  max_packages: int = DEFAULT_MAX_PACKAGES,
                  limit: int = COMMENT_LIMIT) -> str:
    """The one comment, never longer than `limit`: when it would be, the
    longest report and diff blocks are cut first, each saying so."""
    skipped = skipped or []
    body = _render(results, skipped, max_packages, None)
    if len(body) <= limit:
        return body
    lengths = [len(text) for r in results if r.status != FAILED
               for text in (r.stdout, r.diff) if text.strip()]
    fixed = len(body) - sum(lengths)
    body = _render(results, skipped, max_packages,
                   caps(lengths, limit - fixed - 200))
    if len(body) > limit:       # the table alone is too long: a plain cut
        notice = ("\n\n[breakrank-bot cut this comment here to keep it under "
                  "GitHub's size limit]\n")
        body = body[:max(limit - len(notice), 0)] + notice
    return body[:limit]


def no_change_comment() -> str:
    return (f"{MARKER}\n## BreakRank: pinned upgrades in this pull request\n\n"
            "No pinned versions change in this pull request any more, so "
            "there is nothing to check. Nothing was changed in this branch.\n")


def error_comment(error: BaseException) -> str:
    return (f"{MARKER}\n## BreakRank: pinned upgrades in this pull request\n\n"
            f"The bot stopped on an error it did not expect "
            f"({cell(type(error).__name__)}); the details are in the job's "
            "log. Nothing was checked and nothing was changed in this "
            "branch.\n")


# ------------------------------------------- git, pip, breakrank-fix and gh

def log(message: str) -> None:
    print(f"breakrank-bot: {message}", file=sys.stderr, flush=True)


def call(command: list[str], cwd: str | None = None, timeout: int = 120,
         stdin: str | None = None) -> subprocess.CompletedProcess:
    """One command, never through a shell; its output as UTF-8 text."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    return subprocess.run(command, cwd=cwd, input=stdin, capture_output=True,
                          text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, env=env)


def git_diff(project: str, base: str, head: str) -> str:
    """What the pull request changes: head against its merge base with the
    base commit, or against the base commit itself when the history at
    hand has no merge base (a shallow checkout)."""
    common = ["git", "-c", "core.quotepath=off", "diff", "--no-color",
              "--no-ext-diff", "--no-renames", "--unified=0"]
    done = call(common + [f"{base}...{head}", "--"], cwd=project)
    if done.returncode != 0:
        log(f"no merge base of {base} and {head} ({last_line(done.stderr)}); "
            "comparing the two commits directly")
        done = call(common + [base, head, "--"], cwd=project)
    if done.returncode != 0:
        raise RuntimeError(f"git diff failed: {last_line(done.stderr)}")
    return done.stdout


def install_old(change: Change, venv: pathlib.Path) -> bool:
    """A venv holding the old version, installed from a wheel only and
    without dependencies. False when it could not be made: no wheel for
    this interpreter, no network, no pip."""
    try:
        done = call([sys.executable, "-m", "venv", str(venv)],
                    timeout=INSTALL_TIMEOUT)
        if done.returncode != 0:
            log(f"{change.name}: venv failed: {last_line(done.stderr)}")
            return False
        python = venv / "bin" / "python"
        if not python.exists():
            python = venv / "Scripts" / "python.exe"
        done = call([str(python), "-m", "pip", "install",
                     "--only-binary=:all:", "--no-deps", "--no-input",
                     "--disable-pip-version-check",
                     f"{change.name}=={change.old}"], timeout=INSTALL_TIMEOUT)
        if done.returncode != 0:
            log(f"{change.name}=={change.old}: no wheel installed: "
                f"{last_line(done.stderr)}")
            return False
        return True
    except (OSError, subprocess.SubprocessError) as e:
        log(f"{change.name}=={change.old}: no wheel installed: "
            f"{type(e).__name__}: {e}")
        return False


def run_fixer(change: Change, project: str, work: pathlib.Path,
              fixer: list[str] | None = None) -> Result:
    """One breakrank-fix run for one changed pin. `fixer` is the command
    that starts the tool, when it is not `breakrank-fix` on the PATH."""
    work.mkdir(parents=True, exist_ok=True)
    venv = work / "venv"
    diff_file = work / "edits.diff"
    installed = install_old(change, venv)
    command = (fixer or [FIXER]) + [change.name, project,
                                    "--from", change.old, "--to", change.new]
    if installed:
        command += ["--env", str(venv)]
    command += ["--diff", str(diff_file)]
    log("running " + " ".join(command))
    try:
        done = call(command, timeout=FIXER_TIMEOUT)
    except subprocess.TimeoutExpired:
        return Result(change, FAILED, f"breakrank-fix did not finish in "
                      f"{FIXER_TIMEOUT // 60} minutes", env_installed=installed)
    except OSError as e:
        return Result(change, FAILED, f"breakrank-fix could not be started "
                      f"({e.strerror or type(e).__name__}); is it installed?",
                      env_installed=installed)
    if done.stderr.strip():
        log(f"{change.name}: stderr of breakrank-fix:\n{done.stderr.rstrip()}")
    status, reason = classify(done.returncode, done.stderr)
    diff = ""
    if status == FLAGGED and diff_file.is_file():
        diff = diff_file.read_text(encoding="utf-8", errors="replace")
    return Result(change, status, reason, done.stdout, diff, installed)


def gh_api(arguments: list[str], body: str | None = None) -> str:
    stdin = None
    if body is not None:
        arguments = arguments + ["--input", "-"]
        stdin = json.dumps({"body": body})
    done = call(["gh", "api"] + arguments, stdin=stdin)
    if done.returncode != 0:
        raise RuntimeError(f"gh api failed: {last_line(done.stderr)}")
    return done.stdout


def own_comment(comments: list[dict]) -> int | None:
    """The id of the first comment that starts with the marker AND was
    written by github-actions[bot], or None. A person's comment holding
    the marker is never the bot's, so it is never edited."""
    for comment in comments:
        body = comment.get("body") or ""
        login = (comment.get("user") or {}).get("login") or ""
        if body.startswith(MARKER) and login == BOT_LOGIN:
            return int(comment["id"])
    return None


def find_comment(repo: str, number: int) -> int | None:
    """The id of the bot's comment on the pull request, or None."""
    # One JSON object per comment, each on one line (tojson): the id, the
    # author and the start of the body, which is all own_comment reads.
    out = gh_api(["--paginate",
                  f"repos/{repo}/issues/{number}/comments?per_page=100",
                  "--jq", ".[] | {id, user: {login: .user.login}, "
                          f'body: ((.body // "")[0:{len(MARKER)}])}} | tojson'])
    return own_comment([json.loads(line) for line in out.splitlines()
                        if line.strip()])


def post(repo: str, number: int, body: str, create: bool = True) -> None:
    """Update the bot's comment, or post it when there is none and
    `create` allows it. Never a second comment."""
    found = find_comment(repo, number)
    if found is not None:
        gh_api(["-X", "PATCH", f"repos/{repo}/issues/comments/{found}"], body)
        log(f"comment {found} updated")
    elif create:
        gh_api(["-X", "POST", f"repos/{repo}/issues/{number}/comments"], body)
        log("comment posted")


# ------------------------------------------------------------------ the run

@dataclasses.dataclass
class Target:
    base: str
    head: str
    repo: str = ""              # owner/name; empty in a dry run
    number: int = 0             # the pull request
    can_comment: bool = False   # False: a dry run, or a fork's pull request


def target_from_event() -> Target | None:
    """The pull request of this GitHub Actions run, or None when the run
    is not for one."""
    path = os.environ.get("GITHUB_EVENT_PATH", "")
    if not path or not os.path.isfile(path):
        log("GITHUB_EVENT_PATH is not set: outside GitHub Actions, give "
            "--dry-run --base <commit> --head <commit>")
        return None
    with open(path, encoding="utf-8") as f:
        pull = json.load(f).get("pull_request")
    if not pull:
        log("this run is not for a pull request (the workflow must trigger "
            "on pull_request); nothing to do")
        return None
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    from_repo = ((pull["head"].get("repo") or {}).get("full_name") or "")
    same = bool(repo) and from_repo.lower() == repo.lower()
    if not same:
        log(f"the pull request comes from a fork ({from_repo or 'deleted'}): "
            "no comment is posted; the result is printed here instead")
    return Target(pull["base"]["sha"], pull["head"]["sha"], repo,
                  int(pull["number"]), same)


def check(target: Target, project: str, globs: str, max_packages: int,
          fixer: list[str] | None = None) -> int:
    changes = changed_pins(git_diff(project, target.base, target.head), globs)
    if not changes:
        log("no pinned version changes in files matching " + globs)
        if target.can_comment:
            post(target.repo, target.number, no_change_comment(), create=False)
        else:
            print("No pinned versions changed: no comment would be posted.")
        return 0
    todo, skipped = changes[:max_packages], changes[max_packages:]
    results = []
    # Outside the project, so the fixer never reads the venvs as its code.
    options = {"prefix": "breakrank-bot-"}
    if sys.version_info >= (3, 10):
        options["ignore_cleanup_errors"] = True
    with tempfile.TemporaryDirectory(**options) as tmp:
        for i, change in enumerate(todo):
            try:
                results.append(run_fixer(change, project,
                                         pathlib.Path(tmp) / str(i), fixer))
            except Exception as e:  # noqa: BLE001 - one package, not the run
                traceback.print_exc()
                results.append(Result(change, FAILED,
                                      f"the bot stopped on this package "
                                      f"({type(e).__name__})"))
    body = build_comment(results, skipped, max_packages)
    if target.can_comment:
        post(target.repo, target.number, body)
    else:
        print(body)
    return 0


def main(argv: list[str] | None = None) -> int:
    """Always 0: a result is information, and an error of the bot must not
    fail the pull request's check."""
    target = None
    try:
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        ap = argparse.ArgumentParser(
            description="Run breakrank-fix for the pins a pull request "
                        "changes and post the result as one comment.")
        ap.add_argument("--dry-run", action="store_true",
                        help="print the comment instead of posting it")
        ap.add_argument("--base", help="the base commit (with --dry-run)")
        ap.add_argument("--head", help="the head commit (with --dry-run)")
        ap.add_argument("--project", default=".",
                        help="the git repository checked (default: the "
                             "current directory)")
        ap.add_argument("--requirements-glob",
                        default=os.environ.get("BREAKRANK_REQUIREMENTS_GLOB")
                        or DEFAULT_GLOB)
        ap.add_argument("--max-packages",
                        default=os.environ.get("BREAKRANK_MAX_PACKAGES")
                        or str(DEFAULT_MAX_PACKAGES))
        ap.add_argument("--fixer-command",
                        help="the command that starts the fixer, when it is "
                             "not breakrank-fix on the PATH (for a local "
                             "run: \"python -m fixer\")")
        args = ap.parse_args(argv)
        fixer = None
        if args.fixer_command:
            fixer = shlex.split(args.fixer_command, posix=os.name != "nt")
        try:
            max_packages = max(int(args.max_packages), 1)
        except ValueError:
            log(f"max-packages {args.max_packages!r} is not a number; using "
                f"{DEFAULT_MAX_PACKAGES}")
            max_packages = DEFAULT_MAX_PACKAGES
        if args.dry_run:
            if not (args.base and args.head):
                log("--dry-run needs --base <commit> and --head <commit>")
                return 0
            target = Target(args.base, args.head)
        else:
            target = target_from_event()
            if target is None:
                return 0
        return check(target, args.project, args.requirements_glob,
                     max_packages, fixer)
    except SystemExit:          # argparse: --help, or a usage error it printed
        return 0
    except BaseException as error:  # noqa: BLE001 - never fail the check
        traceback.print_exc()
        log("stopped on an unexpected error; exiting 0 all the same")
        if target is not None and target.can_comment:
            try:
                post(target.repo, target.number, error_comment(error))
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        return 0


if __name__ == "__main__":
    sys.exit(main())
