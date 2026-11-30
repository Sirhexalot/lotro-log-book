<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/FilterModel.php';
require_once __DIR__ . '/Sortierung.php';

/**
 * Proven bosses as a flat list.
 *
 * A boss is only listed where a chest marker proves the creature's position
 * (see tools/instanzgegner.py). Bosses therefore have no page of their own:
 * the row names the boss and leads to the instance where it stands.
 */
final class Bosses
{
    private const PAGE_SIZE = 200;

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
        return [
            'de' => [
                'title' => 'Bosse', 'name' => 'Name', 'instance' => 'Instanz',
                'intro' => 'Belegte Bosse aus Instanzen – jeweils mit der Instanz, in der sie stehen.',
                'search' => 'Boss suchen', 'genus' => 'Gattung', 'filter' => 'Filter',
                'apply' => 'Anwenden', 'reset' => 'Zurücksetzen',
                'count' => '%s Bosse', 'count_one' => '1 Boss',
                'empty' => 'Kein passender Boss gefunden.',
                'previous' => 'Zurück', 'next' => 'Weiter', 'page' => 'Seite %s von %s',
            ],
            'en' => [
                'title' => 'Bosses', 'name' => 'Name', 'instance' => 'Instance',
                'intro' => 'Proven bosses from instances – each with the instance they stand in.',
                'search' => 'Search a boss', 'genus' => 'Genus', 'filter' => 'Filters',
                'apply' => 'Apply', 'reset' => 'Reset',
                'count' => '%s bosses', 'count_one' => '1 boss',
                'empty' => 'No matching boss found.',
                'previous' => 'Previous', 'next' => 'Next', 'page' => 'Page %s of %s',
            ],
            'fr' => [
                'title' => 'Boss', 'name' => 'Nom', 'instance' => 'Instance',
                'intro' => 'Boss attestés des instances – avec l’instance où ils se trouvent.',
                'search' => 'Chercher un boss', 'genus' => 'Genre', 'filter' => 'Filtres',
                'apply' => 'Appliquer', 'reset' => 'Réinitialiser',
                'count' => '%s boss', 'count_one' => '1 boss',
                'empty' => 'Aucun boss correspondant.',
                'previous' => 'Précédent', 'next' => 'Suivant', 'page' => 'Page %s sur %s',
            ],
        ][$lang];
    }

    /** Search, genus and instance; every group narrows the same set. */
    public static function matches(array $row, array $f): bool
    {
        $q = $f['q'] ?? '';
        if ($q !== '' && !str_contains($row['search'], $q)) {
            return false;
        }
        if (($f['gattung'] ?? []) && !in_array($row['genus_key'], $f['gattung'], true)) {
            return false;
        }
        if (($f['instanz'] ?? []) && !in_array($row['instance'], $f['instanz'], true)) {
            return false;
        }
        return true;
    }

    /** Name, then instance and id so equal names keep a stable order. */
    public static function sorted(array $rows, string $dir = 'asc'): array
    {
        usort($rows, static function (array $a, array $b) use ($dir): int {
            $name = Sortierung::name($a['name'], $b['name']);
            if ($name !== 0) {
                return $dir === 'desc' ? -$name : $name;
            }
            return strcmp($a['instance'] . $a['id'], $b['instance'] . $b['id']);
        });
        return $rows;
    }

    private function query(array $input, array $rows): array
    {
        $out = [];
        $raw = $input['q'] ?? '';
        $out['q'] = is_string($raw)
            ? mb_strtolower(mb_substr(trim($raw), 0, 200)) : '';
        // Only values that really occur; a stale link must not empty the page.
        foreach (['gattung' => 'genus_key', 'instanz' => 'instance'] as $key => $field) {
            $allowed = array_values(array_unique(array_filter(
                array_column($rows, $field), static fn ($value) => $value !== '' && $value !== null)));
            $values = $input[$key] ?? [];
            $values = is_array($values) ? $values : [$values];
            $values = array_map('strval', array_filter($values, 'is_scalar'));
            $out[$key] = array_values(array_filter($allowed,
                static fn ($value) => in_array((string) $value, $values, true)));
        }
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
        return $this->catalogue->appRoute($lang ?? $this->lang, 'bosses')
            . ($params ? '?' . http_build_query($params) : '');
    }

    private function context(string $name, string $description, string $canonical,
                             array $alternates, bool $noindex = false): array
    {
        $words = self::words($this->lang);
        $base = $this->catalogue->appRoute($this->lang, 'bosses');
        return [
            'lang' => $this->lang, 'kind' => 'boss', 'w' => $this->shell->words(), 'bw' => $words,
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical,
            'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles(), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu('bosses'), 'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('bosses')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $base, 'noindex' => $noindex,
        ];
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->bossIndex($this->lang);
        if (!$index) {
            return null;
        }
        $words = self::words($this->lang);
        $labels = $index['labels'] ?? ['genus' => []];
        $rows = $index['bosses'];
        $filters = $this->query($input, $rows);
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
        foreach (array_keys($labels['genus']) as $code) {
            $candidate = $filters;
            $candidate['gattung'] = [(string) $code];
            $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
            $checked = in_array((string) $code, $filters['gattung'], true);
            if ($count || $checked) {
                $facets['gattung'][] = ['value' => (string) $code,
                                        'label' => $labels['genus'][$code],
                                        'count' => $count, 'checked' => $checked];
            }
        }
        $facets['gattung'] = $facets['gattung'] ?? [];
        usort($facets['gattung'], static fn ($a, $b) => Sortierung::name($a['label'], $b['label']));
        $instances = [];
        foreach ($rows as $row) {
            $instances[$row['instance']] = $row['instance_name'];
        }
        $order = array_keys($instances);
        usort($order, static fn ($a, $b) => Sortierung::name($instances[$a], $instances[$b]));
        $facets['instanz'] = [];
        foreach ($order as $ident) {
            $candidate = $filters;
            $candidate['instanz'] = [$ident];
            $count = count(array_filter($rows, fn ($row) => self::matches($row, $candidate)));
            $checked = in_array($ident, $filters['instanz'], true);
            if ($count || $checked) {
                $facets['instanz'][] = ['value' => $ident, 'label' => $instances[$ident],
                                        'count' => $count, 'checked' => $checked];
            }
        }

        $page_rows = array_slice($selected, ($page - 1) * self::PAGE_SIZE, self::PAGE_SIZE);
        foreach ($page_rows as &$row) {
            // Genus and species repeat for e.g. dwarves ("Zwerg › Zwerg").
            $teile = [$row['genus']];
            if ($row['species'] !== '' && $row['species'] !== $row['genus']) {
                $teile[] = $row['species'];
            }
            $row['meta'] = implode(' › ', array_filter($teile));
        }
        unset($row);

        $toOption = static fn (array $option): array => [
            'value' => (string) $option['value'],
            'label' => $option['label'],
            'count' => (int) $option['count'],
            'checked' => (bool) $option['checked'],
        ];
        $definition = [
            'area' => 'boss',
            'lang' => $this->lang,
            'groups' => [
                ['id' => 'instanz', 'kind' => 'multi', 'label' => $words['instance'],
                 'options' => array_map($toOption, $facets['instanz'])],
                ['id' => 'gattung', 'kind' => 'multi', 'label' => $words['genus'],
                 'options' => array_map($toOption, $facets['gattung'])],
            ],
            'sort' => ['standard' => 'name', 'keys' => ['name'],
                       'ersteRichtung' => ['name' => 'asc'], 'options' => []],
            'columns' => [
                ['label' => $words['name'], 'sortierung' => 'name'],
                ['label' => $words['instance']],
            ],
            'pagination' => ['kind' => 'page', 'size' => self::PAGE_SIZE],
            'countLabel' => $words['count'],
        ];
        $model_facets = [];
        foreach (['instanz', 'gattung'] as $id) {
            $model_facets[$id] = array_map(
                static fn (array $option): array =>
                    ['value' => (string) $option['value'], 'count' => (int) $option['count']],
                $facets[$id]
            );
        }
        $model = FilterModel::response(
            $definition,
            [
                'q' => $filters['q'],
                'filters' => [
                    'instanz' => array_values($filters['instanz']),
                    'gattung' => array_values($filters['gattung']),
                ],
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
        return $this->view->render('bosses/list.twig', $this->context(
            $page > 1 ? $words['title'] . ' – ' . sprintf($words['page'], $page, $pages) : $words['title'],
            $page > 1 ? $words['intro'] . ' ' . sprintf($words['page'], $page, $pages) . '.' : $words['intro'],
            $this->url($filters, $page, null, $sort_dir), $alternates,
            $sort_dir === 'desc' || (bool) array_filter($filters, static fn ($v) => $v !== '' && $v !== [])
        ) + [
            'filters' => $filters, 'facets' => $facets, 'bosses' => $page_rows,
            'q' => $filters['q'],
            'count' => count($selected), 'page_label' => sprintf($words['page'], $page, $pages),
            'previous_url' => $page > 1 ? $this->url($filters, $page - 1, null, $sort_dir) : null,
            'next_url' => $page < $pages ? $this->url($filters, $page + 1, null, $sort_dir) : null,
            'filter_model_json' => FilterModel::json($model),
            'sort_url' => $this->url($filters, 1, null, $sort_dir === 'asc' ? 'desc' : 'asc'),
            'sort_aria' => $sort_dir === 'asc' ? 'ascending' : 'descending',
            'sort_arrow' => $sort_dir === 'asc' ? '↑' : '↓',
        ]);
    }
}
