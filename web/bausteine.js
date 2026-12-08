/* Local component gallery: mount the tab bars. `MQL_REITER` needs a page that
 * calls `mount`; every real page does it in its own script. */
(function () {
	'use strict';
	function start() {
		if (!window.MQL_REITER) { return; }
		Array.prototype.forEach.call(
			document.querySelectorAll('.bausteine .llb-reiter'),
			function (leiste) { window.MQL_REITER.mount(leiste.parentNode, {}); });
	}
	if (document.readyState === 'loading') {
		document.addEventListener('DOMContentLoaded', start);
	} else {
		start();
	}
})();
