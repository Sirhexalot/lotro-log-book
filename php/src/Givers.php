<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/FilterModel.php';
require_once __DIR__ . '/Sortierung.php';

/**
 * Server-rendered quest givers: a small filter index, shards for the details.
 *
 * The index holds one row per giver with the compact quest facts the filters
 * need, so a request reads one file. A filter on level and a filter on a quest
 * fact must be met by the same quest; a place filter is met by any place of
 * the giver.
 */
final class Givers
{
    private const PAGE_SIZE = 30;

    /** Quest facts as bits, in the same order as the generator's index. */
    private const FLAGS = [
        'dy' => 1, 'rp' => 2, 'gr' => 4, 'ix' => 8, 'ls' => 16,
    ];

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
        return Texte::gruppe($lang, 'givers');
    }

    /** Localized label of a giver kind or a quest fact. */
    private static function label(array $words, string $key): string
    {
        return $words['kind_' . $key] ?? $words['tag_' . $key] ?? $key;
    }

    /**
     * Level and quest facts must be met by the SAME quest; a place filter by
     * any place of the giver. Unknown values never count as a match.
     */
    public static function matches(array $row, array $f): bool
    {
        $q = mb_strtolower($f['q'] ?? '');
        if ($q !== '' && !str_contains($row['search'], $q)) {
            return false;
        }
        if (($f['region'] ?? []) && !array_intersect(array_column($row['places'], 0), $f['region'])) {
            return false;
        }
        if (($f['area'] ?? []) && !array_intersect(array_column($row['places'], 1), $f['area'])) {
            return false;
        }
        if (($f['kind'] ?? []) && !in_array($row['kind'], $f['kind'], true)) {
            return false;
        }
        $from = ($f['from'] ?? '') === '' ? null : (int) $f['from'];
        $to = ($f['to'] ?? '') === '' ? null : (int) $f['to'];
        $bits = 0;
        foreach (self::FLAGS as $key => $bit) {
            if (in_array($key, $f['tag'] ?? [], true)) {
                $bits |= $bit;
            }
        }
        if ($from === null && $to === null && $bits === 0) {
            return true;
        }
        foreach ($row['quests'] as [$id, $level, $mask]) {
            if ($from !== null && ($level === 0 || $level < $from)) {
                continue;
            }
            if ($to !== null && ($level === 0 || $level > $to)) {
                continue;
            }
            if (($mask & $bits) === $bits) {
                return true;
            }
        }
        return false;
    }

    /**
     * Name or quest level. A giver without a recorded level sorts last; equal
     * levels fall back to the name. Sorting happens before pagination.
     */
    public static function sorted(array $rows, string $sort, string $dir = 'asc'): array
    {
        usort($rows, static function (array $a, array $b) use ($sort, $dir): int {
            if ($sort === 'stufe') {
                $al = $a['low'];
                $bl = $b['low'];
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

    private function query(array $input, array $labels): array
    {
        $out = ['q' => is_string($input['q'] ?? '') ? mb_substr(trim($input['q'] ?? ''), 0, 200) : ''];
        $known = [
            'region' => array_map('strval', array_keys($labels['region'])),
            'area' => array_map('strval', array_keys($labels['area'])),
            'kind' => array_keys($labels['kind']),
            'tag' => array_keys(self::FLAGS),
        ];
        foreach ($known as $key => $allowed) {
            $values = $input[$key] ?? [];
            $values = is_array($values) ? $values : [$values];
            $values = array_map('strval', $values);
            $out[$key] = array_values(array_filter($allowed, static fn ($v) => in_array((string) $v, $values, true)));
        }
        foreach (['from', 'to'] as $key) {
            $value = $input[$key] ?? '';
            $out[$key] = is_scalar($value) && preg_match('/^\d{1,3}$/', (string) $value)
                ? (string) (int) $value : '';
        }
        // A region id is an integer in the index; keep the query strings equal.
        $out['region'] = array_map('intval', $out['region']);
        $out['area'] = array_map('intval', array_filter($out['area']));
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
        return $this->catalogue->appRoute($lang ?? $this->lang, 'givers')
            . ($params ? '?' . http_build_query($params) : '');
    }

    private function context(string $name, string $description, string $canonical,
                             array $alternates, bool $noindex = false,
                             ?array $seo = null, string $stil = 'seite'): array
    {
        $words = self::words($this->lang);
        $base = $this->catalogue->appRoute($this->lang, 'givers');
        return [
            'lang' => $this->lang, 'kind' => 'giver', 'w' => $this->shell->words(), 'gw' => $words,
            'page_seo' => $seo ?? ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical,
            'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles($stil), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu('giver'), 'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'entity_symbol' => $this->shell->icon('auftraggeber'),
            'entity_filter_url' => $this->catalogue->appRoute($this->lang, 'givers'),
            'entity_filter_label' => ['de' => 'In der gefilterten Übersicht suchen', 'en' => 'Browse the filtered list', 'fr' => 'Parcourir la liste filtrée'][$this->lang],
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('givers')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $base, 'noindex' => $noindex,
        ];
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->giverIndex($this->lang);
        if (!$index) {
            return null;
        }
        $words = self::words($this->lang);
        $labels = $index['labels'];
        $rows = $index['givers'];
        $filters = $this->query($input, $labels);
        $sort = 'name';
        $sort_dir = 'asc';
        $raw_sort = is_string($input['sort'] ?? '') ? trim($input['sort'] ?? '') : '';
        if ($raw_sort !== '') {
            $key = str_starts_with($raw_sort, '-') ? substr($raw_sort, 1) : $raw_sort;
            if (!in_array($key, ['name', 'stufe'], true)) {
                return null;
            }
            $sort = $key;
            $sort_dir = str_starts_with($raw_sort, '-') ? 'desc' : 'asc';
        }
        $selected = array_values(array_filter($rows, fn ($row) => self::matches($row, $filters)));
        $selected = self::sorted($selected, $sort, $sort_dir);
        $pages = max(1, (int) ceil(count($selected) / self::PAGE_SIZE));
        $page = is_scalar($input['page'] ?? 1) ? filter_var($input['page'] ?? 1, FILTER_VALIDATE_INT) : false;
        if ($page === false || $page < 1 || $page > $pages) {
            return null;
        }
        $facets = [];
        foreach (['region', 'area', 'kind', 'tag'] as $key) {
            $options = [];
            $values = match ($key) {
                'region' => array_map('strval', array_keys($labels['region'])),
                'area' => array_map('strval', array_keys($labels['area'])),
                'kind' => array_keys($labels['kind']),
                default => array_keys(self::FLAGS),
            };
            foreach ($values as $value) {
                $candidate = $filters;
                $candidate[$key] = in_array($key, ['region', 'area'], true) ? [(int) $value] : [$value];
                $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
                $checked = in_array($key, ['region', 'area'], true)
                    ? in_array((int) $value, $filters[$key], true)
                    : in_array($value, $filters[$key], true);
                $holds_checked_area = $key === 'region' && array_reduce(
                    $filters['area'],
                    static fn (bool $found, $area): bool => $found
                        || (string) ($labels['area_region'][(string) $area] ?? '') === (string) $value,
                    false
                );
                if ($count || $checked || $holds_checked_area) {
                    $label = $key === 'region' || $key === 'area'
                        ? ($labels[$key][$value] ?? $value) : self::label($words, $value);
                    $options[] = compact('value', 'label', 'count', 'checked');
                }
            }
            usort($options, static fn ($a, $b) => Sortierung::name($a['label'], $b['label']));
            $facets[$key] = $options;
        }
        $page_rows = array_slice($selected, ($page - 1) * self::PAGE_SIZE, self::PAGE_SIZE);
        // Areas are shown under their region, like the item search tree.
        $area_by_region = [];
        $area_rest = [];
        foreach ($facets['area'] as $option) {
            $region = $labels['area_region'][(string) $option['value']] ?? null;
            if ($region === null) {
                $area_rest[] = $option;
            } else {
                $area_by_region[(string) $region][] = $option;
            }
        }
        foreach ($page_rows as &$row) {
            $row['url'] = $this->catalogue->route($this->lang, 'giver', $row['id']);
            $names = [];
            foreach ($row['places'] as $pair) {
                $name = $labels['area'][(string) $pair[1]] ?? $labels['region'][(string) $pair[0]] ?? null;
                if ($name && !in_array($name, $names, true)) {
                    $names[] = $name;
                }
            }
            $row['places_text'] = implode(' · ', array_slice($names, 0, 3))
                . (count($names) > 3 ? ' …' : '');
            $row['kind_text'] = $row['kind'] === 'unknown' ? '' : self::label($words, $row['kind']);
            $parts = $row['kind_text'] !== '' ? [$row['kind_text']] : [];
            if ($row['title']) {
                $parts[] = $row['title'];
            }
            if ($row['places_text'] !== '') {
                $parts[] = $row['places_text'];
            }
            if ($row['low'] !== null) {
                $parts[] = $words['level_short'] . ' ' . $row['low']
                    . ($row['high'] > $row['low'] ? '–' . $row['high'] : '');
            }
            $parts[] = str_replace('%s', (string) $row['count'],
                $row['count'] === 1 ? $words['quests_one'] : $words['quests']);
            $row['meta'] = implode(' · ', $parts);
        }
        unset($row);

        $has_levels = (bool) array_filter($selected, static fn (array $row): bool => $row['low'] !== null);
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
        $columns = [['label' => $words['name'], 'sortierung' => 'name']];
        $sort_keys = ['name'];
        if ($has_levels) {
            $columns[] = ['label' => $words['level_short'], 'sortierung' => 'stufe', 'zahl' => true];
            $sort_keys[] = 'stufe';
        }
        $definition = [
            'area' => 'auftraggeber',
            'lang' => $this->lang,
            'groups' => [
                ['id' => 'region', 'kind' => 'multi', 'label' => $words['wo'],
                 'options' => $region_options],
                ['id' => 'area', 'kind' => 'multi', 'label' => $words['area'], 'nestedOnly' => true,
                 'options' => array_map($toOption, $area_rest)],
                ['id' => 'kind', 'kind' => 'multi', 'label' => $words['kind'],
                 'options' => array_map($toOption, $facets['kind'])],
                ['id' => 'level', 'kind' => 'range', 'label' => $words['level'],
                 'paramMin' => 'from', 'paramMax' => 'to', 'min' => 0, 'max' => 999],
                ['id' => 'tag', 'kind' => 'multi', 'label' => $words['tag'],
                 'options' => array_map($toOption, $facets['tag'])],
            ],
            'sort' => ['standard' => 'name', 'keys' => $sort_keys,
                       'ersteRichtung' => ['name' => 'asc', 'stufe' => 'asc'], 'options' => []],
            'columns' => $columns,
            'pagination' => ['kind' => 'page', 'size' => self::PAGE_SIZE, 'auto' => true],
            'countLabel' => $words['count'],
        ];
        $model_facets = [];
        foreach (['region', 'area', 'kind', 'tag'] as $id) {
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
                    'tag' => array_values($filters['tag']),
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
        return $this->view->render('givers/list.twig', $this->context(
            // Folgeseiten nennen ihre Seite, sonst tragen sie den Text der ersten.
            $page > 1 ? $words['title'] . ' – ' . sprintf($words['page'], $page, $pages) : $words['title'],
            $page > 1 ? $words['intro'] . ' ' . sprintf($words['page'], $page, $pages) . '.' : $words['intro'],
            $this->url($filters, $page, null, $sort, $sort_dir), $alternates,
            $sort_dir === 'desc' || (bool) array_filter($filters, static fn ($v) => $v !== '' && $v !== []),
            null, 'liste'
        ) + [
            'filters' => $filters, 'facets' => $facets, 'givers' => $page_rows,
            'area_by_region' => $area_by_region, 'area_rest' => $area_rest,
            'has_levels' => $has_levels,
            'sort_key' => $sort,
            'sort_dir' => $sort_dir,
            'sort_name_url' => $this->url($filters, 1, null, 'name',
                $sort === 'name' && $sort_dir === 'asc' ? 'desc' : 'asc'),
            'sort_level_url' => $this->url($filters, 1, null, 'stufe',
                $sort === 'stufe' && $sort_dir === 'asc' ? 'desc' : 'asc'),
            'filter_model_json' => FilterModel::json($model),
            'count' => count($selected), 'page_label' => sprintf($words['page'], $page, $pages),
            'previous_url' => $page > 1 ? $this->url($filters, $page - 1, null, $sort, $sort_dir) : null,
            'next_url' => $page < $pages ? $this->url($filters, $page + 1, null, $sort, $sort_dir) : null,
        ]);
    }

    public function detail(string $id): ?string
    {
        $giver = $this->data->page($this->lang, 'giver', $id);
        if (!$giver) {
            return null;
        }
        $words = self::words($this->lang);
        foreach ($giver['places'] as &$place) {
            foreach ($place['chain'] as &$part) {
                // The view model already names a catalogue page where the
                // client's area has one. Its id is a landblock id, not a map
                // id: building a route from it produced 404 addresses. A part
                // without a resolved page stays text.
                unset($part['id']);
            }
            unset($part);
        }
        unset($place);
        $alternates = [];
        foreach (Catalogue::LANGS as $lang) {
            if ($this->data->has($lang, 'giver', $id)) {
                $alternates[] = ['lang' => $lang, 'url' => $this->catalogue->route($lang, 'giver', $id)];
            }
        }
        $context = $this->context(
            $giver['name'], sprintf($words['seo_detail'], $giver['name']),
            $this->catalogue->route($this->lang, 'giver', $id), $alternates, false,
            $giver['seo'] ?? null
        );
        $context['crumbs'] = $this->shell->crumbHtml(array_merge(
            $this->shell->appCrumbs('givers'),
            [['text' => $giver['name'], 'url' => null]]
        ));
        $context['icon'] = $this->shell->icon('auftraggeber');
        $related = (new RelatedLists($this->data, $this->lang, $this->catalogue))->forPage('giver', $giver);
        $context['related_lists'] = $related;
        $context['related_json'] = json_encode($related, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR);
        $context['related_icons_json'] = json_encode(['q' => $this->shell->icon('aufgabe')], JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT);
        return $this->view->render('givers/detail.twig', $context + ['giver' => $giver, 'kind_words' => $words]);
    }
}
