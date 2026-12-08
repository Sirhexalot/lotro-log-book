/* Personal progress dashboard. All character data stays in this browser.
 *
 * The page shows the same numbers twice: as rings on the world map and as a
 * bar list. Both read one index (fortschritt-index-<sprache>.js); nothing
 * personal leaves the browser. The chosen view and kind are stored locally,
 * like the game-map/terrain switch on the resource pages.
 */
(function () {
	'use strict';
	var lang = document.documentElement.lang || 'de';
	var start = null, dashboard = null;
	function hosts() {
		start = document.querySelector('[data-start-persoenlich]');
		dashboard = document.querySelector('[data-fortschritt-dashboard]');
	}
	var labels = {
			de: { title: 'Willkommen zurück, ', intro: 'Dein Weg durch Mittelerde', quests: 'Aufgaben', deeds: 'Taten',
			landmarks: 'Landmarken', craft: 'Handwerk', open: 'Zum Fortschritts-Dashboard', full: 'Alle Fortschritte ansehen',
			proven: 'Entdeckungen belegt',
			import: 'Spielstand importieren', tier: 'Handwerksstufen gemeistert', earned: 'erledigt', bands: 'Nach Stufenbereichen',
			regions: 'Nach Regionen', noData: 'Für diesen Bereich enthält dein Import noch keine Daten.', level: 'Stufe',
			next: 'Weiter in der epischen Geschichte', close: 'Bald geschafft', closeDeeds: 'Fast fertige Taten',
			closeRep: 'Ruf kurz vor der nächsten Stufe', missing: 'Noch nicht gelernte Rezepte',
			pointsLeft: 'Rufpunkte bis', progress: 'Ziele erledigt', classProfile: 'Inhalte für Klasse und Volk',
			advice: 'Vorschläge für dich', adviceOpen: 'Nächste Schritte und fast fertige Fortschritte',
			craftingIncomplete: 'Für Rezeptvorschläge brauchst du einen vollständigen Rezeptimport.',
			view: 'Ansicht', mapView: 'Karte', listView: 'Liste', mapTitle: 'Dein Fortschritt nach Regionen',
			of: 'von', noPlace: 'Ohne Landschaft', noLevel: 'Ohne Stufe', yourBand: 'deine Stufe',
			steps: 'Nächste Schritte', importOn: 'Import vom', professions: 'Berufe', tierShort: 'Stufen gemeistert', loading: 'Vorschläge werden geladen …' },
		en: { title: 'Welcome back, ', intro: 'Your journey through Middle-earth', quests: 'Quests', deeds: 'Deeds',
			landmarks: 'Landmarks', craft: 'Crafting', open: 'Open progress dashboard', full: 'See all progress',
			proven: 'discoveries confirmed',
			import: 'Import progress', tier: 'crafting tiers mastered', earned: 'completed', bands: 'By level range',
			regions: 'By region', noData: 'Your import does not contain data for this section yet.', level: 'Tier',
			next: 'Continue in the epic story', close: 'Almost there', closeDeeds: 'Deeds close to completion',
			closeRep: 'Reputation close to the next tier', missing: 'Recipes not yet learned',
			pointsLeft: 'reputation points to', progress: 'objectives completed', classProfile: 'For your class and race',
			advice: 'Suggestions for you', adviceOpen: 'Next steps and progress close to completion',
			craftingIncomplete: 'A complete recipe import is needed for recipe suggestions.',
			view: 'View', mapView: 'Map', listView: 'List', mapTitle: 'Your progress by region',
			of: 'of', noPlace: 'No region', noLevel: 'No level', yourBand: 'your level',
			steps: 'Next steps', importOn: 'Imported on', professions: 'professions', tierShort: 'tiers mastered', loading: 'Loading suggestions …' },
		fr: { title: 'Bon retour, ', intro: 'Votre voyage en Terre du Milieu', quests: 'Quêtes', deeds: 'Prouesses',
			landmarks: 'Sites remarquables', craft: 'Artisanat', open: 'Ouvrir le tableau de progression', full: 'Voir toute la progression',
			proven: 'découvertes attestées',
			import: 'Importer la progression', tier: 'paliers d’artisanat maîtrisés', earned: 'terminés', bands: 'Par tranche de niveau',
			regions: 'Par région', noData: 'Votre import ne contient pas encore de données pour cette section.', level: 'Palier',
			next: 'Continuer l’histoire épique', close: 'Presque terminé', closeDeeds: 'Prouesses presque terminées',
			closeRep: 'Réputation proche du prochain rang', missing: 'Recettes pas encore apprises',
			pointsLeft: 'points de réputation avant', progress: 'objectifs terminés', classProfile: 'Pour votre classe et votre race',
			advice: 'Suggestions pour vous', adviceOpen: 'Prochaines étapes et progrès presque terminés',
			craftingIncomplete: 'Un import complet des recettes est nécessaire pour les suggestions.',
			view: 'Affichage', mapView: 'Carte', listView: 'Liste', mapTitle: 'Votre progression par région',
			of: 'sur', noPlace: 'Sans région', noLevel: 'Sans niveau', yourBand: 'votre niveau',
			steps: 'Prochaines étapes', importOn: 'Importé le', professions: 'métiers', tierShort: 'paliers maîtrisés', loading: 'Chargement des suggestions …' }
	};
	var text = labels[lang] || labels.en;
	var recommendationPromise = null;
	var adviceCache = '';
	var lastKey = null;
	var state = { ansicht: 'liste', art: 'quests' };
	try {
		var gespeichert = window.localStorage.getItem('mql.fortschritt.ansicht');
		if (gespeichert === 'karte' || gespeichert === 'liste') { state.ansicht = gespeichert; }
		var gespeichertArt = window.localStorage.getItem('mql.fortschritt.art');
		if (gespeichertArt === 'quests' || gespeichertArt === 'deeds') { state.art = gespeichertArt; }
	} catch (fehler) { /* storage is optional */ }

	function active() {
		return window.MQL_SPEICHER && window.MQL_SPEICHER.aktiv ? window.MQL_SPEICHER.aktiv() : null;
	}
	function esc(s) { return String(s || '').replace(/[&<>"']/g, function (c) {
		return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
	}); }
	function fmt(n) { return Number(n || 0).toLocaleString(lang); }
	function load(src) {
		return new Promise(function (resolve, reject) {
			var script = document.createElement('script');
			script.src = src; script.onload = resolve; script.onerror = reject;
			document.head.appendChild(script);
		});
	}
	function band(level) {
		var n = parseInt(level, 10);
		if (!isFinite(n) || n < 0) { return ''; }
		var low = n <= 10 ? 0 : Math.floor((n - 1) / 10) * 10 + 1;
		return low + '–' + (low === 0 ? 10 : low + 9);
	}
	function percent(done, all) {
		if (!all) { return '–'; }
		var value = done / all * 100;
		if (value > 0 && value < 1) { return '<1'; }
		return String(Math.round(value));
	}
	function barWidth(done, all) {
		if (!all || !done) { return 0; }
		return Math.max(2, Math.min(100, done / all * 100));
	}
	function bar(done, all) {
		return '<span class="fortschritt-balken" aria-hidden="true"><i style="--v:' +
			barWidth(done, all).toFixed(1) + '%"></i></span>';
	}
	function countKind(rows, ids) {
		var done = new Set(ids || []), total = 0, grouped = {}, byRegion = {};
		var known = new Set();
		(rows || []).forEach(function (row) {
			var id = String(row[0] || '').toUpperCase();
			if (!id) { return; }
			known.add(id);
			total++;
			var place = row[2] || '—', range = band(row[1]) || '—';
			grouped[place] = grouped[place] || {};
			grouped[place][range] = grouped[place][range] || { all: 0, done: 0 };
			grouped[place][range].all++;
			byRegion[place] = byRegion[place] || { all: 0, done: 0 };
			byRegion[place].all++;
			if (done.has(id)) {
				grouped[place][range].done++;
				byRegion[place].done++;
			}
		});
		var finished = 0;
		done.forEach(function (id) { if (known.has(id)) { finished++; } });
		return { total: total, done: finished, grouped: grouped, regions: byRegion };
	}
	function kindRows(kind) {
		var data = window.MQL_DASHBOARD_INDEX || {};
		return data[kind] || [];
	}
	function kindStats(entry, kind) {
		if (entry.importMeta && entry.importMeta[kind] === false) { return null; }
		return countKind(kindRows(kind), entry[kind] || []);
	}
	function professionCount(entry) {
		var result = [];
		Object.keys(entry.handwerk || {}).forEach(function (key) {
			var tiers = entry.handwerk[key] || [], mastered = tiers.filter(function (tier) { return tier[4] === 1; }).length;
			var reached = tiers.length ? tiers[tiers.length - 1][0] : 0;
			var profession = window.MQL_REFERENZ && window.MQL_REFERENZ.berufe && window.MQL_REFERENZ.berufe[key];
			result.push({ key: key, name: profession && profession.n && profession.n[lang] || key,
				reached: reached, mastered: mastered });
		});
		return result;
	}
	function craftTotals(professions) {
		var tiers = (window.MQL_DASHBOARD_INDEX || {}).stufen || {};
		return professions.reduce(function (sum, p) { return sum + (tiers[p.key] || 16); }, 0);
	}
	function landmarkCount(entry) {
		var refs = window.MQL_LANDMARKEN_FORTSCHRITT || {}, count = 0;
		Object.keys(refs).forEach(function (landmarkId) {
			var found = refs[landmarkId].some(function (ref) {
				var kind = ref[0], id = ref[1], objective = ref[2], condition = ref[3], required = ref[4];
				if (required && (entry[kind] || []).indexOf(id) >= 0) { return true; }
				return ((entry.laufend && entry.laufend[id]) || []).some(function (row) {
					return Number(row[0]) === Number(objective) && Number(row[1]) === Number(condition) && Number(row[2]) === 1;
				});
			});
			if (found) { count++; }
		});
		return count;
	}
	function landmarkTotal() {
		return window.MQL_LANDMARKEN_FORTSCHRITT ? Object.keys(window.MQL_LANDMARKEN_FORTSCHRITT).length : null;
	}
	function importDate(entry) {
		if (!entry.date) { return ''; }
		var date = new Date(entry.date);
		if (isNaN(date.getTime())) { return ''; }
		return text.importOn + ' ' + date.toLocaleDateString(lang);
	}
	function catalogueNumber(key) {
		var node = document.querySelector('[data-katalogzahl="' + key + '"]');
		if (!node) { return null; }
		var digits = (node.textContent || '').replace(/[^0-9]/g, '');
		return digits ? Number(digits) : null;
	}
	function tile(label, done, total, suffix, href) {
		var share = total ? percent(done, total) : null;
		return '<a class="fortschritt-kachel llb-flaeche" href="' + href + '">' +
			'<span class="fortschritt-kachel-kopf"><span>' + esc(label) + '</span>' +
			(share !== null ? '<b>' + share + ' %</b>' : '') + '</span>' +
			'<strong>' + (done == null ? '›' : fmt(done)) + '</strong>' +
			(total ? '<em>' + esc(text.of) + ' ' + fmt(total) + '</em>' : '') +
			bar(done, total) +
			'<small>' + esc(suffix || '') + '</small></a>';
	}

	// ---- start page hero -------------------------------------------------
	function updateStart(entry) {
		if (!start || !entry) { return; }
		start.hidden = false;
		start.querySelector('[data-persoenlich-name]').textContent = text.title + entry.name;
		start.querySelector('[data-persoenlich-intro]').textContent = text.intro;
		start.querySelector('[data-persoenlich-link]').textContent = text.open;
		var quests = entry.importMeta && entry.importMeta.quests === false ? null : (entry.quests || []).length;
		var deeds = entry.importMeta && entry.importMeta.deeds === false ? null : (entry.deeds || []).length;
		var professions = professionCount(entry);
		var mastered = professions.reduce(function (sum, p) { return sum + p.mastered; }, 0);
		var landmarks = window.MQL_LANDMARKEN_FORTSCHRITT ? landmarkCount(entry) : null;
		var zahlen = window.MQL_FORTSCHRITT_ZAHLEN || null;
		var questTotal = zahlen ? zahlen.quests : catalogueNumber('aufgaben');
		var deedTotal = zahlen ? zahlen.deeds : catalogueNumber('taten');
		var craftTotal = null;
		if (zahlen) {
			craftTotal = professions.reduce(function (sum, p) {
				return sum + (zahlen.stufen[p.key] || 0);
			}, 0) || null;
		}
		fillStart('quests', quests, questTotal, text.earned);
		fillStart('deeds', deeds, deedTotal, text.earned);
		fillStart('landmarks', landmarks, landmarkTotal(), text.proven);
		fillStart('craft', mastered, craftTotal, text.tierShort);
	}
	function fillStart(key, done, total, suffix) {
		var value = start.querySelector('[data-start-' + key + ']');
		if (!value) { return; }
		value.textContent = done == null ? '›' : fmt(done);
		var small = value.parentNode.querySelector('small');
		if (small) { small.textContent = suffix || ''; }
		var von = start.querySelector('[data-start-' + key + '-von]');
		if (von) { von.textContent = total ? text.of + ' ' + fmt(total) : ''; }
		var fill = start.querySelector('[data-start-' + key + '-bar]');
		if (fill) {
			fill.parentNode.hidden = !total;
			fill.style.width = total ? barWidth(done, total).toFixed(1) + '%' : '0';
		}
	}

	// ---- dashboard -------------------------------------------------------
	function regionName(place) { return place === '—' ? text.noPlace : place; }
	function regionRows(stats) {
		if (!stats) { return '<p>' + esc(text.noData) + '</p>'; }
		var rows = Object.keys(stats.regions).map(function (place) {
			return { name: place, all: stats.regions[place].all, done: stats.regions[place].done };
		});
		rows.sort(function (a, b) {
			if (a.name === '—') { return 1; }
			if (b.name === '—') { return -1; }
			return b.done / b.all - a.done / a.all || a.name.localeCompare(b.name, lang);
		});
		return '<div class="fortschritt-regionen">' + rows.map(function (row) {
			return '<article class="fortschritt-region llb-flaeche">' +
				'<div class="fortschritt-region-kopf"><span>' + esc(regionName(row.name)) + '</span>' +
				'<b>' + percent(row.done, row.all) + ' %</b></div>' +
				bar(row.done, row.all) +
				'<p class="fortschritt-region-zahl">' + fmt(row.done) + ' ' + esc(text.of) + ' ' +
				fmt(row.all) + '</p></article>';
		}).join('') + '</div>';
	}
	function regionLinks(stats, entry) {
		var regions = (window.MQL_DASHBOARD_INDEX || {}).regionen || [];
		var seen = {};
		var out = regions.map(function (region) {
			var id = region[0], name = region[1], x = region[2], y = region[3];
			seen[name] = true;
			var row = stats && stats.regions[name];
			var share = row ? percent(row.done, row.all) : '–';
			return '<a class="fortschritt-ring" href="/' + lang + '/region/' + esc(id) + '/" ' +
				'style="left:' + x + '%;top:' + y + '%" title="' + esc(name + ': ' + share + ' %') + '">' +
				'<span class="fortschritt-ring-kreis" style="--v:' + (row ? barWidth(row.done, row.all) : 0).toFixed(1) + '%">' +
				'<b>' + share + ' %</b></span><span class="fortschritt-ring-name">' + esc(name) + '</span></a>';
		});
		return out.join('');
	}
	function restNote(stats) {
		if (!stats || !stats.regions['—']) { return ''; }
		var rest = stats.regions['—'];
		return '<p class="fortschritt-rest">' + esc(text.noPlace) + ' · ' + fmt(rest.done) + ' / ' +
			fmt(rest.all) + ' · ' + percent(rest.done, rest.all) + ' %</p>';
	}
	function mapBlock(entry) {
		var stats = kindStats(entry, state.art);
		var label = state.art === 'deeds' ? text.deeds : text.quests;
		return '<section class="fortschritt-karte llb-flaeche" data-fortschritt-karte>' +
			'<div class="fortschritt-karte-kopf"><h3>' + esc(text.mapTitle) + '</h3>' +
			'<div class="fortschritt-umschalter" role="group" aria-label="' + esc(text.view) + '">' +
			'<button type="button" data-ansicht="karte" aria-pressed="' + String(state.ansicht === 'karte') + '">' +
			esc(text.mapView) + '</button>' +
			'<button type="button" data-ansicht="liste" aria-pressed="' + String(state.ansicht === 'liste') + '">' +
			esc(text.listView) + '</button></div>' +
			'<div class="fortschritt-umschalter" role="group" aria-label="' + esc(label) + '">' +
			'<button type="button" data-art="quests" aria-pressed="' + String(state.art === 'quests') + '">' +
			esc(text.quests) + '</button>' +
			'<button type="button" data-art="deeds" aria-pressed="' + String(state.art === 'deeds') + '">' +
			esc(text.deeds) + '</button></div></div>' +
			'<div class="fortschritt-bild" data-kartenansicht="karte"' + (state.ansicht === 'karte' ? '' : ' hidden') + '>' +
			'<img src="/karten/' + lang + '/268437554.webp" alt="' + esc(text.mapTitle) + '" loading="lazy" decoding="async">' +
			regionLinks(stats, entry) + '</div>' +
			(state.ansicht === 'karte' ? restNote(stats) : '') +
			'<div data-kartenansicht="liste"' + (state.ansicht === 'liste' ? '' : ' hidden') + '>' +
			regionRows(stats) + '</div>' +
			'</section>';
	}
	function tilesBlock(entry) {
		var quests = kindStats(entry, 'quests'), deeds = kindStats(entry, 'deeds');
		var professions = professionCount(entry);
		var mastered = professions.reduce(function (sum, p) { return sum + p.mastered; }, 0);
		var craftTotal = window.MQL_DASHBOARD_INDEX ? craftTotals(professions) : null;
		var landmarks = window.MQL_LANDMARKEN_FORTSCHRITT ? landmarkCount(entry) : null;
		var landTotal = landmarkTotal();
		return '<div class="fortschritt-kacheln">' +
			tile(text.quests, quests ? quests.done : null, quests ? quests.total : null, text.earned,
				'/' + lang + '/karte/') +
			tile(text.deeds, deeds ? deeds.done : null, deeds ? deeds.total : null, text.earned,
				'/' + lang + '/' + (lang === 'de' ? 'karte/taten' : lang === 'en' ? 'map/deeds' : 'carte/prouesses') + '/') +
			tile(text.landmarks, landmarks, landTotal, text.proven,
				'/' + lang + '/' + (lang === 'de' ? 'landmarke' : lang === 'en' ? 'landmark' : 'site') + '/') +
			tile(text.craft, mastered, craftTotal, text.tierShort,
				'/' + lang + '/' + (lang === 'de' ? 'handwerk' : lang === 'en' ? 'crafting' : 'artisanat') + '/rezepte/') +
			'</div>';
	}
	function bandsBlock(entry) {
		var stats = kindStats(entry, state.art);
		if (!stats) { return ''; }
		var merged = {}, order = [];
		Object.keys(stats.grouped).forEach(function (place) {
			Object.keys(stats.grouped[place]).forEach(function (range) {
				merged[range] = merged[range] || { all: 0, done: 0 };
				merged[range].all += stats.grouped[place][range].all;
				merged[range].done += stats.grouped[place][range].done;
			});
		});
		order = Object.keys(merged).filter(function (r) { return r !== '—'; })
			.sort(function (a, b) { return parseInt(a, 10) - parseInt(b, 10); });
		if (merged['—']) { order.push('—'); }
		var mine = band(entry.level);
		var rows = order.map(function (range) {
			var row = merged[range], current = range !== '—' && range === mine;
			return '<div class="fortschritt-zeile' + (current ? ' fortschritt-zeile-aktiv' : '') + '">' +
				'<span class="fortschritt-zeile-name">' + esc(range === '—' ? text.noLevel : range) +
				(current ? ' <small>' + esc(text.yourBand) + '</small>' : '') + '</span>' +
				bar(row.done, row.all) +
				'<span class="fortschritt-zeile-zahl">' + fmt(row.done) + ' / ' + fmt(row.all) + '</span>' +
				'<span class="fortschritt-zeile-anteil">' + percent(row.done, row.all) + ' %</span></div>';
		}).join('');
		return '<section class="fortschritt-panel llb-flaeche"><h3>' + esc(text.bands) + '</h3>' +
			'<p class="fortschritt-panel-unter">' + esc(state.art === 'deeds' ? text.deeds : text.quests) +
			'</p><div class="fortschritt-liste">' + rows + '</div></section>';
	}
	function craftBlock(entry) {
		var professions = professionCount(entry);
		if (!professions.length) { return ''; }
		var tiers = (window.MQL_DASHBOARD_INDEX || {}).stufen || {};
		var rows = professions.map(function (p) {
			var total = tiers[p.key] || 16, pips = '';
			for (var i = 0; i < total; i++) {
				pips += '<i class="' + (i < p.mastered ? 'an' : '') + '"></i>';
			}
			return '<div class="fortschritt-beruf"><span>' + esc(p.name) + '</span>' +
				'<span class="fortschritt-stufen" aria-hidden="true">' + pips + '</span>' +
				'<span class="fortschritt-zeile-zahl">' + p.mastered + ' / ' + total + '</span></div>';
		}).join('');
		return '<section class="fortschritt-panel llb-flaeche"><h3>' + esc(text.craft) + '</h3>' +
			'<div class="fortschritt-berufe">' + rows + '</div></section>';
	}
	function adviceBlock() {
		var inhalt = adviceCache || '<p class="fortschritt-laedt">' + esc(text.loading) + '</p>';
		return '<section class="fortschritt-rat"><h3>' + esc(text.advice) + '</h3>' +
			'<div class="fortschritt-schritte" data-dashboard-empfehlungen-inhalt>' + inhalt + '</div></section>';
	}
	function draw() {
		hosts();
		var entry = active();
		document.documentElement.classList.toggle('hat-spielstand', !!entry);
		if (!entry) {
			if (start) { start.hidden = true; }
			if (dashboard) { dashboard.hidden = true; }
			var standard = document.querySelector('[data-start-standard]');
			if (standard) { standard.hidden = false; }
			return;
		}
		if (entry.key !== lastKey) { lastKey = entry.key; adviceCache = ''; }
		var standardHero = document.querySelector('[data-start-standard]');
		if (standardHero) { standardHero.hidden = true; }
		updateStart(entry);
		if (!dashboard) { return; }
		dashboard.hidden = false;
		var host = dashboard.querySelector('[data-dashboard-inhalt]');
		host.innerHTML =
			'<p class="fortschritt-willkommen">' + esc(entry.name) + (entry.level ? ' · ' + esc(entry.level) : '') +
			(entry.server ? ' · ' + esc(entry.server) : '') + '</p>' +
			(importDate(entry) ? '<p class="fortschritt-datum">' + esc(importDate(entry)) + '</p>' : '') +
			adviceBlock() + mapBlock(entry) + tilesBlock(entry) + bandsBlock(entry) + craftBlock(entry);
		bindControls(entry);
	}
	function bindControls(entry) {
		dashboard.querySelectorAll('[data-ansicht]').forEach(function (button) {
			button.addEventListener('click', function () {
				state.ansicht = button.dataset.ansicht;
				try { window.localStorage.setItem('mql.fortschritt.ansicht', state.ansicht); } catch (fehler) {}
				draw();
			});
		});
		dashboard.querySelectorAll('[data-art]').forEach(function (button) {
			button.addEventListener('click', function () {
				state.art = button.dataset.art;
				try { window.localStorage.setItem('mql.fortschritt.art', state.art); } catch (fehler) {}
				draw();
			});
		});
		if (!adviceCache) { fillAdvice(entry); }
	}
	function fillAdvice(entry) {
		var target = dashboard && dashboard.querySelector('[data-dashboard-empfehlungen-inhalt]');
		if (!target) { return; }
		if (adviceCache) { target.innerHTML = adviceCache; return; }
		if (!recommendationPromise) {
			var dataPromise = window.MQL_DASHBOARD_EMPFEHLUNGEN
				? Promise.resolve() : load('/fortschritt-empfehlungen-' + lang + '.js');
			recommendationPromise = Promise.all([dataPromise,
				window.MQL_EPIK_KAPITEL ? Promise.resolve() : load('/epik-kapitel.js'),
				window.MQL_EPIK_DATEN ? Promise.resolve() : load('/epik-' + lang + '.js'),
				window.MQL_REFERENZ ? Promise.resolve() : load('/referenz.js')]);
		}
		recommendationPromise.then(function () {
			adviceCache = renderRecommendations(active() || entry,
				window.MQL_DASHBOARD_EMPFEHLUNGEN || {});
			var ziel = dashboard.querySelector('[data-dashboard-empfehlungen-inhalt]');
			if (ziel) { ziel.innerHTML = adviceCache; }
		}).catch(function () {});
	}
	function epicSuggestion(entry) {
		var epic = window.MQL_EPIK_DATEN, modul = window.MQL_EPIK_KAPITEL;
		if (!entry.importMeta || entry.importMeta.quests !== true ||
			!epic || !epic.gruppen || !epic.quests || !modul) { return ''; }
		var done = new Set(entry.quests || []);
		var offen = modul.naechste(epic, function (quest) { return done.has(quest.i); });
		if (!offen) { return ''; }
		var quest = modul.waehleZeile(offen.rows);
		if (!quest) { return ''; }
		var unter = offen.gruppe.name +
			(offen.buch && offen.buch.name ? ' · ' + offen.buch.name : '');
		return '<li><a href="/' + lang + '/' +
			(lang === 'de' ? 'aufgabe' : lang === 'en' ? 'quest' : 'quete') + '/' +
			esc(quest.i) + '/"><span class="fortschritt-rat-name">' +
			esc(modul.kapitelName(quest)) + '</span></a>' +
			'<span class="fortschritt-rat-unter">' + esc(unter) + '</span></li>';
	}
	function nearDeeds(entry, data) {
		var running = entry.laufend || {}, rows = [];
		(data.deeds || []).forEach(function (deed) {
			var state = running[deed[0]];
			if (!state || !deed[2] || !deed[2].length) { return; }
			var total = 0, matched = 0, completed = 0;
			deed[2].forEach(function (objective) {
				(objective[1] || []).forEach(function (condition) {
					total++;
					var found = state.find(function (part) {
						return Number(part[0]) === Number(objective[0]) && Number(part[1]) === Number(condition);
					});
					if (found) { matched++; if (Number(found[2]) === 1) { completed++; } }
				});
			});
			if (total && matched === total && completed > 0 && completed < total &&
				completed / total >= 0.6) {
				rows.push({ id: deed[0], name: deed[1], done: completed, total: total });
			}
		});
		rows.sort(function (a, b) { return b.done / b.total - a.done / a.total || b.done - a.done; });
		return rows.slice(0, 4).map(function (row) {
			return '<li><a href="/' + lang + '/' + (lang === 'de' ? 'tat' : lang === 'en' ? 'deed' : 'prouesse') +
				'/' + esc(row.id) + '/"><span class="fortschritt-rat-name">' + esc(row.name) + '</span></a>' +
				bar(row.done, row.total) +
				'<span class="fortschritt-rat-unter">' + row.done + ' / ' + row.total + ' ' + esc(text.progress) + '</span></li>';
		});
	}
	function nearReputation(entry, data) {
		var refs = (window.MQL_REFERENZ || {}).fraktionen || {}, points = [];
		(entry.ruf || []).forEach(function (row) {
			var tiers = data.reputation && data.reputation[row[0]], ref = refs[row[0]];
			if (!tiers || !ref || row[2] === null || row[2] === undefined) { return; }
			var current = Number(row[1]), earned = Number(row[2]), nextTier = current + 1;
			var from = tiers[String(current)], to = tiers[String(nextTier)];
			if (!isFinite(earned) || from === undefined || to === undefined || to <= from ||
				earned < from || earned >= to) { return; }
			var share = (earned - from) / (to - from);
			if (share < 0.75) { return; }
			var rank = ref.s && ref.s[String(nextTier)];
			if (!rank) { return; }
			points.push({ id: row[0], name: ref.n && (ref.n[lang] || ref.n.en) || row[0],
				rank: rank[lang] || rank.en || '', left: to - earned, share: share,
				done: earned - from, total: to - from });
		});
		points.sort(function (a, b) { return b.share - a.share || a.left - b.left; });
		return points.slice(0, 3).map(function (row) {
			return '<li><a href="/' + lang + '/' + (lang === 'de' ? 'fraktion' : 'faction') +
				'/' + esc(row.id) + '/"><span class="fortschritt-rat-name">' + esc(row.name) + '</span></a>' +
				bar(row.done, row.total) +
				'<span class="fortschritt-rat-unter">' + row.left.toLocaleString(lang) + ' ' +
				esc(text.pointsLeft) + ' ' + esc(row.rank) + '</span></li>';
		});
	}
	function recipeSuggestions(entry, data) {
		if (!entry.importMeta || entry.importMeta.recipes !== true) { return null; }
		var known = new Set(entry.rezepte || []), out = [], seen = {};
		// A recipe above the character's level would only suggest gear the
		// character cannot use yet; the crafting tier alone is not enough.
		var charLevel = Number(entry.level) || 0;
		Object.keys(entry.handwerk || {}).forEach(function (profession) {
			var tiers = entry.handwerk[profession] || [], reached = tiers.length ? Number(tiers[tiers.length - 1][0]) : -1;
			(data.recipes || []).forEach(function (recipe) {
				var level = Number(recipe[4]);
				if (level > 0 && charLevel > 0 && level > charLevel) { return; }
				if (recipe[2] === profession && Number(recipe[3]) <= reached && !known.has(recipe[0]) &&
					!seen[recipe[1]]) {
					seen[recipe[1]] = true;
					out.push({ id: recipe[0], name: recipe[1], tier: Number(recipe[3]),
						level: level > 0 ? level : 0 });
				}
			});
		});
		// Highest crafting tier first, then the most advanced recipe the
		// character can already use, so the card names something worthwhile.
		out.sort(function (a, b) {
			return b.tier - a.tier || b.level - a.level || a.name.localeCompare(b.name, lang);
		});
		return out.slice(0, 4).map(function (recipe) {
			return '<li><a href="/' + lang + '/rezept/' + esc(recipe.id) + '/">' +
				'<span class="fortschritt-rat-name">' + esc(recipe.name) + '</span></a></li>';
		});
	}
	function startSteps(entry, data) {
		var items = [];
		var epic = epicSuggestion(entry);
		if (epic) { items.push(epic); }
		items = items.concat(nearDeeds(entry, data).slice(0, 1));
		items = items.concat(nearReputation(entry, data).slice(0, 1));
		return items.slice(0, 3).join('');
	}
	function fillStartSteps(entry) {
		var host = document.querySelector('[data-start-schritte]');
		if (!host || !entry) { return; }
		var loadData = window.MQL_DASHBOARD_EMPFEHLUNGEN
			? Promise.resolve() : load('/fortschritt-empfehlungen-' + lang + '.js');
		Promise.all([loadData,
			window.MQL_EPIK_KAPITEL ? Promise.resolve() : load('/epik-kapitel.js'),
			window.MQL_EPIK_DATEN ? Promise.resolve() : load('/epik-' + lang + '.js'),
			window.MQL_REFERENZ ? Promise.resolve() : load('/referenz.js')]).then(function () {
			var inhalt = startSteps(entry, window.MQL_DASHBOARD_EMPFEHLUNGEN || {});
			if (!inhalt) { return; }
			var ziel = host.querySelector('[data-start-schritte-inhalt]');
			if (ziel) { ziel.innerHTML = inhalt; }
			host.hidden = false;
		}).catch(function () {});
	}
	function deck(title, items) {
		return '<article class="fortschritt-rat-karte llb-flaeche"><h3>' + esc(title) + '</h3>' +
			'<ul class="fortschritt-rat-liste">' + items.join('') + '</ul></article>';
	}
	function renderRecommendations(entry, data) {
		var cards = [];
		var epic = epicSuggestion(entry);
		if (epic) { cards.push(deck(text.next, [epic])); }
		var deeds = nearDeeds(entry, data);
		if (deeds.length) { cards.push(deck(text.closeDeeds, deeds)); }
		var rep = nearReputation(entry, data);
		if (rep.length) { cards.push(deck(text.closeRep, rep)); }
		var recipes = recipeSuggestions(entry, data);
		if (recipes && recipes.length) { cards.push(deck(text.missing, recipes)); }
		return cards.join('');
	}
	document.addEventListener('DOMContentLoaded', function () {
		draw();
		window.addEventListener('storage', draw);
		window.addEventListener('mql:charakter-gewechselt', draw);
		if (active() && (start || dashboard)) {
			load('/landmarken-karte/index-' + lang + '.js').then(function () { draw(); }).catch(function () {});
		}
		if (start && active() && !window.MQL_FORTSCHRITT_ZAHLEN) {
			load('/fortschritt-zahlen-' + lang + '.js').then(function () { draw(); }).catch(function () {});
		}
		if (start && active() && document.querySelector('[data-start-schritte]')) {
			// The landing page stays light: suggestions arrive after the first paint.
			setTimeout(function () { fillStartSteps(active()); }, 800);
		}
		if (dashboard && active()) {
			Promise.all([load('/referenz.js'), load('/fortschritt-index-' + lang + '.js')]).then(function () {
				draw();
			}).catch(function () {});
		}
	});
})();
