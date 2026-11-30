<?php

declare(strict_types=1);

namespace Llb;

/**
 * Daily usage counters of the MCP endpoint.
 *
 * One row per (day, tool, language, type, active filters, result). The table
 * holds aggregates only: no address, no query text, no filter values and no
 * character state. It answers whether the endpoint is used and where it finds
 * nothing, not what a player typed.
 *
 * The table is created by hand (`deploy/mcp-nutzung-schema.sql`); this class
 * never runs DDL. Every database failure stays silent — the read-only
 * catalogue must answer even when the counter cannot.
 */
final class McpNutzung
{
    public const TOOLS = ['search_catalog', 'get_entry', 'error'];
    public const RESULTS = ['treffer', 'leer', 'fehler'];
    public const FILTERS = ['query', 'type', 'area', 'reward', 'min_level', 'max_level'];

    private ?\PDO $pdo = null;

    public function __construct(private string $envFile)
    {
    }

    /**
     * Count one tool call. Called after the response is sent; nothing in here
     * may reach the answer.
     *
     * @param list<string> $filter names of the filters the caller had set
     */
    public function zaehle(string $werkzeug, string $sprache, string $typ, array $filter,
        string $ergebnis, ?string $tag = null): void
    {
        [$werkzeug, $sprache, $typ, $filter, $ergebnis] = self::satz(
            $werkzeug, $sprache, $typ, $filter, $ergebnis);
        try {
            $statement = $this->database()->prepare(
                'INSERT INTO llb_mcp_nutzung '
                . '(tag, werkzeug, sprache, typ, filterfeld, ergebnis, zahl) '
                . 'VALUES (:tag, :werkzeug, :sprache, :typ, :filterfeld, :ergebnis, 1) '
                . 'ON DUPLICATE KEY UPDATE zahl = zahl + 1');
            $statement->execute([
                ':tag' => $tag ?? self::tag(),
                ':werkzeug' => $werkzeug,
                ':sprache' => $sprache,
                ':typ' => $typ,
                ':filterfeld' => $filter,
                ':ergebnis' => $ergebnis,
            ]);
        } catch (\Throwable) {
            $this->pdo = null;
        }
    }

    /**
     * One day, grouped by tool and result: [{werkzeug, ergebnis, zahl}].
     * An unreachable database yields an empty list, not an exception.
     */
    public function uebersicht(?string $tag = null): array
    {
        try {
            $statement = $this->database()->prepare(
                'SELECT werkzeug, ergebnis, SUM(zahl) AS zahl FROM llb_mcp_nutzung '
                . 'WHERE tag = :tag GROUP BY werkzeug, ergebnis ORDER BY zahl DESC');
            $statement->execute([':tag' => $tag ?? self::tag()]);
            return array_map(static fn (array $row): array => [
                'werkzeug' => (string) $row['werkzeug'],
                'ergebnis' => (string) $row['ergebnis'],
                'zahl' => (int) $row['zahl'],
            ], $statement->fetchAll());
        } catch (\Throwable) {
            $this->pdo = null;
            return [];
        }
    }

    /** Whether the database answers at all; an empty day is not an error. */
    public function verbunden(): bool
    {
        try {
            $this->database()->query('SELECT 1');
            return true;
        } catch (\Throwable) {
            $this->pdo = null;
            return false;
        }
    }

