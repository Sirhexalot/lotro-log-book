/* Shared light/dark mode control for PHP and legacy static pages. */
(function () {
	'use strict';
	var root = document.documentElement;
	var current = root.getAttribute('data-theme') === 'light' ? 'light' : 'dark';
	var labels = {
		de: { light: 'Hell', dark: 'Dunkel', label: 'Darstellung wechseln' },
		en: { light: 'Light', dark: 'Dark', label: 'Change appearance' },
		fr: { light: 'Clair', dark: 'Sombre', label: 'Changer l’apparence' }
	};

	function updateButton() {
		var lang = (root.lang || 'de').slice(0, 2);
		var words = labels[lang] || labels.en;
		button.textContent = current === 'light' ? '☀ ' + words.light : '☾ ' + words.dark;
		button.setAttribute('aria-pressed', String(current === 'light'));
		button.setAttribute('aria-label', words.label + ': ' + words[current]);
	}

	function apply(theme) {
		current = theme === 'light' ? 'light' : 'dark';
		root.setAttribute('data-theme', current);
		root.style.colorScheme = current;
		try { window.localStorage.setItem('mql.theme', current); } catch (_) {}
		updateButton();
	}

	var header = document.querySelector('.kopf .menue') ||
		document.querySelector('.kopf-innen') || document.querySelector('.kopf');
	if (!header) { return; }
	var button = document.createElement('button');
	button.type = 'button';
	button.className = 'theme-toggle';
	button.addEventListener('click', function () { apply(current === 'dark' ? 'light' : 'dark'); });
	header.appendChild(button);
	apply(current);
	new MutationObserver(updateButton).observe(root, { attributes: true, attributeFilter: ['lang'] });
})();
