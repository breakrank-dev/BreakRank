"""Decision 4: the API composes the display sentence.

The pipeline stores structured facts in breakage.detail and the parameter or
base name in breakage.sub_target. Wording lives here so changing it is a
two-minute redeploy rather than re-running ingestion over thousands of releases.
"""

TEMPLATES = {
    "OBJECT_REMOVED": "{symbol} was removed.",
    "PARAMETER_REMOVED": "The {parameter} parameter was removed from {symbol}.",
    "PARAMETER_ADDED_REQUIRED": "{symbol} now requires a {parameter} argument.",
    "PARAMETER_CHANGED_REQUIRED": (
        "The {parameter} parameter of {symbol} is now required."
    ),
    "PARAMETER_CHANGED_DEFAULT": (
        "The default for {parameter} in {symbol} changed "
        "from {old_value} to {new_value}."
    ),
    "PARAMETER_CHANGED_KIND": "The {parameter} parameter of {symbol} changed kind.",
    "PARAMETER_MOVED": "Parameters of {symbol} were reordered.",
    "RETURN_CHANGED_TYPE": "{symbol} now returns a different type.",
    "ATTRIBUTE_CHANGED_TYPE": "The type of {symbol} changed.",
    "ATTRIBUTE_CHANGED_VALUE": "The value of {symbol} changed.",
    "CLASS_REMOVED_BASE": "{symbol} no longer inherits from {base}.",
    "OBJECT_CHANGED_KIND": "{symbol} changed from one kind of object to another.",
}

FALLBACK = "{symbol} changed in this release."

# Alternatives to a TEMPLATES entry, chosen by what detail holds rather than
# by kind alone. They are not in TEMPLATES because nothing looks them up by
# kind: _template_for picks them.
#
# The default changed and the two values are not known (no old_value or no
# new_value). Naming the default is still worth more to a reader than the
# generic sentence, which does not mention defaults at all.
CHANGED_DEFAULT_BARE = "The default for {parameter} in {symbol} changed."
# The three sentences for a parameter that changed kind. The first two name
# what the caller has to do differently; the third is for pairs where
# neither way of calling it was taken away.
CHANGED_KIND_TO_KEYWORD = (
    "The {parameter} parameter of {symbol} must now be passed by name."
)
CHANGED_KIND_TO_POSITIONAL = (
    "The {parameter} parameter of {symbol} can no longer be passed by name, "
    "only by position."
)
CHANGED_KIND_PAIR = (
    "The {parameter} parameter of {symbol} changed from {old_kind} to {new_kind}."
)

# griffe's five names for a parameter's kind, as the loader writes them into
# detail (ml/db.py PARAMETER_KINDS). Anything else is not understood.
PARAMETER_KINDS = frozenset({
    "positional-only",
    "positional or keyword",
    "variadic positional",
    "keyword-only",
    "variadic keyword",
})

# Which old kinds the two pointed sentences are true for. A parameter that
# was positional or keyword, or keyword-only, could be passed by name, so
# becoming positional-only takes that away. A parameter that was positional
# or keyword, or positional-only, could be passed by position, so becoming
# keyword-only takes that away. From a variadic kind neither reading holds.
WAS_PASSABLE_BY_NAME = frozenset({"positional or keyword", "keyword-only"})
WAS_PASSABLE_BY_POSITION = frozenset({"positional or keyword", "positional-only"})

# How long a stored value may be in a sentence. A changed default is source
# text of any length and nothing limited it, so one long default on a
# release page would be the page. Values that long do occur: seven changed
# values of ghapi in the December trial run passed a million characters.
# (Those are changed values, whose own sentence does not show the value.)
MAX_VALUE = 200

# The detail keys shorten() is applied to: stored values, not names. A cut
# symbol path or parameter name is wrong rather than short, so nothing
# derived from symbol_path or sub_target is in here.
SHORTENED_KEYS = ("old_value", "new_value")

# How many downstream packages the usage scan covered. The count says how
# many of them import a symbol, not how many call it or would break.
SCANNED = "~1,500"


def shorten(value, limit: int = MAX_VALUE) -> str:
    """A stored value cut down to `limit` characters for a sentence.

    A value at or under the limit comes back exactly as it went in. A longer
    one ends in a single "…" and is exactly `limit` characters, the ellipsis
    taking the place of the last character rather than being added past it.
    The database keeps the whole value either way.

    Any template that puts a stored value into a sentence should send it
    through here first. Names and import paths should not.
    """
    text = str(value)
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _changed_kind_template(detail: dict) -> str:
    """The sentence for PARAMETER_CHANGED_KIND, by what detail knows.

    Both keys have to be there and both have to be one of griffe's five
    names. Otherwise the row keeps the sentence it had before these keys
    existed, which says the kind changed without saying what to: most rows
    in the table still carry neither key, and they must not drop to the
    generic sentence.
    """
    old, new = detail.get("old_kind"), detail.get("new_kind")
    if old not in PARAMETER_KINDS or new not in PARAMETER_KINDS:
        return TEMPLATES["PARAMETER_CHANGED_KIND"]
    if new == "keyword-only" and old in WAS_PASSABLE_BY_POSITION:
        return CHANGED_KIND_TO_KEYWORD
    if new == "positional-only" and old in WAS_PASSABLE_BY_NAME:
        return CHANGED_KIND_TO_POSITIONAL
    return CHANGED_KIND_PAIR


def _template_for(kind: str, detail: dict) -> str:
    """The template for one row. The kind decides it, except where detail
    carries keys that say more — or less — than the kind alone."""
    if kind == "PARAMETER_CHANGED_KIND":
        return _changed_kind_template(detail)
    if kind == "PARAMETER_CHANGED_DEFAULT" and not (
        detail.get("old_value") and detail.get("new_value")
    ):
        return CHANGED_DEFAULT_BARE
    return TEMPLATES.get(kind, FALLBACK)


def render(
    kind: str,
    symbol_path: str,
    user_count: int,
    detail: dict,
    sub_target: str = "",
    inherited_by: int = 0,
) -> str:
    """Build the display sentence for one breakage."""
    template = _template_for(kind, detail)

    # detail first so the explicit keys below win. sub_target is a real
    # column, so it is the source of truth over anything duplicated into
    # detail.
    fields = {
        **detail,
        "symbol": symbol_path,
        "parameter": sub_target,
        "base": sub_target,
    }

    # Stored values are shortened here, where the sentence is built, and
    # kept whole in the database.
    for key in SHORTENED_KEYS:
        if key in fields:
            fields[key] = shorten(fields[key])

    try:
        sentence = template.format(**fields)
    except (KeyError, IndexError):
        # detail is missing a key the template wanted. Degrade to the
        # generic sentence rather than 500 — the user came for a ranked
        # list, not a stack trace. Braces inside a value are not a problem:
        # str.format does not look at what it substitutes, so a default of
        # {"a": 1} goes into the sentence as those seven characters.
        sentence = FALLBACK.format(symbol=symbol_path)

    if user_count > 0:
        verb = "imports" if user_count == 1 else "import"
        sentence += f" {user_count:,} of the {SCANNED} scanned packages {verb} it."

    if inherited_by > 0:
        classes = "class" if inherited_by == 1 else "classes"
        sentence += f" It affects {inherited_by:,} inheriting {classes}."

    if deprecated := detail.get("was_deprecated_in"):
        sentence += f" It was already marked deprecated in {deprecated}."

    if moved := detail.get("moved_to"):
        sentence += f" It appears to have moved to {moved}."

    return sentence
