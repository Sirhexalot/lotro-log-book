<?php

declare(strict_types=1);

namespace Llb;

/**
 * Adventure overview: the large content blocks of the game, at a glance.
 *
 * The server renders every adventure with its name, type and level band, so the
 * page is readable without JavaScript. Progress, the two suggestions and the
 * ownership settings are computed in the browser from the visitor's own
 * character data; nothing personal is sent to the server.
 */
final class Adventures
{
    /** The six drawn regions, in the order the world map presents them. */
    private const REGIONS = [
        '268437557', // Eriador
        '268453619', // Rhovanion
        '268453621', // Rohan
        '268450901', // Gondor
        '268453620', // Mordor
        '268454369', // Haradwaith
    ];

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
        return Texte::gruppe($lang, 'adventures');
    }

    /** Level band as one line: one number when both ends are equal. */
    public static function levelLabel(array $pack, array $words): string
    {
        $low = $pack['level_min'] ?? null;
        $high = $pack['level_max'] ?? null;
        if ($low === null || $high === null) {
            return '';
        }
        return $low === $high
            ? sprintf($words['level_single'], $low)
            : sprintf($words['level_band'], $low, $high);
    }

    private function context(array $words, array $alternates, string $canonical): array
    {
        $base = $this->catalogue->appRoute($this->lang, 'adventures');
        return [
            'lang' => $this->lang,
            'kind' => 'adventures',
            'w' => $this->shell->words(),
            'lw' => $words,
            'page_seo' => ['title' => $words['title'], 'description' => $words['intro']],
            'base' => $this->catalogue->base,
            'canonical_url' => $canonical,
            'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book',
            'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles(),
            'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu(''),
            'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']], JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('adventures')),
            'languages' => implode(' · ', array_map(
                static fn ($row) => link_tag($row['url'], strtoupper($row['lang'])), $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang, $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang, $this->shell->words()['privacy']),
            'list_url' => $base,
        ];
    }

    public function page(): ?string
    {
        $index = $this->data->adventureIndex($this->lang);
        if (!$index || empty($index['packs'])) {
            return null;
        }
        $words = self::words($this->lang);
        $packs = $index['packs'];
        foreach ($packs as &$pack) {
            $pack['level_label'] = self::levelLabel($pack, $words);
            $pack['type_label'] = $words['types'][$pack['type']] ?? $pack['type'];
            $pack['areas_list'] = array_values(array_map(
                function (array $area): array {
                    // Link only where a catalogue page really exists.
                    $area['url'] = $this->data->has($this->lang, 'area', (string) $area['id'])
                        ? $this->catalogue->route($this->lang, 'area', (string) $area['id']) : '';
                    return $area;
                },
                array_filter(
                    $index['areas'],
                    static fn (array $area): bool => $area['pack'] === $pack['id'] && ($area['name'] ?? '') !== ''
                )
            ));
        }
        unset($pack);

        // Map: six named regions and the area pages that really exist. The
        // percentages and progress stay in the browser; only names and links
        // come from the server.
        $maps = $this->data->maps($this->lang);
        $world = $index['positions']['world'] ?? [];
        $regions = [];
        foreach (self::REGIONS as $id) {
            $name = $maps[$id]['name'] ?? '';
            $point = $world[$id] ?? null;
            if ($name !== '' && is_array($point)) {
                $regions[] = ['id' => $id, 'name' => $name, 'x' => $point[0], 'y' => $point[1]];
            }
        }
        $areaPages = [];
        foreach ($index['areas'] as $area) {
            $id = (string) $area['id'];
            if ($this->data->has($this->lang, 'area', $id)) {
                $areaPages[$id] = $this->catalogue->route($this->lang, 'area', $id);
            }
        }

        // Names of the sub-maps that carry a marker on a region drawing. A
        // nested area has no own spot; its name then comes from the linked map.
        $mapNames = [];
        foreach ($index['positions']['maps'] ?? [] as $points) {
            foreach (array_keys($points) as $id) {
                $id = (string) $id;
                $name = $maps[$id]['name'] ?? '';
                if ($name !== '') { $mapNames[$id] = $name; }
            }
        }

        $alternates = [];
        foreach (Catalogue::LANGS as $other) {
            $alternates[] = ['lang' => $other, 'url' => $this->catalogue->appRoute($other, 'adventures')];
        }
        $sprachen = array_map(
            fn (array $row): array => [
                'lang' => $row['lang'], 'label' => strtoupper($row['lang']),
                'url' => $row['url'], 'aktiv' => $row['lang'] === $this->lang,
            ],
            $alternates
        );

        return $this->view->render('app/abenteuer.twig', $this->context(
            $words,
            $alternates,
            $this->catalogue->appRoute($this->lang, 'adventures')
        ) + [
            'packs' => $packs,
            'sprachen' => $sprachen,
            'catalogue_url' => '/abenteuer-' . $this->lang . '.js',
            'regions' => $regions,
            'area_pages' => $areaPages,
            'map_names' => $mapNames,
            'weltkarte' => '/karten/' . $this->lang . '/268437554.webp',
            'karte_pfad' => $this->catalogue->appRoute($this->lang, 'karte'),
        ]);
    }
}
