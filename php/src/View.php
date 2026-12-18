<?php

declare(strict_types=1);

namespace Llb;

use Twig\Environment;
use Twig\Loader\FilesystemLoader;
use Twig\TwigFilter;

/** Twig environment for the site. Templates are shared by every page. */
final class View
{
    public readonly Environment $twig;

    public function __construct(string $templateDir, ?string $cacheDir = null)
    {
        $loader = new FilesystemLoader($templateDir);
        $this->twig = new Environment($loader, [
            'cache' => $cacheDir,
            'autoescape' => 'html',
            'strict_variables' => true,
            'debug' => false,
            // Twig keeps compiled templates until told otherwise. During the
            // migration a stale template looks like a code bug, so reload
            // unless the deployment sets LLB_PRODUCTION=1.
            'auto_reload' => getenv('LLB_PRODUCTION') !== '1',
        ]);
        // Features that wait for a deliberate switch (see Llb\Feature).
        $this->twig->addGlobal('ki_sichtbar', Feature::kiSeiten());
        // Adler 3D viewer: local loopback on, public off unless overridden.
        $webRoot = getenv('LLB_WEB') ?: dirname(__DIR__, 2) . '/web';
        $this->twig->addGlobal('adler', Adler::kontext());
        $this->twig->addGlobal('adler_js', Adler::konfigurationJson());
        $this->twig->addFunction(new \Twig\TwigFunction(
            'adler_link',
            static fn (?string $region = null, ?string $area = null): string =>
                Adler::link($region, $area) ?? ''
        ));
        $this->twig->addFunction(new \Twig\TwigFunction(
            'adler_allgemein',
            static fn (): string => Adler::allgemein() ?? ''
        ));
        $this->twig->addFunction(new \Twig\TwigFunction(
            'adler_link_area',
            static fn (mixed $areaKey): string =>
                Adler::linkFuerArea($areaKey, null, $webRoot) ?? ''
        ));
        $this->twig->addFunction(new \Twig\TwigFunction(
            'adler_link_map',
            static fn (mixed $mapId): string =>
                Adler::linkFuerKarte($mapId, null, $webRoot) ?? ''
        ));
        $this->twig->addFunction(new \Twig\TwigFunction(
            'adler_link_ort',
            static fn (mixed $ort): string =>
                Adler::linkFuerOrt($ort, null, $webRoot) ?? ''
        ));
        // Our own wording: `t('filter.reset')` reads i18n/<sprache>.json for the
        // language of the page (`lang` in the context, or an explicit language).
        $this->twig->addFunction(new \Twig\TwigFunction(
            't',
            static function (array $context, string $key, ?string $sprache = null): string {
                return Texte::get($sprache ?? ($context['lang'] ?? 'de'), $key);
            },
            ['needs_context' => true]
        ));
        // The generator compares px values with one decimal; keep that format.
        $this->twig->addFilter(new TwigFilter('pin', static function ($value): string {
            return number_format((float) $value, 1, '.', '');
        }));
        // Entity icons are inline SVG paths shared by all pages.
        $symbols = [];
        $dataDir = getenv('LLB_DATA') ?: dirname($templateDir, 2) . '/phpdata';
        $labelFile = rtrim($dataDir, '/') . '/labels.json';
        if (is_file($labelFile)) {
            $labels = json_decode((string) file_get_contents($labelFile), true, 64, JSON_THROW_ON_ERROR);
            $symbols = $labels['symbols'] ?? [];
        }
        $this->twig->addFunction(new \Twig\TwigFunction(
            'symbol',
            static function (?string $art) use ($symbols): string {
                $path = $art !== null ? ($symbols[$art] ?? null) : null;
                if (!$path) {
                    return '';
                }
                return '<svg class="symbol" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                    . 'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                    . $path . '</svg>';
            },
            ['is_safe' => ['html']]
        ));
        // How old the game data is: the newest client export behind the
        // catalogue, written by tools/build_php_data.py. Empty means the page
        // shows no date at all.
        $standDatei = rtrim($dataDir, '/') . '/daten-stand.json';
        $datenstand = '';
        if (is_file($standDatei)) {
            $stand = json_decode((string) file_get_contents($standDatei), true, 64, JSON_THROW_ON_ERROR);
            $datenstand = (string) ($stand['date'] ?? '');
        }
        $this->twig->addGlobal('datenstand', $datenstand);
        $this->twig->addFilter(new TwigFilter('datum', static function ($iso, string $sprache = 'de'): string {
            $teile = explode('-', (string) $iso);
            if (count($teile) !== 3) {
                return (string) $iso;
            }
            [$jahr, $monat, $tag] = $teile;
            $monate = [
                'de' => ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August',
                         'September', 'Oktober', 'November', 'Dezember'],
                'en' => ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
                         'September', 'October', 'November', 'December'],
                'fr' => ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août',
                         'septembre', 'octobre', 'novembre', 'décembre'],
            ];
            $nummer = (int) $monat;
            if ($sprache === 'de') {
                return sprintf('%02d.%02d.%s', (int) $tag, $nummer, $jahr);
            }
            $name = ($monate[$sprache] ?? $monate['de'])[$nummer - 1] ?? $monat;
            return sprintf('%d %s %s', (int) $tag, $name, $jahr);
        }));
    }

    public function render(string $template, array $context): string
    {
        return $this->twig->render($template, $context);
    }
}
