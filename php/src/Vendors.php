<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/FilterModel.php';
require_once __DIR__ . '/Sortierung.php';

final class Vendors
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
        // Eigene Wörter der Liste, aus dem Textkatalog (i18n/<sprache>.json).
        return Texte::gruppe($lang, 'vendors');
    }

    private function context(string $name, string $description, string $canonical,
                             array $alternates, bool $noindex = false,
                             string $stil = 'seite'): array
    {
        $words = self::words($this->lang);
        return [
            'lang' => $this->lang, 'kind' => 'vendor', 'w' => $this->shell->words(), 'gw' => $words,
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical, 'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles($stil), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(), 'menu' => $this->shell->menu('vendor'),
            'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'entity_symbol' => $this->shell->icon('haendler'),
            'entity_filter_url' => $this->catalogue->appRoute($this->lang, 'vendors'),
            'entity_filter_label' => ['de' => 'In der gefilterten Übersicht suchen', 'en' => 'Browse the filtered list', 'fr' => 'Parcourir la liste filtrée'][$this->lang],
            'suche_pfad' => $this->shell->appRoute('suche'), 'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('vendors')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $this->catalogue->appRoute($this->lang, 'vendors'),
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
        if ($filters['type'] && !array_intersect($row['types'], $filters['type'])) {
            return false;
        }
        // Spanne der Warenstufe: irgendein Stück mit Mindeststufe im Band.
        $von = (string) ($filters['from'] ?? '');
        $bis = (string) ($filters['to'] ?? '');
        if ($von !== '' || $bis !== '') {
            $passt = false;
            foreach ($row['ml_levels'] ?? [] as $stufe) {
                if (($von === '' || $stufe >= (int) $von) && ($bis === '' || $stufe <= (int) $bis)) {
                    $passt = true;
                    break;
                }
            }
            if (!$passt) {
                return false;
            }
        }
        return true;
    }

    /**
     * Name oder „Ware ab Stufe“. Händler ohne belegte Stufe stehen am Ende,
     * gleiche Stufen fallen auf den Namen zurück. Sortiert vor der Seitenwahl.
     */
    public static function sorted(array $rows, string $sort, string $dir = 'asc'): array
    {
        usort($rows, static function (array $a, array $b) use ($sort, $dir): int {
            if ($sort === 'stufe') {
                $al = $a['ml_min'] ?? null;
                $bl = $b['ml_min'] ?? null;
                if ($al === null && $bl !== null) {
                    return 1;
                }
                if ($al !== null && $bl === null) {
                    return -1;
                }
                if ($al !== $bl) {
                    return ($al <=> $bl) * ($dir === 'desc' ? -1 : 1);
                }
            }
            return Sortierung::name($a['name'], $b['name']) ?: strcmp($a['id'], $b['id']);
        });
        return $rows;
    }

    private function query(array $input, array $rows): array
    {
        $query = $input['q'] ?? '';
        // Spanne der Warenstufe; eine verdrehte Eingabe wird gedreht.
        $grenze = static function ($value): string {
            return is_scalar($value) && preg_match('/^\d{1,3}$/', (string) $value)
                ? (string) (int) $value : '';
        };
        $von = $grenze($input['from'] ?? '');
        $bis = $grenze($input['to'] ?? '');
        if ($von !== '' && $bis !== '' && (int) $von > (int) $bis) {
            [$von, $bis] = [$bis, $von];
        }
        $filters = ['q' => is_string($query) ? mb_substr(trim($query), 0, 200) : '',
                    'from' => $von, 'to' => $bis,
                    'region' => [], 'area' => [], 'type' => []];
        foreach (['region', 'area', 'type'] as $key) {
            $allowed = [];
            foreach ($rows as $row) {
                $values_for_row = $key === 'type'
                    ? ($row['types'] ?? [$row['type']])
                    : $row[$key . 's'];
                foreach ($values_for_row as $value) {
                    $allowed[$key === 'type' ? (string) $value : (int) $value] = true;
                }
            }
            $values = $input[$key] ?? [];
            $values = is_array($values) ? $values : [$values];
            $selected = $key === 'type'
                ? array_map('strval', $values)
                : array_map('intval', array_map('strval', $values));
            $filters[$key] = array_values(array_filter(array_keys($allowed),
                static fn ($value) => in_array($value, $selected, true)));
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
        return $this->catalogue->appRoute($lang ?? $this->lang, 'vendors')
            . ($params ? '?' . http_build_query($params) : '');
    }

    public function detail(string $id): ?string
    {
        $vendor = $this->data->page($this->lang, 'vendor', $id);
        if (!$vendor) return null;
        foreach ($vendor['places'] as &$place) {
            foreach ($place['chain'] as &$part) {
                // Only the view model can resolve a client area to a catalogue
                // map. A GeoArea id is never itself a public map identifier.
                if (empty($part['url'])) unset($part['url']);
            }
        }
        unset($place, $part);
        $alternates = [];
        foreach (Catalogue::LANGS as $lang) {
            if ($this->data->has($lang, 'vendor', $id)) {
                $alternates[] = ['lang' => $lang, 'url' => $this->catalogue->route($lang, 'vendor', $id)];
            }
        }
        $context = $this->context($vendor['name'], $vendor['seo']['description'],
            $this->catalogue->route($this->lang, 'vendor', $id), $alternates);
        $words = self::words($this->lang);
        $vendor['type_label'] = $words['type_' . ($vendor['type'] ?? 'vendor')];
        $vendor['items_label'] = $vendor['type'] === 'barter' ? $words['barter_items'] : $words['items'];
        // The count names every good the vendor sells, whether it has a page
        // or stands by name only.
        $vendor['item_total'] = count($vendor['items']);
        $vendor['total'] = $vendor['item_total'];
        // The shared item filter reads the item index, which carries only goods
        // with a page. A stock with goods without one keeps the plain list, in
        // which every good stands: linked when it has a page, by name otherwise.
        $page_ids = [];
        foreach ($vendor['items'] as $row) {
            if (!empty($row['url'])) {
                $page_ids[] = $row['id'];
            }
        }
        $vendor['item_ids'] = implode(',', $page_ids);
        $vendor['item_filter'] = $vendor['item_total'] > 5
            && count($page_ids) === $vendor['item_total'];
        $context['crumbs'] = $this->shell->crumbHtml($this->shell->appCrumbs('vendors'));
        $context['icon'] = $this->shell->icon('auftraggeber');
        return $this->view->render('vendors/detail.twig', $context + ['vendor' => $vendor]);
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->vendorIndex($this->lang);
        if (!$index) return null;
        $words = self::words($this->lang);
        $rows = $index['vendors'];
        $filters = $this->query($input, $rows);
        // Name and stock level sort in both directions; anything else is no page.
        $sort = 'name';
        $sort_dir = 'asc';
        $raw_sort = is_string($input['sort'] ?? '') ? trim($input['sort'] ?? '') : '';
        if ($raw_sort !== '') {
            $key = str_starts_with($raw_sort, '-')
                ? substr($raw_sort, 1) : $raw_sort;
            if (!in_array($key, ['name', 'stufe'], true)) {
                return null;
            }
            $sort = $key;
            $sort_dir = str_starts_with($raw_sort, '-') ? 'desc' : 'asc';
        }
        $selected = array_values(array_filter($rows, fn ($row) => self::matches($row, $filters)));
        $selected = self::sorted($selected, $sort, $sort_dir);
        $pages = max(1, (int) ceil(count($selected) / self::PAGE_SIZE));
        $page_input = $input['page'] ?? 1;
        $page = is_scalar($page_input) ? filter_var($page_input, FILTER_VALIDATE_INT) : false;
        if ($page === false || $page < 1 || $page > $pages) return null;

        $facets = [];
        foreach (['region', 'area', 'type'] as $key) {
            $options = [];
            foreach (array_keys($index['labels'][$key]) as $value) {
                $candidate = $filters;
                $candidate[$key] = [$key === 'type' ? (string) $value : (int) $value];
                $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
                $label = $key === 'type'
                    ? $words['type_filter_' . $value]
                    : $index['labels'][$key][$value];
                $options[] = ['value' => $value, 'label' => $label,
                              'count' => $count,
                              'checked' => in_array($key === 'type' ? (string) $value : (int) $value,
                                                   $filters[$key], true)];
            }
            usort($options, static fn ($a, $b): int => Sortierung::name($a['label'], $b['label']));
            $facets[$key] = array_values(array_filter($options,
                static fn ($option) => $option['count'] || $option['checked']));
        }
        $area_by_region = [];
        $area_rest = [];
        foreach ($facets['area'] as $option) {
            $region = $index['labels']['area_region'][(string) $option['value']] ?? null;
            if ($region === null || $region === '') $area_rest[] = $option;
            else $area_by_region[(string) $region][] = $option;
        }

        $page_rows = array_slice($selected, ($page - 1) * self::PAGE_SIZE, self::PAGE_SIZE);
        foreach ($page_rows as &$row) {
            $row['url'] = $this->catalogue->route($this->lang, 'vendor', $row['id']);
            $names = [];
            foreach (array_slice($row['areas'], 0, 3) as $area) {
                $name = $index['labels']['area'][(string) $area]
                    ?? $index['labels']['region'][(string) $area] ?? '';
                if ($name !== '' && !in_array($name, $names, true)) $names[] = $name;
            }
            $meta = $names ? [implode(' · ', $names)] : [];
            $total = (int) ($row['count'] ?? 0);
            if ($total > 0) {
                $meta[] = str_replace('%s', (string) $total,
                    $total === 1 ? $words['items_count_one'] : $words['items_count']);
            }
            $row['meta'] = implode(' · ', $meta);
            // Rechte Spalte: welche Stufen die Ware abdeckt. Nur die untere
            // Grenze wäre bei einer Bereichsfilterung irreführend (ein Händler
            // mit Ware 1–400 bleibt im Band 100–120 sichtbar).
            $row['level_from'] = isset($row['ml_min']) && $row['ml_min'] !== null
                ? (int) $row['ml_min'] : null;
            $row['level_range'] = $row['level_from'] === null ? null
                : (isset($row['ml_max']) && $row['ml_max'] !== null
                   && (int) $row['ml_max'] > $row['level_from']
                    ? $row['level_from'] . '–' . (int) $row['ml_max']
                    : (string) $row['level_from']);
        }
        unset($row);

        $toOption = static fn (array $option): array => [
            'value' => (string) $option['value'],
            'label' => $option['label'],
            'count' => (int) $option['count'],
            'checked' => (bool) $option['checked'],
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
            'area' => 'haendler',
            'lang' => $this->lang,
            'groups' => [
                ['id' => 'region', 'kind' => 'multi', 'label' => $words['wo'],
                 'options' => $region_options],
                ['id' => 'area', 'kind' => 'multi', 'label' => $words['area'], 'nestedOnly' => true,
                 'options' => array_map($toOption, $area_rest)],
                ['id' => 'type', 'kind' => 'multi', 'label' => $words['type'],
                 'options' => array_map($toOption, $facets['type'] ?? [])],
                ['id' => 'level', 'kind' => 'range', 'label' => $words['ware'],
                 'paramMin' => 'from', 'paramMax' => 'to'],
            ],
            'sort' => ['standard' => 'name', 'keys' => ['name', 'stufe'],
                       'ersteRichtung' => ['name' => 'asc', 'stufe' => 'asc'], 'options' => []],
            'columns' => [
                ['label' => $words['name'], 'sortierung' => 'name'],
                ['label' => $words['stufe_heading'], 'sortierung' => 'stufe', 'zahl' => true],
            ],
            'pagination' => ['kind' => 'page', 'size' => self::PAGE_SIZE, 'auto' => true],
            'countLabel' => $words['count'],
        ];
        $model_facets = [];
        foreach (['region', 'area', 'type'] as $id) {
            $model_facets[$id] = array_map(
                static fn (array $option): array =>
                    ['value' => (string) $option['value'], 'count' => (int) $option['count']],
                $facets[$id] ?? []
            );
        }
        $model = FilterModel::response(
            $definition,
            [
                'q' => $filters['q'],
                'filters' => [
                    'region' => array_map('strval', $filters['region']),
                    'area' => array_map('strval', $filters['area']),
                    'type' => array_map('strval', $filters['type']),
                    'level' => [
                        'min' => $filters['from'] === '' ? null : (int) $filters['from'],
                        'max' => $filters['to'] === '' ? null : (int) $filters['to'],
                    ],
                ],
                'sort' => $sort,
                'sortDir' => $sort_dir,
                'pagination' => ['kind' => 'page', 'page' => $page],
            ],
            $model_facets,
            count($selected),
            ['kind' => 'page', 'page' => $page, 'pages' => $pages, 'hasMore' => $page < $pages],
        );

        $alternates = array_map(
            fn ($lang) => ['lang' => $lang, 'url' => $this->url($filters, 1, $lang, $sort, $sort_dir)],
            Catalogue::LANGS);
        $context = $this->context(
            $page > 1 ? $words['title'] . ' – ' . sprintf($words['page'], $page, $pages) : $words['title'],
            $words['intro'], $this->url($filters, $page, null, $sort, $sort_dir), $alternates,
            $sort_dir === 'desc' || (bool) array_filter($filters,
                static fn ($value) => $value !== '' && $value !== [] && $value !== null), 'liste');
        return $this->view->render('vendors/list.twig', $context + [
            'vendors' => $page_rows, 'filters' => $filters, 'facets' => $facets,
            'area_by_region' => $area_by_region, 'area_rest' => $area_rest,
            'count' => count($selected),
            'page_label' => sprintf($words['page'], $page, $pages),
            'previous_url' => $page > 1 ? $this->url($filters, $page - 1, null, $sort, $sort_dir) : null,
            'next_url' => $page < $pages ? $this->url($filters, $page + 1, null, $sort, $sort_dir) : null,
            'filter_model_json' => FilterModel::json($model),
            'sort_url' => $this->url($filters, 1, null, $sort, $sort_dir === 'asc' ? 'desc' : 'asc'),
            'sort_aria' => $sort_dir === 'asc' ? 'ascending' : 'descending',
            'sort_arrow' => $sort_dir === 'asc' ? '↑' : '↓',
            'sort_key' => $sort,
            'sort_dir' => $sort_dir,
            'sort_name_url' => $this->url($filters, 1, null, 'name',
                $sort === 'name' && $sort_dir === 'asc' ? 'desc' : 'asc'),
            'sort_level_url' => $this->url($filters, 1, null, 'stufe',
                $sort === 'stufe' && $sort_dir === 'asc' ? 'desc' : 'asc'),
            'words' => $words,
        ]);
    }
}
