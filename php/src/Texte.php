<?php

declare(strict_types=1);

namespace Llb;

use RuntimeException;

/**
 * The site's own words, read from the text catalogue.
 *
 * `tools/build_texte.py` writes `i18n/<sprache>.json`; `tools/build_php_data.py`
 * copies it to `phpdata/i18n/`. One file per language, flat namespaced keys
 * (`filter.reset`, `word.qlabel`, `meta.og_bild`). Game names are not in here —
 * they come from the catalogue data, in the language of the page.
 *
 * A missing key is an error: a page must not quietly show a German sentence in
 * the French text or print the key itself. `hat()` is the exception for a word
 * that may be absent on purpose.
 */
final class Texte
{
    /** @var array<string, array<string, string>> */
    private static array $cache = [];

    public static function datei(string $lang): string
    {
        // Same rule as Llb\Data: a prepared data folder can be given in LLB_DATA
        // (local preview, tests), otherwise the site's own phpdata is used.
        $wurzel = getenv('LLB_DATA') ?: dirname(__DIR__, 2) . '/phpdata';
        return rtrim($wurzel, '/') . '/i18n/' . $lang . '.json';
    }

    /** @return array<string, string> */
    public static function alle(string $lang): array
    {
        if (isset(self::$cache[$lang])) {
            return self::$cache[$lang];
        }
        $pfad = self::datei($lang);
        if (!is_file($pfad)) {
            throw new RuntimeException('Textkatalog fehlt: ' . $pfad);
        }
        $roh = json_decode((string) file_get_contents($pfad), true, 512, JSON_THROW_ON_ERROR);
        $texte = $roh['texte'] ?? [];
        if (!is_array($texte) || !$texte) {
            throw new RuntimeException('Textkatalog ist leer: ' . $pfad);
        }
        return self::$cache[$lang] = $texte;
    }

    public static function get(string $lang, string $key): string
    {
        $alle = self::alle($lang);
        if (!isset($alle[$key])) {
            throw new RuntimeException(sprintf('Text fehlt in i18n/%s.json: %s', $lang, $key));
        }
        return (string) $alle[$key];
    }

    public static function hat(string $lang, string $key): bool
    {
        return isset(self::alle($lang)[$key]);
    }

    /** Every text of one namespace without the prefix, e.g. `title.kind`. */
    public static function gruppe(string $lang, string $praefix): array
    {
        $kopf = rtrim($praefix, '.') . '.';
        $out = [];
        foreach (self::alle($lang) as $key => $wert) {
            if (str_starts_with($key, $kopf)) {
                $out[substr($key, strlen($kopf))] = $wert;
            }
        }
        return $out;
    }
}
