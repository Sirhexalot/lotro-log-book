<?php

declare(strict_types=1);

namespace Llb;

use RuntimeException;

/** A tool call that answered with a problem the client may correct. */
final class McpError extends RuntimeException
{
}

/**
 * Read-only MCP endpoint over the prepared catalogue.
 *
 * The server speaks stateless Streamable HTTP: the transport lives in
 * `public/index.php`, this class answers JSON-RPC 2.0 (`initialize`,
 * `tools/list`, `tools/call`, `ping`). The tools search the catalogue, look up
 * entries by stable ID and plan stable-master routes. Usage writes only daily
 * aggregates; there is no session or access to character progress.
 *
 * Data comes from the same prepared shards as the pages (`mcp-<kind>.json`
 * next to the entity shards), so answers cannot drift from the website.
 */
final class Mcp
{
    public const VERSIONS = ['2025-06-18', '2025-03-26', '2024-11-05'];
    public const SERVER = 'lotro-log-book-mcp';
    public const VERSION = '1.0.0';

    /** Public type name -> catalogue kind (Catalogue::route). */
    public const TYPES = [
        'quest' => 'q',
        'deed' => 'd',
        'item' => 'i',
        'recipe' => 'recipe',
        'title' => 'title',
        'virtue' => 'virtue',
        'set' => 'set',
        'quest-giver' => 'giver',
        'vendor' => 'vendor',
        'resource' => 'vorkommen',
        'faction' => 'f',
        'landmark' => 'l',
        'instance' => 'instance',
        'area' => 'area',
        'region' => 'region',
        'class' => 'class',
        'profession' => 'p',
    ];

    /**
     * Common near-misses for a type name. Clients and models shorten
     * `quest-giver` to `giver`, and the French page segment for an area is
     * `zone`; both mean the entry type above, so they resolve instead of
     * failing with a list of types.
     */
    private const TYPE_ALIASES = [
        'giver' => 'quest-giver',
        'questgiver' => 'quest-giver',
        'quest_giver' => 'quest-giver',
        'zone' => 'area',
    ];

    /** Kinds searched when the caller names no type. */
    private const DEFAULT_TYPES = ['quest', 'deed', 'item'];

    private const TYPE_PLURAL = [
        'de' => ['quest' => 'Aufgaben', 'deed' => 'Taten', 'item' => 'Gegenstände',
                 'resource' => 'Vorkommen'],
        'en' => ['quest' => 'quests', 'deed' => 'deeds', 'item' => 'items',
                 'resource' => 'resources'],
        'fr' => ['quest' => 'quêtes', 'deed' => 'prouesses', 'item' => 'objets',
                 'resource' => 'ressources'],
    ];

    private const TYPE_ORDER = [
        'quest' => 0, 'deed' => 1, 'item' => 2, 'recipe' => 3, 'set' => 4,
        'title' => 5, 'virtue' => 6, 'quest-giver' => 7, 'vendor' => 8,
        'faction' => 9, 'landmark' => 10, 'instance' => 11, 'area' => 12, 'region' => 13,
        'resource' => 16,
        'class' => 14, 'profession' => 15,
    ];

    private const LIMIT_MAX = 25;
    private const OFFSET_MAX = 200;
    private const RATE_LIMIT = 60;
    private const RATE_WINDOW = 60;

    private const TYPE_LABEL = [
        'de' => ['quest' => 'Aufgabe', 'deed' => 'Tat', 'item' => 'Gegenstand',
                 'recipe' => 'Rezept', 'title' => 'Titel', 'virtue' => 'Tugend',
                 'set' => 'Set', 'quest-giver' => 'Auftraggeber', 'vendor' => 'Händler',
                 'faction' => 'Fraktion', 'landmark' => 'Landmarke', 'instance' => 'Instanz',
                 'resource' => 'Vorkommen',
                 'area' => 'Gebiet', 'region' => 'Region', 'class' => 'Klasse',
                 'profession' => 'Beruf'],
        'en' => ['quest' => 'quest', 'deed' => 'deed', 'item' => 'item',
                 'recipe' => 'recipe', 'title' => 'title', 'virtue' => 'virtue',
                 'set' => 'set', 'quest-giver' => 'quest giver', 'vendor' => 'vendor',
                 'faction' => 'faction', 'landmark' => 'landmark', 'instance' => 'instance',
                 'resource' => 'resource',
                 'area' => 'area', 'region' => 'region', 'class' => 'class',
                 'profession' => 'Profession'],
        'fr' => ['quest' => 'quête', 'deed' => 'prouesse', 'item' => 'objet',
                 'recipe' => 'recette', 'title' => 'titre', 'virtue' => 'vertu',
                 'set' => 'ensemble', 'quest-giver' => 'donneur de quête', 'vendor' => 'marchand',
                 'faction' => 'faction', 'landmark' => 'site', 'instance' => 'instance',
                 'resource' => 'ressource',
                 'area' => 'zone', 'region' => 'région', 'class' => 'classe',
                 'profession' => 'Métier'],
    ];

    private const LABEL = [
        'de' => [
            'results' => '%d Treffer', 'none' => 'Keine Treffer', 'showing' => 'Es werden %1$d von %2$d Treffern gezeigt.',
            'givers' => 'Auftraggeber', 'place' => 'Ort', 'requirements' => 'Voraussetzungen',
            'rewards' => 'Belohnungen', 'chain' => 'Aufgabenkette', 'objectives' => 'Ziele und Schritte',
            'values' => 'Werte', 'sources' => 'Woher', 'crafted' => 'Hergestellt durch',
            'races' => 'Rassen', 'armour' => 'Rüstung', 'weapons' => 'Waffen',
            'in_catalogue' => 'Im Katalog', 'travel_steps' => 'Etappen',
            'travel_fare' => 'Preis', 'travel_silver' => 'Silber',
            'travel_swift' => 'Schnellreise', 'travel_guide' => 'Führer-Skill',
            'travel_none' => 'Kein Weg über Stallmeister.',
            'travel_same' => 'Start und Ziel sind dieselbe Station.',
            'travel_ambiguous' => 'Mehrdeutig', 'decimal' => ',', 'thousand' => '.',
            'specs' => 'Spezialisierungen', 'traits' => 'Talente',
            'craft_tiers' => 'Stufen', 'craft_recipes' => 'Rezepte',
            'craft_samples' => 'Beispiele',
            'used_for' => 'Wofür', 'set' => 'Set', 'ingredients' => 'Zutaten',
            'optional' => 'Optionale Zutaten', 'results_part' => 'Ergebnis',
            'critical' => 'Kritischer Erfolg', 'places' => 'Orte', 'quests' => 'Aufgaben',
            'stock' => 'Warenangebot', 'barter' => 'Tauschgegenstände', 'tiers' => 'Rufstufen',
            'rep_sources' => 'Rufquellen', 'bosses' => 'Bosse', 'loot' => 'Truhenbeute',
            'children' => 'Untergebiete', 'members' => 'Einträge', 'categories' => 'Art',
            'page' => 'Seite', 'hidden' => 'Ziele und Schritte nur auf Anfrage: include_objectives=true.',
            'more' => 'weitere', 'of' => 'von', 'level' => 'Stufe', 'step' => 'Schritt',
            'one_of' => 'eine davon', 'min_level' => 'ab Stufe',
            'next' => 'Weitere Treffer mit offset=%d.', 'pieces' => 'Teile', 'profession' => 'Beruf', 'tier' => 'Handwerksstufe',
            'category' => 'Kategorie', 'areas' => 'Gebiete', 'maps' => 'Karten',
            'tier' => 'Handwerksstufe', 'spots' => 'Vorkommen',
        ],
        'en' => [
            'results' => '%d results', 'none' => 'No results', 'showing' => 'Showing %1$d of %2$d results.',
            'givers' => 'Quest giver', 'place' => 'Place', 'requirements' => 'Requirements',
            'rewards' => 'Rewards', 'chain' => 'Quest chain', 'objectives' => 'Objectives and steps',
            'values' => 'Values', 'sources' => 'Source', 'crafted' => 'Crafted by',
            'races' => 'Races', 'armour' => 'Armour', 'weapons' => 'Weapons',
            'in_catalogue' => 'In the catalogue', 'travel_steps' => 'Legs',
            'travel_fare' => 'Fare', 'travel_silver' => 'silver',
            'travel_swift' => 'Swift travel', 'travel_guide' => 'Guide skill',
            'travel_none' => 'No route via stable masters.',
            'travel_same' => 'Start and destination are the same station.',
            'travel_ambiguous' => 'Ambiguous', 'decimal' => '.', 'thousand' => ',',
            'specs' => 'Specializations', 'traits' => 'Traits',
            'craft_tiers' => 'Tiers', 'craft_recipes' => 'recipes',
            'craft_samples' => 'Samples',
            'used_for' => 'Used for', 'set' => 'Set', 'ingredients' => 'Ingredients',
            'optional' => 'Optional ingredients', 'results_part' => 'Result',
            'critical' => 'Critical success', 'places' => 'Places', 'quests' => 'Quests',
            'stock' => 'Offers', 'barter' => 'Barter goods', 'tiers' => 'Reputation tiers',
            'rep_sources' => 'Reputation sources', 'bosses' => 'Bosses', 'loot' => 'Chest loot',
            'children' => 'Sub-areas', 'members' => 'Entries', 'categories' => 'Kind',
            'page' => 'Page', 'hidden' => 'Objectives and steps only on request: include_objectives=true.',
            'more' => 'more', 'of' => 'of', 'level' => 'Level', 'step' => 'Step',
            'one_of' => 'one of', 'min_level' => 'from level',
            'next' => 'More results with offset=%d.', 'pieces' => 'pieces', 'profession' => 'Profession', 'tier' => 'Crafting tier',
            'category' => 'Category', 'areas' => 'Areas', 'maps' => 'Maps',
            'tier' => 'Crafting tier', 'spots' => 'Occurrences',
        ],
        'fr' => [
            'results' => '%d résultats', 'none' => 'Aucun résultat', 'showing' => '%1$d résultats sur %2$d affichés.',
            'givers' => 'Donneur de quête', 'place' => 'Lieu', 'requirements' => 'Conditions',
            'rewards' => 'Récompenses', 'chain' => 'Chaîne de quêtes', 'objectives' => 'Objectifs et étapes',
            'values' => 'Valeurs', 'sources' => 'Provenance', 'crafted' => 'Fabriqué par',
            'races' => 'Races', 'armour' => 'Armure', 'weapons' => 'Armes',
            'in_catalogue' => 'Dans le catalogue', 'travel_steps' => 'Étapes',
            'travel_fare' => 'Prix', 'travel_silver' => 'argent',
            'travel_swift' => 'Voyage rapide', 'travel_guide' => 'Compétence de guide',
            'travel_none' => 'Aucun trajet par les maîtres d’écurie.',
            'travel_same' => 'Départ et destination sont la même étape.',
            'travel_ambiguous' => 'Ambigu', 'decimal' => ',', 'thousand' => ' ',
            'specs' => 'Spécialisations', 'traits' => 'Traits',
            'craft_tiers' => 'Paliers', 'craft_recipes' => 'recettes',
            'craft_samples' => 'Exemples',
            'used_for' => 'Pour quoi faire', 'set' => 'Ensemble', 'ingredients' => 'Ingrédients',
            'optional' => 'Ingrédients facultatifs', 'results_part' => 'Résultat',
            'critical' => 'Réussite critique', 'places' => 'Lieux', 'quests' => 'Quêtes',
            'stock' => 'Marchandises', 'barter' => 'Objets d’échange', 'tiers' => 'Paliers de réputation',
            'rep_sources' => 'Sources de réputation', 'bosses' => 'Boss', 'loot' => 'Butin des coffres',
            'children' => 'Sous-zones', 'members' => 'Entrées', 'categories' => 'Type',
            'page' => 'Page', 'hidden' => 'Objectifs et étapes sur demande : include_objectives=true.',
            'more' => 'autres', 'of' => 'sur', 'level' => 'Niveau', 'step' => 'Étape',
            'one_of' => 'un choix', 'min_level' => 'dès le niveau',
            'next' => 'Autres résultats avec offset=%d.', 'pieces' => 'pièces', 'profession' => 'Métier', 'tier' => 'Palier d’artisanat',
            'category' => 'Catégorie', 'areas' => 'Zones', 'maps' => 'Cartes',
            'tier' => 'Palier d’artisanat', 'spots' => 'Gisements',
        ],
    ];

