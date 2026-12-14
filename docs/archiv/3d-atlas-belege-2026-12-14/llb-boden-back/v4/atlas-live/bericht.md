# Materialboden v4 im laufenden 3D-Atlas

**v4 ist auf [127.0.0.1:8840](http://127.0.0.1:8840/) aktiv.** Radar bleibt der Standard; „Materialboden testen“ lädt erst beim Einschalten die 49 v4-Blöcke.

## Auslieferung und SHA-256

`build_welt.copy_ground()` hat von `~/.cache/llb-boden-back/v4/` nach `~/.cache/llb-weltkarte-3d/welt/boden/r1/` geschrieben. Die höhere Version wurde vom Guard ohne `force` akzeptiert. `boden/version.json` nennt Version 4, diese Quelle, 49 Blöcke und 1024 px. Die vorherigen 49 WebP-Dateien samt Metadaten liegen bytegleich in `boden/r1-v3/`; der alte Versionsstempel liegt als [version-v3.json](version-v3.json) vor.

Alle 49 Ziel-WebP-Dateien und `r1/meta.json` stimmen per SHA-256 mit v4 überein. Für die drei Stichproben stimmen außerdem die über HTTP geladenen Bytes:

| Datei unter `/boden/r1/` | HTTP | Byte | SHA-256, Quelle = Ziel = HTTP |
|---|---:|---:|---|
| `121_116.webp` | 200 | 916836 | `308ceab62846ae8213ab93a31a04241a4e95a8a87002d88bead35db743e0e246` |
| `119_120.webp` | 200 | 861892 | `cb25dbcf0e3ca67fb7b693c09bae929f7bf0918d3646b21c2eb19de428bb234f` |
| `117_119.webp` | 200 | 96600 | `503640cc73bab265bd6149f606e7635390687c7f63d1d50bf8550178ff9f54c5` |

[Auslieferungsdaten](auslieferung.json) · [SHA-256 vorher](sha256-vorher.json) · [SHA-256 nachher](sha256-nachher.json). 414 Dateihashes stimmen überein, darunter `build_boden_v3.py`, die v1-/v2-/v3-Bakes, beide `welt.js` (Quell- und Serve-Kopie) und die v4-Eingabedateien. `atlas-live/` ist neu und gehört nicht zu den Bake-Eingaben.

## Live-Bilder

Aufnahmen direkt aus dem WebGL-Canvas, jeweils 1400 × 1000 px. Gebäude, Bäume, Requisiten und Schatten waren in diesem Browserprofil ausgeblendet, damit der Boden sichtbar bleibt. Bei den Nahansichten ist der Abstand horizontal gemessen; bei der Übersicht ist `cam.dist` auf 8 gesetzt.

| Ansicht | Materialboden aus | Materialboden an | Vergleich |
|---|---|---|---|
| Südwestkante · 1,5 | [Radar](suedwest-1.5-aus.png) | [v4](suedwest-1.5-an.png) | [Radar / v3 / v4](suedwest-1.5-vergleich.png) |
| Südwestkante · 3,0 | [Radar](suedwest-3.0-aus.png) | [v4](suedwest-3.0-an.png) | [Radar / v3 / v4](suedwest-3.0-vergleich.png) |
| `119_120` · 1,5 | [Radar](119_120-1.5-aus.png) | [v4](119_120-1.5-an.png) | [Bildpaar](119_120-1.5-paar.png) |
| `119_120` · 3,0 | [Radar](119_120-3.0-aus.png) | [v4](119_120-3.0-an.png) | [Bildpaar](119_120-3.0-paar.png) |
| Übersicht · 8,0 | [Radar](uebersicht-8.0-aus.png) | [v4](uebersicht-8.0-an.png) | [Bildpaar](uebersicht-8.0-paar.png) |

- **Südwestkante:** Bei 1,5 und 3,0 ist der Fluss bei eingeschaltetem Bake wieder dunkelblau wie im Radar. Der breite graue Streifen aus v3 ist verschwunden; stellenweise bleibt am Ufer ein schmaler heller Materialrand. Im 200 × 240 px großen Streifen der Grenzmessung sinkt die RGB-MAE gegen den jeweiligen Radar-Lauf bei 1,5 von **5,77 auf 3,46**, bei 3,0 von **4,80 auf 3,49**. Die beiden Radar-Läufe sind trotz gleicher Kameraposition nicht pixelgleich (ganzes Bild: 0,22 bzw. 1,60 MAE).
- **`119_120`:** An der früheren Graufläche bleiben in beiden Ansichten Gelände, Bewuchs und Felsstrukturen sichtbar. Der [1:1-Vergleich der Textur](../belege/119_120-1zu1.png) grenzt die eigentliche Fallback-Fläche von der umgebenden Materialtextur ab: 29,864 % des Blocks erhalten dort Radar, der graue Anteil im Kern sinkt von 22,58 % der Blockfläche auf 0,00029 %.
- **Übersicht:** Der Verlauf des Flusses bleibt auch mit Bake sichtbar. Die deutlichsten Unterschiede zwischen an und aus liegen im Stadtbereich: Das Radar enthält dort bereits Gebäude und deren Schatten.

[Kameradaten](aufnahmen.json) · [Bildmessung](bildmessung.json) · [Bake-Bericht mit Wassernachweis](../bericht.md).

## Prüfungen und offene Punkte

- [`check_welt.js`](check-welt.log) auf Port 8840: **83 Prüfungen, alle bestanden**, keine Konsolenfehler. Frisches Browserprofil: Materialboden aus. Einschalten: 49 Texturen geladen. Ausschalten: Ressourcen freigegeben.
- [`check_boden_version.py`](check-boden-version.log): 0 Fehler. Der aktive Guard weist v1, v2 und v3 gegen den ausgelieferten v4-Stand ab.
- In den 49 geprüften Blöcken liegt kein Pixel der ermittelten Materiallücke außerhalb des Fallbacks. Außerhalb des Felds bleibt der Atlas beim Radar; dort wurde die Materialdeckung nicht geprüft. Die Wasserfarbe ist für den belegten Westfluss korrigiert, ohne eigene Wassergeometrie. Andere dunkle Radarflächen wurden nicht als Gewässer eingestuft.
- Keine Atlas-Quelldateien geändert und kein Commit.
*** End Patch
