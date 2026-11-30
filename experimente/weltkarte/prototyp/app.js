const ORIGIN_WEST = -146.8;
const ORIGIN_NORTH = -124.4;
const UNIT_PER_TILE = 0.8;
const PX_PER_UNIT = 100;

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
const tileEls = new Map();

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

async function init() {
  const [areasResponse, markersResponse] = await Promise.all([
    fetch('/data/areas.json').then((response) => response.json()),
    fetch('/data/markers.json').then((response) => response.json()),
  ]);
  areas = areasResponse;
  allMarkers = markersResponse;
  buildAreaSelect();
  const hash = new URLSearchParams(location.hash.slice(1));
  const wanted = Number(hash.get('area')) || 268448419;
  const initial = areas.find((entry) => entry.id === wanted) || areas[0];
  if (!initial) {
    statusEl.textContent = 'Keine Gebiete';
    return;
  }
  areaSelect.value = String(initial.id);
  loadArea(initial.id);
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
  worldW = (area.east - area.west) * PX_PER_UNIT;
  worldH = (area.north - area.south) * PX_PER_UNIT;
  world.style.width = `${worldW}px`;
  world.style.height = `${worldH}px`;
  drawn.style.opacity = '0';
  drawn.src = `/karte/${area.id}`;
  tileEls.forEach((image) => image.remove());
  tileEls.clear();
  buildMarkers();
  statusEl.textContent = 'Lade …';
  requestAnimationFrame(() => {
    fit();
    scheduleTiles();
  });
  location.hash = `area=${area.id}`;
}

function buildMarkers() {
  markerScreen.replaceChildren();
  markerEls = [];
  if (!area) return;
  for (const marker of allMarkers) {
    if (String(marker.map) !== String(area.id)) continue;
    const element = document.createElement('div');
    element.className = 'marker';
    element.title = marker.name;
    const relX = (marker.lon - area.west) / (area.east - area.west);
    const relY = (area.north - marker.lat) / (area.north - area.south);
    if (relX < -0.01 || relX > 1.01 || relY < -0.01 || relY > 1.01) continue;
    const wx = relX * worldW;
    const wy = relY * worldH;
    markerEls.push({ element, wx, wy, name: marker.name });
    markerScreen.appendChild(element);
  }
}

function fit() {
  if (!area) return;
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  if (!width || !height) return;
  minScale = Math.min(width / worldW, height / worldH);
  maxScale = minScale * 8;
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
  scheduleTiles();
}

function scheduleTiles() {
  if (tileTimer) clearTimeout(tileTimer);
  tileTimer = setTimeout(updateTiles, 60);
}

function updateTiles() {
  if (!area || !worldW) return;
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  const pixelsPerUnit = PX_PER_UNIT * scale;
  let lod = Math.round(Math.log2(256 / (UNIT_PER_TILE * pixelsPerUnit)));
  lod = clamp(lod, 0, 8);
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
      const key = `${lod}:${ty}:${tx}`;
      wanted.add(key);
      let image = tileEls.get(key);
      if (!image) {
        image = document.createElement('img');
        image.className = 'tile';
        image.alt = '';
        image.draggable = false;
        image.loading = 'lazy';
        image.src = `/gelaende/r${area.region}/${lod}/${ty}_${tx}.webp`;
        image.addEventListener('error', () => {
          image.style.visibility = 'hidden';
        });
        tiles.appendChild(image);
        tileEls.set(key, image);
      }
      const left = (ORIGIN_WEST + tx * tileUnits - area.west) * PX_PER_UNIT;
      const top = (area.north - (ORIGIN_NORTH + (ty + 1) * tileUnits)) * PX_PER_UNIT;
      const size = tileUnits * PX_PER_UNIT;
      // A hair of overlap hides the 1-px seams that fractional CSS scaling
      // leaves between adjacent tiles.
      image.style.left = `${left}px`;
      image.style.top = `${top}px`;
      image.style.width = `${size + 0.75}px`;
      image.style.height = `${size + 0.75}px`;
    }
  }

  for (const [key, image] of [...tileEls]) {
    if (!wanted.has(key)) {
      image.remove();
      tileEls.delete(key);
    }
  }
  statusEl.textContent = `${area.name} · ${tileEls.size} Kacheln · LOD ${lod}`;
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

areaSelect.addEventListener('change', () => loadArea(areaSelect.value));
markerToggle.addEventListener('change', apply);
document.querySelector('[data-act="fit"]').addEventListener('click', fit);
document.querySelector('[data-act="map"]').addEventListener('click', () => zoomTo(1));
document.querySelector('[data-act="terrain"]').addEventListener('click', () => zoomTo(3.2));

stage.addEventListener(
  'wheel',
  (event) => {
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

let drag = null;
stage.addEventListener('pointerdown', (event) => {
  if (event.target.closest('.marker')) return;
  drag = { x: event.clientX - x, y: event.clientY - y };
  stage.setPointerCapture(event.pointerId);
});
stage.addEventListener('pointermove', (event) => {
  if (!drag) return;
  x = event.clientX - drag.x;
  y = event.clientY - drag.y;
  apply();
});
stage.addEventListener('pointerup', () => {
  drag = null;
});
stage.addEventListener('pointercancel', () => {
  drag = null;
});
stage.addEventListener('dblclick', fit);
window.addEventListener('resize', () => {
  if (!area) return;
  if (scale / minScale < 1.02) fit();
  else apply();
});

drawn.addEventListener('load', () => {
  if (area) statusEl.textContent = `${area.name} · ${tileEls.size} Kacheln`;
  apply();
});
drawn.addEventListener('error', () => {
  statusEl.textContent = 'Karte nicht verfügbar';
});

init().catch((error) => {
  statusEl.textContent = `Fehler: ${error.message}`;
});
