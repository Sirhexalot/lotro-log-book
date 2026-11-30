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

  const stage = document.getElementById('stage');
  const box = document.getElementById('quest-layer');
  const popup = document.getElementById('quest-popup');
  const countsEl = document.getElementById('quest-counts');
  const questsToggle = document.getElementById('layer-quests');
  const objectivesToggle = document.getElementById('layer-objectives');
  const deedsToggle = document.getElementById('layer-deeds');

  let counts = new Map();
  let data = null;
  let dataArea = 0;
  let dataToken = 0;
  let pendingFocus = null;
  const cache = new Map();

  const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
  const label = (kind) => (kind === 'deed' ? 'Tat' : 'Aufgabe');
  const typeLabel = (type) =>
    type === 'giver' ? 'Geber' : type === 'objective' ? 'Ziel' : type === 'deed' ? 'Standort' : 'Ort';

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

  function updateCounts() {
    const current = state();
    if (!current || !current.area) {
      countsEl.textContent = '…';
      return;
    }
    const known = counts.get(current.area.id);
    const quests = data && String(dataArea) === String(current.area.id) ? data.quests.length : known ? known.quests : 0;
    const deeds = data && String(dataArea) === String(current.area.id) ? data.deeds.length : known ? known.deeds : 0;
    countsEl.textContent = `${quests} Aufgaben · ${deeds} Taten`;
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
      updateCounts();
      resolveFocus();
      refresh();
    } catch {
      if (token !== dataToken) return;
      data = null;
      dataArea = 0;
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
    return null;
  }

  function pointsFrom(payload) {
    const current = state();
    if (!current || !current.area) return [];
    const area = current.area;
    const inFrame = (lat, lon) =>
      Number.isFinite(lat) && Number.isFinite(lon) && lat >= area.south && lat <= area.north && lon >= area.west && lon <= area.east;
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
        if (quest.gt) add(quest, 'quest', 'giver', quest.gt);
      }
    }
    if (objectivesToggle.checked) {
      for (const quest of payload.quests || []) {
        if (!Array.isArray(quest.t)) continue;
        for (const point of quest.t) add(quest, 'quest', 'objective', point);
      }
    }
    if (deedsToggle.checked) {
      for (const deed of payload.deeds || []) {
        if (!Array.isArray(deed.t)) continue;
        for (const point of deed.t) add(deed, 'deed', 'deed', point);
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

    const title = document.createElement('strong');
    title.textContent = points.length === 1 ? points[0].name : `${points.length} Einträge`;
    popup.appendChild(title);

    const list = document.createElement('div');
    list.className = 'quest-popup-list';
    const showName = points.length > 1;
    for (const point of points.slice(0, 8)) list.appendChild(popupRow(point, showName));
    popup.appendChild(list);
    if (points.length > 8) {
      const more = document.createElement('p');
      more.className = 'quest-popup-more';
      more.textContent = `… und ${points.length - 8} weitere`;
      popup.appendChild(more);
    }

    popup.hidden = false;
    const width = 300;
    const height = Math.min(300, 64 + Math.min(points.length, 8) * 56);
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
    window.addEventListener('mql:area', (event) => loadAreaData(event.detail.area));
    window.addEventListener('mql:view', refresh);
    const current = state();
    if (current && current.area) loadAreaData(current.area);
    handleDeepLink();
  }

  stage.addEventListener('pointerdown', (event) => {
    if (!event.target.closest('#quest-popup, .quest-dot, .quest-cluster')) hidePopup();
  });

  questsToggle.addEventListener('change', refresh);
  objectivesToggle.addEventListener('change', refresh);
  deedsToggle.addEventListener('change', refresh);

  if (window.MQL_PROTOTYP_READY && window.MQL_PROTOTYP) {
    start();
  } else {
    window.addEventListener('mql:ready', start, { once: true });
  }
})();
