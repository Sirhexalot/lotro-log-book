# Adlerflug: WASD tot nach einer Auswahl in den Dropdowns

Repo `/Users/adrian/Developer/Lotro/lotro-log-book-weltkarte`, Branch `experiment/weltkarte`,
13.12.2026. Nichts committet. Eigene Kopie und eigener Port 8846, die Server des Nutzers
(8840/8843/8844) blieben unberührt.

## Ursache (belegt)

Datei `experimente/weltkarte/3d/welt/welt.js`.

1. Die drei Dropdowns reagieren auf `change`, fassen den Fokus aber nicht an –
   `welt.js:525-533` (Region), `534-542` (Gebiet), `543-549` (Untergebiet). Ein natives
   `<select>` behält nach einer Auswahl den Fokus.
2. Der Tastenhandler des Controllers sitzt auf `window`, steigt aber bei jedem Ereignis aus,
   das auf einem Formularelement landet – `welt.js:7364-7365`:

   ```js
   window.addEventListener('keydown', (event) => {
       if (/INPUT|SELECT|TEXTAREA/.test((event.target && event.target.tagName) || '')) return;
   ```

   Mit dem Fokus im `<select>` ist `event.target` das Select, der Handler kehrt in Zeile 7365
   zurück, `keys.add(key)` in Zeile 7368 läuft nie. `moveCamera()` (normale Ansicht,
   `welt.js:7679`) und `flugSchritt()` (Flug, `welt.js:7798`) lesen aber genau dieses Set
   `state.keys` – es bleibt leer, die Kamera steht. Betroffen sind alle Tasten dieses Handlers: W/A/S/D, Q/E, Leertaste,
   Shift und auch F (Flug starten/beenden, Zeile 7371) und Escape (7376).
3. Zweiter, sichtbarer Schaden derselben Ursache: die Buchstaben laufen in die
   Type-ahead-Suche des Selects. Im Vorher-Lauf wechselte die Auswahl von selbst von „Angmar"
   auf „Dunland-Überblick", nachdem im Flug A/S/D gedrückt wurden (`fokus-vorher.json`,
   `wahl2.wahl.value`). Der Spieler fliegt also nicht nur nicht, er verstellt nebenbei das Gebiet.

Der Fokus selbst war die einzige Ursache: mit `document.activeElement` außerhalb des Formulars
funktioniert derselbe Tastenweg (Referenzmessung W vor jeder Auswahl, Vorher-Lauf: Tempo 0 →
5,28, +5,11 Einheiten).

## Fix

Minimal, zwei Stellen, keine neuen globalen Listener, die Ausnahmeliste für Textfelder bleibt
unverändert:

- `experimente/weltkarte/3d/welt/welt.html:45` – `#szene` bekommt `tabindex="-1"`, damit das
  Karten-Canvas programmatisch den Fokus nehmen kann, ohne in die Tab-Reihenfolge zu geraten.
- `experimente/weltkarte/3d/welt/welt.js:552-560` – neue Hilfe `fokusKarte()`, die den Fokus
  auf das Canvas legt (`preventScroll`, kein Springen der Seite).
- `welt.js:532`, `541`, `548` – jeder der drei `change`-Handler ruft sie nach seiner Auswahl auf.

Damit gilt: nach einer Auswahl steht der Fokus auf `CANVAS#szene`, die Tasten erreichen den
Controller wieder; in echten Textfeldern (`INPUT`, `TEXTAREA`) bleibt der Handler weiter
gesperrt, dort fliegt nichts weg. Textfelder und Suchfelder ruft der Fix überhaupt nicht auf –
er hängt ausschließlich an den drei Dropdowns.

## Nachweis (Playwright, eigener Port 8846)