    public function __construct(
        private Catalogue $catalogue,
        private Data $data,
        private string $defaultLanguage = 'de',
        /** Directory for the rate limit; null disables it. */
        private ?string $stateDir = null,
        /** Daily usage counters; null disables them. */
        private ?McpNutzung $nutzung = null,
    ) {
    }

    /** Language of the running call, for section labels built deep inside. */
    private string $activeLang = 'de';

    /** What the last tool call was, for the counter written after the response. */
    private ?array $lastUsage = null;
    /** Canonical catalogue values selected by the last tool call. */
    private array $lastUsageValues = [];
    private ?string $lastInitializeClient = null;

    public static function supportsVersion(string $version): bool
    {
        return in_array($version, self::VERSIONS, true);
    }

    /**
     * One JSON-RPC request.
     *
     * @return array{status:int, body:?array}
     */
    public function handle(array $request): array
    {
        $this->lastUsage = null;
        $this->lastUsageValues = [];
        $this->lastInitializeClient = null;
        if (($request['jsonrpc'] ?? '') !== '2.0') {
            return $this->fail(null, -32600, 'Invalid Request');
        }
        $method = (string) ($request['method'] ?? '');
        $hasId = array_key_exists('id', $request);
        $id = $request['id'] ?? null;
        $params = $request['params'] ?? [];
        if (!is_array($params)) {
            return $this->fail($id, -32602, 'Invalid params');
        }

        if ($method === 'notifications/initialized' || $method === 'notifications/cancelled'
            || $method === 'notifications/roots/list_changed') {
            return ['status' => 202, 'body' => null];
        }
        if (!$hasId && str_starts_with($method, 'notifications/')) {
            return ['status' => 202, 'body' => null];
        }

        $result = match ($method) {
            'initialize' => $this->initialize($params),
            'ping' => (object) [],
            'tools/list' => ['tools' => $this->tools()],
            'tools/call' => $this->call($params),
            default => null,
        };
        if ($result === null) {
            return $this->fail($id, -32601, 'Method not found: ' . $method);
        }
        return ['status' => 200, 'body' => ['jsonrpc' => '2.0', 'id' => $id, 'result' => $result]];
    }

    /** Tool result as a protocol error, used when the call itself is broken. */
    public function protocolError(int $code, string $message, ?string $id = null): array
    {
        return $this->fail($id, $code, $message);
    }

    private function initialize(array $params): array
    {
        if ($this->nutzung !== null) {
            $info = $params['clientInfo'] ?? null;
            $this->lastInitializeClient = McpNutzung::client(is_array($info) ? ($info['name'] ?? null) : null);
        }
        $requested = (string) ($params['protocolVersion'] ?? '');
        $version = self::supportsVersion($requested) ? $requested : self::VERSIONS[0];
        return [
            'protocolVersion' => $version,
            'capabilities' => ['tools' => ['listChanged' => false]],
            'serverInfo' => [
                'name' => self::SERVER,
                'title' => 'LOTRO Log Book',
                'version' => self::VERSION,
            ],
            'instructions' => $this->instructions(),
        ];
    }

