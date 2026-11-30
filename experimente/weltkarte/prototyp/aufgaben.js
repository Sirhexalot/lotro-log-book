(() => {
  'use strict';

  const params = new URLSearchParams(location.search);
  const requestedLanguage = (params.get('lang') || 'de').toLowerCase();
  const LANG = ['de', 'en', 'fr'].includes(requestedLanguage) ? requestedLanguage : 'de';
  const BASE = (params.get('basis') || 'https://llb.sirhexalot.de').replace(/\/+$/, '');
  const detailPaths = {
    quest: { de: 'aufgabe', en: 'quest', fr: 'quete' },
    deed: { de: 'tat', en: 'deed', fr: 'prouesse' },
  };
  const REWARD_LABELS = { i: 'Gegenstand', v: 'Tugend', t: 'Titel', tr: 'Weiteres' };

  const stage = document.getElementById('stage');
  const box = document.getElementById('quest-layer');
  const popup = document.getElementById('quest-popup');
  const countsEl = document.getElementById('quest-counts');
  const questsToggle = document.getElementById('layer-quests');
  const objectivesToggle = document.getElementById('layer-objectives');
  const deedsToggle = document.getElementById('layer-deeds');
  const filterButton = document.getElementById('filter-button');
  const filterCount = document.getElementById('filter-count');
  const filterPanel = document.getElementById('filter-panel');
  const filterClose = document.getElementById('filter-close');
  const filterReset = document.getElementById('filter-reset');
  const levelMin = document.getElementById('level-min');
  const levelMax = document.getElementById('level-max');
  const filterSearch = document.getElementById('filter-search');
  const groupThemes = document.getElementById('group-themes');
  const groupClasses = document.getElementById('group-classes');
  const groupOrigins = document.getElementById('group-origins');
  const groupRewards = document.getElementById('group-rewards');
  const optionsThemes = document.getElementById('options-themes');
  const optionsClasses = document.getElementById('options-classes');
  const optionsOrigins = document.getElementById('options-origins');
  const optionsRewards = document.getElementById('options-rewards');

  let counts = new Map();
  let data = null;
  let dataArea = 0;
  let dataToken = 0;
  let pendingFocus = null;
  let searchTimer = null;
  let levelTimer = null;
  const cache = new Map();
  const filters = {
    min: null,
    max: null,
    themes: new Set(),
    classes: new Set(),
    origins: new Set(),
    rewards: new Set(),
    query: '',
  };

  const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
  const label = (kind) => (kind === 'deed' ? 'Tat' : 'Aufgabe');
  const typeLabel = (type) =>
    type === 'giver'
      ? 'Geber'
      : type === 'objective'
        ? 'Ziel'
        : type === 'deed'
          ? 'Standort'
          : type === 'hunt'
            ? 'Jagdort'
            : type === 'related'
              ? 'Aufgabenort'
              : 'Ort';
  const themeOf = (entry) => (entry.tp && entry.tp[0] ? entry.tp[0][1] : '');
  const classOf = (entry) => (entry.tp && entry.tp[1] ? entry.tp[1][1] : '');
  const isClass = (entry) => themeOf(entry) === 'Klassenaufgaben';
  const isOrigin = (entry) => themeOf(entry) === 'Herkunftsaufgaben';
  const levelOf = (entry) => {
    const level = Number(entry.l);
    return Number.isFinite(level) && level > 0 ? level : null;
  };
  const rewardTypes = (entry) =>
    new Set((Array.isArray(entry.rw) ? entry.rw : []).map((row) => String(row[0] || '')).filter(Boolean));

  function state() {
    return window.MQL_PROTOTYP ? window.MQL_PROTOTYP.state() : null;
  }

  function detailLink(kind, id) {
    return `${BASE}/${LANG}/${detailPaths[kind][LANG]}/${encodeURIComponent(id)}/`;
  }

  function mapLink(kind, id) {
    const query = kind === 'deed' ? `art=taten&id=${encodeURIComponent(id)}` : `id=${encodeURIComponent(id)}`;
    return `${BASE}/${LANG}/karte/?${query}`;
  }

  function filterActive() {
    return (
      filters.min != null ||
      filters.max != null ||
      filters.themes.size > 0 ||
      filters.classes.size > 0 ||
      filters.origins.size > 0 ||
      filters.rewards.size > 0 ||
      filters.query !== ''
    );
  }

  function filterGroupCount() {
    let count = 0;
    if (filters.min != null || filters.max != null) count += 1;
    if (filters.themes.size) count += 1;
    if (filters.classes.size) count += 1;
    if (filters.origins.size) count += 1;
    if (filters.rewards.size) count += 1;
    if (filters.query) count += 1;
    return count;
  }

  function updateFilterButton() {
    const count = filterGroupCount();
    filterCount.textContent = count ? ` · ${count}` : '';
  }

  function matches(entry, kind, skip) {
    if (skip !== 'level' && (filters.min != null || filters.max != null)) {
      const level = levelOf(entry);
      if (level == null) return false;
      if (filters.min != null && level < filters.min) return false;
      if (filters.max != null && level > filters.max) return false;
    }
    if (kind === 'quest') {
      if (skip !== 'themes' && filters.themes.size) {
        if (!filters.themes.has(themeOf(entry))) return false;
      }
      if (skip !== 'classes' && filters.classes.size) {
        if (!isClass(entry) || !filters.classes.has(classOf(entry))) return false;
      }
      if (skip !== 'origins' && filters.origins.size) {
        if (!isOrigin(entry) || !filters.origins.has(classOf(entry))) return false;
      }
    } else if (filters.themes.size || filters.classes.size || filters.origins.size) {
      return false;
    }
    if (skip !== 'rewards' && filters.rewards.size) {
      const types = rewardTypes(entry);
      if (![...filters.rewards].some((type) => types.has(type))) return false;
    }
    if (skip !== 'query' && filters.query) {
      const haystack = `${entry.n || ''} ${entry.g || ''} ${entry.a || ''} ${entry.z || ''}`.toLowerCase();
      if (!haystack.includes(filters.query)) return false;
    }
    return true;
  }

  function updateCounts() {
    const current = state();
    if (!current || !current.area) {
      countsEl.textContent = '…';
      return;
    }
    if (data && String(dataArea) === String(current.area.id)) {
      const totalQuests = data.quests.length;
      const totalDeeds = data.deeds.length;
      if (filterActive()) {
        const quests = data.quests.filter((entry) => matches(entry, 'quest')).length;
        const deeds = data.deeds.filter((entry) => matches(entry, 'deed')).length;
        countsEl.textContent = `${quests} / ${totalQuests} Aufgaben · ${deeds} / ${totalDeeds} Taten`;
      } else {
        countsEl.textContent = `${totalQuests} Aufgaben · ${totalDeeds} Taten`;
      }
      return;
    }
    const known = counts.get(current.area.id);
    countsEl.textContent = known ? `${known.quests} Aufgaben · ${known.deeds} Taten` : '…';
  }

  async function loadCounts() {
    try {
      const response = await fetch('/data/counts.json');
      if (!response.ok) return;
      const list = await response.json();
      counts = new Map(list.map((row) => [row.id, row]));
      updateCounts();
    } catch {
      /* The counts are an enhancement, not a requirement. */
    }
  }

  async function loadAreaData(area) {
    if (!area) return;
    const token = ++dataToken;
    if (cache.has(area.id)) {
      data = cache.get(area.id);
      dataArea = area.id;
      renderFilterOptions();
      updateFilterButton();
      updateCounts();
      resolveFocus();
      refresh();
      return;
    }
    countsEl.textContent = 'Lade Aufgaben …';
    try {
      const response = await fetch(`/data/area/${area.id}`);
      if (!response.ok) throw new Error(String(response.status));
      const payload = await response.json();
      if (token !== dataToken) return;
      cache.set(area.id, payload);
      data = payload;
      dataArea = area.id;
      renderFilterOptions();
      updateFilterButton();
      updateCounts();
      resolveFocus();
      refresh();
    } catch {
      if (token !== dataToken) return;
      data = null;
      dataArea = 0;
      renderFilterOptions();
      updateFilterButton();
      updateCounts();
      refresh();
    }
  }

  function makePoint(entry, kind, type, lat, lon, noPlace = false) {
    return {
      id: String(entry.i || ''),
      kind,
      type,
      lat: Number(lat),
      lon: Number(lon),
      name: entry.n || '',
      level: entry.l || '',
      area: entry.z || '',
      noPlace,
    };
  }

  function firstPoint(entry, kind) {
    if (kind === 'quest' && Array.isArray(entry.gt) && entry.gt.length >= 3) {
      return { point: entry.gt, type: 'giver' };
    }
    if (Array.isArray(entry.t) && entry.t.length) {
      return { point: entry.t[0], type: kind === 'deed' ? 'deed' : 'objective' };
    }
    if (kind === 'deed' && Array.isArray(entry.h) && entry.h.length) {
      return { point: entry.h[0], type: 'hunt' };
    }
    if (kind === 'deed' && Array.isArray(entry.hz) && entry.hz.length) {
      return { point: entry.hz[0], type: 'related' };
    }
    return null;
  }

  function pointsFrom(payload) {
    const current = state();
    if (!current || !current.area) return [];
    const area = current.area;
    const inFrame = (lat, lon) =>
      Number.isFinite(lat) &&
      Number.isFinite(lon) &&
      lat >= area.south &&
      lat <= area.north &&
      lon >= area.west &&
      lon <= area.east;
    const points = [];
    const seen = new Set();
    const add = (entry, kind, type, point) => {
      if (!Array.isArray(point) || point.length < 3) return;
      const lat = Number(point[1]);
      const lon = Number(point[2]);
      if (!inFrame(lat, lon)) return;
      const key = `${kind}:${entry.i}:${type}:${lat.toFixed(4)}:${lon.toFixed(4)}`;
      if (seen.has(key)) return;
      seen.add(key);
      points.push(makePoint(entry, kind, type, lat, lon));
    };

    if (questsToggle.checked) {
      for (const quest of payload.quests || []) {
        if (!matches(quest, 'quest')) continue;
        if (quest.gt) add(quest, 'quest', 'giver', quest.gt);
      }
    }
    if (objectivesToggle.checked) {
      for (const quest of payload.quests || []) {
        if (!matches(quest, 'quest')) continue;
        if (!Array.isArray(quest.t)) continue;
        for (const point of quest.t) add(quest, 'quest', 'objective', point);
      }
    }
    if (deedsToggle.checked) {
      for (const deed of payload.deeds || []) {
        if (!matches(deed, 'deed')) continue;
        for (const point of deed.t || []) add(deed, 'deed', 'deed', point);
        for (const point of deed.h || []) add(deed, 'deed', 'hunt', point);
        for (const point of deed.hz || []) add(deed, 'deed', 'related', point);
      }
    }
    return points;
  }

  function screenPoint(point, current) {
    const area = current.area;
    return {
      sx: current.x + ((point.lon - area.west) / (area.east - area.west)) * current.worldW * current.scale,
      sy: current.y + ((area.north - point.lat) / (area.north - area.south)) * current.worldH * current.scale,
    };
  }

  function refresh() {
    hidePopup();
    box.replaceChildren();
    const current = state();
    if (!current || !current.area || !data) {
      updateCounts();
      return;
    }
    const zoom = current.scale / current.minScale;
    if (zoom < 1.4) {
      updateCounts();
      return;
    }
    const points = pointsFrom(data).map((point) => ({ ...point, ...screenPoint(point, current) }));
    const visible = points.filter(
      (point) =>
        point.sx > -40 &&
        point.sy > -40 &&
        point.sx < stage.clientWidth + 40 &&
        point.sy < stage.clientHeight + 40,
    );
    if (!visible.length) {
      updateCounts();
      return;
    }

    const cell = zoom < 2.6 ? 56 : 14;
    const groups = new Map();
    for (const point of visible) {
      const key = `${Math.floor(point.sx / cell)}:${Math.floor(point.sy / cell)}`;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(point);
    }

    const fragment = document.createDocumentFragment();
    for (const group of groups.values()) {
      const sx = group.reduce((sum, point) => sum + point.sx, 0) / group.length;
      const sy = group.reduce((sum, point) => sum + point.sy, 0) / group.length;
      const lat = group.reduce((sum, point) => sum + point.lat, 0) / group.length;
      const lon = group.reduce((sum, point) => sum + point.lon, 0) / group.length;
      const element = document.createElement('button');
      element.type = 'button';
      element.dataset.noDrag = '1';
      element.style.left = `${sx}px`;
      element.style.top = `${sy}px`;
      if (group.length > 1) {
        element.className = 'quest-cluster';
        element.textContent = String(group.length);
        element.setAttribute('aria-label', `${group.length} Einträge`);
        element.addEventListener('click', (event) => {
          event.stopPropagation();
          if (zoom >= 2.6) {
            openPopup(group, sx, sy);
          } else {
            window.MQL_PROTOTYP.focus(lat, lon, Math.min(3.6, zoom * 1.8));
          }
        });
      } else {
        const point = group[0];
        element.className = `quest-dot ${point.type}`;
        element.setAttribute('aria-label', `${point.name}, ${label(point.kind)}, ${typeLabel(point.type)}`);
        element.addEventListener('click', (event) => {
          event.stopPropagation();
          openPopup(group, sx, sy);
        });
      }
      fragment.appendChild(element);
    }
    box.appendChild(fragment);
    updateCounts();
  }

  function hidePopup() {
    popup.hidden = true;
    popup.replaceChildren();
  }

  function renderGroup(container, group, options, selected) {
    const merged = new Map(options.map((option) => [option.value, option]));
    for (const value of selected) {
      if (!merged.has(value)) merged.set(value, { value, label: value, count: 0 });
    }
    const list = [...merged.values()].sort(
      (a, b) => b.count - a.count || a.label.localeCompare(b.label, 'de'),
    );
    container.replaceChildren();
    group.hidden = list.length === 0;
    for (const option of list) {
      const row = document.createElement('label');
      row.className = 'filter-option';
      if (option.count === 0 && !selected.has(option.value)) row.dataset.leer = '1';
      const input = document.createElement('input');
      input.type = 'checkbox';
      input.value = option.value;
      input.checked = selected.has(option.value);
      input.addEventListener('change', () => {
        if (input.checked) selected.add(option.value);
        else selected.delete(option.value);
        onFilterChange();
      });
      const text = document.createElement('span');
      text.className = 'filter-label';
      text.textContent = option.label;
      text.title = option.label;
      const number = document.createElement('span');
      number.className = 'filter-number';
      number.textContent = String(option.count);
      row.append(input, text, number);
      container.appendChild(row);
    }
  }

  function renderFilterOptions() {
    if (!data) {
      groupThemes.hidden = true;
      groupClasses.hidden = true;
      groupOrigins.hidden = true;
      groupRewards.hidden = true;
      return;
    }

    const themes = new Map();
    for (const quest of data.quests) {
      const theme = themeOf(quest);
      if (theme) themes.set(theme, 0);
    }
    for (const quest of data.quests) {
      if (!matches(quest, 'quest', 'themes')) continue;
      const theme = themeOf(quest);
      if (theme) themes.set(theme, (themes.get(theme) || 0) + 1);
    }
    renderGroup(
      optionsThemes,
      groupThemes,
      [...themes].map(([value, count]) => ({ value, label: value, count })),
      filters.themes,
    );

    const classes = new Map();
    for (const quest of data.quests) {
      if (!isClass(quest)) continue;
      classes.set(classOf(quest), 0);
    }
    for (const quest of data.quests) {
      if (!isClass(quest) || !matches(quest, 'quest', 'classes')) continue;
      classes.set(classOf(quest), (classes.get(classOf(quest)) || 0) + 1);
    }
    renderGroup(
      optionsClasses,
      groupClasses,
      [...classes].map(([value, count]) => ({ value, label: value, count })),
      filters.classes,
    );

    const origins = new Map();
    for (const quest of data.quests) {
      if (!isOrigin(quest)) continue;
      origins.set(classOf(quest), 0);
    }
    for (const quest of data.quests) {
      if (!isOrigin(quest) || !matches(quest, 'quest', 'origins')) continue;
      origins.set(classOf(quest), (origins.get(classOf(quest)) || 0) + 1);
    }
    renderGroup(
      optionsOrigins,
      groupOrigins,
      [...origins].map(([value, count]) => ({ value, label: value, count })),
      filters.origins,
    );

    const rewards = new Map(Object.entries(REWARD_LABELS).map(([value, labelText]) => [value, { value, label: labelText, count: 0 }]));
    for (const quest of data.quests) {
      if (!matches(quest, 'quest', 'rewards')) continue;
      for (const type of rewardTypes(quest)) {
        if (rewards.has(type)) rewards.get(type).count += 1;
      }
    }
    for (const deed of data.deeds) {
      if (!matches(deed, 'deed', 'rewards')) continue;
      for (const type of rewardTypes(deed)) {
        if (rewards.has(type)) rewards.get(type).count += 1;
      }
    }
    renderGroup(optionsRewards, groupRewards, [...rewards.values()], filters.rewards);
  }

  function onFilterChange() {
    filters.query = (filterSearch.value || '').trim().toLowerCase();
    renderFilterOptions();
    updateFilterButton();
    updateCounts();
    writeFilters();
    refresh();
  }

  function readFilters() {
    const min = Number(params.get('stufe_von'));
    const max = Number(params.get('stufe_bis'));
    if (Number.isFinite(min) && min > 0) filters.min = clamp(Math.round(min), 1, 160);
    if (Number.isFinite(max) && max > 0) filters.max = clamp(Math.round(max), 1, 160);
    filters.themes = new Set(params.getAll('thema'));
    filters.classes = new Set(params.getAll('klasse'));
    filters.origins = new Set(params.getAll('herkunft'));
    filters.rewards = new Set(params.getAll('belohnung'));
    filters.query = (params.get('q') || '').trim().toLowerCase();
    if (levelMin) levelMin.value = filters.min == null ? '' : String(filters.min);
    if (levelMax) levelMax.value = filters.max == null ? '' : String(filters.max);
    if (filterSearch) filterSearch.value = params.get('q') || '';
  }

  function writeFilters() {
    const next = new URLSearchParams(location.search);
    for (const key of ['stufe_von', 'stufe_bis', 'q', 'thema', 'klasse', 'herkunft', 'belohnung']) {
      next.delete(key);
    }
    if (filters.min != null) next.set('stufe_von', String(filters.min));
    if (filters.max != null) next.set('stufe_bis', String(filters.max));
    if (filters.query) next.set('q', filters.query);
    for (const value of filters.themes) next.append('thema', value);
    for (const value of filters.classes) next.append('klasse', value);
    for (const value of filters.origins) next.append('herkunft', value);
    for (const value of filters.rewards) next.append('belohnung', value);
    const search = next.toString();
    history.replaceState(null, '', `${location.pathname}${search ? `?${search}` : ''}${location.hash}`);
  }

  function readLevels() {
    const min = levelMin.value === '' ? null : clamp(Math.round(Number(levelMin.value)), 1, 160);
    const max = levelMax.value === '' ? null : clamp(Math.round(Number(levelMax.value)), 1, 160);
    filters.min = Number.isFinite(min) ? min : null;
    filters.max = Number.isFinite(max) ? max : null;
    onFilterChange();
  }

  function resetFilters() {
    filters.min = null;
    filters.max = null;
    filters.themes.clear();
    filters.classes.clear();
    filters.origins.clear();
    filters.rewards.clear();
    filters.query = '';
    levelMin.value = '';
    levelMax.value = '';
    filterSearch.value = '';
    onFilterChange();
  }

  function toggleFilter(open) {
    const next = open === undefined ? filterPanel.hidden : open;
    filterPanel.hidden = !next;
    filterButton.setAttribute('aria-expanded', String(next));
  }

  function popupRow(point, showName) {
    const row = document.createElement('div');
    row.className = 'quest-popup-row';
    const head = document.createElement('div');
    head.className = 'quest-popup-head';
    if (showName) {
      const name = document.createElement('span');
      name.textContent = point.name;
      head.appendChild(name);
    }
    const meta = document.createElement('span');
    meta.className = 'quest-popup-meta';
    meta.textContent = `${label(point.kind)} · ${typeLabel(point.type)} · Stufe ${point.level || '–'}${
      point.noPlace ? ' · kein belegter Ort' : ''
    }`;
    head.appendChild(meta);
    row.appendChild(head);
    const links = document.createElement('div');
    links.className = 'quest-popup-links';
    const detail = document.createElement('a');
    detail.href = detailLink(point.kind, point.id);
    detail.textContent = 'Details';
    links.appendChild(detail);
    const map = document.createElement('a');
    map.href = mapLink(point.kind, point.id);
    map.textContent = 'Auf Karte';
    links.appendChild(map);
    row.appendChild(links);
    return row;
  }

  function openPopup(points, sx, sy) {
    popup.replaceChildren();
    popup.dataset.noDrag = '1';
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'quest-popup-close';
    close.textContent = '×';
    close.setAttribute('aria-label', 'Schließen');
    close.addEventListener('click', hidePopup);
    popup.appendChild(close);

    const unique = [];
    const seen = new Set();
    for (const point of points) {
      const key = `${point.kind}:${point.id}`;
      if (seen.has(key)) continue;
      seen.add(key);
      unique.push(point);
    }

    const title = document.createElement('strong');
    title.textContent = unique.length === 1 ? unique[0].name : `${unique.length} Einträge`;
    popup.appendChild(title);

    if (points.length > unique.length) {
      const note = document.createElement('p');
      note.className = 'quest-popup-more';
      note.textContent = `${points.length} Punkte an ${unique.length} ${unique.length === 1 ? 'Eintrag' : 'Einträgen'}`;
      popup.appendChild(note);
    }

    const list = document.createElement('div');
    list.className = 'quest-popup-list';
    const showName = unique.length > 1;
    for (const point of unique.slice(0, 8)) list.appendChild(popupRow(point, showName));
    popup.appendChild(list);
    if (unique.length > 8) {
      const more = document.createElement('p');
      more.className = 'quest-popup-more';
      more.textContent = `… und ${unique.length - 8} weitere`;
      popup.appendChild(more);
    }

    popup.hidden = false;
    const width = 300;
    const height = Math.min(300, 64 + Math.min(unique.length, 8) * 56);
    popup.style.left = `${clamp(sx + 12, 12, stage.clientWidth - width - 12)}px`;
    popup.style.top = `${clamp(sy - height / 2, 12, stage.clientHeight - height - 12)}px`;
  }

  function showLookupMiss(id) {
    popup.replaceChildren();
    popup.dataset.noDrag = '1';
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'quest-popup-close';
    close.textContent = '×';
    close.setAttribute('aria-label', 'Schließen');
    close.addEventListener('click', hidePopup);
    popup.appendChild(close);
    const title = document.createElement('strong');
    title.textContent = 'Eintrag nicht im Prototyp';
    popup.appendChild(title);
    const text = document.createElement('p');
    text.className = 'quest-popup-meta';
    text.textContent = 'Dieser Eintrag liegt nicht im Prototyp-Datensatz. Die bestehende Karte kennt ihn.';
    popup.appendChild(text);
    const link = document.createElement('a');
    link.href = `${BASE}/${LANG}/karte/?id=${encodeURIComponent(id)}`;
    link.textContent = 'Auf bestehender Karte öffnen';
    popup.appendChild(link);
    popup.hidden = false;
    popup.style.left = '12px';
    popup.style.top = '12px';
  }

  function showWithoutPlace(entry, kind) {
    const current = state();
    const area = current && current.area;
    const lat = area ? (area.north + area.south) / 2 : 0;
    const lon = area ? (area.east + area.west) / 2 : 0;
    const point = makePoint(entry, kind, 'none', lat, lon, true);
    openPopup([point], stage.clientWidth / 2, stage.clientHeight / 2);
  }

  function resolveFocus() {
    if (!pendingFocus || !data || String(dataArea) !== String(pendingFocus.area)) return;
    const kind = pendingFocus.kind;
    const id = pendingFocus.id;
    const rows = kind === 'deed' ? data.deeds : data.quests;
    const entry = rows.find((row) => String(row.i).toUpperCase() === id);
    if (!entry) {
      pendingFocus = null;
      showLookupMiss(id);
      return;
    }
    if (kind === 'deed') deedsToggle.checked = true;
    else questsToggle.checked = true;
    if (kind === 'quest' && !entry.gt && Array.isArray(entry.t) && entry.t.length) objectivesToggle.checked = true;
    const found = firstPoint(entry, kind);
    pendingFocus = null;
    if (!found) {
      showWithoutPlace(entry, kind);
      return;
    }
    const lat = Number(found.point[1]);
    const lon = Number(found.point[2]);
    const point = makePoint(entry, kind, found.type, lat, lon);
    // The area load schedules a fit on the next animation frame. Wait for it,
    // then centre the requested entry so the fit cannot overwrite the focus.
    setTimeout(() => {
      window.MQL_PROTOTYP.focus(lat, lon, 3.2);
      setTimeout(() => openPopup([point], stage.clientWidth / 2, stage.clientHeight / 2), 60);
    }, 120);
  }

  async function handleDeepLink() {
    const id = (params.get('id') || '').trim().toUpperCase();
    if (!id) return;
    try {
      const response = await fetch(`/data/find/${encodeURIComponent(id)}`);
      if (!response.ok) {
        showLookupMiss(id);
        return;
      }
      const found = await response.json();
      pendingFocus = { ...found, id };
      const current = state();
      if (!current || !current.area) return;
      if (String(current.area.id) !== String(found.area)) {
        window.MQL_PROTOTYP.goToArea(found.area);
      } else {
        loadAreaData(current.area);
        resolveFocus();
      }
    } catch {
      showLookupMiss(id);
    }
  }

  function start() {
    loadCounts();
    updateFilterButton();
    window.addEventListener('mql:area', (event) => loadAreaData(event.detail.area));
    window.addEventListener('mql:view', refresh);
    const current = state();
    if (current && current.area) loadAreaData(current.area);
    handleDeepLink();
  }

  filterButton.addEventListener('click', (event) => {
    event.stopPropagation();
    toggleFilter();
  });
  filterClose.addEventListener('click', () => toggleFilter(false));
  filterReset.addEventListener('click', resetFilters);
  levelMin.addEventListener('input', () => {
    if (levelTimer) clearTimeout(levelTimer);
    levelTimer = setTimeout(readLevels, 250);
  });
  levelMax.addEventListener('input', () => {
    if (levelTimer) clearTimeout(levelTimer);
    levelTimer = setTimeout(readLevels, 250);
  });
  levelMin.addEventListener('change', readLevels);
  levelMax.addEventListener('change', readLevels);
  filterSearch.addEventListener('input', () => {
    if (searchTimer) clearTimeout(searchTimer);
    searchTimer = setTimeout(onFilterChange, 200);
  });
  questsToggle.addEventListener('change', refresh);
  objectivesToggle.addEventListener('change', refresh);
  deedsToggle.addEventListener('change', refresh);

  stage.addEventListener('pointerdown', (event) => {
    if (!filterPanel.hidden && !event.target.closest('#filter-panel')) toggleFilter(false);
    if (!event.target.closest('#quest-popup, .quest-dot, .quest-cluster')) hidePopup();
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      toggleFilter(false);
      hidePopup();
    }
  });

  readFilters();
  if (window.MQL_PROTOTYP_READY && window.MQL_PROTOTYP) {
    start();
  } else {
    window.addEventListener('mql:ready', start, { once: true });
  }
})();
