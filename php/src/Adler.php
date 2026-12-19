<?php

declare(strict_types=1);

namespace Llb;

/**
 * Central configuration for the Adler 3D viewer.
 *
 * The local viewer runs on loopback port 8946. It is enabled by default only
 * for local requests (127.0.0.1, localhost, ::1); a public host stays off
 * unless LLB_ADLER_AKTIV explicitly turns it on. LLB_ADLER_BASIS overrides the
 * viewer base URL. The public routes are prepared in ROUTEN, but no page links
 * to them and the router does not serve them yet: no dead public links.
 */
final class Adler
{
    public const VIEWER_PFAD = '/prototyp/adler-kompakt-eriador.html';
    public const LOKALE_BASIS = 'http://127.0.0.1:8946';
    public const BRUCHTAL_REGION = 'region:Eriador';
    public const BRUCHTAL_AREA = 'area:The Trollshaws:Rivendell Valley';

    /** Prepared production routes, not wired into navigation or the router yet. */
    public const ROUTEN = [
        'de' => '/de/adler/',
        'en' => '/en/eagle/',
        'fr' => '/fr/eagle/',
    ];

    /** @var array<string, mixed>|null */
    private static ?array $abdeckung = null;

    private static function umgebung(string $name): ?string
    {
        $value = getenv($name);
        if ($value === false || trim((string) $value) === '') {
            return null;
        }
        return trim((string) $value);
    }

    private static function wahrheitswert(?string $value): ?bool
    {
        if ($value === null) {
            return null;
        }
        $value = strtolower(trim($value));
        if (in_array($value, ['1', 'true', 'on', 'ja', 'yes', 'aktiv'], true)) {
            return true;
        }
        if (in_array($value, ['0', 'false', 'off', 'nein', 'no', 'aus'], true)) {
            return false;
        }
        return null;
    }

    private static function anfrageHost(?string $host): string
    {
        if ($host === null) {
            $host = (string) ($_SERVER['HTTP_HOST'] ?? '');
        }
        $host = trim($host);
        if ($host === '') {
            return '';
        }
        if (preg_match('~^\[?::1\]?(?::\d+)?$~', $host)) {
            return '::1';
        }
        $name = parse_url(str_contains($host, '://') ? $host : 'http://' . $host, PHP_URL_HOST);
        return strtolower(trim((string) $name, '[]'));
    }

    public static function aktiv(?string $host = null): bool
    {
        $override = self::wahrheitswert(self::umgebung('LLB_ADLER_AKTIV'));
        if ($override !== null) {
            return $override;
        }
        $name = self::anfrageHost($host);
        return $name === '127.0.0.1' || $name === 'localhost' || $name === '::1';
    }

    public static function basis(?string $host = null): string
    {
        $env = self::umgebung('LLB_ADLER_BASIS');
        if ($env !== null) {
            if (preg_match('~^https?://~i', $env)) {
                return rtrim($env, '/');
            }
            return self::LOKALE_BASIS;
        }
        return self::LOKALE_BASIS;
    }

    /**
     * Viewer entry point. Production can set LLB_ADLER_VIEWER_URL to a released
     * versioned loader (for example https://llb.sirhexalot.de/adler/code/<hash>/).
     * Local development retains the separately served prototype by default.
     */
    public static function viewer(?string $host = null): string
    {
        $configured = self::umgebung('LLB_ADLER_VIEWER_URL');
        if ($configured !== null) {
            if (preg_match('~^https?://~i', $configured)) {
                return $configured;
            }
            if (str_starts_with($configured, '/')) {
                return self::basis($host) . $configured;
            }
        }
        return self::basis($host) . self::VIEWER_PFAD;
    }

    /**
     * Encode a query value exactly like JavaScript's encodeURIComponent().
     */
    public static function encodeURIComponent(string $value): string
    {
        return strtr(rawurlencode($value), [
            '%21' => '!', '%27' => "'", '%28' => '(', '%29' => ')', '%2A' => '*',
        ]);
    }

    /** Clean one region or area key generously; null when unusable. */
    public static function schluessel(mixed $value): ?string
    {
        if (!is_string($value)) {
            return null;
        }
        if (preg_match('/[\x00-\x1F\x7F]/', $value)) {
            return null;
        }
        $text = trim($value);
        if ($text === '' || strlen($text) > 500) {
            return null;
        }
        return $text;
    }

    /** General viewer address without any query string. */
    public static function allgemein(?string $host = null): ?string
    {
        if (!self::aktiv($host)) {
            return null;
        }
        return self::viewer($host);
    }

    /** Viewer address with only region and area; missing/invalid -> general. */
    public static function link(mixed $region, mixed $area, ?string $host = null): ?string
    {
        $basis = self::allgemein($host);
        if ($basis === null) {
            return null;
        }
        $region = self::schluessel($region);
        $area = self::schluessel($area);
        if ($region === null || $area === null) {
            return $basis;
        }
        return $basis . '?region=' . self::encodeURIComponent($region)
            . '&area=' . self::encodeURIComponent($area);
    }