    /**
     * The complete evaluation of one day plus the daily totals of the days
     * before it. Empty on an unreachable database, never an exception.
     *
     * @return array{tag:string, werkzeuge:array, sprachen:array, typen:array,
     *     ergebnisse:array, filter:array, verlauf:array, gesamt:int}
     */
    public function bericht(string $tag, int $tage = 7): array
    {
        $leer = ['tag' => $tag, 'werkzeuge' => [], 'sprachen' => [], 'typen' => [],
                 'ergebnisse' => [], 'filter' => [], 'verlauf' => [], 'gesamt' => 0];
        $tage = max(1, min(31, $tage));
        try {
            $db = $this->database();
            $abfrage = static function (string $sql, array $werte) use ($db): array {
                $statement = $db->prepare($sql);
                $statement->execute($werte);
                return $statement->fetchAll();
            };
            $werkzeuge = $abfrage('SELECT werkzeug, SUM(zahl) AS zahl FROM llb_mcp_nutzung '
                . 'WHERE tag = :tag GROUP BY werkzeug ORDER BY zahl DESC', [':tag' => $tag]);
            $sprachen = $abfrage('SELECT sprache, SUM(zahl) AS zahl FROM llb_mcp_nutzung '
                . 'WHERE tag = :tag GROUP BY sprache ORDER BY zahl DESC', [':tag' => $tag]);
            $typen = $abfrage('SELECT typ, SUM(zahl) AS zahl FROM llb_mcp_nutzung '
                . 'WHERE tag = :tag GROUP BY typ ORDER BY zahl DESC', [':tag' => $tag]);
            $ergebnisse = $abfrage('SELECT ergebnis, SUM(zahl) AS zahl FROM llb_mcp_nutzung '
                . 'WHERE tag = :tag GROUP BY ergebnis ORDER BY zahl DESC', [':tag' => $tag]);
            $filter = $abfrage('SELECT filterfeld, SUM(zahl) AS zahl FROM llb_mcp_nutzung '
                . 'WHERE tag = :tag GROUP BY filterfeld ORDER BY zahl DESC LIMIT 12',
                [':tag' => $tag]);
            // Native MySQL prepares do not allow the same named placeholder
            // more than once.  Using :tag twice made the whole report fall
            // back to an empty result even though the first five queries had
            // valid data.
            $von = (new \DateTimeImmutable($tag, new \DateTimeZone('UTC')))
                ->modify('-' . $tage . ' days')->format('Y-m-d');
            $verlauf = $abfrage('SELECT tag, werkzeug, ergebnis, SUM(zahl) AS zahl '
                . 'FROM llb_mcp_nutzung WHERE tag > :von AND tag <= :bis '
                . 'GROUP BY tag, werkzeug, ergebnis ORDER BY tag, werkzeug',
                [':von' => $von, ':bis' => $tag]);
            $gesamt = 0;
            foreach ($ergebnisse as $row) {
                $gesamt += (int) $row['zahl'];
            }
            return [
                'tag' => $tag,
                'werkzeuge' => self::zahlen($werkzeuge, 'werkzeug'),
                'sprachen' => self::zahlen($sprachen, 'sprache'),
                'typen' => self::zahlen($typen, 'typ'),
                'ergebnisse' => self::zahlen($ergebnisse, 'ergebnis'),
                'filter' => self::zahlen($filter, 'filterfeld'),
                'verlauf' => array_map(static fn (array $row): array => [
                    'tag' => (string) $row['tag'],
                    'werkzeug' => (string) $row['werkzeug'],
                    'ergebnis' => (string) $row['ergebnis'],
                    'zahl' => (int) $row['zahl'],
                ], $verlauf),
                'gesamt' => $gesamt,
            ];
        } catch (\Throwable) {
            $this->pdo = null;
            return $leer;
        }
    }

    /** @param list<array> $rows */
    private static function zahlen(array $rows, string $feld): array
    {
        $out = [];
        foreach ($rows as $row) {
            $out[(string) $row[$feld]] = (int) $row['zahl'];
        }
        return $out;
    }

    public static function tag(?int $zeit = null): string
    {
        return gmdate('Y-m-d', $zeit ?? time());
    }

    /**
     * Fixed vocabulary for every stored value. Unknown tools, languages or
     * results cannot write arbitrary keys; filter names are reduced to the
     * known set and sorted, so one combination is one row.
     *
     * @param list<string> $filter
     * @return array{0:string, 1:string, 2:string, 3:string, 4:string}
     */
    public static function satz(string $werkzeug, string $sprache, string $typ, array $filter,
        string $ergebnis): array
    {
        $werkzeug = in_array($werkzeug, self::TOOLS, true) ? $werkzeug : 'error';
        $sprache = in_array($sprache, Catalogue::LANGS, true) ? $sprache : 'de';
        $typ = preg_match('/^[a-z-]{2,16}$/', $typ) === 1 ? $typ : '';
        $ergebnis = in_array($ergebnis, self::RESULTS, true) ? $ergebnis : 'fehler';
        $filter = array_values(array_unique(array_intersect(
            array_filter($filter, 'is_string'), self::FILTERS)));
        sort($filter);
        return [$werkzeug, $sprache, $typ, implode(',', $filter), $ergebnis];
    }

    private function database(): \PDO
    {
        if ($this->pdo instanceof \PDO) {
            return $this->pdo;
        }
        // Same file and keys as the feedback form and the page-view counter.
        $values = Feedback::readEnv($this->envFile);
        $host = (string) ($values['LLB_FEEDBACK_DB_HOST'] ?? '');
        $name = (string) ($values['LLB_FEEDBACK_DB_NAME'] ?? '');
        $user = (string) ($values['LLB_FEEDBACK_DB_USER'] ?? '');
        if ($host === '' || $name === '' || $user === '') {
            throw new \RuntimeException('Datenbank nicht konfiguriert');
        }
        $this->pdo = new \PDO(
            sprintf('mysql:host=%s;port=%d;dbname=%s;charset=utf8mb4',
                $host, (int) ($values['LLB_FEEDBACK_DB_PORT'] ?? 3306), $name),
            $user,
            (string) ($values['LLB_FEEDBACK_DB_PASSWORD'] ?? ''),
            [
                \PDO::ATTR_ERRMODE => \PDO::ERRMODE_EXCEPTION,
                \PDO::ATTR_EMULATE_PREPARES => false,
                \PDO::ATTR_DEFAULT_FETCH_MODE => \PDO::FETCH_ASSOC,
                \PDO::ATTR_TIMEOUT => 2,
            ],
        );
        return $this->pdo;
    }
}
