<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/FilterModel.php';
require_once __DIR__ . '/Sortierung.php';

/**
 * Warband browser: the quests and deeds the catalogue marks as warbands.
 *
 * A warband is no object of the client data. The base set is therefore exactly
 * the entries whose candidate hint the catalogue carries (the English title
 * prefix), never a name join and never a group id. Each row is one ordinary
 * quest or deed and links to its own catalogue page.
 *
 * Filters are the place the entry itself names (region/area from its map path)
 * and its type. No creature name is part of the index, so the list cannot spoil
 * a leader that the detail page keeps behind its folded objectives.
 */
final class Kampfgruppen
{
    private const PAGE_SIZE = 30;

    public function __construct(
        private Catalogue $catalogue,
        private Data $data,
        private Shell $shell,
        private View $view,
        private string $lang,
    ) {
    }

    public static function words(string $lang): array
    {
        return Texte::gruppe($lang, 'kampfgruppen');
    }

    /** Search, type and place. An entry without a place never matches a place. */
    public static function matches(array $row, array $f): bool
    {
        $q = mb_strtolower($f['q'] ?? '');
        if ($q !== '' && !str_contains($row['search'], $q)) {
            return false;
        }
        if (($f['kind'] ?? []) && !in_array($row['kind'], $f['kind'], true)) {
            return false;
        }
        if (($f['region'] ?? []) && !array_intersect($row['regions'], $f['region'])) {
            return false;
        }
        if (($f['area'] ?? []) && !array_intersect($row['areas'], $f['area'])) {
            return false;
        }
        return true;
    }

    /** Name, then the id so equal names keep a stable order. */
    public static function sorted(array $rows, string $dir = 'asc'): array
    {
        usort($rows, static function (array $a, array $b) use ($dir): int {
            $name = Sortierung::name($a['name'], $b['name']);
            if ($name !== 0) {
                return $dir === 'desc' ? -$name : $name;
            }
            return strcmp($a['id'], $b['id']);
        });
        return $rows;
    }

    private function query(array $input, array $rows): array
    {
        $out = ['q' => is_string($input['q'] ?? '') ? mb_substr(trim($input['q'] ?? ''), 0, 200) : ''];
        $erlaubt = ['region' => [], 'area' => [], 'kind' => ['quest', 'deed']];
        foreach ($rows as $row) {
            foreach (['region' => 'regions', 'area' => 'areas'] as $key => $field) {
                foreach ($row[$field] as $wert) {
                    $erlaubt[$key][(string) $wert] = true;
                }
            }
        }
        foreach (['region', 'area'] as $key) {
            $values = $input[$key] ?? [];
            $values = is_array($values) ? $values : [$values];
            $werte = array_map('strval', $values);
            $out[$key] = array_values(array_filter(array_keys($erlaubt[$key]),
                static fn ($v) => in_array((string) $v, $werte, true)));
        }
        $values = $input['kind'] ?? [];
        $values = is_array($values) ? $values : [$values];
        $out['kind'] = array_values(array_intersect($erlaubt['kind'], array_map('strval', $values)));
        return $out;
    }

    private function params(array $f, int $page = 1, string $sort = 'name', string $dir = 'asc'): array
    {
        $params = array_filter($f, static fn ($value) => $value !== '' && $value !== []);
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
        return $this->catalogue->appRoute($lang ?? $this->lang, 'kampfgruppen')
            . ($params ? '?' . http_build_query($params) : '');
    }

