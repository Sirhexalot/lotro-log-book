# Bree: Deckende Basis im Live-Boden

**Kandidat nach einem Abnahmelauf zurückgenommen.** Die drei gemessenen Kanten werden vollständig deckend; der mittlere RGB-Sprung sinkt auf **9,76/255** (Ziel ≤ 12). Im Farbbild bleibt östlich von Bree am Weg bei Abstand 1,5 und 3 jedoch eine kantige, deutlich flachere Grünfläche. Die Beseitigung der Löcher im Deckungsbild genügt deshalb nicht. Der Kandidat verdoppelt zudem die Zahl der eingereichten Bodendreiecke ungefähr. Der Altstand ist im Arbeitsbaum und auf Port 8840 wiederhergestellt.

[Nahaufnahme Haus und Weg, 1,5](haus-weg-1.5.png) · [Haus und Weg, 3](haus-weg-3.png) · [Stadtansichten](stadt-vergleich.png) · [Farbe und Deckung](kanten-vergleich.png)

## Änderung am Kandidaten

`welt.js` zeichnete die bestehende Materialbasis über das vollständige 33×33-Höhengitter. Fehlte einem Basisfeld ein nutzbares Clientmaterial, setzte der Kandidat dort die verfügbare Schicht mit der größten belegten Dreiecksfläche deckend ein. Auch eine komplett fehlende Basis wurde so ergänzt, sofern wenigstens ein Material des Blocks verfügbar war. Der Detailstapel blieb vollständig und wurde zwischen 2,8 und 3,6 Atlas-Einheiten pro Fragment mit gleichem Entfernungsgewicht ausgeblendet. Die Basis blieb unter dem gesamten Detailübergang deckend; erst von 3,6 bis 5,2 ging sie in den Fernboden über. Die CPU ließ einen Detailblock erst weg, wenn sein nächstgelegener Punkt außerhalb des Detailbereichs lag. Keine Änderung am Bodenpaket oder an Licht, Schatten und Objekten.

## Ein gepaarter Abnahmelauf

Bree, Region 1, Ziel `(-51,22; 1,0146875; -30,64)`, `lift=1`, `yaw=0,35`, `pitch=0,58`, `dist=3`. Identische View-Projection-Matrix zwischen Altstand und Kandidat; Canvas 1440×735, DPR 1, Chromium/ANGLE Metal auf Apple M3. Gleiche Positionen der drei Querprofile wie im Ausgangsbericht: 32 Paare je Kante bei ±0,0125 Atlas-Einheiten, mindestens 1,2 px auseinander; innen mindestens 0,05 Atlas-Einheiten von der Kante. Für die Farb- und Deckungsbilder wurde nur der Objektfarbpass unterdrückt. Die Bildrate und die Stadtansichten liefen mit Objekten.

| Landblockgrenze | RGB-Sprung Kante, vorher → Kandidat | RGB-Sprung innen, vorher → Kandidat |
|---|---:|---:|
| (120,119) → (120,120) | 51,30 → 8,66 | 12,41 → 10,20 |
| (119,119) → (120,119) | 28,00 → 10,43 | 10,04 → 7,83 |
| (118,119) → (118,120) | 20,49 → 10,19 | 14,48 → 9,93 |
| Mittel der drei Kanten | **33,26 → 9,76** | **12,31 → 9,32** |

Die Farbwerte des neu aufgenommenen Altstands weichen trotz gleichem JS-Hash und gleicher Kamera von den historischen 31,27 / 9,94 ab. Die historische Innenreferenz läge nur 0,62 Stufen vom Kandidaten entfernt; **im neuen direkten Vergleich verfehlt das Blockinnere die Toleranz von 1 Stufe** (Δ −2,99). Die Deckungswerte des Altstands stimmen mit dem Ausgangsbericht überein: Vorher lagen 95 von 96 Kantenpaaren auf wenigstens einer Seite unter 250 von 255; beim Kandidaten lieferten alle 96 Paare beidseitig 255. Im Deckungsbild sind die schwarzen Rechtecke an den Messkanten weg. Im Farbbild bleibt bei beiden Abständen eine polygonale Fläche rechts vom Stadtzentrum am Weg sichtbar; nahe Häuser und Teile der Wege bleiben scharf, die angrenzende Fläche verliert sichtbar Zeichnung.

**Bildrate:** Vorher–Kandidat–Kandidat–Vorher im selben Chromium-Prozess, separater Tab je Runde; zwei Stichproben von je 240 rAF-Abständen pro Version und Entfernung. Die Tabelle verwendet die gepoolten Abstände. Draws/Dreiecke zählen nur die Live-Bodenpässe inkl. Basis, keine Objekte, Schatten oder Radar.

| Abstand | FPS, vorher → Kandidat | p95 | Draws | Dreiecke |
|---|---:|---:|---:|---:|
| 3 | 58,20 → 57,83 (−0,37) | 18,6 → 18,6 ms | 498 → 1.261 | 219.593 → 454.817 |
| 1,5 | 60,01 → 59,63 (−0,38) | 18,6 → 18,6 ms | 381 → 913 | 165.937 → 331.207 |

Die gepoolte FPS-/p95-Grenze ist eingehalten; die Einzelmessungen schwanken stärker. Der Aufwand ist deutlich höher als ein leichter Anstieg. Bei 3 gehen 611 der 763 zusätzlichen Draws auf die pro Material gruppierte Basis (19 → 630); ihre Dreiecke steigen von 9.522 auf 163.840. Den Rest verursacht der erweiterte vollständige Detailstapel.

**Fahrt 3 → 8 → 3:** Acht Sekunden, Abtastung reichte bis 7,982 und zurück auf 3, 242 Zustandsproben, 113 aufgezeichnete Browserbilder. Die 163 geladenen Live-Blöcke blieben resident, kein Live-Block war unterwegs nachzuladen; im Kontaktbogen ist kein Ein-/Ausblenden ganzer Blöcke erkennbar. Die aufgezeichneten Bilder haben bis zu 124 ms Abstand und die Endbilder sind nicht pixelgleich. Einzelbild-Flackern ist damit nicht sicher ausgeschlossen. [Kontaktbogen](fahrt-kontaktbogen.png) · [Fahrtdaten](fahrt.json) · [Browserbilder](fahrt-frames/).

## Arbeitsstand

- Vorher, nach Rücknahme im Arbeitsbaum und per HTTP auf 8840: `1acd2e95c84e09b0c51836932a8eee02206383b393d0acd61bfaefe7a2282b96`.
- Geprüfter **Kandidat** (zurückgenommen): `6af6cfcf892db336f59f649ba5f1fcf22ead540e14d927c5053bd6e36147a042`.
- `git status --short --branch` [vorher](git-vorher.txt) und [nachher](git-nachher.txt) bytegleich; vorhandene Änderungen blieben stehen. Kein Commit, kein Push. Der bestehende Server auf 8840 läuft weiter.
- [Hash-Protokoll](sha256.txt) · [gesicherter Altstand](welt-vorher.js) · [Kandidat als Diff](welt-kandidat.diff) · [Messwerte](messwerte.json) · [RGB-Rohprofile](profile.csv) · [Einzelbildraten](bildrate.json) · [Browserprobe](probe.cjs).
