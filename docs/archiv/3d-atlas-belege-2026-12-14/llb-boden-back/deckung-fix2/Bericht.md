# Bree: Basis nur bei fehlender Live-Deckung

**Ein Kandidat, ein gepaarter Abnahmelauf, anschließend zurückgenommen.** Die lochgesteuerte Basis bleibt beim Renderaufwand im Budget und verbessert die Deckung deutlich. Im Farbbild erscheinen am Weg östlich von Bree bei 1,5 und 3 aber weiterhin kantige Flächen, teilweise mit auffälligem Blaugrau der verwendeten Rasterunterlage. Zwei der drei RGB-Kanten verfehlen das Ziel. Der Originalstand läuft wieder auf Port 8840.

[Weg östlich von Bree bei 1,5, markiert](haus-weg-1.5-markiert.png) · [Weg bei 3, markiert](haus-weg-3-markiert.png) · [Farbe und Deckung](kanten-vergleich.png) · [Stadtansichten](stadt-vergleich.png)

## Geprüfter Ansatz

Der Kandidat in `welt.js` rasterisierte die Dreiecke der tatsächlich ausgewählten Live-Schichten auf ein 64×64-Raster pro Block, las die vorhandenen gepackten Masken bilinear und berechnete die Resttransparenz als Produkt `∏(1 − α)`. Vier Stützwerte für Nahstapel und Mittelstapel bilden die bestehende Rang-Ausblendung ab; der Shader interpolierte pro Fragment mit derselben Weltentfernung. Die Unterlage ist bei rechnerisch voller Deckung transparent und blendet mit der Fehlmenge weich ein. Verwendet wurden die vorhandene 128er-Materialkarte im Bodenpaket und das gröbere bestehende Höhenraster: ein Unterlagendraw pro Block im untersuchten Nah-/Mittelbereich. Von 2,85 bis 3,4 Atlas-Einheiten blendete der zusätzliche Pass aus. Die Live-Schichtauswahl, Licht, Schatten und Objekte wurden nicht umgebaut. Kein neues Bodenpaket. Die alternative monotone Schichtauswahl wurde in diesem Durchgang nicht umgesetzt.

## Abnahme

Gleiche Bree-Kamera wie im ersten Lauf: Region 1, Ziel `(-51,22; 1,0146875; -30,64)`, `lift=1`, `yaw=0,35`, `pitch=0,58`, `dist=3`. View-Projection-Matrizen zwischen Altstand und Kandidat sind identisch. Chromium/ANGLE Metal, Apple M3, Canvas 1440×735 bei DPR 1. Je 32 Paare pro Kante, Messpunkte in Abstand ±0,0125 Atlas-Einheiten und mindestens 1,2 px auseinander; Innenmessung ab 0,05 Atlas-Einheiten Abstand von der Kante. In Farb- und Deckungsmessbildern war nur der Objektfarbpass unterdrückt; Stadtbilder und FPS mit Objekten.

| Landblockgrenze | RGB-Sprung Kante, vorher → Kandidat | RGB-Sprung innen, vorher → Kandidat | Paare mit Deckung unter 250/255, vorher → Kandidat |
|---|---:|---:|---:|
| (120,119) → (120,120) | 51,30 → **11,09** | 12,41 → 14,10 | 32 → 0 |
| (119,119) → (120,119) | 28,00 → **28,58** | 10,04 → 11,75 | 32 → 0 |
| (118,119) → (118,120) | 20,49 → **17,78** | 14,48 → 13,03 | 31 → 6 |
| Gesamt, über alle Messpaare | **33,26 → 19,15** | **12,30 → 12,88** | **95 → 6** |

- **RGB-Kante:** Nur die erste der drei Kanten erreicht ≤ 12. An der zweiten ist die Deckung der Messpunkte durchgehend 255, der RGB-Sprung bleibt dennoch bestehen. Die Unterlage allein reicht an dieser Kante nicht aus.
- **Blockinneres:** Der gepoolte Unterschied von **+0,58** liegt innerhalb der Toleranz. Jede einzelne Profilgruppe weicht im Inneren um mehr als 1 ab (−1,45 bis +1,71).
- **Bild bei 1,5 und 3:** Haus- und Wegdetails im Stadtbereich sind sichtbar. An der gelb markierten Stelle bzw. direkt daneben bleiben blockartige Farbkanten; insbesondere bei 3 grenzt eine helle Rasterfläche scharf an die Radarfläche. Im Deckungsbild ist rechts weiterhin ein schwarzes Rechteck sichtbar. Die Sichtabnahme ist nicht bestanden.

**Bildrate:** Vorher–Kandidat–Kandidat–Vorher im selben Chromium-Prozess, separater Tab je Runde, je 240 rAF-Abstände und zwei Wiederholungen je Variante und Kameradistanz. Gepoolte Werte. Draws/Dreiecke umfassen Live-Boden inkl. Unterlage, ohne Radar-, Schatten- und Objektpässe.

| Abstand | FPS vorher → Kandidat | p95 vorher → Kandidat | Draws vorher → Kandidat | Dreiecke vorher → Kandidat |
|---|---:|---:|---:|---:|
| 3 | 57,82 → 58,18 (+0,36) | 18,7 → 18,7 ms | 498 → 538 (+8,03 %) | 219.593 → 240.127 (+9,35 %) |
| 1,5 | 60,00 → 59,99 (−0,01) | 18,6 → 18,6 ms | 381 → 409 (+7,35 %) | 165.937 → 180.327 (+8,67 %) |

Die Laufzeitgrenzen sind im gepoolten Vergleich eingehalten. Bei Abstand 3 stammen alle zusätzlichen Draws und Dreiecke aus dem Unterlagenpass; die Detailpässe blieben unverändert. [Kontaktbogen der Fahrt](fahrt-kontaktbogen.png) · [Fahrtdaten](fahrt.json)

## Gesicherter Stand

- SHA-256 vorher und nach der Rücknahme im Arbeitsbaum und per HTTP auf 8840: `1acd2e95c84e09b0c51836932a8eee02206383b393d0acd61bfaefe7a2282b96`.
- SHA-256 des geprüften Kandidaten: `6c1ee850c45826e0129c3c02ea87a4653a3a07652b6ca31cf2232ea50c2064dc`.
- `git status --short --branch` [vorher](git-vorher.txt) / [nachher](git-nachher.txt) bytegleich. Kein Commit, kein Push; der Server läuft weiter.
- [Hash-Protokoll](sha256.txt) · [Altstand](welt-vorher.js) · [Kandidat als Diff](welt-kandidat.diff) · [Messwerte](messwerte.json) · [Rohprofile](profile.csv) · [Einzelbildraten](bildrate.json) · [Browserprobe](probe.cjs).
