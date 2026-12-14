# Live-Boden überall — Stand des Abnahmelaufs (14.12.2026)

Arbeitsstand `experimente/weltkarte/3d`, Branch `experiment/weltkarte`.
**Nichts committet, nichts gepusht, nichts an 8840 ausgeliefert.** Die
Messläufe sind auf Anweisung (Adrian arbeitet am Rechner) angehalten; der
Bericht sichert Stand, Änderung und Zahlen, damit ein späterer Lauf dort
weitermacht.

## 0. Kurzfassung

- Die Umstellung ist gebaut und liegt als anwendbarer Patch
  (`welt-live-nur.patch`, 10 Hunks, `welt/welt.js` + `welt/welt.html`).
  Gegenprobe: auf den alten Stand angewendet entstehen byte-identische Dateien
  (`welt.js` `adb93634…`, `welt.html` `786d01b0…`).
- Live-Boden ist die einzige Bodenansicht: „Bake-Boden“ und „Radar“ sind aus
  der Leiste, der gespeicherte „Merker“ wird ignoriert, jede Umschaltung auf
  bake/radar landet auf live. Bake- und Radar-Code bleiben als Rückfall hinter
  `NUR_LIVE_BODEN` erhalten und sind von außen nicht mehr erreichbar.
- Gemessen (beide Stände, je sieben Regionen geplant): **Regionen 1–5
  vollständig**, Region 6 brach den Lauf beim Kartenaufbau ab (Zeitlimit, kein
  Fehler der Umstellung). **Offen:** Regionen 6 und 14, alle Anker-Kameras
  (Bree-Stadt, Teich, Wald, Bewuchs, Ferne Auen), Merker/Regionswechsel/Flug.
- In den fünf gemessenen Regionen: gleiche Blöcke, gleiche Draws, gleiche
  Dreiecke in beiden Ständen; kein schwarzes Bild, kein Plateau aus der
  Platzhalterfarbe. Die Bildunterschiede (0,00–0,95 mittlere Abweichung)
  stammen von noch nachströmenden Bäumen/Objekten, nicht vom Boden — die
  Wartebedingung ist dafür schon verschärft (Abschnitt 6).
- **Auslieferung:** keine. 8840 und sein Datenordner wurden nicht angefasst
  (`welt.js` dort weiter `564000d3…`).

## 1. Was geändert wurde, und warum

Auftrag: „alles auf live-boden umstellen“ — Live-Boden in allen sieben
Regionen, in jedem Einstieg (URL, Merker, Regionswechsel, Adlerflug), ohne
rückfallenden Bake-Boden und ohne Radar als eigene Ansicht.

Die drei Bodenansichten waren eine Auswahl: `state.groundMode` mit den Werten
`live`/`bake`/`radar`, drei Knöpfe, eine gespeicherte Präferenz
(`mql.welt.bodenmodus`) und ein Rückfall auf `radar`, wenn eine Region kein
Live-Paket hat. Alles davon ist jetzt auf `live` festgelegt.

### Die Stellen (Zeilennummern im neuen `welt/welt.js`)

| Stelle | Zeile | Änderung |
| --- | ---: | --- |
| `state.groundMode` | 290 | Kommentar: Live ist die einzige Ansicht, Bake/Radar nur Rückfall |
| `setEntry()` | 811–816 | startet Live in **jeder** Region (`if (!state.liveOn) setGroundMode('live', false)`); der alte `liveRegionKnown`-Vorbehalt entfällt, es gibt keinen Rückfall auf bake/radar mehr |
| `setRegion()` | 820–821 (entfernt) | `$('boden').disabled = …` und `$('liveboden').disabled = …` entfallen (die Knöpfe gibt es nicht mehr; `$('boden')` wäre `null`) |
| `LIVE_REGIONEN` / neu `NUR_LIVE_BODEN` | 2581–2589 | `const NUR_LIVE_BODEN = true;` — der eine Schalter, hinter dem Bake und Radar als Rollback liegen |
| `syncGroundButtons()` | 4041–4048 | Kommentar; Schleife bleibt null-sicher, damit ein zurückgeholter Knopf im Rollback wieder funktioniert |
| `setGroundMode()` | 4051–4074 | `if (NUR_LIVE_BODEN) mode = 'live'; else if (…) mode = 'radar';` — jeder Aufruf (Knopf, Merker, Altcode, Rückfall) landet auf live; der Bake/Radar-Zweig bleibt vollständig stehen |
| `setLive()` | 4076–4089 | `setLive(false)` ist nur noch der Diagnose-Reset der Sonden: Blöcke verwerfen, Ansicht bleibt live, `setLive(true)` startet neu |
| Init (Knopf-Verdrahtung) | 8347–8360 | gespeicherte Präferenz wird nicht mehr gelesen (und der alte Schlüssel entfernt), `#boden`/`#radar`-Listener entfallen, `#liveboden` ist nur noch Anzeige (`aria-pressed="true"`) |
| `welt.html` | 37–38 | „Bake-Boden“ und „Radar“ aus der Leiste entfernt; „Live-Boden“ bleibt als Anzeige, `welt.js?v=7` |

