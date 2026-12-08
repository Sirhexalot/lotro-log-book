/* Chapter grouping for the epic story.
 *
 * The epic tree lists chapters, their variants (solo/group, class/race,
 * old/new id) and side content in one book. A chapter is one story step even
 * when the game offers several variants. Side content stays visible but is no
 * chapter and does not count towards a book's progress.
 *
 * The epic view and the progress dashboard share these rules, so their
 * numbers and the "continue" suggestion agree. All work happens in the
 * browser; no character data leaves it.
 */
(function () {
	'use strict';

	// The French client mixes "Chapitre" and "Chapter" in its own data, so the
	// patterns accept both. A numbered interlude ("4. Zwischenspiel") is side
	// content too.
	var SEITEN = /^(?:\d+\.\s*)?(?:Chronik|Chronicle|Chronique|Expedition|Expédition|Instanz|Instance|Solo-Instanz|Solo Instance|Instance solo|Wiederholung|Repeat|Répétition|Zwischenspiel|Interlude)\b/i;
	var BUCH_PRAEFIX = /^(?:Buch|Book|Livre|Band)\s+[\w.-]+,\s*/i;
	var KAPITEL = /^(?:Kapitel|Chapter|Chapitre)\s+(\d+)(?:\.(\d+))?\b/i;
	var VORWORT = /^(?:Vorwort|Foreword|Avant-propos)\b/i;
	var EPILOG = /^(?:Epilog|Epilogue|Épilogue)\b/i;
	var VARIANTE = /\s*\((?:Solo|Gefährten|Gruppe|Group|Fellowship|Groupe|solo|groupe|compagnie)\)/gi;

	/** A row that is no chapter: chronicle, expedition, instance, repeatable,
	 * interlude or an unnumbered side quest. A prologue chain is not side
	 * content; it has its own note and block. */
	function istNebeninhalt(quest) {
		if (!quest || !quest.n) { return false; }
		if (quest.pr) { return false; }
		if (SEITEN.test(quest.n)) { return true; }
		return !schluessel(quest);
	}

	/** The chapter key of a row, or null for side content. The key ignores
	 * the book prefix; callers group inside one book, so "Kapitel 3" of two
	 * books never meets. Arc volumes carry "Kapitel 4.1" and keep the book
	 * number in the key. */
	function schluessel(quest) {
		if (!quest || !quest.n || SEITEN.test(quest.n)) { return null; }
		var name = quest.n.replace(BUCH_PRAEFIX, '');
		var m = name.match(KAPITEL);
		if (m) {
			return { k: 'K' + m[1] + (m[2] ? '.' + m[2] : ''),
				rang: 100 + Number(m[1]) * 100 + Number(m[2] || 0) };
		}
		if (VORWORT.test(name)) { return { k: 'V', rang: 0 }; }
		if (EPILOG.test(name)) { return { k: 'E', rang: 900000 }; }
		return null;
	}

	/** Chapter groups of one book (or one flat arc volume), in reading order.
	 * Exclusive alternatives (`e`), equal names and equal chapter keys are one
	 * step; a finished variant finishes the group. */
	function gruppiere(rows) {
		var parent = {};
		rows.forEach(function (q) { if (q) { parent[q.i] = q.i; } });
		function find(i) { return parent[i] === i ? i : (parent[i] = find(parent[i])); }
		function uni(a, b) { a = find(a); b = find(b); if (a !== b) { parent[b] = a; } }
		var nachName = {}, nachSchluessel = {};
		rows.forEach(function (q) {
			if (!q) { return; }
			(q.e || []).forEach(function (x) { if (parent[x] !== undefined) { uni(q.i, x); } });
			(nachName[q.n] || (nachName[q.n] = [])).push(q.i);
			var s = schluessel(q);
			if (s) { (nachSchluessel[s.k] || (nachSchluessel[s.k] = [])).push(q.i); }
		});
		Object.keys(nachName).forEach(function (n) {
			var a = nachName[n];
			a.slice(1).forEach(function (x) { uni(a[0], x); });
		});
		Object.keys(nachSchluessel).forEach(function (k) {
			var a = nachSchluessel[k];
			a.slice(1).forEach(function (x) { uni(a[0], x); });
		});
		var gruppen = {};
		rows.forEach(function (q) {
			var s = schluessel(q);
			if (!q || !s) { return; }
			var r = find(q.i);
			if (!gruppen[r]) { gruppen[r] = { rang: s.rang, rows: [] }; }
			gruppen[r].rows.push(q);
		});
		return Object.keys(gruppen).map(function (r) { return gruppen[r]; })
			.sort(function (a, b) {
				return a.rang - b.rang || a.rows[0].n.localeCompare(b.rows[0].n);
			});
	}

	/** Finished and total chapters of one book, judged by the caller's state. */
	function zaehle(rows, istFertig) {
		var gruppen = gruppiere(rows), erledigt = 0;
		gruppen.forEach(function (gruppe) {
			if (gruppe.rows.some(function (q) { return istFertig(q); })) { erledigt += 1; }
		});
		return { erledigt: erledigt, gesamt: gruppen.length };
	}

	function hatFortschritt(gruppe, daten, istFertig) {
		var buecher = gruppe.buecher && gruppe.buecher.length
			? gruppe.buecher : [{ ids: gruppe.ids || [] }];
		return buecher.some(function (buch) {
			return (buch.ids || []).some(function (id) {
				var quest = daten.quests[id];
				return !!quest && istFertig(quest);
			});
		});
	}

	/** The earliest open chapter of the story.
	 *
	 * "Before the Shadow" is a separate starting epic: it is only suggested
	 * when the character already has progress there. Side content and books
	 * without chapters never produce a suggestion. */
	function naechste(daten, istFertig) {
		var ergebnis = null;
		(daten.gruppen || []).forEach(function (gruppe) {
			if (ergebnis) { return; }
			if (gruppe.start && !hatFortschritt(gruppe, daten, istFertig)) { return; }
			var buecher = gruppe.buecher && gruppe.buecher.length
				? gruppe.buecher : [{ name: '', ids: gruppe.ids || [] }];
			buecher.forEach(function (buch) {
				if (ergebnis) { return; }
				var rows = (buch.ids || []).map(function (id) {
					return daten.quests[id];
				}).filter(Boolean);
				var offen = gruppiere(rows).filter(function (g) {
					return !g.rows.some(function (q) { return istFertig(q); });
				})[0];
				if (offen) { ergebnis = { gruppe: gruppe, buch: buch, rows: offen.rows }; }
			});
		});
		return ergebnis;
	}

	/** One row of a group to link: a solo variant first, otherwise the first. */
	function waehleZeile(rows) {
		var solo = rows.filter(function (q) { return /\((?:solo|solo instance)\)/i.test(q.n || ''); })[0];
		return solo || rows[0];
	}

	/** The chapter title without its variant marker ("(Solo)", "(Gruppe)" …). */
	function kapitelName(quest) {
		return String((quest && quest.n) || '').replace(VARIANTE, '');
	}

	window.MQL_EPIK_KAPITEL = {
		istNebeninhalt: istNebeninhalt,
		schluessel: schluessel,
		gruppiere: gruppiere,
		zaehle: zaehle,
		naechste: naechste,
		waehleZeile: waehleZeile,
		kapitelName: kapitelName
	};
})();
