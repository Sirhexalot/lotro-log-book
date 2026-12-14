# Gebäudefuß: der graue Rand unter den Bree-Gebäuden

14.12.2026 · rein lesende Untersuchung · Worktree `experiment/weltkarte` (`lotro-log-book-weltkarte`).
Kein Commit, nichts im Repo geändert, kein Server auf 8840. Der Stand lief auf einer eigenen
APFS-Kopie (`~/.cache/llb-boden-back/gebaeudefuss/welt`, Port **8876**); 8840 wurde nur gelesen.

## Kurzfassung

1. **Der graue Rand ist die „Schürze“ (Skirt) des Renderers selbst**, keine Sockel-, Schatten- oder
   Albedo-Lücke. Sie wird mit **`4113395A` „flacher Stein“** gezeichnet — einer **hellen, grauen**
   Stein-Albedo (Mittel **121/116/98**), heller als das Mauerwerk (Turmsockel `41133BB6` nur 94/86/70).
   Genau deshalb ist „unter dem Mauerwerk eine graue, hellere Zone“ zu sehen.
2. **Die Gebäude stehen nicht pauschal zu hoch.** Über 248 Gebäudeanker gemessen liegt der Sockel im
   Median **0,0059 WE unter** der rohen Geländehöhe. Aber die Schürze beginnt **0,008 WE oberhalb**
   des Sockels und ist erst unter 0,006 WE abgeschaltet — ein bündig stehendes Haus zeigt dadurch
   **immer** eine ≥ 0,008 WE (≈ 4 px) hohe graue Schürze; am Hang wächst sie auf 0,01–0,04 WE.
3. **Es gibt im Client kein Sink-/„buried depth“-Feld.** Die Platzierung speichert die Client-Höhe
   (`up`) unverändert; ein Tiefenversatz ist explizit als „Renderregel, kein Platzierungsfeld“
   dokumentiert. Das Absenken passiert bei uns (Anker + Schürze), nicht über einen Datenwert.
4. **Im Spiel entsteht der graue Rand nicht**, weil das Spiel den Modell-Ursprung auf Geländehöhe
   setzt und den unter den Ursprung ragenden Fuß des Meshes (min Y −0,003 … −0,008) eingräbt. Unser
   Renderer setzt die Geländekante auf die **Unterkante** des Meshes und legt die helle Stein-Schürze
   darunter. *(Die Spiel-Screenshots in `~/.cache/llb-spielbilder` wurden als Referenz gesichtet,
   können aber in dieser Sitzung mangels Bild-Eingabe nicht pixelweise visuell nachgeprüft werden —
   siehe §4.)*
5. **Ursache benannt, kleinster Fix:** Schürzen-Textur/‑Höhe anpassen (1–2 Zeilen in `welt.js`) oder
   Sockel-Offset (1 Zeile in `buildingAnchor`). Aufwand je **ein halber Tag inkl. Messung**.

---

## 1. Was der graue Rand ist (Messung am Steinturm 06000726)

Prüfgegenstand ist der Bree-Hofturm `stf_housing_hu_house_hovel_tower.entity`, Mesh **`06000726`**
(38 Platzierungen in Bree, z. B. bei Atlas X/Z **(−50,890 / −31,743)**, Maßstab 1,15).

**Materialkette der untersten Dreiecksreihe** (LOD 0, aus `manifest-meshes.json` +
`manifest-texturen.json` des Stand-Exports `~/.cache/llb-rest/objekte`):

| | Wert |
|---|---|
| Mesh-DID | `06000726` |
| Bounds (min … max Y) | **−0,0033 … +0,0669** (0,0702 hoch) |
| Slot | 0 (das gesamte Turm-Mesh, ein Slot, 246 Dreiecke) |
| Material-ID | `31005B0E` |
| Textur-DID | `41133BB6` (256×512, Mittel 94/86/70) |
| Shader | `2B000700` (ColorAndGloss + TSNormal) |
| Vertexfarbe der Unterkante | **(92, 121, 105)** (moosgrauer Stein, Flächen-Mehrheit) |
| Unterste Dreiecke | 24 von 246 |

Der Turm hat **keine** eigene Sockel-/Foundation-Schicht und **keine** fehlende Albedo (Textur ist
vorhanden). Der graue Rand kommt also **nicht** von Kandidat (a) oder (b).

**Der Rand ist die Schürze.** `renderObjekte` zeichnet um jedes Gebäude eine senkrechte Steinfläche,
deren Textur hart verdrahtet ist — `welt.js:1073` sucht die erste Textur mit Namen `4113395A` und
nimmt sie als `o.skirtLayer`:

```js
const stone = pool.texturen.findIndex(name => String(name).startsWith('4113395A'));
o.skirtLayer = stone > 0 ? (o.layerOf[0]?.[stone] ?? 0) : 0;
```

