# Bree: Basiszellen nach gezeichneter Deckung

**Kandidat nach einem A/B-Lauf zurückgenommen.** Die Teildeckung ist an den drei Messkanten weg und alle RGB-Kantensprünge liegen unter 12. Der Kandidat überschreitet jedoch die Budgets für Draws und Dreiecke, verändert das Blockinnere zu stark und lässt am Weg östlich von Bree flache, kantige Grünflächen sichtbar.

Der Kandidat ersetzte `cells[cell] >= 250` in `buildLiveBasis`: Eine Zelle wurde nur ausgelassen, wenn eine aktuell geladene, gezeichnete Schicht beide passenden Dreiecke mit einer vollständig opaken Maske trägt und ihre Rang- und Bereichsausblendung noch nicht eingesetzt hat. Dazu prüfte er die bilineare Maskenumgebung, den gemalten Fußabdruck und den größten Abstand in der Zelle. Die vorhandenen Basis-Draws nutzten den daraus gefilterten Indexpuffer. Kein zweiter Zeichenpass und keine Paketänderung.

## Messung

Ein Browserlauf (Altstand → Kandidat), Chromium/ANGLE Metal auf Port 8840, feste Bree-Kamera und Profile aus `kachelraster` bzw. dem darauf aufbauenden `deckung-fix2`. RGB-Profilbilder ohne Objekt-Farbpass, Schatten aktiv; Stadtbilder und Bildrate mit Objekten. Je 32 Pixelpaare pro Messkante. Die Altwerte stammen aus diesem Lauf.

| Messkante | RGB-Sprung vorher → nachher | Blockinneres vorher → nachher (Δ) | Minimaldeckung vorher → nachher |
| --- | ---: | ---: | ---: |
| `(120,119) → (120,120)` | 51,30 → 10,96 | 12,41 → 9,89 (−2,53) | 0 → 255 |
| `(119,119) → (120,119)` | 28,00 → 10,46 | 10,04 → 7,45 (−2,59) | 52 → 255 |
| `(118,119) → (118,120)` | 20,49 → 11,56 | 14,48 → 9,13 (−5,35) | 0 → 255 |

95 von 96 Kantenpaaren lagen zuvor unter 250 Deckungsstufen; danach keines, alle Kantenpaare hatten 255/255. Das ausgenommene schwarze Rechteck `80017574` blieb sichtbar. Die markierten Bilder zeigen bei Abstand 3 ausgeprägte flache, kantige Grünflächen und bei 1,5 weiterhin harte Übergänge; die visuelle Abnahme ist verfehlt. Die Fahrt 3 → 8 → 3 ist mit 124 Einzelbildern erfasst; im Kontaktbogen ist kein eindeutiger isolierter Basis-Pop zu sehen. Die zwei Endbilder sind nicht pixelgleich; die Fahrt ist daher nicht als Nachweis für Popfreiheit gewertet.

| Abstand 3 | Vorher | Kandidat | Änderung |
| --- | ---: | ---: | ---: |
| Boden-Draws | 498 | 1.034 | +107,63 % |
| Bodendreiecke | 219.593 | 340.083 | +54,87 % |
| fps (240 Intervalle) | 59,02 | 58,54 | −0,48 |
| Framezeit p95 | 18,4 ms | 18,5 ms | +0,1 ms |

Die Schicht-Draws und -Dreiecke blieben konstant (479 / 210.071). Die Basis allein stieg von 19 auf 555 Draws und von 9.522 auf 130.012 Dreiecke. Bei 1,5: 381 → 773 Draws, 165.937 → 257.229 Dreiecke, 60,00 → 60,00 fps und p95 17,8 → 18,1 ms.

## Belege und Wiederherstellung

- [RGB und Deckung](kanten-vergleich.png), [Weg bei 1,5](haus-weg-1.5-markiert.png), [Weg bei 3](haus-weg-3-markiert.png), [Stadtbilder](stadt-vergleich.png), [Fahrt](fahrt-kontaktbogen.png) und [Fahrtdaten](fahrt.json).
- [Messwerte](messwerte.json), [Rohprofile](profile.csv), [Bildrate](bildrate.json), [Probe](probe.cjs), [Auswertung](auswertung.py), [Kandidatendiff](welt-kandidat.diff).
- SHA-256 Altstand und wiederhergestellter Stand im Repo und als HTTP-Antwort auf Port 8840: `1acd2e95c84e09b0c51836932a8eee02206383b393d0acd61bfaefe7a2282b96`. Kandidat im A/B-Lauf: `3fadd7f075cbabd9ec061093f4b592020b497cd74c5794f7c45b9f97d13fa7f3`.
- `git status --short --branch` [vorher](git-vorher.txt) und [nachher](git-nachher.txt) identisch. Kein Commit, kein Push und keine zweite Variante.
