"""The start page's "most opened" lists: kuratierte Namen, kein Besucherzähler.

`php/src/Beliebt.php` reads the running sum from `llb_aufrufe` (via
`Aufrufe::spitzeGesamt`), keeps it in a cache and resolves names and addresses
from the small entity shards. The checks run the real class against a throwaway
fixture: no database, a tiny map navigation, a few entity rows.

They pin what the page may show: at most five names per group, only landscapes
(no sub-areas), an expired id skipped and topped up, and no block at all when
the sources stay silent.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PRUEFUNG = r'''require 'vendor/autoload.php';
require 'php/src/Feedback.php';
require 'php/src/Aufrufe.php';
require 'php/src/Data.php';
require 'php/src/Catalogue.php';
require 'php/src/Beliebt.php';

$root = $argv[1];
$out = [];
$out['db'] = (new \Llb\Aufrufe($root . '/missing.env'))->spitzeGesamt(['i', 'q']);

$data = new \Llb\Data($root . '/phpdata');
$katalog = new \Llb\Catalogue($root . '/labels.json', 'https://llb.example');

$bau = static function (string $cache) use ($data, $katalog, $root): array {
    $beliebt = new \Llb\Beliebt($data, $katalog, 'de', $root . '/missing.env', $cache, $root . '/web');
    return $beliebt->gruppen();
};

// Ohne Datenbank und ohne Cache: kein Block, keine Ausnahme.
$out['leer'] = $bau($root . '/leer.json');

// Frischer Kennungs-Cache: keine Datenbank nötig; abgelaufene id wird übersprungen.
$out['gefuellt'] = $bau($root . '/gefuellt.json');
$out['cacheNachher'] = json_decode((string) @file_get_contents($root . '/gefuellt.json'), true);

// Veralteter Kennungs-Cache, Datenbank weiterhin tot: alte Liste bleibt nutzbar.
$out['veraltet'] = $bau($root . '/veraltet.json');

// Kaputter Cache und fehlende Kartennavigation: kein Absturz, keine Landschaften.
$out['kaputt'] = $bau($root . '/kaputt.json');
$out['ohneKarte'] = $bau($root . '/ohnekarte.json');

echo json_encode($out);
'''


def shard(ident: str) -> str:
    return hashlib.md5(ident.encode()).hexdigest()[:2]


def schreibe_entitaet(phpdata: Path, art: str, ident: str, zeile: dict) -> None:
    pfad = phpdata / 'de' / art / (shard(ident) + '.json')
    daten = {'entities': {ident: zeile}}
    if pfad.is_file():
        bestand = json.loads(pfad.read_text())
        bestand['entities'][ident] = zeile
        daten = bestand
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten, ensure_ascii=False))


@unittest.skipUnless(shutil.which('php'), 'PHP required')
class BeliebtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='llb-beliebt-'))
        phpdata = cls.tmp / 'phpdata'
        web = cls.tmp / 'web'
        web.mkdir(parents=True)

        # Fünf Gegenstände, davon einer ohne Entity-Zeile (abgelaufene id).
        cls.gegenstaende = ['7000000%d' % n for n in range(1, 7)]
        for nummer, ident in enumerate(cls.gegenstaende):
            if nummer == 1:
                continue  # diese id hat keine Seite mehr
            schreibe_entitaet(phpdata, 'i', ident,
                             {'n': {'de': 'Ding %d' % nummer, 'en': 'Item %d' % nummer,
                                    'fr': 'Objet %d' % nummer}})
        cls.aufgaben = ['7000010%d' % n for n in range(1, 4)]
        for nummer, ident in enumerate(cls.aufgaben):
            schreibe_entitaet(phpdata, 'q', ident, {'n': 'Aufgabe %d' % nummer})
        cls.taten = ['7000020%d' % n for n in range(1, 4)]
        for nummer, ident in enumerate(cls.taten):
            schreibe_entitaet(phpdata, 'd', ident, {'n': 'Tat %d' % nummer})
        # Zwei Bereiche: 268435457 ist Landschaft, 268437713 ist Untergebiet.
        cls.landschaft, cls.untergebiet = '268435457', '268437713'
        schreibe_entitaet(phpdata, 'area', cls.landschaft, {'name': 'Landschaft A'})
        schreibe_entitaet(phpdata, 'area', cls.untergebiet, {'name': 'Untergebiet B'})

        (web / 'gebiete-de.js').write_text(
            '/* Generated. */\nwindow.MQL_GEBIETE = {"schema":2,"regionen":'
            '[{"name":"Region","gebiete":[{"name":"Landschaft A","karte":%s,"unter":[]}]}]};\n'
            % cls.landschaft)
        (cls.tmp / 'labels.json').write_text(json.dumps({'words': {}, 'sections': {}}))

        kennungen = {'i': cls.gegenstaende, 'area': [cls.untergebiet, cls.landschaft],
                     'q': cls.aufgaben, 'd': cls.taten}
        jetzt = 4102444800  # weit in der Zukunft: der Cache gilt als frisch
        (cls.tmp / 'gefuellt.json').write_text(json.dumps(
            {'schema': 1, 'ids': {'stand': jetzt, 'arten': kennungen}, 'texte': {}}))
        (cls.tmp / 'veraltet.json').write_text(json.dumps(
            {'schema': 1, 'ids': {'stand': 1, 'arten': kennungen}, 'texte': {}}))
        (cls.tmp / 'kaputt.json').write_text('{kaputt')
        (cls.tmp / 'ohnekarte.json').write_text(json.dumps(
            {'schema': 1, 'ids': {'stand': jetzt, 'arten': kennungen}, 'texte': {}}))

        cls.ergebnis = json.loads(subprocess.run(
            ['php', '-r', PRUEFUNG, '--', str(cls.tmp)], cwd=ROOT,
            capture_output=True, text=True, check=True).stdout)

        # Ohne Kartennavigation bleibt die Landschaftsgruppe weg.
        (web / 'gebiete-de.js').unlink()
        (cls.tmp / 'ohnekarte.json').write_text(json.dumps(
            {'schema': 1, 'ids': {'stand': jetzt, 'arten': kennungen}, 'texte': {}}))
        cls.ohne_karte = json.loads(subprocess.run(
            ['php', '-r', PRUEFUNG, '--', str(cls.tmp)], cwd=ROOT,
            capture_output=True, text=True, check=True).stdout)['ohneKarte']

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_without_database_the_reading_stays_silent(self):
        self.assertIsNone(self.ergebnis['db'])

    def test_without_any_cache_there_is_no_block(self):
        self.assertEqual(self.ergebnis['leer'], [])

    def test_at_most_five_names_per_group(self):
        gruppen = {g['schluessel']: g for g in self.ergebnis['gefuellt']}
        self.assertEqual(set(gruppen), {'gegenstaende', 'landschaften', 'aufgaben', 'taten'})
        for eintraege in gruppen.values():
            self.assertLessEqual(len(eintraege['eintraege']), 5)

    def test_an_expired_id_is_skipped_and_the_list_is_topped_up(self):
        gegenstaende = {g['schluessel']: g for g in self.ergebnis['gefuellt']}['gegenstaende']
        namen = [e['name'] for e in gegenstaende['eintraege']]
        self.assertEqual(len(namen), 5)
        self.assertNotIn('Ding 1', namen)
        self.assertIn('Ding 5', namen)

    def test_names_link_to_the_public_page_of_the_language(self):
        gegenstaende = {g['schluessel']: g for g in self.ergebnis['gefuellt']}['gegenstaende']
        for eintrag in gegenstaende['eintraege']:
            self.assertRegex(eintrag['url'], r'^/de/gegenstand/700000\d\d/$')

    def test_only_landscapes_are_listed(self):
        landschaften = {g['schluessel']: g for g in self.ergebnis['gefuellt']}['landschaften']
        self.assertEqual([e['name'] for e in landschaften['eintraege']], ['Landschaft A'])

    def test_a_stale_id_list_survives_a_dead_database(self):
        self.assertTrue(self.ergebnis['veraltet'])
        self.assertEqual(len(self.ergebnis['veraltet']), 4)

    def test_a_broken_cache_does_not_break_the_page(self):
        self.assertEqual(self.ergebnis['kaputt'], [])

    def test_without_the_map_navigation_no_landscape_is_shown(self):
        schluessel = {g['schluessel'] for g in self.ohne_karte}
        self.assertNotIn('landschaften', schluessel)
        self.assertTrue(schluessel)

    def test_the_cache_keeps_days_and_names_but_no_counts(self):
        cache = self.ergebnis['cacheNachher']
        self.assertEqual(cache['schema'], 1)
        self.assertIn('ids', cache)
        self.assertIn('texte', cache)
        self.assertNotIn('zahl', json.dumps(cache))
