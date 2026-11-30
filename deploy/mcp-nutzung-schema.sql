-- Daily usage counters of the MCP endpoint. Apply once by hand to the `llb`
-- database (same account and file as the feedback form and the page views:
-- phptmp/llb-feedback.env). The code never runs DDL; without this table the
-- counter stays silent and the endpoint keeps answering.
--
-- One row per (day, tool, language, type, active filters, result). Only
-- aggregates are stored: no address, no query text, no filter values, no
-- character state. `filterfeld` lists the filter names that were set, sorted and
-- comma-separated ("area,query,reward"), never their values.
CREATE TABLE IF NOT EXISTS llb_mcp_nutzung (
    tag      DATE        NOT NULL,           -- UTC day, '2026-11-26'
    werkzeug VARCHAR(24) NOT NULL,           -- 'search_catalog','get_entry','error'
    sprache  CHAR(2)     NOT NULL,           -- 'de','en','fr'
    typ      VARCHAR(16) NOT NULL DEFAULT '',-- 'quest','item','default',''
    filterfeld VARCHAR(64) NOT NULL DEFAULT '',-- 'area,query,reward'
    ergebnis VARCHAR(16) NOT NULL,           -- 'treffer','leer','fehler'
    zahl     INT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (tag, werkzeug, sprache, typ, filterfeld, ergebnis),
    KEY idx_tag_zahl (tag, zahl)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
