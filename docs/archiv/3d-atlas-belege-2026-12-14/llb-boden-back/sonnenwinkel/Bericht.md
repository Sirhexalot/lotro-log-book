# Sonnenrichtung aus den Himmelsprofilen (0x1A) — Felder 15 und 150 in Bree

Stand 13.12.2026. Rein lesende Untersuchung, ein Durchgang, keine Änderung an
Repo, DATs, Weltordner oder Servern. Datengrundlage: die lokalen Client-DATs
(`~/Applications/Games/Der Herr der Ringe Online/client_general.dat`), der
vorhandene Reader `llb.dat.archive.DatArchive`, die Vorarbeit in
`~/.cache/llb-boden-back/licht-und-gras/` (Bericht.md, zonenlicht.json) und
`docs/todos/scene-calibration.md` sowie die Nutzeraufnahmen unter
`~/.cache/llb-spielbilder/`. Gelesen wurden alle 981 Records der Familie
`0x1A`; 891 sind mit dem Standardlayout vollständig dekodierbar.

## Kurzantwort

Die zwei Felder sind **zwei Winkel in Grad (f32)**, die zusammen die **Richtung
des Richtungslichts (Sonne)** jedes Himmelsprofils festlegen, **pro Profil
konstant** (also pro Region, nicht je Tageszeit). Strukturell ist belegt:
**Feld 1 ist ein Azimut-Winkel (volle Umdrehung 0–360°), Feld 2 ein Polarwinkel
(halbe Umdrehung, 0–158° ≈ 0–180°)**, aus dem die Sonnenhöhe über dem Horizont
als `Höhe = Feld2 − 90°` folgt. Die genaue Umrechnung in den Weltraum-Vektor
passiert in der Client-EXE (Ziel: Shader-Uniform `c_DirLightX_WorldSpaceDirection`)
und ist aus den DATs **nicht** ablesbar; die absoluten Gradzahlen (wo Norden
liegt, ob genau `−90`) sind daher **nicht vollständig belegt** — siehe unten.

## 1. Feldtabelle

Record: **`0x1A000000`** (BreelandDefault) in `client_general.dat`, 6 356 Byte,
unkomprimiert, Datei-Offset des Blocks **197 708 336**, Recorddaten ab
197 708 344. Kopflayout `<u32 0, u32 DID, u32 n>` (12 Byte), dann n Schlüssel
à `128 + 20×(Folgeeinträge)` Byte. Bree hat 13 Zeit-Schlüssel.

| Feld | Offset im Schlüssel | Offset im Record | Datei-Offset (Bree) | Typ | Wert Bree | Einheit | Wertebereich (891 Profile) |
|---|---|---|---|---|---:|---|---|---|
| Richtungslicht-Intensität | `+0x14` | — | — | f32 | 0.55 | dimensionslos | (nur Kontext) |
| **Winkel 1** (Azimut) | **`+0x18`** | `+0x24` (Schlüssel 0) | **197 708 380** | f32 | **15.0** | Grad | **−45 … 320** (volle Umdrehung) |
| **Winkel 2** (Polarwinkel) | **`+0x1C`** | `+0x28` (Schlüssel 0) | **197 708 384** | f32 | **150.0** | Grad | **0 … 158** (halbe Umdrehung) |
| Richtungslicht-Farbe | `+0x20` | — | — | u32 BGRA | `#4A519E`…`#FFFFFF` | — | (nur Kontext) |

Tag-Schlüssel t=0.31 liegt bei Record-Offset `+0x066C`; dort stehen dieselben
Werte: Winkel 1/2 bei Datei-Offset 197 710 012 / 197 710 016 (`00 00 70 41` =
15.0, `00 00 16 43` = 150.0). Beide Felder sind in **allen 13 Bree-Schlüsseln
identisch** (15/150) — sie tragen **keine** Tageszeit.

Rohbeleg (Bytes an den genannten Offsets): `00 00 70 41` → 15.0, `00 00 16 43` →
150.0. Die Felder liegen zwischen „Richtungslicht-Intensität“ (`+0x14`) und
„Richtungslicht-Farbe“ (`+0x20`) — der Zugehörigkeit zum **Richtungslicht** ist
damit positionsmäßig belegt. Offizieller Feldname existiert **nicht**: die
`0x1A`-Felder sind im Archiv unbenannt; benannt ist nur das Ziel im Shader
(`c_DirLightX_WorldSpaceDirection`).

## 2. Begründung der Deutung

