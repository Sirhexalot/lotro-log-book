<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/FilterModel.php';
require_once __DIR__ . '/Sortierung.php';

/**
 * Barter lists (profiles) and the cost items they spend.
 *
 * A profile is one list of a counter ("Remmorchant armour: hunter & warden").
 * The list page answers where such a list stands; the detail page shows every
 * offer; a cost item without an item page gets its own slim page with the
 * evidenced sources (quests, disenchanting, chests).
 */
final class Barter
{
    private const PAGE_SIZE = 30;

    public function __construct(
        private Catalogue $catalogue,
        private Data $data,
        private Shell $shell,
        private View $view,
        private string $lang,
    ) {}

    public static function words(string $lang): array
    {
        return [
            'de' => ['title' => 'Tauschwaren', 'name' => 'Tauschliste', 'vendor' => 'Händler',
                     'intro' => 'Was Händler für welche Gegenstände verlangen – mit Preisen und Fundorten.',
                     'search' => 'Tauschliste suchen', 'filter' => 'Filter', 'apply' => 'Anwenden',
                     'reset' => 'Zurücksetzen', 'region' => 'Region', 'area' => 'Landschaft',
                     'level' => 'Ware ab Stufe', 'from' => 'von', 'to' => 'bis',
                     'sort' => 'Sortierung', 'sort_name' => 'Name', 'sort_count' => 'Angebote',
                     'offers' => 'Angebote', 'count' => '%s Tauschlisten', 'count_one' => '1 Tauschliste',
                     'empty' => 'Keine passende Tauschliste gefunden.',
                     'previous' => 'Zurück', 'next' => 'Weiter', 'page' => 'Seite %s von %s',
                     'back' => 'Alle Tauschwaren', 'costs' => 'Kosten', 'goods' => 'Ware',
                     'where' => 'Wo', 'what' => 'Was', 'tab_label' => 'Tauschliste',
                     'n_offers' => '%s Angebote', 'n_offers_one' => '1 Angebot',
                     'for' => 'Wofür', 'sources' => 'Woher', 'quests' => 'Aufgaben und Taten',
                     'disenchant' => 'Zerlegen', 'chests' => 'Truhen', 'other_barter' => 'Tausch',
                     'no_source' => '', 'no_page' => 'Kein eigener Katalogeintrag',
                     'disenchant_line' => '%s Gegenstände ergeben %s',
                     'chest_tier' => 'ab Stufe %s', 'chance' => 'Chance %s %%',
                     'jump_vendor' => 'Zum Händler', 'jump_item' => 'Zum Gegenstand'],
            'en' => ['title' => 'Barter goods', 'name' => 'Barter list', 'vendor' => 'Vendor',
                     'intro' => 'What vendors ask for which goods – with prices and sources.',
                     'search' => 'Search a barter list', 'filter' => 'Filters', 'apply' => 'Apply',
                     'reset' => 'Reset', 'region' => 'Region', 'area' => 'Landscape',
                     'level' => 'Goods from level', 'from' => 'from', 'to' => 'to',
                     'sort' => 'Sort', 'sort_name' => 'Name', 'sort_count' => 'Offers',
                     'offers' => 'Offers', 'count' => '%s barter lists', 'count_one' => '1 barter list',
                     'empty' => 'No matching barter list found.',
                     'previous' => 'Previous', 'next' => 'Next', 'page' => 'Page %s of %s',
                     'back' => 'All barter goods', 'costs' => 'Costs', 'goods' => 'Goods',
                     'where' => 'Where', 'what' => 'What', 'tab_label' => 'Barter list',
                     'n_offers' => '%s offers', 'n_offers_one' => '1 offer',
                     'for' => 'What for', 'sources' => 'Where from', 'quests' => 'Quests and deeds',
                     'disenchant' => 'Disenchanting', 'chests' => 'Chests', 'other_barter' => 'Barter',
                     'no_source' => '', 'no_page' => 'No catalogue entry of its own',
                     'disenchant_line' => '%s items yield %s',
                     'chest_tier' => 'from tier %s', 'chance' => 'chance %s %%',
                     'jump_vendor' => 'To the vendor', 'jump_item' => 'To the item'],
            'fr' => ['title' => 'Marchandises d’échange', 'name' => 'Liste de troc', 'vendor' => 'Marchand',
                     'intro' => 'Ce que les marchands demandent pour quels objets – avec prix et provenances.',
                     'search' => 'Chercher une liste de troc', 'filter' => 'Filtres', 'apply' => 'Appliquer',
                     'reset' => 'Réinitialiser', 'region' => 'Région', 'area' => 'Pays',
                     'level' => 'Marchandise dès le niveau', 'from' => 'de', 'to' => 'à',
                     'sort' => 'Tri', 'sort_name' => 'Nom', 'sort_count' => 'Offres',
                     'offers' => 'Offres', 'count' => '%s listes de troc', 'count_one' => '1 liste de troc',
                     'empty' => 'Aucune liste de troc correspondante.',
                     'previous' => 'Précédent', 'next' => 'Suivant', 'page' => 'Page %s sur %s',
                     'back' => 'Toutes les marchandises', 'costs' => 'Coûts', 'goods' => 'Marchandise',
                     'where' => 'Où', 'what' => 'Quoi', 'tab_label' => 'Liste de troc',
                     'n_offers' => '%s offres', 'n_offers_one' => '1 offre',
                     'for' => 'Pour quoi', 'sources' => 'Provenance', 'quests' => 'Quêtes et prouesses',
                     'disenchant' => 'Désenchantement', 'chests' => 'Coffres', 'other_barter' => 'Troc',
                     'no_source' => '', 'no_page' => 'Aucune entrée de catalogue propre',
                     'disenchant_line' => '%s objets donnent %s',
                     'chest_tier' => 'dès le palier %s', 'chance' => 'chance %s %%',
                     'jump_vendor' => 'Au marchand', 'jump_item' => 'À l’objet'],
        ][$lang];
    }

