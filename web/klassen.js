(function () {
	'use strict';
	var data = window.MQL_KLASSEN;
	if (!data) { return; }
	var lang = document.documentElement.lang || 'de';
	var text = {
		de: {
			intro: 'Wähle Klasse, Volk und Stufe, oder übernimm deinen importierten Charakter. Oben siehst du, welche Rüstung und Waffen deine Klasse lernen kann. Unten findest du Aufgaben, Taten und Gegenstände für diese Stufe.',
			classLabel: 'Klasse', raceLabel: 'Volk', levelLabel: 'Stufe', mine: 'Mein Charakter',
			mineTitle: 'Übernimmt Klasse, Volk und Stufe aus deinem importierten Spielstand.',
			imported: 'Stufe {level} aus deinem importierten Spielstand. Die Listen unten richten sich nach dieser Stufe.',
			manual: 'Stufe {level} von Hand gewählt. Die Listen unten richten sich nach dieser Stufe.',
			noCharacter: 'Kein Charakter importiert. Die Listen unten gelten für Stufe {level}. Wähle Klasse, Volk und Stufe von Hand oder ',
			importLink: 'importiere deinen Spielstand',
			match: 'Klasse und Volk passen zusammen.', noMatch: 'Diese Kombination gibt es im Spiel nicht.',
			legend: 'Was deine Klasse erst auf einer höheren Stufe lernt, steht blass da.',
			itemsHint: 'Die Gegenstandsstufe zeigt, wie stark ein Gegenstand ist. Die Mindeststufe sagt, ab welcher Stufe du ihn tragen kannst.',
			countQuests: '%s Aufgaben bis Stufe {level}', countDeeds: '%s Taten bis Stufe {level}',
			countItems: '%s Gegenstände für Stufe {level}',
			emptyQuests: 'Zu Stufe {level} passt keine Aufgabe zu dieser Auswahl. Prüfe die Filter oder ändere oben die Stufe.',
			emptyDeeds: 'Zu Stufe {level} passt keine Tat zu dieser Auswahl. Prüfe die Filter oder ändere oben die Stufe.',
			emptyItems: 'Zu Stufe {level} passt kein Gegenstand zu dieser Auswahl. Prüfe die Filter oder ändere oben die Stufe.',
			armour: 'Rüstung', weapons: 'Waffen', quests: 'Aufgaben', deeds: 'Taten', items: 'Gegenstände',
			catalogue: 'Aufgaben, Taten und Gegenstände'
		},
		en: {
			intro: 'Choose a class, race and level, or use your imported character. Above you see which armour and weapons your class can learn. Below you find quests, deeds and items for that level.',
			classLabel: 'Class', raceLabel: 'Race', levelLabel: 'Level', mine: 'My character',
			mineTitle: 'Fills class, race and level from your imported character.',
			imported: 'Level {level} from your imported character. The lists below follow this level.',
			manual: 'Level {level} chosen by hand. The lists below follow this level.',
			noCharacter: 'No character imported. The lists below apply to level {level}. Choose class, race and level by hand, or ',
			importLink: 'import your progress',
			match: 'Class and race match.', noMatch: 'This combination does not exist in the game.',
			legend: 'What your class learns at a higher level is shown faded.',
			itemsHint: 'Item level shows how strong an item is. Minimum level shows when you can wear it.',
			countQuests: '%s quests up to level {level}', countDeeds: '%s deeds up to level {level}',
			countItems: '%s items for level {level}',
			emptyQuests: 'No quest for level {level} matches this selection. Check the filters or change the level above.',
			emptyDeeds: 'No deed for level {level} matches this selection. Check the filters or change the level above.',
			emptyItems: 'No item for level {level} matches this selection. Check the filters or change the level above.',
			armour: 'Armour', weapons: 'Weapons', quests: 'Quests', deeds: 'Deeds', items: 'Items',
			catalogue: 'Quests, deeds and items'
		},
		fr: {
			intro: 'Choisissez une classe, une race et un niveau, ou reprenez votre personnage importé. En haut, vous voyez les armures et armes que votre classe peut apprendre. En bas, les quêtes, prouesses et objets pour ce niveau.',
			classLabel: 'Classe', raceLabel: 'Race', levelLabel: 'Niveau', mine: 'Mon personnage',
			mineTitle: 'Reprend classe, race et niveau de votre personnage importé.',
			imported: 'Niveau {level} d’après votre personnage importé. Les listes ci-dessous suivent ce niveau.',
			manual: 'Niveau {level} choisi à la main. Les listes ci-dessous suivent ce niveau.',
			noCharacter: 'Aucun personnage importé. Les listes ci-dessous correspondent au niveau {level}. Choisissez classe, race et niveau à la main, ou ',
			importLink: 'importez votre progression',
			match: 'La classe et la race correspondent.', noMatch: 'Cette combinaison n’existe pas dans le jeu.',
			legend: 'Ce que votre classe apprend à un niveau supérieur apparaît en pâle.',
			itemsHint: 'Le niveau d’objet indique la puissance d’un objet. Le niveau minimum indique à partir de quand vous pouvez le porter.',
			countQuests: '%s quêtes jusqu’au niveau {level}', countDeeds: '%s prouesses jusqu’au niveau {level}',
			countItems: '%s objets pour le niveau {level}',
			emptyQuests: 'Aucune quête du niveau {level} ne correspond à cette sélection. Vérifiez les filtres ou changez le niveau ci-dessus.',
			emptyDeeds: 'Aucune prouesse du niveau {level} ne correspond à cette sélection. Vérifiez les filtres ou changez le niveau ci-dessus.',
			emptyItems: 'Aucun objet du niveau {level} ne correspond à cette sélection. Vérifiez les filtres ou changez le niveau ci-dessus.',
			armour: 'Armure', weapons: 'Armes', quests: 'Quêtes', deeds: 'Prouesses', items: 'Objets',
			catalogue: 'Quêtes, prouesses et objets'
		}
	}[lang] || {};
	function $(id) { return document.getElementById(id); }
	function fillWert(template, level) { return String(template).replace(/\{level\}/g, String(level)); }
	function versionedAsset(path) {
		var source = Array.prototype.find.call(document.scripts, function (script) {
			return script.src.indexOf('/klassen.js') >= 0;
		});
		var version = source && new URL(source.src).searchParams.get('v');
		return path + (version ? '?v=' + encodeURIComponent(version) : '');
	}
	function options(select, values, selected, kind) {
		select.replaceChildren();
		values.forEach(function (key) {
			var option = document.createElement('option');
			option.value = key;
			option.textContent = kind === 'class'
				? data.classes[key].names[lang] : data.races[key].names[lang];
			option.selected = key === selected;
			select.appendChild(option);
		});
	}
	function activeCharacter() {
		var store = window.MQL_SPEICHER, character = store && store.aktiv();
		if (!character || character.manuellOnly) { return null; }
		var classKey = findKey(data.classes, character.klasse);
		var raceKey = findKey(data.races, character.race);
		var level = Number(character.level);
		if (!classKey || !raceKey || !data.classes[classKey].races.includes(raceKey) || !Number.isInteger(level) || level < 1) { return null; }
		return {klasse:classKey, race:raceKey, level:level};
	}
	function findKey(entries, value) {
		var key = String(value || '').trim().toLowerCase();
		return key && Object.keys(entries).find(function (entry) { return entry.toLowerCase() === key; });
	}
	function paintList(target, entries, enumName, level) {
		target.replaceChildren();
		entries.forEach(function (item) {
			var li = document.createElement('li');
			var enumData = data.enums[enumName];
			li.textContent = (enumData[lang][item.type] || item.type);
			if (item.level > 1) {
				li.textContent += ' · ' + (lang === 'fr' ? 'niv. ' : lang === 'en' ? 'level ' : 'ab Stufe ') + item.level;
			}
			if (item.level > level) { li.className = 'klassen-gesperrt'; }
			target.appendChild(li);
		});
		if (!entries.length) {
			var li = document.createElement('li');
			li.textContent = '—';
			target.appendChild(li);
		}
	}
	/** The client's own class text and its three specializations. */
	function paintGuide(classKey) {
		var root = $('klassen-guide'), guide = window.MQL_KLASSEN_GUIDE || {};
		var entry = (guide.classes || {})[classKey];
		if (!root) { return; }
		if (!entry) { root.hidden = true; return; }
		var labels = guide.labels || {};
		$('klassen-guide-titel').textContent = labels.guide || 'Leitfaden';
		$('klassen-guide-spezis-titel').textContent = labels.specs || 'Spezialisierungen';
		var text = $('klassen-guide-beschreibung');
		text.replaceChildren();
		(entry.description || []).forEach(function (line) {
			var p = document.createElement('p');
			p.textContent = line;
			text.appendChild(p);
		});
		var specs = $('klassen-spezialisierungen');
		specs.replaceChildren();
		(entry.specs || []).forEach(function (spec) {
			var card = document.createElement('article');
			card.className = 'klassen-spez';
			var heading = document.createElement('h5');
			heading.textContent = spec.name || '';
			card.appendChild(heading);
			if (spec.description) {
				var about = document.createElement('p');
				about.textContent = spec.description;
				card.appendChild(about);
			}
			if ((spec.traits || []).length) {
				var list = document.createElement('ul');
				list.className = 'klassen-spez-traits';
				spec.traits.forEach(function (trait) {
					var item = document.createElement('li');
					item.textContent = trait.name || '';
					if (trait.description) { item.title = trait.description; }
					list.appendChild(item);
				});
				card.appendChild(list);
			}
			specs.appendChild(card);
		});
		root.hidden = false;
	}

	function render() {
		var classKey = $('klassen-klasse').value, raceKey = $('klassen-volk').value;
		var level = Math.max(1, Number($('klassen-stufe').value) || 1);
		var cls = data.classes[classKey], race = data.races[raceKey];
		$('klassen-profil-titel').textContent = cls.names[lang];
		var allowed = cls.races.indexOf(raceKey) >= 0;
		$('klassen-kombination').textContent = race.names[lang] + ' · ' +
			(allowed ? text.match : text.noMatch);
		$('klassen-kombination').className = allowed ? 'klassen-erlaubt' : 'klassen-nicht-erlaubt';
		paintList($('klassen-ruestung'), cls.armour, 'ArmourType', level);
		paintList($('klassen-waffen'), cls.weapons, 'WeaponType', level);
		paintGuide(classKey);
		renderCatalogue(classKey, raceKey, level);
		var active = activeCharacter();
		var matches = active && active.klasse === classKey && active.race === raceKey && active.level === level;
		var status = $('klassen-charakter-status');
		status.replaceChildren();
		if (!active) {
			status.appendChild(document.createTextNode(fillWert(text.noCharacter, level)));
			var importLink = document.createElement('a');
			importLink.href = '/' + lang + '/' + ({de:'spielstand',en:'progress',fr:'progression'}[lang]) + '/';
			importLink.textContent = text.importLink;
			status.appendChild(importLink);
			status.appendChild(document.createTextNode('.'));
		} else {
			status.textContent = fillWert(matches ? text.imported : text.manual, level);
		}
		$('klassen-mein-charakter').disabled = !active;
		$('klassen-mein-charakter').title = text.mineTitle;
		var url = new URL(location.href);
		url.searchParams.set('klasse', classKey);
		url.searchParams.set('volk', raceKey);
		url.searchParams.set('stufe', String(level));
		history.replaceState(history.state, '', url.pathname + url.search);
	}
	var tabs = {
		quests: { list: 'klassen-aufgaben', panel: 'liste-aufgaben', segment: { de: 'aufgabe', en: 'quest', fr: 'quete' } },
		deeds: { list: 'klassen-taten', panel: 'liste-taten', segment: { de: 'tat', en: 'deed', fr: 'prouesse' } },
		items: { list: 'klassen-gegenstaende', panel: 'liste-gegenstaende', segment: { de: 'gegenstand', en: 'item', fr: 'objet' } }
	};
	var chosenTab = 'quests';
	var itemDataPromise = null, cataloguePromise = null;
	var profileSignature = '', filterControllers = Object.create(null);
	var filterRoots = {quests:'liste-aufgaben', deeds:'liste-taten', items:'filter-gegenstaende'};
	var tabRoots = {quests:'liste-aufgaben', deeds:'liste-taten'};
	var filterReset = Promise.resolve();
	function removeFilterQuery() {
		var url = new URL(location.href);
		Array.from(url.searchParams.keys()).forEach(function (key) { if (key.indexOf('kf-') === 0) { url.searchParams.delete(key); } });
		history.replaceState(history.state, '', url.pathname + url.search + url.hash);
	}
	function profileChanged(classKey, raceKey, level) {
		var signature = classKey + ':' + raceKey + ':' + level;
		if (signature === profileSignature) { return filterReset; }
		profileSignature = signature;
		removeFilterQuery();
		var previous = Object.keys(filterControllers).map(function (key) { return filterControllers[key]; });
		filterControllers = Object.create(null);
		filterReset = filterReset.then(function () { return Promise.all(previous.map(function (controller) { return controller.destroy(); })); });
		return filterReset;
	}
	function scopedSetup(setup, name, signature) {
		var original = setup.config.urlCodec, prefix = 'kf-' + name + '.';
		setup.config.area = 'klassen-' + name + '-' + signature;
		setup.config.rootUrl = location.origin + location.pathname;
		setup.config.urlCodec = {
			decode: function (url) {
				var inner = new URL(url.href), found = false;
				inner.search = ''; inner.hash = '';
				url.searchParams.forEach(function (value, key) { if (key.indexOf(prefix) === 0) { inner.searchParams.append(key.slice(prefix.length), value); found = true; } });
				var parsed = original.decode(inner); parsed.explicit = found; return parsed;
			},
			encode: function (state, url) {
				var inner = new URL(url.href); inner.search = ''; inner.hash = '';
				original.encode(state, inner);
				Array.from(url.searchParams.keys()).forEach(function (key) { if (key.indexOf(prefix) === 0) { url.searchParams.delete(key); } });
				inner.searchParams.forEach(function (value, key) { url.searchParams.append(prefix + key, value); });
				return url;
			}
		};
		return setup;
	}
	function mountFilter(name, rootId, setup) {
		if (filterControllers[name]) { return; }
		var root = $(rootId), error = root.querySelector('[data-filter-error]');
		error.hidden = true;
		var controller = window.MQL_FILTER_UI.mount(root, setup);
		var clearError = function () { error.hidden = true; };
		root.addEventListener('mql:filterchange', clearError);
		var destroy = controller.destroy;
		controller.destroy = function () {
			root.removeEventListener('mql:filterchange', clearError);
			return destroy.call(controller);
		};
		filterControllers[name] = controller;
		controller.ready.catch(function (reason) {
			console.error(reason);
			error.textContent = lang === 'fr' ? 'La liste n’a pas pu être chargée.' : lang === 'en' ? 'The list could not be loaded.' : 'Die Liste konnte nicht geladen werden.';
			error.hidden = false;
		});
	}
	function filteredTaskRows(kind, classKey, raceKey, level) {
		return (window.MQL_KLASSEN_KATALOG[kind] || []).filter(function (row) {
			return (!row[3] || row[3] === classKey) && (!row[4] || row[4] === raceKey) && (!row[2] || row[2] <= level);
		}).map(function (row) {
			var places = Array.isArray(row[10]) ? row[10] : null;
			var first = places && places.length ? places[0] : null;
			var areaText = first ? [first.zone, first.area].filter(Boolean).join(' › ') : (row[6] || '');
			return {id:row[0],name:row[1],level:row[2] || null,type:'',flags:row[7] || [],
				region:first ? (first.region || '') : (row[5] || ''),area:areaText,
				places:places || undefined,rewards:row[8] || [],points:row[9] || 0};
		});
	}
	function mountTask(kind, classKey, raceKey, level, signature) {
		var name = kind === 'q' ? 'quests' : 'deeds';
		if (filterControllers[name]) { return; }
		var rows = filteredTaskRows(kind === 'q' ? 'quests' : 'deeds', classKey, raceKey, level);
		if (reiter) { reiter.zahl(name, rows.length); }
		var setup = window.MQL_TASK_FILTER_SETUP(rows, kind, {
			level: false,
			defaultSort: 'levelDesc',
			descendingSort: true,
			countLabel: fillWert(kind === 'q' ? text.countQuests : text.countDeeds, level),
			emptyLabel: fillWert(kind === 'q' ? text.emptyQuests : text.emptyDeeds, level)
		});
		mountFilter(name, filterRoots[name], scopedSetup(setup, name, signature));
	}
	function ensureCatalogue() {
		if (window.MQL_KLASSEN_KATALOG) { return Promise.resolve(); }
		if (!cataloguePromise) {
			cataloguePromise = new Promise(function (resolve, reject) {
				var script = document.createElement('script'); script.src = versionedAsset('/klassen-katalog-' + lang + '.js');
				script.onload = resolve; script.onerror = reject; document.head.appendChild(script);
			});
		}
		return cataloguePromise;
	}
	function ensureItems() {
		if (window.MQL_GEGENSTAENDE) { return Promise.resolve(); }
		if (!itemDataPromise) {
			itemDataPromise = new Promise(function (resolve, reject) {
				var script = document.createElement('script'); script.src = versionedAsset('/gegenstaende-' + lang + '.js');
				script.onload = resolve; script.onerror = reject; document.head.appendChild(script);
			});
		}
		return itemDataPromise;
	}
	function renderCatalogue(classKey, raceKey, level) {
		var ready = profileChanged(classKey, raceKey, level);
		if (chosenTab === 'items') {
			var itemSignature = classKey + ':' + raceKey + ':' + level;
			ready.then(function () { return ensureItems(); }).then(function () {
				if (profileSignature === itemSignature && chosenTab === 'items') {
					renderItems(classKey, raceKey, level, itemSignature);
				}
			}).catch(function (error) { console.error(error); });
			// The task tab badges must follow the level even while the item tab
			// is open; their data is already loaded from the first visit.
			ready.then(function () { return ensureCatalogue(); }).then(function () {
				if (profileSignature !== itemSignature || !reiter) { return; }
				reiter.zahl('quests', filteredTaskRows('quests', classKey, raceKey, level).length);
				reiter.zahl('deeds', filteredTaskRows('deeds', classKey, raceKey, level).length);
			}).catch(function (error) { console.error(error); });
			return;
		}
		ready.then(function () { return ensureCatalogue(); }).then(function () {
			if (profileSignature !== classKey + ':' + raceKey + ':' + level) { return; }
			/* Both task tabs get their number up front; only the chosen one mounts
			 * a filter. The item tab follows when its data is loaded. */
			if (reiter) {
				reiter.zahl('quests', filteredTaskRows('quests', classKey, raceKey, level).length);
				reiter.zahl('deeds', filteredTaskRows('deeds', classKey, raceKey, level).length);
			}
			if (chosenTab === 'items') { return; }
			mountTask(chosenTab === 'deeds' ? 'd' : 'q', classKey, raceKey, level, profileSignature.replace(/[^a-zA-Z0-9_-]/g, '-'));
			/* The item tab's number needs its catalogue. Load it once the page is
			 * idle, but never on a metered or slow connection. */
			var spaeter = window.requestIdleCallback || function (fn) { return setTimeout(fn, 1500); };
			var merk = classKey + ':' + raceKey + ':' + level;
			spaeter(function () {
				var netz = navigator.connection || {};
				if (netz.saveData || /(^|-)2g$/.test(netz.effectiveType || '')) { return; }
				ensureItems().then(function () {
					if (profileSignature !== merk || !reiter) { return; }
					reiter.zahl('items', itemRowsFor(classKey, raceKey, level).rows.length);
				}).catch(function () {});
			});
		}).catch(function (error) {
			console.error(error);
			var root = $(tabRoots[chosenTab]), message = root.querySelector('[data-filter-error]');
			message.textContent = lang === 'fr' ? 'La liste n’a pas pu être chargée.' : lang === 'en' ? 'The list could not be loaded.' : 'Die Liste konnte nicht geladen werden.';
			message.hidden = false;
		});
	}
	function itemRowsFor(classKey, raceKey, level) {
		var equipment = window.MQL_GEGENSTAENDE, cls = data.classes[classKey], playerClasses = Object.keys(data.classes);
		var armour = {}, weapons = {};
		cls.armour.forEach(function (x) { armour[x.type] = x.level; }); cls.weapons.forEach(function (x) { weapons[x.type] = x.level; });
		var classToolKeys = new Set(equipment.classToolKeys || []);
		function requirements(row) { return (row[10] || '').split(';').filter(function (key) { return playerClasses.indexOf(key) >= 0; }); }
		function eligible(row) { var req = requirements(row); return (!req.length || req.indexOf(classKey) >= 0) && (!row[11] || row[11] === raceKey); }
		var classItems = equipment.e.filter(function (row) { var req = requirements(row), itemClass = equipment.klasseKey[row[8]]; return equipment.katKey[row[3]] === 'ITEM' && classToolKeys.has(itemClass) && req.length && eligible(row) && row[14] <= level; });
		var gear = equipment.e.filter(function (row) {
				// Items with a further requirement stay in the list: they are not
				// excluded (the character may fulfil it), only marked with the
				// warning sign so nobody takes the green at face value.
				var category = equipment.katKey[row[3]]; if (!eligible(row)) { return false; }
				if (category === 'ARMOUR') { return Object.prototype.hasOwnProperty.call(armour, row[12]) && armour[row[12]] <= level && row[14] <= level; }
				if (category === 'WEAPON' || category === 'LEGENDARY_WEAPON') { return Object.prototype.hasOwnProperty.call(weapons, row[13]) && weapons[row[13]] <= level && row[14] <= level; }
				return false;
			});
		return { rows: classItems.concat(gear), requirements: requirements };
	}
	function renderItems(classKey, raceKey, level, expectedSignature) {
		if (profileSignature !== expectedSignature || chosenTab !== 'items') { return; }
		var equipment = window.MQL_GEGENSTAENDE;
		var gebaut = itemRowsFor(classKey, raceKey, level), rows = gebaut.rows, requirements = gebaut.requirements;
		if (reiter) { reiter.zahl('items', rows.length); }
		var signature = profileSignature.replace(/[^a-zA-Z0-9_-]/g, '-');
		if (filterControllers.items) { return; }
		var setup = window.MQL_ITEM_FILTER_SETUP(equipment, {
			area: 'klassen-items',
			ids: rows.map(function (row) { return row[0]; }),
			levelGroups: false,
			// Colour by the class, race and level chosen above, not by the import.
			eignung: function () { return {stufe: Number(level), klasse: classKey, volk: raceKey}; },
			defaultSort: 'itemLevelDesc',
			descendingSort: true,
			countLabel: fillWert(text.countItems, level),
			emptyLabel: fillWert(text.emptyItems, level)
		});
		var renderResults = setup.adapter.renderResults;
		setup.adapter.renderResults = function (result, target) {
			var before = new Map(result.payload.map(function (row) { return [row[0], row]; }));
			renderResults(result, target);
			target.querySelectorAll('a.mql-row-hit, a.gs-zeile').forEach(function (link) {
				var row = before.get(link.href.split('/').filter(Boolean).pop()); if (!row) { return; }
				var others = requirements(row).filter(function (key) { return key !== classKey; }).map(function (key) { return data.classes[key].names[lang]; });
				if (others.length) { var meta = link.querySelector('.mql-row-meta, .gs-meta'); if (meta) { meta.textContent += ' · ' + others.join(', '); } }
			});
		};
		mountFilter('items', filterRoots.items, scopedSetup(setup, 'i-items', signature));
	}
	var tx = {
		'klassen-titel': { text: { de: 'Klassen & Völker', en: 'Classes & races', fr: 'Classes et races' }[lang] },
		'klassen-intro': { text: text.intro },
		'label-klasse': { text: text.classLabel }, 'label-volk': { text: text.raceLabel },
		'label-stufe': { text: text.levelLabel }, 'label-ruestung': { text: text.armour },
		'label-waffen': { text: text.weapons },
		'klassen-legende': { text: text.legend },
		'klassen-item-hinweis': { text: text.itemsHint },
		'klassen-mein-charakter': { text: text.mine }
	};
	Object.keys(tx).forEach(function (id) { $(id).textContent = tx[id].text; });
	document.querySelector('.klassen-katalog').setAttribute('aria-label', text.catalogue);
	var classKeys = Object.keys(data.classes).sort(function (a, b) {
		return MQL_SORT.compare(data.classes[a].names[lang], data.classes[b].names[lang]);
	});
	var params = new URLSearchParams(location.search), active = activeCharacter();
	var classKey = params.get('klasse') || (active && active.klasse) || 'Hunter';
	if (!data.classes[classKey]) { classKey = classKeys[0]; }
	var raceKey = params.get('volk') || (active && active.race) ||
		(data.classes[classKey].races.indexOf('hobbit') >= 0 ? 'hobbit' : data.classes[classKey].races[0]);
	if (!data.classes[classKey].races.includes(raceKey)) { raceKey = data.classes[classKey].races[0]; }
	options($('klassen-klasse'), classKeys, classKey, 'class');
	function raceOptions(selected) {
		var keys = data.classes[$('klassen-klasse').value].races.slice().sort(function (a, b) {
			return MQL_SORT.compare(data.races[a].names[lang], data.races[b].names[lang]);
		});
		options($('klassen-volk'), keys, selected, 'race');
	}
	raceOptions(raceKey);
	$('klassen-stufe').value = params.get('stufe') || (active && active.level) || 1;
	$('klassen-klasse').addEventListener('change', function () {
		raceOptions(data.classes[this.value].races[0]); render();
	});
	$('klassen-volk').addEventListener('change', render);
	$('klassen-stufe').addEventListener('input', render);
	var tabHost = document.querySelector('.klassen-katalog .llb-reiter');
	var reiter = null;
	if (tabHost && window.MQL_REITER) {
		reiter = window.MQL_REITER.mount(tabHost, {
			aktiv: 'quests',
			onShow: function (kind) { chosenTab = kind; render(); }
		});
	} else {
		render();
	}
	$('klassen-mein-charakter').addEventListener('click', function () {
		var character = activeCharacter();
		if (character) {
			$('klassen-klasse').value = character.klasse;
			raceOptions(character.race);
			$('klassen-stufe').value = character.level;
			render();
		} else {
			$('klassen-charakter-status').textContent = text.noCharacter;
		}
	});
}());
