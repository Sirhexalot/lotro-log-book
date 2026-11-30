// Copy buttons on the chat page. Without JavaScript the text stays readable;
// this only adds the copy step and a short confirmation.
(function () {
	'use strict';

	function textOf(target) {
		if (!target) return '';
		if (typeof target.value === 'string') return target.value.trim();
		return (target.textContent || '').trim();
	}

	function copy(text) {
		if (navigator.clipboard && navigator.clipboard.writeText) {
			return navigator.clipboard.writeText(text);
		}
		// Older browsers and some embedded views have no clipboard API: select
		// the target and use the deprecated command.
		return Promise.reject(new Error('no clipboard'));
	}

	function selectAndCopy(target) {
		var auswahl = window.getSelection();
		if (!auswahl) return false;
		var bereich = document.createRange();
		bereich.selectNodeContents(target);
		auswahl.removeAllRanges();
		auswahl.addRange(bereich);
		var ok = false;
		try { ok = document.execCommand('copy'); } catch (error) { ok = false; }
		auswahl.removeAllRanges();
		return ok;
	}

	var seite = document.querySelector('.chat-seite');
	var kopiert = (seite && seite.getAttribute('data-kopiert')) || 'Kopiert.';
	var fehler = (seite && seite.getAttribute('data-fehler')) || 'Bitte von Hand markieren und kopieren.';

	document.querySelectorAll('[data-kopiere]').forEach(function (knopf) {
		knopf.addEventListener('click', function () {
			var target = document.querySelector(knopf.getAttribute('data-kopiere'));
			if (!target) return;
			var status = knopf.parentElement.querySelector('.chat-status');
			var text = textOf(target);
			if (!text) return;
			copy(text).then(function () {
				if (status) status.textContent = knopf.getAttribute('data-kopiert') || kopiert;
			}).catch(function () {
				if (selectAndCopy(target)) {
					if (status) status.textContent = knopf.getAttribute('data-kopiert') || kopiert;
				} else if (status) {
					status.textContent = 'Bitte von Hand markieren und kopieren.';
				}
			});
		});
	});
})();
