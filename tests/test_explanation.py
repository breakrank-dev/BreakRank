from api.services.detail import VALUE_CHARS
from api.services.explanation import MAX_VALUE, render


def test_the_queries_fetch_one_character_past_the_limit():
    """Decision 29. The two queries cut old_value and new_value in SQL, and
    what they fetch has to be derived from the limit here rather than
    written out again: at MAX_VALUE characters a value one character too
    long would arrive at exactly the limit and shorten() would leave it
    whole."""
    assert VALUE_CHARS == MAX_VALUE + 1


def test_one_package_is_singular():
    s = render("OBJECT_REMOVED", "pkg.f", 1, {})
    assert "1 of the ~1,500 scanned packages imports it." in s


def test_many_packages_is_plural():
    s = render("OBJECT_REMOVED", "pkg.f", 8, {})
    assert "8 of the ~1,500 scanned packages import it." in s


def test_no_usage_sentence_when_nobody_imports_it():
    assert "scanned" not in render("OBJECT_REMOVED", "pkg.f", 0, {})


def test_one_inheriting_class_is_singular():
    s = render("OBJECT_REMOVED", "pkg.C", 0, {}, inherited_by=1)
    assert "It affects 1 inheriting class." in s


def test_deprecation_wording():
    s = render("OBJECT_REMOVED", "pkg.f", 0, {"was_deprecated_in": "45.0.0"})
    assert "already marked deprecated in 45.0.0" in s


# --- PARAMETER_CHANGED_KIND: old_kind and new_kind ------------------------
#
# The loader writes both keys or neither. Most rows in the table have
# neither, and those must keep the sentence they already had rather than
# falling to the generic one.

KIND_CHANGED = "The timeout parameter of pkg.Client.request changed kind."


def kind_sentence(old=None, new=None):
    detail = {}
    if old is not None:
        detail["old_kind"] = old
    if new is not None:
        detail["new_kind"] = new
    return render(
        "PARAMETER_CHANGED_KIND", "pkg.Client.request", 0, detail, "timeout"
    )


def test_now_keyword_only_says_it_must_be_passed_by_name():
    s = kind_sentence("positional or keyword", "keyword-only")
    assert s == "The timeout parameter of pkg.Client.request must now be passed by name."


def test_positional_only_to_keyword_only_says_the_same():
    assert kind_sentence("positional-only", "keyword-only") == kind_sentence(
        "positional or keyword", "keyword-only"
    )


def test_now_positional_only_says_it_cannot_be_passed_by_name():
    s = kind_sentence("positional or keyword", "positional-only")
    assert s == (
        "The timeout parameter of pkg.Client.request can no longer be passed "
        "by name, only by position."
    )


def test_keyword_only_to_positional_only_says_the_same():
    assert kind_sentence("keyword-only", "positional-only") == kind_sentence(
        "positional or keyword", "positional-only"
    )


def test_any_other_pair_names_both_kinds():
    s = kind_sentence("positional or keyword", "variadic positional")
    assert s == (
        "The timeout parameter of pkg.Client.request changed from "
        "positional or keyword to variadic positional."
    )


def test_from_a_variadic_kind_names_both_kinds():
    # Nothing was taken away from the caller that the pointed sentences
    # claim, so this pair gets the plain wording even though the new kind
    # is keyword-only.
    s = kind_sentence("variadic keyword", "keyword-only")
    assert s == (
        "The timeout parameter of pkg.Client.request changed from "
        "variadic keyword to keyword-only."
    )


def test_one_kind_missing_keeps_the_old_sentence():
    assert kind_sentence(new="keyword-only") == KIND_CHANGED
    assert kind_sentence(old="positional or keyword") == KIND_CHANGED
    assert kind_sentence() == KIND_CHANGED


def test_an_unknown_kind_name_keeps_the_old_sentence():
    assert kind_sentence("positional or keyword", "kwonly") == KIND_CHANGED
    assert kind_sentence("by position", "keyword-only") == KIND_CHANGED


# --- PARAMETER_CHANGED_DEFAULT: long values, and missing ones -------------


def default_sentence(detail):
    return render("PARAMETER_CHANGED_DEFAULT", "pkg.f", 0, detail, "verify")


def test_both_values_present():
    s = default_sentence({"old_value": "True", "new_value": "None"})
    assert s == "The default for verify in pkg.f changed from True to None."


def test_a_missing_value_still_names_the_default():
    bare = "The default for verify in pkg.f changed."
    assert default_sentence({"old_value": "True"}) == bare
    assert default_sentence({"new_value": "None"}) == bare
    assert default_sentence({}) == bare


def test_a_value_at_the_limit_is_unchanged():
    value = "x" * MAX_VALUE
    s = default_sentence({"old_value": value, "new_value": "None"})
    assert s == f"The default for verify in pkg.f changed from {value} to None."


def test_one_character_more_is_shortened():
    s = default_sentence({"old_value": "x" * (MAX_VALUE + 1), "new_value": "None"})
    shown = "x" * (MAX_VALUE - 1) + "…"
    assert s == f"The default for verify in pkg.f changed from {shown} to None."


def test_a_million_characters_gives_a_short_sentence():
    # Stored values this long do occur: seven changed values of ghapi in the
    # December trial run. A default has no length limit of its own either.
    # The sentence has to end in the full stop the template puts there, not
    # halfway through a value.
    s = default_sentence({"old_value": "y" * 1_000_000, "new_value": "z" * 1_000_000})
    assert len(s) < 500
    assert s.endswith(" to " + "z" * (MAX_VALUE - 1) + "….")
    assert "y" * (MAX_VALUE - 1) + "…" in s


def test_a_long_value_with_braces_and_quotes_does_not_break_the_sentence():
    # str.format does not look at what it substitutes, so braces in a value
    # are seven characters and not a field to fill in.
    value = '{"retries": "' + "a" * 1_000_000 + '"}'
    s = default_sentence({"old_value": value, "new_value": "None"})
    assert s.startswith('The default for verify in pkg.f changed from {"retries": "a')
    assert s.endswith("… to None.")
    assert "changed in this release" not in s