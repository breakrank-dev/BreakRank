"""Tests for the pull request bot's pure functions (bot/breakrank_bot.py).
No network, no database, no subprocess."""

import pathlib
import sys

# bot/ is not a package: the Action runs the file as a script.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "bot"))

import breakrank_bot as bot  # noqa: E402

SAMPLE_DIFF = """\
diff --git a/app.py b/app.py
index 1111111..2222222 100644
--- a/app.py
+++ b/app.py
@@ -1,2 +1,2 @@
 import redis
-flask==1.0
+flask==2.0
diff --git a/requirements.txt b/requirements.txt
index 3333333..4444444 100644
--- a/requirements.txt
+++ b/requirements.txt
@@ -1,12 +1,12 @@
 # pinned for production
--r base.txt
+-r other.txt
-redis==7.4.1
+redis==8.0.0
-Typing_Extensions==4.11.0  # a comment
+typing.extensions==4.12.2
-# numpy==1.26.0
+# numpy==2.0.0
-requests>=2.31
+requests>=2.32
-pandas==2.1.0
+pandas>=2.2.0
-attrs==23.1.0
+click==8.1.7
 flask==3.0.0
-urllib3==2.0.0
+urllib3==2.0.0
-pkg @ https://example.com/pkg-1.0.whl
+pkg @ https://example.com/pkg-2.0.whl
-wild==1.*
+wild==2.*
diff --git a/docs/notes.txt b/docs/notes.txt
--- a/docs/notes.txt
+++ b/docs/notes.txt
@@ -1 +1 @@
-django==4.2
+django==5.0
"""


def names(changes):
    return {c.name: (c.old, c.new) for c in changes}


# ------------------------------------------------------------- the pins

def test_changed_pins_are_found_and_the_rest_is_ignored():
    assert names(bot.changed_pins(SAMPLE_DIFF)) == {
        "redis": ("7.4.1", "8.0.0"),
        "typing-extensions": ("4.11.0", "4.12.2"),
    }


def test_names_are_matched_the_way_pip_matches_them():
    assert bot.normalise("Typing_Extensions") == "typing-extensions"
    assert bot.normalise("a.-_b") == "a-b"
    assert bot.parse_pin("Typing_Extensions==4.11.0") == \
        bot.parse_pin("typing.extensions == 4.11.0")


def test_lines_that_are_not_exact_pins_are_ignored():
    for line in ("", "# redis==1.0", "-r base.txt", "-c constraints.txt",
                 "--index-url https://example.com/simple", "-e .",
                 "redis>=7", "redis~=7.4", "redis===7.4.1", "redis==7.*",
                 "redis==7.4.1,<8", "redis", "redis @ https://x/redis.whl",
                 "https://example.com/redis-7.4.1.tar.gz",
                 "git+https://github.com/redis/redis-py@v7.4.1"):
        assert bot.parse_pin(line) is None, line


def test_a_pin_is_read_through_extras_comments_hashes_and_markers():
    for line in ("redis==7.4.1", "  redis == 7.4.1  ", "redis==7.4.1 # why",
                 "redis[hiredis]==7.4.1", "redis==7.4.1 \\",
                 "redis==7.4.1 --hash=sha256:abc",
                 'redis==7.4.1 ; python_version >= "3.9"'):
        assert bot.parse_pin(line) == ("redis", "7.4.1"), line


def test_a_removed_pin_and_an_added_pin_are_not_changes():
    found = names(bot.changed_pins(SAMPLE_DIFF))
    assert "attrs" not in found and "click" not in found


def test_a_pin_rewritten_to_the_same_version_is_not_a_change():
    assert "urllib3" not in names(bot.changed_pins(SAMPLE_DIFF))


def test_only_files_matching_the_glob_are_read():
    found = names(bot.changed_pins(SAMPLE_DIFF))
    assert "flask" not in found and "django" not in found
    assert names(bot.changed_pins(SAMPLE_DIFF, "docs/*.txt")) == {
        "django": ("4.2", "5.0")}


def test_the_glob_matches_at_the_root_and_in_folders():
    for path in ("requirements.txt", "requirements-dev.txt",
                 "api/requirements.txt", "a/b/requirements_test.txt"):
        assert bot.matches(path, bot.DEFAULT_GLOB), path
    for path in ("requirements.in", "docs/notes.txt", "requirements/base.txt",
                 "my-requirements.txt"):
        assert not bot.matches(path, bot.DEFAULT_GLOB), path
    assert bot.matches("requirements/base.txt",
                       "**/requirements*.txt, requirements/*.txt")


def test_the_same_change_in_two_files_is_one_change_listing_both():
    diff = """\
diff --git a/requirements.txt b/requirements.txt
--- a/requirements.txt
+++ b/requirements.txt
@@ -1 +1 @@
-redis==7.4.1
+redis==8.0.0
diff --git a/api/requirements.txt b/api/requirements.txt
--- a/api/requirements.txt
+++ b/api/requirements.txt
@@ -1 +1 @@
-Redis==7.4.1
+Redis==8.0.0
"""
    assert bot.changed_pins(diff) == [
        bot.Change("redis", "7.4.1", "8.0.0",
                   ("requirements.txt", "api/requirements.txt"))]


