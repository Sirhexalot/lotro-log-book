/* Personal progress dashboard. All character data stays in this browser. */
(function () {
	'use strict';
	var store = window.MQL_SPEICHER;
	var lang = document.documentElement.lang || 'de';
	var start = document.querySelector('[data-start-persoenlich]');
	var dashboard = document.querySelector('[data-fortschritt-dashboard]');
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
			craftingIncomplete: 'Für Rezeptvorschläge brauchst du einen vollständigen Rezeptimport.' },
		en: { title: 'Welcome back, ', intro: 'Your journey through Middle-earth', quests: 'Quests', deeds: 'Deeds',
			landmarks: 'Landmarks', craft: 'Crafting', open: 'Open progress dashboard', full: 'See all progress',
			proven: 'discoveries confirmed',
			import: 'Import progress', tier: 'crafting tiers mastered', earned: 'completed', bands: 'By level range',
			regions: 'By region', noData: 'Your import does not contain data for this section yet.', level: 'Tier',
			next: 'Continue in the epic story', close: 'Almost there', closeDeeds: 'Deeds close to completion',
			closeRep: 'Reputation close to the next tier', missing: 'Recipes not yet learned',
			pointsLeft: 'reputation points to', progress: 'objectives completed', classProfile: 'For your class and race',
			advice: 'Suggestions for you', adviceOpen: 'Next steps and progress close to completion',
			craftingIncomplete: 'A complete recipe import is needed for recipe suggestions.' },
		fr: { title: 'Bon retour, ', intro: 'Votre voyage en Terre du Milieu', quests: 'Quêtes', deeds: 'Prouesses',
			landmarks: 'Sites remarquables', craft: 'Artisanat', open: 'Ouvrir le tableau de progression', full: 'Voir toute la progression',
			proven: 'découvertes attestées',
			import: 'Importer la progression', tier: 'paliers d’artisanat maîtrisés', earned: 'terminés', bands: 'Par tranche de niveau',
			regions: 'Par région', noData: 'Votre import ne contient pas encore de données pour cette section.', level: 'Palier',
			next: 'Continuer l’histoire épique', close: 'Presque terminé', closeDeeds: 'Prouesses presque terminées',
			closeRep: 'Réputation proche du prochain rang', missing: 'Recettes pas encore apprises',
			pointsLeft: 'points de réputation avant', progress: 'objectifs terminés', classProfile: 'Pour votre classe et votre race',
			advice: 'Suggestions pour vous', adviceOpen: 'Prochaines étapes et progrès presque terminés',
			craftingIncomplete: 'Un import complet des recettes est nécessaire pour les suggestions.' }
	};
	var text = labels[lang] || labels.en;
	var recommendationPromise = null;
	function active() { return store && store.aktiv ? store.aktiv() : null; }
	function esc(s) { return String(s || '').replace(/[&<>"']/g, function (c) {
		return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
	}); }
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
	function countKind(rows, ids) {
		var done = new Set(ids || []), total = 0, grouped = {};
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
			if (done.has(id)) { grouped[place][range].done++; }
		});
		var finished = 0;
		done.forEach(function (id) {
			if (known.has(id)) { finished++; }
		});
		return { total: total, done: finished, grouped: grouped };
	}
	function professionCount(entry) {
		var result = [];
		Object.keys(entry.handwerk || {}).forEach(function (key) {
			var tiers = entry.handwerk[key] || [], mastered = tiers.filter(function (tier) { return tier[4] === 1; }).length;
			var reached = tiers.length ? tiers[tiers.length - 1][0] : 0;
			var profession = window.MQL_REFERENZ && window.MQL_REFERENZ.berufe && window.MQL_REFERENZ.berufe[key];
			result.push({ key: profession && profession.n && profession.n[lang] || key, reached: reached, mastered: mastered });
		});
		return result;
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
	function updateLandmarkCount(entry) {
		if (!window.MQL_LANDMARKEN_FORTSCHRITT) { return; }
		var count = landmarkCount(entry);
		var startValue = start && start.querySelector('[data-start-landmarks]');
		if (startValue) { startValue.textContent = count.toLocaleString(lang); }
		var tile = dashboard && dashboard.querySelector('[data-landmark-tile]');
		if (tile) {
			tile.querySelector('strong').textContent = count.toLocaleString(lang);
			tile.querySelector('small').textContent = text.proven;
		}
	}
	function card(title, count, link, suffix) {
		return '<a class="fortschritt-kachel llb-flaeche" href="' + link + '"><span>' + esc(title) + '</span><strong>' +
			(count == null ? '›' : Number(count).toLocaleString(lang)) + '</strong><small>' + esc(suffix || '') + '</small></a>';
	}
	function render() {
		var entry = active();
		document.documentElement.classList.toggle('hat-spielstand', !!entry);
		if (!entry) {
			if (start) { start.hidden = true; }
			if (dashboard) { dashboard.hidden = true; }
			var standard = document.querySelector('[data-start-standard]');
			if (standard) { standard.hidden = false; }
			return;
		}
		var standardHero = document.querySelector('[data-start-standard]');
		if (standardHero) { standardHero.hidden = true; }
		if (start) {
			start.hidden = false;
			start.querySelector('[data-persoenlich-name]').textContent = text.title + entry.name;
			start.querySelector('[data-persoenlich-intro]').textContent = text.intro;
			start.querySelector('[data-persoenlich-link]').textContent = text.open;
			var questCount = start.querySelector('[data-start-quests]');
			var deedCount = start.querySelector('[data-start-deeds]');
			var craftCount = start.querySelector('[data-start-craft]');
			if (questCount) { questCount.textContent = (entry.quests || []).length.toLocaleString(lang); }
			if (deedCount) { deedCount.textContent = (entry.deeds || []).length.toLocaleString(lang); }
			if (craftCount) { craftCount.textContent = professionCount(entry).length.toLocaleString(lang); }
		}
		if (!dashboard) { return; }
		dashboard.hidden = false;
		var quests = entry.importMeta && entry.importMeta.quests === false ? null : (entry.quests || []).length;
		var deeds = entry.importMeta && entry.importMeta.deeds === false ? null : (entry.deeds || []).length;
		var professions = professionCount(entry);
		var mastered = professions.reduce(function (sum, p) { return sum + p.mastered; }, 0);
		dashboard.querySelector('[data-dashboard-inhalt]').innerHTML =
			'<p class="fortschritt-willkommen">' + esc(entry.name) + (entry.level ? ' · ' + esc(entry.level) : '') +
			(entry.server ? ' · ' + esc(entry.server) : '') + '</p><div class="fortschritt-kacheln">' +
			card(text.quests, quests, '/' + lang + '/karte/', text.earned) +
			card(text.deeds, deeds, '/' + lang + '/karte/' + (lang === 'de' ? 'taten' : lang === 'en' ? 'deeds' : 'prouesses') + '/', text.earned) +
			'<a class="fortschritt-kachel llb-flaeche" data-landmark-tile href="/' + lang + '/' +
			(lang === 'de' ? 'landmarke' : lang === 'en' ? 'landmark' : 'site') + '/"><span>' + esc(text.landmarks) +
			'</span><strong>›</strong><small>' + esc(text.proven) + '</small></a>' +
			card(text.craft, professions.length, '/' + lang + '/' + (lang === 'de' ? 'handwerk' : lang === 'en' ? 'crafting' : 'artisanat') + '/rezepte/', mastered + ' ' + text.tier) +
			'</div><p><a class="llb-knopf" data-art="haupt" href="/' + lang + '/' + (lang === 'de' ? 'karte' : lang === 'en' ? 'map' : 'carte') + '/">' +
			esc(text.full) + '</a></p>';
			if (window.MQL_DASHBOARD_INDEX) { renderGroups(entry); }
		updateLandmarkCount(entry);
	}
	function renderGroups(entry) {
		var data = window.MQL_DASHBOARD_INDEX, host = dashboard.querySelector('[data-dashboard-gruppen]');
		if (!host || !data) { return; }
		var blocks = [];
		[['quests', 'quests'], ['deeds', 'deeds']].forEach(function (pair) {
			if (entry.importMeta && entry.importMeta[pair[0]] !== true
				&& !(entry[pair[0]] || []).length) {
				blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text[pair[1]]) +
					'</h3><p>' + esc(text.noData) + '</p></section>');
				return;
			}
			var imported = entry[pair[0]] || [], result = countKind(data[pair[0]], imported);
			blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text[pair[1]]) + ' · ' +
				result.done.toLocaleString(lang) + ' ' + esc(text.earned) + '</h3><details><summary>' + esc(text.regions) +
				'</summary><div class="fortschritt-regionen">' + Object.keys(result.grouped).sort().map(function (region) {
					var bands = result.grouped[region];
					return '<article class="llb-flaeche"><h4>' + esc(region) + '</h4>' + Object.keys(bands).sort(function (a,b) {
						return parseInt(a, 10) - parseInt(b, 10);
					}).map(function (level) { return '<p>' + esc(level) + ': ' + bands[level].done + ' / ' + bands[level].all + '</p>'; }).join('') + '</article>';
				}).join('') + '</div></details><details><summary>' + esc(text.bands) + '</summary>' +
				'<div class="fortschritt-regionen">' + bandRows(data[pair[0]], imported) + '</div></details></section>');
		});
		var craft = professionCount(entry);
		if (craft.length) {
			blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text.craft) + '</h3><ul>' +
				craft.map(function (p) { return '<li>' + esc(p.key) + ' · ' + esc(text.level) + ' ' + p.reached + ' · ' + p.mastered + ' ' + esc(text.tier) + '</li>'; }).join('') +
				'</ul></section>');
		}
		blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text.advice) +
			'</h3><details data-dashboard-empfehlungen><summary>' + esc(text.adviceOpen) +
			'</summary><div data-dashboard-empfehlungen-inhalt></div></details></section>');
		host.innerHTML = blocks.join('');
		var details = host.querySelector('[data-dashboard-empfehlungen]');
		if (details && !details.dataset.bound) {
			details.dataset.bound = '1';
			details.addEventListener('toggle', function () {
				if (!details.open) { return; }
				if (!recommendationPromise) {
					var dataPromise = window.MQL_DASHBOARD_EMPFEHLUNGEN
						? Promise.resolve() : load('/fortschritt-empfehlungen-' + lang + '.js');
					recommendationPromise = Promise.all([dataPromise,
						window.MQL_EPIK_DATEN ? Promise.resolve() : load('/epik-' + lang + '.js')]);
				}
				recommendationPromise.then(function () {
					var target = details.querySelector('[data-dashboard-empfehlungen-inhalt]');
					if (target) {
						target.innerHTML = renderRecommendations(
							active(), window.MQL_DASHBOARD_EMPFEHLUNGEN || {});
					}
				}).catch(function () {});
			});
		}
	}
	function bandRows(rows, ids) {
		var result = countKind(rows, ids), merged = {};
		Object.keys(result.grouped).forEach(function (region) {
			Object.keys(result.grouped[region]).forEach(function (level) {
				merged[level] = merged[level] || { all: 0, done: 0 };
				merged[level].all += result.grouped[region][level].all;
				merged[level].done += result.grouped[region][level].done;
			});
		});
		return Object.keys(merged).sort(function (a,b) { return parseInt(a, 10) - parseInt(b, 10); })
			.map(function (level) { return '<article class="llb-flaeche"><h4>' + esc(level) + '</h4><p>' + merged[level].done + ' / ' + merged[level].all + '</p></article>'; }).join('');
	}
	function epicSuggestion(entry) {
		var epic = window.MQL_EPIK_DATEN;
		if (!entry.importMeta || entry.importMeta.quests !== true ||
			!epic || !epic.gruppen || !epic.quests) { return ''; }
		var done = new Set(entry.quests || []);
		for (var g = 0; g < epic.gruppen.length; g++) {
			var group = epic.gruppen[g];
			for (var b = 0; b < (group.buecher || []).length; b++) {
				var book = group.buecher[b];
				for (var q = 0; q < book.ids.length; q++) {
					var quest = epic.quests[book.ids[q]];
					if (quest && !quest.pr && !done.has(quest.i)) {
						return '<li><a href="/' + lang + '/' +
							(lang === 'de' ? 'aufgabe' : lang === 'en' ? 'quest' : 'quete') + '/' +
							esc(quest.i) + '/">' + esc(quest.n) + '</a> <span class="schwach">· ' +
							esc(group.name) + ' · ' + esc(book.name) + '</span></li>';
					}
				}
			}
		}
		return '';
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
		return rows.slice(0, 5).map(function (row) {
			return '<li><a href="/' + lang + '/' + (lang === 'de' ? 'tat' : lang === 'en' ? 'deed' : 'prouesse') +
				'/' + esc(row.id) + '/">' + esc(row.name) + '</a> · ' + row.done + '/' + row.total +
				' ' + esc(text.progress) + '</li>';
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
				rank: rank[lang] || rank.en || '', left: to - earned, share: share });
		});
		points.sort(function (a, b) { return b.share - a.share || a.left - b.left; });
		return points.slice(0, 3).map(function (row) {
			return '<li><a href="/' + lang + '/' + (lang === 'de' ? 'fraktion' : lang === 'en' ? 'faction' : 'faction') +
				'/' + esc(row.id) + '/">' + esc(row.name) + '</a> · ' + row.left.toLocaleString(lang) + ' ' +
				esc(text.pointsLeft) + ' ' + esc(row.rank) + '</li>';
		});
	}
	function recipeSuggestions(entry, data) {
		if (!entry.importMeta || entry.importMeta.recipes !== true) { return null; }
		var known = new Set(entry.rezepte || []), out = [];
		Object.keys(entry.handwerk || {}).forEach(function (profession) {
			var tiers = entry.handwerk[profession] || [], reached = tiers.length ? Number(tiers[tiers.length - 1][0]) : -1;
			(data.recipes || []).forEach(function (recipe) {
				if (recipe[2] === profession && Number(recipe[3]) <= reached && !known.has(recipe[0])) {
					out.push({ id: recipe[0], name: recipe[1], tier: Number(recipe[3]) });
				}
			});
		});
		out.sort(function (a, b) { return b.tier - a.tier || a.name.localeCompare(b.name, lang); });
		return out.slice(0, 3).map(function (recipe) {
			return '<li><a href="/' + lang + '/rezept/' + esc(recipe.id) + '/">' + esc(recipe.name) + '</a></li>';
		});
	}
	function profileLink(entry) {
		if (!entry.klasse || !entry.race || !Number(entry.level)) { return ''; }
		var query = '?klasse=' + encodeURIComponent(entry.klasse) + '&volk=' +
			encodeURIComponent(entry.race) +
			'&stufe=' + encodeURIComponent(entry.level);
		return '<li><a href="/' + lang + '/' + (lang === 'de' ? 'klassen' : 'classes') + '/' +
			query + '">' + esc(text.classProfile) + '</a></li>';
	}
	function renderRecommendations(entry, data) {
		var blocks = [], epic = epicSuggestion(entry), deeds = nearDeeds(entry, data);
		var reputation = nearReputation(entry, data), recipes = recipeSuggestions(entry, data);
		if (epic) { blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text.next) + '</h3><ul>' + epic + '</ul></section>'); }
		if (deeds.length) { blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text.closeDeeds) + '</h3><ul>' + deeds.join('') + '</ul></section>'); }
		if (reputation.length) { blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text.closeRep) + '</h3><ul>' + reputation.join('') + '</ul></section>'); }
		if (recipes && recipes.length) { blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text.missing) + '</h3><ul>' + recipes.join('') + '</ul></section>'); }
		var profile = profileLink(entry);
		if (profile) { blocks.push('<section class="fortschritt-gruppe"><h3>' + esc(text.classProfile) + '</h3><ul>' + profile + '</ul></section>'); }
		return blocks.join('');
	}
	document.addEventListener('DOMContentLoaded', function () {
		render();
		window.addEventListener('storage', render);
		window.addEventListener('mql:charakter-gewechselt', render);
		if (active() && (start || dashboard)) {
			load('/landmarken-karte/index-' + lang + '.js').then(function () { updateLandmarkCount(active()); }).catch(function () {});
		}
		if (dashboard && active()) {
			Promise.all([load('/referenz.js'), load('/fortschritt-index-' + lang + '.js')]).then(function () {
				renderGroups(active());
			}).catch(function () {});
		}
	});
})();
