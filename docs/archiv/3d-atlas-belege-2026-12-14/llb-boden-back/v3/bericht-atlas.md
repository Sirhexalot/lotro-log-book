# Atlas: v3 ausgeliefert, Rückschritt im Bau gesperrt

Stand 12.12.2026. Ausgeliefert wird der Boden-Bake v3 in die lokale
Welt-Vorschau (Port 8840). Der Schalter **„Materialboden testen“ bleibt
Standard aus**; es wurde kein Code im Viewer geändert (`welt.js` unberührt).

## 1. Auslieferung

| | |
| --- | --- |
| Quelle | `~/.cache/llb-boden-back/v3/r1/` — 49 WebP à 1024 px + `meta.json` |
| Ziel | `~/.cache/llb-weltkarte-3d/welt/boden/r1/` |
| Sicherung des vorherigen Stands | `~/.cache/llb-weltkarte-3d/welt/boden/r1-v1/` (49 WebP + `meta.json`, das war v1) |
| Versionsstempel | `~/.cache/llb-weltkarte-3d/welt/boden/version.json` |

```json
{"version": 3, "source": "/Users/adrian/.cache/llb-boden-back/v3",
 "blocks": 49, "resolution": 1024, "written": "2026-12-12T02:48:37+01:00"}
```

Geschrieben wurde der Ordner mit `build_welt.copy_ground(v3, ziel)`, also
genau dem Weg, den ein Bau nimmt — nicht per `cp`.

### Prüfungen nach dem Kopieren

SHA-256, drei Stichproben, Platte gegen Quelle:

| Block | SHA-256 |
| --- | --- |
| `119_117.webp` | `3d92381a33141beb9cabad0594c2df2a9bf3d1d01c3b8d906747c9639e11ecc9` |
| `117_119.webp` | `503640cc73bab265bd6149f606e7635390687c7f63d1d50bf8550178ff9f54c5` |
| `118_119.webp` | `5343331fe8a59f281966c5df49ec1e3c6f73b6a0fe3442ecd99a934f1a246372` |

`meta.json` ist byte-gleich zur Quelle:
`83b3828337cc01e98ed51ce5b922ee2590ec62581bce5c991b852b16d627c70a`.

HTTP auf `127.0.0.1:8840/boden/r1/<block>.webp`: alle drei **200**, der
SHA-256 des ausgelieferten Bytes ist identisch mit der Platte (Server und
Platte stimmen überein). `/` antwortet 200; `meta.json` → `ground`:
Region 1, Auflösung 1024, **49 Blöcke**.

## 2. Ursache und Schutz

**Ursache.** `build_welt.py` nimmt für `--boden` standardmäßig
`~/.cache/llb-boden-back` — das ist der **v1**-Bake. `copy_ground()` hat
diesen Ordner bedingungslos nach `welt/boden/r1` kopiert. Ein gewöhnlicher
`build_welt.py`-Lauf nach der v2-Auslieferung hat damit v1 über v2 gelegt,
ohne Warnung. Genau das hat die Vorschau auf v1 zurückgeworfen.

**Schutz.** Der ausgelieferte Ordner führt jetzt `boden/version.json`.
`copy_ground()` liest die Version der neuen Bake (Feld `version` in der
`meta.json`, sonst der Ordnername `vN`, sonst 1) und bricht ab, wenn sie
kleiner ist als die ausgelieferte — **bevor** irgendetwas geschrieben wird
(`ground_guard()` läuft am Anfang von `main`, nicht erst beim Kopieren):

```
Boden-Bake v1 aus /Users/adrian/.cache/llb-boden-back würde den ausgelieferten
v3-Boden in .../welt/boden/r1 überschreiben. Nichts geschrieben. Mit --boden
<pfad> die gewünschte Fassung wählen (v2: …/v2, v3: …/v3) oder mit
--boden-erzwingen bewusst zurückgehen.
```

Neue Optionen: `--boden <pfad>` (unverändert, jetzt mit Hinweis),
`--boden-version N` (überschreibt die abgeleitete Version),
`--boden-erzwingen` (bewusster Rückschritt, mit WARNUNG). Eine gleiche oder
höhere Version läuft normal durch.

**Beleg im Testziel, nicht am echten Ziel:** `check_boden_version.py` legt
ein Wegwerf-Ziel an, kopiert v3, versucht v1, prüft, dass der Abbruch kommt
und die Datei unverändert bleibt, prüft den frühen Guard, den erzwungenen
Rückschritt, v2 nach v1, v3 erneut und die explizite Version. Ergebnis:
**10 Prüfungen, 0 Fehler**.

## 3. Live-Bilder (Port 8840)

`~/.cache/llb-boden-back/v3/atlas-live/`, je Ansicht einmal **ohne** Schalter
(Radar, Standard) und einmal **mit** (v3). Kamera 1440×1000, Bree
(`-51.22/-30.64`) bzw. Weg-und-Gras-Stelle westlich von Bree
(`-53.66/-30.10`):

