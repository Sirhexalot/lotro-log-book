<?php

declare(strict_types=1);

namespace Llb;

/**
 * Turns a request path into a page, a redirect or a real 404.
 *
 * Only the trailing-slash form is a page. The flat `.html` form, the form
 * without the slash and a lowercase id are 301s to the canonical address, so
 * search engines keep one address per entity.
 */
final class Router
{
    public function __construct(
        private Catalogue $catalogue,
        private Data $data,
        /** Language for addresses that name none (root, old flat files). */
        private string $sprache = Sprache::VORGABE,
        private ?string $webRoot = null,
    ) {
    }

    /** @return array{status:int, kind?:string, id?:string, page?:int, redirect?:string} */
    public function resolve(string $path, array $query = []): array
    {
        // Keep the trailing slash: it distinguishes a page from a redirect.
        $path = '/' . ltrim($path, '/');
        if ($path === '/sitemap.xml') {
            return ['status' => 200, 'sitemap' => '/sitemap.xml'];
        }
        if (preg_match('~^/([a-z]{2})/([a-z0-9-]+)/sitemap(?:-[0-9]+)?\.xml$~', $path, $m)) {
            return ['status' => 200, 'sitemap' => $path];
        }
        if ($path === '/sitemap-seiten.xml') {
            return ['status' => 200, 'sitemap' => $path];
        }
        // The root leads to the home page in the visitor's language.
        // Use a temporary redirect because the destination varies by visitor.
        if ($path === '/') {
            return ['status' => 302,
                    'redirect' => $this->catalogue->appRoute($this->sprache, 'start')];
        }
        // The quest finder moved to the shared quest-and-deed finder. Permanent
        // and in one hop, with the query string intact; the form without the
        // trailing slash lands there directly instead of via a second 301.
        $finderAlt = ['de' => 'aufgabenfinder', 'en' => 'quest-finder',
                      'fr' => 'recherche-quetes'];
        if (preg_match('~^/([a-z]{2})/([a-z-]+)/?$~', $path, $m)
            && $this->catalogue->isLang($m[1]) && ($finderAlt[$m[1]] ?? '') === $m[2]) {
            return ['status' => 301,
                    'redirect' => $this->catalogue->appRoute($m[1], 'finden')
                        . ($query ? '?' . http_build_query($query) : '')];
        }
        // A previous root redirect used the German segment for English. Keep
        // that leaked address recoverable instead of serving a noindex 404.
        if ($path === '/en/karte/') {
            return ['status' => 301,
                    'redirect' => $this->catalogue->appRoute('en', 'karte')];
        }

        if (preg_match('~^/([a-z]{2})/([a-z-]+)/([0-9A-Za-z_]+)/karten/$~', $path, $m)
            && $this->catalogue->isLang($m[1])
            && $this->catalogue->kindOf($m[1], $m[2]) === 'set') {
            $id = Catalogue::canonicalId($m[3]);
            if (!Catalogue::validId('set', $id) || !$this->data->has($m[1], 'set', $id)) {
                return ['status' => 404];
            }
            if ($id !== $m[3]) {
                return ['status' => 301,
                    'redirect' => $this->catalogue->route($m[1], 'set', $id) . 'karten/'];
            }
            return ['status' => 200, 'fragment' => 'set-karten', 'lang' => $m[1], 'id' => $id];
        }

        if (preg_match('~^/([a-z]{2})/([a-z]+)(?:/index\.html|/seite/([1-9][0-9]*)(?:/|\.html)?)?/?$~', $path, $m)
            && $this->catalogue->kindOf($m[1], $m[2]) === 'i') {
            // Browsing now uses the same screen as the item search.
            $query['page'] = $m[3] ?? ($query['page'] ?? '1');
            if ($query['page'] === '1') {
                unset($query['page']);
            }
            return ['status' => 301,
                    'redirect' => $this->catalogue->appRoute($m[1], 'gegenstandssuche')
                        . ($query ? '?' . http_build_query($query) : '')];
        }
        // Old item categories continue to point to the search.
        if (preg_match('~^/([a-z]{2})/([a-z]+)/((?:[a-z0-9-]+/)+)$~', $path, $m)
            && $this->catalogue->isLang($m[1])
            && $this->catalogue->kindOf($m[1], $m[2]) === 'i') {
            if (!Catalogue::validId('i', rtrim($m[3], '/'))) {
                return ['status' => 301,
                        'redirect' => $this->catalogue->appRoute($m[1], 'gegenstandssuche')];
            }
        }

        // The title list became a filter browser; its old page numbers have no
        // successor, so they lead to the browser instead of a 404.
        if (preg_match('~^/([a-z]{2})/([a-z0-9-]+)/seite/([0-9]+)/$~', $path, $m)
            && $this->catalogue->kindOf($m[1], $m[2]) === 'title') {
            return ['status' => 301,
                    'redirect' => '/' . $m[1] . '/' . $m[2] . '/'];
        }

        // Application pages: /de/, /de/karte/, /de/karte/taten/, /de/ruf/ …
        // The component gallery is a developer page and exists only while its
        // switch is on; a release answers 404 here.
        if (preg_match('~^/([a-z]{2})/bausteine/(tailwind/)?$~', $path, $m)
            && $this->catalogue->isLang($m[1]) && Feature::bausteine()) {
            return ['status' => 200,
                'app' => ($m[2] ?? '') !== '' ? 'bausteine-tailwind' : 'bausteine',
                'lang' => $m[1]];
        }
        // The standalone 3D viewer keeps its readable route and any slug
        // tail; slugs are interpreted by the viewer, not catalogue data.
        foreach (Catalogue::LANGS as $lang) {
            $prefix = preg_quote($this->catalogue->appRoute($lang, 'adler') . '3d', '~');
            if (preg_match('~^' . $prefix . '(?:/([a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9-]*)*))?/?$~', $path, $m)
                && (($m[1] ?? '') === '' || preg_match('~^[a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9-]*)*$~', $m[1]) === 1)) {
                return ['status' => 200, 'app' => 'adler-3d', 'lang' => $lang,
                    'subpath' => $m[1] ?? ''];
            }
        }
        if (preg_match('~^/([a-z]{2})/?$~', $path, $m) && $this->catalogue->isLang($m[1])) {
            return ['status' => 200, 'app' => 'start', 'lang' => $m[1]];
        }
        if (preg_match('~^/([a-z]{2})/((?:[a-z0-9-]+/)+)$~', $path, $m)) {
            $app = $this->catalogue->appPage($m[1], $m[2]);
            if ($app !== null) {
                return ['status' => 200, 'app' => $app, 'lang' => $m[1]];
            }
        }
        // The same application address without the trailing slash: one 301 to
        // the canonical form. Without this, /de/finden/taten fell through to
        // the id pattern below and answered 404.
        if (preg_match('~^/([a-z]{2})/((?:[a-z0-9-]+/)+[a-z0-9-]+)$~', $path, $m)
            && $this->catalogue->isLang($m[1])
            && $this->catalogue->appPage($m[1], $m[2] . '/') !== null) {
            return ['status' => 301, 'redirect' => '/' . $m[1] . '/' . $m[2] . '/'];
        }
        // Readable map selections are application states, not catalogue pages.
        // Resolve the name server-side too, so arbitrary paths remain real 404s.
        foreach (['de' => ['karte', 'karte/taten'], 'en' => ['map', 'map/deeds'],
            'fr' => ['carte', 'carte/prouesses']] as $lang => $routes) {
            foreach ($routes as $route) {
                if (preg_match('~^/' . $lang . '/' . $route . '/([^/]+)/$~u', $path, $m)
                    && $this->knownMapPath($lang, $m[1])) {
                    return ['status' => 200, 'app' => str_contains($route, '/') ? 'taten' : 'karte',
                        'lang' => $lang];
                }
            }
        }
        // /de/aufgabe/700005C0.html → 301 to the canonical directory form.
        if (preg_match('~^/([a-z]{2})/([a-z0-9-]+)/([0-9A-Za-z_]+)\.html$~', $path, $m)) {
            return $this->canonical($m[1], $m[2], $m[3], true);
        }
        // /de/aufgabe/700005C0 → 301 with the trailing slash.
        if (preg_match('~^/([a-z]{2})/([a-z0-9-]+)/([0-9A-Za-z_]+)$~', $path, $m)) {
            return $this->canonical($m[1], $m[2], $m[3], false);
        }
        // /de/aufgabe/700005C0/ → the page.
        if (preg_match('~^/([a-z]{2})/([a-z0-9-]+)/([0-9A-Za-z_]+)/$~', $path, $m)) {
            return $this->page($m[1], $m[2], $m[3]);
        }
        // Overview pages: /de/aufgabe/, /de/aufgabe/seite/2/, /de/gegenstand/ruestung/.
        // Their shape is decided by the prepared data, not by a URI pattern.
        // Segments may carry a hyphen (French "peu-commun"), never a slash.
        if (preg_match('~^/([a-z]{2})/((?:[a-z0-9-]+/)+)$~', $path, $m)) {
            return $this->listPage($m[1], $m[2]);
        }
        // /de/aufgabe (no slash) and /de/aufgabe/index.html → 301.
        if (preg_match('~^/([a-z]{2})/((?:[a-z0-9-]+/)*[a-z0-9-]+)(?:\.html)?$~', $path, $m)
            && !str_contains($path, '.')) {
            return ['status' => 301, 'redirect' => '/' . $m[1] . '/' . $m[2] . '/'];
        }
        if (preg_match('~^/([a-z]{2})/(.*)/index\.html$~', $path, $m)) {
            return ['status' => 301, 'redirect' => '/' . $m[1] . '/' . $m[2] . '/'];
        }

        return ['status' => 404];
    }

