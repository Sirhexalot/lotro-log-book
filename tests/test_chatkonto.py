"""The chat account store: codes, sessions, quota, history, deletion.

Runs the PHP class against a throwaway directory, so no server and no mail
delivery are needed.
"""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def php(code: str) -> str:
    fertig = subprocess.run(['php', '-r', code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    if fertig.returncode != 0:
        raise AssertionError(fertig.stderr or fertig.stdout)
    return fertig.stdout


def store(tests: str, ordner: str, tag: int = 30, minute: int = 3) -> str:
    return php(
        "require 'vendor/autoload.php';"
        "$k = new Llb\\ChatKonto('%s', ['CHAT_OTP_TESTMODUS' => '1',"
        "'CHAT_MAX_FRAGEN_TAG' => '%d', 'CHAT_MAX_FRAGEN_MINUTE' => '%d',"
        "'CHAT_MAX_GLOBAL_TAG' => '50']);%s" % (ordner, tag, minute, tests))


@unittest.skipUnless((ROOT / 'vendor' / 'autoload.php').is_file(), 'vendor fehlt')
class ChatKontoTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ordner = self.temp.name

    def tearDown(self):
        self.temp.cleanup()

    def test_code_flow_creates_one_account_and_a_session(self):
        aus = store(
            "$a = $k->codeAnfordern('Test@Example.com', '1.2.3.4');"
            "$b = $k->codeBestaetigen('test@example.com', $a['code'], '1.2.3.4', 'Rechner');"
            "$c = $k->codeAnfordern('test@example.com', '1.2.3.4');"
            "$d = $k->codeBestaetigen('test@example.com', $a['code'], '1.2.3.4', 'Rechner');"
            "$u = $k->benutzer($b['token']);"
            "echo json_encode([$a, $b, $c, $d, $u, $k->benutzer(null)]);",
            self.ordner)
        a, b, c, d, u, ohne = json.loads(aus)
        self.assertTrue(a['ok'])
        self.assertRegex(a['code'], r'^\d{6}$')
        self.assertTrue(b['ok'])
        self.assertEqual(u['email'], 'test@example.com')
        self.assertIsNone(ohne)
        # After a successful confirmation the code is gone, so a fresh one is
        # allowed at once; the used code itself never works again.
        self.assertTrue(c['ok'])
        self.assertFalse(d['ok'])

    def test_wrong_code_counts_attempts(self):
        aus = store(
            "$a = $k->codeAnfordern('x@example.com', '1.2.3.4');"
            "$f = [];"
            "foreach ([1,2,3,4,5] as $i) { $f[] = $k->codeBestaetigen('x@example.com', '000000', '1.2.3.4', 'R'); }"
            "$richtig = $k->codeBestaetigen('x@example.com', $a['code'], '1.2.3.4', 'R');"
            "echo json_encode([$f, $richtig]);", self.ordner)
        falsch, richtig = json.loads(aus)
        self.assertEqual([f['grund'] for f in falsch], ['falsch'] * 5)
        self.assertFalse(richtig['ok'])
        self.assertEqual(richtig['grund'], 'versuche')

    def test_quota_counts_minute_and_day(self):
        aus = store(
            "$a = $k->codeAnfordern('q@example.com', '1');"
            "$b = $k->codeBestaetigen('q@example.com', $a['code'], '1', 'R');"
            "$uid = $b['benutzer']['id'];"
            "$r = [];"
            "foreach ([1,2,3] as $i) { $r[] = $k->kontingent($uid); }"
            "$stand = $k->stand($uid);"
            "echo json_encode([$r, $stand]);", self.ordner, tag=2, minute=1)
        antworten, stand = json.loads(aus)
        self.assertEqual([a['ok'] for a in antworten], [True, False, False])
        self.assertEqual(antworten[1]['grund'], 'minute')
        self.assertEqual(stand['n'], 1)
        self.assertEqual(stand['max'], 2)
        self.assertEqual(stand['rest'], 1)

    def test_history_and_account_deletion(self):
        aus = store(
            "$a = $k->codeAnfordern('h@example.com', '1');"
            "$b = $k->codeBestaetigen('h@example.com', $a['code'], '1', 'R');"
            "$uid = $b['benutzer']['id'];"
            "$k->protokolliere($uid, 'Frage eins?', 'Antwort eins', ['search_catalog'],"
            "['ein'=>100,'aus'=>50,'cache'=>0,'cent'=>0.1], 1.5);"
            "$k->protokolliere($uid, 'Frage zwei?', 'Antwort zwei', [],"
            "['ein'=>10,'aus'=>5,'cache'=>0,'cent'=>0.01], 0.5);"
            "$vorher = $k->verlauf($uid);"
            "$k->loescheEintrag($uid, $vorher[0]['id']);"
            "$nachher = $k->verlauf($uid);"
            "$k->loescheKonto($uid);"
            "$weg = $k->benutzer($b['token']);"
            "echo json_encode([$vorher, $nachher, $weg]);", self.ordner)
        vorher, nachher, weg = json.loads(aus)
        self.assertEqual(len(vorher), 2)
        self.assertEqual(vorher[0]['frage'], 'Frage zwei?')  # newest first
        self.assertEqual(len(nachher), 1)
        self.assertEqual(nachher[0]['frage'], 'Frage eins?')
        self.assertIsNone(weg)

    def test_session_cookie_survives_and_logout_ends_it(self):
        aus = store(
            "$a = $k->codeAnfordern('s@example.com', '1');"
            "$b = $k->codeBestaetigen('s@example.com', $a['code'], '1', 'R');"
            "$vorher = $k->benutzer($b['token']);"
            "$k->alleAbmelden($b['benutzer']['id']);"
            "$nachher = $k->benutzer($b['token']);"
            "echo json_encode([$vorher, $nachher]);", self.ordner)
        vorher, nachher = json.loads(aus)
        self.assertIsNotNone(vorher)
        self.assertIsNone(nachher)

    def test_cleanup_drops_expired_codes_and_old_history(self):
        aus = store(
            "$a = $k->codeAnfordern('c@example.com', '1');"
            "$b = $k->codeBestaetigen('c@example.com', $a['code'], '1', 'R');"
            "$uid = $b['benutzer']['id'];"
            "$k->protokolliere($uid, 'alt', 'alt', [], ['ein'=>1,'aus'=>1,'cent'=>0.0], 0.1);"
            "echo json_encode($k->verlauf($uid));", self.ordner)
        self.assertEqual(len(json.loads(aus)), 1)
        log = sorted(Path(self.ordner, 'log').glob('*.jsonl'))[0]
        eintrag = json.loads(log.read_text(encoding='utf-8').splitlines()[0])
        eintrag['zeit'] = 0
        log.write_text(json.dumps(eintrag) + '\n', encoding='utf-8')
        store("$k->aufraeumen(); echo 1;", self.ordner)
        self.assertEqual(log.read_text(encoding='utf-8').strip(), '')


if __name__ == '__main__':
    unittest.main()
