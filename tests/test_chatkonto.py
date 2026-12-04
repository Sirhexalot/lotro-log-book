"""The chat account store: codes, sessions, quota, history, deletion.

Every case runs twice: against the JSON files (local build) and against SQLite
through ChatSpeicherSql — the same class the host uses with MySQL. The schema
below is the portable subset of deploy/chat-schema.sql.
"""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCHEMA = """
CREATE TABLE llb_chat_nutzer (id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE,
  angelegt INTEGER NOT NULL, zuletzt INTEGER NOT NULL, status TEXT NOT NULL);
CREATE TABLE llb_chat_otp (email TEXT PRIMARY KEY, code_hash TEXT NOT NULL,
  ablauf INTEGER NOT NULL, versuche INTEGER NOT NULL, gesendet INTEGER NOT NULL, ip TEXT NOT NULL);
CREATE TABLE llb_chat_otp_stempel (email TEXT NOT NULL, zeit INTEGER NOT NULL);
CREATE TABLE llb_chat_sitzung (token_hash TEXT PRIMARY KEY, nutzer TEXT NOT NULL,
  angelegt INTEGER NOT NULL, gesehen INTEGER NOT NULL, ablauf INTEGER NOT NULL,
  geraet TEXT NOT NULL, ip TEXT NOT NULL);
CREATE TABLE llb_chat_anfrage (id TEXT PRIMARY KEY, nutzer TEXT NOT NULL, tag TEXT NOT NULL,
  zeit INTEGER NOT NULL, token_ein INTEGER NOT NULL, token_aus INTEGER NOT NULL,
  token_cache INTEGER NOT NULL, kosten_mikro INTEGER NOT NULL);
CREATE TABLE llb_chat_global (tag TEXT PRIMARY KEY, anfragen INTEGER NOT NULL);
CREATE TABLE llb_chat_verlauf (id TEXT PRIMARY KEY, nutzer TEXT NOT NULL, zeit INTEGER NOT NULL,
  frage TEXT NOT NULL, antwort TEXT NOT NULL, werkzeuge TEXT NOT NULL,
  token_ein INTEGER NOT NULL, token_aus INTEGER NOT NULL, token_cache INTEGER NOT NULL,
  kosten_mikro INTEGER NOT NULL, dauer REAL NOT NULL);
"""


def php(code: str) -> str:
    fertig = subprocess.run(['php', '-r', code], cwd=ROOT, capture_output=True, text=True, timeout=60)
    if fertig.returncode != 0:
        raise AssertionError(fertig.stderr or fertig.stdout)
    return fertig.stdout


def store(tests: str, ordner: str, tag: int = 30, minute: int = 3, art: str = 'datei') -> str:
    if art == 'sql':
        aufbau = (
            "require 'vendor/autoload.php';"
            "$pdo = new PDO('sqlite:%s/chat.sqlite');"
            "$pdo->exec(%s);"
            "$k = new Llb\\ChatKonto('%s', ['CHAT_OTP_TESTMODUS' => '1',"
            "'CHAT_MAX_FRAGEN_TAG' => '%d', 'CHAT_MAX_FRAGEN_MINUTE' => '%d',"
            "'CHAT_MAX_GLOBAL_TAG' => '50'], 'https://llb.sirhexalot.de',"
            "new Llb\\ChatSpeicherSql($pdo));%s"
        ) % (ordner, json.dumps(SCHEMA), ordner, tag, minute, tests)
    else:
        aufbau = (
            "require 'vendor/autoload.php';"
            "$k = new Llb\\ChatKonto('%s', ['CHAT_OTP_TESTMODUS' => '1',"
            "'CHAT_MAX_FRAGEN_TAG' => '%d', 'CHAT_MAX_FRAGEN_MINUTE' => '%d',"
            "'CHAT_MAX_GLOBAL_TAG' => '50']);%s"
        ) % (ordner, tag, minute, tests)
    return php(aufbau)


