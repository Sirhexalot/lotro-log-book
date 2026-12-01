/* Item page: the shown item against the piece the imported character wears.
 *
 * The comparison runs entirely in the browser. The page carries only what it
 * already shows (slot, item level, values); the worn piece and its values come
 * from the local save. No character data reaches the server.
 */
(function () {
	'use strict';

	var V = window.MQL_WERTVERGLEICH;
	var flaeche = document.getElementById('item-vergleich');
	var quelle = document.getElementById('item-vergleich-daten');
	if (!V || !flaeche || !quelle) { return; }

	var daten;
	try { daten = JSON.parse(quelle.textContent || '{}'); } catch (fehler) { return; }
	if (!daten || !daten.slot || !daten.werte) { return; }

	var speicher = window.MQL_SPEICHER;
	var charakter = speicher && speicher.aktiv ? speicher.aktiv() : null;
	if (!charakter || !charakter.gear || !charakter.gear.slots) { return; }

	var sprache = window.MQL_SPRACHE || document.documentElement.lang || 'de';
	var texte = (window.MQL_TEXTE || {})[sprache] || {};
	var wertartenPromise = null;
	var skalierungPromise = null;

	function T(schluessel, ersatz) {
		var wert = texte[schluessel];
		if (wert === undefined) { return schluessel; }
		wert = String(wert);
		if (ersatz) {
			Object.keys(ersatz).forEach(function (name) {
				wert = wert.split('{' + name + '}').join(ersatz[name]);
			});
		}
		return wert;
	}

	function el(tag, klasse, text) {
		var knoten = document.createElement(tag);
		if (klasse) { knoten.className = klasse; }
		if (text != null) { knoten.textContent = String(text); }
		return knoten;
	}

	/* Names may carry the client's escape for typographic quotes. */
	function sauber(name) {
		return String(name || '').replace(/\\q([^\\]*)\\q/g, '„$1“')
			.replace(/\\/g, '').replace(/\s+/g, ' ').trim();
	}

	function stufe(eintrag) {
		return Number(eintrag && eintrag[3]) || 0;
	}

	function eigeneVersion() {
		var eigene = Array.prototype.find.call(document.scripts, function (skript) {
			return skript.src.indexOf('/gegenstand-vergleich.js') >= 0;
		});
		var version = eigene && new URL(eigene.src).searchParams.get('v');
		return version ? '?v=' + encodeURIComponent(version) : '';
	}

	function ladeSkalierung() {
		if (window.MQL_SKALIERUNG) { return Promise.resolve(window.MQL_SKALIERUNG); }
		if (!skalierungPromise) {
			skalierungPromise = new Promise(function (resolve) {
				var skript = document.createElement('script');
				skript.src = '/skalierung.js' + eigeneVersion();
				skript.onload = function () { resolve(window.MQL_SKALIERUNG || null); };
				skript.onerror = function () { resolve(null); };
				document.head.appendChild(skript);
			});
		}
		return skalierungPromise;
	}

	function ladeWertarten() {
		if (window.MQL_WERTARTEN) { return Promise.resolve(window.MQL_WERTARTEN); }
		if (!wertartenPromise) {
			wertartenPromise = new Promise(function (resolve) {
				var skript = document.createElement('script');
				skript.src = '/gegenstand-wertarten-' + sprache + '.js' + eigeneVersion();
				skript.onload = function () { resolve(window.MQL_WERTARTEN || null); };
				skript.onerror = function () { resolve(null); };
				document.head.appendChild(skript);
			});
		}
		return wertartenPromise;
	}

	/** Falls the label file cannot load: the keys at least keep the rows. */
	function tabelleOderErsatz(tabelle) {
		if (tabelle && tabelle.namen) { return tabelle; }
		var namen = {};
		Object.keys(daten.werte).forEach(function (key) {
			namen[key] = key.replace(/_/g, ' ').toLowerCase();
		});
		return {namen: namen, prozent: {}, niedriger: {}};
	}

	/** Values of the worn piece: hundredths become game units, once. */
	function werteDesEintrags(eintrag) {
		var werte = {};
		((eintrag && eintrag[6]) || []).forEach(function (paar) {
			if (paar && paar[0] != null) { werte[String(paar[0])] = V.wertAnzeige(paar[1]); }
		});
		if (eintrag && Number(eintrag[4])) { werte.DPS = Number(eintrag[4]); }
		return werte;
	}

	/**
	 * The shown values, at the level the character would see them.
	 *
	 * Scalable pieces state their values at the maximum item level. When the
	 * client has a curve for the item, the values are evaluated at the item
	 * level the character's level maps to. Without a curve the stated values
	 * stay and the surface says so.
	 */
	function anzeigeWerte() {
		var werte = {};
		Object.keys(daten.werte).forEach(function (key) {
			werte[key] = Number(daten.werte[key]) || 0;
		});
		var basis = Number(daten.stufe) || 0;
		if (!daten.skaliert) {
			return Promise.resolve({werte: werte, stufe: basis, skaliert: false, offen: false});
		}
		if (daten.skalierung < 0 || !daten.kurven || !daten.kurven.length) {
			return Promise.resolve({werte: werte, stufe: basis, skaliert: true, offen: true});
		}
		return ladeSkalierung().then(function (skalierung) {
			var kurve = skalierung && skalierung.kurven && skalierung.kurven[daten.skalierung];
			var stufe = kurve ? V.kurvenWert(kurve, Number(charakter.level) || 0) : null;
			if (!stufe) {
				return {werte: werte, stufe: basis, skaliert: true, offen: true};
			}
			daten.kurven.forEach(function (paar) {
				var wert = V.progressionWert(paar[1], stufe);
				if (wert !== null) { werte[paar[0]] = wert; }
			});
			return {werte: werte, stufe: stufe, skaliert: true, offen: false};
		});
	}

	function fazit(zeilen) {
		var besser = zeilen.some(function (zeile) { return !zeile.gleich && zeile.besser; });
		var schlechter = zeilen.some(function (zeile) { return !zeile.gleich && !zeile.besser; });
		var art, text;
		if (!besser && !schlechter) { art = 'ist-gleich'; text = T('vgl_gleich'); }
		else if (besser && schlechter) { art = 'ist-tausch'; text = T('vgl_tausch'); }
		else if (besser) { art = 'ist-besser'; text = T('vgl_besser'); }
		else { art = 'ist-schlechter'; text = T('vgl_schlechter'); }
		return el('p', 'item-vergleich-fazit ' + art, text);
	}

	function tabelle(zeilen) {
		var box = el('div', 'item-vergleich-tabelle');
		var kopf = el('div', 'item-vergleich-zeile item-vergleich-kopf');
		[T('vgl_wert'), T('vgl_dein'), T('vgl_dieser'), T('vgl_unterschied')]
			.forEach(function (wort) { kopf.appendChild(el('span', '', wort)); });
		box.appendChild(kopf);
		/* Differences first, strongest first: the answer stands on top. */
		var sortiert = zeilen.slice().sort(function (a, b) {
			if (a.gleich !== b.gleich) { return a.gleich ? 1 : -1; }
			if (!a.gleich) { return Math.abs(b.wert) - Math.abs(a.wert); }
			return 0;
		});
		sortiert.forEach(function (posten) {
			var zeile = el('div', 'item-vergleich-zeile');
			var prozent = posten.prozent ? ' %' : '';
			zeile.appendChild(el('span', '', posten.name));
			zeile.appendChild(el('span', '', V.zahl(posten.eigen) + prozent));
			zeile.appendChild(el('span', '', V.zahl(posten.kandidat) + prozent));
			zeile.appendChild(el('strong',
				posten.gleich ? 'ist-gleich' : (posten.besser ? 'ist-besser' : 'ist-schlechter'),
				posten.gleich ? '—'
					: (posten.wert > 0 ? '+' : '−') + V.zahl(Math.abs(posten.wert)) + prozent));
			box.appendChild(zeile);
		});
		return box;
	}

	function zeichneOhneStueck() {
		flaeche.textContent = '';
		flaeche.appendChild(el('h2', '', T('vgl_titel')));
		flaeche.appendChild(el('p', 'item-vergleich-hinweis', T('vgl_leer')));
		flaeche.hidden = false;
	}

	function zeichne(index) {
		var gewaehlt = getragen[index];
		Promise.all([anzeigeWerte(), ladeWertarten()]).then(function (geladen) {
			var anzeige = geladen[0];
			var tabelleWerte = tabelleOderErsatz(geladen[1]);
			flaeche.textContent = '';
			flaeche.appendChild(el('h2', '', T('vgl_titel')));

			if (getragen.length > 1) {
				var feld = el('label', 'item-vergleich-auswahl');
				feld.appendChild(el('span', 'item-vergleich-quiet', T('vgl_auswahl')));
				var auswahl = document.createElement('select');
				getragen.forEach(function (eintrag, nummer) {
					var option = document.createElement('option');
					option.value = String(nummer);
					var stufeWert = stufe(eintrag.eintrag);
					option.textContent = (sauber(eintrag.eintrag[2]) || String(eintrag.eintrag[1])) +
						(stufeWert ? ' · ' + T('vgl_stufe') + ' ' + V.zahl(stufeWert) : '');
					if (nummer === index) { option.selected = true; }
					auswahl.appendChild(option);
				});
				auswahl.addEventListener('change', function () {
					zeichne(Number(auswahl.value));
				});
				feld.appendChild(auswahl);
				flaeche.appendChild(feld);
			}

			var kopf = el('p', 'item-vergleich-getragen');
			kopf.appendChild(document.createTextNode(T('vgl_getragen') + ': '));
			kopf.appendChild(el('strong', '',
				sauber(gewaehlt.eintrag[2]) || String(gewaehlt.eintrag[1])));
			var stufeWert = stufe(gewaehlt.eintrag);
			if (stufeWert) {
				kopf.appendChild(document.createTextNode(' · ' + T('vgl_stufe') + ' ' + V.zahl(stufeWert)));
			}
			flaeche.appendChild(kopf);

			var eigene = werteDesEintrags(gewaehlt.eintrag);
			if (!Object.keys(eigene).length) {
				/* Without values the item level is the only evidence. */
				flaeche.appendChild(el('p', 'item-vergleich-hinweis', T('vgl_ohne_werte')));
				flaeche.hidden = false;
				return;
			}

			var zeilen = V.reihen({werte: eigene}, {werte: anzeige.werte}, tabelleWerte);
			if (!zeilen.length) {
				flaeche.appendChild(el('p', 'item-vergleich-hinweis', T('vgl_ohne_werte')));
			} else {
				flaeche.appendChild(fazit(zeilen));
				flaeche.appendChild(tabelle(zeilen));
			}
			if (anzeige.skaliert && !anzeige.offen) {
				flaeche.appendChild(el('p', 'item-vergleich-quiet',
					T('vgl_basis', {stufe: V.zahl(anzeige.stufe)})));
			} else if (anzeige.skaliert && anzeige.offen) {
				flaeche.appendChild(el('p', 'item-vergleich-quiet', T('vgl_skaliert')));
			}
			flaeche.appendChild(el('p', 'item-vergleich-quiet', T('vgl_quelle')));
			flaeche.hidden = false;
		});
	}

	var plaetze = V.plaetzeFuer(daten.slot);
	var getragen = [];
	(charakter.gear.slots || []).forEach(function (eintrag) {
		if (!eintrag || !eintrag[1] || plaetze.indexOf(eintrag[0]) < 0) { return; }
		getragen.push({platz: eintrag[0], eintrag: eintrag});
	});
	if (!getragen.length) { zeichneOhneStueck(); return; }

	/* Two worn pieces (rings, ears, wrists, hands): start with the weaker one,
	   the piece a player is more likely to replace. */
	var gewaehlt = 0;
	getragen.forEach(function (eintrag, nummer) {
		if (stufe(eintrag.eintrag) && (!stufe(getragen[gewaehlt].eintrag) ||
			stufe(eintrag.eintrag) < stufe(getragen[gewaehlt].eintrag))) {
			gewaehlt = nummer;
		}
	});
	zeichne(gewaehlt);
})();