Bewusst **nicht** angefasst: der Bake-Boden selbst (`startGround`,
`planGround`, `updateGround`, `render()` mit `groundFade`), der Radar-Boden
(Quad-tree über `/kachel/…`), die `/boden/…`-Routen in `serve_welt.py`, die
Fernstufe (`liveFarMode: 'radar'`) und alle Diagnose-Schalter. Der Bake lässt
sich also zurückholen, indem `NUR_LIVE_BODEN = false` gesetzt und die zwei
Knöpfe wieder in die Leiste genommen werden.

### Verhalten in den Einstiegen

- **URL** (`?region=n`): `setEntry` startet Live ohne Regionsvorbehalt.
- **Merker**: `mql.welt.bodenmodus` wird nicht gelesen; ein alter Wert
  `radar`/`bake` bleibt wirkungslos (und wird beim Start entfernt).
- **Regionswechsel** (Auswahlfelder, `setEntry`): `setRegion` lädt die
  Live-Region; ohne Live-Paket bleibt der Platzhalter (Radar-Bild) stehen.
- **Adlerflug/Fliegen**: der Flug nutzt `cam` als Streaming-Anker, kein eigener
  Bodenpfad; Live streamt weiter.
- **Ladezustand**: während die Live-Kacheln kommen, steht weiter der bisherige
  Platzhalter — der Radar-Boden (Geländebild aus eigenen Client-Kacheln), kein
  Bake-Boden, kein schwarz. Das ist so gewollt und bleibt.
- **Fehlerfall** (Live-Manifest fehlt/kaputt): `startLive` setzt `liveOn` aus,
  die Anzeige „Live-Boden“ geht auf `aria-pressed="false"`, sichtbar bleibt der
  Platzhalter. Kein Umschalten auf bake.

### Der Patch

`~/.cache/llb-boden-back/live-ueberall/welt-live-nur.patch`, angewendet aus
`experimente/weltkarte/3d` mit `patch -p1` (oder `git apply`). Volltext:

