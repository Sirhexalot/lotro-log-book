"""The deed build reads a finished catalogue and never replaces a newer one.

11.12.2026: `tools/build_taten_daten.py` built the shared neutral catalogue
itself with inputs pinned to 03.11./07.12. and overwrote the 09.12. build of the
data run: 9.051 instead of 9.056 unique landscape quests, moved quest paths, a
wrong epic assignment. The guard below is the regression test for that case.
"""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'build_taten_daten', ROOT / 'tools' / 'build_taten_daten.py')
taten = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(taten)


class TatenDatenTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.basis = Path(self.tmp.name)
        self.katalog = self.basis / 'katalog'
        self.katalog.mkdir()
        self.datei = self.katalog / 'catalogue.json'
        self.datei.write_text('{"kind": "catalogue"}\n', encoding='utf-8')
        self.eingaben = self.basis / 'full-dat-en-de-fr-2026-12-09'
        self.eingaben.mkdir()
        (self.eingaben / 'quests.json').write_text('{}\n', encoding='utf-8')

    def zeit(self, pfad: Path, stempel: float) -> None:
        for datei in [pfad, *[p for p in pfad.rglob('*') if p.is_file()]]:
            os.utime(datei, (stempel, stempel))

    def test_refuses_to_replace_a_catalogue_newer_than_its_inputs(self):
        self.zeit(self.eingaben, 1_767_000_000)     # 03.11.2026
        self.zeit(self.datei, 1_767_300_000)        # the 09.12. build
        with self.assertRaises(SystemExit) as fehler:
            taten.pruefe_neubau(self.katalog, {'export': self.eingaben})
        self.assertIn('refusing to rebuild', str(fehler.exception))
        self.assertEqual(self.datei.read_text(encoding='utf-8'),
                         '{"kind": "catalogue"}\n')

    def test_rebuilds_when_the_inputs_are_newer(self):
        self.zeit(self.datei, 1_767_000_000)
        self.zeit(self.eingaben, 1_767_300_000)
        self.assertIsNone(taten.pruefe_neubau(self.katalog, {'export': self.eingaben}))

    def test_missing_catalogue_needs_no_guard(self):
        self.datei.unlink()
        self.assertIsNone(taten.pruefe_neubau(self.katalog, {'export': self.eingaben}))

    def test_plain_run_writes_deeds_only(self):
        aufrufe = []
        with mock.patch.object(taten.subprocess, 'run',
                               side_effect=lambda command, **rest: aufrufe.append(command)):
            self.assertEqual(taten.main(['--katalog', str(self.katalog)]), 0)
        self.assertEqual(len(aufrufe), 3)
        for command, sprache in zip(aufrufe, taten.SPRACHEN):
            self.assertEqual(command[1], str(ROOT / 'build_daten.py'))
            self.assertIn('--art', command)
            self.assertEqual(command[command.index('--art') + 1], 'taten')
            self.assertEqual(command[command.index('--sprache') + 1], sprache)
        self.assertEqual(self.datei.read_text(encoding='utf-8'), '{"kind": "catalogue"}\n')
        self.assertEqual(sorted(p.name for p in self.katalog.iterdir()), ['catalogue.json'])

    def test_export_without_rebuild_is_refused(self):
        with mock.patch.object(taten.subprocess, 'run') as lauf:
            with self.assertRaises(SystemExit):
                taten.main(['--katalog', str(self.katalog), '--export', str(self.eingaben)])
        lauf.assert_not_called()


if __name__ == '__main__':
    unittest.main()
