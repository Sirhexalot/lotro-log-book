<?php

declare(strict_types=1);

namespace Llb;

/**
 * Hobby overview under the same segment as the hobby pages.
 *
 * Two hobbies, so no filters and no paging: one table with name, area count
 * and item count. The detail pages are catalogue pages (kind "hobby").
 */
final class Hobbys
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
                             'url' => $this->catalogue->appRoute($other, 'hobbys')];
        }
        return [
            'lang' => $this->lang, 'kind' => 'hobby', 'w' => $this->shell->words(),
            'page_seo' => ['title' => $name, 'description' => $description],
            'base' => $this->catalogue->base,
            'canonical_url' => $this->catalogue->appRoute($this->lang, 'hobbys'),
            'alternates' => $alternates,
            'og_locale' => ['de' => 'de_DE', 'en' => 'en_US', 'fr' => 'fr_FR'][$this->lang],
            'og_image_alt' => 'LOTRO Log Book', 'tracking' => $this->shell->tracking(),
            'styles' => $this->shell->styles('liste'), 'scripts' => $this->shell->scripts(),
            'asset_stand' => $this->shell->assetStand(),
            'menu' => $this->shell->menu('hobby'),
            'start_page' => $this->catalogue->appRoute($this->lang, 'start'),
            'entity_symbol' => $this->shell->icon('hobby'),
            'suche_pfad' => $this->shell->appRoute('suche'),
            'spielstand_pfad' => $this->shell->appRoute('spielstand'),
            'katalog_texte' => json_encode(['none' => $this->shell->words()['none']],
                                           JSON_UNESCAPED_UNICODE),
            'crumbs' => $this->shell->crumbHtml($this->shell->appCrumbs('hobbys')),
            'languages' => implode(' · ', array_map(
                static fn (array $row): string => link_tag($row['url'], strtoupper($row['lang'])),
                $alternates)),
            'legal' => link_tag('/impressum.html?lang=' . $this->lang,
                                $this->shell->words()['legal']),
            'privacy' => link_tag('/datenschutz.html?lang=' . $this->lang,
                                  $this->shell->words()['privacy']),
            'list_url' => $this->catalogue->appRoute($this->lang, 'hobbys'),
        ];
    }

    public function listing(array $input): ?string
    {
        $index = $this->data->hobbyIndex($this->lang);
        if (!$index) {
            return null;
        }
        $context = $this->context(
            $index['title'] ?? Texte::get($this->lang, 'hobbys.title'),
            $index['intro'] ?? Texte::get($this->lang, 'hobbys.intro'));
        $context['rows'] = $index['hobbys'] ?? [];
        return $this->view->render('hobbys/list.twig', $context);
    }
}