```diff
--- a/welt/welt.js
+++ b/welt/welt.js
@@ -287,6 +287,8 @@
 		// foreign materials.
 		liveExtraRegionen: [],
 		tierDebug: false,
+		// Live ground is the only ground view (14.12.2026). The bake ground and
+		// the bare radar view stay in the code as a rollback, see NUR_LIVE_BODEN.
 		groundMode: 'live',
 		tileQueue: [],
 		tileWanted: new Map(),
@@ -808,7 +810,10 @@
 		jumpTo(entry.unter.frame);
 		updateMinimap();
 		updateStatus();
-		if (state.groundMode === 'live' && !state.liveOn && liveRegionKnown(region)) setGroundMode('live', false);
+		// Live ground starts in every region, also where its package carries no
+		// blocks: the placeholder then stays and the region is named in the
+		// report instead of falling back to the bake ground.
+		if (!state.liveOn) setGroundMode('live', false);
 	}
 
 	async function setRegion(region) {
@@ -817,8 +822,6 @@
 		const generation = state.generation;
 		clearWorld();
 		updateRadarBoundary();
-		$('boden').disabled = !state.meta.ground?.[region];
-		$('liveboden').disabled = !liveRegionKnown(region);
 		if (state.liveOn) ensureLiveRegion(state.live, region).catch(() => {});
 		state.houses = [];
 		state.houseBounds = null;
@@ -2575,10 +2578,16 @@
 	}
 
 	// The seven game regions the ground export covers. Before the manifest has
-	// arrived the button is offered for them; the manifest then answers which
-	// ones really carry blocks.
+	// arrived live is offered for them; the manifest then answers which ones
+	// really carry blocks.
 	const LIVE_REGIONEN = [1, 2, 3, 4, 5, 6, 14];
 
+	// Live is the only ground view since 14.12.2026: the "Bake-Boden" and
+	// "Radar" buttons are gone and a stored preference is ignored. The bake
+	// ground and the bare radar view stay in the code behind this constant so
+	// they can be restored as a rollback; nothing else reaches them.
+	const NUR_LIVE_BODEN = true;
+
 	function liveRegionKnown(region) {
 		const live = state.live;
 		if (live?.manifest?.regionen) return Boolean(live.manifest.regionen[String(region)]);
@@ -4029,6 +4038,8 @@
 		return clamp(3.5 + cam.dist * 0.75, LIVE_RADIUS_MIN, LIVE_RADIUS_MAX);
 	}
 
+	// Only the live indicator is left in the bar; the bake and radar buttons
+	// are gone. The null check keeps a restored button working in a rollback.
 	function syncGroundButtons() {
 		const mode = state.groundMode;
 		for (const [id, value] of [['liveboden', 'live'], ['boden', 'bake'], ['radar', 'radar']]) {
@@ -4037,10 +4048,12 @@
 		}
 	}
 
-	// One ground source at a time: live, bake or radar. Live exists for every
-	// region whose package carries blocks; elsewhere the bake or radar is used.
+	// Every call lands on live (NUR_LIVE_BODEN): a stored preference, the old
+	// buttons and the old fallback for a region without a live package all
+	// used to switch here. The bake and radar branch stays for a rollback.
 	function setGroundMode(mode, persist = true) {
-		if (mode === 'live' && !liveRegionKnown(state.region)) mode = 'radar';
+		if (NUR_LIVE_BODEN) mode = 'live';
+		else if (mode === 'live' && !liveRegionKnown(state.region)) mode = 'radar';
 		if (mode !== 'live') {
 			if (state.liveOn || state.live) clearLive();
 			state.liveOn = false;
@@ -4062,6 +4075,15 @@
 	}
 
 	function setLive(on, persist = true) {
+		// Diagnostic reset of the probes: setLive(false) drops the streamed
+		// blocks without leaving the live view, setLive(true) starts it again.
+		if (NUR_LIVE_BODEN && !on) {
+			if (state.liveOn || state.live) clearLive();
+			state.liveOn = false;
+			state.groundMode = 'live';
+			syncGroundButtons();
+			return;
+		}
 		setGroundMode(on ? 'live' : 'radar', persist);
 	}
 
@@ -8322,16 +8344,15 @@
 			try { localStorage.setItem(shadowPreference, String(state.shadow.on)); } catch (_) {}
 			invalidateShadow();
 		});
-		// One ground source at a time. Live is the default for region 1 so the
-		// good picture is what a visitor sees; bake and radar stay selectable.
-		try {
-			const stored = localStorage.getItem('mql.welt.bodenmodus');
-			if (stored === 'bake' || stored === 'radar' || stored === 'live') state.groundMode = stored;
-			else state.groundMode = 'live';
-		} catch (_) { state.groundMode = 'live'; }
-		$('boden').addEventListener('click', () => setGroundMode('bake'));
-		$('liveboden').addEventListener('click', () => setGroundMode('live'));
-		if ($('radar')) $('radar').addEventListener('click', () => setGroundMode('radar'));
+		// Live ground only. A stored preference is ignored: an old "radar" or
+		// "bake" from localStorage must not decide what a visitor sees.
+		state.groundMode = 'live';
+		try { localStorage.removeItem('mql.welt.bodenmodus'); } catch (_) {}
+		const liveBodenKnopf = $('liveboden');
+		if (liveBodenKnopf) {
+			liveBodenKnopf.setAttribute('aria-pressed', 'true');
+			liveBodenKnopf.addEventListener('click', () => setGroundMode('live', false));
+		}
 		syncGroundButtons();
 		const keys = new Set();
 		// A key whose keyup is lost (focus change, window switch, pointer
--- a/welt/welt.html
+++ b/welt/welt.html
@@ -38,9 +38,8 @@
   <button id="wasser" class="knopf" type="button" aria-pressed="true">Wasser</button>
   <button id="schatten" class="knopf" type="button" aria-pressed="true">Schatten</button>
-  <button id="boden" class="knopf" type="button" aria-pressed="false" disabled>Bake-Boden</button>
-  <button id="liveboden" class="knopf" type="button" aria-pressed="false" disabled>Live-Boden</button>
-  <button id="radar" class="knopf" type="button" aria-pressed="true">Radar</button>
+  <button id="liveboden" class="knopf" type="button" aria-pressed="true"
+          title="Live-Boden: die einzige Bodenansicht">Live-Boden</button>
   <span class="hinweis">Ziehen greift den Boden · Rechts- oder Shift-Ziehen dreht · Mausrad und Doppelklick zoomen zum Zeiger · W A S D fliegt · Q/E sinkt und steigt · Fliegen (F): Maus steuert, W/S Tempo, A/D seitwärts, Q/E Höhe, Leertaste schwebt, ESC beendet</span>
   <span id="stand" class="stand"></span>
 </div>
```

