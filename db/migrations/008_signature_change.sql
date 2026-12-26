-- Migration 008: the parameter lists of a changed function.
--
-- A function with a PARAMETER_* breakage in a release gets one row here:
-- its parameter list in the release before (old_parameters) and in this
-- release (new_parameters). One row per function and release, not one
-- per breakage: redis.client.Redis.__init__ has 49 PARAMETER_* rows in
-- one release and needs one pair of lists.
--
-- release_id is the release its breakage rows hang on, and symbol_path
-- is their breakage.symbol_path. No foreign key ties a list to those
-- rows, because their key also has kind and sub_target.
--
-- Each list is a JSON array in signature order. One item per parameter:
--   {"name": "timeout", "kind": "keyword-only", "default": "None"}
-- kind is one of griffe's five names (positional-only, positional or
-- keyword, variadic positional, keyword-only, variadic keyword).
-- default is the source text of the default, or null when there is none.
-- self and cls are in the list, as griffe has them.
--
-- The pair is the natural key, as in prediction, so it is the primary
-- key and the table has no sequence.

CREATE TABLE signature_change (
    release_id     INTEGER NOT NULL REFERENCES release(id) ON DELETE CASCADE,
    symbol_path    TEXT NOT NULL,
    old_parameters JSONB NOT NULL,
    new_parameters JSONB NOT NULL,
    PRIMARY KEY (release_id, symbol_path),
    CONSTRAINT signature_change_old_is_list
        CHECK (jsonb_typeof(old_parameters) = 'array'),
    CONSTRAINT signature_change_new_is_list
        CHECK (jsonb_typeof(new_parameters) = 'array')
);
