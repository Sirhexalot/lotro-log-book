/* The filter component's own control words, in one place.
 *
 * `web/filter-ui.js` asks for these keys and falls back to this table when the
 * list passed no label of its own. A list may still override a single key in
 * `config.labels` — a count such as "%s Händler" or a narrower reset word —
 * but no list keeps its own copy of the whole set. `web/filter-server.js`,
 * `web/aufgaben-filter.js` and `web/karten-aufgabenfilter.js` read from here.
 *
 * Own wording only: filter option values are game terms and come from the
 * catalogue data. The target is `i18n/<sprache>.json` (see
 * docs/fachbereiche/sprache.md); this file is the first block moved there.
 */
(function () {
	'use strict';
	window.MQL_FILTER_TEXTE = {
		de: {
			search: 'Suchen', filter: 'Filter', close: 'Schließen', sort: 'Sortierung',
			reset: 'Zurücksetzen', more: 'Weitere anzeigen', count: '%s Einträge',
			show: '%s Treffer anzeigen', loading: 'Lade …',
			error: 'Ergebnisse nicht aktualisiert.', retry: 'Erneut versuchen',
			fallback: 'Als Seite öffnen', invalidRange: 'Ungültiger Bereich',
			min: 'Von', max: 'Bis'
		},
		en: {
			search: 'Search', filter: 'Filters', close: 'Close', sort: 'Sort',
			reset: 'Reset', more: 'Show more', count: '%s entries',
			show: 'Show %s results', loading: 'Loading …',
			error: 'Results not updated.', retry: 'Try again',
			fallback: 'Open page', invalidRange: 'Invalid range',
			min: 'From', max: 'To'
		},
		fr: {
			search: 'Chercher', filter: 'Filtres', close: 'Fermer', sort: 'Tri',
			reset: 'Réinitialiser', more: 'Afficher davantage', count: '%s entrées',
			show: 'Afficher %s résultats', loading: 'Chargement …',
			error: 'Résultats non actualisés.', retry: 'Réessayer',
			fallback: 'Ouvrir la page', invalidRange: 'Plage incorrecte',
			min: 'De', max: 'À'
		}
	};
})();
