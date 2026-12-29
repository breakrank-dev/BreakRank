"""The slice of breakage.detail a sentence needs (decision 29).

Both queries that return changes used to select the whole detail column.
The coming catch-up load brings rows with more than a million characters
there, and most of what detail holds is never read for a sentence. This
module holds the one SQL fragment both queries build instead, so the keys
it fetches cannot drift away from the keys explanation.render() reads.
"""

from api.services import explanation

# One character past the longest value a sentence can show.
#
# shorten() returns a value of MAX_VALUE characters or fewer exactly as it
# came in, and cuts a longer one to MAX_VALUE characters ending in "…". So
# all it needs from a long value is its first MAX_VALUE - 1 characters and
# the knowledge that there were more: MAX_VALUE + 1 characters answer both,
# and give the same sentence as the whole million would.
#
# Derived from MAX_VALUE rather than written out, so raising the limit in
# the renderer raises what the queries fetch and there is no second number
# to forget.
VALUE_CHARS = explanation.MAX_VALUE + 1

# The six keys explanation.render() reads, and nothing else:
#
#   old_value, new_value         the changed default, in the sentence
#   old_kind, new_kind           which of the three kind sentences to use
#   was_deprecated_in            the "already marked deprecated" clause
#   moved_to                     the "appears to have moved to" clause
#
# `parameter` and `removed_bases` are deliberately not here. The templates
# do name {parameter} and {base}, but render() fills both from the
# sub_target column and overwrites whatever detail carried, so the copies
# in detail are never read.
#
# jsonb_strip_nulls is what keeps a missing key missing rather than null.
# That distinction is load-bearing: _changed_kind_template must see a row
# with neither kind as a row that says nothing, so it keeps the sentence it
# had before those keys existed, and the KeyError fallback in render() has
# to fire on the same rows as before.
#
# The two values are cut in SQL with left(). ->> is used for them because
# left() takes text; the loader only ever writes strings under those keys
# (default_change returns regexp groups), and shorten() calls str() on
# whatever it gets, so the sentence is unchanged.
#
# :value_chars is a bind parameter, so the limit is CAST, never written
# with ::. Every query embedding this has to bind it to VALUE_CHARS and
# alias the breakage table b.
DETAIL_JSON = """jsonb_strip_nulls(jsonb_build_object(
        'old_value',         left(b.detail ->> 'old_value',
                                  CAST(:value_chars AS INTEGER)),
        'new_value',         left(b.detail ->> 'new_value',
                                  CAST(:value_chars AS INTEGER)),
        'old_kind',          b.detail -> 'old_kind',
        'new_kind',          b.detail -> 'new_kind',
        'was_deprecated_in', b.detail -> 'was_deprecated_in',
        'moved_to',          b.detail -> 'moved_to'
    )) AS detail"""
