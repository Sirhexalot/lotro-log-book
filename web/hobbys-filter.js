/* Hobby page: filter, facets and block loading for the item list.
 *
 * The rows travel with the page (`#hobby-filter-data`), so filtering makes no
 * request. Without JavaScript the server-rendered list stays the answer. */
(function () {
	'use strict';

	function start() {
		var root = document.querySelector('[data-hobby-filter]');
		if (!root || root.dataset.hobbyMounted === '1') { return; }
		var UI = window.MQL_FILTER_UI, A = window.MQL_FILTERADAPTER, ZEILE = window.MQL_TREFFERZEILE;
		var quelle = document.getElementById('hobby-filter-data');
		if (!UI || !A || !quelle) { return; }
		var d;
		try { d = JSON.parse(quelle.textContent); } catch (error) { return; }
		var lang = document.documentElement.lang || 'de';
		var rows = d.rows || [], laden = d.labels || {}, regionLabels = laden.region || {};

		function fold(text) {
			return String(text).toLowerCase().normalize('NFD')
				.replace(/[\u0300-\u036f]/g, '').replace(/ß/g, 'ss');
		}
		var suchText = new Map();
		rows.forEach(function (row) {
			suchText.set(row.u, fold(row.n + ' ' + (row.g || []).join(' ')));
		});
		function treffer(row, zustand, skip) {
			var q = zustand.q || '', f = zustand.filters || {};
			if (skip !== 'q' && q) {
				var teile = fold(q).split(/\s+/).filter(Boolean);
				var text = suchText.get(row.u) || '';
				if (!teile.every(function (wort) { return text.indexOf(wort) >= 0; })) { return false; }
			}
			if ((f.region || []).length && skip !== 'region') {
				return (row.r || []).some(function (key) { return f.region.indexOf(key) >= 0; });
			}
			return true;
		}
		function facetten(zeilen, zustand) {
			var zaehler = {};
			zeilen.forEach(function (row) {
				if (!treffer(row, zustand, 'region')) { return; }
				(row.r || []).forEach(function (key) { zaehler[key] = (zaehler[key] || 0) + 1; });
			});
			return {region: Object.keys(regionLabels).map(function (key) {
				return {value: key, count: zaehler[key] || 0};
			})};
		}
		function compare(a, b) {
			return a.n.localeCompare(b.n, lang) || a.u.localeCompare(b.u);
		}
		var gruppen = [{id: 'region', kind: 'multi', label: laden.group,
			options: Object.keys(regionLabels).map(function (key) {
				return {value: key, label: regionLabels[key]};
			})}];
		function defaultZustand() {
			return {q: '', filters: {region: []}, sort: 'name',
				pagination: {kind: 'limit', limit: 30}};
		}
		var config = {
			area: 'hobby-' + d.id, lang: lang, rootUrl: location.origin + location.pathname,
			labels: {search: laden.search, count: laden.count, placeholder: laden.search,
				invalidRange: laden.invalidRange},
			search: {submit: 'enter'}, groups: gruppen,
			pagination: {kind: 'limit', size: 30}, defaults: defaultZustand
		};
		config.urlCodec = A.codec([
			{param: 'q', path: ['q']},
			{param: 'region', path: ['filters', 'region'], type: 'multi'}
		], config.defaults);
		var adapter = A.client({
			rows: rows, id: function (row) { return row.u; }, size: 30,
			matches: function (row, zustand, skip) { return treffer(row, zustand, skip); },
			compare: compare, facets: facetten,
			renderResults: function (ergebnis, flaeche) {
				var liste = document.createElement('ul');
				liste.className = 'mql-row-list';
				if (ZEILE) { ZEILE.header(liste, {progress: false, levels: false}); }
				ergebnis.payload.forEach(function (row) {
					if (!ZEILE) { return; }
					liste.appendChild(ZEILE.row(liste, {href: row.u, name: row.n,
						meta: row.m || (row.g || []).join(' · '), levels: false}));
				});
				if (!ergebnis.total) {
					var leer = document.createElement('li');
					leer.textContent = laden.empty || '';
					liste.appendChild(leer);
				}
				flaeche.replaceChildren(liste);
			}
		});
		var zaehlung = root.querySelector('.sets-count');
		if (zaehlung) { zaehlung.remove(); }
		root.dataset.hobbyMounted = '1';
		UI.mount(root, {config: config, adapter: adapter});
	}

	/* The shell scripts load at the end of the body; this block can sit
	   before them, so wait for the filter component instead of relying on the
	   script order. */
	function bereit() {
		if (window.MQL_FILTER_UI && window.MQL_FILTERADAPTER) {
			start();
		}
	}
	if (document.readyState === 'loading') {
		document.addEventListener('DOMContentLoaded', bereit);
	} else {
		bereit();
	}
	window.addEventListener('load', bereit);
	window.MQL_HOBBY_FILTER = start;
})();
