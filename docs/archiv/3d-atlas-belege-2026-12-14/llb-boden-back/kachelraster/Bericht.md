# Kachelraster im Live-Boden: Messung, Ursache und Fix (13./14.12.2026)

**Ergebnis vorab.** Das helle Kachelraster ist **kein** Cache-, Filter-, Mip- oder
Ringproblem. Es sind zwei belegte Ursachen:

1. **Rang-Ausblendung im Nahbereich.** Die unteren Schichten eines Blocks werden
   ab 1,2 Atlas-Einheiten Abstand ausgeblendet, obwohl der Nahbereich bis 2,6
   reicht. Sie tragen dort den Boden; übrig bleiben die drei obersten Schichten
   (Fels/Klippen), der Boden fällt aus und das Radar-Bild scheint durch.
   **Behoben** mit einer Zeile in `welt.js` (`fade = [NEAR_AB, FERN_AB]`),
   **Draws und Dreiecke unverändert**, Grassfarbe unverändert.
   Messung: Hochpass quer zur Kante an der Messkante von **28,55 auf 1,73**
   (−94 %), Kantensprung **60,1 auf 14,1** Stufen, Abdeckung 0,63 → 0,79,
   Blöcke unter 0,95 Abdeckung 20 → 8 (alle verbleibenden sind Mittelblocks).
2. **Mitteldarstellung wählt die falschen drei Schichten.** `liveMiddleRows()`
   nimmt die drei Schichten mit der **größten Tiefe** – das sind die zuletzt
   gezeichneten Überlagerungen (Klippen `11/12/13`, Fels `25/190/193`), nicht
   der Boden (`0/1/2/3`, Tiefe 2–15). Ein Mittelblock zeichnet damit 88–296
   statt ~4.000 Dreiecke Boden und zeigt fast vollständig das Radar-Bild; die
   Kante ist eine **Stufe zwischen zwei Blöcken** (10 %→90 % in **4 px**), keine
   1-px-Linie und kein 5–20-px-Band.
   **Nicht behoben:** die kleinste richtige Auswahl („nach Fläche“,
   `liveMidWahl = 'flaeche'`, im Code vorhanden) kostet **+98.512
   Bodendreiecke** (+43 %) bei Abstand 4 – das verletzt „Draws/Dreiecke
   unverändert“. Zahlen und Entscheidungsbedarf unten.

Nichts committet, nichts hochgeladen. Port 8840 unberührt (nur gelesen), eigene
APFS-Kopie `~/.cache/llb-raster/welt`, eigener Server **8872**. Die Ports
8843/8844/8860/8861/8870 wurden nicht angefasst.

## 1. Stand, Aufbau, Reproduktion

| | Wert |
|---|---|
| Auslieferung 8840 | `welt.js` `c5eaa68d…`, Pool-Format 12, `~/.cache/llb-welt-neu` |
| Kopie 8872 | APFS-Klon `cp -cR` → `~/.cache/llb-raster/welt`, gleiche Bytes |
| Repo-Quelle | `experimente/weltkarte/3d/welt/welt.js`, nach Fix `26d2020d…` (node --check ok) |
| Kamera Beleg | Ziel `(−50,4363; −28,1375)`, yaw 0,40, pitch 0,95, dist 2,5, lift 0,6 |
| Bild | Canvas 1.440 × 1.000, DPR 1, Chromium/ANGLE Metal |
| Block | 0,8 Atlas-Einheiten = 33 × 33 Höhenwerte (`welt.js:312`) |

Sonden (alle neu, im Repo unter `experimente/weltkarte/3d/`):
`probe_raster2.js` (feste Kamera, Umschalter, Geometrie-JSON),
`probe_deckung.js` (Deckungsbild: Live-Fragmente weiß, Radar schwarz),
`probe_fade.js` / `probe_fix.js` (die beiden Kandidaten, je vorher/nachher),
`probe_tier.js` (Nah rot / Mittel grün), `probe_fahrt2.js` (Fahrt 1,5→8),
`probe_perf2.js` (gepaarte Bildrate 8840 gegen 8872).
Auswertung: `messung2.py` (Projektion mit der MVP und den Blockhöhen wie
`auswertung.py` vom 12.12.), `kanten_messung.py` (nur Gras-Pixel),
`deckung_messung.py` (Abdeckung je Block).

Alle Weltpunkte werden mit der **echten** MVP-Matrix und den **echten** 33×33-
Höhen projiziert; die Kanten liegen damit auf dem gerenderten Blockgitter, nicht
auf einer geschätzten Fläche.

