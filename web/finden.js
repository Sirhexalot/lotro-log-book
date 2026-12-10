/* Quest-and-deed finder page: one surface, two typed addresses.
 *
 * The switch is a link pair (two pages, each with its own canonical), not a
 * client-side mode. It carries the facets both sides share - name search,
 * progress and region/landscape - into the other address; facets only one side
 * knows are dropped instead of lingering as dead parameters.
 *
 * A row opens the entity's page, never the map: the finder is a catalogue.
 */
(function () {
	'use strict';
	var root = document.getElementById('finden');
	if (!root) { return; }
	var lang = document.documentElement.lang || 'de';
	var art = root.getAttribute('data-finder-art');
	var ziel = {
		q: {de:'/de/aufgabe/', en:'/en/quest/', fr:'/fr/quete/'},
		d: {de:'/de/tat/', en:'/en/deed/', fr:'/fr/prouesse/'}
	};
	function oeffne(art) {
		return function (row) {
			var prefix = (ziel[art][lang] || ziel[art].de);
			window.location.assign(prefix + encodeURIComponent(row.i) + '/');
		};
	}
	// Facets both views understand. Their names come from the field tables of
	// karten-aufgabenfilter.js and karten-tatenfilter.js.
	var GETEILT = ['q', 'status', 'gebiet'];
	function basis(name) { return name.replace(/\[\d*\]$/, ''); }
	function geteilteSuche() {
		var out = new URLSearchParams();
		new URLSearchParams(window.location.search).forEach(function (wert, name) {
			if (GETEILT.indexOf(basis(name)) >= 0) { out.append(name, wert); }
		});
		var text = out.toString();
		return text ? '?' + text : '';
	}
	var umschalter = Array.prototype.slice.call(
		document.querySelectorAll('.finden-umschalter a[data-ziel]'));
	function abgleichen() {
		umschalter.forEach(function (link) {
			link.setAttribute('href', link.getAttribute('data-ziel') + geteilteSuche());
		});
	}
	if (window.history) {
		['replaceState', 'pushState'].forEach(function (name) {
			var original = window.history[name];
			if (typeof original !== 'function') { return; }
			window.history[name] = function () {
				var ergebnis = original.apply(this, arguments);
				abgleichen();
				return ergebnis;
			};
		});
	}
	window.addEventListener('popstate', abgleichen);
	abgleichen();

	// A parameter this page does not know never filters: the filter reads its
	// own fields only. Remove it from the address so it cannot look active.
	function saeubere(owned) {
		if (!owned || !window.history || !window.history.replaceState) { return; }
		var url = new URL(window.location.href), fremd = [];
		url.searchParams.forEach(function (_, name) {
			if (owned.indexOf(basis(name)) < 0) { fremd.push(name); }
		});
		fremd.forEach(function (name) { url.searchParams.delete(name); });
		if (fremd.length) {
			window.history.replaceState(window.history.state, '', url.href);
			abgleichen();
		}
	}

	var controller;
	if (art === 'finden-taten') {
		if (!window.MQL_KARTEN_TATENFILTER || !Array.isArray(window.MQL_QUESTS)) { return; }
		controller = window.MQL_KARTEN_TATENFILTER.mount(root, window.MQL_QUESTS, oeffne('d'));
	} else {
		if (!window.MQL_KARTEN_AUFGABENFILTER || !Array.isArray(window.MQL_QUESTS)) { return; }
		controller = window.MQL_KARTEN_AUFGABENFILTER.mount(root, window.MQL_QUESTS, oeffne('q'));
	}
	if (controller) { saeubere(controller.ownedParams); }
})();
