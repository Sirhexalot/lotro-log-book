<?php

declare(strict_types=1);

namespace Llb;

use RuntimeException;

/**
 * Read-only access to the prepared catalogue data.
 *
 * The site is delivered by PHP; it does not write anything. All data files are
 * produced by tools/build_php_data.py and only replaced as a whole release.
 */
final class Data
{
    public function __construct(private string $root)
    {
        if (!is_dir($root)) {
            throw new RuntimeException('Datenverzeichnis fehlt: ' . $root);
        }
    }

    public static function shard(string $identifier): string
    {
        return substr(md5($identifier), 0, 2);
    }

    /** One entity page model, or null when this id has no page. */
    public function page(string $lang, string $kind, string $identifier): ?array
    {
        $file = $this->root . '/' . $lang . '/page-' . $kind . '/'
            . self::shard($identifier) . '.json';
        $entities = $this->read($file)['entities'] ?? [];
        return $entities[$identifier] ?? null;
    }

    /** One raw catalogue record (lists, relations, sitemaps). */
    public function entity(string $lang, string $kind, string $identifier): ?array
    {
        $file = $this->root . '/' . $lang . '/' . $kind . '/'
            . self::shard($identifier) . '.json';
        $entities = $this->read($file)['entities'] ?? [];
        return $entities[$identifier] ?? null;
    }

    /**
     * One overview page model ("de/aufgabe/seite/2/"), or null.
     *
     * List pages are addressed by their own path: the catalogue has too many
     * shapes (type index, pagination, category, quality) for a URI pattern.
     */
    public function listPage(string $key): ?array
    {
        $file = $this->root . '/page-list/' . self::shard($key) . '.json';
        $pages = $this->read($file)['pages'] ?? [];
        return $pages[$key] ?? null;
    }

    public function maps(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/maps.json')['maps'] ?? [];
    }

    public function setIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/sets-index.json');
    }

    public function itemBrowsePage(string $lang, int $page): ?array
    {
        $prefix = $this->root . '/' . $lang . '/items-';
        $index = $this->read($prefix . 'index.json');
        $offset = $index['offsets'][$page - 1] ?? null;
        if ($offset === null || !is_file($prefix . 'pages.jsonl')) {
            return null;
        }
        $handle = fopen($prefix . 'pages.jsonl', 'rb');
        if ($handle === false) {
            return null;
        }
        try {
            $line = fseek($handle, $offset) === 0 ? fgets($handle) : false;
            return $line === false ? null : ['rows' => json_decode($line, true, 32, JSON_THROW_ON_ERROR),
                                             'pages' => count($index['offsets'])];
        } finally {
            fclose($handle);
        }
    }

    public function hasItemBrowsePage(string $lang, int $page): bool
    {
        $index = $this->read($this->root . '/' . $lang . '/items-index.json');
        return isset($index['offsets'][$page - 1]);
    }

    public function browserCounts(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/browser-counts.json');
    }

    /**
     * Item ids whose page answers neither "Vorkommen" nor "Woher".
     *
     * The recipe pages read this at build time; the crafting page receives the
     * list so the ingredient toggle does not open on an empty answer.
     */
    public function zutatenOhneHerkunft(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/zutaten-ohne.json')['ids'] ?? [];
    }

    public function giverIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/givers-index.json');
    }

    public function vendorIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/vendors-index.json');
    }

    public function barterIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/barter-index.json');
    }

    public function vorkommenIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/vorkommen-index.json');
    }

    public function landmarkIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/landmarks-index.json');
    }

    public function factionIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/factions-index.json');
    }

    public function titleIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/titles-index.json');
    }

    /**
     * The warband list. An older catalogue has no such file: the page then
     * exists with an empty list instead of a 404, so a release built from that
     * data still answers every address its menu names.
     */
    public function kampfgruppenIndex(string $lang): array
    {
        $data = $this->read($this->root . '/' . $lang . '/kampfgruppen-index.json');
        if (!$data) {
            return ['labels' => ['area' => [], 'region' => [], 'area_region' => []],
                    'rows' => []];
        }
        return $data;
    }

    public function mountIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mounts-index.json');
    }

    public function hobbyIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/hobby-index.json');
    }

    public function housingIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/housing-index.json');
    }

    public function instanceIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/instances-index.json');
    }

    public function bossIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/bosses-index.json');
    }

    public function instanceDetail(string $lang, string $identifier): ?array
    {
        $details = $this->read($this->root . '/' . $lang . '/instance-details.json')['instances'] ?? [];
        return $details[$identifier] ?? null;
    }

    /** Adventure overview: packs, their areas and the one-time quests. */
    public function adventureIndex(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/abenteuer.json');
    }

    public function has(string $lang, string $kind, string $identifier): bool
    {
        return $this->entity($lang, $kind, $identifier) !== null;
    }

    /** Old deed id -> current id, or null when it is not a replaced duplicate. */
    public function deedRedirect(string $lang, string $identifier): ?string
    {
        $map = $this->read($this->root . '/' . $lang . '/deed-redirects.json')['redirects'] ?? [];
        return $map[$identifier] ?? null;
    }

    /** Read each required bucket once, preserving the fixed relation set. */
    public function relationRows(string $lang, string $kind, array $ids): array
    {
        $buckets = [];
        foreach (array_unique($ids) as $id) {
            $buckets[self::shard((string) $id)][] = (string) $id;
        }
        $rows = [];
        foreach ($buckets as $shard => $members) {
            $entries = $this->read($this->root . '/' . $lang . '/' . $kind . '/' . $shard . '.json')['entities'] ?? [];
            foreach ($members as $id) {
                if (isset($entries[$id])) {
                    $rows[] = $entries[$id];
                }
            }
        }
        return $rows;
    }

    public function itemFilterLabels(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/filter-items.json');
    }

    /**
     * One kind of the MCP search index: rows of
     * [id, name, context, level, min_level, extra]. Empty when the data was
     * built without tools/mcp_index.py.
     */
    public function mcpIndex(string $lang, string $type): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-' . $type . '.json')['rows'] ?? [];
    }

    /** Class key and class names per entry, written by the PHP data build. */
    public function mcpClasses(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-class.json');
    }

    /** Races, proficiencies and catalogue counts per character class. */
    public function mcpClassProfiles(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-class-profile.json');
    }

    /** Item category and type per item, with the labels of the language. */
    public function mcpItemCategories(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-item-categories.json');
    }

    /** Profession and crafting tier per recipe, with their labels. */
    public function mcpRecipes(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-recipes.json');
    }

    /** Stable-master network for the travel planner. */
    public function mcpTravel(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-travel.json');
    }

    /** Players, duration and top level per instance. */
    public function mcpInstances(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-instances.json');
    }

    /** Class text and specializations from the client strings. */
    public function mcpClassGuide(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-class-guide.json');
    }

    /** Profession text, tiers and recipe counts. */
    public function mcpProfessions(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-professions.json');
    }

    /** Level band per area. */
    public function mcpAreas(string $lang): array
    {
        return $this->read($this->root . '/' . $lang . '/mcp-areas.json');
    }

    private function read(string $file): array
    {
        if (!is_file($file)) {
            return [];
        }
        $handle = fopen($file, 'rb');
        if ($handle === false) {
            return [];
        }
        try {
            $raw = stream_get_contents($handle);
        } finally {
            fclose($handle);
        }
        if ($raw === false || $raw === '') {
            return [];
        }
        $data = json_decode($raw, true, 64, JSON_THROW_ON_ERROR);
        return is_array($data) ? $data : [];
    }
}
