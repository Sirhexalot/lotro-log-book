/* Night profile and lantern lights for the Bree west gate scene.
 *
 * Every number is read from the local client (record 0x1A000000 and the light
 * entities of block by=118, bx=117). Byte offsets and the parse live in
 * NIGHT.md; the probe scripts are ~/.cache/llb-shader-probe/probe_bree_scene.py
 * and probe_nacht2.py.
 *
 * Colours are packed 0xAARRGGBB in the client record. The PoC supplies the low
 * three bytes as RGB; the alpha channel's runtime role is unresolved (SCENE.md
 * carries the same note for the daylight keys).
 */
(function () {
  'use strict';

  /* 0x1A000000 keys around the night half. t is the key's day fraction. */
  const keys = {
    0.79: { offset: 0x0b34, fog: [200, 1800, 0x61351a], dir: '#FFBC61',
      ambient: '#E2E6F0' },                       // fog 216,53,26
    0.80: { offset: 0x0ccc, fog: [200, 1700, 0x513446], dir: '#B7817C',
      ambient: '#6D82B3' },                       // fog 81,52,70
    0.835: { offset: 0x0ffc, fog: [100, 1400, 0x010206], dir: '#6066B4',
      ambient: '#D7C4DE' },                       // fog 1,2,6
    0.86: { offset: 0x1194, fog: [100, 350, 0x070912], dir: '#4A539E',
      ambient: '#7D7993' },                       // fog 7,9,18
    0.0: { offset: 0x000c, fog: [1000, 2500, 0x010206], dir: '#4A519E',
      ambient: '#7D7993' },
  };

  function rgb(hex) {
    const v = parseInt(hex.slice(1), 16);
    return [((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255];
  }

  /* The directional scalar at key +0x14 is 0.55 in every key (its client
   * meaning is still provisional, see SCENE.md). */
  const DIR_SCALE = 0.55;

  function profil(t) {
    const k = keys[String(t)];
    if (!k) throw new Error('no 0x1A000000 key at ' + t);
    return {
      t: Number(t), offset: k.offset,
      sunDirection: [-0.5, 0.72, 0.48], // PoC assumption, unchanged from day
      sunStaerke: DIR_SCALE,
      sunFarbe: rgb(k.dir),
      ambient: 0.20,                    // key +0x28 scalar, 0.20 in every key
      ambientFarbe: rgb(k.ambient),
      hemisphaerisch: 0,
      nebelNah: k.fog[0],
      nebelRange: k.fog[1],
      nebelFarbe: [(k.fog[2] >> 16 & 255) / 255, (k.fog[2] >> 8 & 255) / 255,
        (k.fog[2] & 255) / 255],
    };
  }

  /* Light entities of block by=118, bx=117 (the Bree west gate block).
   * The diffuse property stores bytes [b, g, r, a]; [172,230,255,255] is
   * therefore rgb(255,230,172), a warm lantern white (NIGHT.md). Positions are
   * block-local client units (x east, y north, z up). Intensity is the wave
   * form's constant value. The double lantern is the lamp pair over the gate. */
  const lichter = [
    { name: 'LIGHT - double lantern (gate)', bx: 117, by: 118,
      pos: [66.93183135986328, 84.29491424560547, 397.6753234863281],
      rgb: [255, 230, 172], intensity: 0.6, range: 13.0, falloff: 0.3 },
    { name: 'LIGHT - single lantern (road east)', bx: 117, by: 118,
      pos: [90.05329132080078, 97.94603729248047, 392.2422790527344],
      rgb: [255, 230, 172], intensity: 0.6, range: 4.0, falloff: 0.1 },
    { name: 'LIGHT - single lantern (road north)', bx: 117, by: 118,
      pos: [93.76271057128906, 75.80894470214844, 392.66943359375],
      rgb: [255, 230, 172], intensity: 0.6, range: 4.0, falloff: 0.1 },
  ];
  // PoC world frame of poc.js: x = (bx - 119) * 160 + east, z = (by - 117) * 160
  // + north, y = the client's vertical units.
  for (const l of lichter) {
    l.welt = [(l.bx - 119) * 160 + l.pos[0], l.pos[2], (l.by - 117) * 160 + l.pos[1]];
  }

  window.MQL_NACHT = {
    keys, profil, lichter,
    quelle: { profil: 'client_general.dat 0x1A000000',
      lichter: 'client_cell_1.dat 0x80217576' },
  };
})();
