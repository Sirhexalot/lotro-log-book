<?php

declare(strict_types=1);

namespace Llb;

/**
 * The shared page chrome: head, family menu, breadcrumbs, footer.
 *
 * The markup is the one `build_katalogseiten.Renderer.write()` produces, so a
 * migrated page and its static predecessor stay indistinguishable.
 */
final class Shell
{
    private array $words;

    public function __construct(
        private Catalogue $catalogue,
        private Data $data,
        private string $webRoot,
        private string $lang,
    ) {
        $this->words = $catalogue->words($lang);
    }

    public function webRoot(): string
    {
        return $this->webRoot;
    }

    public function words(): array
    {
        return $this->words;
    }

    /** Tracking snippets, taken from the built index page, never from a visitor. */
    public function tracking(): string
    {
        // A release carries the snippets alone; the old start page stays the
        // fallback for a local checkout.
        $file = $this->webRoot . '/tracking.html';
        if (!is_file($file)) {
            $file = $this->webRoot . '/index.html';
        }
        $html = is_file($file) ? (string) file_get_contents($file) : '';
        preg_match_all('/<script\b[^>]*>.*?<\/script>/s', $html, $matches);
        $keep = [];
        foreach ($matches[0] as $script) {
            if (str_contains($script, 'gtm.start') || str_contains($script, 'data-goatcounter=')) {
                $keep[] = $script;
            }
        }
        return implode("\n", $keep);
    }

    private function assetTag(string $asset): string
    {
        $file = $this->webRoot . '/' . $asset;
        $digest = is_file($file) ? substr(hash_file('sha256', $file), 0, 10) : '0';
        return '<link rel="stylesheet" href="/' . $asset . '?v=' . $digest . '">';
    }

    private function scriptTag(string $asset): string
    {
        $file = $this->webRoot . '/' . $asset;
        $digest = is_file($file) ? substr(hash_file('sha256', $file), 0, 10) : '0';
        return '<script src="/' . $asset . '?v=' . $digest . '" defer></script>';
    }

    /**
     * Stylesheets of the catalogue shell.
     *
     * `liste` is the result browser (vendor, quest giver, landmark, faction,
     * instance, boss, barter, resource, set, title and the catalogue lists).
     * It is fully server-rendered and cannot show a surface, a facts grid, a
     * note, a button, a map, a place picker, tabs or the finder form, so those
     * nine files stay off it: about 7 KB gzip per list visit. Everything else
     * (detail pages, map app) keeps the full set.
     */
    public function styles(string $profil = 'seite'): string
    {
        $dateien = [
            'gemeinsam.css', 'katalog.css', 'flaeche.css', 'fakten.css',
            'kachel.css', 'hinweis.css', 'knopf.css', 'karte.css', 'ort.css',
            'reiter.css', 'sets.css', 'setkarte.css', 'gegenstaende.css',
            'filter-ui.css', 'tabelle.css', 'aufgabenfinder.css',
            'auftraggeber.css', 'haendler.css', 'instanzen.css',
            'vorkommen.css', 'theme-light.css',
        ];
        if ($profil === 'liste') {
            $dateien = array_values(array_diff($dateien, [
                'flaeche.css', 'fakten.css', 'hinweis.css', 'knopf.css',
                'karte.css', 'ort.css', 'reiter.css', 'aufgabenfinder.css',
                'instanzen.css',
            ]));
        }
        return implode('', array_map(fn (string $datei): string => $this->assetTag($datei), $dateien));
    }

    public function scripts(): string
    {
        return implode("\n", [$this->scriptTag('theme.js'), $this->scriptTag('sprachwahl.js'), $this->scriptTag('familienmenue.js'),
            $this->scriptTag('adler-link.js'),
            $this->scriptTag('speicher.js'), $this->scriptTag('status.js'),
            $this->scriptTag('ersetzt-' . $this->lang . '.js'),
            $this->scriptTag('filtergedaechtnis.js'), $this->scriptTag('katalog.js'),
            $this->scriptTag('filterzustand.js'), $this->scriptTag('filteradapter.js'),
              $this->scriptTag('filter-texte.js'), $this->scriptTag('filter-ui.js'),
              $this->scriptTag('filter-server.js'),
              $this->scriptTag('zutaten.js'), $this->scriptTag('sets.js'),
              $this->scriptTag('symbole.js'),
              $this->scriptTag('klassen-proficiency.js'),
              $this->scriptTag('eignung.js'),
              $this->scriptTag('treffer-zeile.js'),
              $this->scriptTag('treffer-tabelle.js'),
              $this->scriptTag('treffer-fortschritt.js'),
             $this->scriptTag('auftraggeber.js'), $this->scriptTag('listen/aufgaben.js'), $this->scriptTag('aufgaben-filter.js'),
              $this->scriptTag('listen/aufgabenfinder.js'),
              $this->scriptTag('karten-aufgabenfilter.js'),
              $this->scriptTag('listen/gegenstaende.js'),
              $this->scriptTag('gegenstaende-filter.js'),
              $this->scriptTag('item-detail.js'), $this->scriptTag('item-task-filter.js'),
              $this->scriptTag('katalogseiten.js'),
              $this->scriptTag('ort.js')]);
    }

