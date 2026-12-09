<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/FilterModel.php';
require_once __DIR__ . '/Sortierung.php';

/**
 * Faction browser: a filter index plus the catalogue pages behind it.
 *
 * A faction has no place of its own, but its reputation sources do. The index
 * therefore carries the set of regions and areas its quests and deeds play in,
 * and the browser filters by those. The detail pages stay catalogue pages
 * (kind "f"); this class only serves the list under /de/fraktion/.
 */
final class Factions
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
        // Eigene Wörter der Liste, aus dem Textkatalog (i18n/<sprache>.json).
        return Texte::gruppe($lang, 'factions');
    }

    /** Search, place and "only with sources". Unknown values never match. */
    public static function matches(array $row, array $f): bool
    {
        $q = mb_strtolower($f['q'] ?? '');
        if ($q !== '' && !str_contains($row['search'], $q)) {
            return false;
        }
        if (($f['region'] ?? []) && !array_intersect($row['regions'], $f['region'])) {
            return false;
        }
        if (($f['area'] ?? []) && !array_intersect($row['areas'], $f['area'])) {
            return false;
        }
        if (!empty($f['mit']) && ($row['quests'] + $row['deeds']) < 1) {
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

    private function query(array $input, array $labels, array $rows): array
    {
        $out = ['q' => is_string($input['q'] ?? '') ? mb_substr(trim($input['q'] ?? ''), 0, 200) : ''];
        foreach (['region', 'area'] as $key) {
            // Values from the rows only: a stale link must not dead-end.
            $erlaubt = [];
            foreach ($rows as $row) {
                foreach ($row[$key === 'region' ? 'regions' : 'areas'] as $wert) {
                    $erlaubt[$wert] = true;
                }
            }
            $allowed = array_map('intval', array_keys($erlaubt));
            $values = $input[$key] ?? [];
            $values = is_array($values) ? $values : [$values];
            $werte = array_map('intval', array_map('strval', $values));
            $out[$key] = array_values(array_filter($allowed, static fn ($v) => in_array($v, $werte, true)));
        }
        $out['mit'] = ($input['mit'] ?? '') === '1' ? '1' : '';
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
        return $this->catalogue->appRoute($lang ?? $this->lang, 'factions')
            . ($params ? '?' . http_build_query($params) : '');
    }

    private function context(string $name, string $description, string $canonical,
                             array $alternates, bool $noindex = false): array
    {
        $words = self::words($this->lang);
        $base = $this->catalogue->appRoute($this->lang, 'factions');
        return [
            'lang' => $this->lang, 'kind' => 'f', 'w' => $this->shell->words(), 'fw' => $words,
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical,
            'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles('liste'), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu('f'), 'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'entity_symbol' => $this->shell->icon('fraktion'),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('factions')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $base, 'noindex' => $noindex,
        ];
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->factionIndex($this->lang);
        if (!$index) {
            return null;
        }
        $words = self::words($this->lang);
        $labels = $index['labels'];
        $rows = $index['factions'];
        $filters = $this->query($input, $labels, $rows);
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

        $facets = [];
        foreach (['region', 'area'] as $key) {
            $options = [];
            foreach (array_keys($labels[$key]) as $value) {
                $candidate = $filters;
                $candidate[$key] = [(int) $value];
                $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
                $checked = in_array((int) $value, $filters[$key], true);
                // A checked area must keep its parent region visible even when
                // the region itself has no hit under the other filters.
                $holds_checked_area = $key === 'region' && array_reduce(
                    $filters['area'],
                    static fn (bool $found, $area): bool => $found
                        || (string) ($labels['area_region'][(string) $area] ?? '') === (string) $value,
                    false
                );
                if ($count || $checked || $holds_checked_area) {
                    $options[] = ['value' => $value, 'label' => $labels[$key][$value],
                                  'count' => $count, 'checked' => $checked];
                }
            }
            usort($options, static fn ($a, $b) => Sortierung::name($a['label'], $b['label']));
            $facets[$key] = $options;
        }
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
            $row['url'] = $this->catalogue->route($this->lang, 'f', $row['id']);
            $namen = [];
            foreach (array_slice($row['areas'], 0, 3) as $gebiet) {
                $name = $labels['area'][(string) $gebiet] ?? $labels['region'][(string) $gebiet] ?? '';
                if ($name !== '' && !in_array($name, $namen, true)) {
                    $namen[] = $name;
                }
            }
            $row['meta'] = implode(' · ', $namen);
        }
        unset($row);

        // The same definition the no-JS form is built from; the browser reads
        // it instead of collecting order and labels from the markup.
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
            'area' => 'fraktion',
            'lang' => $this->lang,
            'groups' => [
                ['id' => 'region', 'kind' => 'multi', 'label' => $words['wo'],
                 'options' => $region_options],
                ['id' => 'area', 'kind' => 'multi', 'label' => $words['area'], 'nestedOnly' => true,
                 'options' => array_map($toOption, $area_rest)],
                ['id' => 'mit', 'kind' => 'boolean', 'label' => $words['mit']],
            ],
            'sort' => ['standard' => 'name', 'keys' => ['name'],
                       'ersteRichtung' => ['name' => 'asc'], 'options' => []],
            'columns' => [['label' => $words['name'], 'sortierung' => 'name']],
            'pagination' => ['kind' => 'page', 'size' => self::PAGE_SIZE, 'auto' => true],
            'countLabel' => $words['count'],
        ];
        $model_facets = [];
        foreach (['region', 'area'] as $id) {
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
                    'mit' => $filters['mit'] === '1',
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
        return $this->view->render('factions/list.twig', $this->context(
            // Folgeseiten nennen ihre Seite, sonst tragen sie den Text der ersten.
            $page > 1 ? $words['title'] . ' – ' . sprintf($words['page'], $page, $pages) : $words['title'],
            $page > 1 ? $words['intro'] . ' ' . sprintf($words['page'], $page, $pages) . '.' : $words['intro'],
            $this->url($filters, $page, null, $sort, $sort_dir), $alternates,
            $sort_dir === 'desc' || (bool) array_filter($filters, static fn ($v) => $v !== '' && $v !== [])
        ) + [
            'filters' => $filters, 'facets' => $facets, 'factions' => $page_rows,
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