## 2. Messung an der Kante (Schritt 1 des Auftrags)

Messkante: Blockgrenze `by = 121 → 122` bei `bx = 117,5`, Weltkante
`z = −26,8`; Bildpunkt **(1191, 100)** im Deckungsbild, 563 in der Draufsicht.
Kein Objekt im Bild, nur Boden.

**Deckungsprofil quer zur Kante** (0 = Radar, 1 = Live-Boden, Pixel t = −40…+40):

```
0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00
0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00
0.00 0.00 0.00 0.00 0.00 0.01 0.02 0.22 0.35 0.42 0.85 1.00 1.00 1.00 1.00
1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 1.00 0.98 1.00 1.00
1.00 1.00 1.00 1.00 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99 0.99
1.00 0.99 0.99 0.99 0.99 0.99
```

Beide Seiten sind **flach** (0,00 bzw. 1,00), der Übergang 10 %→90 % dauert
**4 px**. Das ist eine **Stufe zwischen zwei Blöcken**, weder eine 1-px-Linie
noch ein 5–20-px-Band und kein Mip-Sprung. Die 4 px sind die Projektion der
Blockkante selbst.

**Helligkeitsprofil quer zur selben Kante** (Luminanz, ±30 px, Draufsicht ohne
Objekte):

| Zustand | Profil (Pixelreihe) | Sprung | Hochpass ±20 px | innen |
|---|---|---|---|---|
| vorher | `131 46 108 93 33 64 90 81 68 73 87 72 50 57 43 78 78 59 91 98 77 70 89 51 81 72 117 99 57 51 114 131 70 53 138 62 117 111 48 105 117 74 74 98 73 52 95 54 69 59 38 54 136 75 82 76 68 55 56 94` | −2,1 | **28,55** | 34,60 |
| nachher | `84 83 85 84 83 80 78 79 81 78 73 72 70 70 67 68 68 71 75 71 70 67 73 72 73 71 75 76 72 74 74 73 72 72 75 75 71 72 72 72 70 69 69 71 73 69 69 71 71 71 73 73 77 72 75 75 76 75 76 81` | −8,0 | **1,73** | 1,82 |

Vorher schwankt die Reihe pixelweise um bis zu **105 Stufen** (33…138): Das ist
kein Randfilter, sondern der **flächige** Durchsatz des Radar-Bildes (weiche,
gemalte Flecken) neben Live-Gras – die „Flickenteppich“-Wahrnehmung. Nach dem
Fix ist die Reihe glatt; der verbleibende Sprung von −8 ist ein echter
Material-/Höhenübergang.

**Abdeckung je Block** (Deckungsbild, 27×27 Stichproben je Block):

| Zustand | Mittel | min | Blöcke < 0,95 | größter Nachbarschritt |
|---|---|---|---|---|
| vorher | 0,628 | 0,00 | 20 von 33 | 0,862 |
| nach Fix 1 | 0,787 | 0,00 | 8 von 33 | 0,949 (nur Mittelblocks) |

Die acht verbleibenden sind **alle** Mittelblocks (Abstand > 2,6): `(118,123)`,
`(121,123)`, `(122,124)`, `(116,121)`, `(116,122)`, `(121,124)`, `(122,123)`
und `(119,123)=0,54`. Der Nahbereich ist nach Fix 1 vollständig weiß.

## 3. Zuordnung im Code (Schritt 2)

| Was | Datei:Zeile |
|---|---|
| Blockgröße 0,8 | `experimente/weltkarte/3d/welt/welt.js:312` |
| Nah-/Fernbereich 2,6 / 5,2, Blende 2,4 | `welt.js:384–388` |
| Mittlere Schichtzahl 3 | `welt.js:391` |
| Schichtzeilen nach Tiefe sortiert | `welt.js:3000–3002` (`liveLayerRows`) |
| **Mittelwahl: drei größte Tiefen** | `welt.js:3005–3009` (`liveMiddleRows`, `byDepth`) |
| **Rang-Ausblendung (Fixstelle)** | `welt.js:3602–3604` |
| Nahentscheidung je Blockmitte | `welt.js:3499` (`entry.near = d < NEAR_AB`) |
| Schicht-Draws | `welt.js:3595–3619` |
| Basisunterlage | `welt.js:3566–3589`, Aufbau `3192` |
| Sampler Live-Texturen (2D + Mips) | `welt.js:2501–2553` (`uploadKtx`), `2542–2551`: `LINEAR_MIPMAP_LINEAR`, `MAG LINEAR`, `WRAP_S/T REPEAT`, `TEXTURE_MAX_LEVEL`, Anisotropie 8 |
| Sampler A8-Masken | `welt.js:2580–2599` und `3013–3026`: `LINEAR`, `CLAMP_TO_EDGE`, kein Mip |
| Fernstufe (in `radar` abgeschaltet) | `welt.js:3632–3679`, Abschaltung `3489–3494` |
| Bake-/Ringboden nur im Bake-Modus | `welt.js:7164` (`groundFade`), Shader `5823–5860` |

