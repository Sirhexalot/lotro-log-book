-- Apply once by hand in the same database as llb_mcp_nutzung.
-- Independent daily marginal counts; there is no request or source identifier.
CREATE TABLE IF NOT EXISTS llb_mcp_wert (
    tag      DATE        NOT NULL,
    werkzeug VARCHAR(24) NOT NULL,
    typ      VARCHAR(16) NOT NULL DEFAULT '',
    feld     VARCHAR(24) NOT NULL,
    wert     VARCHAR(64) NOT NULL,
    zahl     INT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (tag, werkzeug, typ, feld, wert)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;