    private function context(string $name, string $description, string $canonical,
                             array $alternates, string $kind, bool $noindex = false): array
    {
        $words = self::words($this->lang);
        return [
            'lang' => $this->lang, 'kind' => $kind, 'w' => $this->shell->words(), 'gw' => $words,
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical, 'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles(), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(), 'menu' => $this->shell->menu($kind),
            'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'entity_symbol' => $this->shell->icon('haendler'),
            'entity_filter_url' => $this->catalogue->appRoute($this->lang, 'barter'),
            'entity_filter_label' => ['de' => 'In der gefilterten Übersicht suchen',
                                       'en' => 'Browse the filtered list',
                                       'fr' => 'Parcourir la liste filtrée'][$this->lang],
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('barter')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $this->catalogue->appRoute($this->lang, 'barter'),
            'noindex' => $noindex,
        ];
    }

    public static function matches(array $row, array $filters): bool
    {
        if ($filters['q'] !== '' && !str_contains($row['search'], mb_strtolower($filters['q']))) {
            return false;
        }
        if ($filters['region'] && !array_intersect($row['regions'], $filters['region'])) {
            return false;
        }
        if ($filters['area'] && !array_intersect($row['areas'], $filters['area'])) {
            return false;
        }
        $von = (string) ($filters['from'] ?? '');
        $bis = (string) ($filters['to'] ?? '');
        if ($von !== '' || $bis !== '') {
            $stufe = $row['ml_min'];
            if ($stufe === null) {
                return false;
            }
            if (($von !== '' && $stufe < (int) $von) || ($bis !== '' && $stufe > (int) $bis)) {
                return false;
            }
        }
        return true;
    }

    public static function sorted(array $rows, string $sort, string $dir = 'asc'): array
    {
        usort($rows, static function (array $a, array $b) use ($sort, $dir): int {
            if ($sort === 'angebote') {
                if ($a['count'] !== $b['count']) {
                    return ($a['count'] <=> $b['count']) * ($dir === 'desc' ? -1 : 1);
                }
            }
            return Sortierung::name($a['name'], $b['name']) ?: strcmp($a['id'], $b['id']);
        });
        return $rows;
    }

    private function query(array $input, array $rows): array
    {
        $raw = $input['q'] ?? '';
        $grenze = static function ($value): string {
            return is_scalar($value) && preg_match('/^\d{1,3}$/', (string) $value)
                ? (string) (int) $value : '';
        };
        $von = $grenze($input['from'] ?? '');
        $bis = $grenze($input['to'] ?? '');
        if ($von !== '' && $bis !== '' && (int) $von > (int) $bis) {
            [$von, $bis] = [$bis, $von];
        }
        $filters = ['q' => is_string($raw) ? mb_substr(trim($raw), 0, 200) : '',
                    'from' => $von, 'to' => $bis, 'region' => [], 'area' => []];
        foreach (['region', 'area'] as $key) {
            $allowed = [];
            foreach ($rows as $row) {
                foreach ($row[$key . 's'] as $value) {
                    $allowed[(string) $value] = true;
                }
            }
            $values = $input[$key] ?? [];
            $values = is_array($values) ? $values : [$values];
            $filters[$key] = array_values(array_filter(array_keys($allowed),
                static fn ($value) => in_array((string) $value,
                    array_map('strval', $values), true)));
        }
        return $filters;
    }