    /** Stamp for every app script and stylesheet, so a change reaches browsers. */
    public function assetStand(): string
    {
        $teile = [];
        foreach (['*.js', '*.css', 'listen/*.js'] as $muster) {
            foreach (glob($this->webRoot . '/' . $muster) ?: [] as $datei) {
                $teile[] = str_replace($this->webRoot . '/', '', $datei) . ':' . filemtime($datei);
            }
        }
        sort($teile);
        return substr(md5(implode('|', $teile)), 0, 10);
    }

    /** The start page of the language; the old `/start.html` is a 301 to it. */
    public function startPage(): string
    {
        return $this->catalogue->appRoute($this->lang, 'start');
    }

    /** Canonical address of an application page in this language. */
    public function appRoute(string $page): string
    {
        return $this->catalogue->appRoute($this->lang, $page);
    }

    /**
     * The four families with their tabs. A family is a group, not a page: the
     * button opens the list, every destination inside it is an explicit link.
     * `menue.js` builds the same structure for the application pages.
     */
    public function menuData(): array
    {
        $w = $this->words;
        $lang = $this->lang;
        $app = fn (string $page): string => $this->catalogue->appRoute($lang, $page);
        return [
            ['key' => 'aufgaben', 'text' => $w['familie_aufgaben'], 'tabs' => [
                ['q', $app('karte'), Texte::get($lang, 'app.menue_aufgaben_karte'), Texte::get($lang, 'app.d_aufgaben_karte')],
                ['d', $app('taten'), Texte::get($lang, 'app.menue_taten_karte'), Texte::get($lang, 'app.d_taten_karte')],
                ['finden', $app('finden'), Texte::get($lang, 'app.menue_finden'), Texte::get($lang, 'app.d_finden')],
                ['kampfgruppen', $app('kampfgruppen'), Texte::get($lang, 'app.menue_kampfgruppen'), Texte::get($lang, 'app.d_kampfgruppen')],
                ['instances', $app('instances'), Texte::get($lang, 'app.menue_instanzen'), Texte::get($lang, 'app.d_instanzen')],
                ['bosses', $app('bosses'), Texte::get($lang, 'app.menue_bosse'), Texte::get($lang, 'app.d_bosse')],
            ]],
            ['key' => 'welt', 'text' => $w['familie_welt'], 'tabs' => [
                ['reise', $app('reise'), Texte::get($lang, 'app.menue_reise'), Texte::get($lang, 'app.d_reise')],
                ['adler-info', $app('adler'), Texte::get($lang, 'app.adler_menue_info'), Texte::get($lang, 'app.adler_menue_info_beschreibung')],
                ['giver', $app('givers'), Givers::words($lang)['title'], Texte::get($lang, 'app.d_auftraggeber')],
                ['l', $this->catalogue->route($lang, 'l'), Texte::get($lang, 'app.menue_landmarken'), Texte::get($lang, 'app.d_landmarken')],
                ['housing', $app('housing'), Texte::get($lang, 'app.menue_haeuser'), Texte::get($lang, 'app.d_haeuser')],
                ['f', $this->catalogue->route($lang, 'f'), Texte::get($lang, 'app.menue_fraktionen'), Texte::get($lang, 'app.d_fraktionen')],
                ['klassen', $app('klassen'), Texte::get($lang, 'menu.klassen_titel'), Texte::get($lang, 'menu.klassen_text')],
            ]],
            ['key' => 'gegenstaende', 'text' => $w['familie_gegenstaende'], 'tabs' => [
                ['i', $app('gegenstandssuche'), Texte::get($lang, 'app.menue_gegenstandssuche'), Texte::get($lang, 'app.d_gegenstand')],
                ['vendor', $app('vendors'), Vendors::words($lang)['title'], Texte::get($lang, 'app.d_haendler')],
                ['barter', $app('barter'), Barter::words($lang)['title'],
                 Texte::get($lang, 'menu.barter_text')],
                ['vorkommen', $app('vorkommen'), Vorkommen::words($lang)['title'],
                 Texte::get($lang, 'menu.vorkommen_text')],
                ['set', $app('sets'), Sets::words($lang)['title'], Sets::words($lang)['intro']],
                ['craft', $app('handwerk'), Texte::get($lang, 'app.menue_handwerk'), Texte::get($lang, 'app.d_handwerk')],
            ]],
            ['key' => 'belohnungen', 'text' => $w['familie_belohnungen'], 'tabs' => [
                ['belohnungen', $app('belohnungen'), Texte::get($lang, 'app.menue_alle_belohnungen'), Texte::get($lang, 'app.d_alle_belohnungen')],
                ['title', $this->catalogue->route($lang, 'title'), Texte::get($lang, 'app.menue_titel'), Texte::get($lang, 'app.d_titel')],
                ['virtue', $this->catalogue->route($lang, 'virtue'), Texte::get($lang, 'app.menue_tugenden'), Texte::get($lang, 'app.d_tugend')],
                ['mount', $this->catalogue->route($lang, 'mount'), Texte::get($lang, 'app.menue_reittiere'), Texte::get($lang, 'app.d_reittiere')],
                ['hobby', $this->catalogue->route($lang, 'hobby'), Texte::get($lang, 'app.menue_hobbys'), Texte::get($lang, 'app.d_hobbys')],
                ['ruf', $app('ruf'), Texte::get($lang, 'app.menue_ruf'), Texte::get($lang, 'app.d_ruf')],
            ]],
            ['key' => 'charakter', 'text' => $w['familie_charakter'], 'tabs' => [
                ['adventures', $app('adventures'), Texte::get($lang, 'app.menue_abenteuer'), Texte::get($lang, 'app.d_abenteuer')],
                ['spielstand', $app('spielstand'), Texte::get($lang, 'app.menue_fortschritt'), Texte::get($lang, 'app.d_fortschritt')],
                ['import', $app('spielstand') . '#ablage', Texte::get($lang, 'app.menue_spielstand'), Texte::get($lang, 'app.d_import')],
            ]],
        ];
    }