## 4. Der Fix (Schritt 3) – gelandet

Eine Zeile, nur `welt.js`:

```js
// vorher: untere Ränge im Nahbereich schon ab 1,2 ausblenden
const fade = rank < MITTEL_SCHICHTEN
    ? [FERN_AB - FERN_BLENDE, FERN_AB]
    : [NEAR_AB - NEAR_BLENDE, NEAR_AB];
// nachher: untere Ränge bleiben bis zur Nahgrenze deckend, blenden erst 2,6 → 5,2 aus
const fade = rank < MITTEL_SCHICHTEN
    ? [FERN_AB - FERN_BLENDE, FERN_AB]
    : [NEAR_AB, FERN_AB];
```

Geometrie, Texturen, Mips, Masken, Farben und Gamma bleiben unberührt; es
ändert sich ausschließlich, wie lange die bereits gezeichneten unteren
Schichten decken. Kein neuer Draw, kein neues Dreieck, keine neue Textur.

## 5. Kandidaten: gestützt oder ausgeschlossen (Schritt 5)

| Kandidat | Messung | Urteil |
|---|---|---|
| **Fehlende Filterung an der Kante** | Kantenprofil ist 4 px breite **Stufe** (0,00 ↔ 1,00), keine Linie; benachbarte native Maskenränder sind bytegleich (Bericht 12.12.); Masken gegen 1×1-Weiß getauscht (`p-maskswhite.png`) ändert das Muster stark, entfernt es nicht | **ausgeschlossen** als Ursache der Rechtecke; erklärt höchstens 1–2-px-Restnähte |
| **Mip je Kachel ohne Nachbar** | Live-Texturen sind je DID geteilt und weltbezogen abgetastet, kein Mip je Block; erzwungenes Mip 0 (`p-mip0.png`, `MIN_FILTER LINEAR`, `MAX_LEVEL 0`) macht den Boden **unruhiger**, Kantenmaß steigt von 5,89 auf 26,08 | **ausgeschlossen** |
| **Ringkante 1024/512** | Im Live-Modus 0 Bake-Draws (`groundDraws 0`), `groundFade` nur im Bake-Modus (`7164`); Bake/Radar allein (`p-radar.png`) zeigt **keine** Rechtecke, nur weiche Malerei | **ausgeschlossen** |
| **Normalen-/Lichtkanten** | Schatten aus (`p-shadowoff.png`) ändert das Kantenmaß nicht (5,95 gegen 5,89); Höhen an allen 33 Gitterpunkten geteilt (Bericht 12.12.); flache Normale ließ die Sprünge dort stehen | **ausgeschlossen** |
| **Tiefe / Radar selbst** | Radar allein hat an den Kanten 3,04 innen 8,89, ohne Rechtecke; erst Live darüber erzeugt sie | Radar ist **Träger**, nicht Ursache |
| **Basisunterlage** | Basis aus (`p-basisoff.png`) ändert das Bild nur lokal (5,17 gegen 5,89), an einzelnen Kanten stark (Bericht: 46 → 3,03) | **verstärkt lokal**, keine gemeinsame Ursache |
| **Blockweise Live-Abdeckung** | Deckungsbild: Stufen bis 0,862, 20/33 Blöcke < 0,95; Mittelblock `(118,123)` = 0,00 bei 296 gezeichneten von 6.868 Bodendreiecken | **belegt, Ursache 1+2** |

## 6. Abnahme (Schritt 4)

### 6.1 Draufsicht auf dieselbe Grasfläche

| | vorher | nachher |
|---|---|---|
| Bild | `p-ist.png` | `fix-ist.png` |
| ohne Objekte | `p-ohne-objekte.png` | `fix-ohne-objekte.png` |
| Deckung | `d-deckung.png` | `g-nachher-deckung.png` |
| Hochpass an der Messkante | 28,55 | **1,73** (−94 %) |
| Kantensprung | 60,1 | **14,1** |
| Abdeckung Mittel | 0,628 | 0,787 |
| Gras-Pixel, mittlere Kante (nur Gras) | 26,59 / innen 24,00 | 9,79 / innen 5,29 |

