<?php

declare(strict_types=1);

namespace Llb;

/**
 * The four short "most opened" lists on the start page.
 *
 * The count itself is `Aufrufe` (`llb_aufrufe`, one row per month, kind and
 * entity). This class turns the running sum over all months into at most five
 * names per group and never lets a database or data problem reach the page:
 * an unreachable database or a missing page model leaves the block out.
 *
 * Two caches keep the landing page cheap:
 *  - `ids` holds the ordered entity keys per kind. It is refreshed from the
 *    database at most every six hours; when that fails, the last known list
 *    stays in use.
 *  - `texte` holds the resolved names and addresses per language, so a page
 *    view reads one small file instead of the catalogue shards (an item page
 *    model is a ~20 MB shard, far too much for a landing page).
 *
 * The counts are page views, not visitors: a reload counts again, and no
 * amount of counting says anything about unique people.
 */
final class Beliebt
{
    /** Kind per group, in the order the page shows them. */
    public const GRUPPEN = [
        'gegenstaende' => 'i',
        'landschaften' => 'area',
        'aufgaben' => 'q',
        'taten' => 'd',
    ];

    private const JE_GRUPPE = 5;

    /** Candidates per group before unusable entries are dropped. */
    private const KANDIDATEN = 8;

    /** Areas need more candidates: sub-areas are dropped, landscapes keep going. */
    private const GEBIETE_KANDIDATEN = 40;

    /** Seconds a cached list stays as it is. */
    private const HALTBARKEIT = 21600; // six hours

    /** Bumped with the cache shape, so an older file is ignored instead of served. */
    private const CACHE_SCHEMA = 1;

    /** phpdata shards for one entity row; small next to a page model. */
    private string $webRoot;

    public function __construct(
        private Data $data,
        private Catalogue $catalogue,
        private string $lang,
        private string $envFile,
        private string $cacheFile,
        ?string $webRoot = null,
    ) {
        $this->webRoot = $webRoot ?? dirname(__DIR__, 2) . '/web';
    }

    /**
     * The groups for the start page: [{schluessel, titel, eintraege: [{name, url}]}].
     *
     * Empty when fewer than three groups can be filled, so a broken database
     * or a catalogue without names shows no half-empty block.
     */
    public function gruppen(): array
    {
        try {
            $cache = $this->lade();
            $arten = $this->kennungen($cache);
            if ($arten === []) {
                return [];
            }
            $texte = $this->texte($cache['texte'][$this->lang] ?? null, $arten);
        } catch (\Throwable) {
            return [];
        }
        $gruppen = [];
        foreach (self::GRUPPEN as $schluessel => $art) {
            $eintraege = $texte[$schluessel] ?? [];
            if ($eintraege === []) {
                continue;
            }
            $gruppen[] = [
                'schluessel' => $schluessel,
                'titel' => $art === 'area' ? 'landscapes' : [
                    'i' => 'items', 'q' => 'quests', 'd' => 'deeds'][$art],
                'eintraege' => $eintraege,
            ];
        }
        return count($gruppen) >= 3 ? $gruppen : [];
    }

    /**
     * Ordered entity keys per kind, from the cache or freshly from the database.
     *
     * A failed read keeps the previous list instead of emptying the block;
     * without any list the block stays away.
     */
    private function kennungen(array $cache): array
    {
        $arten = $cache['ids']['arten'] ?? [];
        $stand = (int) ($cache['ids']['stand'] ?? 0);
        if ($arten !== [] && $stand >= time() - self::HALTBARKEIT) {
            return $arten;
        }
        $frisch = $this->frageDatenbank();
        if ($frisch === null) {
            return $arten;
        }
        $neue = ['stand' => time(), 'arten' => $frisch];
        $cache['ids'] = $neue;
        $this->speichere($cache);
        return $frisch;
    }

    /** The running sum per kind, landscapes only, or null when the database fails. */
    private function frageDatenbank(): ?array
    {
        $aufrufe = new Aufrufe($this->envFile);
        $roh = $aufrufe->spitzeGesamt(array_values(self::GRUPPEN), self::GEBIETE_KANDIDATEN);
        if ($roh === null || $roh === []) {
            return null;
        }
        $arten = [];
        foreach (self::GRUPPEN as $art) {
            $liste = $roh[$art] ?? [];
            $liste = array_slice($liste, 0, 60);
            if ($liste !== []) {
                $arten[$art] = array_map(static fn (array $zeile): string => $zeile[0], $liste);
            }
        }
        return $arten === [] ? null : $arten;
    }

