/* BreelandDefault / FairFairFair, daylight keys at +0x66C and +0x804
 * in client_general.dat 0x1A000000. Byte offsets and interpretation: SCENE.md. */
const BREE_SCENE = {
  sky: 'BreelandDefault', // client map 0x80117775 -> 0x18000000 -> 0x230000E9
  weather: 'FairFairFair', // 0x230000E8 and 0x15000007
  dayFraction: 0.5, // Assumption: pick the middle of the daylight plateau.
  // Assumption: inherit the atlas direction until the angle convention and
  // engine's sun trajectory are known. The DAT stores candidates 15 and 150.
  sunDirection: [-0.5, 0.72, 0.48],
  // DAT numbers, provisional mapping: scalar at key +20, white at +32.
  sunStaerke: 0.55,
  sunFarbe: [1, 1, 1],
  // DAT numbers, provisional mapping: scalar at +40 and ARGB at +44.
  // Assumption: normalize RGB directly; conversion into runtime colour
  // space and any independent hemispheric coefficients are not verified.
  ambient: 0.20,
  ambientFarbe: [226 / 255, 230 / 255, 240 / 255],
  hemisphaerisch: 0, // Assumption: no additional hemispheric term.
  // DAT numbers at +4/+8, in client world units (assumed). Treat the second
  // as range, since some keys store a value smaller than their first one.
  nebelNah: 300,
  nebelRange: 2500,
  // DAT +16 is 0x0061768A. Only RGB is supplied; alpha's runtime role is unknown.
  nebelFarbe: [97 / 255, 118 / 255, 138 / 255],
  // UserPreferences.ini: gamma=1.01, contrast=1.00, brightness=1.11.
  // Assumption: these map to gamma, contrast and brightness minus 1. The
  // client could instead apply them through the device gamma ramp.
  post: { gamma: 1.01, contrast: 1, brightnessOffset: 0.11 },
};
