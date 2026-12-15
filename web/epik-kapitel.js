/* Epic station model for the epic view and the progress dashboard.
 *
 * The catalogue already resolves chains, books, stations, variants and
 * implications (schema 3). This module only applies the imported character to
 * that data: a station is fulfilled by any completed member, and a fulfilled
 * station implies the earlier stations the catalogue lists for it. Side
 * content never becomes a station and never counts towards progress.
 * Everything works in the browser; no character data leaves it.
 */
(function () {
	'use strict';

	var VARIANTE = /\s*\((?:Solo|Gefährten|Gruppe|Group|Fellowship|Groupe|solo|groupe|compagnie)\)/gi;

	function wartet(q) { return !!(q && q.i); }

	/** Station states from the imported completion predicate.
	 * `istLaufend` is optional; without it only done/open is distinguished. */
	function zustand(daten, istFertig, istLaufend) {
		var stationen = (daten && daten.stationen) || [];
		var quests = (daten && daten.quests) || {};
		var z = stationen.map(function () {
			return { erledigt: false, impliziert: false, laufend: false };
		});
		stationen.forEach(function (station, index) {
			var members = station.members || [];
			var direkt = members.some(function (id) {
				var quest = quests[id];
				return wartet(quest) && istFertig && istFertig(quest);
			});
			if (direkt) { z[index].erledigt = true; }
			if (!direkt && istLaufend) {
				z[index].laufend = members.some(function (id) {
					var quest = quests[id];
					return wartet(quest) && istLaufend(quest);
				});
			}
		});
		// A fulfilled station marks every station in its catalogue `implies`
		// list as fulfilled; repeat until no new implication appears.
		var geaendert = true;
		while (geaendert) {
			geaendert = false;
			stationen.forEach(function (station, index) {
				if (!z[index].erledigt) { return; }
				(station.implies || []).forEach(function (ziel) {
					if (ziel == null || !z[ziel] || z[ziel].erledigt) { return; }
					z[ziel].erledigt = true;
					z[ziel].impliziert = true;
					geaendert = true;
				});
			});
		}
		return z;
	}

	/** Counted stations (counts_progress: true) done and total. */
	function fortschritt(daten, istFertig, istLaufend) {
		var stationen = (daten && daten.stationen) || [];
		var z = zustand(daten, istFertig, istLaufend);
		var erledigt = 0, gesamt = 0;
		stationen.forEach(function (station, index) {
			if (!station.counts_progress) { return; }
			gesamt += 1;
			if (z[index].erledigt) { erledigt += 1; }
		});
		return { erledigt: erledigt, gesamt: gesamt, stationen: z };
	}

	function istInstanz(quest) {
		return /^(?:Instanz|Instance)\s*:/i.test((quest && quest.n) || '');
	}

	/** One representative row for a station or chapter group. */
	function waehleZeile(rows) {
		rows = (rows || []).filter(Boolean);
		if (!rows.length) { return null; }
		var ohneInstanz = rows.filter(function (q) { return !istInstanz(q); });
		var pool = ohneInstanz.length ? ohneInstanz : rows;
		var solo = pool.filter(function (q) {
			return /\((?:solo|solo instance)\)/i.test(q.n || '');
		})[0];
		return solo || pool[0];
	}

	/** The earliest open counted station, skipping the separate start epic
	 * until the character has recorded progress there. */
	function naechste(daten, istFertig) {
		if (!daten || !daten.gruppen) { return null; }
		var quests = daten.quests || {};
		var z = zustand(daten, istFertig);
		var ergebnis = null;
		daten.gruppen.forEach(function (gruppe) {
			if (ergebnis) { return; }
			var indices = [];
			(gruppe.buecher || []).forEach(function (buch) {
				(buch.stationen || []).forEach(function (index) { indices.push(index); });
			});
			var hatFortschritt = indices.some(function (index) {
				return z[index] && z[index].erledigt;
			}) || (gruppe.buecher || []).some(function (buch) {
				return (buch.seiten || []).some(function (id) {
					return quests[id] && istFertig(quests[id]);
				});
			});
			if (gruppe.start && !hatFortschritt) { return; }
			(gruppe.buecher || []).forEach(function (buch) {
				if (ergebnis) { return; }
				(buch.stationen || []).forEach(function (index) {
					if (ergebnis) { return; }
					var station = (daten.stationen || [])[index];
					if (!station || !station.counts_progress) { return; }
					if (z[index] && z[index].erledigt) { return; }
					var rows = (station.members || []).map(function (id) {
						return quests[id];
					}).filter(Boolean);
					if (!rows.length) { return; }
					ergebnis = { gruppe: gruppe, buch: buch, station: station,
						stationIndex: index, rows: rows };
				});
			});
		});
		return ergebnis;
	}

	/** Chapter title without a variant marker ("(Solo)", "(Gruppe)" …). */
	function kapitelName(quest) {
		return String((quest && quest.n) || '').replace(VARIANTE, '');
	}

	window.MQL_EPIK_KAPITEL = {
		zustand: zustand,
		fortschritt: fortschritt,
		naechste: naechste,
		waehleZeile: waehleZeile,
		kapitelName: kapitelName,
		istInstanz: istInstanz
	};
})();
