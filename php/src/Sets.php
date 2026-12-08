<?php

declare(strict_types=1);

namespace Llb;

require_once __DIR__ . '/Sortierung.php';

/** Server-rendered set catalogue: small index for filters, shards for details. */
final class Sets
{
    private const PAGE_SIZE = 30;
    /** Suitability states of `web/eignung.js`, valid in `?eig=` as well. */
    private const EIGNUNG = ['passt', 'achtung', 'aelter', 'ueberholt', 'zu-hoch',
        'falsch', 'unklar'];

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
        return Texte::gruppe($lang, 'sets');
    }

    /**
     * Wörter der Browser-Liste (web/sets-filter.js). Ohne JavaScript bleiben die
     * Wörter in Formular und Seitenzahlen sichtbar.
     */
    public static function klient(string $lang): array
    {
        return Texte::gruppe($lang, 'sets.klient');
    }

    /** Filters must all be witnessed by the SAME available piece. */
    public static function matches(array $set, array $filters): bool
    {
        $q = mb_strtolower($filters['q'] ?? '');
        if ($q !== '' && !str_contains(mb_strtolower($set['name'] . ' ' . implode(' ', array_column($set['members'], 'name'))), $q)) {
            return false;
        }
        $active = !empty($filters['class']) || !empty($filters['category']) || !empty($filters['armour'])
            || ($filters['from'] ?? '') !== '' || ($filters['to'] ?? '') !== '';
        if (!$active) {
            return true;
        }
        foreach ($set['members'] as $member) {
            if (!$member['available']) { continue; }
            if (!empty($filters['class']) && (!$member['class_known']
                || ($member['class'] !== null && !array_intersect($member['classes'] ?? [$member['class']], $filters['class'])))) { continue; }
            if (!empty($filters['category']) && !in_array($member['category'], $filters['category'], true)) { continue; }
            if (!empty($filters['armour']) && !in_array($member['armour'], $filters['armour'], true)) { continue; }
            if (($filters['from'] ?? '') !== '' && ($member['min_level'] === null || $member['min_level'] < (int) $filters['from'])) { continue; }
            if (($filters['to'] ?? '') !== '' && ($member['min_level'] === null || $member['min_level'] > (int) $filters['to'])) { continue; }
            return true;
        }
        return false;
    }

    private function query(array $input, array $labels): array
    {
        $out = ['q' => is_string($input['q'] ?? '') ? mb_substr(trim($input['q'] ?? ''), 0, 200) : ''];
        foreach (['class', 'category', 'armour'] as $key) {
            $values = $input[$key] ?? [];
            $values = is_array($values) ? $values : [$values];
            $out[$key] = array_values(array_filter(array_keys($labels[$key]), static fn ($v) => in_array($v, $values, true)));
        }
        foreach (['from', 'to'] as $key) {
            $v = $input[$key] ?? '';
            $out[$key] = is_scalar($v) && preg_match('/^\d{1,3}$/', (string) $v) ? (string) (int) $v : '';
        }
        // The suitability is judged in the browser (the character stays there).
        // The server knows only the value, and keeps it so that a filtered list
        // stays noindex and names itself in the canonical address.
        $eignung = $input['eig'] ?? '';
        $eignung = is_array($eignung) ? implode(',', array_map('strval', $eignung)) : (string) $eignung;
        $out['eig'] = implode(',', array_values(array_filter(
            array_map('trim', explode(',', $eignung)),
            static fn ($v) => in_array($v, self::EIGNUNG, true))));
        // The values filter is judged in the browser too (its data lives in
        // `sets-<lang>.js`). The server keeps the keys only so that a filtered
        // list stays noindex and names itself in the canonical address.
        $werte = $input['werte'] ?? '';
        $werte = is_array($werte) ? implode(',', array_map('strval', $werte)) : (string) $werte;
        $out['werte'] = implode(',', array_values(array_filter(
            array_map('trim', explode(',', $werte)),
            static fn ($v) => preg_match('/^[A-Z][A-Z0-9_]{1,40}$/', $v) === 1)));
        return $out;
    }

    private function url(array $filters, int $page = 1, ?string $lang = null): string
    {
        $params = array_filter($filters, static fn ($value) => $value !== '' && $value !== []);
        if ($page > 1) { $params['page'] = $page; }
        return $this->catalogue->appRoute($lang ?? $this->lang, 'sets')
            . ($params ? '?' . http_build_query($params) : '');
    }

    private function context(string $name, string $canonical, array $alternates,
                             ?array $seo = null, string $stil = 'seite'): array
    {
        $words = self::words($this->lang);
        $base = $this->catalogue->appRoute($this->lang, 'sets');
        return [
            'lang' => $this->lang, 'kind' => 'set', 'w' => $this->shell->words(),
            'sw' => $words + ['klient' => self::klient($this->lang)],
            'page_seo' => $seo ?? ['title' => $name, 'description' => $words['details_description']],
            'base' => $this->catalogue->base, 'canonical_url' => $canonical,
            'alternates' => $alternates, 'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles($stil), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu('set'), 'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'entity_symbol' => $this->shell->icon('set'),
            'entity_filter_url' => $this->catalogue->appRoute($this->lang, 'sets'),
            'entity_filter_label' => ['de' => 'In der gefilterten Übersicht suchen', 'en' => 'Browse the filtered list', 'fr' => 'Parcourir la liste filtrée'][$this->lang],
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('sets')),
            'languages' => implode(' · ', array_map(static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $base,
        ];
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->setIndex($this->lang);
        if (!$index) { return null; }
        $sets = $index['sets'];
        $labels = $index['labels'];
        $filters = $this->query($input, $labels);
        $selected = array_values(array_filter($sets, static fn ($s) => self::matches($s, $filters)));
        $pages = max(1, (int) ceil(count($selected) / self::PAGE_SIZE));
        $page = is_scalar($input['page'] ?? 1) ? filter_var($input['page'] ?? 1, FILTER_VALIDATE_INT) : false;
        if ($page === false || $page < 1 || $page > $pages) { return null; }
        $facets = [];
        foreach (['class', 'category', 'armour'] as $key) {
            $options = [];
            foreach ($labels[$key] as $value => $label) {
                $candidate = $filters;
                $candidate[$key] = [$value];
                $count = count(array_filter($sets, static fn ($s) => self::matches($s, $candidate)));
                $checked = in_array($value, $filters[$key], true);
                if ($count || $checked) { $options[] = compact('value', 'label', 'count', 'checked'); }
            }
            usort($options, static fn ($a, $b) => Sortierung::name($a['label'], $b['label']));
            $facets[$key] = $options;
        }
        // A translated search term may have fewer hits; never link to a page
        // number that does not exist after changing the language.
        $alternates = array_map(fn ($lang) => ['lang' => $lang, 'url' => $this->url($filters, 1, $lang)], Catalogue::LANGS);
        $rows = array_slice($selected, ($page - 1) * self::PAGE_SIZE, self::PAGE_SIZE);
        foreach ($rows as &$row) {
            $row['url'] = $this->catalogue->route($this->lang, 'set', $row['id']);
            $classes = [];
            $armour = [];
            foreach ($row['members'] as $member) {
                if (!$member['available']) { continue; }
                foreach ($member['classes'] ?? [] as $code) {
                    if (isset($labels['class'][$code])) { $classes[$code] = $labels['class'][$code]; }
                }
                if (isset($labels['armour'][$member['armour'] ?? ''])) {
                    $armour[$member['armour']] = $labels['armour'][$member['armour']];
                }
            }
            $row['meta'] = implode(' · ', array_merge(array_values($classes), array_values($armour)));
        }
        unset($row);
        // Auch die Set-Liste nennt auf Folgeseiten ihre Seite.
        $listWords = self::words($this->lang);
        $listSeo = $page > 1
            ? ['title' => $listWords['title'] . ' – ' . sprintf($listWords['page'], $page, $pages),
               'description' => $listWords['intro'] . ' ' . sprintf($listWords['page'], $page, $pages) . '.']
            : ['title' => $listWords['title'], 'description' => $listWords['intro']];
        return $this->view->render('sets/list.twig', $this->context($listWords['title'], $this->url($filters, $page), $alternates, $listSeo, 'liste') + [
            'filters' => $filters, 'facets' => $facets, 'sets' => $rows, 'count' => count($selected),
            'page_label' => sprintf(self::words($this->lang)['page'], $page, $pages),
            'noindex' => (bool) array_filter($filters, static fn ($v) => $v !== '' && $v !== []),
            'previous_url' => $page > 1 ? $this->url($filters, $page - 1) : null,
            'next_url' => $page < $pages ? $this->url($filters, $page + 1) : null,
        ]);
    }

    public function detail(string $id): ?string
    {
        $set = $this->data->page($this->lang, 'set', $id);
        if (!$set) { return null; }
        $alternates = array_map(fn ($lang) => ['lang' => $lang, 'url' => $this->catalogue->route($lang, 'set', $id)], Catalogue::LANGS);
        $context = $this->context($set['name'], $this->catalogue->route($this->lang, 'set', $id), $alternates,
            $set['seo'] ?? null);
        $context['crumbs'] = $this->shell->crumbHtml(array_merge(
            $this->shell->appCrumbs('sets'),
            [['text' => $set['name'], 'url' => null]]
        ));
        $context['icon'] = $this->shell->icon('set');
        return $this->view->render('sets/detail.twig', $context + ['set' => $set]);
    }
}
