'use strict';
/* Chat trial on top of the Deep Chat component.
 *
 * Deep Chat owns the message list, markdown and input. This file only connects
 * it to api.php: it maps the component's messages to our request shape, asks
 * the backend and hands the answer back. No visitor data is stored here. */
(function () {
	var sprache = document.body.dataset.sprache || 'de';
	var texte = {};
	try {
		texte = JSON.parse(document.getElementById('texte').textContent);
	} catch (fehler) {
		texte = {};
	}
	var chat = document.getElementById('chat');
	var meta = document.getElementById('meta');
	var neu = document.getElementById('neu');

	function zeigeMeta(daten) {
		var teile = [];
		if (Array.isArray(daten.werkzeuge) && daten.werkzeuge.length) {
			var namen = {search_catalog: 'Suche', get_entry: 'Eintrag', plan_travel: 'Reise'};
			teile.push((texte.genutzt || '') + ': '
				+ daten.werkzeuge.map(function (name) { return namen[name] || name; }).join(' · '));
		}
		if (daten.kosten && typeof daten.kosten.cent === 'number') {
			teile.push((texte.kosten || '') + ': ' + daten.kosten.cent.toFixed(3) + ' Cent · '
				+ daten.kosten.ein + ' / ' + daten.kosten.aus + ' Token');
		}
		meta.textContent = teile.join(' · ');
		meta.hidden = teile.length === 0;
	}

	function verlaufAus(body) {
		var liste = body && Array.isArray(body.messages) ? body.messages : [];
		return liste.map(function (beitrag) {
			return {
				role: beitrag.role === 'ai' ? 'assistant' : 'user',
				content: typeof beitrag.text === 'string' ? beitrag.text : ''
			};
		}).filter(function (beitrag) {
			return beitrag.content.trim() !== '';
		});
	}

	async function frage(body, signals) {
		try {
			var antwort = await fetch('api.php', {
				method: 'POST',
				headers: {'Content-Type': 'application/json'},
				body: JSON.stringify({verlauf: verlaufAus(body), sprache: sprache}),
				credentials: 'same-origin'
			});
			var daten = await antwort.json().catch(function () { return null; });
			if (!antwort.ok || !daten || !daten.antwort) {
				throw new Error((daten && daten.fehler) || ('HTTP ' + antwort.status));
			}
			zeigeMeta(daten);
			signals.onResponse({text: daten.antwort});
		} catch (fehler) {
			signals.onResponse({error: (texte.fehler || 'Fehler') + ' ' + fehler.message});
		}
	}

	function gestalten() {
		/* Deep Chat lives in a shadow tree; CSS variables do not survive its
		 * inline styles, so the theme tokens are resolved once. */
		var stil = getComputedStyle(document.documentElement);
		function farbe(name) { return stilst('--' + name); }
		function stilst(name) { return stil.getPropertyValue(name).trim(); }
		var grund = farbe('grund'), rand = farbe('rand'), text = farbe('text');
		var schwach = farbe('schwach'), gold = farbe('gold');
		chat.chatStyle = {background: grund, border: '1px solid ' + rand,
			borderRadius: '5px'};
		chat.textInput = {
			characterLimit: 2000,
			placeholder: {text: texte.platzhalter || ''},
			styles: {
				container: {backgroundColor: text + '0d', border: '1px solid ' + rand,
					color: text, borderRadius: '5px'},
				text: {color: text}
			}
		};
		/* Deep Chat draws its messages in a shadow tree where style objects are
		 * read only at render time; one stylesheet keeps the theme stable. */
		chat.auxiliaryStyle = [
			':host, #text-input, .message-bubble { font-family: ' + farbe('schrift') + '; }',
			'.message-bubble.ai-message { background-color: ' + text + '12 !important; color: ' + text + ' !important; }',
			'.message-bubble.user-message { background-color: ' + gold + '2e !important; color: ' + text + ' !important; }',
			'.message-bubble * { color: inherit; }',
			'.name { color: ' + schwach + ' !important; }'
		].join('\n');
		if (typeof chat.setPlaceholderText === 'function') {
			chat.setPlaceholderText(texte.platzhalter || '');
		}
	}

	var gestaltet = false;

	customElements.whenDefined('deep-chat').then(function () {
		chat.names = {user: {text: texte.du || 'Du'}, ai: {text: 'Log Book'}};
		chat.avatars = false;
		chat.introMessage = {text: texte.intro || ''};
		chat.requestBodyLimits = {maxMessages: 0};
		chat.connect = {handler: frage};
		chat.onComponentRender = function () { gestalten(); };
		/* The component may already have rendered before this module ran; its
		 * style properties are read at render time, so re-apply afterwards. */
		requestAnimationFrame(function () { gestalten(); });
		setTimeout(gestalten, 150);
		/* The message service initialises after the first paint and redraws the
		 * intro with its defaults; one late pass keeps the theme. */
		setTimeout(gestalten, 800);

		Array.prototype.forEach.call(document.querySelectorAll('[data-frage]'), function (knopf) {
			knopf.addEventListener('click', function () {
				chat.submitUserMessage({text: knopf.dataset.frage});
			});
		});
		neu.addEventListener('click', function () {
			chat.clearMessages();
			meta.hidden = true;
			chat.focusInput();
		});
		chat.focusInput();
	}).catch(function () {
		meta.textContent = 'Die Chat-Komponente konnte nicht geladen werden.';
		meta.hidden = false;
	});
})();
