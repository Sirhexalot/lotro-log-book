# Schritt 1: Basismatrix als Unterlage — Stand 12.12.2026

Kein Commit, keine Veröffentlichung, kein Bake, keine Bake-Neuerzeugung.
Paket **Version 10**, Guard in `welt.js` auf 10. v9 gesichert unter
`~/.cache/llb-weltkarte-3d/welt/liveboden-v9` (480 MB) und der v9-Client unter
`~/.cache/llb-boden-back/stufe9/welt.js.v9`.

## 1. Was gebaut wurde

`build_live_boden.py` liest jetzt `Block.basis` (32×32 u16) und schreibt je Block
`bloecke/<by>_<bx>.basis.bin`: zlib aus 1024 u16 Basismaterial + 1024 u8
Schichtdeckung je Zelle. Median **248 B** je Block, zusammen 0,30 MiB für 1.158
Blöcke.

Die Basismatrix wird gegen die Materialtabelle geprüft: nur wenn alle 1.024
Zellen ein Material der Tabelle nennen, gilt sie. Zwei Innenraum-Records kippen
sonst Fremddaten in die Zellen — **115_119** und **116_117** bekommen deshalb
keine Unterlage (im Manifest als `ohneBasis` geführt).

## 2. Wie gezeichnet wird

`welt.js` baut je Block einen eigenen Indexpuffer über dieselben 33×33-Gitter-
punkte wie die Schichten, mit **derselben Diagonale** (a–d, `(a,b,d)/(a,d,c)`).
Die Unterlage läuft vor den Schichten desselben Blocks und ist voll deckend; ihre
Deckung ist `1 − Schichtdeckung` aus der Basismatrix-Datei. Damit gilt: wo die
Schichten decken, ist sie unsichtbar, wo sie fehlen, steht das Client-Material
statt der Radarkarte.

Abweichung von der Vorgabe, begründet: gezeichnet werden nicht nur „Zellen ohne
Near-Dreiecke", sondern alle Zellen mit `Deckung < 250` — also jede Zelle, in der
die Schichten Lücken lassen. Der Grund ist messbar: die Waldlücke 119_120 hat
24,6 % Fläche ohne Schichtalpha, aber nur 14 Zellen (1,4 %) ohne Dreiecke; die
übrigen 16,2 Prozentpunkte liegen in Zellen *mit* Dreiecken, deren Masken aber
Alpha 0 tragen. Nur die Dreiecksfreiheit zu füllen, hätte zwei Drittel des Lochs
stehen lassen.

Umschalter für die Gegenprobe: `__welt.setLiveBasis(false)` (v9-Bild),
`__welt.setLiveBasisOpaque(false)` (Deckung statt voll deckend).

## 3. Abnahme

Lückenanteil im Bild, gemessen als Anteil der Pixel im projizierten Blockquadrat,
die sich beim Ein-/Ausschalten der Live-Schichten **nicht** ändern (Alpha 0 lässt
den Radarpixel bitgleich):

| Block | Abstand | vorher | nachher |
| --- | ---: | ---: | ---: |
| Wald 119_120 | 1,5 | **28,61 %** | **4,93 %** |
| Wald 119_120 | 3 | 30,61 % | 6,67 % |
| Nachbar 119_119 | 1,5 | 4,94 % | 4,93 % |
| Nachbar 119_119 | 3 | 4,81 % | 4,78 % |

Die 4,93 % beim Nachbarn sind kein Restloch: das projizierte Quadrat enthält
Himmel über dem Geländehorizont, und der ist in beiden Bildern gleich. Nachbarn
und Waldblock landen nach der Änderung auf demselben Restwert — es bleibt also
keine Lücke, die der Nachbar nicht auch hätte.

Naht zum Nachbarblock: Die Höhenproben der gemeinsamen Kante sind **33 von 33
identisch** (0 Abweichung, `120/119 i=0` gegen `119/119 i=32`), und die Unterlage
nutzt dieselben Gitterpunkte und dieselbe Diagonale — es kann keine Kante
entstehen.

Bilder (gleiche Kamera, je vorher/nachher):
`~/.cache/llb-boden-back/stufe10/basis-wald-1.5-{ohne,mit,opak}.png`,
`basis-wald-3-*`, `basis-nachbar-1.5-*`, `basis-uebersicht-8.png`, dazu
Ausschnitte `*-ausschnitt.png` (2×) und `basis-wald-1.5-opak-ausschnitt.png`.

Voll deckend sieht besser aus als die Deckungsblende: mit `1 − Deckung` mischt
sich in Teilzellen die dunkle Radarkarte unter und es entstehen dunkle Fugen
(`basis-wald-1.5-mit-ausschnitt.png`); voll deckend ist die Fläche sauber
(`-opak-ausschnitt.png`). Default ist daher deckend.

## 4. Kosten und Prüflauf

`check_welt.js` gegen v10: **4 Fehlschläge, alle vorbekannt** — 3× Live-p95
(35,4 / 35,2 / 34,1 ms) und 1× Kamerasteuerung („20 right-button turns"). Keine
neuen Fehlschläge, „no console errors" grün. GPU 120,8 MiB.

Hinweis zur Messung: In diesem Lauf streamt der Harness bei allen drei Abständen
nur 166 Blöcke (er zoomt nur, ohne die Kameraposition zu bewegen, und der
Streamer plant nach Position neu). Die Zahlen sind deshalb nicht mit den
Abstands-Zahlen des v9-Berichts vergleichbar; für Schritt 2 wurde eigens ein
Probe gebaut, das die Position erzwingt (`probe_lod.js`, Nudge + `liveReplan`).

## 5. Paket nach Schritt 1

1.158 Blöcke, 145 Texturen, 12.345 Masken, Indizes 43,94 MiB, Masken 267,23 MiB,
Basismatrix 0,30 MiB, gesamt 480,21 MiB, Bauzeit 28 s.
HTTP-Stichprobe: `manifest.json` 200 (1.918.719 B), `bloecke/119_120.basis.bin`
200 (1.140 B), `bloecke/119_119.basis.bin` 200 (252 B).
