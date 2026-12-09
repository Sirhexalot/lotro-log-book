<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/FilterModel.php';
require_once __DIR__ . '/Sortierung.php';

/**
 * Mount browser under the same segment as the mount pages.
 *
 * The list holds every collectible mount the client knows, including the ones
 * the collection panel hides; those stay out until the visitor asks for them.
 * The detail pages are catalogue pages (kind "mount").
 */
final class Mounts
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
        return Texte::gruppe($lang, 'mounts');
    }

    /** Search, property and the hidden switch. Unknown values never match. */
    public static function matches(array $row, array $f): bool
    {
        $q = mb_strtolower($f['q'] ?? '');
        if ($q !== '' && !str_contains($row['search'], $q)) {
            return false;
        }
        if (($f['art'] ?? []) && !array_intersect(self::arts($row), $f['art'])) {
            return false;
        }
        // A hidden mount is not in the collection panel; it is listed only when
        // the visitor asks for it. The switch combines with a property filter.
        if ($row['hidden'] && !in_array('hidden', $f['anzeige'] ?? [], true)) {
            return false;
        }
        return true;
    }

    /** Property keys a row really has; an empty list stays unselected. */
    private static function arts(array $row): array
    {
        $out = [];
        if ($row['store']) {
            $out[] = 'shop';
        }
        if ($row['collections']) {
            $out[] = 'sammlung';
        }
        return $out;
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

    private function query(array $input): array
    {
        $out = ['q' => is_string($input['q'] ?? '') ? mb_substr(trim($input['q'] ?? ''), 0, 200) : ''];
        $values = $input['art'] ?? [];
        $values = is_array($values) ? $values : [$values];
        $out['art'] = array_values(array_intersect(['shop', 'sammlung'], $values));
        $values = $input['anzeige'] ?? [];
        $values = is_array($values) ? $values : [$values];
        $out['anzeige'] = array_values(array_intersect(['hidden'], $values));
        return $out;
    }

    private function url(array $filters, int $page = 1, ?string $lang = null,
                         string $dir = 'asc'): string
    {
        $params = array_filter($filters, static fn ($value) => $value !== '' && $value !== []);
        if ($page > 1) {
            $params['page'] = $page;
        }
        if ($dir === 'desc') {
            $params['sort'] = '-name';
        }
        return $this->catalogue->appRoute($lang ?? $this->lang, 'mounts')
            . ($params ? '?' . http_build_query($params) : '');
    }

    private function context(string $name, string $description, string $canonical,
                             array $alternates, bool $noindex = false): array
    {
        $words = self::words($this->lang);
        $base = $this->catalogue->appRoute($this->lang, 'mounts');
        return [
            'lang' => $this->lang, 'kind' => 'mount', 'w' => $this->shell->words(), 'tw' => $words,
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical,
            'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles('liste'), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu('mount'), 'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'entity_symbol' => $this->shell->icon('reittier'),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('mounts')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $base, 'noindex' => $noindex,
        ];
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->mountIndex($this->lang);
        if (!$index) {
            return null;
        }
        $words = self::words($this->lang);
        $rows = $index['mounts'];
        $filters = $this->query($input);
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

        $toOption = static fn (array $option): array => [
            'value' => (string) $option['value'],
            'label' => $option['label'],
            'count' => (int) $option['count'],
            'checked' => (bool) $option['checked'],
        ];
        $arten = [];
        foreach (['shop' => $words['store'], 'sammlung' => $words['collection']] as $value => $label) {
            $candidate = $filters;
            $candidate['art'] = [$value];
            $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
            $checked = in_array($value, $filters['art'], true);
            if ($count || $checked) {
                $arten[] = ['value' => $value, 'label' => $label, 'count' => $count, 'checked' => $checked];
            }
        }
        $anzeige = [];
        foreach (['hidden' => $words['hidden']] as $value => $label) {
            $candidate = $filters;
            $candidate['anzeige'] = [$value];
            $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
            $checked = in_array($value, $filters['anzeige'], true);
            if ($count || $checked) {
                $anzeige[] = ['value' => $value, 'label' => $label, 'count' => $count,
                              'checked' => $checked];
            }
        }

        $page_rows = array_slice($selected, ($page - 1) * self::PAGE_SIZE, self::PAGE_SIZE);
        foreach ($page_rows as &$row) {
            $row['url'] = $this->catalogue->route($this->lang, 'mount', $row['id']);
            $teile = [];
            if ($row['alt']) {
                $teile[] = $words['alternative'] . ': ' . implode(' / ', $row['alt']);
            }
            foreach (array_slice($row['collections'], 0, 2) as $name) {
                $teile[] = $name;
            }
            $row['meta'] = implode(' · ', $teile);
        }
        unset($row);

        $definition = [
            'area' => 'reittiere',
            'lang' => $this->lang,
            'groups' => [
                ['id' => 'art', 'kind' => 'multi', 'label' => $words['feature'],
                 'options' => array_map($toOption, $arten)],
                ['id' => 'anzeige', 'kind' => 'multi', 'label' => $words['view'],
                 'options' => array_map($toOption, $anzeige)],
            ],
            'sort' => ['standard' => 'name', 'keys' => ['name'],
                       'ersteRichtung' => ['name' => 'asc'], 'options' => []],
            'columns' => [['label' => $words['name'], 'sortierung' => 'name']],
            'pagination' => ['kind' => 'page', 'size' => self::PAGE_SIZE, 'auto' => true],
            'countLabel' => $words['count'],
        ];
        $model_facets = [];
        foreach (['art', 'anzeige'] as $id) {
            $model_facets[$id] = array_map(
                static fn (array $option): array =>
                    ['value' => (string) $option['value'], 'count' => (int) $option['count']],
                $id === 'art' ? $arten : $anzeige
            );
        }
        $model = FilterModel::response(
            $definition,
            [
                'q' => $filters['q'],
                'filters' => ['art' => $filters['art'], 'anzeige' => $filters['anzeige']],
                'sort' => 'name',
                'sortDir' => $sort_dir,
                'pagination' => ['kind' => 'page', 'page' => $page],
            ],
            $model_facets,
            count($selected),
            ['kind' => 'page', 'page' => $page, 'pages' => $pages, 'hasMore' => $page < $pages],
        );

        $alternates = array_map(
            fn ($lang) => ['lang' => $lang, 'url' => $this->url($filters, 1, $lang, $sort_dir)],
            Catalogue::LANGS);
        return $this->view->render('mounts/list.twig', $this->context(
            $page > 1 ? $words['title'] . ' – ' . sprintf($words['page'], $page, $pages) : $words['title'],
            $page > 1 ? $words['intro'] . ' ' . sprintf($words['page'], $page, $pages) . '.' : $words['intro'],
            $this->url($filters, $page, null, $sort_dir), $alternates,
            (bool) array_filter($filters, static fn ($v) => $v !== '' && $v !== [])
        ) + [
            'filters' => $filters, 'arten' => $arten, 'anzeige' => $anzeige,
            'mounts' => $page_rows, 'count' => count($selected),
            'page_label' => sprintf($words['page'], $page, $pages),
            'previous_url' => $page > 1 ? $this->url($filters, $page - 1, null, $sort_dir) : null,
            'next_url' => $page < $pages ? $this->url($filters, $page + 1, null, $sort_dir) : null,
            'filter_model_json' => FilterModel::json($model),
            'sort_url' => $this->url($filters, 1, null, $sort_dir === 'asc' ? 'desc' : 'asc'),
            'sort_aria' => $sort_dir === 'asc' ? 'ascending' : 'descending',
            'sort_arrow' => $sort_dir === 'asc' ? '↑' : '↓',
        ]);
    }
}