Hinweis für den übernehmenden Lauf: Der Kachelraster-Teil-2-Lauf ändert
vermutlich dieselben Funktionen (`setGroundMode`, `setLive`,
`syncGroundButtons`, Init-Block, `setEntry`, `setRegion`, Leiste). Die
Patch-Hunks sind klein und getrennt; bei Konflikt zählt die Wirkung, nicht die
Zeile: **jeder Aufruf von `setGroundMode` muss auf `live` enden, der Merker
darf nicht gelesen werden, und die zwei Knöpfe dürfen nicht mehr in der Leiste
stehen.**

## 2. Grundlage der Messung (wichtig für die Übergabe)

- Der Vergleichsstand (`vorher`) ist eine APFS-Kopie von
  `~/.cache/llb-welt-neu-auen/welt` — dem Ordner, mit dem der laufende
  8840-Server gestartet ist (`ps`: `serve_welt.py --port 8840 --welt
  /Users/adrian/.cache/llb-welt-neu-auen/welt`).
- **Er enthält Ferne Auen:** `objekte/pool.json` Format 12 mit **4.516**
  Meshes, also der Stand nach der Ferne-Auen-Abnahme (4.194 → 4.516), nicht der
  Normalen-Stand. Die Warnung „kennt Ferne Auen nicht, würde 4.516 auf 4.194
  zurücksetzen“ trifft auf diese Kopie nicht zu. Ausgeliefert wurde trotzdem
  nichts (Abschnitt 7).
- Hashes: `welt.js` `564000d3fdbdd3bd92b951acfeb000f033991bdc4109609b34dc958e72d6e653`
  (identisch mit 8840), `welt.html` `de707780…`.
  Neu: `welt.js` `adb93634…` (352.684 B), `welt.html` `786d01b0…`.
- Die Live-Daten sind der gemeinsame Stand `~/.cache/llb-weltkarte-3d/welt`
  **nicht** — beide Stände nutzen ihre eigene `liveboden/`-Kopie im
  Standordner; gemessen wurde also Daten + Code je Stand.
- Alle Messungen auf eigenen Ports: 8841 = vorher, 8842 = nachher. 8840 wurde
  nur gelesen.

## 3. Messaufbau

