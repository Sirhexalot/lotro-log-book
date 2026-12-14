# Flight controls — acceptance record

Date: 13 December 2026. Branch: `experiment/weltkarte`. No commit or push.

## Follow-up — A/D, clearance and manual preview

The three requested small follow-ups are implemented without changing the
renderer or object pool:

- A/D now strafe left/right on the same heading-relative horizontal axis as
  the normal view, with a damped side speed (target ±2 units/s). Both keys
  cancel. Contact stops side travel as well; Q lifts the camera free.
- The terrain clearance is now **1.5 display units**. This is a camera safety
  margin above terrain, not a local-relief parameter. It avoids keeping the
  viewpoint close to the ground. It does not guarantee clearance from grass,
  trees or buildings; object collision remains out of scope. The previous
  0.4-unit rationale is superseded.
- Manual preview: **http://127.0.0.1:8844/**, using the isolated after-copy
  `~/.cache/llb-weltkarte-3d/welt-flug`. The server is intentionally left
  running for the user, outside the heavy-run queue (no queue slot held).
  Served `welt.js` SHA-256: `ced8631276812509c09327d22e0a5f22464e8723623669e92d2b79346c459a09`,
  byte-identical to `experimente/weltkarte/3d/welt/welt.js`. Ports 8840 and
  8843 were not changed and still answer 200.

Evidence: `experimente/weltkarte/3d/test_flug_nacharbeit.js` executes the actual
flight-step functions extracted from `welt.js` in a deterministic Node context.
Assertions passed. No new headless browser or performance probe was launched.
These are synthetic terrain checks, not a substitute for the open manual
acceptance or for streamed-height safety:

- A/D after one second at yaw 0: X −1.437/+1.437, Z 0, height unchanged.
- A+D: X/Z 0. With yaw π/2, D moves along +Z by 1.437.
- D at 30/60/120 steps/s: X 1.453/1.437/1.429.
- Rising synthetic ground, W held for two seconds: minimum recorded clearance
  2.940 (lookahead is conservative), final speed 0, contact true. W+D likewise
  ends with forward and side speeds 0. Every internal step checks raw clearance
  against the new 1.5-unit threshold.

### Manual controls and checklist

1. Click **Fliegen** (or F). Check whether the mouse cursor locks and mouse
   movement steers the flight rather than merely rotating an orbit view.
2. Move the mouse horizontally: check turning and visible banking, followed
   by a smooth return to level. Move vertically: check pitch.
3. W accelerates; S brakes. A/D move sideways. Q rises; E descends.
4. Hold Space: check height hold while speed falls.
5. Approach a loaded slope while descending. Check that the viewpoint stays
   above terrain and speed falls to zero without boundary chatter. Use Q to
   lift clear before applying W again. The existing lookahead can raise the
   camera early; assess whether this feels smooth enough.
6. Escape must end flight, release pointer lock and restore ordinary dragging,
   wheel zoom, fit area and marker interaction.

Pointer lock is **still open for manual verification**, not declared passed.
Earlier performance numbers below apply to the preceding implementation;
they were not remeasured after this small A/D and clearance follow-up. Earlier
0.4-unit results and flawed approach images remain historical evidence only.

## Result before the follow-up

Implementation exists, but **full acceptance is not established**. The final paired performance run completed successfully. Several control measurements passed, while pointer lock, a genuine approach-to-touchdown sequence, and parts of the normal-view regression check remain open. No further implementation changes were made after the request to finish acceptance only.

## Files and isolated preview

- Source: `experimente/weltkarte/3d/welt/welt.js` and `welt.html`.
- Probe: `experimente/weltkarte/3d/probe_flugsteuerung.js`.
- Before copy: `~/.cache/llb-weltkarte-3d/welt-vorher`, port 8845.
- After copy: `~/.cache/llb-weltkarte-3d/welt-flug`, port 8844.
- Ports 8840 and 8843 and their served copies were not changed.
- Initial source SHA-1: `a74a5a0c13273124fc4346c8ad721446c0055e0d`.
- Tested after-copy SHA-1: `cddde6201cec3fdfa2c6782f3094323911cdbf49`.

The source was checked before the first write. The initial implementation was built against a copy of the object session's format-10 world, not against the older format-8 default world. Copies share the prepared input state; the source changes do not touch the object-package format.

## Paired performance measurement

Evidence: `vorher.json` and `nachher.json` in this directory. Chromium/Metal, 1440 × 900, DPR 1; identical programmed normal-view route.