Die weichen Radar-Flecken im Nahbereich sind weg, das Gras zeigt seine eigene
Textur. **Was bleibt:** die hellen Rechtecke der Mittelblocks (Ursache 2, siehe
§7) am oberen und rechten Bildrand.

### 6.2 Fahrt 1,5 → 8 (`probe_fahrt2.js`, `fahrt-vor-*.png` / `fahrt-nach-*.png`)

Hochpass-Energie des Bildes je Abstand (Mittel |Laplace|, 1/4-Abtastung) und
Anteil stark geänderter Pixel zum Vorabstand:

| dist | 1,5 | 2 | 2,5 | 3 | 3,5 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|---|---|
| Hochpass vorher | 10,83 | 11,55 | 12,92 | 13,61 | 13,87 | 15,24 | 16,08 | 16,55 | 17,13 | 17,31 |
| Hochpass nachher | 10,89 | 11,62 | 12,92 | 13,38 | 14,00 | 15,15 | 16,20 | 16,99 | 17,29 | 17,12 |
| Δ vorher | – | +6,7 % | +11,8 % | +5,4 % | +1,9 % | +9,9 % | +5,5 % | +2,9 % | +3,5 % | +1,1 % |
| Δ nachher | – | +6,7 % | +11,2 % | +3,5 % | +4,6 % | +8,2 % | +7,0 % | +4,9 % | +1,8 % | −0,99 % |
| Pixel > 40/255 je Schritt vorher | – | 10,7 % | 12,4 % | 13,3 % | 14,0 % | 14,7 % | 17,4 % | 16,3 % | 16,3 % | 17,5 % |
| dito nachher | – | 10,9 % | 13,1 % | 15,0 % | 15,8 % | 16,6 % | 19,9 % | 19,7 % | 18,8 % | 19,5 % |

Der Verlauf ist in beiden Ständen **monoton**; kein Schritt springt heraus
(maximal +11,8 % vorher, +11,2 % nachher, beide beim Zoom 1,5→2). Kein
Aufploppen, keine neue Naht am Übergang 2,6 (dort ändert sich der Hochpass um
+4,6 % gegen +1,9 % vorher, innerhalb der Zoomstreuung). Draws/Dreiecke je
Abstand **identisch** (193/108.266 … 804/375.886).

### 6.3 Szenen gegen 8840

| Szene | Draws / Dreiecke (Boden) | Pixelunterschied vorher↔nachher |
|---|---|---|
| Teich-Draufsicht dist 2,5 | 336 / 172.508 = **gleich** | Mittel 3,18, 3,8 % > 25 |
| Teich dist 4 | 472 / 230.162 = **gleich** | Mittel 0,01, 0,0 % > 25 |
| Bree-Stadt | 449 / 191.730 = **gleich** | Mittel 0,11, 0,1 % > 25 |
| Waldblock | 453 / 203.956 = **gleich** | Mittel 0,10, 0,1 % > 25 |
| Objektdraws Bree | 182 gegen 181 | eine LOD-Stufe der Objektschicht zwischen zwei Seitenaufrufen, nicht die Änderung |

`bree-vor-ist.png` / `bree-nach-ist.png`, `wald-vor-ist.png` / `wald-nach-ist.png`,
`d4vor-ist.png` / `d4nach-ist.png`.

### 6.4 Bildrate (`probe_perf2.js`, gepaart, 3 Wiederholungen, 3 s je Lauf)

| dist | 8840 fps (Median, Streuung) | 8872 fps (Median, Streuung) | 8840 p95 | 8872 p95 |
|---|---|---|---|---|
| 2,5 | 46,6 (1,2) | **47,0** (0,3) | 33,9 ms | 33,4 ms |
| 4 | 40,3 (1,1) | **41,1** (1,7) | 33,4 ms | 33,7 ms |
| 8 | 29,5 (2,2) | **29,7** (6,1) | 50,1 ms | 50,0 ms |

Keine Verschlechterung; die Unterschiede liegen innerhalb der Streuung. p95-
Streuung bei 8: 0,0 bzw. 15,8 ms (ein Ausreißer im zweiten Lauf).

## 7. Ursache 2: Mittelblocks – belegt, aber nicht gelandet

`liveMiddleRows()` nimmt `rows.slice(rows.length - 3)`, also die drei
**tiefsten** (zuletzt gezeichneten) Schichten. In Bree sind das Klippen und
Felsüberlagerungen; der Boden hat Tiefe 2–15 und fällt heraus. Beispiel
`(118,123)` (Record `80017677`): 14 aktive Zeilen, Tiefenwahl `11/12/13`
= 296 Dreiecke, Flächenwahl `187/296/3` = 4.456 Dreiecke; Abdeckung im Bild
**0,00**. Die Blockindex-Zeilen liegen in
`~/.cache/llb-raster/welt/liveboden/bloecke/r1/index.json`.