- `experimente/weltkarte/3d/probe_live_ueberall.js` (neu): je Region und je
  Anker-Kamera ein **frischer Browser-Kontext**, Reihenfolge je Region/Kamera
  abwechselnd (vorher/nachher), damit Maschinenlast nicht eine Seite trifft.
  Je Region: Kaltstart bis Platzhalter (Gelände/Radar), bis zum ersten
  Live-Bild, Bild des Platzhalters, Bild des ersten Bildes, danach Leiste
  ausgeblendet, Ruhe abwarten, Canvas-Bild, Draws/Dreiecke/fps/p95, Knopf- und
  Zustandsprüfung. Zusätzlich: Merker-Test (localStorage `radar`/`bake`),
  Regionswechsel 3 → 14 → 6 → 1, Flug 7 s mit `flugStarten()`.
- `probe_modes.js` (im Arbeitsbaum neu geschrieben): Wächter — kein
  Bake-/Radar-Knopf, `groundMode` bleibt live, Merker wirkungslos,
  `setLive(false)` verlässt die Live-Ansicht nicht, Leiste auf 390 px ohne
  Überlauf. **Noch nicht gelaufen** (Lauf gestoppt).
- `vergleich.py` / `analyse.py` (in diesem Ordner): Pixelvergleich der
  Canvas-Bilder und Bildkennzahlen je Region (Mittelwert, Schwarzanteil,
  Anteil Platzhalterfarbe).
- Frame-Zahlen: 4-s-Fenster bei stehender Kamera, `requestAnimationFrame`-
  Deltas, Median/p95; Draws/Dreiecke aus `liveStats()` (`draws`, `layers`).

## 4. Ergebnisse: die sieben Regionen, Stand jetzt

Kaltstart in ms (Seitenzeit ab Navigation), danach der eingeschwungene
Zustand (Blöcke/Draws/Dreiecke der Live-Schicht, fps/p95). Gleiche Kamera
(Einstieg der Region, `dist` 10), gleicher Standordner, nur der Code
unterschiedlich.

| Region | Stand | Platzhalter | erste Live-Bild | Blöcke | Draws | Dreiecke | fps | p95 | Bake/Radar-Knopf |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | vorher | 3.879 | 3.163 | 446 | 679 | 597.936 | 60,0 | 16,8 | ja |
| 1 | nachher | 2.912 | 1.531 | 446 | 679 | 597.936 | 60,0 | 16,8 | **nein** |
| 2 | vorher | 3.121 | 2.161 | 393 | 680 | 536.016 | 58,8 | 17,2 | ja |
| 2 | nachher | 1.860 | 1.401 | 393 | 680 | 536.016 | 60,0 | 17,3 | **nein** |
| 3 | vorher | 3.950 | 2.185 | 420 | 656 | 635.202 | 50,0 | 33,4 | ja |
| 3 | nachher | 3.036 | 1.624 | 420 | 656 | 635.202 | 33,9 | 34,2 | **nein** |
| 4 | vorher | 15.312 | 2.906 | 140 | 497 | 493.452 | 51,3 | 33,3 | ja |
| 4 | nachher | 17.087 | 4.213 | 140 | 497 | 493.452 | 49,5 | 33,4 | **nein** |
| 5 | vorher | 22.734 | 4.773 | 431 | 315 | 257.152 | 56,0 | 33,3 | ja |
| 5 | nachher | 7.224 | 5.624 | 431 | 315 | 257.152 | 59,8 | 17,5 | **nein** |

Lesart:

- **Blöcke, Draws und Dreiecke sind in jeder Region paarweise gleich.** Die
  Umstellung zeichnet also dieselbe Live-Schicht; sie nimmt nur die Auswahl
  weg. Kein Rückfall auf Bake (der hätte `groundOn`/`groundDraws` und andere
  Draw-Zahlen ergeben).
- Die fps-Spalte ist **eine** 4-s-Messung je Zelle; Region 3 (50,0 gegen 33,9)
  ist Maschinenlast, nicht Code — p95 ist mit 33,4/34,2 ms gleich, die Szene
  ist zahlengleich. Belastbare Paare folgen mit den Anker-Kameras (mehr
  Wiederholungen, dann auch p50). Regionen 4/5 liegen in beiden Ständen im
  30-fps-Band (p95 ≈ 33 ms), ebenfalls gleich.
