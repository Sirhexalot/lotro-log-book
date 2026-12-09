/* Progressive loading for the plain alphabetical catalogue indexes.
 *
 * `/de/aufgabe/`, `/de/tat/` (pages 2+), `/de/rezept/` and `/de/gebiet/`
 * render 200 rows per server page with previous/next links. This controller
 * appends the next server page while scrolling and keeps the links in the
 * source for crawlers. The deed index starts on page 1 with the browser
 * filter; there the filter component owns the page and this script stays out.
 *
 * No request is made before the visitor scrolls, no page number appears in
 * the address, and after a few automatic blocks the focusable button takes
 * over. Without JavaScript every page stays exactly as delivered.
 */
(function () {
	'use strict';

	function start() {
		var list = document.querySelector('[data-katalog-eintraege]');
		var nav = document.querySelector('[data-katalog-navi]');
		// The deed page 1 shows the client filter instead of this list.
		if (!list || !nav || document.getElementById('taten-index')) { return; }
		var next = nav.querySelector('a[rel="next"]');
		if (!next) { return; }
		var lang = document.documentElement.lang || 'de';
		var words = (window.MQL_FILTER_TEXTE || {})[lang] || (window.MQL_FILTER_TEXTE || {}).de || {};
		function text(key) { return words[key] || ''; }

		var box = document.createElement('div');
		box.className = 'katalog-nachladen';
		var more = document.createElement('button');
		more.type = 'button'; more.className = 'filter-more'; more.textContent = text('more');
		var end = document.createElement('p');
		end.className = 'filter-end'; end.hidden = true; end.textContent = text('end');
		var live = document.createElement('div');
		live.className = 'visuell-versteckt'; live.setAttribute('role', 'status');
		live.setAttribute('aria-live', 'polite');
		var error = document.createElement('div');
		error.className = 'filter-error'; error.setAttribute('role', 'alert'); error.hidden = true;
		var errorText = document.createElement('span'); errorText.textContent = text('error');
		var retry = document.createElement('button'); retry.type = 'button'; retry.textContent = text('retry');
		error.append(errorText, retry);
		var sentinel = document.createElement('div');
		sentinel.className = 'filter-sentinel'; sentinel.setAttribute('aria-hidden', 'true');
		box.append(more, end, error, live, sentinel);
		// The server pager stays in the DOM for crawlers and no-JS.
		nav.hidden = true;
		nav.parentNode.insertBefore(box, nav.nextSibling);

		var budget = 3, budgetMax = 3, busy = false, nextUrl = next.href, appendedOnce = false;
		function announce(message) {
			live.textContent = '';
			setTimeout(function () { live.textContent = message; }, 30);
		}
		function update() {
			more.hidden = !nextUrl;
			more.disabled = busy;
			end.hidden = !(appendedOnce && !nextUrl);
		}
		function loadMore(auto) {
			if (busy || !nextUrl) { return; }
			busy = true; error.hidden = true;
			list.setAttribute('aria-busy', 'true'); update();
			var before = list.children.length;
			fetch(nextUrl, { credentials: 'omit' })
				.then(function (response) {
					if (!response.ok) { throw new Error('HTTP ' + response.status); }
					return response.text();
				})
				.then(function (html) {
					var doc = new DOMParser().parseFromString(html, 'text/html');
					var fresh = doc.querySelector('[data-katalog-eintraege]');
					if (!fresh) { throw new Error('Missing list'); }
					var seen = new Set();
					Array.from(list.querySelectorAll('a[href]')).forEach(function (a) {
						seen.add(a.getAttribute('href'));
					});
					var added = 0;
					Array.from(fresh.children).forEach(function (row) {
						var link = row.querySelector('a[href]');
						var key = link && link.getAttribute('href');
						// A repeated row is never appended twice.
						if (key && seen.has(key)) { return; }
						if (key) { seen.add(key); }
						list.appendChild(document.importNode(row, true)); added++;
					});
					var freshNext = doc.querySelector('[data-katalog-navi] a[rel="next"]');
					nextUrl = freshNext ? freshNext.href : null;
					appendedOnce = true;
					if (auto) { budget = Math.max(0, budget - 1); } else { budget = budgetMax; }
					if (added > 0) {
						announce(text('appended').replace('%s', added.toLocaleString(lang)));
					}
					if (!auto && added > 0) {
						var first = list.children[before] && list.children[before].querySelector('a[href]');
						if (first) { first.focus({ preventScroll: false }); }
					}
					if (!nextUrl) { announce(text('end')); }
				})
				.catch(function () {
					// The rows already shown stay; retry repeats the same page.
					error.hidden = false;
				})
				.finally(function () {
					busy = false; list.removeAttribute('aria-busy'); update();
				});
		}
		more.addEventListener('click', function () { loadMore(false); });
		retry.addEventListener('click', function () { loadMore(false); });
		if (window.IntersectionObserver) {
			var observer = new IntersectionObserver(function (entries) {
				if (!entries.some(function (entry) { return entry.isIntersecting; })) { return; }
				// No endless chain: the button continues after the budget.
				if (busy || !nextUrl || budget <= 0) { return; }
				loadMore(true);
			}, { rootMargin: '600px 0px' });
			observer.observe(sentinel);
		}
		update();
	}

	if (document.readyState === 'loading') {
		document.addEventListener('DOMContentLoaded', start);
	} else {
		start();
	}
})();
