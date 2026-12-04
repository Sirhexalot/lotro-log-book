-- Chat accounts: apply once by hand to the `llb` database.
--
-- The code never runs DDL. Set CHAT_DB_DSN, CHAT_DB_USER and CHAT_DB_PASSWORD
-- in phptmp/llb-chat-konto.env (CHAT_DB_DSN like
-- `mysql:host=…;dbname=…;charset=utf8mb4`); without a DSN the JSON store under
-- phptmp/chat keeps answering. Times are Unix seconds, days are UTC dates.
--
-- Nothing here holds a clear-text code or token: llb_chat_otp.code_hash is an
-- HMAC with the pepper in phptmp/chat/pfeffer, llb_chat_sitzung.token_hash the
-- SHA-256 of the cookie token. llb_chat_verlauf keeps question and answer for
-- the user's own history (90 days, user-deletable); the character summary is
-- never stored. No address is stored in clear text, only as a salted hash.

CREATE TABLE IF NOT EXISTS llb_chat_nutzer (
    id       CHAR(16)     NOT NULL,
    email    VARCHAR(190) NOT NULL,
    angelegt INT UNSIGNED NOT NULL,
    zuletzt  INT UNSIGNED NOT NULL,
    status   VARCHAR(12)  NOT NULL DEFAULT 'aktiv',
    PRIMARY KEY (id),
    UNIQUE KEY uq_llb_chat_nutzer_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS llb_chat_otp (
    email     VARCHAR(190) NOT NULL,
    code_hash CHAR(64)     NOT NULL,
    ablauf    INT UNSIGNED NOT NULL,
    versuche  TINYINT UNSIGNED NOT NULL DEFAULT 0,
    gesendet  INT UNSIGNED NOT NULL,
    ip        CHAR(64)     NOT NULL DEFAULT '',
    PRIMARY KEY (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS llb_chat_otp_stempel (
    email VARCHAR(190) NOT NULL,
    zeit  INT UNSIGNED NOT NULL,
    KEY idx_llb_chat_otp_stempel (email, zeit)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS llb_chat_sitzung (
    token_hash CHAR(64)     NOT NULL,
    nutzer     CHAR(16)     NOT NULL,
    angelegt   INT UNSIGNED NOT NULL,
    gesehen    INT UNSIGNED NOT NULL,
    ablauf     INT UNSIGNED NOT NULL,
    geraet     VARCHAR(80)  NOT NULL DEFAULT '',
    ip         CHAR(64)     NOT NULL DEFAULT '',
    PRIMARY KEY (token_hash),
    KEY idx_llb_chat_sitzung_nutzer (nutzer),
    KEY idx_llb_chat_sitzung_ablauf (ablauf)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS llb_chat_anfrage (
    id           CHAR(16)     NOT NULL,
    nutzer       CHAR(16)     NOT NULL,
    tag          DATE         NOT NULL,
    zeit         INT UNSIGNED NOT NULL,
    token_ein    INT UNSIGNED NOT NULL DEFAULT 0,
    token_aus    INT UNSIGNED NOT NULL DEFAULT 0,
    token_cache  INT UNSIGNED NOT NULL DEFAULT 0,
    kosten_mikro BIGINT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    KEY idx_llb_chat_anfrage_nutzer_tag (nutzer, tag),
    KEY idx_llb_chat_anfrage_nutzer_zeit (nutzer, zeit),
    KEY idx_llb_chat_anfrage_tag (tag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS llb_chat_global (
    tag      DATE         NOT NULL,
    anfragen INT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (tag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS llb_chat_verlauf (
    id           CHAR(12)     NOT NULL,
    nutzer       CHAR(16)     NOT NULL,
    zeit         INT UNSIGNED NOT NULL,
    frage        TEXT         NOT NULL,
    antwort      MEDIUMTEXT   NOT NULL,
    werkzeuge    TEXT         NOT NULL,
    token_ein    INT UNSIGNED NOT NULL DEFAULT 0,
    token_aus    INT UNSIGNED NOT NULL DEFAULT 0,
    token_cache  INT UNSIGNED NOT NULL DEFAULT 0,
    kosten_mikro BIGINT UNSIGNED NOT NULL DEFAULT 0,
    dauer        DECIMAL(5,1) NOT NULL DEFAULT 0.0,
    PRIMARY KEY (id),
    KEY idx_llb_chat_verlauf_nutzer_zeit (nutzer, zeit)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
