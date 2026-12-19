<?php

declare(strict_types=1);

namespace Llb;

/**
 * Serves the versioned Adler viewer document at localized, readable routes.
 *
 * The HTML is read from the same public release tree as its assets. Only a
 * configured, same-origin code directory is accepted; this is not a URL proxy.
 */
final class Adler3d
{
    private const VIEWER_FILE = 'adler-kompakt-eriador.html';

    private const ROUTES = [
        'de' => 'adler',
        'en' => 'eagle',
        'fr' => 'eagle',
    ];

    /**
     * Return the standalone viewer document, or null until a code version is
     * configured and present in the release tree.
     */
    public static function render(
        string $lang,
        string $subpath,
        string $root,
        string $publicBase,
        ?string $codeBase = null,
    ): ?string {
        if (!isset(self::ROUTES[$lang]) || !self::validSubpath($subpath)) {
            return null;
        }
        $codeBase ??= self::environment('LLB_ADLER_3D_BASIS');
        // The separate source-root override is useful for isolated local
        // integration tests. Production leaves it unset and reads the release.
        $codeRoot = self::environment('LLB_ADLER_3D_CODE_ROOT') ?? $root;
        $source = self::sourcePath($codeRoot, $publicBase, $codeBase);
        if ($source === null) {
            return null;
        }
        $html = file_get_contents($source);
        if ($html === false || strlen($html) > 16 * 1024 * 1024) {
            return null;
        }
        return self::injectHead($html, $lang, $subpath, $publicBase, $codeBase);
    }

    private static function environment(string $name): ?string
    {
        $value = getenv($name);
        return $value === false || trim($value) === '' ? null : trim($value);
    }

    private static function validSubpath(string $subpath): bool
    {
        return $subpath === ''
            || preg_match('~^[a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9-]*)*$~', $subpath) === 1;
    }

    /** Resolve only an exact versioned code path beneath this release root. */
    private static function sourcePath(string $root, string $publicBase, ?string $codeBase): ?string
    {
        if ($codeBase === null || !self::sameOrigin($codeBase, $publicBase)) {
            return null;
        }
        $parts = parse_url($codeBase);
        $path = is_array($parts) ? ($parts['path'] ?? '') : '';
        if (!is_string($path)
            || preg_match('~^/adler/preview/code/[a-f0-9]{64}/$~', $path) !== 1) {
            return null;
        }
        $rootPath = realpath($root);
        $realFile = realpath($root . $path . self::VIEWER_FILE);
        if ($rootPath === false || $realFile === false || !is_file($realFile)
            || !str_starts_with($realFile, rtrim($rootPath, DIRECTORY_SEPARATOR) . DIRECTORY_SEPARATOR)) {
            return null;
        }
        return $realFile;
    }

    /** Refuse remote origins so configuration cannot turn this into a proxy. */
    private static function sameOrigin(string $candidate, string $publicBase): bool
    {
        $candidateParts = parse_url($candidate);
        $publicParts = parse_url($publicBase);
        if (!is_array($candidateParts) || !is_array($publicParts)) {
            return false;
        }
        foreach ([$candidateParts, $publicParts] as $parts) {
            if (!in_array(strtolower((string) ($parts['scheme'] ?? '')), ['http', 'https'], true)
                || empty($parts['host']) || isset($parts['user']) || isset($parts['pass'])
                || isset($parts['query']) || isset($parts['fragment'])) {
                return false;
            }
        }
        return strtolower($candidateParts['scheme']) === strtolower($publicParts['scheme'])
            && strtolower($candidateParts['host']) === strtolower($publicParts['host'])
            && ($candidateParts['port'] ?? null) === ($publicParts['port'] ?? null);
    }

    private static function injectHead(
        string $html,
        string $lang,
        string $subpath,
        string $publicBase,
        string $codeBase,
    ): ?string {
        if (preg_match('~<head\b[^>]*>~i', $html) !== 1
            || preg_match('~</head\s*>~i', $html) !== 1
            || preg_match('~<html\b[^>]*>~i', $html) !== 1) {
            return null;
        }
        $html = preg_replace_callback('~<html\b[^>]*>~i', static function (array $match) use ($lang): string {
            $tag = preg_replace('~\s+lang\s*=\s*(["\']).*?\1~i', '', $match[0]) ?? $match[0];
            return substr($tag, 0, -1) . ' lang="' . $lang . '">';
        }, $html, 1) ?? $html;
        // The released viewer is trusted source; discard stale metadata so the
        // localized document has one base, one canonical and three alternates.
        $html = preg_replace('~<base\b[^>]*>~i', '', $html) ?? $html;
        $html = preg_replace(
            '~<link\b(?=[^>]*\brel\s*=\s*(["\'])(?:canonical|alternate)\1)[^>]*>~i',
            '',
            $html,
        ) ?? $html;
        $alternates = '';
        foreach (Catalogue::LANGS as $otherLang) {
            $alternates .= '<link rel="alternate" hreflang="' . $otherLang . '" href="'
                . self::escape(self::publicUrl($publicBase, $otherLang, $subpath)) . '">' . "\n";
        }
        $canonical = self::publicUrl($publicBase, $lang, $subpath);
        // The viewer carries an import map with relative specifiers ("three":
        // "./vendor/three.module.js"). It must see the versioned base before
        // any URL-bearing tag, especially before that import map; otherwise
        // bare imports resolve against the public /3d/ route.
        $base = '<base href="' . self::escape(rtrim($codeBase, '/') . '/') . '">';
        $html = preg_replace_callback(
            '~(<head\b[^>]*>)((?:\s*<meta\b[^>]*>\s*)*)~i',
            static fn (array $match): string => $match[1] . $match[2] . "\n" . $base,
            $html,
            1,
        ) ?? $html;
        $head = '<link rel="canonical" href="' . self::escape($canonical) . '">' . "\n"
            . $alternates;
        return preg_replace_callback('~</head\s*>~i', static fn (): string => $head . '</head>', $html, 1);
    }

    private static function publicUrl(string $base, string $lang, string $subpath): string
    {
        $route = '/' . $lang . '/' . self::ROUTES[$lang] . '/3d/';
        if ($subpath !== '') {
            $route .= $subpath . '/';
        }
        return rtrim($base, '/') . $route;
    }

    private static function escape(string $value): string
    {
        return htmlspecialchars($value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
    }
}
