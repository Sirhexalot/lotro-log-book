/* Crafting page: the ten professions with the client's own text.
 *
 * The data comes from web/berufe-guide-<lang>.js (tools/build_berufe_guides.py);
 * without it the section stays hidden instead of showing empty cards.
 */
(function () {
	'use strict';

	var guide = window.MQL_BERUFE_GUIDE;
	if (!guide || !guide.professions) { return; }
	var root = document.getElementById('beruf-guide');
	var cards = document.getElementById('beruf-guide-karten');
	if (!root || !cards) { return; }
	var lang = (location.pathname.split('/')[1] || 'de');
	if (!{ de: 1, en: 1, fr: 1 }[lang]) { lang = 'de'; }
	var segment = { de: 'handwerk/rezepte', en: 'crafting/recipes', fr: 'artisanat/recettes' }[lang] || 'handwerk/rezepte';
	var titles = { de: 'Die Berufe', en: 'The professions', fr: 'Les métiers' };
	var recipeWord = { de: 'Rezepte', en: 'recipes', fr: 'recettes' };
	var moreWord = { de: 'Rezepte ansehen', en: 'See recipes', fr: 'Voir les recettes' };

	document.getElementById('beruf-guide-titel').textContent = titles[lang] || titles.de;
	Object.keys(guide.professions).sort(function (a, b) {
		return (guide.professions[a].name || a).localeCompare(guide.professions[b].name || b, lang);
	}).forEach(function (key) {
		var profession = guide.professions[key];
		var card = document.createElement('article');
		card.className = 'beruf-karte';
		var heading = document.createElement('h4');
		heading.textContent = profession.name || key;
		card.appendChild(heading);
		if (profession.description) {
			var text = document.createElement('p');
			text.textContent = profession.description;
			card.appendChild(text);
		}
		var meta = document.createElement('p');
		meta.className = 'beruf-karte-meta';
		meta.textContent = (profession.recipes || 0) + ' ' + (recipeWord[lang] || recipeWord.de);
		card.appendChild(meta);
		var link = document.createElement('a');
		link.href = '/' + lang + '/' + segment + '/?beruf=' + encodeURIComponent(key);
		link.textContent = moreWord[lang] || moreWord.de;
		card.appendChild(link);
		cards.appendChild(card);
	});
	root.hidden = false;
})();
