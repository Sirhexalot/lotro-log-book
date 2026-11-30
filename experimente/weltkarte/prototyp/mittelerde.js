(() => {
  'use strict';

  const params = new URLSearchParams(location.search);
  const requestedLanguage = (params.get('lang') || 'de').toLowerCase();
  const LANG = ['de', 'en', 'fr'].includes(requestedLanguage) ? requestedLanguage : null;
  const BASIS = params.get('basis');
  const image = document.getElementById('world-image');
  const marks = document.getElementById('region-marks');
  const areaMarks = document.getElementById('area-marks');
  const backButton = document.getElementById('world-back');
  const zoomControls = document.getElementById('map-zoom');
  const zoomLevel = document.getElementById('zoom-level');
  const stage = document.getElementById('world-stage');
  const status = document.getElementById('world-status');
  const panelHint = document.getElementById('region-hint');
  const hintHead = document.getElementById('region-hint-head');
  const quick = document.getElementById('region-quick');
  const content = document.getElementById('region-content');
  const otherSection = document.getElementById('other');
  const otherList = document.getElementById('other-list');

  let world = null;
  let selected = 0;
  let loaded = false;
  let currentView = 'world';
  let zoom = 1;
  let panX = 0;
  let panY = 0;
  let drag = null;

  const sum = (areas, key) => areas.reduce((total, area) => total + (area[key] || 0), 0);

  function clampPan() {
    const bounds = stage.getBoundingClientRect();
    panX = Math.max(-((zoom - 1) * bounds.width) / 2, Math.min(((zoom - 1) * bounds.width) / 2, panX));
    panY = Math.max(-((zoom - 1) * bounds.height) / 2, Math.min(((zoom - 1) * bounds.height) / 2, panY));
  }

  function renderZoom() {
    clampPan();
    image.style.transform = `translate(${panX}px, ${panY}px) scale(${zoom})`;
    areaMarks.style.transform = `translate(${panX}px, ${panY}px) scale(${zoom})`;
    zoomLevel.textContent = `${zoom.toFixed(1)}×`;
    stage.dataset.zoomed = String(zoom > 1);
  }

  function setZoom(next, clientX, clientY) {
    const previous = zoom;
    zoom = Math.max(1, Math.min(4, Math.round(next * 10) / 10));
    if (clientX != null && clientY != null && zoom !== previous) {
      const bounds = stage.getBoundingClientRect();
      const x = clientX - bounds.left - bounds.width / 2;
      const y = clientY - bounds.top - bounds.height / 2;
      const ratio = zoom / previous;
      panX = x - (x - panX) * ratio;
      panY = y - (y - panY) * ratio;
    }
    renderZoom();
  }

  function fitMap() {
    zoom = 1;
    panX = 0;
    panY = 0;
    renderZoom();
  }

  function areaHref(identifier, withQuests) {
    const query = new URLSearchParams({ vorkarte: String(identifier) });
    if (LANG) query.set('lang', LANG);
    if (BASIS) query.set('basis', BASIS);
    return `${withQuests ? '/aufgaben' : '/'}?${query.toString()}`;
  }

  function areaRows(areas) {
    const list = document.createElement('div');
    list.className = 'area-list';
    for (const area of areas) {
      const row = document.createElement('div');
      row.className = 'area-row';
      const name = document.createElement('a');
      name.className = 'area-name';
      name.href = areaHref(area.id, true);
      name.textContent = area.name;
      const counts = document.createElement('span');
      counts.className = 'area-counts';
      counts.textContent = `${area.quests} Aufgaben · ${area.deeds} Taten`;
      const map = document.createElement('a');
      map.className = 'area-map';
      map.href = areaHref(area.id, false);
      map.textContent = 'nur Karte';
      row.append(name, counts, map);
      list.appendChild(row);
    }
    return list;
  }

  function renderMarks() {
    marks.replaceChildren();
    for (const region of world.regions) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'region-mark';
      button.style.left = `${(region.x / world.width) * 100}%`;
      button.style.top = `${(region.y / world.height) * 100}%`;
      button.dataset.region = String(region.id);
      button.setAttribute('aria-pressed', String(region.id === selected));
      const name = document.createElement('span');
      name.textContent = region.name;
      const count = document.createElement('span');
      count.className = 'count';
      count.textContent = String(region.areas.length);
      button.append(name, count);
      button.addEventListener('click', () => selectRegion(region));
      marks.appendChild(button);
    }
  }

  function renderQuick() {
    quick.replaceChildren();
    for (const region of world.regions) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = `${region.name} (${region.areas.length})`;
      button.addEventListener('click', () => selectRegion(region));
      quick.appendChild(button);
    }
  }

  function renderAreaMarks(region) {
    areaMarks.replaceChildren();
    for (const area of region.children || []) {
      const link = document.createElement('a');
      link.className = 'area-mark';
      link.href = areaHref(area.id, true);
      link.style.left = `${(area.x / 1024) * 100}%`;
      link.style.top = `${(area.y / 768) * 100}%`;
      link.textContent = area.name;
      link.title = `${area.name} öffnen`;
      areaMarks.appendChild(link);
    }
    areaMarks.hidden = !areaMarks.childElementCount;
  }

  function selectRegion(region) {
    selected = region.id;
    currentView = 'region';
    zoomControls.hidden = false;
    zoom = 1;
    panX = 0;
    panY = 0;
    image.alt = region.name;
    image.src = `/karte/${region.id}`;
    renderZoom();
    marks.hidden = true;
    renderAreaMarks(region);
    backButton.hidden = false;
    for (const mark of marks.querySelectorAll('.region-mark')) {
      mark.setAttribute('aria-pressed', String(Number(mark.dataset.region) === region.id));
    }
    hintHead.hidden = true;
    panelHint.hidden = true;
    quick.hidden = true;
    content.hidden = false;
    content.replaceChildren();

    const head = document.createElement('div');
    head.className = 'region-head';
    const title = document.createElement('h2');
    title.textContent = region.name;
    const meta = document.createElement('p');
    meta.className = 'region-meta';
    meta.textContent = `${region.areas.length} Gebiete · ${sum(region.areas, 'quests')} Aufgaben · ${sum(
      region.areas,
      'deeds',
    )} Taten`;
    head.append(title, meta);
    content.appendChild(head);

    const layout = document.createElement('div');
    layout.className = 'region-layout';
    if (region.areas.length) {
      layout.appendChild(areaRows(region.areas));
    } else {
      const empty = document.createElement('p');
      empty.className = 'region-meta';
      empty.textContent = 'Keine benannten Gebiete in dieser Region.';
      layout.appendChild(empty);
    }
    content.appendChild(layout);

    const next = new URLSearchParams(location.search);
    next.set('region', String(region.id));
    history.replaceState(null, '', `${location.pathname}?${next.toString()}`);

    if (window.matchMedia('(max-width: 980px)').matches) {
      document.getElementById('region-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function showWorld() {
    if (!world) return;
    currentView = 'world';
    selected = 0;
    image.alt = 'Mittelerde';
    image.src = world.image;
    fitMap();
    zoomControls.hidden = true;
    marks.hidden = false;
    areaMarks.hidden = true;
    areaMarks.replaceChildren();
    backButton.hidden = true;
    for (const mark of marks.querySelectorAll('.region-mark')) {
      mark.setAttribute('aria-pressed', 'false');
    }
    hintHead.hidden = false;
    panelHint.hidden = false;
    quick.hidden = false;
    content.hidden = true;
    const next = new URLSearchParams(location.search);
    next.delete('region');
    history.replaceState(null, '', `${location.pathname}${next.size ? `?${next.toString()}` : ''}`);
  }

  function renderOther() {
    if (!world.other || !world.other.length) {
      otherSection.hidden = true;
      return;
    }
    otherSection.hidden = false;
    otherList.replaceChildren(areaRows(world.other));
  }

  function onImageLoad() {
    if (loaded) return;
    loaded = true;
    renderMarks();
    renderQuick();
    status.textContent = '';
    const wanted = Number(params.get('region'));
    const found = world.regions.find((region) => region.id === wanted);
    if (found) selectRegion(found);
  }

  async function init() {
    try {
      const response = await fetch('/data/world.json');
      if (!response.ok) throw new Error(String(response.status));
      world = await response.json();
      backButton.addEventListener('click', showWorld);
      document.getElementById('zoom-in').addEventListener('click', () => setZoom(zoom + 0.25));
      document.getElementById('zoom-out').addEventListener('click', () => setZoom(zoom - 0.25));
      document.getElementById('zoom-fit').addEventListener('click', fitMap);
      stage.addEventListener(
        'wheel',
        (event) => {
          if (currentView !== 'region') return;
          event.preventDefault();
          setZoom(zoom + (event.deltaY < 0 ? 0.15 : -0.15), event.clientX, event.clientY);
        },
        { passive: false },
      );
      stage.addEventListener('dblclick', (event) => {
        if (currentView !== 'region' || event.target.closest('button')) return;
        setZoom(zoom + 0.25, event.clientX, event.clientY);
      });
      stage.addEventListener('pointerdown', (event) => {
        if (currentView !== 'region' || zoom <= 1 || event.target.closest('button')) return;
        drag = { x: event.clientX, y: event.clientY, panX, panY };
        stage.dataset.dragging = 'true';
        stage.setPointerCapture(event.pointerId);
      });
      stage.addEventListener('pointermove', (event) => {
        if (!drag) return;
        panX = drag.panX + event.clientX - drag.x;
        panY = drag.panY + event.clientY - drag.y;
        renderZoom();
      });
      const endDrag = () => {
        drag = null;
        stage.dataset.dragging = 'false';
      };
      stage.addEventListener('pointerup', endDrag);
      stage.addEventListener('pointercancel', endDrag);
      window.addEventListener('resize', renderZoom);
      image.addEventListener('load', onImageLoad, { once: true });
      image.addEventListener('error', () => {
        status.textContent = 'Weltkarte nicht verfügbar.';
      });
      image.src = world.image;
      if (image.complete && image.naturalWidth) onImageLoad();
      renderOther();
    } catch {
      status.textContent = 'Weltkarte nicht verfügbar.';
    }
  }

  init();
})();
