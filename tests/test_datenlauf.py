"""The data-run gate: new client archives, grouped by what they can change."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'datenlauf', ROOT / 'tools' / 'datenlauf.py')
datenlauf = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(datenlauf)


class DatenlaufTest(unittest.TestCase):
    def client(self, dateien: dict[str, int]) -> Path:
        ordner = Path(self.tmp.name) / 'client'
        ordner.mkdir(exist_ok=True)
        for name, groesse in dateien.items():
            (ordner / name).write_bytes(b'x' * groesse)
        return ordner

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.stand = Path(self.tmp.name) / 'stand.json'
        self.original = (datenlauf.STAND, datenlauf.CLIENT_DATEI)
        datenlauf.STAND = self.stand
        datenlauf.CLIENT_DATEI = Path(self.tmp.name) / 'client.txt'

    def tearDown(self):
        datenlauf.STAND, datenlauf.CLIENT_DATEI = self.original

    def test_groups_separate_content_images_and_graphics(self):
        self.assertEqual(datenlauf.gruppe('client_gamelogic.dat'), 'inhalt')
        self.assertEqual(datenlauf.gruppe('client_local_FR.dat'), 'inhalt')
        self.assertEqual(datenlauf.gruppe('client_map_3.dat'), 'bilder')
        self.assertEqual(datenlauf.gruppe('client_cell_1.dat'), 'bilder')
        self.assertEqual(datenlauf.gruppe('client_highres_aux_2.datx'), 'grafik')
        self.assertEqual(datenlauf.gruppe('client_sound.dat'), 'grafik')

    def test_stamp_is_size_and_time_per_archive(self):
        ordner = self.client({'client_gamelogic.dat': 3})
        stand = datenlauf.stamp(ordner)
        self.assertEqual(sorted(stand), ['client_gamelogic.dat'])
        self.assertEqual(stand['client_gamelogic.dat'][0], 3)

    def test_changed_archive_is_detected_by_size(self):
        alt = {'a.dat': [1, 2]}
        self.assertEqual(datenlauf.neu(alt, {'a.dat': [2, 2]}), {'a.dat': [2, 2]})
        self.assertEqual(datenlauf.neu(alt, {'a.dat': [1, 2]}), {})

    def test_a_vanished_archive_counts_as_changed(self):
        self.assertEqual(datenlauf.neu({'a.dat': [1, 1]}, {}), {'a.dat': [0, 0]})

    def test_graphics_only_patch_needs_no_run(self):
        ordner = self.client({'client_gamelogic.dat': 2, 'client_highres.dat': 4})
        stand = datenlauf.befund(str(ordner))
        datenlauf.schreiben({'client': str(ordner), 'archives': stand['jetzt']})
        (ordner / 'client_highres.dat').write_bytes(b'x' * 8)
        befund = datenlauf.befund(str(ordner))
        self.assertEqual(befund['gruppen'], ['grafik'])
        self.assertEqual(datenlauf.befehl_pruefen(Fehlend(str(ordner))), 1)

    def test_content_patch_opens_the_run(self):
        ordner = self.client({'client_gamelogic.dat': 2})
        datenlauf.schreiben({'client': str(ordner), 'archives': datenlauf.stamp(ordner)})
        (ordner / 'client_gamelogic.dat').write_bytes(b'x' * 5)
        self.assertEqual(datenlauf.befehl_pruefen(Fehlend(str(ordner))), 0)

    def test_without_a_baseline_nothing_is_called_new(self):
        ordner = self.client({'client_gamelogic.dat': 2})
        self.assertEqual(datenlauf.befehl_pruefen(Fehlend(str(ordner))), 1)


class Fehlend:
    """The argparse namespace `pruefen` needs, without the parser."""

    def __init__(self, client):
        self.client = client
        self.leise = False


if __name__ == '__main__':
    unittest.main()
