const ORIGIN_WEST = -146.8;
const ORIGIN_NORTH = -124.4;
const UNIT_PER_TILE = 0.8;
const PX_PER_UNIT = 100;
const MAX_TILE_PX = 420;
const RETIRE_MS = 900;

const stage = document.getElementById('stage');
const world = document.getElementById('world');
const tiles = document.getElementById('tiles');
const drawn = document.getElementById('drawn');
const markerScreen = document.getElementById('marker-screen');
const areaSelect = document.getElementById('area');
const modeEl = document.getElementById('mode');
const zoomEl = document.getElementById('zoom');
const statusEl = document.getElementById('status');
const markerToggle = document.getElementById('markers');

let areas = [];
let allMarkers = [];
let area = null;
let worldW = 0;
let worldH = 0;
let scale = 1;
let minScale = 1;
let maxScale = 1;
let x = 0;
let y = 0;
let markerEls = [];
let tileTimer = null;
let statusTimer = null;
let lastLod = 0;
let prefetchTimer = null;
let resizeTimer = null;
let drawnReady = false;
let wantedKeys = new Set();
const tileEls = new Map();
const preloaded = new Set();

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

async function init() {
  const [areasResponse, markersResponse] = await Promise.all([
    fetch('/data/areas.json').then((response) => response.json()),
    fetch('/data/markers.json').then((response) => response.json()),
  ]);
  areas = areasResponse;
  allMarkers = markersResponse;
  buildAreaSelect();
  const params = new URLSearchParams(location.search);
  const hash = new URLSearchParams(location.hash.replace(/^#/, ''));
  const mapHash = /^#map-(\d+)/.exec(location.hash);
  const wanted =
    Number(params.get('vorkarte')) ||
    (mapHash ? Number(mapHash[1]) : 0) ||
    Number(hash.get('area')) ||
    268448419;
  const direct = areas.find((entry) => entry.id === wanted);
  const child = areas.find((entry) => entry.parent === wanted);
  const initial = direct || child || areas.find((entry) => entry.id === 268448419) || areas[0];
  if (!initial) {
    statusEl.textContent = 'Keine Gebiete';
    return;
  }
  areaSelect.value = String(initial.id);
  loadArea(initial.id);
  window.MQL_PROTOTYP_READY = true;
  window.dispatchEvent(new CustomEvent('mql:ready'));
}

function buildAreaSelect() {
  const groups = new Map();
  for (const entry of areas) {
    if (!groups.has(entry.region_label)) groups.set(entry.region_label, []);
    groups.get(entry.region_label).push(entry);
  }
  for (const [label, entries] of groups) {
    const group = document.createElement('optgroup');
    group.label = label;
    for (const entry of entries) {
      const option = document.createElement('option');
      option.value = String(entry.id);
      option.textContent = entry.name;
      group.appendChild(option);
    }
    areaSelect.appendChild(group);
  }
}

function loadArea(identifier) {
  area = areas.find((entry) => String(entry.id) === String(identifier));
  if (!area) return;
  if (areaSelect.value !== String(area.id)) areaSelect.value = String(area.id);
  worldW = (area.east - area.west) * PX_PER_UNIT;
  worldH = (area.north - area.south) * PX_PER_UNIT;
  world.style.width = `${worldW}px`;
  world.style.height = `${worldH}px`;
  drawnReady = false;
  statusEl.textContent = 'Lade Karte …';
  preloadDrawn(area);
  clearTiles();
  buildMarkers();
  window.dispatchEvent(new CustomEvent('mql:area', { detail: { area } }));
  requestAnimationFrame(() => {
    fit();
    scheduleTiles();
  });
  location.hash = `area=${area.id}`;
}

function preloadDrawn(entry) {
  const source = `/karte/${entry.id}`;
  const image = new Image();
  image.onload = () => {
    if (!area || String(area.id) !== String(entry.id)) return;
    drawn.src = source;
    drawnReady = true;
    apply();
  };
  image.onerror = () => {
    if (!area || String(area.id) !== String(entry.id)) return;
    statusEl.textContent = 'Karte nicht verfügbar';
  };
  image.src = source;
}

function clearTiles() {
  if (tileTimer) clearTimeout(tileTimer);
  if (prefetchTimer) clearTimeout(prefetchTimer);
  for (const tile of tileEls.values()) {
    if (tile.retire) clearTimeout(tile.retire);
    tile.element.remove();
  }
  tileEls.clear();
  wantedKeys = new Set();
}

function buildMarkers() {
  markerScreen.replaceChildren();
  markerEls = [];
  if (!area) return;
  for (const marker of allMarkers) {
    if (String(marker.map) !== String(area.id)) continue;
    const relX = (marker.lon - area.west) / (area.east - area.west);
    const relY = (area.north - marker.lat) / (area.north - area.south);
    if (relX < -0.01 || relX > 1.01 || relY < -0.01 || relY > 1.01) continue;
    const element = document.createElement('div');
    element.className = 'marker';
    element.title = marker.name;
    markerEls.push({ element, wx: relX * worldW, wy: relY * worldH, name: marker.name });
    markerScreen.appendChild(element);
  }
}

function fit() {
  if (!area) return;
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  if (!width || !height) return;
  minScale = Math.min(width / worldW, height / worldH);
  maxScale = Math.max(minScale * 3.2, Math.min(minScale * 8, 5));
  scale = minScale;
  x = (width - worldW * scale) / 2;
  y = (height - worldH * scale) / 2;
  apply();
}

function apply() {
  if (!area) return;
  world.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
  const z = scale / minScale;
  const blend = clamp((z - 1.4) / 1.2, 0, 1);
  drawn.style.opacity = String(1 - blend);
  modeEl.textContent = blend <= 0.01 ? 'Karte' : blend >= 0.99 ? 'Gelände' : 'Übergang';
  zoomEl.textContent = `${z.toFixed(1)}×`;
  markerScreen.style.display = markerToggle.checked ? 'block' : 'none';
  for (const marker of markerEls) {
    const sx = x + marker.wx * scale;
    const sy = y + marker.wy * scale;
    marker.element.style.transform = `translate(${sx}px, ${sy}px)`;
    marker.element.style.display =
      sx < -24 || sy < -24 || sx > stage.clientWidth + 24 || sy > stage.clientHeight + 24 ? 'none' : 'block';
  }
  window.dispatchEvent(
    new CustomEvent('mql:view', {
      detail: { area, scale, minScale, x, y, worldW, worldH },
    }),
  );
  scheduleTiles();
}

function scheduleTiles() {
  if (tileTimer) clearTimeout(tileTimer);
  tileTimer = setTimeout(updateTiles, 60);
}

function chooseLod(pixelsPerUnit) {
  let lod = Math.round(Math.log2(256 / (UNIT_PER_TILE * pixelsPerUnit)));
  return clamp(lod, 0, 8);
}

function ensureTile(key, url, left, top, size) {
  let tile = tileEls.get(key);
  if (tile && tile.retire) {
    clearTimeout(tile.retire);
    tile.retire = null;
  }
  if (!tile) {
    const element = document.createElement('div');
    element.className = 'tile loading';
    element.title = 'Geländekachel';
    const image = new Image();
    tile = { element, image, state: 'loading', retire: null, url };
    image.onload = () => {
      if (tile.state === 'missing') return;
      element.style.backgroundImage = `url("${url}")`;
      element.classList.remove('loading');
      tile.state = 'ok';
    };
    image.onerror = () => {
      element.classList.remove('loading');
      element.classList.add('missing');
      element.style.backgroundImage = '';
      element.title = 'Kein Gelände im Client';
      tile.state = 'missing';
      scheduleStatus();
    };
    image.src = url;
    tiles.appendChild(element);
    tileEls.set(key, tile);
  }
  const node = tile.element;
  node.style.left = `${left}px`;
  node.style.top = `${top}px`;
  // A hair of overlap hides the 1-px seams that fractional CSS scaling
  // leaves between adjacent tiles.
  node.style.width = `${size + 0.75}px`;
  node.style.height = `${size + 0.75}px`;
  return tile;
}

function updateTiles() {
  if (!area || !worldW) return;
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  const pixelsPerUnit = PX_PER_UNIT * scale;
  const lod = chooseLod(pixelsPerUnit);
  const tileUnits = UNIT_PER_TILE * 2 ** lod;

  const west = area.west + (0 - x) / scale / PX_PER_UNIT;
  const east = area.west + (width - x) / scale / PX_PER_UNIT;
  const north = area.north - (0 - y) / scale / PX_PER_UNIT;
  const south = area.north - (height - y) / scale / PX_PER_UNIT;

  const tx0 = Math.floor((west - ORIGIN_WEST) / tileUnits);
  const tx1 = Math.ceil((east - ORIGIN_WEST) / tileUnits) - 1;
  const ty0 = Math.floor((south - ORIGIN_NORTH) / tileUnits);
  const ty1 = Math.ceil((north - ORIGIN_NORTH) / tileUnits) - 1;

  const wanted = new Set();
  for (let ty = ty0; ty <= ty1 && wanted.size < 400; ty += 1) {
    for (let tx = tx0; tx <= tx1 && wanted.size < 400; tx += 1) {
      const key = `${area.region}:${lod}:${ty}:${tx}`;
      wanted.add(key);
      const left = (ORIGIN_WEST + tx * tileUnits - area.west) * PX_PER_UNIT;
      const top = (area.north - (ORIGIN_NORTH + (ty + 1) * tileUnits)) * PX_PER_UNIT;
      const size = tileUnits * PX_PER_UNIT;
      ensureTile(
        key,
        `/gelaende/r${area.region}/${lod}/${ty}_${tx}.webp`,
        left,
        top,
        size,
      );
    }
  }

  wantedKeys = wanted;
  for (const [key, tile] of tileEls) {
    if (wanted.has(key)) continue;
    if (tile.retire) continue;
    tile.retire = setTimeout(() => {
      if (wantedKeys.has(key)) return;
      tile.element.remove();
      tileEls.delete(key);
    }, RETIRE_MS);
  }
  trimTiles();

  lastLod = lod;
  updateStatus();
  schedulePrefetch(lod, west, east, north, south);
}

function scheduleStatus() {
  if (statusTimer) clearTimeout(statusTimer);
  statusTimer = setTimeout(updateStatus, 80);
}

function updateStatus() {
  if (!area) return;
  let missing = 0;
  for (const key of wantedKeys) {
    const tile = tileEls.get(key);
    if (tile && tile.state === 'missing') missing += 1;
  }
  const loading = drawnReady ? '' : ' · Karte lädt';
  statusEl.textContent = wantedKeys.size
    ? `${area.name} · ${wantedKeys.size} Kacheln · LOD ${lastLod}${missing > 0 ? ` · ${missing} Lücken` : ''}${loading}`
    : `${area.name} · kein Gelände in diesem Ausschnitt${loading}`;
}

function trimTiles(limit = 700) {
  if (tileEls.size <= limit) return;
  for (const [key, tile] of tileEls) {
    if (wantedKeys.has(key)) continue;
    if (tile.retire) clearTimeout(tile.retire);
    tile.element.remove();
    tileEls.delete(key);
    if (tileEls.size <= limit) break;
  }
}

function schedulePrefetch(lod, west, east, north, south) {
  if (prefetchTimer) clearTimeout(prefetchTimer);
  prefetchTimer = setTimeout(() => prefetch(lod, west, east, north, south), 500);
}

function prefetch(lod, west, east, north, south) {
  if (!area || document.hidden) return;
  const jobs = [];
  const addRange = (level, w, e, n, s, limit) => {
    const units = UNIT_PER_TILE * 2 ** level;
    const tx0 = Math.floor((w - ORIGIN_WEST) / units);
    const tx1 = Math.ceil((e - ORIGIN_WEST) / units) - 1;
    const ty0 = Math.floor((s - ORIGIN_NORTH) / units);
    const ty1 = Math.ceil((n - ORIGIN_NORTH) / units) - 1;
    for (let ty = ty0; ty <= ty1 && jobs.length < limit; ty += 1) {
      for (let tx = tx0; tx <= tx1 && jobs.length < limit; tx += 1) {
        jobs.push(`/gelaende/r${area.region}/${level}/${ty}_${tx}.webp`);
      }
    }
  };
  const margin = UNIT_PER_TILE * 2 ** lod;
  addRange(lod, west - margin, east + margin, north + margin, south - margin, 24);
  if (lod > 0) addRange(lod - 1, west, east, north, south, 24);
  for (const url of jobs) {
    if (preloaded.has(url)) continue;
    preloaded.add(url);
    const image = new Image();
    image.src = url;
  }
}

function zoomTo(z) {
  if (!area) return;
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  const centerX = (width / 2 - x) / scale;
  const centerY = (height / 2 - y) / scale;
  scale = clamp(minScale * z, minScale, maxScale);
  x = width / 2 - centerX * scale;
  y = height / 2 - centerY * scale;
  apply();
}

function focus(lat, lon, z = 3.2) {
  if (!area) return;
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  const wx = ((lon - area.west) / (area.east - area.west)) * worldW;
  const wy = ((area.north - lat) / (area.north - area.south)) * worldH;
  scale = clamp(minScale * z, minScale, maxScale);
  x = width / 2 - wx * scale;
  y = height / 2 - wy * scale;
  apply();
}

areaSelect.addEventListener('change', () => loadArea(areaSelect.value));
markerToggle.addEventListener('change', apply);
document.querySelector('[data-act="fit"]').addEventListener('click', fit);
document.querySelector('[data-act="map"]').addEventListener('click', () => zoomTo(1));
document.querySelector('[data-act="terrain"]').addEventListener('click', () => zoomTo(3.2));

stage.addEventListener(
  'wheel',
  (event) => {
    if (event.target.closest('[data-no-drag]')) return;
    event.preventDefault();
    const rect = stage.getBoundingClientRect();
    const mx = event.clientX - rect.left;
    const my = event.clientY - rect.top;
    const wx = (mx - x) / scale;
    const wy = (my - y) / scale;
    const next = clamp(scale * (event.deltaY < 0 ? 1.18 : 1 / 1.18), minScale, maxScale);
    x = mx - wx * next;
    y = my - wy * next;
    scale = next;
    apply();
  },
  { passive: false },
);

const pointers = new Map();
let drag = null;
let pinch = null;

stage.addEventListener('pointerdown', (event) => {
  if (event.target.closest('.marker, [data-no-drag]')) return;
  pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  stage.setPointerCapture(event.pointerId);
  if (pointers.size === 1) {
    drag = { x: event.clientX - x, y: event.clientY - y };
    pinch = null;
  } else if (pointers.size === 2) {
    const [first, second] = [...pointers.values()];
    drag = null;
    pinch = { distance: Math.hypot(first.x - second.x, first.y - second.y) };
  }
});

stage.addEventListener('pointermove', (event) => {
  if (!pointers.has(event.pointerId)) return;
  pointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (pinch && pointers.size === 2) {
    const [first, second] = [...pointers.values()];
    const distance = Math.hypot(first.x - second.x, first.y - second.y);
    if (pinch.distance > 0) {
      const rect = stage.getBoundingClientRect();
      const mx = (first.x + second.x) / 2 - rect.left;
      const my = (first.y + second.y) / 2 - rect.top;
      const wx = (mx - x) / scale;
      const wy = (my - y) / scale;
      const next = clamp(scale * (distance / pinch.distance), minScale, maxScale);
      x = mx - wx * next;
      y = my - wy * next;
      scale = next;
      apply();
    }
    pinch.distance = distance;
    return;
  }
  if (!drag) return;
  x = event.clientX - drag.x;
  y = event.clientY - drag.y;
  apply();
});

function endPointer(event) {
  pointers.delete(event.pointerId);
  if (pointers.size === 1) {
    const remaining = [...pointers.values()][0];
    drag = { x: remaining.x - x, y: remaining.y - y };
  } else {
    drag = null;
  }
  if (pointers.size < 2) pinch = null;
}

stage.addEventListener('pointerup', endPointer);
stage.addEventListener('pointercancel', endPointer);
stage.addEventListener('dblclick', fit);
stage.addEventListener('keydown', (event) => {
  if (event.target.closest('input, select, textarea, button, a')) return;
  const z = scale / minScale;
  if (event.key === '+' || event.key === '=') {
    zoomTo(z * 1.25);
    event.preventDefault();
  } else if (event.key === '-') {
    zoomTo(z / 1.25);
    event.preventDefault();
  } else if (event.key === '0') {
    fit();
    event.preventDefault();
  } else if (event.key.startsWith('Arrow')) {
    const step = 80;
    if (event.key === 'ArrowLeft') x += step;
    if (event.key === 'ArrowRight') x -= step;
    if (event.key === 'ArrowUp') y += step;
    if (event.key === 'ArrowDown') y -= step;
    apply();
    event.preventDefault();
  }
});

window.addEventListener('resize', () => {
  if (resizeTimer) clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    if (!area) return;
    minScale = Math.min(stage.clientWidth / worldW, stage.clientHeight / worldH);
    maxScale = Math.max(minScale * 3.2, Math.min(minScale * 8, 5));
    if (scale / minScale < 1.02) {
      fit();
      return;
    }
    scale = clamp(scale, minScale, maxScale);
    apply();
  }, 120);
});

drawn.addEventListener('load', () => {
  drawnReady = true;
  scheduleStatus();
  apply();
});
drawn.addEventListener('error', () => {
  statusEl.textContent = 'Karte nicht verfügbar';
});

window.MQL_PROTOTYP = {
  goToArea: (identifier) => loadArea(identifier),
  focus,
  state: () => ({ area, scale, minScale, x, y, worldW, worldH }),
};

init().catch((error) => {
  statusEl.textContent = `Fehler: ${error.message}`;
});
