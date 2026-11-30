import hashlib
import tempfile
import unittest
from pathlib import Path

from tools.cards_only_release import (
    ALLOWED_PATHS,
    build_stand,
    release_plan,
    stand_inputs,
    update_deployment,
)


class CardsOnlyReleaseTest(unittest.TestCase):
    def test_plan_is_exact_and_rejects_expansion_or_omission(self):
        self.assertEqual(release_plan({path: {} for path in ALLOWED_PATHS}),
                         sorted(ALLOWED_PATHS))
        for paths in ({"app.js": {}}, {**{path: {} for path in ALLOWED_PATHS},
                                       "style.css": {}}):
            with self.assertRaises(ValueError):
                release_plan(paths)

    def test_stand_input_inventory_matches_release_rule(self):
        files = {
            "app.js": {}, "stand.js": {}, "index.html": {}, "site.css": {},
            "karten-daten/a.js": {}, "kartenebenen/b.js": {},
            "vorkommen/c.js": {}, "php/src/Router.php": {},
            "karten-daten/skip.css": {}, "other/a.js": {},
        }
        self.assertEqual(stand_inputs(files), [
            "app.js", "karten-daten/a.js", "kartenebenen/b.js",
            "site.css", "vorkommen/c.js",
        ])

    def test_stand_hash_is_path_and_content_sensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.js").write_bytes(b"app")
            (root / "karten-daten").mkdir()
            (root / "karten-daten/a.js").write_bytes(b"data")
            paths = ["app.js", "karten-daten/a.js"]
            digest = hashlib.sha256()
            for rel in paths:
                digest.update(rel.encode())
                digest.update((root / rel).read_bytes())
            self.assertEqual(build_stand(root, paths), digest.hexdigest()[:10])

    def test_deployment_preserves_every_unrelated_hash(self):
        untouched = {"component": "programm", "size": 1, "sha256": "a" * 64}
        deployed = {"schema": 1, "manifest_schema": 1, "components": {
            "programm": {"build": "old", "version": "old",
                         "files": {"unrelated.php": untouched}},
            "assets": {"build": "assets-old", "version": "assets-hash",
                       "files": {"map.webp": {"component": "assets",
                                                "size": 1, "sha256": "b" * 64}}},
        }}
        updates = {path: {"component": "programm", "size": 2,
                          "sha256": "c" * 64} for path in ALLOWED_PATHS}
        result = update_deployment(deployed, updates, "cards-build")
        self.assertEqual(result["components"]["programm"]["files"]["unrelated.php"],
                         untouched)
        self.assertEqual(result["components"]["assets"], deployed["components"]["assets"])
        self.assertEqual(set(result["components"]["programm"]["files"]),
                         {"unrelated.php", *ALLOWED_PATHS})
        with self.assertRaises(ValueError):
            update_deployment(deployed, {"app.js": updates["app.js"]}, "bad")


if __name__ == "__main__":
    unittest.main()