    private function knownMapPath(string $lang, string $segment): bool
    {
        $roots = array_filter([
            $this->webRoot,
            dirname(__DIR__, 2),
            dirname(__DIR__, 2) . '/web',
        ]);
        $script = null;
        foreach (array_unique($roots) as $root) {
            foreach ([$root . '/karten-start-' . $lang . '.js',
                $root . '/web/karten-start-' . $lang . '.js'] as $candidate) {
                if (is_file($candidate)) {
                    $script = file_get_contents($candidate);
                    break 2;
                }
            }
        }
        if ($script === false || $script === null
            || !preg_match('~window\.MQL_KARTEN\s*=\s*(\[[\s\S]*?\]);~', $script, $m)) {
            return false;
        }
        $maps = json_decode($m[1], true);
        if (!is_array($maps)) {
            return false;
        }
        $wanted = $this->mapSlug(rawurldecode($segment));
        $matches = [];
        foreach ($maps as $map) {
            if (!isset($map['name'], $map['idx'])) {
                continue;
            }
            $matches[$this->mapSlug((string) $map['name'])][] = (string) $map['idx'];
        }
        foreach ($matches as $slug => $ids) {
            if (count($ids) === 1 && $wanted === $slug) {
                return true;
            }
            foreach ($ids as $id) {
                if (count($ids) > 1 && $wanted === $slug . '-' . $id) {
                    return true;
                }
            }
        }
        return false;
    }

