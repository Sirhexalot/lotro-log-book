/* Shared geography helpers for the catalogue's schema-2 area tree.
 *
 * `areatree-<lang>.js` carries the visible region → zone → area nodes, the
 * client area rows and `area_aliases`. Paths in URLs and filters keep the
 * historical public shape `{region, area, teil}` (region, zone, area); this
 * helper also accepts new-shaped `{region, zone, area}` objects, stable keys
 * (`area:…`, `zone:…`, `region:…`) and aliases from persisted old links.
 */
(function (root) {
	'use strict';

	function tree() { return root.MQL_AREATREE || null; }
	function nodes() { return (tree() && tree().nodes) || {}; }
	function aliases() { return (tree() && tree().aliases) || {}; }
	function excludedZones() { return (tree() && tree().excluded_zones) || []; }
	function isThemePlaceLabels(labels) {
		if (!Array.isArray(labels) || labels.length < 2) { return false; }
		return excludedZones().some(function (zone) {
			var texts = zone.labels || {};
			return Object.keys(texts).some(function (lang) { return texts[lang] === labels[1]; });
		});
	}
	function isThemePlaceKeys(keys) {
		if (!Array.isArray(keys) || keys.length < 2) { return false; }
		return excludedZones().some(function (zone) {
			return (zone.keys || []).indexOf(keys[1]) >= 0 || zone.key === keys[1];
		});
	}

	function resolveKey(value) {
		var key = value == null ? '' : String(value);
		var map = aliases(), seen = {};
		while (Object.prototype.hasOwnProperty.call(map, key) && !seen[key]) {
			seen[key] = true;
			key = String(map[key]);
		}
		return key;
	}

	function node(value) {
		var key = resolveKey(value);
		var all = nodes();
		if (!Object.prototype.hasOwnProperty.call(all, key)) { return null; }
		return Object.assign({ key: key }, all[key]);
	}

	function keyOfLabel(level, label, parentKey) {
		var wanted = String(label == null ? '' : label).replace(/\u00a0/g, ' ').trim();
		if (!wanted) { return null; }
		var all = nodes(), parent = parentKey ? resolveKey(parentKey) : '';
		var keys = Object.keys(all);
		for (var i = 0; i < keys.length; i += 1) {
			var item = all[keys[i]];
			if (item.level !== level || item.label !== wanted) { continue; }
			if (parent && item.parent !== parent) { continue; }
			return keys[i];
		}
		return null;
	}

	function chain(value) {
		var current = node(value);
		var out = [], seen = {};
		while (current && !seen[current.key]) {
			seen[current.key] = true;
			out.unshift(current);
			current = current.parent ? node(current.parent) : null;
		}
		return out;
	}

	function pathForKey(value) {
		var parts = chain(value);
		if (!parts.length) { return null; }
		var path = { region: parts[0].label };
		if (parts[1]) { path.area = parts[1].label; }
		if (parts[2]) { path.teil = parts[2].label; }
		return path;
	}

	/** Resolve a key/label component into its canonical tree node. */
	function nodeForValue(value, level, parentKey, allowDescendant) {
		var raw = String(value == null ? '' : value).replace(/\u00a0/g, ' ').trim();
		if (!raw) { return null; }
		var direct = node(raw);
		if (direct) {
			if (direct.level === level && (!parentKey || direct.parent === resolveKey(parentKey))) { return direct; }
			if (allowDescendant && parentKey && chain(direct.key).some(function (part) { return part.key === resolveKey(parentKey); })) {
				return direct;
			}
			// A full key may name a deeper level than the path slot asks for.
			if (!parentKey && level === 0) { return chain(direct.key)[0] || null; }
			return null;
		}
		var byKey = node((level === 0 ? 'region:' : level === 1 ? 'zone:' : 'area:') + raw);
		if (byKey) {
			if (!parentKey || byKey.parent === resolveKey(parentKey)) { return byKey; }
		}
		var key = keyOfLabel(level, raw, parentKey);
		return key ? node(key) : null;
	}

	/** A persisted path object → canonical `{region, area, teil}` labels. */
	function normalizePath(path) {
		if (!path || typeof path !== 'object' || Array.isArray(path)) { return null; }
		if (!tree()) {
			// Without the tree (unit fixtures, old pages) the legacy shape stays.
			return Object.assign({}, path);
		}
		var rawRegion = path.region;
		var rawZone = path.zone !== undefined ? path.zone : path.area;
		var rawArea = path.zone !== undefined ? path.area : path.teil;

		// A stable key in any component is authoritative; aliases resolve first.
		var values = [rawRegion, rawZone, rawArea];
		for (var index = 0; index < values.length; index += 1) {
			var value = values[index];
			if (typeof value !== 'string' || !value) { continue; }
			var resolved = resolveKey(value);
			if (node(resolved)) {
				var fromKey = pathForKey(resolved);
				if (!fromKey) { return null; }
				// If the key names an area but the path also has a narrower
				// component that resolves further, prefer the narrower one.
				return fromKey;
			}
			// A persisted old area key can appear after an old region/zone label;
			// the key's own canonical chain replaces the stale prefix.
			if (Object.prototype.hasOwnProperty.call(aliases(), value)) {
				var aliasPath = pathForKey(value);
				if (aliasPath) { return aliasPath; }
			}
		}

		var region = nodeForValue(rawRegion, 0, '', false);
		if (!region) { return null; }
		if (!rawZone) { return { region: region.label }; }
		var zone = nodeForValue(rawZone, 1, region.key, false);
		if (!zone) {
			// Some older links stored a deeper label in `area`; try an area under
			// the region when the explicit zone level is missing.
			var deeper = nodeForValue(rawZone, 2, region.key, false);
			if (!deeper) { return null; }
			var deeperPath = pathForKey(deeper.key);
			return deeperPath ? { region: deeperPath.region, area: deeperPath.area, teil: deeperPath.teil } : null;
		}
		var canonical = { region: region.label, area: zone.label };
		if (!rawArea) { return canonical; }
		var areaText = String(rawArea).replace(/\u00a0/g, ' ');
		var pieces = areaText.indexOf(' › ') >= 0 ? areaText.split(' › ') : [areaText];
		var cursor = zone;
		for (var p = 0; p < pieces.length; p += 1) {
			var piece = pieces[p].trim();
			if (!piece) { continue; }
			var child = nodeForValue(piece, 2, cursor.key, false);
			if (!child) { return null; }
			cursor = child;
		}
		if (cursor && cursor.key !== zone.key) { canonical.teil = cursor.label; }
		return canonical;
	}

	function normalizePathString(text) {
		var raw = String(text == null ? '' : text).replace(/^\|/, '').trim();
		if (!raw) { return ''; }
		var single = node(raw) || (Object.prototype.hasOwnProperty.call(aliases(), raw) && node(aliases()[raw]));
		if (single) {
			var path = pathForKey(single.key);
			return path ? [path.region, path.area, path.teil].filter(Boolean).join('|') : '';
		}
		var parts = raw.split('|').filter(Boolean);
		if (!parts.length) { return ''; }
		// Keys in any segment of a persisted pipe path.
		for (var i = 0; i < parts.length; i += 1) {
			var key = resolveKey(parts[i]);
			if (node(key)) {
				var fromKey = pathForKey(key);
				return fromKey ? [fromKey.region, fromKey.area, fromKey.teil].filter(Boolean).join('|') : '';
			}
		}
		var pathObj = { region: parts[0] };
		if (parts[1]) { pathObj.area = parts[1]; }
		if (parts[2]) { pathObj.teil = parts.slice(2).join(' › '); }
		var normalized = normalizePath(pathObj);
		if (!normalized) {
			// Keep the historical label path when the tree does not know a
			// legacy map sub-area (special views such as epic story).
			return raw;
		}
		return [normalized.region, normalized.area, normalized.teil].filter(Boolean).join('|');
	}

	function label(value) {
		var found = node(value);
		return found ? found.label : stringLabel(value);
	}

	function stringLabel(value) {
		var path = chain(value);
		return path.length ? path[0].label : '';
	}

	root.MQL_GEO = {
		available: function () { return !!tree(); },
		tree: tree,
		nodes: nodes,
		aliases: aliases,
		resolveKey: resolveKey,
		node: node,
		chain: chain,
		label: label,
		excludedZones: excludedZones,
		isThemePlaceLabels: isThemePlaceLabels,
		isThemePlaceKeys: isThemePlaceKeys,
		pathForKey: pathForKey,
		normalizePath: normalizePath,
		normalizePathString: normalizePathString,
		keyOfLabel: keyOfLabel
	};
})(typeof window !== 'undefined' ? window : globalThis);