    private function params(array $filters, int $page = 1, string $sort = 'name', string $dir = 'asc'): array
    {
        $params = array_filter($filters,
            static fn ($value) => $value !== '' && $value !== [] && $value !== null);
        if ($page > 1) {
            $params['page'] = $page;
        }
        if ($sort !== 'name' || $dir === 'desc') {
            $params['sort'] = ($dir === 'desc' ? '-' : '') . $sort;
        }
        return $params;
    }

    private function url(array $filters, int $page = 1, ?string $lang = null,
                         string $sort = 'name', string $dir = 'asc'): string
    {
        $params = $this->params($filters, $page, $sort, $dir);
        return $this->catalogue->appRoute($lang ?? $this->lang, 'barter')
            . ($params ? '?' . http_build_query($params) : '');
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->barterIndex($this->lang);
        if (!$index) {
            return null;
        }
        $words = self::words($this->lang);
        $rows = index_get($index, 'profiles', []);
        $filters = $this->query($input, $rows);
        $sort = 'name';
        $dir = 'asc';
        $roh_sort = $input['sort'] ?? '';
        $raw_sort = is_string($roh_sort) ? trim($roh_sort) : '';
        if ($raw_sort !== '') {
            $key = str_starts_with($raw_sort, '-') ? substr($raw_sort, 1) : $raw_sort;
            if (!in_array($key, ['name', 'angebote'], true)) {
                return null;
            }
            $sort = $key;
            $dir = str_starts_with($raw_sort, '-') ? 'desc' : 'asc';
        }
        $selected = array_values(array_filter($rows, fn ($row) => self::matches($row, $filters)));
        $selected = self::sorted($selected, $sort, $dir);
        $pages = max(1, (int) ceil(count($selected) / self::PAGE_SIZE));
        $page_input = $input['page'] ?? 1;
        $page = is_scalar($page_input) ? filter_var($page_input, FILTER_VALIDATE_INT) : false;
        if ($page === false || $page < 1 || $page > $pages) {
            return null;
        }
        $facets = [];
        foreach (['region', 'area'] as $key) {
            $options = [];
            foreach (array_keys($index['labels'][$key] ?? []) as $value) {
                $candidate = $filters;
                $candidate[$key] = [(string) $value];
                $options[] = [
                    'value' => $value,
                    'label' => $index['labels'][$key][$value],
                    'count' => count(array_filter($rows, fn ($row) => self::matches($row, $candidate))),
                    'checked' => in_array((string) $value, $filters[$key], true),
                ];
            }
            usort($options, static fn ($a, $b): int => Sortierung::name($a['label'], $b['label']));
            $facets[$key] = array_values(array_filter($options,
                static fn ($option) => $option['count'] || $option['checked']));
        }
        $area_by_region = [];
        $area_rest = [];
        foreach ($facets['area'] as $option) {
            $region = $index['labels']['area_region'][(string) $option['value']] ?? null;
            if ($region === null || $region === '') {
                $area_rest[] = $option;
            } else {
                $area_by_region[(string) $region][] = $option;
            }
        }
        $page_rows = array_slice($selected, ($page - 1) * self::PAGE_SIZE, self::PAGE_SIZE);
        foreach ($page_rows as &$row) {
            $row['url'] = $this->catalogue->route($this->lang, 'barter', $row['id']);
            $vendors = [];
            foreach (array_slice($row['vendors'] ?? [], 0, 2) as $vendor) {
                $vendors[] = $vendor['name'] . ($vendor['area'] ? ' (' . $vendor['area'] . ')' : '');
            }
            $row['meta'] = implode(' · ', $vendors);
            $row['offers_label'] = str_replace('%s', (string) $row['count'],
                $row['count'] === 1 ? $words['n_offers_one'] : $words['n_offers']);
            $row['level_label'] = $row['ml_min'] === null ? ''
                : ($row['ml_max'] !== null && $row['ml_max'] > $row['ml_min']
                    ? $row['ml_min'] . '–' . $row['ml_max'] : (string) $row['ml_min']);
        }
        unset($row);

        $toOption = static fn (array $option): array => [
            'value' => (string) $option['value'], 'label' => $option['label'],
            'count' => (int) $option['count'], 'checked' => (bool) $option['checked'],
        ];
        $region_options = [];
        foreach ($facets['region'] as $entry) {
            $children = array_map(
                static fn (array $child): array => $toOption($child) + ['groupId' => 'area'],
                $area_by_region[(string) $entry['value']] ?? []
            );
            $region_options[] = $toOption($entry) + ['children' => $children];
        }
        $definition = [
            'area' => 'tausch', 'lang' => $this->lang,
            'groups' => [
                ['id' => 'region', 'kind' => 'multi', 'label' => $words['region'],
                 'options' => $region_options],
                ['id' => 'area', 'kind' => 'multi', 'label' => $words['area'], 'nestedOnly' => true,
                 'options' => array_map($toOption, $area_rest)],
                ['id' => 'level', 'kind' => 'range', 'label' => $words['level'],
                 'paramMin' => 'from', 'paramMax' => 'to'],
            ],
            'sort' => ['standard' => 'name', 'keys' => ['name', 'angebote'],
                       'ersteRichtung' => ['name' => 'asc', 'angebote' => 'asc'], 'options' => []],
            'columns' => [
                ['label' => $words['name'], 'sortierung' => 'name'],
                ['label' => $words['sort_count'], 'sortierung' => 'angebote', 'zahl' => true],
            ],
            'pagination' => ['kind' => 'page', 'size' => self::PAGE_SIZE],
            'countLabel' => $words['count'],
        ];
        $model_facets = [];
        foreach (['region', 'area'] as $id) {
            $model_facets[$id] = array_map(
                static fn (array $option): array =>
                    ['value' => (string) $option['value'], 'count' => (int) $option['count']],
                $facets[$id] ?? []);
        }
        $model = FilterModel::response($definition, [
            'q' => $filters['q'],
            'filters' => [
                'region' => array_map('strval', $filters['region']),
                'area' => array_map('strval', $filters['area']),
                'level' => ['min' => $filters['from'] === '' ? null : (int) $filters['from'],
                            'max' => $filters['to'] === '' ? null : (int) $filters['to']],
            ],
            'sort' => $sort, 'sortDir' => $dir,
            'pagination' => ['kind' => 'page', 'page' => $page],
        ], $model_facets, count($selected),
            ['kind' => 'page', 'page' => $page, 'pages' => $pages, 'hasMore' => $page < $pages]);

        $alternates = array_map(
            fn ($lang) => ['lang' => $lang, 'url' => $this->url($filters, 1, $lang, $sort, $dir)],
            Catalogue::LANGS);
        $context = $this->context(
            $page > 1 ? $words['title'] . ' – ' . sprintf($words['page'], $page, $pages) : $words['title'],
            $words['intro'], $this->url($filters, $page, null, $sort, $dir), $alternates, 'barter',
            $dir === 'desc' || (bool) array_filter($filters,
                static fn ($value) => $value !== '' && $value !== [] && $value !== null));
        return $this->view->render('barter/list.twig', $context + [
            'rows' => $page_rows, 'filters' => $filters, 'facets' => $facets,
            'area_by_region' => $area_by_region, 'area_rest' => $area_rest,
            'count' => count($selected),
            'page_label' => sprintf($words['page'], $page, $pages),
            'previous_url' => $page > 1 ? $this->url($filters, $page - 1, null, $sort, $dir) : null,
            'next_url' => $page < $pages ? $this->url($filters, $page + 1, null, $sort, $dir) : null,
            'filter_model_json' => FilterModel::json($model),
            'sort_name_url' => $this->url($filters, 1, null, 'name',
                $sort === 'name' && $dir === 'asc' ? 'desc' : 'asc'),
            'sort_count_url' => $this->url($filters, 1, null, 'angebote',
                $sort === 'angebote' && $dir === 'asc' ? 'desc' : 'asc'),
            'sort_key' => $sort, 'sort_dir' => $dir, 'words' => $words,
        ]);
    }