    /** Family that owns a page, for the breadcrumb and the menu mark. */
    public function familyOf(string $kind): ?string
    {
        return match ($kind) {
            'set' => 'gegenstaende',
            'mount' => 'belohnungen',
            'finden', 'finden-taten', 'kampfgruppen', 'instances', 'bosses' => 'aufgaben',
            'klassen' => 'welt',
            'adler' => 'welt',
            'ratgeber', 'spielstand', 'adventures' => 'charakter',
            'giver' => 'welt', 'l' => 'welt', 'f' => 'welt', 'housing' => 'welt',
            'vendor' => 'gegenstaende', 'barter' => 'gegenstaende', 'barterware' => 'gegenstaende', 'vorkommen' => 'gegenstaende',
            'belohnungen', 'title', 'virtue', 'ruf' => 'belohnungen',
            default => $this->catalogue->famille()[$kind] ?? null,
        };
    }

    /** The four families with their flyout, exactly as menue.js builds it. */
    public function menu(string $kind): string
    {
        // The generator only marks a family that is really mapped to the type;
        // 'craft' has none, so no family button is current there.
        $current = $this->familyOf($kind);
        $out = '';
        foreach ($this->menuData() as $family) {
            $key = $family['key'];
            $flyout = '';
            foreach ($family['tabs'] as $tab) {
                [$tabKind, $href, $title, $description, $target] = array_pad($tab, 5, null);
                // Both finder addresses share one menu entry.
                $tabAktiv = $tabKind === $kind || ($tabKind === 'finden' && $kind === 'finden-taten');
                $flyout .= '<a href="' . esc($href) . '"'
                    . ($target ? ' target="' . esc($target) . '" rel="noopener"' : '')
                    . ($tabAktiv ? ' aria-current="page"' : '')
                    . '><strong>' . esc($title) . '</strong><span>' . esc($description) . '</span></a>';
            }
            $out .= '<span class="familie-feld' . ($current === $key ? ' aktiv' : '') . '">'
                . '<button type="button" class="familie-knopf" aria-expanded="false"'
                . ' aria-controls="familie-' . esc($key) . '"'
                . ($current === $key ? ' aria-current="true"' : '') . '>'
                . esc($family['text']) . '<span class="familie-pfeil" aria-hidden="true">▾</span></button>'
                . '<span class="familie-flieger" id="familie-' . esc($key) . '">' . $flyout . '</span></span>';
        }
        if (Feature::kiSeiten()) {
            $chatPath = $this->catalogue->appRoute($this->lang, 'chat');
            $chatText = ['de' => 'Mit KI nutzen', 'en' => 'Use with AI', 'fr' => 'Utiliser avec l’IA'][$this->lang];
            $out .= '<a class="chat-nav-link" href="' . esc($chatPath) . '"'
                . ($kind === 'chat' ? ' aria-current="page"' : '') . '>' . esc($chatText) . '</a>';
        }
        return $out;
    }

