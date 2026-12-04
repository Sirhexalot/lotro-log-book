<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/FilterModel.php';
require_once __DIR__ . '/Sortierung.php';

/**
 * Crafting resources (Vorkommen) as a list and one page per kind.
 *
 * The list answers "where do I find Eichenzweige?" with profession, tier and
 * the number of recorded spots. The detail page stacks every map with the
 * resource, large, over the game or terrain picture. Only kinds with recorded
 * spots get a page; the 22 without a placement stay out.
 */
final class Vorkommen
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
            'de' => ['title' => 'Vorkommen', 'name' => 'Name', 'profession' => 'Beruf',
                     'tier' => 'Handwerksstufe', 'spots' => 'Vorkommen', 'maps' => 'Karten',
                     'intro' => 'Wo Erze, Hölzer und Gelehrtenfunde wachsen – nach Beruf und Handwerksstufe.',
                     'search' => 'Vorkommen suchen', 'filter' => 'Filter', 'apply' => 'Anwenden',
                     'reset' => 'Zurücksetzen', 'from' => 'von', 'to' => 'bis',
                     'sort' => 'Sortierung', 'sort_name' => 'Name', 'sort_tier' => 'Handwerksstufe',
                     'sort_spots' => 'Vorkommen', 'count' => '%s Vorkommen', 'count_one' => '1 Vorkommen',
                     'empty' => 'Kein passendes Vorkommen gefunden.',
                     'previous' => 'Zurück', 'next' => 'Weiter', 'page' => 'Seite %s von %s',
                     'back' => 'Alle Vorkommen', 'game' => 'Spielkarte', 'terrain' => 'Gelände',
                     'view' => 'Ansicht', 'areas' => 'Gebiete', 'map' => 'Im Kartenwerkzeug öffnen',
                     'no_spots' => 'Keine Vorkommen belegt.', 'spots_count' => '%s Fundstellen',
                     'spots_count_one' => '1 Fundstelle', 'maps_count' => '%s Karten',
                     'maps_count_one' => '1 Karte', 'legend' => 'Vorkommen',
                     'tab_label' => 'Vorkommensangaben', 'place' => 'Karte'],
            'en' => ['title' => 'Resources', 'name' => 'Name', 'profession' => 'Profession',
                     'tier' => 'Crafting tier', 'spots' => 'Occurrences', 'maps' => 'Maps',
                     'intro' => 'Where ore, wood and scholar finds grow – by profession and crafting tier.',
                     'search' => 'Search a resource', 'filter' => 'Filters', 'apply' => 'Apply',
                     'reset' => 'Reset', 'from' => 'from', 'to' => 'to',
                     'sort' => 'Sort', 'sort_name' => 'Name', 'sort_tier' => 'Crafting tier',
                     'sort_spots' => 'Occurrences', 'count' => '%s resources', 'count_one' => '1 resource',
                     'empty' => 'No matching resource found.',
                     'previous' => 'Previous', 'next' => 'Next', 'page' => 'Page %s of %s',
                     'back' => 'All resources', 'game' => 'Game map', 'terrain' => 'Terrain',
                     'view' => 'View', 'areas' => 'Areas', 'map' => 'Open in the map tool',
                     'no_spots' => 'No occurrences recorded.', 'spots_count' => '%s spots',
                     'spots_count_one' => '1 spot', 'maps_count' => '%s maps',
                     'maps_count_one' => '1 map', 'legend' => 'Resources',
                     'tab_label' => 'Resource details', 'place' => 'Map'],
            'fr' => ['title' => 'Ressources', 'name' => 'Nom', 'profession' => 'Métier',
                     'tier' => 'Palier d’artisanat', 'spots' => 'Gisements', 'maps' => 'Cartes',
                     'intro' => 'Où poussent minerais, bois et trouvailles d’érudit – par métier et palier.',
                     'search' => 'Chercher une ressource', 'filter' => 'Filtres', 'apply' => 'Appliquer',
                     'reset' => 'Réinitialiser', 'from' => 'de', 'to' => 'à',
                     'sort' => 'Tri', 'sort_name' => 'Nom', 'sort_tier' => 'Palier d’artisanat',
                     'sort_spots' => 'Gisements', 'count' => '%s ressources', 'count_one' => '1 ressource',
                     'empty' => 'Aucune ressource correspondante.',
                     'previous' => 'Précédent', 'next' => 'Suivant', 'page' => 'Page %s sur %s',
                     'back' => 'Toutes les ressources', 'game' => 'Carte du jeu', 'terrain' => 'Terrain',
                     'view' => 'Vue', 'areas' => 'Zones', 'map' => 'Ouvrir dans la carte',
                     'no_spots' => 'Aucun gisement attesté.', 'spots_count' => '%s gisements',
                     'spots_count_one' => '1 gisement', 'maps_count' => '%s cartes',
                     'maps_count_one' => '1 carte', 'legend' => 'Ressources',
                     'tab_label' => 'Informations sur la ressource', 'place' => 'Carte'],
        ][$lang];
    }

    private function context(string $name, string $description, string $canonical,
                             array $alternates, bool $noindex = false): array
    {
        $words = self::words($this->lang);
        return [
            'lang' => $this->lang, 'kind' => 'vorkommen', 'w' => $this->shell->words(), 'gw' => $words,
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical, 'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles(), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(), 'menu' => $this->shell->menu('vorkommen'),
            'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'entity_symbol' => $this->shell->icon('vorkommen'),
            'entity_filter_url' => $this->catalogue->appRoute($this->lang, 'vorkommen'),
            'entity_filter_label' => ['de' => 'In der gefilterten Übersicht suchen',
                                       'en' => 'Browse the filtered list',
                                       'fr' => 'Parcourir la liste filtrée'][$this->lang],
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('vorkommen')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $this->catalogue->appRoute($this->lang, 'vorkommen'),
            'noindex' => $noindex,
        ];
    }

    public static function matches(array $row, array $filters): bool
    {
        if ($filters['q'] !== '' && !str_contains($row['search'], mb_strtolower($filters['q']))) {
            return false;
        }
        if ($filters['profession'] && !in_array($row['profession'], $filters['profession'], true)) {
            return false;
        }
        if ($filters['tier'] && !in_array((string) $row['tier'], $filters['tier'], true)) {
            return false;
        }
        return true;
    }

    public static function sorted(array $rows, string $sort, string $dir = 'asc'): array
    {
        usort($rows, static function (array $a, array $b) use ($sort, $dir): int {
            if ($sort === 'tier' && $a['tier'] !== $b['tier']) {
                return ($a['tier'] <=> $b['tier']) * ($dir === 'desc' ? -1 : 1);
            }
            if ($sort === 'spots' && $a['spots'] !== $b['spots']) {
                return ($a['spots'] <=> $b['spots']) * ($dir === 'desc' ? -1 : 1);
            }
            return Sortierung::name($a['name'], $b['name']) ?: strcmp($a['id'], $b['id']);
        });
        return $rows;
    }

    private function query(array $input, array $rows): array
    {
        $raw = $input['q'] ?? '';
        $filters = ['q' => is_string($raw) ? mb_substr(trim($raw), 0, 200) : '',
                    'profession' => [], 'tier' => []];
        foreach (['profession', 'tier'] as $key) {
            $allowed = [];
            foreach ($rows as $row) {
                $allowed[(string) $row[$key]] = true;
            }
            $values = $input[$key] ?? [];
            $values = is_array($values) ? $values : [$values];
            $filters[$key] = array_map('strval', array_values(array_filter(
                array_keys($allowed), static fn ($value) => in_array((string) $value,
                    array_map('strval', $values), true))));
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
        return $this->catalogue->appRoute($lang ?? $this->lang, 'vorkommen')
            . ($params ? '?' . http_build_query($params) : '');
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->vorkommenIndex($this->lang);
        if (!$index) {
            return null;
        }
        $words = self::words($this->lang);
        $rows = $index['vorkommen'] ?? [];
        $filters = $this->query($input, $rows);
        $sort = 'name';
        $dir = 'asc';
        $roh_sort = $input['sort'] ?? '';
        $raw_sort = is_string($roh_sort) ? trim($roh_sort) : '';
        if ($raw_sort !== '') {
            $key = str_starts_with($raw_sort, '-') ? substr($raw_sort, 1) : $raw_sort;
            if (!in_array($key, ['name', 'tier', 'spots'], true)) {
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
        foreach (['profession', 'tier'] as $key) {
            $options = [];
            foreach (array_keys($index['labels'][$key] ?? []) as $value) {
                $candidate = $filters;
                $candidate[$key] = [(string) $value];
                $options[] = [
                    'value' => $value,
                    'label' => $key === 'tier'
                        ? ['de' => 'Stufe ', 'en' => 'Tier ', 'fr' => 'Palier '][$this->lang] . $value
                        : $index['labels'][$key][$value],
                    'count' => count(array_filter($rows, fn ($row) => self::matches($row, $candidate))),
                    'checked' => in_array((string) $value, $filters[$key], true),
                ];
            }
            usort($options, static fn ($a, $b): int => $key === 'tier'
                ? ((int) $a['value'] <=> (int) $b['value'])
                : Sortierung::name($a['label'], $b['label']));
            $facets[$key] = array_values(array_filter($options,
                static fn ($option) => $option['count'] || $option['checked']));
        }
        $page_rows = array_slice($selected, ($page - 1) * self::PAGE_SIZE, self::PAGE_SIZE);
        foreach ($page_rows as &$row) {
            $row['url'] = $this->catalogue->route($this->lang, 'vorkommen', $row['id']);
            $row['spots_label'] = str_replace('%s', (string) $row['spots'],
                $row['spots'] === 1 ? $words['spots_count_one'] : $words['spots_count']);
            $row['maps_label'] = str_replace('%s', (string) $row['maps'],
                $row['maps'] === 1 ? $words['maps_count_one'] : $words['maps_count']);
            $row['meta'] = $row['profession_label'] . ' · ' . $row['spots_label'];
        }
        unset($row);

        $toOption = static fn (array $option): array => [
            'value' => (string) $option['value'], 'label' => $option['label'],
            'count' => (int) $option['count'], 'checked' => (bool) $option['checked'],
        ];
        $definition = [
            'area' => 'vorkommen', 'lang' => $this->lang,
            'groups' => [
                ['id' => 'profession', 'kind' => 'multi', 'label' => $words['profession'],
                 'options' => array_map($toOption, $facets['profession'])],
                ['id' => 'tier', 'kind' => 'multi', 'label' => $words['tier'],
                 'options' => array_map($toOption, $facets['tier'])],
            ],
            'sort' => ['standard' => 'name', 'keys' => ['name', 'tier', 'spots'],
                       'ersteRichtung' => ['name' => 'asc', 'tier' => 'asc', 'spots' => 'desc']],
            'columns' => [
                ['label' => $words['name'], 'sortierung' => 'name'],
                ['label' => $words['profession']],
                ['label' => $words['tier'], 'sortierung' => 'tier', 'zahl' => true],
                ['label' => $words['spots'], 'sortierung' => 'spots', 'zahl' => true],
                ['label' => $words['maps'], 'zahl' => true],
            ],
            'pagination' => ['kind' => 'page', 'size' => self::PAGE_SIZE],
            'countLabel' => $words['count'],
        ];
        $model_facets = [];
        foreach (['profession', 'tier'] as $id) {
            $model_facets[$id] = array_map(
                static fn (array $option): array =>
                    ['value' => (string) $option['value'], 'count' => (int) $option['count']],
                $facets[$id]);
        }
        $model = FilterModel::response(
            $definition,
            ['q' => $filters['q'],
             'filters' => ['profession' => array_map('strval', $filters['profession']),
                           'tier' => array_map('strval', $filters['tier'])],
             'sort' => $sort, 'sortDir' => $dir,
             'pagination' => ['kind' => 'page', 'page' => $page]],
            $model_facets, count($selected),
            ['kind' => 'page', 'page' => $page, 'pages' => $pages, 'hasMore' => $page < $pages]);
        $alternates = array_map(
            fn ($lang) => ['lang' => $lang, 'url' => $this->url($filters, 1, $lang, $sort, $dir)],
            Catalogue::LANGS);
        $context = $this->context(
            $page > 1 ? $words['title'] . ' – ' . sprintf($words['page'], $page, $pages) : $words['title'],
            $words['intro'], $this->url($filters, $page, null, $sort, $dir), $alternates,
            $dir === 'desc' || (bool) array_filter($filters,
                static fn ($value) => $value !== '' && $value !== [] && $value !== null));
        return $this->view->render('vorkommen/list.twig', $context + [
            'rows' => $page_rows, 'filters' => $filters, 'facets' => $facets,
            'count' => count($selected),
            'page_label' => sprintf($words['page'], $page, $pages),
            'previous_url' => $page > 1 ? $this->url($filters, $page - 1, null, $sort, $dir) : null,
            'next_url' => $page < $pages ? $this->url($filters, $page + 1, null, $sort, $dir) : null,
            'filter_model_json' => FilterModel::json($model),
            'sort_name_url' => $this->url($filters, 1, null, 'name',
                $sort === 'name' && $dir === 'asc' ? 'desc' : 'asc'),
            'sort_tier_url' => $this->url($filters, 1, null, 'tier',
                $sort === 'tier' && $dir === 'asc' ? 'desc' : 'asc'),
            'sort_spots_url' => $this->url($filters, 1, null, 'spots',
                $sort === 'spots' && $dir === 'asc' ? 'desc' : 'asc'),
            'sort_key' => $sort, 'sort_dir' => $dir, 'words' => $words,
        ]);
    }

    public function detail(string $id): ?string
    {
        $page = $this->data->page($this->lang, 'vorkommen', $id);
        if (!$page) {
            return null;
        }
        $alternates = [];
        foreach (Catalogue::LANGS as $lang) {
            if ($this->data->has($lang, 'vorkommen', $id)) {
                $alternates[] = ['lang' => $lang,
                                 'url' => $this->catalogue->route($lang, 'vorkommen', $id)];
            }
        }
        $context = $this->context($page['seo']['title'] ?? $page['name'],
            $page['seo']['description'] ?? $page['name'],
            $this->catalogue->route($this->lang, 'vorkommen', $id), $alternates);
        return $this->view->render('vorkommen/detail.twig',
            $context + ['page' => $page]);
    }
}