- Idle, before → after: median 16.7 → 16.7 ms; p95 17.6 → 17.5 ms; median-derived fps 59.9 → 59.9.
- Glide with streaming: median 16.7 → 16.7 ms; p95 49.9 → 34.2 ms.
- Final idle: median 16.7 → 16.7 ms; p95 33.3 → 17.7 ms.
- After-run final idle maximum was 83.4 ms, versus 66.6 ms before. The requested p95 did not regress; this isolated maximum did.
- One-minute load averages at before start/end: 2.76/2.87; after: 3.05/2.90.
- No other headless probe was present at the checked start boundaries. Heavy-run admission was used. Continuous exclusivity was not instrumented.
- An earlier 20-fps run under high machine load is excluded from this comparison.

These are normal-view performance measurements, not matched before/after flight-mode frame rates (the before version has no such flight mode). They do not establish flight-mode performance at every terrain location.

## Controls

- Mouse movement: virtual-stick deflection changed from 0 to approximately 0.94; return toward centre passed the probe's decay check. The implementation uses yaw/pitch rates rather than immediate orientation jumps.
- **Pointer lock remains unproven:** `einstieg.verriegelt` was false in the final headless run. The test did not require pointer-lock success, so its general green result must not be used to claim this requirement passed.
- Banking: yaw rate −0.9883 rad/s; roll −0.3899 rad (−22.34°), returning to −0.0045 rad (−0.26°). `bilder/nachher/schraeglage.png` visibly shows banking.
- W: speed samples 3.533, 4.067, 4.600, 5.133, 5.667, 6.200. S: 5.250, 4.500, 3.750, 3.000, 2.250, 1.500. Limits reached: 14 and 0.8 units/s.
- Q increased height; E decreased it. Space held absolute height exactly in the scripted sample (3.178) while speed fell from 3 to 0.644.
- Escape left flight mode and reset the flight button. Pointer unlock cannot be claimed because a lock was not obtained.
- 30/60/120-Hz steps produced the same final speed 8.4. Final heights: 9.605/9.579/9.566; Z: −24.107/−24.160/−24.187. Small integration differences remain. Several samples reported terrain height 0 because the scripted flight outran loaded ground; those samples do not prove collision safety with streaming or missing height data.
- A/D work remains in the normal-view code but is not used by the new flight controller. Arrow keys remain in the minimap handler, whose movement is disabled while flying. Full preservation of those controls in flight is not established.

## Ground collision

- The implementation uses the existing height query with house-height adjustments excluded, plus forward samples; object collision is not implemented.
- **Current threshold is 0.4 display units**, not the example 1.5. This was changed during implementation based on the small loaded terrain relief. That rationale does not itself justify reducing clearance: a 1.5-unit guard would still operate on descent. Threshold choice needs review; it is not an approved acceptance change.
- Final recorded clearance: 0.400; speed: 0; contact: true. It remained at the same recorded XYZ after 40 further neutral steps, proving stationary contact for that test state.
- However, the setup sampled missing ground as 0 and touched down during its initial unlogged guard step. The final logged sequence therefore **does not prove a continuous flight into a mountain**.
- `hang-anflug.png`, `hang-vorher.png`, and `hang-nachher.png` exist but already show contact. They are not valid before/after touchdown evidence. The image also contains missing terrain tiles.
- The lookahead clamp may raise the camera immediately to the maximum forward terrain height. Smooth touchdown/lift-off and no jumps at low frame rate were not established by this probe.
- Future object collision should be added as a swept camera-volume test against spatially indexed object bounds before committing the flight position; keep it separate from terrain clearance.

## Normal-view regression checks

- Wheel zoom: orbit distance 8 → 6.56 before and after.
- Fit area: returned distance to 8 before and after.
- Drag probe recorded no yaw/pitch change; this is expected for a ground-grab drag, but it did not record XY movement. Drag preservation is therefore not proven.
- Marker probe found no visible marker and did not open a card. Marker-click acceptance is open.
- No page/console errors were recorded in the final pair.

## Evidence and remaining work

All JSON and PNG evidence is under this directory. The probe currently reports boolean checks without failing its exit code for false checks; green process exit alone is insufficient for acceptance.

Open: actual pointer lock; real logged approach and touchdown over loaded terrain; agreed clearance threshold; missing-height/streaming safety; smooth lift-off; A/D/arrows preservation; ground-grab displacement and a visible marker click. These are reported rather than addressed because the final instruction explicitly prohibited further implementation work.
*** End Patch
