/* Vorkommen detail: draw the recorded spots on the large map pictures.
 *
 * The page carries one section per map with the type index and the map frame;
 * the points stay in /vorkommen/<map>.js and load when the section comes near
 * the viewport. The game map and the terrain preview share the same frame, so
 * the canvas keeps its positions when the view switches.
 */
(function () {
	'use strict';
	var wurzel = document.querySelector('[data-vorkommen-ansicht]');
	if (!wurzel) { return; }
	var art = 'spiel';
	try {
		var gespeichert = window.localStorage.getItem('mql.vorkommenansicht');
		if (gespeichert === 'spiel' || gespeichert === 'gelaende') { art = gespeichert; }
	} catch (fehler) { /* egal */ }

	var zwischenspeicher = {};
	function ladePunkte(karte) {
		if (!zwischenspeicher[karte]) {
			zwischenspeicher[karte] = fetch('/vorkommen/' + karte + '.js', { credentials: 'same-origin' })
				.then(function (antwort) {
					if (!antwort.ok) { throw new Error('HTTP ' + antwort.status); }
					return antwort.text();
				})
				.then(function (text) {
					var start = text.indexOf('='), ende = text.lastIndexOf(';');
					return JSON.parse(text.slice(start + 1, ende).trim());
				});
		}
		return zwischenspeicher[karte];
	}

	function malen(bereich, punkte) {
		var bild = bereich.querySelector('img');
		var flaeche = bereich.querySelector('canvas');
		if (!bild || !flaeche || !bild.naturalWidth) { return; }
		var breite = bild.clientWidth, hoehe = bild.clientHeight;
		var dichte = Math.min(2, window.devicePixelRatio || 1);
		flaeche.width = Math.max(1, Math.round(breite * dichte));
		flaeche.height = Math.max(1, Math.round(hoehe * dichte));
		flaeche.style.width = breite + 'px';
		flaeche.style.height = hoehe + 'px';
		var stift = flaeche.getContext('2d');
		stift.setTransform(dichte, 0, 0, dichte, 0, 0);
		stift.clearRect(0, 0, breite, hoehe);
		var north = Number(bereich.dataset.north), west = Number(bereich.dataset.west);
		var south = Number(bereich.dataset.south), east = Number(bereich.dataset.east);
		var typ = Number(bereich.dataset.typ);
		if (!isFinite(north) || !isFinite(west) || !isFinite(south) || !isFinite(east)
			|| east === west || north === south) { return; }
		stift.fillStyle = 'rgba(255, 196, 64, .82)';
		stift.strokeStyle = 'rgba(20, 18, 10, .9)';
		stift.lineWidth = 1;
		/* On a phone the picture is a third of its width; a fixed radius would
		 * turn the spots into one blob, so it shrinks with the picture. */
		var radius = Math.max(1.2, Math.min(4, breite / 1024 * 4));
		for (var i = 0; i < punkte.length; i += 1) {
			var punkt = punkte[i];
			if (!punkt || !punkt[2] || punkt[2].indexOf(typ) < 0) { continue; }
			var x = (Number(punkt[1]) - west) / (east - west) * breite;
			var y = (north - Number(punkt[0])) / (north - south) * hoehe;
			if (x < 0 || y < 0 || x > breite || y > hoehe) { continue; }
			stift.beginPath();
			stift.arc(x, y, radius, 0, Math.PI * 2);
			stift.fill();
			stift.stroke();
		}
	}

	function zeichne(bereich) {
		ladePunkte(bereich.dataset.map).then(function (punkte) {
			malen(bereich, punkte);
		}).catch(function () {
			/* A missing point file leaves the map picture without pins. */
		});
	}

	var bereiche = Array.prototype.slice.call(document.querySelectorAll('[data-vorkommen-karte]'));
	function anzeigen(bereich) {
		var bild = bereich.querySelector('img');
		bild.src = art === 'gelaende' ? bild.dataset.gelaende : bild.dataset.spiel;
		bild.addEventListener('load', function () { zeichne(bereich); }, { once: true });
		if (bild.complete && bild.naturalWidth) { zeichne(bereich); }
	}

	function setzeArt(neu) {
		art = neu === 'gelaende' ? 'gelaende' : 'spiel';
		try { window.localStorage.setItem('mql.vorkommenansicht', art); } catch (fehler) { /* egal */ }
		wurzel.dataset.vorkommenAnsicht = art;
		Array.prototype.forEach.call(wurzel.querySelectorAll('[data-vorkommen-art]'), function (knopf) {
			knopf.setAttribute('aria-pressed', String(knopf.dataset.vorkommenArt === art));
		});
		bereiche.forEach(function (bereich) {
			var bild = bereich.querySelector('img');
			bild.src = art === 'gelaende' ? bild.dataset.gelaende : bild.dataset.spiel;
		});
	}

	Array.prototype.forEach.call(wurzel.querySelectorAll('[data-vorkommen-art]'), function (knopf) {
		knopf.addEventListener('click', function () { setzeArt(knopf.dataset.vorkommenArt); });
	});

	if ('IntersectionObserver' in window) {
		var beobachter = new IntersectionObserver(function (eintraege) {
			eintraege.forEach(function (eintrag) {
				if (eintrag.isIntersecting) {
					beobachter.unobserve(eintrag.target);
					zeichne(eintrag.target);
				}
			});
		}, { rootMargin: '400px 0px' });
		bereiche.forEach(function (bereich) { beobachter.observe(bereich); });
	} else {
		bereiche.forEach(zeichne);
	}

	Array.prototype.forEach.call(bereiche, function (bereich) {
		var bild = bereich.querySelector('img');
		bild.addEventListener('load', function () { zeichne(bereich); });
	});
	if (window.ResizeObserver) {
		var groesse = new ResizeObserver(function () {
			bereiche.forEach(function (bereich) {
				var bild = bereich.querySelector('img');
				if (!bild.naturalWidth) { return; }
				ladePunkte(bereich.dataset.map).then(function (punkte) {
					malen(bereich, punkte);
				}).catch(function () { /* egal */ });
			});
		});
		bereiche.forEach(function (bereich) { groesse.observe(bereich.querySelector('img')); });
	}

	setzeArt(art);
})();
