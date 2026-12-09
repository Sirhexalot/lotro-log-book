/* Set-Liste im Browser: Filter, Zähler, Seiten und Eignung.
 *
 * Die Eignung eines Sets hängt am importierten Charakter, und der bleibt im
 * Browser. Deshalb filtert die Set-Liste hier und nicht auf dem Server; sie
 * folgt damit der Gegenstandssuche. Die serverseitig gerenderte Liste bleibt
 * die Antwort ohne JavaScript und für Suchmaschinen — filter-ui blendet sie
 * ein, sobald dieses Modul übernimmt.
 *
 * Daten: `web/sets-<sprache>.js` (tools/build_sets_client.py). Zeilenform:
 *   set     [id, name, parts, available_parts, icons, members, teile, werte]
 *   member  [name, category, armour, classes(';'-String), class_known,
 *            min_level, available]
 *   teile   siehe tools/eignung_teile.py
 *   werte   Indizes in `wertKeys`; ein Set trägt einen Wert, sobald ein Teil
 *           ihn trägt
 */
(function () {
	'use strict';

	function start() {
		var root = document.querySelector('[data-set-browser]');
		if (!root || root.dataset.setMounted === '1') { return; }
		var daten = window.MQL_SETS, A = window.MQL_FILTERADAPTER, UI = window.MQL_FILTER_UI;
		var ZUSTAND = window.MQL_FILTERZUSTAND, EIGN = window.MQL_EIGNUNG, ZEILE = window.MQL_TREFFERZEILE;
		if (!daten || !A || !UI || !ZUSTAND) { return; }
		var lang = daten.lang || document.documentElement.lang || 'de';
		var T = {};
		try { T = JSON.parse(root.getAttribute('data-set-texte') || '{}') || {}; } catch (error) { T = {}; }
		function wort(schluessel, ersatz) { return T[schluessel] || ersatz; }
		var zeilen = daten.sets || [], labels = daten.labels || {};
		var kontext = EIGN ? EIGN.charakter() : null;
		var eignungCache = new Map(), eignungStand;

		function optionen(tabelle) {
			return Object.keys(tabelle || {}).map(function (code) { return {value:code, label:tabelle[code]}; });
		}
		/* Werte: dieselben Schlüssel wie in der Gegenstandssuche. Ein Set trägt
		   einen Wert, sobald ein Teil ihn trägt; die häufigen stehen zuerst,
		   der Rest unter einer Überschrift. */
		var wertKeys = daten.wertKeys || [];
		var wertNamen = daten.wertNamen || {};
		var WICHTIGE_WERTE = ['AGILITY', 'VITALITY', 'MIGHT', 'WILL', 'ARMOUR', 'MORALE',
			'PHYSICAL_MASTERY', 'TACTICAL_MASTERY', 'CRITICAL_RATING', 'FINESSE',
			'OUTGOING_HEALING', 'INCOMING_HEALING', 'DPS'];
		var werteJeSet = new Map();
		zeilen.forEach(function (zeile) {
			var menge = new Set();
			(zeile[7] || []).forEach(function (nummer) {
				if (wertKeys[nummer]) { menge.add(wertKeys[nummer]); }
			});
			werteJeSet.set(zeile[0], menge);
		});
		var wertOptionen = (function () {
			var vorhanden = wertKeys.map(function (key) {
				return {value: key, label: wertNamen[key] || key};
			});
			var haeufig = WICHTIGE_WERTE.map(function (key) {
				return vorhanden.filter(function (option) { return option.value === key; })[0];
			}).filter(Boolean);
			var weitere = vorhanden.filter(function (option) {
				return WICHTIGE_WERTE.indexOf(option.value) < 0;
			}).sort(function (a, b) { return a.label.localeCompare(b.label, lang); })
				.map(function (option) {
					return {value: option.value, label: option.label, groupId: 'werte'};
				});
			return {
				flach: haeufig.concat(weitere),
				haeufig: haeufig,
				weitere: weitere
			};
		})();
		/* Reihenfolge nach der Frage, die ein Spieler zuerst stellt: Was ist es,
		   passt es mir, wer darf es tragen, wie hoch ist es. */
		var gruppen = [
			{id:'category', kind:'multi', label:wort('category', 'Ausrüstungsart'), options:optionen(labels.category)},
			{id:'eignung', kind:'multi', label:wort('eignung', 'Eignung'), available:function (ch) { return !!ch; },
			 options:EIGN ? [
				{value:'passt', label:EIGN.woerter.chipPasst}, {value:'achtung', label:EIGN.woerter.chipAchtung},
				{value:'aelter', label:EIGN.woerter.chipAelter}, {value:'ueberholt', label:EIGN.woerter.chipUeberholt},
				{value:'zu-hoch', label:EIGN.woerter.chipZuHoch}, {value:'falsch', label:EIGN.woerter.chipFalsch},
				{value:'unklar', label:EIGN.woerter.chipUnklar}] : []},
			{id:'class', kind:'multi', label:wort('class', 'Klasse'), options:optionen(labels.class)},
			{id:'armour', kind:'multi', label:wort('armour', 'Rüstungsart'), options:optionen(labels.armour)},
			{id:'level', kind:'range', label:wort('level', 'Benötigte Charakterstufe'), min:0, max:999,
			 rangeLabel:function (bereich) {
				return wort('level', 'Stufe') + ' ' + (bereich.min === null ? '…' : bereich.min)
					+ '–' + (bereich.max === null ? '…' : bereich.max);
			 }},
			{id:'werte', kind:'multi', label:wort('werte', 'Werte'), options:wertOptionen.haeufig}
		];
		/* The remaining values are their own group but share the same filter:
		   one state, one set of chips, one address key. */
		if (wertOptionen.weitere.length) {
			gruppen.push({id:'werte-mehr', kind:'multi', label:wort('weitereWerte', 'Weitere Werte'),
				initialOpen:false, stateGroup:'werte', options:wertOptionen.weitere});
		}
		function defaultZustand() {
			return {q:'', filters:{category:[], eignung:[], class:[], armour:[], werte:[],
				level:{min:null, max:null}}, sort:'name', pagination:{kind:'limit', limit:30}};
		}
		var config = {
			area:'sets', lang:lang, rootUrl:location.origin + location.pathname,
			/* Die Bedienwörter stehen in web/filter-texte.js; hier bleibt, was
			   die Set-Liste anders sagt. */
			labels:{search:wort('search', 'Set suchen'), count:wort('count', '%s Sets'),
				invalidRange:wort('invalidRange', 'Ungültiger Stufenbereich'),
				placeholder:wort('placeholder', '')},
			search:{submit:'enter'}, groups:gruppen, pagination:{kind:'limit', size:30},
			defaults:defaultZustand
		};
		config.urlCodec = A.codec([
			{param:'q', path:['q']},
			{param:'class', path:['filters','class'], type:'multi'},
			{param:'category', path:['filters','category'], type:'multi'},
			{param:'armour', path:['filters','armour'], type:'multi'},
			{param:'from', path:['filters','level','min'], type:'number'},
			{param:'to', path:['filters','level','max'], type:'number'},
			/* Eignungswerte sind Wörter, keine Zahlen: der gemeinsame Codec
			   würde `csv` in Zahlen wandeln und `eig=passt` verlieren. */
			{param:'eig', path:['filters','eignung'],
			 decode:function (wert) { return String(wert).split(',').filter(Boolean); },
			 encode:function (werte) { return werte && werte.length ? werte.join(',') : null; }},
			/* Werte sind ebenfalls Wörter; unbekannte Schlüssel fallen weg. */
			{param:'werte', path:['filters','werte'],
			 decode:function (wert) { return String(wert).split(',').filter(function (key) { return wertKeys.indexOf(key) >= 0; }); },
			 encode:function (werte) { return werte && werte.length ? werte.join(',') : null; }}
		], config.defaults);
		/* The list loads in blocks and keeps no page number in normal use. An
		   old `?page=N` address still reaches the rows that page showed. */
		var basisCodec = config.urlCodec;
		config.urlCodec = {
			decode:function (url) {
				var parsed = basisCodec.decode(url);
				var page = Number(url.searchParams.get('page') || 1);
				if (page > 1) {
					parsed.state.pagination = {kind:'limit', limit:page * 30};
					parsed.explicit = true;
				}
				return parsed;
			},
			encode:function (state, url) {
				url = basisCodec.encode(state, url);
				url.searchParams.delete('page');
				return url;
			}
		};

		function fold(text) {
			return String(text).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ß/g, 'ss');
		}
		/* Einmal beim Laden normalisieren, nicht bei jedem Filterdurchlauf. */
		var suchText = new Map();
		zeilen.forEach(function (zeile) {
			var teile = [zeile[1]];
			zeile[5].forEach(function (glied) { if (glied[0]) { teile.push(glied[0]); } });
			suchText.set(zeile[0], fold(teile.join(' ')));
		});
		var letzteSuche = null, suchWoerter = [];
		function namenTreffen(zeile, q) {
			if (q !== letzteSuche) {
				letzteSuche = q;
				suchWoerter = fold(q).split(/\s+/).filter(Boolean);
			}
			var text = suchText.get(zeile[0]) || '';
			return suchWoerter.every(function (wort) { return text.indexOf(wort) >= 0; });
		}
		function klassen(member) { return (member[3] || '').split(';').filter(Boolean); }
		function imBereich(member, bereich) {
			var stufe = Number(member[5]) || 0;
			if (!stufe) { return false; }
			if (bereich.min !== null && stufe < bereich.min) { return false; }
			if (bereich.max !== null && stufe > bereich.max) { return false; }
			return true;
		}
		function eignungVon(zeile, ch) {
			if (!EIGN || !ch) { return null; }
			if (eignungStand !== ch) {
				eignungStand = ch;
				eignungCache = new Map();
			}
			if (!eignungCache.has(zeile[0])) { eignungCache.set(zeile[0], EIGN.teile(zeile[6], ch)); }
			return eignungCache.get(zeile[0]);
		}
		/**
		 * Wie `Sets::matches()` in PHP: Alle Kriterien muss DASSELBE vorhandene
		 * Teil erfüllen — Klasse von A darf nicht mit Stufe von B zusammenzählen.
		 * `skip` blendet eine Gruppe aus; so zählen die Facetten einer Gruppe
		 * die Treffer ohne ihre eigene Auswahl.
		 */
		function treffer(zeile, zustand, skip, ch) {
			var f = zustand.filters, q = zustand.q || '';
			if (skip !== 'q' && q && !namenTreffen(zeile, q)) { return false; }
			if (f.eignung.length && skip !== 'eignung') {
				var stand = eignungVon(zeile, ch);
				if (!stand || f.eignung.indexOf(stand.code) < 0) { return false; }
			}
			/* Ein Set trägt einen Wert, sobald ein Teil ihn trägt; mehrere
			   gewählte Werte müssen alle vorkommen. */
			if ((f.werte || []).length && skip !== 'werte') {
				var vorhanden = werteJeSet.get(zeile[0]) || new Set();
				if (!f.werte.every(function (key) { return vorhanden.has(key); })) { return false; }
			}
			var klasse = skip === 'class' ? [] : f.class;
			var kategorie = skip === 'category' ? [] : f.category;
			var ruestung = skip === 'armour' ? [] : f.armour;
			var bereich = skip === 'level' ? null : f.level;
			var stufenAktiv = bereich && (bereich.min !== null || bereich.max !== null);
			if (!klasse.length && !kategorie.length && !ruestung.length && !stufenAktiv) { return true; }
			return zeile[5].some(function (glied) {
				if (!glied[6]) { return false; }
				if (klasse.length) {
					var eigene = klassen(glied);
					if (!glied[4] || !eigene.some(function (code) { return klasse.indexOf(code) >= 0; })) { return false; }
				}
				if (kategorie.length && kategorie.indexOf(glied[1]) < 0) { return false; }
				if (ruestung.length && ruestung.indexOf(glied[2]) < 0) { return false; }
				if (stufenAktiv && !imBereich(glied, bereich)) { return false; }
				return true;
			});
		}
		function sortierung(a, b) {
			var vergleich = window.MQL_SORT ? window.MQL_SORT.compare(a[1], b[1]) : a[1].localeCompare(b[1], lang);
			return vergleich || String(a[0]).localeCompare(String(b[0]));
		}
		function facetten(zeilen, zustand, ch) {
			var zaehler = {class:{}, category:{}, armour:{}, eignung:{}, werte:{}};
			function merke(art, code) { if (code) { zaehler[art][code] = (zaehler[art][code] || 0) + 1; } }
			zeilen.forEach(function (zeile) {
				if (treffer(zeile, zustand, 'class', ch)) {
					var klassenCodes = new Set();
					zeile[5].forEach(function (glied) {
						if (!glied[6] || !glied[4]) { return; }
						klassen(glied).forEach(function (code) { klassenCodes.add(code); });
					});
					klassenCodes.forEach(function (code) { merke('class', code); });
				}
				if (treffer(zeile, zustand, 'category', ch)) {
					var kategorien = new Set();
					zeile[5].forEach(function (glied) { if (glied[6] && glied[1]) { kategorien.add(glied[1]); } });
					kategorien.forEach(function (code) { merke('category', code); });
				}
				if (treffer(zeile, zustand, 'armour', ch)) {
					var ruestungen = new Set();
					zeile[5].forEach(function (glied) { if (glied[6] && glied[2]) { ruestungen.add(glied[2]); } });
					ruestungen.forEach(function (code) { merke('armour', code); });
				}
				if (treffer(zeile, zustand, 'eignung', ch)) {
					var stand = eignungVon(zeile, ch);
					if (stand) { merke('eignung', stand.code); }
				}
				if (treffer(zeile, zustand, 'werte', ch)) {
					(zeile[7] || []).forEach(function (nummer) {
						var key = wertKeys[nummer];
						if (key) { zaehler.werte[key] = (zaehler.werte[key] || 0) + 1; }
					});
				}
			});
			return {
				class:optionen(labels.class).map(function (o) { return {value:o.value, count:zaehler.class[o.value] || 0}; }),
				category:optionen(labels.category).map(function (o) { return {value:o.value, count:zaehler.category[o.value] || 0}; }),
				armour:optionen(labels.armour).map(function (o) { return {value:o.value, count:zaehler.armour[o.value] || 0}; }),
				eignung:(eignungGruppe.options || []).map(function (o) { return {value:o.value, count:zaehler.eignung[o.value] || 0}; }),
				werte:wertOptionen.flach.map(function (o) { return {value:o.value, count:zaehler.werte[o.value] || 0}; })
			};
		}
		function ziel(zeile) {
			return '/' + lang + '/' + ({de:'set', en:'set', fr:'ensemble'}[lang] || 'set') + '/' + zeile[0] + '/';
		}
		function zeilenText(zeile) {
			var klassenNamen = [], ruestungNamen = [];
			zeile[5].forEach(function (glied) {
				if (!glied[6]) { return; }
				klassen(glied).forEach(function (code) {
					var name = (labels.class || {})[code];
					if (name && klassenNamen.indexOf(name) < 0) { klassenNamen.push(name); }
				});
				var ruestung = (labels.armour || {})[glied[2]];
				if (ruestung && ruestungNamen.indexOf(ruestung) < 0) { ruestungNamen.push(ruestung); }
			});
			return [wort('parts', '%s Teile').replace('%s', String(zeile[2]))]
				.concat(klassenNamen, ruestungNamen).filter(Boolean).join(' · ');
		}
		var eignungGruppe = gruppen[1];
		var stand = null;
		var adapter = A.client({
			rows:zeilen, id:function (zeile) { return zeile[0]; }, size:30,
			matches:function (zeile, zustand, skip, ch) { return treffer(zeile, zustand, skip, ch); },
			compare:sortierung,
			facets:facetten,
			renderResults:function (ergebnis, flaeche) {
				var liste = document.createElement('ul');
				liste.className = 'sets-list mql-row-list';
				if (ZEILE) { ZEILE.header(liste, {progress:false, levels:false}); }
				ergebnis.payload.forEach(function (zeile) {
					if (!ZEILE) { return; }
					liste.appendChild(ZEILE.row(liste, {
						image:(zeile[4] || [])[0] || null, icon:'gegenstand', name:zeile[1],
						href:ziel(zeile), meta:zeilenText(zeile), levels:false,
						eignung:stand ? eignungVon(zeile, stand) : null
					}));
				});
				if (!ergebnis.total) {
					var leer = document.createElement('li');
					leer.className = 'sets-leer';
					leer.textContent = wort('empty', 'Keine passenden Sets gefunden.');
					liste.appendChild(leer);
				}
				flaeche.replaceChildren(liste);
			}
		});
		var laden = adapter.load;
		adapter.load = function (zustand, kontextDaten) {
			stand = kontextDaten && kontextDaten.characterContext;
			return laden.call(adapter, zustand, kontextDaten);
		};
		/* Ohne JavaScript zählt der Server; mit Filter-Chips hier braucht es
		   seine Zählzeile nicht mehr doppelt. */
		var serverZahl = root.querySelector('.sets-count');
		if (serverZahl) { serverZahl.remove(); }
		root.dataset.setMounted = '1';
		var steuerung = UI.mount(root, {config:config, adapter:adapter, characterContext:kontext});

		/* Charakterwechsel: Zählung und Chips folgen dem neuen Stand. */
		document.addEventListener('change', function (ereignis) {
			if (!ereignis.target || ereignis.target.id !== 'katalog-charakter') { return; }
			var neu = EIGN ? EIGN.charakter() : null;
			eignungStand = undefined;
			eignungCache = new Map();
			steuerung.setCharacterContext(neu);
		});
		return steuerung;
	}

	if (document.readyState === 'loading') {
		document.addEventListener('DOMContentLoaded', start);
	} else {
		start();
	}
	window.MQL_SETS_ZAEHLEN = start;
})();
