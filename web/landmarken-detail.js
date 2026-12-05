/* Map view on a landmark page: all catalogued landmarks on the same map. */
(function () {
	'use strict';
	var root = document.querySelector('[data-landmarken-gebiet]');
	if (!root) { return; }
	var image = root.querySelector('img');
	var canvas = root.querySelector('canvas');
	var points, detections = {};
	try { points = JSON.parse(root.dataset.punkte || '[]'); } catch (error) { points = []; }
	var mode = 'spiel';
	try {
		var saved = localStorage.getItem('mql.vorkommenansicht');
		if (saved === 'spiel' || saved === 'gelaende') { mode = saved; }
	} catch (error) { /* storage is optional */ }

	function character() {
		return window.MQL_SPEICHER && window.MQL_SPEICHER.aktiv
			? window.MQL_SPEICHER.aktiv() : null;
	}
	function evidenced(entry, refs) {
		if (!entry || !refs) { return false; }
		return refs.some(function (ref) {
			var kind = ref[0], id = ref[1], objective = ref[2], condition = ref[3], required = ref[4];
			var completed = entry[kind] || [];
			if (required && completed.indexOf(id) >= 0) { return true; }
			var running = entry.laufend && entry.laufend[id] || [];
			return running.some(function (row) {
				return Number(row[0]) === Number(objective)
					&& Number(row[1]) === Number(condition) && Number(row[2]) === 1;
			});
		});
	}
	function draw() {
		if (!image.naturalWidth) { return; }
		var width = image.clientWidth, height = image.clientHeight;
		var ratio = Math.min(2, window.devicePixelRatio || 1);
		canvas.width = Math.max(1, Math.round(width * ratio));
		canvas.height = Math.max(1, Math.round(height * ratio));
		canvas.style.width = width + 'px';
		canvas.style.height = height + 'px';
		var ctx = canvas.getContext('2d');
		ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
		ctx.clearRect(0, 0, width, height);
		var north = Number(root.dataset.north), west = Number(root.dataset.west);
		var south = Number(root.dataset.south), east = Number(root.dataset.east);
		if (east === west || north === south) { return; }
		var radius = Math.max(3, Math.min(7, width / 1024 * 6));
		var entry = character();
		points.forEach(function (point) {
			var x = Number(point.x) / 100 * width, y = Number(point.y) / 100 * height;
			if (x < 0 || y < 0 || x > width || y > height) { return; }
			var proven = evidenced(entry, detections[point.id] || []);
			ctx.beginPath();
			ctx.arc(x, y, radius, 0, Math.PI * 2);
			ctx.fillStyle = proven ? '#438b57' : '#e6b84a';
			ctx.strokeStyle = '#241f16';
			ctx.lineWidth = 1.5;
			ctx.fill();
			ctx.stroke();
		});
	}
	function setMode(next) {
		mode = next === 'gelaende' && image.dataset.gelaende ? 'gelaende' : 'spiel';
		image.src = mode === 'gelaende' ? image.dataset.gelaende : image.dataset.spiel;
		try { localStorage.setItem('mql.vorkommenansicht', mode); } catch (error) { /* optional */ }
		root.querySelectorAll('[data-landmarken-art]').forEach(function (button) {
			button.setAttribute('aria-pressed', String(button.dataset.landmarkenArt === mode));
		});
	}
	root.querySelectorAll('[data-landmarken-art]').forEach(function (button) {
		button.addEventListener('click', function () { setMode(button.dataset.landmarkenArt); });
	});
	image.addEventListener('load', draw);
	if (window.ResizeObserver) { new ResizeObserver(draw).observe(image); }
	var script = document.createElement('script');
	script.src = '/landmarken-karte/' + root.dataset.map + '-' + root.dataset.lang + '.js?v='
		+ (window.MQL_STAND || '0');
	script.onload = function () {
		(window.MQL_LANDMARKEN_KARTE || []).forEach(function (point) {
			detections[point[0]] = point[4] || [];
		});
		var entry = character();
		if (!entry) { return; }
		var legend = root.querySelector('[data-landmarken-legende]');
		if (legend) { legend.hidden = false; }
		points.forEach(function (point) {
			var row = root.querySelector('[data-landmarken-zeile="' + point.id + '"]');
			if (row) { row.dataset.entdeckt = String(evidenced(entry, detections[point.id] || [])); }
		});
		draw();
	};
	document.head.appendChild(script);
	setMode(mode);
	if (image.complete) { draw(); }
})();