    private function mapSlug(string $name): string
    {
        $ascii = function_exists('iconv')
            ? iconv('UTF-8', 'ASCII//TRANSLIT//IGNORE', $name)
            : false;
        $slug = strtolower((string) ($ascii === false ? $name : $ascii));
        $slug = preg_replace('~[^a-z0-9]+~', '-', $slug) ?? '';
        return trim($slug, '-') ?: 'map';
    }

    /**
     * Old application addresses, carried over with a 301.
     *
     * The language came as "?lang=de" and the map mode as "?art=taten". Both
     * move into the path; every other parameter (id, q, kat, …) stays.
     */
    public function legacyTarget(string $path, array $query): ?string
    {
        // Only the start files that name a language keep it; plain start.html
        // is the generic entry and follows the visitor like the root.
        $fest = ['/start-en.html' => 'en', '/start-fr.html' => 'fr'];
        $seiten = [
            '/start.html' => 'start',
            '/index.html' => 'karte', '/gegenstaende.html' => 'gegenstandssuche',
            '/handwerk.html' => 'handwerk', '/reise.html' => 'reise', '/ruf.html' => 'ruf',
            '/belohnungen.html' => 'belohnungen', '/spielstand.html' => 'spielstand',
            '/companion.html' => 'companion', '/plugin.html' => 'plugin', '/suche.html' => 'suche',
        ];
        // An explicit ?lang= in the link is a deliberate choice and wins; the
        // start files name their language; everything else uses the detected one.
        $lang = $query['lang'] ?? ($fest[$path] ?? $this->sprache);
        if (!$this->catalogue->isLang($lang)) {
            $lang = $this->sprache;
        }
        if (isset($fest[$path])) {
            return $this->catalogue->appRoute($fest[$path], 'start');
        }
        if ($path === '/gegenstand.html') {
            $id = strtoupper((string) ($query['id'] ?? ''));
            if (preg_match('~^[0-9A-F]{8}$~', $id) && $this->data->has($lang, 'i', $id)) {
                return $this->catalogue->route($lang, 'i', $id);
            }
            return $this->catalogue->appRoute($lang, 'gegenstandssuche');
        }
        if (!isset($seiten[$path])) {
            return null;
        }
        $page = $seiten[$path];
        if ($page === 'karte' && ($query['art'] ?? '') === 'taten') {
            $page = 'taten';
        }
        unset($query['lang']);
        if ($page !== 'gegenstandssuche') {
            unset($query['art']);
        }
        $ziel = $this->catalogue->appRoute($lang, $page);
        return $query === [] ? $ziel : $ziel . '?' . http_build_query($query);
    }

    /** An overview page is a data lookup; unknown paths stay 404. */
    private function listPage(string $lang, string $rest): array
    {
        if (!$this->catalogue->isLang($lang)) {
            return ['status' => 404];
        }
        $segment = explode('/', $rest)[0];
        $kind = $this->catalogue->kindOf($lang, $segment);
        if ($kind === null) {
            return ['status' => 404];
        }
        // Professions have no list and no pages any more: every address under
        // /de/beruf/ is a 301 to the crafting page, whether or not the data
        // carries a list there.
        if ($kind === 'p') {
            return ['status' => 301, 'redirect' => $this->catalogue->appRoute($lang, 'handwerk')];
        }
        $key = $lang . '/' . $rest;
        if ($this->data->listPage($key) === null) {
            return ['status' => 404];
        }
        return ['status' => 200, 'list' => $key];
    }