Aufbau: `serve_welt.py --port 8846 --welt ~/.cache/llb-boden-back/flug/fokus-welt` (eigene
Kopie: Daten als Symlinks auf `~/.cache/llb-weltkarte-3d/welt-flug`, die drei App-Dateien als
Symlinks auf das Repo). Prüfskript `experimente/weltkarte/3d/probe_flug_fokus.js`, Läufe
`vorher` und `nachher`, Ergebnis-JSON `~/.cache/llb-boden-back/flug/fokus-vorher.json` bzw.
`fokus-nachher.json`, Bilder in `bilder/fokus-vorher/`, `bilder/fokus-nachher/`.

Ablauf je Lauf: Flug über den Knopf „Fliegen" starten, bekannten Flugzustand setzen (waagerecht,
12 Einheiten über Grund, Tempo 0 für W/A/D, 10 für S und Leertaste), im Dropdown „Gebiet" real
wählen (Fokus aufs Feld, Option setzen, `change` feuert), dann die Taste wirklich drücken
(500/600 ms) und Position und Tempo vorher/nachher lesen. `state.keys` und ein Keydown-Log mit
`event.target` werden mitgeschrieben.

Auswahl: „Breeland" → „Angmar", `auswahlNach = Angmar` in beiden Läufen (der Gebietswechsel
selbst funktioniert also unverändert).

### Vor dem Fix (`fokus-vorher.json`)

| Messung | Fokus nach der Wahl | Position vorher → nachher (x, y, z) | Tempo | `state.keys` | Ziel des Tastendrucks |
|---|---|---|---|---|---|
| W | `SELECT#sel-gebiet` | (‑51,2 · 100,9 · ‑7,7) → unverändert | 0 → 0 | `[]` | `SELECT#sel-gebiet` |
| A | `SELECT#sel-gebiet` | unverändert | 0 → 0 | `[]` | `SELECT#sel-gebiet` |
| S | `SELECT#sel-gebiet` | nur Restflug, Taste ohne Wirkung | 10 → 10 | `[]` | `SELECT#sel-gebiet` |
| D | `SELECT#sel-gebiet` | unverändert | 0 → 0 | `[]` | `SELECT#sel-gebiet` |
| Leertaste | `SELECT#sel-gebiet` | nur Restflug, Schweben greift nicht | 10 → 10 | `[]` | `SELECT#sel-gebiet` |
| W nach zweiter Wahl | `SELECT#sel-gebiet` | unverändert | 0 → 0 | `[]` | `SELECT#sel-gebiet` |

Referenz vor jeder Auswahl: W bewegt (0 · 0 · +5,11), Tempo 0 → 5,28, `keys ['w']`. Ohne Taste
bei Tempo 0: keine Bewegung. Alle Fehlschläge sind also der Fokus, nicht die Messung.

### Nach dem Fix (`fokus-nachher.json`)

| Messung | Fokus nach der Wahl | Position vorher → nachher (x, y, z) | Tempo | `state.keys` | Ziel des Tastendrucks |
|---|---|---|---|---|---|
| W | `CANVAS#szene` | (0 · 0 · 0) → (0 · 0 · +1,95) | 0 → 2,83 | `['w']` | `CANVAS#szene` |
| A | `CANVAS#szene` | x ‑1,45, y/z 0 | 0 → 0 | `['a']` | `CANVAS#szene` |
| S | `CANVAS#szene` | z +8,54 (Abbremsen), Tempo fällt | 10 → 6,02 | `['s']` | `CANVAS#szene` |
| D | `CANVAS#szene` | x +1,13, y/z 0 | 0 → 0 | `['d']` | `CANVAS#szene` |
| Leertaste | `CANVAS#szene` | y unverändert (0), Tempo fällt auf Schwebe | 10 → 2,84 | `[' ']` | `CANVAS#szene` |
| W nach zweiter Wahl („Angmar" → „Breeland") | `CANVAS#szene` | z +3,50 | 0 → 2,93 | `['w']` | `CANVAS#szene` |

Alle zehn Prüfpunkte des Skripts grün: `referenzW`, `wNachWahl`, `aNachWahl`, `dNachWahl`,
`sNachWahl`, `leertasteNachWahl`, `ohneTasteStill`, `zweiteWahlFliegt`, `textfeldTippt`,
`textfeldFliegtNicht`. Keine Konsolenfehler.

