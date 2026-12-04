'use strict';
/* Catalogue chat on top of Deep Chat. Only runs on the chat page; asks
 * /<lang>/chat/api/ with the session cookie and hands the answer back. */
(function () {
	var body = document.body;
	if (body.dataset.chat !== '1') { return; }
	var sprache = body.dataset.sprache || 'de';
	var api = body.dataset.api || ('/' + sprache + '/chat/api/');
	var texte = {};
	try {
		texte = JSON.parse(document.getElementById('texte').textContent);
	} catch (fehler) { texte = {}; }

	var chat = document.getElementById('chat');
	var meta = document.getElementById('meta');
	var quote = document.getElementById('quote');
	var standOpt = document.getElementById('spielstand-opt');
	var standBox = document.getElementById('spielstand');
	var standName = document.getElementById('spielstand-name');

	function spielstand() {
		var speicher = window.MQL_SPEICHER;
		if (!speicher || typeof speicher.aktiv !== 'function') { return null; }
		var c = speicher.aktiv();
		if (!c) { return null; }
		var berufe = Object.keys(c.handwerk || {}).map(function (key) {
			var rows = Array.isArray(c.handwerk[key]) ? c.handwerk[key] : [];
			var max = 0, meister = 0;
			rows.forEach(function (zeile) {
				if (!Array.isArray(zeile)) { return; }
				var stufe = Number(zeile[0]);
				if (stufe > max) { max = stufe; }
				if (zeile[4]) { meister += 1; }
			});
			return {key: key, stufe: max, meister: meister};
		}).filter(function (beruf) { return beruf.stufe > 0; }).slice(0, 12);
		var stand = {
			stufe: Number(c.level) || 0,
			klasse: String(c.klasse || ''),
			volk: String(c.race || ''),
			berufe: berufe,
			fortschritt: {
				aufgaben: Array.isArray(c.quests) ? c.quests.length : 0,
				taten: Array.isArray(c.deeds) ? c.deeds.length : 0,
				ruf: Array.isArray(c.ruf) ? c.ruf.length : 0,
				importiert: !!(c.importMeta && (c.importMeta.quests || c.importMeta.deeds
					|| c.importMeta.crafting))
			}
		};
		return stand.stufe || stand.klasse || stand.volk ? stand : null;
	}

	function standAktiv() {
		return !!(standBox && standBox.checked && standOpt && !standOpt.hidden);
	}

	function zeigeStand() {
		var stand = spielstand();
		if (!stand || !standOpt) { return; }
		standOpt.hidden = false;
		var teile = [];
		if (stand.stufe) { teile.push('Stufe ' + stand.stufe); }
		if (stand.klasse) { teile.push(stand.klasse); }
		if (stand.berufe.length) { teile.push(stand.berufe.length + ' Berufe'); }
		if (standName) { standName.textContent = (texte.stand || '') + ' – ' + teile.join(' · '); }
		try {
			if (localStorage.getItem('mql.chattest.spielstand') === '0') { standBox.checked = false; }
		} catch (fehler) { /* egal */ }
	}

	if (standBox) {
		standBox.addEventListener('change', function () {
			try {
				localStorage.setItem('mql.chattest.spielstand', standBox.checked ? '1' : '0');
			} catch (fehler) { /* egal */ }
		});
	}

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
		if (typeof daten.rest === 'number' && quote && texte.rest) {
			var max = (quote.dataset.max || '30');
			quote.textContent = texte.rest.replace('%s', String(daten.rest)).replace('%s', max);
		}
	}

	function verlaufAus(body) {
		var liste = body && Array.isArray(body.messages) ? body.messages : [];
		return liste.map(function (beitrag) {
			return {
				role: beitrag.role === 'ai' ? 'assistant' : 'user',
				content: typeof beitrag.text === 'string' ? beitrag.text : ''
			};
		}).filter(function (beitrag) { return beitrag.content.trim() !== ''; });
	}

	async function frage(payload, signals) {
		var anfrage = {verlauf: verlaufAus(payload), sprache: sprache};
		if (standAktiv()) {
			var stand = spielstand();
			if (stand) { anfrage.spielstand = stand; }
		}
		var abbruch = new AbortController();
		var uhr = setTimeout(function () { abbruch.abort(); }, 115000);
		try {
			var antwort;
			try {
				antwort = await fetch(api, {
					method: 'POST',
					headers: {'Content-Type': 'application/json'},
					body: JSON.stringify(anfrage),
					credentials: 'same-origin',
					signal: abbruch.signal
				});
			} finally {
				clearTimeout(uhr);
			}
			var daten = await antwort.json().catch(function () { return null; });
			if (antwort.status === 429) {
				signals.onResponse({error: (daten && daten.fehler) || 'Kontingent aufgebraucht.'});
				return;
			}
			if (antwort.status === 401) {
				signals.onResponse({error: (daten && daten.fehler) || 'Bitte anmelden.'});
				window.setTimeout(function () {
					window.location.href = (daten && daten.anmelden) || ('/' + sprache + '/chat/anmelden/');
				}, 1200);
				return;
			}
			if (!antwort.ok || !daten || !daten.antwort) {
				throw new Error((daten && daten.fehler) || ('HTTP ' + antwort.status));
			}
			zeigeMeta(daten);
			signals.onResponse({text: daten.antwort});
		} catch (fehler) {
			var meldung = fehler && fehler.name === 'AbortError'
				? (texte.zu_langsam || 'Das dauert zu lange.') : fehler.message;
			signals.onResponse({error: (texte.fehler || 'Fehler') + ' ' + meldung});
		}
	}

	function gestalten() {
		var stil = getComputedStyle(document.documentElement);
		function farbe(name) { return stil.getPropertyValue('--' + name).trim(); }
		var grund = farbe('grund'), rand = farbe('rand'), text = farbe('text');
		var schwach = farbe('schwach'), gold = farbe('gold');
		chat.chatStyle = {background: grund, border: '1px solid ' + rand, borderRadius: '5px'};
		chat.textInput = {
			characterLimit: 2000,
			placeholder: {text: texte.platzhalter || ''},
			styles: {
				container: {backgroundColor: text + '0d', border: '1px solid ' + rand,
					color: text, borderRadius: '5px'},
				text: {color: text}
			}
		};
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

	customElements.whenDefined('deep-chat').then(function () {
		chat.names = {user: {text: texte.du || 'Du'}, ai: {text: 'Log Book'}};
		chat.avatars = false;
		chat.introMessage = {text: texte.intro || ''};
		chat.requestBodyLimits = {maxMessages: 0};
		chat.connect = {handler: frage};
		chat.errorMessages = {displayServiceErrorMessages: true};
		chat.onComponentRender = function () { gestalten(); };
		requestAnimationFrame(function () { gestalten(); });
		setTimeout(gestalten, 150);
		setTimeout(gestalten, 800);
		zeigeStand();
		Array.prototype.forEach.call(document.querySelectorAll('[data-frage]'), function (knopf) {
			knopf.addEventListener('click', function () {
				chat.submitUserMessage({text: knopf.dataset.frage});
			});
		});
		chat.focusInput();
	}).catch(function () {
		meta.textContent = 'Die Chat-Komponente konnte nicht geladen werden.';
		meta.hidden = false;
	});
})();