`4113395A` ist der „flache Stein“ des Tudor-Hauses (`31005AD9`), ein **hell-grauer** Pflasterstein
(Mittel **121/116/98**). Er liegt deutlich über dem Mauerwerkston — damit ist „grau, heller als das
Mauerwerk“ belegt. Für das Tudor-Haus gesellt sich dessen eigener **Sockel** dazu: Slot 2
`31005B04` → `41133C06` (Mittel 58/52/35, Vertexfarbe (87,130,105)), der im Spiel teilweise
eingegraben ist und bei uns frei sichtbar steht (58 von 414 Dreiecken berühren die Unterkante).

*Bilder:* `unterkante-turm-06000726.png` / `unterkante-haus-0600083D.png` (Seitenansicht, unterste
10 % der Dreiecke nach Slot eingefärbt — beim Turm ist es der eine Slot 0, beim Haus Sockel-Slot 2).

## 2. Steht das Gebäude zu hoch? (Messung)

Gemessen in der Atlas-Welteinheit (WE; 1 WE = „Client-Einheiten / 200“ horizontal). Die Schürze
liegt **zwischen** Sockelkante und umgebendem Gelände; ihre Höhe ist `anchor.skirtDepth`.

**Überblick, 248 Gebäudeanker rund um Bree** (Kamera Bree, Region 1; `anker.json`):

| Größe | Basis − Gelände (Fußpunkt) | Basis − Gelände (tiefster Randpunkt) |
|---|---:|---:|
| min | −0,0344 | −0,0251 |
| Median | **−0,0059** | −0,0033 |
| max | +0,0392 | +0,0406 |
| davon > +0,006 (steht sichtbar frei) | 33 / 248 (13 %) | 49 / 248 (20 %) |

Die Gebäude sind also **nicht** pauschal zu hoch; der Median liegt sogar leicht unter der rohen
Geländehöhe (Anker-Pad senkt das Gelände zum Sockel ab). Der sichtbare „Stand aus dem Boden“ kommt
von der Schürze selbst, nicht von einem Y-Versatz der Platzierung.

**Je Exemplar** (`fuss.json`; `base` = Sockel, `groundCenter` = rohes Gelände, `surfaceCenter` =
gezeichnetes Gelände nach Pad, `skirt` = Schürzenhöhe):

| Gebäude | base | surfaceCenter | skirtDepth |
|---|---:|---:|---:|
| Turm `06000726` (−50,89/−31,74) | 1,0601 | 1,0458 | **0,0223** |
| Turm `06000726` (2. Exemplar) | 1,0458 | 1,0458 | 0,0080 |
| Turm `06000726` (3. Exemplar) | 1,0458 | 1,0159 | **0,0398** |
| Tudor-Haus `0600083D` | 0,9851 | 0,9766 | 0,0229 |
| Tudor-Haus `0600083D` | 0,9718 | 0,9714 | 0,0085 |
| Tudor-Haus `0600083D` | 1,0157 | 1,0013 | **0,0444** |
| Brückenturm `0600083E` | 1,0036 | 1,0036 | — |

**Warum die Schürze an *jedem* Gebäude sichtbar ist** (der Kern, `welt.js:2182–2188`):

```js
const top = anchor.base + 0.008;                       // Schürze beginnt 0,008 ÜBER dem Sockel
anchor.skirtDepth = … Math.max(0, top - low);          // low = tiefster Punkt rund um den Fuß
if (anchor.skirtDepth < 0.006) anchor.skirtDepth = 0;  // Abschaltung erst unter 0,006
```

- Auf ebenem Grund ist `low = base`, also `skirtDepth = 0,008` (> 0,006) → **jedes** Gebäude trägt
  eine 0,008 WE hohe graue Schürze.
- Am Hang oder neben einem tiefer gesetzten Nachbarhaus („der tiefste Sockel gewinnt“,
  `applyAnchors`) wird `low < base` und die Schürze wächst auf 0,01–0,044 WE.

**Umrechnung:** 0,008 WE ≈ **1,6 Client-Einheiten** (horizontal, ÷200). In der Nahaufnahme
(Abstand 2,5 WE, FOV 45°, Viewport 1600×1000 → 1 WE ≈ 483 px) sind das
**≈ 4 px** für die Mindestschürze, **≈ 10–21 px** für die gemessenen 0,02–0,044 WE.

## 3. Platzierungsregel: gibt es ein Sink-/„buried depth“-Feld? Nein.

`placement()` in `build_objekte.py` (≈:1522–1540) schreibt die Client-Höhe **unverändert**:

```python
east, north, up = entity.position
return {
    'x': ORIGIN[0] + bx * BLOCK + east / 200,
    'y': up * BUILDING_VERTICAL,          # ← nur die Client-Höhe, kein Absenken
    'z': ORIGIN[1] + by * BLOCK + north / 200,
    …
}
```

Der Export-Bericht selbst führt die einzig gefundene Tiefenregel als **Nicht-Platzierungsfeld**:

> `Tiefenversatz 0,008 x Empfängernormale - Renderregel, kein Platzierungsfeld`

(dort zu den **Dekals**; `build_objekte.py:2183`). Es gibt also **keinen** gespeicherten
„Sink-Offset“/„buried depth“. Absenkung ist bei uns reine Laufzeitlogik:

