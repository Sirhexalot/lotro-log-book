# Sichern und Committen des Atlas-Stands

13.12.2026 · Repo `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`,
Zweig `experiment/weltkarte`. Nichts veröffentlicht außer dem Push. Keine Skills,
keine laufenden Server angefasst, keine `~/.cache`-Stände verändert, kein anderes
Repo berührt.

## 1. Bestandsaufnahme vor der Arbeit

`git status --short` zählte 19 Zeilen: 11 geänderte, 8 unversionierte Pfade.

| Pfad | Größe / Inhalt |
|---|---|
| `AGENTS.md`, `docs/fachbereiche/gelaende.md`, `docs/todos/README.md` | geändert |
| `experimente/weltkarte/README.md` + 5 Build-Skripte | geändert |
| `tests/test_gelaende.py`, `tools/build_gelaende.py` | geändert |
| `docs/todos/{boden-diagnose-2026-12-13,objekte-umbau,scene-calibration,shader-und-highres}.md` | neu, 28/8/16/28 KB |
| `tests/{test_boden_leser,test_dekal_export}.py` | neu, 16/8 KB |
| `experimente/weltkarte/3d/` | neu, 246 Dateien, 3,6 MB |
| `.openchamber/screenshots/page-2026-12-13T17-56-29-024.jpg` | 204 KB Sitzungsartefakt |

Nichts davon wurde verworfen, nichts zurückgesetzt, die iCloud-Kopie nicht
angefasst.

## 2. Aufräumen und Prüfen

- Im `3d`-Ordner liegen **keine** Wegwerfdateien: keine `*.log`, `*.tmp`,
  `*.bak`, `*.orig`, `*.part`, keine Konfliktkopien, keine Datei über 1 MB
  außerhalb `__pycache__`. `__pycache__/` und `*.pyc` deckt `.gitignore` bereits.
- Keine Datenstände im Repo: Karten, WebP, Pools, Tile-Pyramiden und
  Objektpakete liegen ausschließlich unter `~/.cache/`; die vorhandenen
  `.gitignore`-Regeln (`Karten*`, `webp/`, `daten/*.json`, `web/erkennung/`, …)
  decken sie. `3d/` selbst enthält nur Quellcode und Doku, keine Daten.
- Neu ausgenommen: `.openchamber/screenshots/` (Sitzungs-Screenshots, kein
  Projektinhalt). Die Workflow-Ablage `.openchamber/workflows/` bleibt bewusst
  versionierbar.

## 3. Tests

Aufruf:

```
python3 -m unittest tests.test_dekal_export tests.test_boden_leser tests.test_gelaende
```

Ergebnis, zweimal gelaufen (vor und nach der Härtung der beiden Leser-Tests):

```
................................Pyramid region 1 base tiles 2
....
----------------------------------------------------------------------
Ran 36 tests in 26.262s

OK
```

36 Tests grün: 20 Boden-Leser, 8 Dekal-Export, 8 Gelände. `test_dekal_export` und
`test_boden_leser` lesen die Client-DATs und den `3d`-Ordner; fehlt eines von
beidem, überspringen sie (vorher fehlte der `FileNotFoundError`-Zweig, ergänzt).
Sonst ist unmittelbar nichts betroffen: `tests/test_gelaende.py` ist der einzige
Test, der `tools/build_gelaende.py` berührt.

## 4. Commits (Reihenfolge, nur genannte Pfade)

| Hash | Aussage | Pfade |
|---|---|---|
| `89771c3` | Record what the client tells about ground, light, water and objects | `AGENTS.md`, `docs/todos/README.md`, 4 neue Befundseiten, neue `atlas-stand-2026-12-13.md` |
| `67929e7` | Name the terrain stand by the content of its tiles | `tools/build_gelaende.py`, `tests/test_gelaende.py`, `docs/fachbereiche/gelaende.md` |
| `58f3181` | Resolve the terrain stand from the cache root in the experiments | `experimente/weltkarte/{README.md,build_ausschnitt,hybrid,mosaik,prototyp}.py`, `prototyp/server.py` |
| `a71ee82` | Check the ground reader and the decal export against the client records | `tests/test_boden_leser.py`, `tests/test_dekal_export.py` |
| `d3a1ed4` | Keep session screenshots out of the repository | `.gitignore` |

Neue Doku: `docs/todos/atlas-stand-2026-12-13.md` (englisch) mit Boden-Leser,
Licht, Sonnenwinkel, Wasser-Aussehen mit Belegen und Grenzen, zweiter Hausfarbe
mit Zahlen, Dekal-Export, Stand auf 8840, offenem Kachelraster, Bewuchs-Regeln mit
den zwei Lücken und der Warteschlange; alle Zahlen aus den Berichten unter
`~/.cache/llb-boden-back/`, keine geschätzt.

## 5. Push

```
git push origin HEAD
To https://github.com/Sirhexalot/lotro-log-book.git
 * [new branch]      HEAD -> experiment/weltkarte
```

`origin/experiment/weltkarte` = `HEAD` = `d3a1ed46f5b74b9ce3f491bd5d6818d19526e2b3`.

## 6. Ausgelassen und warum

- **`experimente/weltkarte/3d/`** (246 Dateien): Der Ordner war während der
  Arbeit durchgehend in Bearbeitung — `probe_raster.js` 22:34, `probe_raster2.js`
  22:43, `probe_deckung.js` in den letzten fünf Minuten vor dem letzten `git add`.
  Nach der Regel wird ein so bewegter Ordner nicht mitcommittet. Er folgt in einem
  zweiten Commit, sobald die mtime-Ruhe da ist. Auch `3d/README.md` bleibt
  dadurch offen, obwohl `experimente/weltkarte/README.md` bereits auf ihn verweist.
- **Die beiden neuen Tests hängen an `3d/`.** Sie laufen hier grün, weil der
  Ordner lokal liegt; auf einem frischen Klon ohne `3d/` überspringen sie, statt
  die Suite zu brechen.
- **Datenstände** (Karten, WebP, Tile-Pyramiden, Objektpools, `~/.cache`) sind
  keine Repo-Inhalte und wurden nicht committet.
- **`~/.cache/llb-welt-neu`, 8840 und die laufenden Server** blieben unberührt;
  der ausgelieferte Stand ist nur dokumentiert.

## 7. Offen nach diesem Lauf

1. `3d/` committen, sobald der zweite Lauf den Ordner verlässt (dann auch
   `3d/README.md` und die dortige Doku prüfen).
2. Danach `README.md` im `3d`-Ordner gegen den Stand abgleichen (Poolformat 11,
   Zweitfarbe, Dekals).