    private function context(string $name, string $description, string $canonical,
                             array $alternates, bool $noindex = false): array
    {
        $words = self::words($this->lang);
        $base = $this->catalogue->appRoute($this->lang, 'kampfgruppen');
        return [
            'lang' => $this->lang, 'kind' => 'kampfgruppe', 'w' => $this->shell->words(), 'tw' => $words,
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical,
            'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles('liste'), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu('kampfgruppen'), 'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'symbol_quest' => $this->shell->icon('aufgabe'),
            'symbol_deed' => $this->shell->icon('tat'),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('kampfgruppen')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $base, 'noindex' => $noindex,
        ];
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->kampfgruppenIndex($this->lang);
        $words = self::words($this->lang);
        $labels = $index['labels'] ?? ['area' => [], 'region' => [], 'area_region' => []];
        $rows = $index['rows'] ?? [];
        $filters = $this->query($input, $rows);
        // Only the name is a sortable column; an unknown key is no page.
        $sort = 'name';
        $sort_dir = 'asc';
        $raw_sort = is_string($input['sort'] ?? '') ? trim($input['sort'] ?? '') : '';
        if ($raw_sort === '-name') {
            $sort_dir = 'desc';
        } elseif ($raw_sort !== '' && $raw_sort !== 'name') {
            return null;
        }
        $selected = array_values(array_filter($rows, fn ($row) => self::matches($row, $filters)));
        $selected = self::sorted($selected, $sort_dir);
        $pages = max(1, (int) ceil(count($selected) / self::PAGE_SIZE));
        $page = is_scalar($input['page'] ?? 1) ? filter_var($input['page'] ?? 1, FILTER_VALIDATE_INT) : false;
        if ($page === false || $page < 1 || $page > $pages) {
            return null;
        }

        // Facets count what the other filters leave, the checked value always
        // stays visible. A region keeps a checked area's parent.
        $facets = [];
        foreach (['region', 'area'] as $key) {
            $options = [];
            foreach (array_keys($labels[$key] ?? []) as $value) {
                $candidate = $filters;
                $candidate[$key] = [(string) $value];
                $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
                $checked = in_array((string) $value, $filters[$key], true);
                $holds_checked_area = $key === 'region' && array_reduce(
                    $filters['area'],
                    static fn (bool $found, $area): bool => $found
                        || (string) ($labels['area_region'][(string) $area] ?? '') === (string) $value,
                    false
                );
                if ($count || $checked || $holds_checked_area) {
                    $options[] = ['value' => (string) $value, 'label' => $labels[$key][$value],
                                  'count' => $count, 'checked' => $checked];
                }
            }
            usort($options, static fn ($a, $b) => Sortierung::name($a['label'], $b['label']));
            $facets[$key] = $options;
        }
        $typen = [];
        foreach (['quest' => $words['from_quest'], 'deed' => $words['from_deed']] as $value => $label) {
            $candidate = $filters;
            $candidate['kind'] = [$value];
            $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
            $checked = in_array($value, $filters['kind'], true);
            if ($count || $checked) {
                $typen[] = ['value' => $value, 'label' => $label, 'count' => $count, 'checked' => $checked];
            }
        }
        $facets['kind'] = $typen;

        $area_by_region = [];
        $area_rest = [];
        foreach ($facets['area'] as $option) {
            $region = $labels['area_region'][(string) $option['value']] ?? null;
            if ($region === null || $region === '') {
                $area_rest[] = $option;
            } else {
                $area_by_region[(string) $region][] = $option;
            }
        }

        $page_rows = array_slice($selected, ($page - 1) * self::PAGE_SIZE, self::PAGE_SIZE);
        foreach ($page_rows as &$row) {
            $row['url'] = $this->catalogue->route(
                $this->lang, $row['kind'] === 'quest' ? 'q' : 'd', $row['id']);
            $teile = [$row['kind'] === 'quest' ? $words['from_quest'] : $words['from_deed']];
            $namen = [];
            foreach (array_slice($row['areas'], 0, 1) as $gebiet) {
                $name = $labels['area'][(string) $gebiet] ?? $labels['region'][(string) $gebiet] ?? '';
                if ($name !== '') {
                    $namen[] = $name;
                }
            }
            if ($namen) {
                $teile[] = implode(' · ', $namen);
            }
            $row['meta'] = implode(' · ', $teile);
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
            'area' => 'kampfgruppen',
            'lang' => $this->lang,
            'groups' => [
                ['id' => 'region', 'kind' => 'multi', 'label' => $words['wo'],
                 'options' => $region_options],
                ['id' => 'area', 'kind' => 'multi', 'label' => $words['area'], 'nestedOnly' => true,
                 'options' => array_map($toOption, $area_rest)],
                ['id' => 'kind', 'kind' => 'multi', 'label' => $words['kind'],
                 'options' => array_map($toOption, $facets['kind'])],
            ],
            'sort' => ['standard' => 'name', 'keys' => ['name'],
                       'ersteRichtung' => ['name' => 'asc'], 'options' => []],
            'columns' => [['label' => $words['name'], 'sortierung' => 'name']],
            'pagination' => ['kind' => 'page', 'size' => self::PAGE_SIZE, 'auto' => true],
            'countLabel' => $words['count'],
        ];
        $model_facets = [];
        foreach (['region', 'area', 'kind'] as $id) {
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
                    'kind' => array_values($filters['kind']),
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
        return $this->view->render('kampfgruppen/list.twig', $this->context(
            $page > 1 ? $words['title'] . ' – ' . sprintf($words['page'], $page, $pages) : $words['title'],
            $page > 1 ? $words['intro'] . ' ' . sprintf($words['page'], $page, $pages) . '.' : $words['intro'],
            $this->url($filters, $page, null, $sort, $sort_dir), $alternates,
            $sort_dir === 'desc' || (bool) array_filter($filters, static fn ($v) => $v !== '' && $v !== [])
        ) + [
            'filters' => $filters, 'facets' => $facets, 'rows' => $page_rows,
            'area_by_region' => $area_by_region, 'area_rest' => $area_rest,
            'count' => count($selected), 'page_label' => sprintf($words['page'], $page, $pages),
            'previous_url' => $page > 1 ? $this->url($filters, $page - 1, null, $sort, $sort_dir) : null,
            'next_url' => $page < $pages ? $this->url($filters, $page + 1, null, $sort, $sort_dir) : null,
            'filter_model_json' => FilterModel::json($model),
            'sort_url' => $this->url($filters, 1, null, $sort, $sort_dir === 'asc' ? 'desc' : 'asc'),
            'sort_aria' => $sort_dir === 'asc' ? 'ascending' : 'descending',
            'sort_arrow' => $sort_dir === 'asc' ? '↑' : '↓',
        ]);
    }
}