def test_a_name_pinned_twice_in_one_file_is_left_out():
    diff = """\
diff --git a/requirements.txt b/requirements.txt
--- a/requirements.txt
+++ b/requirements.txt
@@ -1,2 +1,2 @@
-numpy==1.26.4 ; python_version < "3.10"
-numpy==2.0.0 ; python_version >= "3.10"
+numpy==1.26.4 ; python_version < "3.10"
+numpy==2.1.0 ; python_version >= "3.10"
"""
    assert bot.changed_pins(diff) == []


def test_a_removed_line_starting_with_dashes_is_not_a_file_header():
    diff = """\
diff --git a/requirements.txt b/requirements.txt
--- a/requirements.txt
+++ b/requirements.txt
@@ -1,2 +1,2 @@
--- a/docs/notes.txt
-redis==7.4.1
+++ b/docs/notes.txt
+redis==8.0.0
"""
    assert names(bot.changed_pins(diff)) == {"redis": ("7.4.1", "8.0.0")}


def test_an_added_file_and_a_deleted_file_hold_no_change():
    diff = """\
diff --git a/requirements.txt b/requirements.txt
new file mode 100644
--- /dev/null
+++ b/requirements.txt
@@ -0,0 +1 @@
+redis==8.0.0
diff --git a/old/requirements.txt b/old/requirements.txt
deleted file mode 100644
--- a/old/requirements.txt
+++ /dev/null
@@ -1 +0,0 @@
-redis==7.4.1
"""
    assert bot.changed_pins(diff) == []


# ----------------------------------------------------------- exit codes

def test_exit_codes_map_to_results():
    assert bot.classify(0) == (bot.CLEAN, "")
    assert bot.classify(1, "a warning\n") == (bot.FLAGGED, "")
    assert bot.classify(2, "first\nthe bundle has no package 'x'\n\n") == (
        bot.FAILED, "the bundle has no package 'x'")


def test_any_other_exit_code_or_a_crash_is_could_not_run():
    status, reason = bot.classify(3, "boom\n")
    assert status == bot.FAILED and "exit code 3" in reason and "boom" in reason
    assert bot.classify(-9)[0] == bot.FAILED
    assert bot.classify(None)[0] == bot.FAILED
    assert bot.classify(2, "")[1]        # a reason even with nothing on stderr


# ---------------------------------------------------------- the comment

REDIS = bot.Change("redis", "7.4.1", "8.0.0", ("requirements.txt",))
ATTRS = bot.Change("attrs", "23.1.0", "24.1.0",
                   ("requirements.txt", "api/requirements.txt"))
NOPE = bot.Change("nope", "1.0", "2.0", ("requirements.txt",))


def sample_results():
    return [
        bot.Result(REDIS, bot.FLAGGED, stdout="PART 1  the report\nline two",
                   diff="--- a/app.py\n+++ b/app.py\n-old\n+new\n"),
        bot.Result(ATTRS, bot.CLEAN, stdout="nothing here"),
        bot.Result(NOPE, bot.FAILED, reason="no package named 'nope' | x"),
    ]


def test_the_comment_starts_with_the_marker():
    assert bot.build_comment(sample_results()).startswith(bot.MARKER + "\n")
    assert bot.no_change_comment().startswith(bot.MARKER + "\n")
    assert bot.error_comment(ValueError("x")).startswith(bot.MARKER + "\n")


def comment(id, body, login):
    return {"id": id, "body": body, "user": {"login": login}}


def test_only_the_bots_own_comment_with_the_marker_is_found():
    marked = bot.MARKER + "\n## BreakRank"
    assert bot.own_comment([
        comment(1, "an ordinary comment", "github-actions[bot]"),
        comment(2, marked, "a-person"),                 # never edited
        comment(3, "see " + marked, "github-actions[bot]"),   # not at the start
        comment(4, marked, "dependabot[bot]"),
        comment(5, marked, "github-actions[bot]"),
        comment(6, marked, "github-actions[bot]"),
    ]) == 5
    assert bot.own_comment([comment(2, marked, "a-person")]) is None
    assert bot.own_comment([]) is None
    # a deleted account, an empty body
    assert bot.own_comment([{"id": 7, "body": marked, "user": None},
                            {"id": 8, "body": None,
                             "user": {"login": "github-actions[bot]"}}]) is None