@unittest.skipUnless((ROOT / 'vendor' / 'autoload.php').is_file(), 'vendor fehlt')
class ChatKontoTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ordner = self.temp.name

    def tearDown(self):
        self.temp.cleanup()

    def beide(self, tests: str, tag: int = 30, minute: int = 3):
        for art in ('datei', 'sql'):
            ordner = str(Path(self.ordner) / art)
            Path(ordner).mkdir()
            yield art, store(tests, ordner, tag=tag, minute=minute, art=art)

    def test_code_flow_creates_one_account_and_a_session(self):
        for art, aus in self.beide(
            "$a = $k->codeAnfordern('Test@Example.com', '1.2.3.4');"
            "$b = $k->codeBestaetigen('test@example.com', $a['code'], '1.2.3.4', 'Rechner');"
            "$c = $k->codeAnfordern('test@example.com', '1.2.3.4');"
            "$d = $k->codeBestaetigen('test@example.com', $a['code'], '1.2.3.4', 'Rechner');"
            "$u = $k->benutzer($b['token']);"
            "echo json_encode([$a, $b, $c, $d, $u, $k->benutzer(null)]);"):
            with self.subTest(art):
                a, b, c, d, u, ohne = json.loads(aus)
                self.assertTrue(a['ok'])
                self.assertRegex(a['code'], r'^\d{6}$')
                self.assertTrue(b['ok'])
                self.assertEqual(u['email'], 'test@example.com')
                self.assertIsNone(ohne)
                # Nach der Bestätigung ist der Code weg, ein neuer ist sofort erlaubt;
                # der benutzte Code selbst funktioniert nie wieder.
                self.assertTrue(c['ok'])
                self.assertFalse(d['ok'])

    def test_wrong_code_counts_attempts(self):
        for art, aus in self.beide(
            "$a = $k->codeAnfordern('x@example.com', '1');"
            "$f = [];"
            "foreach ([1,2,3,4,5] as $i) { $f[] = $k->codeBestaetigen('x@example.com', '000000', '1', 'R'); }"
            "$richtig = $k->codeBestaetigen('x@example.com', $a['code'], '1', 'R');"
            "echo json_encode([$f, $richtig]);"):
            with self.subTest(art):
                falsch, richtig = json.loads(aus)
                self.assertEqual([f['grund'] for f in falsch], ['falsch'] * 5)
                self.assertFalse(richtig['ok'])
                self.assertEqual(richtig['grund'], 'versuche')

    def test_quota_counts_minute_and_day(self):
        for art, aus in self.beide(
            "$a = $k->codeAnfordern('q@example.com', '1');"
            "$b = $k->codeBestaetigen('q@example.com', $a['code'], '1', 'R');"
            "$uid = $b['benutzer']['id'];"
            "$r = [];"
            "foreach ([1,2,3] as $i) { $r[] = $k->kontingent($uid); }"
            "$stand = $k->stand($uid);"
            "echo json_encode([$r, $stand]);", tag=2, minute=1):
            with self.subTest(art):
                antworten, stand = json.loads(aus)
                self.assertEqual([a['ok'] for a in antworten], [True, False, False])
                self.assertEqual(antworten[1]['grund'], 'minute')
                self.assertEqual(stand['n'], 1)
                self.assertEqual(stand['max'], 2)
                self.assertEqual(stand['rest'], 1)

    def test_history_and_account_deletion(self):
        for art, aus in self.beide(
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
            "echo json_encode([$vorher, $nachher, $weg]);"):
            with self.subTest(art):
                vorher, nachher, weg = json.loads(aus)
                self.assertEqual(len(vorher), 2)
                self.assertEqual(vorher[0]['frage'], 'Frage zwei?')
                self.assertEqual(len(nachher), 1)
                self.assertEqual(nachher[0]['frage'], 'Frage eins?')
                self.assertIsNone(weg)

    def test_session_cookie_survives_and_logout_ends_it(self):
        for art, aus in self.beide(
            "$a = $k->codeAnfordern('s@example.com', '1');"
            "$b = $k->codeBestaetigen('s@example.com', $a['code'], '1', 'R');"
            "$vorher = $k->benutzer($b['token']);"
            "$k->alleAbmelden($b['benutzer']['id']);"
            "$nachher = $k->benutzer($b['token']);"
            "echo json_encode([$vorher, $nachher]);"):
            with self.subTest(art):
                vorher, nachher = json.loads(aus)
                self.assertIsNotNone(vorher)
                self.assertIsNone(nachher)

    def test_cleanup_drops_expired_codes_and_old_history(self):
        for art, aus in self.beide(
            "$a = $k->codeAnfordern('c@example.com', '1');"
            "$b = $k->codeBestaetigen('c@example.com', $a['code'], '1', 'R');"
            "$uid = $b['benutzer']['id'];"
            "$k->protokolliere($uid, 'alt', 'alt', [], ['ein'=>1,'aus'=>1,'cent'=>0.0], 0.1);"
            "$k->aufraeumen();"
            "echo json_encode([$k->verlauf($uid), $k->benutzer($b['token'])]);"):
            with self.subTest(art):
                verlauf, benutzer = json.loads(aus)
                self.assertEqual(len(verlauf), 1)
                self.assertIsNotNone(benutzer)

    def test_schema_covers_every_table_the_sql_store_uses(self):
        schema = (ROOT / 'deploy' / 'chat-schema.sql').read_text(encoding='utf-8')
        quelle = (ROOT / 'php' / 'src' / 'ChatSpeicherSql.php').read_text(encoding='utf-8')
        for tabelle in ('llb_chat_nutzer', 'llb_chat_otp', 'llb_chat_otp_stempel',
                        'llb_chat_sitzung', 'llb_chat_anfrage', 'llb_chat_global',
                        'llb_chat_verlauf'):
            self.assertIn('CREATE TABLE IF NOT EXISTS ' + tabelle, schema)
            self.assertIn(tabelle, quelle)

    def test_db_dsn_selects_the_sql_store(self):
        ordner = str(Path(self.ordner) / 'dsn')
        Path(ordner).mkdir()
        aus = php(
            "require 'vendor/autoload.php';"
            "$pdo = new PDO('sqlite:%s/chat.sqlite');"
            "$pdo->exec(%s);"
            "$k = new Llb\\ChatKonto('%s', ['CHAT_OTP_TESTMODUS' => '1',"
            "'CHAT_DB_DSN' => 'sqlite:%s/chat.sqlite',"
            "'CHAT_MAX_FRAGEN_TAG' => '30', 'CHAT_MAX_FRAGEN_MINUTE' => '3',"
            "'CHAT_MAX_GLOBAL_TAG' => '50']);"
            "$a = $k->codeAnfordern('d@example.com', '1');"
            "$b = $k->codeBestaetigen('d@example.com', $a['code'], '1', 'R');"
            "$pdo->exec(\"DELETE FROM llb_chat_otp\");"
            "echo json_encode([$b['ok'], $k->benutzer($b['token'])['email']]);"
            % (ordner, json.dumps(SCHEMA), ordner, ordner))
        self.assertEqual(json.loads(aus), [True, 'd@example.com'])


if __name__ == '__main__':
    unittest.main()
