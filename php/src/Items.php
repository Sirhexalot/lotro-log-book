<?php

declare(strict_types=1);

namespace Llb;

/** The alphabetic browse pages of the existing item search. */
final class Items
{
    private static function browseUrl(Catalogue $catalogue, string $lang, int $page): string
    {
        return $catalogue->appRoute($lang, 'gegenstandssuche') . ($page > 1 ? '?page=' . $page : '');
    }

    public static function browseLabel(string $lang): string
    {
        return ['de' => 'Alle Gegenstände', 'en' => 'All items', 'fr' => 'Tous les objets'][$lang];
    }

    public static function browse(Catalogue $catalogue, Data $data, string $lang, mixed $requested): ?array
    {
        $page = is_string($requested) ? filter_var($requested, FILTER_VALIDATE_INT) : false;
        if ($page === false || $page < 1 || !($dataPage = $data->itemBrowsePage($lang, $page))) {
            return null;
        }
        $pages = $dataPage['pages'];
        $words = [
            'de' => ['Name', 'Art', 'Seltenheit', 'Mindeststufe', 'Seite %s von %s', 'Seite %s', 'Zurück', 'Weiter'],
            'en' => ['Name', 'Type', 'Rarity', 'Minimum level', 'Page %s of %s', 'Page %s', 'Previous', 'Next'],
            'fr' => ['Nom', 'Type', 'Rareté', 'Niveau minimum', 'Page %s sur %s', 'Page %s', 'Précédent', 'Suivant'],
        ][$lang];
        $url = static fn (int $number) => self::browseUrl($catalogue, $lang, $number);
        $rows = [];
        foreach ($dataPage['rows'] as [$id, $name, $type, $rarity, $level]) {
            $rows[] = [
                'url' => $catalogue->route($lang, 'i', $id), 'name' => $name,
                'type' => $type, 'rarity' => $rarity, 'level' => $level,
            ];
        }
        $numbers = array_unique(array_merge(
            [1, $pages],
            range(max(1, $page - 2), min($pages, $page + 2)),
            $pages > 20 ? [(int) round($pages / 4), (int) round($pages / 2), (int) round(3 * $pages / 4)] : []
        ));
        sort($numbers, SORT_NUMERIC);
        $last = 0;
        $jumps = [];
        foreach ($numbers as $number) {
            $jumps[] = ['number' => $number, 'url' => $url($number), 'current' => $number === $page,
                        'gap' => $number > $last + 1];
            $last = $number;
        }
        $alternates = [];
        foreach (Catalogue::LANGS as $other) {
            if ($other === $lang || $data->hasItemBrowsePage($other, $page)) {
                $alternates[$other] = self::browseUrl($catalogue, $other, $page);
            }
        }
        return [
            'rows' => $rows, 'canonical' => $url($page), 'alternates' => $alternates,
            'label' => self::browseLabel($lang), 'headings' => array_slice($words, 0, 4),
            'page_label' => sprintf($words[4], $page, $pages), 'jump_label' => $words[5],
            'previous_label' => $words[6], 'next_label' => $words[7],
            'jumps' => $pages > 1 ? $jumps : [],
            'previous_url' => $page > 1 ? $url($page - 1) : null,
            'next_url' => $page < $pages ? $url($page + 1) : null,
        ];
    }
}