def test_the_comment_has_the_table_the_blocks_and_the_footer():
    body = bot.build_comment(sample_results())
    assert "| redis | 7.4.1 -> 8.0.0 | requirements.txt | " \
           + bot.RESULT_TEXT[bot.FLAGGED] + " |" in body
    assert "| attrs | 23.1.0 -> 24.1.0 | requirements.txt, " \
           "api/requirements.txt | " + bot.RESULT_TEXT[bot.CLEAN] + " |" in body
    assert "could not run: no package named 'nope' \\| x |" in body
    # the report as it is, and the diff, for the package with exit code 1
    assert "```text\nPART 1  the report\nline two\n```" in body
    assert "<summary>Proposed edits (not applied, review each one)</summary>" \
        in body
    assert "```diff\n--- a/app.py\n+++ b/app.py\n-old\n+new\n```" in body
    # the report for exit code 0 too, so a file not analysed can be seen;
    # none for exit code 2, and no diff block without a diff
    assert "```text\nnothing here\n```" in body
    assert body.count("<details>") == 3
    assert body.count("Proposed edits") == 1
    assert "\n" + bot.UNREAD_NOTE + "\n" in body
    assert "nothing was changed in this branch" in body
    assert "breakrank-fix redis . --from 7.4.1 --to 8.0.0 --env .venv" in body


def test_an_empty_diff_gets_no_proposed_edits_block():
    body = bot.build_comment(
        [bot.Result(REDIS, bot.FLAGGED, stdout="report", diff="")])
    assert body.count("<details>") == 1 and "Proposed edits" not in body


def test_the_result_texts():
    assert bot.RESULT_TEXT[bot.CLEAN] == "no uses of the changed names found"
    assert bot.NOT_FULLY_CHECKED == \
        "not fully checked: no wheel for the old version"
    assert bot.UNREAD_NOTE == ("Files the fixer could not read are listed in "
                               "the report and are not checked.")


def test_exit_code_0_without_the_old_version_is_not_reported_as_no_uses():
    body = bot.build_comment(
        [bot.Result(REDIS, bot.CLEAN, stdout="the report",
                    env_installed=False)])
    assert "| requirements.txt | " + bot.NOT_FULLY_CHECKED + " |" in body
    assert bot.RESULT_TEXT[bot.CLEAN] not in body
    assert "```text\nthe report\n```" in body
    assert body.count("<details>") == 1


def test_only_could_not_run_results_get_no_report_and_no_note():
    body = bot.build_comment([bot.Result(NOPE, bot.FAILED, reason="why",
                                         stdout="not shown")])
    assert "<details>" not in body and "not shown" not in body
    assert bot.UNREAD_NOTE not in body


def test_the_comment_says_when_the_old_version_was_not_installed():
    body = bot.build_comment(
        [bot.Result(REDIS, bot.FLAGGED, stdout="report", env_installed=False)])
    assert body.count("edits may be missing") == 2      # table and section


def test_the_comment_names_the_pins_skipped_over_the_cap():
    body = bot.build_comment(sample_results(), skipped=[NOPE], max_packages=3)
    assert "1 more changed pin(s) were skipped" in body
    assert "max-packages is 3" in body


def test_a_fence_is_longer_than_any_run_of_backticks_inside():
    assert bot.fence("plain", "text") == "```text\nplain\n```"
    block = bot.fence("a ``` b ````` c", "text")
    assert block.startswith("``````text\n") and block.endswith("\n``````")
    body = bot.build_comment(
        [bot.Result(REDIS, bot.FLAGGED, stdout="x\n```\n</details>\ny")])
    assert "````text\nx\n```\n</details>\ny\n````" in body


def test_a_long_comment_is_cut_under_the_limit_longest_blocks_first():
    short = "short report that stays whole"
    results = [
        bot.Result(REDIS, bot.FLAGGED, stdout="line of the report\n" * 6000,
                   diff="+a line of the diff\n" * 5000),
        bot.Result(ATTRS, bot.FLAGGED, stdout=short),
    ]
    body = bot.build_comment(results)
    assert len(body) <= bot.COMMENT_LIMIT
    assert len(body) > bot.COMMENT_LIMIT - 2000         # no more cut than needed
    assert body.startswith(bot.MARKER)
    assert body.count("cut here by breakrank-bot") == 2
    assert short in body
    assert "breakrank-fix redis . --from" in body       # the footer survives
    assert body.count("<details>") == body.count("</details>") == 3


def test_a_long_report_of_exit_code_0_is_cut_too():
    body = bot.build_comment(
        [bot.Result(REDIS, bot.CLEAN, stdout="line of the report\n" * 6000)])
    assert len(body) <= bot.COMMENT_LIMIT
    assert body.count("cut here by breakrank-bot") == 1


def test_a_comment_whose_table_alone_is_too_long_is_still_under_the_limit():
    many = [bot.Result(bot.Change(f"package-{i}", "1.0", "2.0",
                                  ("requirements.txt",)),
                       bot.FAILED, reason="r" * 400) for i in range(300)]
    body = bot.build_comment(many, limit=5000)
    assert len(body) <= 5000 and body.startswith(bot.MARKER)
    assert "cut this comment here" in body


def test_caps_shortens_the_longest_first():
    assert bot.caps([10, 20, 30], 100) == 30            # all fit
    assert bot.caps([10, 100, 100], 110) == 50          # the short one whole
    assert bot.caps([100, 100], 0) == 0


def test_cut_keeps_whole_lines_and_says_how_much_was_cut():
    text = "one line\n" * 100
    out = bot.cut(text, 400)
    assert len(out) <= 400 and "of 900 characters shown" in out
    assert bot.cut("fits", 400) == "fits"