    public function familyTarget(string $family): string
    {
        return match ($family) {
            'gegenstaende' => $this->catalogue->appRoute($this->lang, 'gegenstandssuche'),
            'erfolge' => $this->catalogue->appRoute($this->lang, 'belohnungen'),
            'charakter' => $this->catalogue->appRoute($this->lang, 'spielstand'),
            default => $this->catalogue->appRoute($this->lang, 'karte'),
        };
    }

    /** Family → type → place → entry. */
    public function crumbs(string $kind, ?array $page = null): array
    {
        $w = $this->words;
        $lang = $this->lang;
        $family = $this->familyOf($kind) ?? 'welt';
        $parts = [
            ['text' => $w['home'], 'url' => $this->startPage()],
            // A family is a group without its own page, so it stays plain text.
            ['text' => $w['familie_' . $family], 'url' => null],
        ];
        if ($kind === 'i') {
            // The type line above the title is gone, so the path names the type.
            // The way back to the search stays as the page's own filter link.
            $parts[] = ['text' => Texte::get($lang, 'word.ilabel'), 'url' => null];
        } elseif ($kind !== 'catalog' && $w[$kind . 'list'] !== $w['familie_' . $family]) {
            $parts[] = ['text' => $w[$kind . 'list'],
                        'url' => $this->catalogue->route($this->lang, $kind)];
        }
        foreach ($page['crumb_maps'] ?? [] as $map) {
            $parts[] = ['text' => $map['text'], 'url' => $map['url']];
        }
        if (!empty($page['crumb_profession'])) {
            $parts[] = $page['crumb_profession'];
        }
        if (!empty($page['parent']['text'])) {
            $parts[] = ['text' => $page['parent']['text'], 'url' => $page['parent']['url'] ?? null];
        }
        // The open entity ends the path and is never a link to itself.
        if (!empty($page['name'])) {
            $parts[] = ['text' => $page['name'], 'url' => null];
        }
        return $parts;
    }

    /** Start › family › page, with the open page as plain text. */
    public function crumbHtml(array $crumbs): string
    {
        $parts = [];
        foreach ($crumbs as $crumb) {
            $parts[] = $crumb['url'] === null
                ? esc($crumb['text'])
                : link_tag($crumb['url'], $crumb['text']);
        }
        return implode(' › ', $parts);
    }