- `buildingAnchor` (`welt.js:4814`): `base = y + skala · meshB[1]` — Geländekante auf die
  **Unterkante** des Meshes (min Y), nicht auf den Modell-Ursprung.
- `applyAnchors` (`welt.js:4974`): senkt das Gelände auf diesen Sockel, höchstens `ANCHOR_DEPTH = 0,5`.
- `pumpSkirtDepths` + `renderObjekte`: die graue Schürze (Textur `4113395A`), wo der Sockel übersteht.

Der Unterschied zum Spiel: Der Client setzt den **Modell-Ursprung (Y=0)** auf Geländehöhe. Der unter
den Ursprung ragende Fuß (min Y −0,003 bis −0,008, siehe §1) wird dadurch **eingegraben** und der
graue Fuß verschwindet. Wir setzen dagegen die Unterkante auf Geländehöhe und legen die helle
Stein-Schürze darunter — Fuß *und* Schürze stehen frei.

## 4. Vergleich mit dem Spiel (Einschränkung)

Die 30 Spiel-Screenshots liegen in `~/.cache/llb-spielbilder/` (12.12., Bree-Bezug). In dieser
Sitzung ist **keine Bild-Eingabe verfügbar** (Modell ohne Vision); das Mitgelieferte Bild und die
Spiel-Screenshots können daher nicht pixelweise mit dem Auge verglichen werden. Was die Daten
tragen:

- Die Schürzen-Textur `4113395A` existiert auch im Client („flacher Stein“, gleiches Material).
  Im Spiel tritt sie **nicht als Rand** auf, weil es dort keine Schürze gibt und der Sockelfuß
  eingegraben ist.
- In unserem Rendering steht die helle Schürze (Mittel 121/116/98) flächig unter dem dunkleren
  Mauerwerk (94/86/70) — genau der berichtete „graue, hellere“ Saum.

Für eine pixelgenaue Bestätigung („steht im Spiel dort ein grauer Rand?“) ist ein Sitzungsdurchlauf
mit Bild-Eingabe nötig; die drei Nahaufnahmen hier (`turm-hovel-*`, `haus-tudor-*`,
`turm-trestle-*-nah.png`) zeigen die Ist-Ansicht des Atlasses.

## 5. Ergebnis und kleinster Fix je Ursache

Es wirken **zwei** Dinge zusammen, eine Ursache ist dominant:

| # | Ursache | Beleg | kleinster Fix (ohne Umbau) | Aufwand |
|---|---|---|---|---|
| **1** | Schürze ist eine **flächige helle Stein-Albedo** (`4113395A`) und liegt mit ihrer Oberkante **0,008 WE über** dem Sockel; Abschaltung erst unter 0,006 WE → an **allen** Gebäuden sichtbar, am Hang höher. | `welt.js:1073`, `:2182–2188`; Messung §2 | Schürze nur noch am Hang zeichnen: `top = anchor.base` (statt `base + 0.008`) und Schwelle exakt „> 0“ statt `0,006`; bzw. die Schürze im Ton an das **lokale** Geländematerial angleichen statt fix hellgrau. **1–2 Zeilen**, kein Datenumbau. | ≈ 0,5 Tag inkl. Messung |
| **2** | Sockel wird an der **Unterkante des Meshes** angesetzt (`base = y + skala·b[1]`), nicht am Modell-Ursprung; dadurch steht der (im Spiel eingegrabene) Fuß −0,003…−0,008 frei. | `welt.js:4814 ff.`; §1 Bounds | `base = y` (Ursprung = Geländehöhe, wie im Client) und den Fuß eingraben. Geringfügig, nur bei Gebäuden mit negativem min Y. | ≈ 0,5–1 Tag inkl. Abnahme |

**Empfehlung:** Fix 1 zuerst (kleinster, deckt alle Gebäude ab, nur `welt.js`). Fix 2 ist die
„richtige“ Angleichung an das Spiel, aber teurer in der Abnahme, weil er das Pad/Schürzen-Zusammenspiel
erneut prüft. Beide sind **kein Daten- oder Export-Umbau**: Die Meshes, Materialien und Platzierungen
sind korrekt gelesen; der Fehlstand liegt in der Laufzeitlogik.

## Belege wiederlesen

- Messwerte: `~/.cache/llb-boden-back/gebaeudefuss/{anker.json, fuss.json, material.json}`
- Nahaufnahmen: `turm-hovel-06000726-nah.png`, `haus-tudor-0600083D-nah.png`,
  `turm-trestle-0600083E-nah.png`
- Tint der Unterkante: `unterkante-turm-06000726.png`, `unterkante-haus-0600083D.png`
- Proben (wiederholbar): `probe_gebaeude.py`, `probe_material.py`, `probe_fuss.js`,
  `probe_nahaufnahme.js`, `probe_unterkante.py`
- Code: `experimente/weltkarte/3d/{build_objekte.py:1522–1540, 2183}`,
  `experimente/weltkarte/3d/welt/welt.js:1073, 4814, 4974, 2182–2188`
- Plandaten: `~/.cache/llb-rest/objekte/{manifest-meshes,manifest-texturen}.json` (Stand-Export)
