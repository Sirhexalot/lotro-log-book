<?php

declare(strict_types=1);

namespace Llb;

/**
 * Assembles one catalogue page: shell variables plus the entity body.
 *
 * Entity bodies live in their own Twig template, so a wording or layout change
 * touches one file instead of every generated page.
 */
final class Page
{
    private array $w;

    public function __construct(
        private Catalogue $catalogue,
        private Data $data,
        private Shell $shell,
        private View $view,
        private string $lang,
    ) {
        $this->w = $shell->words();
    }

    public function render(string $kind, string $identifier): ?string
    {
        if ($kind === 'instance') {
            return (new Instances($this->catalogue, $this->data, $this->shell, $this->view, $this->lang))
                ->detail($identifier);
        }
        if ($kind === 'set') {
            return (new Sets($this->catalogue, $this->data, $this->shell, $this->view, $this->lang))->detail($identifier);
        }
        if ($kind === 'giver') {
            return (new Givers($this->catalogue, $this->data, $this->shell, $this->view, $this->lang))->detail($identifier);
        }
        if ($kind === 'vendor') {
            return (new Vendors($this->catalogue, $this->data, $this->shell, $this->view, $this->lang))->detail($identifier);
        }
        if ($kind === 'barter') {
            return (new Barter($this->catalogue, $this->data, $this->shell, $this->view, $this->lang))->detail($identifier);
        }
        if ($kind === 'barterware') {
            return (new Barter($this->catalogue, $this->data, $this->shell, $this->view, $this->lang))->ware($identifier);
        }
        if ($kind === 'vorkommen') {
            return (new Vorkommen($this->catalogue, $this->data, $this->shell, $this->view, $this->lang))->detail($identifier);
        }
        $page = $this->data->page($this->lang, $kind, $identifier);
        if ($page === null) {
            return null;
        }
        // Old generated quest records lost the number before a chapter separator.
        if ($kind === 'q' && isset($page['name'])) {
            $page['name'] = preg_replace('/^\.\s+/u', '', $page['name']);
        }
        $template = 'entity/' . self::templateFor($kind) . '.twig';
        $maps = $page['crumb_maps'] ?? $this->crumbMaps($page, $identifier);
        // Only the pages that render the relation list component carry it. A
        // title or landmark page names its quests and deeds itself, so shipping
        // the IDs would load the relation scripts for nothing.
        $related = in_array($kind, ['q', 'd', 'i', 'area', 'region'], true)
            ? (new RelatedLists($this->data, $this->lang, $this->catalogue))->forPage($kind, $page)
            : [];

        $context = [
            'lang' => $this->lang,
            'kind' => $kind,
            'w' => $this->w,
            'page' => $page,
            'page_seo' => $page['seo'],
            'base' => $this->catalogue->base,
            'canonical_url' => $this->catalogue->route($this->lang, $kind, $identifier),
            'alternates' => $this->shell->alternates($kind, $identifier),
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => Texte::get($this->lang, 'meta.og_bild'),
            'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles(),
            'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu($kind),
            'start_page' => $this->shell->startPage(),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => $this->katalogTexte(),
            'crumbs' => $this->crumbsHtml($kind, $page, $maps),
            'languages' => $this->languagesHtml($kind, $identifier),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->w['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->w['privacy']),
            'icon' => $this->shell->icon($page['icon'] ?? '') ?: $this->shell->icon(match ($kind) {
                'q' => 'aufgabe', 'd' => 'tat', 'i' => 'gegenstand', 'recipe' => 'rezept',
                'title' => 'titel', 'virtue' => 'tugend', 'area' => 'gebiet', 'region' => 'region',
                'p' => 'beruf', 'f' => 'fraktion', 'l' => 'landmarke',
                'mount' => 'reittier', 'hobby' => 'hobby', default => '',
            }),
            'entity_id' => $identifier,
            'entity_filter_url' => $this->entityFilterUrl($kind),
            'entity_filter_label' => $this->entityFilterLabel($kind),
            'related_direct_list_max' => FilterRegeln::MAX_DIREKTLISTE,
            // The "Wo" list names its two actions exactly like the vendor page.
            'gw' => Vendors::words($this->lang),
            'related_lists' => $related,
            'related_icons_json' => json_encode(['q' => $this->shell->icon('aufgabe'), 'd' => $this->shell->icon('tat')], JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT),
            'related_json' => json_encode($related, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR),
            // Only the related IDs travel to the browser; the rows come from
            // the list shards of their own type, never as a full catalogue.
            'symbol_gross' => $this->shell->gameItemIcon($page['symbol'] ?? null),
        ];

        return $this->view->render($template, $context);
    }

    public function renderFragment(string $fragment, string $identifier): ?string
    {
        if ($fragment !== 'set-karten') {
            return null;
        }
        $set = $this->data->page($this->lang, 'set', $identifier);
        if ($set === null) {
            return null;
        }
        return $this->view->render('sets/karten.twig', [
            'set' => $set, 'sw' => Sets::words($this->lang),
        ]);
    }

    /**
     * An overview page: same shell, list body from `entity/list.twig`.
     *
     * The model already carries its canonical address and its per-language
     * alternates, because item sub-indexes have paths no rule can derive.
     */
    public function renderList(string $key): ?string
    {
        $page = $this->data->listPage($key);
        if ($page === null) {
            return null;
        }
        // Every overview model carries the same keys, so the template can
        // stay free of `is defined` checks under strict_variables.
        $page += ['intro' => '', 'entries' => [], 'sections' => [], 'links' => [],
                  'nav' => null, 'search_hint' => null, 'foot_link' => null, 'symbol' => null];
        $kind = $page['kind'];
        $context = [
            'lang' => $this->lang,
            'kind' => $kind,
            'w' => $this->w,
            'page' => $page,
            'page_seo' => $page['seo'],
            'base' => $this->catalogue->base,
            'canonical_url' => $page['canonical'],
            'alternates' => array_map(
                static fn (string $other, string $url): array => ['lang' => $other, 'url' => $url],
                array_keys($page['alternates']),
                $page['alternates']
            ),
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => Texte::get($this->lang, 'meta.og_bild'),
            'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles('liste'),
            'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu($kind),
            'start_page' => $this->shell->startPage(),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => $this->katalogTexte(),
            'crumbs' => $this->listCrumbs($kind),
            'index_filter' => $kind === 'd' && (int) $page['page'] === 1,
            'index_symbol' => json_encode(['d' => $this->shell->icon('tat')],
                JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT),
            'languages' => $this->listLanguages($page),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->w['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->w['privacy']),
            'icon' => $this->shell->icon($page['symbol'] ?? ''),
            'symbol_gross' => '',
        ];
        return $this->view->render('entity/list.twig', $context);
    }

    /**
     * An application page: shared shell from `app/layout.twig`, the page's own
     * main markup and script list from its template.
     */
    public function renderApp(string $lang, string $page): ?string
    {
        if ($page === 'chat' && !Feature::kiSeiten()) {
            return null;
        }
        $istBausteine = in_array($page, ['bausteine', 'bausteine-tailwind'], true);
        if ($istBausteine && !Feature::bausteine()) {
            return null;
        }
        $bausteinePfad = $page === 'bausteine-tailwind' ? '/bausteine/tailwind/' : '/bausteine/';
        if ($page === 'sets') {
            return (new Sets($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'givers') {
            return (new Givers($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'vendors') {
            return (new Vendors($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'barter') {
            return (new Barter($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'vorkommen') {
            return (new Vorkommen($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'landmarks') {
            return (new Landmarks($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'factions') {
            return (new Factions($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'titles') {
            return (new Titles($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'kampfgruppen') {
            return (new Kampfgruppen($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'mounts') {
            return (new Mounts($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'instances') {
            return (new Instances($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'hobbys') {
            return (new Hobbys($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'bosses') {
            return (new Bosses($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'housing') {
            return (new Housing($this->catalogue, $this->data, $this->shell, $this->view, $lang))->listing($_GET);
        }
        if ($page === 'adventures') {
            return (new Adventures($this->catalogue, $this->data, $this->shell, $this->view, $lang))->page();
        }
        // The deeds view is the map with another mode; the crafting browser
        // shares its template with nothing else.
        $template = match ($page) {
            'start' => 'start-' . $lang,
            'taten' => 'karte',
            'finden', 'finden-taten' => 'finden',
            'klassen' => 'klassen',
            'ratgeber' => 'ratgeber',
            'chat' => 'chat-' . $lang,
            'adler' => 'adler',
            default => $page,
        };
        // The title and description live in build_seo.PAGES, exported with the labels.
        $datei = match ($page) {
            'start' => 'start' . ($lang === 'de' ? '' : '-' . $lang) . '.html',
            'karte', 'taten' => 'index.html',
            'gegenstandssuche' => 'gegenstaende.html',
            'finden', 'finden-taten' => 'finden.html',
            'klassen' => 'klassen.html',
            'ratgeber' => 'ratgeber.html',
            'adler' => 'adler.html',
            default => $page . '.html',
        };
        $seo = $this->catalogue->appSeo($datei, $lang) ?? ['title' => 'LOTRO Log Book', 'description' => ''];
        if ($istBausteine) {
            $seo = [
                'title' => ($page === 'bausteine-tailwind'
                    ? ['de' => 'Bausteine in Tailwind', 'en' => 'Building blocks in Tailwind',
                        'fr' => 'Composants en Tailwind'][$lang]
                    : ['de' => 'Bausteine', 'en' => 'Building blocks',
                        'fr' => 'Composants'][$lang]),
                'description' => [
                    'de' => 'Interne Übersicht der Bausteine für die Arbeit am LOTRO Log Book.',
                    'en' => 'Internal overview of the building blocks of the LOTRO Log Book.',
                    'fr' => 'Aperçu interne des composants du LOTRO Log Book.',
                ][$lang],
            ];
        }
        // Quests and deeds share template and file name, but not their title:
        // the static build described the map once, so the deed page brings its
        // own head. The client sets the same title in its deed mode.
        if ($page === 'karte') {
            $seo['title'] = ['de' => 'HdRO Aufgaben und Karten',
                             'en' => 'LOTRO quests and maps',
                             'fr' => 'Quêtes et cartes de SdAO'][$lang];
            $seo['description'] = [
                'de' => 'Finde Aufgaben und Taten in HdRO nach Landschaft und Gebiet. Sieh Auftraggeber auf der Karte und blende Ziele nur auf Wunsch ein.',
                'en' => 'Find LOTRO quests and deeds by landscape and area. See quest givers on the map and show objectives only when you want.',
                'fr' => 'Retrouvez les quêtes et les prouesses de SdAO par région et par zone. Affichez les donneurs de quête et les objectifs sur la carte.',
            ][$lang];
        }
        if ($page === 'taten') {
            $seo = [
                'title' => ['de' => 'HdRO Taten', 'en' => 'LOTRO deeds', 'fr' => 'Prouesses de SdAO'][$lang],
                'description' => [
                    'de' => 'Sieh Taten in HdRO nach Region und Gebiet und auf der Karte, wo sie zu finden sind. Mit importiertem Spielstand zeigt dir das Logbuch, was dir noch fehlt.',
                    'en' => 'Browse LOTRO deeds by region and area and see on the map where to find them. With your imported progress the log book shows what is still missing.',
                    'fr' => 'Trouvez les prouesses de SdAO par région et par zone. Importez votre progression pour voir celles qu’il vous reste à terminer.',
                ][$lang],
            ];
        }
        if (in_array($page, ['finden', 'finden-taten'], true)) {
            $seo = [
                'title' => ['de' => 'Aufgaben & Taten finden', 'en' => 'Find quests & deeds',
                    'fr' => 'Trouver quêtes et prouesses'][$lang],
                'description' => $page === 'finden-taten'
                    ? [
                        'de' => 'Durchsuche alle Taten nach Gebiet, Fortschritt, Taten-Typ und Belohnung.',
                        'en' => 'Browse all deeds by area, progress, deed type and reward.',
                        'fr' => 'Parcourez toutes les prouesses par zone, progression, type de prouesse et récompense.',
                    ][$lang]
                    : [
                        'de' => 'Durchsuche alle Aufgaben nach Thema, Klasse, Herkunft, Landschaft, Stufe und Fortschritt.',
                        'en' => 'Browse all quests by topic, class, origin, landscape, level and progress.',
                        'fr' => 'Parcourez toutes les quêtes par thème, classe, origine, zone, niveau et progression.',
                    ][$lang],
            ];
        }
        if ($page === 'reise') {
            $seo = [
                'title' => ['de' => 'Reise', 'en' => 'Travel planner',
                    'fr' => 'Planifier un voyage'][$lang],
                'description' => [
                    'de' => 'Plane deinen Weg durch Mittelerde. Finde Stallmeister und Verbindungen mit Preisen und Mindeststufen, Schnellreise und Reisefertigkeiten deiner Klasse.',
                    'en' => 'Plan your ride through Middle-earth. Find stable-masters, swift travel, fares and class travel skills.',
                    'fr' => 'Préparez votre trajet en Terre du Milieu : maîtres d’écurie, voyages rapides, tarifs et compétences de voyage.',
                ][$lang],
            ];
        }
        if ($page === 'feedback') {
            $seo = [
                'title' => ['de' => 'Feedback senden', 'en' => 'Send feedback', 'fr' => 'Envoyer un retour'][$lang],
                'description' => [
                    'de' => 'Schick eine Rückmeldung zum LOTRO Log Book.',
                    'en' => 'Send feedback about the LOTRO Log Book.',
                    'fr' => 'Envoyez un retour sur le LOTRO Log Book.',
                ][$lang],
            ];
        }
        if ($page === 'ratgeber') {
            $seo = [
                'title' => ['de' => 'Ratgeber für deinen Charakter', 'en' => 'Advisor for your character',
                    'fr' => 'Conseiller pour votre personnage'][$lang],
                'description' => [
                    'de' => 'Sieh deine angelegte Ausrüstung, deine Taschen und die nächsten sinnvollen Schritte – aus dem Spielstand, den du in deinem Browser importiert hast.',
                    'en' => 'See your worn gear, your bags and the next sensible steps – from the progress you imported in your browser.',
                    'fr' => 'Voyez votre équipement porté, vos sacs et les prochaines étapes utiles – d’après la progression importée dans votre navigateur.',
                ][$lang],
            ];
        }
        if ($page === 'klassen') {
            $seo = [
                'title' => ['de' => 'Klassen und Völker in HdRO', 'en' => 'LOTRO classes and races',
                    'fr' => 'Classes et races de SdAO'][$lang],
                'description' => [
                    'de' => 'Wähle Klasse, Volk und Stufe: Sieh, welche Rüstung und Waffen deine Klasse lernt, und finde Aufgaben, Taten und Gegenstände für deine Stufe.',
                    'en' => 'Choose class, race and level: see which armour and weapons your class learns, and find quests, deeds and items for your level.',
                    'fr' => 'Choisissez classe, race et niveau : découvrez les armures et armes de votre classe et les quêtes, prouesses et objets de votre niveau.',
                ][$lang],
            ];
        }
        if ($page === 'chat') {
            $seo = [
                'title' => ['de' => 'Im Chat nachschlagen', 'en' => 'Look it up in chat',
                    'fr' => 'Consulter le catalogue dans le chat'][$lang],
                'description' => [
                    'de' => 'Verbinde Claude oder Codex per MCP mit dem LOTRO Log Book und frag im Chat nach Aufgaben, Taten und Gegenständen.',
                    'en' => 'Connect Claude or Codex to LOTRO Log Book with MCP and ask in chat about quests, deeds and items.',
                    'fr' => 'Connectez Claude ou Codex à LOTRO Log Book via MCP et posez vos questions sur les quêtes, prouesses et objets dans le chat.',
                ][$lang],
            ];
        }
        if ($page === 'adler') {
            $seo = [
                'title' => ['de' => 'Adlerflug in Mittelerde', 'en' => 'Eagle flight across Middle-earth',
                    'fr' => 'Vol d’aigle en Terre du Milieu'][$lang],
                'description' => [
                    'de' => 'Entdecke Mittelerde im 3D-Flugmodus des LOTRO Log Book. Deine erste Tour startet am Westtor von Bree.',
                    'en' => 'Explore Middle-earth in the LOTRO Log Book 3D flight mode. Your first tour starts at Bree’s Westgate.',
                    'fr' => 'Explorez la Terre du Milieu en 3D avec LOTRO Log Book. Votre première tour commence à la porte Ouest de Bree.',
                ][$lang],
            ];
        }
        $sprachen = [];
        foreach (Catalogue::LANGS as $other) {
            $sprachen[] = [
                'lang' => $other,
                'label' => strtoupper($other),
                'url' => $istBausteine
                    ? '/' . $other . $bausteinePfad
                    : $this->catalogue->appRoute($other, $page),
                'aktiv' => $other === $lang,
            ];
        }
        $context = [
            'lang' => $lang,
            'w' => $this->w,
            'page_seo' => $seo,
            'base' => $this->catalogue->base,
            'canonical_url' => $istBausteine
                ? '/' . $lang . $bausteinePfad
                : $this->catalogue->appRoute($lang, $page),
            'alternates' => array_map(static fn (array $s): array => [
                'lang' => $s['lang'], 'url' => $s['url']], $sprachen),
            'sprachen' => $sprachen,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$lang],
            'og_image_alt' => Texte::get($lang, 'meta.og_bild'),
            'tracking' => $this->shell->tracking(),
            'asset_stand' => $this->shell->assetStand(),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs($page)),
            'noindex' => $istBausteine,
        ];
        if (in_array($page, ['finden', 'finden-taten', 'belohnungen'], true)) {
            $context['browser_guide'] = $this->browserGuide($page);
        }
        if (in_array($page, ['finden', 'finden-taten'], true)) {
            // Der Umschalter nimmt nur die gemeinsamen Facetten mit: Suche,
            // Fortschritt und Gebiet/Landschaft. Was nur eine Seite kennt
            // (Thema, Klasse, Herkunft, Stufe, Tatenart, Belohnung), faellt weg.
            $geteilt = ['q', 'status', 'gebiet'];
            $mitnehmen = [];
            foreach ($_GET as $name => $wert) {
                if (in_array(preg_replace('/\[\d*\]$/', '', (string) $name), $geteilt, true)) {
                    $mitnehmen[$name] = $wert;
                }
            }
            $anhang = $mitnehmen !== [] ? '?' . http_build_query($mitnehmen) : '';
            $context['finder_art'] = $page;
            $quests = $this->catalogue->appRoute($lang, 'finden');
            $deeds = $this->catalogue->appRoute($lang, 'finden-taten');
            $context['finder_switch'] = [
                ['key' => 'finden', 'ziel' => $quests, 'url' => $quests . $anhang,
                 'label' => Texte::get($lang, 'app.finden_aufgaben'), 'active' => $page === 'finden'],
                ['key' => 'finden-taten', 'ziel' => $deeds, 'url' => $deeds . $anhang,
                 'label' => Texte::get($lang, 'app.finden_taten'), 'active' => $page === 'finden-taten'],
            ];
            $context['finder_note'] = Texte::get($lang,
                $page === 'finden-taten' ? 'app.finden_hinweis_taten' : 'app.finden_hinweis');
        }
        if ($page === 'start') {
            $context['zahlen'] = $this->startZahlen($lang);
            $context['beliebt'] = $this->beliebt($lang);
        }
        if ($page === 'adler') {
            $region = Adler::schluessel($_GET['region'] ?? null);
            $area = Adler::schluessel($_GET['area'] ?? null);
			$context['links'] = [
				'viewer' => Adler::allgemein(),
                'adler3d' => $this->catalogue->appRoute($lang, 'adler') . '3d/eriador/bree-land/bree/',
                'bruchtal' => Adler::link(Adler::BRUCHTAL_REGION, Adler::BRUCHTAL_AREA),
                'start' => $region !== null && $area !== null
                    ? Adler::link($region, $area)
                    : Adler::link(Adler::BRUCHTAL_REGION, Adler::BRUCHTAL_AREA),
            ];
        }
        if ($page === 'gegenstandssuche') {
            $filtered = array_intersect_key($_GET, array_fill_keys(
                ['q', 'kat', 'art', 'platz', 'buendel', 'klasse', 'gattung', 'k', 'qual', 'von', 'bis',
                 'mvon', 'mbis', 'eig', 'quelle', 'schaden', 'werte', 'sort'], true));
            $browse = null;
            if (!$filtered) {
                $browse = Items::browse($this->catalogue, $this->data, $lang, $_GET['page'] ?? '1');
                if ($browse === null && isset($_GET['page'])) {
                    return null;
                }
            }
            if ($browse !== null && $browse['canonical'] !== $context['canonical_url']) {
                $context['canonical_url'] = $browse['canonical'];
                $context['page_seo']['title'] .= ' – ' . $browse['page_label'];
                $context['page_seo']['description'] .= ' ' . $browse['page_label'] . '.';
                $context['alternates'] = [];
                foreach ($context['sprachen'] as &$other) {
                    if (isset($browse['alternates'][$other['lang']])) {
                        $other['url'] = $browse['alternates'][$other['lang']];
                        $context['alternates'][] = [
                            'lang' => $other['lang'], 'url' => $other['url'],
                        ];
                    }
                }
                unset($other);
            }
            $context['noindex'] = (bool) $filtered;
            $context['item_browse'] = $browse;
            $context['item_browse_label'] = Items::browseLabel($lang);
        }
        if ($page === 'handwerk') {
            $geography = [];
            foreach ($this->data->maps($lang) as $id => $map) {
                $geography[(string) $id] = [
                    'name' => $map['name'] ?? '', 'parent' => $map['eltern'] ?? null,
                    'tier' => $map['tier'] ?? null,
                ];
            }
            $context['craft_geography_json'] = json_encode($geography,
                JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR);
            // Pure gathering nodes have no item image; the page supplies the
            // established Lucide symbol for them instead of leaving a gap.
            $context['craft_icons_json'] = json_encode([
                'vorkommen' => $this->shell->icon('vorkommen'),
                'beruf' => $this->shell->icon('beruf'),
            ], JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR);
            // Ingredients without a source or a gathering spot get no toggle.
            $context['zutaten_ohne_json'] = json_encode(
                $this->data->zutatenOhneHerkunft($lang),
                JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_THROW_ON_ERROR);
        }
        if ($page === 'feedback') {
            header('Cache-Control: private, no-store');
            $context['feedback_token'] = Feedback::formToken();
        }
        if ($istBausteine) {
            // The width view embeds this page; without the flag it would embed itself.
            $context['bausteine_nur'] = isset($_GET['nur']);
            header('Cache-Control: no-store');
        }
        return $this->view->render('app/' . $template . '.twig', $context);
    }

    /**
     * The landing page's catalogue figures, formatted for the language.
     *
     * They come from browser-counts.json, which the data build fills from the
     * pages themselves, so a rebuild never leaves old numbers on the start page.
     */
    private function startZahlen(string $lang): array
    {
        $counts = $this->data->browserCounts($lang);
        $sep = ['de' => '.', 'en' => ',', 'fr' => ' '][$lang];
        $zahlen = [];
        foreach (['aufgaben', 'taten', 'gegenstaende', 'rezepte',
                  'titel', 'tugenden', 'stationen'] as $key) {
            $value = $counts[$key] ?? null;
            $zahlen[$key] = $value === null ? '' : number_format((int) $value, 0, '', $sep);
        }
        return $zahlen;
    }

    /**
     * The "most opened" lists on the landing page, in this language.
     *
     * Page views, not visitors. The lists come from the same monthly counter
     * as the entity pages and are cached for six hours in `phptmp`; a dead
     * database or a missing page model leaves the block out instead of
     * breaking the page.
     */
    private function beliebt(string $lang): array
    {
        $root = dirname(__DIR__, 2);
        $envFile = getenv('LLB_FEEDBACK_ENV') ?: $root . '/phptmp/llb-feedback.env';
        $cacheFile = getenv('LLB_BELIEBT_CACHE') ?: $root . '/phptmp/llb-beliebt.json';
        return (new Beliebt($this->data, $this->catalogue, $lang, $envFile, $cacheFile,
            $this->shell->webRoot()))
            ->gruppen();
    }

    private function browserGuide(string $page): array
    {
        $app = fn (string $key) => $this->shell->appRoute($key);
        $list = fn (string $kind) => $this->catalogue->route($this->lang, $kind);
        $count = $this->data->browserCounts($this->lang)[$page] ?? null;
        $count = $count === null ? null : number_format($count, 0, '',
            ['de' => '.', 'en' => ',', 'fr' => ' '][$this->lang]);
        $finder = in_array($page, ['finden', 'finden-taten'], true);
        $deeds = $page === 'finden-taten';
        $copy = [
            'de' => $finder
                ? ($deeds
                    ? ['Suche nach dem Namen einer Tat oder ihres Gebiets. Wähle ein Gebiet, einen Taten-Typ oder eine Belohnung, um %s Taten einzugrenzen.',
                       'Nach Taten stöbern', 'Weitere Wege zu Taten', 'Tatenliste']
                    : ['Suche nach dem Namen einer Aufgabe oder ihres Auftraggebers. Wähle eine Landschaft, ein Thema oder einen Stufenbereich, um %s Aufgaben einzugrenzen.',
                       'Nach Aufgaben stöbern', 'Weitere Wege zu Aufgaben', 'Aufgabenliste'])
                : ['Suche unter %s Gegenständen nach dem Namen einer Belohnung oder der Aufgabe oder Tat, die sie vergibt. Öffne einen Treffer für seine Bezugsquellen.',
                   'Andere Belohnungen', 'Gegenstände und Bezugsquellen'],
            'en' => $finder
                ? ($deeds
                    ? ['Search by deed or area name. Pick an area, a deed kind or a reward to narrow down %s deeds.',
                       'Browse deeds', 'Other ways to find deeds', 'Deed catalogue']
                    : ['Search by quest or quest giver name. Pick an area, theme or level range to narrow down %s quests.',
                       'Browse quests', 'Other ways to find quests', 'Quest catalogue'])
                : ['Search %s items by reward name or by the quest or deed that grants it. Open an item to see where you can get it.',
                   'Other rewards', 'Items and where to get them'],
            'fr' => $finder
                ? ($deeds
                    ? ['Cherchez par nom de prouesse ou de zone. Choisissez une zone, un type de prouesse ou une récompense pour affiner la recherche parmi %s prouesses.',
                       'Parcourir les prouesses', 'Autres façons de trouver des prouesses', 'Catalogue des prouesses']
                    : ['Cherchez par nom de quête ou de donneur de quête. Choisissez une zone, un thème ou une plage de niveaux pour affiner la recherche parmi %s quêtes.',
                       'Parcourir les quêtes', 'Autres façons de trouver des quêtes', 'Catalogue des quêtes'])
                : ['Parmi %s objets, cherchez le nom d’une récompense, de la quête ou de la prouesse qui l’accorde. Ouvrez une fiche pour savoir comment obtenir l’objet.',
                   'Autres récompenses', 'Objets et moyens de les obtenir'],
        ][$this->lang];
        $w = $this->w;
        $lang = $this->lang;
        // The menu words live in the i18n catalogue since the wording moved
        // out of labels.json; reading them from `$w` leaves empty link texts.
        $groups = $finder ? ($deeds ? [
            [$copy[1], [[$list('d'), $copy[3]], [$app('taten'), Texte::get($lang, 'app.menue_taten_karte')],
                        [$app('kampfgruppen'), Texte::get($lang, 'app.menue_kampfgruppen')]]],
            [$copy[2], [[$app('instances'), Texte::get($lang, 'app.menue_instanzen')],
                        [$app('bosses'), Texte::get($lang, 'app.menue_bosse')]]],
        ] : [
            [$copy[1], [[$list('q'), $copy[3]], [$app('karte'), Texte::get($lang, 'app.menue_aufgaben_karte')],
                        [$app('givers'), Texte::get($lang, 'app.menue_auftraggeber')]]],
            [$copy[2], [[$app('adventures'), Texte::get($lang, 'app.menue_abenteuer')],
                        [$app('instances'), Texte::get($lang, 'app.menue_instanzen')]]],
        ]) : [
            [$copy[1], [[$app('titles'), Texte::get($lang, 'app.menue_titel')],
                        [$list('virtue'), Texte::get($lang, 'app.menue_tugenden')],
                        [$app('taten'), Texte::get($lang, 'app.menue_taten')], [$app('finden'),
                            ['de' => 'Aufgabenfinder', 'en' => 'Quest finder', 'fr' => 'Recherche de quêtes'][$lang]]]],
            [$copy[2], [[$app('gegenstandssuche'), $w['ilist']], [$app('sets'), Sets::words($lang)['title']],
                        [$app('vendors'), Vendors::words($lang)['title']],
                        [$app('handwerk'), Texte::get($lang, 'app.menue_handwerk')]]],
        ];
        return ['intro' => $count === null ? null : sprintf($copy[0], $count), 'groups' => $groups];
    }

    /** Kept for callers that asked the page for the stamp. */
    private function assetStand(): string
    {
        return $this->shell->assetStand();
    }

    private function listCrumbs(string $kind): string
    {
        return $this->shell->crumbHtml($this->shell->crumbs($kind));
    }

    private function listLanguages(array $page): string
    {
        $parts = [];
        foreach ($page['language_urls'] ?? $page['alternates'] as $other => $url) {
            $parts[] = link_tag($url, strtoupper($other), ['hreflang' => $other, 'lang' => $other]);
        }
        return implode(' · ', $parts);
    }

    private static function templateFor(string $kind): string
    {
        return match ($kind) {
            'q' => 'quest',
            'd' => 'deed',
            'i' => 'item',
            'recipe' => 'recipe',
            'title' => 'title',
            'virtue' => 'virtue',
            'area', 'region' => 'area',
            'p' => 'profession',
            'f' => 'fraktion',
            'l' => 'landmarke',
            'mount' => 'mount',
            'hobby' => 'hobby',
            default => 'catalog',
        };
    }

    private function entityFilterUrl(string $kind): string
    {
        return match ($kind) {
            'q' => $this->catalogue->appRoute($this->lang, 'finden'),
            'd', 'virtue' => $this->catalogue->route($this->lang, $kind),
            'i' => $this->catalogue->appRoute($this->lang, 'gegenstandssuche'),
            'recipe', 'p' => $this->catalogue->appRoute($this->lang, 'handwerk'),
            'title' => $this->catalogue->appRoute($this->lang, 'titles'),
            'mount' => $this->catalogue->appRoute($this->lang, 'mounts'),
            'f' => $this->catalogue->appRoute($this->lang, 'factions'),
            'l' => $this->catalogue->appRoute($this->lang, 'landmarks'),
            'giver' => $this->catalogue->appRoute($this->lang, 'givers'),
            'vendor' => $this->catalogue->appRoute($this->lang, 'vendors'),
            'set' => $this->catalogue->appRoute($this->lang, 'sets'),
            'area', 'region' => $this->catalogue->appRoute($this->lang, 'karte'),
            default => '',
        };
    }

    private function entityFilterLabel(string $kind): string
    {
        if ($kind === 'q' || $kind === 'i' || $kind === 'd') {
            return [
                'q' => ['de' => 'Zum Aufgabenfinder', 'en' => 'Quest finder', 'fr' => 'Recherche de quêtes'],
                'i' => ['de' => 'Zur Gegenstandssuche', 'en' => 'Item search', 'fr' => 'Recherche d’objets'],
                'd' => ['de' => 'Zur Tatenübersicht', 'en' => 'Deed finder', 'fr' => 'Recherche de prouesses'],
            ][$kind][$this->lang];
        }
        $filtered = in_array($kind, ['q', 'd', 'i', 'recipe', 'p', 'title', 'f', 'l', 'giver', 'vendor', 'set', 'mount'], true);
        return $filtered
            ? ['de' => 'In der gefilterten Übersicht suchen', 'en' => 'Browse the filtered list', 'fr' => 'Parcourir la liste filtrée'][$this->lang]
            : ['de' => 'Zur Übersicht', 'en' => 'Open overview', 'fr' => 'Voir la liste'][$this->lang];
    }

    /**
     * The status wording the catalogue JavaScript reads from the page.
     *
     * Same keys and same spacing as the static generator, so the client script
     * cannot notice a difference after the switch.
     */
    private function katalogTexte(): string
    {
        $order = ['status_done', 'status_unknown', 'status_running', 'none', 'known',
                  'foreign', 'recipe_unknown', 'recipe_missing',
                  'area_all', 'area_more', 'area_count', 'area_empty', 'area_no_data', 'area_items_hint', 'area_search_ph', 'area_import_hint'];
        $parts = [];
        foreach ($order as $key) {
            $parts[] = json_encode($key) . ': ' . json_encode($this->w[$key], JSON_UNESCAPED_UNICODE);
        }
        return '{' . implode(', ', $parts) . '}';
    }

    private function crumbMaps(array $page, string $identifier): array
    {
        return [];
    }

    private function crumbsHtml(string $kind, array $page, array $maps): string
    {
        if (in_array($kind, ['i', 'q', 'd'], true)) {
            unset($page['name']); // The detail heading already names the current entry.
        }
        return $this->shell->crumbHtml($this->shell->crumbs($kind, ['crumb_maps' => $maps] + $page));
    }

    private function languagesHtml(string $kind, string $identifier): string
    {
        $parts = [];
        foreach ($this->shell->languages($kind, $identifier) as $entry) {
            $parts[] = link_tag($entry['url'], $entry['label'],
                ['hreflang' => $entry['lang'], 'lang' => $entry['lang']]);
        }
        return implode(' · ', $parts);
    }
}