Nachweis der Blockzuordnung: `probe_tier.js` färbt Nah rot, Mittel grün
(`tier.png`, Gitter `tier-gitter.png`). Die hellen Rechtecke am oberen/rechten
Rand sind **grün** = Mittelblocks. Die blassen Rechtecke im Nahbereich (z. B.
`(120,123)`, nur 4 aktive Zeilen) waren dagegen Ursache 1: dort fiel die
unterste Rangschicht schon ab 2,5 aus, Abdeckung **0,477 → 0,999** mit Fix 1.

Kosten der beiden möglichen Fixes (gemessen, nicht gelandet):

| Kandidat | Draws | Bodendreiecke dist 4 | Bild |
|---|---|---|---|
| Auswahl **nach Fläche** (`mitte=flaeche`) | 472 = gleich | 230.162 → **328.674 (+98.512, +43 %)** | `f4-nachher.png` (Rechtecke weitgehend weg, Bild weicher) |
| Fernstufen-Basis je Mittelblock (1 Draw, 512 Dreiecke) | +1 je Block | +512 je Block (hier +6.656 = +2,9 %) | nicht gebaut; `?fern=raster` zeichnet die Basis, deckt die Mittelblocks aber nicht ab (deren `far`-Index ist vorhanden, die Abdeckung ist es nicht) |

Bei dist 2,5 kostet die Flächenwahl +38.098 Dreiecke (+22 %). Beides verletzt
„Draws/Dreiecke unverändert“; deshalb ist nur Fix 1 gelandet.

## 8. Offen / Entscheidung

- **Mittelblocks (Ursache 2)** brauchen Bodengeometrie. Entweder die
  Flächenwahl (+43 % Bodendreiecke bei dist 4, Draws gleich) oder die
  Fernstufen-Basis (+1 Draw, +512 Dreiecke je Block). Welches Budget gilt?
- Ein **Kaltstart bei dist 8** lädt Mittelblocks weiterhin mit drei
  Tiefenschichten (Ursache 2); die Fahrt 1,5→8 lädt sie vorher nah und behält
  den vollen Stapel, deshalb ist sie dort unauffällig.

## 9. Grenzen

- Gemessen wird der gerenderte Pixel, kein Draw-Mitschnitt des Clients; die
  Masken-Randwerte stammen aus dem 12.12.-Bericht (bytegleich) und wurden hier
  nicht erneut aus den DAT gelesen.
- Die Waldblock-Kamera ist eine eigene Annäherung (`(−49,6; −30,0)`, pitch 0,6,
  dist 3), kein pixelidentischer Abgleich mit dem Belegbild.
- Die 4-px-Breite der Stufe ist die gerenderte Projektion der Blockkante; eine
  Subpixel-Aussage ist damit nicht verbunden.
- Fix 1 ändert nur Deckung, nicht Farbe/Gamma; die Grasfarbe ist in allen
  Szenen pixelgleich bis auf die Stellen, an denen vorher Radar durchschien.

## 10. Dateien

Bilder: `p-ist.png`, `p-ohne-objekte.png`, `p-radar.png`, `p-deckung` →
`d-deckung.png`, `d-bloecke.png`, `p-mip0.png`, `p-maskswhite.png`,
`p-shadowoff.png`, `p-basisoff.png`, `p-alle.png`, `tier.png`,
`tier-gitter.png`, `fix-ist.png`, `fix-ohne-objekte.png`,
`g-nachher-deckung.png`, `f-nachher.png`, `f4-nachher.png`,
`d4vor-ist.png`, `d4nach-ist.png`, `bree-vor-ist.png`, `bree-nach-ist.png`,
`wald-vor-ist.png`, `wald-nach-ist.png`, `fahrt-vor-*.png`, `fahrt-nach-*.png`.
Daten: `*-geometry.json`, `*-deckung.png`, `fahrt-vor.json`, `fahrt-nach.json`,
`kennzahlen.json` (12.12.), `profile.csv` (12.12.).
Werkzeuge: `messung2.py`, `kanten_messung.py`, `deckung_messung.py`.
Sonden im Repo: `probe_raster2.js`, `probe_deckung.js`, `probe_fade.js`,
`probe_fix.js`, `probe_tier.js`, `probe_fahrt2.js`, `probe_perf2.js`.