    /**
     * Names and addresses per group for this language, from the cache or from
     * the small entity shards.
     */
    private function texte(?array $gespeichert, array $arten): array
    {
        $stand = (int) ($gespeichert['stand'] ?? 0);
        if ($gespeichert !== null && $stand >= time() - self::HALTBARKEIT) {
            return $gespeichert['gruppen'] ?? [];
        }
        $gruppen = [];
        foreach (self::GRUPPEN as $schluessel => $art) {
            $grenze = $art === 'area' ? self::GEBIETE_KANDIDATEN : self::KANDIDATEN;
            $eintraege = $this->aufloesen($art, $arten[$art] ?? [], $grenze);
            if ($eintraege !== []) {
                $gruppen[$schluessel] = $eintraege;
            }
        }
        if ($gruppen === []) {
            return $gespeichert['gruppen'] ?? [];
        }
        $cache = $this->lade();
        $cache['texte'][$this->lang] = ['stand' => time(), 'gruppen' => $gruppen];
        $this->speichere($cache);
        return $gruppen;
    }

    /** Up to five entries with name and public address; unknown ids are skipped. */
    private function aufloesen(string $art, array $kennungen, int $grenze): array
    {
        $landschaften = null;
        if ($art === 'area') {
            // A sub-area is no landscape: the map navigation decides, and
            // without it the group stays empty instead of lying.
            $landschaften = $this->landschaften();
            if ($landschaften === null) {
                return [];
            }
        }
        $eintraege = [];
        foreach (array_slice($kennungen, 0, $grenze) as $kennung) {
            if (count($eintraege) >= self::JE_GRUPPE) {
                break;
            }
            if ($landschaften !== null && !isset($landschaften[$kennung])) {
                continue;
            }
            $zeile = $this->data->entity($this->lang, $art, (string) $kennung);
            if ($zeile === null) {
                continue;
            }
            $name = $zeile['n'] ?? $zeile['name'] ?? '';
            if (is_array($name)) {
                $name = $name[$this->lang] ?? '';
            }
            $name = trim((string) $name);
            if ($name === '') {
                continue;
            }
            $eintraege[] = [
                'name' => $name,
                'url' => $this->catalogue->route($this->lang, $art, (string) $kennung),
            ];
        }
        return $eintraege;
    }

    /**
     * Landscape map ids from the generated map navigation.
     *
     * `web/gebiete-<sprache>.js` is what the map itself uses to decide which
     * map is a landscape and which one is a sub-area; it bundles nameless
     * duplicates and hides authored story maps. Null when the file is missing
     * or unreadable, and then the block shows no landscapes at all.
     */
    private function landschaften(): ?array
    {
        $roh = @file_get_contents($this->webRoot . '/gebiete-de.js');
        if ($roh === false || !preg_match('/MQL_GEBIETE\s*=\s*(\{.+\})\s*;?\s*$/s', $roh, $treffer)) {
            return null;
        }
        $daten = json_decode($treffer[1], true);
        if (!is_array($daten)) {
            return null;
        }
        $ids = [];
        foreach (($daten['regionen'] ?? []) as $region) {
            foreach (($region['gebiete'] ?? []) as $gebiet) {
                $id = (string) ($gebiet['karte'] ?? '');
                if ($id !== '') {
                    $ids[$id] = true;
                }
            }
        }
        return $ids === [] ? null : $ids;
    }

    private function lade(): array
    {
        if (!is_file($this->cacheFile)) {
            return [];
        }
        $roh = @file_get_contents($this->cacheFile);
        if ($roh === false || $roh === '') {
            return [];
        }
        $daten = json_decode($roh, true);
        if (!is_array($daten) || ($daten['schema'] ?? 0) !== self::CACHE_SCHEMA) {
            return [];
        }
        return $daten;
    }

    /** Written through a temporary file: a half-written cache must never be read. */
    private function speichere(array $cache): void
    {
        $cache['schema'] = self::CACHE_SCHEMA;
        $temporaer = $this->cacheFile . '.' . getmypid() . '.tmp';
        $json = json_encode($cache, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($json === false) {
            return;
        }
        if (@file_put_contents($temporaer, $json, LOCK_EX) === false) {
            return;
        }
        if (!@rename($temporaer, $this->cacheFile)) {
            @unlink($temporaer);
        }
    }
}