    /**
     * Breadcrumb of an application page. The last part is the open page and
     * therefore plain text; the family above it is a group, not a link.
     */
    public function appCrumbs(string $page): array
    {
        $w = $this->words;
        $lang = $this->lang;
        if ($page === 'feedback') {
            return [
                ['text' => $w['home'], 'url' => $this->startPage()],
                ['text' => ['de' => 'Feedback', 'en' => 'Feedback', 'fr' => 'Retour'][$lang], 'url' => null],
            ];
        }
        if (in_array($page, ['finden', 'finden-taten'], true)) {
            // Der Seitenname nennt die Familie bereits: keine doppelte Krumbe.
            return [
                ['text' => $w['home'], 'url' => $this->startPage()],
                ['text' => Texte::get($lang, 'app.menue_finden'), 'url' => null],
            ];
        }
        $zuordnung = [
            'karte' => ['aufgaben', Texte::get($lang, 'app.menue_aufgaben_karte')],
            'finden', 'finden-taten' => ['aufgaben', Texte::get($lang, 'app.menue_finden')],
            'taten' => ['aufgaben', Texte::get($lang, 'app.menue_taten_karte')],
            'kampfgruppen' => ['aufgaben', Texte::get($lang, 'app.menue_kampfgruppen')],
            'instances' => ['aufgaben', Texte::get($lang, 'app.menue_instanzen')],
            'bosses' => ['aufgaben', Texte::get($lang, 'app.menue_bosse')],
             'reise' => ['welt', Texte::get($lang, 'app.menue_reise')],
             'adler' => ['welt', Texte::get($lang, 'app.adler_menue_info')],
             'givers' => ['welt', Givers::words($lang)['title']],
            'landmarks' => ['welt', Texte::get($lang, 'app.menue_landmarken')],
            'housing' => ['welt', Texte::get($lang, 'housing.title')],
            'factions' => ['welt', Factions::words($lang)['title']],
            'klassen' => ['welt', Texte::get($lang, 'menu.klassen_titel')],
             'vendors' => ['gegenstaende', Vendors::words($lang)['title']],
             'barter' => ['gegenstaende', Barter::words($lang)['title']],
             'vorkommen' => ['gegenstaende', Vorkommen::words($lang)['title']],
            'gegenstandssuche' => ['gegenstaende', Texte::get($lang, 'app.menue_gegenstandssuche')],
            'sets' => ['gegenstaende', Sets::words($lang)['title']],
            'handwerk' => ['gegenstaende', Texte::get($lang, 'app.menue_handwerk')],
            'belohnungen' => ['belohnungen', Texte::get($lang, 'app.menue_alle_belohnungen')],
            'titles' => ['belohnungen', Titles::words($lang)['title']],
            'mounts' => ['belohnungen', Mounts::words($lang)['title']],
            'hobbys' => ['belohnungen', Texte::get($lang, 'hobbys.title')],
            'ruf' => ['belohnungen', Texte::get($lang, 'app.menue_ruf')],
            'adventures' => ['charakter', Texte::get($lang, 'app.menue_abenteuer')],
            'ratgeber' => ['charakter', Texte::get($lang, 'app.menue_ratgeber')],
            'spielstand' => ['charakter', Texte::get($lang, 'app.menue_fortschritt')],
            'companion' => ['charakter', null],
            'plugin' => ['charakter', null],
        ];
        if ($page === 'start') {
            return [];
        }
        if (in_array($page, ['bausteine', 'bausteine-tailwind'], true)) {
            return [['text' => $w['home'], 'url' => $this->startPage()]];
        }
        // Titles that have no menu word come from the page's own SEO entry.
        $datei = ['karte' => 'index.html', 'taten' => 'index.html',
                  'gegenstandssuche' => 'gegenstaende.html'][$page] ?? $page . '.html';
        $seo = $this->catalogue->appSeo($datei, $this->lang) ?? [];
        $teile = [['text' => $w['home'], 'url' => $this->startPage()]];
        if ($page === 'suche') {
            $teile[] = ['text' => $seo['title'] ?? '', 'url' => null];
            return $teile;
        }
        if (!isset($zuordnung[$page])) {
            return $teile;
        }
        [$family, $titel] = $zuordnung[$page];
        $teile[] = ['text' => $w['familie_' . $family], 'url' => null];
        $teile[] = ['text' => $titel ?? ($seo['title'] ?? ''), 'url' => null];
        return $teile;
    }

    /** Language switch: only languages that really have this entity. */
    public function languages(string $kind, ?string $identifier = null, int $page = 1): array
    {
        $out = [];
        foreach (Catalogue::LANGS as $other) {
            if ($identifier !== null && !$this->data->has($other, $kind, $identifier)) {
                continue;
            }
            $out[] = [
                'lang' => $other,
                'label' => strtoupper($other),
                'url' => $identifier === null
                    ? $this->catalogue->pageRoute($other, $kind, $page)
                    : $this->catalogue->route($other, $kind, $identifier),
            ];
        }
        return $out;
    }

    /** hreflang entries for the head, in the same order as the generator. */
    public function alternates(string $kind, ?string $identifier = null, int $page = 1): array
    {
        return array_map(static fn (array $entry): array => [
            'lang' => $entry['lang'], 'url' => $entry['url'],
        ], $this->languages($kind, $identifier, $page));
    }

    public function entitySymbol(?string $art): string
    {
        $path = $art !== null ? ($this->catalogue->symbols()[$art] ?? null) : null;
        if (!$path && $art === 'haendler') {
            $path = '<path d="M3 10h18"/><path d="m5 10 1-6h12l1 6"/>'
                . '<path d="M4 10v10h16V10"/><path d="M9 20v-6h6v6"/>';
        }
        if (!$path) {
            return '';
        }
        return '<svg class="symbol" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            . 'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            . $path . '</svg>';
    }

    public function icon(string $icon): string
    {
        return $this->entitySymbol($icon);
    }

    public function gameItemIcon(int|string|null $id): string
    {
        if ($id === null || !ctype_digit((string) $id)) {
            return '';
        }
        $path = '/bild/items/' . $id . '.webp';
        if (!is_file($this->webRoot . $path)) {
            return '';
        }
        return '<img class="symbol" src="' . $path . '" alt="" width="38" height="38" decoding="async">';
    }
}
