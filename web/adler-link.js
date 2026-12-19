/* URL helper for the Adler 3D viewer.
 *
 * The viewer takes exactly two query parameters, `region` and `area`. This
 * helper builds only those two, encoded with encodeURIComponent, and falls
 * back to the general viewer address without a query string when either side
 * is missing or unusable. It never adds map, lat, lon, kind or id parameters.
 *
 * Server-rendered pages inject `window.MQL_ADLER_KONFIG` and load the coverage
 * list `adler-gebiete.js` (`window.MQL_ADLER_GEBIETE`) where a map needs to be
 * resolved to its covered level-2 area.
 */
(function (root) {
	'use strict';

	var konfig = root.MQL_ADLER_KONFIG || {};
	var aktiv = konfig.aktiv === true;
	var basis = typeof konfig.basis === 'string' ? konfig.basis.replace(/\/+$/, '') : '';
	var viewer = typeof konfig.viewer === 'string' && konfig.viewer
		? konfig.viewer : '/prototyp/adler-kompakt-eriador.html';

	/** Generous validation: trim, accept Unicode punctuation, refuse junk. */
	function pruefe(wert) {
		if (typeof wert !== 'string') { return null; }
		if (/[\u0000-\u001f\u007f]/.test(wert)) { return null; }
		var text = wert.trim();
		if (!text || text.length > 500) { return null; }
		return text;
	}

	function allgemein() {
		if (!aktiv) { return null; }
		if (/^https?:\/\//i.test(viewer)) { return viewer; }
		return basis ? basis + viewer : null;
	}

	/** Specific URL with region and area only; otherwise the general link. */
	function link(region, area) {
		var basisUrl = allgemein();
		if (!basisUrl) { return null; }
		var r = pruefe(region);
		var a = pruefe(area);
		if (!r || !a) { return basisUrl; }
		return basisUrl + '?region=' + encodeURIComponent(r) + '&area=' + encodeURIComponent(a);
	}

	function gebiete() {
		return root.MQL_ADLER_GEBIETE || {};
	}

	function gebietFuerArea(areaKey) {
		var key = pruefe(areaKey);
		if (!key) { return null; }
		var row = (gebiete().areas || {})[key];
		return row && typeof row === 'object' ? row : null;
	}

	function gebietFuerKarte(mapId) {
		if (mapId === null || mapId === undefined) { return null; }
		var key = String(mapId);
		if (!/^\d+$/.test(key)) { return null; }
		var row = (gebiete().maps || {})[key];
		return row && typeof row === 'object' ? row : null;
	}

	function linkFuerArea(areaKey) {
		var row = gebietFuerArea(areaKey);
		return row ? link(row.region, row.area) : null;
	}

	function linkFuerKarte(mapId) {
		var row = gebietFuerKarte(mapId);
		return row ? link(row.region, row.area) : null;
	}

	/** Put a link on an anchor, or hide it when no covered context exists. */
	function setzeLink(anker, url) {
		if (!anker) { return false; }
		if (url) {
			anker.setAttribute('href', url);
			anker.hidden = false;
			anker.removeAttribute('aria-disabled');
			return true;
		}
		anker.removeAttribute('href');
		anker.hidden = true;
		anker.setAttribute('aria-disabled', 'true');
		return false;
	}

	var api = {
		aktiv: aktiv,
		istAktiv: function () { return aktiv; },
		basis: function () { return basis; },
		allgemein: allgemein,
		link: link,
		url: link,
		gebietFuerArea: gebietFuerArea,
		gebietFuerKarte: gebietFuerKarte,
		linkFuerArea: linkFuerArea,
		linkFuerKarte: linkFuerKarte,
		setzeLink: setzeLink
	};

	if (typeof module !== 'undefined' && module.exports) { module.exports = api; }
	root.MQL_ADLER = api;
}(typeof window !== 'undefined' ? window : this));