**2.1 Warum zwei Winkel, warum ein Azimut und ein Polarwinkel.** Winkel 1
durchläuft −45…320°, also eine **volle Umdrehung** (mit Überlauf: −15 = 345,
−45 = 315, 320 = −40). Winkel 2 durchläuft nur 0…158°, also **nicht** eine volle
Umdrehung, sondern eine **halbe Umdrehung (0–180°)** — das ist genau der
Definitionsbereich eines Polar-/Höhenwinkels. Das Verteilungsbild ist eindeutig:
ein Feld ist azimut-artig (ganzer Kreis), eines polar-artig (halber Kreis).

**2.2 Warum an das Richtungslicht gekoppelt, nicht an „Wetter“ oder „Nebel“.**
Die Wertepaare korrelieren vollständig mit der **Helligkeit der Region**:

| Paar (Winkel1/Winkel2) | Beispiel-Profile | Deutung (Höhe = W2−90) |
|---|---|---|
| `15 / 150` | Bree, Angmar, Shire, Dunland, Enedwaith … | Azimut 15°, Höhe **+60°** (heller Tag) |
| `50 / 158` | Rohan, Rohan-Eastwall | Azimut 50°, Höhe **+68°** (hellster Tag) |
| `15 / 130` | GondorDawnless, Dunharrow | Höhe **+40°** (gedämpft) |
| `90 / 50`, `115 / 60`, `195 / 40` | Mordor (Udûn, Lhingris, belagert) | Höhe **−40…−60°** (Sonne unter dem Horizont → düster) |
| `0 / 10` | **MoriaDefault** | Höhe **−80°** (unterirdisch, kein Tag) |
| `0 / 0` | nur ungebundene Innenraum-/Instanz-Profile | Höhe **−90°** (Sonne senkrecht nach unten → kein Licht) |

Die dunklen Regionen (Moria, Mordor, „Dawnless“) bekommen **negative** Höhen,
die hellen (Bree, Rohan) **positive** — genau die Lesart `Höhe = Winkel2 − 90°`.
Keine andere einfache Lesart (`180−Winkel2`, Winkel2 direkt) bildet dieses
Hell/Dunkel-Muster ab; `180−Winkel2` ergäbe für Moria 170° (Sonne am Zenit, im
Höhlensystem Unsinn), Winkel2 direkt wäre keine zulässige Höhe (>90°).

**2.3 Konstanz pro Profil.** In 877 der 891 lesbaren Profile sind beide Winkel
über alle Zeit-Schlüssel identisch; nur 14 Profile schalten sie stufenweise um
(z. B. `1A00012B` EnedwaithDim: Winkel2 90→45→135→90; `1A00020C`: 60/90, 60/45,
60/135 …). Die Sonne wandert also im Profil **nicht** mit der Tageszeit; die
Tageszeit ändert nur Farbe, Intensität und Nebel. Die 14 Ausnahmen (Moria,
„Dim“-/Dawnless-Profile) zeigen, dass das Feldpaar eine **feste, regionale
Lichtlage** beschreibt.

## 3. Rechnung: Sonnenrichtung

Umrechnung Azimut φ (ab Nord, nach Ost positiv) und Höhe e über dem Horizont in
einen Richtungsvektor „zur Sonne“ (Client-Welt: x=Ost, y=Nord, z=oben):
`Ost = cos e · sin φ`, `Nord = cos e · cos φ`, `oben = sin e`.

**Bree `1A000000`** — φ = 15°, e = +60°:
- Ost 0.129, Nord 0.483, oben 0.866
- → Sonne **15° östlich von Nord, 60° über dem Horizont**; Schatten fallen
  entsprechend nach Südsüdwest, 60° steil nach unten.

**Gegenprobe Rohan `1A0001B4` (RohanDefault)** — φ = 50°, e = +68°:
- Ost 0.287, Nord 0.241, oben 0.927
- → Sonne **50° östlich von Nord, 68°** (höchster Tag; Rohan ist die hellste Region).

**Gegenprobe Moria `1A0000A8` (MoriaDefault)** — φ = 0°, e = −80°:
- Ost 0.000, Nord 0.174, oben −0.985
- → Sonne **genau Nord, 80° unter dem Horizont** (passt zum Höhlensystem ohne
  Tag; Moria hat nur 1 Zeit-Schlüssel).