    public function detail(string $id): ?string
    {
        $page = $this->data->page($this->lang, 'barter', $id);
        if (!$page) {
            return null;
        }
        $alternates = [];
        foreach (Catalogue::LANGS as $lang) {
            if ($this->data->has($lang, 'barter', $id)) {
                $alternates[] = ['lang' => $lang,
                                 'url' => $this->catalogue->route($lang, 'barter', $id)];
            }
        }
        $context = $this->context($page['name'], $page['seo']['description'] ?? $page['name'],
            $this->catalogue->route($this->lang, 'barter', $id), $alternates, 'barter');
        return $this->view->render('barter/detail.twig', $context + ['page' => $page]);
    }

    public function ware(string $id): ?string
    {
        $page = $this->data->page($this->lang, 'barterware', $id);
        if (!$page) {
            return null;
        }
        $alternates = [];
        foreach (Catalogue::LANGS as $lang) {
            if ($this->data->has($lang, 'barterware', $id)) {
                $alternates[] = ['lang' => $lang,
                                 'url' => $this->catalogue->route($lang, 'barterware', $id)];
            }
        }
        $context = $this->context($page['name'], $page['seo']['description'] ?? $page['name'],
            $this->catalogue->route($this->lang, 'barterware', $id), $alternates, 'barterware');
        return $this->view->render('barter/ware.twig', $context + ['page' => $page]);
    }
}

/** Small helper so the controller reads like the others without a data class. */
function index_get(array $data, string $key, $default = null)
{
    return $data[$key] ?? $default;
}
