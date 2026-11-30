/* Advisor page: the character's gear, bags and vault from the local import.
 *
 * Nothing is computed here beyond what the import proves: slots, items, their
 * own values and the dates the files carry. Recommendations follow in a later
 * step and need the catalogue; this page never guesses one.
 */
(function () {
	'use strict';

	var t = window.MQL_T || function (k) { return k; };
	var speicher = window.MQL_SPEICHER;
	var sprache = window.MQL_SPRACHE || 'de';

	function el(id) { return document.getElementById(id); }
	function text(id, wert) { var feld = el(id); if (feld) { feld.textContent = wert == null ? '' : String(wert); } }
	function zeige(id, sichtbar) { var feld = el(id); if (feld) { feld.hidden = !sichtbar; } }

	/* Slot names the client uses, in the order the game shows them. Left and
	   right of the character, then the weapon row underneath. */
	var LINKS = ['HEAD', 'SHOULDER', 'BACK', 'BREAST', 'HANDS', 'LEGS', 'FEET'];
	var RECHTS = ['LEFT_EAR', 'RIGHT_EAR', 'NECK', 'LEFT_WRIST', 'RIGHT_WRIST',
		'LEFT_FINGER', 'RIGHT_FINGER', 'POCKET'];
	var UNTEN = ['MAIN_MELEE', 'OTHER_MELEE', 'RANGED', 'TOOL', 'CLASS_ITEM', 'BRIDLE'];

	var PLATZ = {
		HEAD: ['Kopf', 'Head', 'Tête'], SHOULDER: ['Schultern', 'Shoulders', 'Épaules'],
		BACK: ['Rücken', 'Back', 'Dos'], BREAST: ['Brust', 'Chest', 'Torse'],
		HANDS: ['Hände', 'Hands', 'Mains'], LEGS: ['Beine', 'Legs', 'Jambes'],
		FEET: ['Füße', 'Feet', 'Pieds'],
		LEFT_EAR: ['Ohrring links', 'Ear left', 'Oreille gauche'],
		RIGHT_EAR: ['Ohrring rechts', 'Ear right', 'Oreille droite'],
		NECK: ['Hals', 'Neck', 'Cou'], LEFT_WRIST: ['Armband links', 'Wrist left', 'Poignet gauche'],
		RIGHT_WRIST: ['Armband rechts', 'Wrist right', 'Poignet droit'],
		LEFT_FINGER: ['Ring links', 'Ring left', 'Bague gauche'],
		RIGHT_FINGER: ['Ring rechts', 'Ring right', 'Bague droite'],
		POCKET: ['Tasche', 'Pocket', 'Poche'],
		MAIN_MELEE: ['Haupthand', 'Main hand', 'Main principale'],
		OTHER_MELEE: ['Nebenhand', 'Off hand', 'Main secondaire'],
		RANGED: ['Fernkampf', 'Ranged', 'Distance'], TOOL: ['Werkzeug', 'Tool', 'Outil'],
		CLASS_ITEM: ['Klassengegenstand', 'Class item', 'Objet de classe'],
		BRIDLE: ['Reittier', 'Mount', 'Monture']
	};
	var SYMBOL = {
		HEAD: '♜', SHOULDER: '◆', BACK: '◩', BREAST: '⬟', HANDS: '✦', LEGS: '║', FEET: '▰',
		LEFT_EAR: '◌', RIGHT_EAR: '◌', NECK: '♢', LEFT_WRIST: '◇', RIGHT_WRIST: '◇',
		LEFT_FINGER: '○', RIGHT_FINGER: '○', POCKET: '▣',
		MAIN_MELEE: '†', OTHER_MELEE: '⬠', RANGED: '➶', TOOL: '⚒', CLASS_ITEM: '✧', BRIDLE: '⌁'
	};
	var WERT = {
		MORALE: ['Moral', 'Morale', 'Moral'], POWER: ['Kraft', 'Power', 'Énergie'],
		ARMOUR: ['Rüstung', 'Armour', 'Armure'], MIGHT: ['Macht', 'Might', 'Puissance'],
		AGILITY: ['Beweglichkeit', 'Agility', 'Agilité'], VITALITY: ['Vitalität', 'Vitality', 'Vitalité'],
		WILL: ['Willenskraft', 'Will', 'Volonté'], FATE: ['Schicksal', 'Fate', 'Destin'],
		CRITICAL_RATING: ['Kritischer Trefferwert', 'Critical rating', 'Score critique'],
		PHYSICAL_MASTERY: ['Physische Beherrschung', 'Physical mastery', 'Maîtrise physique'],
		TACTICAL_MASTERY: ['Taktische Beherrschung', 'Tactical mastery', 'Maîtrise tactique'],
		FINESSE: ['Finesse', 'Finesse', 'Finesse'], RESISTANCE: ['Widerstand', 'Resistance', 'Résistance'],
		PARRY_PERCENTAGE: ['Parieren', 'Parry', 'Parade'], EVADE: ['Ausweichen', 'Evade', 'Esquive'],
		BLOCK: ['Blocken', 'Block', 'Blocage'], ICMR: ['Moral regeneration', 'Morale regeneration', 'Régénération de moral']
	};

	function platzName(key) {
		var satz = PLATZ[key];
		if (!satz) { return key; }
		return satz[{ de: 0, en: 1, fr: 2 }[sprache] || 0];
	}
	function wertName(key) {
		var satz = WERT[key];
		if (!satz) { return key.replace(/_/g, ' ').toLowerCase(); }
		return satz[{ de: 0, en: 1, fr: 2 }[sprache] || 0];
	}
	function zahl(wert) {
		var n = Number(wert);
		if (!isFinite(n)) { return String(wert); }
		return n.toLocaleString({ de: 'de-DE', en: 'en-GB', fr: 'fr-FR' }[sprache] || 'de-DE');
	}
	function datum(stamp) {
		var n = Number(stamp);
		if (!isFinite(n) || n <= 0) { return ''; }
		var d = new Date(n);
		return d.toLocaleDateString({ de: 'de-DE', en: 'en-GB', fr: 'fr-FR' }[sprache] || 'de-DE');
	}
	/* Names may carry the client's escape for typographic quotes. */
	function sauber(name) {
		return String(name || '').replace(/\\q([^\\]*)\\q/g, '„$1“').replace(/\\/g, '').replace(/\s+/g, ' ').trim();
	}

	// --- Which set is on screen ------------------------------------------------
	var lager = 'Taschen';
	var charakter = null;
	var katalogPromise = null;
	var gewaehlterPlatz = null;
	var aktuelleAusrustung = null;
	var direkterVergleich = null;

	// Die Erkennungsbasis kennt jedes Stück, auch eines ohne Quelle. Sie wird in
	// kleinen Teilen geladen: eine Teilladung trägt rund 37 Gegenstände.
	var erkennung = null;
	var erkennungTeile = {};
	var erkennungStand = {};
	var umschmieden = null;
	var skalierung = null;
	var letzterPlatz = null;
	var wertDatei = null;

	function eigeneVersion() {
		var quelle = Array.prototype.find.call(document.scripts, function (geladen) {
			return geladen.src.indexOf('/ratgeber.js') >= 0;
		});
		var version = quelle && new URL(quelle.src).searchParams.get('v');
		return version ? '?v=' + encodeURIComponent(version) : '';
	}

	function ladeTeil(pfad) {
		if (!erkennungTeile[pfad]) {
			erkennungTeile[pfad] = new Promise(function (resolve) {
				var script = document.createElement('script');
				script.src = pfad + eigeneVersion();
				script.onload = resolve;
				// Fehlt eine Teilladung, bleibt der Platz ohne Bezugsstufe; das
				// ist besser als eine geratene Zahl.
				script.onerror = resolve;
				document.head.appendChild(script);
			});
		}
		return erkennungTeile[pfad];
	}

	/** Angaben zu einer Kennung, aus der Erkennungsbasis. */
	function ladeErkennung(ids) {
		var teile = {};
		ids.forEach(function (id) {
			if (id) { teile[id.slice(5, 8)] = true; }
		});
		var ladungen = Object.keys(teile).map(function (teil) {
			return ladeTeil('/erkennung/' + sprache + '/' + teil + '.js');
		});
		return Promise.all(ladungen).then(function () {
			erkennung = window.MQL_ERKENNUNG || {};
			var gefunden = {};
			ids.forEach(function (id) {
				if (id && erkennung[id.slice(5, 8)]) { gefunden[id] = erkennung[id.slice(5, 8)][id] || null; }
			});
			return gefunden;
		});
	}

	function ladeSkalierung() {
		if (window.MQL_SKALIERUNG) { return Promise.resolve(window.MQL_SKALIERUNG); }
		if (!skalierung) {
			skalierung = new Promise(function (resolve) {
				var script = document.createElement('script');
				script.src = '/skalierung.js' + eigeneVersion();
				script.onload = function () { resolve(window.MQL_SKALIERUNG || null); };
				script.onerror = function () { resolve(null); };
				document.head.appendChild(script);
			});
		}
		return skalierung;
	}

	/**
	 * Die Stufe, die ein Stück für diesen Charakter wirklich hat.
	 *
	 * Katalogware trägt ihre Gegenstandsstufe; skalierbare Stücke tragen die
	 * Obergrenze. Ohne die Kurve des Clients wäre „474“ bei Stufe 123 eine
	 * Behauptung von +72, wo tatsächlich 408 steht.
	 */
	function wirksameStufe(row, stufe) {
		var tabelle = window.MQL_SKALIERUNG;
		var index = row[18];
		if (!tabelle || !tabelle.kurven || index === undefined || index < 0) {
			return Number(row[7]) || 0;
		}
		var kurve = tabelle.kurven[index] || [], wert = null;
		for (var i = 0; i < kurve.length; i++) {
			if (kurve[i][0] <= stufe) { wert = kurve[i][1]; }
			else { break; }
		}
		return wert === null ? (Number(row[7]) || 0) : wert;
	}

	function ladeUmschmieden() {
		if (window.MQL_UMSCHMIEDEN) { return Promise.resolve(window.MQL_UMSCHMIEDEN); }
		if (!umschmieden) {
			umschmieden = new Promise(function (resolve) {
				var script = document.createElement('script');
				script.src = '/umschmieden.js' + eigeneVersion();
				script.onload = function () { resolve(window.MQL_UMSCHMIEDEN || null); };
				script.onerror = function () { resolve(null); };
				document.head.appendChild(script);
			});
		}
		return umschmieden;
	}

	/** Ein Skript nachladen; ein Fehler bleibt beim Aufrufer, nie hier. */
	function ladeSkript(pfad) {
		return new Promise(function (resolve) {
			var script = document.createElement('script');
			script.src = pfad + eigeneVersion();
			script.onload = resolve;
			script.onerror = resolve;
			document.head.appendChild(script);
		});
	}

	/**
	 * Die Werte der Katalogstücke.
	 *
	 * Der Gegenstandskatalog trägt nur die Gegenstandsstufe. Die Werte stehen in
	 * einer eigenen Datei (tools/build_ratwerte.py) und werden erst geladen, wenn
	 * der Spieler Kandidaten anfragt. Fehlt sie, bleibt der Stufenvergleich.
	 */
	function ladeWerte() {
		if (window.MQL_GEGENSTAND_WERTE && window.MQL_GEGENSTAND_WERTE.namen) {
			return Promise.resolve(window.MQL_GEGENSTAND_WERTE);
		}
		if (!wertDatei) {
			wertDatei = Promise.all([
				ladeSkript('/gegenstand-werte.js'),
				ladeSkript('/gegenstand-wertarten-' + sprache + '.js')
			]).then(function () {
				var werte = window.MQL_GEGENSTAND_WERTE;
				if (!werte) { return null; }
				/* Werte und Namen stehen in zwei Dateien: die Zahlen sind
				   sprachunabhängig, die Beschriftungen nicht. */
				var arten = window.MQL_WERTARTEN || {};
				werte.namen = arten.namen || {};
				werte.prozent = arten.prozent || {};
				werte.niedriger = arten.niedriger || {};
				return werte;
			});
		}
		return wertDatei;
	}

	/** Werte eines Katalogstücks als {Schlüssel: Zahl}; null ohne Eintrag. */
	function werteEintrag(tabelle, id, stufe, kurveErforderlich) {
		if (!tabelle || !id) { return null; }
		var eintrag = tabelle.items[id];
		if (kurveErforderlich && !tabelle.stat_curves[id]) { return null; }
		if (!eintrag && !tabelle.stat_curves[id]) { return null; }
		var werte = {};
		(eintrag && eintrag[1] || []).forEach(function (paar) {
			var key = tabelle.keys[paar[0]];
			if (key) { werte[key] = Number(paar[1]) || 0; }
		});
		if (stufe && tabelle.stat_curves[id]) {
			tabelle.stat_curves[id].forEach(function (paar) {
				var key = tabelle.keys[paar[0]];
				var value = progressionWert(tabelle.progressions[paar[1]], stufe);
				if (key && value !== null) { werte[key] = value; }
			});
		}
		return {stufe: stufe || (eintrag && eintrag[0]), werte: werte};
	}

	/** Evaluiert die Client-Progression für den effektiven Gegenstandswert. */
	function progressionWert(progression, stufe) {
		if (!progression) { return null; }
		if (progression[0] === 'array') {
			var values = progression[2] || [];
			if (!values.length) { return null; }
			var index = Math.round(Number(stufe)) - progression[1];
			return Number(values[Math.max(0, Math.min(values.length - 1, index))]);
		}
		var points = progression[1] || [];
		if (!points.length) { return null; }
		var level = Number(stufe), first = points[0], last = points[points.length - 1];
		if (level <= first[0]) { return Math.round(first[1]); }
		if (level >= last[0]) { return Math.round(last[1]); }
		for (var i = 0; i < points.length - 1; i++) {
			var a = points[i], b = points[i + 1];
			if (level >= a[0] && level <= b[0]) {
				return Math.round(a[1] + (b[1] - a[1]) * (level - a[0]) / (b[0] - a[0]));
			}
		}
		return null;
	}

	/**
	 * Die Werte des getragenen Stücks.
	 *
	 * Der Import schreibt Werte in Hundertsteln: „Helm des Helden“ trägt dort
	 * 41.900 Beweglichkeit, das Spiel zeigt 419. Verglichen wird deshalb nur mit
	 * den angezeigten Werten. Import und Katalog stimmen überein, solange ein
	 * Stück nicht über eine eigene Stufenkurve auf die Charakterstufe wächst;
	 * sonst zeigt das Spiel Werte einer anderen Stufe – dann bleibt es beim
	 * Stufenvergleich.
	 */
	function eigeneWerte(tabelle, ref, eintrag) {
		if (!tabelle || !ref || !ref.id) { return null; }
		var katalog = werteEintrag(tabelle, ref.id);
		var werte = {}, quelle = 'import';
		((eintrag && eintrag[6]) || []).forEach(function (paar) {
			if (paar && paar[0] != null) { werte[String(paar[0])] = wertAnzeige(paar[1]); }
		});
		if (eintrag && Number(eintrag[4])) { werte.DPS = Number(eintrag[4]); }
		if (!Object.keys(werte).length) {
			if (ref.sc || !katalog) { return null; }
			return {werte: katalog.werte, quelle: 'katalog'};
		}
		/* Importwerte geben die tatsächlich angelegten Werte an. Bei einem
		 * Stück mit eigener Kurve liegen sie deshalb bewusst über dem
		 * Katalog-Grundwert und sind trotzdem die richtige Vergleichsbasis. */
		if (!ref.sc && (!katalog || !werteStimmen(werte, katalog.werte))) { return null; }
		return {werte: werte, quelle: quelle};
	}

	/** Der Import rechnet in Hundertsteln; angezeigt wird der ganze Wert. */
	function wertAnzeige(wert) {
		var n = Number(wert);
		return isFinite(n) ? Math.round(n / 100) : 0;
	}

	/** Zeigen Import und Katalog für dasselbe Stück dieselbe Größenordnung? */
	function werteStimmen(importWerte, katalogWerte) {
		var geprueft = 0, passt = true;
		Object.keys(katalogWerte).forEach(function (key) {
			if (!(key in importWerte)) { return; }
			var a = Math.abs(Number(importWerte[key])), b = Math.abs(Number(katalogWerte[key]));
			if (!a || !b) { return; }
			geprueft++;
			if (a / b > 1.5 || b / a > 1.5) { passt = false; }
		});
		return geprueft === 0 || passt;
	}

	/**
	 * Was ein Kandidat gegenüber dem getragenen Stück gewinnt und verliert.
	 *
	 * Verglichen wird jeder Wert, den eine der beiden Seiten nennt. Fehlt er auf
	 * einer Seite, zählt er als 0 – ein Wert, den nur das getragene Stück hat,
	 * geht also als Verlust ein. „Niedriger ist besser“ gilt nur, wo der
	 * Schlüssel es sagt (Zeiten, Kraftkosten).
	 */
	function wertDelta(eigene, kandidat, tabelle) {
		if (!eigene || !kandidat) { return null; }
		var besser = [], schlechter = [], gesehen = {}, reihenfolge = [];
		[Object.keys(eigene.werte), Object.keys(kandidat.werte)].forEach(function (liste) {
			liste.forEach(function (key) {
				if (!gesehen[key]) { gesehen[key] = true; reihenfolge.push(key); }
			});
		});
		reihenfolge.forEach(function (key) {
			/* Was die Wertedatei nicht kennt, bleibt außen vor: sonst stünde
			   ein Schlüssel wie „HOPE“ als roher Name in der Zeile. */
			if (!tabelle.namen || !tabelle.namen[key]) { return; }
			var unterschied = Number(kandidat.werte[key] || 0) - Number(eigene.werte[key] || 0);
			if (!unterschied) { return; }
			var richtung = (tabelle.niedriger && tabelle.niedriger[key]) ? -1 : 1;
			var posten = {
				key: key, wert: unterschied, besser: (unterschied * richtung) > 0,
				prozent: !!(tabelle.prozent && tabelle.prozent[key])
			};
			(posten.besser ? besser : schlechter).push(posten);
		});
		return {besser: besser, schlechter: schlechter};
	}

	/** Ein Vergleichsposten als Text: „Moral +1.234“, „Beweglichkeit −30“. */
	function deltaText(tabelle, posten) {
		var name = (tabelle.namen && tabelle.namen[posten.key]) || posten.key;
		return name + ' ' + (posten.wert > 0 ? '+' : '−') + zahl(Math.abs(posten.wert)) +
			(posten.prozent ? ' %' : '');
	}

	/**
	 * Die Zeilen unter dem Namen: die stärksten Unterschiede je Seite.
	 *
	 * Beide Seiten bekommen Platz, damit ein kleiner Verlust nicht hinter fünf
	 * Gewinnen verschwindet – im Tausch soll man sehen, was man hergibt. Der
	 * Titel der Zeile nennt alle Unterschiede.
	 */
	function deltaZeilen(tabelle, delta) {
		function nachGroesse(a, b) { return Math.abs(b.wert) - Math.abs(a.wert); }
		var besser = (delta.besser || []).slice().sort(nachGroesse);
		var schlechter = (delta.schlechter || []).slice().sort(nachGroesse);
		var alle = besser.concat(schlechter);
		var gezeigt = besser.slice(0, 4).concat(schlechter.slice(0, 4));
		return {
			zeilen: gezeigt.map(function (posten) {
				return {text: deltaText(tabelle, posten), besser: posten.besser};
			}),
			titel: alle.map(function (posten) { return deltaText(tabelle, posten); }).join(' · ')
		};
	}

	var KATALOG_PLATZ = {
		HEAD: ['HEAD'], SHOULDER: ['SHOULDER'], BACK: ['BACK'], BREAST: ['CHEST'],
		HANDS: ['HAND'], LEGS: ['LEGS'], FEET: ['FEET'],
		LEFT_EAR: ['EAR'], RIGHT_EAR: ['EAR'], NECK: ['NECK'],
		LEFT_WRIST: ['WRIST'], RIGHT_WRIST: ['WRIST'],
		LEFT_FINGER: ['FINGER'], RIGHT_FINGER: ['FINGER'], POCKET: ['POCKET'],
		// Ein Dolch steht im Client als EITHER_HAND: er passt in beide Hände.
		MAIN_MELEE: ['MAIN_HAND', 'EITHER_HAND'],
		OTHER_MELEE: ['OFF_HAND', 'EITHER_HAND'], RANGED: ['RANGED_ITEM'],
		TOOL: ['TOOL'], CLASS_ITEM: ['CLASS_SLOT'], BRIDLE: ['BRIDLE']
	};

	function aktiverCharakter() {
		if (!speicher) { return null; }
		return speicher.aktiv() || null;
	}

	// --- Gear sheet ------------------------------------------------------------
	function zeichneSpalte(ziel, schluessel, plaetze) {
		ziel.textContent = '';
		plaetze.forEach(function (key) {
			var eintrag = (charakter.gear.slots || []).filter(function (s) { return s[0] === key; })[0];
			var knopf = document.createElement('button');
			knopf.type = 'button';
			knopf.className = 'rat-platz';
			knopf.dataset.platz = key;
			knopf.setAttribute('aria-label', platzName(key) + (eintrag && eintrag[2] ? ': ' + eintrag[2] : ''));
			if (eintrag && eintrag[1]) { knopf.classList.add('belegt'); }
			var symbol = document.createElement('span');
			symbol.className = 'rat-symbol';
			symbol.setAttribute('aria-hidden', 'true');
			symbol.textContent = SYMBOL[key] || '◇';
			knopf.appendChild(symbol);
			var name = document.createElement('span');
			name.className = 'rat-platzname';
			name.textContent = platzName(key);
			knopf.appendChild(name);
			knopf.addEventListener('click', function () { zeigePlatz(key, eintrag, knopf); });
			ziel.appendChild(knopf);
		});
	}

	function zeigePlatz(key, eintrag, knopf) {
		gewaehlterPlatz = key;
		aktuelleAusrustung = eintrag;
		direkterVergleich = null;
		letzterPlatz = {key: key, eintrag: eintrag, knopf: knopf};
		document.querySelectorAll('.rat-platz').forEach(function (b) {
			b.setAttribute('aria-pressed', String(b === knopf));
		});
		text('rat-detail-titel', platzName(key));
		text('rat-detail-text', eintrag && eintrag[2] ? sauber(eintrag[2]) : t('rat_platz_leer'));
		var werte = el('rat-detail-werte');
		werte.textContent = '';
		var muster = el('rat-detail-muster');
		muster.textContent = '';
		zeige('rat-kandidaten', false);
		zeige('rat-direktvergleich', false);
		zeige('rat-set-vergleich', false);
		text('rat-kandidaten-liste', '');
		var vorschlagsknopf = el('rat-kandidaten-knopf');
		if (vorschlagsknopf) {
			vorschlagsknopf.textContent = t('rat_kandidaten_knopf');
			vorschlagsknopf.hidden = !KATALOG_PLATZ[key];
		}
		if (!eintrag || !eintrag[1]) { return; }
		/* Die Gegenstandsstufe fehlt im Spielstand oft; sie steht dann in der
		   Erkennungsbasis. Die Herkunft wird genannt, damit keine Zahl als
		   Messwert aus dem Spiel gelesen wird, die nur ein Referenzwert ist. */
		var bezugswert = bezug(eintrag[1], eintrag, null);
		if (bezugswert.level) {
			var stufe = document.createElement('p');
			stufe.className = 'rat-quiet';
			stufe.textContent = t('rat_itemstufe') + ' ' + zahl(bezugswert.level) +
				(bezugswert.stufeQuelle === 'referenz' ? ' ' + t('rat_stufe_referenz') : '');
			werte.appendChild(stufe);
		}
		if (eintrag[4]) {
			var dps = document.createElement('p');
			dps.className = 'rat-quiet';
			dps.textContent = 'DPS ' + zahl(Math.round(Number(eintrag[4])));
			werte.appendChild(dps);
		}
		if (eintrag[6] && eintrag[6].length) {
			var kopf = document.createElement('h4');
			kopf.textContent = t('rat_werte');
			werte.appendChild(kopf);
			var liste = document.createElement('ul');
			liste.className = 'rat-werte';
			eintrag[6].forEach(function (paar) {
				var li = document.createElement('li');
				var wert = wertAnzeige(paar[1]);
				li.textContent = wertName(paar[0]) + ' ' + (wert < 0 ? '−' : '+') + zahl(Math.abs(wert));
				liste.appendChild(li);
			});
			werte.appendChild(liste);
		}
		if (eintrag[7] && eintrag[7].length) {
			var mkopf = document.createElement('h4');
			mkopf.textContent = t('rat_muster');
			muster.appendChild(mkopf);
			var mliste = document.createElement('ul');
			mliste.className = 'rat-werte';
			eintrag[7].forEach(function (paar) {
				var li = document.createElement('li');
				li.textContent = sauber(paar[0]) + (paar[1] ? ' · ' + zahl(paar[1]) : '');
				mliste.appendChild(li);
			});
			muster.appendChild(mliste);
		}
	}

	function ladeGegenstandskatalog() {
		if (window.MQL_GEGENSTAENDE) { return Promise.resolve(window.MQL_GEGENSTAENDE); }
		if (!katalogPromise) {
			katalogPromise = new Promise(function (resolve, reject) {
				var script = document.createElement('script');
				var eigeneQuelle = Array.prototype.find.call(document.scripts, function (geladen) {
					return geladen.src.indexOf('/ratgeber.js') >= 0;
				});
				var version = eigeneQuelle && new URL(eigeneQuelle.src).searchParams.get('v');
				script.src = '/gegenstaende-' + sprache + '.js' +
					(version ? '?v=' + encodeURIComponent(version) : '');
				script.onload = function () {
					if (window.MQL_GEGENSTAENDE) { resolve(window.MQL_GEGENSTAENDE); }
					else { reject(new Error('Gegenstandskatalog fehlt')); }
				};
				script.onerror = reject;
				document.head.appendChild(script);
			});
		}
		return katalogPromise;
	}

	/** Bezugsangaben eines getragenen Stücks: Spielstand, dann Referenz. */
	function bezug(id, eintrag, daten) {
		var ref = {id: id, level: 0, stufeQuelle: '', kat: '', slot: '', at: '', wt: '', sc: false};
		var erkannt = erkennungStand[id] || null;
		var zeile = daten && daten.e ? daten.e.filter(function (r) { return r[0] === id; })[0] : null;
		if (eintrag && Number(eintrag[3])) {
			ref.level = Number(eintrag[3]);
			ref.stufeQuelle = 'import';
		} else if (erkannt && Number(erkannt.l)) {
			ref.level = Number(erkannt.l);
			ref.stufeQuelle = 'referenz';
		} else if (zeile && Number(zeile[7])) {
			ref.level = Number(zeile[7]);
			ref.stufeQuelle = 'referenz';
		}
		/* Der Katalog kennt unsere sieben Gruppen (Schmuck ist dort „Geschmeide“),
		   die Erkennung die Client-Art (Schmuck steht dort unter „Sonstiges“).
		   Für den Vergleich gilt der Katalog; die Erkennung füllt nur, was fehlt. */
		if (zeile) {
			ref.kat = daten.katKey[zeile[3]] || '';
			ref.slot = zeile[5] >= 0 ? (daten.platzKey[zeile[5]] || '') : '';
			ref.at = zeile[12] || '';
			ref.wt = zeile[13] || '';
			ref.sc = !!zeile[16];
		}
		if (erkannt) {
			if (!ref.kat) { ref.kat = erkannt.kat || ''; }
			if (!ref.slot) { ref.slot = erkannt.slot || ''; }
			if (!ref.at) { ref.at = erkannt.at || ''; }
			if (!ref.wt) { ref.wt = erkannt.wt || ''; }
			ref.sc = ref.sc || !!erkannt.sc;
		}
		return ref;
	}

	var SCHMUCK_PLAETZE = ['FINGER', 'EAR', 'WRIST', 'NECK', 'POCKET'];

	/**
	 * Womit ein Stück verglichen wird.
	 *
	 * Der Client führt Schmuck unter „Sonstiges“; im Katalog ist es
	 * „Geschmeide“. Der Platz entscheidet, welche Gruppe gilt.
	 */
	function vergleichsart(ref) {
		if (['ARMOUR', 'WEAPON', 'LEGENDARY_WEAPON', 'LEGENDARY_WEAPON2'].indexOf(ref.kat) >= 0) {
			return ref.kat;
		}
		if (SCHMUCK_PLAETZE.indexOf(ref.slot) >= 0) { return 'JEWELLERY'; }
		return ref.kat || '';
	}


	/** Passt die Art des Katalogeintrags zu der des getragenen Stücks? */
	function artPasst(row, daten, ref) {
		var art = vergleichsart(ref);
		if (art === 'ARMOUR') {
			if (daten.katKey[row[3]] !== 'ARMOUR') { return false; }
			return !(ref.at && row[12] && row[12] !== ref.at);
		}
		if (art === 'WEAPON' || art === 'LEGENDARY_WEAPON' || art === 'LEGENDARY_WEAPON2') {
			return daten.katKey[row[3]] === 'WEAPON';
		}
		return !art || daten.katKey[row[3]] === art;
	}

	/** Mehrere Klassen oder Völker stehen durch Semikolon getrennt im Katalog. */
	function passtZu(wert, eigen) {
		if (!wert) { return true; }
		var eigenes = String(eigen || '').toLowerCase();
		if (!eigenes) { return false; }
		return String(wert).toLowerCase().split(/[;,]/).some(function (teil) {
			return teil.trim() === eigenes;
		});
	}

	/**
	 * Die Auswahl für einen Platz, getrennt von der Darstellung.
	 *
	 * `kandidaten` sind tragbar, schlagen die Bezugsstufe und verlieren in keinem
	 * Wert. `tausch` verliert in mindestens einem Wert, gewinnt aber in einem
	 * anderen – das entscheidet der Spieler. `gesperrt` wäre besser, ist aber noch
	 * nicht tragbar. `deltas` hält je Kennung, was der Vergleich ergeben hat.
	 */
	function waehleKandidaten(daten, ref, stufe, plaetze, vergleich) {
		var kandidaten = [], tausch = [], gesperrt = [], deltas = {}, gesehen = {}, gesehenSperr = {};
		daten.e.forEach(function (row) {
			if (row[5] < 0 || plaetze.indexOf(daten.platzKey[row[5]]) < 0) { return; }
			// Ohne Mindeststufe ist keine Tragevoraussetzung belegt: kein Vorschlag.
			if (!row[14]) { return; }
			if (!artPasst(row, daten, ref)) { return; }
			var wirksam = wirksameStufe(row, stufe);
			var eignung = window.MQL_EIGNUNG && window.MQL_EIGNUNG.zeile(row,
				{stufe: stufe, klasse: charakter.klasse || '', volk: charakter.race || ''});
			var gruende = [];
			if (row[14] && row[14] > stufe) { gruende.push(['stufe', row[14]]); }
			if (row[10] && !passtZu(row[10], charakter.klasse)) { gruende.push(['klasse', row[10]]); }
			if (row[11] && !passtZu(row[11], charakter.race)) { gruende.push(['volk', row[11]]); }
			if (!gruende.length && eignung && eignung.code === 'zu-hoch' && row[14]) {
				gruende.push(['stufe', row[14]]);
			}
			var schluessel = sauber(row[1]) + '|' + wirksam;
			if (gruende.length) {
				// Gesperrt zählt nur, wenn das Stück ohne das Hindernis besser wäre.
				if (!ref.level || wirksam <= ref.level) { return; }
				// Eine Zeile je Art, Stufe und Klasse: die Katalogfamilien
				// unterscheiden sich nur im Beinamen und würden die Liste füllen.
				var gruppe = row[6] + '|' + wirksam + '|' + (row[10] || '');
				if (gesehenSperr[gruppe]) { return; }
				gesehenSperr[gruppe] = true;
				gesperrt.push({row: row, wirksam: wirksam, gruende: gruende,
					nieTragbar: gruende.some(function (grund) { return grund[0] !== 'stufe'; })});
				return;
			}
			if (eignung && ['falsch', 'zu-hoch', 'unklar'].indexOf(eignung.code) >= 0) { return; }
			// Die Bezugsstufe entscheidet: ein Stück mit 402 schlägt keins mit 400.
			if (ref.level && wirksam <= ref.level) { return; }
			if (gesehen[schluessel]) { return; }
			gesehen[schluessel] = true;
			/* Mit Werten entscheidet der Vergleich, nicht die Stufe. Skalierte
			   Stücke werden über die Clientkurve auf wirksamer Stufe verglichen;
			   der Klassen-Hauptwert darf dabei nicht sinken. */
			var katalogWerte = vergleich
				? werteEintrag(vergleich.tabelle, row[0], wirksam, row[18] >= 0) : null;
			var delta = katalogWerte ? wertDelta(vergleich.eigene, katalogWerte, vergleich.tabelle) : null;
			if (vergleich && vergleich.eigene && delta) {
				deltas[row[0]] = delta;
				var hauptwert = vergleich.tabelle.class_priority &&
					vergleich.tabelle.class_priority[charakter.klasse || ''];
				if (hauptwert && Number(katalogWerte.werte[hauptwert] || 0) <
					Number(vergleich.eigene.werte[hauptwert] || 0)) {
					/* Ein Verlust beim Klassen-Hauptwert ist nie ein Upgrade,
					   auch wenn die übrigen Werte zufällig nicht fallen. */
					tausch.push(row);
					return;
				}
				if (!delta.besser.length) { return; }
				if (delta.schlechter.length) { tausch.push(row); return; }
				kandidaten.push(row);
				return;
			}
			kandidaten.push(row);
		});
		function reihenfolge(a, b) {
			var links = a.wirksam || wirksameStufe(a, stufe);
			var rechts = b.wirksam || wirksameStufe(b, stufe);
			return rechts - links ||
				(Number((b.row || b)[14]) || 0) - (Number((a.row || a)[14]) || 0) ||
				String((a.row || a)[1]).localeCompare(String((b.row || b)[1]), sprache);
		}
		kandidaten.sort(reihenfolge);
		tausch.sort(reihenfolge);
		// Stücke einer fremden Klasse oder eines fremden Volkes passen nie; sie
		// stehen nur dann da, wenn es sonst nichts Höheres gibt.
		var spaeter = gesperrt.filter(function (eintrag) { return !eintrag.nieTragbar; });
		if (spaeter.length) { gesperrt = spaeter; }
		// Gesperrtes nach Stärke, bei Gleichstand die früher erreichbare Stufe.
		gesperrt.sort(function (a, b) {
			return b.wirksam - a.wirksam ||
				(Number(a.row[14]) || 0) - (Number(b.row[14]) || 0) ||
				String(a.row[1]).localeCompare(String(b.row[1]), sprache);
		});
		return {kandidaten: kandidaten, tausch: tausch, gesperrt: gesperrt, deltas: deltas};
	}

	/** „Höher, aber noch nicht tragbar“: was der Katalog bietet und warum es wartet. */
	function zeigeGesperrt(daten, ref, stufe) {
		var abschnitt = el('rat-kandidaten-gesperrt');
		var liste = el('rat-gesperrt-liste');
		if (!abschnitt || !liste) { return; }
		var rowUI = window.MQL_TREFFERZEILE;
		var auswahl = waehleKandidaten(daten, ref, stufe,
			KATALOG_PLATZ[gewaehlterPlatz] || []).gesperrt.slice(0, 5);
		liste.textContent = '';
		if (!auswahl.length || !rowUI) { abschnitt.hidden = true; return; }
		abschnitt.hidden = false;
		text('rat-gesperrt-titel', t('rat_gesperrt_titel'));
		text('rat-gesperrt-hinweis', t('rat_gesperrt_hinweis'));
		rowUI.header(liste, {progress: false, levelHeading: rowUI.words.itemLevel});
		auswahl.forEach(function (eintrag) {
			var row = eintrag.row, meta = [];
			eintrag.gruende.forEach(function (grund) {
				if (grund[0] === 'stufe') {
					meta.push(t('rat_mindeststufe') + ' ' + zahl(grund[1]));
				} else if (grund[0] === 'klasse') {
					meta.push(t('rat_gesperrt_klasse').replace('{klasse}', grund[1]));
				} else {
					meta.push(t('rat_gesperrt_volk').replace('{volk}', grund[1]));
				}
			});
			if (row[18] >= 0) { meta.push(t('rat_skaliert').replace('{stufe}', zahl(stufe))); }
			liste.appendChild(rowUI.row(liste, {
				href: '/' + sprache + '/gegenstand/' + row[0] + '/',
				image: row[2] || null,
				icon: 'gegenstand',
				name: sauber(row[1]),
				meta: meta.filter(Boolean).join(' · '),
				levelHeading: rowUI.words.itemLevel,
				values: [{label: rowUI.words.itemLevel, value: zahl(eintrag.wirksam)}],
				eignung: null,
				progress: null
			}));
		});
	}

	/** Legendäre Waffen vergleicht man nicht mit Katalogware, sondern über das Umschmieden. */
	function zeigeUmschmieden(ref, liste, hinweis) {
		ladeUmschmieden().then(function (tabelle) {
			if (!tabelle || !tabelle.stufen) {
				text('rat-kandidaten-titel', t('rat_umschmieden_titel'));
				text('rat-kandidaten-hinweis', t('rat_umschmieden_keins'));
				return;
			}
			var naechste = null;
			for (var i = 0; i < tabelle.stufen.length; i++) {
				var punkt = tabelle.stufen[i];
				if (punkt[1] > (ref.level || 0)) { naechste = punkt; break; }
			}
			text('rat-kandidaten-titel', t('rat_umschmieden_titel'));
			if (!naechste) {
				text('rat-kandidaten-hinweis', t('rat_umschmieden_keins'));
				return;
			}
			text('rat-kandidaten-hinweis', t('rat_umschmieden_text')
				.replace('{stufe}', zahl(naechste[0])).replace('{il}', zahl(naechste[1])));
			liste.textContent = '';
		});
	}

	/** Eine Kandidatenzeile im gemeinsamen Baustein, mit ihren Wertunterschieden. */
	function kandidatenZeile(rowUI, ziel, row, daten, stufe, ref, delta, tabelle) {
		var wirksam = wirksameStufe(row, stufe);
		var meta = [];
		// Art bzw. Gattung aus den Beschriftungen des Katalogs.
		if (row[6] >= 0 && daten.art[row[6]]) { meta.push(daten.art[row[6]]); }
		if (row[9] >= 0 && daten.gattung[row[9]]) { meta.push(daten.gattung[row[9]]); }
		if (row[4]) { meta.push(t('gs_qual_' + row[4])); }
		if (row[18] >= 0) { meta.push(t('rat_skaliert').replace('{stufe}', zahl(stufe))); }
		if (row[14]) { meta.push(t('rat_mindeststufe') + ' ' + zahl(row[14])); }
		if (ref.level && wirksam > ref.level) {
			meta.push('+' + zahl(wirksam - ref.level) + ' ' + t('rat_zur_bezugsstufe'));
		}
		var optionen = {
			href: '/' + sprache + '/gegenstand/' + row[0] + '/',
			image: row[2] || null,
			icon: 'gegenstand',
			name: sauber(row[1]),
			meta: meta.filter(Boolean).join(' · '),
			levelHeading: rowUI.words.itemLevel,
			values: [{label: rowUI.words.itemLevel, value: zahl(wirksam)}],
			eignung: null,
			progress: null
		};
		if (tabelle && delta) {
			var werte = deltaZeilen(tabelle, delta);
			optionen.deltas = werte.zeilen;
			optionen.deltasTitel = werte.titel;
		} else if (tabelle) {
			// Nicht vergleichbar: eigene Stufenkurve oder keine Werte belegt.
			optionen.meta = [optionen.meta, t('rat_werte_fehlt')].filter(Boolean).join(' · ');
		}
		/* Kein Eignungs-Chip: er misst den Abstand der Mindeststufe und würde
		 * ein skaliertes Stück mit Stufe 411 als „überholt“ beschriften,
		 * obwohl es die Bezugsstufe schlägt. Hier zählt die Stufe. */
		return rowUI.row(ziel, optionen);
	}

	/** „Andere Werte im Tausch“: Gewinne und Verluste, die der Spieler abwägt. */
	function zeigeTausch(auswahl, daten, stufe, ref, tabelle) {
		var abschnitt = el('rat-kandidaten-tausch');
		var liste = el('rat-tausch-liste');
		if (!abschnitt || !liste) { return; }
		liste.textContent = '';
		var zeilen = (auswahl.tausch || []).slice(0, 5);
		var rowUI = window.MQL_TREFFERZEILE;
		if (!zeilen.length || !rowUI || !tabelle) { abschnitt.hidden = true; return; }
		abschnitt.hidden = false;
		text('rat-tausch-titel', t('rat_tausch_titel'));
		text('rat-tausch-hinweis', t('rat_tausch_hinweis'));
		text('rat-tausch-anzahl', t('rat_tausch_anzahl')
			.replace('{gezeigt}', zahl(zeilen.length))
			.replace('{gesamt}', zahl((auswahl.tausch || []).length)));
		rowUI.header(liste, {progress: false, levelHeading: rowUI.words.itemLevel});
		zeilen.forEach(function (row) {
			liste.appendChild(kandidatenZeile(rowUI, liste, row, daten, stufe, ref,
				auswahl.deltas[row[0]] || null, tabelle));
		});
	}

	/** Zeigt den gewählten Vorschlag direkt neben dem getragenen Stück. */
	function zeichneDirektvergleich(rows, daten, ref, eigene, tabelle, katalog) {
		var bereich = el('rat-direktvergleich');
		var auswahl = el('rat-vergleich-auswahl');
		var links = el('rat-vergleich-links');
		var rechts = el('rat-vergleich-rechts');
		var werte = el('rat-vergleich-werte');
		if (!bereich || !auswahl || !werte || !rows.length) {
			if (bereich) { bereich.hidden = true; }
			return;
		}
		var nutzbar = rows.filter(function (row) {
			return eigene && werteEintrag(tabelle, row[0],
				wirksameStufe(row, Number(charakter.level) || 0), row[18] >= 0);
		});
		if (!nutzbar.length) { bereich.hidden = true; return; }
		text('rat-vergleich-links-label', t('rat_vergleich_dein'));
		text('rat-vergleich-auswahl-label', t('rat_vergleich_alternative'));
		if (links) { links.textContent = sauber(aktuelleAusrustung && aktuelleAusrustung[2]); }
		auswahl.textContent = '';
		nutzbar.forEach(function (row) {
			var option = document.createElement('option');
			option.value = row[0];
			option.textContent = sauber(row[1]) + ' · ' + t('rat_itemstufe') + ' ' +
				zahl(wirksameStufe(row, Number(charakter.level) || 0));
			auswahl.appendChild(option);
		});
		function render() {
			var row = nutzbar.find(function (item) { return item[0] === auswahl.value; });
			if (!row) { return; }
			direkterVergleich = {row: row, katalog: katalog};
			if (rechts) { rechts.textContent = sauber(row[1]); }
			var kand = werteEintrag(tabelle, row[0],
				wirksameStufe(row, Number(charakter.level) || 0), row[18] >= 0);
			var keys = Object.keys(eigene.werte).concat(Object.keys(kand.werte))
				.filter(function (key, i, alle) { return alle.indexOf(key) === i && tabelle.namen[key]; });
			werte.textContent = '';
			var kopf = document.createElement('div');
			kopf.className = 'rat-vergleich-zeile rat-vergleich-kopf';
			[t('rat_vergleich_wert'), t('rat_vergleich_dein_kurz'),
				t('rat_vergleich_alternative_kurz'), t('rat_vergleich_delta')].forEach(function (label) {
				var zelle = document.createElement('span');
				zelle.textContent = label;
				kopf.appendChild(zelle);
			});
			werte.appendChild(kopf);
			keys.forEach(function (key) {
				var a = Number(eigene.werte[key] || 0), b = Number(kand.werte[key] || 0);
				var d = b - a, lower = tabelle.niedriger && tabelle.niedriger[key];
				var rowEl = document.createElement('div');
				rowEl.className = 'rat-vergleich-zeile';
				var name = document.createElement('span');
				name.textContent = tabelle.namen[key];
				var av = document.createElement('span');
				av.textContent = zahl(a) + (tabelle.prozent[key] ? ' %' : '');
				var bv = document.createElement('span');
				bv.textContent = zahl(b) + (tabelle.prozent[key] ? ' %' : '');
				var dv = document.createElement('strong');
				dv.textContent = d === 0 ? '—' : (d > 0 ? '+' : '−') + zahl(Math.abs(d)) +
					(tabelle.prozent[key] ? ' %' : '');
				if (d) { dv.className = ((d > 0) !== !!lower ? 'besser' : 'schlechter'); }
				rowEl.append(name, av, bv, dv);
				werte.appendChild(rowEl);
			});
			zeichneSetVergleich(row, katalog);
		}
		auswahl.onchange = render;
		bereich.hidden = false;
		render();
	}

	/** Zeigt die echten Teile und Bonus-Schwellen des Sets der Auswahl. */
	function zeichneSetVergleich(row, katalog) {
		var block = el('rat-set-vergleich');
		var teileBox = el('rat-set-vergleich-teile');
		var boniBox = el('rat-set-vergleich-boni');
		if (!block || !teileBox || !boniBox) { return; }
		teileBox.textContent = '';
		boniBox.textContent = '';
		ladeSets().then(function (daten) {
			if (!daten || !block.isConnected || !direkterVergleich ||
				direkterVergleich.row[0] !== row[0]) { return; }
			var index = setIndexVon(daten);
			var setIds = index[row[0]] || [];
			if (!setIds.length) { block.hidden = true; return; }
			var setId = setIds[0];
			var eintrag = daten.sets[setId];
			var ids = eintrag.i || [];
			var catalogRows = {};
			(katalog.e || []).forEach(function (item) { catalogRows[item[0]] = item; });
			var getragen = {};
			(charakter.gear.slots || []).forEach(function (slot) {
				if (slot[1]) { getragen[slot[1]] = true; }
			});
			var bisher = ids.filter(function (id) { return getragen[id]; }).length;
			var danach = bisher + (getragen[row[0]] ? 0 : 1);
			text('rat-set-vergleich-titel', eintrag.n[sprache] || eintrag.n.de || '');
			text('rat-set-vergleich-stand', t('rat_set_vergleich_stand')
				.replace('{vorher}', zahl(bisher)).replace('{nachher}', zahl(danach))
				.replace('{gesamt}', zahl(ids.length)));
			ids.forEach(function (id) {
				var item = catalogRows[id];
				var box = document.createElement('div');
				box.className = 'rat-set-teil' + (getragen[id] ? ' angelegt' : '') +
					(id === row[0] ? ' auswahl' : '');
				var symbol = document.createElement('div');
				symbol.className = 'rat-set-teil-symbol';
				symbol.textContent = SYMBOL[item && item[5] >= 0 ? katalog.platzKey[item[5]] : ''] || '◇';
				var slot = document.createElement('div');
				slot.textContent = item && item[5] >= 0 ? platzName(katalog.platzKey[item[5]]) : '';
				var name = document.createElement('div');
				name.textContent = item ? sauber(item[1]) : '';
				var state = document.createElement('div');
				state.textContent = id === row[0] ? t('rat_set_vergleich_auswahl')
					: getragen[id] ? t('rat_set_vergleich_angelegt') : t('rat_set_vergleich_fehlend');
				box.append(symbol, slot, name, state);
				teileBox.appendChild(box);
			});
			(eintrag.b || []).slice().sort(function (a, b) { return a[0] - b[0]; })
				.forEach(function (bonus) {
					var chip = document.createElement('span');
					chip.className = 'rat-set-bonus-chip' + (bonus[0] <= danach ? ' aktiv' : '')
						+ (bonus[0] > bisher && bonus[0] <= danach ? ' naechster' : '');
					chip.textContent = t('rat_set_vergleich_bonus')
						.replace('{n}', zahl(bonus[0])) + ' · ' + setBonusText(daten, bonus);
					boniBox.appendChild(chip);
				});
			block.hidden = false;
		});
	}

	function zeigeKandidaten() {
		var bereich = el('rat-kandidaten');
		var liste = el('rat-kandidaten-liste');
		if (!bereich || !liste || !gewaehlterPlatz || !charakter) { return; }
		bereich.hidden = false;
		text('rat-kandidaten-hinweis', t('rat_kandidaten_laden'));
		liste.textContent = '';
		var gesperrt = el('rat-kandidaten-gesperrt');
		if (gesperrt) { gesperrt.hidden = true; }
		var tauschFeld = el('rat-kandidaten-tausch');
		if (tauschFeld) { tauschFeld.hidden = true; }
		var aktuell = aktuelleAusrustung;
		Promise.all([ladeGegenstandskatalog(), ladeSkalierung(), ladeWerte()]).then(function (geladen) {
			var daten = geladen[0];
			var tabelle = geladen[2] || null;
			/* The full catalogue loads only after the player asks for candidates. */
			if (!bereich.isConnected || bereich.hidden || !charakter) { return; }
			var ref = bezug(aktuell && aktuell[1], aktuell, daten);
			var stufe = Number(charakter.level) || 0;
			if (ref.kat === 'LEGENDARY_WEAPON' || ref.kat === 'LEGENDARY_WEAPON2') {
				text('rat-kandidaten-titel', t('rat_umschmieden_titel'));
				/* Der Zähler der letzten Liste darf hier nicht stehen bleiben. */
				text('rat-kandidaten-anzahl', '');
				zeigeUmschmieden(ref, liste, 'rat-kandidaten-hinweis');
				// Höhere Katalogware gibt es trotzdem; sie wird genannt, nicht verschwiegen.
				zeigeGesperrt(daten, ref, stufe);
				return;
			}
			var erlaubtePlaetze = KATALOG_PLATZ[gewaehlterPlatz] || [];
			var eigene = tabelle ? eigeneWerte(tabelle, ref, aktuell) : null;
			var vergleich = eigene ? {tabelle: tabelle, eigene: eigene} : null;
			var auswahl = waehleKandidaten(daten, ref, stufe, erlaubtePlaetze, vergleich);
			var kandidaten = auswahl.kandidaten;
			var tausch = auswahl.tausch || [];
			zeichneDirektvergleich(kandidaten.concat(tausch), daten, ref, eigene, tabelle, daten);
			var gesamt = kandidaten.length;
			kandidaten = kandidaten.slice(0, 8);
			/* Der Titel sagt, was die Liste zeigt: ohne Stück in der besseren
			   Liste bleibt sie neutral, statt eine leere Behauptung zu tragen. */
			text('rat-kandidaten-titel', t(!ref.level || (!kandidaten.length && tausch.length)
				? 'rat_kandidaten_titel_platz' : 'rat_kandidaten_titel'));
			/* Die Zeilen kommen aus demselben Baustein wie jede andere Liste:
			 * Symbolkachel, Name, Meta-Zeile, Stufenspalte, Eignungs-Chip. */
			var rowUI = window.MQL_TREFFERZEILE;
			liste.textContent = '';
			if (!kandidaten.length && !(auswahl.tausch || []).length) {
				text('rat-kandidaten-anzahl', '');
				text('rat-kandidaten-hinweis', t(!ref.level ? 'rat_kandidaten_ohne_stand'
					: (vergleich ? 'rat_kandidaten_ohne_werte'
						: (ref.stufeQuelle === 'import' ? 'rat_kandidaten_ohne' : 'rat_kandidaten_ohne_ref'))));
				// Auch ohne Vorschlag bleibt sichtbar, was der Katalog Höheres hat.
				zeigeGesperrt(daten, ref, stufe);
				return;
			}
			var hinweis = t(ref.level ? 'rat_kandidaten_hinweis'
				: 'rat_kandidaten_ohne_vergleich');
			/* Woher die Vergleichswerte stammen, steht am Vergleich selbst. */
			if (tabelle && !eigene) { hinweis = t('rat_vergleich_stufe'); }
			if (eigene && eigene.quelle === 'katalog') { hinweis += ' ' + t('rat_werte_quelle'); }
			text('rat-kandidaten-hinweis', hinweis);
			zeigeGesperrt(daten, ref, stufe);
			zeigeTausch(auswahl, daten, stufe, ref, tabelle);
			text('rat-kandidaten-anzahl', kandidaten.length ? t('rat_kandidaten_anzahl')
				.replace('{gezeigt}', zahl(kandidaten.length))
				.replace('{gesamt}', zahl(gesamt)) : '');
			if (!rowUI) { return; }
			if (kandidaten.length) {
				rowUI.header(liste, {progress: false, levelHeading: rowUI.words.itemLevel});
			}
			kandidaten.forEach(function (row) {
				liste.appendChild(kandidatenZeile(rowUI, liste, row, daten, stufe, ref,
					auswahl.deltas[row[0]] || null, tabelle));
			});
		}).catch(function () {
			text('rat-kandidaten-hinweis', t('rat_kandidaten_ohne_stand'));
		});
	}

	function zeichneAusruestung() {
		var vorhanden = !!(charakter && charakter.gear && charakter.gear.slots && charakter.gear.slots.length);
		zeige('rat-blatt', vorhanden);
		zeige('rat-sets', vorhanden);
		zeige('rat-gear-hinweis', !vorhanden);
		if (!vorhanden) { text('rat-gear-hinweis', t('rat_nicht_importiert')); return; }
		zeichneSpalte(el('rat-spalte-links'), 'links', LINKS);
		zeichneSpalte(el('rat-spalte-rechts'), 'rechts', RECHTS);
		zeichneSpalte(el('rat-spalte-unten'), 'unten', UNTEN);
		var erster = document.querySelector('.rat-platz');
		if (erster) { erster.click(); }
		/* Angaben zu den getragenen Stücken kommen aus der Erkennungsbasis, in
		   Teilladungen und erst nach dem ersten Bild. */
		var ids = (charakter.gear.slots || []).map(function (z) { return z[1]; }).filter(Boolean);
		if (!ids.length) { return; }
		ladeErkennung(ids).then(function (gefunden) {
			erkennungStand = gefunden || {};
			if (letzterPlatz) { zeigePlatz(letzterPlatz.key, letzterPlatz.eintrag, letzterPlatz.knopf); }
		});
	}

	// --- Sets -----------------------------------------------------------
	/* Set-Vervollständigung und Set-Vorschlag. Die Set-Datei entsteht in
	 * tools/build_rat_sets.py; sie wird erst geladen, wenn der Block geöffnet
	 * wird. Der Vergleich mit dem Katalog läuft erst auf Knopfdruck, weil der
	 * Gegenstandskatalog groß ist. */
	var setDaten = null;
	var setDatenPromise = null;
	var setIndexTabelle = null;

	/* Angriffswerte, die ein Set-Bonus nennen kann. Die Kennungen stammen aus
	 * den Client-Werten; der Name steht in der Set-Datei. */
	var SET_ANGRIFF = {
		MIGHT: '268436928', AGILITY: '268438502', WILL: '268435981',
		PHYSICAL_MASTERY: '268452234', TACTICAL_MASTERY: '268452193',
		CRITICAL_RATING: '268451602', FINESSE: '268451747',
		OUTGOING_HEALING: '268448148'
	};

	function ladeSets() {
		if (setDaten) { return Promise.resolve(setDaten); }
		if (setDatenPromise) { return setDatenPromise; }
		setDatenPromise = new Promise(function (fertig) {
			var script = document.createElement('script');
			script.src = '/rat-sets.js' + eigeneVersion();
			script.onload = function () {
				setDaten = window.MQL_RAT_SETS || null;
				fertig(setDaten);
			};
			script.onerror = function () { fertig(null); };
			document.body.appendChild(script);
		});
		return setDatenPromise;
	}

	/** Die Adresse einer Set-Seite in der Sprache der Seite. */
	function setWeg(id) {
		return '/' + sprache + '/' + (sprache === 'fr' ? 'ensemble' : 'set')
			+ '/' + id + '/';
	}

	/** Gegenstands-ID → Set-IDs. */
	function setIndexVon(daten) {
		if (setIndexTabelle) { return setIndexTabelle; }
		setIndexTabelle = {};
		Object.keys(daten.sets).forEach(function (id) {
			(daten.sets[id].i || []).forEach(function (teil) {
				(setIndexTabelle[teil] = setIndexTabelle[teil] || []).push(id);
			});
		});
		return setIndexTabelle;
	}

	/** Ein Bonus-Wert mit Namen, z. B. „+61 Maximale Moral“. */
	function setWertText(daten, paar) {
		var wert = daten.labels[sprache] && daten.labels[sprache][paar[0]];
		if (!wert) { return ''; }
		var zahlWert = Number(paar[1]) || 0;
		if (!zahlWert) { return ''; }
		return (zahlWert > 0 ? '+' : '−') + zahl(zahlWert) + ' ' + wert[0]
			+ (wert[1] ? ' %' : '');
	}

	/** Eine Bonus-Stufe als Text, z. B. „+61 Maximale Moral · +15 Wille“. */
	function setBonusText(daten, bonus) {
		var teile = [];
		(bonus[1] || []).forEach(function (paar) {
			var text = setWertText(daten, paar);
			if (text) { teile.push(text); }
		});
		return teile.join(' · ');
	}

	/** Eine Zeile im Set-Block: Name, Stand, geltende und nächste Boni. */
	function setZeile(daten, setId, stand, abAnzahl) {
		var eintrag = daten.sets[setId];
		var li = document.createElement('li');
		li.className = 'rat-set';
		var kopf = document.createElement('p');
		kopf.className = 'rat-set-kopf';
		var link = document.createElement('a');
		link.href = setWeg(setId);
		link.textContent = eintrag.n[sprache] || eintrag.n.de || '';
		kopf.appendChild(link);
		var standSpan = document.createElement('span');
		standSpan.className = 'rat-set-stand';
		standSpan.textContent = ' · ' + stand;
		kopf.appendChild(standSpan);
		li.appendChild(kopf);
		var boni = (eintrag.b || []).slice().sort(function (a, b) { return a[0] - b[0]; });
		var naechster = null;
		boni.forEach(function (bonus) {
			var text = setBonusText(daten, bonus);
			if (!text) { return; }
			if (bonus[0] <= abAnzahl) {
				var p = document.createElement('p');
				p.className = 'rat-set-bonus';
				p.textContent = t('rat_sets_ab').replace('{n}', zahl(bonus[0])) + ' ' + text;
				li.appendChild(p);
			} else if (!naechster) {
				naechster = bonus;
			}
		});
		if (naechster) {
			var p = document.createElement('p');
			p.className = 'rat-set-bonus rat-set-naechster';
			p.textContent = t('rat_sets_naechster').replace('{n}', zahl(naechster[0]))
				+ ' ' + setBonusText(daten, naechster);
			li.appendChild(p);
		}
		return li;
	}

	/** Die getragenen Sets, sofort aus der Set-Datei. */
	function zeichneGetrageneSets(daten) {
		var liste = el('rat-sets-liste');
		var hinweis = el('rat-sets-hinweis');
		if (!liste) { return; }
		liste.innerHTML = '';
		var index = setIndexVon(daten);
		var getragen = {};
		(charakter.gear.slots || []).forEach(function (eintrag) {
			var id = eintrag[1];
			if (!id) { return; }
			(index[id] || []).forEach(function (setId) {
				getragen[setId] = (getragen[setId] || 0) + 1;
			});
		});
		var ids = Object.keys(getragen).sort(function (a, b) {
			var ea = daten.sets[a], eb = daten.sets[b];
			var va = getragen[a] / (ea.i.length || 1), vb = getragen[b] / (eb.i.length || 1);
			if (va !== vb) { return vb - va; }
			return getragen[b] - getragen[a];
		});
		if (hinweis) {
			hinweis.textContent = ids.length ? t('rat_sets_hinweis') : t('rat_sets_keine');
		}
		ids.forEach(function (setId) {
			liste.appendChild(setZeile(daten, setId, t('rat_sets_stand')
				.replace('{haben}', zahl(getragen[setId]))
				.replace('{gesamt}', zahl(daten.sets[setId].i.length)), getragen[setId]));
		});
	}

	/** Die Werte, die der Import am getragenen Stück nennt, je Platz. */
	function platzWerte(stand) {
		var summen = {};
		Object.keys(stand).forEach(function (platz) {
			var eintrag = stand[platz].eintrag;
			((eintrag && eintrag[6]) || []).forEach(function (paar) {
				if (!paar || paar[0] == null) { return; }
				var key = String(paar[0]);
				summen[key] = (summen[key] || 0) + wertAnzeige(paar[1]);
			});
		});
		return summen;
	}

	/** Die drei stärksten Angriffswerte als Set-Bonus-Kennungen. */
	function passendeWerte(stand) {
		var summen = platzWerte(stand);
		var keys = Object.keys(summen).sort(function (a, b) { return summen[b] - summen[a]; });
		var passende = [];
		keys.forEach(function (key) {
			var id = SET_ANGRIFF[key];
			if (id && passende.indexOf(id) < 0) { passende.push(id); }
		});
		return passende.slice(0, 3);
	}

	/** Nennt ein Set einen der stärksten Werte? */
	function setPasst(eintrag, passende) {
		if (!passende || !passende.length) { return null; }
		var treffer = false;
		(eintrag.b || []).forEach(function (bonus) {
			(bonus[1] || []).forEach(function (paar) {
				if (passende.indexOf(String(paar[0])) >= 0) { treffer = true; }
			});
		});
		return treffer;
	}

	/** Die je Platz getragenen Stücke mit Bezugsstufe. */
	function setStand(katalog, zeilen) {
		var stand = {};
		(charakter.gear.slots || []).forEach(function (eintrag) {
			var id = eintrag[1];
			if (!id) { return; }
			var ref = bezug(id, eintrag, katalog);
			if (!ref.level) {
				var row = zeilen[id];
				if (row) { ref.level = row[7]; }
			}
			stand[eintrag[0]] = { eintrag: eintrag, ref: ref };
		});
		return stand;
	}

	/** Sets, die der Ratgeber für einen Platz vorschlagen würde. */
	function setVorschlaege(katalog, stand, daten) {
		var treffer = {};
		var index = setIndexVon(daten);
		Object.keys(stand).forEach(function (platz) {
			var ref = stand[platz].ref;
			if (!ref.level) { return; }
			var plaetze = KATALOG_PLATZ[platz];
			if (!plaetze) { return; }
			var auswahl = waehleKandidaten(katalog, ref, charakter.level, plaetze, null);
			(auswahl.kandidaten || []).concat(auswahl.tausch || []).forEach(function (row) {
				(index[row[0]] || []).forEach(function (setId) {
					treffer[setId] = treffer[setId] || { plaetze: {}, anzahl: 0 };
					if (!treffer[setId].plaetze[platz]) {
						treffer[setId].plaetze[platz] = true;
						treffer[setId].anzahl++;
					}
				});
			});
		});
		return treffer;
	}

	/** Der getragene Platz, der zu einem Katalogplatz gehört (BREAST → CHEST). */
	function standFuer(stand, katalogPlatz) {
		var keys = Object.keys(stand);
		for (var i = 0; i < keys.length; i++) {
			var plaetze = KATALOG_PLATZ[keys[i]] || [];
			if (plaetze.indexOf(katalogPlatz) >= 0) { return stand[keys[i]]; }
		}
		return null;
	}

	/** Sets mit Teilen, die das getragene Stück schlagen. */
	function setBesser(katalog, zeilen, stand, daten, passende) {
		var treffer = [];
		Object.keys(daten.sets).forEach(function (setId) {
			var eintrag = daten.sets[setId];
			var plaetze = {}, best = 0;
			(eintrag.i || []).forEach(function (teil) {
				var row = zeilen[teil];
				if (!row) { return; }
				var platz = row[5] >= 0 ? katalog.platzKey[row[5]] : null;
				if (!platz) { return; }
				var getragen = standFuer(stand, platz);
				if (!getragen) { return; }
				var ref = getragen.ref;
				if (!artPasst(row, katalog, ref)) { return; }
				if (row[14] && row[14] > charakter.level) { return; }
				var eignung = window.MQL_EIGNUNG && window.MQL_EIGNUNG.zeile(row, {
					stufe: charakter.level, klasse: charakter.klasse || '',
					volk: charakter.race || ''
				});
				if (eignung && ['falsch', 'zu-hoch', 'unklar'].indexOf(eignung.code) >= 0) { return; }
				var wirksam = wirksameStufe(row, charakter.level);
				if (ref.level && wirksam <= ref.level) { return; }
				plaetze[platz] = true;
				if (wirksam > best) { best = wirksam; }
			});
			var anzahl = Object.keys(plaetze).length;
			if (!anzahl) { return; }
			var bonus = null;
			(eintrag.b || []).forEach(function (b) {
				if (b[0] <= anzahl && (!bonus || b[0] > bonus[0])) { bonus = b; }
			});
			treffer.push({ id: setId, anzahl: anzahl, best: best, bonus: bonus,
				passt: setPasst(eintrag, passende) });
		});
		treffer.sort(function (a, b) {
			if (a.passt !== b.passt) { return a.passt ? -1 : 1; }
			if (a.anzahl !== b.anzahl) { return b.anzahl - a.anzahl; }
			return b.best - a.best;
		});
		return treffer;
	}

	/** Die Prüfung auf Knopfdruck: Vorschläge und bessere Sets. */
	function pruefeSets() {
		var knopf = el('rat-sets-pruefen');
		var ergebnis = el('rat-sets-ergebnis');
		if (!ergebnis) { return; }
		if (knopf) { knopf.disabled = true; }
		ergebnis.hidden = false;
		var hinweis = el('rat-sets-ergebnis-hinweis');
		if (hinweis) { hinweis.textContent = t('rat_sets_prueft'); }
		Promise.all([ladeSets(), ladeGegenstandskatalog(), ladeSkalierung()]).then(function (geladen) {
			var daten = geladen[0];
			var katalog = geladen[1];
			if (!daten || !katalog) {
				if (hinweis) { hinweis.textContent = t('rat_sets_fehlt'); }
				return;
			}
			var zeilen = {};
			(katalog.e || []).forEach(function (row) { zeilen[row[0]] = row; });
			var stand = setStand(katalog, zeilen);
			var passende = passendeWerte(stand);
			var vorschlaege = setVorschlaege(katalog, stand, daten);
			var besser = setBesser(katalog, zeilen, stand, daten, passende);
			if (hinweis) { hinweis.textContent = ''; }
			zeichneVorschlaege(daten, vorschlaege);
			zeichneBesser(daten, besser);
			if (knopf) { knopf.disabled = false; }
		}).catch(function () {
			if (hinweis) { hinweis.textContent = t('rat_sets_fehlt'); }
			if (knopf) { knopf.disabled = false; }
		});
	}

	/** Sets, die unter den Vorschlägen auftauchen. */
	function zeichneVorschlaege(daten, treffer) {
		var bereich = el('rat-sets-vorschlaege');
		var liste = el('rat-sets-vorschlaege-liste');
		if (!bereich || !liste) { return; }
		liste.innerHTML = '';
		var ids = Object.keys(treffer).filter(function (id) { return treffer[id].anzahl >= 2; })
			.sort(function (a, b) { return treffer[b].anzahl - treffer[a].anzahl; });
		if (!ids.length) {
			bereich.hidden = false;
			var p = document.createElement('p');
			p.className = 'rat-quiet';
			p.textContent = t('rat_sets_vorschlaege_keine');
			liste.appendChild(p);
			return;
		}
		bereich.hidden = false;
		ids.slice(0, 5).forEach(function (id) {
			liste.appendChild(setZeile(daten, id, t('rat_sets_vorschlag_stand')
				.replace('{n}', zahl(treffer[id].anzahl)), treffer[id].anzahl));
		});
	}

	/** Die besseren Sets, mit ehrlichem Befund. */
	function zeichneBesser(daten, treffer) {
		var bereich = el('rat-sets-besser');
		var liste = el('rat-sets-besser-liste');
		if (!bereich || !liste) { return; }
		liste.innerHTML = '';
		bereich.hidden = false;
		var passend = treffer.filter(function (t) { return t.passt; });
		var gewaehlt = (passend.length ? passend : treffer).slice(0, 5);
		if (!gewaehlt.length) {
			var p = document.createElement('p');
			p.className = 'rat-quiet';
			p.textContent = t('rat_sets_besser_keine');
			liste.appendChild(p);
			return;
		}
		gewaehlt.forEach(function (eintrag) {
			var zeile = setZeile(daten, eintrag.id, eintrag.passt === false
				? t('rat_sets_andere_stand').replace('{n}', zahl(eintrag.anzahl))
				: t('rat_sets_besser_stand').replace('{n}', zahl(eintrag.anzahl)), eintrag.anzahl);
			liste.appendChild(zeile);
		});
	}

	function starteSets() {
		var block = el('rat-sets');
		if (!block) { return; }
		var titel = el('rat-sets-titel');
		if (titel) { titel.textContent = t('rat_sets_titel'); }
		text('rat-sets-vorschlaege-titel', t('rat_sets_vorschlaege'));
		text('rat-sets-besser-titel', t('rat_sets_besser'));
		var knopf = el('rat-sets-pruefen');
		if (knopf) {
			knopf.textContent = t('rat_sets_pruefen');
			knopf.addEventListener('click', pruefeSets);
		}
		var geoeffnet = false;
		block.addEventListener('toggle', function () {
			if (!block.open || geoeffnet) { return; }
			geoeffnet = true;
			var hinweis = el('rat-sets-hinweis');
			if (hinweis) { hinweis.textContent = t('rat_sets_laedt'); }
			ladeSets().then(function (daten) {
				if (!daten) {
					if (hinweis) { hinweis.textContent = t('rat_sets_fehlt'); }
					return;
				}
				zeichneGetrageneSets(daten);
			});
		});
	}

	// --- Bags and vault --------------------------------------------------------
	/* Both sets are stored compactly and differently: a bag row is
	   [id, name, count, bound], a vault row [chest, id, name, count]. The page
	   works on one shape, so the difference stays in this one place. */
	function lagerDaten() {
		if (lager === 'Taschen' && charakter.bags) {
			return { reihen: (charakter.bags.items || []).map(function (z) {
					return { fach: '', id: z[0], name: z[1], anzahl: z[2], bound: z[3] };
				}), max: charakter.bags.max };
		}
		if (lager === 'Bank' && charakter.bank) {
			return { reihen: (charakter.bank.chests || []).map(function (z) {
					return { fach: z[0], id: z[1], name: z[2], anzahl: z[3], bound: null };
				}), max: charakter.bank.max };
		}
		return null;
	}

	function zeichneLager() {
		var knoepfe = el('rat-lager');
		knoepfe.textContent = '';
		[['Taschen', 'rat_taschen'], ['Bank', 'rat_bank'], ['Gemeinsam', 'rat_gemeinsam']].forEach(function (paar) {
			var b = document.createElement('button');
			b.type = 'button';
			b.className = 'rat-lagerknopf';
			b.textContent = t(paar[1]);
			b.setAttribute('aria-pressed', String(lager === paar[0]));
			b.addEventListener('click', function () { lager = paar[0]; zeichneLager(); });
			knoepfe.appendChild(b);
		});
		var daten = lagerDaten();
		var hinweis = '';
		if (lager === 'Gemeinsam') {
			hinweis = t('rat_gemeinsam_nicht');
		} else if (lager === 'Bank' && !charakter.importMeta.bank) {
			hinweis = t('rat_bank_nicht');
		} else if (lager === 'Taschen' && !charakter.importMeta.bags) {
			hinweis = t('rat_taschen_nicht');
		} else if (daten && !daten.reihen.length) {
			hinweis = lager === 'Bank' ? t('rat_bank_leer') : t('rat_taschen_leer');
		}
		text('rat-lager-hinweis', hinweis);
		zeige('rat-lager-hinweis', !!hinweis);
		zeichneListe();
	}

	function zeichneListe() {
		var ziel = el('rat-liste');
		ziel.textContent = '';
		var suchfeld = el('rat-suche-feld');
		var begriff = (suchfeld && suchfeld.value || '').trim().toLowerCase();
		var daten = lagerDaten();
		var reihen = daten ? daten.reihen.slice() : [];
		if (begriff) {
			reihen = reihen.filter(function (r) { return sauber(r.name).toLowerCase().indexOf(begriff) >= 0
				|| String(r.id).toLowerCase().indexOf(begriff) >= 0; });
		}
		reihen.sort(function (a, b) { return sauber(a.name).localeCompare(sauber(b.name), sprache); });
		text('rat-treffer', reihen.length
			? zahl(reihen.length) + ' ' + (reihen.length === 1 ? t('rat_treffer') : t('rat_treffer_mehr'))
			: '');
		zeige('rat-leer', !!begriff && !reihen.length);
		text('rat-leer', t('rat_kein_treffer'));
		reihen.slice(0, 400).forEach(function (r) {
			var li = document.createElement('li');
			li.className = 'rat-stueck';
			var symbol = document.createElement('span');
			symbol.className = 'rat-symbol rat-symbol-klein';
			symbol.setAttribute('aria-hidden', 'true');
			symbol.textContent = '▣';
			li.appendChild(symbol);
			var name = document.createElement('span');
			name.className = 'rat-stueckname';
			name.textContent = sauber(r.name);
			li.appendChild(name);
			var extra = [];
			if (r.fach) { extra.push(r.fach); }
			if (Number(r.anzahl) > 1) { extra.push(t('rat_menge') + ' ' + zahl(r.anzahl)); }
			var klein = document.createElement('span');
			klein.className = 'rat-quiet';
			klein.textContent = extra.join(' · ');
			li.appendChild(klein);
			ziel.appendChild(li);
		});
	}

	// --- Page ------------------------------------------------------------------
	/* Companion stores class and race as keys ("Hunter", "hobbit"); the client
	   names live in klassen-<sprache>.js. A key without a translation stays. */
	function eigenname(art, key) {
		var daten = window.MQL_KLASSEN;
		if (!daten || !key) { return key || ''; }
		var satz = daten[art] && daten[art][key];
		return satz && satz.names ? (satz.names[sprache] || satz.names.en || key) : key;
	}
	function kurz() {
		var klasse = eigenname('classes', charakter.klasse);
		var volk = eigenname('races', charakter.race);
		return [klasse, volk].filter(Boolean).join(' · ');
	}

	function zeichne() {
		charakter = aktiverCharakter();
		text('rat-titel', t('rat_titel'));
		text('rat-einleitung', t('rat_einleitung'));
		text('rat-ohne-text', t('rat_ohne'));
		var knopf = el('rat-import');
		if (knopf) { knopf.textContent = t('rat_ohne_knopf'); }
		if (!charakter) {
			zeige('rat-ohne', true);
			zeige('rat-inhalt', false);
			return;
		}
		zeige('rat-ohne', false);
		zeige('rat-inhalt', true);
		text('rat-name', [charakter.name, charakter.server].filter(Boolean).join(' · '));
		text('rat-klasse', [kurz(), charakter.level ? t('stufe') + ' ' + charakter.level : ''].filter(Boolean).join(' · '));
		var staende = [];
		if (charakter.date) { staende.push(charakter.date); }
		if (charakter.gear && charakter.gear.stamp) { staende.push(t('rat_stand') + ' ' + datum(charakter.gear.stamp)); }
		text('rat-stand', staende.join(' · '));
		text('rat-lokal', t('rat_hinweis_lokal'));
		text('rat-weiter-titel', t('rat_weiter_titel'));
		text('rat-weiter-text', t('rat_weiter_text'));
		text('rat-wege-epik', t('rat_weiter_epik'));
		text('rat-wege-epik-text', t('rat_weiter_epik_text'));
		text('rat-wege-taten', t('rat_weiter_taten'));
		text('rat-wege-taten-text', t('rat_weiter_taten_text'));
		text('rat-wege-aufgaben', t('rat_weiter_aufgaben'));
		text('rat-wege-aufgaben-text', t('rat_weiter_aufgaben_text'));
		text('rat-weiter-offen', t('rat_weiter_offen'));
		var label = el('rat-suche-label');
		if (label) { label.textContent = t('rat_suche'); }
		if (el('rat-suche-feld')) { el('rat-suche-feld').placeholder = t('rat_suche'); }
		zeichneAusruestung();
		zeichneLager();
		montiereReiter();
	}

	/* The shared tab bar: one panel visible, the rest hidden. */
	function montiereReiter() {
		var leiste = document.querySelector('.llb-reiter');
		if (!leiste || !window.MQL_REITER) { return; }
		window.MQL_REITER.mount(leiste, {
			onShow: function (wahl) {
				document.querySelectorAll('.rat-flaeche').forEach(function (p) {
					p.hidden = p.id !== 'rat-panel-' + wahl;
				});
			}
		});
	}

	function start() {
		zeichne();
		var vorschlagsknopf = el('rat-kandidaten-knopf');
		if (vorschlagsknopf) { vorschlagsknopf.addEventListener('click', zeigeKandidaten); }
		var feld = el('rat-suche-feld');
		if (feld) { feld.addEventListener('input', zeichneListe); }
		starteSets();
	}

	if (document.readyState === 'loading') {
		document.addEventListener('DOMContentLoaded', start);
	} else {
		start();
	}
})();