Widerspruch/Warnung: Diese Zahlen gelten **nur unter der Lesart
`Höhe = Winkel2 − 90°` und Azimutursprung „0° = Nord“**. Beides ist aus den DATs
gestützt, aber nicht gegen die EXE geprüft.

## 4. Gegenprobe am Bild

1. **Sonnenhöhe.** Die Vorarbeit (`scene-calibration.md`, dort mit Pixelfeldern
   belegt) misst am Frame 15.46.13 eine Personenhöhe ≈ 110 px und einen Schatten
   ≈ 140 px → `atan(110/140)` ≈ **38°**, mit dem Zusatz „Schatten ist verkürzt,
   die wahre Sonne steht tiefer“, also **≤ 38°**. Das Profil liefert unter der
   Lesart oben **60°**. **Passt nicht**: 60° ergäben einen Schatten von nur
   ≈ 0.58 × Objekthöhe (≈ 63 px statt der gemessenen 140 px); die Alternative
   `180−Winkel2 = 30°` läge knapp unter 38° (würde 190 px → verkürzt plausibel),
   scheitert aber an den dunklen Profilen (Abschnitt 2.2).
2. **Schattenrichtung.** Ein eigener, programmatischer Messversuch an 15.46.13
   (Sobel-Gradient im Bodenband, HUD ausgespart) liefert als dominante
   Kantenrichtung nur die **≈ vertikalen Fassadenkanten (90–97°)** und keine
   saubere Schattenazimut-Linie; die hellsten „Sonnen“-Pixel der Himmelsbänder
   sind in allen Aufnahmen an denselben Bildstellen (x ≈ 2275 und ≈ 1890) und
   damit **HUD-Artefakte**, kein Sonnenglanz. Ohne sichtbares Objekt-Schatten-
   Paar und ohne bekannte **Kameraausrichtung** (Heading, im Bild nicht
   ablesbar) lässt sich der **Welt-Azimut des Schattens nicht messen** — genau
   der in der Vorarbeit als „offener“ Azimut.
3. Ergebnis des Bildvergleichs in Zahlen: Höhe **Profil 60° vs. Bild ≤ 38°** →
   **keine Übereinstimmung**; Azimut **nicht messbar** (Kamerakurs fehlt). Das
   ist keine Bestätigung der `−90°`-Lesart, aber auch kein sauberer Beweis einer
   anderen: Die nächstliegende Deutung ist, dass die beiden Felder zwar die
   regionale Richtungslicht-Lage festlegen, die Laufzeit-Höhe aber aus einer
   weiteren, in den DATs **nicht** enthaltenen Umrechnung (bzw. einer durch
   diese Winkel parametrisierten, zeitabhängigen Sonnenbahn) folgt — behauptet
   wird das **nicht**, es erklärt nur die Lücke zwischen 60° und ≤ 38°.

## 5. Belegt / nicht belegbar

- **Belegt:** Es sind zwei f32-**Winkel in Grad** (Byte-Beleg, Offsets, Record-ID
  und Wertebereich oben). Feld 1 ist **azimut-artig** (volle Umdrehung), Feld 2
  **polar-artig** (0–158° ≈ halbe Umdrehung). Sie gehören zum **Richtungslicht**
  (Position zwischen Intensität und Farbe; Helligkeitskorrelation über 891
  Profile: hell → Winkel2 hoch, dunkel/unterirdisch → Winkel2 klein). Sie stehen
  **pro Region konstant**, nicht je Tageszeit.
- **Nicht belegbar (und warum):** der **genaue Bezugsrahmen** — welcher Gradwert
  „Norden“ ist und ob die Höhe exakt `Winkel2 − 90°` ist. Grund: Die Umrechnung
  der zwei Winkel in den Weltraum-Vektor geschieht in der **Client-EXE** (die
  nicht gelesen wird); in den DATs existiert dazu kein Begleitfeld, kein Feldname
  und keine Gegenprobe. Die Bild-Gegenprobe widerspricht der einfachsten
  Höhenlesart (60° vs. ≤ 38°), und der Azimut ist im Bild nicht messbar. Damit
  sind Azimut und Höhe **der Struktur nach** belegt, **den konkreten Gradzahlen
  nach** nicht abschließend.

Ein späterer Einbau, der die beiden Felder als `Höhe = Winkel2 − 90°` übernähme,
würde für Bree eine **60° hohe statt der heute gerenderten ~38°** Sonne setzen
und die Schattenlänge um den Faktor `tan(38°)/tan(60°) ≈ 0,45` **verkürzen**
(gut halb so lang wie derzeit).