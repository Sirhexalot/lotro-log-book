/* Seamless 3D world prototype: streamed client blocks, all maps in three
 * drop-downs. Plain DOM plus WebGL2, no library. */
(() => {
	'use strict';

	// Bits follow the class IDs in the object package. Class 3 has no
	// visible layer; trees and plants share one switch as before.
	const OBJ_LAYERS = [
		{ id: 'gebaeude', mask: 1 << 0, defaultOn: true, legacy: 'mql.welt.haeuser' },
		{ id: 'baeume', mask: (1 << 1) | (1 << 2), defaultOn: true },
		{ id: 'requisiten', mask: 1 << 5, defaultOn: true },
		{ id: 'tueren', mask: 1 << 4, defaultOn: false },
		{ id: 'mauerwerk', mask: 1 << 6, defaultOn: true },
		{ id: 'wasser', mask: 1 << 7, defaultOn: true },
	];
	const OBJ_LAYER_BITS = OBJ_LAYERS.reduce((mask, layer) => mask | layer.mask, 0);

	// Ground frills: the client's distance ladder (Render.FrillDistance) is
	// 0/8/10/12/14/16 sectors at 10 client units each. The measured budget
	// (Bewuchs-Bericht) put 16 sectors at 380.660 triangles in the Bree meadow
	// and 14/12/10 (0,7/0,6/0,5) at 319.240, above the 300.000 ceiling; the
	// next rung, 8 sectors = 80 client units = 0,4 atlas units, keeps the
	// meadow at 267.168 triangles. The density stays at the client's 0.75.
	const FRILL_SECTORS = 8;
	const FRILL_CLIENT_PER_SECTOR = 10;
	const FRILL_RADIUS = FRILL_SECTORS * FRILL_CLIENT_PER_SECTOR / 200;
	const FRILL_FADE_START = FRILL_RADIUS * 0.72;
	const FRILL_ATLAS_COUNT = 5;
	const FRILL_BUDGET = 250000;

	// Second colour of the house materials (client property 0x0BB9). The
	// export carries the client's UV parameter of the second colour (0.5 on the
	// Tudor house), but whether it is the multiplier the shader applies is open
	// (Bericht §5.1). The page therefore exposes the multiplier instead of
	// guessing: ?zweitefarbe=1.0 (default), 0.5, or 0 to switch it off. Any
	// other positive number is read as well, so the reverse reading (2.0) can be
	// checked with the same build.
	function zweitefarbeWahl() {
		const match = location.search.match(/[?&]zweitefarbe=([0-9]*\.?[0-9]+)/);
		if (!match) return { scale: 1, on: true };
		const value = Number(match[1]);
		if (!Number.isFinite(value) || value <= 0) return { scale: 1, on: false };
		return { scale: value, on: true };
	}

	// Tangent-space normal maps of the object materials (client property
	// 0x0BC3, `Sampler_TSNormal`). ?normalen=0 returns the renderer to its
	// geometric normals for the A/B comparison; ?normalflip=1 swaps the map's
	// green axis, which is the one bit the client's constants leave open
	// (see the report). Both read once at start and can be changed at run time
	// through __welt.setNormalen/setNormalflip.
	function normalenWahl() {
		const off = /[?&]normalen=0(?:[&#]|$)/.test(location.search);
		const flip = /[?&]normalflip=1(?:[&#]|$)/.test(location.search);
		return { on: !off, flip };
	}

	const state = {
		bewuchs: {
			on: true,
			started: false,
			ready: false,
			// 2B000003: alpha test against the atlas alpha (threshold 0.60).
			// The alternative 2B000007 tests vertex alpha; the switch is
			// ?alpha=vertex and only exists to document the image evidence.
			vertexAlpha: false,
			threshold: 0.6,
			sparse: true,
			atlanten: [],
			texture: null,
			layers: 0,
			bytes: 0,
			program: null,
			loc: null,
			vertexBuffer: null,
			indexBuffer: null,
			vaos: new Map(),
			draws: 0,
			triangles: 0,
			instances: 0,
			blocks: 0,
			radius: FRILL_RADIUS,
			lastFrame: 0,
			error: null,
		},
		dekals: {
			on: new URLSearchParams(location.search).get('dekals') !== '0',
			bias: new URLSearchParams(location.search).has('dekalbias'),
			rows: [],
			texture: null,
			textureLayers: new Map(),
			program: null,
			loc: null,
			cache: new Map(),
			missingTextureIds: [],
			missingTextureRows: 0,
			missingGeometryRows: 0,
			noSurface: new Set(),
			ready: false,
			draws: 0,
			triangles: 0,
			omitted: 0,
			error: null,
		},
		meta: null,
		regionen: [],
		entry: null,
		region: null,
		markers: [],
		markerCache: new Map(),
		markerGrid: new Map(),
		markerEls: new Map(),
		houses: [],
		houseBounds: null,
		houseTexture: null,
		housesOn: true,
		drawnHouses: 0,
		houseDraws: 0,
		trees: [],
		treeTexture: null,
		treesOn: true,
		treeDraws: 0,
		treeTriangles: 0,
		drawnTrees: 0,
		// Streamed object pipeline: one shared pool per region, one compact
		// object list per landblock, meshes and textures loaded on demand.
		objekte: {
			pool: null,
			region: 0,
			poolCache: new Map(),
			poolWait: null,
			poolLoads: 0,
			poolBytes: 0,
			meshRequests: 0,
			meshStageRequests: 0,
			textureRequests: 0,
			generation: 0,
			booted: false,
			waitStart: 0,
			blocks: new Map(),
			blockQueue: [],
			blockPending: new Set(),
			blockWant: new Map(),
			blockSet: null,
			blockList: null,
			blockLoading: 0,
			meshQueue: [],
			meshPending: new Set(),
			meshWant: new Map(),
			meshRefs: new Map(),
			meshLoading: 0,
			stageWant: new Map(),
			stagePending: new Set(),
			stageLoading: 0,
			meshes: new Map(),
			meshBytes: 0,
			textureArray: null,
			textureArrays: [],
			textureSets: [],
			layerOf: [],
			textureUploads: [],
			texturePending: new Map(),
			textureUploading: 0,
			textureReady: 0,
			textureBytes: 0,
			// Second colour (client property 0x0BB9): its own 256 px array, one
			// layer per exported file, layer 0 white so a material without a
			// second colour multiplies by 1.
			zweitArray: null,
			zweitLayerOf: [],
			zweitRepeat: [],
			zweitUploads: [],
			zweitPending: new Map(),
			zweitUploading: 0,
			zweitReady: 0,
			zweitBytes: 0,
			zweitScale: zweitefarbeWahl().scale,
			zweitOn: zweitefarbeWahl().on,
			// Normal map (property 0x0BC3): its own LINEAR 256 px array, one
			// layer per exported file, layer 0 flat (128, 128, 255) so a
			// material without one decodes to +Z and changes nothing.
			normalArray: null,
			normalLayerOf: [],
			normalRepeat: [],
			normalUploads: [],
			normalPending: new Map(),
			normalUploading: 0,
			normalReady: 0,
			normalBytes: 0,
			normalOn: normalenWahl().on,
			normalFlip: normalenWahl().flip,
			mipDirty: false,
			mipAt: 0,
			batches: new Map(),
			batchData: new Map(),
			drawn: 0,
			drawnByKind: new Uint32Array(8),
			draws: 0,
			triangles: 0,
			drawnBlocks: 0,
			lodSwitches: 0,
			lastFrameSwitches: 0,
			firstCompleteMs: 0,
			started: 0,
			layerMask: 0,
			program: null,
			loc: null,
			// Terrain anchors under building footprints. One entry per yaw-only
			// building, indexed in a coarse grid so a node only tests the pads
			// that can reach it.
			anchorGrid: new Map(),
			anchorCount: 0,
			anchorRev: 0,
			sweptRev: -1,
			sweptAt: 0,
			anchorDirty: new Set(),
			skirt: null,
			skirtData: new Float32Array(64 * 10),
			skirtCapacity: 64,
		},
		// One directional shadow map. Objects are the only casters (buildings
		// and alpha-tested vegetation); the terrain receives.
		// A 12-unit near cascade (0.0059 units per texel) was measured and
		// rejected: it resolves each crown into a handful of large alpha-tested
		// card quads, whose shadows land as detached rectangles on the meadow
		// instead of one bounded crown shadow (report § 1.4, bilder/vergleich-
		// kaskade.png). The 30-unit map keeps them merged, so the cascade stays
		// single. The decoded sky values below are independent of this.
		shadow: {
			on: true,
			size: 2048,
			cascades: [
				{ extent: 30, refresh: 4.5 },
			],
			active: 0,
			count: 1,
			maps: [],
			matrices: [],
			centers: [],
			dirty: true,
			rev: 1,
			revAt: 0,
			program: null,
			loc: {},
			batchData: new Map(),
			batches: new Map(),
			draws: 0,
			instances: 0,
			updates: 0,
			lastFrameDraws: 0,
			lastUpdate: 0,
		},
		blocks: new Map(),
		heights: new Map(),
		heightIndex: new Map(),
		heightQueue: [],
		heightPending: new Set(),
		heightTries: new Map(),
		heightRetryAt: new Map(),
		tileTries: new Map(),
		heightLoading: 0,
		maxHeightLoading: 8,
		nodes: new Map(),
		blockGrid: new Int16Array(256 * 256),
		blockNodes: [],
		blockSize: 0,
		drawn: [],
		drawnMap: new Map(),
		targetSignature: '',
		leafKeys: [],
		splitKeys: new Set(),
		target: new Map(),
		mergeKeys: new Set(),
		cut: new Array(256 * 256),
		grids: new Map(),
		gridBlocks: new Map(),
		gridQueue: [],
		gridPending: new Set(),
		gridTries: new Map(),
		gridLoading: 0,
		maxGrids: 3,
		textures: new Map(),
		ground: null,
		groundOn: false,
		live: null,
		liveOn: false,
		liveNoBasis: false,
		liveBasisOpaque: true,
		// The middle tier's layers: the highest of the stack, or the ones with the
		// most area (?mitte=flaeche for the comparison).
		// The middle tier takes the three rows with the largest stored area: the
		// highest-depth rows are the cliff/path overlays, and the ground rows
		// they leave out are what the radar image showed through. ?mitte=tiefe
		// keeps the old choice for comparisons.
		liveMidWahl: /mitte=tiefe/.test(location.search) ? 'tiefe' : 'flaeche',
		// Far-tier diagnosis: 0 normal, 1 material colour, 2 coverage grey, 3 uv,
		// 4 flat grey. liveFarCoverage = 1 keeps the radar under non-covered cells.
		liveFarDebug: 0,
		liveFarCoverage: 1,
		liveFarUnder: true,
		liveFarMode: /fern=raster/.test(location.search) ? 'raster' : 'radar',
		liveNoLayers: false,
		// Diagnostic only: extra regions drawn beside the current one, for the
		// region-boundary check. They must share the current region's material
		// table; setLiveExtraRegionen refuses a mismatch instead of painting
		// foreign materials.
		liveExtraRegionen: [],
		tierDebug: false,
		// Live ground is the only ground view (14.12.2026). The bake ground and
		// the bare radar view stay in the code as a rollback, see NUR_LIVE_BODEN.
		groundMode: 'live',
		tileQueue: [],
		tileWanted: new Map(),
		tileInflight: new Map(),
		tileUploads: [],
		tileReady: new Set(),
		tileLoading: 0,
		maxTiles: 6,
		speed: 0,
		velX: 0,
		velZ: 0,
		lastCamX: 0,
		lastCamZ: 0,
		leadX: 0,
		leadZ: 0,
		lastStream: 0,
		draws: 0,
		missingNear: 0,
		terrainReady: false,
		counters: { builds: 0, rebuilds: 0, releases: 0, drawnAdded: 0, drawnRemoved: 0, merges: 0,
			markerShown: 0, markerHidden: 0, texSwaps: 0, occlusionChecks: 0, occlusionSamples: 0 },
		gl: null,
		program: null,
		loc: {},
		coverage: {},
		gray: null,
		land: null,
		lastFrame: performance.now(),
		lastMarkerUpdate: 0,
		// The probes step the flight themselves, so a rendered frame must not
		// advance it a second time.
		flugPruefung: false,
		fps: 0,
		frames: 0,
		generation: 0,
	};
	const cam = { x: 0, y: 0, z: 0, yaw: 0, pitch: 0.62, dist: 9, lift: 0 };
	const vel = { x: 0, z: 0, lift: 0 };

	// Flight mode in the manner of the Google Earth flight simulator: the camera
	// itself is the aircraft and the mouse is a self-centring stick. `cam` keeps
	// running underneath as the streaming anchor, so loading, labels, shadows and
	// every existing control need no second code path.
	const flug = {
		an: false,
		verriegelt: false,
		pos: [0, 0, 0],
		yaw: 0,
		pitch: 0,
		roll: 0,
		tempo: 3,
		hoch: 0,
		seit: 0,
		zeiger: { x: 0, y: 0 },
		gierRate: 0,
		kontakt: false,
		abstand: Infinity,
		reserve: Infinity,
	};
	const FLUG = {
		min: 0.8,             // slowest cruise speed, units per second
		max: 14,              // fastest cruise speed
		schwebe: 0.6,         // hover speed while the space key holds the height
		beschleunigen: 3.2,   // W
		bremsen: 4.5,         // S
		startSteigen: 8,      // W lifts the camera clear when starting from contact
		steigen: 3.2,         // Q/E vertical speed
		seitwaerts: 2,        // A/D strafe, as in the normal view
		steigTau: 0.3,        // how quickly the vertical speed takes hold
		mausGier: 1.1,        // full stick deflection, radians per second
		mausNick: 0.75,
		nickGrenze: 1.25,     // ±72 degrees
		zeigerTau: 0.26,      // soft return of the stick to the middle
		zeigerTempo: 0.014,   // pixels of mouse travel per unit of deflection
		rollMax: 0.62,
		rollTau: 0.3,
		rollFactor: 0.45,     // bank per yaw rate
		// Clearance is a camera safety margin, not a measure of local relief.
		// Keep the viewpoint 1.5 display units above terrain to avoid a view
		// glued to the ground. Grass and other objects have no collision here.
		abstand: 1.5,
		startTempo: 3,
	};
	const el = {};
	const $ = (id) => document.getElementById(id);
	const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
	const smoothstep = (a, b, v) => {
		const t = clamp((v - a) / (b - a), 0, 1);
		return t * t * (3 - 2 * t);
	};

	const BLOCK = 0.8;
	// One atlas unit is one block-width/0.8 = 200 client (game) units.
	const GAME_UNITS_PER_UNIT = 160 / BLOCK;
	const MIN_DIST = 1.2;
	const MAX_DIST = 10;
	const SIZE = 33;
	const ORIGIN = [-146.8, -124.4];
	// Sun elevation ~38 degrees from the game's own shadows (scene-calibration.md,
	// frame 15.46.13: character 110 px, shadow 140 px); the azimuth stays open and
	// keeps the atlas direction. The two record angles (15/150) of the sky
	// profile are not decodable as elevation/azimuth (report § 3.2), so the
	// geometry stays as calibrated.
	const LIGHT_DIR = normalize([-0.568, 0.616, -0.545]);
	// Sky profile 0x1A000000 (BreelandDefault), daytime key t = 0.31, record
	// values from ~/.cache/llb-boden-back/licht-und-gras/Bericht.md § 3.2:
	// ambient scalar 0.20 x (226,230,240), directional light 0.55 x white,
	// hemispheric colour (226,230,240) with identical top and bottom, fog
	// colour (97,118,138). The client applies `lit = albedo * light` and then
	// `colour = lit + lit` before fog and sRGB; that 2x is part of the formula
	// and lives in the shaders.
	// The profile's fog near/range (300/2500 game units = 1.5/12.5 display
	// units) do not match the atlas's calibrated sight line, so the atlas
	// range stays and only the profile colour is used (named in the report).
	const SKY = {
		zeit: 0.31,
		ambientSkalar: 0.20,
		ambientFarbe: [226 / 255, 230 / 255, 240 / 255],
		richtungIntensitaet: 0.55,
		richtungFarbe: [1, 1, 1],
		// Top and bottom of the hemispheric term are identical in all 13 Bree
		// keys; the client's shader weights the difference by normal.y, so the
		// field decodes to a zero vector and changes no pixel.
		hemisphaereDifferenz: [0, 0, 0],
		nebelFarbe: [97 / 255, 118 / 255, 138 / 255],
		nebelNah: 300,
		nebelReichweite: 2500,
	};
	const AMBIENT = SKY.ambientFarbe.map((c) => SKY.ambientSkalar * c);
	const SUN = SKY.richtungFarbe.map((c) => SKY.richtungIntensitaet * c);

	const ANCHOR_CELL = 0.4;
	const ANCHOR_DEPTH = 0.5;
	const ANCHOR_MARGIN = 0.16;
	const SHADOW_TEXEL = 1 / 2048;
	// Texture arrays bound the GPU allocation including all mip levels.
	// The far layer covers the whole bake; high resolution is a local overlay.
	const GROUND_NEAR = 13.6;
	const GROUND_FAR = 16.0;
	const GROUND_LIMIT = 600 * 2 ** 20;
	const GROUND_TIERS = [
		{ role: 'far', load: 16.65, hold: 18, layers: 850, fade: [GROUND_NEAR, GROUND_FAR] },
		{ role: 'core', load: 2.4, hold: 3.1, layers: 34, fade: [1.1, 1.8] },
		{ role: 'ring', load: 4.4, hold: 5.3, layers: 95, fade: [2.4, 3.8] },
	];
	const GROUND_FADE_MS = 250;
	const GROUND_PARALLEL = 8;
	const GROUND_UPLOADS = 2;
	// Live ground: every block the bake covers, streamed around the camera
	// target. Textures are shared by material DID and stay inside this budget.
	const LIVE_RADIUS_MIN = 5.5;
	const LIVE_RADIUS_MAX = 9.5;
	const LIVE_GPU_LIMIT = 224 * 2 ** 20;
	const LIVE_BLOCK_PARALLEL = 3;
	const LIVE_TEXTURE_PARALLEL = 3;
	const LIVE_MASK_PARALLEL = 4;
	const LIVE_DEPTH_OFFSET = -40;
	const LIVE_FOG = [0.09, 0.078, 0.059];
	// Three tiers by distance from the camera target. Near draws the complete
	// layer stack, middle the three highest layers only (the lower ones are
	// hidden under them anyway) and far the heightfield with the client's base
	// material grid. The middle/far boundary cross-fades; the base grid stays
	// underneath, so there is never a hole while the layers fade out.
	const NEAR_AB = 2.6;
	const FERN_AB = 5.2;
	// A fade over less than two block widths still shows the blocks; the band is
	// wide enough that neighbouring blocks only differ by a small alpha step.
	const FERN_BLENDE = 2.4;
	const NEAR_BLENDE = 1.4;
	const FAR_STEP = 2;
	const MITTEL_SCHICHTEN = 3;
	// Channel selector for a packed mask texture (R, G, B, A).
	const MASK_KANAL = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]];

	function invalidateShadow() {
		const shadow = state.shadow;
		shadow.rev += 1;
		shadow.revAt = performance.now();
		shadow.dirty = true;
	}

	function fail(message) {		$('leer').textContent = message;
		$('leer').hidden = false;
		$('status').textContent = message;
		console.error(message);
	}

	/* ---- data ---------------------------------------------------------- */

	async function boot() {
		el.szene = $('szene');
		el.marker = $('marker');
		let meta;
		let daten;
		try {
			const [m, g, a] = await Promise.all([
				fetch('meta.json').then((r) => r.json()),
				fetch('gebiete.json').then((r) => r.json()),
				fetch('abdeckung.json').then((r) => r.json()),
			]);
			meta = m;
			daten = g;
			state.coverage = a;
		} catch (error) {
			fail('Katalog konnte nicht geladen werden: ' + error.message);
			return;
		}
		state.meta = meta;
		state.regionen = daten.regionen || [];
		const gl = el.szene.getContext('webgl2', { antialias: true, alpha: true, preserveDrawingBuffer: true });
		if (!gl) {
			fail('WebGL2 ist in diesem Browser nicht verfügbar.');
			return;
		}
		state.gl = gl;
		state.s3tc = Boolean(gl.getExtension('WEBGL_compressed_texture_s3tc'));
		if (!setupShaders() || !setupObjekteShader() || !setupShadow() || !setupSharpen()) return;
		if (!setupLiveShader()) return;
		// The far tier is an addition: without it the layer passes still draw.
		if (!setupLiveFarShader()) console.warn('Live-Fernstufe: Shader fehlt');
		state.gray = makeGrayTexture();
		state.land = makeLandTexture();
		state.emptyGround = makeGroundTextures();
		setupControls();
		fillSelects();
		// The browser check and the probes ask state.blocks for block keys; the
		// streamer keeps them in one flat index and serves them from here.
		state.blocks = {
			get size() { return state.blockSize; },
			has(key) {
				const [bx, by] = key.split(',').map(Number);
				return nodeAtBlock(bx, by) !== null;
			},
			get(key) {
				const [bx, by] = key.split(',').map(Number);
				return nodeAtBlock(bx, by) || undefined;
			},
		};
		window.__welt = {
			state, cam,
			flug,
			objekte: state.objekte,
			shadow: state.shadow,
			ankerAus: setAnchors,
			inPad: (x, z) => anchorPadAt(x, z),
			surfaceAt: (x, z) => drawnHeight(x, z),
			occludedAt: (x, z, y) => isHidden(eye(), x, y, z),
			rayAt: (x, y) => rayGround({ clientX: x, clientY: y }),
			groundAt: (x, z, ohneHaeuser) => terrainY(x, z, ohneHaeuser),
			flugStarten,
			flugBeenden,
			flugSchritt,
			flugProtokoll,
			flugPruefung: (on) => { state.flugPruefung = Boolean(on); },
			liveStats,
			setLive,
			setRegion,
			setEntry,
			findEntry,
			setLiveExtraRegionen,
			liveReplan: () => { if (state.live) state.live.planDirty = true; },
			setLiveDebug: (v) => { state.liveDebug = Boolean(v); },
			setLiveBasis: (on) => { state.liveNoBasis = !on; },
			setLiveBasisOpaque: (on) => { state.liveBasisOpaque = Boolean(on); },
			setLiveMidWahl: (name) => { state.liveMidWahl = name === 'flaeche' ? 'flaeche' : 'tiefe'; },
			setLiveFarDebug: (mode) => { state.liveFarDebug = Number(mode) | 0; },
			setLiveFarCoverage: (weight) => { state.liveFarCoverage = Number(weight); },
			setLiveFarUnder: (on) => { state.liveFarUnder = Boolean(on); },
			setLiveFarMode: (mode) => { state.liveFarMode = mode === 'radar' ? 'radar' : 'raster'; },
			setTierDebug: (on) => { state.tierDebug = Boolean(on); },
			setLiveLayers: (on) => { state.liveNoLayers = !on; },
			// Second colour of the house materials: the multiplier the open UV
			bewuchs: state.bewuchs,
			dekals: state.dekals,
			setDekals: (on) => {
				state.dekals.on = Boolean(on);
				const url = new URL(location.href);
				url.searchParams.set('dekals', on ? '1' : '0');
				history.replaceState(null, '', url);
			},
			setBewuchs: (on) => { state.bewuchs.on = Boolean(on); },
			setBewuchsSparse: (on) => { state.bewuchs.sparse = Boolean(on); },
			// Kept bushes (distance ladder applied) within a client-unit box
			// ahead of the camera: the metric for "sparse".
			bewuchsZaehlung: (halfWidth = 10, ahead = 20, all = false) => {
				// halfWidth/ahead are client units (1 atlas unit = 200 client).
				const half = halfWidth * 0.005;
				const front = ahead * 0.005;
				const eyePoint = eye();
				let kept = 0;
				let total = 0;
				const dir = [-Math.sin(flug.an ? flug.yaw : cam.yaw),
					Math.cos(flug.an ? flug.yaw : cam.yaw)];
				for (const entry of state.live.blocks.values()) {
					if (!entry.frills) continue;
					const view = new DataView(entry.frills.data);
					for (let index = 0; index < entry.frills.count; index += 1) {
						const off = index * 20;
						const x = view.getUint16(off, true) / 10;
						const y = view.getUint16(off + 2, true) / 10;
						const fx = ORIGIN[0] + (entry.block.x + x / 160) * BLOCK;
						const fz = ORIGIN[1] + (entry.block.y + y / 160) * BLOCK;
						const dx = fx - eyePoint[0];
						const dz = fz - eyePoint[2];
						const along = dx * dir[0] + dz * dir[1];
						const side = Math.abs(dx * dir[1] - dz * dir[0]);
						if (!all && (along < 0 || along > front || side > half)) continue;
						total += 1;
						const range = Math.hypot(dx, dz) * 200; // client units
						const ring = Math.floor(range / 10);
						let seed = (Math.imul(entry.block.x + 1, 73856093)
							^ Math.imul(entry.block.y + 1, 19349663)
							^ Math.imul(index + 1, 83492791)) >>> 0;
						seed ^= seed >>> 13;
						seed = Math.imul(seed, 1274126177) >>> 0;
						const value = (seed >>> 8) / 16777216;
						if (!state.bewuchs.sparse || value < Math.pow(2, -ring)) kept += 1;
					}
				}
				return { kept, total };
			},
			setBewuchsRadius: (value) => {
				state.bewuchs.radius = Math.max(0.05, Number(value) || FRILL_RADIUS);
			},
			setBewuchsSchwelle: (value) => {
				state.bewuchs.threshold = Number(value);
			},
			// Foot-on-ground check: distance between every drawn instance and the
			// height the terrain mesh draws at the same x/z.
			bewuchsCheck: () => {
				// Buckets by horizontal distance from the camera anchor, so the
				// core inside the fade start can be judged on its own.
				const buckets = [[0, 0.2], [0.2, 0.3], [0.3, 0.4], [0.4, 99]];
				const out = buckets.map(([from, to]) => ({ from, to, count: 0, worst: 0 }));
				for (const entry of state.live.blocks.values()) {
					if (!entry.frillData) continue;
					for (let i = 0; i < entry.frillData.length; i += 12) {
						const x = entry.frillData[i];
						const y = entry.frillData[i + 1];
						const z = entry.frillData[i + 2];
						const ground = drawnHeight(x, z);
						if (!Number.isFinite(ground)) continue;
						const d = Math.hypot(x - cam.x, z - cam.z);
						for (const bucket of out) {
							if (d >= bucket.from && d < bucket.to) {
								bucket.worst = Math.max(bucket.worst, Math.abs(y - ground));
								bucket.count += 1;
								break;
							}
						}
					}
				}
				return out;
			},
			bewuchsStats: () => ({
				on: state.bewuchs.on,
				ready: state.bewuchs.ready,
				draws: state.bewuchs.draws,
				triangles: state.bewuchs.triangles,
				instances: state.bewuchs.instances,
				blocks: state.bewuchs.blocks,
				radius: state.bewuchs.radius,
				layers: state.bewuchs.layers,
				threshold: state.bewuchs.threshold,
				vertexAlpha: state.bewuchs.vertexAlpha,
				error: state.bewuchs.error,
			}),
			// Second colour of the house materials: the multiplier the open UV
			// parameter may be (see zweitefarbeWahl above), switchable without a
			// reload so the acceptance images differ in nothing else.
			// Normal map on/off and its green axis: the A/B pair of the
			// acceptance, switchable without a reload so both pictures differ
			// in nothing else.
			setNormalen: (on) => { state.objekte.normalOn = Boolean(on); },
			setNormalflip: (flip) => { state.objekte.normalFlip = Boolean(flip); },
			setZweiteFarbe: (scale, on = true) => {
				const value = Number(scale);
				state.objekte.zweitScale = Number.isFinite(value) && value > 0 ? value : 1;
				state.objekte.zweitOn = Boolean(on);
			},
		};
		startEntry();
		// Apply the stored ground mode after the first region is set (live starts
		// in setEntry; bake and radar are applied here).
		setGroundMode(state.groundMode, false);
		requestAnimationFrame(loop);
	}

	function startEntry() {
		const bree = findEntry((u) => u.name === 'Bree')
			|| findEntry((u) => /Bree/.test(u.name))
			|| firstEntry();
		if (bree) setEntry(bree);
		// ?region=<game region> opens an area of that region, for the probes and
		// for a direct look at a region the package now covers.
		const match = location.search.match(/[?&]region=(\d+)/);
		if (match) {
			const want = Number(match[1]);
			const entry = findEntry((unter, gebiet) =>
				(unter.region || gebiet.region) === want);
			if (entry) setEntry(entry);
		}
		const extra = location.search.match(/[?&]regionen=([\d,]+)/);
		if (extra) {
			state.liveExtraRegionen = extra[1].split(',')
				.map(Number).filter((region) => region && region !== state.region);
		}
	}

	function findEntry(predicate) {
		for (const region of state.regionen) {
			for (const gebiet of region.gebiete || []) {
				for (const unter of gebiet.untergebiete || []) {
					if (predicate(unter, gebiet, region)) return { region, gebiet, unter };
				}
			}
		}
		return null;
	}

	function firstEntry() {
		for (const region of state.regionen) {
			for (const gebiet of region.gebiete || []) {
				if ((gebiet.untergebiete || []).length) {
					return { region, gebiet, unter: gebiet.untergebiete[0] };
				}
			}
		}
		return null;
	}

	function fillSelects() {
		const regionSel = $('sel-region');
		const gebietSel = $('sel-gebiet');
		const unterSel = $('sel-untergebiet');
		regionSel.innerHTML = '';
		for (const region of state.regionen) {
			const option = document.createElement('option');
			option.value = region.name;
			option.textContent = region.name;
			regionSel.append(option);
		}
		regionSel.addEventListener('change', () => {
			const region = state.regionen.find((entry) => entry.name === regionSel.value);
			if (!region) return;
			fillGebiete(region);
			const gebiet = region.gebiete && region.gebiete[0];
			const unter = gebiet && gebiet.untergebiete && gebiet.untergebiete[0];
			if (unter) setEntry({ region, gebiet, unter });
			fokusKarte();
		});
		gebietSel.addEventListener('change', () => {
			const region = state.regionen.find((entry) => entry.name === regionSel.value);
			const gebiet = region && (region.gebiete || []).find((entry) => entry.name === gebietSel.value);
			if (!gebiet) return;
			fillUntergebiete(gebiet);
			const unter = gebiet.untergebiete && gebiet.untergebiete[0];
			if (unter) setEntry({ region, gebiet, unter });
			fokusKarte();
		});
		unterSel.addEventListener('change', () => {
			const region = state.regionen.find((entry) => entry.name === regionSel.value);
			const gebiet = region && (region.gebiete || []).find((entry) => entry.name === gebietSel.value);
			const unter = gebiet && gebiet.untergebiete.find((entry) => String(entry.karte) === unterSel.value);
			if (unter) setEntry({ region, gebiet, unter });
			fokusKarte();
		});
	}

	// A dropdown keeps the focus after its change, and the key handler of the
	// controls ignores everything that arrives at a form element. W/A/S/D,
	// Space, Q/E and F would then stop at the select instead of reaching the
	// flight stick. Hand the focus back to the map after a choice; a text field
	// keeps its keys because the handler still skips INPUT and TEXTAREA.
	function fokusKarte() {
		const szene = $('szene');
		if (szene) szene.focus({ preventScroll: true });
	}

	function fillGebiete(region) {
		const select = $('sel-gebiet');
		select.innerHTML = '';
		let group;
		for (const gebiet of region.gebiete || []) {
			if (gebiet.gruppe && group?.label !== gebiet.gruppe) {
				group = document.createElement('optgroup');
				group.label = gebiet.gruppe;
				select.append(group);
			}
			const option = document.createElement('option');
			option.value = gebiet.name;
			option.textContent = gebiet.name;
			(gebiet.gruppe ? group : select).append(option);
		}
	}

	function fillUntergebiete(gebiet) {
		const select = $('sel-untergebiet');
		select.innerHTML = '';
		for (const unter of gebiet.untergebiete || []) {
			const option = document.createElement('option');
			option.value = unter.karte;
			option.textContent = unter.name;
			select.append(option);
		}
		select.disabled = select.options.length < 2;
	}

	function selectEntry(entry) {
		$('sel-region').value = entry.region.name;
		fillGebiete(entry.region);
		$('sel-gebiet').value = entry.gebiet.name;
		fillUntergebiete(entry.gebiet);
		$('sel-untergebiet').value = entry.unter.karte;
	}

	async function setEntry(entry) {
		state.entry = entry;
		selectEntry(entry);
		$('titel').textContent = entry.unter.name;
		$('untertitel').textContent = entry.unter.karte === entry.gebiet.karte
			? entry.region.name : entry.region.name + ' › ' + entry.gebiet.name;
		hideMarker();
		const region = entry.unter.region || entry.gebiet.region || entry.region.region || 1;
		if (state.region !== region) setRegion(region);
		jumpTo(entry.unter.frame);
		updateMinimap();
		updateStatus();
		// Live ground starts in every region, also where its package carries no
		// blocks: the placeholder then stays and the region is named in the
		// report instead of falling back to the bake ground.
		if (!state.liveOn) setGroundMode('live', false);
	}

	async function setRegion(region) {
		state.region = region;
		state.generation += 1;
		const generation = state.generation;
		clearWorld();
		updateRadarBoundary();
		if (state.liveOn) ensureLiveRegion(state.live, region).catch(() => {});
		state.houses = [];
		state.houseBounds = null;
		state.houseTexture = null;
		state.houseLoad = null;
		const hasObjects = state.meta.objectRegions?.includes(region);
		for (const { id } of OBJ_LAYERS) $(id).disabled = !hasObjects;
		if (hasObjects) loadObjekte(region, generation);
		else clearObjekte();
		state.markers = [];
		state.markerGrid = new Map();
		state.markerEls.clear();
		el.marker.innerHTML = '';
		try {
			// An empty answer is no answer: during a rebuild the file can be
			// briefly missing. Retry instead of leaving the region without points.
			let rows = state.markerCache.get(String(region));
			for (let tries = 0; tries < 3 && (!rows || !rows.length); tries += 1) {
				if (tries) await new Promise((done) => setTimeout(done, 400));
				try {
					const response = await fetch('marker-' + region + '.json', { cache: 'no-store' });
					rows = response.ok ? await response.json() : [];
				} catch (_) {
					rows = [];
				}
			}
			if (rows && rows.length) state.markerCache.set(String(region), rows);
			if (generation !== state.generation) return;
			state.markers = rows || [];
			indexMarkers();
		} catch (_) {
			if (generation === state.generation) state.markers = [];
		}
	}

	/* ---- streamed object pipeline --------------------------------------- */
	//
	// The prepared package has one compact list per landblock, one binary per
	// LOD stage and a shared mesh/texture pool. Only blocks around the camera
	// are fetched; meshes and their albedo layers follow when a visible block
	// references them. Every visible mesh is one instanced draw of its chosen
	// stage, with each instance's transform carried as a vertex attribute.

	async function loadObjectFile(path) {
		const response = await fetchTimeout(path, 15000);
		if (!response.ok) throw new Error(path + ': HTTP ' + response.status);
		return response;
	}

	function clearObjekte() {
		const o = state.objekte;
		const gl = state.gl;
		o.generation = 0;
		o.pool = null;
		o.booted = false;
		o.waitStart = 0;
		o.blocks.clear();
		o.blockWant.clear();
		o.blockPending.clear();
		o.blockLoading = 0;
		o.meshWant.clear();
		o.meshPending.clear();
		o.meshLoading = 0;
		o.meshRefs.clear();
		o.stageWant.clear();
		o.stagePending.clear();
		o.stageLoading = 0;
		for (const mesh of o.meshes.values()) releaseObjekteMesh(mesh);
		o.meshes.clear();
		o.meshBytes = 0;
		o.batches.clear();
		o.batchData.clear();
		o.anchorGrid.clear();
		o.anchorCount = 0;
		o.anchorRev = 0;
		o.sweptRev = -1;
		o.sweptAt = 0;
		o.anchorDirty.clear();
		o.skirtCount = 0;
		o.textureUploads.length = 0;
		o.texturePending.clear();
		o.textureUploading = 0;
		o.textureRepeat = [];
		o.textureSetOf = [];
		o.zweitUploads.length = 0;
		o.zweitPending.clear();
		o.zweitUploading = 0;
		o.zweitLayerOf = [];
		o.zweitRepeat = [];
		o.normalUploads.length = 0;
		o.normalPending.clear();
		o.normalUploading = 0;
		o.normalLayerOf = [];
		o.normalRepeat = [];
		o.blockSet = null;
		o.blockList = null;
		o.mipDirty = false;
		if (gl) {
			for (const array of o.textureArrays) if (array.texture) gl.deleteTexture(array.texture);
			if (o.zweitArray && o.zweitArray.texture) gl.deleteTexture(o.zweitArray.texture);
			if (o.normalArray && o.normalArray.texture) gl.deleteTexture(o.normalArray.texture);
		}
		o.textureArrays = [];
		o.textureSets = [];
		o.layerOf = [];
		o.textureArray = null;
		o.textureReady = 0;
		o.textureBytes = 0;
		o.zweitArray = null;
		o.zweitReady = 0;
		o.zweitBytes = 0;
		o.normalArray = null;
		o.normalReady = 0;
		o.normalBytes = 0;
		o.drawn = 0;
		o.draws = 0;
		o.triangles = 0;
		o.drawnBlocks = 0;
		o.lodSwitches = 0;
		o.lastFrameSwitches = 0;
		o.firstCompleteMs = 0;
		o.started = 0;
		invalidateShadow();
	}

	// A region switch keeps the pool, the meshes and the texture arrays. Only
	// the block lists, the instances and the per-frame counters are reset, so
	// the seven regions do not fetch or upload the same 4.001 meshes again.
	function clearObjekteRegion() {
		const o = state.objekte;
		o.booted = false;
		o.waitStart = 0;
		o.blocks.clear();
		o.blockWant.clear();
		o.blockPending.clear();
		o.blockLoading = 0;
		o.meshWant.clear();
		o.meshPending.clear();
		o.meshLoading = 0;
		o.meshRefs.clear();
		o.stageWant.clear();
		o.stagePending.clear();
		o.stageLoading = 0;
		for (const batch of o.batches.values()) {
			batch.count = 0;
			batch.nearest = Infinity;
			if (batch.levels) for (const level of batch.levels) if (level) level.count = 0;
		}
		// References are counted per loaded block; a switch drops all blocks,
		// so every mesh is "unused" until the new region's blocks arrive. Mark
		// them as just used so the LRU does not throw them away in between.
		const now = performance.now();
		for (const mesh of o.meshes.values()) mesh.lastUsed = now;
		o.anchorGrid.clear();
		o.anchorCount = 0;
		o.anchorRev = 0;
		o.sweptRev = -1;
		o.sweptAt = 0;
		o.anchorDirty.clear();
		o.skirtCount = 0;
		o.blockSet = null;
		o.blockList = null;
		o.drawn = 0;
		o.draws = 0;
		o.triangles = 0;
		o.drawnBlocks = 0;
		o.lastFrameSwitches = 0;
		o.firstCompleteMs = 0;
		invalidateShadow();
	}

	async function loadObjektePool() {
		const o = state.objekte;
		try {
			const response = await fetchTimeout('objekte/pool.json?v=' + OBJ_PACKAGE_VERSION, 20000);
			if (!response.ok) throw new Error('HTTP ' + response.status);
			o.poolBytes += Number(response.headers.get('content-length')) || 0;
			const pool = await response.json();
			o.poolLoads += 1;
			if (pool.format !== OBJ_PACKAGE_VERSION) {
				throw new Error('Objektpaketformat ' + pool.format
					+ ' statt ' + OBJ_PACKAGE_VERSION);
			}
			o.poolCache.set('shared', pool);
			return pool;
		} finally {
			o.poolWait = null;
		}
	}

	async function loadObjekte(region, generation) {
		const o = state.objekte;
		if (o.pool) clearObjekteRegion();
		else clearObjekte();
		o.generation = generation;
		o.started = performance.now();
		o.waitStart = performance.now();
		o.booted = false;
		let pool = o.pool || o.poolCache.get('shared');
		if (!pool) {
			try {
				// One fetch per page: a second region load while the first is
				// still waiting joins the same request instead of fetching the
				// same megabyte again (start with ?region=<n> did exactly that).
				o.poolWait = o.poolWait || loadObjektePool();
				pool = await o.poolWait;
			} catch (error) {
				if (generation === state.generation) {
					o.pool = null;
					for (const { id } of OBJ_LAYERS) $(id).disabled = true;
					console.warn('Objektpaket fehlt:', error.message);
				}
				return;
			}
		}
		// A late pool response of a superseded region must not replace the
		// current region's pool: the switch to Eriador worked, but the object
		// loader then kept region 14's pool and never drew another object.
		if (generation !== state.generation) return;
		o.pool = pool;
		o.region = region;
		o.openDoorNames = new Set(pool.offeneTuernamen);
		o.depthMaskNames = new Set(pool.depthMaskNames);
		const names = (pool.regionen && pool.regionen[String(region)]) || pool.bloecke || [];
		o.blockSet = new Set(names);
		o.blockList = names.map(name => {
			const [by, bx] = name.split('_').map(Number);
			return {
				key: bx + ',' + by, bx, by,
				x: ORIGIN[0] + (bx + 0.5) * BLOCK,
				z: ORIGIN[1] + (by + 0.5) * BLOCK,
			};
		});
		if (!o.textureSetOf.length) {
			o.textureRepeat = new Array(pool.texturen.length).fill(null);
			o.textureSetOf = new Array(pool.texturen.length).fill(-1);
			for (const material of pool.materialien) {
				if (!material.t) continue;
				if (!o.textureRepeat[material.t]) o.textureRepeat[material.t] = material.r;
				// A texture used by a building mesh is a building texture even
				// when one material entry says otherwise.
				const setIndex = material.s || 0;
				o.textureSetOf[material.t] = o.textureSetOf[material.t] < 0
					? setIndex : Math.min(o.textureSetOf[material.t], setIndex);
			}
			for (let index = 0; index < o.textureSetOf.length; index += 1) {
				if (o.textureSetOf[index] < 0) o.textureSetOf[index] = 0;
			}
		}
		if (!o.textureArrays.length) createObjekteTextureArray(pool);
		const ready = o.textureArrays.length > 0;
		const stone = pool.texturen.findIndex((name) => String(name).startsWith('4113395A'));
		o.skirtLayer = stone > 0 ? (o.layerOf[0]?.[stone] ?? 0) : 0;
		if (stone > 0) ensureObjekteTexture(stone);
		// Second colour: the export lists one file per layer (index 0 is the
		// white layer). `zr` is the tiling that turns the square layer back
		// into copies of the exported image, exactly like the albedo's `r`.
		o.zweitRepeat = new Array((pool.zweitefarben || []).length).fill([1, 1]);
		for (const material of pool.materialien) {
			if (material.z) o.zweitRepeat[material.z] = material.zr || [1, 1];
		}
		// Normal map: same rule, its own list (`n` 1-based, `nr` tiling).
		o.normalRepeat = new Array((pool.normalen || []).length).fill([1, 1]);
		for (const material of pool.materialien) {
			if (material.n) o.normalRepeat[material.n] = material.nr || [1, 1];
		}
		buildSkirtMesh();
		for (const { id } of OBJ_LAYERS) $(id).disabled = !ready;
	}

	function createObjekteTextureArray(pool) {
		const gl = state.gl;
		const o = state.objekte;
		const sizes = Array.isArray(pool.textureSize)
			? pool.textureSize : [OBJ_TEXTURE_SIZE, OBJ_TEXTURE_SIZE];
		o.textureArrays = [];
		o.textureSets = [];
		o.layerOf = [];
		const limit = gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS);
		for (const setIndex of [0, 1]) {
			const size = sizes[setIndex] || OBJ_TEXTURE_SIZE;
			const layerOf = new Int32Array(pool.texturen.length).fill(-1);
			let layers = 1;
			for (let index = 1; index < pool.texturen.length; index += 1) {
				if (!pool.texturen[index] || o.textureSetOf[index] !== setIndex) continue;
				layerOf[index] = layers;
				layers += 1;
			}
			if (layers > limit) {
				console.warn('Objektpaket braucht %d Texturschichten, WebGL2 erlaubt %d.',
					layers, limit);
				for (const array of o.textureArrays) gl.deleteTexture(array.texture);
				o.textureArrays = [];
				o.textureSets = [];
				o.layerOf = [];
				o.pool = null;
				return;
			}
			const levels = 1 + Math.floor(Math.log2(size));
			const texture = gl.createTexture();
			gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
			gl.texStorage3D(gl.TEXTURE_2D_ARRAY, levels, gl.SRGB8_ALPHA8, size, size, layers);
			// Layer 0 is the flat white material for surfaces without an albedo.
			const white = new Uint8Array(size * size * 4).fill(255);
			gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, 0, size, size, 1,
				gl.RGBA, gl.UNSIGNED_BYTE, white);
			gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
			gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
			gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.REPEAT);
			gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.REPEAT);
			gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
			o.textureArrays.push({ texture, size, layers });
			o.layerOf.push(layerOf);
			o.textureReady += 1;
			o.textureBytes += layers * size * size * 4 * (4 / 3);
		}
		o.textureArray = o.textureArrays[0]?.texture || null;
		createObjekteZweitArray(pool, sizes[2]);
		createObjekteNormalArray(pool, sizes[3]);
	}

	// The normal map is a direction, not a colour: its array is RGBA8 (linear),
	// never SRGB8_ALPHA8. Layer 0 stays flat (128, 128, 255) — decoded by the
	// shader as (0, 0, 1) — so a material without a normal map leaves the light
	// term exactly as it was. The array is only created when the pool has any
	// normal map at all.
	function createObjekteNormalArray(pool, size) {
		const gl = state.gl;
		const o = state.objekte;
		const list = pool.normalen || [''];
		o.normalArray = null;
		o.normalLayerOf = new Int32Array(list.length).fill(-1);
		let layers = 1;
		for (let index = 1; index < list.length; index += 1) {
			if (!list[index]) continue;
			o.normalLayerOf[index] = layers;
			layers += 1;
		}
		if (layers < 2) return;
		const limit = gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS);
		if (layers > limit) {
			console.warn('Normale braucht %d Texturschichten, WebGL2 erlaubt %d.',
				layers, limit);
			return;
		}
		o.normalSize = size || OBJ_TEXTURE_SIZE;
		const levels = 1 + Math.floor(Math.log2(o.normalSize));
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
		gl.texStorage3D(gl.TEXTURE_2D_ARRAY, levels, gl.RGBA8,
			o.normalSize, o.normalSize, layers);
		const flat = new Uint8Array(o.normalSize * o.normalSize * 4);
		for (let i = 0; i < flat.length; i += 4) {
			flat[i] = 128; flat[i + 1] = 128; flat[i + 2] = 255; flat[i + 3] = 255;
		}
		gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, 0, o.normalSize, o.normalSize, 1,
			gl.RGBA, gl.UNSIGNED_BYTE, flat);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.REPEAT);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.REPEAT);
		gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
		o.normalArray = { texture, size: o.normalSize, layers };
		o.normalBytes = layers * o.normalSize * o.normalSize * 4 * (4 / 3);
	}

	function ensureObjekteNormalTexture(layer) {
		const o = state.objekte;
		if (!layer || o.normalPending.has(layer)) return;
		if (!o.pool || !(o.pool.normalen || [])[layer]) return;
		if (!o.normalArray || (o.normalLayerOf[layer] ?? -1) < 0) return;
		o.normalPending.set(layer, 'queued');
		o.normalUploads.push(layer);
	}

	function pumpObjekteNormalTextures() {
		const o = state.objekte;
		if (!o.normalArray) return;
		while (o.normalUploading < OBJ_TEXTURE_PARALLEL && o.normalUploads.length) {
			const layer = o.normalUploads.shift();
			if (o.normalPending.get(layer) !== 'queued') continue;
			o.normalPending.set(layer, 'loading');
			o.normalUploading += 1;
			uploadObjekteNormalTexture(layer).finally(() => {
				o.normalUploading -= 1;
			});
		}
	}

	async function uploadObjekteNormalTexture(index) {
		const o = state.objekte;
		await uploadObjekteArrayTexture({
			file: (o.pool.normalen || [])[index],
			array: o.normalArray,
			layer: o.normalLayerOf[index] ?? -1,
			repeat: o.normalRepeat[index] || [1, 1],
			pending: o.normalPending, key: index, label: 'Normale',
			linear: true,
			done: () => { o.normalReady += 1; invalidateShadow(); },
		});
	}

	function createObjekteZweitArray(pool, size) {
		const gl = state.gl;
		const o = state.objekte;
		const list = pool.zweitefarben || [''];
		o.zweitArray = null;
		o.zweitLayerOf = new Int32Array(list.length).fill(-1);
		let layers = 1;
		for (let index = 1; index < list.length; index += 1) {
			if (!list[index]) continue;
			o.zweitLayerOf[index] = layers;
			layers += 1;
		}
		const limit = gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS);
		if (layers > limit) {
			console.warn('Zweite Farbe braucht %d Texturschichten, WebGL2 erlaubt %d.',
				layers, limit);
			return;
		}
		o.zweitSize = size || OBJ_TEXTURE_SIZE;
		const levels = 1 + Math.floor(Math.log2(o.zweitSize));
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
		gl.texStorage3D(gl.TEXTURE_2D_ARRAY, levels, gl.SRGB8_ALPHA8,
			o.zweitSize, o.zweitSize, layers);
		const white = new Uint8Array(o.zweitSize * o.zweitSize * 4).fill(255);
		gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, 0, o.zweitSize, o.zweitSize, 1,
			gl.RGBA, gl.UNSIGNED_BYTE, white);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.REPEAT);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.REPEAT);
		gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
		o.zweitArray = { texture, size: o.zweitSize, layers };
		o.zweitBytes = layers * o.zweitSize * o.zweitSize * 4 * (4 / 3);
	}

	function ensureObjekteZweitTexture(layer) {
		const o = state.objekte;
		if (!layer || o.zweitPending.has(layer)) return;
		if (!o.pool || !(o.pool.zweitefarben || [])[layer]) return;
		if (!o.zweitArray || (o.zweitLayerOf[layer] ?? -1) < 0) return;
		o.zweitPending.set(layer, 'queued');
		o.zweitUploads.push(layer);
	}

	function ensureObjekteTexture(layer) {
		const o = state.objekte;
		if (!layer || o.texturePending.has(layer)) return;
		if (!o.pool || !o.pool.texturen[layer]) return;
		if (!o.layerOf[o.textureSetOf[layer] || 0]) return;
		o.texturePending.set(layer, 'queued');
		o.textureUploads.push(layer);
		o.textureRequests += 1;
	}

	function pumpObjekteTextures() {
		const o = state.objekte;
		while (o.textureUploading < OBJ_TEXTURE_PARALLEL && o.textureUploads.length) {
			const layer = o.textureUploads.shift();
			if (o.texturePending.get(layer) !== 'queued') continue;
			o.texturePending.set(layer, 'loading');
			o.textureUploading += 1;
			uploadObjekteTexture(layer).finally(() => {
				o.textureUploading -= 1;
			});
		}
	}

	async function uploadObjekteTexture(index) {
		const o = state.objekte;
		await uploadObjekteArrayTexture({
			file: o.pool.texturen[index],
			array: o.textureArrays[o.textureSetOf[index] || 0],
			layer: o.layerOf[o.textureSetOf[index] || 0]?.[index] ?? -1,
			repeat: o.textureRepeat[index] || [1, 1],
			pending: o.texturePending, key: index, label: 'Objektoberfläche',
			done: () => { o.textureReady += 1; invalidateShadow(); },
		});
	}

	function pumpObjekteZweitTextures() {
		const o = state.objekte;
		if (!o.zweitArray) return;
		while (o.zweitUploading < OBJ_TEXTURE_PARALLEL && o.zweitUploads.length) {
			const layer = o.zweitUploads.shift();
			if (o.zweitPending.get(layer) !== 'queued') continue;
			o.zweitPending.set(layer, 'loading');
			o.zweitUploading += 1;
			uploadObjekteZweitTexture(layer).finally(() => {
				o.zweitUploading -= 1;
			});
		}
	}

	async function uploadObjekteZweitTexture(index) {
		const o = state.objekte;
		await uploadObjekteArrayTexture({
			file: (o.pool.zweitefarben || [])[index],
			array: o.zweitArray,
			layer: o.zweitLayerOf[index] ?? -1,
			repeat: o.zweitRepeat[index] || [1, 1],
			pending: o.zweitPending, key: index, label: 'Zweite Farbe',
			done: () => { o.zweitReady += 1; },
		});
	}

	// One upload path for both arrays: the image is tiled `repeat` times into
	// the square layer and uploaded as one slice. The second colour uses the
	// same tiling rule as the albedo, so one copy of its image covers one UV
	// unit — the client likewise samples it with the albedo's UV0.
	async function uploadObjekteArrayTexture({ file, array, layer, repeat,
		pending, key, label, done }) {
		const o = state.objekte;
		const gl = state.gl;
		if (!array || layer < 0 || !file) {
			pending.set(key, 'failed');
			return;
		}
		const size = array.size;
		const width = size / repeat[0];
		const height = size / repeat[1];
		const generation = o.generation;
		try {
			const blob = await (await loadObjectFile('objekte/texturen/' + file + '?v=' + OBJ_PACKAGE_VERSION)).blob();
			const bitmap = await createImageBitmap(blob, {
				resizeWidth: width, resizeHeight: height, resizeQuality: 'high',
				colorSpaceConversion: 'none', premultiplyAlpha: 'none',
			});
			if (generation !== o.generation) {
				bitmap.close();
				return;
			}
			const canvas = typeof OffscreenCanvas === 'function'
				? new OffscreenCanvas(size, size)
				: Object.assign(document.createElement('canvas'),
					{ width: size, height: size });
			const context = canvas.getContext('2d');
			context.clearRect(0, 0, size, size);
			for (let y = 0; y < repeat[1]; y += 1) {
				for (let x = 0; x < repeat[0]; x += 1) {
					context.drawImage(bitmap, x * width, y * height, width, height);
				}
			}
			bitmap.close();
			if (generation !== o.generation) return;
			gl.bindTexture(gl.TEXTURE_2D_ARRAY, array.texture);
			gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, layer,
				size, size, 1, gl.RGBA, gl.UNSIGNED_BYTE, canvas);
			pending.set(key, 'done');
			o.mipDirty = true;
			done();
		} catch (error) {
			pending.set(key, 'failed');
			if (o.generation === generation) {
				console.warn(label + ' fehlt:', file, error.message);
			}
		}
	}

	function pumpObjekteMips(now) {
		const o = state.objekte;
		const gl = state.gl;
		if (!o.mipDirty || (!o.textureArrays.length && !o.zweitArray && !o.normalArray)
			|| now - o.mipAt < OBJ_MIP_MS) return;
		o.mipAt = now;
		o.mipDirty = false;
		for (const array of o.textureArrays) {
			gl.bindTexture(gl.TEXTURE_2D_ARRAY, array.texture);
			gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
		}
		if (o.zweitArray) {
			gl.bindTexture(gl.TEXTURE_2D_ARRAY, o.zweitArray.texture);
			gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
		}
		if (o.normalArray) {
			gl.bindTexture(gl.TEXTURE_2D_ARRAY, o.normalArray.texture);
			gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
		}
	}

	function ensureObjekteMesh(index, distance) {
		const o = state.objekte;
		if (!o.pool || o.meshes.has(index) || o.meshPending.has(index)) return;
		const entry = o.pool.meshes[index];
		if (!entry || !entry.st || !entry.st.length) return;
		const known = o.meshWant.get(index);
		if (known === undefined || distance < known) o.meshWant.set(index, distance);
	}

	// Further stages follow the visible one. The loader never fetches a stage
	// before an instance needs it: the near stage paints first, the coarse ones
	// arrive while the camera stays at that distance.
	function ensureObjekteStage(mesh, level, distance) {
		const o = state.objekte;
		if (!mesh || !mesh.entry.st || !mesh.entry.st[level]) return;
		if (mesh.stages[level]) return;
		const key = mesh.index + ':' + level;
		if (o.stagePending.has(key)) return;
		const known = o.stageWant.get(key);
		if (known === undefined || distance < known) o.stageWant.set(key, distance);
	}

	function pumpObjekteMeshes() {
		const o = state.objekte;
		if (o.meshLoading >= OBJ_MESH_PARALLEL) return;
		const queue = [...o.meshWant.entries()]
			.filter(([index]) => !o.meshes.has(index) && !o.meshPending.has(index))
			.sort((a, b) => a[1] - b[1]);
		let started = 0;
		for (const [index] of queue) {
			if (o.meshLoading >= OBJ_MESH_PARALLEL) break;
			o.meshWant.delete(index);
			o.meshPending.add(index);
			o.meshLoading += 1;
			started += 1;
			loadObjekteMesh(index, o.generation).finally(() => {
				o.meshPending.delete(index);
				o.meshLoading -= 1;
			});
		}
		if (started && o.meshWant.size > 400) {
			// Keep the want list bounded by dropping the farthest half.
			const rows = [...o.meshWant.entries()].sort((a, b) => a[1] - b[1]);
			o.meshWant = new Map(rows.slice(0, 400));
		}
	}

	function pumpObjekteStages() {
		const o = state.objekte;
		if (!o.stageWant.size) return;
		if (o.stageLoading >= OBJ_STAGE_PARALLEL) return;
		const queue = [...o.stageWant.entries()].sort((a, b) => a[1] - b[1]);
		for (const [key] of queue) {
			if (o.stageLoading >= OBJ_STAGE_PARALLEL) break;
			const [index, level] = key.split(':').map(Number);
			o.stageWant.delete(key);
			const mesh = o.meshes.get(index);
			if (!mesh || !mesh.entry.st[level] || mesh.stages[level]) continue;
			loadObjekteStage(mesh, level, o.generation).catch(() => {});
		}
		if (o.stageWant.size > 200) {
			const rows = [...o.stageWant.entries()].sort((a, b) => a[1] - b[1]);
			o.stageWant = new Map(rows.slice(0, 200));
		}
	}

	function meshTwoSided(entry) {
		return entry.k.some((kind) => kind === 1 || kind === 2)
			|| entry.st.some((stage) => stage.s.some((slot) =>
				cutoutMaterial(state.objekte.pool.materialien[slot[0]])));
	}

	async function loadObjekteMesh(index, generation) {
		const o = state.objekte;
		const entry = o.pool.meshes[index];
		if (!entry || !entry.st || !entry.st.length) return;
		const mesh = {
			index, entry, stages: [], instanceBuffer: null, capacity: 256, refs: 0,
			ranges: null, rangeHeight: 0, visibility: 0,
			bytes: 0, twoSided: meshTwoSided(entry), lastUsed: performance.now(),
		};
		// The shell goes into the map before its first stage arrives so the
		// rows find it and no second request is queued for the same mesh.
		o.meshes.set(index, mesh);
		o.meshRequests += 1;
		await loadObjekteStage(mesh, 0, generation).catch(() => {});
	}

	async function loadObjekteStage(mesh, level, generation) {
		const o = state.objekte;
		if (!mesh || mesh.stages[level]) return;
		const stage = mesh.entry.st[level];
		if (!stage) return;
		const key = mesh.index + ':' + level;
		if (o.stagePending.has(key)) return;
		o.stagePending.add(key);
		o.stageLoading += 1;
		o.meshStageRequests += 1;
		try {
			const response = await loadObjectFile(
				'objekte/meshes/' + mesh.entry.id + '-l' + level + '.bin?v=' + OBJ_PACKAGE_VERSION);
			const data = await response.arrayBuffer();
			if (generation !== o.generation || !o.meshes.has(mesh.index)) return;
			if (!mesh.instanceBuffer) {
				mesh.instanceBuffer = state.gl.createBuffer();
				state.gl.bindBuffer(state.gl.ARRAY_BUFFER, mesh.instanceBuffer);
				state.gl.bufferData(state.gl.ARRAY_BUFFER,
					mesh.capacity * 10 * 4, state.gl.DYNAMIC_DRAW);
			}
			const built = buildObjekteStage(mesh.entry, stage, data, mesh.instanceBuffer);
			if (!built) return;
			built.level = level;
			built.twoSided = mesh.twoSided;
			mesh.stages[level] = built;
			mesh.bytes += built.bytes;
			o.meshBytes += built.bytes;
			invalidateShadow();
			for (const slot of built.slots) {
				ensureObjekteTexture(slot.layer);
				ensureObjekteZweitTexture(slot.zweit);
			}
			// One instance buffer per mesh, shared by every stage.
			bindObjekteInstances(built.vao, mesh.instanceBuffer);
		} catch (error) {
			if (generation === o.generation) {
				console.warn('Objektstufe fehlt:', mesh.entry.id + '-l' + level, error.message);
			}
		} finally {
			o.stagePending.delete(key);
			o.stageLoading -= 1;
		}
	}

	// The stage an instance should draw while its own stage is still on the
	// way: the coarsest loaded stage below it, otherwise the nearest above.
	function loadedObjekteStage(mesh, level) {
		if (mesh.stages[level]) return level;
		for (let below = level - 1; below >= 0; below -= 1) {
			if (mesh.stages[below]) return below;
		}
		for (let above = level + 1; above < mesh.entry.st.length; above += 1) {
			if (mesh.stages[above]) return above;
		}
		return -1;
	}

	function cutoutMaterial(material) {
		return !!material && material.a > 0.01 && material.a < 0.995;
	}

	function meshWasser(mesh) {
		// Flat surface colour [r, g, b, a] of an untextured water material, or
		// null. Only the wet class (7) counts; a water mesh whose material is
		// textured (pool material with `t`) has no such colour and keeps its
		// albedo. The class list and stage slots live on the pool entry, not
		// on the loaded mesh shell.
		if (!mesh || !mesh.entry || !mesh.entry.k || !mesh.entry.k.includes(7)) return null;
		const stage = mesh.entry.st[0];
		if (!stage) return null;
		for (const slot of stage.s) {
			const material = state.objekte.pool.materialien[slot[0]];
			if (material && material.w) return material.w;
		}
		return null;
	}

	function buildSkirtMesh() {
		const o = state.objekte;
		const gl = state.gl;
		const loc = o.loc;
		if (!loc || loc.pos < 0) return;
		if (o.skirt) {
			gl.deleteVertexArray(o.skirt.vao);
			gl.deleteBuffer(o.skirt.vertexBuffer);
			gl.deleteBuffer(o.skirt.indexBuffer);
			o.skirt = null;
		}
		const layer = o.skirtLayer || 0;
		const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
		const normals = [[0, -1], [1, 0], [0, 1], [-1, 0]];
		const interleaved = new Float32Array(4 * 4 * OBJ_VERTEX_FLOATS);
		const bytes = new Uint8Array(interleaved.buffer);
		const indices = new Uint32Array(4 * 6);
		let vertex = 0;
		let cursor = 0;
		for (let side = 0; side < 4; side += 1) {
			const a = corners[side];
			const b = corners[(side + 1) % 4];
			const n = normals[side];
			const ring = [[a[0], a[1], 0], [b[0], b[1], 0], [b[0], b[1], -1], [a[0], a[1], -1]];
			for (const [px, pz, py] of ring) {
				const f = vertex * OBJ_VERTEX_FLOATS;
				interleaved[f] = px;
				interleaved[f + 1] = py;
				interleaved[f + 2] = pz;
				interleaved[f + 3] = n[0];
				interleaved[f + 4] = 0;
				interleaved[f + 5] = n[1];
				interleaved[f + 6] = (px + pz) * 0.5;
				interleaved[f + 7] = py;
				interleaved[f + 8] = 1;
				interleaved[f + 9] = 1;
				interleaved[f + 10] = layer;
				interleaved[f + 11] = 0;
				interleaved[f + 12] = 0;
				interleaved[f + 13] = 1;
				interleaved[f + 14] = 1;
				const slotAt = vertex * OBJ_VERTEX_STRIDE + OBJ_VERTEX_NORMAL_OFFSET;
				bytes[slotAt + 2] = 1;
				bytes[slotAt + 3] = 1;
				bytes[(f + 15) * 4] = 198;
				bytes[(f + 15) * 4 + 1] = 188;
				bytes[(f + 15) * 4 + 2] = 176;
				bytes[(f + 15) * 4 + 3] = 255;
				vertex += 1;
			}
			const base = vertex - 4;
			indices[cursor++] = base;
			indices[cursor++] = base + 1;
			indices[cursor++] = base + 2;
			indices[cursor++] = base;
			indices[cursor++] = base + 2;
			indices[cursor++] = base + 3;
		}
		const vao = gl.createVertexArray();
		const vertexBuffer = gl.createBuffer();
		const indexBuffer = gl.createBuffer();
		gl.bindVertexArray(vao);
		gl.bindBuffer(gl.ARRAY_BUFFER, vertexBuffer);
		gl.bufferData(gl.ARRAY_BUFFER, interleaved, gl.STATIC_DRAW);
		const stride = OBJ_VERTEX_STRIDE;
		gl.enableVertexAttribArray(loc.pos);
		gl.vertexAttribPointer(loc.pos, 3, gl.FLOAT, false, stride, 0);
		gl.enableVertexAttribArray(loc.normal);
		gl.vertexAttribPointer(loc.normal, 3, gl.FLOAT, false, stride, 12);
		gl.enableVertexAttribArray(loc.uv);
		gl.vertexAttribPointer(loc.uv, 2, gl.FLOAT, false, stride, 24);
		gl.enableVertexAttribArray(loc.repeat);
		gl.vertexAttribPointer(loc.repeat, 2, gl.FLOAT, false, stride, 32);
		gl.enableVertexAttribArray(loc.layer);
		gl.vertexAttribPointer(loc.layer, 1, gl.FLOAT, false, stride, 40);
		gl.enableVertexAttribArray(loc.set);
		gl.vertexAttribPointer(loc.set, 1, gl.FLOAT, false, stride, 44);
		gl.enableVertexAttribArray(loc.layer2);
		gl.vertexAttribPointer(loc.layer2, 1, gl.FLOAT, false, stride, 48);
		gl.enableVertexAttribArray(loc.repeat2);
		gl.vertexAttribPointer(loc.repeat2, 2, gl.FLOAT, false, stride, 52);
		gl.enableVertexAttribArray(loc.tint);
		gl.vertexAttribPointer(loc.tint, 4, gl.UNSIGNED_BYTE, true, stride, 60);
		gl.enableVertexAttribArray(loc.tangent);
		gl.vertexAttribPointer(loc.tangent, 4, gl.BYTE, true, stride, OBJ_VERTEX_TANGENT_OFFSET);
		gl.enableVertexAttribArray(loc.normalSlot);
		gl.vertexAttribPointer(loc.normalSlot, 4, gl.UNSIGNED_BYTE, false, stride,
			OBJ_VERTEX_NORMAL_OFFSET);
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
		gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
		gl.bindVertexArray(null);
		const instanceBuffer = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, instanceBuffer);
		gl.bufferData(gl.ARRAY_BUFFER, 1024 * 10 * 4, gl.DYNAMIC_DRAW);
		bindObjekteInstances(vao, instanceBuffer);
		o.skirt = { vao, vertexBuffer, indexBuffer, instanceBuffer, count: indices.length, capacity: 1024 };
	}

	function buildObjekteStage(entry, stage, buffer, instanceBuffer) {
		const gl = state.gl;
		const loc = state.objekte.loc;
		const data = new DataView(buffer);
		if (data.byteLength < 28) return null;
		const magic = String.fromCharCode(data.getUint8(0), data.getUint8(1), data.getUint8(2), data.getUint8(3));
		if (magic !== 'LLB3') return null;
		const version = data.getUint32(8, true);
		const vertices = data.getUint32(16, true);
		const indices = data.getUint32(20, true);
		const vertexOffset = 28;
		const uvOffset = vertexOffset + vertices * 12;
		const colourOffset = uvOffset + vertices * 8;
		// Version 3 appends the client's tangent frame: four int8 per vertex
		// (unit tangent ×127, handedness ±1). Version 2 (generated far cards)
		// has none; those vertices keep a zero frame and the shader builds one
		// from the geometric normal.
		const tangentOffset = version >= 3 ? colourOffset + vertices * 4 : -1;
		const indexOffset = (version >= 3 ? tangentOffset + vertices * 4 : colourOffset + vertices * 4);
		if (indexOffset + indices * 2 > data.byteLength || !vertices || !indices) return null;
		const stride = OBJ_VERTEX_STRIDE;
		const interleaved = new Float32Array(vertices * OBJ_VERTEX_FLOATS);
		const bytes = new Uint8Array(interleaved.buffer);
		const positions = new Float32Array(vertices * 3);
		for (let i = 0; i < vertices * 3; i += 1) {
			positions[i] = data.getFloat32(vertexOffset + i * 4, true);
		}
		const outIndices = new Uint32Array(indices);
		let cursor = 0;
		const slots = [];
		for (const [materialIndex, vertexStart, vertexCount, indexStart, indexCount] of stage.s) {
			const material = state.objekte.pool.materialien[materialIndex] || { t: 0, r: [1, 1], a: 0 };
			const cutout = cutoutMaterial(material);
			const setIndex = material.s || 0;
			const layerInSet = material.t ? (state.objekte.layerOf[setIndex]?.[material.t] ?? 0) : 0;
			const layer = cutout ? -1 - layerInSet : layerInSet;
			// Second colour: layer 0 of its own array is white, so a material
			// without one multiplies the albedo by 1.
			const zweitLayer = material.z ? (state.objekte.zweitLayerOf[material.z] ?? 0) : 0;
			const zweitRepeat = material.zr || [1, 1];
			// Normal map slot: layer as uint16 (low, high), tiling as two uint8.
			const normalLayer = material.n ? (state.objekte.normalLayerOf[material.n] ?? 0) : 0;
			const normalRepeat = material.nr || [1, 1];
			for (let i = vertexStart; i < vertexStart + vertexCount; i += 1) {
				const f = i * OBJ_VERTEX_FLOATS;
				interleaved[f] = positions[i * 3];
				interleaved[f + 1] = positions[i * 3 + 1];
				interleaved[f + 2] = positions[i * 3 + 2];
				interleaved[f + 6] = data.getFloat32(uvOffset + i * 8, true);
				interleaved[f + 7] = data.getFloat32(uvOffset + i * 8 + 4, true);
				interleaved[f + 8] = material.r[0];
				interleaved[f + 9] = material.r[1];
				interleaved[f + 10] = layer;
				interleaved[f + 11] = setIndex;
				interleaved[f + 12] = zweitLayer;
				interleaved[f + 13] = zweitRepeat[0];
				interleaved[f + 14] = zweitRepeat[1];
				bytes[(f + 15) * 4] = data.getUint8(colourOffset + i * 4);
				bytes[(f + 15) * 4 + 1] = data.getUint8(colourOffset + i * 4 + 1);
				bytes[(f + 15) * 4 + 2] = data.getUint8(colourOffset + i * 4 + 2);
				bytes[(f + 15) * 4 + 3] = data.getUint8(colourOffset + i * 4 + 3);
				if (tangentOffset >= 0) {
					const at = i * OBJ_VERTEX_STRIDE + OBJ_VERTEX_TANGENT_OFFSET;
					bytes[at] = data.getUint8(tangentOffset + i * 4);
					bytes[at + 1] = data.getUint8(tangentOffset + i * 4 + 1);
					bytes[at + 2] = data.getUint8(tangentOffset + i * 4 + 2);
					bytes[at + 3] = data.getUint8(tangentOffset + i * 4 + 3);
				}
				const slotAt = i * OBJ_VERTEX_STRIDE + OBJ_VERTEX_NORMAL_OFFSET;
				bytes[slotAt] = normalLayer & 0xFF;
				bytes[slotAt + 1] = (normalLayer >> 8) & 0xFF;
				bytes[slotAt + 2] = Math.max(1, Math.min(255, normalRepeat[0] | 0));
				bytes[slotAt + 3] = Math.max(1, Math.min(255, normalRepeat[1] | 0));
			}
			const end = cursor + indexCount;
			for (let i = 0; i < indexCount; i += 1) {
				outIndices[cursor + i] = data.getUint16(indexOffset + (indexStart + i) * 2, true)
					+ vertexStart;
			}
			cursor = end;
			if (material.n) ensureObjekteNormalTexture(material.n);
			slots.push({ layer: material.t, set: setIndex, cutout, material: materialIndex,
				zweit: material.z || 0, normal: material.n || 0 });
		}
		if (cursor !== indices) return null;
		// Area-weighted normals from the transformed local triangles.
		for (let i = 0; i < indices; i += 3) {
			const a = outIndices[i] * OBJ_VERTEX_FLOATS;
			const b = outIndices[i + 1] * OBJ_VERTEX_FLOATS;
			const c = outIndices[i + 2] * OBJ_VERTEX_FLOATS;
			const abx = interleaved[b] - interleaved[a];
			const aby = interleaved[b + 1] - interleaved[a + 1];
			const abz = interleaved[b + 2] - interleaved[a + 2];
			const acx = interleaved[c] - interleaved[a];
			const acy = interleaved[c + 1] - interleaved[a + 1];
			const acz = interleaved[c + 2] - interleaved[a + 2];
			const nx = aby * acz - abz * acy;
			const ny = abz * acx - abx * acz;
			const nz = abx * acy - aby * acx;
			for (const v of [a, b, c]) {
				interleaved[v + 3] += nx;
				interleaved[v + 4] += ny;
				interleaved[v + 5] += nz;
			}
		}
		for (let i = 0; i < vertices; i += 1) {
			const f = i * OBJ_VERTEX_FLOATS;
			const length = Math.hypot(interleaved[f + 3], interleaved[f + 4], interleaved[f + 5]) || 1;
			interleaved[f + 3] /= length;
			interleaved[f + 4] /= length;
			interleaved[f + 5] /= length;
		}
		const vao = gl.createVertexArray();
		const vertexBuffer = gl.createBuffer();
		const indexBuffer = gl.createBuffer();
		gl.bindVertexArray(vao);
		gl.bindBuffer(gl.ARRAY_BUFFER, vertexBuffer);
		gl.bufferData(gl.ARRAY_BUFFER, interleaved, gl.STATIC_DRAW);
		gl.enableVertexAttribArray(loc.pos);
		gl.vertexAttribPointer(loc.pos, 3, gl.FLOAT, false, stride, 0);
		gl.enableVertexAttribArray(loc.normal);
		gl.vertexAttribPointer(loc.normal, 3, gl.FLOAT, false, stride, 12);
		gl.enableVertexAttribArray(loc.uv);
		gl.vertexAttribPointer(loc.uv, 2, gl.FLOAT, false, stride, 24);
		gl.enableVertexAttribArray(loc.repeat);
		gl.vertexAttribPointer(loc.repeat, 2, gl.FLOAT, false, stride, 32);
		gl.enableVertexAttribArray(loc.layer);
		gl.vertexAttribPointer(loc.layer, 1, gl.FLOAT, false, stride, 40);
		gl.enableVertexAttribArray(loc.set);
		gl.vertexAttribPointer(loc.set, 1, gl.FLOAT, false, stride, 44);
		gl.enableVertexAttribArray(loc.layer2);
		gl.vertexAttribPointer(loc.layer2, 1, gl.FLOAT, false, stride, 48);
		gl.enableVertexAttribArray(loc.repeat2);
		gl.vertexAttribPointer(loc.repeat2, 2, gl.FLOAT, false, stride, 52);
		gl.enableVertexAttribArray(loc.tint);
		gl.vertexAttribPointer(loc.tint, 4, gl.UNSIGNED_BYTE, true, stride, 60);
		gl.enableVertexAttribArray(loc.tangent);
		gl.vertexAttribPointer(loc.tangent, 4, gl.BYTE, true, stride, OBJ_VERTEX_TANGENT_OFFSET);
		gl.enableVertexAttribArray(loc.normalSlot);
		gl.vertexAttribPointer(loc.normalSlot, 4, gl.UNSIGNED_BYTE, false, stride,
			OBJ_VERTEX_NORMAL_OFFSET);
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
		gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, outIndices, gl.STATIC_DRAW);
		gl.bindVertexArray(null);
		bindObjekteInstances(vao, instanceBuffer);
		// The depth pass shares the same vertex and instance buffers but binds
		// them at the shadow program's attribute positions.
		let shadowVao = null;
		const shadow = state.shadow.loc;
		if (state.shadow.program && shadow.pos >= 0) {
			shadowVao = gl.createVertexArray();
			gl.bindVertexArray(shadowVao);
			gl.bindBuffer(gl.ARRAY_BUFFER, vertexBuffer);
			gl.enableVertexAttribArray(shadow.pos);
			gl.vertexAttribPointer(shadow.pos, 3, gl.FLOAT, false, stride, 0);
			if (shadow.uv >= 0) {
				gl.enableVertexAttribArray(shadow.uv);
				gl.vertexAttribPointer(shadow.uv, 2, gl.FLOAT, false, stride, 24);
			}
			if (shadow.repeat >= 0) {
				gl.enableVertexAttribArray(shadow.repeat);
				gl.vertexAttribPointer(shadow.repeat, 2, gl.FLOAT, false, stride, 32);
			}
			gl.enableVertexAttribArray(shadow.layer);
			gl.vertexAttribPointer(shadow.layer, 1, gl.FLOAT, false, stride, 40);
			if (shadow.set >= 0) {
				gl.enableVertexAttribArray(shadow.set);
				gl.vertexAttribPointer(shadow.set, 1, gl.FLOAT, false, stride, 44);
			}
			gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
			gl.bindVertexArray(null);
			bindObjekteInstancesShadow(shadowVao, instanceBuffer);
		}
		return {
			vao, shadowVao, vertexBuffer, indexBuffer, count: indices,
			detail: stage.d, slots,
			bytes: interleaved.byteLength + outIndices.byteLength,
		};
	}

	function bindObjekteInstancesShadow(vao, buffer) {
		const gl = state.gl;
		const loc = state.shadow.loc;
		gl.bindVertexArray(vao);
		gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
		for (const [attribute, size, offset] of [
			[loc.origin, 3, 0], [loc.rotation, 4, 12], [loc.scale, 3, 28],
		]) {
			gl.enableVertexAttribArray(attribute);
			gl.vertexAttribPointer(attribute, size, gl.FLOAT, false, 40, offset);
			gl.vertexAttribDivisor(attribute, 1);
		}
		gl.bindVertexArray(null);
	}

	function bindObjekteInstances(vao, buffer) {
		const gl = state.gl;
		const loc = state.objekte.loc;
		gl.bindVertexArray(vao);
		gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
		for (const [attribute, size, offset] of [
			[loc.origin, 3, 0], [loc.rotation, 4, 12], [loc.scale, 3, 28],
		]) {
			gl.enableVertexAttribArray(attribute);
			gl.vertexAttribPointer(attribute, size, gl.FLOAT, false, 40, offset);
			gl.vertexAttribDivisor(attribute, 1);
		}
		gl.bindVertexArray(null);
	}

	function releaseObjekteMesh(mesh) {
		const gl = state.gl;
		for (const stage of mesh.stages) {
			if (!stage) continue;
			gl.deleteVertexArray(stage.vao);
			gl.deleteBuffer(stage.vertexBuffer);
			gl.deleteBuffer(stage.indexBuffer);
			if (stage.shadowVao) gl.deleteVertexArray(stage.shadowVao);
		}
		if (mesh.instanceBuffer) gl.deleteBuffer(mesh.instanceBuffer);
		mesh.stages.length = 0;
		mesh.instanceBuffer = null;
		state.objekte.meshBytes = Math.max(0, state.objekte.meshBytes - mesh.bytes);
		mesh.bytes = 0;
	}

	function pruneObjekte() {
		const o = state.objekte;
		const reach = (OBJ_BLOCK_RADIUS + 10) * BLOCK;
		const removed = [];
		for (const [key, block] of o.blocks) {
			if (Math.hypot(block.x - cam.x, block.z - cam.z) > reach) removed.push(key);
		}
		if (o.blocks.size - removed.length > OBJ_KEEP) {
			// Keep the nearest blocks. The list must be sorted ascending so the
			// tail beyond OBJ_KEEP holds the farthest blocks; sorted descending
			// the slice dropped the nearest ones, and a pool with more than
			// OBJ_KEEP blocks in reach pruned the camera's own neighbourhood and
			// re-fetched it in an endless loop (seen Ferne Auen 14.12.2026:
			// 2.208 Blöcke in Reichweite, Stadtblock nie dauerhaft geladen).
			const rows = [...o.blocks.entries()]
				.filter(([key]) => !removed.includes(key))
				.sort((a, b) => Math.hypot(a[1].x - cam.x, a[1].z - cam.z)
					- Math.hypot(b[1].x - cam.x, b[1].z - cam.z));
			for (const [key] of rows.slice(OBJ_KEEP)) removed.push(key);
		}
		for (const key of removed) {
			const block = o.blocks.get(key);
			o.blocks.delete(key);
			if (block.anchors) removeBlockAnchors(key, block.anchors);
			invalidateShadow();
			if (!block.meshCounts) continue;
			for (const [index, count] of block.meshCounts) {
				o.meshRefs.set(index, Math.max(0, (o.meshRefs.get(index) || 0) - count));
			}
		}
		const now = performance.now();
		for (const [index, mesh] of o.meshes) {
			mesh.lastUsed = o.meshRefs.get(index) ? now : mesh.lastUsed;
			if ((o.meshRefs.get(index) || 0) === 0 && now - mesh.lastUsed > 12000) {
				releaseObjekteMesh(mesh);
				o.meshes.delete(index);
			}
		}
	}

	async function loadObjekteBlock(block) {
		const o = state.objekte;
		const generation = o.generation;
		o.blockPending.add(block.key);
		o.blockLoading += 1;
		try {
			const response = await fetchTimeout(
				'objekte/r' + o.region + '/' + block.by + '_' + block.bx + '.json?v='
					+ OBJ_PACKAGE_VERSION, 15000);
			if (response.status === 404) {
				o.blocks.set(block.key, { ...block, empty: true, rows: [], anchors: [] });
				return;
			}
			if (!response.ok) throw new Error('HTTP ' + response.status);
			const data = await response.json();
			if (generation !== o.generation) return;
			const rows = [];
			const anchors = [];
			const meshCounts = new Map();
			// Only the placement follows the regional terrain; keep mesh scale.
			const originScale = vertical() / OBJ_EXPORT_VERTICAL;
			for (const object of data.objekte || []) {
				const [kind, , index, x, y, z, qx, qy, qz, qw, sx, sy, sz, , , name] = object;
				if (!(OBJ_LAYER_BITS & (1 << kind))) continue;
				// Explicit open variants remain in the catalogue. The layer
				// only draws doors in their static, non-open base geometry.
				if (kind === 4 && o.openDoorNames.has(name)) continue;
				const entry = o.pool.meshes[index];
				if (!entry || !entry.st || !entry.st.length) continue;
				const attrs = new Float32Array(10);
				attrs[0] = x;
				attrs[1] = y * originScale;
				attrs[2] = z;
				attrs[3] = qx;
				attrs[4] = qy;
				attrs[5] = qz;
				attrs[6] = qw;
				attrs[7] = sx;
				attrs[8] = sy;
				attrs[9] = sz;
				const extent = Math.hypot(entry.b[0], entry.b[1], entry.b[2],
					entry.b[3], entry.b[4], entry.b[5]);
				const radius = extent * Math.max(Math.abs(sx), Math.abs(sy), Math.abs(sz));
				const row = { kind, mesh: index, attrs, x, y: attrs[1], z, radius };
				if (entry.depthMask && o.depthMaskNames.has(name)) row.depthMask = true;
				if (kind === 0) {
					const anchor = buildingAnchor(row, entry);
					if (anchor) {
						row.anchor = anchor;
						anchors.push(anchor);
					}
				}
				rows.push(row);
				meshCounts.set(index, (meshCounts.get(index) || 0) + 1);
			}
			o.blocks.set(block.key, { ...block, rows, anchors, meshCounts, empty: rows.length === 0 });
			addBlockAnchors(block.key, anchors);
			invalidateShadow();
			for (const [index, count] of meshCounts) {
				o.meshRefs.set(index, (o.meshRefs.get(index) || 0) + count);
			}
		} catch (error) {
			if (generation === o.generation) {
				o.blocks.set(block.key, { ...block, empty: true, rows: [], error: true });
				console.warn('Objektblock fehlt:', block.key, error.message);
			}
		} finally {
			o.blockPending.delete(block.key);
			o.blockLoading -= 1;
		}
	}

	function updateObjekte(now) {
		const o = state.objekte;
		if (!o.pool) return;
		// Let the terrain ring paint first; object requests would otherwise
		// compete for the browser's six connections with heights and tiles.
		if (!o.booted) {
			if (!state.terrainReady && now - o.waitStart < 8000) return;
			o.booted = true;
		}
		const reach = OBJ_BLOCK_RADIUS * BLOCK;
		const wanted = [];
		for (const block of o.blockList) {
			if (o.blocks.has(block.key) || o.blockPending.has(block.key)) continue;
			const distance = Math.hypot(block.x - cam.x, block.z - cam.z);
			if (distance > reach) continue;
			if (!nodeAtBlock(block.bx, block.by)) continue;
			wanted.push({ ...block, distance });
		}
		wanted.sort((a, b) => a.distance - b.distance);
		for (const block of wanted) {
			if (o.blockLoading >= OBJ_BLOCK_PARALLEL) break;
			loadObjekteBlock(block);
		}
		pumpObjekteMeshes();
		pumpObjekteStages();
		pumpObjekteTextures();
		pumpObjekteZweitTextures();
		pumpObjekteNormalTextures();
		pumpObjekteMips(now);
		pumpSkirtDepths();
		pruneObjekte();
	}

	// The stage follows the instance's own distance. Hysteresis lives on the
	// row, so one close instance no longer forces the whole mesh to its near
	// stage — the reason a town drew 1.1 million triangles at distance 8.
	function chooseObjekteStage(mesh, distance, row) {
		const o = state.objekte;
		const ranges = objekteRanges(mesh);
		const last = ranges.length - 1;
		let next = row.stage === undefined ? 0 : row.stage;
		while (next < last && distance > ranges[next] * OBJ_MERGE_MARGIN) next += 1;
		while (next > 0 && distance < ranges[next - 1] / OBJ_MERGE_MARGIN) next -= 1;
		if (row.stage !== next) {
			if (row.stage !== undefined) {
				o.lodSwitches += 1;
				o.lastFrameSwitches += 1;
			}
			row.stage = next;
		}
		return next;
	}

	// Visibility is its own limit per mesh: a stage tail beyond its pixel
	// range, capped at the fog. The per-instance dead band keeps an object
	// drawn until it is OBJ_VIS_MARGIN past the limit.
	function objekteVisible(mesh, row, distance) {
		const visibility = mesh.visibility;
		const limit = row.vis === false ? visibility / OBJ_VIS_MARGIN : visibility * OBJ_VIS_MARGIN;
		if (distance - row.radius > limit) {
			row.vis = false;
			return false;
		}
		row.vis = true;
		return true;
	}

	function objekteRanges(mesh) {
		const height = viewHeight();
		if (!mesh.ranges || mesh.rangeHeight !== height) {
			const stages = mesh.entry.st || [];
			mesh.ranges = stages.map((stage) =>
				stage.d * height / (FOV_FACTOR * OBJ_PIXEL_ERROR));
			mesh.rangeHeight = height;
			// The widest stage, not the last one: a chain whose detail values
			// are not monotonic would otherwise hide the mesh at a size where
			// its coarsest stage is still several pixels wide. The small tail
			// is the dead band against a pop at exactly one pixel.
			const far = mesh.ranges.length ? Math.max(...mesh.ranges) : 0;
			mesh.visibility = Math.min(OBJ_FAR + BLOCK, far * OBJ_VIS_TAIL);
		}
		return mesh.ranges;
	}

	function objekteBatchData(index, level) {
		const o = state.objekte;
		const key = index * 8 + level;
		let data = o.batchData.get(key);
		if (!data) {
			data = new Float32Array(64 * 10);
			o.batchData.set(key, data);
		}
		return data;
	}

	function renderSkirts(eyePos) {
		const o = state.objekte;
		const gl = state.gl;
		o.skirtCount = 0;
		const skirt = o.skirt;
		if (!skirt || !o.anchorCount || !o.blocks.size) return;
		const reach = OBJ_FAR + 4;
		const out = o.skirtData;
		let count = 0;
		for (const block of o.blocks.values()) {
			if (!block.anchors || !block.anchors.length) continue;
			if (Math.hypot(block.x - eyePos[0], block.z - eyePos[2]) > reach + BLOCK) continue;
			for (const anchor of block.anchors) {
				const depth = anchor.skirtDepth;
				if (!depth) continue;
				const dx = anchor.x - eyePos[0];
				const dz = anchor.z - eyePos[2];
				if (dx * dx + dz * dz > reach * reach) continue;
				if (count * 10 + 10 > out.length) {
					const next = new Float32Array(out.length * 2);
					next.set(out);
					o.skirtData = next;
					return renderSkirts(eyePos);
				}
				const f = count * 10;
				out[f] = anchor.x;
				out[f + 1] = anchor.base + 0.008;
				out[f + 2] = anchor.z;
				out[f + 3] = 0;
				out[f + 4] = Math.sin(anchor.yaw / 2);
				out[f + 5] = 0;
				out[f + 6] = Math.cos(anchor.yaw / 2);
				out[f + 7] = anchor.hx * 1.03;
				out[f + 8] = depth;
				out[f + 9] = anchor.hz * 1.03;
				count += 1;
			}
		}
		if (!count) return;
		if (count > skirt.capacity) {
			const capacity = 1 << Math.ceil(Math.log2(count));
			gl.deleteBuffer(skirt.instanceBuffer);
			skirt.instanceBuffer = gl.createBuffer();
			gl.bindBuffer(gl.ARRAY_BUFFER, skirt.instanceBuffer);
			gl.bufferData(gl.ARRAY_BUFFER, capacity * 10 * 4, gl.DYNAMIC_DRAW);
			skirt.capacity = capacity;
			bindObjekteInstances(skirt.vao, skirt.instanceBuffer);
		}
		gl.bindBuffer(gl.ARRAY_BUFFER, skirt.instanceBuffer);
		gl.bufferSubData(gl.ARRAY_BUFFER, 0, out, 0, count * 10);
		gl.bindVertexArray(skirt.vao);
		gl.disable(gl.CULL_FACE);
		gl.uniform1f(o.loc.twoSided, 1);
		gl.drawElementsInstanced(gl.TRIANGLES, skirt.count, gl.UNSIGNED_INT, 0, count);
		o.skirtCount = count;
	}

	// The skirt depth needs the drawn terrain. Sampling it for every building
	// each frame is wasted work, so the value is cached per anchor and only a
	// small batch is measured per frame while the layer streams in.
	function pumpSkirtDepths(budget = 160) {
		const o = state.objekte;
		if (!o.anchorCount || !o.skirt) return;
		const reach = OBJ_FAR + 6;
		for (const block of o.blocks.values()) {
			if (!block.anchors || !block.anchors.length) continue;
			if (Math.hypot(block.x - cam.x, block.z - cam.z) > reach + BLOCK) continue;
			for (const anchor of block.anchors) {
				if (anchor.skirtDepth !== null && anchor.skirtDepth !== undefined) continue;
				if (Math.hypot(anchor.x - cam.x, anchor.z - cam.z) > reach) continue;
				let low = Infinity;
				for (let i = 0; i < 8; i += 1) {
					const angle = i * Math.PI / 4;
					const lx = Math.cos(angle) * anchor.hx * 1.02;
					const lz = Math.sin(angle) * anchor.hz * 1.02;
					const px = anchor.x + anchor.c * lx + anchor.s * lz;
					const pz = anchor.z - anchor.s * lx + anchor.c * lz;
					let h = drawnHeight(px, pz);
					if (!Number.isFinite(h)) h = terrainY(px, pz);
					if (Number.isFinite(h)) low = Math.min(low, h);
				}
				const top = anchor.base + 0.008;
				anchor.skirtDepth = Number.isFinite(low)
					? Math.min(ANCHOR_DEPTH + 0.02, Math.max(0, top - low)) : 0;
				if (anchor.skirtDepth < 0.006) anchor.skirtDepth = 0;
				budget -= 1;
				if (budget <= 0) return;
			}
		}
	}

	function renderObjekte(planes, mvp, eyePos, light) {
		const o = state.objekte;
		o.drawn = 0;
		o.drawnByKind.fill(0);
		o.draws = 0;
		o.triangles = 0;
		o.lastFrameSwitches = 0;
		o.drawnBlocks = 0;
		if (!o.pool || !o.textureArrays.length || !o.program) return;
		if (!o.layerMask) return;
		const batches = o.batches;
		for (const batch of batches.values()) {
			batch.count = 0;
			batch.nearest = Infinity;
			batch.byKind.fill(0);
			if (batch.levels) {
				for (const slot of batch.levels) if (slot) slot.count = 0;
			}
		}
		const cut = OBJ_FAR + 4;
		for (const block of o.blocks.values()) {
			if (!block.rows || !block.rows.length) continue;
			if (!nodeAtBlock(block.bx, block.by)) continue;
			o.drawnBlocks += 1;
			for (const row of block.rows) {
				if (row.depthMask) continue;
				if (!(o.layerMask & (1 << row.kind))) continue;
				const dx = row.x - eyePos[0];
				const dz = row.z - eyePos[2];
				if (dx * dx + dz * dz > cut * cut) continue;
				const y = row.y;
				const r = row.radius;
				if (!inFrustum(planes, row.x - r, y - r, row.z - r,
					row.x + r, y + r, row.z + r)) continue;
				const mesh = o.meshes.get(row.mesh);
				if (!mesh) {
					ensureObjekteMesh(row.mesh, Math.hypot(dx, dz));
					continue;
				}
				const distance = Math.hypot(dx, dz);
				// Visibility is its own decision, not the last stage's detail:
				// an object stays until its coarsest stage is a third of a
				// pixel, so it never blinks out while still readable.
				objekteRanges(mesh);
				if (!objekteVisible(mesh, row, distance)) continue;
				let level = chooseObjekteStage(mesh, distance, row);
				if (!mesh.stages[level]) {
					ensureObjekteStage(mesh, level, distance);
					level = loadedObjekteStage(mesh, level);
					if (level < 0) continue;
				}
				let batch = batches.get(row.mesh);
				// A released mesh leaves its batch behind; the reloaded mesh is
				// a new object. Re-point the batch instead of drawing nothing.
				if (!batch || batch.mesh !== mesh) {
					batch = { mesh, count: 0, nearest: Infinity, levels: [],
						byKind: new Uint32Array(o.drawnByKind.length) };
					batches.set(row.mesh, batch);
				}
				batch.nearest = Math.min(batch.nearest, Math.max(0, distance - r));
				let slot = batch.levels[level];
				if (!slot) {
					slot = { count: 0, data: objekteBatchData(row.mesh, level) };
					batch.levels[level] = slot;
				}
				if (slot.count * 10 + 10 > slot.data.length) {
					const next = new Float32Array(slot.data.length * 2);
					next.set(slot.data);
					slot.data = next;
					o.batchData.set(row.mesh * 8 + level, next);
				}
				slot.data.set(row.attrs, slot.count * 10);
				slot.count += 1;
				batch.count += 1;
				batch.byKind[row.kind] += 1;
			}
		}
		const gl = state.gl;
		const loc = o.loc;
		gl.useProgram(o.program);
		gl.uniformMatrix4fv(loc.mvp, false, mvp);
		gl.uniform3fv(loc.eye, eyePos);
		gl.uniform3fv(loc.light, light);
		gl.uniform3fv(loc.ambient, AMBIENT);
		gl.uniform3fv(loc.sun, SUN);
		gl.uniform3fv(loc.hemi, SKY.hemisphaereDifferenz);
		gl.uniform1f(loc.fogNear, FOG_NEAR);
		gl.uniform1f(loc.fogFar, FOG_FAR);
		gl.uniform2f(loc.center, cam.x, cam.z);
		gl.uniform1f(loc.radius, liveRadius());
		bindShadowUniforms(loc);
		gl.uniform1i(loc.albedo, 0);
		gl.uniform1i(loc.albedoPlant, 1);
		gl.uniform1i(loc.zweiteFarbe, 2);
		gl.uniform1f(loc.zweitfarbeSkala, o.zweitScale);
		gl.uniform1f(loc.zweitfarbeAn, o.zweitOn && o.zweitArray ? 1 : 0);
		gl.uniform1i(loc.normale, 3);
		gl.uniform1f(loc.normalAn, o.normalOn && o.normalArray ? 1 : 0);
		gl.uniform1f(loc.normalFlip, o.normalFlip ? -1 : 1);
		gl.activeTexture(gl.TEXTURE0);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, o.textureArrays[0].texture);
		gl.activeTexture(gl.TEXTURE1);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY,
			(o.textureArrays[1] || o.textureArrays[0]).texture);
		gl.activeTexture(gl.TEXTURE2);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY,
			o.zweitArray ? o.zweitArray.texture : o.textureArrays[0].texture);
		gl.activeTexture(gl.TEXTURE3);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY,
			o.normalArray ? o.normalArray.texture : (o.textureArrays[0] || o.zweitArray).texture);
		gl.enable(gl.DEPTH_TEST);
		for (const batch of batches.values()) {
			if (!batch.count) continue;
			const mesh = batch.mesh;
			if (!mesh.stages.length) continue;
			const wasser = meshWasser(mesh);
			gl.uniform1f(loc.waterOn, wasser ? 1 : 0);
			if (wasser) gl.uniform4f(loc.water, wasser[0], wasser[1], wasser[2], wasser[3]);
			for (let level = 0; level < batch.levels.length; level += 1) {
				const slot = batch.levels[level];
				if (!slot || !slot.count) continue;
				const stage = mesh.stages[level];
				if (!stage) continue;
				if (slot.count > mesh.capacity) {
					const capacity = 1 << Math.ceil(Math.log2(slot.count));
					gl.deleteBuffer(mesh.instanceBuffer);
					mesh.instanceBuffer = gl.createBuffer();
					gl.bindBuffer(gl.ARRAY_BUFFER, mesh.instanceBuffer);
					gl.bufferData(gl.ARRAY_BUFFER, capacity * 10 * 4, gl.DYNAMIC_DRAW);
					mesh.capacity = capacity;
					for (const other of mesh.stages) {
						if (!other) continue;
						bindObjekteInstances(other.vao, mesh.instanceBuffer);
						if (other.shadowVao) bindObjekteInstancesShadow(other.shadowVao, mesh.instanceBuffer);
					}
				}
				gl.bindBuffer(gl.ARRAY_BUFFER, mesh.instanceBuffer);
				gl.bufferSubData(gl.ARRAY_BUFFER, 0, slot.data, 0, slot.count * 10);
				gl.bindVertexArray(stage.vao);
				if (stage.twoSided) gl.disable(gl.CULL_FACE);
				else gl.enable(gl.CULL_FACE);
				gl.uniform1f(loc.twoSided, stage.twoSided ? 1 : 0);
				gl.drawElementsInstanced(gl.TRIANGLES, stage.count, gl.UNSIGNED_INT, 0, slot.count);
				o.drawn += slot.count;
				o.draws += 1;
				o.triangles += slot.count * stage.count / 3;
			}
			for (let kind = 0; kind < o.drawnByKind.length; kind += 1) {
				o.drawnByKind[kind] += batch.byKind[kind];
			}
		}
		renderSkirts(eyePos);
		gl.bindVertexArray(null);
		gl.disable(gl.CULL_FACE);
	}

	function indexMarkers() {
		for (const row of state.markers) {
			const x = row[3];
			const z = row[4];
			const key = Math.floor(x / 2) + ',' + Math.floor(z / 2);
			if (!state.markerGrid.has(key)) state.markerGrid.set(key, []);
			state.markerGrid.get(key).push(row);
		}
	}

	function jumpTo(frame) {
		if (!frame) return;
		vel.x = vel.z = vel.lift = 0;
		cam.x = (frame.west + frame.east) / 2;
		cam.z = (frame.south + frame.north) / 2;
		const width = Math.max(frame.east - frame.west, frame.north - frame.south);
		cam.dist = clamp(width * 0.55, 8, MAX_DIST);
		cam.yaw = 0;
		cam.pitch = 0.62;
		cam.lift = 0;
		cam.y = terrainY(cam.x, cam.z);
	}

	/* ---- streamed terrain: quadtree nodes -------------------------------- */
	//
	// A node covers 2^level blocks. The first two levels use client block
	// heights; the remaining levels use the server's every-fourth-sample grid.
	// Subdividing those already planar triangles adds no terrain detail.
	// Neighbouring nodes share sample positions. Where a finer node meets a
	// coarser one, its edge vertices are pulled onto the coarse node's straight
	// edge, so no crack opens between levels.

	// ---- LOD rule ------------------------------------------------------
	// A world detail of size e appears in d as e * H / (FOV_FACTOR * d)
	// pixels. A grid whose sample spacing is e is good while that stays at or
	// below MAX_PIXEL_ERROR; so the distance a grid still covers is
	//   d = e * H / (FOV_FACTOR * MAX_PIXEL_ERROR).
	// The texture rule is the same thought from the other side: a tile level n
	// has TEXELS_PER_UNIT / 2^n texels per unit, and one texel may be at most
	// one pixel wide at distance d = H / (FOV_FACTOR * TEXELS_PER_UNIT / 2^n).
	const FOV_VERTICAL = 45 * Math.PI / 180;
	const FOV_FACTOR = 2 * Math.tan(FOV_VERTICAL / 2);   // 0.828
	const MAX_PIXEL_ERROR = 1;                            // px
	const MERGE_ERROR_FACTOR = 2;                         // merge below half the error
	const NODE_MERGE_MARGIN = 1.08;                       // spatial dead band, also in flight
	const TEXELS_PER_UNIT = 250;                          // 200 px / 0.8 units
	const SAMPLE = 0.8 / 32;                              // 0.025 units, 33^2 per block
	const TERRACE_SUPPORT = Math.SQRT2 * SAMPLE;
	const LEVEL_STEP = [1, 1, 1, 2, 4];                   // 33^2 ... 9^2 per block
	const NODE_BLOCKS = [1, 2, 4, 8, 16];                 // node size per level
	const NODE_MAX = LEVEL_STEP.length - 1;
	const LEAD_SECONDS = 2;
	const STILL_EPSILON = 0.01;                           // units per frame
	const STILL_FRAMES = 2;
	const LOAD_RADIUS = 46;
	const FOG_NEAR = 24;
	const FOG_FAR = 40;
	// Objects: the same LOD rule as the terrain, one square texture array, one
	// instanced draw per visible (mesh, stage). Blocks stream in a radius
	// around the camera; nothing beyond the fog is drawn.
	const OBJ_FAR = 38;
	const OBJ_BLOCK_RADIUS = 44;
	// Kept block lists: the ring of blocks with content inside the object
	// radius. The prepared pool has 3.689 (region 1, before 14.12.2026) and
	// 4.954 (region 1, decided rest) content blocks, so 2.208 lie in reach.
	// 2.200 dropped the farthest eight every frame and re-fetched them; the
	// cap sits above the ring now (memory: the row lists of 2.208 blocks).
	const OBJ_KEEP = 3200;
	const OBJ_BLOCK_PARALLEL = 8;
	const OBJ_MESH_PARALLEL = 5;
	const OBJ_STAGE_PARALLEL = 4;
	const OBJ_TEXTURE_PARALLEL = 4;
	const OBJ_MERGE_MARGIN = 1.08;
	// LOD and visibility are two decisions. The stage follows the per-instance
	// distance; the mesh's own visibility ends at its widest stage tail, where
	// the triangles are OBJ_VIS_TAIL pixels across, so an object never
	// disappears while a pixel of it is still readable. OBJ_VIS_MARGIN is the
	// dead band of the visibility on top of the stage band.
	const OBJ_VIS_TAIL = 1.15;
	const OBJ_VIS_MARGIN = 1.04;
	// Object triangles may be 1.5 px across before the next stage takes over.
	// The terrain keeps 1 px; an object moved by a whole stage earlier is a
	// third to a half of its triangles at the same silhouette, and a house at
	// two units still draws its near stage (its first range is 6+ units).
	const OBJ_PIXEL_ERROR = 1.5;
	const OBJ_TEXTURE_SIZE = 256;
	// Bump together with the pool format so a browser never mixes a cached
	// pool of one format with meshes or textures of another. Version 3 ships
	// the repaired albedos (RGB before the resize); the old export blackened
	// 337 non-cutout textures, so a cached v2 texture must not be reused.
	// Version 8 serves one shared pool for all regions plus generated tree far
	// cards; both change the meaning of the packed mesh stages. Version 9 takes
	// the alpha test from the material's shader instead of its texture
	// histogram, so the material `a` values and a part of the albedos differ.
	// Version 10 adds the classes 6 Mauerwerk and 7 Wasser (the proven export
	// rule of 13.12.2026), so block rows may carry kind bits the older pool
	// never had. Version 11 adds the second colour slot (`material.z`/`zr`,
	// `zweitefarben`, textureSet 2) and with it an extra layer/repeat pair per
	// vertex: a v10 pool has no such field and its texture arrays are wrong for
	// the new shader.
	// Version 12 adds the normal-map slot (`material.n`/`nr`, `normalen`,
	// textureSet 3, a LINEAR 256 px array) and the vertex tangent frame in the
	// mesh binary (version 3: four more bytes per vertex). A v11 pool has
	// neither and its meshes have no frame, so the browser must not mix them.
	const OBJ_PACKAGE_VERSION = 12;
	// 18 floats (72 bytes): position 3, normal 3, UV 2, albedo repeat 2, albedo
	// layer, set, second colour layer, second colour repeat 2, then the RGBA
	// tint as four bytes (float 15 = byte offset 60), the tangent frame as four
	// bytes at 64 (unit tangent as three int8 ×127 plus the handedness as
	// int8) and the normal-map slot as four bytes at 68 (layer as uint16,
	// tiling as two uint8). The normal slot comes from the pool's material, not
	// from the mesh binary: the loader writes it while it walks the stage's
	// slots. The client stores two full float3 tangents; this keeps the same
	// direction at 1/6 of the bytes.
	const OBJ_VERTEX_FLOATS = 18;
	const OBJ_VERTEX_TANGENT_OFFSET = 64;
	const OBJ_VERTEX_NORMAL_OFFSET = 68;
	const OBJ_VERTEX_STRIDE = OBJ_VERTEX_FLOATS * 4;
	const OBJ_MIP_MS = 400;
	const OBJ_EXPORT_VERTICAL = 0.005; // build_objekte.py: BUILDING_VERTICAL
	const TEX_CACHE = 360;
	const RADAR_SAMPLES = 64;
	const RADAR_ROWS = 4 * (TEX_CACHE + 1);
	// Left, right, top, bottom in texture coordinates; world Y grows north.
	const RADAR_NEIGHBOURS = [[-1, 0], [1, 0], [0, 1], [0, -1]];
	const NO_RADAR_MATCH = new Float32Array(4).fill(-1);
	const TEX_UPLOADS = 3;
	const TEX_PARALLEL = 6;
	const NODE_VERTS = 24000;
	const NODE_KEEP = 520;

	// H = drawing buffer height in pixels, re-read every frame so the rule
	// follows the window instead of a fixed number.
	function viewHeight() {
		const canvas = el.szene;
		return Math.max(320, canvas ? canvas.height : 900);
	}

	function geometryRange(level) {
		return SAMPLE * LEVEL_STEP[level] * viewHeight() / (FOV_FACTOR * MAX_PIXEL_ERROR);
	}

	function textureRange(level) {
		return viewHeight() / (FOV_FACTOR * TEXELS_PER_UNIT / Math.pow(2, level));
	}

	// Projected error of a node's grid in pixels. This is also its priority.
	function pixelError(level, distance) {
		return SAMPLE * LEVEL_STEP[level] * viewHeight() / (FOV_FACTOR * Math.max(distance, 0.001));
	}

	// Texture rule: finest tile level whose texel is at most one pixel wide.
	function textureLevelFor(distance) {
		for (let level = 0; level <= 5; level += 1) {
			if (distance <= textureRange(level)) return level;
		}
		return 5;
	}

	// Geometry rule: a node of 2^level blocks can use 32 * 2^level / step + 1
	// points. The step grows with the node so no mesh exceeds 129^2 points,
	// which caps the level whose grid is still fine enough at this distance.
	function geometryMaxLevel(distance) {
		if (distance <= geometryRange(0)) return 2;
		if (distance <= geometryRange(1)) return 3;
		return 4;
	}

	// The one rule: the coarser of the texture and the geometry demand.
	function lodLevelFor(distance) {
		return Math.min(textureLevelFor(distance), geometryMaxLevel(distance));
	}

	const nodeKey = (level, nx, ny) => level + ':' + nx + ':' + ny;
	// Height grids are looked up per sample and per marker march: numeric keys
	// keep that out of string allocation.
	const gridId = (level, nx, ny) => level * 65536 + ny * 256 + nx;
	const texKey = (level, tx, ty) => level + ':' + tx + ':' + ty;
	const nodeBlocks = (level) => NODE_BLOCKS[level];
	const surfaceStep = (level) => level < 2 ? LEVEL_STEP[level] : 4;
	const nodeSide = (level) => 32 * nodeBlocks(level) / surfaceStep(level);

	function blockKey(bx, by) {
		return bx + ',' + by;
	}

	// A stalled request must not hold the queue forever.
	function fetchTimeout(url, ms) {
		const abort = new AbortController();
		const timer = setTimeout(() => abort.abort(), ms);
		return fetch(url, { signal: abort.signal }).finally(() => clearTimeout(timer));
	}

	function clearGround() {
		const ground = state.ground;
		if (!ground) return;
		ground.controller.abort();
		for (const entry of ground.uploads) entry.bitmap.close();
		const gl = state.gl;
		for (const pool of ground.pools) gl.deleteTexture(pool.texture);
		gl.deleteTexture(ground.mask);
		gl.deleteTexture(ground.edge);
		state.ground = null;
	}

	/* ---- live ground ---------------------------------------------------- */
	// The package is produced by build_live_boden.py: per block a 33x33 height
	// grid, the client triangle index buffer and the layer table; masks and
	// textures are shared by DID. The switch starts the stream; the bake stays
	// off and the radar layer under the splats is the fallback for gaps and
	// outside the streamed area.

	function clearLive() {
		const live = state.live;
		if (!live) return;
		live.controller.abort();
		for (const entry of live.blocks.values()) releaseLiveBlock(entry);
		live.blocks.clear();
		for (const record of live.textures.values()) {
			if (record && record.tex) state.gl.deleteTexture(record.tex);
		}
		live.textures.clear();
		if (live.far) {
			for (const texture of live.far.arrays) if (texture) state.gl.deleteTexture(texture);
		}
		if (live.materialTable) state.gl.deleteTexture(live.materialTable.texture);
		state.live = null;
	}

	// The seven game regions the ground export covers. Before the manifest has
	// arrived live is offered for them; the manifest then answers which ones
	// really carry blocks.
	const LIVE_REGIONEN = [1, 2, 3, 4, 5, 6, 14];

	// Live is the only ground view since 14.12.2026: the "Bake-Boden" and
	// "Radar" buttons are gone and a stored preference is ignored. The bake
	// ground and the bare radar view stay in the code behind this constant so
	// they can be restored as a rollback; nothing else reaches them.
	const NUR_LIVE_BODEN = true;

	function liveRegionKnown(region) {
		const live = state.live;
		if (live?.manifest?.regionen) return Boolean(live.manifest.regionen[String(region)]);
		if (live?.manifest?.bloecke) return (live.manifest.region || 1) === region;
		return LIVE_REGIONEN.includes(region);
	}

	function dropLiveMaterialTable(live) {
		if (!live.materialTable) return;
		state.gl.deleteTexture(live.materialTable.texture);
		live.gpuBytes -= live.materialTable.bytes || 0;
		live.materialTable = null;
	}

	function releaseLiveRegion(live) {
		for (const entry of live.blocks.values()) releaseLiveBlock(entry);
		live.blocks.clear();
		live.wanted = [];
		live.cursor = 0;
		live.pendingKeys.clear();
		live.failed.clear();
		live.totalBlocks = 0;
		live.regionData = null;
		live.materialien = null;
		dropLiveMaterialTable(live);
		live.planDirty = true;
	}

	// One region's block rows and material table. The manifest carries counts
	// and index paths only; a region's rows load when that region is opened, so
	// the cold start does not parse all 52.974 blocks.
	async function ensureLiveRegion(live, region) {
		if (!live?.manifest) return null;
		const manifest = live.manifest;
		if (!manifest.regionen) {
			// Format 11/12 single-region manifest: one table, one block list. Its
			// layer rows are objects; the per-region indexes use arrays. Normalise
			// once so the draw path has one shape.
			if (!live.regionData) {
				const rows = {};
				for (const [key, row] of Object.entries(manifest.bloecke)) {
					rows[key] = { x: row.x, y: row.y, g: row.g, u: row.u,
						h: row.h, i: row.i, b: row.b,
						l: (row.l || []).map((layer) => Array.isArray(layer) ? layer
							: [layer.m, layer.k, layer.s, layer.c, layer.f]) };
				}
				live.regionData = { region: manifest.region || 1, bloecke: rows,
					materialien: manifest.materialien };
				live.materialien = manifest.materialien;
				live.totalBlocks = Object.keys(rows).length;
			}
			return live.regionData;
		}
		const info = manifest.regionen[String(region)];
		if (!info) {
			// No package for this region: an empty set stops the planner from
			// asking again every frame; the radar stays the ground.
			live.regionData = { region, bloecke: {}, materialien: {} };
			live.materialien = {};
			live.totalBlocks = 0;
			live.planDirty = true;
			return live.regionData;
		}
		if (live.regionData && live.regionData.region === region) return live.regionData;
		if (live.regionLoad?.region === region) return live.regionLoad.promise;
		const load = { region, promise: null };
		live.regionLoad = load;
		load.promise = (async () => {
			const data = await liveFetch('liveboden/' + info.index, true);
			if (state.live !== live || live.regionLoad !== load) return null;
			if (live.regionData && live.regionData.region !== region) releaseLiveRegion(live);
			live.regionData = { region, bloecke: data.bloecke || {},
				materialien: data.materialien || {} };
			live.materialien = live.regionData.materialien;
			live.totalBlocks = Object.keys(live.regionData.bloecke).length;
			live.planDirty = true;
			if (state.liveExtraRegionen?.length) await loadLiveExtras(live);
			return live.regionData;
		})().catch((error) => {
			if (state.live === live && live.regionLoad === load) {
				live.regionLoad = null;
				console.warn('Live-Region', region, error.message || error);
			}
			return null;
		});
		return load.promise;
	}

	// Diagnostic extras: a second region drawn beside the current one, used to
	// look at a region boundary. The shader has one material texture, so an
	// extra region is only drawn when its table matches the current one — the
	// export gives regions 4 and 5 the same table (0x19000007) by the client's
	// own regional definition, so their seam can be checked without remapping.
	async function loadLiveExtras(live) {
		if (!live?.manifest?.regionen) return [];
		live.extraDaten = live.extraDaten || new Map();
		const base = live.regionData?.materialien;
		const kept = [];
		for (const region of state.liveExtraRegionen || []) {
			if (region === live.regionData?.region) continue;
			const info = live.manifest.regionen[String(region)];
			if (!info) continue;
			if (!live.extraDaten.has(region)) {
				const data = await liveFetch('liveboden/' + info.index, true);
				if (state.live !== live) return kept;
				live.extraDaten.set(region, { region, bloecke: data.bloecke || {},
					materialien: data.materialien || {} });
			}
			// A different table is fine: every block carries its own region's
			// table into the layer lookup. The far raster stays region 1 only.
			kept.push(region);
		}
		state.liveExtraRegionen = kept;
		live.planDirty = true;
		return kept;
	}

	async function setLiveExtraRegionen(regionen) {
		state.liveExtraRegionen = (regionen || []).map(Number).filter(Boolean);
		const live = state.live;
		if (!live?.manifest) return state.liveExtraRegionen;
		if (!live.regionData) await ensureLiveRegion(live, state.region);
		return loadLiveExtras(live);
	}

	function liveStats() {
		const live = state.live;
		if (!live) return null;
		let area = 0;
		let gaps = 0;
		for (const entry of live.blocks.values()) {
			area += 1;
			gaps += entry.g || 0;
		}
		return {
			on: state.liveOn, ready: Boolean(live.manifest), error: live.error,
			region: live.regionData?.region || null,
			regionen: live.manifest?.regionen ? Object.keys(live.manifest.regionen).length : 1,
			indexBlocks: live.regionData ? Object.keys(live.regionData.bloecke).length : 0,
			extra: (state.liveExtraRegionen || []).slice(),
			blocks: live.blocks.size, wanted: live.wanted?.length || 0,
			pending: live.pending || 0, failed: live.failed?.size || 0,
			textures: live.textures.size, textureBytes: live.textureBytes,
			masks: live.maskCount, gpuBytes: live.gpuBytes,
			bytes: live.bytes, requests: live.requests,
			firstFrameMs: live.firstFrameMs, gapShare: area ? gaps / area : 0,
			releases: live.releases || 0,
			draws: live.draws || 0, layers: live.layers || 0,
			basisDraws: live.basisDraws || 0, basisCells: live.basisCells || 0,
			farDraws: live.farDraws || 0, farTriangles: live.farTriangles || 0,
			nearBlocks: live.nearBlocks || 0, midBlocks: live.midBlocks || 0,
			farBlocks: live.farBlocks || 0,
			farBytes: live.far?.bytes || 0, farReady: Boolean(live.far?.ready),
			gpuGeometrie: live.gpuGeometrie || 0, gpuMasken: live.gpuMasken || 0,
			gpuFern: live.gpuFern || 0, gpuBasis: live.gpuBasis || 0,
			gpuTexturen: live.textureBytes || 0,
			layerPending: [...live.blocks.values()].filter((e) => e.layersLoading || e.growing).length,
			bundleBytes: live.bundleBytes || 0, bundleCount: live.bundleCount || 0,
			bundleMax: live.bundleMax || 0,
			limit: LIVE_GPU_LIMIT, total: live.totalBlocks || 0,
			startedAt: live.startedAt,
		};
	}

	async function liveFetch(path, json = false) {
		const live = state.live;
		const response = await fetch(path, { signal: live.controller.signal });
		if (!response.ok) throw new Error(path + ': HTTP ' + response.status);
		if (json) {
			const text = await response.text();
			live.bytes += text.length;
			live.requests += 1;
			return JSON.parse(text);
		}
		const buffer = await response.arrayBuffer();
		live.bytes += buffer.byteLength;
		live.requests += 1;
		return buffer;
	}

	function startLive() {
		if (state.live) return;
		const live = {
			controller: new AbortController(), manifest: null, blocks: new Map(),
			textures: new Map(), wanted: [], pending: 0, cursor: 0,
			failed: new Set(), pendingKeys: new Set(), gpuBytes: 0,
			textureBytes: 0, maskCount: 0, bytes: 0, requests: 0,
			gpuGeometrie: 0, gpuMasken: 0, gpuFern: 0, gpuBasis: 0,
			bundleBytes: 0, bundleCount: 0, bundleMax: 0,
			firstFrameMs: 0, startedAt: 0, draws: 0, layers: 0,
			basisDraws: 0, basisCells: 0,
			planDirty: true, planX: 0, planZ: 0, error: null, totalBlocks: 0,
		};
		state.live = live;
		live.startedAt = performance.now();
		liveFetch('liveboden/manifest.json', true)
			.then((manifest) => {
				if (state.live !== live) return;
				if (manifest.format < 11 || manifest.format > 12
					|| !(manifest.bloecke || manifest.regionen)) {
					throw new Error('Live-Boden: unerwartetes Manifest ' + manifest.format);
				}
				live.manifest = manifest;
				live.totalBlocks = manifest.regionen
					? Object.values(manifest.regionen).reduce((n, row) => n + (row.bloecke || 0), 0)
					: Object.keys(manifest.bloecke).length;
				live.planDirty = true;
				ensureLiveRegion(live, state.region).catch(() => {});
				if (state.liveFarMode === 'raster') ensureLiveFar(live).catch(() => {});
			})
			.catch((error) => {
				if (state.live !== live || live.controller.signal.aborted) return;
				live.error = String(error.message || error);
				console.warn('Live-Boden:', live.error);
				state.liveOn = false;
				const button = $('liveboden');
				if (button) button.setAttribute('aria-pressed', 'false');
			});
	}

	function releaseLiveBlock(entry) {
		const gl = state.gl;
		const live = state.live;
		for (const texture of new Set(entry.masks.values())) gl.deleteTexture(texture);
		if (entry.basis) {
			gl.deleteBuffer(entry.basis.ibo);
			gl.deleteTexture(entry.basis.mask);
		}
		if (entry.basisTex) {
			for (const texture of [entry.basisTex.index, entry.basisTex.palette,
				entry.basisTex.coverage]) {
				if (texture) gl.deleteTexture(texture);
			}
		}
		gl.deleteBuffer(entry.farIbo);
		gl.deleteVertexArray(entry.vao);
		gl.deleteBuffer(entry.vbo);
		gl.deleteBuffer(entry.nbo);
		gl.deleteBuffer(entry.gbo);
		gl.deleteBuffer(entry.ibo);
		live.gpuBytes -= entry.bytes;
		live.maskCount -= entry.masks.size;
		live.blocks.delete(entry.key);
		live.releases = (live.releases || 0) + 1;
		if (live.pendingKeys) live.pendingKeys.delete(entry.key);
	}

	function uploadKtx(buffer, kante = 0) {
		const gl = state.gl;
		const dv = new DataView(buffer);
		const id = new Uint8Array(buffer, 0, 12);
		const want = [0xAB, 0x4B, 0x54, 0x58, 0x20, 0x31, 0x31, 0xBB, 0x0D, 0x0A, 0x1A, 0x0A];
		if (want.some((value, index) => id[index] !== value)) throw new Error('kein KTX');
		const type = dv.getUint32(16, true);
		const format = dv.getUint32(24, true);
		const internal = dv.getUint32(28, true);
		const width = dv.getUint32(36, true);
		const height = dv.getUint32(40, true);
		const levels = dv.getUint32(56, true);
		const keyBytes = dv.getUint32(60, true);
		let offset = 64 + keyBytes;
		// A capped upload stops at the first level that is no larger than the cap
		// and makes that the last level: the far and middle tiers do not need a
		// 1024^2 top mip, the near tier does.
		let used = levels;
		if (kante) {
			used = 0;
			while (used < levels && Math.max(1, width >> used) > kante) used += 1;
			used = Math.min(levels, used + 1);
		}
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
		for (let i = 0; i < levels; i += 1) {
			const size = dv.getUint32(offset, true);
			offset += 4;
			const data = new Uint8Array(buffer, offset, size);
			offset += size;
			if (i >= used) continue;
			const w = Math.max(1, width >> i);
			const h = Math.max(1, height >> i);
			if (type === 0) {
				if (!state.s3tc) throw new Error('S3TC fehlt');
				gl.compressedTexImage2D(gl.TEXTURE_2D, i, internal, w, h, 0, data);
			} else {
				gl.texImage2D(gl.TEXTURE_2D, i, internal, w, h, 0, format, gl.UNSIGNED_BYTE, data);
			}
		}
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, used - 1);
		const aniso = gl.getExtension('EXT_texture_filter_anisotropic');
		if (aniso) {
			gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT,
				Math.min(8, gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
		}
		return { tex: texture, bytes: buffer.byteLength };
	}

	function ensureLiveTexture(live, did) {
		const existing = live.textures.get(did);
		if (existing) return existing.promise ? existing.promise : Promise.resolve(existing);
		const record = { tex: null, promise: null };
		live.textures.set(did, record);
		const info = live.manifest.texturen[did];
		if (!info) {
			record.promise = Promise.resolve(null);
			return record.promise;
		}
		record.promise = liveFetch('liveboden/' + info.d).then((buffer) => {
			if (state.live !== live) return null;
			const texture = uploadKtx(buffer);
			record.tex = texture.tex;
			record.bytes = texture.bytes;
			live.textureBytes += texture.bytes;
			live.gpuBytes += texture.bytes;
			return record;
		}).catch((error) => {
			if (state.live === live) console.warn('Live-Textur', did, error.message || error);
			return null;
		});
		return record.promise;
	}

	async function loadLiveMask(live, did) {
		if (!did) return null;
		const info = live.manifest.masken[did];
		if (!info) return null;
		const buffer = await liveFetch('liveboden/' + info.d);
		if (state.live !== live) return null;
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, info.w, info.h, 0, gl.RED, gl.UNSIGNED_BYTE,
			new Uint8Array(buffer));
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		live.gpuBytes += buffer.byteLength;
		live.maskCount += 1;
		return { texture, bytes: buffer.byteLength };
	}

	async function inflateLive(buffer) {
		if (typeof DecompressionStream === 'undefined') throw new Error('kein DecompressionStream');
		const stream = new Blob([buffer]).stream().pipeThrough(new DecompressionStream('deflate'));
		return new Response(stream).arrayBuffer();
	}

	// One compressed file per block: heights, layer indices, base grid and the
	// masks, which are packed four to an RGBA texture. Layout: header (20 B),
	// mask table (8 B each), chunk table (6 B each), then the payloads.
	function parseLivePak(raw) {
		const dv = new DataView(raw);
		const head = new Uint8Array(raw, 0, 4);
		if (head[0] !== 0x4C || head[1] !== 0x50 || head[2] !== 0x4B || head[3] !== 0x31) {
			throw new Error('kein Blockpaket');
		}
		const indexCount = dv.getUint32(8, true);
		const basisBytes = dv.getUint32(12, true);
		const maskCount = dv.getUint16(16, true);
		const chunkCount = dv.getUint16(18, true);
		let at = 20;
		const masks = new Map();
		for (let i = 0; i < maskCount; i += 1) {
			const did = dv.getUint32(at, true).toString(16).toUpperCase().padStart(8, '0');
			masks.set(did, { chunk: dv.getUint8(at + 4), channel: dv.getUint8(at + 5) });
			at += 8;
		}
		const chunks = [];
		for (let i = 0; i < chunkCount; i += 1) {
			chunks.push({ w: dv.getUint16(at, true), h: dv.getUint16(at + 2, true), at: 0 });
			at += 6;
		}
		const heights = new Uint16Array(raw, at, 1089);
		at += 1089 * 2;
		const indices = indexCount ? new Uint16Array(raw, at, indexCount) : null;
		at += indexCount * 2;
		let basisData = null;
		if (basisBytes >= 19520) {
			// 32x32 base grid, 32x32 coverage, 32-entry palette, 128x128 indices.
			const basis = new Uint16Array(raw, at, 1024);
			const cells = new Uint8Array(raw, at + 2048, 1024);
			const palette = new Uint16Array(raw, at + 3072, 32);
			const far = new Uint8Array(raw, at + 3136, 128 * 128);
			const materials = new Set();
			for (let cell = 0; cell < 1024; cell += 1) {
				if (cells[cell] < 250) materials.add(basis[cell]);
			}
			for (const mid of palette) materials.add(mid);
			basisData = { basis, cells, palette, far, materials };
		} else if (basisBytes >= 5120) {
			const basis = new Uint16Array(raw, at, 1024);
			const cells = new Uint8Array(raw, at + 2048, 1024);
			const materials = new Set();
			for (let cell = 0; cell < 1024; cell += 1) {
				if (cells[cell] < 250) materials.add(basis[cell]);
			}
			basisData = { basis, cells, palette: null, far: null, materials };
		}
		at += basisBytes;
		for (const chunk of chunks) {
			chunk.at = at;
			at += chunk.w * chunk.h * 4;
		}
		// Version 13 appends the frill candidates: u32 count, then 20-byte
		// records (x, y in 0.1 client units; yaw; width, height in 0.01 client
		// units; the atlas UV rectangle in 1/65535; atlas layer; pad).
		let frills = null;
		const version = dv.getUint32(4, true);
		if (version >= 13 && at + 4 <= raw.byteLength) {
			const count = dv.getUint32(at, true);
			if (count && at + 4 + count * 20 <= raw.byteLength) {
				// Copy the records: the decompressed bundle is released after
				// parsing, the block keeps only its own 20-byte rows.
				frills = { count, data: raw.slice(at + 4, at + 4 + count * 20) };
			}
			at += 4 + count * 20;
		}
		return { heights, indices, basisData, masks, chunks, raw, frills };
	}

	async function decodeLiveBasis(buffer) {
		// zlib-packed per block: 1024 uint16 client base materials, 1024 bytes of
		// layer coverage per cell, 1024 uint16 far-tier materials (the topmost
		// layer of that cell, built from the masks).
		if (typeof DecompressionStream === 'undefined') return null;
		const stream = new Blob([buffer]).stream().pipeThrough(new DecompressionStream('deflate'));
		const raw = await new Response(stream).arrayBuffer();
		if (raw.byteLength < 5120) return null;
		const basis = new Uint16Array(raw, 0, 1024);
		const cells = new Uint8Array(raw, 2048, 1024);
		const far = new Uint16Array(raw, 3072, 1024);
		const materials = new Set();
		for (let cell = 0; cell < 1024; cell += 1) {
			if (cells[cell] < 250) materials.add(basis[cell]);
			materials.add(far[cell]);
		}
		return { basis, cells, far, materials };
	}

	async function ensureLiveFar(live) {
		// The far atlas exists for region 1 only; the distance is the painted
		// radar image in every other region, so the diagnostic raster stays off.
		if (live.regionData && live.regionData.region !== 1) return null;
		if (live.far) return live.far.ready ? live.far : live.far.promise;
		const record = { arrays: [], ready: false, bytes: 0, promise: null };
		live.far = record;
		const fern = live.manifest.fern;
		if (!fern || !state.s3tc) {
			record.promise = Promise.resolve(record);
			return record.promise;
		}
		record.promise = liveFetch('liveboden/' + fern.d).then((buffer) => {
			if (state.live !== live) return record;
			const gl = state.gl;
			// Group 0-2 are the client's compressed formats, group 3 the two
			// uncompressed surfaces as RGBA8.
			const formats = [0x83F0, 0x83F2, 0x83F3, gl.RGBA8];
			const compressed = [true, true, true, false];
			const bytes = new Uint8Array(buffer);
			let offset = 0;
			for (let group = 0; group < 4; group += 1) {
				const count = fern.schichten[group];
				if (!count) {
					record.arrays.push(null);
					continue;
				}
				const sizes = fern.groessen[group];
				const texture = gl.createTexture();
				gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
				gl.texStorage3D(gl.TEXTURE_2D_ARRAY, sizes.length, formats[group],
					fern.kante, fern.kante, count);
				for (let layer = 0; layer < count; layer += 1) {
					for (let level = 0; level < sizes.length; level += 1) {
						const size = sizes[level];
						const edge = Math.max(4, fern.kante >> level);
						if (compressed[group]) {
							gl.compressedTexSubImage3D(gl.TEXTURE_2D_ARRAY, level, 0, 0, layer,
								edge, edge, 1, formats[group], bytes.subarray(offset, offset + size));
						} else {
							gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, level, 0, 0, layer,
								edge, edge, 1, gl.RGBA, gl.UNSIGNED_BYTE, bytes.subarray(offset, offset + size));
						}
						offset += size;
					}
				}
				gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
				gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
				gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.REPEAT);
				gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.REPEAT);
				gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAX_LEVEL, sizes.length - 1);
				record.arrays.push(texture);
			}
			record.bytes = bytes.byteLength;
			record.ready = true;
			live.gpuBytes += bytes.byteLength;
			live.gpuFern += bytes.byteLength;
			return record;
		}).catch((error) => {
			if (state.live === live) console.warn('Live-Ferntexturen', error.message || error);
			return record;
		});
		return record.promise;
	}

	// material id -> (array layer * 4 + format group, UV scale, rotation). The
	// fragment shader reads this once per fragment from the base cell's material.
	function liveMaterialTable(live) {
		if (live.materialTable) return live.materialTable;
		const manifest = live.manifest;
		const materialien = live.materialien || manifest.materialien || {};
		const ids = Object.keys(materialien).map(Number);
		const size = Math.max(1024, Math.max(...ids) + 1);
		const rows = new Float32Array(size * 4);
		const fallback = materialien['2'] || materialien['0'];
		const pack = (material) => {
			const fern = material && manifest.fern?.texturen[String(material.diffuse).toUpperCase()];
			const scale = material && material.u > 0 ? 1 / (GAME_UNITS_PER_UNIT * material.u) : 1;
			const rot = material ? (material.rotation || 0) * Math.PI / 180 : 0;
			return [fern ? fern[0] * 4 + fern[1] : 0, scale,
				Math.cos(rot), Math.sin(rot)];
		};
		const empty = pack(fallback);
		for (let id = 0; id < size; id += 1) rows.set(empty, id * 4);
		for (const id of ids) rows.set(pack(materialien[String(id)]), id * 4);
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, size, 1, 0, gl.RGBA, gl.FLOAT, rows);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		live.materialTable = { texture, rows, size, bytes: rows.byteLength };
		live.gpuBytes += rows.byteLength;
		return live.materialTable;
	}

	async function loadLiveBlock(live, job) {
		const block = job.block;
		// A far block needs the height field and the base grid only: no layer
		// index buffer, no masks, no native texture. Its mesh is built from every
		// FAR_STEP-th lattice line, which is what the far tier draws anyway.
		let farOnly = job.distance > FERN_AB;
		let heights;
		let indices = null;
		let basisData = null;
		let frills = null;
		let pak = null;
		if (block.u) {
			// Version 12: one compressed file per block.
			pak = await liveFetch('liveboden/' + block.u);
			if (state.live !== live) return;
			live.bundleBytes += pak.byteLength;
			live.bundleCount += 1;
			live.bundleMax = Math.max(live.bundleMax, pak.byteLength);
			const bundle = parseLivePak(await inflateLive(pak));
			heights = bundle.heights;
			basisData = bundle.basisData;
			frills = bundle.frills;
			// A block whose ground is the base grid keeps the fine lattice even at
			// far distance: its underlay indices address the 33x33 vertices, and
			// without a layer row the block never grows into that lattice later.
			if (basisData) farOnly = false;
			indices = farOnly ? null
				: (bundle.indices || (basisData ? new Uint16Array(0) : null));
		} else {
			const [heightBuffer, indexBuffer, basisBuffer] = await Promise.all([
				liveFetch('liveboden/' + block.h),
				farOnly ? Promise.resolve(null) : liveFetch('liveboden/' + block.i),
				block.b ? liveFetch('liveboden/' + block.b) : Promise.resolve(null),
			]);
			if (state.live !== live) return;
			basisData = basisBuffer ? await decodeLiveBasis(basisBuffer) : null;
			heights = new Uint16Array(heightBuffer);
			indices = indexBuffer ? new Uint16Array(indexBuffer) : null;
		}
		if (state.live !== live) return;
		// The region may have changed while the bundle was in flight; a block of
		// the old region would be drawn with the new region's material table.
		if (live.regionData && job.region && job.region !== live.regionData.region
			&& !(state.liveExtraRegionen || []).includes(job.region)) return;
		const entry = live.newEntry || {};
		Object.assign(entry, {
			key: job.key, region: job.region || live.regionData?.region || 1, block,
			x: ORIGIN[0] + (block.x + 0.5) * BLOCK,
			z: ORIGIN[1] + (block.y + 0.5) * BLOCK,
			heights, pak, basisData, frills,
			// The block's own region table: regions name the same material id
			// differently (1.235 of 1.422 ids), so a block of an extra region
			// must not be looked up in the current region's table.
			materialien: job.materialien || live.materialien,
			// A record without a layer table has nothing to draw; the radar
			// stays underneath. The flag keeps updateLive from retrying it.
			noLayers: !liveLayerRows(block, job.materialien || live.materialien).length,
			basisTex: liveBasisTexture(basisData),
			layers: [], layersLoading: false, masks: new Map(),
			g: block.g || 0,
			minX: ORIGIN[0] + block.x * BLOCK, maxX: ORIGIN[0] + (block.x + 1) * BLOCK,
			minZ: ORIGIN[1] + block.y * BLOCK, maxZ: ORIGIN[1] + (block.y + 1) * BLOCK,
		});
		fillLiveGeometry(entry, indices);
		live.blocks.set(job.key, entry);
		live.gpuBytes += entry.bytes;
		live.gpuGeometrie += entry.bytes;
		if (!farOnly) await loadLiveLayers(live, entry, job.distance <= NEAR_AB);
	}

	// Vertices for one block at a lattice step: 1 = 33x33 (layer mesh),
	// FAR_STEP = 17x17 (far tier). Heights stay in memory, so a far block that
	// comes close is rebuilt without a new download.
	function fillLiveGeometry(entry, indices) {
		const gl = state.gl;
		const block = entry.block;
		const step = indices ? 1 : FAR_STEP;
		const side = 32 / step + 1;
		const position = new Float32Array(side * side * 3);
		// The fourth byte carries the painted footprint: constant over a block,
		// so one value per vertex spares the live pass a texture fetch.
		const normal = new Int8Array(side * side * 4);
		const grid = new Uint16Array(side * side * 2);
		const y = new Float32Array(side * side);
		const scaleY = vertical();
		const offset = state.meta.height.offset;
		const divisor = state.meta.height.divisor;
		for (let j = 0; j < side; j += 1) {
			for (let i = 0; i < side; i += 1) {
				const index = j * side + i;
				const raw = entry.heights[(i * step) * 33 + j * step];
				y[index] = (raw / divisor + offset) * scaleY;
				position[index * 3] = ORIGIN[0] + (block.x + i * step / 32) * BLOCK;
				position[index * 3 + 1] = y[index];
				position[index * 3 + 2] = ORIGIN[1] + (block.y + j * step / 32) * BLOCK;
				grid[index * 2] = Math.round(i * step / 32 * 65535);
				grid[index * 2 + 1] = Math.round(j * step / 32 * 65535);
			}
		}
		let minY = Infinity;
		let maxY = -Infinity;
		for (let j = 0; j < side; j += 1) {
			for (let i = 0; i < side; i += 1) {
				const index = j * side + i;
				const i0 = Math.max(0, i - 1);
				const i1 = Math.min(side - 1, i + 1);
				const j0 = Math.max(0, j - 1);
				const j1 = Math.min(side - 1, j + 1);
				const dydx = (y[j * side + i1] - y[j * side + i0]) / ((i1 - i0) * SAMPLE * step);
				const dydn = (y[j1 * side + i] - y[j0 * side + i]) / ((j1 - j0) * SAMPLE * step);
				const length = Math.hypot(-dydx, 1, dydn);
				normal[index * 4] = Math.round(127 * -dydx / length);
				normal[index * 4 + 1] = Math.round(127 / length);
				normal[index * 4 + 2] = Math.round(127 * dydn / length);
				normal[index * 4 + 3] = Math.round(127 * paintedAt(
					block.x + i * step / 32, block.y + j * step / 32));
				minY = Math.min(minY, y[index]);
				maxY = Math.max(maxY, y[index]);
			}
		}
		if (entry.vao) {
			gl.deleteVertexArray(entry.vao);
			for (const buffer of [entry.vbo, entry.nbo, entry.gbo, entry.ibo, entry.farIbo]) {
				if (buffer) gl.deleteBuffer(buffer);
			}
			if (state.live) {
				state.live.gpuBytes -= entry.bytes;
				state.live.gpuGeometrie -= entry.bytes;
			}
		}
		const vao = gl.createVertexArray();
		gl.bindVertexArray(vao);
		const vbo = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
		gl.bufferData(gl.ARRAY_BUFFER, position, gl.STATIC_DRAW);
		gl.enableVertexAttribArray(0);
		gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
		const nbo = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, nbo);
		gl.bufferData(gl.ARRAY_BUFFER, normal, gl.STATIC_DRAW);
		gl.enableVertexAttribArray(1);
		gl.vertexAttribPointer(1, 3, gl.BYTE, true, 4, 0);
		gl.enableVertexAttribArray(3);
		gl.vertexAttribPointer(3, 1, gl.BYTE, true, 4, 3);
		const gbo = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, gbo);
		gl.bufferData(gl.ARRAY_BUFFER, grid, gl.STATIC_DRAW);
		gl.enableVertexAttribArray(2);
		gl.vertexAttribPointer(2, 2, gl.UNSIGNED_SHORT, true, 0, 0);
		let ibo = null;
		if (indices) {
			ibo = gl.createBuffer();
			gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
			gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
		}
		const farIndices = liveFarIndices(side, step);
		const farIbo = gl.createBuffer();
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, farIbo);
		gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, farIndices, gl.STATIC_DRAW);
		gl.bindVertexArray(null);
		Object.assign(entry, {
			vao, vbo, nbo, gbo, ibo, farIbo, farCount: farIndices.length,
			indexCount: indices ? indices.length : 0,
			minY, maxY,
			bytes: position.byteLength + normal.byteLength + grid.byteLength
				+ (indices ? indices.byteLength : 0) + farIndices.byteLength,
		});
		if (state.live) {
			state.live.gpuBytes += entry.bytes;
			state.live.gpuGeometrie += entry.bytes;
		}
		return entry;
	}

	// The far tier's index buffer over the vertices that actually exist.
	function liveFarIndices(side, step) {
		const cells = 32 / step;
		const out = new Uint16Array(cells * cells * 6);
		let at = 0;
		for (let j = 0; j < cells; j += 1) {
			for (let i = 0; i < cells; i += 1) {
				const a = j * side + i;
				const b = a + 1;
				const c = a + side;
				out[at] = a; out[at + 1] = b; out[at + 2] = c + 1;
				out[at + 3] = a; out[at + 4] = c + 1; out[at + 5] = c;
				at += 6;
			}
		}
		return out;
	}

	// A block that was loaded at far distance and comes closer: fetch its layer
	// indices once and rebuild the mesh from the heights already in memory.
	async function growLiveEntry(live, entry) {
		if (entry.growing || entry.ibo) return;
		entry.growing = true;
		try {
			let indices;
			if (entry.pak) {
				const bundle = parseLivePak(await inflateLive(entry.pak));
				indices = bundle.indices;
			} else {
				indices = new Uint16Array(await liveFetch('liveboden/' + entry.block.i));
			}
			if (state.live !== live || live.blocks.get(entry.key) !== entry) return;
			fillLiveGeometry(entry, indices);
			await loadLiveLayers(live, entry);
		} catch (error) {
			if (state.live === live) console.warn('Live-Block wachsen', entry.key, error.message || error);
		} finally {
			entry.growing = false;
		}
	}

	// A block's layer stack: masks, native textures and the per-layer draw rows.
	// Only the layers the current tier draws are loaded — the middle tier needs
	// three masks per block, not eleven — and a block that comes closer reloads
	// the rest.
	function liveLayerRows(block, materials) {
		return block.l.filter((row) => row[4] && row[3] > 0 && materials[String(row[0])])
			.sort((a, b) => materials[String(a[0])].depth - materials[String(b[0])].depth);
	}

	function liveMiddleRows(rows, materials) {
		const byDepth = rows.slice(Math.max(0, rows.length - MITTEL_SCHICHTEN));
		const byArea = rows.slice().sort((a, b) => b[3] - a[3]).slice(0, MITTEL_SCHICHTEN)
			.sort((a, b) => materials[String(a[0])].depth - materials[String(b[0])].depth);
		return state.liveMidWahl === 'flaeche' ? byArea : byDepth;
	}

	// A packed mask chunk: up to four A8 masks in R, G, B, A.
	function uploadMaskChunk(chunk, raw) {
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, chunk.w, chunk.h, 0, gl.RGBA,
			gl.UNSIGNED_BYTE, new Uint8Array(raw, chunk.at, chunk.w * chunk.h * 4));
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		return texture;
	}

	// Chunk textures are shared by up to four masks; count each texture once.
	function bundleChunkBytes(masks) {
		const seen = new Set();
		let bytes = 0;
		for (const mask of masks.values()) {
			if (!mask || seen.has(mask.texture)) continue;
			seen.add(mask.texture);
			bytes += mask.bytes * 4;
		}
		return bytes;
	}

	async function loadLiveLayers(live, entry, alle = false) {
		if (entry.layersLoading) return;
		if (entry.region && live.regionData && entry.region !== live.regionData.region
			&& !(state.liveExtraRegionen || []).includes(entry.region)) return;
		entry.layersLoading = true;
		try {
			const materials = entry.materialien || live.materialien;
			const rows = liveLayerRows(entry.block, materials);
			entry.layerTotal = rows.length;
			if (!rows.length) entry.noLayers = true;
			const wanted = alle ? rows : liveMiddleRows(rows, materials);
			const textureIds = new Set();
			for (const row of wanted) textureIds.add(materials[String(row[0])].diffuse);
			// The base underlay draws its cells with the same texture table.
			if (entry.basisData) {
				for (const mid of entry.basisData.materials) {
					const material = materials[String(mid)];
					if (material) textureIds.add(material.diffuse);
				}
			}
			const textures = new Map();
			await Promise.all([...textureIds].map(async (did) => {
				textures.set(did, await ensureLiveTexture(live, did));
			}));
			if (state.live !== live) return;
			const masks = new Map();
			let bundle = null;
			if (entry.pak) {
				// The masks travel inside the block's own file, four to an RGBA
				// texture; the shader picks the channel of its layer. Only the
				// chunks of the layers this tier draws are uploaded.
				bundle = parseLivePak(await inflateLive(entry.pak));
				if (state.live !== live) return;
				const needed = new Set();
				for (const row of wanted) if (row[1]) needed.add(row[1]);
				const textures = new Map();
				for (const did of needed) {
					const info = bundle.masks.get(did);
					if (!info || textures.has(info.chunk)) continue;
					const chunk = bundle.chunks[info.chunk];
					textures.set(info.chunk, uploadMaskChunk(chunk, bundle.raw));
				}
				live.maskCount += textures.size;
				for (const did of needed) {
					const info = bundle.masks.get(did);
					if (!info) continue;
					const chunk = bundle.chunks[info.chunk];
					masks.set(did, { texture: textures.get(info.chunk), channel: info.channel,
						bytes: chunk.w * chunk.h * 4 / 4 });
				}
			} else {
				const maskIds = new Set();
				for (const row of wanted) if (row[1]) maskIds.add(row[1]);
				await Promise.all([...maskIds].map(async (did) => {
					masks.set(did, await loadLiveMask(live, did));
				}));
			}
			if (state.live !== live || live.blocks.get(entry.key) !== entry) {
				// The block left while its masks were in flight: drop what arrived.
				for (const mask of masks.values()) if (mask) state.gl.deleteTexture(mask.texture);
				return;
			}
			// Replace what an earlier, narrower set uploaded.
			for (const texture of new Set(entry.masks.values())) state.gl.deleteTexture(texture);
			live.gpuBytes -= entry.maskBytes || 0;
			live.gpuMasken -= entry.maskBytes || 0;
			const maskBytes = entry.pak
				? bundleChunkBytes(masks)
				: [...masks.values()].reduce((sum, m) => sum + (m?.bytes || 0), 0);
			entry.layers = wanted.map((row) => {
				const material = materials[String(row[0])];
				const texture = textures.get(material.diffuse);
				const mask = row[1] ? masks.get(row[1]) : null;
				const normal = material.normal ? textures.get(material.normal) : null;
				return {
					m: row[0], s: row[2], c: row[3], tex: texture?.tex || null,
					normal: normal?.tex || null,
					mask: mask?.texture || null,
					kanal: mask && mask.channel !== undefined ? MASK_KANAL[mask.channel] : MASK_KANAL[0],
					u: material.u, v: material.v,
					// The client shader divides the world by c_TriplanarTextureScale
					// (world units per repeat). The material u is repeats per client
					// unit, so the repeat is 1/u client units. The shader frame here is
					// 1/200 client units per unit (see liveTransform), so the scale is
					// 1/(200 u). Using 1/u (the PoC's value) tiles 200x too coarsely.
					scale: material.u > 0 ? 1 / (GAME_UNITS_PER_UNIT * material.u) : 1,
					rot: (material.rotation || 0) * Math.PI / 180, axis: material.axis,
				};
			});
			entry.masks = new Map([...masks].filter(([, value]) => value)
				.map(([key, value]) => [key, value.texture]));
			// A block that grows from the middle into the near tier reloads its
			// stack: release what the earlier, narrower set uploaded.
			const altMasken = entry.maskBytes || 0;
			entry.maskBytes = maskBytes;
			entry.layersAlle = alle;
			// The underlay follows the stack this tier really draws. The bundle's
			// own coverage describes every row; the middle tier leaves rows out,
			// so a cell the whole stack covers can still be a hole there. Without
			// that correction the radar shows through in block-sized patches.
			const coversAll = alle || wanted.length >= rows.length;
			const coverage = entry.basisData
				? (coversAll || !bundle ? entry.basisData.cells : drawnCoverage(bundle, wanted))
				: null;
			if (entry.basis) {
				// The previous underlay is replaced (and its bytes were counted
				// in entry.bytes above); drop buffers and counters first.
				state.gl.deleteBuffer(entry.basis.ibo);
				state.gl.deleteTexture(entry.basis.mask);
				entry.bytes -= entry.basis.bytes;
				live.gpuBytes -= entry.basis.bytes;
				live.gpuBasis -= entry.basis.bytes;
				live.basisCells -= entry.basis.cells;
			}
			if (altMasken) {
				entry.bytes -= altMasken;
				live.gpuBytes -= altMasken;
				live.gpuMasken -= altMasken;
			}
			entry.basis = buildLiveBasis(entry.basisData, materials, textures, state.gl, coverage);
			entry.bytes += maskBytes + (entry.basis?.bytes || 0);
			live.gpuBytes += maskBytes + (entry.basis?.bytes || 0);
			live.gpuMasken += maskBytes;
			live.gpuBasis += entry.basis?.bytes || 0;
			if (entry.basis) live.basisCells += entry.basis.cells;
		} finally {
			entry.layersLoading = false;
		}
	}

	// The far tier's index buffer over the vertices that actually exist.
	// The base grid as an integer texture for the far tier: the fragment reads
	// the client material of its cell and picks that material's atlas layer.
	function liveBasisTexture(data) {
		if (!data) return null;
		const gl = state.gl;
		const coverage = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, coverage);
		gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 32, 32, 0, gl.RED, gl.UNSIGNED_BYTE, data.cells);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		let indexTex = null;
		let paletteTex = null;
		if (data.far && data.palette && state.liveFarMode === 'raster') {
			indexTex = gl.createTexture();
			gl.bindTexture(gl.TEXTURE_2D, indexTex);
			gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
			gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 128, 128, 0, gl.RED, gl.UNSIGNED_BYTE, data.far);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
			const rows = new Float32Array(32 * 4);
			const table = liveMaterialTable(state.live);
			for (let i = 0; i < 32; i += 1) {
				const code = data.palette[i];
				for (let k = 0; k < 4; k += 1) {
					rows[i * 4 + k] = table.rows[code * 4 + k];
				}
			}
			paletteTex = gl.createTexture();
			gl.bindTexture(gl.TEXTURE_2D, paletteTex);
			gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 32, 1, 0, gl.RGBA, gl.FLOAT, rows);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		}
		return { index: indexTex, palette: paletteTex, coverage };
	}

	// The alpha the rows a tier draws reach on the 32x32 base grid: triangle
	// footprint times the layer's A8 mask, sampled at the cell centre. The
	// shader reads the mask at vMaskUv = the vertex grid (uMaskFlip 0), so a
	// base cell (i, j) samples the mask at ((i + .5)/32, (j + .5)/32) and the
	// client's triangle indices name the lattice directly (x = v % 33).
	function drawnCoverage(bundle, rows) {
		const coverage = new Uint8Array(1024);
		const indices = bundle?.indices;
		if (!indices) return coverage;
		// bundle.raw is the inflated ArrayBuffer; the mask chunks index it by byte.
		const raw = new Uint8Array(bundle.raw);
		for (const row of rows) {
			const faces = row[4] | 0;
			if (!faces) continue;
			const info = row[1] ? bundle.masks.get(row[1]) : null;
			const chunk = info ? bundle.chunks[info.chunk] : null;
			const alpha = new Uint8Array(1024).fill(255);
			if (chunk) {
				const w = chunk.w;
				const h = chunk.h;
				const kanal = info.channel || 0;
				for (let j = 0; j < 32; j += 1) {
					const ty = Math.min(h - 1, Math.floor((j + 0.5) * h / 32));
					for (let i = 0; i < 32; i += 1) {
						const tx = Math.min(w - 1, Math.floor((i + 0.5) * w / 32));
						alpha[j * 32 + i] = raw[chunk.at + (ty * w + tx) * 4 + kanal];
					}
				}
			}
			const start = row[2] | 0;
			for (let t = 0; t < faces; t += 1) {
				const a = indices[start + t * 3];
				const b = indices[start + t * 3 + 1];
				const c = indices[start + t * 3 + 2];
				const ax = a % 33, ay = (a / 33) | 0;
				const bx = b % 33, by = (b / 33) | 0;
				const cx = c % 33, cy = (c / 33) | 0;
				const d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy);
				if (Math.abs(d) < 1e-6) continue;
				const x0 = Math.max(0, Math.min(ax, bx, cx));
				const x1 = Math.min(31, Math.max(ax, bx, cx));
				const y0 = Math.max(0, Math.min(ay, by, cy));
				const y1 = Math.min(31, Math.max(ay, by, cy));
				for (let y = y0; y <= y1; y += 1) {
					for (let x = x0; x <= x1; x += 1) {
						const px = x + 0.5;
						const py = y + 0.5;
						const w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / d;
						const w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / d;
						const w2 = 1 - w0 - w1;
						if (w0 < -0.02 || w1 < -0.02 || w2 < -0.02) continue;
						const cell = y * 32 + x;
						if (alpha[cell] > coverage[cell]) coverage[cell] = alpha[cell];
					}
				}
			}
		}
		return coverage;
	}

	// The client's base material grid as a flat underlay. Its cells use the same
	// lattice vertices and the same a-d diagonal as the layer triangles, so a
	// block edge cannot show a seam against its neighbour. It is drawn only
	// where the layer stack leaves room: its alpha is the missing layer coverage
	// (1 - alpha), so a fully covered cell contributes nothing and a hole is
	// filled with the client's own base material instead of the radar image.
	function buildLiveBasis(data, materials, textures, gl, coverage) {
		if (!data) return null;
		const { basis } = data;
		// `coverage` is the alpha of the rows this tier draws; without it the
		// bundle's own grid (every row) is the fallback for older packages.
		const cells = coverage || data.cells;
		const groups = new Map();
		let drawn = 0;
		for (let j = 0; j < 32; j += 1) {
			for (let i = 0; i < 32; i += 1) {
				const cell = j * 32 + i;
				if (cells[cell] >= 250) continue;
				const mid = basis[cell];
				const material = materials[String(mid)];
				const texture = material && textures.get(material.diffuse);
				if (!texture?.tex) continue;
				let list = groups.get(mid);
				if (!list) groups.set(mid, list = []);
				const a = j * 33 + i;
				const c = (j + 1) * 33 + i;
				// Same diagonal as the client's layer triangles: (a,b,d)/(a,d,c).
				list.push(a, a + 1, c + 1, a, c + 1, c);
				drawn += 1;
			}
		}
		if (!drawn) return null;
		const order = [...groups.keys()].sort(
			(a, b) => materials[String(a)].depth - materials[String(b)].depth);
		let count = 0;
		for (const mid of order) count += groups.get(mid).length;
		const index = new Uint16Array(count);
		const rows = [];
		let offset = 0;
		for (const mid of order) {
			const list = groups.get(mid);
			index.set(list, offset);
			const material = materials[String(mid)];
			rows.push({
				m: mid, s: offset, c: list.length,
				tex: textures.get(material.diffuse).tex,
				normal: material.normal ? (textures.get(material.normal)?.tex || null) : null,
				scale: material.u > 0 ? 1 / (GAME_UNITS_PER_UNIT * material.u) : 1,
				rot: (material.rotation || 0) * Math.PI / 180, axis: material.axis,
			});
			offset += list.length;
		}
		const ibo = gl.createBuffer();
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
		gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW);
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, null);
		// Alpha = 1 - layer coverage, one texel per base cell.
		const alpha = new Uint8Array(1024);
		for (let cell = 0; cell < 1024; cell += 1) alpha[cell] = 255 - cells[cell];
		const mask = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, mask);
		gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 32, 32, 0, gl.RED, gl.UNSIGNED_BYTE, alpha);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		return {
			ibo, mask, rows, cells: drawn,
			bytes: index.byteLength + 1024,
		};
	}

	function planLive() {
		const live = state.live;
		if (!live?.manifest) return;
		if (!live.regionData) {
			// The region's index arrives asynchronously; ask once and keep the
			// dirty flag so the next frame plans as soon as it is there.
			if (!live.regionLoad) ensureLiveRegion(live, state.region).catch(() => {});
			return;
		}
		if (!live.planDirty && Math.hypot(cam.x - live.planX, cam.z - live.planZ) < 0.2) return;
		live.planDirty = false;
		live.planX = cam.x;
		live.planZ = cam.z;
		const wanted = [];
		const radius = liveRadius();
		// The current region plus any diagnostic extras (a region boundary).
		const datasets = [live.regionData];
		for (const extra of state.liveExtraRegionen || []) {
			const data = live.extraDaten?.get(extra);
			if (data) datasets.push(data);
		}
		for (const data of datasets) {
			for (const [name, block] of Object.entries(data.bloecke)) {
				const key = data.region + '/' + name;
				if (live.failed.has(key)) continue;
				const x = ORIGIN[0] + (block.x + 0.5) * BLOCK;
				const z = ORIGIN[1] + (block.y + 0.5) * BLOCK;
				const distance = Math.hypot(x - cam.x, z - cam.z);
				const entry = live.blocks.get(key);
				if (entry && distance > radius + 1.6) releaseLiveBlock(entry);
				if (distance <= radius && !live.blocks.has(key) && !live.pendingKeys.has(key)) {
					wanted.push({ key, block, distance, region: data.region,
						materialien: data.materialien });
				}
			}
		}
		wanted.sort((a, b) => a.distance - b.distance);
		live.wanted = wanted;
		live.cursor = 0;
	}

	function requestLive() {
		const live = state.live;
		while (live.pending < LIVE_BLOCK_PARALLEL && live.cursor < live.wanted.length) {
			const job = live.wanted[live.cursor];
			live.cursor += 1;
			if (live.blocks.has(job.key) || live.pendingKeys.has(job.key) || live.failed.has(job.key)) continue;
			if (live.gpuBytes > LIVE_GPU_LIMIT) {
				// Release the farthest blocks first; the radar stays underneath.
				const far = [...live.blocks.values()].sort((a, b) => b.z - a.z)[0];
				if (far) releaseLiveBlock(far);
				else break;
			}
			live.pending += 1;
			live.pendingKeys.add(job.key);
			loadLiveBlock(live, job).catch((error) => {
				if (!live.controller.signal.aborted) {
					console.warn('Live-Block', job.key, error.message || error);
					live.failed.add(job.key);
				}
			}).finally(() => {
				live.pending -= 1;
				live.pendingKeys.delete(job.key);
			});
		}
	}

	function updateLive() {
		if (!state.liveOn) return;
		if (!state.live) startLive();
		const live = state.live;
		if (!live?.manifest) return;
		planLive();
		requestLive();
		// A block loaded at far distance gets its layer stack once it comes close
		// enough; a middle block that becomes a near block reloads the layers the
		// middle tier left out. The far pass draws every block until then.
		let loading = 0;
		for (const entry of live.blocks.values()) {
			if (entry.noLayers || entry.layersLoading || entry.growing || entry.dist === undefined) continue;
			const near = entry.dist <= NEAR_AB;
			let alle = false;
			if (!entry.layers.length) {
				if (entry.dist > FERN_AB) continue;
				alle = near;
			} else if (near && !entry.layersAlle && entry.layers.length < (entry.layerTotal || 0)) {
				alle = true;
			} else {
				continue;
			}
			if (loading >= 2) break;
			loading += 1;
			const job = entry.ibo ? loadLiveLayers(live, entry, alle) : growLiveEntry(live, entry);
			job.catch((error) => {
				if (!live.controller.signal.aborted) {
					console.warn('Live-Schichten', entry.key, error.message || error);
				}
			});
		}
	}

	// The live shader works in a world frame where 1 unit = 200 game units on
	// every axis (the horizontal atlas unit). The display height uses a separate
	// vertical scale, so Y is converted here; x and z stay. z is negated so the
	// client's north-positive world matches the atlas (north = -z).
	function liveTransform() {
		const live = state.live;
		if (!live) return null;
		if (!live.frame) {
			const v = vertical();
			const sy = 320 / (65535 * v);
			live.frame = { sy, ty: 2880 / 65535, sz: -1 };
		}
		return live.frame;
	}

	function liveWorld(p) {
		const f = liveTransform();
		return [p[0], f.sy * p[1] + f.ty, f.sz * p[2]];
	}

	function liveRotation(radians) {
		const c = Math.cos(radians);
		const s = Math.sin(radians);
		return [c, s, -s, c];
	}

	function liveSetupConstants(live) {
		if (live.constants) return;
		const f = liveTransform();
		const fogColor = SKY.nebelFarbe.slice();
		const ambient = AMBIENT.slice();
		const dir = normalize(LIGHT_DIR);
		const lightW = normalize([dir[0], f.sy * dir[1], f.sz * dir[2]]);
		live.constants = {
			fogColor,
			ambient,
			// Profile 0x1A000000 names 300 / 2500 game units (1.5 / 12.5 display).
			// Measured on the atlas: at distance 8 that fogs 52-84 % of the ground
			// to the blue-grey (97,118,138) and washes the map out. The parent
			// calibration also marks the fog as open (sight line too short), so the
			// atlas's own display range is used; only the profile colour is kept.
			fogNear: FOG_NEAR,
			fogRange: FOG_FAR - FOG_NEAR,
			sunColor: SUN.slice(),
			// The VS reads dot(N, -c15), so c15 is the direction away from the sun.
			lightW: [-lightW[0], -lightW[1], -lightW[2]],
			edge: 0.80,
			opacity: 0,
		};
	}

	function fillLiveVS(live, mvp, eyeW) {
		const gl = state.gl;
		const f = state.liveVsData;
		const i = state.liveVsInt;
		const c = live.constants;
		const fr = live.frame;
		// Model-to-clip rows (display -> clip).
		for (let r = 0; r < 4; r += 1) {
			f[r * 4] = mvp[r];
			f[r * 4 + 1] = mvp[4 + r];
			f[r * 4 + 2] = mvp[8 + r];
			f[r * 4 + 3] = mvp[12 + r];
		}
		// Model-to-world: display -> game/200 (Y scaled, z negated).
		f[16] = 1; f[17] = 0; f[18] = 0; f[19] = 0;
		f[20] = 0; f[21] = fr.sy; f[22] = 0; f[23] = fr.ty;
		f[24] = 0; f[25] = 0; f[26] = fr.sz; f[27] = 0;
		// Normal transform (inverse transpose); the VS normalizes.
		f[28] = 1; f[29] = 0; f[30] = 0; f[31] = 0;
		f[32] = 0; f[33] = 1 / fr.sy; f[34] = 0; f[35] = 0;
		f[36] = 0; f[37] = 0; f[38] = 1 / fr.sz; f[39] = 0;
		f[40] = eyeW[0]; f[41] = eyeW[1]; f[42] = eyeW[2]; f[43] = 1;
		f[44] = c.fogNear; f[45] = 0; f[46] = 0; f[47] = 0;
		f[48] = c.fogRange; f[49] = 0; f[50] = 0; f[51] = 0;
		f[52] = 0; f[53] = 0; f[54] = 0; f[55] = 1;
		f[56] = c.sunColor[0]; f[57] = c.sunColor[1]; f[58] = c.sunColor[2]; f[59] = 0;
		f[60] = c.lightW[0]; f[61] = c.lightW[1]; f[62] = c.lightW[2]; f[63] = 0;
		for (let k = 64; k < 128; k += 1) f[k] = 0;
		i[0] = 0; i[1] = 0; i[2] = 1; i[3] = 0;
		i[4] = 1; i[5] = 0; i[6] = 0; i[7] = 0;
		gl.bindBuffer(gl.UNIFORM_BUFFER, state.liveVsUbo);
		gl.bufferSubData(gl.UNIFORM_BUFFER, 0, state.liveVsBuffer);
	}

	function fillLivePS(live, layer, fade = 1) {
		const gl = state.gl;
		const f = state.livePsData;
		const c = live.constants;
		f[0] = layer.scale; f[1] = 0; f[2] = 0; f[3] = 0;
		f[4] = c.edge; f[5] = 0; f[6] = 0; f[7] = 0;
		f[8] = c.opacity; f[9] = 0; f[10] = 0; f[11] = 0;
		f[12] = c.fogColor[0]; f[13] = c.fogColor[1]; f[14] = c.fogColor[2]; f[15] = 0;
		// ps_c4.xy stays the UV origin (0); ps_c4.w is the tier fade and carries
		// no client meaning.
		f[16] = 0; f[17] = 0; f[18] = 0; f[19] = fade;
		f[20] = c.ambient[0]; f[21] = c.ambient[1]; f[22] = c.ambient[2]; f[23] = 0;
		f[24] = 0; f[25] = 0; f[26] = 0; f[27] = 0;
		gl.bindBuffer(gl.UNIFORM_BUFFER, state.livePsUbo);
		gl.bufferSubData(gl.UNIFORM_BUFFER, 0, f);
	}

	function renderLive(planes, mvp, eyePos) {
		const live = state.live;
		if (!state.liveOn || !live?.manifest || !live.blocks.size || !state.liveProgram) return;
		const gl = state.gl;
		const loc = state.liveLoc;
		liveSetupConstants(live);
		const eyeW = liveWorld(eyePos);
		fillLiveVS(live, mvp, eyeW);

		const radius = liveRadius();
		const blocks = [];
		live.nearBlocks = 0;
		live.midBlocks = 0;
		live.farBlocks = 0;
		for (const entry of live.blocks.values()) {
			const d = Math.hypot(entry.x - cam.x, entry.z - cam.z);
			entry.dist = d;
			if (d > radius + 2) continue;
			if (!inFrustum(planes, entry.minX, entry.minY, entry.minZ,
				entry.maxX, entry.maxY, entry.maxZ)) continue;
			entry.fade = 1 - smoothstep(FERN_AB - FERN_BLENDE, FERN_AB, d);
			// A block whose record has no triangle still carries the client's own
			// base grid (2.412 of 52.974); the underlay is then its whole ground.
			// It draws on the fine lattice only, whose buffer exists with its index.
			entry.drawLayers = !state.liveNoLayers && entry.fade > 0.004
				&& (entry.layers.length > 0 || Boolean(entry.basis && entry.ibo));
			// Where the material grid is drawn: 'raster' draws it under every block
			// (the ground is the grid), 'radar' only where layers are on top and
			// lets it fade out with them, so the far ground is the painted radar
			// image, which is continuous across block borders.
			if (state.liveFarMode === 'radar') {
				// The far ground is the painted radar image, which is continuous
				// across block borders; the base grid would put its hard material
				// edges on it. Only blocks with layers draw here.
				entry.drawFar = false;
				entry.farAlpha = 1;
			} else {
				entry.drawFar = true;
				entry.farAlpha = 1;
			}
			entry.near = d < NEAR_AB;
			if (entry.near) live.nearBlocks += 1;
			else if (entry.drawLayers) live.midBlocks += 1;
			else live.farBlocks += 1;
			blocks.push(entry);
		}
		if (!blocks.length) return;

		// The live layers are coplanar with the radar terrain. The radar mesh is
		// coarser, so a small polygon offset pulls the live ground in front of it
		// (the old live path did the same). This needs no second geometry pass.
		blocks.sort((a, b) => b.dist - a.dist);
		gl.enable(gl.DEPTH_TEST);
		gl.depthFunc(gl.LEQUAL);
		gl.enable(gl.POLYGON_OFFSET_FILL);
		gl.polygonOffset(LIVE_DEPTH_OFFSET, LIVE_DEPTH_OFFSET);
		gl.enable(gl.BLEND);
		gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
		gl.depthMask(false);
		live.draws = 0;
		live.layers = 0;
		live.basisDraws = 0;
		live.farDraws = 0;
		live.farTriangles = 0;

		// Far tier first: heightfield + base material grid, one draw per block,
		// opaque, so it can go under the layer passes of the nearer blocks.
		renderLiveFar(live, blocks);

		gl.useProgram(state.liveProgram);
		bindRadarBoundary(loc);
		gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, state.liveVsUbo);
		gl.bindBufferBase(gl.UNIFORM_BUFFER, 1, state.livePsUbo);
		gl.uniform1i(loc.s0, 0);
		gl.uniform1i(loc.s1, 1);
		gl.uniform1i(loc.s2, 2);
		gl.uniform1i(loc.s3, 3);
		gl.uniform1i(loc.mask, 4);
		gl.uniform1i(loc.shadowNear, 6);
		gl.uniform1i(loc.shadowFar, 7);
		gl.uniform1f(loc.maskFlip, 0);
		gl.uniformMatrix2fv(loc.orot, false, liveRotation(0));
		gl.uniform2f(loc.center, cam.x, cam.z);
		gl.uniform1f(loc.radius, radius);
		gl.uniform1i(loc.debug, state.liveDebug ? 1 : 0);
		const s = state.shadow;
		const active = s.on && s.ready && s.maps.length > 0 && state.objekte.layerMask !== 0;
		const near = s.maps[0];
		const far = s.count > 1 ? (s.maps[1] || s.maps[0]) : s.maps[0];
		gl.activeTexture(gl.TEXTURE6);
		gl.bindTexture(gl.TEXTURE_2D, active ? near.texture : null);
		gl.activeTexture(gl.TEXTURE7);
		gl.bindTexture(gl.TEXTURE_2D, active ? far.texture : null);
		const nearSpec = s.count > 1 ? s.cascades[0] : s.cascades[s.active];
		const farSpec = s.count > 1 ? s.cascades[1] : nearSpec;
		gl.uniformMatrix4fv(loc.shadowNearMat, false, s.matrices[0]);
		gl.uniformMatrix4fv(loc.shadowFarMat, false, s.count > 1 ? s.matrices[1] : s.matrices[0]);
		gl.uniform4f(loc.shadowParams, nearSpec.extent, farSpec.extent,
			nearSpec.extent / s.size, farSpec.extent / s.size);
		gl.uniform3fv(loc.shadowCenter, s.centers[0] || [0, 0, 0]);
		gl.uniform1f(loc.shadowOn, active ? 1 : 0);
		gl.uniform1f(loc.shadowSingle, s.count > 1 ? 0 : 1);

		for (const entry of blocks) {
			if (!entry.drawLayers) continue;
			if (state.tierDebug) gl.uniform3f(loc.tint, entry.near ? 1 : 0.4, entry.near ? 0.4 : 1, 0.4);
			gl.bindVertexArray(entry.vao);
			if (entry.basis && !state.liveNoBasis) {
				// The base grid goes under the layers of its own block. Its mask is
				// the missing layer coverage, so a covered cell stays empty.
				gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, entry.basis.ibo);
				gl.activeTexture(gl.TEXTURE4);
				gl.bindTexture(gl.TEXTURE_2D,
					state.liveBasisOpaque ? state.liveWhite : entry.basis.mask);
				gl.uniform4fv(loc.maskKanal, MASK_KANAL[0]);
				gl.activeTexture(gl.TEXTURE3);
				gl.bindTexture(gl.TEXTURE_2D, state.liveFlatNormal);
				for (const row of entry.basis.rows) {
					fillLivePS(live, row, entry.fade);
					gl.activeTexture(gl.TEXTURE0);
					gl.bindTexture(gl.TEXTURE_2D, row.tex);
					gl.activeTexture(gl.TEXTURE1);
					gl.bindTexture(gl.TEXTURE_2D, row.tex);
					gl.activeTexture(gl.TEXTURE2);
					gl.bindTexture(gl.TEXTURE_2D, row.normal || state.liveFlatNormal);
					gl.uniform2f(loc.layerFade, FERN_AB - FERN_BLENDE, FERN_AB);
					gl.uniformMatrix2fv(loc.rot, false, liveRotation(row.rot));
					gl.drawElements(gl.TRIANGLES, row.c, gl.UNSIGNED_SHORT, row.s * 2);
					live.basisDraws += 1;
				}
			}
			gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, entry.ibo);
			// Middle distance keeps only the highest layers of the stack; the base
			// grid of the far pass stands underneath them while they fade out.
			// Only the layers the block loaded for its tier are drawn.
			const layers = entry.layers;
			for (let i = 0; i < layers.length; i += 1) {
				const layer = layers[i];
				if (!layer.tex) continue;
				if (state.liveFilterM != null && layer.m !== state.liveFilterM) continue;
				// The highest three layers reach to the far boundary, the ones below
				// them belong to the near view and fade out there.
				const rank = layers.length - 1 - i;
				const fade = rank < MITTEL_SCHICHTEN
					? [FERN_AB - FERN_BLENDE, FERN_AB]
					: [NEAR_AB, FERN_AB];
				fillLivePS(live, layer, 1);
				gl.activeTexture(gl.TEXTURE0);
				gl.bindTexture(gl.TEXTURE_2D, layer.tex);
				gl.activeTexture(gl.TEXTURE1);
				gl.bindTexture(gl.TEXTURE_2D, layer.tex);
				gl.activeTexture(gl.TEXTURE2);
				gl.bindTexture(gl.TEXTURE_2D, layer.normal || state.liveFlatNormal);
				gl.activeTexture(gl.TEXTURE3);
				gl.bindTexture(gl.TEXTURE_2D, state.liveFlatNormal);
				gl.activeTexture(gl.TEXTURE4);
				gl.bindTexture(gl.TEXTURE_2D, layer.mask || state.liveWhite);
				gl.uniform4fv(loc.maskKanal, layer.kanal || MASK_KANAL[0]);
				gl.uniform2f(loc.layerFade, fade[0], fade[1]);
				gl.uniformMatrix2fv(loc.rot, false, liveRotation(layer.rot));
				gl.drawElements(gl.TRIANGLES, layer.c, gl.UNSIGNED_SHORT, layer.s * 2);
				live.draws += 1;
				live.layers += layer.c / 3;
			}
		}
		gl.bindVertexArray(null);
		gl.disable(gl.BLEND);
		gl.disable(gl.POLYGON_OFFSET_FILL);
		gl.depthMask(true);
		gl.depthFunc(gl.LESS);
		if (!live.firstFrameMs) live.firstFrameMs = performance.now() - live.startedAt;
	}

	function renderLiveFar(live, blocks) {
		const gl = state.gl;
		const loc = state.liveFarLoc;
		if (!state.liveFarProgram || !loc) return;
		if (live.regionData && live.regionData.region !== 1) return;
		const far = live.far;
		if (!far || !far.ready) return;
		const table = liveMaterialTable(live);
		gl.useProgram(state.liveFarProgram);
		gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, state.liveVsUbo);
		gl.uniform1i(loc.index, 0);
		gl.uniform1i(loc.palette, 7);
		gl.uniform1i(loc.material, 1);
		gl.uniform1i(loc.map0, 2);
		gl.uniform1i(loc.map1, 3);
		gl.uniform1i(loc.map2, 4);
		gl.uniform1i(loc.map3, 5);
		gl.uniform1i(loc.coverage, 6);
		const c = live.constants;
		gl.uniform3fv(loc.ambient, c.ambient);
		gl.uniform3fv(loc.sun, c.sunColor);
		gl.uniform3fv(loc.hemi, SKY.hemisphaereDifferenz);
		gl.uniform3fv(loc.light, c.lightW);
		gl.uniform3fv(loc.fogColor, c.fogColor);
		gl.uniform2f(loc.center, cam.x, cam.z);
		gl.uniform1f(loc.radius, liveRadius());
		gl.uniform1i(loc.debug, state.liveFarDebug | 0);
		gl.uniform1f(loc.coverWeight, state.liveFarCoverage);
		gl.activeTexture(gl.TEXTURE1);
		gl.bindTexture(gl.TEXTURE_2D, table.texture);
		for (let group = 0; group < 4; group += 1) {
			gl.activeTexture(gl.TEXTURE2 + group);
			gl.bindTexture(gl.TEXTURE_2D_ARRAY, far.arrays[group] || null);
		}
		for (const entry of blocks) {
			if (!entry.drawFar || !entry.basisTex) continue;
			gl.uniform1f(loc.alpha, entry.farAlpha ?? 1);
			if (state.tierDebug) gl.uniform3f(loc.tint, entry.near ? 1 : 0.3, entry.drawLayers ? (entry.near ? 0.3 : 1) : 0.3, entry.drawLayers ? 0.3 : 1);
			gl.bindVertexArray(entry.vao);
			gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, entry.farIbo);
			gl.activeTexture(gl.TEXTURE0);
			gl.bindTexture(gl.TEXTURE_2D, entry.basisTex.index);
			gl.activeTexture(gl.TEXTURE7);
			gl.bindTexture(gl.TEXTURE_2D, entry.basisTex.palette);
			gl.activeTexture(gl.TEXTURE6);
			gl.bindTexture(gl.TEXTURE_2D, entry.basisTex.coverage);
			gl.drawElements(gl.TRIANGLES, entry.farCount, gl.UNSIGNED_SHORT, 0);
			live.farDraws += 1;
			live.farTriangles += entry.farCount / 3;
		}
	}

	function liveRadius() {
		return clamp(3.5 + cam.dist * 0.75, LIVE_RADIUS_MIN, LIVE_RADIUS_MAX);
	}

	// Only the live indicator is left in the bar; the bake and radar buttons
	// are gone. The null check keeps a restored button working in a rollback.
	function syncGroundButtons() {
		const mode = state.groundMode;
		for (const [id, value] of [['liveboden', 'live'], ['boden', 'bake'], ['radar', 'radar']]) {
			const button = $(id);
			if (button) button.setAttribute('aria-pressed', String(mode === value));
		}
	}

	// Every call lands on live (NUR_LIVE_BODEN): a stored preference, the old
	// buttons and the old fallback for a region without a live package all
	// used to switch here. The bake and radar branch stays for a rollback.
	function setGroundMode(mode, persist = true) {
		if (NUR_LIVE_BODEN) mode = 'live';
		else if (mode === 'live' && !liveRegionKnown(state.region)) mode = 'radar';
		if (mode !== 'live') {
			if (state.liveOn || state.live) clearLive();
			state.liveOn = false;
			state.groundOn = mode === 'bake';
			if (mode !== 'bake') clearGround();
		} else {
			state.groundOn = false;
			clearGround();
			if (!state.liveOn) {
				state.liveOn = true;
				startLive();
			}
		}
		state.groundMode = mode;
		syncGroundButtons();
		if (persist) {
			try { localStorage.setItem('mql.welt.bodenmodus', mode); } catch (_) {}
		}
	}

	function setLive(on, persist = true) {
		// Diagnostic reset of the probes: setLive(false) drops the streamed
		// blocks without leaving the live view, setLive(true) starts it again.
		if (NUR_LIVE_BODEN && !on) {
			if (state.liveOn || state.live) clearLive();
			state.liveOn = false;
			state.groundMode = 'live';
			syncGroundButtons();
			return;
		}
		setGroundMode(on ? 'live' : 'radar', persist);
	}

	function clearWorld() {
		const gl = state.gl;
		clearGround();
		for (const controller of state.tileInflight.values()) controller.abort();
		state.tileInflight.clear();
		for (const node of state.nodes.values()) releaseNode(node);
		state.nodes.clear();
		state.drawn = [];
		state.drawnMap = new Map();
		state.targetSignature = '';
		state.planDirty = false;
		state.leafKeys = [];
		state.splitKeys.clear();
		state.target.clear();
		state.mergeKeys.clear();
		state.cut.fill(undefined);
		state.blockGrid.fill(0);
		state.blockNodes.length = 0;
		state.blockSize = 0;
		if (gl) {
			for (const entry of state.textures.values()) if (entry.texture) gl.deleteTexture(entry.texture);
		}
		state.textures.clear();
		state.radarSlots.length = 0;
		state.radarNextSlot = 0;
		state.tileQueue = [];
		state.tileWanted = new Map();
		for (const upload of state.tileUploads) upload.bitmap.close();
		state.tileUploads = [];
		state.tileReady = new Set();
		state.grids.clear();
		state.gridBlocks.clear();
		state.gridQueue = [];
		state.gridPending.clear();
		state.gridTries.clear();
		state.heightQueue = [];
		state.heightPending.clear();
		state.heights.clear();
		state.heightIndex.clear();
		state.heightTries.clear();
		state.heightRetryAt.clear();
		state.terrainReady = false;
		state.speed = 0;
		state.velX = state.velZ = 0;
		state.lastCamX = cam.x;
		state.lastCamZ = cam.z;
		state.lastStream = performance.now();
		state.stillFrames = 0;
		state.coverageCacheRegion = undefined;
		state.coverageCache = [];
		if (gl) {
			gl.bindVertexArray(null);
			gl.finish();
		}
	}

	function releaseNode(node) {
		const gl = state.gl;
		state.counters.releases += 1;
		if (node.mesh) {
			gl.deleteVertexArray(node.mesh.vao);
			for (const buffer of [node.mesh.pos, node.mesh.normal, node.mesh.uv, node.mesh.index]) {
				if (buffer) gl.deleteBuffer(buffer);
			}
			node.mesh = null;
		}
		if (node.grid) state.grids.delete(node.gridKey);
		node.grid = null;
		state.gridBlocks.clear();
	}

	/* ---- heights: block grids and node grids ---------------------------- */

	function ensureHeight(bx, by, priority) {
		if (bx < 0 || by < 0 || bx > 255 || by > 255) return;
		const key = blockKey(bx, by);
		if (state.heights.has(key) || state.heightPending.has(key)) return;
		const tries = state.heightTries.get(key) || 0;
		if (tries >= 3) {
			// A block that failed three times is no reason to leave a hole in the
			// ground for good; try again after a pause.
			const retry = state.heightRetryAt.get(key) || 0;
			if (Date.now() < retry) return;
			state.heightTries.set(key, 0);
			state.heightRetryAt.delete(key);
		} else {
			state.heightTries.set(key, tries + 1);
			if (tries + 1 >= 3) state.heightRetryAt.set(key, Date.now() + 5000);
		}
		state.heightPending.add(key);
		state.heightQueue.push({ key, bx, by, priority: priority || 0, generation: state.generation });
	}

	function pumpHeights() {
		if (state.heightQueue.length > 1) {
			state.heightQueue.sort((a, b) => a.priority - b.priority);
		}
		while (state.heightLoading < state.maxHeightLoading && state.heightQueue.length) {
			const job = state.heightQueue.shift();
			state.heightLoading += 1;
			loadHeight(job.bx, job.by)
				.catch(() => {})
				.finally(() => {
					state.heightLoading -= 1;
					if (job.generation === state.generation) state.heightPending.delete(job.key);
				});
		}
	}

	async function loadHeight(bx, by) {
		const key = blockKey(bx, by);
		const generation = state.generation;
		const response = await fetchTimeout('hoehe/' + state.region + '/' + bx + '/' + by, 15000);
		if (generation !== state.generation || (!response.ok && response.status !== 404)) return;
		const heights = new Float32Array(SIZE * SIZE);
		const divisor = state.meta.height.divisor;
		const offset = state.meta.height.offset;
		if (response.status === 404) heights.fill(offset);
		else {
			const buffer = await response.arrayBuffer();
			if (buffer.byteLength < SIZE * SIZE * 2 || generation !== state.generation) return;
			const raw = new Uint16Array(buffer, 0, SIZE * SIZE);
			// Client grids are column-major; meshes read row-major, south to north.
			for (let j = 0; j < SIZE; j += 1) {
				for (let i = 0; i < SIZE; i += 1) {
					heights[j * SIZE + i] = raw[i * SIZE + j] / divisor + offset;
				}
			}
		}
		state.heights.set(key, heights);
		state.heightIndex.set(by * 256 + bx, heights);
		state.heightTries.delete(key);
	}

	// One request per node: the client's height samples at the node's own step.
	function ensureGrid(level, nx, ny, priority) {
		// Height grids are addressed by their block span: 2^gridLevel blocks.
		const gridLevel = level;
		const key = gridId(gridLevel, nx, ny);
		if (state.grids.has(key) || state.gridPending.has(key)) return;
		const tries = state.gridTries.get(key) || 0;
		if (tries >= 3) return;
		state.gridTries.set(key, tries + 1);
		state.gridPending.add(key);
		state.gridQueue.push({ key, level: gridLevel, nx, ny, priority: priority || 0, generation: state.generation });
	}

	function pumpGrids() {
		if (state.gridQueue.length > 1) {
			state.gridQueue.sort((a, b) => a.priority - b.priority);
		}
		while (state.gridLoading < state.maxGrids && state.gridQueue.length) {
			const job = state.gridQueue.shift();
			state.gridLoading += 1;
			loadGrid(job.level, job.nx, job.ny)
				.catch(() => {})
				.finally(() => {
					state.gridLoading -= 1;
					if (job.generation === state.generation) state.gridPending.delete(job.key);
				});
		}
	}

	async function loadGrid(gridLevel, nx, ny) {
		const key = gridId(gridLevel, nx, ny);
		const generation = state.generation;
		const side = 32 * (1 << gridLevel) / 4 + 1;
		const response = await fetchTimeout(
			'knoten/' + state.region + '/' + gridLevel + '/' + ny + '_' + nx, 15000);
		if (generation !== state.generation) return;
		if (!response.ok) return;
		const buffer = await response.arrayBuffer();
		if (generation !== state.generation || buffer.byteLength < side * side * 2) return;
		const raw = new Uint16Array(buffer, 0, side * side);
		const data = new Float32Array(side * side);
		const divisor = state.meta.height.divisor;
		const offset = state.meta.height.offset;
		for (let i = 0; i < data.length; i += 1) data[i] = raw[i] / divisor + offset;
		state.grids.set(key, { key, level: gridLevel, nx, ny, side, step: 4, data });
		state.gridBlocks.clear();
		state.gridTries.delete(key);
	}

	function vertical() {
		const scales = state.meta.scales || {};
		return scales[String(state.region)] || state.meta.height.vertical;
	}

	function triangleHeight(data, side, u, v) {
		const i = Math.min(Math.floor(u), side - 2);
		const j = Math.min(Math.floor(v), side - 2);
		const dx = u - i;
		const dz = v - j;
		const k = j * side + i;
		const a = data[k], b = data[k + 1], c = data[k + side], d = data[k + side + 1];
		return dx + dz <= 1
			? a + (b - a) * dx + (c - a) * dz
			: d + (c - d) * (1 - dx) + (b - d) * (1 - dz);
	}

	/* ---- the quadtree --------------------------------------------------- */

	function makeNode(key) {
		const parts = key.split(':');
		return { key, level: +parts[0], nx: +parts[1], ny: +parts[2], mesh: null,
			grid: null, gridKey: '', lastNeeded: performance.now(), missing: true };
	}

	function nodeCentre(node) {
		const size = nodeBlocks(node.level) * BLOCK;
		return [ORIGIN[0] + node.nx * size + size / 2, ORIGIN[1] + node.ny * size + size / 2];
	}

	// Priority is the projected error, largest first. The lead point of
	// LEAD_SECONDS * speed counts as if the camera were already there.
	function nodePriority(node) {
		const [x, z] = nodeCentre(node);
		const lead = Math.hypot(x - state.leadX, z - state.leadZ);
		const own = Math.hypot(x - cam.x, z - cam.z);
		const distance = Math.max(Math.min(own, lead), NODE_BLOCKS[node.level] * BLOCK * 0.5);
		return -pixelError(node.level, distance);
	}

	function rectDistance(west, south, size, x, z) {
		const dx = Math.max(west - x, 0, x - (west + size));
		const dz = Math.max(south - z, 0, z - (south + size));
		return Math.hypot(dx, dz);
	}

	// A node is covered when a tile of its own level or a coarser one exists.
	// Outside the client's radar coverage there is no tile at any level: such
	// ground stays flat on purpose and is not counted as a loading failure.
	function nodeCovered(level, nx, ny) {
		const blocksPer = nodeBlocks(level);
		for (let l = Math.ceil(Math.log2(blocksPer)); l <= 5; l += 1) {
			if (tileCovered(l, (nx * blocksPer) >> l, (ny * blocksPer) >> l)) return true;
		}
		return false;
	}

	const childKeys = (level, nx, ny) => [
		nodeKey(level - 1, nx * 2, ny * 2), nodeKey(level - 1, nx * 2 + 1, ny * 2),
		nodeKey(level - 1, nx * 2, ny * 2 + 1), nodeKey(level - 1, nx * 2 + 1, ny * 2 + 1),
	];

	// Remember actual splits, not the absence of a leaf: a node newly entering
	// the ring has no history. The lead affects request order, not this cut.
	function collectTarget(level, nx, ny, viewer, target, splits) {
		const size = nodeBlocks(level) * BLOCK;
		const west = ORIGIN[0] + nx * size;
		const south = ORIGIN[1] + ny * size;
		if (level === NODE_MAX && rectDistance(west, south, size, cam.x, cam.z) > LOAD_RADIUS) return;
		const key = nodeKey(level, nx, ny);
		// Project from the eye, not the orbit's ground target. The target
		// under the crosshair is already cam.dist units from the camera.
		const distance = Math.max(Math.hypot(west + size / 2 - viewer[0],
			south + size / 2 - viewer[2], viewer[1] - cam.y), size / 2);
		const margin = state.splitKeys.has(key) ? NODE_MERGE_MARGIN : 1;
		const split = level > lodLevelFor(distance / margin);
		target.set(key, split);
		if (split) {
			splits.add(key);
			for (let dy = 0; dy < 2; dy += 1) {
				for (let dx = 0; dx < 2; dx += 1) {
					collectTarget(level - 1, nx * 2 + dx, ny * 2 + dy, viewer, target, splits);
				}
			}
		}
	}

	function neighbours(node, visit) {
		const span = nodeBlocks(node.level);
		const x = node.nx * span;
		const y = node.ny * span;
		for (let i = 0; i < span; i += 1) {
			visit(x - 1, y + i, 0, i);
			visit(x + span, y + i, 1, i);
			visit(x + i, y - 1, 2, i);
			visit(x + i, y + span, 3, i);
		}
	}

	function targetLeaf(target, x, y) {
		if (x < 0 || y < 0 || x >= 256 || y >= 256) return null;
		for (let level = NODE_MAX; level >= 0; level -= 1) {
			const key = nodeKey(level, x >> level, y >> level);
			const split = target.get(key);
			if (split === undefined) return null;
			if (!split) return key;
		}
		return null;
	}

	function balanceTarget(target) {
		let changed;
		do {
			changed = false;
			for (const [key, split] of target) {
				if (split) continue;
				const node = makeNode(key);
				neighbours(node, (x, y) => {
					const neighbour = targetLeaf(target, x, y);
					if (!neighbour || +neighbour[0] <= node.level + 1) return;
					const { level, nx, ny } = makeNode(neighbour);
					target.set(neighbour, true);
					for (const child of childKeys(level, nx, ny)) target.set(child, false);
					changed = true;
				});
			}
		} while (changed);
	}

	function updateStreaming(now) {
		const dt = Math.max((now - state.lastStream) / 1000, 0.001);
		state.lastStream = now;
		if (!state.meta || state.region == null) return;
		const dx = cam.x - state.lastCamX;
		const dz = cam.z - state.lastCamZ;
		state.lastCamX = cam.x;
		state.lastCamZ = cam.z;
		// Plain position deltas: the measurement route moves the camera itself.
		const vx = dt > 0 ? dx / dt : 0;
		const vz = dt > 0 ? dz / dt : 0;
		const ease = 1 - Math.pow(0.02, dt);
		state.velX += (vx - state.velX) * ease;
		state.velZ += (vz - state.velZ) * ease;
		state.speed = Math.hypot(state.velX, state.velZ);
		// "Camera still" is what allows a merge back to a coarser grid.
		const moved = Math.hypot(dx, dz);
		if (moved < STILL_EPSILON) state.stillFrames = (state.stillFrames || 0) + 1;
		else state.stillFrames = 0;
		let leadX = cam.x + state.velX * LEAD_SECONDS;
		let leadZ = cam.z + state.velZ * LEAD_SECONDS;
		const lead = Math.hypot(leadX - cam.x, leadZ - cam.z);
		if (lead > 12) {
			leadX = cam.x + (leadX - cam.x) * 12 / lead;
			leadZ = cam.z + (leadZ - cam.z) * 12 / lead;
		}
		state.leadX = leadX;
		state.leadZ = leadZ;

		const cx = Math.floor((cam.x - ORIGIN[0]) / BLOCK);
		const cz = Math.floor((cam.z - ORIGIN[1]) / BLOCK);
		const target = new Map();
		const splits = new Set();
		const viewer = eye();
		const root = nodeBlocks(NODE_MAX);
		const reach = Math.ceil((LOAD_RADIUS + root * BLOCK) / (root * BLOCK));
		for (let ry = -reach; ry <= reach; ry += 1) {
			for (let rx = -reach; rx <= reach; rx += 1) {
				const nx = Math.floor(cx / root) + rx;
				const ny = Math.floor(cz / root) + ry;
				if (nx < 0 || nx * root >= 256 || ny < 0 || ny * root >= 256) continue;
				collectTarget(NODE_MAX, nx, ny, viewer, target, splits);
			}
		}
		const signature = [...target.keys()].join(',');
		const changed = signature !== state.targetSignature;
		state.splitKeys = splits;
		if (changed) {
			state.targetSignature = signature;
			balanceTarget(target);
			state.target = target;
			state.leafKeys = [...target].filter(([, split]) => !split).map(([key]) => key);
		}
		const nowMs = performance.now();
		for (const key of state.target.keys()) {
			let node = state.nodes.get(key);
			if (!node) {
				node = makeNode(key);
				state.nodes.set(key, node);
			}
			node.lastNeeded = nowMs;
		}
		buildPending();
		if (changed || state.planDirty) {
			state.planDirty = false;
			planDrawn();
		}
		for (const node of state.drawn) node.lastNeeded = nowMs;
		pruneNodes(nowMs);
		requestMissingTextures();
		pumpHeights();
		pumpGrids();
		pumpTextures();
		updateObjekte(now);
	}

	function cutAt(x, y) {
		if (x < 0 || y < 0 || x >= 256 || y >= 256) return undefined;
		return state.cut[y * 256 + x];
	}

	function writeCut(node, value) {
		const span = nodeBlocks(node.level);
		const x = node.nx * span;
		const y = node.ny * span;
		for (let j = y; j < y + span; j += 1) {
			state.cut.fill(value, j * 256 + x, j * 256 + x + span);
		}
	}

	function fitsNeighbours(node, min, max) {
		let fits = true;
		neighbours(node, (x, y) => {
			const neighbour = cutAt(x, y);
			if (neighbour && (neighbour.level < min || neighbour.level > max)) fits = false;
		});
		return fits;
	}

	// Commit whole sibling groups to one non-overlapping cut. A split needs
	// four prepared children; a merge needs those four active and a ready
	// parent. Neighbour limits apply to the meshes drawn during loading too.
	function planDrawn() {
		const drawn = state.drawnMap;
		const previous = new Set(drawn.keys());
		const wanted = state.target;
		const parents = new Set();
		state.mergeKeys.clear();
		for (const node of drawn.values()) {
			const shift = NODE_MAX - node.level;
			if (!wanted.has(nodeKey(NODE_MAX, node.nx >> shift, node.ny >> shift))) {
				drawn.delete(node.key);
				writeCut(node, undefined);
			} else if (node.level < NODE_MAX) {
				const key = nodeKey(node.level + 1, node.nx >> 1, node.ny >> 1);
				if (!wanted.get(key)) parents.add(key);
			}
		}
		for (const key of parents) {
			const { level, nx, ny } = makeNode(key);
			const children = childKeys(level, nx, ny);
			if (!children.every(child => drawn.has(child))) continue;
			const parent = neededNode(key);
			state.mergeKeys.add(key);
			if (!parent.mesh || !fitsNeighbours(parent, level - 1, level + 1)) continue;
			for (const child of children) drawn.delete(child);
			drawn.set(key, parent);
			writeCut(parent, parent);
			state.counters.merges += 1;
		}
		for (const key of wanted.keys()) {
			const node = state.nodes.get(key);
			if (node.level !== NODE_MAX || !node.mesh || drawn.has(key)) continue;
			const span = nodeBlocks(node.level);
			if (cutAt(node.nx * span, node.ny * span)
				|| !fitsNeighbours(node, NODE_MAX - 1, NODE_MAX)) continue;
			drawn.set(key, node);
			writeCut(node, node);
		}
		for (const node of [...drawn.values()]) {
			if (!wanted.get(node.key) || !fitsNeighbours(node, node.level - 2, node.level)) continue;
			const children = childKeys(node.level, node.nx, node.ny).map(key => state.nodes.get(key));
			if (!children.every(child => child.mesh)) continue;
			drawn.delete(node.key);
			for (const child of children) {
				drawn.set(child.key, child);
				writeCut(child, child);
			}
		}
		for (const key of previous) if (!drawn.has(key)) {
			state.counters.drawnRemoved += 1;
			state.planDirty = true;
		}
		for (const key of drawn.keys()) if (!previous.has(key)) {
			state.counters.drawnAdded += 1;
			state.planDirty = true;
		}
		if (!state.planDirty) return;
		state.drawn = [...drawn.values()];
		rebuildBlockLookup();
		for (const node of state.drawn) stitchNode(node);
	}

	function neededNode(key) {
		let node = state.nodes.get(key);
		if (!node) {
			node = makeNode(key);
			state.nodes.set(key, node);
		}
		node.lastNeeded = performance.now();
		return node;
	}

	// Which node shows a block, as one flat index: rebuilt on every change of
	// the drawn set without allocating 14.000 map entries.
	function rebuildBlockLookup() {
		const grid = state.blockGrid;
		grid.fill(0);
		const nodes = state.blockNodes;
		nodes.length = 0;
		let total = 0;
		for (const node of state.drawn) {
			if (!node.mesh) continue;
			nodes.push(node);
			const index = nodes.length;
			const blocksPer = nodeBlocks(node.level);
			const bx0 = node.nx * blocksPer;
			const by0 = node.ny * blocksPer;
			const bx1 = Math.min(bx0 + blocksPer, 256);
			const by1 = Math.min(by0 + blocksPer, 256);
			for (let by = Math.max(by0, 0); by < by1; by += 1) {
				const row = by * 256;
				grid.fill(index, row + Math.max(bx0, 0), row + bx1);
			}
			total += blocksPer * blocksPer;
		}
		state.blockSize = total;
	}

	function buildPending() {
		const pending = [];
		for (const key of [...state.target.keys(), ...state.mergeKeys]) {
			const node = state.nodes.get(key);
			if (!node || node.mesh) continue;
			pending.push(node);
		}
		if (!pending.length) return;
		const priority = new Map();
		for (const node of pending) if (!priority.has(node.key)) priority.set(node.key, nodePriority(node));
		pending.sort((a, b) => (Number(b.level === NODE_MAX) - Number(a.level === NODE_MAX))
			|| (Number(state.mergeKeys.has(b.key)) - Number(state.mergeKeys.has(a.key)))
			|| priority.get(a.key) - priority.get(b.key));
		// A slow frame builds nothing large: stutter must not come from the
		// streamer, and the next frame continues where this one stopped.
		const budget = state.heavy ? NODE_VERTS : NODE_VERTS * 2;
		const limit = state.heavy ? 1 : 2;
		const smallLimit = state.heavy ? 3 : 7;
		let verts = 0;
		let built = 0;
		let small = 0;
		for (const node of pending) {
			const side = nodeSide(node.level) + 1;
			if (side <= 65) {
				// The two finest levels move with every block the camera crosses:
				// they are small and build straight away instead of queuing behind
				// the big far nodes.
				if (small >= smallLimit) continue;
				if (!prepareNode(node)) continue;
				verts += side * side;
				small += 1;
				continue;
			}
			if (built >= limit || verts >= budget) continue;
			if (side * side > NODE_VERTS) continue;
			if (verts + side * side > budget && built > 0) continue;
			if (!prepareNode(node)) continue;
			verts += side * side;
			built += 1;
		}
	}

	// Data for a node: block heights for the two finest levels, one height grid
	// for the rest.
	function prepareNode(node) {
		const blocksPer = nodeBlocks(node.level);
		const bx0 = node.nx * blocksPer;
		const by0 = node.ny * blocksPer;
		if (node.level <= 1) {
			let ready = true;
			// The north and east boundary belong to the next block, just as
			// in the server's coarse grids. This also covers absent client blocks.
			for (let by = by0; by <= Math.min(by0 + blocksPer, 255); by += 1) {
				for (let bx = bx0; bx <= Math.min(bx0 + blocksPer, 255); bx += 1) {
					if (!state.heights.has(blockKey(bx, by))) {
						ensureHeight(bx, by, nodePriority(node));
						ready = false;
					}
				}
			}
			if (!ready) return false;
		} else {
			const key = gridId(node.level, node.nx, node.ny);
			if (!state.grids.has(key)) {
				const priority = nodePriority(node);
				ensureGrid(node.level, node.nx, node.ny, node.level === NODE_MAX ? priority - 1000 : priority);
				return false;
			}
			node.grid = state.grids.get(key);
			node.gridKey = key;
		}
		buildNodeMesh(node);
		return true;
	}

	function buildNodeMesh(node) {
		const level = node.level;
		const blocksPer = nodeBlocks(level);
		const step = surfaceStep(level);
		const span = 32 * blocksPer;
		const n = span / step;
		const side = n + 1;
		const bx0 = node.nx * blocksPer;
		const by0 = node.ny * blocksPer;
		const sx0 = bx0 * 32;
		const sz0 = by0 * 32;
		const heights = new Float32Array(side * side);
		const scaleY = vertical();
		for (let j = 0; j < side; j += 1) {
			for (let i = 0; i < side; i += 1) {
				if (node.grid) {
					heights[j * side + i] = node.grid.data[j * side + i] * scaleY;
				} else {
					const sx = sx0 + i * step;
					const sz = sz0 + j * step;
					const block = state.heightIndex.get((sz >> 5) * 256 + (sx >> 5));
					const height = sx >= 8192 || sz >= 8192 ? state.meta.height.offset : block[(sz & 31) * SIZE + (sx & 31)];
					heights[j * side + i] = height * scaleY;
				}
			}
		}
		const westUnit = ORIGIN[0] + bx0 * BLOCK;
		const southUnit = ORIGIN[1] + by0 * BLOCK;
		const spacing = SAMPLE * step;
		const positions = new Float32Array(side * side * 3);
		const normals = new Float32Array(side * side * 3);
		const uvs = new Float32Array(side * side * 2);
		let yMin = Infinity;
		let yMax = -Infinity;
		for (let j = 0; j < side; j += 1) {
			for (let i = 0; i < side; i += 1) {
				const index = j * side + i;
				const h = heights[index];
				positions[index * 3] = westUnit + i * spacing;
				positions[index * 3 + 1] = h;
				positions[index * 3 + 2] = southUnit + j * spacing;
				if (h < yMin) yMin = h;
				if (h > yMax) yMax = h;
				uvs[index * 2] = i / n;
				uvs[index * 2 + 1] = (n - j) / n;
			}
		}
		const quads = n * n;
		const indices = new Uint16Array(quads * 6);
		let k = 0;
		// Same diagonal as the client's 0x8001 floor table and the live block
		// mesh: (0,1,34) and (0,33,34), i.e. a-d. The old b-c diagonal made the
		// radar/bake plane interpolate height differently from the live ground
		// above it; at strong twist the depth bias then let sharp bake edges
		// through. Culling is off for the terrain, so the winding order is free.
		for (let j = 0; j < n; j += 1) {
			for (let i = 0; i < n; i += 1) {
				const a = j * side + i;
				const b = a + 1;
				const c = a + side;
				const d = c + 1;
				indices[k++] = a; indices[k++] = b; indices[k++] = d;
				indices[k++] = a; indices[k++] = d; indices[k++] = c;
			}
		}
		const gl = state.gl;
		state.counters.builds += 1;
		const mesh = {
			vao: gl.createVertexArray(),
			pos: gl.createBuffer(),
			normal: gl.createBuffer(),
			uv: gl.createBuffer(),
			index: gl.createBuffer(),
			count: indices.length,
			yMin,
			yMax,
			heights, sampleHeights: heights.slice(), positions, normals, n, spacing,
		};
		node.mesh = mesh;
		const houses = housesNear(westUnit, southUnit, westUnit + n * spacing, southUnit + n * spacing);
		if (houses.length) applyTerrace(node, houses);
		const anchors = anchorsNear(westUnit, southUnit, westUnit + n * spacing, southUnit + n * spacing);
		if (anchors.length) applyAnchors(node, anchors);
		node.anchorRevAt = state.objekte.anchorRev;
		updateNormals(mesh);
		state.planDirty = true;
		gl.bindVertexArray(mesh.vao);
		gl.bindBuffer(gl.ARRAY_BUFFER, mesh.pos);
		gl.bufferData(gl.ARRAY_BUFFER, positions, gl.STATIC_DRAW);
		gl.enableVertexAttribArray(state.loc.pos);
		gl.vertexAttribPointer(state.loc.pos, 3, gl.FLOAT, false, 0, 0);
		gl.bindBuffer(gl.ARRAY_BUFFER, mesh.normal);
		gl.bufferData(gl.ARRAY_BUFFER, normals, gl.STATIC_DRAW);
		gl.enableVertexAttribArray(state.loc.normal);
		gl.vertexAttribPointer(state.loc.normal, 3, gl.FLOAT, false, 0, 0);
		gl.bindBuffer(gl.ARRAY_BUFFER, mesh.uv);
		gl.bufferData(gl.ARRAY_BUFFER, uvs, gl.STATIC_DRAW);
		gl.enableVertexAttribArray(state.loc.uv);
		gl.vertexAttribPointer(state.loc.uv, 2, gl.FLOAT, false, 0, 0);
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, mesh.index);
		gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
		gl.bindVertexArray(null);
	}

	function housesNear(x0, z0, x1, z1) {
		if (!state.housesOn || !state.houseBounds) return [];
		const margin = TERRACE_SUPPORT + SAMPLE;
		const [west, south, east, north] = state.houseBounds;
		if (x0 > east + margin || x1 < west - margin || z0 > north + margin || z1 < south - margin) return [];
		return state.houses.filter(({ bounds }) =>
			x0 <= bounds[3] + margin && x1 >= bounds[0] - margin
			&& z0 <= bounds[5] + margin && z1 >= bounds[2] - margin);
	}

	function applyTerrace(node, houses) {
		const mesh = node.mesh;
		const { heights, sampleHeights, positions } = mesh;
		if (houses.length && !mesh.originalHeights) mesh.originalHeights = sampleHeights.slice();
		const original = mesh.originalHeights || sampleHeights;
		mesh.yMin = Infinity;
		mesh.yMax = -Infinity;
		for (let i = 0; i < heights.length; i += 1) {
			const h = houses.length ? terraceHeight(houses, positions[i * 3], positions[i * 3 + 2], original[i])
				: original[i];
			positions[i * 3 + 1] = heights[i] = sampleHeights[i] = h;
			mesh.yMin = Math.min(mesh.yMin, h);
			mesh.yMax = Math.max(mesh.yMax, h);
		}
		if (!houses.length) mesh.originalHeights = null;
	}

	function refreshTerraces() {
		const gl = state.gl;
		for (const node of state.nodes.values()) {
			const mesh = node.mesh;
			if (!mesh) continue;
			const { positions } = mesh;
			const houses = housesNear(positions[0], positions[2], positions.at(-3), positions.at(-1));
			if (!houses.length && !mesh.originalHeights) continue;
			applyTerrace(node, houses);
			updateNormals(mesh);
			gl.bindBuffer(gl.ARRAY_BUFFER, mesh.pos);
			gl.bufferData(gl.ARRAY_BUFFER, positions, gl.STATIC_DRAW);
			gl.bindBuffer(gl.ARRAY_BUFFER, mesh.normal);
			gl.bufferData(gl.ARRAY_BUFFER, mesh.normals, gl.STATIC_DRAW);
			mesh.edgeRevision = (mesh.edgeRevision || 0) + 1;
			node.edgeSig = '';
			if (state.drawnMap.has(node.key)) stitchNode(node);
		}
	}

	/* ---- terrain anchors under loaded building footprints -------------- */
	//
	// The client places a building on the terrain the map was drawn from. On a
	// slope its base then sits below the rendered surface, and the hill cuts
	// into the wall. Every loaded yaw-only building gets a pad: terrain vertices
	// under the rotated footprint are lowered to the building base, never more
	// than ANCHOR_DEPTH below their original height. A stone skirt closes the
	// downhill side, where the base stands above the ground.

	function buildingAnchor(row, entry) {
		if (!entry.b || entry.b.length < 6) return null;
		const [x, y, z, qx, qy, qz, qw, sx, sy, sz] = row.attrs;
		// Only yaw-only placements: a tilted mesh has no flat footprint.
		if (Math.hypot(qx, qz) > 0.02) return null;
		const b = entry.b;
		const yaw = 2 * Math.atan2(qy, qw);
		const c = Math.cos(yaw);
		const s = Math.sin(yaw);
		const ax = Math.abs(sx);
		const ay = Math.abs(sy);
		const az = Math.abs(sz);
		const cx = (b[0] + b[3]) / 2 * ax;
		const cz = (b[2] + b[5]) / 2 * az;
		const hx = (b[3] - b[0]) / 2 * ax;
		const hz = (b[5] - b[2]) / 2 * az;
		const height = (b[4] - b[1]) * ay;
		if (hx < 0.008 || hz < 0.008 || height < 0.02) return null;
		return {
			x: x + c * cx + s * cz,
			z: z - s * cx + c * cz,
			yaw, c, s, hx, hz,
			base: y + ay * b[1],
			top: y + ay * b[4],
			blockKey: null,
			carve: 0,
			skirtDepth: null,
		};
	}

	function anchorCells(anchor, visit) {
		const reach = Math.hypot(anchor.hx, anchor.hz) + ANCHOR_MARGIN + SAMPLE;
		const gx0 = Math.floor((anchor.x - reach) / ANCHOR_CELL);
		const gx1 = Math.floor((anchor.x + reach) / ANCHOR_CELL);
		const gz0 = Math.floor((anchor.z - reach) / ANCHOR_CELL);
		const gz1 = Math.floor((anchor.z + reach) / ANCHOR_CELL);
		for (let gx = gx0; gx <= gx1; gx += 1) {
			for (let gz = gz0; gz <= gz1; gz += 1) visit(gx + ',' + gz);
		}
	}

	function anchorNodesNear(anchor) {
		const nodes = [];
		const reach = Math.hypot(anchor.hx, anchor.hz) + ANCHOR_MARGIN + SAMPLE;
		for (const node of state.nodes.values()) {
			if (!node.mesh) continue;
			const size = nodeBlocks(node.level) * BLOCK;
			const west = ORIGIN[0] + node.nx * size;
			const south = ORIGIN[1] + node.ny * size;
			if (anchor.x + reach < west || anchor.x - reach > west + size) continue;
			if (anchor.z + reach < south || anchor.z - reach > south + size) continue;
			nodes.push(node);
		}
		return nodes;
	}

	function addBlockAnchors(key, anchors) {
		if (!anchors.length) return;
		const o = state.objekte;
		for (const anchor of anchors) {
			anchor.blockKey = key;
			anchorCells(anchor, (cell) => {
				let list = o.anchorGrid.get(cell);
				if (!list) {
					list = [];
					o.anchorGrid.set(cell, list);
				}
				list.push(anchor);
			});
			o.anchorCount += 1;
			for (const node of anchorNodesNear(anchor)) o.anchorDirty.add(node.key);
		}
		o.anchorRev += 1;
		invalidateShadow();
	}

	function removeBlockAnchors(key, anchors) {
		if (!anchors.length) return;
		const o = state.objekte;
		for (const anchor of anchors) {
			anchorCells(anchor, (cell) => {
				const list = o.anchorGrid.get(cell);
				if (!list) return;
				const index = list.indexOf(anchor);
				if (index >= 0) list.splice(index, 1);
				if (!list.length) o.anchorGrid.delete(cell);
			});
			o.anchorCount = Math.max(0, o.anchorCount - 1);
			for (const node of anchorNodesNear(anchor)) o.anchorDirty.add(node.key);
		}
		o.anchorRev += 1;
		invalidateShadow();
	}

	function anchorsNear(x0, z0, x1, z1) {
		const o = state.objekte;
		if (!o.anchorCount || state.anchorOn === false) return [];
		const margin = ANCHOR_MARGIN + SAMPLE;
		const gx0 = Math.floor((x0 - margin) / ANCHOR_CELL);
		const gx1 = Math.floor((x1 + margin) / ANCHOR_CELL);
		const gz0 = Math.floor((z0 - margin) / ANCHOR_CELL);
		const gz1 = Math.floor((z1 + margin) / ANCHOR_CELL);
		const seen = new Set();
		const found = [];
		for (let gx = gx0; gx <= gx1; gx += 1) {
			for (let gz = gz0; gz <= gz1; gz += 1) {
				const list = o.anchorGrid.get(gx + ',' + gz);
				if (!list) continue;
				for (const anchor of list) {
					if (seen.has(anchor)) continue;
					seen.add(anchor);
					const reach = Math.hypot(anchor.hx, anchor.hz) + margin;
					if (anchor.x + reach < x0 || anchor.x - reach > x1) continue;
					if (anchor.z + reach < z0 || anchor.z - reach > z1) continue;
					found.push(anchor);
				}
			}
		}
		return found;
	}

	function anchorBox(anchor, x, z, margin) {
		const dx = x - anchor.x;
		const dz = z - anchor.z;
		const lx = anchor.c * dx - anchor.s * dz;
		const lz = anchor.s * dx + anchor.c * dz;
		if (Math.abs(lx) > anchor.hx + margin || Math.abs(lz) > anchor.hz + margin) {
			return 0;
		}
		return Math.abs(lx) <= anchor.hx && Math.abs(lz) <= anchor.hz ? 2 : 1;
	}

	// Carve one term of the pad into an existing node mesh. Idempotent: every
	// application starts from the untouched sample heights.
	function applyAnchors(node, anchors) {
		const mesh = node.mesh;
		if (!mesh) return false;
		if (!anchors.length && !mesh.anchorOriginal) return false;
		if (!mesh.anchorOriginal) mesh.anchorOriginal = mesh.sampleHeights.slice();
		const original = mesh.anchorOriginal;
		const { heights, sampleHeights, positions } = mesh;
		const margin = ANCHOR_MARGIN;
		mesh.yMin = Infinity;
		mesh.yMax = -Infinity;
		for (let i = 0; i < heights.length; i += 1) {
			const source = original[i];
			let h = source;
			if (anchors.length) {
				const x = positions[i * 3];
				const z = positions[i * 3 + 2];
				let target = null;
				for (const anchor of anchors) {
					if (!anchorBox(anchor, x, z, margin)) continue;
					// Any pad that reaches this vertex lowers it to its building's
					// base; the lowest base wins, so no wall is cut. Where that
					// leaves the neighbouring house above the ground, the stone
					// skirt closes the visible gap.
					target = target === null ? anchor.base : Math.min(target, anchor.base);
				}
				if (target !== null) {
					h = Math.min(source, Math.max(source - ANCHOR_DEPTH, target));
					const amount = source - h;
					for (const anchor of anchors) {
						if (amount > anchor.carve) anchor.carve = amount;
					}
				}
			}
			positions[i * 3 + 1] = heights[i] = sampleHeights[i] = h;
			mesh.yMin = Math.min(mesh.yMin, h);
			mesh.yMax = Math.max(mesh.yMax, h);
		}
		if (!anchors.length) mesh.anchorOriginal = null;
		return true;
	}

	function refreshAnchorNode(node) {
		const mesh = node.mesh;
		if (!mesh) return false;
		const size = nodeBlocks(node.level) * BLOCK;
		const west = ORIGIN[0] + node.nx * size;
		const south = ORIGIN[1] + node.ny * size;
		const anchors = anchorsNear(west, south, west + size, south + size);
		if (!anchors.length && !mesh.anchorOriginal) {
			node.anchorRevAt = state.objekte.anchorRev;
			return false;
		}
		applyAnchors(node, anchors);
		node.anchorRevAt = state.objekte.anchorRev;
		for (const anchor of anchors) anchor.skirtDepth = null;
		updateNormals(mesh);
		const gl = state.gl;
		gl.bindBuffer(gl.ARRAY_BUFFER, mesh.pos);
		gl.bufferData(gl.ARRAY_BUFFER, mesh.positions, gl.STATIC_DRAW);
		gl.bindBuffer(gl.ARRAY_BUFFER, mesh.normal);
		gl.bufferData(gl.ARRAY_BUFFER, mesh.normals, gl.STATIC_DRAW);
		mesh.edgeRevision = (mesh.edgeRevision || 0) + 1;
		node.edgeSig = '';
		if (state.drawnMap.has(node.key)) stitchNode(node);
		return true;
	}

	function anchorPadAt(x, z) {
		if (state.anchorOn === false) return false;
		const o = state.objekte;
		const margin = 0.5;
		const gx0 = Math.floor((x - margin) / ANCHOR_CELL);
		const gx1 = Math.floor((x + margin) / ANCHOR_CELL);
		const gz0 = Math.floor((z - margin) / ANCHOR_CELL);
		const gz1 = Math.floor((z + margin) / ANCHOR_CELL);
		for (let gx = gx0; gx <= gx1; gx += 1) {
			for (let gz = gz0; gz <= gz1; gz += 1) {
				for (const anchor of o.anchorGrid.get(gx + ',' + gz) || []) {
					if (anchorBox(anchor, x, z, ANCHOR_MARGIN + 0.4) !== 0) return true;
				}
			}
		}
		return false;
	}

	function setAnchors(on) {
		state.anchorOn = on !== false;
		const o = state.objekte;
		o.anchorRev += 1;
		o.sweptRev = -1;
		for (const node of state.nodes.values()) {
			if (node.mesh) o.anchorDirty.add(node.key);
		}
		for (const block of o.blocks.values()) {
			for (const anchor of block.anchors || []) anchor.skirtDepth = null;
		}
		invalidateShadow();
	}

	function refreshAnchors() {
		const o = state.objekte;
		// Blocks arrive in bursts, and a node built before its anchor block was
		// marked can miss a pad. One sweep per revision makes the loaded set
		// consistent again.
		const now = performance.now();
		if (o.anchorCount && o.anchorRev !== o.sweptRev && now - o.sweptAt > 400) {
			for (const node of state.nodes.values()) {
				if (!node.mesh || node.anchorRevAt === o.anchorRev) continue;
				o.anchorDirty.add(node.key);
			}
			o.sweptRev = o.anchorRev;
			o.sweptAt = now;
		}
		if (!o.anchorDirty.size) return;
		// A block load can touch dozens of nodes; spread the buffer upload over
		// frames so streaming never turns into a stutter.
		let budget = state.heavy ? 2 : 8;
		for (const key of o.anchorDirty) {
			o.anchorDirty.delete(key);
			const node = state.nodes.get(key);
			if (!node || !node.mesh) continue;
			if (refreshAnchorNode(node)) invalidateShadow();
			if (--budget <= 0) break;
		}
	}


	function updateNormals({ heights, normals, n, spacing }) {
		const side = n + 1;
		for (let j = 0; j <= n; j += 1) {
			for (let i = 0; i <= n; i += 1) {
				const left = Math.max(i - 1, 0);
				const right = Math.min(i + 1, n);
				const south = Math.max(j - 1, 0);
				const north = Math.min(j + 1, n);
				const nx = (heights[j * side + left] - heights[j * side + right]) / ((right - left) * spacing);
				const nz = (heights[south * side + i] - heights[north * side + i]) / ((north - south) * spacing);
				const length = Math.hypot(nx, 1, nz);
				const index = (j * side + i) * 3;
				normals[index] = nx / length;
				normals[index + 1] = 1 / length;
				normals[index + 2] = nz / length;
			}
		}
	}

	// No skirts: interpolate the fine edge at the coarse samples, atomically
	// with a cut change. Both grids have the same canonical aligned samples.
	function stitchNode(node) {
		const mesh = node.mesh;
		const { heights, sampleHeights, positions, normals, n } = mesh;
		const steps = [];
		const ownStep = surfaceStep(node.level);
		neighbours(node, (x, y) => {
			const next = cutAt(x, y);
			steps.push(next ? Math.max(ownStep, surfaceStep(next.level)) : ownStep);
		});
		const signature = steps.join('');
		if (signature === node.edgeSig) return;
		const previous = node.edgeSig;
		node.edgeSig = signature;
		if (!previous && steps.every(step => step === ownStep)) return;
		const perBlock = 32 / ownStep;
		const side = n + 1;
		for (let block = 0; block < steps.length / 4; block += 1) {
			for (let edge = 0; edge < 4; edge += 1) {
				const ratio = steps[block * 4 + edge] / ownStep;
				const indexAt = (k) => [k * side, k * side + n, k, n * side + k][edge];
				for (let i = 0; i < perBlock; i += 1) {
					const k = block * perBlock + i;
					const lo = Math.floor(k / ratio) * ratio;
					const hi = Math.ceil(k / ratio) * ratio;
					const a = sampleHeights[indexAt(lo)];
					const b = sampleHeights[indexAt(hi)];
					const index = indexAt(k);
					heights[index] = a + (b - a) * (k - lo) / ratio;
					positions[index * 3 + 1] = heights[index];
				}
			}
		}
		updateNormals(mesh);
		const gl = state.gl;
		gl.bindBuffer(gl.ARRAY_BUFFER, mesh.pos);
		gl.bufferData(gl.ARRAY_BUFFER, positions, gl.STATIC_DRAW);
		gl.bindBuffer(gl.ARRAY_BUFFER, mesh.normal);
		gl.bufferData(gl.ARRAY_BUFFER, normals, gl.STATIC_DRAW);
		mesh.edgeRevision = (mesh.edgeRevision || 0) + 1;
		state.counters.rebuilds += 1;
	}

	function pruneNodes(nowMs) {
		if (state.nodes.size <= NODE_KEEP) {
			let stale = 0;
			for (const node of state.nodes.values()) {
				if (state.target.has(node.key) || state.mergeKeys.has(node.key) || state.drawnMap.has(node.key)) continue;
				if (nowMs - node.lastNeeded > 20000) stale += 1;
			}
			if (stale < 60) return;
		}
		const limit = nowMs - 20000;
		for (const [key, node] of state.nodes) {
			if (state.target.has(key) || state.mergeKeys.has(key) || state.drawnMap.has(key)) continue;
			if (node.lastNeeded > limit && state.nodes.size <= NODE_KEEP) continue;
			releaseNode(node);
			state.nodes.delete(key);
		}
	}

	/* ---- textures, kept apart from the meshes --------------------------- */

	function groundArray(size, layers) {
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
		gl.texStorage3D(gl.TEXTURE_2D_ARRAY, Math.floor(Math.log2(size)) + 1,
			gl.RGBA8, size, size, Math.max(1, layers));
		textureFiltering(gl.TEXTURE_2D_ARRAY);
		return { texture, size, capacity: Math.max(1, layers), loaded: 0 };
	}

	function groundLayerBytes(size) {
		return (4 * size * size - 1) / 3 * 4;
	}

	function groundBoundsDistance(x, z, width, height, eyePos) {
		return Math.hypot(
			Math.max(x - eyePos[0], eyePos[0] - x - width * BLOCK, 0),
			Math.max(z - eyePos[2], eyePos[2] - z - height * BLOCK, 0));
	}

	function makeGroundTextures() {
		const gl = state.gl;
		const mask = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, mask);
		gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16UI, 1, 1);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
		const edge = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, edge);
		gl.texStorage2D(gl.TEXTURE_2D, 1, gl.R8, 1, 1);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		return { empty: true, far: groundArray(1, 1), core: groundArray(1, 1), ring: groundArray(1, 1),
			mask, edge, x: 0, z: 0, width: 1, height: 1 };
	}

	// One mip chain per block, built on the CPU: a texture array cannot
	// regenerate the mip map of a single layer, and regenerating the whole
	// 512-px pool whenever a block arrives would cost a stutter per frame.
	function boxDown(src, half) {
		const size = half * 2;
		const out = new Uint8Array(half * half * 4);
		for (let y = 0; y < half; y += 1) {
			for (let x = 0; x < half; x += 1) {
				const o = (y * half + x) * 4;
				const a = (y * 2 * size + x * 2) * 4;
				const b = a + 4;
				const c = a + size * 4;
				const d = c + 4;
				out[o] = (src[a] + src[b] + src[c] + src[d]) >> 2;
				out[o + 1] = (src[a + 1] + src[b + 1] + src[c + 1] + src[d + 1]) >> 2;
				out[o + 2] = (src[a + 2] + src[b + 2] + src[c + 2] + src[d + 2]) >> 2;
				out[o + 3] = (src[a + 3] + src[b + 3] + src[c + 3] + src[d + 3]) >> 2;
			}
		}
		return out;
	}

	function groundMipChain(bitmap, size) {
		state.groundContexts ??= new Map();
		if (!state.groundContexts.has(size)) {
			const canvas = typeof OffscreenCanvas === 'function'
				? new OffscreenCanvas(size, size) : document.createElement('canvas');
			canvas.width = size;
			canvas.height = size;
			state.groundContexts.set(size, canvas.getContext('2d', { willReadFrequently: true }));
		}
		const ctx = state.groundContexts.get(size);
		ctx.clearRect(0, 0, size, size);
		ctx.drawImage(bitmap, 0, 0, size, size);
		let pixels = ctx.getImageData(0, 0, size, size).data;
		const chain = [{ level: 0, size, data: pixels }];
		let level = 1;
		let side = size;
		while (side > 1) {
			side >>= 1;
			pixels = boxDown(pixels, side);
			chain.push({ level, size: side, data: pixels });
			level += 1;
		}
		return chain;
	}

	function startGround(eyePos) {
		const source = state.meta.ground?.[state.region];
		if (!source) return;
		const core = source.core || { size: source.size, blocks: source.blocks || [] };
		const inputs = { ...source, core };
		const all = source.far?.blocks || [...core.blocks, ...(source.ring?.blocks || [])];
		if (!all.length) return;
		const west = Math.min(...all.map(([bx]) => bx));
		const south = Math.min(...all.map(([, by]) => by));
		const width = Math.max(...all.map(([bx]) => bx)) - west + 1;
		const height = Math.max(...all.map(([, by]) => by)) - south + 1;
		const x = ORIGIN[0] + west * BLOCK;
		const z = ORIGIN[1] + south * BLOCK;
		// Preload before the patch enters the distance band. Geometry and radar
		// can already render during the download.
		if (groundBoundsDistance(x, z, width, height, eyePos) > GROUND_FAR + BLOCK) return;
		const gl = state.gl;
		const hasFar = Boolean(source.far);
		const maxLayers = gl.getParameter(gl.MAX_ARRAY_TEXTURE_LAYERS);
		const maxSize = gl.getParameter(gl.MAX_TEXTURE_SIZE);
		const tiers = GROUND_TIERS.map(tier => {
			const { size = 1, blocks = [] } = inputs[tier.role] || {};
			const capacity = Math.min(maxLayers, tier.layers, blocks.length);
			// On adapters with small arrays, fade before the layer budget edge.
			// The estimate assumes a fully occupied local disk.
			const radius = Math.max(0, (Math.sqrt(capacity / Math.PI) - 1) * BLOCK);
			const constrained = capacity < tier.layers && capacity < blocks.length;
			const load = !hasFar ? 5.3 : constrained ? Math.min(tier.load, radius) : tier.load;
			const fade = !hasFar ? [2.2, 4.6] : [
				Math.min(tier.fade[0], load - 1.25), Math.min(tier.fade[1], load - 0.6),
			];
			return { ...tier, size, blocks, capacity, load, fade,
				hold: hasFar ? Math.min(tier.hold, load + 1.35) : 6.4 };
		});
		const allocatedBytes = tiers.reduce((sum, tier) =>
			sum + groundLayerBytes(tier.size) * Math.max(1, tier.capacity), width * height * 9 + 21);
		if (allocatedBytes > GROUND_LIMIT || tiers.some(tier => tier.size > maxSize)) return;

		const kind = new Uint8Array(width * height);
		for (const [bx, by] of all) kind[(by - south) * width + bx - west] = 1;

		// Distance in blocks to the nearest missing block. The shader fades the
		// outer band to radar over these values, so the delivery edge of the
		// whole field never appears as a line.
		const edgeData = new Uint8Array(width * height);
		const distance = new Int32Array(width * height);
		const queue = [];
		for (let y = 0; y < height; y += 1) {
			for (let xx = 0; xx < width; xx += 1) {
				const cell = y * width + xx;
				if (!kind[cell]) continue;
				if (xx === 0 || y === 0 || xx === width - 1 || y === height - 1
					|| !kind[cell - 1] || !kind[cell + 1]
					|| !kind[cell - width] || !kind[cell + width]) {
					distance[cell] = 1;
					queue.push(cell);
				}
			}
		}
		for (let head = 0; head < queue.length; head += 1) {
			const cell = queue[head];
			const next = distance[cell] + 1;
			const xx = cell % width;
			const y = (cell / width) | 0;
			for (const other of [xx > 0 ? cell - 1 : -1, xx < width - 1 ? cell + 1 : -1,
				y > 0 ? cell - width : -1, y < height - 1 ? cell + width : -1]) {
				if (other < 0 || !kind[other] || distance[other]) continue;
				distance[other] = next;
				queue.push(other);
			}
		}
		for (let cell = 0; cell < edgeData.length; cell += 1) {
			edgeData[cell] = kind[cell]
				? Math.round(clamp((distance[cell] - 1) / 4, 0, 1) * 255) : 0;
		}

		const mask = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, mask);
		gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16UI, width, height);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
		const edge = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, edge);
		gl.texStorage2D(gl.TEXTURE_2D, 1, gl.R8, width, height);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		const unpack = gl.getParameter(gl.UNPACK_ALIGNMENT);
		gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
		gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, width, height,
			gl.RED, gl.UNSIGNED_BYTE, edgeData);
		gl.pixelStorei(gl.UNPACK_ALIGNMENT, unpack);

		const pools = tiers.map(tier => ({
			...tier, ...groundArray(tier.size, tier.capacity),
			free: Array.from({ length: tier.capacity }, (_, i) => i),
			entries: tier.blocks.map(([bx, by]) => ({
				bx, by, x: ORIGIN[0] + (bx + 0.5) * BLOCK, z: ORIGIN[1] + (by + 0.5) * BLOCK,
				cell: (by - south) * width + bx - west, layer: -1, failures: 0,
			})),
		}));
		const [far, corePool, ring] = pools;
		state.ground = {
			region: state.region, pools, hasFar, far, core: corePool, ring, allocatedBytes,
			mask, edge, west, south, x, z, width, height,
			coverage: new Uint16Array(width * height * 4), maskDirty: true,
			uploads: [], fading: new Map(), wanted: [],
			inflight: 0, pending: 0, loaded: 0, releases: 0, usedBytes: width * height * 9 + 21,
			controller: new AbortController(),
			start: performance.now(), ready: null, settled: false,
		};
	}

	async function fetchGround(ground, pool, entry) {
		const signal = AbortSignal.any([ground.controller.signal, AbortSignal.timeout(15000)]);
		const suffix = pool.role === 'core' ? '' : `-${pool.size}`;
		const folder = `boden/r${ground.region}${suffix}`;
		let bitmap = null;
		try {
			const response = await fetch(`${folder}/${entry.by}_${entry.bx}.webp`, { signal });
			if (!response.ok) throw new Error('HTTP ' + response.status);
			bitmap = await createImageBitmap(await response.blob());
			if (signal.aborted || state.ground !== ground || bitmap.width !== pool.size
				|| bitmap.height !== pool.size) {
				throw new Error('size');
			}
			ground.uploads.push({ pool, entry, bitmap });
			bitmap = null;
		} catch (error) {
			if (!ground.controller.signal.aborted) entry.failures += 1;
			pool.free.push(entry.layer);
			entry.layer = -1;
			ground.pending -= 1;
			ground.planDirty = true;
		} finally {
			if (bitmap) bitmap.close();
			ground.inflight -= 1;
		}
	}

	function groundOffset(pool, entry) {
		return entry.cell * 4 + (pool.role === 'far' ? 0 : 1);
	}

	function dropGround(ground, pool, entry) {
		const offset = groundOffset(pool, entry);
		ground.coverage[offset] = 0;
		ground.coverage[offset + 2] = 0;
		ground.fading.delete(offset);
		pool.free.push(entry.layer);
		entry.layer = -1;
		entry.loaded = false;
		pool.loaded -= 1;
		ground.loaded -= 1;
		ground.releases += 1;
		ground.usedBytes -= groundLayerBytes(pool.size);
		ground.maskDirty = true;
	}

	function planGround(ground, eyePos) {
		const [x, , z] = eyePos;
		if (!ground.planDirty && Math.hypot(x - ground.planX, z - ground.planZ) < 0.12) return;
		ground.planDirty = false;
		ground.planX = x;
		ground.planZ = z;
		const wanted = [];
		for (const pool of ground.pools) {
			let needed = 0;
			const candidates = [];
			const outside = [];
			for (const entry of pool.entries) {
				entry.distance = Math.hypot(entry.x - x, entry.z - z);
				if (entry.loaded && entry.distance > pool.hold) dropGround(ground, pool, entry);
				if (entry.distance <= pool.load && entry.failures < 3) {
					needed += 1;
					if (entry.layer < 0) candidates.push({ pool, entry });
				} else if (entry.loaded && entry.distance > pool.load) {
					outside.push(entry);
				}
			}
			let shortage = candidates.length - pool.free.length;
			if (shortage > 0) {
				// Only replace slots beyond the visible fade, never a texture
				// still contributing to the current frame.
				outside.sort((a, b) => b.distance - a.distance);
				for (const entry of outside) {
					if (shortage <= 0) break;
					dropGround(ground, pool, entry);
					shortage -= 1;
				}
			}
			pool.required = needed;
			wanted.push(...candidates);
		}
		const priority = ({ pool, entry }) => entry.distance + (pool.role === 'far' ? 0 : 1);
		wanted.sort((a, b) => priority(a) - priority(b));
		ground.wanted = wanted;
		ground.cursor = 0;
	}

	function requestGround(ground) {
		while (ground.pending < GROUND_PARALLEL && ground.cursor < ground.wanted.length) {
			const { pool, entry } = ground.wanted[ground.cursor];
			ground.cursor += 1;
			if (!pool.free.length) continue;
			entry.layer = pool.free.pop();
			ground.inflight += 1;
			ground.pending += 1;
			fetchGround(ground, pool, entry);
		}
	}

	function uploadGround(ground) {
		const gl = state.gl;
		for (let n = 0; n < GROUND_UPLOADS; n += 1) {
			const next = ground.uploads.shift();
			if (!next) return;
			const { pool, entry, bitmap } = next;
			ground.pending -= 1;
			if (entry.distance > pool.hold) {
				bitmap.close();
				pool.free.push(entry.layer);
				entry.layer = -1;
				ground.planDirty = true;
				continue;
			}
			const chain = groundMipChain(bitmap, pool.size);
			bitmap.close();
			gl.bindTexture(gl.TEXTURE_2D_ARRAY, pool.texture);
			for (const { level, size, data } of chain) {
				gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, level, 0, 0, entry.layer, size, size, 1,
					gl.RGBA, gl.UNSIGNED_BYTE, data);
			}
			const offset = groundOffset(pool, entry);
			ground.coverage[offset] = (pool.role === 'ring' ? 0x8000 : 0) | (entry.layer + 1);
			ground.fading.set(offset, performance.now());
			entry.loaded = true;
			pool.loaded += 1;
			ground.loaded += 1;
			ground.usedBytes += groundLayerBytes(pool.size);
			ground.maskDirty = true;
		}
	}

	function updateGround(eyePos) {
		if (!state.groundOn) return;
		if (!state.ground) startGround(eyePos);
		const ground = state.ground;
		if (!ground) return;
		const gl = state.gl;
		planGround(ground, eyePos);
		if (!ground.loaded && !ground.pending
			&& groundBoundsDistance(ground.x, ground.z, ground.width, ground.height, eyePos) > GROUND_FAR + BLOCK) {
			clearGround();
			return;
		}
		uploadGround(ground);
		requestGround(ground);
		const now = performance.now();
		for (const [offset, start] of ground.fading) {
			const weight = Math.min(1, (now - start) / GROUND_FADE_MS);
			ground.coverage[offset + 2] = Math.round(weight * 65535);
			ground.maskDirty = true;
			if (weight === 1) ground.fading.delete(offset);
		}
		if (ground.maskDirty) {
			gl.bindTexture(gl.TEXTURE_2D, ground.mask);
			const unpack = gl.getParameter(gl.UNPACK_ALIGNMENT);
			gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
			gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, ground.width, ground.height,
				gl.RGBA_INTEGER, gl.UNSIGNED_SHORT, ground.coverage);
			gl.pixelStorei(gl.UNPACK_ALIGNMENT, unpack);
			ground.maskDirty = false;
		}
		ground.settled = !ground.pending && !ground.fading.size && ground.cursor >= ground.wanted.length;
		if (ground.settled && ground.loaded) ground.ready ??= now;
	}

	function coverageText(level) {
		if (state.coverageCacheRegion !== state.region) {
			state.coverageCacheRegion = state.region;
			state.coverageCache = [];
			const region = state.coverage[String(state.region)];
			const list = Array.isArray(region) ? region : region ? [region] : [];
			for (const bits of list) state.coverageCache.push(bits ? atob(bits) : '');
		}
		return state.coverageCache[level] || '';
	}

	function makeTexture(rgb) {
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE,
			new Uint8Array([rgb[0], rgb[1], rgb[2], 255]));
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		return texture;
	}

	function makeGrayTexture() {
		return makeTexture([70, 66, 54]);
	}

	function makeLandTexture() {
		return makeTexture([92, 96, 62]);
	}

	// The parent tiles cover transparent pixels as well. Only level zero
	// describes the painted footprint. Store the distance from its boundary
	// at corners and centres, in both directions, independently of loaded LOD.
	function updateRadarBoundary() {
		const gl = state.gl;
		const side = 513;
		const data = new Uint8Array(side * side * 2);
		const bits = coverageText(0);
		const covered = (x, y) => {
			if (x < 0 || y < 0 || x >= 512 || y >= 512) return 0;
			return (bits.charCodeAt((y >> 1) * 32 + (x >> 4)) >> ((x >> 1) & 7)) & 1;
		};
		let seed = 41;
		for (let y = 0; y < side; y++) {
			for (let x = 0; x < side; x++) {
				const i = 2 * (y * side + x);
				const count = covered(x, y) + covered(x - 1, y) + covered(x, y - 1) + covered(x - 1, y - 1);
				data[i] = count === 4 ? 255 : count === 0 ? 0 : 128;
				seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
				data[i + 1] = seed >>> 24;
			}
		}
		// Separable city-block distance. A short feather inside the image;
		// outside, allow the surrounding height field to recede more slowly.
		for (const step of [2, -2, side * 2, -side * 2]) {
			const stride = Math.abs(step) === 2 ? side * 2 : 2;
			for (let line = 0; line < side; line++) {
				let i = line * stride + (step < 0 ? (1 - side) * step : 0);
				for (let j = 1; j < side; j++) {
					const v = data[i];
					i += step;
					if (data[i] > 128) data[i] = Math.min(data[i], v + 34);
					else if (data[i] < 128) data[i] = Math.max(data[i], v - 11);
				}
			}
		}
		state.borderData = data;
		state.radarBoundary ||= gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, state.radarBoundary);
		gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RG8, side, side, 0, gl.RG, gl.UNSIGNED_BYTE, data);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
	}

	function bindRadarBoundary(loc) {
		const gl = state.gl;
		gl.activeTexture(gl.TEXTURE9);
		gl.bindTexture(gl.TEXTURE_2D, state.radarBoundary);
		gl.uniform1i(loc.boundary, 9);
	}

	// One lookup into the stored distance field, bilinear at the vertex. The
	// layer VBO keeps the result, so the live pass needs no boundary fetch.
	function paintedAt(x, y) {
		const data = state.borderData;
		const px = x * 2;
		const py = y * 2;
		const fx = px % 1;
		const fy = py % 1;
		const i = 2 * (Math.min(511, Math.floor(py)) * 513 + Math.min(511, Math.floor(px)));
		const row = 1026;
		const at = (offset) => ((data[offset] * (1 - fx) + data[offset + 2] * fx) * (1 - fy)
			+ (data[offset + row] * (1 - fx) + data[offset + row + 2] * fx) * fy) / 255;
		return smoothstep(0.505, 0.77 + at(i + 1) * 0.2, at(i));
	}

	const RADAR_BOUNDARY = `
		uniform sampler2D uBoundary;
		vec2 boundary(vec2 p) {
			return texture(uBoundary, ((p - vec2(${ORIGIN.join(',')})) * ${2 / BLOCK} + 0.5) / 513.0).rg;
		}
		float painted(vec2 b) {
			return smoothstep(0.505, 0.77 + b.y * 0.2, b.x);
		}`;

	function tileCovered(level, tx, ty) {
		const region = state.coverage[String(state.region)];
		if (!region) return true;
		const text = coverageText(level);
		if (!text) return false;
		const size = 256 >> level;
		if (tx < 0 || ty < 0 || tx >= size || ty >= size) return false;
		const index = ty * size + tx;
		return (text.charCodeAt(index >> 3) & (1 << (index & 7))) !== 0;
	}

	function hasTile(bx, by) {
		return tileCovered(0, bx, by) || tileCovered(1, bx >> 1, by >> 1)
			|| tileCovered(2, bx >> 2, by >> 2);
	}

	function requestMissingTextures() {
		const wanted = new Map();
		const shown = new Set();
		for (const node of state.drawn) shown.add(node.key);
		for (const key of state.leafKeys) shown.add(key);
		for (const key of shown) {
			const node = state.nodes.get(key);
			if (!node) continue;
			const blocksPer = nodeBlocks(node.level);
			const base = node.nx * blocksPer;
			const bay = node.ny * blocksPer;
			// Texture rule: the finest level that still has one texel per pixel
			// at this distance. Refine at once, coarsen only at half the error
			// and while the camera holds still - otherwise the tile flips.
			const centre = nodeCentre(node);
			const distance = Math.hypot(centre[0] - cam.x, centre[1] - cam.z);
			const ruleLevel = textureLevelFor(distance);
			if (node.texLevel === undefined) node.texLevel = ruleLevel;
			else if (ruleLevel < node.texLevel) node.texLevel = ruleLevel;
			else if (ruleLevel > node.texLevel
				&& distance > textureRange(node.texLevel) * MERGE_ERROR_FACTOR
				&& state.stillFrames >= STILL_FRAMES) node.texLevel = ruleLevel;
			// One tile must still cover the whole node.
			const minTile = Math.ceil(Math.log2(blocksPer));
			let level = Math.max(node.texLevel, minTile);
			if (!tileCovered(level, base >> level, bay >> level)) {
				// No tile at that level (partial coverage): a coarser tile still
				// covers the node, and only that one is asked for.
				let coarse = level + 1;
				while (coarse <= 5 && !tileCovered(coarse, base >> coarse, bay >> coarse)) coarse += 1;
				if (coarse > 5) continue;
				level = coarse;
			}
			const tile = texKey(level, base >> level, bay >> level);
			// Keep the tile warm while its node belongs to the drawn set, even
			// when it is behind the camera right now.
			const warm = state.textures.get(tile);
			if (warm) warm.used = state.frames;
			const current = wanted.get(tile);
			const priority = nodePriority(node);
			if (current === undefined || priority < current) wanted.set(tile, priority);
			// The node also wants every coarser tile as a fallback while its own
			// arrives, but only the chosen one is requested.
		}
		state.tileWanted = wanted;
		const jobs = [];
		for (const [key, priority] of wanted) {
			// One job per (region, level, tile): queued, requested, decoded and
			// already here all count as done.
			if (state.textures.has(key) || state.tileInflight.has(key) || state.tileReady.has(key)) continue;
			const parts = key.split(':');
			jobs.push({ key, level: +parts[0], tx: +parts[1], ty: +parts[2], priority });
		}
		if (jobs.length) {
			jobs.sort((a, b) => a.priority - b.priority);
			state.tileQueue = jobs;
		} else {
			state.tileQueue = [];
		}
		// Abort requests nobody wants any more: stale work must not hold a slot.
		for (const [key, controller] of state.tileInflight) {
			if (!wanted.has(key)) {
				controller.abort();
				state.tileInflight.delete(key);
			}
		}
	}

	function pumpTextures() {
		while (state.tileLoading < state.maxTiles && state.tileQueue.length) {
			const job = state.tileQueue.shift();
			if (state.textures.has(job.key) || state.tileInflight.has(job.key)) continue;
			const controller = new AbortController();
			state.tileInflight.set(job.key, controller);
			state.tileLoading += 1;
			fetchTile(job, controller)
				.catch(() => {})
				.finally(() => {
					state.tileLoading -= 1;
					state.tileInflight.delete(job.key);
				});
		}
	}

	async function fetchTile(job, controller) {
		const generation = state.generation;
		const timer = setTimeout(() => controller.abort(), 15000);
		try {
			const response = await fetch('kachel/' + state.region + '/' + job.level + '/'
				+ job.ty + '_' + job.tx + '.webp', { signal: controller.signal, cache: 'default' });
			if (!response.ok) {
				if (response.status === 404) state.tileTries.set(job.key, 9);
				if (!state.tileMiss) state.tileMiss = [];
				if (state.tileMiss.length < 8 && !state.tileMiss.includes(job.key)) {
					state.tileMiss.push(job.key);
				}
				return;
			}
			const blob = await response.blob();
			if (generation !== state.generation) return;
			const bitmap = await createImageBitmap(blob);
			if (generation !== state.generation) {
				bitmap.close();
				return;
			}
			// Uploads happen in render(), a few per frame: a burst of decoded
			// tiles must not stall a frame.
			const edges = sampleRadarEdges(bitmap);
			state.tileReady.add(job.key);
			state.tileUploads.push({ ...job, bitmap, edges });
		} finally {
			clearTimeout(timer);
		}
	}

	// Pack two rows from each side into one small readback. The first sampled
	// texel is one in from the boundary; the unsharp pass hasn't touched it.
	function sampleRadarEdges(image) {
		if (!state.radarReader) {
			const canvas = new OffscreenCanvas(RADAR_SAMPLES, 8);
			state.radarReader = canvas.getContext('2d', { willReadFrequently: true });
		}
		const ctx = state.radarReader;
		if (!ctx) return null;
		const { width, height } = image;
		ctx.resetTransform();
		ctx.clearRect(0, 0, RADAR_SAMPLES, 8);
		ctx.drawImage(image, 0, 1, width, 2, 0, 4, RADAR_SAMPLES, 2);
		ctx.drawImage(image, 0, height - 3, width, 2, 0, 6, RADAR_SAMPLES, 2);
		ctx.setTransform(0, 1, 1, 0, 0, 0);
		ctx.drawImage(image, 1, 0, 2, height, 0, 0, 2, RADAR_SAMPLES);
		ctx.drawImage(image, width - 3, 0, 2, height, 2, 0, 2, RADAR_SAMPLES);
		return ctx.getImageData(0, 0, RADAR_SAMPLES, 8).data;
	}

	function matchRadarEdges(entry, side, neighbour) {
		if (!entry.edges || !neighbour.edges || entry.radarRow >= RADAR_ROWS || neighbour.radarRow >= RADAR_ROWS) return;
		const opposite = side ^ 1;
		const row = 4 * RADAR_SAMPLES;
		const a = entry.edges.subarray(2 * side * row);
		const b = neighbour.edges.subarray(2 * opposite * row);
		const profile = new Uint8Array(row + 4);
		const difference = [0, 0, 0];
		let count = 0;
		for (let i = 0; i < row; i += 4) {
			if (Math.min(a[i + 3], a[i + row + 3], b[i + 3], b[i + row + 3]) < 250) continue;
			profile[i + 3] = 255;
			count += 1;
			for (let channel = 0; channel < 3; channel += 1) {
				const at = i + channel;
				const own = (a[at] + a[at + row]) / 2;
				const other = (b[at] + b[at + row]) / 2;
				difference[channel] += other - own;
				profile[at] = Math.round((own + other) / 2);
			}
		}
		if (count < 32) return;
		const gl = state.gl;
		gl.bindTexture(gl.TEXTURE_2D, state.radarEdges);
		// Both tiles use the same local targets. The average offset fades out
		// into each tile, and the local targets also remove changes *along* the seam.
		for (const [tile, edge, sign] of [[entry, side, 1], [neighbour, opposite, -1]]) {
			for (let channel = 0; channel < 3; channel += 1) {
				profile[row + channel] = Math.round(128 + clamp(sign * difference[channel] / (2 * count), -63, 63));
			}
			gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, tile.radarRow + edge, RADAR_SAMPLES + 1, 1,
				gl.RGBA, gl.UNSIGNED_BYTE, profile);
		}
		const start = neighbour.radarStart[opposite];
		entry.radarStart[side] = neighbour.radarStart[opposite] = start < 0 ? state.frames : start;
	}

	function flushUploads() {
		const limit = state.heavy ? 1 : TEX_UPLOADS;
		let count = 0;
		while (state.tileUploads.length && count < limit) {
			const upload = state.tileUploads.shift();
			count += 1;
			state.tileReady.delete(upload.key);
			if (state.textures.has(upload.key)) {
				upload.bitmap.close();
				continue;
			}
			const texture = upload.level <= 1 ? sharpenTexture(upload.bitmap) : uploadTexture(upload.bitmap);
			upload.bitmap.close();
			const entry = {
				texture, level: upload.level, used: state.frames,
				edges: upload.edges,
				radarRow: 4 * (state.radarSlots.pop() ?? state.radarNextSlot++),
				radarStart: new Float32Array(NO_RADAR_MATCH),
			};
			state.textures.set(upload.key, entry);
			RADAR_NEIGHBOURS.forEach(([dx, dy], side) => {
				const neighbour = state.textures.get(texKey(upload.level, upload.tx + dx, upload.ty + dy));
				if (neighbour) matchRadarEdges(entry, side, neighbour);
			});
			state.tilesApplied = (state.tilesApplied || 0) + 1;
			evictTextures();
		}
	}

	function evictTextures() {
		if (state.textures.size <= TEX_CACHE) return;
		const gl = state.gl;
		// A texture that a drawn node used in the last seconds stays: losing it
		// would turn loaded ground untextured again.
		for (const [key, entry] of state.textures) {
			if (state.textures.size <= TEX_CACHE) break;
			if (state.frames - entry.used < 90) continue;
			if (entry.texture) gl.deleteTexture(entry.texture);
			state.textures.delete(key);
			if (entry.radarRow < RADAR_ROWS) state.radarSlots.push(entry.radarRow / 4);
		}
		if (state.textures.size <= TEX_CACHE) return;
		for (const [key, entry] of state.textures) {
			if (state.textures.size <= TEX_CACHE) break;
			if (state.frames - entry.used < 2) continue;
			if (entry.texture) gl.deleteTexture(entry.texture);
			state.textures.delete(key);
			if (entry.radarRow < RADAR_ROWS) state.radarSlots.push(entry.radarRow / 4);
		}
	}

	// The finest tile that is already here and covers the node, else a coarser
	// already loaded one. A mesh rebuild never asks for a texture again.
	function nodeTexture(node) {
		const blocksPer = nodeBlocks(node.level);
		const bx0 = node.nx * blocksPer;
		const by0 = node.ny * blocksPer;
		for (let level = Math.ceil(Math.log2(blocksPer)); level <= 5; level += 1) {
			const one = 1 << level;
			const tx = Math.floor(bx0 / one);
			const ty = Math.floor(by0 / one);
			const entry = state.textures.get(texKey(level, tx, ty));
			if (!entry) continue;
			entry.used = state.frames;
			return {
				texture: entry.texture,
				radarRow: entry.radarRow,
				radarStart: entry.radarStart,
				u0: (bx0 - tx * one) / one,
				// Tile image rows start in the north; block numbers start south.
				v0: 1 - (by0 - ty * one + blocksPer) / one,
				w: blocksPer / one,
			};
		}
		return null;
	}

	/* ---- ground queries -------------------------------------------------- */

	function gridAt(x, z) {
		const sx = (x - ORIGIN[0]) / SAMPLE;
		const sz = (z - ORIGIN[1]) / SAMPLE;
		const bx = Math.floor(sx / 32);
		const by = Math.floor(sz / 32);
		if (bx < 0 || by < 0 || bx > 255 || by > 255) return null;
		const id = (bx << 8) | by;
		if (state.gridBlocks.has(id)) {
			const grid = state.gridBlocks.get(id);
			return grid ? { grid, bx, by } : null;
		}
		let found = null;
		for (let level = 2; level <= 4; level += 1) {
			const grid = state.grids.get(gridId(level, bx >> level, by >> level));
			if (grid && (!found || grid.level < found.level)) found = grid;
		}
		state.gridBlocks.set(id, found);
		return found ? { grid: found, bx, by } : null;
	}

	function terrainY(x, z, ohneHaeuser) {
		if (!ohneHaeuser && state.housesOn && state.houses.length
			&& housesNear(x, z, x, z).length) {
			const h = drawnHeight(x, z);
			if (Number.isFinite(h)) return h;
		}
		const bx = Math.floor((x - ORIGIN[0]) / BLOCK);
		const by = Math.floor((z - ORIGIN[1]) / BLOCK);
		const heights = state.heights.get(blockKey(bx, by));
		if (heights) {
			const u = clamp((x - (ORIGIN[0] + bx * BLOCK)) / SAMPLE, 0, SIZE - 1);
			const v = clamp((z - (ORIGIN[1] + by * BLOCK)) / SAMPLE, 0, SIZE - 1);
			const i = Math.min(Math.floor(u), SIZE - 2);
			const j = Math.min(Math.floor(v), SIZE - 2);
			const dx = u - i;
			const dz = v - j;
			const k = j * SIZE + i;
			const a = heights[k], b = heights[k + 1], c = heights[k + SIZE], d = heights[k + SIZE + 1];
			// Same diagonal (b–c) as the rendered mesh.
			const height = dx + dz <= 1
				? a + (b - a) * dx + (c - a) * dz
				: d + (c - d) * (1 - dx) + (b - d) * (1 - dz);
			return height * vertical();
		}
		const found = gridAt(x, z);
		if (!found) return 0;
		const { grid } = found;
		const blocks = nodeBlocks(grid.level);
		const gx = clamp(((x - ORIGIN[0]) / SAMPLE - (found.bx >> grid.level) * blocks * 32)
			/ grid.step, 0, grid.side - 1.001);
		const gz = clamp(((z - ORIGIN[1]) / SAMPLE - (found.by >> grid.level) * blocks * 32)
			/ grid.step, 0, grid.side - 1.001);
		const i = Math.floor(gx);
		const j = Math.floor(gz);
		const dx = gx - i;
		const dz = gz - j;
		const k = j * grid.side + i;
		const data = grid.data;
		const a = data[k], b = data[k + 1], c = data[k + grid.side], d = data[k + grid.side + 1];
		return (a + (b - a) * dx + (c - a) * dz) * vertical();
	}

	function nodeAtBlock(bx, by) {
		if (bx < 0 || by < 0 || bx > 255 || by > 255) return null;
		const index = state.blockGrid[by * 256 + bx];
		return index ? state.blockNodes[index - 1] : null;
	}

	function hasBlock(x, z) {
		const bx = Math.floor((x - ORIGIN[0]) / BLOCK);
		const by = Math.floor((z - ORIGIN[1]) / BLOCK);
		return nodeAtBlock(bx, by) !== null;
	}

	function blockRadius() {
		return LOAD_RADIUS / BLOCK;
	}

	/* ---- frustum culling -------------------------------------------------- */

	function frustumPlanes(m) {
		const row = (n) => [m[n], m[4 + n], m[8 + n], m[12 + n]];
		const r0 = row(0);
		const r1 = row(1);
		const r2 = row(2);
		const r3 = row(3);
		const plane = (a, b, sign) => [
			r3[0] + sign * a[0], r3[1] + sign * a[1], r3[2] + sign * a[2], r3[3] + sign * a[3],
		];
		return [
			plane(r0, r3, 1), plane(r0, r3, -1),
			plane(r1, r3, 1), plane(r1, r3, -1),
			plane(r2, r3, 1), plane(r2, r3, -1),
		];
	}

	// The box is only culled when it lies completely outside one plane.
	function inFrustum(planes, x0, y0, z0, x1, y1, z1) {
		for (const [a, b, c, d] of planes) {
			const px = a > 0 ? x1 : x0;
			const py = b > 0 ? y1 : y0;
			const pz = c > 0 ? z1 : z0;
			if (a * px + b * py + c * pz + d < 0) return false;
		}
		return true;
	}

	/* ---- texture sharpening --------------------------------------------- */

	// The radar images are magnified several times on screen. A 3x3 unsharp
	// mask on every loaded tile restores edge contrast that plain bilinear
	// magnification only smears. It runs once per tile in an offscreen target.
	function setupSharpen() {
		const gl = state.gl;
		const vertex = [
			'#version 300 es',
			'in vec2 aPos; out vec2 vUV;',
			'void main() { vUV = aPos * 0.5 + 0.5; gl_Position = vec4(aPos, 0.0, 1.0); }',
		].join('\n');
		const fragment = [
			'#version 300 es',
			'precision highp float;',
			'in vec2 vUV; uniform sampler2D uTex; uniform vec2 uStep; out vec4 outColor;',
			'void main() {',
			'  vec4 c = texture(uTex, vUV);',
			'  vec3 sum = texture(uTex, vUV + vec2(uStep.x, 0.0)).rgb',
			'    + texture(uTex, vUV - vec2(uStep.x, 0.0)).rgb',
			'    + texture(uTex, vUV + vec2(0.0, uStep.y)).rgb',
			'    + texture(uTex, vUV - vec2(0.0, uStep.y)).rgb;',
			'  vec3 sharp = c.rgb + (c.rgb - sum * 0.25) * 0.85;',
			'  outColor = vec4(clamp(sharp, 0.0, 1.0), c.a);',
			'}',
		].join('\n');
		const compile = (type, source) => {
			const shader = gl.createShader(type);
			gl.shaderSource(shader, source);
			gl.compileShader(shader);
			if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
				console.error(gl.getShaderInfoLog(shader));
				return null;
			}
			return shader;
		};
		const program = gl.createProgram();
		gl.attachShader(program, compile(gl.VERTEX_SHADER, vertex));
		gl.attachShader(program, compile(gl.FRAGMENT_SHADER, fragment));
		gl.linkProgram(program);
		if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
			console.error(gl.getProgramInfoLog(program));
			return false;
		}
		const buffer = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
		gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
		state.sharpen = { program, buffer, pos: gl.getAttribLocation(program, 'aPos'),
			tex: gl.getUniformLocation(program, 'uTex'), step: gl.getUniformLocation(program, 'uStep') };
		state.radarSlots = [];
		state.radarNextSlot = 0;
		state.radarEdges = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, state.radarEdges);
		gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, RADAR_SAMPLES + 1, RADAR_ROWS);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		return true;
	}

	function textureFiltering(target = state.gl.TEXTURE_2D) {
		const gl = state.gl;
		if (state.aniso === undefined) {
			state.aniso = gl.getExtension('EXT_texture_filter_anisotropic')
				|| gl.getExtension('WEBKIT_EXT_texture_filter_anisotropic');
		}
		gl.texParameteri(target, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
		gl.texParameteri(target, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(target, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(target, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		if (state.aniso) {
			gl.texParameterf(target, state.aniso.TEXTURE_MAX_ANISOTROPY_EXT,
				Math.min(8, gl.getParameter(state.aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT) || 1));
		}
	}

	function uploadTexture(image) {
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
		gl.generateMipmap(gl.TEXTURE_2D);
		textureFiltering();
		return texture;
	}

	function sharpenTexture(image) {
		const gl = state.gl;
		const { sharpen } = state;
		const width = image.width;
		const height = image.height;
		const source = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, source);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		const target = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, target);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
		const framebuffer = gl.createFramebuffer();
		gl.bindFramebuffer(gl.FRAMEBUFFER, framebuffer);
		gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, target, 0);
		gl.useProgram(sharpen.program);
		gl.bindBuffer(gl.ARRAY_BUFFER, sharpen.buffer);
		gl.enableVertexAttribArray(sharpen.pos);
		gl.vertexAttribPointer(sharpen.pos, 2, gl.FLOAT, false, 0, 0);
		gl.activeTexture(gl.TEXTURE0);
		gl.bindTexture(gl.TEXTURE_2D, source);
		gl.uniform1i(sharpen.tex, 0);
		gl.uniform2f(sharpen.step, 1 / width, 1 / height);
		gl.viewport(0, 0, width, height);
		gl.drawArrays(gl.TRIANGLES, 0, 3);
		gl.bindFramebuffer(gl.FRAMEBUFFER, null);
		gl.deleteTexture(source);
		gl.deleteFramebuffer(framebuffer);
		gl.bindTexture(gl.TEXTURE_2D, target);
		gl.generateMipmap(gl.TEXTURE_2D);
		textureFiltering();
		gl.bindTexture(gl.TEXTURE_2D, null);
		return target;
	}

	/* ---- shaders and drawing -------------------------------------------- */

	function setupShaders() {
		const gl = state.gl;
		const vertex = [
			'#version 300 es',
			'in vec3 aPos; in vec3 aNormal; in vec2 aUV;',
			'uniform mat4 uMVP;',
			'uniform vec3 uUV;',
			'uniform vec3 uEye;',
			'out vec3 vNormal; out vec2 vUV; out float vDist; out vec3 vPos;',
			'void main() {',
			'  vNormal = aNormal; vUV = uUV.xy + aUV * uUV.z;',
			'  vDist = distance(aPos, uEye); vPos = aPos;',
			'  gl_Position = uMVP * vec4(aPos, 1.0);',
			'}',
		].join('\n');
		const fragment = [
			'#version 300 es',
			'precision highp float;',
			'in vec3 vNormal; in vec2 vUV; in float vDist; in vec3 vPos;',
			'uniform sampler2D uTex; uniform vec3 uLight; uniform vec2 uCenter; uniform float uRing;',
			'uniform vec3 uLand; uniform float uFogNear; uniform float uFogFar;',
			'uniform vec3 uAmbient; uniform vec3 uSun; uniform vec3 uHemi;',
			RADAR_BOUNDARY,
			'uniform sampler2D uRadarEdges; uniform int uRadarRow;',
			'uniform float uRadarFrame; uniform vec4 uRadarStart;',
			'uniform highp sampler2DArray uGround; uniform highp sampler2DArray uGroundRing;',
			'uniform highp sampler2DArray uGroundFar;',
			'uniform highp usampler2D uGroundMask; uniform highp sampler2D uGroundEdge;',
			'uniform vec3 uEye; uniform vec2 uGroundOrigin; uniform vec2 uGroundSize;',
			'uniform float uGroundFade; uniform bool uGroundHasFar;',
			'uniform vec2 uGroundFarRange; uniform vec4 uGroundDetailRanges;',
			'uniform highp sampler2D uShadowNear; uniform highp sampler2D uShadowFar;',
			'uniform mat4 uShadowNearMat; uniform mat4 uShadowFarMat;',
			'uniform vec4 uShadowParams; uniform vec3 uShadowCenter; uniform float uShadowOn; uniform float uShadowSingle;',
			'out vec4 outColor;',
			'uvec4 groundLayer(ivec2 block) {',
			'  if (any(lessThan(block, ivec2(0))) || any(greaterThanEqual(block, ivec2(uGroundSize)))) return uvec4(0u);',
			'  return texelFetch(uGroundMask, block, 0);',
			'}',
			'vec2 groundAvailability(uvec4 cell, uint tier) {',
			'  return vec2(float(cell.b), (cell.g & 0x8000u) == tier ? float(cell.a) : 0.0) / 65535.0;',
			'}',
			'vec3 groundColour(vec3 radar) {',
			`  vec2 grid = (vPos.xz - uGroundOrigin) / ${BLOCK};`,
			'  vec2 uv = vec2(grid.x, -grid.y);',
			// Differentiate continuous world UVs before selecting a block, so
			// the mip level does not jump when local UVs wrap at a block edge.
			'  vec2 dx = dFdx(uv); vec2 dy = dFdy(uv);',
			'  float d = distance(vPos, uEye);',
			'  float weight = 1.0 - smoothstep(uGroundFarRange.x, uGroundFarRange.y, d);',
			'  if (weight <= 0.0) return radar;',
			'  ivec2 block = ivec2(floor(grid));',
			'  uvec4 raw = groundLayer(block);',
			'  if (uGroundHasFar ? raw.r == 0u : raw.g == 0u) return radar;',
			'  weight *= smoothstep(0.0, 0.5, texture(uGroundEdge, vec2(grid.x, grid.y) / uGroundSize).r);',
			'  if (weight <= 0.0) return radar;',
			'  vec2 local = fract(grid);',
			'  vec2 edge = min(local, 1.0 - local);',
			'  uint tier = raw.g & 0x8000u;',
			'  vec2 coverage = groundAvailability(raw, tier);',
			// A missing or still fading neighbour uses the same fallback on
			// both sides of the border. Different detail tiers share 256 px.
			'  vec2 fade = smoothstep(vec2(0.0), vec2(0.14), edge);',
			'  ivec2 side = ivec2(step(vec2(0.5), local)) * 2 - 1;',
			'  if (fade.x < 1.0) coverage = min(coverage, mix(groundAvailability(groundLayer(block + ivec2(side.x, 0)), tier), vec2(1.0), fade.x));',
			'  if (fade.y < 1.0) coverage = min(coverage, mix(groundAvailability(groundLayer(block + ivec2(0, side.y)), tier), vec2(1.0), fade.y));',
			'  if (max(fade.x, fade.y) < 1.0) coverage = min(coverage, mix(groundAvailability(groundLayer(block + side), tier), vec2(1.0), max(fade.x, fade.y)));',
			'  vec2 uvLocal = vec2(local.x, 1.0 - local.y);',
			'  vec3 baked = radar;',
			'  if (uGroundHasFar) baked = textureGrad(uGroundFar, vec3(uvLocal, float(raw.r - 1u)), dx, dy).rgb;',
			'  bool ring = tier != 0u;',
			'  vec2 range = ring ? uGroundDetailRanges.zw : uGroundDetailRanges.xy;',
			'  float detail = coverage.y * (1.0 - smoothstep(range.x, range.y, d));',
			'  if (raw.g != 0u && detail > 0.0) {',
			'    vec3 at = vec3(uvLocal, float(raw.g & 0x7fffu) - 1.0);',
			'    vec3 fine = ring ? textureGrad(uGroundRing, at, dx, dy).rgb : textureGrad(uGround, at, dx, dy).rgb;',
			'    baked = mix(baked, fine, detail);',
			'  }',
			'  return mix(radar, baked, weight * (uGroundHasFar ? coverage.x : 1.0) * uGroundFade);',
			'}',
			'vec3 edgeOffset(vec3 rgb, int side, float across, float along) {',
			'  float start = uRadarStart[side];',
			'  if (start < 0.0 || across >= 0.10) return vec3(0.0);',
			'  int row = uRadarRow + side;',
			`  float x = clamp(along * ${RADAR_SAMPLES}.0, 0.5, ${RADAR_SAMPLES - 0.5});`,
			`  vec4 target = textureLod(uRadarEdges, vec2(x, float(row) + 0.5) / vec2(textureSize(uRadarEdges, 0)), 0.0);`,
			`  vec3 average = texelFetch(uRadarEdges, ivec2(${RADAR_SAMPLES}, row), 0).rgb - vec3(128.0 / 255.0);`,
			'  float local = 1.0 - smoothstep(0.02, 0.08, across);',
			'  float band = 1.0 - smoothstep(0.02, 0.10, across);',
			'  float fade = 1.0 - pow(0.75, min(32.0, uRadarFrame - start + 1.0));',
			// The mean offset is bounded. Directly at the seam both sides
			// instead reach the same midpoint, even on a high-contrast feature.
			'  vec3 midpoint = target.rgb / max(target.a, 1.0 / 255.0);',
			'  return target.a * fade * mix(band * average, midpoint - rgb, local);',
			'}',
			// 3x3 PCF at the map's own texel size: the kernel the viewer had
			// before (one texel step, nine equal taps), now tied to the active
			// map instead of a hard-coded 1/2048.
			'float shadowTap(highp sampler2D map, mat4 matrix, vec3 p, vec3 n, float texel) {',
			'  vec4 lp = matrix * vec4(p + n * texel * 1.5, 1.0);',
			'  vec3 s = lp.xyz * 0.5 + 0.5;',
			'  if (s.x < 0.0 || s.x > 1.0 || s.y < 0.0 || s.y > 1.0 || s.z > 1.0) return 1.0;',
			'  const float bias = 0.0005;',
			// One texel in UV space is 1/size; `texel` is the world size of a
			// texel (for the normal offset). Confusing the two spreads the taps
			// over `extent` texels and smears the whole shadow.
			'  vec2 step = vec2(1.0 / float(textureSize(map, 0).x));',
			'  float sum = 0.0;',
			'  for (int i = -1; i <= 1; i += 1) {',
			'    for (int j = -1; j <= 1; j += 1) {',
			'      float d = texture(map, s.xy + vec2(float(i), float(j)) * step).r;',
			'      sum += (d + bias >= s.z) ? 1.0 : 0.0;',
			'    }',
			'  }',
			'  return sum / 9.0;',
			'}',
			'float shadowFactor(vec3 p, vec3 n) {',
			'  if (uShadowOn < 0.5) return 1.0;',
			'  float f = shadowTap(uShadowNear, uShadowNearMat, p, n, uShadowParams.z);',
			// One map fills both slots; the second tap is skipped, which halves the
			// shadow fetches per fragment without changing the result.
			'  if (uShadowSingle < 0.5) {',
			'    float d = distance(p.xz, uShadowCenter.xz);',
			'    f = mix(f, shadowTap(uShadowFar, uShadowFarMat, p, n, uShadowParams.w),',
			'      smoothstep(uShadowParams.x * 0.32, uShadowParams.x * 0.48, d));',
			'  }',
			'  return f;',
			'}',
			'vec3 srgbZuLinear(vec3 c) {',
			'  return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c));',
			'}',
			'vec3 linearZuSrgb(vec3 c) {',
			'  return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c));',
			'}',
			'void main() {',
			'  vec3 n = normalize(vNormal);',
			'  float d = max(dot(n, normalize(uLight)), 0.0);',
			'  d *= shadowFactor(vPos, n);',
			'  vec4 t = texture(uTex, vUV);',
			'  vec2 edge = min(vUV, 1.0 - vUV);',
			'  if (min(edge.x, edge.y) < 0.10) {',
			'    vec3 x = edgeOffset(t.rgb, vUV.x < 0.5 ? 0 : 1, edge.x, vUV.y);',
			'    vec3 y = edgeOffset(t.rgb, vUV.y < 0.5 ? 2 : 3, edge.y, vUV.x);',
			// A correction for one edge must not undo the match on its
			// perpendicular edge. Blend the two only near their corner.
			'    float weight = smoothstep(-0.02, 0.02, edge.y - edge.x);',
			'    t.rgb = clamp(t.rgb + mix(y, x, weight), 0.0, 1.0);',
			'  }',
			'  vec2 b = boundary(vPos.xz);',
			'  vec3 c = mix(uLand, t.rgb, t.a);',
			'  if (uGroundFade > 0.0) c = groundColour(c);',
			// The baked radar pixel is display-referred. The client lights linear
			// albedo and doubles the result before sRGB, so decode, apply ambient
			// + hemispheric + N.L * sun twice, encode. The baked ground then keeps
			// the live terrain brightness across the seam.
			'  vec3 lit = srgbZuLinear(c) * clamp(uAmbient + uHemi * n.y + d * uSun, 0.0, 1.0);',
			'  vec3 col = linearZuSrgb(lit + lit);',
			// Distance fog only: it grades the far field instead of hiding the
			// edge of the loaded ring, and every block inside it is loaded.
			'  float fog = smoothstep(uFogNear, uFogFar, vDist);',
			`  float opacity = 1.0;
			   if (b.x < 0.98) {
			     float cloud = b.y * 0.32 + texture(uBoundary, vPos.xz * 0.012).g * 0.22
			         + texture(uBoundary, vPos.xz * 0.0011).g * 0.46 - 0.5;
			     vec3 air = vec3(0.19, 0.21, 0.235) + cloud * 0.11;
			     float relief = smoothstep(0.18, 0.54, b.x + 0.17 * cloud);
			     vec3 hill = vec3(0.30, 0.295, 0.255) * (0.42 + 0.68 * d) + cloud * 0.29;
			     col = mix(mix(air, hill, relief), col, painted(b));
			     // Keep the unpainted foreground underneath outlying objects.
			     // Beyond it, dissolve into the canvas sky before the flat
			     // zero-height floor can outline the regional grid.
			     opacity = mix(1.0 - smoothstep(8.0, 23.0, vDist), 1.0,
			         smoothstep(0.09, 0.42, b.x + cloud * 0.16));
			   }`,
			'  outColor = vec4(mix(col, vec3(0.09, 0.078, 0.059), fog), 1.0) * opacity;',
			'}',
		].join('\n');
		const program = sceneProgram(vertex, fragment);
		if (!program) return false;
		state.program = program;
		state.loc = {
			pos: gl.getAttribLocation(program, 'aPos'),
			normal: gl.getAttribLocation(program, 'aNormal'),
			uv: gl.getAttribLocation(program, 'aUV'),
			mvp: gl.getUniformLocation(program, 'uMVP'),
			uvRect: gl.getUniformLocation(program, 'uUV'),
			eye: gl.getUniformLocation(program, 'uEye'),
			tex: gl.getUniformLocation(program, 'uTex'),
			ground: gl.getUniformLocation(program, 'uGround'),
			groundRing: gl.getUniformLocation(program, 'uGroundRing'),
			groundFar: gl.getUniformLocation(program, 'uGroundFar'),
			groundHasFar: gl.getUniformLocation(program, 'uGroundHasFar'),
			groundFarRange: gl.getUniformLocation(program, 'uGroundFarRange'),
			groundDetailRanges: gl.getUniformLocation(program, 'uGroundDetailRanges'),
			groundMask: gl.getUniformLocation(program, 'uGroundMask'),
			groundEdge: gl.getUniformLocation(program, 'uGroundEdge'),
			groundOrigin: gl.getUniformLocation(program, 'uGroundOrigin'),
			groundSize: gl.getUniformLocation(program, 'uGroundSize'),
			groundFade: gl.getUniformLocation(program, 'uGroundFade'),
			radarEdges: gl.getUniformLocation(program, 'uRadarEdges'),
			radarRow: gl.getUniformLocation(program, 'uRadarRow'),
			radarFrame: gl.getUniformLocation(program, 'uRadarFrame'),
			radarStart: gl.getUniformLocation(program, 'uRadarStart'),
			light: gl.getUniformLocation(program, 'uLight'),
			ambient: gl.getUniformLocation(program, 'uAmbient'),
			sun: gl.getUniformLocation(program, 'uSun'),
			hemi: gl.getUniformLocation(program, 'uHemi'),
			land: gl.getUniformLocation(program, 'uLand'),
			boundary: gl.getUniformLocation(program, 'uBoundary'),
			fogNear: gl.getUniformLocation(program, 'uFogNear'),
			fogFar: gl.getUniformLocation(program, 'uFogFar'),
			center: gl.getUniformLocation(program, 'uLiveCenter'),
			radius: gl.getUniformLocation(program, 'uLiveRadius'),
			shadowNear: gl.getUniformLocation(program, 'uShadowNear'),
			shadowFar: gl.getUniformLocation(program, 'uShadowFar'),
			shadowNearMat: gl.getUniformLocation(program, 'uShadowNearMat'),
			shadowFarMat: gl.getUniformLocation(program, 'uShadowFarMat'),
			shadowParams: gl.getUniformLocation(program, 'uShadowParams'),
			shadowCenter: gl.getUniformLocation(program, 'uShadowCenter'),
			shadowOn: gl.getUniformLocation(program, 'uShadowOn'),
			shadowSingle: gl.getUniformLocation(program, 'uShadowSingle'),
		};
		return true;
	}

	function setupLiveShader() {
		const gl = state.gl;
		// Port of the client terrain shader: client_general.dat, record 2B0009C7,
		// VS block 00 (@0x118b63) and PS block 01 (@0x1197fe). The arithmetic
		// bodies are the PoC's verified port (53/53 VS, 86/86 PS against the DAT
		// GLSL, poc-live/shader/terrain-client-2B0009C7.js). The atlas adds two
		// POC bridges only: the A8 layer mask as pass alpha (the engine's blend
		// state) and the live-radius alpha fade for the soft edge to the radar.
		const vertex = `#version 300 es
			precision highp float;
			precision highp int;

			layout(std140) uniform VSConstants {
				vec4 vs_uniforms_vec4[32];
				ivec4 vs_uniforms_ivec4[2];
			};

			const vec4 vs_c32 = vec4(0.0, 1.0, 0.0, 0.0);
			vec4 vs_r0;
			vec4 vs_r1;
			vec4 vs_r2;
			vec4 vs_r3;
			#define vs_c0 vs_uniforms_vec4[0]
			#define vs_i0 vs_uniforms_ivec4[0]
			#define vs_c1 vs_uniforms_vec4[1]
			#define vs_i1 vs_uniforms_ivec4[1]
			#define vs_c2 vs_uniforms_vec4[2]
			#define vs_c3 vs_uniforms_vec4[3]
			#define vs_c4 vs_uniforms_vec4[4]
			#define vs_c5 vs_uniforms_vec4[5]
			#define vs_c6 vs_uniforms_vec4[6]
			#define vs_c7 vs_uniforms_vec4[7]
			#define vs_c8 vs_uniforms_vec4[8]
			#define vs_c9 vs_uniforms_vec4[9]
			#define vs_c10 vs_uniforms_vec4[10]
			#define vs_c11 vs_uniforms_vec4[11]
			#define vs_c12 vs_uniforms_vec4[12]
			#define vs_c13 vs_uniforms_vec4[13]
			#define vs_c14 vs_uniforms_vec4[14]
			#define vs_c15 vs_uniforms_vec4[15]
			#define ARRAYBASE_16 16
			#define ARRAYBASE_24 24

			layout(location = 0) in vec3 aPos;
			layout(location = 1) in vec3 aNormal;
			layout(location = 2) in vec2 aGrid;
			layout(location = 3) in float aPainted;
			uniform float uMaskFlip;

			out vec4 vColor;
			out vec4 vTex0;
			out vec4 vTex1;
			out vec2 vMaskUv;
			out vec3 vPosDisplay;
			out float vPainted;
			out vec3 vNormalDisplay;

			#define vs_oPos gl_Position
			#define vs_oD0 vColor
			#define vs_oT0 vTex0
			#define vs_oT1 vTex1

			void main()
			{
				vec4 vs_v0 = vec4(aPos, 1.0);
				vec4 vs_v1 = vec4(aNormal, 0.0);
				vs_r0.x = dot(vs_v1.xyz, vs_c7.xyz);
				vs_r0.y = dot(vs_v1.xyz, vs_c8.xyz);
				vs_r0.z = dot(vs_v1.xyz, vs_c9.xyz);
				vs_r1.xyz = normalize(vs_r0.xyz);
				vs_oT1.xyz = vs_r1.xyz;
				vs_r0.x = dot(vs_v0, vs_c4);
				vs_r0.y = dot(vs_v0, vs_c5);
				vs_r0.z = dot(vs_v0, vs_c6);
				vs_r0.w = vs_c32.y;
				vs_oT0.x = dot(vs_r0, vs_c13);
				vs_oT0.yzw = vs_r0.xyz;
				vs_oPos.x = dot(vs_v0, vs_c0);
				vs_oPos.y = dot(vs_v0, vs_c1);
				vs_oPos.z = dot(vs_v0, vs_c2);
				vs_oPos.w = dot(vs_v0, vs_c3);
				vs_r0.w = 1.0 / vs_c12.x;
				vs_r2.xyz = -vs_r0.xyz + vs_c10.xyz;
				vs_r1.w = dot(vs_r2.xyz, vs_r2.xyz);
				vs_r1.w = inversesqrt(vs_r1.w);
				vs_r1.w = 1.0 / vs_r1.w;
				vs_r2.xyz = vs_c32.xxx;
				{
					int aLend = vs_i0.x + vs_i0.y;
					for (int aL = vs_i0.y; aL < aLend; aL += vs_i0.z) {
						vs_r3.xyz = -vs_r0.xyz + vs_uniforms_vec4[ARRAYBASE_24 + aL].xyz;
						vs_r2.w = dot(vs_r3.xyz, vs_r3.xyz);
						vs_r3.w = inversesqrt(vs_r2.w);
						vs_r3.xyz = vs_r3.www * vs_r3.xyz;
						vs_r3.x = dot(vs_r1.xyz, vs_r3.xyz);
						vs_r3.y = vs_r2.w * vs_uniforms_vec4[ARRAYBASE_24 + aL].w;
						vs_r3.y = vs_r3.y + vs_c32.y;
						vs_r3.y = 1.0 / vs_r3.y;
						vs_r2.w = float(vs_r2.w < vs_uniforms_vec4[ARRAYBASE_16 + aL].w);
						vs_r2.w = vs_r3.y * vs_r2.w;
						vs_r3.x = max(vs_r3.x, vs_c32.x);
						vs_r3.x = min(vs_r3.x, vs_c32.y);
						vs_r2.w = vs_r2.w * vs_r3.x;
						vs_r3.xyz = vs_r2.www * vs_uniforms_vec4[ARRAYBASE_16 + aL].xyz;
						vs_r2.xyz = vs_r2.xyz + vs_r3.xyz;
					}
				}
				vs_r0.x = dot(vs_r1.xyz, -vs_c15.xyz);
				vs_r0.x = max(vs_r0.x, vs_c32.x);
				vs_r0.x = min(vs_r0.x, vs_c32.y);
				vs_r1.xyz = vs_r2.xyz;
				for (int rep1 = 0; rep1 < vs_i1.x; rep1++) {
					vs_r1.xyz = (vs_r0.xxx * vs_c14.xyz) + vs_r1.xyz;
				}
				vs_oD0.xyz = vs_r1.xyz;
				vs_oD0.w = 1.0;
				vs_r0.x = vs_r1.w + -vs_c11.x;
				vs_r0.x = vs_r0.w * vs_r0.x;
				vs_r0.x = max(vs_r0.x, vs_c32.x);
				vs_oT1.w = min(vs_r0.x, vs_c32.y);

				// POC: the layer mask coordinate; the client passes it through its
				// own blend state, not through this shader.
				vMaskUv = vec2(aGrid.x, mix(aGrid.y, 1.0 - aGrid.y, uMaskFlip));
				// POC: display-space position/normal for the atlas's own shadow map.
				vPosDisplay = aPos;
				// The painted footprint as an attribute: constant over a block.
				vPainted = aPainted;
				vNormalDisplay = aNormal;
			}
		`;
		const fragment = `#version 300 es
			precision highp float;

			layout(std140) uniform PSConstants {
				vec4 ps_uniforms_vec4[7];
			};

			const vec4 ps_c7 = vec4(1.0, 10.0, 0.0, 0.0);
			const vec4 ps_c8 = vec4(-0.5, 2.0, -2.0, 3.0);
			vec4 ps_r0;
			vec4 ps_r1;
			vec4 ps_r2;
			vec4 ps_r3;
			vec4 ps_r4;
			vec4 ps_r5;
			vec4 ps_r6;
			vec4 ps_r7;
			vec4 ps_r8;
			#define ps_c0 ps_uniforms_vec4[0]
			#define ps_c1 ps_uniforms_vec4[1]
			#define ps_c2 ps_uniforms_vec4[2]
			#define ps_c3 ps_uniforms_vec4[3]
			#define ps_c4 ps_uniforms_vec4[4]
			#define ps_c5 ps_uniforms_vec4[5]
			#define ps_c6 ps_uniforms_vec4[6]

			uniform sampler2D Sampler_ColorAndGloss;
			uniform sampler2D Sampler_ColorAndGloss2;
			uniform sampler2D Sampler_TSNormal;
			uniform sampler2D Sampler_TSNormal2;
			uniform sampler2D Sampler_OpacityAlpha;
			uniform vec4 uMaskKanal;
			uniform vec3 uTint;
			uniform vec2 uLayerFade;
			in float vPainted;
			uniform mat2 uMaterialRotation;
			uniform mat2 uOverlayRotation;

			uniform highp sampler2D uShadowNear;
			uniform highp sampler2D uShadowFar;
			uniform mat4 uShadowNearMat;
			uniform mat4 uShadowFarMat;
			uniform vec4 uShadowParams;
			uniform vec3 uShadowCenter;
			uniform float uShadowOn;
			uniform float uShadowSingle;
			uniform vec2 uLiveCenter;
			uniform float uLiveRadius;
			uniform int uDebug;

			#define ps_s0 Sampler_ColorAndGloss
			#define ps_s1 Sampler_ColorAndGloss2
			#define ps_s2 Sampler_TSNormal
			#define ps_s3 Sampler_TSNormal2

			in vec4 vTex0;
			in vec4 vTex1;
			in vec4 vColor;
			in vec2 vMaskUv;
			in vec3 vPosDisplay;
			in vec3 vNormalDisplay;
			out vec4 o;

			float shadowTap(highp sampler2D map, mat4 matrix, vec3 p, vec3 n, float texel) {
				// 3x3 PCF at the map's own texel size (see the terrain program).
				vec4 lp = matrix * vec4(p + n * texel * 1.5, 1.0);
				vec3 s = lp.xyz * 0.5 + 0.5;
				if (s.x < 0.0 || s.x > 1.0 || s.y < 0.0 || s.y > 1.0 || s.z > 1.0) return 1.0;
				const float bias = 0.0005;
				// UV tap step = one texel = 1/size; the argument is the world size.
				vec2 step = vec2(1.0 / float(textureSize(map, 0).x));
				float sum = 0.0;
				for (int i = -1; i <= 1; i += 1) {
					for (int j = -1; j <= 1; j += 1) {
						float d = texture(map, s.xy + vec2(float(i), float(j)) * step).r;
						sum += (d + bias >= s.z) ? 1.0 : 0.0;
					}
				}
				return sum / 9.0;
			}
			float shadowFactor(vec3 p, vec3 n) {
				if (uShadowOn < 0.5) return 1.0;
				float f = shadowTap(uShadowNear, uShadowNearMat, p, n, uShadowParams.z);
				if (uShadowSingle < 0.5) {
					float d = distance(p.xz, uShadowCenter.xz);
					f = mix(f, shadowTap(uShadowFar, uShadowFarMat, p, n, uShadowParams.w),
						smoothstep(uShadowParams.x * 0.32, uShadowParams.x * 0.48, d));
				}
				return f;
			}
			// POC: the signed material rotation at the sampler boundary (the readable
			// PS 01 has no rotation slot; the material table stores it).
			vec4 pocNormal(sampler2D source, mat2 rotation, vec2 uv) {
				vec4 sampleValue = texture(source, rotation * uv);
				sampleValue.xy = transpose(rotation) * (sampleValue.xy - 0.5) + 0.5;
				return sampleValue;
			}

			// POC: the client's per-vertex light receives the atlas shadow here.
			vec4 pocVertexLight() {
				if (uShadowOn < 0.5) return vColor;
				return vec4(vColor.rgb * shadowFactor(vPosDisplay, normalize(vNormalDisplay)), vColor.a);
			}

			#define ps_v0 vTex0
			#define ps_oC0 o
			#define ps_v1 vTex1
			#define ps_v2 pocVertexLight()

			void main()
			{
				ps_r0 = ps_v0.xxxx;
				if (any(lessThan(ps_r0.xyz, vec3(0.0)))) discard;
				// POC: UV diagnosis. fract of the XZ projection UV; one colour cycle
				// is one texture repeat. check_welt.js measures the grass period with it.
				if (uDebug == 1) {
					vec2 dbg = (ps_v0.yw - ps_c4.xy) / ps_c0.x;
					o = vec4(fract(dbg), 0.0, 1.0);
					return;
				}
				ps_r0.x = clamp(ps_v1.y, 0.0, 1.0);
				ps_r0.y = 1.0 / ps_c1.x;
				ps_r0.x = clamp(ps_r0.y * ps_r0.x, 0.0, 1.0);
				ps_r0.z = (ps_r0.x * ps_c8.z) + ps_c8.w;
				ps_r0.x = ps_r0.x * ps_r0.x;
				ps_r0.x = ps_r0.x * ps_r0.z;
				ps_r1.z = ps_v1.z;
				ps_r2.x = ps_v1.x;
				ps_r3.xyz = -ps_c4.xyx + ps_v0.ywy;
				ps_r3.w = ps_v0.z;
				ps_r0.z = 1.0 / ps_c0.x;
				ps_r4.xy = ps_r0.zz * -ps_r3.yw;
				ps_r5 = pocNormal(ps_s2, uMaterialRotation, ps_r4.xy);
				ps_r4.zw = ps_r5.xy + ps_c8.xx;
				ps_r5.xy = ps_r4.zw + ps_r4.zw;
				ps_r5.z = -ps_r5.x;
				ps_r2.yz = ps_r5.yz + ps_v1.yz;
				ps_r3.xy = ps_r0.zz * -ps_r3.xy;
				ps_r0.zw = ps_r0.zz * -ps_r3.zw;
				ps_r5 = pocNormal(ps_s2, uMaterialRotation, ps_r3.xy);
				ps_r3.zw = ps_r5.xy + ps_c8.xx;
				ps_r5.xy = ps_r3.zw + ps_r3.zw;
				ps_r5.z = -ps_r5.x;
				ps_r5.xz = ps_r5.zy + ps_v1.xz;
				ps_r5.y = ps_v1.y;
				ps_r6.xyz = abs(ps_v1.xyz) * abs(ps_v1.xyz);
				ps_r6.xyz = ps_r6.xyz * ps_r6.xyz;
				ps_r6.xyw = ps_r6.xyz * abs(ps_v1.xyz);
				ps_r1.w = ps_r6.y + ps_r6.x;
				ps_r1.w = (abs(ps_v1.z) * ps_r6.z) + ps_r1.w;
				ps_r1.w = 1.0 / ps_r1.w;
				ps_r6.xyz = ps_r1.www * ps_r6.xyw;
				ps_r5.xyz = ps_r5.xyz * ps_r6.yyy;
				ps_r2.xyz = (ps_r2.xyz * ps_r6.xxx) + ps_r5.xyz;
				ps_r7 = pocNormal(ps_s2, uMaterialRotation, ps_r0.zw);
				ps_r3.zw = ps_r7.xy + ps_c8.xx;
				ps_r7.xy = ps_r3.zw + ps_r3.zw;
				ps_r7.z = -ps_r7.x;
				ps_r1.xy = ps_r7.zy + ps_v1.xy;
				ps_r1.xyz = (ps_r1.xyz * ps_r6.zzz) + ps_r2.xyz;
				ps_r1.x = dot(ps_r1.xyz, ps_r1.xyz);
				ps_r1.x = inversesqrt(ps_r1.x);
				ps_r1.x = clamp(ps_r1.x * ps_r1.y, 0.0, 1.0);
				ps_r2.x = mix(ps_r1.x, ps_c7.x, ps_r0.x);
				ps_r0.x = ps_c1.x;
				ps_r0.x = ps_r0.x * ps_c7.y;
				ps_r1.x = clamp(pow(abs(ps_r2.x), ps_r0.x), 0.0, 1.0);
				ps_r0.x = ps_r1.x * ps_c2.x;
				ps_r0.x = clamp(ps_r0.y * ps_r0.x, 0.0, 1.0);
				ps_r0.y = (ps_r0.x * ps_c8.z) + ps_c8.w;
				ps_r0.x = ps_r0.x * ps_r0.x;
				ps_r0.x = ps_r0.x * ps_r0.y;
				ps_r0.x = ps_r0.x * ps_c2.x;
				ps_r2 = texture(ps_s0, uMaterialRotation * ps_r0.zw);
				ps_r7 = texture(ps_s0, uMaterialRotation * ps_r4.xy);
				ps_r8 = texture(ps_s0, uMaterialRotation * ps_r3.xy);
				ps_r3 = texture(ps_s1, ps_r3.xy);
				ps_r1.xzw = ps_r6.yyy * ps_r3.xyz;
				ps_r3.xyz = ps_r6.yyy * ps_r8.xyz;
				ps_r3.xyz = (ps_r7.xyz * ps_r6.xxx) + ps_r3.xyz;
				ps_r2.xyz = (ps_r2.xyz * ps_r6.zzz) + ps_r3.xyz;
				ps_r3 = texture(ps_s1, ps_r4.xy);
				ps_r4 = pocNormal(ps_s3, uOverlayRotation, ps_r4.xy);
				ps_r0.y = ps_r4.y + ps_c8.x;
				ps_r0.y = (ps_r0.y * ps_c8.y) + ps_v1.y;
				ps_r0.y = (ps_r0.y * ps_r6.x) + ps_r5.y;
				ps_r1.xzw = (ps_r3.xyz * ps_r6.xxx) + ps_r1.xzw;
				ps_r3 = texture(ps_s1, ps_r0.zw);
				ps_r4 = pocNormal(ps_s3, uOverlayRotation, ps_r0.zw);
				ps_r0.z = ps_r4.y + ps_c8.x;
				ps_r0.z = (ps_r0.z * ps_c8.y) + ps_v1.y;
				ps_r0.y = (ps_r0.z * ps_r6.z) + ps_r0.y;
				ps_r1.xzw = (ps_r3.xyz * ps_r6.zzz) + ps_r1.xzw;
				ps_r3.xyz = mix(ps_r2.xyz, ps_r1.xzw, ps_r0.xxx);
				ps_r2.x = mix(ps_r1.y, ps_r0.y, ps_r0.x);
				ps_r0.xyz = ps_c5.xyz;
				ps_r0.xyz = clamp((ps_r2.xxx * ps_c6.xyz) + ps_r0.xyz, vec3(0.0), vec3(1.0));
				ps_r0.xyz = ps_r0.xyz + ps_v2.xyz;
				ps_r0.xyz = ps_r3.xyz * ps_r0.xyz;
				ps_r1.xyz = ps_r0.xyz + ps_r0.xyz;
				ps_r2.y = ps_c8.y;
				ps_r0.xyz = (ps_r0.xyz * -ps_r2.yyy) + ps_c3.xyz;
				ps_oC0.xyz = ((ps_v1.www * ps_r0.xyz) + ps_r1.xyz) * uTint;
				// Keep the layer mask and radial fades per fragment. The painted
				// footprint varies over whole blocks, so the 33² grid suffices.
				float range = distance(vPosDisplay.xz, uLiveCenter);
				ps_oC0.w = dot(texture(Sampler_OpacityAlpha, vMaskUv), uMaskKanal);
				ps_oC0.w *= 1.0 - smoothstep(uLiveRadius - 1.2, uLiveRadius, range);
				ps_oC0.w *= ps_c4.w * vPainted;
				ps_oC0.w *= 1.0 - smoothstep(uLayerFade.x, uLayerFade.y, range);
			}
		`;
		const program = sceneProgram(vertex, fragment);
		if (!program) return false;
		state.liveProgram = program;

		const vsIndex = gl.getUniformBlockIndex(program, 'VSConstants');
		const psIndex = gl.getUniformBlockIndex(program, 'PSConstants');
		if (vsIndex === gl.INVALID_INDEX || psIndex === gl.INVALID_INDEX) {
			console.error('Live-Shader: Uniform-Bloecke fehlen');
			return false;
		}
		gl.uniformBlockBinding(program, vsIndex, 0);
		gl.uniformBlockBinding(program, psIndex, 1);
		state.liveVsUbo = gl.createBuffer();
		gl.bindBuffer(gl.UNIFORM_BUFFER, state.liveVsUbo);
		gl.bufferData(gl.UNIFORM_BUFFER, 32 * 16 + 2 * 16, gl.DYNAMIC_DRAW);
		state.livePsUbo = gl.createBuffer();
		gl.bindBuffer(gl.UNIFORM_BUFFER, state.livePsUbo);
		gl.bufferData(gl.UNIFORM_BUFFER, 7 * 16, gl.DYNAMIC_DRAW);
		state.liveVsBuffer = new ArrayBuffer(32 * 16 + 2 * 16);
		state.liveVsData = new Float32Array(state.liveVsBuffer, 0, 128);
		state.liveVsInt = new Int32Array(state.liveVsBuffer, 128 * 4, 8);
		state.livePsData = new Float32Array(28);

		state.liveLoc = {
			s0: gl.getUniformLocation(program, 'Sampler_ColorAndGloss'),
			s1: gl.getUniformLocation(program, 'Sampler_ColorAndGloss2'),
			s2: gl.getUniformLocation(program, 'Sampler_TSNormal'),
			s3: gl.getUniformLocation(program, 'Sampler_TSNormal2'),
			mask: gl.getUniformLocation(program, 'Sampler_OpacityAlpha'),
			maskKanal: gl.getUniformLocation(program, 'uMaskKanal'),
			tint: gl.getUniformLocation(program, 'uTint'),
			layerFade: gl.getUniformLocation(program, 'uLayerFade'),
			boundary: gl.getUniformLocation(program, 'uBoundary'),
			rot: gl.getUniformLocation(program, 'uMaterialRotation'),
			orot: gl.getUniformLocation(program, 'uOverlayRotation'),
			maskFlip: gl.getUniformLocation(program, 'uMaskFlip'),
			shadowNear: gl.getUniformLocation(program, 'uShadowNear'),
			shadowFar: gl.getUniformLocation(program, 'uShadowFar'),
			shadowNearMat: gl.getUniformLocation(program, 'uShadowNearMat'),
			shadowFarMat: gl.getUniformLocation(program, 'uShadowFarMat'),
			shadowParams: gl.getUniformLocation(program, 'uShadowParams'),
			shadowCenter: gl.getUniformLocation(program, 'uShadowCenter'),
			shadowOn: gl.getUniformLocation(program, 'uShadowOn'),
			shadowSingle: gl.getUniformLocation(program, 'uShadowSingle'),
			center: gl.getUniformLocation(program, 'uLiveCenter'),
			radius: gl.getUniformLocation(program, 'uLiveRadius'),
			debug: gl.getUniformLocation(program, 'uDebug'),
		};

		// Depth pre-pass: the radar terrain is a coarser mesh, so its depth would
		// win over the finer live surface in concave ground. The live geometry
		// writes its own nearest depth first (depth test off, far to near). The
		// vertex program reproduces the client VS's gl_Position dot order exactly,
		// so the later LEQUAL layer pass matches the pre-pass depth bit for bit.
		const depthVs = `#version 300 es
			layout(std140) uniform VSConstants {
				vec4 vs_uniforms_vec4[32];
				ivec4 vs_uniforms_ivec4[2];
			};
			layout(location = 0) in vec3 aPos;
			void main() {
				vec4 v = vec4(aPos, 1.0);
				gl_Position = vec4(dot(v, vs_uniforms_vec4[0]), dot(v, vs_uniforms_vec4[1]),
					dot(v, vs_uniforms_vec4[2]), dot(v, vs_uniforms_vec4[3]));
			}`;
		const depthFs = `#version 300 es
			precision highp float;
			out vec4 o;
			void main() { o = vec4(0.0); }`;
		state.liveDepthProgram = sceneProgram(depthVs, depthFs);
		if (!state.liveDepthProgram) return false;
		const depthVsIndex = gl.getUniformBlockIndex(state.liveDepthProgram, 'VSConstants');
		gl.uniformBlockBinding(state.liveDepthProgram, depthVsIndex, 0);

		// The tier debug multiplies albedo by a tint; without a debug run the
		// multiplier must stay neutral (a never-set vec3 is black).
		gl.useProgram(program);
		gl.uniform3f(state.liveLoc.tint, 1, 1, 1);
		gl.useProgram(state.liveDepthProgram);
		state.liveFlatNormal = makeFlatNormalTexture();
		state.liveWhite = makeWhiteTexture();
		return true;
	}

	// The far tier: the block's own heightfield (33x33 lattice, every FAR_STEP-th
	// line) with the client's base material grid. One draw call per block, no
	// layer triangles, no masks, no native mip chains. The material of a cell
	// picks its layer in the compressed 128^2 texture array, so the whole block
	// needs a single texture binding set.
	function setupLiveFarShader() {
		const gl = state.gl;
		const vertex = `#version 300 es
			precision highp float;
			layout(std140) uniform VSConstants {
				vec4 vs_uniforms_vec4[32];
				ivec4 vs_uniforms_ivec4[2];
			};
			layout(location = 0) in vec3 aPos;
			layout(location = 1) in vec3 aNormal;
			layout(location = 2) in vec2 aGrid;
			out vec2 vGrid;
			out vec3 vWorld;
			out vec3 vNormal;
			out vec3 vDisplay;
			out float vFog;
			void main() {
				vec4 v = vec4(aPos, 1.0);
				gl_Position = vec4(dot(v, vs_uniforms_vec4[0]), dot(v, vs_uniforms_vec4[1]),
					dot(v, vs_uniforms_vec4[2]), dot(v, vs_uniforms_vec4[3]));
				vec3 world = vec3(dot(v, vs_uniforms_vec4[4]), dot(v, vs_uniforms_vec4[5]),
					dot(v, vs_uniforms_vec4[6]));
				vec4 n = vec4(aNormal, 0.0);
				vNormal = normalize(vec3(dot(n, vs_uniforms_vec4[7]),
					dot(n, vs_uniforms_vec4[8]), dot(n, vs_uniforms_vec4[9])));
				vWorld = world;
				vDisplay = aPos;
				vGrid = aGrid;
				float dist = distance(world, vs_uniforms_vec4[10].xyz);
				vFog = clamp((dist - vs_uniforms_vec4[11].x) / vs_uniforms_vec4[12].x, 0.0, 1.0);
			}`;
		const fragment = `#version 300 es
			precision highp float;
			precision highp int;
			uniform highp sampler2D uIndex;
			uniform highp sampler2D uFarPalette;
			uniform highp sampler2D uCoverage;
			uniform highp sampler2D uMaterial;
			uniform highp sampler2DArray uMap0;
			uniform highp sampler2DArray uMap1;
			uniform highp sampler2DArray uMap2;
			uniform highp sampler2DArray uMap3;
			uniform vec3 uAmbient;
			uniform vec3 uSun;
			uniform vec3 uHemi;
			uniform vec3 uLight;
			uniform vec3 uFogColor;
			uniform float uAlpha;
			uniform vec2 uLiveCenter;
			uniform float uLiveRadius;
			uniform int uDebug;
			uniform float uCoverageWeight;
			uniform vec3 uTint;
			in vec2 vGrid;
			in vec3 vWorld;
			in vec3 vNormal;
			in vec3 vDisplay;
			in float vFog;
			out vec4 o;
			void main() {
				ivec2 cell = clamp(ivec2(floor(vGrid * 32.0)), ivec2(0), ivec2(31));
				ivec2 fein = clamp(ivec2(floor(vGrid * 128.0)), ivec2(0), ivec2(127));
				int slot = int(texelFetch(uIndex, fein, 0).r * 255.0 + 0.5);
				vec4 row = texelFetch(uFarPalette, ivec2(slot, 0), 0);
				int layer = int(row.x * 0.25);
				int group = int(row.x + 0.5) - layer * 4;
				vec2 uv = -vWorld.xz / row.y;
				uv = vec2(row.z * uv.x - row.w * uv.y, row.w * uv.x + row.z * uv.y);
				vec3 albedo;
				if (group == 0) albedo = texture(uMap0, vec3(uv, float(layer))).rgb;
				else if (group == 1) albedo = texture(uMap1, vec3(uv, float(layer))).rgb;
				else if (group == 2) albedo = texture(uMap2, vec3(uv, float(layer))).rgb;
				else albedo = texture(uMap3, vec3(uv, float(layer))).rgb;
				float cover = float(texelFetch(uCoverage, cell, 0).r) / 255.0;
				if (uDebug == 1) {
					// Palette slot as colour: where a neighbouring block picks a
					// different material, the hue jumps.
					o = vec4(fract(vec3(float(slot) * 0.137, float(slot) * 0.311,
						float(slot) * 0.573)), 1.0);
					return;
				}
				if (uDebug == 2) { o = vec4(vec3(cover), 1.0); return; }
				if (uDebug == 3) { o = vec4(fract(uv), 0.0, 1.0); return; }
				if (uDebug == 4) { o = vec4(0.5, 0.5, 0.5, 1.0); return; }
				float ndl = clamp(dot(normalize(vNormal), -uLight), 0.0, 1.0);
				vec3 lit = clamp(ndl * uSun + uAmbient + uHemi * normalize(vNormal).y,
					vec3(0.0), vec3(1.0)) * albedo;
				vec3 color = lit + lit;
				// Same soft edge to the radar as the layer pass has.
				float edge = 1.0 - smoothstep(uLiveRadius - 1.2, uLiveRadius,
					distance(vDisplay.xz, uLiveCenter));
				// Where the layers cover nothing (water, exported gaps) the radar
				// image stays: the far tier is no water renderer and no inventing.
				// Partial masks (a block whose masks never reach 255) must not let the
				// radar bleed through the whole block; only cells without any layer
				// coverage stay open.
				float alpha = mix(1.0, smoothstep(0.04, 0.5, cover), uCoverageWeight);
				o = vec4(vFog * uFogColor + (1.0 - vFog) * color * uTint, uAlpha * edge * alpha);
			}`;
		const program = sceneProgram(vertex, fragment);
		if (!program) return false;
		state.liveFarProgram = program;
		const vsIndex = gl.getUniformBlockIndex(program, 'VSConstants');
		if (vsIndex !== gl.INVALID_INDEX) gl.uniformBlockBinding(program, vsIndex, 0);
		state.liveFarLoc = {
			index: gl.getUniformLocation(program, 'uIndex'),
			palette: gl.getUniformLocation(program, 'uFarPalette'),
			coverage: gl.getUniformLocation(program, 'uCoverage'),
			material: gl.getUniformLocation(program, 'uMaterial'),
			map0: gl.getUniformLocation(program, 'uMap0'),
			map1: gl.getUniformLocation(program, 'uMap1'),
			map2: gl.getUniformLocation(program, 'uMap2'),
			map3: gl.getUniformLocation(program, 'uMap3'),
			ambient: gl.getUniformLocation(program, 'uAmbient'),
			sun: gl.getUniformLocation(program, 'uSun'),
			hemi: gl.getUniformLocation(program, 'uHemi'),
			light: gl.getUniformLocation(program, 'uLight'),
			fogColor: gl.getUniformLocation(program, 'uFogColor'),
			alpha: gl.getUniformLocation(program, 'uAlpha'),
			center: gl.getUniformLocation(program, 'uLiveCenter'),
			radius: gl.getUniformLocation(program, 'uLiveRadius'),
			debug: gl.getUniformLocation(program, 'uDebug'),
			coverWeight: gl.getUniformLocation(program, 'uCoverageWeight'),
			tint: gl.getUniformLocation(program, 'uTint'),
		};
		gl.useProgram(program);
		gl.uniform3f(state.liveFarLoc.tint, 1, 1, 1);
		return true;
	}

	function makeFlatNormalTexture() {
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE,
			new Uint8Array([128, 128, 255, 255]));
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		return texture;
	}

	function makeWhiteTexture() {
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D, texture);
		gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE,
			new Uint8Array([255, 255, 255, 255]));
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		return texture;
	}

	function sceneProgram(vertex, fragment) {
		const gl = state.gl;
		const compile = (type, source) => {
			const shader = gl.createShader(type);
			gl.shaderSource(shader, source);
			gl.compileShader(shader);
			if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
				console.error(gl.getShaderInfoLog(shader));
				return null;
			}
			return shader;
		};
		const vs = compile(gl.VERTEX_SHADER, vertex);
		const fs = compile(gl.FRAGMENT_SHADER, fragment);
		if (!vs || !fs) return null;
		const program = gl.createProgram();
		gl.attachShader(program, vs);
		gl.attachShader(program, fs);
		gl.linkProgram(program);
		if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
			console.error(gl.getProgramInfoLog(program));
			return null;
		}
		return program;
	}

	function setupObjekteShader() {
		const gl = state.gl;
		const vertex = `#version 300 es
			in vec3 aPos; in vec3 aNormal; in vec2 aUV; in vec2 aRepeat;
			in float aLayer; in float aSet; in vec4 aTint;
			in float aLayer2; in vec2 aRepeat2;
			in vec4 aTangent; in vec4 aNormalSlot;
			in vec3 aOrigin; in vec4 aRotation; in vec3 aScale;
			uniform mat4 uMVP; uniform vec3 uEye;
			out vec3 vNormal; out vec2 vUV; out vec2 vRepeat; out vec3 vTint;
			out vec2 vRepeat2; out float vDist; out vec3 vTangent; out vec2 vNormalRepeat;
			flat out float vHanded; flat out float vNormalLayer;
			flat out float vLayer; flat out float vSet; flat out float vLayer2; out vec3 vPos;
			vec3 rotate(vec3 v) {
				vec3 q = aRotation.xyz;
				return v + 2.0 * cross(q, cross(q, v) + aRotation.w * v);
			}
			void main() {
				vec3 pos = aOrigin + rotate(aPos * aScale);
				vNormal = rotate(aNormal / max(abs(aScale), vec3(0.0001)));
				// The client's tangent frame rotates with the instance like the
				// normal. A tangential direction follows the forward transform
				// (no inverse scale); the fragment shader removes the part that
				// a non-uniform scale pushes out of the surface.
				vTangent = rotate(aTangent.xyz);
				vHanded = aTangent.w < 0.0 ? -1.0 : 1.0;
				vNormalLayer = aNormalSlot.x + aNormalSlot.y * 256.0;
				vNormalRepeat = max(aNormalSlot.zw, vec2(1.0));
				vUV = aUV; vRepeat = aRepeat; vTint = aTint.rgb; vPos = pos;
				vRepeat2 = aRepeat2;
				vDist = distance(pos, uEye); vLayer = aLayer; vSet = aSet; vLayer2 = aLayer2;
				gl_Position = uMVP * vec4(pos, 1.0);
			}`;
		// The sRGB arrays return linear albedo; apply tint and light there,
		// then encode for the canvas and mix with the radar terrain's fog.
		// A non-square albedo is tiled into its square layer, so the layer holds
		// `repeat` copies; dividing the UV by it maps one copy to one UV unit.
		// The second colour (client property 0x0BB9) is sampled with the SAME
		// UV0, through its own tiling and a global scale: the client multiplies
		// it with the albedo (`ps_r1.xyz * ps_r2.xyz`, Bericht §3.1). `uZweitfarbeSkala`
		// 0.5 against 1.0 is the open question of the UV parameter (Bericht §5.1)
		// and is decided at the image, never guessed.
		const fragment = `#version 300 es
			precision highp float;
			in vec3 vNormal; in vec2 vUV; in vec2 vRepeat; in vec3 vTint;
			in vec2 vRepeat2; in vec3 vTangent; in vec2 vNormalRepeat;
			in float vDist; flat in float vLayer; flat in float vSet; flat in float vLayer2; in vec3 vPos;
			flat in float vHanded; flat in float vNormalLayer;
			uniform highp sampler2DArray uAlbedo;
			uniform highp sampler2DArray uAlbedoPlant;
			uniform highp sampler2DArray uZweiteFarbe;
			uniform highp sampler2DArray uNormale;
			uniform float uNormalAn;
			uniform float uNormalFlip;
			uniform float uZweitfarbeSkala;
			uniform float uZweitfarbeAn;
			uniform vec3 uLight; uniform float uFogNear; uniform float uFogFar;
			uniform vec3 uAmbient; uniform vec3 uSun; uniform vec3 uHemi;
			uniform float uTwoSided;
			uniform vec4 uWater; uniform float uWaterOn;
			uniform highp sampler2D uShadowNear; uniform highp sampler2D uShadowFar;
			uniform mat4 uShadowNearMat; uniform mat4 uShadowFarMat;
			uniform vec4 uShadowParams; uniform vec3 uShadowCenter; uniform float uShadowOn; uniform float uShadowSingle;
			out vec4 outColor;
			float shadowTap(highp sampler2D map, mat4 matrix, vec3 p, vec3 n, float texel) {
				// 3x3 PCF at the map's own texel size (see the terrain program).
				vec3 sp = p + n * texel * 1.5;
				vec4 lp = matrix * vec4(sp, 1.0);
				vec3 s = lp.xyz * 0.5 + 0.5;
				if (s.x < 0.0 || s.x > 1.0 || s.y < 0.0 || s.y > 1.0 || s.z > 1.0) return 1.0;
				const float bias = 0.0005;
				// UV tap step = one texel = 1/size; the argument is the world size.
				vec2 step = vec2(1.0 / float(textureSize(map, 0).x));
				float sum = 0.0;
				for (int i = -1; i <= 1; i += 1) {
					for (int j = -1; j <= 1; j += 1) {
						float d = texture(map, s.xy + vec2(float(i), float(j)) * step).r;
						sum += (d + bias >= s.z) ? 1.0 : 0.0;
					}
				}
				return sum / 9.0;
			}
			float shadowFactor(vec3 p, vec3 n) {
				if (uShadowOn < 0.5) return 1.0;
				float f = shadowTap(uShadowNear, uShadowNearMat, p, n, uShadowParams.z);
				if (uShadowSingle < 0.5) {
					float d = distance(p.xz, uShadowCenter.xz);
					f = mix(f, shadowTap(uShadowFar, uShadowFarMat, p, n, uShadowParams.w),
						smoothstep(uShadowParams.x * 0.32, uShadowParams.x * 0.48, d));
				}
				return f;
			}
			void main() {
				bool cutout = vLayer < 0.0;
				float layer = cutout ? -1.0 - vLayer : vLayer;
				vec2 uv = vUV / max(vRepeat, vec2(1.0));
				vec4 texel = vSet > 0.5
					? texture(uAlbedoPlant, vec3(uv, layer))
					: texture(uAlbedo, vec3(uv, layer));
				if (cutout && texel.a < 0.5) discard;
				// Tangent-space normal map (client 2B000771/2B000700 PS 01: the
				// TSNormal sample is unpacked with 2*(n-0.5) and rotated into
				// the frame before N·L). The frame is the client's per-vertex
				// tangent (offset 36 of the mesh, int8 here) and its handedness
				// (from the second tangent at offset 48, which flips per UV
				// island); the base normal stays the renderer's geometric one,
				// so ?normalen=0 is exactly the previous picture. The map is
				// sampled with the albedo's UV0 through its own tiling and its
				// own LINEAR array. ?normalflip=1 turns the map's green axis
				// around; that single bit is decided at the image.
				vec3 normal = normalize(vNormal);
				if (uNormalAn > 0.5) {
					vec3 tangent = vTangent - normal * dot(normal, vTangent);
					if (dot(tangent, tangent) < 0.25) {
						// A stage without a client frame (far cards, a few
						// degenerate vertices): any perpendicular axis is as
						// good, and layer 0 is flat, so nothing is invented.
						tangent = cross(normal, abs(normal.y) < 0.9
							? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0));
					}
					tangent = normalize(tangent);
					vec3 bitangent = cross(normal, tangent) * vHanded;
					vec2 nuv = vUV / max(vNormalRepeat, vec2(1.0));
					vec3 mapped = texture(uNormale, vec3(nuv, vNormalLayer)).xyz * 2.0 - 1.0;
					mapped.y *= uNormalFlip;
					normal = normalize(tangent * mapped.x + bitangent * mapped.y
						+ normal * mapped.z);
				}
				float d = dot(normal, uLight);
				if (cutout || uTwoSided > 0.5) d = abs(d);
				d = max(d, 0.0);
				d *= shadowFactor(vPos, normal);
				// Full tint multiplication measured best against the painted
				// radar (ΔE 9.5/22.8/11.5 per house, vs 12.8/25.2/16.5 for a
				// half lerp and 12.1/24.6/15.5 for tint on the ambient term).
				// Second colour: the same UV0 through its own tiling, multiplied
				// with the albedo (client 2B000771 PS 01: ps_r1.xyz * ps_r2.xyz).
				// ?zweitefarbe=0.5|1.0 moves the UV parameter that stays open
				// (Bericht §5.1); the switch decides it at the image.
				vec2 uv2 = vUV / max(vRepeat2, vec2(1.0)) * uZweitfarbeSkala;
				vec3 zweit = uZweitfarbeAn > 0.5
					? texture(uZweiteFarbe, vec3(uv2, vLayer2)).rgb
					: vec3(1.0);
				// Water: the flat surface colour of an untextured water material
				// replaces the albedo; the client's water shader has overbright
				// 1.0 (the terrain/object pass doubles the colour below), so
				// water skips that 2x.
				vec3 albedo = uWaterOn > 0.5 ? uWater.rgb : (texel.rgb * zweit * vTint);
				// Client form: ambient + hemispheric (weighted by normal.y) +
				// N.L * directional light, then the 2x before sRGB. The earlier
				// 0.55 + 0.6 * d + 0.015 was a fit without the record's values.
				vec3 beleuchtung = clamp(uAmbient + uHemi * normal.y + d * uSun,
					vec3(0.0), vec3(1.0));
				vec3 lit = albedo * beleuchtung;
				lit = lit * (vec3(2.0) - vec3(uWaterOn));
				vec3 srgb = mix(12.92 * lit, 1.055 * pow(lit, vec3(1.0 / 2.4)) - 0.055,
				                step(vec3(0.0031308), lit));
				float fog = smoothstep(uFogNear, uFogFar, vDist);
				outColor = vec4(mix(srgb, vec3(0.09, 0.078, 0.059), fog),
				                uWaterOn > 0.5 ? uWater.a : 1.0);
			}`;
		const program = sceneProgram(vertex, fragment);
		if (!program) return false;
		const loc = {
			pos: gl.getAttribLocation(program, 'aPos'),
			normal: gl.getAttribLocation(program, 'aNormal'),
			uv: gl.getAttribLocation(program, 'aUV'),
			repeat: gl.getAttribLocation(program, 'aRepeat'),
			layer: gl.getAttribLocation(program, 'aLayer'),
			set: gl.getAttribLocation(program, 'aSet'),
			layer2: gl.getAttribLocation(program, 'aLayer2'),
			repeat2: gl.getAttribLocation(program, 'aRepeat2'),
			tangent: gl.getAttribLocation(program, 'aTangent'),
			normalSlot: gl.getAttribLocation(program, 'aNormalSlot'),
			tint: gl.getAttribLocation(program, 'aTint'),
			origin: gl.getAttribLocation(program, 'aOrigin'),
			rotation: gl.getAttribLocation(program, 'aRotation'),
			scale: gl.getAttribLocation(program, 'aScale'),
			mvp: gl.getUniformLocation(program, 'uMVP'),
			eye: gl.getUniformLocation(program, 'uEye'),
			light: gl.getUniformLocation(program, 'uLight'),
			ambient: gl.getUniformLocation(program, 'uAmbient'),
			sun: gl.getUniformLocation(program, 'uSun'),
			hemi: gl.getUniformLocation(program, 'uHemi'),
			fogNear: gl.getUniformLocation(program, 'uFogNear'),
			fogFar: gl.getUniformLocation(program, 'uFogFar'),
			center: gl.getUniformLocation(program, 'uLiveCenter'),
			radius: gl.getUniformLocation(program, 'uLiveRadius'),
			albedo: gl.getUniformLocation(program, 'uAlbedo'),
			albedoPlant: gl.getUniformLocation(program, 'uAlbedoPlant'),
			zweiteFarbe: gl.getUniformLocation(program, 'uZweiteFarbe'),
			normale: gl.getUniformLocation(program, 'uNormale'),
			normalAn: gl.getUniformLocation(program, 'uNormalAn'),
			normalFlip: gl.getUniformLocation(program, 'uNormalFlip'),
			zweitfarbeSkala: gl.getUniformLocation(program, 'uZweitfarbeSkala'),
			zweitfarbeAn: gl.getUniformLocation(program, 'uZweitfarbeAn'),
			twoSided: gl.getUniformLocation(program, 'uTwoSided'),
			water: gl.getUniformLocation(program, 'uWater'),
			waterOn: gl.getUniformLocation(program, 'uWaterOn'),
			shadowNear: gl.getUniformLocation(program, 'uShadowNear'),
			shadowFar: gl.getUniformLocation(program, 'uShadowFar'),
			shadowNearMat: gl.getUniformLocation(program, 'uShadowNearMat'),
			shadowFarMat: gl.getUniformLocation(program, 'uShadowFarMat'),
			shadowParams: gl.getUniformLocation(program, 'uShadowParams'),
			shadowCenter: gl.getUniformLocation(program, 'uShadowCenter'),
			shadowOn: gl.getUniformLocation(program, 'uShadowOn'),
			shadowSingle: gl.getUniformLocation(program, 'uShadowSingle'),
		};
		state.objekte.program = program;
		state.objekte.loc = loc;
		return true;
	}

	function setupShadow() {
		const gl = state.gl;
		const s = state.shadow;
		const vertex = `#version 300 es
			in vec3 aPos; in vec2 aUV; in vec2 aRepeat; in float aLayer; in float aSet;
			in vec3 aOrigin; in vec4 aRotation; in vec3 aScale;
			uniform mat4 uLightMVP;
			out vec2 vUV; out vec2 vRepeat; flat out float vLayer; flat out float vSet;
			vec3 rotate(vec3 v) {
				vec3 q = aRotation.xyz;
				return v + 2.0 * cross(q, cross(q, v) + aRotation.w * v);
			}
			void main() {
				vec3 pos = aOrigin + rotate(aPos * aScale);
				vUV = aUV; vRepeat = aRepeat; vLayer = aLayer; vSet = aSet;
				gl_Position = uLightMVP * vec4(pos, 1.0);
			}`;
		const fragment = `#version 300 es
			precision highp float;
			in vec2 vUV; in vec2 vRepeat; flat in float vLayer; flat in float vSet;
			uniform highp sampler2DArray uAlbedo;
			uniform highp sampler2DArray uAlbedoPlant;
			void main() {
				bool cutout = vLayer < 0.0;
				if (!cutout) return;
				float layer = -1.0 - vLayer;
				vec2 uv = vUV / max(vRepeat, vec2(1.0));
				vec4 texel = vSet > 0.5
					? texture(uAlbedoPlant, vec3(uv, layer))
					: texture(uAlbedo, vec3(uv, layer));
				if (texel.a < 0.5) discard;
			}`;
		const program = sceneProgram(vertex, fragment);
		if (!program) return false;
		s.program = program;
		s.loc = {
			pos: gl.getAttribLocation(program, 'aPos'),
			uv: gl.getAttribLocation(program, 'aUV'),
			repeat: gl.getAttribLocation(program, 'aRepeat'),
			layer: gl.getAttribLocation(program, 'aLayer'),
			set: gl.getAttribLocation(program, 'aSet'),
			origin: gl.getAttribLocation(program, 'aOrigin'),
			rotation: gl.getAttribLocation(program, 'aRotation'),
			scale: gl.getAttribLocation(program, 'aScale'),
			lightMVP: gl.getUniformLocation(program, 'uLightMVP'),
			albedo: gl.getUniformLocation(program, 'uAlbedo'),
			albedoPlant: gl.getUniformLocation(program, 'uAlbedoPlant'),
		};
		s.maps = [];
		s.matrices = [];
		s.centers = [];
		s.applied = [];
		for (let i = 0; i < s.cascades.length; i += 1) {
			const texture = gl.createTexture();
			gl.bindTexture(gl.TEXTURE_2D, texture);
			gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, s.size, s.size, 0,
				gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
			gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
			const fbo = gl.createFramebuffer();
			gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
			gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, texture, 0);
			gl.drawBuffers([gl.NONE]);
			gl.readBuffer(gl.NONE);
			gl.clearDepth(1);
			gl.clear(gl.DEPTH_BUFFER_BIT);
			if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) {
				console.warn('Schattenkarte konnte nicht angelegt werden.');
				gl.bindFramebuffer(gl.FRAMEBUFFER, null);
				return false;
			}
			s.maps.push({ texture, fbo });
			s.matrices.push(new Float32Array(16));
			s.centers.push(null);
			s.applied.push(0);
		}
		gl.bindFramebuffer(gl.FRAMEBUFFER, null);
		gl.bindTexture(gl.TEXTURE_2D, null);
		return true;
	}

	function shadowBatchData(index) {
		const s = state.shadow;
		let data = s.batchData.get(index);
		if (!data) {
			data = new Float32Array(16 * 10);
			s.batchData.set(index, data);
		}
		return data;
	}

	function renderShadowCascade(index, spec) {
		const started = performance.now();
		const gl = state.gl;
		const s = state.shadow;
		const o = state.objekte;
		const size = s.size;
		const extent = spec.extent;
		const texel = extent / size;
		const right = normalize(cross([0, 1, 0], LIGHT_DIR));
		const up = normalize(cross(LIGHT_DIR, right));
		const at = [cam.x, cam.y, cam.z];
		// Snap the centre to the light-space texel grid so the shadow edges do
		// not crawl while the camera moves.
		let cr = dot(at, right);
		let cu = dot(at, up);
		const cl = dot(at, LIGHT_DIR);
		cr = Math.round(cr / texel) * texel;
		cu = Math.round(cu / texel) * texel;
		const center = [
			right[0] * cr + up[0] * cu + LIGHT_DIR[0] * cl,
			right[1] * cr + up[1] * cu + LIGHT_DIR[1] * cl,
			right[2] * cr + up[2] * cu + LIGHT_DIR[2] * cl,
		];
		const distance = extent + 4;
		const lightEye = [
			center[0] + LIGHT_DIR[0] * distance,
			center[1] + LIGHT_DIR[1] * distance,
			center[2] + LIGHT_DIR[2] * distance,
		];
		const view = lookAt(lightEye, center, [0, 1, 0]);
		const proj = orthographic(-extent / 2, extent / 2, -extent / 2, extent / 2,
			0.1, 2 * extent + 8);
		const mvp = multiply(proj, view);

		const batches = s.batches;
		for (const batch of batches.values()) batch.count = 0;
		// Only casters around the current view can reach the visible ground.
		// A far camera sees farther, a close one does not need the whole ring.
		const reach = Math.min(extent * 0.5 + 2.5, cam.dist * 2 + 5);
		for (const block of o.blocks.values()) {
			if (!block.rows || !block.rows.length) continue;
			if (Math.hypot(block.x - center[0], block.z - center[2]) > reach + BLOCK) continue;
			for (const row of block.rows) {
				if (!(o.layerMask & (1 << row.kind))) continue;
				const dx = row.x - center[0];
				const dz = row.z - center[2];
				const limit = reach + row.radius;
				if (dx * dx + dz * dz > limit * limit) continue;
				const mesh = o.meshes.get(row.mesh);
				if (!mesh || !mesh.stages.length) continue;
				const level = row.stage ?? 0;
				const key = row.mesh * 8 + level;
				let batch = batches.get(key);
				if (!batch) {
					batch = { mesh, level, count: 0, data: shadowBatchData(key) };
					batches.set(key, batch);
				}
				if (batch.count * 10 + 10 > batch.data.length) {
					const next = new Float32Array(batch.data.length * 2);
					next.set(batch.data);
					batch.data = next;
					s.batchData.set(key, next);
				}
				batch.data.set(row.attrs, batch.count * 10);
				batch.count += 1;
			}
		}

		const map = s.maps[index];
		gl.bindFramebuffer(gl.FRAMEBUFFER, map.fbo);
		gl.viewport(0, 0, size, size);
		gl.clear(gl.DEPTH_BUFFER_BIT);
		gl.enable(gl.DEPTH_TEST);
		gl.depthMask(true);
		gl.disable(gl.BLEND);
		gl.disable(gl.CULL_FACE);
		gl.enable(gl.POLYGON_OFFSET_FILL);
		gl.polygonOffset(2, 4);
		gl.useProgram(s.program);
		gl.uniformMatrix4fv(s.loc.lightMVP, false, mvp);
		gl.uniform1i(s.loc.albedo, 0);
		gl.uniform1i(s.loc.albedoPlant, 1);
		gl.activeTexture(gl.TEXTURE0);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, o.textureArrays[0]?.texture || null);
		gl.activeTexture(gl.TEXTURE1);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY,
			(o.textureArrays[1] || o.textureArrays[0])?.texture || null);
		let draws = 0;
		let instances = 0;
		for (const batch of batches.values()) {
			if (!batch.count) continue;
			const mesh = batch.mesh;
			const level = batch.level;
			let stage = mesh.stages[level];
			if (!stage) {
				const fallback = loadedObjekteStage(mesh, level);
				stage = fallback >= 0 ? mesh.stages[fallback] : null;
			}
			if (!stage || !stage.shadowVao) continue;
			if (batch.count > mesh.capacity) {
				const capacity = 1 << Math.ceil(Math.log2(batch.count));
				gl.deleteBuffer(mesh.instanceBuffer);
				mesh.instanceBuffer = gl.createBuffer();
				gl.bindBuffer(gl.ARRAY_BUFFER, mesh.instanceBuffer);
				gl.bufferData(gl.ARRAY_BUFFER, capacity * 10 * 4, gl.DYNAMIC_DRAW);
				mesh.capacity = capacity;
				for (const other of mesh.stages) {
					if (!other) continue;
					bindObjekteInstances(other.vao, mesh.instanceBuffer);
					if (other.shadowVao) bindObjekteInstancesShadow(other.shadowVao, mesh.instanceBuffer);
				}
			}
			gl.bindBuffer(gl.ARRAY_BUFFER, mesh.instanceBuffer);
			gl.bufferSubData(gl.ARRAY_BUFFER, 0, batch.data, 0, batch.count * 10);
			gl.bindVertexArray(stage.shadowVao);
			gl.drawElementsInstanced(gl.TRIANGLES, stage.count, gl.UNSIGNED_INT, 0, batch.count);
			draws += 1;
			instances += batch.count;
		}
		gl.bindVertexArray(null);
		gl.disable(gl.POLYGON_OFFSET_FILL);
		gl.bindFramebuffer(gl.FRAMEBUFFER, null);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, null);
		s.matrices[index] = mvp;
		s.centers[index] = center;
		s.applied[index] = s.rev;
		s.draws = draws;
		s.instances = instances;
		s.lastDraws = draws;
		s.lastInstances = instances;
		s.updates += 1;
		s.lastUpdate = performance.now();
		s.passMs = +(s.lastUpdate - started).toFixed(2);
		s.ready = true;
	}

	function updateShadow() {
		const s = state.shadow;
		const o = state.objekte;
		if (!s.on || !s.program) return;
		if (!o.pool || !o.program || !o.meshes.size || !o.layerMask) return;
		const specs = s.count > 1 ? s.cascades : [s.cascades[s.active]];
		const now = performance.now();
		for (let i = 0; i < specs.length; i += 1) {
			const center = s.centers[i];
			const moved = !center
				|| Math.hypot(cam.x - center[0], cam.z - center[2]) > specs[i].refresh;
			// Streaming changes the map on many frames. One quiet moment or one
			// camera step is enough; the depth pass never runs every frame.
			const stale = s.applied[i] !== s.rev;
			if (!moved && !stale) continue;
			// Streaming changes the map on many frames. One refresh per second,
			// or one immediate step when the camera has moved far enough.
			if (!moved && now - (s.lastUpdate || 0) < 1000) return;
			renderShadowCascade(i, specs[i]);
			return;
		}
		s.draws = 0;
		s.instances = 0;
	}

	function eye() {
		if (flug.an) return flug.pos;
		const cp = Math.cos(cam.pitch);
		return [
			cam.x + cam.dist * Math.sin(cam.yaw) * cp,
			cam.y + cam.lift + cam.dist * Math.sin(cam.pitch),
			cam.z - cam.dist * Math.cos(cam.yaw) * cp,
		];
	}

	// Line of sight and rolled up vector of the flight camera. Positive pitch
	// looks up (the orbit rig uses the opposite sign), roll leans into the turn.
	function flugBasis() {
		const cp = Math.cos(flug.pitch);
		const forward = [
			-Math.sin(flug.yaw) * cp,
			Math.sin(flug.pitch),
			Math.cos(flug.yaw) * cp,
		];
		const right = normalize(cross([0, 1, 0], forward));
		const up = cross(forward, right);
		const c = Math.cos(flug.roll);
		const s = Math.sin(flug.roll);
		return {
			forward,
			right: [right[0] * c + up[0] * s, right[1] * c + up[1] * s, right[2] * c + up[2] * s],
			up: [up[0] * c - right[0] * s, up[1] * c - right[1] * s, up[2] * c - right[2] * s],
		};
	}

	// What the view matrix needs: eye, point ahead and up. One function for both
	// modes keeps the image and every ray (picking, occlusion) in agreement.
	function blick() {
		if (!flug.an) {
			return { eye: eye(), ziel: [cam.x, cam.y + cam.lift, cam.z], up: [0, 1, 0] };
		}
		const basis = flugBasis();
		return {
			eye: flug.pos,
			ziel: [
				flug.pos[0] + basis.forward[0],
				flug.pos[1] + basis.forward[1],
				flug.pos[2] + basis.forward[2],
			],
			up: basis.up,
		};
	}

	function cameraMatrices(width, height) {
		const sicht = blick();
		const view = lookAt(sicht.eye, sicht.ziel, sicht.up);
		const proj = perspective(45 * Math.PI / 180, width / Math.max(height, 1), 0.1, 300);
		return { view, proj, mvp: multiply(proj, view) };
	}

	// The same texture units and uniforms for the terrain and the object
	// program. One map is bound: its cascade's matrix, extent and texel size go
	// into both slots and into the fade window, so projection and shader
	// parameters always name the same cascade.
	function bindShadowUniforms(loc) {
		const gl = state.gl;
		const s = state.shadow;
		const active = s.on && s.ready && s.maps.length > 0 && state.objekte.layerMask !== 0;
		const near = s.maps[0];
		const far = s.count > 1 ? (s.maps[1] || s.maps[0]) : s.maps[0];
		gl.uniform1i(loc.shadowNear, 4);
		gl.uniform1i(loc.shadowFar, 5);
		gl.activeTexture(gl.TEXTURE4);
		gl.bindTexture(gl.TEXTURE_2D, active ? near.texture : null);
		gl.activeTexture(gl.TEXTURE5);
		gl.bindTexture(gl.TEXTURE_2D, active ? far.texture : null);
		const spec = s.count > 1 ? s.cascades[0] : s.cascades[s.active];
		const farSpec = s.count > 1 ? s.cascades[1] : spec;
		gl.uniformMatrix4fv(loc.shadowNearMat, false, s.matrices[0]);
		gl.uniformMatrix4fv(loc.shadowFarMat, false,
			s.count > 1 ? s.matrices[1] : s.matrices[0]);
		gl.uniform4f(loc.shadowParams, spec.extent, farSpec.extent,
			spec.extent / s.size, farSpec.extent / s.size);
		gl.uniform3fv(loc.shadowCenter, s.centers[0] || [0, 0, 0]);
		gl.uniform1f(loc.shadowOn, active ? 1 : 0);
		gl.uniform1f(loc.shadowSingle, s.count > 1 ? 0 : 1);
	}

	function render() {
		const gl = state.gl;
		const width = el.szene.clientWidth;
		const height = el.szene.clientHeight;
		const dpr = Math.min(window.devicePixelRatio || 1, 2);
		const pixelW = Math.max(1, Math.round(width * dpr));
		const pixelH = Math.max(1, Math.round(height * dpr));
		if (el.szene.width !== pixelW || el.szene.height !== pixelH) {
			el.szene.width = pixelW;
			el.szene.height = pixelH;
		}
		gl.clearColor(0, 0, 0, 0);
		gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
		// Tile uploads run before the frame's own program and viewport are set:
		// sharpening draws into an offscreen target and changes both.
		const eyePos = eye();
		flushUploads();
		updateGround(eyePos);
		updateLive();
		updateShadow();
		gl.bindVertexArray(null);
		gl.viewport(0, 0, pixelW, pixelH);
		gl.enable(gl.DEPTH_TEST);
		gl.disable(gl.CULL_FACE);
		gl.useProgram(state.program);
		bindRadarBoundary(state.loc);
		const { mvp } = cameraMatrices(pixelW, pixelH);
		state.lastMVP = mvp;
		gl.uniformMatrix4fv(state.loc.mvp, false, mvp);
		const light = LIGHT_DIR;
		gl.uniform3fv(state.loc.eye, eyePos);
		gl.uniform3fv(state.loc.light, light);
		gl.uniform3fv(state.loc.ambient, AMBIENT);
		gl.uniform3fv(state.loc.sun, SUN);
		gl.uniform3fv(state.loc.hemi, SKY.hemisphaereDifferenz);
		gl.uniform1i(state.loc.tex, 0);
		gl.uniform1i(state.loc.radarEdges, 1);
		gl.uniform1f(state.loc.radarFrame, state.frames);
		gl.activeTexture(gl.TEXTURE1);
		gl.bindTexture(gl.TEXTURE_2D, state.radarEdges);
		const ground = state.ground;
		const groundFade = ground?.loaded && state.groundMode === 'bake' && !state.liveOn ? 1 : 0;
		const groundTextures = groundFade ? ground : state.emptyGround;
		gl.uniform1i(state.loc.ground, 2);
		gl.uniform1i(state.loc.groundRing, 6);
		gl.uniform1i(state.loc.groundMask, 3);
		gl.uniform1i(state.loc.groundEdge, 7);
		gl.uniform1i(state.loc.groundFar, 8);
		gl.uniform1i(state.loc.groundHasFar, ground?.hasFar ? 1 : 0);
		const range = ground?.far.fade || [GROUND_NEAR, GROUND_FAR];
		gl.uniform2f(state.loc.groundFarRange, range[0], range[1]);
		const coreRange = ground?.core.fade || range;
		const ringRange = ground?.ring.fade || range;
		gl.uniform4f(state.loc.groundDetailRanges, coreRange[0], coreRange[1], ringRange[0], ringRange[1]);
		gl.uniform2f(state.loc.groundOrigin, ground?.x ?? 0, ground?.z ?? 0);
		gl.uniform2f(state.loc.groundSize, ground?.width ?? 1, ground?.height ?? 1);
		gl.activeTexture(gl.TEXTURE2);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, groundTextures.core.texture);
		gl.activeTexture(gl.TEXTURE3);
		gl.bindTexture(gl.TEXTURE_2D, groundTextures.mask);
		gl.activeTexture(gl.TEXTURE6);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, groundTextures.ring.texture);
		gl.activeTexture(gl.TEXTURE7);
		gl.bindTexture(gl.TEXTURE_2D, groundTextures.edge);
		gl.activeTexture(gl.TEXTURE8);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, groundTextures.far.texture);
		// Where a radar tile has no data (alpha 0), the flat ground colour shows
		// instead of black.
		gl.uniform3f(state.loc.land, 92 / 255, 96 / 255, 62 / 255);
		gl.uniform1f(state.loc.fogNear, FOG_NEAR);
		gl.uniform1f(state.loc.fogFar, FOG_FAR);
		bindShadowUniforms(state.loc);
		gl.activeTexture(gl.TEXTURE0);
		let missing = 0;
		let missingNear = 0;
		let draws = 0;
		let groundDraws = 0;
		let groundWeight = 0;
		gl.uniform1f(state.loc.groundFade, groundWeight);
		const planes = frustumPlanes(mvp);
		for (const node of state.drawn) {
			const mesh = node.mesh;
			if (!mesh) continue;
			const size = nodeBlocks(node.level) * BLOCK;
			const west = ORIGIN[0] + node.nx * size;
			const south = ORIGIN[1] + node.ny * size;
			// Fully fogged ground needs no draw call: the ring beyond the fog is
			// loaded, not painted.
			const nearest = rectDistance(west, south, size, eyePos[0], eyePos[2]);
			if (nearest > FOG_FAR - 0.5) continue;
			if (!inFrustum(planes, west, mesh.yMin, south, west + size, mesh.yMax, south + size)) continue;
			const dy = Math.max(mesh.yMin - eyePos[1], eyePos[1] - mesh.yMax, 0);
			const nextGroundWeight = groundFade && nearest * nearest + dy * dy < range[1] ** 2
				&& west < ground.x + ground.width * BLOCK && west + size > ground.x
				&& south < ground.z + ground.height * BLOCK && south + size > ground.z ? groundFade : 0;
			if (nextGroundWeight) groundDraws += 1;
			if (nextGroundWeight !== groundWeight) {
				gl.uniform1f(state.loc.groundFade, nextGroundWeight);
				groundWeight = nextGroundWeight;
			}
			const blocks = nodeBlocks(node.level) * nodeBlocks(node.level);
			const tex = nodeTexture(node);
			const texId = tex ? tex.texture : 0;
			if (node.texId !== texId) {
				if (node.texId !== undefined) state.counters.texSwaps += 1;
				node.texId = texId;
			}
			node.missing = !tex;
			if (node.covered === undefined) node.covered = nodeCovered(node.level, node.nx, node.ny);
			gl.uniform3f(state.loc.uvRect, tex ? tex.u0 : 0, tex ? tex.v0 : 0, tex ? tex.w : 1);
			gl.uniform1i(state.loc.radarRow, tex ? tex.radarRow : 0);
			gl.uniform4fv(state.loc.radarStart, tex ? tex.radarStart : NO_RADAR_MATCH);
			gl.bindVertexArray(mesh.vao);
			if (tex) {
				gl.bindTexture(gl.TEXTURE_2D, tex.texture);
			} else {
				gl.bindTexture(gl.TEXTURE_2D, state.land);
				if (node.covered) {
					missing += blocks;
					if (node.level <= 1) missingNear += blocks;
				}
			}
			gl.drawElements(gl.TRIANGLES, mesh.count, gl.UNSIGNED_SHORT, 0);
			draws += 1;
		}
		gl.bindVertexArray(null);
		renderLive(planes, mvp, eyePos);
		renderDekals(mvp, eyePos, light);
		renderObjekte(planes, mvp, eyePos, light);
		renderBewuchs(planes, mvp, eyePos, light);
		state.missing = missing;
		state.missingNear = missingNear;
		state.draws = draws;
		state.groundDraws = groundDraws;
		if (!state.terrainReady && draws > 20 && !missing) state.terrainReady = true;
		const objekte = state.objekte;
		if (!objekte.firstCompleteMs && draws > 20 && !missing && objekte.draws > 0) {
			objekte.firstCompleteMs = performance.now() - (objekte.started || 0);
		}
		state.lastError = gl.getError();
		return mvp;
	}

	/* ---- ground frills (bewuchs) ---------------------------------------- */

	// Terrain-only decal receiver. Every exported texture group is loaded into
	// one small texture array; rows select their own layer. Object meshes remain
	// deliberately outside this receiver pass.
	function setupDekalShader() {
		const gl = state.gl;
		const vertex = `#version 300 es
			precision highp float;
			in vec3 aPosition; in vec3 aNormal; in vec2 aUV;
			uniform mat4 uMVP; uniform vec3 uLight; uniform vec3 uAmbient;
			uniform vec3 uSun; uniform vec3 uHemi; uniform vec3 uEye;
			uniform int uLayer;
			out vec2 vUV; out vec3 vLight; out float vDist; flat out int vLayer;
			void main() {
				vec3 n = normalize(aNormal);
				float d = abs(dot(n, normalize(uLight)));
				vLight = clamp(uAmbient + uHemi * n.y + d * uSun, vec3(0.0), vec3(1.0));
				vUV = aUV; vDist = distance(aPosition, uEye); vLayer = uLayer;
				gl_Position = uMVP * vec4(aPosition, 1.0);
			}`;
		const fragment = `#version 300 es
			precision highp float;
			in vec2 vUV; in vec3 vLight; in float vDist; flat in int vLayer;
			uniform highp sampler2DArray uTexture;
			out vec4 outColor;
			void main() {
				vec4 texel = texture(uTexture, vec3(vUV, float(vLayer)));
				if (texel.a <= 0.001) discard;
				vec3 lit = texel.rgb * vLight * 2.0;
				vec3 srgb = mix(12.92 * lit, 1.055 * pow(lit, vec3(1.0 / 2.4)) - 0.055,
					step(vec3(0.0031308), lit));
				float fog = smoothstep(24.0, 40.0, vDist);
				outColor = vec4(mix(srgb, vec3(0.09, 0.078, 0.059), fog), texel.a);
			}`;
		const program = sceneProgram(vertex, fragment);
		if (!program) return false;
		const b = state.dekals;
		b.program = program;
		b.loc = {
			mvp: gl.getUniformLocation(program, 'uMVP'),
			light: gl.getUniformLocation(program, 'uLight'),
			ambient: gl.getUniformLocation(program, 'uAmbient'),
			sun: gl.getUniformLocation(program, 'uSun'),
			hemi: gl.getUniformLocation(program, 'uHemi'),
			eye: gl.getUniformLocation(program, 'uEye'),
			texture: gl.getUniformLocation(program, 'uTexture'),
			layer: gl.getUniformLocation(program, 'uLayer'),
			biasSign: gl.getUniformLocation(program, 'uBiasSign'),
			position: gl.getAttribLocation(program, 'aPosition'),
			normal: gl.getAttribLocation(program, 'aNormal'),
			uv: gl.getAttribLocation(program, 'aUV'),
		};
		return true;
	}

	async function loadDekals() {
		const b = state.dekals;
		if (b.ready || !b.on) return;
		b.ready = true;
		try {
			const payload = await fetchTimeout('objekte/dekals.json', 30000).then((r) => {
					if (!r.ok) throw new Error('dekals.json HTTP ' + r.status);
					return r.json();
				});
			const rows = Array.isArray(payload) ? payload : payload.rows;
			const textureIds = Array.isArray(payload) ? ['40001317'] : payload.textures;
			b.rows = rows || [];
			const gl = state.gl;
			const loaded = await Promise.all((textureIds || []).map(async (did) => {
				try {
					const response = await fetchTimeout(
						`objekte/dekal-texturen/${did}.webp`, 30000);
					if (!response.ok) throw new Error(`HTTP ${response.status}`);
					return { did, bitmap: await createImageBitmap(await response.blob()) };
				} catch (error) {
					return { did, error: String(error && error.message || error) };
				}
			}));
			const available = loaded.filter((entry) => entry.bitmap);
			b.missingTextureIds = loaded.filter((entry) => !entry.bitmap)
				.map((entry) => `${entry.did}: ${entry.error}`);
			b.textureLayers = new Map(available.map((entry, index) => [entry.did, index]));
			for (const row of b.rows) {
				row.textureLayer = b.textureLayers.get(row.textur);
			}
			b.missingTextureRows = b.rows.filter((row) => row.textureLayer === undefined).length;
			b.missingGeometryRows = b.rows.filter((row) =>
				!row.p || !row.q || !row.s).length;
			if (!available.length) throw new Error('Keine Dekaltextur im Array auflösbar');
			b.texture = gl.createTexture();
			gl.bindTexture(gl.TEXTURE_2D_ARRAY, b.texture);
			gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
			gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
			const edge = 256;
			gl.texImage3D(gl.TEXTURE_2D_ARRAY, 0, gl.SRGB8_ALPHA8,
				edge, edge, available.length, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
			const canvas = document.createElement('canvas');
			canvas.width = edge; canvas.height = edge;
			const context = canvas.getContext('2d', { alpha: true });
			for (let layer = 0; layer < available.length; layer += 1) {
				const bitmap = available[layer].bitmap;
				context.clearRect(0, 0, edge, edge);
				const scale = Math.min(edge / bitmap.width, edge / bitmap.height);
				const width = bitmap.width * scale;
				const height = bitmap.height * scale;
				context.drawImage(bitmap, (edge - width) / 2, (edge - height) / 2,
					width, height);
				gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, layer,
					edge, edge, 1, gl.RGBA, gl.UNSIGNED_BYTE, canvas);
				bitmap.close();
			}
			gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER,
				gl.LINEAR_MIPMAP_LINEAR);
			gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
			gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.REPEAT);
			gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.REPEAT);
			gl.generateMipmap(gl.TEXTURE_2D_ARRAY);
			if (!setupDekalShader()) throw new Error('Dekal-Shader konnte nicht erstellt werden');
		} catch (error) {
			b.error = String(error && error.message || error);
		}
	}

	function rotateDekal(q, p) {
		const [w, x, y, z] = q;
		const tx = 2 * (y * p[2] - z * p[1]);
		const ty = 2 * (z * p[0] - x * p[2]);
		const tz = 2 * (x * p[1] - y * p[0]);
		return [
			p[0] + w * tx + y * tz - z * ty,
			p[1] + w * ty + z * tx - x * tz,
			p[2] + w * tz + x * ty - y * tx,
		];
	}

	function makeDekalGeometry(row) {
		const [sx, sy, sz] = row.s;
		const half = [sx / 2, sy / 2, sz / 2];
		// DAT positions, quaternion axes and OrthoScale are all client-space:
		// east, north, height. Keep receiver clipping and UVs there; only write
		// the final, normal-offset vertices in atlas space.
		const axesClient = [
			rotateDekal(row.q, [1, 0, 0]),
			rotateDekal(row.q, [0, 1, 0]),
			rotateDekal(row.q, [0, 0, 1]),
		];
		const centreClient = axesClient[1].map((v) => v * sy / 2);
		const cornersClient = [];
		for (const x of [-half[0], half[0]]) for (const y of [-half[1], half[1]]) {
			for (const z of [-half[2], half[2]]) {
				cornersClient.push([0, 1, 2].map((i) => centreClient[i]
					+ axesClient[0][i] * x + axesClient[1][i] * y
					+ axesClient[2][i] * z));
			}
		}
		const minEast = row.p[0] * 200 + Math.min(...cornersClient.map((p) => p[0]));
		const maxEast = row.p[0] * 200 + Math.max(...cornersClient.map((p) => p[0]));
		const minNorth = row.p[2] * 200 + Math.min(...cornersClient.map((p) => p[1]));
		const maxNorth = row.p[2] * 200 + Math.max(...cornersClient.map((p) => p[1]));
		// The heightfield is stored on the atlas grid; keep the volume and its
		// bounds in client units, converting only to address the grid cells.
		const minX = minEast / 200;
		const maxX = maxEast / 200;
		const minZ = minNorth / 200;
		const maxZ = maxNorth / 200;
		const centreBx = Math.floor(((minX + maxX) * 0.5 - ORIGIN[0]) / BLOCK);
		const centreBy = Math.floor(((minZ + maxZ) * 0.5 - ORIGIN[1]) / BLOCK);
		const node = cutAt(centreBx, centreBy);
		if (!node || !node.mesh) return null;
		const step = node.mesh.spacing;
		const span = nodeBlocks(node.level) * BLOCK;
		const nodeX = ORIGIN[0] + node.nx * span;
		const nodeZ = ORIGIN[1] + node.ny * span;
		const xStart = nodeX + Math.floor((minX - nodeX) / step) * step;
		const zStart = nodeZ + Math.floor((minZ - nodeZ) / step) * step;
		const xEnd = nodeX + Math.ceil((maxX - nodeX) / step) * step;
		const zEnd = nodeZ + Math.ceil((maxZ - nodeZ) / step) * step;
		const nx = Math.max(1, Math.round((xEnd - xStart) / step));
		const nz = Math.max(1, Math.round((zEnd - zStart) / step));
		const vertices = [];
		const indices = [];
		const sample = (east, north) => {
			const x = row.p[0] + east / 200;
			const z = row.p[2] + north / 200;
			const ground = drawnHeight(x, z);
			if (!Number.isFinite(ground)) return null;
			const client = [
				east,
				north,
				(ground - row.p[1]) * 400,
			];
			const delta = client.map((v, i) => v - centreClient[i]);
			const local = axesClient.map((axis) =>
				axis[0] * delta[0] + axis[1] * delta[1] + axis[2] * delta[2]);
			return { client, local };
		};
		const mixVertex = (a, b, t) => ({
			client: a.client.map((v, i) => v + (b.client[i] - v) * t),
			local: a.local.map((v, i) => v + (b.local[i] - v) * t),
		});
		const clip = (polygon, axis, bound, keepGreater) => {
			if (!polygon.length) return polygon;
			const out = [];
			let a = polygon[polygon.length - 1];
			let da = (keepGreater ? a.local[axis] - bound : bound - a.local[axis]);
			for (const b of polygon) {
				const db = (keepGreater ? b.local[axis] - bound : bound - b.local[axis]);
				const aInside = da >= -1e-7;
				const bInside = db >= -1e-7;
				if (aInside !== bInside) out.push(mixVertex(a, b, da / (da - db)));
				if (bInside) out.push(b);
				a = b;
				da = db;
			}
			return out;
		};
		const clientNormal = (a, b, c) => {
			const ab = b.map((v, i) => v - a[i]);
			const ac = c.map((v, i) => v - a[i]);
			let n = [
				ab[1] * ac[2] - ab[2] * ac[1],
				ab[2] * ac[0] - ab[0] * ac[2],
				ab[0] * ac[1] - ab[1] * ac[0],
			];
			if (n[2] < 0) n = n.map((v) => -v);
			const length = Math.hypot(...n) || 1;
			return n.map((v) => v / length);
		};
		const emit = (polygon, normal) => {
			for (let k = 1; k < polygon.length - 1; k += 1) {
				const tri = [polygon[0], polygon[k], polygon[k + 1]];
				const base = vertices.length / 8;
				for (const v of tri) {
					const client = v.client.map((value, i) => value + normal[i] * 0.008);
					const atlas = [
						row.p[0] + client[0] / 200,
						row.p[1] + client[2] / 400,
						row.p[2] + client[1] / 200,
					];
					let nAtlas = [normal[0] * 200, normal[2] * 400, normal[1] * 200];
					const nLength = Math.hypot(...nAtlas) || 1;
					nAtlas = nAtlas.map((value) => value / nLength);
					const uv = [0.5 + v.local[0] / sx, 0.5 + v.local[2] / sz];
					vertices.push(...atlas, ...nAtlas, ...uv);
				}
				indices.push(base, base + 1, base + 2);
			}
		};
		for (let j = 0; j < nz; j += 1) {
			for (let i = 0; i < nx; i += 1) {
				const x0 = xStart + step * i;
				const x1 = x0 + step;
				const z0 = zStart + step * j;
				const z1 = z0 + step;
				const quad = [
					sample((x0 - row.p[0]) * 200, (z0 - row.p[2]) * 200),
					sample((x1 - row.p[0]) * 200, (z0 - row.p[2]) * 200),
					sample((x1 - row.p[0]) * 200, (z1 - row.p[2]) * 200),
					sample((x0 - row.p[0]) * 200, (z1 - row.p[2]) * 200),
				];
				if (quad.some((v) => !v)) continue;
				for (const triangle of [[quad[0], quad[1], quad[2]],
					[quad[0], quad[2], quad[3]]]) {
					const normal = clientNormal(...triangle.map((v) => v.client));
					let polygon = triangle;
					for (let axis = 0; axis < 3 && polygon.length; axis += 1) {
						polygon = clip(polygon, axis, -half[axis], true);
						polygon = clip(polygon, axis, half[axis], false);
					}
					if (polygon.length >= 3) emit(polygon, normal);
				}
			}
		}
		if (!indices.length) return null;
		const lod = [];
		const bx0 = Math.floor((minX - ORIGIN[0]) / BLOCK);
		const bx1 = Math.floor((maxX - ORIGIN[0]) / BLOCK);
		const by0 = Math.floor((minZ - ORIGIN[1]) / BLOCK);
		const by1 = Math.floor((maxZ - ORIGIN[1]) / BLOCK);
		for (let by = by0; by <= by1; by += 1) for (let bx = bx0; bx <= bx1; bx += 1) {
			const node = nodeAtBlock(bx, by);
			lod.push(node ? `${node.level}:${node.nx}:${node.ny}` : 'missing');
		}
		return { vertices: new Float32Array(vertices), indices: new Uint32Array(indices),
			bounds: [minX, maxX, minZ, maxZ], triangles: indices.length / 3,
			lodKey: lod.join('|') };
	}

	function renderDekals(mvp, eyePos, light) {
		const b = state.dekals;
		b.draws = 0; b.triangles = 0;
		if (!b.on) return;
		if (!b.ready) { loadDekals(); return; }
		if (!b.texture || !b.program) return;
		const gl = state.gl;
		const loc = b.loc;
		gl.useProgram(b.program);
		gl.uniformMatrix4fv(loc.mvp, false, mvp);
		gl.uniform3fv(loc.eye, eyePos);
		gl.uniform3fv(loc.light, light);
		gl.uniform3fv(loc.ambient, AMBIENT);
		gl.uniform3fv(loc.sun, SUN);
		gl.uniform3fv(loc.hemi, SKY.hemisphaereDifferenz);
		gl.uniform1i(loc.texture, 0);
		gl.activeTexture(gl.TEXTURE0);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, b.texture);
		gl.enable(gl.DEPTH_TEST);
		gl.depthMask(true);
		gl.enable(gl.POLYGON_OFFSET_FILL);
		gl.polygonOffset(b.bias ? -1 : 1, 0);
		gl.enable(gl.BLEND);
		gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
		gl.disable(gl.CULL_FACE);
		const radius = Math.max(0, FOG_FAR - 2);
		const planes = frustumPlanes(mvp);
		for (const row of b.rows) {
			if (row.textureLayer === undefined) continue;
			if (!row.p || !row.q || !row.s) continue;
			if (row.region !== state.region) continue;
			if (Math.hypot(row.p[0] - eyePos[0], row.p[2] - eyePos[2]) > radius) continue;
			let geometry = b.cache.get(row.iid);
			if (geometry) {
				const [minX,maxX,minZ,maxZ] = geometry.bounds;
				const lod = [];
				const bx0 = Math.floor((minX - ORIGIN[0]) / BLOCK);
				const bx1 = Math.floor((maxX - ORIGIN[0]) / BLOCK);
				const by0 = Math.floor((minZ - ORIGIN[1]) / BLOCK);
				const by1 = Math.floor((maxZ - ORIGIN[1]) / BLOCK);
				for (let by = by0; by <= by1; by += 1) for (let bx = bx0; bx <= bx1; bx += 1) {
					const node = nodeAtBlock(bx, by);
					lod.push(node ? `${node.level}:${node.nx}:${node.ny}` : 'missing');
				}
				if (lod.join('|') !== geometry.lodKey) {
					gl.deleteVertexArray(geometry.vao);
					gl.deleteBuffer(geometry.ibo);
					gl.deleteBuffer(geometry.vbo);
					b.cache.delete(row.iid);
					geometry = undefined;
				}
			}
			if (geometry === undefined) {
				geometry = makeDekalGeometry(row);
				if (!geometry) {
					b.noSurface.add(row.iid);
					continue;
				}
				b.cache.set(row.iid, geometry);
				const vao = gl.createVertexArray();
				gl.bindVertexArray(vao);
				const vbo = gl.createBuffer();
				gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
				gl.bufferData(gl.ARRAY_BUFFER, geometry.vertices, gl.STATIC_DRAW);
				const stride = 32;
				gl.enableVertexAttribArray(loc.position);
				gl.vertexAttribPointer(loc.position, 3, gl.FLOAT, false, stride, 0);
				gl.enableVertexAttribArray(loc.normal);
				gl.vertexAttribPointer(loc.normal, 3, gl.FLOAT, false, stride, 12);
				gl.enableVertexAttribArray(loc.uv);
				gl.vertexAttribPointer(loc.uv, 2, gl.FLOAT, false, stride, 24);
				const ibo = gl.createBuffer();
				gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
				gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, geometry.indices, gl.STATIC_DRAW);
				gl.bindVertexArray(null);
				geometry.vao = vao; geometry.ibo = ibo; geometry.vbo = vbo;
				geometry.count = geometry.indices.length;
			}
			if (!geometry) continue;
			const [minX,maxX,minZ,maxZ] = geometry.bounds;
			if (!inFrustum(planes, minX, -1000, minZ, maxX, 1000, maxZ)) continue;
			gl.uniform1i(loc.layer, row.textureLayer);
			gl.bindVertexArray(geometry.vao);
			gl.drawElements(gl.TRIANGLES, geometry.count, gl.UNSIGNED_INT, 0);
			b.draws += 1; b.triangles += geometry.triangles;
		}
		gl.bindVertexArray(null);
		gl.disable(gl.BLEND);
		gl.disable(gl.POLYGON_OFFSET_FILL);
		gl.enable(gl.CULL_FACE);
	}

	// The client's frill pass as one instanced draw over the blocks in the
	// radius: two crossed quads per candidate, foot on the drawn ground, alpha
	// test against the atlas alpha and the same lighting as the ground.
	function frillWahl() {
		const params = new URLSearchParams(location.search);
		const out = { on: true, vertexAlpha: false, threshold: 0.6 };
		if (params.get('bewuchs') === '0') out.on = false;
		const alpha = params.get('alpha');
		if (alpha === 'vertex') out.vertexAlpha = true;
		else if (alpha && Number.isFinite(Number(alpha))) out.threshold = Number(alpha);
		return out;
	}

	function bewouchsStart() {
		if (state.bewuchs.started) return;
		const wahl = frillWahl();
		state.bewuchs.on = wahl.on;
		state.bewuchs.vertexAlpha = wahl.vertexAlpha;
		state.bewuchs.threshold = wahl.threshold;
		state.bewuchs.started = true;
		if (!setupBewuchsShader()) {
			state.bewuchs.error = 'shader';
			return;
		}
		loadBewuchsAtlanten().catch((exc) => {
			state.bewuchs.error = String(exc && exc.message || exc);
		});
	}

	async function loadBewuchsAtlanten() {
		const b = state.bewuchs;
		const meta = await fetchTimeout('bewuchs.json', 15000).then((r) => r.json());
		b.atlanten = meta.atlanten || [];
		const images = await Promise.all(b.atlanten.map((did) =>
			fetchTimeout('bewuchs/' + did + '.webp', 20000)
				.then((r) => {
					if (!r.ok) throw new Error('Atlas ' + did + ' HTTP ' + r.status);
					return r.blob();
				})
				.then((blob) => createImageBitmap(blob))));
		const gl = state.gl;
		const texture = gl.createTexture();
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
		// The atlas is authored in sRGB; upload it as an sRGB array so texture()
		// returns linear albedo, exactly like the object/terrain passes. With
		// RGBA8 the value was treated as linear and encoded twice, which made
		// the bushes brighter and bluer than the ground.
		gl.texImage3D(gl.TEXTURE_2D_ARRAY, 0, gl.SRGB8_ALPHA8, 1024, 1024,
			images.length, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
		for (let layer = 0; layer < images.length; layer += 1) {
			gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, layer, 1024, 1024, 1,
				gl.RGBA, gl.UNSIGNED_BYTE, images[layer]);
		}
		// No mipmap chain: alpha-tested blades lose their alpha in the lower
		// mips, so the 0,60 test erased distant tufts completely. LINEAR keeps
		// the blades at the price of a slight shimmer at grazing angles.
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
		gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, null);
		b.texture = texture;
		b.layers = images.length;
		b.bytes = images.length * 1024 * 1024 * 4;
		b.ready = true;
	}

	function setupBewuchsShader() {
		const gl = state.gl;
		const vertex = [
			'#version 300 es',
			'precision highp float;',
			'in vec3 aLocal; in vec2 aCorner;',
			'in vec3 aOrigin; in float aYaw; in vec2 aSize; in vec4 aUV; in float aLayer;',
			'in float aSeed;',
			'uniform mat4 uMVP; uniform vec3 uEye;',
			'out vec2 vUV; out vec3 vPos; out float vDist; out vec3 vNormal;',
			'flat out float vLayer; out float vSeed;',
			'void main() {',
			'  float c = cos(aYaw); float s = sin(aYaw);',
			'  vec3 p = vec3(aLocal.x * aSize.x, aLocal.y * aSize.y, aLocal.z * aSize.x);',
			'  vec3 q = vec3(c * p.x + s * p.z, p.y, -s * p.x + c * p.z);',
			'  vec3 n = vec3(aLocal.z, 0.0, -aLocal.x);',
			'  vNormal = normalize(vec3(c * n.x + s * n.z, 0.0, -s * n.x + c * n.z));',
			'  vec3 world = aOrigin + q;',
			'  vUV = aUV.xy + aCorner * (aUV.zw - aUV.xy);',
			'  vLayer = aLayer; vSeed = aSeed; vPos = world; vDist = distance(world, uEye);',
			'  gl_Position = uMVP * vec4(world, 1.0);',
			'}',
		].join('\n');
		const fragment = [
			'#version 300 es',
			'precision highp float;',
			'in vec2 vUV; in vec3 vPos; in float vDist; in vec3 vNormal;',
			'flat in float vLayer; in float vSeed;',
			'uniform highp sampler2DArray uAtlas;',
			'uniform float uThreshold; uniform int uVertexAlpha;',
			'uniform vec3 uLight; uniform vec3 uAmbient; uniform vec3 uSun; uniform vec3 uHemi;',
			'uniform float uFogNear; uniform float uFogFar;',
			'uniform float uFadeStart; uniform float uFadeEnd; uniform vec3 uEye;',
			'uniform float uRingWidth; uniform float uSparse;',
			'out vec4 outColor;',
			'void main() {',
			'  float range = distance(vPos.xz, uEye.xz);',
			'  if (range > uFadeEnd) discard;',
			// Distance ladder: each 10-client-unit sector keeps half of the
			// previous one (1, 1/2, 1/4, …). The per-instance seed makes the
			// choice stable while the camera moves; the alpha fade hides the
			// outer edge. ?sparse=0 switches it off for the before image.
			'  float ring = floor(range / uRingWidth);',
			'  if (uSparse > 0.5 && vSeed >= exp2(-ring)) discard;',
			'  vec4 texel = texture(uAtlas, vec3(vUV, vLayer));',
			// 2B000003: discard when textureAlpha - threshold - 0.001 < 0.
			// 2B000003 tests the atlas alpha; 2B000007 discards only when the
			// vertex alpha is below 0.001. Our vertex alpha is 1, so that variant
			// draws the whole two-quad rectangle — the image evidence for the
			// switch (no texture cutout).
			'  if (uVertexAlpha == 0 && texel.a - uThreshold - 0.001 < 0.0) discard;',
			'  float alphaOut = uVertexAlpha == 0 ? texel.a : 1.0;',
			'  float d = abs(dot(normalize(vNormal), normalize(uLight)));',
			'  vec3 beleuchtung = clamp(uAmbient + uHemi * normalize(vNormal).y + d * uSun,',
			'    vec3(0.0), vec3(1.0));',
			'  vec3 lit = texel.rgb * beleuchtung * 2.0;',
			'  vec3 srgb = mix(12.92 * lit, 1.055 * pow(lit, vec3(1.0 / 2.4)) - 0.055,',
			'                step(vec3(0.0031308), lit));',
			'  float fog = smoothstep(uFogNear, uFogFar, vDist);',
			'  float fade = 1.0 - smoothstep(uFadeStart, uFadeEnd, range);',
			'  outColor = vec4(mix(srgb, vec3(0.09, 0.078, 0.059), fog), alphaOut * fade);',
			'}',
		].join('\n');
		const program = sceneProgram(vertex, fragment);
		if (!program) return false;
		state.bewuchs.program = program;
		state.bewuchs.loc = {
			mvp: gl.getUniformLocation(program, 'uMVP'),
			eye: gl.getUniformLocation(program, 'uEye'),
			atlas: gl.getUniformLocation(program, 'uAtlas'),
			threshold: gl.getUniformLocation(program, 'uThreshold'),
			vertexAlpha: gl.getUniformLocation(program, 'uVertexAlpha'),
			light: gl.getUniformLocation(program, 'uLight'),
			ambient: gl.getUniformLocation(program, 'uAmbient'),
			sun: gl.getUniformLocation(program, 'uSun'),
			hemi: gl.getUniformLocation(program, 'uHemi'),
			fogNear: gl.getUniformLocation(program, 'uFogNear'),
			fogFar: gl.getUniformLocation(program, 'uFogFar'),
			fadeStart: gl.getUniformLocation(program, 'uFadeStart'),
			fadeEnd: gl.getUniformLocation(program, 'uFadeEnd'),
			ringWidth: gl.getUniformLocation(program, 'uRingWidth'),
			sparse: gl.getUniformLocation(program, 'uSparse'),
			seed: gl.getAttribLocation(program, 'aSeed'),
			local: gl.getAttribLocation(program, 'aLocal'),
			corner: gl.getAttribLocation(program, 'aCorner'),
			origin: gl.getAttribLocation(program, 'aOrigin'),
			yaw: gl.getAttribLocation(program, 'aYaw'),
			size: gl.getAttribLocation(program, 'aSize'),
			uv: gl.getAttribLocation(program, 'aUV'),
			layer: gl.getAttribLocation(program, 'aLayer'),
		};
		return true;
	}

	// The static geometry: two crossed quads, foot at y = 0, unit height and
	// width, so the instance only carries origin, yaw and size.
	function bewouchsGeometry() {
		const b = state.bewuchs;
		const gl = state.gl;
		const corners = [
			// quad A in the local x/y plane (normal +z)
			[-0.5, 0, 0, 0, 1], [0.5, 0, 0, 1, 1],
			[0.5, 1, 0, 1, 0], [-0.5, 1, 0, 0, 0],
			// quad B in the local z/y plane (normal +x)
			[0, 0, -0.5, 0, 1], [0, 0, 0.5, 1, 1],
			[0, 1, 0.5, 1, 0], [0, 1, -0.5, 0, 0],
		];
		const vertices = new Float32Array(corners.length * 5);
		corners.forEach((row, index) => vertices.set(row, index * 5));
		const indices = new Uint16Array([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]);
		b.vertexBuffer = gl.createBuffer();
		gl.bindBuffer(gl.ARRAY_BUFFER, b.vertexBuffer);
		gl.bufferData(gl.ARRAY_BUFFER, vertices, gl.STATIC_DRAW);
		b.indexBuffer = gl.createBuffer();
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.indexBuffer);
		gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
	}

	// Height of the block's own 33x33 grid with the terrain mesh's a-d diagonal,
	// mapped exactly as fillLiveGeometry maps it.
	function frillHeight(entry, x, y) {
		const h = entry.heights;
		if (!h) return NaN;
		const gx = Math.min(Math.max(x / 5, 0), 32);
		const gy = Math.min(Math.max(y / 5, 0), 32);
		const i = Math.min(Math.floor(gx), 31);
		const j = Math.min(Math.floor(gy), 31);
		const dx = gx - i;
		const dy = gy - j;
		const a = h[i * 33 + j];
		const bb = h[(i + 1) * 33 + j];
		const c = h[i * 33 + j + 1];
		const d = h[(i + 1) * 33 + j + 1];
		const raw = (dx + dy) <= 1
			? a + (bb - a) * dx + (c - a) * dy
			: d + (c - d) * (1 - dx) + (bb - d) * (1 - dy);
		return (raw / state.meta.height.divisor + state.meta.height.offset) * vertical();
	}

	// One instance buffer per block, built once: origin, yaw, size, uv, layer.
	// The foot height is static because it comes from the block's own heights.
	function ensureBewuchsBlock(entry) {
		const b = state.bewuchs;
		if (!entry.frills || entry.frillVao) return Boolean(entry.frillVao);
		const gl = state.gl;
		const count = entry.frills.count;
		if (!entry.frills.data) return false;
		const data = new Float32Array(count * 13);
		const view = new DataView(entry.frills.data);
		let used = 0;
		for (let index = 0; index < count; index += 1) {
			const off = index * 20;
			const x = view.getUint16(off, true) / 10;
			const y = view.getUint16(off + 2, true) / 10;
			const yaw = view.getUint16(off + 4, true) / 65536 * Math.PI * 2;
			// Width/height are stored in 0.01 client units; one client unit is
			// 1/200 atlas unit (BLOCK 0.8 = 160 client units).
			const w = view.getUint16(off + 6, true) / 100 / 200;
			const h = view.getUint16(off + 8, true) / 100 / 200;
			const u0 = view.getUint16(off + 10, true) / 65535;
			const v0 = view.getUint16(off + 12, true) / 65535;
			const u1 = view.getUint16(off + 14, true) / 65535;
			const v1 = view.getUint16(off + 16, true) / 65535;
			const layer = view.getUint8(off + 18);
			const fx = ORIGIN[0] + (entry.block.x + x / 160) * BLOCK;
			const fz = ORIGIN[1] + (entry.block.y + y / 160) * BLOCK;
			// The foot sits on the height the terrain mesh draws (same node, same
			// diagonal). Only when that node is not built yet fall back to the
			// block's own 33x33 grid.
			let fy = drawnHeight(fx, fz);
			if (!Number.isFinite(fy)) fy = frillHeight(entry, x, y);
			if (!Number.isFinite(fy)) continue;
			// Stable per-instance draw for the distance ladder: a hash of the
			// block and the record index, independent of frame and camera.
			let seed = (Math.imul(entry.block.x + 1, 73856093)
				^ Math.imul(entry.block.y + 1, 19349663)
				^ Math.imul(index + 1, 83492791)) >>> 0;
			seed ^= seed >>> 13;
			seed = Math.imul(seed, 1274126177) >>> 0;
			data.set([fx, fy, fz, yaw, w, h, u0, v0, u1, v1, layer, 0,
				(seed >>> 8) / 16777216], used * 13);
			used += 1;
		}
		entry.frillVao = gl.createVertexArray();
		entry.frillBuffer = gl.createBuffer();
		gl.bindVertexArray(entry.frillVao);
		gl.bindBuffer(gl.ARRAY_BUFFER, b.vertexBuffer);
		gl.enableVertexAttribArray(b.loc.local);
		gl.vertexAttribPointer(b.loc.local, 3, gl.FLOAT, false, 20, 0);
		gl.enableVertexAttribArray(b.loc.corner);
		gl.vertexAttribPointer(b.loc.corner, 2, gl.FLOAT, false, 20, 12);
		gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.indexBuffer);
		gl.bindBuffer(gl.ARRAY_BUFFER, entry.frillBuffer);
		gl.bufferData(gl.ARRAY_BUFFER, data.subarray(0, used * 13), gl.STATIC_DRAW);
		const stride = 52;
		gl.enableVertexAttribArray(b.loc.origin);
		gl.vertexAttribPointer(b.loc.origin, 3, gl.FLOAT, false, stride, 0);
		gl.vertexAttribDivisor(b.loc.origin, 1);
		gl.enableVertexAttribArray(b.loc.yaw);
		gl.vertexAttribPointer(b.loc.yaw, 1, gl.FLOAT, false, stride, 12);
		gl.vertexAttribDivisor(b.loc.yaw, 1);
		gl.enableVertexAttribArray(b.loc.size);
		gl.vertexAttribPointer(b.loc.size, 2, gl.FLOAT, false, stride, 16);
		gl.vertexAttribDivisor(b.loc.size, 1);
		gl.enableVertexAttribArray(b.loc.uv);
		gl.vertexAttribPointer(b.loc.uv, 4, gl.FLOAT, false, stride, 24);
		gl.vertexAttribDivisor(b.loc.uv, 1);
		gl.enableVertexAttribArray(b.loc.layer);
		gl.vertexAttribPointer(b.loc.layer, 1, gl.FLOAT, false, stride, 40);
		gl.vertexAttribDivisor(b.loc.layer, 1);
		gl.enableVertexAttribArray(b.loc.seed);
		gl.vertexAttribPointer(b.loc.seed, 1, gl.FLOAT, false, stride, 48);
		gl.vertexAttribDivisor(b.loc.seed, 1);
		gl.bindVertexArray(null);
		entry.frillCount = used;
		const frillNode = nodeAtBlock(entry.block.x, entry.block.y);
		entry.frillLevel = frillNode ? frillNode.level : null;
		// Kept for the acceptance check: the same floats that are on the GPU.
		entry.frillData = data.subarray(0, used * 12);
		return true;
	}

	function renderBewuchs(planes, mvp, eyePos, light) {
		const b = state.bewuchs;
		b.draws = 0;
		b.triangles = 0;
		b.instances = 0;
		b.blocks = 0;
		b.lastFrame = performance.now();
		if (!b.on) return;
		if (!b.started) bewouchsStart();
		if (!b.ready || !b.program || !state.live || !state.live.blocks) return;
		if (!b.vertexBuffer) bewouchsGeometry();
		const gl = state.gl;
		const loc = b.loc;
		const reach = b.radius + BLOCK;
		gl.useProgram(b.program);
		gl.uniformMatrix4fv(loc.mvp, false, mvp);
		gl.uniform3fv(loc.eye, eyePos);
		gl.uniform1i(loc.atlas, 0);
		gl.uniform1f(loc.threshold, b.threshold);
		gl.uniform1i(loc.vertexAlpha, b.vertexAlpha ? 1 : 0);
		gl.uniform3fv(loc.light, light);
		gl.uniform3fv(loc.ambient, AMBIENT);
		gl.uniform3fv(loc.sun, SUN);
		gl.uniform3fv(loc.hemi, SKY.hemisphaereDifferenz);
		gl.uniform1f(loc.fogNear, FOG_NEAR);
		gl.uniform1f(loc.fogFar, FOG_FAR);
		gl.uniform1f(loc.fadeStart, b.radius * 0.72);
		gl.uniform1f(loc.fadeEnd, b.radius);
		gl.uniform1f(loc.ringWidth, 0.05);      // 10 client units = 1/200 atlas
		gl.uniform1f(loc.sparse, b.sparse ? 1 : 0);
		gl.activeTexture(gl.TEXTURE0);
		gl.bindTexture(gl.TEXTURE_2D_ARRAY, b.texture);
		gl.enable(gl.DEPTH_TEST);
		gl.enable(gl.BLEND);
		gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
		gl.disable(gl.CULL_FACE);
		for (const entry of state.live.blocks.values()) {
			if (!entry.frills) continue;
			const cx = entry.x;
			const cz = entry.z;
			const distance = Math.hypot(cx - eyePos[0], cz - eyePos[2]);
			if (distance > reach) continue;
			if (!inFrustum(planes, entry.minX, -1000, entry.minZ,
				entry.maxX, 1000, entry.maxZ)) continue;
			// A terrain LOD switch changes the drawn height; rebuild the block's
			// cards so their feet follow it instead of hanging in the air.
			const frillNode = nodeAtBlock(entry.block.x, entry.block.y);
			if (entry.frillVao && entry.frillLevel !== null && frillNode
				&& frillNode.level !== entry.frillLevel) {
				gl.deleteVertexArray(entry.frillVao);
				gl.deleteBuffer(entry.frillBuffer);
				entry.frillVao = null;
				entry.frillBuffer = null;
			}
			if (!ensureBewuchsBlock(entry)) continue;
			if (!entry.frillCount) continue;
			gl.bindVertexArray(entry.frillVao);
			gl.drawElementsInstanced(gl.TRIANGLES, 12, gl.UNSIGNED_SHORT, 0,
				entry.frillCount);
			b.draws += 1;
			b.blocks += 1;
			b.instances += entry.frillCount;
			b.triangles += entry.frillCount * 4;
		}
		gl.bindVertexArray(null);
		gl.disable(gl.BLEND);
		gl.enable(gl.CULL_FACE);
	}

	/* ---- markers -------------------------------------------------------- */

	function updateMarkers(mvp) {
		const eyePos = eye();
		// Points fade into the fog long before the terrain ring ends; scanning
		// the whole 46-unit ring would cost more than the streamer itself.
		const radius = Math.min(blockRadius() * BLOCK, 34) + 1.5;
		const seen = new Set();
		const candidates = [];
		const cellRadius = Math.ceil(radius / 2);
		const cx = Math.floor(cam.x / 2);
		const cz = Math.floor(cam.z / 2);
		for (let gz = cz - cellRadius; gz <= cz + cellRadius; gz += 1) {
			for (let gx = cx - cellRadius; gx <= cx + cellRadius; gx += 1) {
				const rows = state.markerGrid.get(gx + ',' + gz);
				if (!rows) continue;
				for (const row of rows) {
					const x = row[3];
					const z = row[4];
					if (!hasBlock(x, z)) continue;
					candidates.push([(x - cam.x) ** 2 + (z - cam.z) ** 2, row]);
				}
			}
		}
		// Nearest first and capped: hundreds of dots a frame cost more than they
		// show, and the far ones sit in the fog anyway.
		const stageW = el.szene.clientWidth;
		const stageH = el.szene.clientHeight;
		candidates.sort((a, b) => a[0] - b[0]);
		// A cap by distance would flip markers at its edge every update, so the
		// nearest ones are always shown and a marker that is already on stays
		// within a band beyond the cut. Hundreds of DOM dots are enough for a
		// phone-sized screen and keep the software renderer fast.
		const cap = 450;
		const core = Math.min(candidates.length, cap);
		const base = core ? Math.sqrt(candidates[core - 1][0]) : 0;
		const upper = base * 1.25;
		const limit = candidates.length;
		// Occlusion runs on a slice of the visible markers per update and is
		// cached. The march itself uses one fixed step of 0.08 units without a
		// cap, so the cost is bounded by samples, not by distance.
		let budget = 2600;
		const startAt = core ? (state.occlusionStart || 0) % core : 0;
		let visited = 0;
		for (; visited < core; visited += 1) {
			const row = candidates[(startAt + visited) % core][1];
			const marker = state.markerEls.get(row[0]);
			if (!marker) continue;
			if (state.frames < (marker.nextOcclusion || 0)) continue;
			const reach = Math.hypot(row[3] - eyePos[0], row[4] - eyePos[2]);
			const samples = Math.ceil(reach / OCCLUSION_STEP);
			if (samples > budget) break;
			budget -= samples;
			state.counters.occlusionChecks += 1;
			state.counters.occlusionSamples += samples;
			marker.nextOcclusion = state.frames + 6 + Math.round(reach * 0.3);
			const height = terrainY(row[3], row[4]);
			marker.occluded = isHidden(eyePos, row[3], height, row[4]);
			marker.occludedCount = marker.occluded ? 1 : 0;
		}
		// Continue behind the last marker visited instead of restarting at the
		// front: otherwise the cheap near markers eat the budget forever and
		// far markers are never checked.
		state.occlusionStart = core ? (startAt + visited) % core : 0;
		for (let c = 0; c < limit; c += 1) {
			const distance = Math.sqrt(candidates[c][0]);
			if (distance > upper) break;
			const row = candidates[c][1];
			const x = row[3];
			const z = row[4];
			const existing = state.markerEls.get(row[0]);
			if (distance > base && !(existing && existing.dataset.shown === '1')) continue;
			seen.add(row[0]);
			let node = state.markerEls.get(row[0]);
			if (!node) {
				node = markerElement(row);
				state.markerEls.set(row[0], node);
				el.marker.append(node);
			}
			const y = terrainY(x, z);
			const clip = transform(mvp, [x, y, z, 1]);
			if (clip[3] <= 0.02) {
				if (node.dataset.shown === '1') {
					state.counters.markerHidden += 1;
					node.dataset.shown = '0';
				}
				node.style.display = 'none';
				continue;
			}
			const nx = clip[0] / clip[3];
			const ny = clip[1] / clip[3];
			if (nx < -1.2 || nx > 1.2 || ny < -1.2 || ny > 1.2) {
				if (node.dataset.shown === '1') {
					state.counters.markerHidden += 1;
					node.dataset.shown = '0';
				}
				node.style.display = 'none';
				continue;
			}
			if (node.occluded) {
				if (node.dataset.shown === '1') {
					state.counters.markerHidden += 1;
					node.dataset.shown = '0';
				}
				node.style.display = 'none';
				continue;
			}
			if (node.dataset.shown !== '1') {
				state.counters.markerShown += 1;
				node.dataset.shown = '1';
			}
			node.style.display = '';
			node.style.left = ((nx * 0.5 + 0.5) * stageW) + 'px';
			node.style.top = ((0.5 - ny * 0.5) * stageH) + 'px';
		}
		for (const [id, node] of state.markerEls) {
			if (seen.has(id)) continue;
			if (node.dataset.shown === '1') {
				state.counters.markerHidden += 1;
				node.dataset.shown = '0';
			}
			node.style.display = 'none';
		}
		state.visibleMarkers = seen.size;
	}

	// The height that the terrain mesh itself draws at this point: the node's
	// own data at the node's own step, interpolated like the triangles are.
	function drawnHeight(x, z) {
		const bx = Math.floor((x - ORIGIN[0]) / BLOCK);
		const by = Math.floor((z - ORIGIN[1]) / BLOCK);
		const node = cutAt(bx, by);
		if (!node) return NaN;
		const { heights, n, spacing } = node.mesh;
		const span = nodeBlocks(node.level) * BLOCK;
		const u = clamp((x - (ORIGIN[0] + node.nx * span)) / spacing, 0, n);
		const v = clamp((z - (ORIGIN[1] + node.ny * span)) / spacing, 0, n);
		return triangleHeight(heights, n + 1, u, v);
	}

	// Fixed world step, no distance-dependent coarsening: a crest that a coarse
	// march skipped is exactly where a marker used to shine through the hill.
	const OCCLUSION_STEP = 0.08;

	function isHidden(eyePos, x, y, z) {
		const dx = x - eyePos[0];
		const dy = y - eyePos[1];
		const dz = z - eyePos[2];
		const reach = Math.hypot(dx, dz);
		if (reach < OCCLUSION_STEP) return false;
		const steps = Math.ceil(reach / OCCLUSION_STEP);
		const eyeY = eyePos[1];
		// Small clearance so the marker's own foot at a crest does not count as
		// an occluder through depth precision.
		const margin = 0.04 + reach * 0.002;
		for (let s = 1; s < steps; s += 1) {
			const t = s / steps;
			const h = drawnHeight(eyePos[0] + dx * t, eyePos[2] + dz * t);
			if (h !== h) continue;
			if (h > eyeY + dy * t + margin) return true;
		}
		return false;
	}

	function markerElement(row) {
		const node = document.createElement('div');
		node.className = 'marker ' + (row[1] === 1 ? 'giver' : 'landmark');
		const dot = document.createElement('span');
		dot.className = 'dot';
		const label = document.createElement('span');
		label.className = 'label';
		label.textContent = row[2];
		node.append(dot, label);
		node.addEventListener('click', (event) => {
			event.stopPropagation();
			if (state.dragMoved) return;
			showMarker(row, node);
		});
		return node;
	}

	function showMarker(row, node) {
		$('mk-typ').textContent = row[1] === 1 ? 'Questgeber' : 'Landmarke';
		$('mk-name').textContent = row[2];
		$('mk-ort').textContent = row[5] || '';
		$('mk-ort').hidden = !row[5];
		$('mk-link').href = 'https://llb.sirhexalot.de/de/'
			+ (row[1] === 1 ? 'auftraggeber/' : 'landmarke/') + row[0] + '/';
		const card = $('marker-karte');
		card.hidden = false;
		const rect = node.getBoundingClientRect();
		const box = card.getBoundingClientRect();
		let left = rect.left - box.width / 2;
		let top = rect.bottom + 10;
		if (top + box.height > window.innerHeight - 8) top = rect.top - box.height - 10;
		card.style.left = clamp(left, 8, window.innerWidth - box.width - 8) + 'px';
		card.style.top = clamp(top, 8, window.innerHeight - box.height - 8) + 'px';
	}

	function hideMarker() {
		$('marker-karte').hidden = true;
	}

	function updateMinimap() {
		const { entry } = state;
		if (!entry) return;
		const [x, , z] = eye();
		const covers = (map) => map.region === state.region && map.minimap
			&& x >= map.frame.west && x <= map.frame.east && z >= map.frame.south && z <= map.frame.north;
		const areaMap = entry.gebiet.untergebiete[0];
		const fallback = () => state.regionen.flatMap(region => region.gebiete)
			.map(area => area.untergebiete[0]).find(covers);
		const map = state.minimapDrag || (covers(entry.unter) ? entry.unter
			: covers(areaMap) ? areaMap : fallback() || areaMap);
		state.minimapMap = map;
		const panel = $('minimap');
		panel.hidden = !map.minimap;
		if (!map.minimap) return;
		const image = $('minimap-bild');
		if (image.getAttribute('src') !== map.minimap) {
			image.src = map.minimap;
			$('minimap-name').textContent = map.name;
		}
		const { west, east, south, north } = map.frame;
		const arrow = $('minimap-pfeil');
		arrow.toggleAttribute('hidden', !covers(map));
		arrow.style.left = `${100 * (x - west) / (east - west)}%`;
		arrow.style.top = `${100 * (north - z) / (north - south)}%`;
		arrow.style.transform = `translate(-50%, -50%) rotate(${-(flug.an ? flug.yaw : cam.yaw)}rad)`;
	}

	function setupMinimap() {
		const field = $('minimap-feld');
		let pointer;
		function move(u, v) {
			if (flug.an) return;
			const map = state.minimapMap;
			if (!map || map.region !== state.region) return;
			const { west, east, south, north } = map.frame;
			const [eyeX, , eyeZ] = eye();
			cam.x += west + (east - west) * clamp(u, 0.001, 0.999) - eyeX;
			cam.z += north - (north - south) * clamp(v, 0.001, 0.999) - eyeZ;
			vel.x = vel.z = 0;
			updateMinimap();
		}
		function movePointer(event) {
			const rect = field.getBoundingClientRect();
			move((event.clientX - rect.left) / rect.width, (event.clientY - rect.top) / rect.height);
		}
		field.addEventListener('pointerdown', event => {
			if (event.button !== 0 || !state.minimapMap || pointer !== undefined) return;
			pointer = event.pointerId;
			state.minimapDrag = state.minimapMap;
			field.setPointerCapture(pointer);
			movePointer(event);
		});
		field.addEventListener('pointermove', event => {
			if (event.pointerId === pointer) movePointer(event);
		});
		field.addEventListener('lostpointercapture', event => {
			if (event.pointerId !== pointer) return;
			pointer = undefined;
			state.minimapDrag = null;
			updateMinimap();
		});
		field.addEventListener('keydown', event => {
			const offsets = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
			const offset = offsets[event.key];
			if (!offset || !state.minimapMap) return;
			event.preventDefault();
			const { west, east, south, north } = state.minimapMap.frame;
			const [x, , z] = eye();
			move((x - west) / (east - west) + offset[0] * 0.03,
				(north - z) / (north - south) + offset[1] * 0.03);
		});
	}

	/* ---- controls ------------------------------------------------------- */

	function setupControls() {
		setupMinimap();
		for (const { id, mask, defaultOn, legacy } of OBJ_LAYERS) {
			const button = $(id);
			const key = 'mql.welt.' + id;
			let on = defaultOn;
			try {
				const stored = localStorage.getItem(key) ?? (legacy ? localStorage.getItem(legacy) : null);
				if (stored !== null) on = defaultOn ? stored !== 'false' : stored === 'true';
			} catch (_) {}
			if (on) state.objekte.layerMask |= mask;
			button.setAttribute('aria-pressed', String(on));
			button.addEventListener('click', () => {
				state.objekte.layerMask ^= mask;
				const enabled = Boolean(state.objekte.layerMask & mask);
				button.setAttribute('aria-pressed', String(enabled));
				try { localStorage.setItem(key, String(enabled)); } catch (_) {}
				invalidateShadow();
			});
		}
		const shadowToggle = $('schatten');
		const shadowPreference = 'mql.welt.schatten';
		try { state.shadow.on = localStorage.getItem(shadowPreference) !== 'false'; } catch (_) {}
		shadowToggle.setAttribute('aria-pressed', String(state.shadow.on));
		shadowToggle.addEventListener('click', () => {
			state.shadow.on = !state.shadow.on;
			shadowToggle.setAttribute('aria-pressed', String(state.shadow.on));
			try { localStorage.setItem(shadowPreference, String(state.shadow.on)); } catch (_) {}
			invalidateShadow();
		});
		// Live ground only. A stored preference is ignored: an old "radar" or
		// "bake" from localStorage must not decide what a visitor sees.
		state.groundMode = 'live';
		try { localStorage.removeItem('mql.welt.bodenmodus'); } catch (_) {}
		const liveBodenKnopf = $('liveboden');
		if (liveBodenKnopf) {
			liveBodenKnopf.setAttribute('aria-pressed', 'true');
			liveBodenKnopf.addEventListener('click', () => setGroundMode('live', false));
		}
		syncGroundButtons();
		const keys = new Set();
		// A key whose keyup is lost (focus change, window switch, pointer
		// capture) must not fly on forever: every way out of the window clears
		// the set and stops the camera.
		const clearKeys = () => {
			keys.clear();
			vel.x = 0;
			vel.z = 0;
			vel.lift = 0;
		};
		window.addEventListener('keydown', (event) => {
			const tag = (event.target && event.target.tagName) || '';
			// A browser may keep a native select focused after its change event
			// even when fokusKarte() targets the scene. While flying, consume the
			// flight keys here so they neither stop at the select nor type-ahead
			// into its options. Text fields always retain their normal typing.
			if (/INPUT|TEXTAREA/.test(tag) || (tag === 'SELECT' && !flug.an)) return;
			const key = event.key.toLowerCase();
			if (key === 'shift' || 'wasdqe'.includes(key) || key === ' ') {
				keys.add(key);
				event.preventDefault();
			}
			if (key === 'f' && !event.ctrlKey && !event.metaKey && !event.altKey) {
				if (flug.an) flugBeenden();
				else flugStarten();
				event.preventDefault();
			}
			if (key === 'escape') {
				hideMarker();
				if (flug.an) flugBeenden();
			}
		});
		window.addEventListener('keyup', (event) => keys.delete(event.key.toLowerCase()));
		window.addEventListener('blur', clearKeys);
		document.addEventListener('visibilitychange', () => {
			if (document.hidden) clearKeys();
		});
		state.keys = keys;

		// Pointer lock is the flight stick. Losing it (Esc, window switch) ends
		// the flight mode and brings the normal view back.
		document.addEventListener('pointerlockchange', () => {
			flug.verriegelt = document.pointerLockElement === $('buehne');
			// The first movement after the lock is measured from the old cursor;
			// start the stick in the middle instead of taking that jump.
			if (flug.verriegelt) {
				flug.zeiger.x = 0;
				flug.zeiger.y = 0;
			}
			if (flug.an && !flug.verriegelt) flugBeenden();
		});
		document.addEventListener('mousemove', (event) => {
			if (!flug.an) return;
			const overStage = event.target && event.target.closest && event.target.closest('#buehne');
			if (flug.verriegelt || overStage) flugMaus(event.movementX || 0, event.movementY || 0);
		});

		// Warm the marker files of every region in the background.
		for (const region of Object.keys(state.meta.regions || {})) {
			if (state.markerCache.get(region)) continue;
			fetch('marker-' + region + '.json')
				.then((response) => (response.ok ? response.json() : []))
				.then((rows) => { if (rows.length) state.markerCache.set(region, rows); })
				.catch(() => {});
		}

		$('norden').addEventListener('click', () => {
			if (flug.an) {
				flug.yaw = 0;
				flug.roll = 0;
				return;
			}
			cam.yaw = 0;
			cam.pitch = 0.62;
		});
		$('draufsicht').addEventListener('click', () => {
			if (flug.an) {
				flug.pitch = -FLUG.nickGrenze;
				return;
			}
			cam.yaw = 0;
			cam.pitch = 1.52;
		});
		$('naeher').addEventListener('click', () => {
			if (flug.an) {
				flug.tempo = clamp(flug.tempo * 0.8, FLUG.min, FLUG.max);
				return;
			}
			cam.dist = clamp(cam.dist * 0.8, MIN_DIST, MAX_DIST);
		});
		$('weiter').addEventListener('click', () => {
			if (flug.an) {
				flug.tempo = clamp(flug.tempo * 1.25, FLUG.min, FLUG.max);
				return;
			}
			cam.dist = clamp(cam.dist * 1.25, MIN_DIST, MAX_DIST);
		});
		$('zurueck').addEventListener('click', () => {
			if (flug.an) flugBeenden();
			if (state.entry) jumpTo(state.entry.unter.frame);
		});
		$('fliegen').addEventListener('click', () => {
			if (flug.an) flugBeenden();
			else flugStarten();
		});
		$('mk-zu').addEventListener('click', hideMarker);
		document.addEventListener('pointerdown', (event) => {
			// A shift that is already down but not really pressed (lost keyup)
			// must not turn every drag into a fast flight.
			if (!event.shiftKey) keys.delete('shift');
			if (event.target.closest && (event.target.closest('#marker-karte') || event.target.closest('.marker'))) return;
			hideMarker();
		});
		window.addEventListener('resize', hideMarker);

		const stage = $('buehne');
		const drag = { active: null };
		stage.addEventListener('contextmenu', (event) => event.preventDefault());
		// A drag whose pointerup never arrives (Alt-Tab, window switch, lost
		// capture) must end, not follow the mouse forever.
		const endDrag = () => {
			if (!drag.active) return;
			drag.active = null;
			stage.style.cursor = '';
		};
		window.addEventListener('blur', endDrag);
		document.addEventListener('visibilitychange', () => {
			if (document.hidden) endDrag();
		});

		// One grab: the point under the cursor is pinned to the cursor. The plane
		// runs through that exact terrain point, so the same screen spot keeps the
		// same piece of ground while the camera moves, whatever the relief does.
		stage.addEventListener('pointerdown', (event) => {
			if (event.target.closest('#marker-karte, #minimap')) return;
			if (flug.an) {
				// A click on the stage takes the pointer back for steering; a
				// marker keeps its own click.
				if (!(event.target.closest && event.target.closest('.marker'))) flugVerriegeln();
				return;
			}
			const rotate = event.button === 2 || event.shiftKey;
			if (!rotate && event.target.closest && event.target.closest('.marker')) return;
			event.preventDefault();
			const start = {
				x: event.clientX, y: event.clientY,
				yaw: cam.yaw, pitch: cam.pitch,
				rotate, moved: false,
			};
			if (!rotate) {
				const hit = rayGround(event);
				start.anchor = hit ? [hit[0], hit[1], hit[2]] : [cam.x, cam.y, cam.z];
			}
			drag.active = start;
			state.dragMoved = false;
			stage.setPointerCapture(event.pointerId);
		});
		stage.addEventListener('pointermove', (event) => {
			const active = drag.active;
			if (!active) return;
			if (flug.an) {
				endDrag();
				return;
			}
			if (event.pointerType === 'mouse' && event.buttons === 0) {
				endDrag();
				return;
			}
			const dx = event.clientX - active.x;
			const dy = event.clientY - active.y;
			if (Math.hypot(dx, dy) > 3) active.moved = true;
			if (active.rotate) {
				cam.yaw = active.yaw - dx * 0.005;
				cam.pitch = clamp(active.pitch + dy * 0.005, 0.08, 1.53);
				return;
			}
			const point = rayPlane(event, active.anchor[1]);
			if (point) {
				cam.x += active.anchor[0] - point[0];
				cam.z += active.anchor[2] - point[1];
			}
		});
		const end = (event) => {
			const active = drag.active;
			drag.active = null;
			try { stage.releasePointerCapture(event.pointerId); } catch (_) {}
			if (active && active.moved) {
				state.dragMoved = true;
				setTimeout(() => { state.dragMoved = false; }, 0);
			}
		};
		stage.addEventListener('pointerup', end);
		stage.addEventListener('pointercancel', end);

		stage.addEventListener('wheel', (event) => {
			event.preventDefault();
			if (event.target.closest('#minimap')) return;
			if (flug.an) {
				flug.tempo = clamp(flug.tempo * Math.exp(-event.deltaY * 0.0015),
					FLUG.min, FLUG.max);
				return;
			}
			const factor = clamp(Math.exp(event.deltaY * 0.0015), 0.82, 1.22);
			const hit = rayGround(event);
			dolly(factor, hit);
		}, { passive: false });

		stage.addEventListener('dblclick', (event) => {
			if (event.target.closest('#minimap') || flug.an) return;
			const hit = rayGround(event);
			if (hit) {
				dolly(0.45, hit);
			}
		});
	}

	// Zoom toward the point under the cursor: the ground point keeps its screen
	// position while the camera gets closer, the way a map application does it.
	function dolly(factor, hit) {
		if (hit) {
			cam.x = hit[0] + (cam.x - hit[0]) * factor;
			cam.z = hit[2] + (cam.z - hit[2]) * factor;
		}
		cam.dist = clamp(cam.dist * factor, MIN_DIST, MAX_DIST);
	}

	function rayFrom(event) {
		const rect = $('buehne').getBoundingClientRect();
		const nx = ((event.clientX - rect.left) / rect.width) * 2 - 1;
		const ny = 1 - ((event.clientY - rect.top) / rect.height) * 2;
		const basis = viewBasis();
		const tanY = Math.tan(45 * Math.PI / 360);
		const aspect = rect.width / Math.max(rect.height, 1);
		const dir = normalize([
			basis.forward[0] + basis.right[0] * nx * tanY * aspect + basis.up[0] * ny * tanY,
			basis.forward[1] + basis.right[1] * nx * tanY * aspect + basis.up[1] * ny * tanY,
			basis.forward[2] + basis.right[2] * nx * tanY * aspect + basis.up[2] * ny * tanY,
		]);
		return { eye: basis.eye, dir };
	}

	function rayGround(event) {
		const ray = rayFrom(event);
		const step = flug.an ? 0.14 : Math.max(0.08, cam.dist * 0.02);
		const limit = flug.an ? 80 : cam.dist * 8 + 30;
		let lastX = ray.eye[0];
		let lastZ = ray.eye[2];
		for (let t = step; t < limit; t += step) {
			const x = ray.eye[0] + ray.dir[0] * t;
			const y = ray.eye[1] + ray.dir[1] * t;
			const z = ray.eye[2] + ray.dir[2] * t;
			if (!hasBlock(x, z)) { lastX = x; lastZ = z; continue; }
			const ground = terrainY(x, z);
			if (y <= ground) {
				// Refine between the last sample and this one.
				const prevY = ray.eye[1] + ray.dir[1] * Math.max(0, t - step);
				const ratio = (prevY - terrainY(lastX, lastZ)) /
					((prevY - terrainY(lastX, lastZ)) - (y - ground) || 1);
				const fx = lastX + (x - lastX) * clamp(ratio, 0, 1);
				const fz = lastZ + (z - lastZ) * clamp(ratio, 0, 1);
				return [fx, terrainY(fx, fz), fz];
			}
			lastX = x;
			lastZ = z;
		}
		return null;
	}

	function rayPlane(event, y) {
		const ray = rayFrom(event);
		if (Math.abs(ray.dir[1]) < 1e-4) return null;
		const t = (y - ray.eye[1]) / ray.dir[1];
		if (t <= 0 || t > 200) return null;
		return [ray.eye[0] + ray.dir[0] * t, ray.eye[2] + ray.dir[2] * t];
	}

	function viewBasis() {
		if (flug.an) {
			const basis = flugBasis();
			return { eye: flug.pos, forward: basis.forward, right: basis.right, up: basis.up };
		}
		const eyePos = eye();
		const forward = normalize([cam.x - eyePos[0], cam.y + cam.lift - eyePos[1], cam.z - eyePos[2]]);
		let right = cross([0, 1, 0], forward);
		if (Math.hypot(right[0], right[1], right[2]) < 1e-5) right = cross([0, 0, 1], forward);
		right = normalize(right);
		const up = cross(forward, right);
		return { eye: eyePos, forward, right, up };
	}

	function followGround() {
		const bx = Math.floor((cam.x - ORIGIN[0]) / BLOCK);
		const by = Math.floor((cam.z - ORIGIN[1]) / BLOCK);
		// Use the same target height on a distant start and after zooming in.
		// Otherwise the coarse grid moves the frustum until the first close-up.
		ensureHeight(bx, by, 0);
		if (state.heights.has(blockKey(bx, by)) || gridAt(cam.x, cam.z)) {
			cam.y += (terrainY(cam.x, cam.z) - cam.y) * 0.2;
		}
	}

	function pick(event) {
		const rect = el.szene.getBoundingClientRect();
		const nx = ((event.clientX - rect.left) / rect.width) * 2 - 1;
		const ny = 1 - ((event.clientY - rect.top) / rect.height) * 2;
		const eyePos = eye();
		const target = [cam.x, cam.y + cam.lift, cam.z];
		const forward = normalize([target[0] - eyePos[0], target[1] - eyePos[1], target[2] - eyePos[2]]);
		const right = normalize(cross([0, 1, 0], forward));
		const up = cross(forward, right);
		const tan = Math.tan(45 * Math.PI / 360);
		const aspect = rect.width / Math.max(rect.height, 1);
		const dir = normalize([
			forward[0] + right[0] * nx * tan * aspect + up[0] * ny * tan,
			forward[1] + right[1] * nx * tan * aspect + up[1] * ny * tan,
			forward[2] + right[2] * nx * tan * aspect + up[2] * ny * tan,
		]);
		const maxT = cam.dist * 2.5;
		for (let t = 0.2; t < maxT; t += 0.12) {
			const x = eyePos[0] + dir[0] * t;
			const y = eyePos[1] + dir[1] * t;
			const z = eyePos[2] + dir[2] * t;
			if (!hasBlock(x, z)) continue;
			if (y <= terrainY(x, z)) return [x, z];
		}
		return null;
	}

	// Flight handling: W/S follow the view direction over the ground, A/D strafe,
	// Q/E lower and lift. A small acceleration keeps a key tap from jumping.
	function moveCamera(dt) {
		if (!state.keys) return;
		const forward = [-Math.sin(cam.yaw), Math.cos(cam.yaw)];
		const right = [Math.cos(cam.yaw), Math.sin(cam.yaw)];
		let dx = 0;
		let dz = 0;
		if (state.keys.has('w')) { dx += forward[0]; dz += forward[1]; }
		if (state.keys.has('s')) { dx -= forward[0]; dz -= forward[1]; }
		if (state.keys.has('d')) { dx += right[0]; dz += right[1]; }
		if (state.keys.has('a')) { dx -= right[0]; dz -= right[1]; }
		const length = Math.hypot(dx, dz);
		const boost = state.keys.has('shift') ? 2.5 : 1;
		const speed = (Math.max(1.6, cam.dist * 0.75) * boost);
		const targetX = length > 0 ? (dx / length) * speed : 0;
		const targetZ = length > 0 ? (dz / length) * speed : 0;
		const ease = 1 - Math.pow(0.001, dt);
		vel.x += (targetX - vel.x) * ease;
		vel.z += (targetZ - vel.z) * ease;
		if (Math.abs(vel.x) > 1e-4 || Math.abs(vel.z) > 1e-4) {
			cam.x += vel.x * dt;
			cam.z += vel.z * dt;
			followGround();
		}
		let lift = 0;
		if (state.keys.has('e')) lift += speed;
		if (state.keys.has('q')) lift -= speed;
		vel.lift += (lift - vel.lift) * ease;
		if (Math.abs(vel.lift) > 1e-4) {
			cam.lift = clamp(cam.lift + vel.lift * dt, -3, 4);
		}
	}

	/* ---- flight ---------------------------------------------------------- */

	function flugStarten(optionen) {
		if (flug.an || !state.region) return false;
		const start = eye();
		flug.pos = [start[0], start[1], start[2]];
		flug.yaw = cam.yaw;
		flug.pitch = clamp(-cam.pitch, -1.1, 1.1);
		flug.roll = 0;
		flug.tempo = FLUG.startTempo;
		flug.hoch = 0;
		flug.seit = 0;
		flug.zeiger.x = 0;
		flug.zeiger.y = 0;
		flug.gierRate = 0;
		flug.kontakt = false;
		flug.abstand = Infinity;
		flug.reserve = Infinity;
		flug.an = true;
		flugAnker();
		if (!optionen || optionen.verriegeln !== false) flugVerriegeln();
		syncFlugKnopf();
		return true;
	}

	function flugVerriegeln() {
		const stage = $('buehne');
		if (!stage || !stage.requestPointerLock) return;
		try {
			const result = stage.requestPointerLock();
			if (result && typeof result.catch === 'function') result.catch(() => {});
		} catch (_) {}
	}

	function flugBeenden() {
		if (!flug.an) return;
		flug.an = false;
		flug.verriegelt = false;
		const stage = $('buehne');
		if (stage && document.pointerLockElement === stage && document.exitPointerLock) {
			document.exitPointerLock();
		}
		// Hand the orbit rig the place and heading the flight ended at, so the
		// normal view continues here instead of jumping back to its start.
		cam.x = flug.pos[0];
		cam.z = flug.pos[2];
		cam.y = terrainY(cam.x, cam.z);
		cam.yaw = flug.yaw;
		cam.pitch = clamp(-flug.pitch + 0.3, 0.08, 1.53);
		cam.lift = 0;
		vel.x = 0;
		vel.z = 0;
		vel.lift = 0;
		syncFlugKnopf();
	}

	function syncFlugKnopf() {
		const knopf = $('fliegen');
		if (!knopf) return;
		knopf.setAttribute('aria-pressed', flug.an ? 'true' : 'false');
		knopf.textContent = flug.an ? 'Flug beenden' : 'Fliegen';
	}

	// Mouse travel moves a virtual stick; the step returns it to the middle
	// softly, so the view never springs when the mouse stops moving.
	function flugMaus(dx, dy) {
		if (!flug.an) return;
		flug.zeiger.x = clamp(flug.zeiger.x + dx * FLUG.zeigerTempo, -1, 1);
		flug.zeiger.y = clamp(flug.zeiger.y + dy * FLUG.zeigerTempo, -1, 1);
	}

	// Highest ground below the next few metres of flight: the plane stops at a
	// rising slope instead of flying through it.
	function flugBoden(x, z, fx, fz, tempo) {
		// Terrain only: trees, houses and props are objects, and object collision
		// is not part of this step.
		let ground = terrainY(x, z, true);
		// Never shorter than 1.8 units: a plane resting at the slope keeps
		// seeing it, so the throttle cannot chatter on and off at the edge.
		const look = clamp(tempo * 0.6, 1.8, 6);
		for (let i = 1; i <= 4; i += 1) {
			const d = (look * i) / 4;
			ground = Math.max(ground, terrainY(x + fx * d, z + fz * d, true));
		}
		return ground;
	}

	function flugSchritt(dt, tasten) {
		if (!flug.an) return;
		const keys = tasten ? new Set(tasten) : (state.keys || new Set());
		dt = clamp(dt, 0, 0.2);
		// Inputs steer rates, not angles: no jump at the seam.
		flug.gierRate += (-flug.zeiger.x * FLUG.mausGier - flug.gierRate)
			* (1 - Math.exp(-dt / 0.12));
		flug.yaw += flug.gierRate * dt;
		flug.pitch = clamp(flug.pitch - flug.zeiger.y * FLUG.mausNick * dt,
			-FLUG.nickGrenze, FLUG.nickGrenze);
		const zurueck = 1 - Math.exp(-dt / FLUG.zeigerTau);
		flug.zeiger.x -= flug.zeiger.x * zurueck;
		flug.zeiger.y -= flug.zeiger.y * zurueck;
		// Bank with the turn rate, roll back to level in straight flight.
		const rollZiel = clamp(flug.gierRate * FLUG.rollFactor, -FLUG.rollMax, FLUG.rollMax);
		flug.roll += (rollZiel - flug.roll) * (1 - Math.exp(-dt / FLUG.rollTau));

		const schweben = keys.has(' ');
		if (schweben) {
			// Hover: hold the height, let the speed fall.
			flug.tempo += (FLUG.schwebe - flug.tempo) * (1 - Math.exp(-dt / 0.5));
		} else {
			// Contact prevents sinking, not forward throttle. W must be able to
			// start the aircraft from rest, including on an uphill slope.
			const gas = (keys.has('w') ? FLUG.beschleunigen : 0)
				- (keys.has('s') ? FLUG.bremsen : 0);
			if (gas > 0) {
				flug.tempo = Math.min(FLUG.max, flug.tempo + gas * dt);
			} else if (gas < 0) {
				// S can brake all the way to rest; without input the speed keeps
				// its value.
				flug.tempo = Math.max(flug.kontakt ? 0 : FLUG.min, flug.tempo + gas * dt);
			}
		}
		let steigen = 0;
		if (keys.has('q')) steigen += FLUG.steigen;
		if (keys.has('e')) steigen -= FLUG.steigen;
		if (keys.has('w') && flug.abstand <= FLUG.abstand + 2) {
			steigen += FLUG.startSteigen;
		}
		if (schweben) {
			steigen = 0;
			flug.hoch = 0;
		}
		flug.hoch += (steigen - flug.hoch) * (1 - Math.exp(-dt / FLUG.steigTau));

		const basis = flugBasis();
		// Match the normal view's A/D axis, independent of bank and pitch.
		// Contact stops side travel as well; Q must first lift the camera free.
		const seitZiel = flug.kontakt ? 0
			: ((keys.has('d') ? 1 : 0) - (keys.has('a') ? 1 : 0)) * FLUG.seitwaerts;
		flug.seit += (seitZiel - flug.seit) * (1 - Math.exp(-dt / FLUG.steigTau));
		flug.pos[0] += (basis.forward[0] * flug.tempo + Math.cos(flug.yaw) * flug.seit) * dt;
		flug.pos[2] += (basis.forward[2] * flug.tempo + Math.sin(flug.yaw) * flug.seit) * dt;
		flug.pos[1] += ((schweben ? 0 : basis.forward[1]) * flug.tempo + flug.hoch) * dt;

		// Collision and contact use only terrain directly under the camera.
		// flugBoden() remains a look-ahead helper, but its uphill samples must
		// never hold the aircraft at zero throttle.
		const minimum = terrainY(flug.pos[0], flug.pos[2], true) + FLUG.abstand;
		flug.reserve = flug.pos[1] - minimum;
		if (flug.pos[1] < minimum) {
			flug.pos[1] = minimum;
			if (flug.hoch < 0) flug.hoch = 0;
			if (!keys.has('w')) flug.tempo = 0;
			flug.seit = 0;
		}
		flug.abstand = flug.pos[1] - terrainY(flug.pos[0], flug.pos[2], true);
		if (flug.kontakt) {
			if (flug.abstand > FLUG.abstand + 0.3) flug.kontakt = false;
		} else if (flug.abstand <= FLUG.abstand + 0.08) {
			flug.kontakt = true;
		}
		flugAnker();
	}

	// The orbit rig follows the plane on the ground: streaming, anchors, label
	// search and the shadow cascade keep working from `cam`.
	function flugAnker() {
		cam.x = flug.pos[0];
		cam.z = flug.pos[2];
		cam.y = terrainY(cam.x, cam.z, true);
	}

	function flugProtokoll() {
		return {
			x: +flug.pos[0].toFixed(3),
			y: +flug.pos[1].toFixed(3),
			z: +flug.pos[2].toFixed(3),
			grund: +terrainY(flug.pos[0], flug.pos[2], true).toFixed(3),
			abstand: +flug.abstand.toFixed(3),
			tempo: +flug.tempo.toFixed(3),
			yaw: +flug.yaw.toFixed(4),
			pitch: +flug.pitch.toFixed(4),
			roll: +flug.roll.toFixed(4),
			gierRate: +flug.gierRate.toFixed(4),
			hoch: +flug.hoch.toFixed(3),
			seit: +flug.seit.toFixed(3),
			reserve: +flug.reserve.toFixed(3),
			kontakt: flug.kontakt,
		};
	}

	/* ---- loop ----------------------------------------------------------- */

	function loop(now) {
		const dt = Math.min(Math.max((now - state.lastFrame) / 1000, 0), 0.25);
		state.lastFrame = now;
		state.frames += 1;
		state.heavy = dt * 1000 > 19;
		if (state.region) {
			if (flug.an) {
				if (!state.flugPruefung) flugSchritt(dt);
				flugAnker();
			} else {
				moveCamera(dt);
			}
			updateStreaming(now);
			refreshAnchors();
			if (!flug.an) followGround();
			const mvp = render();
			// Skip a whole marker update rather than briefly showing occluded markers.
			if (state.frames % 3 === 0) updateMarkers(mvp);
			if (state.frames % 3 === 0) updateMinimap();
			if (state.frames % 15 === 0 || state.blockSize !== state.lastStatusBlocks) {
				updateStatus();
				state.lastStatusBlocks = state.blockSize;
			}
		}
		requestAnimationFrame(loop);
	}

	function updateStatus() {
		const labels = state.entry
			? state.entry.region.name + ' › ' + state.entry.gebiet.name + ' › ' + state.entry.unter.name
			: '';
		const missing = state.missing || 0;
		$('status').textContent = labels
			+ ' · ' + (state.draws || 0) + ' Geländeflächen'
			+ ' · ' + state.blockSize + ' Blöcke'
			+ (state.objekte.pool
				? ' · ' + (state.objekte.drawn || 0) + ' Objekte ('
					+ (state.objekte.draws || 0) + ' Draws)'
				: '')
			+ ' · ' + (state.visibleMarkers || 0) + ' Marker'
			+ (missing ? ' · ' + missing + ' ohne Kachel' : '');
		$('stand').textContent = flug.an
			? 'Flug · Tempo ' + flug.tempo.toFixed(1) + '/s'
				+ ' · Höhe ' + Math.max(0, flug.abstand).toFixed(1) + ' über Grund'
				+ (flug.kontakt ? ' · Bodenkontakt' : '')
			: 'Region ' + state.region
				+ ' · Höhe ' + cam.y.toFixed(1)
				+ ' · Abstand ' + cam.dist.toFixed(1)
				+ (cam.lift ? ' · Flughöhe ' + cam.lift.toFixed(1) : '');
	}

	/* ---- matrix helpers ------------------------------------------------- */

	function normalize(v) {
		const n = Math.hypot(v[0], v[1], v[2]) || 1;
		return [v[0] / n, v[1] / n, v[2] / n];
	}
	function cross(a, b) {
		return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
	}
	function dot(a, b) {
		return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
	}
	function multiply(a, b) {
		const out = new Float32Array(16);
		for (let col = 0; col < 4; col += 1) {
			for (let row = 0; row < 4; row += 1) {
				let sum = 0;
				for (let k = 0; k < 4; k += 1) sum += a[k * 4 + row] * b[col * 4 + k];
				out[col * 4 + row] = sum;
			}
		}
		return out;
	}
	function lookAt(eyePos, center, up) {
		const z = normalize([eyePos[0] - center[0], eyePos[1] - center[1], eyePos[2] - center[2]]);
		// Straight down the up axis the cross product vanishes; pick another
		// reference instead of producing a degenerate view matrix.
		let x = cross(up, z);
		if (Math.hypot(x[0], x[1], x[2]) < 1e-5) x = cross([0, 0, 1], z);
		x = normalize(x);
		const y = cross(z, x);
		return new Float32Array([
			x[0], y[0], z[0], 0,
			x[1], y[1], z[1], 0,
			x[2], y[2], z[2], 0,
			-dot(x, eyePos), -dot(y, eyePos), -dot(z, eyePos), 1,
		]);
	}
	function perspective(fovy, aspect, near, far) {
		const f = 1 / Math.tan(fovy / 2);
		return new Float32Array([
			f / aspect, 0, 0, 0,
			0, f, 0, 0,
			0, 0, (far + near) / (near - far), -1,
			0, 0, (2 * far * near) / (near - far), 0,
		]);
	}
	function orthographic(left, right, bottom, top, near, far) {
		return new Float32Array([
			2 / (right - left), 0, 0, 0,
			0, 2 / (top - bottom), 0, 0,
			0, 0, -1 / (far - near), 0,
			-(right + left) / (right - left), -(top + bottom) / (top - bottom),
			-(far + near) / (far - near), 1,
		]);
	}
	function transform(m, v) {
		return [
			m[0] * v[0] + m[4] * v[1] + m[8] * v[2] + m[12] * v[3],
			m[1] * v[0] + m[5] * v[1] + m[9] * v[2] + m[13] * v[3],
			m[2] * v[0] + m[6] * v[1] + m[10] * v[2] + m[14] * v[3],
			m[3] * v[0] + m[7] * v[1] + m[11] * v[2] + m[15] * v[3],
		];
	}

	boot();
})();
