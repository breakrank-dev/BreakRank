-- Migration 009: the older version a release was compared with.
--
-- A release is compared with one release before it, and its status and its
-- breakage rows come from that comparison. version_from records which
-- release that was. It sits on release and not in breakage.detail because
-- a release where nothing broke has no breakage rows to hold it.
--
-- It is NULL when the release was not compared (no_baseline,
-- analysis_failed, no_source, yanked, unknown), and when the comparison
-- was made before this column existed and has not been made again. So NULL
-- means "not recorded", never "compared with nothing".

ALTER TABLE release ADD COLUMN version_from TEXT;