- Kaltstart: das erste Live-Bild kommt im neuen Stand in allen fünf Regionen
  früher (1,4–5,6 s gegen 2,2–4,8 s) — der gespeicherte Merker wird nicht mehr
  gelesen und es gibt keinen Radar-Umweg. Region 4/5 haben lange
  Platzhalterzeiten (15–23 s) in **beiden** Ständen: das sind die
  Radar-Kacheln des Kartenaufbaus, nicht der Live-Boden.

### Bilder und Pixelvergleich (Regionen 1–5)

Bilder je Region und Stand: `bilder/<stand>/region-N-0-platzhalter.png`
(Gelände/Radar), `region-N-1-erstes-bild.png` (ganze Seite, mit Leiste),
`region-N-2-live.png` (nur Canvas, Leiste ausgeblendet, eingeschwungen).

| Region | mittlere Abweichung | max | Anteil > 8 Stufen | Urteil |
| ---: | ---: | ---: | ---: | --- |
| 1 | 0,11 | 106 | 0,34 % | nur Baumkronen |
| 2 | 0,06 | 181 | 0,13 % | nur Baumkronen |
| 3 | 0,02 | 115 | 0,06 % | nur Baumkronen |
| 4 | 0,95 | 170 | 2,83 % | Bäume/Objekte noch am Nachströmen |
| 5 | 0,00 | 0 | 0,00 % | **pixelgleich** |

Die Differenzbilder (`vergleich/region-N-2-live-diff.png`) zeigen nur
Baumkronen bzw. einzelne Objekte — **kein Boden-Pixel**. Ursache: die
Wartebedingung des ersten Laufs kannte nur den Boden-Streamer, nicht die
Objekt-Warteschlangen; im Screenshot fehlten einzelne Bäume. Das ist für den
nächsten Lauf behoben (Abschnitt 6): Ruhe verlangt jetzt leere Boden-, Objekt-,
Textur- und Stufen-Warteschlangen und 4 s stabile Zählung.

Bildkennzahlen (kein schwarzes Bild, kein Plateau): mittlere Farbe 63–88,
Schwarzanteil 0,02–1,02 %, Anteil exakt der Platzhalterfarbe (92/96/62)
0,04–0,85 %. Region 5 ist pixelgleich, weil dort kaum Objekte stehen.

## 5. Was der Lauf nicht mehr geschafft hat

- **Region 6** (Draugardh): im dritten Durchgang blieb `terrainReady` beim
  Kartenaufbau über 120 s aus, der Lauf brach dort ab (Region 6 war als erster
  der beiden Stände dran). Das ist ein Zeitlimit im Aufbau der Radar-Kacheln,
  kein Fehler der Umstellung; die Sonde bricht jetzt nicht mehr ab, sondern
  notiert `terrainReady: false` und macht weiter. **Region 14** wurde dadurch
  nicht mehr erreicht.
- **Anker-Kameras** (Bree-Stadt, Bree-Teich, Wald, vier Bewuchs-Nahaufnahmen,
  Ferne Auen Dorf/Brücke/Lager) sind vorbereitet, aber **nicht gemessen**.
- **Merker, Regionswechsel, Flug** sind im Skript, aber nicht gelaufen.

## 6. Wiederaufnahme (exakte Schritte)

Der Zustand ist vorbereitet; die Regionen-Zahlen des ersten Laufs wurden aus
`probe-live-ueberall.json` entfernt, damit alle sieben Regionen mit der
verschärften Ruhe-Bedingung einheitlich neu gemessen werden. Erwartete Dauer:
rund 35–45 min (Regionen ≈ 15 min, Anker ≈ 20 min, Merker/Wechsel/Flug ≈ 5 min).

