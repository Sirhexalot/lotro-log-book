/* Stat comparison of two items: worn piece, catalogue piece and the deltas.
 *
 * Used by the advisor (candidates against the worn piece) and by the item page
 * (the shown item against the piece the imported character wears). One place
 * for the units, the direction of a value and the wording of a difference.
 *
 * Units: the Companion import writes worn values in hundredths (41.900 for
 * 419 agility). Catalogue values are already in game units. `wertAnzeige()`
 * therefore belongs on import values only, never on catalogue values.
 */
(function () {
	'use strict';

	/** Gear slot names of the import → catalogue slots of the item pages. */
	var KATALOG_PLATZ = {
		HEAD: ['HEAD'], SHOULDER: ['SHOULDER'], BACK: ['BACK'], BREAST: ['CHEST'],
		HANDS: ['HAND'], LEGS: ['LEGS'], FEET: ['FEET'],
		LEFT_EAR: ['EAR'], RIGHT_EAR: ['EAR'], NECK: ['NECK'],
		LEFT_WRIST: ['WRIST'], RIGHT_WRIST: ['WRIST'],
		LEFT_FINGER: ['FINGER'], RIGHT_FINGER: ['FINGER'], POCKET: ['POCKET'],
		// A dagger stands as EITHER_HAND in the client: it fits both hands.
		MAIN_MELEE: ['MAIN_HAND', 'EITHER_HAND'],
		OTHER_MELEE: ['OFF_HAND', 'EITHER_HAND'], RANGED: ['RANGED_ITEM'],
		TOOL: ['TOOL'], CLASS_ITEM: ['CLASS_SLOT'], BRIDLE: ['BRIDLE']
	};

	/* The way back: a catalogue slot can belong to two worn places (rings,
	   ears, wrists, hands). The order follows the character sheet. */
	var PLAETZE = {};
	Object.keys(KATALOG_PLATZ).forEach(function (platz) {
		KATALOG_PLATZ[platz].forEach(function (katalog) {
			(PLAETZE[katalog] = PLAETZE[katalog] || []).push(platz);
		});
	});

	/** The Companion import writes worn values in hundredths. */
	function wertAnzeige(wert) {
		var n = Number(wert);
		return isFinite(n) ? Math.round(n / 100) : 0;
	}

	/** Evaluates a client stat progression at an item level. */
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

	/** Character level → effective item level, from the client's step curve. */
	function kurvenWert(punkte, stufe) {
		if (!punkte || !punkte.length) { return null; }
		var wert = null;
		for (var i = 0; i < punkte.length; i++) {
			if (punkte[i][0] <= stufe) { wert = punkte[i][1]; }
			else { break; }
		}
		return wert;
	}

	/**
	 * One row per value either side names.
	 *
	 * A value missing on one side counts as 0, so a stat only the worn piece
	 * carries appears as a loss. "Lower is better" only where the key says so.
	 */
	function reihen(eigene, kandidat, tabelle) {
		if (!eigene || !kandidat) { return []; }
		var gesehen = {}, folge = [];
		[Object.keys(eigene.werte || {}), Object.keys(kandidat.werte || {})].forEach(function (liste) {
			liste.forEach(function (key) {
				if (!gesehen[key]) { gesehen[key] = true; folge.push(key); }
			});
		});
		var ergebnis = [];
		folge.forEach(function (key) {
			/* What the value file does not label stays out: a raw key such as
			   „HOPE“ would be no player text. */
			if (!tabelle || !tabelle.namen || !tabelle.namen[key]) { return; }
			var a = Number(eigene.werte[key] || 0);
			var b = Number(kandidat.werte[key] || 0);
			var unterschied = b - a;
			var richtung = (tabelle.niedriger && tabelle.niedriger[key]) ? -1 : 1;
			ergebnis.push({
				key: key, name: tabelle.namen[key], eigen: a, kandidat: b,
				wert: unterschied, besser: (unterschied * richtung) > 0,
				gleich: unterschied === 0,
				prozent: !!(tabelle.prozent && tabelle.prozent[key])
			});
		});
		return ergebnis;
	}

	/** Wins and losses as the advisor's two lists. */
	function delta(eigene, kandidat, tabelle) {
		if (!eigene || !kandidat) { return null; }
		var besser = [], schlechter = [];
		reihen(eigene, kandidat, tabelle).forEach(function (posten) {
			if (!posten.wert) { return; }
			(posten.besser ? besser : schlechter).push(posten);
		});
		return { besser: besser, schlechter: schlechter };
	}

	/** One difference as text: „Moral +1.234“, „Beweglichkeit −30“. */
	function deltaText(tabelle, posten) {
		var name = (tabelle.namen && tabelle.namen[posten.key]) || posten.key;
		return name + ' ' + (posten.wert > 0 ? '+' : '−') + zahl(Math.abs(posten.wert)) +
			(posten.prozent ? ' %' : '');
	}

	/** The strongest differences per side, so a small loss never hides. */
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

	function zahl(wert) {
		var n = Number(wert);
		if (!isFinite(n)) { return String(wert); }
		var sprache = window.MQL_SPRACHE || document.documentElement.lang || 'de';
		return n.toLocaleString({de: 'de-DE', en: 'en-GB', fr: 'fr-FR'}[sprache] || 'de-DE');
	}

	window.MQL_WERTVERGLEICH = {
		KATALOG_PLATZ: KATALOG_PLATZ,
		/** Worn places that can carry a catalogue slot: CHEST → ['BREAST']. */
		plaetzeFuer: function (katalogPlatz) {
			return (PLAETZE[katalogPlatz] || []).slice();
		},
		wertAnzeige: wertAnzeige,
		progressionWert: progressionWert,
		kurvenWert: kurvenWert,
		reihen: reihen,
		delta: delta,
		deltaText: deltaText,
		deltaZeilen: deltaZeilen,
		zahl: zahl
	};
})();
