/* Deed finder on the shared filter UI.
 *
 * Only evidenced facets: place (region → landscape from the deed's own path),
 * progress (imported or manual state), deed kind (`a` in the page model) and
 * the kind of reward the deed grants (its `rw` entries plus LOTRO points).
 * A deed without a kind keeps no kind option; nothing is invented.
 */
(function () {
	'use strict';
	function fold(value) {
		return String(value == null ? '' : value).normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ß/g,'ss').toLocaleLowerCase();
	}

	function mount(root, deeds, selectDeed) {
		var lang = document.documentElement.lang, texte = (window.MQL_TEXTE || {})[lang] || {};
		var w = {
			search: texte.tatenfinder_suche,
			placeholder: texte.tatenfinder_platzhalter,
			count: texte.tatenfinder_anzahl,
			geography: texte.tatenfinder_gebiet,
			kind: texte.tatenfinder_art,
			reward: texte.tatenfinder_belohnung,
			name: texte.tatenfinder_name,
			noResults: texte.tatenfinder_keine,
			rewardKinds: {v: texte.tatenfinder_tugend, t: texte.tatenfinder_titel, lp: texte.tatenfinder_punkte}
		};
		// The progress words belong to status.js; without it the group stays empty
		// instead of showing words from a second table.
		var progress = window.MQL_STATUS_UI ? window.MQL_STATUS_UI.words(lang) : {progress:'',all:'',open:'',running:'',done:''};
		var replaced = window.MQL_REPLACED || {}, store = window.MQL_SPEICHER;
		var known, manual, laufend, hasProgress, progressCache;
		var GEO = window.MQL_GEO || null;
		function explicitPlace(d) {
			return ('geo' in d || 'gpl' in d || 'reg' in d || 'zon' in d);
		}
		function geoPfad(path) {
			if (!path || typeof path !== 'object') { return null; }
			if (GEO && GEO.normalizePath) { return GEO.normalizePath(path); }
			return Object.assign({}, path);
		}
		function placesOf(d) {
			if (d.__mqlGeoPlaces) { return d.__mqlGeoPlaces; }
			var ergebnis = placesOfRaw(d);
			try { Object.defineProperty(d, '__mqlGeoPlaces', { value: ergebnis, writable: true, configurable: true }); }
			catch (fehler) { d.__mqlGeoPlaces = ergebnis; }
			return ergebnis;
		}
		function placesOfRaw(d) {
			if (Array.isArray(d.geo) && d.geo.length) {
				return d.geo.map(function (labels) {
					return (labels || []).filter(function (name) { return name; });
				}).filter(function (labels) {
					return labels.length && !(GEO && GEO.isThemePlaceLabels && GEO.isThemePlaceLabels(labels));
				});
			}
			if (explicitPlace(d)) {
				return (d.gpl || []).filter(function (pair) {
					return pair && (pair[0] || pair[1]) &&
						!(GEO && GEO.isThemePlaceLabels && GEO.isThemePlaceLabels(pair));
				});
			}
			var path = d.f && d.f.length && d.f[0] === d.r ? d.f : [d.r, d.z || d.u];
			var namen = (path || []).filter(function (name) { return name && !/^karte\s+\d+/i.test(name); });
			if (!namen.length || !namen[0] || (GEO && GEO.isThemePlaceLabels && GEO.isThemePlaceLabels(namen))) { return []; }
			return [namen];
		}
		function pfadSchluessel(path) {
			return [path.region || '', path.area || '', path.teil || ''].join('\u0001');
		}
		function zeilenPfade(paths) {
			var out = {}, add = function (path) { out[pfadSchluessel(path)] = path; };
			paths.forEach(function (labels) {
				if (!labels.length) { return; }
				add({ region: labels[0] });
				if (labels.length < 2) { return; }
				add({ region: labels[0], area: labels[1] });
				if (labels.length < 3) { return; }
				for (var d = 2; d <= labels.length; d += 1) {
					add({ region: labels[0], area: labels[1], teil: labels.slice(2, d).join(' › ') });
				}
			});
			return out;
		}
		function placeMeta(d) {
			if (Array.isArray(d.geo) && d.geo.length) {
				var groups = [], seen = {};
				placesOf(d).forEach(function (labels) {
					var region = labels[0] || '', zone = labels[1] || '', area = labels[2] || '';
					var key = region + '|' + zone + '|' + area;
					if (seen[key]) { return; }
					seen[key] = true;
					var group = null;
					for (var i = 0; i < groups.length; i += 1) {
						if (groups[i].region === region && groups[i].zone === zone) { group = groups[i]; break; }
					}
					if (!group) {
						group = { region: region, zone: zone, areas: [] };
						groups.push(group);
					}
					if (area && group.areas.indexOf(area) < 0) { group.areas.push(area); }
				});
				return groups.map(function (group) {
					return [group.region, group.zone, group.areas.join(', ')].filter(Boolean).join(' › ');
				}).join(' · ');
			}
			if (explicitPlace(d)) {
				var groups = [], seen = {};
				placesOf(d).forEach(function (pair) {
					var region = pair[0] || '', zone = pair[1] || '';
					if (!groups.length || groups[groups.length - 1].region !== region) {
						if (seen[region + '|' + zone]) { return; }
						seen[region + '|' + zone] = true;
						groups.push({ region: region, zones: zone ? [zone] : [] });
					} else if (zone && groups[groups.length - 1].zones.indexOf(zone) < 0) {
						groups[groups.length - 1].zones.push(zone);
					}
				});
				return groups.map(function (group) {
					return [group.region, group.zones.length ? group.zones.join(', ') : ''].filter(Boolean).join(' · ');
				}).join(' · ');
			}
			return d.z || d.r || '';
		}
		function deedType(d) { return d.type || d.a || null; }
		var searchIndex = new Map();
		deeds.forEach(function (d) {
			searchIndex.set(d, fold([
				d.n, d.i, d.r, d.z, d.u, d.a, d.type, d.dtype,
				(d.reg || []).join(' '), (d.zon || []).join(' '), (d.are || []).join(' '),
				(d.gek || []).reduce(function (all, path) { return all.concat(path || []); }, []).join(' ')
			].join(' ')));
		});
		function currentId(id) { id = String(id || '').toUpperCase(); return replaced[id] || id; }
		function manualStatus(id) {
			var key = currentId(id);
			return Object.prototype.hasOwnProperty.call(manual, key) ? manual[key] : null;
		}
		function completed(id) { return known.has(currentId(id)) || manualStatus(id) === 'fertig'; }
		function refreshProgress() {
			var character = store && store.aktiv();
			var ids = character && character.deeds || [];
			known = new Set(ids.map(currentId));
			manual = character && character.manuell && character.manuell.deeds || {};
			laufend = character && character.laufend || {};
			hasProgress = !!character && (ids.length > 0 || Object.keys(manual).length > 0 || Object.keys(laufend).length > 0);
			progressCache = new Map();
		}
		refreshProgress();
		function progressState(d) {
			if (progressCache.has(d.i)) { return progressCache.get(d.i); }
			// A deed the import does not mention is unknown, never open: only an
			// imported character or a manual status says what is still missing.
			var stand = 'unknown';
			var manuell = manualStatus(d.i);
			if (manuell) { stand = manuell === 'fertig' ? 'done' : manuell === 'laufend' ? 'running' : 'open'; }
			else if (completed(d.i)) { stand = 'done'; }
			else if (laufend[currentId(d.i)]) { stand = 'running'; }
			else if (hasProgress) { stand = 'open'; }
			progressCache.set(d.i, stand);
			return stand;
		}

		// Place tree from the explicit catalogue paths: region → zone → area.
		// Legacy records without `geo` keep their explicit region/zone pairs or
		// map path; names are never split on ':' (e.g. a zone with a colon).
		var geoTree = {};
		deeds.forEach(function (d) {
			placesOf(d).forEach(function (namen) {
				namen = namen.filter(function (name) { return name && !/^karte\s+\d+/i.test(name); });
				if (!namen.length || !namen[0]) { return; }
				var node = geoTree[namen[0]] || (geoTree[namen[0]] = { label: namen[0], children: {} });
				namen.slice(1).forEach(function (name) {
					if (!name) { return; }
					node.children[name] = node.children[name] || { label: name, children: {} };
					node = node.children[name];
				});
			});
		});
		function geoLabel(name) { return name; }
		function geoKinder(node, path, tiefe, area) {
			return Object.keys(node.children).sort(MQL_SORT.compare).map(function (name) {
				var kind = node.children[name];
				var next = Object.assign({}, path);
				var nextArea = area || name;
				if (tiefe === 1) { next.area = name; } else { next.teil = (next.teil ? next.teil + ' › ' : '') + name; }
				var option = { path: next, label: geoLabel(name) };
				var kinder = geoKinder(kind, next, tiefe + 1, nextArea);
				if (kinder.length) { option.children = kinder; }
				return option;
			});
		}
		var geoOptions = Object.keys(geoTree).sort(MQL_SORT.compare).map(function (region) {
			var path = { region: region };
			return { path: path, label: region, children: geoKinder(geoTree[region], path, 1, '') };
		});
		function validPath(path) {
			var node = path && geoTree[path.region];
			if (!node) { return false; }
			if (!path.area) { return true; }
			node = node.children[path.area];
			if (!node) { return false; }
			if (!path.teil) { return true; }
			return path.teil.split(' › ').every(function (teil) { node = node.children[teil]; return !!node; });
		}
		function pathLabel(path) {
			return path.region + (path.area ? ' › ' + path.area : '') + (path.teil ? ' › ' + path.teil : '');
		}

		function kinds(d) {
			var type = deedType(d);
			return type && String(type).trim() ? String(type).trim() : null;
		}
		var kindValues = [];
		var kindSeen = {};
		deeds.forEach(function (d) {
			var kind = kinds(d);
			if (kind && !kindSeen[kind]) { kindSeen[kind] = true; kindValues.push({ value: kind, label: kind }); }
		});
		kindValues.sort(function (a, b) { return MQL_SORT.compare(a.label, b.label); });

		// The three kinds the deed view on the map offers: virtue, title and
		// LOTRO points. Nothing beyond what that view evidences.
		function rewardKinds(d) {
			var out = {};
			(d.rw || []).forEach(function (entry) {
				var art = entry && entry[0];
				if (art === 'v') { out.v = true; }
				else if (art === 't') { out.t = true; }
			});
			if (Number(d.lp) > 0) { out.lp = true; }
			return out;
		}
		var rewardSeen = {};
		deeds.forEach(function (d) { Object.keys(rewardKinds(d)).forEach(function (k) { rewardSeen[k] = true; }); });
		var rewardValues = ['v', 't', 'lp'].filter(function (k) { return rewardSeen[k]; })
			.map(function (k) { return { value: k, label: w.rewardKinds[k] }; });

		function matches(row, state, except) {
			var q = fold(state.q || '');
			if (q && !searchIndex.get(row).includes(q)) { return false; }
			if (except !== 'status' && state.filters.status && state.filters.status !== 'all') {
				if (progressState(row) !== state.filters.status) { return false; }
			}
			if (except !== 'kind' && state.filters.kind && state.filters.kind.length) {
				if (!state.filters.kind.includes(kinds(row))) { return false; }
			}
			if (except !== 'reward' && state.filters.reward && state.filters.reward.length) {
				var haben = rewardKinds(row);
				if (!state.filters.reward.some(function (k) { return !!haben[k]; })) { return false; }
			}
			if (except !== 'geography' && state.filters.geography && state.filters.geography.length) {
				var treffer = state.filters.geography.some(function (rawPath) {
					var path = geoPfad(rawPath) || rawPath;
					if (!validPath(path)) { return false; }
					if (explicitPlace(row)) {
						return placesOf(row).some(function (labels) {
							if ((labels[0] || '') !== path.region) { return false; }
							if (path.area && (labels[1] || '') !== path.area) { return false; }
							if (!path.teil) { return true; }
							var rest = labels.slice(2).join(' › ');
							return rest === path.teil || rest.indexOf(path.teil + ' › ') === 0;
						});
					}
					var namen = [row.r, row.z, row.u].filter(Boolean);
					if (namen[0] !== path.region) { return false; }
					if (path.area && namen[1] !== path.area) { return false; }
					if (path.teil) {
						var rest = path.teil.split(' › ');
						return rest.every(function (teil, i) { return namen[2 + i] === teil; });
					}
					return true;
				});
				if (!treffer) { return false; }
			}
			return true;
		}

		var statusGroup = { id:'status', kind:'single', label:progress.progress,
			available:function () { return hasProgress; },
			options:[{value:'all',label:progress.all,keepVisible:true},
				{value:'open',label:progress.open,keepVisible:true},
				{value:'running',label:progress.running,keepVisible:true},
				{value:'done',label:progress.done,keepVisible:true}] };
		var groups = [
			statusGroup,
			{ id:'geography', kind:'tree', label:w.geography, options:geoOptions, validatePath:validPath, pathLabel:pathLabel, exclusivePaths:true },
			{ id:'kind', kind:'multi', label:w.kind, options:kindValues },
			{ id:'reward', kind:'multi', label:w.reward, options:rewardValues }
		];
		var defaults = function () { return { q:'', filters:{status:'all',geography:[],kind:[],reward:[]}, sort:'name', sortDir:'asc', pagination:{kind:'limit',limit:50} }; };
		var fields = [{param:'q',path:['q']}];
		groups.forEach(function (group) {
			if (group.kind === 'tree') {
				fields.push({param:'gebiet',path:['filters',group.id],type:'multi',encode:function (v) { return v.map(JSON.stringify); },decode:function (v) { return v.map(function (x) { try { return JSON.parse(x); } catch (e) { return null; } }).filter(Boolean); }});
			} else {
				fields.push({param:group.id,path:['filters',group.id],type:group.kind === 'single' ? 'text' : 'multi',omit:group.kind === 'single' ? 'all' : undefined});
			}
		});
		var baseCodec = window.MQL_FILTERADAPTER.codec(fields, defaults);
		var config = {
			area:'karten-tatenfinder', lang:lang, labels:Object.assign({},w), rootUrl:location.origin+location.pathname, groups:groups,
			search:{submit:'debounce',debounceMs:180},
			sort:{keys:['name'],ersteRichtung:{name:'asc'},options:[]},
			pagination:{kind:'limit',size:50},
			defaults:defaults,
			urlCodec:{
				decode:function (url) {
					var parsed = baseCodec.decode(url);
					if (parsed.state.filters && Array.isArray(parsed.state.filters.geography)) {
						parsed.state.filters.geography = parsed.state.filters.geography
							.map(geoPfad).filter(Boolean);
					}
					return parsed;
				},
				encode:baseCodec.encode
			}
		};
		function legacyRender(result, target) {
			target.replaceChildren();
			if (!result.payload.length) {
				var empty = document.createElement('li'); empty.className = 'finder-keine-treffer'; empty.textContent = w.noResults;
				target.appendChild(empty); return;
			}
			result.payload.forEach(function (d) {
				var li = document.createElement('li'), button = document.createElement('button'), name = document.createElement('strong'), meta = document.createElement('small');
				button.type = 'button'; button.className = 'finder-treffer'; name.textContent = d.n;
				var details = [kinds(d), placeMeta(d)].filter(Boolean);
				meta.textContent = details.join(' · ');
				button.append(name, meta);
				button.addEventListener('click', function () { selectDeed(d); });
				li.appendChild(button); target.appendChild(li);
			});
		}
		var adapter = window.MQL_FILTERADAPTER.client({
			rows:deeds, id:function (d) { return String(d.i); }, matches:matches,
			compare:function (a, b, sort, dir) {
				var richtung = dir === 'desc' ? -1 : 1;
				return (MQL_SORT.compare(a.n, b.n) || String(a.i).localeCompare(String(b.i))) * richtung;
			},
			facets:function (all, state) {
				var result = {};
				groups.forEach(function (group) {
					if (!group.options) { return; }
					var options = [];
					(function collect(items) { items.forEach(function (option) { options.push(option); if (option.children) { collect(option.children); } }); })(group.options);
					var candidates = all.filter(function (row) { return matches(row, state, group.id); });
					if (group.kind === 'tree') {
						var zaehler = {};
						candidates.forEach(function (row) {
							Object.keys(zeilenPfade(placesOf(row))).forEach(function (key) {
								zaehler[key] = (zaehler[key] || 0) + 1;
							});
						});
						result[group.id] = options.map(function (option) {
							var value = option.path;
							return { value:value, count: zaehler[pfadSchluessel(value)] || 0 };
						});
						return;
					}
					result[group.id] = options.map(function (option) {
						var value = group.kind === 'tree' ? option.path : option.value;
						var kopie = Object.assign({}, state.filters);
						kopie[group.id] = [value];
						return { value:value, count:candidates.filter(function (row) {
							return matches(row, { q:state.q, filters:kopie });
						}).length };
					});
				});
				return result;
			},
			renderResults:function (result, target) {
				target.replaceChildren();
				var rowUI = window.MQL_TREFFERZEILE, TBL = window.MQL_TABELLE;
				if (!TBL || !rowUI) { legacyRender(result, target); return; }
				var spalten = [{label:w.name,sortierung:'name'},{label:w.kind},{label:w.reward,breite:'14ch'}];
				if (hasProgress) { spalten.push({label:progress.progress,breite:'18ch'}); }
				var bau = TBL.bauen(target, spalten, {key:result.state.sort,dir:result.state.sortDir});
				if (!result.payload.length) {
					var leer = document.createElement('tr'); leer.setAttribute('role','row');
					var zelle = document.createElement('td'); zelle.setAttribute('role','cell'); zelle.colSpan = spalten.length; zelle.textContent = w.noResults;
					leer.appendChild(zelle); bau.koerper.appendChild(leer); return;
				}
				result.payload.forEach(function (d) {
					var zeile = document.createElement('button');
					zeile.type = 'button'; zeile.className = 'gs-zeile'; zeile.addEventListener('click', function () { selectDeed(d); });
					zeile.appendChild(rowUI.entityIcon('tat'));
					var titel = document.createElement('span'); titel.className = 'gs-name'; titel.textContent = String(d.n || '').replace(/^\.\s+/, ''); zeile.appendChild(titel);
					var meta = placeMeta(d);
					if (meta) { var m = document.createElement('span'); m.className = 'gs-meta'; m.textContent = meta; zeile.appendChild(m); }
					var belohnung = rewardValues.filter(function (k) { return rewardKinds(d)[k.value]; }).map(function (k) { return k.label; }).join(', ');
					var zellen = [zeile, kinds(d) || '', belohnung];
					if (hasProgress) {
						// Same control as the deed rows elsewhere: the filter narrows,
						// the row still reports what the character has done.
						var huelle = document.createElement('span'); huelle.className = 'mql-row-progress';
						var stand = progressState(d);
						var control = window.MQL_STATUS_UI && window.MQL_STATUS_UI.create('deeds', d.i, null, 'questfinder',
							{done:'fertig',running:'laufend',open:'offen'}[stand] || null);
						if (control) { huelle.appendChild(control); }
						zellen.push(huelle);
					}
					bau.koerper.appendChild(TBL.zeile(spalten, zellen));
				});
			}
		});
		var controller = window.MQL_FILTER_UI.mount(root, {config:config, adapter:adapter});
		controller.ownedParams = baseCodec.ownedParams;
		if (window.addEventListener) {
			window.addEventListener('mql-status', function () {
				refreshProgress();
				statusGroup.options = statusGroup.options;
				if (controller && controller.setCharacterContext) { controller.setCharacterContext(null); }
			});
		}
		return controller;
	}
	window.MQL_KARTEN_TATENFILTER = { mount: mount };
})();