    private function page(string $lang, string $segment, string $identifier): array
    {
        if (!$this->catalogue->isLang($lang)) {
            return ['status' => 404];
        }
        $kind = $this->catalogue->kindOf($lang, $segment);
        if (($klein = $this->kleinschreibung($lang, $kind, $identifier)) !== null) {
            return $klein;
        }
        if ($kind === null || !Catalogue::validId($kind, $identifier)) {
            // Not an id: an item sub-index such as /de/gegenstand/ruestung/.
            return $this->listPage($lang, $segment . '/' . $identifier . '/');
        }
        $canonical = Catalogue::canonicalId($identifier);
        if ($kind === 'd' && ($neu = $this->data->deedRedirect($lang, $canonical)) !== null
            && $neu !== $canonical) {
            return ['status' => 301, 'redirect' => $this->catalogue->route($lang, 'd', $neu)];
        }
        if ($kind === 'instance') {
            return $this->data->instanceDetail($lang, $canonical) !== null
                ? ['status' => 200, 'kind' => $kind, 'id' => $canonical]
                : ['status' => 404];
        }
        if (($kind === 'set' || $kind === 'giver')
            && !$this->data->has($lang, $kind, $canonical)) {
            return ['status' => 404];
        }
        if ($canonical !== $identifier) {
            return ['status' => 301, 'redirect' => $this->catalogue->route($lang, $kind, $canonical)];
        }
        if (!$this->data->has($lang, $kind, $identifier)) {
            return ['status' => 404];
        }
        if ($kind === 'p') {
            return ['status' => 301, 'redirect' => $this->catalogue->appRoute($lang, 'handwerk') . '?beruf=' . rawurlencode($identifier)];
        }
        return ['status' => 200, 'kind' => $kind, 'id' => $identifier];
    }

    /**
     * A hand-typed lowercase id: one 301 to the stored uppercase address.
     *
     * Apache cannot change case and the host does not load mod_speling, so this
     * used to be a separate script (kennung.php). The router answers it now,
     * which also covers the profession keys and leaves one place for ids.
     */
    private function kleinschreibung(string $lang, ?string $kind, string $identifier): ?array
    {
        if ($kind === null) {
            return null;
        }
        $gross = Catalogue::canonicalId($identifier);
        $exists = $kind === 'instance'
            ? $this->data->instanceDetail($lang, $gross) !== null
            : $this->data->has($lang, $kind, $gross);
        if ($gross === $identifier || !Catalogue::validId($kind, $gross) || !$exists) {
            return null;
        }
        if ($kind === 'p') {
            // Professions have no page of their own any more.
            return ['status' => 301, 'redirect' => $this->catalogue->appRoute($lang, 'handwerk')
                . '?beruf=' . rawurlencode($gross)];
        }
        return ['status' => 301, 'redirect' => $this->catalogue->route($lang, $kind, $gross)];
    }

    private function canonical(string $lang, string $segment, string $identifier, bool $flat): array
    {
        if (!$this->catalogue->isLang($lang)) {
            return ['status' => 404];
        }
        $kind = $this->catalogue->kindOf($lang, $segment);
        if (($klein = $this->kleinschreibung($lang, $kind, $identifier)) !== null) {
            return $klein;
        }
        if ($kind === null || !Catalogue::validId($kind, $identifier)) {
            // Not an id, but maybe an overview page written without its slash
            // ("/de/gegenstand/ruestung") or with index.html.
            $key = $lang . '/' . $segment . '/' . $identifier . '/';
            if ($identifier === 'index') {
                $key = $lang . '/' . $segment . '/';
            }
            if ($this->data->listPage($key) !== null) {
                return ['status' => 301, 'redirect' => '/' . $key];
            }
            return ['status' => 404];
        }
        $canonical = Catalogue::canonicalId($identifier);
        if ($kind === 'd' && ($neu = $this->data->deedRedirect($lang, $canonical)) !== null
            && $neu !== $canonical) {
            return ['status' => 301, 'redirect' => $this->catalogue->route($lang, 'd', $neu)];
        }
        $exists = $kind === 'instance'
            ? $this->data->instanceDetail($lang, $canonical) !== null
            : $this->data->has($lang, $kind, $canonical);
        if (!$exists) {
            return ['status' => 404];
        }
        return ['status' => 301, 'redirect' => $this->catalogue->route($lang, $kind, $canonical)];
    }
}
