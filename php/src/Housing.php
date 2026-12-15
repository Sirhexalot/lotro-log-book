<?php

declare(strict_types=1);

namespace Llb;

/**
 * Houses and homesteads from the neutral housing catalogue.
 *
 * One page lists the neighbourhoods with their template fields and every
 * house with its type, description and characteristic traits. Developer test
 * templates are dropped by the data builder, so nothing invented appears.
 */
final class Housing
{
    public function __construct(
        private Catalogue $catalogue,
        private Data $data,
        private Shell $shell,
        private View $view,
        private string $lang,
    ) {
    }

    private function context(string $name, string $description): array
    {
        $alternates = [];
        foreach (Catalogue::LANGS as $other) {
            $alternates[] = ['lang' => $other,
                             'url' => $this->catalogue->appRoute($other, 'housing')];
        }
        return [
            'lang' => $this->lang, 'kind' => 'housing', 'w' => $this->shell->words(),
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base,
            'canonical_url' => $this->catalogue->appRoute($this->lang, 'housing'),
            'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles('seite'), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu('housing'),
            'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']],
                                           JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('housing')),
            'languages' => implode(' · ', array_map(
                static fn (array $row): string => link_tag($row['url'], strtoupper($row['lang'])),
                $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang,
                                $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang,
                                  $this->shell->words()['privacy']),
            'list_url' => $this->catalogue->appRoute($this->lang, 'housing'),
        ];
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->housingIndex($this->lang);
        if (!$index) {
            return null;
        }
        $context = $this->context(
            $index['title'] ?? Texte::get($this->lang, 'housing.title'),
            $index['intro'] ?? Texte::get($this->lang, 'housing.intro'));
        $context['rows'] = $index['rows'] ?? [];
        $context['counts'] = $index['counts'] ?? ['homesteads' => 0, 'houses' => 0];
        return $this->view->render('housing/list.twig', $context);
    }
}