Anmerkung zur Messung: das Flugzeug behält ohne Tastendruck sein Tempo (so gebaut, siehe
Kommentar in `flugSchritt`). Deshalb wird W/A/D bei Tempo 0 gemessen – dort bewegt sich ohne
Taste nachweislich nichts (`ohneTaste`-Kontrolle: 0). Die S- und Leertasten-Zeile im
Vorher-Lauf zeigt nur diesen Restflug, keine Tastenwirkung.

### Gegentest Textfeld

Ein echtes `<input type="text">` wird für den Test in die Seite gehängt (die Seite selbst hat
kein Textfeld; der Schutz gilt für künftige Suchfelder). Feld anklicken, „wasd" tippen:
Feldinhalt `wasd`, Keydown-Ziel `INPUT#fokus-probe-feld`, Flugposition und Tempo unverändert
(Strecke 0, Tempo 0 → 0) – in beiden Läufen. In Textfeldern fliegt also nichts weg.

### Zusatzprüfung der Dropdowns selbst

`~/.cache/llb-boden-back/flug/pruefe_auswahl.js` (Einmalprüfung, gleiche Schritte wie
`_check_dbg.js`): Region „Rhovanion" → Gebiet „Moria" → Untergebiet „Zelem-melek". Ergebnis:
Fokus nach jeder der drei Auswahlen `CANVAS#szene`, Titel „Zelem-melek", `state.region = 2`,
`sel-untergebiet = 268442347`, 40+ Blöcke gestreamt, danach W im Flug: Position
(‑107,287 · 12,524 · ‑14,640) → (‑107,287 · 12,524 · ‑14,038), Tempo 0 → 1,652. Keine
Konsolenfehler. Die Auswahl-Handler bleiben also vollständig funktionsfähig.

Sichtprüfung: `bilder/fokus-nachher/nach-wahl.png` zeigt keine Fokus-Umrandung um das Canvas,
kein Layout- oder Stilwechsel.

Bewusste Nebenwirkung: Ein reiner Tastaturnutzer, der im Kopfbereich mit Tab die Selects
durchgeht, landet nach jeder Auswahl auf dem Canvas und kommt mit Tab am Anfang der Leiste
wieder in die Bedienelemente. Das ist die vom Auftrag verlangte Richtung („Fokus an das
Karten-Canvas"), nicht ein zusätzlicher Eingriff.

## Geänderte Dateien

- `experimente/weltkarte/3d/welt/welt.js` (Hilfe `fokusKarte`, drei Aufrufe; `welt.js:532`, `541`,
  `548`, `552-560`)
- `experimente/weltkarte/3d/welt/welt.html` (`tabindex="-1"` am Canvas, Zeile 45)
- neu: `experimente/weltkarte/3d/probe_flug_fokus.js` (Prüfskript im ohnehin unversionierten Ordner)

Der Ordner `experimente/weltkarte/3d/` ist im Repo unversioniert, daher gibt es keinen
`git diff`; die genannten Zeilen sind der ganze Eingriff. Kein Commit, kein Push.

## Wiederholen

```bash
python3 experimente/weltkarte/3d/serve_welt.py --port 8846 \
  --welt "$HOME/.cache/llb-boden-back/flug/fokus-welt"
NODE_PATH=/opt/homebrew/lib/node_modules LLB_FOKUS_URL=http://127.0.0.1:8846/ \
  node experimente/weltkarte/3d/probe_flug_fokus.js nachher
NODE_PATH=/opt/homebrew/lib/node_modules \
  node "$HOME/.cache/llb-boden-back/flug/pruefe_auswahl.js" http://127.0.0.1:8846/
```

Für den Vorher-Lauf die App-Dateien in der Kopie auf den Stand vor dem Fix zeigen lassen
(`welt.js`/`welt.html` ohne `fokusKarte` und ohne `tabindex`).