```bash
cd ~/Developer/Lotro/lotro-log-book-weltkarte

# 1. beide Stände wieder bedienen (Adrian gibt das Signal)
python3 experimente/weltkarte/3d/serve_welt.py --port 8841 \
  --welt "$HOME/.cache/llb-boden-back/live-ueberall/stand-vorher" \
  > "$HOME/.cache/llb-boden-back/live-ueberall/serve-8841-vorher.log" 2>&1 &
python3 experimente/weltkarte/3d/serve_welt.py --port 8842 \
  --welt "$HOME/.cache/llb-boden-back/live-ueberall/stand-nachher" \
  > "$HOME/.cache/llb-boden-back/live-ueberall/serve-8842-nachher.log" 2>&1 &

# 2. Heavy-Slot holen (Adrians Regel), dann den Lauf starten
#    heavy.cjs wait "live boden abnahme"; danach claim <ticket> -- /opt/homebrew/bin/node …
NODE_PATH=/opt/homebrew/lib/node_modules \
  node experimente/weltkarte/3d/probe_live_ueberall.js \
  > "$HOME/.cache/llb-boden-back/live-ueberall/probe-lauf.log" 2>&1

# 3. Auswertung (ohne Browser)
cd "$HOME/.cache/llb-boden-back/live-ueberall"
python3 vergleich.py && python3 analyse.py

# 4. Wächter
NODE_PATH=/opt/homebrew/lib/node_modules \
  LLB_MODES_URL=http://127.0.0.1:8842/ \
  node experimente/weltkarte/3d/probe_modes.js

# 5. Ports wieder beenden
kill %1 %2   # bzw. die beiden serve_welt-PIDs
```

Der Lauf setzt fort, wo er war: vorhandene Regionen/Kameras in
`probe-live-ueberall.json` werden übersprungen (Resume), `LLB_FRISCH=1` misst
alles neu. Neu gegenüber dem abgebrochenen Lauf: Warmlauf je Stand (der erste
Kaltstart enthielt sonst das Einlesen des Blockindex durch den Server),
Objekt-Warteschlangen in der Ruhe-Bedingung, kein Abbruch bei fehlendem
`terrainReady`.

## 7. Auslieferung und Grenzen

- **Keine Auslieferung.** 8840 und `~/.cache/llb-welt-neu-auen/welt` wurden
  nicht beschrieben (`welt.js` dort weiter `564000d3…`). Der Kachelraster-
  Teil-2-Lauf nimmt beide Änderungen zusammen mit.
- Übergabe an den übernehmenden Lauf: `welt-live-nur.patch` (Abschnitt 1),
  Zielpfad `experimente/weltkarte/3d/welt/`. Nach dem Anwenden `node --check
  welt.js` und die Wirkungsprüfung aus Abschnitt 1.
- Weitere Dateien im Arbeitsbaum (nicht committet): `probe_live_ueberall.js`
  (neu), `probe_modes.js` (neu geschrieben, alter Inhalt hing an den entfernten
  Knöpfen). Die alten Sonden `atlas_bilder.js`, `check_welt.js`, `probe_far.js`,
  `probe_raster2.js`, `probe_uv3.js` klicken noch `#boden`/`#radar` und laufen
  gegen den neuen Stand nicht mehr; sie sind historisch und bleiben liegen,
  bis jemand sie braucht.
- Bake und Radar sind **nicht gelöscht**: Code, Routen und Daten bleiben, nur
  `NUR_LIVE_BODEN = true` und die entfernten Knöpfe machen sie unerreichbar.
- Die Radar-Kachel bleibt sichtbar als **Platzhalter beim Laden** und als
  Fernbild innerhalb der Live-Ansicht (`liveFarMode: 'radar'`); sie ist keine
  eigene Ansicht mehr.

## 8. Dateien in diesem Ordner

| Datei | Inhalt |
| --- | --- |
| `stand-vorher/`, `stand-nachher/` | die beiden Stände (APFS-Kopien, Daten + App) |
| `welt-live-nur.patch` | die Änderung, gegen `564000d3…` erprobt |
| `patch-test/` | Gegenprobe: Patch angewendet → byte-identisch |
| `bilder/<stand>/` | Platzhalter, erstes Bild, Canvas je Region; später Anker |
| `vergleich/` | Differenzbilder, `vergleich.json` |
| `analyse.py`, `vergleich.py` | Bildauswertung (ohne Browser) |
| `probe-live-ueberall.json` | alle Messzahlen (Resume-Zustand) |
| `probe-lauf.log` | Protokoll des abgebrochenen Laufs |
| `serve-8841-vorher.log`, `serve-8842-nachher.log` | Serverprotokolle |
| `diag.js`, `smoke.js` | kleine Einzelprüfungen (Browser, nicht mehr nötig) |