    private function instructions(): string
    {
        return <<<'TEXT'
LOTRO Log Book (https://llb.sirhexalot.de/) is a reference for Middle-earth
and a way for players to keep track of their own progress. This read-only
endpoint provides the public reference, based on the game's own client data
and evidenced sources.

Rules for the answer you give a player:
- Use search_catalog to find entries, then get_entry for the entry the player
  asks about. Never invent a place, level, source or reward.
- Choose the language the player writes in: de, en or fr. Names are returned
  in that language, and so is the reward text: a German question with "Bogen"
  needs language=de. Always pass it explicitly; without it the server falls
  back to the client's Accept-Language, which may be English and then finds no
  German reward. Use the localized game names from the results and the
  site's player-facing terms, such as "Aufgaben", "Taten" and "Mindeststufe"
  in German. Keep the answer direct.
- For items, filter by the minimum level a character must have (min_level),
  not by the item level. The item level is the strength of the item.
- Objectives and steps are spoilers and stay hidden unless the player asks for
  them; then call get_entry with include_objectives=true.
- Separate what the catalogue lists from what the player has done. Never claim
  that a quest or deed is open, completed or available to accept from the
  catalogue alone. If the player wants a progress check and your environment
  can read their local Companion export, match quests and deeds by game ID.
  Report completed, started or not recorded. No record does not establish that
  an entry is unstarted or available to accept. Combine the export with class,
  level and profession filters when relevant. The export stays local and is
  never sent to the catalogue.
- A named level is a band, never a lower bound: use min_level = level - 3 and
  max_level = level + 3, plus a landscape when the player names one. Ask for
  the level when it is unclear. Never answer a level question with a table of
  level bands or a catalogue-wide total of thousands of quests.
- For questions about what to do next, offer a selection of relevant entries
  when progress is unavailable. Name their landscape and level, and explain
  the limit once. Ordinary reference questions do not need a progress notice.
- Answer with links. Every hit carries its page URL; name the entry and add the
  link, preferably as a markdown link like [Name](url). Never answer with a bare
  list of names.
- Prefer the catalogue page over repeating long text: it holds the map, icons
  and the complete entry. The map itself is not part of this endpoint.
- A vendor can be found by the item it sells (type vendor, query the item name),
  a quest giver by the area or by a quest (type quest-giver). Use the item page
  when the player asks where an item comes from.
- "Wo farme ich Eichenholz?" is a resource question: the node is "Eichenzweige",
  not the crafted wood. Use type=resource and the node name; the answer names
  profession, crafting tier, the number of spots, the areas and links the
  detail page with all maps. The catalogue has no respawn times, node counts
  per visit or gathering mechanics; say that when asked.
- The catalogue documents no game mechanics (currencies, systems, rotations).
  When asked how something works, say that plainly and offer the entries it
  has instead of explaining the game from memory.
- "How do I get from A to B?" is plan_travel: it returns the chain of
  stable-master legs, fare, swift travel and the level, quest or reputation a
  leg needs. It knows no walking routes, durations or unlocked skills, so say
  that when asked for them.
- "Tausch" in an item's sections is its barter list with the prices; barter
  vendors are found with type vendor and the query "Tauschhändler" (or by a
  place).
- Items are filtered by category (category=LEGENDARY_WEAPON, WEAPON, ARMOUR and
  their names), by type (item_type=BOW, SWORD) and by slot (slot=HEAD, CHEST,
  FEET or Kopf, Brust, Füße). "Legendary bows" is category=LEGENDARY_WEAPON with
  item_type=BOW; pass type=item with them.
- Recipes are filtered by profession (profession=WOODWORKER or Drechsler) and
  crafting tier (tier=4 or Virtuose). A crafting question is answered with
  type=recipe; do not fall back to items or quests.
- Sets take the class filter and a level range; their level is the lowest
  required level of a piece.
- A profession is an entry of its own: get_entry type=profession id=FORESTER
  (WOODWORKER, SCHOLAR …) returns the client's text, the tiers with their
  recipe counts and samples, and the page link. search_catalog
  type=profession lists the ten professions.
- Instances take cluster (Defensiv, Schlachtzug …), players (group size) and
  max_duration (minutes).
- Areas take a level range: an area matches when quests of that band exist
  there, not when the area starts at that level.
- Vendors take a level range on the level their stock starts at.
- "Vorkommen" names the gathering spots of a raw material, grouped by
  region › landscape, with the number of spots. A vendor, gathering spot or
  quest row in "Woher" or "Vorkommen" is evidence; name the area as the
  catalogue does.
- A missing "Woher" or "Vorkommen" section means the catalogue has no evidenced
  source for that entry. Say that and point to the page; never claim the item
  does not exist, and never fill the gap from other websites.
- For class questions narrow with the class parameter (Hunter, Jäger,
  Chasseur) instead of searching for the class name alone: it returns class
  quests, the class deeds that grant traits and class-restricted gear.
- The class profile is an entry of its own: get_entry with type class and id
  Hunter (Jäger, Chasseur). It brings the client's own class text, the three
  specializations with their descriptions and trait names, the races, armour
  and weapon types with their unlock level, and how many quests, deeds and
  items the catalogue holds. Quote it; never add mechanics from memory.
- Trait trees are documented as specializations with their traits, but the
  catalogue has no rotations, gear builds or playstyle advice. Say that
  plainly; the class entry covers the rest.
- A broad name query can match thousands of rows. Narrow it by type, class,
  level or area; never answer with unrelated name matches.
TEXT;
    }

    private function tools(): array
    {
        $type = ['type' => 'string', 'enum' => array_merge(array_keys(self::TYPES),
                                                             array_keys(self::TYPE_ALIASES))];
        return [
            [
                'name' => 'search_catalog',
                'title' => 'Search the LOTRO Log Book',
                'description' => 'Search quests, deeds, items, crafting resources, recipes, titles, virtues, sets, '
                    . 'quest givers, vendors, factions, landmarks, instances, areas, regions and '
                    . 'character classes. Give a query, a type, an area, a reward, a class or a '
                    . 'level range. Returns id, type, '
                    . 'name, context, level, minimum level and the page URL. Link every hit '
                    . 'in the answer. Evidence only: nothing is guessed.',
                'inputSchema' => [
                    'type' => 'object',
                    'properties' => [
                        'query' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 120,
                                    'description' => 'Part of a name, a quest giver or a place. '
                                        . 'Several words must all match.'],
                        'type' => $type + ['description' => 'Restrict to one entry type. '
                            . 'Without it quests, deeds and items are searched.'],
                        'language' => ['type' => 'string', 'enum' => Catalogue::LANGS,
                                       'description' => 'Language of names, default de.'],
                        'min_level' => ['type' => 'integer', 'minimum' => 0, 'maximum' => 200,
                                        'description' => 'Lowest level; for items the minimum level '
                                            . 'a character must have. A level question uses '
                                            . 'level - 3 together with max_level level + 3.'],
                        'max_level' => ['type' => 'integer', 'minimum' => 0, 'maximum' => 200,
                                        'description' => 'Highest level.'],
                        'area' => ['type' => 'string', 'maxLength' => 80,
                                   'description' => 'Region or landscape name, e.g. Breeland.'],
                        'reward' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 80,
                                     'description' => 'Only quests and deeds that give a reward '
                                         . 'whose name contains this text in the search '
                                         . 'language, e.g. Bogen with language=de.'],
                        'class' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 60,
                                    'description' => 'Only entries of one character class, e.g. '
                                        . 'Hunter, Jäger or Chasseur. Applies to quests, deeds '
                                        . 'and items; class quests, class deeds (the ones that '
                                        . 'grant traits) and class-restricted gear.'],
                        'category' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 40,
                                       'description' => 'Items only: category such as '
                                           . 'LEGENDARY_WEAPON, WEAPON, ARMOUR or their names '
                                           . '(Legendäre Waffe, Legendary weapon).'],
                        'item_type' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 40,
                                        'description' => 'Items only: type such as BOW, SWORD, '
                                            . 'LIGHT or their names (Bogen, Schwert). Combine '
                                            . 'with category for legendary bows.'],
                        'slot' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 40,
                                   'description' => 'Items only: worn slot such as HEAD, CHEST, '
                                       . 'FEET or their names (Kopf, Brust, Füße).'],
                        'profession' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 40,
                                         'description' => 'Recipes only: crafting profession such '
                                             . 'as WOODWORKER, FORESTER or their names (Drechsler, '
                                             . 'Förster, Woodworker).'],
                        'tier' => ['type' => 'string', 'minLength' => 1, 'maxLength' => 30,
                                   'description' => 'Recipes only: crafting tier as a number (1) '
                                       . 'or its name (Lehrling, Virtuose).'],
                        'cluster' => ['type' => 'string', 'minLength' => 3, 'maxLength' => 40,
                                      'description' => 'Instances only: cluster such as '
                                          . 'Defensiv, Schlachtzug or Angriff.'],
                        'players' => ['type' => 'integer', 'minimum' => 1, 'maximum' => 24,
                                      'description' => 'Instances only: group size, e.g. 3 for a '
                                          . 'three-player instance.'],
                        'max_duration' => ['type' => 'integer', 'minimum' => 1, 'maximum' => 600,
                                           'description' => 'Instances only: longest duration in '
                                               . 'minutes the catalogue records.'],
                        'limit' => ['type' => 'integer', 'minimum' => 1, 'maximum' => self::LIMIT_MAX,
                                    'description' => 'Hits per call, default 10.'],
                        'offset' => ['type' => 'integer', 'minimum' => 0, 'maximum' => self::OFFSET_MAX,
                                     'description' => 'Skip this many hits, for a next page.'],
                    ],
                    'required' => [],
                    'additionalProperties' => false,
                ],
                'annotations' => ['readOnlyHint' => true, 'openWorldHint' => false],
            ],
            [
                'name' => 'get_entry',
                'title' => 'Read one catalogue entry',
                'description' => 'Read one entry by its stable ID: facts, description, place, '
                    . 'quest giver, requirements, rewards, sources or members, depending on the type. '
                    . 'Objectives and steps only with include_objectives=true.',
                'inputSchema' => [
                    'type' => 'object',
                    'properties' => [
                        'id' => ['type' => 'string', 'minLength' => 1, 'maxLength' => 16,
                                 'description' => 'Stable catalogue ID from search_catalog.'],
                        'type' => $type,
                        'language' => ['type' => 'string', 'enum' => Catalogue::LANGS,
                                       'description' => 'Language of names, default de.'],
                        'include_objectives' => ['type' => 'boolean',
                                                 'description' => 'Include objectives and steps. '
                                                     . 'This reveals spoilers; default false.'],
                    ],
                    'required' => ['id', 'type'],
                    'additionalProperties' => false,
                ],
                'annotations' => ['readOnlyHint' => true, 'openWorldHint' => false],
            ],
            [
                'name' => 'plan_travel',
                'title' => 'Plan a route via stable masters',
                'description' => 'Plan how to get from one place to another with the stable '
                    . 'masters: the chain of legs, the fare, swift travel and the level, quest '
                    . 'or reputation a leg needs. Names or game coordinates, e.g. "Bree" or '
                    . '"28.2S 92.8W". Walking routes, durations and kilometres are not part of '
                    . 'the catalogue.',
                'inputSchema' => [
                    'type' => 'object',
                    'properties' => [
                        'from' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 120,
                                   'description' => 'Start: a stable-master station, a place '
                                       . 'name or game coordinates.'],
                        'to' => ['type' => 'string', 'minLength' => 2, 'maxLength' => 120,
                                 'description' => 'Destination, same forms as from.'],
                        'language' => ['type' => 'string', 'enum' => Catalogue::LANGS,
                                       'description' => 'Language of names, default de.'],
                        'avoid_swift' => ['type' => 'boolean',
                                          'description' => 'Only normal rides, no swift travel.'],
                    ],
                    'required' => ['from', 'to'],
                    'additionalProperties' => false,
                ],
                'annotations' => ['readOnlyHint' => true, 'openWorldHint' => false],
            ],
        ];
    }

    /** @return array{content:array, structuredContent:array, isError:bool} */
    private function call(array $params): array
    {
        $name = (string) ($params['name'] ?? '');
        $arguments = $params['arguments'] ?? [];
        if (!is_array($arguments)) {
            return $this->toolFailure('Invalid arguments');
        }
        try {
            $answer = match ($name) {
                'search_catalog' => $this->searchCatalog($arguments),
                'get_entry' => $this->getEntry($arguments),
                'plan_travel' => $this->planTravel($arguments),
                default => throw new McpError('Unknown tool: ' . $name),
            };
        } catch (McpError $error) {
            $this->lastUsage = [$name, $this->language($arguments), $this->argumentType($arguments),
                                $name === 'get_entry' ? [] : $this->filterNames($arguments), 'fehler'];
            return $this->toolFailure($error->getMessage());
        }
        $types = $answer['data']['type'] ?? null;
        $typ = is_array($types)
            ? (count($types) === 1 ? (string) $types[0] : 'default')
            : (is_string($types) ? $types : $this->argumentType($arguments));
        $ergebnis = isset($answer['data']['total']) && (int) $answer['data']['total'] === 0
            ? 'leer' : 'treffer';
        $this->lastUsage = [$name, (string) ($answer['data']['language'] ?? $this->language($arguments)),
                            $typ, $name === 'get_entry' ? [] : $this->filterNames($arguments), $ergebnis];
        return [
            'content' => [['type' => 'text', 'text' => $answer['text']]],
            'structuredContent' => $answer['data'],
            'isError' => false,
        ];
    }

    private function toolFailure(string $message): array
    {
        return [
            'content' => [['type' => 'text', 'text' => $message]],
            'isError' => true,
        ];
    }

    // ---------------------------------------------------------------- search

    private function searchCatalog(array $arguments): array
    {
        $lang = $this->activeLang = $this->language($arguments);
        $query = trim($this->stringArg($arguments, 'query'));
        $area = trim($this->stringArg($arguments, 'area'));
        $reward = trim($this->stringArg($arguments, 'reward'));
        $class = trim($this->stringArg($arguments, 'class'));
        $category = trim($this->stringArg($arguments, 'category'));
        $itemType = trim($this->stringArg($arguments, 'item_type'));
        $slot = trim($this->stringArg($arguments, 'slot'));
        $profession = trim($this->stringArg($arguments, 'profession'));
        $tier = trim($this->stringArg($arguments, 'tier'));
        $cluster = trim($this->stringArg($arguments, 'cluster'));
        $players = $this->optionalInt($arguments['players'] ?? null, 'players');
        $maxDuration = $this->optionalInt($arguments['max_duration'] ?? null, 'max_duration');
        $type = $this->canonicalType($this->stringArg($arguments, 'type'));
        $limit = $this->clampInt($arguments['limit'] ?? 10, 1, self::LIMIT_MAX, 10);
        $offset = $this->clampInt($arguments['offset'] ?? 0, 0, self::OFFSET_MAX, 0);
        $minLevel = $this->optionalInt($arguments['min_level'] ?? null, 'min_level');
        $maxLevel = $this->optionalInt($arguments['max_level'] ?? null, 'max_level');
        if ($minLevel !== null && $maxLevel !== null && $minLevel > $maxLevel) {
            throw new McpError('min_level must not be greater than max_level.');
        }
        if ($query === '' && $area === '' && $reward === '' && $class === ''
            && $category === '' && $itemType === '' && $slot === ''
            && $profession === '' && $tier === '' && $cluster === ''
            && $players === null && $maxDuration === null && $minLevel === null
            && $maxLevel === null && $type === '') {
            throw new McpError('Give a query, a type, an area, a reward, a class, an item '
                . 'category, a profession, a crafting tier or a level range.');
        }
        if ($reward !== '' && mb_strlen($reward, 'UTF-8') < 2) {
            throw new McpError('The reward needs at least two characters.');
        }
        if ($class !== '' && mb_strlen($class, 'UTF-8') < 2) {
            throw new McpError('The class needs at least two characters.');
        }
        if ($query !== '' && mb_strlen($query, 'UTF-8') < 2) {
            throw new McpError('The query needs at least two characters.');
        }
        if ($type !== '' && !isset(self::TYPES[$type])) {
            throw new McpError('Unknown type: ' . $type . '. Known types: '
                . implode(', ', array_keys(self::TYPES))
                . '. For a route between two places use plan_travel, not search_catalog.');
        }

        if (($profession !== '' || $tier !== '') && $type === '') {
            // A crafting question is a recipe question; do not fall back to
            // quests, deeds and items.
            $type = 'recipe';
        }
        if (($players !== null || $maxDuration !== null || $cluster !== '') && $type === '') {
            $type = 'instance';
        }
        $types = $type === '' ? self::DEFAULT_TYPES : [$type];
        $classes = null;
        if ($class !== '') {
            foreach ($types as $oneType) {
                if (!in_array($oneType, ['quest', 'deed', 'item', 'set'], true)) {
                    throw new McpError('The class filter applies to quests, deeds, items and sets.');
                }
            }
            $classes = $this->classFilter($lang, $class);
        }
        $recipes = null;
        if ($profession !== '' || $tier !== '') {
            if ($types !== ['recipe']) {
                throw new McpError('The profession filter applies to recipes; pass type=recipe.');
            }
            $recipes = $this->recipeFilter($lang, $profession, $tier);
        }
        $instances = null;
        if ($players !== null || $maxDuration !== null || $cluster !== '') {
            if ($types !== ['instance']) {
                throw new McpError('The group filters apply to instances; pass type=instance.');
            }
            $instances = $this->data->mcpInstances($lang)['instances'] ?? [];
        }
        $areaBands = null;
        if ($types === ['area'] && ($minLevel !== null || $maxLevel !== null)) {
            $areaBands = $this->data->mcpAreas($lang)['areas'] ?? [];
        }
        $categories = null;
        if ($category !== '' || $itemType !== '' || $slot !== '') {
            if ($types !== ['item']) {
                throw new McpError('The category filter applies to items; pass type=item.');
            }
            $categories = $this->itemCategoryFilter($lang, $category, $itemType, $slot);
        }
        $foldedArea = $area === '' ? '' : self::fold($area);
        $foldedCluster = $cluster === '' ? '' : self::fold($cluster);
        if ($this->nutzung !== null) {
            $values = [
                'class' => $classes['key'] ?? null,
                'category' => $categories['category'] ?? null,
                'item_type' => $categories['type'] ?? null,
                'slot' => $categories['slot'] ?? null,
                'profession' => $recipes['profession'] ?? null,
                'tier' => $recipes['tier'] ?? null,
                'min_level' => $minLevel !== null && $minLevel >= 0 && $minLevel <= 200 ? $minLevel : null,
                'max_level' => $maxLevel !== null && $maxLevel >= 0 && $maxLevel <= 200 ? $maxLevel : null,
                'players' => $players !== null && $players >= 1 && $players <= 24 ? $players : null,
                'max_duration' => $maxDuration !== null && $maxDuration >= 1 && $maxDuration <= 600
                    ? $maxDuration : null,
            ];
            if ($foldedArea !== '') {
                foreach (['region', 'area'] as $areaType) {
                    foreach ($this->indexRows($lang, $areaType) as [$key, $label]) {
                        if (self::fold((string) $label) === $foldedArea || (string) $key === $area) {
                            $values['area'] = (string) $key;
                            break 2;
                        }
                    }
                }
            }
            $this->lastUsageValues = $values;
        }
        $rewardTerms = $reward === '' ? [] : explode(' ', self::fold($reward));
        $terms = $query === '' ? [] : explode(' ', self::fold($query));

        $hits = [];
        foreach ($types as $oneType) {
            foreach ($this->indexRows($lang, $oneType) as $row) {
                [$id, $name, $context, $level, $min, $extra] = $row;
                if ($classes !== null && ($classes['byId'][$id] ?? '') !== $classes['key']) {
                    continue;
                }
                $instanceCluster = $cluster === '' ? '' : self::fold((string) $context);
                if ($cluster !== '' && !str_contains($instanceCluster, $foldedCluster)) {
                    continue;
                }
                if ($this->nutzung !== null && $foldedCluster !== '' && $instanceCluster === $foldedCluster) {
                    $this->lastUsageValues['cluster'] = (string) $context;
                }
                if ($instances !== null) {
                    $meta = $instances[$id] ?? null;
                    if ($meta === null
                        || ($players !== null && (int) $meta[0] !== $players)
                        || ($maxDuration !== null && ((int) $meta[1] === 0 || (int) $meta[1] > $maxDuration))) {
                        continue;
                    }
                }
                if ($recipes !== null) {
                    $recipe = $recipes['byId'][$id] ?? null;
                    if ($recipe === null
                        || ($recipes['profession'] !== '' && $recipe[0] !== $recipes['profession'])
                        || ($recipes['tier'] !== null && (int) $recipe[1] !== $recipes['tier'])) {
                        continue;
                    }
                }
                if ($categories !== null) {
                    $entryTypes = $categories['byId'][$id] ?? null;
                    if ($entryTypes === null
                        || ($categories['category'] !== '' && ($entryTypes[0] ?? '') !== $categories['category'])
                        || ($categories['type'] !== '' && ($entryTypes[1] ?? '') !== $categories['type'])
                        || ($categories['slot'] !== '' && ($entryTypes[2] ?? '') !== $categories['slot'])) {
                        continue;
                    }
                }
                $rewardText = (string) ($row[6] ?? '');
                $foldedName = self::fold((string) $name);
                $haystack = $foldedName . ' ' . self::fold((string) $context) . ' ' . self::fold((string) $extra);
                if ($terms !== []) {
                    foreach ($terms as $term) {
                        if (!str_contains($haystack, $term)) {
                            continue 2;
                        }
                    }
                }
                if ($foldedArea !== '' && !str_contains(self::fold((string) $context), $foldedArea)) {
                    continue;
                }
                if ($rewardTerms !== []) {
                    $foldedRewards = self::fold($rewardText);
                    if (!$this->rewardMatches($foldedRewards, $rewardTerms, $lang)) {
                        continue;
                    }
                }
                if ($areaBands !== null) {
                    // An area has a band, not a level: it matches when quests
                    // in the requested range exist there.
                    $band = $areaBands[$id] ?? null;
                    if ($band === null) {
                        continue;
                    }
                    if ($minLevel !== null && (int) $band[1] < $minLevel) {
                        continue;
                    }
                    if ($maxLevel !== null && (int) $band[0] > $maxLevel) {
                        continue;
                    }
                } else {
                    // Items are filtered by the wear requirement, everything
                    // else by the level the page shows.
                    $useLevel = $oneType === 'item' ? ($min ?? $level) : $level;
                    if ($minLevel !== null && ($useLevel === null || $useLevel < $minLevel)) {
                        continue;
                    }
                    if ($maxLevel !== null && ($useLevel === null || $useLevel > $maxLevel)) {
                        continue;
                    }
                }
                // A flat tuple keeps a broad search inside the memory limit;
                // the result rows are built only for the requested page.
                $hits[] = [
                    $this->score($foldedName, $query === '' ? '' : self::fold($query)),
                    self::TYPE_ORDER[$oneType] ?? 99,
                    $foldedName,
                    $oneType,
                    (string) $id,
                    (string) $name,
                    (string) $context,
                    $level,
                    $min,
                    $rewardTerms === [] ? [] : $this->matchingRewards($rewardText, $rewardTerms, $lang),
                ];
            }
        }
        usort($hits, static fn (array $a, array $b): int => ($a[0] <=> $b[0])
            ?: ($a[1] <=> $b[1])
            ?: strcmp($a[2], $b[2])
            ?: strcmp($a[4], $b[4]));
        $total = count($hits);
        $page = [];
        foreach (array_slice($hits, $offset, $limit) as $hit) {
            $row = [
                'type' => $hit[3],
                'id' => $hit[4],
                'name' => $hit[5],
                'context' => $hit[6],
                'level' => $hit[7],
                'min_level' => $hit[8],
                'url' => $this->url($lang, self::TYPES[$hit[3]], $hit[4]),
            ];
            if ($hit[9] !== []) {
                $row['reward_matches'] = $hit[9];
            }
            $page[] = $row;
        }

        $labels = self::LABEL[$lang];
        $lines = [];
        if ($total === 0) {
            $lines[] = $labels['none'];
        } else {
            $lines[] = sprintf($labels['results'], $total);
            if ($total > count($page)) {
                $lines[] = sprintf($labels['showing'], count($page), $total);
            }
            foreach ($page as $hit) {
                $facts = [self::TYPE_LABEL[$lang][$hit['type']]];
                if ($hit['type'] === 'item') {
                    // The wear requirement decides, never the item level.
                    if ($hit['min_level'] !== null) {
                        $facts[] = $labels['min_level'] . ' ' . $hit['min_level'];
                    }
                } elseif ($hit['level'] !== null) {
                    $facts[] = $labels['level'] . ' ' . $hit['level'];
                }
                $line = '- ' . $hit['name'] . ' (' . implode(', ', $facts) . ')';
                if ($hit['context'] !== '') {
                    $line .= ' — ' . $hit['context'];
                }
                if (!empty($hit['reward_matches'])) {
                    $line .= ' — ' . $labels['rewards'] . ': ' . implode(', ', $hit['reward_matches']);
                }
                $lines[] = $line . "\n  " . $hit['url'];
            }
            if ($total > $offset + count($page)) {
                $lines[] = sprintf($labels['next'], $offset + count($page));
            }
        }

        $data = [
            'language' => $lang,
            'query' => $query,
            'type' => $type === '' ? self::DEFAULT_TYPES : [$type],
            'area' => $area === '' ? null : $area,
            'reward' => $reward === '' ? null : $reward,
            'total' => $total,
            'offset' => $offset,
            'returned' => count($page),
            'results' => $page,
        ];
        return ['data' => $data, 'text' => implode("\n", $lines)];
    }

    /** The reward names that made a hit match, at most five and unique. */
    private function matchingRewards(string $rewards, array $terms, string $lang): array
    {
        $out = [];
        foreach (explode('|', $rewards) as $name) {
            $name = trim($name);
            if ($name === '' || isset($out[$name])) {
                continue;
            }
            if (!$this->rewardMatches(self::fold($name), $terms, $lang)) {
                continue;
            }
            $out[$name] = $name;
        }
        return array_slice(array_values($out), 0, 5);
    }

    /**
     * A reward word matches at a word start, with a common inflection suffix:
     * "bogen" finds "Bogens", "bow" does not find "Bowl".
     */
    private function rewardMatches(string $foldedName, array $terms, string $lang): bool
    {
        $words = preg_split('/\s+/u', $foldedName, -1, PREG_SPLIT_NO_EMPTY) ?: [];
        foreach ($terms as $term) {
            if (str_contains($term, ' ')) {
                if (!str_contains($foldedName, $term)) {
                    return false;
                }
                continue;
            }
            $found = false;
            foreach ($words as $word) {
                if (!str_starts_with($word, $term)) {
                    continue;
                }
                $suffix = substr($word, strlen($term));
                if (in_array($suffix, ['', 's', 'es', 'en', 'er', 'e', 'n'], true)) {
                    $found = true;
                    break;
                }
            }
            // German builds the noun last: "Bogen" must find "Jagdbogen".
            // English keeps the word start only, so "bow" never finds "Bowl".
            if (!$found && $lang === 'de' && mb_strlen($term, 'UTF-8') >= 4) {
                foreach ($words as $word) {
                    if (mb_strlen($word, 'UTF-8') > mb_strlen($term, 'UTF-8')
                        && str_ends_with($word, $term)) {
                        $found = true;
                        break;
                    }
                }
            }
            if (!$found) {
                return false;
            }
        }
        return true;
    }

    private function score(string $foldedName, string $foldedQuery): int
    {
        if ($foldedQuery === '') {
            return 5;
        }
        if ($foldedName === $foldedQuery) {
            return 0;
        }
        if (str_starts_with($foldedName, $foldedQuery)) {
            return 1;
        }
        if (preg_match('/(^| )' . preg_quote($foldedQuery, '/') . '/u', $foldedName) === 1) {
            return 2;
        }
        if (str_contains($foldedName, $foldedQuery)) {
            return 3;
        }
        return 4;
    }

    /** Index rows of one type, read once per call. */
    private function indexRows(string $lang, string $type): array
    {
        // The class rows live in mcp-classes.json; mcp-class.json holds the
        // entry → class map the filter reads. Professions have their own index
        // because the detail file is mcp-professions.json.
        $file = match ($type) {
            'class' => 'classes',
            'profession' => 'profession-index',
            default => $type,
        };
        $rows = $this->data->mcpIndex($lang, $file);
        return is_array($rows) ? $rows : [];
    }

    /**
     * Resolve a class name to its stable key and hand back the map entry → class.
     *
     * The catalogue stores the class of a quest only as a translated label, of a
     * deed in the class catalogue and of an item as its requirement. The data
     * build normalises all three to the English key; the names travel along so
     * "Hunter", "Jäger" and "Chasseur" all answer.
     *
     * @return array{key:string, byId:array<string,string>}
     */
    private function classFilter(string $lang, string $given): array
    {
        $file = $this->data->mcpClasses($lang);
        $byId = is_array($file['classes'] ?? null) ? $file['classes'] : [];
        $names = is_array($file['names'] ?? null) ? $file['names'] : [];
        $needle = self::fold($given);
        $key = null;
        foreach ($names as $candidate => $list) {
            $words = array_merge([(string) $candidate], array_map('strval', (array) $list));
            foreach ($words as $word) {
                if (self::fold($word) === $needle) {
                    $key = (string) $candidate;
                    break 2;
                }
            }
        }
        if ($key === null) {
            $known = array_keys($names);
            sort($known);
            throw new McpError('Unknown class: ' . $given
                . ($known === [] ? '' : '. Known classes: ' . implode(', ', $known)));
        }
        return ['key' => $key, 'byId' => $byId];
    }

    /**
     * One character class: races, armour and weapon proficiencies with their
     * unlock level, and what the catalogue holds for it. The class page is an
     * application that a client without a browser cannot read, so the data
     * comes from the same build that feeds the MCP class filter.
     */
    private function classEntry(string $lang, string $given): array
    {
        $resolved = $this->classFilter($lang, $given);
        $key = $resolved['key'];
        $profiles = $this->data->mcpClassProfiles($lang);
        $profile = $profiles['classes'][$key] ?? null;
        if (!is_array($profile)) {
            throw new McpError('No class profile for ' . $given . ' in ' . $lang . '.');
        }
        $labels = self::LABEL[$lang];
        $plural = self::TYPE_PLURAL[$lang];
        $url = rtrim($this->catalogue->base, '/')
            . $this->catalogue->appRoute($lang, 'klassen') . '?klasse=' . rawurlencode($key);
        $guide = $this->data->mcpClassGuide($lang)['classes'][$key] ?? [];
        $sections = [];
        $specRows = [];
        foreach ($guide['specs'] ?? [] as $spec) {
            $traits = array_values(array_filter((array) ($spec['traits'] ?? [])));
            $extra = trim((string) ($spec['description'] ?? ''));
            if ($traits !== []) {
                $extra = trim($extra . ($extra !== '' ? ' · ' : '')
                    . count($traits) . ' ' . $labels['traits'] . ': '
                    . implode(', ', array_slice($traits, 0, 6))
                    . (count($traits) > 6 ? ' …' : ''));
            }
            $specRows[] = ['text' => (string) ($spec['name'] ?? ''), 'extra' => $extra,
                           'url' => $url];
        }
        if ($specRows !== []) {
            $sections[] = $this->section($labels['specs'], $specRows);
        }
        $races = [];
        foreach ($profile['races'] ?? [] as $race) {
            $races[] = ['text' => (string) $race, 'extra' => '', 'url' => null];
        }
        if ($races !== []) {
            $sections[] = $this->section($labels['races'], $races);
        }
        foreach ([['armour', $labels['armour']], ['weapons', $labels['weapons']]] as [$field, $label]) {
            $rows = [];
            foreach ($profile[$field] ?? [] as $entry) {
                [$name, $level] = [(string) ($entry[0] ?? ''), (int) ($entry[1] ?? 0)];
                if ($name === '') {
                    continue;
                }
                $rows[] = ['text' => $name,
                           'extra' => $level > 1 ? sprintf('%s %d', $labels['min_level'], $level) : '',
                           'url' => null];
            }
            if ($rows !== []) {
                $sections[] = $this->section($label, $rows);
            }
        }
        $rows = [];
        foreach ([['quests', $plural['quest']], ['deeds', $plural['deed']], ['items', $plural['item']]] as [$field, $label]) {
            $count = (int) ($profile[$field] ?? 0);
            if ($count > 0) {
                $rows[] = ['text' => ucfirst($label), 'extra' => (string) $count, 'url' => $url];
            }
        }
        if ($rows !== []) {
            $sections[] = $this->section($labels['in_catalogue'], $rows);
        }
        return [
            'type' => 'class',
            'id' => $key,
            'name' => (string) ($profile['name'] ?? $key),
            'language' => $lang,
            'facts' => [],
            'description' => implode("\n", array_filter((array) ($guide['description'] ?? []))),
            'sections' => $sections,
            'objectives_hidden' => false,
            'url' => $url,
        ];
    }

    /**
     * Resolve an item category and type to their client keys.
     *
     * Accepts the stable key or the label of the language ("LEGENDARY_WEAPON",
     * "Legendäre Waffe", "Arme légendaire"), so a model need not know which
     * spelling the catalogue uses.
     *
     * @return array{category:string, type:string, byId:array<string,array<int,string>>}
     */
    private function itemCategoryFilter(string $lang, string $category, string $type,
                                       string $slot = ''): array
    {
        $file = $this->data->mcpItemCategories($lang);
        $byId = is_array($file['items'] ?? null) ? $file['items'] : [];
        $names = is_array($file['names'] ?? null) ? $file['names'] : [];
        $typeNames = is_array($file['type_names'] ?? null) ? $file['type_names'] : [];
        $slotNames = is_array($file['slot_names'] ?? null) ? $file['slot_names'] : [];
        $resolve = static function (string $given, array $map): string {
            $needle = self::fold($given);
            foreach ($map as $key => $label) {
                if (self::fold((string) $key) === $needle
                    || (string) $label !== '' && self::fold((string) $label) === $needle) {
                    return (string) $key;
                }
            }
            return '';
        };
        $cat = $category === '' ? '' : $resolve($category, $names);
        if ($category !== '' && $cat === '') {
            throw new McpError('Unknown item category: ' . $category
                . '. Known categories: ' . implode(', ', array_keys($names)));
        }
        $kind = $type === '' ? '' : $resolve($type, $typeNames);
        if ($type !== '' && $kind === '') {
            throw new McpError('Unknown item type: ' . $type
                . '. Known types: ' . implode(', ', array_keys($typeNames)));
        }
        $platz = $slot === '' ? '' : $resolve($slot, $slotNames);
        if ($slot !== '' && $platz === '') {
            throw new McpError('Unknown item slot: ' . $slot
                . '. Known slots: ' . implode(', ', array_keys($slotNames)));
        }
        return ['category' => $cat, 'type' => $kind, 'slot' => $platz, 'byId' => $byId];
    }

    /**
     * Resolve a crafting profession and tier to their keys.
     *
     * Accepts the client key or a label of the language ("WOODWORKER",
     * "Drechsler") and a tier as a number or its label ("4", "Virtuose").
     *
     * @return array{profession:string, tier:?int, byId:array<string,array<int,mixed>>}
     */
    private function recipeFilter(string $lang, string $profession, string $tier): array
    {
        $file = $this->data->mcpRecipes($lang);
        $byId = is_array($file['recipes'] ?? null) ? $file['recipes'] : [];
        $professions = is_array($file['professions'] ?? null) ? $file['professions'] : [];
        $tiers = is_array($file['tiers'] ?? null) ? $file['tiers'] : [];
        $key = '';
        if ($profession !== '') {
            $needle = self::fold($profession);
            foreach ($professions as $candidate => $label) {
                if (self::fold((string) $candidate) === $needle
                    || self::fold((string) $label) === $needle) {
                    $key = (string) $candidate;
                    break;
                }
            }
            if ($key === '') {
                $known = [];
                foreach ($professions as $candidate => $label) {
                    $known[] = $candidate . ' (' . $label . ')';
                }
                throw new McpError('Unknown profession: ' . $profession
                    . '. Known professions: ' . implode(', ', $known));
            }
        }
        $stufe = null;
        if ($tier !== '') {
            if (ctype_digit($tier)) {
                $stufe = (int) $tier;
            } else {
                $needle = self::fold($tier);
                foreach ($tiers as $number => $label) {
                    if (self::fold((string) $label) === $needle) {
                        $stufe = (int) $number;
                        break;
                    }
                }
            }
            if ($stufe === null || !isset($tiers[(string) $stufe])) {
                $known = [];
                foreach ($tiers as $number => $label) {
                    if ((string) $label !== '') {
                        $known[] = $number . ' ' . $label;
                    }
                }
                throw new McpError('Unknown crafting tier: ' . $tier
                    . '. Known tiers: ' . implode(', ', $known));
            }
        }
        return ['profession' => $key, 'tier' => $stufe, 'byId' => $byId];
    }

    // ---------------------------------------------------------------- travel

    /**
     * A route between two places over the stable-master network.
     *
     * Same rules as the website: fewest legs win, the fare only breaks ties,
     * and the network is only what the client records. Walking routes,
     * durations and unlocked skills are not invented.
     *
     * @return array{data:array, text:string}
     */
    private function planTravel(array $arguments): array
    {
        $lang = $this->activeLang = $this->language($arguments);
        $labels = self::LABEL[$lang];
        $fromArg = trim($this->stringArg($arguments, 'from'));
        $toArg = trim($this->stringArg($arguments, 'to'));
        $avoidSwift = (bool) ($arguments['avoid_swift'] ?? false);
        if ($fromArg === '' || $toArg === '') {
            throw new McpError('from and to are required.');
        }
        $file = $this->data->mcpTravel($lang);
        $nodes = is_array($file['nodes'] ?? null) ? $file['nodes'] : [];
        if ($nodes === []) {
            throw new McpError('Travel data is not available for ' . $lang . '.');
        }
        $names = [];
        foreach ($nodes as $node) {
            $names[(string) $node[0]] = (string) $node[1];
        }
        $start = $this->travelNode($nodes, $fromArg, $labels);
        $goal = $this->travelNode($nodes, $toArg, $labels);
        $this->lastUsageValues = ['from' => (string) $start[0], 'to' => (string) $goal[0]];
        if ((string) $start[0] === (string) $goal[0]) {
            throw new McpError($labels['travel_same']);
        }
        $adjacent = [];
        foreach ($file['edges'] ?? [] as $edge) {
            if ($avoidSwift && !empty($edge[4])) {
                continue;
            }
            $adjacent[(string) $edge[0]][] = $edge;
        }
        // Fewest legs, the fare breaks ties — the weight the website uses.
        $distance = [(string) $start[0] => 0.0];
        $previous = [];
        $open = [(string) $start[0]];
        $done = [];
        while ($open !== []) {
            usort($open, static fn ($a, $b) => $distance[$a] <=> $distance[$b]);
            $current = array_shift($open);
            if ($current === (string) $goal[0]) {
                break;
            }
            if (isset($done[$current])) {
                continue;
            }
            $done[$current] = true;
            foreach ($adjacent[$current] ?? [] as $edge) {
                $next = (string) $edge[1];
                $weight = $distance[$current] + 1 + ((int) $edge[3]) / 5000;
                if (!isset($distance[$next]) || $weight < $distance[$next]) {
                    $distance[$next] = $weight;
                    $previous[$next] = $edge;
                    $open[] = $next;
                }
            }
        }
        $planner = rtrim($this->catalogue->base, '/')
            . $this->catalogue->appRoute($lang, 'reise')
            . '?nach=' . rawurlencode($this->travelCoordsText($goal));
        if (!isset($distance[(string) $goal[0]])) {
            return [
                'data' => ['type' => 'travel', 'language' => $lang, 'total' => 0,
                           'no_path' => true, 'from' => $start[1], 'to' => $goal[1],
                           'url' => $planner],
                'text' => $labels['travel_none'] . "\n" . $start[1] . ' → ' . $goal[1]
                    . "\n" . $labels['page'] . ': ' . $planner,
            ];
        }
        $chain = [];
        $step = $previous[(string) $goal[0]] ?? null;
        while ($step !== null) {
            $chain[] = $step;
            $step = $previous[(string) $step[0]] ?? null;
        }
        $chain = array_reverse($chain);
        $legs = [];
        $fare = 0;
        $level = 0;
        foreach ($chain as $edge) {
            $fare += (int) $edge[3];
            $level = max($level, (int) ($edge[5] ?? 0));
            $legs[] = [
                'from' => $names[(string) $edge[0]] ?? (string) $edge[0],
                'to' => (string) ($edge[2] !== '' ? $edge[2] : ($names[(string) $edge[1]] ?? '')),
                'cost' => (int) $edge[3],
                'swift' => (bool) $edge[4],
                'level' => $edge[5] !== null && $edge[5] !== '' ? (int) $edge[5] : null,
                'quest' => !empty($edge[6]),
                'reputation' => !empty($edge[7]),
            ];
        }
        $guides = [];
        $goalName = self::fold((string) $goal[1]);
        foreach ($file['skills'] ?? [] as $skill) {
            $target = self::fold((string) ($skill[3] ?? ''));
            if ($target !== '' && (str_contains($goalName, $target) || str_contains($target, $goalName))) {
                $guides[] = (string) $skill[1];
            }
        }
        $summary = sprintf('%s: %d · %s: %s', $labels['travel_steps'], count($legs),
            $labels['travel_fare'], $this->silver($fare, $labels));
        if ($level > 0) {
            $summary .= ' · ' . $labels['level'] . ' ' . $level;
        }
        $lines = [$start[1] . ' → ' . $goal[1], $summary];
        foreach ($legs as $index => $leg) {
            $extra = [$this->silver($leg['cost'], $labels)];
            if ($leg['swift']) {
                $extra[] = $labels['travel_swift'];
            }
            if ($leg['level'] !== null) {
                $extra[] = $labels['level'] . ' ' . $leg['level'];
            }
            if ($leg['quest']) {
                $extra[] = $labels['quests'];
            }
            if ($leg['reputation']) {
                $extra[] = $labels['tiers'];
            }
            $lines[] = sprintf('%d. %s → %s (%s)', $index + 1, $leg['from'], $leg['to'],
                implode(', ', $extra));
        }
        if ($guides !== []) {
            $lines[] = $labels['travel_guide'] . ': ' . implode(', ', array_unique($guides));
        }
        $lines[] = $labels['page'] . ': ' . $planner;
        return [
            'data' => ['type' => 'travel', 'language' => $lang, 'total' => count($legs),
                       'from' => $start[1], 'to' => $goal[1], 'legs' => $legs,
                       'fare' => $fare, 'level' => $level, 'guide_skills' => $guides,
                       'no_path' => false, 'url' => $planner],
            'text' => implode("\n", $lines),
        ];
    }

    /**
     * Resolve a station by name, area or game coordinates.
     *
     * Mirrors the website: exact name before prefix before substring before
     * area, counters without a place of their own are skipped, and a
     * coordinate further than ten units from a stable master is no answer.
     *
     * @return array<int,mixed> the node row
     */
    private function travelNode(array $nodes, string $given, array $labels): array
    {
        $coords = $this->travelCoords($given);
        if ($coords !== null) {
            $best = null;
            $bestLand = null;
            $bestDistance = INF;
            $bestLandDistance = INF;
            foreach ($nodes as $node) {
                if (!empty($node[5])) {
                    continue;
                }
                $d = ((float) $node[3] - $coords[0]) ** 2 + ((float) $node[4] - $coords[1]) ** 2;
                if ($d < $bestDistance) {
                    $bestDistance = $d;
                    $best = $node;
                }
                if (empty($node[6]) && $d < $bestLandDistance) {
                    $bestLandDistance = $d;
                    $bestLand = $node;
                }
            }
            $pick = $bestLandDistance <= 100 ? $bestLand : ($bestDistance <= 100 ? $best : null);
            if ($pick === null) {
                throw new McpError('No stable master near ' . $given . '.');
            }
            return $pick;
        }
        // "Westbree, Bree" or "Westbree (Bree)" narrows a name that exists in
        // more than one region.
        $areaNeedle = '';
        if (preg_match('/^(.+?)\s*[,(]\s*(.+?)\)?\s*$/u', $given, $parts)) {
            $given = trim($parts[1]);
            $areaNeedle = self::fold($parts[2]);
        }
        // Spaces are not reliable across the languages: "Westbree" in German
        // is "West Bree" in English, and players type both.
        $compact = static fn (string $text): string => str_replace(' ', '', self::fold($text));
        $needle = $compact($given);
        $areaNeedle = $areaNeedle === '' ? '' : $compact($areaNeedle);
        $ranked = [];
        foreach ($nodes as $node) {
            if (!empty($node[5])) {
                continue;
            }
            $name = $compact((string) $node[1]);
            $area = $compact((string) $node[2]);
            if ($areaNeedle !== '' && !str_contains($area, $areaNeedle)) {
                continue;
            }
            $rank = $name === $needle ? 0
                : (str_starts_with($name, $needle) ? 1
                : (str_contains($name, $needle) ? 2
                : (str_contains($area, $needle) ? 3 : -1)));
            if ($rank >= 0) {
                $ranked[$rank][] = $node;
            }
        }
        if ($ranked === []) {
            throw new McpError('No stable master found for ' . $given . '.');
        }
        ksort($ranked);
        $best = reset($ranked);
        if (count($best) > 1) {
            $candidates = [];
            foreach (array_slice($best, 0, 5) as $node) {
                $candidates[] = $node[1] . ($node[2] !== '' ? ' (' . $node[2] . ', '
                    . $this->travelCoordsText($node) . ')' : '');
            }
            throw new McpError($labels['travel_ambiguous'] . ': ' . implode(' · ', $candidates));
        }
        return $best[0];
    }

    /** @return array{0:float,1:float}|null */
    private function travelCoords(string $text): ?array
    {
        if (!preg_match_all('/(\d{1,3}(?:[.,]\d+)?)\s*[°º˚]?\s*([NSEWnsew])/u', $text, $matches, PREG_SET_ORDER)) {
            return null;
        }
        if (count($matches) < 2) {
            return null;
        }
        $lat = (float) str_replace(',', '.', $matches[0][1]) * (strtoupper($matches[0][2]) === 'S' ? -1 : 1);
        $lon = (float) str_replace(',', '.', $matches[1][1]) * (strtoupper($matches[1][2]) === 'W' ? -1 : 1);
        return [$lat, $lon];
    }

    private function travelCoordsText(array $node): string
    {
        $lat = (float) $node[3];
        $lon = (float) $node[4];
        return sprintf('%.1f°%s, %.1f°%s', abs($lat), $lat < 0 ? 'S' : 'N',
            abs($lon), $lon < 0 ? 'W' : 'E');
    }

    private function silver(int $copper, array $labels): string
    {
        $value = $copper / 100;
        $formatted = number_format($value, $value < 100 ? 2 : 0,
            (string) ($labels['decimal'] ?? ','), (string) ($labels['thousand'] ?? '.'));
        return $formatted . ' ' . $labels['travel_silver'];
    }

    /**
     * One crafting profession: the client's own text, the tiers we know and
     * how many recipes the catalogue holds.
     *
     * @return array{data:array, text:string}
     */
    private function professionEntry(string $lang, string $id): array
    {
        $labels = self::LABEL[$lang];
        $professions = $this->data->mcpProfessions($lang)['professions'] ?? [];
        $key = strtoupper($id);
        $guide = $professions[$key] ?? null;
        if ($guide === null) {
            $known = array_keys($professions);
            sort($known);
            throw new McpError('Unknown profession: ' . $id
                . ($known === [] ? '' : '. Known professions: ' . implode(', ', $known)));
        }
        // Profession addresses are 301s to the crafting page, so link that.
        $url = rtrim($this->catalogue->base, '/')
            . $this->catalogue->appRoute($lang, 'handwerk') . '?beruf=' . rawurlencode($key);
        $rows = [];
        foreach ($guide['tiers'] ?? [] as $tier) {
            $samples = array_values(array_filter((array) ($tier['samples'] ?? [])));
            $extra = (int) ($tier['count'] ?? 0) . ' ' . $labels['craft_recipes'];
            if ($samples !== []) {
                $extra .= ' · ' . $labels['craft_samples'] . ': ' . implode(', ', $samples);
            }
            $rows[] = ['text' => (string) ($tier['name'] ?? $tier['nr']), 'extra' => $extra,
                       'url' => null];
        }
        $sections = [];
        if ($rows !== []) {
            $sections[] = $this->section($labels['craft_tiers'], $rows);
        }
        return [
            'type' => 'profession',
            'id' => $key,
            'name' => (string) ($guide['name'] ?? $key),
            'language' => $lang,
            'facts' => [(int) ($guide['recipes'] ?? 0) . ' ' . $labels['craft_recipes']],
            'description' => (string) ($guide['description'] ?? ''),
            'sections' => $sections,
            'objectives_hidden' => false,
            'url' => $url,
        ];
    }

    // ----------------------------------------------------------------- entry

    private function getEntry(array $arguments): array
    {
        $lang = $this->activeLang = $this->language($arguments);
        $type = $this->canonicalType($this->stringArg($arguments, 'type'));
        $id = trim($this->stringArg($arguments, 'id'));
        $objectives = (bool) ($arguments['include_objectives'] ?? false);
        if (!isset(self::TYPES[$type])) {
            throw new McpError('Unknown type: ' . $type . '. Known types: '
                . implode(', ', array_keys(self::TYPES)) . '.');
        }
        if ($id === '') {
            throw new McpError('An id is required.');
        }
        if ($type === 'class') {
            $entry = $this->classEntry($lang, $id);
        } elseif ($type === 'profession') {
            $entry = $this->professionEntry($lang, $id);
        } else {
        $kind = self::TYPES[$type];
        if (!Catalogue::validId($kind, $id)) {
            throw new McpError('Invalid id for ' . $type . ': ' . $id);
        }
        $id = Catalogue::canonicalId($id);

        if ($type === 'instance') {
            $entry = $this->instanceEntry($lang, $id, $objectives);
        } else {
            $page = $this->data->page($lang, $kind, $id);
            if ($page === null) {
                if ($kind === 'd') {
                    $moved = $this->data->deedRedirect($lang, $id);
                    if ($moved !== null) {
                        throw new McpError('This deed was merged into ' . $moved . '.');
                    }
                }
                throw new McpError('No ' . $type . ' with id ' . $id . ' in ' . $lang . '.');
            }
            $entry = $this->entry($lang, $type, $id, $page, $objectives);
        }
        $entry['url'] = $this->url($lang, $kind, $id);
        $entry = $this->absolute($entry);
        }

        $this->lastUsageValues = ['id' => $entry['id']];
        $labels = self::LABEL[$lang];
        $lines = [$entry['name'] . ' — ' . self::TYPE_LABEL[$lang][$type]];
        if ($entry['facts'] !== []) {
            $lines[] = implode(' · ', $entry['facts']);
        }
        if (($entry['description'] ?? '') !== '') {
            $lines[] = '';
            $lines[] = $entry['description'];
        }
        foreach ($entry['sections'] as $section) {
            $lines[] = '';
            $lines[] = $section['label'] . ':';
            foreach ($section['items'] as $item) {
                $line = '- ' . $item['text'];
                if (isset($item['extra']) && $item['extra'] !== '') {
                    $line .= ' (' . $item['extra'] . ')';
                }
                if (isset($item['url']) && $item['url'] !== null) {
                    $line .= "\n  " . $item['url'];
                }
                $lines[] = $line;
            }
            if (isset($section['note']) && $section['note'] !== '') {
                $lines[] = '(' . $section['note'] . ')';
            }
        }
        if ($entry['objectives_hidden']) {
            $lines[] = '';
            $lines[] = $labels['hidden'];
        }
        $lines[] = '';
        $lines[] = $labels['page'] . ': ' . $entry['url'];

        return ['data' => $entry, 'text' => implode("\n", $lines)];
    }

    private function entry(string $lang, string $type, string $id, array $page, bool $objectives): array
    {
        $labels = self::LABEL[$lang];
        $entry = [
            'type' => $type,
            'id' => $id,
            'name' => (string) ($page['name'] ?? ''),
            'language' => $lang,
            'facts' => $this->factList($page),
            'description' => (string) ($page['description'] ?? ''),
            'sections' => [],
            'objectives_hidden' => false,
            'url' => null,
        ];
        $fact = function (string $label, mixed $value) use (&$entry): void {
            if ($value !== null && $value !== '' && $value !== []) {
                $entry['facts'][] = $label . ': ' . (is_array($value)
                    ? (string) ($value['text'] ?? $value['name'] ?? '')
                    : (string) $value);
            }
        };
        if ($type === 'recipe') {
            $fact($labels['profession'], $page['profession'] ?? null);
            $fact($labels['tier'], $page['tier'] ?? null);
            $fact($labels['level'], $page['level'] ?? null);
            $fact($labels['category'], $page['category'] ?? null);
        } elseif ($type === 'set') {
            $fact($labels['pieces'], $page['parts'] ?? null);
        } elseif ($type === 'resource') {
            $fact($labels['profession'], $page['profession_label'] ?? null);
            $fact($labels['tier'], $page['tier_label'] ?? $page['tier'] ?? null);
            $fact($labels['spots'], $page['spots'] ?? null);
            $fact($labels['maps'], count($page['maps'] ?? []));
            $fact($labels['areas'], count($page['areas'] ?? []));
        }
        $entry['sections'] = match ($type) {
            'quest' => $this->questSections($labels, $page, $objectives, $entry),
            'deed' => $this->deedSections($labels, $page, $objectives, $entry),
            'item' => $this->itemSections($labels, $page),
            'recipe' => $this->recipeSections($labels, $page),
            'set' => $this->setSections($labels, $page),
            'quest-giver' => $this->giverSections($labels, $page),
            'vendor' => $this->vendorSections($labels, $page),
            'resource' => $this->resourceSections($labels, $page),
            'faction' => $this->factionSections($labels, $page),
            'landmark' => $this->landmarkSections($labels, $page),
            'area', 'region' => $this->areaSections($labels, $page),
            'title', 'virtue' => $this->honorSections($labels, $page),
            default => [],
        };
        return $entry;
    }

    private function factList(array $page): array
    {
        $facts = [];
        foreach ($page['chips'] ?? [] as $chip) {
            $facts[] = is_array($chip) ? (string) ($chip['text'] ?? '') : (string) $chip;
        }
        foreach ($page['facts'] ?? [] as $fact) {
            if (is_array($fact)) {
                $facts[] = trim(($fact['label'] ?? '') . ': ' . (($fact['value'] ?? $fact['text'] ?? '')));
            }
        }
        if (isset($page['eyebrow']) && $page['eyebrow']) {
            array_unshift($facts, (string) $page['eyebrow']);
        }
        return array_values(array_filter($facts, static fn (string $value): bool => $value !== ''));
    }

    private function questSections(array $labels, array $page, bool $objectives, array &$entry): array
    {
        $sections = [];
        if (!empty($page['givers'])) {
            $sections[] = $this->section($labels['givers'], $this->rows($page['givers'], 10));
        } elseif (!empty($page['giver'])) {
            $sections[] = $this->section($labels['givers'], [$page['giver']]);
        }
        if (!empty($page['place']['map_name']) || !empty($page['place']['coords'])) {
            $sections[] = $this->section($labels['place'], [[
                'text' => (string) (($page['place']['map_name'] ?? '') ?: '–'),
                'extra' => (string) ($page['place']['coords'] ?? ''),
                'url' => $page['place']['map_link'] ?? null,
            ]]);
        }
        $requirements = $page['requirements'] ?? [];
        $required = [];
        foreach ($requirements['all'] ?? [] as $row) {
            $required[] = ['text' => (string) ($row['text'] ?? ''), 'url' => $row['url'] ?? null];
        }
        foreach ($requirements['one'] ?? [] as $row) {
            $required[] = ['text' => (string) ($row['text'] ?? ''),
                           'extra' => $labels['one_of'], 'url' => $row['url'] ?? null];
        }
        if (!empty($requirements['level'])) {
            $required[] = ['text' => $labels['level'] . ' ' . $requirements['level']];
        }
        if ($required !== []) {
            $sections[] = $this->section($labels['requirements'], $required);
        }
        $rewards = $this->rewardRows($page['reward_groups'] ?? []);
        if ($rewards !== []) {
            $sections[] = $this->section($labels['rewards'], array_slice($rewards, 0, 30),
                count($rewards) > 30 ? '+' . (count($rewards) - 30) . ' ' . $labels['more'] : '');
        }
        $chain = [];
        foreach ($page['context_columns'][0] ?? [] as $column) {
            foreach ($column['items'] ?? [] as $row) {
                if (!empty($row['url'])) {
                    $chain[] = ['text' => (string) ($column['label'] ?? '') . ': ' . (string) ($row['text'] ?? ''),
                                'url' => $row['url']];
                }
            }
        }
        if ($chain !== []) {
            $sections[] = $this->section($labels['chain'], $chain);
        }
        if ($objectives) {
            $sections[] = $this->objectiveSection($labels, $page['steps'] ?? []);
        } else {
            $entry['objectives_hidden'] = !empty($page['steps']);
        }
        return $sections;
    }

    private function deedSections(array $labels, array $page, bool $objectives, array &$entry): array
    {
        $sections = [];
        $rewards = [];
        foreach (array_merge($page['rewards_fixed'] ?? [], $page['rewards_choice'] ?? []) as $row) {
            $rewards[] = $this->rewardRow($row);
        }
        if ($rewards !== []) {
            $sections[] = $this->section($labels['rewards'], array_slice($rewards, 0, 30),
                count($rewards) > 30 ? '+' . (count($rewards) - 30) . ' ' . $labels['more'] : '');
        }
        if ($objectives) {
            $sections[] = $this->objectiveSection($labels, $page['steps'] ?? []);
        } else {
            $entry['objectives_hidden'] = !empty($page['steps']);
        }
        return $sections;
    }

    private function itemSections(array $labels, array $page): array
    {
        $sections = [];
        $values = [];
        foreach ($page['bonuses'] ?? [] as $bonus) {
            $values[] = ['text' => trim(($bonus['display'] ?? '') . ' ' . ($bonus['label'] ?? ''))];
        }
        foreach ($page['values'] ?? [] as $value) {
            $values[] = ['text' => trim(($value['label'] ?? '') . ' ' . ($value['value'] ?? $value['display'] ?? $value['text'] ?? ''))];
        }
        if ($values !== []) {
            $sections[] = $this->section($labels['values'], $values);
        }
        // The page groups every source by kind: quests, deeds, gathering spots,
        // crafting, vendors, barter and instance chests. Passing the groups on
        // is what answers "where do I find this?" and "who sells it?"; a bare
        // source list only ever knew tasks.
        $covered = [];
        $hasGroups = ($page['where_groups'] ?? []) !== [];
        foreach ($page['where_groups'] ?? [] as $group) {
            $label = trim((string) ($group['label'] ?? ''));
            $entries = $group['entries'] ?? [];
            if ($label === '' || !is_array($entries) || $entries === []) {
                continue;
            }
            $rows = $this->itemSourceRows($entries, 5);
            if ($rows === []) {
                continue;
            }
            foreach ($rows as $row) {
                if (!empty($row['url'])) {
                    $covered[(string) $row['url']] = true;
                }
            }
            $note = '';
            if (count($entries) > 5) {
                $note = sprintf('%d %s', count($entries) - 5, $labels['more']);
            }
            $sections[] = $this->section($label, $rows, $note);
        }
        // Older page models carry the quest and deed sources only, and an item
        // source ("contained in") is in no group yet: keep both reachable.
        $rest = [];
        foreach ($page['sources'] ?? [] as $row) {
            if (!is_array($row)) {
                continue;
            }
            $url = (string) ($row['url'] ?? '');
            if ($url !== '' && isset($covered[$url])) {
                continue;
            }
            $rest[] = $row;
        }
        if ($rest !== []) {
            $sections[] = $this->section($labels['sources'], $this->rows($rest, 20));
        }
        if (!$hasGroups) {
            $crafted = [];
            foreach ($page['crafted_by'] ?? [] as $row) {
                $crafted[] = ['text' => (string) ($row['text'] ?? $row['result']['name'] ?? ''),
                              'extra' => (string) ($row['profession'] ?? ''),
                              'url' => $row['url'] ?? null];
            }
            if ($crafted !== []) {
                $sections[] = $this->section($labels['crafted'], $crafted);
            }
        }
        if (!empty($page['used_in'])) {
            $sections[] = $this->section($labels['used_for'], $this->rows($page['used_in'], 20));
        }
        if (!empty($page['set']['name'])) {
            $sections[] = $this->section($labels['set'], [[
                'text' => (string) $page['set']['name'],
                'url' => $page['set']['url'] ?? null,
            ]]);
        }
        return $sections;
    }

    /**
     * One item source line with its places: a profession and tier, then the
     * sub-areas with their count and the region › landscape they belong to.
     */
    private function itemSourceRows(array $entries, int $max): array
    {
        $out = [];
        foreach (array_slice($entries, 0, $max) as $entry) {
            if (!is_array($entry)) {
                continue;
            }
            $text = trim((string) ($entry['text'] ?? $entry['name'] ?? ''));
            if ($text === '') {
                continue;
            }
            $extra = trim((string) ($entry['extra'] ?? ''));
            $places = [];
            $byChain = [];
            $placeUrl = null;
            foreach ($entry['places'] ?? [] as $place) {
                if (!is_array($place) || (string) ($place['name'] ?? '') === '') {
                    continue;
                }
                if ($placeUrl === null && !empty($place['url'])) {
                    $placeUrl = (string) $place['url'];
                }
                $name = (string) $place['name'];
                $count = (int) ($place['count'] ?? 0);
                $byChain[trim((string) ($place['chain'] ?? ''))][] =
                    $name . ($count > 0 ? ' (' . $count . ')' : '');
            }
            foreach ($byChain as $chain => $names) {
                $places[] = ((string) $chain !== '' ? $chain . ': ' : '')
                    . implode(', ', array_slice($names, 0, 6));
            }
            if ($places === []) {
                foreach (array_slice($entry['map_places'] ?? [], 0, 2) as $place) {
                    $chain = is_array($place) ? ($place['chain'] ?? []) : [];
                    if (is_array($chain) && $chain !== []) {
                        $places[] = implode(' › ', array_map('strval', $chain));
                    }
                }
            }
            if ($places !== []) {
                $extra = trim($extra . ($extra !== '' ? ' — ' : '') . implode(' · ', $places));
            }
            $out[] = ['text' => $text, 'extra' => $extra,
                      'url' => $entry['url'] ?? $entry['map_url'] ?? $placeUrl];
        }
        return $out;
    }

    private function recipeSections(array $labels, array $page): array
    {
        $sections = [];
        $ingredients = [];
        foreach ($page['ingredients'] ?? [] as $row) {
            $ingredients[] = ['text' => (string) ($row['text'] ?? ''),
                              'extra' => (string) (($row['amount'] ?? '') . '×'),
                              'url' => $row['url'] ?? null];
        }
        if ($ingredients !== []) {
            $sections[] = $this->section($labels['ingredients'], $ingredients);
        }
        $optional = [];
        foreach ($page['optional'] ?? [] as $row) {
            $optional[] = ['text' => (string) ($row['text'] ?? ''),
                           'extra' => trim(($row['amount'] ?? '') . '× ' . (($row['chance'] ?? '') ? $row['chance'] . ' %' : '')),
                           'url' => $row['url'] ?? null];
        }
        if ($optional !== []) {
            $sections[] = $this->section($labels['optional'], $optional);
        }
        $results = [];
        foreach ($page['results'] ?? [] as $row) {
            $results[] = ['text' => (string) ($row['name'] ?? ''),
                          'extra' => isset($row['level']) ? $labels['level'] . ' ' . $row['level'] : '',
                          'url' => $row['url'] ?? null];
        }
        if ($results !== []) {
            $sections[] = $this->section($labels['results_part'], $results);
        }
        if (!empty($page['critical'])) {
            $sections[] = $this->section($labels['critical'], [[
                'text' => (string) $page['critical'],
                'url' => isset($page['critical_id'])
                    ? $this->catalogue->route($this->activeLang, 'i', (string) $page['critical_id'])
                    : null,
            ]]);
        }
        if (!empty($page['sources'])) {
            $sections[] = $this->section($labels['sources'], $this->rows($page['sources'], 20));
        }
        return $sections;
    }

    private function setSections(array $labels, array $page): array
    {
        $sections = [];
        $members = [];
        foreach ($page['members'] ?? [] as $row) {
            $card = $row['card'] ?? [];
            $members[] = ['text' => (string) ($row['name'] ?? ''),
                          'extra' => isset($card['level']) ? $labels['level'] . ' ' . $card['level'] : '',
                          'url' => $row['url'] ?? null];
        }
        if ($members !== []) {
            $sections[] = $this->section($labels['pieces'], $members);
        }
        $bonuses = [];
        foreach ($page['bonuses'] ?? [] as $row) {
            if (!empty($row['texts'])) {
                $bonuses[] = ['text' => implode(', ', (array) $row['texts']),
                              'extra' => ($labels['members'] . ' ' . ($row['pieces'] ?? ''))];
            }
        }
        if ($bonuses !== []) {
            $sections[] = $this->section($labels['rewards'], $bonuses);
        }
        return $sections;
    }

    private function giverSections(array $labels, array $page): array
    {
        $sections = [];
        $places = $this->placeRows($page['places'] ?? []);
        if ($places !== []) {
            $sections[] = $this->section($labels['places'], $places);
        }
        if (!empty($page['quests'])) {
            $sections[] = $this->section($labels['quests'], $this->rows($page['quests'], 30));
        }
        return $sections;
    }

    private function resourceSections(array $labels, array $page): array
    {
        $sections = [];
        $areas = [];
        foreach ($page['areas'] ?? [] as $area) {
            $areas[] = ['text' => (string) ($area['name'] ?? ''),
                        'extra' => (string) ($area['count'] ?? '') . ' ×'];
        }
        if ($areas !== []) {
            $sections[] = $this->section($labels['areas'], array_slice($areas, 0, 40),
                count($areas) > 40 ? '+' . (count($areas) - 40) . ' ' . $labels['more'] : '');
        }
        $maps = [];
        foreach ($page['maps'] ?? [] as $map) {
            $maps[] = ['text' => (string) ($map['name'] ?? ''),
                       'extra' => (string) ($map['count'] ?? '') . ' ×',
                       'url' => $map['map_url'] ?? null];
        }
        if ($maps !== []) {
            $sections[] = $this->section($labels['maps'], array_slice($maps, 0, 30),
                count($maps) > 30 ? '+' . (count($maps) - 30) . ' ' . $labels['more'] : '');
        }
        return $sections;
    }

    private function vendorSections(array $labels, array $page): array
    {
        $sections = [];
        $places = $this->placeRows($page['places'] ?? []);
        if ($places !== []) {
            $sections[] = $this->section($labels['places'], $places);
        }
        if (!empty($page['items'])) {
            $sections[] = $this->section($labels['stock'], $this->rows($page['items'], 30));
        }
        // Barter vendors offer rows of "give this, receive that" per profile;
        // the page names every profile, so the answer does too — without
        // spreading all rows of all profiles.
        $profiles = [];
        foreach ($page['offers'] ?? [] as $offer) {
            if (!empty($offer['profile'])) {
                $profiles[] = ['text' => (string) $offer['profile'],
                               'extra' => count($offer['rows'] ?? []) . '×'];
            }
        }
        if ($profiles !== []) {
            $sections[] = $this->section($labels['barter'], $profiles);
        }
        return $sections;
    }

    private function factionSections(array $labels, array $page): array
    {
        $sections = [];
        $tiers = [];
        foreach ($page['tiers'] ?? [] as $tier) {
            $tiers[] = ['text' => (string) ($tier['name'] ?? ''), 'extra' => (string) ($tier['nr'] ?? '')];
        }
        if ($tiers !== []) {
            $sections[] = $this->section($labels['tiers'], $tiers);
        }
        $sources = [];
        foreach ($page['groups'] ?? [] as $group) {
            foreach ($group['entries'] ?? [] as $row) {
                $sources[] = ['text' => (string) ($row['text'] ?? ''),
                              'extra' => (string) ($row['extra'] ?? ''),
                              'url' => $row['url'] ?? null];
            }
        }
        if ($sources !== []) {
            $sections[] = $this->section($labels['rep_sources'], array_slice($sources, 0, 20),
                count($sources) > 20 ? count($sources) . ' ' . $labels['rep_sources'] : '');
        }
        return $sections;
    }

    private function landmarkSections(array $labels, array $page): array
    {
        $sections = [];
        if (!empty($page['place'])) {
            $sections[] = $this->section($labels['place'], [[
                'text' => (string) ($page['place']['map_name'] ?? ''),
                'extra' => (string) ($page['place']['coords'] ?? ''),
                'url' => $page['place']['map_url'] ?? null,
            ]]);
        }
        if (!empty($page['quests'])) {
            $sections[] = $this->section($labels['quests'], $this->rows($page['quests'], 20));
        }
        return $sections;
    }

    private function areaSections(array $labels, array $page): array
    {
        $sections = [];
        if (!empty($page['parent'])) {
            $sections[] = $this->section($labels['place'], [$page['parent']]);
        }
        $children = $page['children'] ?? [];
        if ($children !== []) {
            $sections[] = $this->section($labels['children'], $this->rows($children, 30));
        }
        $counts = [];
        $memberType = ['q' => 'quest', 'd' => 'deed', 'i' => 'item'];
        foreach ($page['members'] ?? [] as $kind => $rows) {
            if (is_array($rows) && $rows !== []) {
                $label = isset($memberType[$kind])
                    ? (self::TYPE_PLURAL[$this->activeLang][$memberType[$kind]]
                        ?? self::TYPE_LABEL[$this->activeLang][$memberType[$kind]])
                    : (string) $kind;
                $counts[] = ['text' => $label . ': ' . count($rows)];
            }
        }
        if ($counts !== []) {
            $sections[] = $this->section($labels['members'], $counts);
        }
        foreach ($page['sections'] ?? [] as $section) {
            if (!empty($section['entries'])) {
                $sections[] = $this->section((string) ($section['title'] ?? $labels['members']),
                    $this->rows($section['entries'], 20));
            }
        }
        return $sections;
    }

    private function honorSections(array $labels, array $page): array
    {
        $sections = [];
        if (!empty($page['categories'])) {
            $sections[] = $this->section($labels['categories'], array_map(
                static fn ($category): array => ['text' => (string) $category],
                (array) $page['categories']));
        }
        if (!empty($page['sources'])) {
            $sections[] = $this->section($labels['sources'], $this->rows($page['sources'], 20));
        }
        return $sections;
    }

    private function instanceEntry(string $lang, string $id, bool $objectives): array
    {
        $labels = self::LABEL[$lang];
        $details = $this->data->instanceDetail($lang, $id);
        if ($details === null) {
            throw new McpError('No instance with id ' . $id . ' in ' . $lang . '.');
        }
        $entry = [
            'type' => 'instance',
            'id' => $id,
            'name' => (string) ($details['name'] ?? ''),
            'language' => $lang,
            'facts' => $this->factList($details),
            'description' => (string) ($details['description'] ?? ''),
            'sections' => [],
            'objectives_hidden' => false,
            'url' => null,
        ];
        if (!empty($details['tasks'])) {
            $entry['sections'][] = $this->section($labels['quests'], $this->rows($details['tasks'], 20));
        }
        $bosses = [];
        foreach ($details['bosses'] ?? [] as $boss) {
            $bosses[] = ['text' => (string) ($boss['name'] ?? '')];
        }
        if ($bosses !== []) {
            $entry['sections'][] = $this->section($labels['bosses'], $bosses);
        }
        $loot = [];
        foreach ($details['chest_loot'] ?? [] as $row) {
            $loot[] = ['text' => (string) ($row['name'] ?? ''),
                       'extra' => (string) ($row['chance'] ?? ''),
                       'url' => $row['url'] ?? null];
        }
        if ($loot !== []) {
            $entry['sections'][] = $this->section($labels['loot'], array_slice($loot, 0, 20),
                count($loot) > 20 ? count($loot) . ' ' . $labels['loot'] : '');
        }
        return $entry;
    }

    // --------------------------------------------------------------- helpers

    private function language(array $arguments): string
    {
        $lang = $this->stringArg($arguments, 'language', $this->defaultLanguage);
        return in_array($lang, Catalogue::LANGS, true) ? $lang : $this->defaultLanguage;
    }

    /** Scalar argument as string; an array or object would never be valid. */
    private function stringArg(array $arguments, string $key, string $fallback = ''): string
    {
        $value = $arguments[$key] ?? null;
        return is_string($value) ? $value : (is_int($value) ? (string) $value : $fallback);
    }

    private function clampInt(mixed $value, int $min, int $max, int $fallback): int
    {
        if ($value === null || $value === '') {
            return $fallback;
        }
        if (!is_int($value) && !(is_string($value) && preg_match('/^-?[0-9]+$/', $value) === 1)) {
            throw new McpError('Expected a whole number.');
        }
        return max($min, min($max, (int) $value));
    }

    private function optionalInt(mixed $value, string $name): ?int
    {
        if ($value === null || $value === '') {
            return null;
        }
        if (is_int($value)) {
            return $value;
        }
        if (is_string($value) && preg_match('/^[0-9]+$/', $value) === 1) {
            return (int) $value;
        }
        throw new McpError($name . ' must be a whole number.');
    }

    private function url(string $lang, string $kind, string $id): string
    {
        if ($kind === 'class') {
            return rtrim($this->catalogue->base, '/')
                . $this->catalogue->appRoute($lang, 'klassen') . '?klasse=' . rawurlencode((string) $id);
        }
        return rtrim($this->catalogue->base, '/') . $this->catalogue->route($lang, $kind, $id);
    }

    private function section(string $label, array $items, string $note = ''): array
    {
        return ['label' => $label, 'items' => array_values($items), 'note' => $note];
    }

    private function rows(array $rows, int $max): array
    {
        $out = [];
        foreach (array_slice($rows, 0, $max) as $row) {
            if (!is_array($row)) {
                continue;
            }
            $text = (string) ($row['text'] ?? $row['name'] ?? '');
            if ($text === '') {
                continue;
            }
            $extra = $row['extra'] ?? '';
            if ($extra === '' && isset($row['level']) && $row['level'] !== '') {
                $extra = self::LABEL[$this->activeLang]['level'] . ' ' . $row['level'];
            }
            $out[] = [
                'text' => $text,
                'extra' => (string) $extra,
                'url' => $row['url'] ?? null,
            ];
        }
        // One huge relation list stays readable: name the truncated rest.
        if (count($rows) > $max) {
            $out[] = ['text' => '+' . (count($rows) - $max),
                      'extra' => self::LABEL[$this->activeLang]['more'], 'url' => null];
        }
        return $out;
    }

    private function rewardRows(array $groups): array
    {
        $out = [];
        foreach ($groups as $group) {
            foreach ($group['items'] ?? [] as $row) {
                $out[] = $this->rewardRow($row, (string) ($group['label'] ?? ''));
            }
        }
        return $out;
    }

    private function rewardRow(array $row, string $group = ''): array
    {
        $kind = (string) ($row['kind'] ?? '');
        $label = (string) ($row['label'] ?? '');
        $extra = $kind === 'item' ? '' : ($label !== '' ? $label : $kind);
        if ($group !== '') {
            $extra = trim($group . ' ' . $extra);
        }
        $text = (string) ($row['text'] ?? '');
        if ($kind === 'plain' && $label !== '') {
            // "LOTRO-Punkte 10", not a number with a type behind it.
            $text = trim($label . ' ' . $text);
            $extra = $group;
        }
        return [
            'text' => $text,
            'extra' => $extra,
            'url' => $row['url'] ?? null,
        ];
    }

    private function placeRows(array $places): array
    {
        $out = [];
        foreach ($places as $place) {
            $chain = [];
            foreach ($place['chain'] ?? [] as $part) {
                if (!empty($part['name'])) {
                    $chain[] = $part['name'];
                }
            }
            $out[] = [
                'text' => (string) ($place['name'] ?? ($place['ort'] ?? '')),
                'extra' => implode(' › ', array_filter([$place['ort'] ?? '', implode(' › ', $chain)])),
                'url' => $place['map_link'] ?? ($place['url'] ?? null),
            ];
        }
        return array_values(array_filter($out, static fn (array $row): bool => $row['text'] !== ''));
    }

    private function objectiveSection(array $labels, array $steps): array
    {
        $items = [];
        foreach ($steps as $number => $step) {
            foreach ($step['objectives'] ?? [] as $objective) {
                $items[] = ['text' => (string) $objective,
                            'extra' => $labels['step'] . ' ' . ($number + 1)];
            }
        }
        if ($items === []) {
            return $this->section($labels['objectives'], [['text' => '–']]);
        }
        return $this->section($labels['objectives'], $items);
    }

    /** Turn every page-relative link of the answer into an absolute one. */
    private function absolute(mixed $value): mixed
    {
        if (!is_array($value)) {
            return $value;
        }
        $out = [];
        foreach ($value as $key => $item) {
            if (is_string($item) && in_array($key, ['url', 'map_url', 'map_link', 'travel_url', 'area_url'], true)
                && str_starts_with($item, '/')) {
                $item = rtrim($this->catalogue->base, '/') . $item;
            }
            $out[$key] = is_array($item) ? $this->absolute($item) : $item;
        }
        return $out;
    }

    private function fail(mixed $id, int $code, string $message): array
    {
        return ['status' => 200, 'body' => [
            'jsonrpc' => '2.0',
            'id' => $id,
            'error' => ['code' => $code, 'message' => $message],
        ]];
    }

    // -------------------------------------------------------- rate and count

    /**
     * Per-address request limit for the public endpoint.
     *
     * A broken state file must not take the read-only catalogue down, so this
     * fails open; abuse protection is a courtesy, not an access control.
     */
    public function allow(string $ip): bool
    {
        if ($this->stateDir === null || !filter_var($ip, FILTER_VALIDATE_IP)) {
            return true;
        }
        $directory = $this->stateDir;
        if (!is_dir($directory) && !@mkdir($directory, 0775, true) && !is_dir($directory)) {
            return true;
        }
        $file = $directory . '/llb-mcp-rate.json';
        $handle = @fopen($file, 'c+');
        if ($handle === false || !flock($handle, LOCK_EX)) {
            if (is_resource($handle)) {
                fclose($handle);
            }
            return true;
        }
        try {
            rewind($handle);
            $raw = stream_get_contents($handle);
            $state = is_string($raw) && $raw !== '' ? json_decode($raw, true) : [];
            $state = is_array($state) ? $state : [];
            $now = time();
            foreach ($state as $key => $stamps) {
                $kept = array_values(array_filter(is_array($stamps) ? $stamps : [],
                    static fn ($stamp): bool => is_int($stamp) && $now - $stamp < self::RATE_WINDOW));
                if ($kept === []) {
                    unset($state[$key]);
                } else {
                    $state[$key] = $kept;
                }
            }
            $key = hash('sha256', $ip . '|llb-mcp');
            if (count($state[$key] ?? []) >= self::RATE_LIMIT) {
                return false;
            }
            $state[$key][] = $now;
            rewind($handle);
            ftruncate($handle, 0);
            fwrite($handle, (string) json_encode($state));
            fflush($handle);
            @chmod($file, 0600);
            return true;
        } finally {
            flock($handle, LOCK_UN);
            fclose($handle);
        }
    }

    /**
     * Write the counter of the last call. Called after the response is sent,
     * so an unreachable database cannot delay or break the answer.
     */
    public function nachzaehlen(string $acceptLanguage = ''): void
    {
        if ($this->nutzung === null) {
            return;
        }
        $tag = McpNutzung::tag();
        $events = [['http', '', [
            'accept_language' => McpNutzung::acceptLanguage($acceptLanguage),
            'initialize_client' => $this->lastInitializeClient,
        ]]];
        if ($this->lastUsage !== null) {
            [$werkzeug, $sprache, $typ, $filter, $ergebnis] = $this->lastUsage;
            $this->nutzung->zaehle($werkzeug, $sprache, $typ, $filter, $ergebnis, $tag);
            $events[] = [$werkzeug, $typ, $this->lastUsageValues];
        }
        $this->nutzung->countValues($tag, $events);
    }

    /** The call metadata the counter would store; null outside a tool call. */
    public function letzteNutzung(): ?array
    {
        return $this->lastUsage;
    }

    /** @return list<string> names of the filters the caller had set */
    private function filterNames(array $arguments): array
    {
        $names = [];
        foreach (['query', 'type', 'area', 'reward', 'class', 'category', 'item_type',
                  'slot', 'profession', 'tier', 'cluster', 'players', 'max_duration',
                  'min_level', 'max_level'] as $name) {
            $value = $arguments[$name] ?? null;
            if ($value !== null && $value !== '' && $value !== []) {
                $names[] = $name;
            }
        }
        return $names;
    }

    private function argumentType(array $arguments): string
    {
        $type = $this->canonicalType($this->stringArg($arguments, 'type'));
        return isset(self::TYPES[$type]) ? $type : '';
    }

    /** Lower-case a type argument and resolve its aliases. */
    private function canonicalType(string $type): string
    {
        $type = mb_strtolower(trim($type), 'UTF-8');
        return self::TYPE_ALIASES[$type] ?? $type;
    }

    /** Case and accent folding for name and context matching. */
    public static function fold(string $text): string
    {
        $text = mb_strtolower($text, 'UTF-8');
        $text = strtr($text, [
            'ä' => 'a', 'à' => 'a', 'á' => 'a', 'â' => 'a', 'ã' => 'a', 'å' => 'a',
            'è' => 'e', 'é' => 'e', 'ê' => 'e', 'ë' => 'e',
            'ì' => 'i', 'í' => 'i', 'î' => 'i', 'ï' => 'i',
            'ò' => 'o', 'ó' => 'o', 'ô' => 'o', 'õ' => 'o', 'ö' => 'o', 'ø' => 'o',
            'ù' => 'u', 'ú' => 'u', 'û' => 'u', 'ü' => 'u',
            'ç' => 'c', 'ñ' => 'n', 'š' => 's', 'ž' => 'z', 'ý' => 'y', 'ÿ' => 'y',
            'œ' => 'oe', 'æ' => 'ae', 'ß' => 'ss', '’' => "'", '‘' => "'",
        ]);
        $text = preg_replace('/[^\p{L}\p{N}]+/u', ' ', $text) ?? $text;
        return trim(preg_replace('/\s+/u', ' ', $text) ?? $text);
    }
}