    /** @return array<string, mixed> */
    public static function abdeckung(?string $webRoot = null): array
    {
        $root = $webRoot ?: (getenv('LLB_WEB') ?: dirname(__DIR__, 2) . '/web');
        $file = rtrim($root, '/') . '/adler-gebiete.json';
        if (self::$abdeckung === null || (self::$abdeckung['_datei'] ?? '') !== $file) {
            $doc = is_file($file)
                ? json_decode((string) file_get_contents($file), true) : [];
            if (!is_array($doc)) {
                $doc = [];
            }
            $doc['_datei'] = $file;
            self::$abdeckung = $doc;
        }
        return self::$abdeckung;
    }

    /** @return array<string, mixed>|null */
    public static function fuerKarte(mixed $mapId, ?string $webRoot = null): ?array
    {
        if ($mapId === null || $mapId === '') {
            return null;
        }
        $row = self::abdeckung($webRoot)['maps'][(string) $mapId] ?? null;
        return is_array($row) ? $row : null;
    }

    /** @return array<string, mixed>|null */
    public static function fuerArea(mixed $areaKey, ?string $webRoot = null): ?array
    {
        if (!is_string($areaKey) || $areaKey === '') {
            return null;
        }
        $row = self::abdeckung($webRoot)['areas'][$areaKey] ?? null;
        return is_array($row) ? $row : null;
    }

    public static function linkFuerKarte(mixed $mapId, ?string $host = null, ?string $webRoot = null): ?string
    {
        $row = self::fuerKarte($mapId, $webRoot);
        if ($row === null) {
            return null;
        }
        return self::link($row['region'] ?? null, $row['area'] ?? null, $host);
    }

    public static function linkFuerArea(mixed $areaKey, ?string $host = null, ?string $webRoot = null): ?string
    {
        $row = self::fuerArea($areaKey, $webRoot);
        if ($row === null) {
            return null;
        }
        return self::link($row['region'] ?? null, $row['area'] ?? null, $host);
    }

    /**
     * Map ID of a place row, from an explicit field, its picture or map URL.
     */
    public static function ortKarte(mixed $ort): ?string
    {
        if (!is_array($ort)) {
            return null;
        }
        foreach (['map', 'map_id', 'karte'] as $field) {
            $value = $ort[$field] ?? null;
            if (is_scalar($value) && preg_match('/^\d+$/', (string) $value)) {
                return (string) $value;
            }
        }
        $image = (string) ($ort['image'] ?? '');
        if (preg_match('/^(\d+)\.(?:png|webp|jpg|jpeg)$/i', $image, $m)) {
            return $m[1];
        }
        $url = (string) ($ort['map_url'] ?? '');
        if (preg_match('~[?&]vorkarte=(\d+)~', $url, $m)) {
            return $m[1];
        }
        if (preg_match('~/gebiet/(\d+)/?$~', $url, $m)) {
            return $m[1];
        }
        return null;
    }

    /** Adler address of a place component row, only for an unambiguous map. */
    public static function linkFuerOrt(mixed $ort, ?string $host = null, ?string $webRoot = null): ?string
    {
        if (!is_array($ort) || !empty($ort['adler_mehrdeutig'])) {
            return null;
        }
        $key = is_string($ort['adler_key'] ?? null) ? $ort['adler_key'] : null;
        if ($key !== null) {
            return self::linkFuerArea($key, $host, $webRoot);
        }
        $mapId = self::ortKarte($ort);
        if ($mapId === null) {
            return null;
        }
        return self::linkFuerKarte($mapId, $host, $webRoot);
    }

    /**
     * Context for Twig and the browser, computed for the current request.
     *
     * @return array<string, mixed>
     */
    public static function kontext(?string $host = null, ?string $webRoot = null): array
    {
        $aktiv = self::aktiv($host);
        $viewer = $aktiv ? self::viewer($host) : '';
        // Absolute viewer URLs stand on their own. Do not expose the local
        // development host in public page configuration.
        $basis = $aktiv && !preg_match('~^https?://~i', $viewer) ? self::basis($host) : '';
        $bruchtal = $aktiv ? self::link(self::BRUCHTAL_REGION, self::BRUCHTAL_AREA, $host) : null;
        return [
            'aktiv' => $aktiv,
            'basis' => $basis,
            'viewer' => $viewer,
            'allgemein' => $viewer,
            'bruchtal' => $bruchtal ?: '',
            'routen' => self::ROUTEN,
        ];
    }

    /** JSON for the inline browser configuration; hex flags keep HTML safe. */
    public static function konfigurationJson(?string $host = null): string
    {
        $context = self::kontext($host);
        return json_encode([
            'aktiv' => $context['aktiv'],
            'basis' => $context['basis'],
            'viewer' => $context['viewer'],
        ], JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE
            | JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?: '{}';
    }
}
