/* Accessible image slider for the Adler landing page. */
(function () {
	'use strict';
	var root = document.querySelector('[data-adler-slider]');
	if (!root) { return; }
	var slides = Array.prototype.slice.call(root.querySelectorAll('[data-adler-slide]'));
	var dots = Array.prototype.slice.call(root.querySelectorAll('[data-adler-punkt]'));
	var prev = root.querySelector('[data-adler-zurueck]');
	var next = root.querySelector('[data-adler-weiter]');
	if (slides.length < 2) { return; }
	var index = 0;
	var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

	function show(nextIndex) {
		index = (nextIndex + slides.length) % slides.length;
		slides.forEach(function (slide, i) {
			var active = i === index;
			if (active) { slide.setAttribute('data-aktiv', ''); }
			else { slide.removeAttribute('data-aktiv'); }
			slide.setAttribute('aria-hidden', active ? 'false' : 'true');
		});
		dots.forEach(function (dot, i) {
			if (i === index) { dot.setAttribute('aria-current', 'true'); }
			else { dot.removeAttribute('aria-current'); }
		});
	}
	if (reduceMotion) { slides.forEach(function (slide) { slide.style.transition = 'none'; }); }
	show(0);
	if (prev) { prev.addEventListener('click', function () { show(index - 1); }); }
	if (next) { next.addEventListener('click', function () { show(index + 1); }); }
	dots.forEach(function (dot, i) { dot.addEventListener('click', function () { show(i); }); });

	root.addEventListener('keydown', function (event) {
		if (event.key === 'ArrowLeft') { event.preventDefault(); show(index - 1); }
		else if (event.key === 'ArrowRight') { event.preventDefault(); show(index + 1); }
	});

	var startX = null;
	root.addEventListener('pointerdown', function (event) { startX = event.clientX; });
	root.addEventListener('pointerup', function (event) {
		if (startX === null) { return; }
		var delta = event.clientX - startX;
		startX = null;
		if (Math.abs(delta) < 40) { return; }
		show(index + (delta < 0 ? 1 : -1));
	});
	root.addEventListener('pointercancel', function () { startX = null; });
})();
