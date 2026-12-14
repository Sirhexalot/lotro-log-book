# Abschluss „Boden: Bündel und Tempo" (12.12.2026)

Kein Commit, keine Veröffentlichung, kein Bake. Endstand: Paket **Version 12**,
Client mit Fragment-Blende (Tiefenrang), Fernstufe = Radarkarte.

## 1. Voller check_welt auf dem Endstand

`tests`-frei, Playwright: 100 grün, **4 Fehlschläge — alle vorbekannt**:

| Fehlschlag | Wert |
| --- | --- |
| live ground p95 bei 1,5 | 33,4 ms (Budget 19) |
| live ground p95 bei 3 | 33,4 ms |
| live ground p95 bei 8 | 33,4 ms |
| 20 right-button turns (Kamerasteuerung) | „min 0.000 units/frame" |

Kein neuer Fehlschlag. Die ausdrücklich genannten Prüfungen sind grün:

- Schalter-Exklusivität: „live ground is drawn alone, the bake is not allocated"
  (liveDraws 414), „bake mode releases live and draws only the bake",
  „radar mode draws neither live nor bake".
- Weiche Gebietskante: „the live/radar edge has no hard luminance line" —
  max 66,8 / p95 38,2 / Median 5,1 (Grenze: max ≤ max(12, p95×2,5) = 95,5).
- Maske/Deckung: „every referenced albedo layer is uploaded — 111 used, 112
  ready, 0 missing"; „the ground layer resolves all three resolutions over
  HTTP — 806 requests".
- „no console errors" grün.
- GPU im Harness 139 MiB (Budget dort 224), Blöcke 170 bei allen drei Abständen.

## 2. Hineinfliegen 8,0 → 1,5 (Zielpunkt wandert, Abstand schrumpft)

Bilder `~/.cache/llb-boden-back/stufe13/flug-<abstand>.png`, Zahlen aus
`probe-flug.json`:

| Abstand | Aufrufe | GPU | nah/mittel/fern | dunkle Pixel |
| ---: | ---: | ---: | --- | ---: |
| 8,0 | 619 | 101,2 MiB | 32 / 74 / 162 | 0,16 % |
| 6,5 | 755 | 113,1 MiB | 33 / 84 / 114 | 0,51 % |
| 5,2 | 721 | 125,5 MiB | 32 / 69 / 73 | 0,79 % |
| 4,0 | 633 | 130,7 MiB | 34 / 52 / 41 | 0,01 % |
| 3,0 | 497 | 133,4 MiB | 31 / 41 / 21 | 0 % |
| 1,5 | 279 | 137,2 MiB | 22 / 32 / 8 | 0 % |

Kein Aufreißen: „dunkle Pixel" (Lücke = nichts gezeichnet, Seitengrund scheint
durch) bleibt unter 0,8 % und ist an den beiden Nahhalten 0 %.
Feiner Pfad bei Abstand 4,0 über 16 Schritte à 0,2 Einheiten (Blöcke queren die
Mittel-/Ferngrenze): Bilddifferenz zum Vorschritt 25,95…32,89, Median 30,82,
**max/Median 1,07** — kein Sprung, die Reihe läuft glatt.

Offen mit Zahl: die GPU liegt bei 5,2 / 4,0 / 3,0 / 1,5 mit 125,5 / 130,7 / 133,4
/ 137,2 MiB über der 120-MiB-Vorgabe (bei 8,0: 101,2). Ursache sind die nativen
Texturen (56–63) und Masken (~38 MiB) der Nah-/Mittelblöcke; ein Textur-LOD je
Stufe wäre der Hebel. Nicht in diesem Schritt geändert.

## 3. Auslieferung

- Hash repo `experimente/weltkarte/3d/welt/welt.js` =
  `~/.cache/llb-weltkarte-3d/welt/welt.js` =
  **`cbf8e1e93c728504a381a4fcbca5414b09aa7100e38f9177ac3208e69ab50d3e`**;
  die HTTP-Antwort von `/welt.js` hat denselben Hash.
- `manifest.json`: **format 12**, version 12, 1.158 Blöcke, `fern` vorhanden;
  Bündel 52,9 MiB (Median 44.618 B, p95 88.953 B), Fern 2,55 MiB, Paket
  227.739.471 B = 217,2 MiB.
- HTTP 8840: `welt.js` 200 (267.621 B), `manifest.json` 200 (1.042.926 B),
  `bloecke/119_120.pak.bin` 200 (38.123 B) — alle `Cache-Control: no-store`.
- Reload: zwei Reloads laden `welt.js?v=6` jeweils frisch (transferSize 267.921 B,
  encodedBodySize 267.621 B, kein Cache-Treffer) und führen den neuen Stand aus
  (`state.liveFarMode = "radar"`, `setLiveLayers`/`setLiveFarDebug` vorhanden).
  `?v=6` bleibt unverändert — reiner Cache-Buster, die Datei ist neu.