| Bild | Abstand | Boden |
| --- | --- | --- |
| `bree-1.5-radar.png` / `bree-1.5-v3.png` | 1,5 | – / v3 |
| `bree-3.0-radar.png` / `bree-3.0-v3.png` | 3,0 | – / v3 |
| `bree-9.0-radar.png` / `bree-9.0-v3.png` | 9,0 | – / v3 |
| `weg-gras-1.5-radar.png` / `weg-gras-1.5-v3.png` | 1,5 | – / v3 |
| `weg-gras-3.0-radar.png` / `weg-gras-3.0-v3.png` | 3,0 | – / v3 |

In jeder v3-Aufnahme lud der Schalter **49 Blöcke** und zeichnete sie
(8–28 Boden-Draws je Bild); in den Radar-Aufnahmen ist die Schicht `null`
und 0 Draws. Der Schalter startet aus (`aria-pressed="false"`), bleibt nach
dem Einschalten an und gibt die Texturen beim Ausschalten wieder frei.

## 4. Wirkung im Bild gegen Radar

Gemessen auf genau den Pixeln, an denen sich die beiden Aufnahmen
unterscheiden — das sind die Flächen, auf denen der Boden die Radar-Textur
ersetzt (Bäume, Häuser und Marker liegen in beiden Bildern gleich darüber):

| Ansicht | Bodenfläche | Sättigung Radar | Sättigung v3 | Streuung Radar | Streuung v3 | großflächig Radar | großflächig v3 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bree 1,5 | 28,1 % | 0,407 | 0,407 | 0,128 | 0,147 | 0,087 | 0,087 |
| Bree 3,0 | 39,1 % | 0,436 | 0,445 | 0,128 | 0,128 | 0,089 | 0,086 |
| Bree 9,0 | 5,5 % | 0,416 | 0,409 | 0,138 | 0,134 | 0,079 | 0,077 |
| Weg/Gras 1,5 | 44,3 % | 0,506 | 0,489 | 0,131 | 0,187 | 0,077 | 0,103 |
| Weg/Gras 3,0 | 32,6 % | 0,463 | 0,465 | 0,145 | 0,177 | 0,100 | 0,103 |

„Großflächig“ ist die Streuung der geglätteten Sättigung (Gauss 25 px) und
damit das Maß für Gleichförmigkeit.

- **Sättigung:** v3 liegt bis auf 0,017 (3–4 %) am Radar; die mittlere
  Sättigung ist also nicht mehr der Ausreißer, der sie in v1 war.
- **Gleichförmigkeit:** die großflächige Streuung ist praktisch gleich
  (0,077–0,103 gegen 0,077–0,100) — die Felder haben dieselbe
  Fleckenbildung wie die Vorlage, nicht die eine flache Fläche.
- **Nah:** die feine Streuung liegt in v3 höher (0,187 gegen 0,131 im
  Weg/Gras-Bild bei 1,5), weil der Radar als 200-px-Vorschau glättet, der
  Bake aber die Materialzeichnung zeigt. Das ist die gewollte
  Materialdetailschicht, nicht ein Farbsprung.
- Bei 9,0 Einheiten ersetzt der Boden nur 5,5 % des Bildes; dort tragen
  Bäume, Häuser und Ferne den Rest. Die Paare bleiben trotzdem vergleichbar.

## 5. Stand der Prüfungen

- `check_welt.js` (8840): **83 ok, 0 Fehler**. Der Schalter ist weiter
  Standard aus (eigene Prüfung), die Bodenschicht lädt alle 49 Bree-Blöcke
  und gibt sie wieder frei.
  Der erste Lauf hatte einen Ausreißer bei der Bildrate (p95 31,3 ms statt
  19 ms Budget, ohne Objekte 18,1 ms) — der zweite Lauf direkt danach:
  18,2 ms gegen 18,1 ms, alles grün. Der Ausreißer war Last, kein
  Codeunterschied; an `welt.js`, `serve_welt.py` und den Objekten wurde in
  dieser Arbeit nichts geändert.
- `check_boden_version.py`: 10 Prüfungen, 0 Fehler (Schutz, Testziel).
- `check_boden_live.js`: 10 Aufnahmen, Boden in allen v3-Bildern geladen.

## 6. Offene Punkte

- Die Bake-Version kommt aus dem Ordnernamen (`v2`, `v3`) oder aus einem
  `version`-Feld der `meta.json`; künftige Bakes sollten das Feld selbst
  schreiben, dann ist die Ableitung nicht mehr an den Ordnernamen gebunden.
- Ein `build_welt.py` ohne `--boden` bricht jetzt ab, solange v3 ausgeliefert
  ist. Das ist gewollt; für einen regulären Neubau `--boden …/v3` mitgeben.
- Die Bildrate-Prüfung in `check_welt.js` ist lastabhängig (siehe oben); sie
  gehört bei parallelen Prüfläufen wiederholt.
