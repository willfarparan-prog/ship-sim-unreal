# ShipSim audit and roadmap (Phase 2)

Written 12 December 2026 from the code on branch `phase1/review`, for UE 5.8.1
on a MacBook Air M5. Nothing in this file has been built yet: it is the plan,
for you to choose from.

How to read the ratings:

- **Effort**: S = hours, about one working session; M = a few days; L = a week
  or more.
- **Risk**: what can go wrong. *Low* means it adds something without changing
  how the boats behave. *Medium* means it changes behaviour, but a test can show
  the change. *High* means the handling or the look changes and you have to
  judge the result.
- **Parity**: the 18 `Tools/parity` checks compare SimCore with recorded runs of
  the browser game, using the browser's own forces (`Vessel::classicHydro`). New
  physics goes into the newer force model (`Hydro.h`) or behind its own switch,
  so the checks keep passing. `handling.sh` becomes the check for the new
  physics (see milestone M1).

The numbers below come from `Tools/parity/handling.sh`, run today on this
branch ("new" forces):

| Boat | Full ahead | Turning circle: advance / tactical diameter | Crash stop | Roll period | Rough sea |
|---|---|---|---|---|---|
| Harbour tug, 32 m | 11.8 kt | 2.3 L / 0.7 L | 2.1 L, 19 s | 7.2 s | worst roll 26° |
| Oil tanker, 245 m | 13.0 kt | 4.3 L / 4.9 L | 8.3 L, 566 s | 13.8 s | 0.4° |
| Container ship, 220 m | 19.0 kt | 4.3 L / 4.7 L | 7.2 L, 298 s | 31.5 s | 6.9° |
| Go-fast, 12.5 m | 59.9 kt | 18.4 L / 30.8 L | 18.9 L, 14 s | 2.6 s | **capsizes (roll 180°)** |
| Superyacht, 50 m | 15.3 kt | 2.3 L / 2.5 L | 1.9 L, 21 s | 6.9 s | worst roll 23.5° |

The integration step is not the problem. With time steps from 1/60 s up to
2 s, every boat finishes within 0.0 m of where the 1/60 s run does. The two big
ships also meet the IMO manoeuvring limits: advance under 4.5 L, tactical
diameter under 5 L and crash stop under 15 L. The go-fast capsizes because of
how her forces are modelled, not because of numerical error (see A1 and A5).

---

## A. Boat dynamics and hydrodynamics (highest priority)

### A1. Buoyancy, waterline, where forces act

**Now.**
- **Buoyancy method.** Each hull is cut into vertical "pillars" (56 to 152 per
  boat, from `boats.json`). Each tick the water is sampled once at every pillar.
  The sample uses the wave height, plus a pressure-depth height so that short
  waves push less on a deep hull. Each pillar's buoyancy force acts at the
  centre of its own wet part, so the centre of buoyancy and the righting moment
  emerge from the pillars.
- **Mass properties.** Mass, centre of gravity (from KG plus a trim offset) and
  inertia (radii of gyration) come from the pillars and the `physics` block.
  Inertia is diagonal: three numbers, with no cross terms.
- **Already modelled.** Deckhouse pillars float her if she rolls far over. Also
  modelled: slamming, water shipped on deck (`DeckWater`), and planing lift with
  a correction for the V of the hull (deadrise) when she heels.

**Gaps versus a realistic sim.**
- **Large heel angles.** Depth is measured straight down, but a pillar's length
  runs along the boat's own vertical. Once she heels past about 20–30°, a
  pillar's wet length is wrong by about the cosine of the heel. The flare and
  topsides that a real hull rolls onto aren't in the model either. So the
  righting-arm (GZ) curve at large angles is only roughly right, and that curve
  decides whether a boat recovers or capsizes. This is the most likely cause of
  the go-fast capsize.
- **No measurement of stability.** Nothing reports the righting-arm curve, GM,
  or the heave and pitch periods, so nobody can check them against real values.
- **No cross terms of inertia.** Fine for symmetric hulls; noted only.

**Recommended approach.**
1. Add a stability report (static, in SimCore, run by `handling.sh`). It heels
   each boat 0–90° in calm water, lets her trim freely, and prints GM,
   righting arm against heel, the angle of maximum righting arm, the angle of
   vanishing stability, and heave/pitch/roll periods. (S)
2. Correct the pillars at heel: measure wet depth along the pillar's axis, and
   give each hull-side pillar a "wall" so the topsides add buoyancy as they go
   under. Check the result with the report above, against the GZ shape you'd
   expect for each hull type. (M)
3. Optional and larger: mesh buoyancy, where the hull's own triangles are
   clipped at the waterline (the method most modern boat games use). It gets
   the righting-arm curve, wetted area and slamming right at any attitude. It
   costs more CPU per boat, so use it only on the boat you drive, behind a
   switch, with pillars as the fallback. (L)

**Effort** S, then M (L for mesh buoyancy). **Risk** high: rolling and
capsizing change, which is the point. **Depends on** M1 (measuring).
**From you**: for any boat based on a real vessel, its GM or roll period if
known, and how far she should be able to heel and still come back.

### A2. Hull resistance, planing, squat and trim

**Now.**
- **Resistance.** Skin friction from the ITTC-57 line with a form factor of
  1.15, plus a wave-making term. The wave-making term is scaled so each boat
  reaches her rated top speed exactly.
- **Planing.** Planing hulls get a hump in resistance near Froude number 0.9,
  a trim moment that lifts her bow over the hump, and lift that grows with the
  square of speed.
- **Shallow water** (`Shallow`). Squat, more drag, heavier steering, bank
  effect and grounding are all modelled.

**Gaps.**
- **One calibration point.** Resistance is calibrated only at top speed, so
  the speed at each throttle setting between is approximate. The telegraph
  speeds above look plausible, but nothing checks them.
- **Planing shortcuts.** Planing uses a generic curve rather than Savitsky's
  method, which depends on deadrise, LCG and beam. Running trim isn't checked
  against real numbers.
- **No trim tabs or drive trim** on the planing boats. On a real go-fast or
  yacht these are main controls.

**Recommended approach.**
- Add an optional speed-to-resistance table per boat in the JSON. An offline
  tool (`Tools/hydro`, Python) fills it from Holtrop–Mennen for displacement
  hulls and Savitsky for planing hulls, using the hull's main dimensions.
  `Hydro::Resistance` reads the table when it is present. (M)
- Add trim tabs and drive trim as a pitching moment and lift on planing hulls.
  This belongs with the controls (A4). (S–M)

**Effort** M. **Risk** medium: speeds at each throttle setting change slightly,
and `handling.sh` shows by how much. **Depends on** M1. **From you**: real
speed and RPM tables if you have them (sea-trial sheets, brochure figures).

### A3. Added mass, damping, natural periods

**Now.**
- **Added mass and inertia** are set from hull shape on every axis: sway, heave,
  surge, pitch, yaw and roll.
- **Roll damping** has a linear part, a quadratic part and a part that grows
  with speed (much more for a planing hull). The linear part is held to a share
  of critical damping.
- **Bilge keels and fin stabilisers** are modelled (`Stabilisers`).
- **Roll periods** (7–14 s for the tug, yacht and tanker) are in the right range.

**Gaps.**
- **Container ship roll.** Her 31.5 s period is at the long end for a ship that
  size; 20–30 s is typical. She also takes 51 s to settle.
- **Missing coupling.** Added mass is constant and diagonal. The sway-yaw
  coupling that real manoeuvring models (MMG) use is missing, which matters
  for how a ship drifts sideways in a turn.
- **Untested heave and pitch periods.** They aren't measured at all.

**Recommended approach.**
- Report all three periods (from A1's report).
- Set the container ship's KG so her GM gives a period of about 25 s, if you
  agree.
- Leave the MMG-style coupling until M1's tests show turns are wrong.

**Effort** S. **Risk** low–medium. **From you**: whether the container ship
should roll faster.

### A4. Propellers, rudders, engines, thrusters

**Now.**
- **Propeller.** Thrust is bollard pull × (revs)² × (1 − 0.5 × advance ratio):
  each screw loses thrust as the water comes at it faster. Astern gives 60%.
  A single screw has prop walk.
- **Rudder.** Lift and drag work in the propeller's wash. The rudder feels the
  stern swinging sideways, and loses about 35% of its lift past 35–52° (stall).
  Going astern, the rudder works weakly and the wrong way round.
- **Azimuth drives** on the tug turn the whole thrust vector. The container
  ship has a bow thruster.
- **Engine.** The engine is a first-order lag: commanded power is approached
  over `engineLag` seconds. RPM is worked out from the lever, not simulated.
  There are fuel burn, engine start and stop, and twin screws with one engine
  stopped pushing off the centreline.

**Gaps.**
- **One throttle for all engines.** `Vessel::throttleCmd` is a single value.
  The yacht and go-fast have two throttle levers in their cockpit models, but
  you can't split them. Real twin-engine boats dock by splitting the throttles,
  so this is the biggest controls gap.
- **No engine model.** There is no torque curve, governor or load, so RPM
  doesn't sag when the screw is loaded. There is no gearbox or clutch delay
  (real boats pass through neutral), and no shaft brake.
- **No ventilation or cavitation.** A go-fast leaving the water should lose
  thrust and over-rev. Today the screw just stops when it is above the water,
  with no RPM flare.
- **No joystick or dynamic positioning** for the yacht. Real superyachts have
  both; this is optional.

**Recommended approach.**
- Add per-engine levers: `throttleCmd` becomes one value per engine, each
  engine gives its own thrust at its own lateral offset, and the helm gets a
  split-throttle input (keys and gamepad triggers).
- Add a simple engine model: a torque curve shaped as a fraction of rated
  torque at each RPM, a governor, and propeller torque that grows with RPM
  squared, so RPM settles where they balance. Shifting gear passes through
  neutral with a short delay.
- Add ventilation: thrust fades and RPM flares when the propeller is near or
  above the surface (the code already measures `propWater`).

**Effort** M. **Risk** medium: docking and stopping feel different, and the
parity checks stay on the old forces. **Depends on** D1 (one input layer), so
that split throttles are bound to keys once. **From you**: engine data per
boat if you have it (rated power and RPM), and whether you want the joystick.

### A5. Wind, current, wave forces, extreme behaviour

**Now.**
- **Wind** pushes on side and front areas, proportional to the square of the
  relative wind, with gusts.
- **Current** is in the relative flow (Gulf Stream, tides in the channels).
- **Wave forces.** Waves push the hull (Froude–Krylov) using the water's
  horizontal acceleration over the submerged volume. Added mass moves with
  that water too.
- **Slamming** is modelled, with extra force under the bow. Water shipped on
  deck weighs her down.

**Gaps.**
- **Wind coefficients.** These don't vary with the wind angle (as in
  Isherwood's or Blendermann's tables). Real wind yaw moment peaks around 30°
  and 150° off the bow, which decides how a ship sits in wind at slow speed.
- **No wave drift force.** Real ships drift slowly down-wave in a seaway; here
  that is missing.
- **Parametric rolling and broaching** could come out of the model: the pillars
  see the waterplane change as a wave passes, and the wave push is there. But
  no scenario tests either one, so nobody knows whether they happen, or happen
  too easily. The go-fast capsizing in following seas may be exactly this.

**Recommended approach.**
- Wind coefficients against angle, one generic table per hull type (S).
- Mean wave drift force from significant wave height and the boat's beam (S).
- Three scenario tests in `handling.sh`, each with pass/fail limits you sign
  off:
  - a container ship in head seas with the wave period near half her roll
    period (parametric roll);
  - the go-fast in following seas at speed (broaching);
  - the yacht beam-on to swell.

  (M)

**Effort** M. **Risk** medium–high: you decide what "right" looks like for
extreme seas. **Depends on** A1's corrected stability first.

### A6. Mooring, anchoring, docking contact, collisions, grounding, damage

**Now.**
- **Lines, fenders and anchor.** Mooring lines and towlines are modelled as
  springs with winches (`Lines`). Fender lines sit along piers (`Fenders`). The
  anchor has chain and depth limits and can drag (`Systems`).
- **Collisions** are worked out in the water plane, using capsule hulls with
  impulses that include spin: boat against shore, and boat against boat.
- **Grounding** uses the depth grid, with a "holed" flag over 2.5 m/s.
- **Jobs** fail on heavy contact.

**Gaps.**
- **No flooding.** Being holed sets a flag but nothing floods: there are no
  compartments, no down-flooding through openings, and no bilge pumps.
- **Flat collisions.** Collisions are 2D, so a bow riding up on a quay or a
  heeled boat's topsides can't touch anything.
- **No damage** beyond failing a job.

**Recommended approach (optional, your call).**
- A compartment flooding model: three to six compartments per boat from the
  pillars, inflow through a breach that grows with the square root of depth,
  pumps, and weight that moves the centre of gravity. The existing deck-water
  code is the starting point. (L)
- 3D contact is not recommended yet. The game is about sea handling, and 2D
  plus grounding covers docking.

**Effort** L (flooding). **Risk** medium. **From you**: whether you want
damage and sinking at all.

### A7. Per-vessel data and validation

**Now.**
- Each boat is one JSON block in `boats.json` (plus `Data/Extra/*.json`):
  dimensions, pillars, the `physics` block, systems, fittings, camera.
- A number of tuning constants are still in code: yaw gain, slam start, deadrise
  lift, wake fraction, live range.
- `handling.sh` prints manoeuvring numbers but has no targets: it fails only if
  something blows up.

**Gaps.**
- No Data Assets. That was deliberate: SimCore stays free of Unreal code so the
  parity checks can build it with plain clang.
- Nothing checks the boats against real-world values.

**Recommended approach.**
- **Data.** A `UShipVesselData` Data Asset per boat, edited in the editor, that
  reads and writes the boat's JSON block. SimCore keeps reading JSON. You get
  the editor's forms and validation, and the parity checks keep working.
  Constants that differ by boat move into the JSON. This needs your decision
  (see "Things I need from you").
- **Validation.** A `validation` block per boat, with target ranges for speed
  at each order, turning circle, crash stop, roll period, GM and
  vanishing-stability angle. `handling.sh` turns red when a boat leaves its
  ranges, printed as a table you can read. Default ranges come from the IMO
  manoeuvring standards and typical values for each hull type; you narrow
  them where you know the real boat.

**Effort** M (Data Asset round-trip), S (validation targets). **Risk** low.

### A8. Numerical stability, sub-stepping, async physics

**Now.**
- **Step size.** Fixed 60 Hz ticks with 4 substeps (240 Hz) of semi-implicit
  Euler. Drawing interpolates between the last two ticks. Frame time is capped
  at 0.1 s, so the game slows down rather than spiralling.
- **Proven stable.** `handling.sh` shows the same result at any step length
  (0.0 m apart even at 2 s steps).
- **Boats are not Chaos bodies.** They are kinematic actors placed from SimCore,
  so Unreal's async physics tick does not apply to them.

**Recommendation.** Keep it. Moving boats into Chaos would mean losing the
parity checks and the exact match between the physics and the waves, for no
gain. Only two optional changes are worth noting:
- If many player-controlled boats are ever live together, move `SimTicks`
  (0.33 ms now) to a worker thread.
- Use a mid-step water sample if mesh buoyancy (A1.3) is adopted.

**Effort** none now. **Risk** none.

---

## B. Waves and water

**Now.** The water is already the strongest part of the project.
- **The sea.** A Tessendorf FFT sea in three cascades (1000 m, 163 m and 26 m
  tiles, 256² each). The spectrum is a JONSWAP wind sea (peak enhancement 3.3)
  spread around the wind, plus a separate swell. Choppiness sharpens the crests.
- **Sheltered water.** Fetch-based shelter makes a younger, steeper sea in
  sheltered water, not just a smaller copy of the open ocean.
- **How it runs.** It is worked out on a worker thread, 20 snapshots a second,
  0.2 s ahead. The same snapshots go to the boats (CPU) and to `M_Ocean` (GPU).
- **Physics matches the visuals by construction.** Both read the same numbers,
  and `Tools/parity/fftsea.sh` checks it.
- **Foam.** Whitecaps where the surface squeezes (the Jacobian), plus a 1 km
  foam accumulation map (two RGBA16f render targets) that keeps hull and wake
  foam.
- **Wake and spray.** A CPU wave simulation of the wake around your boat
  (`WakeSim`), bow-wave strips, foam ribbons, spray streaks and spindrift.
- **Shading.** Fresnel, a subsurface-scattering tint, sky reflection, and hulls
  seen through the water (`AShipUnderwater`).
- **Shore.** Surf and shore distance maps.

**Gaps.**
- **The surf is matched by hand.** It is the one part that is not shared: it
  exists twice, in `Surf.h` (physics) and `Tools/unreal/surf.hlsl` (shader).
  Change one and the boats and the drawn surf drift apart with no test
  noticing.
- **Propeller wash.** The prop's churned water astern only shows as part of the
  wake foam; there is no visible prop-wash boil when going astern or using the
  thruster in harbour.
- **Hull-contact foam** is there (the hull list feeds the foam map), but there
  is no thin white line where the hull meets the water at rest.
- **Reflections** are screen-space only (`r.ReflectionMethod=2`): hulls and
  shore lose their reflection at the screen edge. This is a choice made for
  cost on the M5.
- **Fixed resolution.** The FFT size is fixed at 256 on the CPU. 512 would
  give finer chop, at four times the worker-thread cost.

**Recommended approach.**
- **Surf.** Generate `surf.hlsl`'s constants and formula from `Surf.h`'s
  numbers with a small script, and add a parity check that evaluates the same
  points both ways (the HLSL ported to C++ in the test) and fails on any
  difference. (S–M, risk low)
- **Prop wash and thruster boil.** Add a foam and bubble source at the
  propeller and thruster positions, scaled by thrust and RPM. Feed it into the
  existing foam map and spray system. (S)
- **Waterline foam line.** Add a thin foam band where the hull meets the water,
  from the hull list already passed to the foam map. (S)
- **Keep the water system.** Don't swap it for a plugin: nothing free beats
  what is here, and every option would break the CPU/GPU match (see below).

**Effort** S–M. **Risk** low. **From you**: nothing, unless you want a
specific look (reference photos help).

### Free plugins, projects and downloads

Checked 12 December 2026. Everything here is free; nothing paid is listed.

| What | Licence | UE version | Maintained | Use it? | Who installs |
|---|---|---|---|---|---|
| Epic **Water** + **Buoyancy** plugins (in the engine) | Unreal EULA | 5.8, marked *Experimental* in the install | Epic | **No.** Gerstner-style waves, not FFT; its buoyancy needs Chaos bodies and would replace SimCore's better model | — |
| Epic **Enhanced Input** (in the engine) | Unreal EULA | 5.8, stable | Epic | **Yes**: input actions and remapping; the base for D1 | I can enable it |
| Epic **Common UI** (in the engine) | Unreal EULA | 5.8, stable | Epic | Maybe, for gamepad-friendly menus; not needed now | I can enable it |
| Epic **MetaSounds** (in the engine) | Unreal EULA | 5.8, stable | Epic | Later, for interior and exterior sound mixing and engine-order sound (E) | I can enable it |
| Epic **StateTree** (in the engine) | Unreal EULA | 5.8, stable | Epic | Optional, for the walker's sit/stand/climb states (C) | I can enable it |
| Epic **GameplayCameras** (in the engine) | Unreal EULA | 5.8, *Experimental* | Epic | No, for now: the camera code is small and works | — |
| Epic **Mover / ChaosMover** (in the engine) | Unreal EULA | 5.8, *Experimental* | Epic | No: Character Movement is stable and already handles moving decks | — |
| Epic **OpenXR** (in the engine) | Unreal EULA | 5.8, stable | Epic | Only on a Windows PC with a headset; there is no OpenXR runtime for a Mac to use | You (hardware) |
| [Unreal-iFFT-Ocean-Simulation](https://github.com/BjoernTroldahl/Unreal-iFFT-Ocean-Simulation/) | MIT | 5.3 | One-person student project | No: a reference only; less complete than ours | — |
| [OceanFFTWaterSystem](https://github.com/Abhijit2401/OceanFFTWaterSystem) | Not checked | 5.4+ | Unknown | No: GPU compute FFT with no CPU readback, so it would break the physics match | — |
| [UE5-FFT-Ocean](https://github.com/JiaT-T/UE5-FFT-Ocean) (Niagara GPU FFT study) | Not checked | 5.6 | Study project | Reference only, if the FFT ever moves to the GPU | — |
| [FluidForge](https://github.com/AlfonsoPrograms/FluidForge) | MIT | UE5 | Active | No: shallow-water simulation; its buoyancy coupling is still on its roadmap | — |
| **Quixel Megascans** on Fab | Fab Standard Licence (commercial use allowed) | any | Epic; made free again in November 2026 | **Yes**, for interiors and dock surfaces (E) | You: through your Epic/Fab account |
| **Megaplants** on Fab | Fab Standard Licence | 5.7+ | Epic | Optional: could replace some scanned trees, maybe cheaper on shadows | You |
| [Poly Haven](https://polyhaven.com) textures, HDRIs, models | CC0 (no credit needed) | any | Active | **Yes**: metals, painted steel, wood decks, fabrics | I can fetch with a script, like the plants |
| [ambientCG](https://ambientcg.com) materials | CC0 | any | Active | **Yes**: same uses; good trim-sheet sources | I can fetch |
| [Freesound](https://freesound.org) recordings | per sound: CC0 or CC-BY (avoid NC) | any | Active | Yes, for switches, wipers, alarms and the radio; each sound's licence must be recorded in SOURCES.md | You download (it needs an account); I prepare them |
| Sketchfab downloadable models | per model; CC-BY needs credit | any | — | Case by case (instruments, chairs) | You download; I import |

Sources for the plugin and asset facts:
- Water and Buoyancy are marked experimental in the UE 5.8 `.uplugin` files in
  your engine install.
- [Water Buoyancy Component docs](https://dev.epicgames.com/documentation/en-us/unreal-engine/water-buoyancy-component-in-unreal-engine)
- [CG Channel: Megascans free again (Nov 2026)](https://cgchannel.com/2026/11/epic-has-made-megascans-free-again-for-good-this-time)
- [Digital Production: Megascans free again](https://digitalproduction.com/2026/11/13/quixel-megascans-free-again)

Before anything from Fab ships in a build you share, check the current Fab
licence text yourself. I read news reports of the change, not the licence.

---

## C. Player presence: third person, first person, walking

**Now.**
- **Three camera modes:** chase, helm and top-down, plus on foot (Tab) in first
  or third person.
- **The walker.** An Unreal Character (Epic's mannequin, or your own rigged
  character via `Tools/walker/rig.py`) standing on the boats' own meshes
  (complex collision). It is based on the moving boat: it rides her, and keeps
  her velocity, turn included, when it jumps off (custom
  `UShipWalkerMovement`).
- **Deck forces.** A hard turn or a falling deck shoves you; enough lurch
  throws you down (`Stunned`). You stop at an unrailed edge, and the walker
  won't stand on a hull that is under water.
- **Tick order is right.** The walker ticks after the game mode places the
  boats, so the floor is where it will be drawn.
- **Camera on foot.** It turns with the boat's heading but stays level with the
  horizon, which is already the comfortable choice. The third-person camera
  pulls in short of walls and never goes under the water.
- **The helm camera** is fixed to the boat, roll and pitch included, with free
  look.
- **Large coordinates.** UE5's large-world coordinates (doubles) cover the
  ~100 km map, so no origin shifting is needed and none is used.

**Gaps.**
- **Instant transitions.** Tab swaps between helm and deck in one frame: no
  sit or stand animation, and no walking to or from the helm seat.
- **No seats.** You can't sit anywhere but the helm, and the helm "seat" is only
  a camera position.
- **No comfort options.** The helm camera can't be held level with the
  horizon, and there are no settings for head bob, camera smoothing, field of
  view or a motion-sickness vignette.
- **No interior volumes.** Nothing marks "inside", so rain, wind sound, the
  sea's sound and lighting don't change when you step into the wheelhouse.
- **No doors, ladders or hatches.** You walk wherever the collision allows.
- **High-speed stress.** At 35 m/s the based movement relies on tick order. It
  works, but a fast turn in heavy seas is the case most likely to show jitter;
  no test runs it.

**Recommended approach.**
- **One "presence" state machine** in the game mode, or StateTree if you
  prefer editing it visually: External → Seated (helm or any seat) →
  Standing → Walking. Each seat is a small component on the boat with an
  entry point, a seated eye position and the controls it gives (the helm seat
  gives the helm; a passenger seat gives only look). Moving between states
  blends the camera over 0.3–0.5 s and plays the mannequin's sit/stand clips.
  (M)
- **Comfort settings** in the pause menu:
  - helm camera "horizon lock": pitch and roll counter-rotated, from 0 to 100%;
  - head bob on or off;
  - field of view;
  - camera smoothing;
  - vignette in rough seas.

  (S)
- **Interior volumes.** A box (or a few) per wheelhouse in the boat data.
  Inside, rain and wind are muted, the sea sound changes to the interior mix,
  and the rain-on-glass effect turns on (E). (S–M)
- **A walker stress test** in the test harness: walk the go-fast's deck in a
  hard turn at full speed in a moderate sea, and log any frame where the
  walker leaves the deck or the camera jumps more than a set distance. (S)

**Effort** M overall. **Risk** low–medium: it is new behaviour, and the boats
don't change. **Depends on** D1 (interactions, so seats are "use this"
points). **From you**:
- Which seats matter: helm only, or also chart table, flybridge and
  passenger seats?
- Do you want ladders and doors, or is free walking fine?

---

## D. Interactive instruments and controls

### D0. Inventory

**Now.** Instruments are drawn by SimCore (`CockpitFaces`, ported from the
browser), painted into textures on the wheelhouse screens, and also shown on
the bridge console overlay (`UShipConsole`) and the HUD. Moving parts (wheel,
levers, azimuth heads) are rigged by name to signals (`cockpits.json`:
`steer`, `throttle`, `order`, `az0`, `power`, `thruster`). The keyboard and
gamepad drive everything; the console overlay takes mouse clicks. There is no
clicking on parts in the 3D wheelhouse.

| Instrument / control | Tug | Tanker | Container | Go-fast | Yacht | Notes |
|---|---|---|---|---|---|---|
| Throttle / telegraph | levers (azimuth) | telegraph | telegraph | lever | lever | One value for all engines (see A4) |
| Helm / wheel | azimuth heads | wheel | wheel | wheel | wheel | Wheel springs back on the go-fast |
| Rudder angle indicator | azimuth face | ✓ | ✓ | – | – | Small boats show steering on their gauges |
| Compass / gyro repeater | ✓ | ✓ | ✓ | – | conning | Yacht shows heading on its conning screen; the go-fast has none |
| GPS / chartplotter | chart | chart | chart | chart | chart | Latitude and longitude shown on chart faces |
| Radar (with CPA/TCPA target) | ✓ | ✓ | ✓ | – | ✓ | Radar has closest-approach warnings; no full target list (ARPA) |
| Depth sounder | – | ✓ | ✓ | – | ✓ | |
| **AIS** | – | – | – | – | – | **Missing**: traffic has names and positions, so an AIS list and targets are easy |
| VHF radio | ✓ | ✓ | ✓ | – | ✓ | Channel only; no calls |
| Engine gauges (RPM, oil, temperature, volts) | – | RPM | RPM | ✓ | ✓ | |
| Fuel | – | – | – | gauge | engines face | Fuel is simulated for every boat but shown on few |
| **Bilge** | – | – | – | – | – | **Missing**: nothing to pump (see A6) |
| Lights (navigation and deck) | key | key | key | switches face | key | No switch panel except the go-fast's |
| Horn | key | key | key | key | key | Sound already done |
| Autopilot (heading and track) | ✓ | ✓ | ✓ | – | ✓ | |
| Rate of turn, speed log, wind, clock, alarms | – | ✓ | ✓ | – | – | Ships' bridges |
| Bow thruster | – | – | ✓ | – | ✓ (keys) | |
| **Trim tabs / drive trim** | – | – | – | – | – | **Missing** (A2) |
| **Split throttles, joystick** | – | – | – | – | – | **Missing** (A4) |
| **Wipers, searchlight** | – | – | – | – | – | **Missing** (E) |
| Anchor windlass | key | key | key | key | key | |

### D1. One interaction system and a data-binding layer

**Recommended approach.**
1. **Enhanced Input.** Move the polled `IsInputKeyDown` calls to Input Actions
   with mapping contexts: Helm, OnFoot, Menu, Console. Behaviour stays the same
   (a refactor commit), and you gain key remapping. (M, risk low; the test
   flags that fake keys need a small adapter)
2. **Signals.** A signal registry in SimCore: named values that read from and
   write to the boat (`throttle.0`, `throttle.1`, `rudder`, `lights.nav`,
   `ap.course`, `vhf.channel`, `wiper`...). Each signal has a getter, an
   optional setter, a range and a step. `cockpits.json` already names signals
   for its moving parts, so this extends that system rather than replacing it.
   SimCore keeps owning the truth; the Unreal side never touches `Vessel`
   directly.
3. **Interaction component** (`UShipControl`) placed on cockpit parts from
   `cockpits.json`. Each has a kind (button, toggle, rotary knob, slider/lever,
   wheel), a signal, and an optional detent table. A trace from the eye (or
   the mouse cursor, when the cursor is shown) finds the part under it,
   highlights it and shows a tooltip.
   - Click a button or toggle.
   - Drag or scroll a knob or lever.
   - Drag the wheel to turn it.
   - Keys keep working and move the same signals, so the 3D lever moves when
     you press the key.
4. **What draws each instrument.** Keep the existing approach and extend it:
   - **Rendered displays** (render target / transient texture, drawn by
     SimCore's `Draw2D`): radar, chart, conning, echo sounder, autopilot, AIS,
     VHF, multifunction displays. They already work this way. Don't move them
     to UMG: they would be drawn twice (console and wheelhouse) and lose the
     parity checks that compare them with the browser's pictures.
   - **3D animated parts:** needles of analogue gauges where the model has
     them, wheel, levers, telegraph, switches, wipers.
   - **UMG** for menus, help and the tooltip only.

**Effort** M–L. **Risk** low–medium: a new system; the old keys stay.
**Depends on** nothing (it comes first in D). **From you**: whether you want
to operate the controls by clicking them with the mouse (desk play), by
looking at them, or both.

### D2. VR readiness

VR needs a Windows PC and a PC VR headset (Quest over Link, or similar):
Unreal's VR support (OpenXR) has no runtime on macOS. To keep the door open
anyway:
- **Every control is a signal with a range** (D1), so a hand can grab it the
  same way a mouse drags it.
- **No information only on the HUD.** Everything needed at the helm is also on
  an instrument.
- **Comfort options apply** (C): the horizon-locked helm view especially.
- **Frame budget.** VR needs 72–90 fps per eye, about twice the current
  per-frame GPU cost. The M5 would not run it; a PC would.

**Effort** to make it ready: S, as part of D1. **Effort** to ship VR: L, on
other hardware. **From you**: whether VR is a goal, and on what hardware.

---

## E. Interior realism

**Now.**
- **Lighting.** No Lumen (`r.DynamicGlobalIlluminationMethod=0`), screen-space
  reflections, no virtual shadow maps. Wheelhouses are lit by the sun, the sky
  light and a few lamps, so inside them looks flat, especially by day.
- **Glass.** One clear glass material (`M_Clear`). No rain, spray or salt on
  the windows, and no wipers.
- **Materials.** Every boat and cockpit material is a glTF import (an
  Interchange `MI_Default_Opaque` instance), one per glb material. There is no
  project master material, no wear or dirt layer, and no wet look in rain.
- **Sound.** Engine, sea, wind, rain, horn and alarms are synthesised
  (`SoundSim`), plus two sea recordings. There is no inside/outside mix, and no
  vibration: no camera or gamepad shake from the engine or slamming.

**Gaps versus a realistic sim.**
- Lighting inside is flat.
- No weather on the glass.
- Materials can't be swapped as packs, because each boat's materials are their
  own instances of an engine material.
- There is no sense of being inside a working vessel: no vibration, dirt,
  wear or wetness.

**Recommended approach.**
1. **Master materials** (S–M, risk low, looks the same at first):
   - `M_ShipMaster`, with texture parameters (base colour, normal, ORM), trim
     sheet support, a world-aligned grime layer, a wetness parameter driven by
     the weather (darker, glossier), and a paint/metal/wood switch.
   - `M_ShipGlass`, with rain drops (scrolling drops in a material function;
     no plugin needed), salt haze, a wiper mask, and fogging at night.
   - A small editor script (`Tools/unreal/`, Python, like `setup.py`) that
     re-parents every boat and cockpit material instance to the master and
     copies its textures across. After that, swapping a texture pack means
     changing parameters on the instances or on one material.
   - Texel density: aim for 512 px per metre on interior surfaces you see up
     close, 256 px per metre on decks, and trim sheets for rails, panels and
     cables.
2. **Lighting inside** (M, risk medium, GPU cost):
   - Test Lumen in the wheelhouse only, with a post-process volume. Measure it
     with `bench.sh` at the helm. The M5 has about 3–4 ms of headroom at
     60 fps, and Lumen will likely use most of it.
   - Otherwise, fake it: a few unshadowed fill lights per wheelhouse from the
     boat data, plus reflection captures. Cheap, and it may be all the M5 can
     afford.
3. **Weather on the glass and wipers** (S–M): rain amount and spray from the
   sim drive the glass material; a wiper is a signal (D1).
4. **Sound and vibration** (S–M):
   - interior/exterior mix driven by the interior volume (C);
   - engine vibration as a small camera shake at the helm, from RPM;
   - slamming as a sharp kick;
   - gamepad rumble from the same values.

   All of it respects the comfort settings.

**What I can build now with placeholders:** the master materials, glass,
wetness, the re-parenting script, rain on glass, wipers (as an animated
material mask if the model has no wiper), vibration, the sound mix, and fill
lights. These look the same or better with the current glb textures.

**Shopping list for later** (all free; see the table in B):
- **Textures:** painted steel (white yacht paint, grey ship paint), non-slip
  deck, teak, varnished wood, brushed steel, rubber mat, vinyl and leather
  seat fabric, instrument-panel plastic, brass, glass grime. Sources:
  Megascans, Poly Haven, ambientCG.
- **Trim sheet:** one for panels, rails and bolts (ambientCG or made from
  Megascans decals).
- **Models:**
  - a better helm chair;
  - a marine wheel;
  - throttle levers;
  - switch panels (or I model simple ones procedurally);
  - an analogue gauge set;
  - a VHF handset;
  - a radar/chart display bezel.
- **Sounds:** switch clicks, wiper motor, door, radio squelch and chatter,
  engine-room hum (Freesound, CC0 or CC-BY).

**Effort** L overall, done in steps. **Risk** medium: the look changes, and
Lumen costs frames. **Depends on** C's interior volumes for the mix; D1 for
wipers and lights. **From you**:
- which wheelhouse to do first (I'd suggest the yacht's: you see it most);
- the texture packs once picked.

---

## F. Cross-cutting

### F1. Architecture

**More vessel types.**
- *Now:* a new boat is a JSON block plus a glb, and five built-in boats plus
  two extra yachts (`Data/Extra`) already prove it.
- *Gaps:* a few behaviours are switched by hull type in code, such as
  planing, `vectorSteering` and the control style. A sailing boat, a jet drive
  or an articulated tug-barge would each need code.
- *Recommendation:* keep this; just finish moving per-boat constants into
  data (A7).

**Save/load.**
- *Now:* three JSON slots (boats, systems, view). Weather, traffic and jobs
  aren't saved.
- *Gaps:* no version field, so saves break silently when a field changes.
- *Recommendation:* add a version number and migration, and save the
  weather's seed and time so a reload looks the same. (S)

**Replay.**
- *Now:* the simulation is deterministic for the same inputs and step,
  including weather and traffic seeds, and `handling.sh` proves the step
  independence.
- *Recommendation:* a replay recorder that logs `FHelm` per tick plus the
  seeds, and plays it back. This doubles as a regression test of whole
  sessions. (M)

**Multiplayer.**
- *Now:* a single-player game mode that owns everything; no replication.
- *Recommendation:* not worth building now. If ever wanted, the
  deterministic SimCore would suit an input-sharing approach better than
  Unreal's actor replication. Keep SimCore free of globals to keep that
  possible: the wave sampler's shared `time`/`shelter` state is the one
  exception today (F3).

**Mods.**
- *Now:* boats, missions and the world are data files in `Content/Data`, but
  they are packed with the game.
- *Recommendation:* read extra boats from a `Mods/` folder at start-up, the
  same way `Data/Extra` works. (S)

### F2. Tooling

**Already there:**
- parity checks and `all.sh`;
- `handling.sh` and `smoke.sh`;
- the `-ShipShots` picture run;
- `bench.sh` with CSV profiler output and Insights traces;
- many `-Ship*` scene flags;
- named profiling scopes.

**Gaps and recommendations:**
- **Force debug overlay** (`ShipSim.Debug.Forces 1`). Draws on the boat you
  drive: each pillar's buoyancy force, the hull, wind, rudder and propeller
  forces, the centres of gravity and buoyancy, the metacentre and the
  waterline, plus a text panel of the numbers (heel, trim, GM in that
  attitude, Froude number, wetted fraction, slam). Built on `DrawDebugLine`
  in non-shipping builds. (S–M)
- **Wave overlay.** Water height and orbital velocity sampled on a grid round
  the boat, drawn as points and arrows, so you can see what the CPU sampler
  says against the drawn water. (S)
- **Telemetry.** `-ShipTelemetry=<file>` writes a CSV per tick: position,
  attitude, speeds, forces by source, engine RPM, helm. Plot it with a
  script. (S)
- **Test scenes.** A calm-water trials scene and fixed-wave scenes:
  `-ShipSea=0`, `-ShipWeather=0` and `-ShipTrafficSeed` exist already; add
  `-ShipFixedSea=<Hs>,<Tp>,<dir>` to freeze the spectrum, so the same waves
  come every run. (S)
- **Validation targets** in `handling.sh` (A7). (S)

### F3. Technical debt

1. **`AShipGameMode` is 1,874 lines doing many jobs:** input, camera, walker
   glue, test harness, job wiring. Split it: the test harness into its own
   class, the camera into a component, and input into the Enhanced Input
   layer (D1).
2. **Shared sampling state.** `WaveSea.shelter` and `WaveSea.time` are set by
   every caller before sampling and restored after. Pass them as arguments
   instead (a `SeaQuery`), so sampling is safe from several threads and can't
   leak state.
3. **Function-level `static` variables in the game mode (23).** Most are in
   the test harness. Two are gameplay: `static ss::Vec3 Offset` in
   `PlaceCamera`, and `bWasStick`. Make them members.
4. **Three copies of "upload a Picture to a texture"** (cockpit, console,
   map): make one helper.
5. **Tuning constants in code** (A7).
6. **The surf exists twice,** in C++ and HLSL (B).
7. **No save version** (F1).
8. **Input is polled keys** (D1).
9. **Duplicate gameplay for the browser:** SimCore keeps
   `classicHydro`-only paths for parity. Keep them, but mark them clearly as
   test-only.
10. **Leftover proposals from Phase 1:** the velocity pass, painting the
    cockpit screens on a worker thread (see `Docs/AGENT_LOG.md`). Plant
    shadows and sway were limited to 300 m on 12 Dec 2026, with a Graphics
    setting to raise them.

---

## Roadmap

### 1. Backlog, in dependency order

Each milestone is its own branch, committed in small steps, with the build at
0 warnings and `Tools/parity/all.sh` passing at every commit.

**M1: Measure the boats** (A1 report, A3, A7 validation, F2 tooling). *Done 13 Dec 2026, see section 2.*

- *Goal:* see and number what the physics does before changing it.
- *Tasks:*
  - stability report (GZ curve, GM, three natural periods);
  - `validation` target ranges per boat and red/green output in
    `handling.sh`;
  - force overlay and wave overlay;
  - `-ShipTelemetry` CSV;
  - `-ShipFixedSea`.
- *Done when:*
  - `handling.sh` prints a pass/fail table against targets you agreed;
  - the overlay shows forces live on all five boats;
  - a telemetry CSV of a turn plots cleanly.
- *Test:* parity all green; the overlay seen in screenshots from
  `-ShipShots`; a target deliberately broken goes red.
- *Effort:* M. *Risk:* low (adds tools; changes no handling).

**M2: Stability at large angles; the go-fast stops capsizing** (A1.2, A5 scenarios)

- *Goal:* a believable righting-arm curve for every boat; capsizes only when
  they should.
- *Tasks:*
  - pillar wet length along its axis;
  - topside walls;
  - re-tune KG where the report says;
  - broaching, parametric roll and beam-sea scenarios with limits.
- *Done when:*
  - each boat's GZ curve has the expected shape and vanishing angle (within
    the M1 targets);
  - the go-fast survives `handling.sh`'s rough run at moderate speed;
  - she can still be capsized by abuse you define.
- *Test:* `handling.sh` targets and scenarios; a side-by-side video at the
  helm in rough seas.
- *Effort:* M. *Risk:* high: the feel changes, and you judge it.

**M3: Input layer and controls** (D1 parts 1–3)

- *Goal:* every control is a signal you can press, click or drag.
- *Tasks:*
  - Enhanced Input refactor (no behaviour change);
  - signal registry;
  - `UShipControl` on cockpit parts;
  - highlight and tooltip.
- *Done when:*
  - every existing key still works;
  - on the yacht and tanker the throttle, wheel, lights and horn can be used
    in 3D;
  - a test drives controls through signals.
- *Test:* the existing `-ShipShots` scenes and job tests unchanged; a new
  signal round-trip test in parity (SimCore).
- *Effort:* M–L. *Risk:* low–medium.

**M4: Engines, propellers, split throttles** (A4, plus trim tabs from A2)

- *Depends on:* M3 for bindings; M1 to measure.
- *Tasks:*
  - per-engine levers;
  - torque curve, governor, propeller torque;
  - gear passing through neutral;
  - ventilation;
  - trim tabs on the go-fast and yacht.
- *Done when:*
  - the yacht can spin in place on split throttles;
  - RPM sags under load and flares when the go-fast leaves the water;
  - M1's speed-per-order targets still pass.
- *Test:* `handling.sh` adds a "twin-screw pivot" manoeuvre; a telemetry
  plot of RPM through a crash stop.
- *Effort:* M. *Risk:* medium.

**M5: Environment forces** (A5: angle-dependent wind, wave drift; A2's resistance tables)

- *Depends on:* M1.
- *Tasks:*
  - wind coefficient table;
  - drift force;
  - `Tools/hydro` resistance tables (Holtrop and Savitsky).
- *Done when:* a ship stopped in a 30 kt beam wind drifts and swings at the
  rates expected for her type, within targets.
- *Effort:* M. *Risk:* medium.

**M6: Presence and comfort** (C)

- *Depends on:* M3 (seats are controls).
- *Tasks:*
  - presence states with camera blends and sit/stand clips;
  - comfort settings;
  - interior volumes;
  - walker stress test.
- *Done when:*
  - you can walk to the helm, sit and drive, then stand and walk away, with
    no snap;
  - horizon lock works at the helm;
  - the stress test logs no losses.
- *Effort:* M. *Risk:* low–medium.

**M7: Instruments** (D0 gaps)

- *Depends on:* M3, M4.
- *Tasks:*
  - AIS list and target data;
  - compass or heading display on the go-fast and yacht;
  - fuel on every boat;
  - lights switch panel;
  - wiper and searchlight signals.
- *Done when:* every row of the D0 table is filled for the boats where a real
  one would have it.
- *Test:* the cockpit parity check extended with the new faces.
- *Effort:* M. *Risk:* low.

**M8: Interior realism, first wheelhouse** (E)

- *Depends on:* M6 (volumes), M7 (wipers).
- *Tasks:*
  - master materials and the re-parent script;
  - glass with rain, spray and wipers;
  - wetness;
  - fill lights or a Lumen test;
  - inside/outside sound mix;
  - vibration.
- *Done when:*
  - the yacht's wheelhouse uses only master materials;
  - rain shows on the glass and the wipers clear it;
  - `bench.sh` at the helm stays at 60 fps on the M5 when it is cool.
- *Test:* `bench.sh` before and after; screenshots in clear weather and rain.
- *Effort:* L. *Risk:* medium (GPU budget).

**M9: Save versions, replays, mods** (F1)

- *Tasks:*
  - save version and migration;
  - weather seed in saves;
  - replay recorder and player;
  - a `Mods/` folder for boats.
- *Done when:* a recorded 5-minute session replays to the same final position
  within 1 cm.
- *Effort:* M. *Risk:* low.

**M10 (optional): Flooding and damage** (A6)

- *Depends on:* M2.
- *Done when:* a holed boat floods compartment by compartment, lists and
  trims as expected, pumps slow it, and she sinks when stability is gone.
- *Effort:* L. *Risk:* medium.

**Throughout: technical debt** (F3)

Take each item as a refactor-only commit when its area is next touched:
- shared sampling state, with M2;
- the game mode split, with M3;
- the texture-upload helper, with M7.

### 2. M1 done (13 December 2026); do next: **M2, stability at large angles**

M1 is built on branch `m1/measure-boats` and changes no handling: every
`handling.sh` number is the same to the last digit as before. See README,
"Measuring the boats". It added:
- `SimCore/Stability`: the GZ curve 0-180 degrees on the sim's own columns,
  GM two ways, vanishing angle, IMO areas, undamped periods;
- `handling.sh`: measured heave, pitch and roll periods and damping, the
  steady heel in a hard turn against the textbook, the extra boats, and a
  pass/fail table against `Tools/parity/handling-targets.json`
  (`--only`, `--targets`, `--telemetry`);
- `Vessel::forces`: each source's force and moment every step;
- `-ShipTelemetry=<csv>` in the game and `Tools/perf/plot_telemetry.py`;
- `-ShipFixedSea=<Hs>,<Tp>,<from>`;
- the `ShipSim.Debug.Forces` and `ShipSim.Debug.Waves` overlays
  (`Game/ShipDebug`).

**What the numbers show.** Every target is met except ten, listed as known
in the targets file:

| Boat | Finding | Measured | Target |
|---|---|---|---|
| Go-fast | Capsizes in the rough run | roll to 180 deg | under 90 |
| Container ship | GM low, so she rolls slowly | GM 0.69 m, roll 31.5 s | 1-3 m, 18-28 s |
| Container ship | Leans out in a hard turn | 12.9 deg (textbook 6.0) | at most 10 |
| Yacht | Deckhouse columns keep righting her past 90 deg | biggest arm at 145 deg, never vanishes | 25-70 deg; vanishes by 130 |
| Yacht | Leans out in a hard turn | 12.4 deg (textbook 9.6) | at most 10 |
| Frickie's yacht | Righting arm gone early | vanishes at 47 deg | 60-130 |
| Sport superyacht | Very stiff | GM 4.8 m | 0.8-2 m |
| Sport superyacht | Biggest arm early | 21 deg | at least 25 |

The tug and the tanker meet all of theirs. Calm-water stability of the
go-fast is fine (GM 0.74 m, vanishes at 86 deg), and GM from the GZ slope
matches KB + BM - KG on every boat.

**The go-fast capsize, measured** (`handling.sh --telemetry speedboat rough`):
at about 68 kt and hard over she comes off a crest bow-up (pitch 10 to 24
deg) and is clear of the water (wet share 0) for over a second. Her steered
drive, still in the water, keeps pushing sideways below G, about 8 kN m of
roll, with nothing to resist it. She spins from about 2 to 60 deg of roll in
1.5 s and lands on her side. Before the turn she already leaves the water completely on
every crest from about 50 kt, every 2-3 s. After the capsize she drives on at
about 40 kt upside down, as her drive still finds water. M2's cure is
therefore dynamic, not only the GZ curve:
- how long she can fly;
- the drive's side force when the hull is dry (ventilation, from M4);
- the trim moment that throws her bow up;
- no thrust when she is capsized.

**Ships lean out further in turns than the textbook says**, by about 30% on
the yachts and twice on the container ship. Two likely reasons, for M2 to
check:
- the sway added mass takes part in the centripetal force in the sums;
- the hull side force's height.

**In the game, the waves' push comes in jerks.** `WaveSea::Orbital` gives the
water's velocity as the difference between two snapshots 1/20 s apart. So it
holds for three ticks and then steps. The wave (Froude-Krylov and added-mass)
force is zero on two ticks in three and three times too big on the third.
Over time it adds up right, but it is jerky, and in a heavy sea the 8 m/s^2
cap on `waterAcc` can cut it. The parity runs use the smooth `TestSea`, so
they don't show it. Fix with M2 or M5: interpolate the velocity between
snapshot pairs.

**Next: M2.** The numbers above are its starting line:
- fix the pillars at large heel, which the yacht, Frickie's yacht and the
  sport superyacht show;
- the go-fast's flight and drive;
- the container ship's KG, if you agree.

**M2, first part (14 December 2026, branch `m2/stability`).** The forces the
game uses change; the browser's (`classicHydro`) do not.
- **Columns are boxes.** Each column is now a box with its real footprint (the
  hull's: as long as the station spacing; a house's: its share of its row),
  and the water surface cuts it exactly at any attitude, upside down included
  (`Vessel::Submerged`, six tetrahedra a box). Upright, nothing changes. Heeled,
  the volume and its centre come out right, and each column's own breadth now
  adds to the waterplane's inertia, so GM rises a little on every boat (the
  stability report's GM from the hull's shape counts it too, and still agrees).
- **An open deck ends at its bulwark.** An open column used to reach 30 m above
  the deck, which, measured along a heeled column, held any boat up. It now
  stops at the nearest gunwale (0 to 1.4 m above the deck); what comes over it
  is `DeckWater`'s, as before.
- **Deckhouses flood** from 50 to 80 degrees of heel (`Vessel::HouseTight`), as
  the sea gets in at the doors and windows. Without that the yachts righted
  themselves from upside down.
- **A planing bottom's lift answers how fast it meets the water**: a column
  coming down at w m/s meets it w/u steeper than her 4 degree running trim.
  That damps a go-fast's pitching and landings at speed. Before, she came off
  a crest, landed bow-high, buried her stern 3 m and filled her cockpit, and
  went over backwards at 60 percent power.
- **Engines stop on her beam ends**, so a capsized boat no longer drives on.
- `handling.sh` adds **the rough run at half power and half helm**
  (`rough_half_roll_deg`), which every boat must ride out, and the telemetry
  has `prop_depth`.

| Boat | Was | Now |
|---|---|---|
| Container ship | GM 0.69 m, roll 31.5 s, turn heel 12.9 deg | GM 1.30 m (KG 12.1 m), roll 22.9 s, turn heel 6.5 deg (textbook 3.2), vanishes at 65 deg |
| Yacht | biggest arm at 145 deg, never vanishes | biggest arm 0.57 m at 51 deg, vanishes at 69 deg; turn heel 10.4 deg (textbook 8.2) |
| Frickie's yacht | vanishes at 47 deg | biggest arm 1.05 m at 28 deg, vanishes at 73 deg |
| Sport superyacht | GM 4.8 m, biggest arm at 21 deg | GM 4.3 m (KG 7.0 m), roll 7.4 s, biggest arm 1.22 m at 38 deg, vanishes at 66 deg |
| Tug / tanker | vanish 98 / 91 deg | vanish 84 / 86 deg |
| Go-fast | GM 0.74 m, vanishes at 86 deg; capsizes in most rough runs | GM 0.81 m, vanishes at 113 deg; rides out the rough run at half power and helm (worst roll 20 deg) |

The go-fast in the rough run (2.5 m and 1.5 m seas), worst roll by throttle
and helm, 180 a capsize:

| power \ helm | 0.25 | 0.5 | 0.75 | 1.0 |
|---|---|---|---|---|
| 0.4 | 9 | 18 | 21 | 40 |
| 0.5 | 14 | 20 | 35 | 180 |
| 0.6 | 13 | 21 | 33 | 180 |
| 0.7 | 16 | 180 | 41 | 180 |
| 0.8 | 35 | 180 | 180 | 180 |
| 0.9 | 28 | 37 | 180 | 180 |
| 1.0 | 28 | 32 | 180 | 180 |

(Before: she capsized in 17 of these 28 runs, now in 11; 0.7 power and half
helm is the one that was a survival and is now a capsize, in the run's last
part, full astern from 35 kt.)
At full power hard over she still capsizes, two ways: off a crest her drive,
still in the water, rolls her about 8 kN m with nothing to hold her (as a real
go-fast hooks); or backing down at speed she floods her 5 t cockpit over the
stern and it slides to the low side.

**KG, as you agreed.**
- **The container ship's KG is 12.1 m** (12.4 before), for the game's forces
  only. The browser's figure stays in `boats.json` as `physics.KG` for its
  forces and the checks against its recorded runs; the game's is
  `physics.tuned.KG`, which `Tools/export/boats.mjs` writes from
  `Tools/export/tuned.json`, so a fresh export keeps it.
- **The sport superyacht's KG is 7.0 m** (5.95), from a GM of 4 m in
  `Tools/superyacht/build.py` (`SUPERYACHT_GM`), which now counts each strip's
  own breadth as the sim does. A yacht's usual 1 to 2 m is not to be had with
  her 17.5 m beam and low main deck: at 3.5 m her righting arm is gone by 59
  degrees, at 2 m by 38, and at 1.6 she rolls over in a hard turn at 30 kt. So
  her GM stays listed as a known miss, on purpose.

**M2, second part (14 December 2026).**
- **The hull's flare.** The columns are as wide as the hull at the
  waterline all the way up; above it a flared bow or stern is wider. Each
  station now has a flare panel each side, from the columns' side out to the
  hull's, up to the deck (or the bulwark's top), cut by the water exactly as
  the columns are (`Vessel::Flare`, `boats.json` `flare`, written by
  `boats.mjs` from the browser's hull shapes and by the two yachts' builders
  from their models). The game's forces only. Biggest righting arms: yacht
  0.57 to 0.64 m, go-fast 0.38 to 0.46 m; Frickie's yacht now vanishes at 76
  degrees, the sport superyacht at 67. The yacht's lean in a hard turn is
  9.9 degrees (textbook 8.2), inside its target.
- **Each stretch of hull takes the waves' push from the water's acceleration
  there** (the five flow points along her, each with the volume nearest it),
  and the added-mass push the same way. One acceleration for all of her,
  pushing at a centre of buoyancy that slid fore and aft as the wave ran
  along her, gave a steady yaw that turned a boat lying stopped stern-on to
  the sea in 100 s.
- **The game sea's water velocity changes every tick.** It was the plain
  difference of the two snapshots either side of now, 1/20 s apart: steady
  for three ticks, then a step, so the waves' push came in jerks. It is now a
  centred difference at each snapshot, blended between (`SampleFft`, with
  the snapshots before and after in `SeaPair`). `fftsea.sh` checks it.
  It moved the yacht's wake a little, enough to fail `wake.sh`'s V test
  (0.148 against 0.15 at least), which took the strongest crest across the
  wake for the wedge: that can be any of several crests inside it, and which
  one wins flips with a small change in how the boat moves (0.17 before the
  change, already near the limit). The test now takes the wedge's edge, the
  farthest out the wake still stands a quarter as high as its strongest
  crest: 0.39 of the distance behind for the yacht and 0.48 for the tug,
  with the old velocity or the new (the Kelvin wedge: 0.35).
- **Three sea-state scenarios in `handling.sh`** (`kSeaways`; their telemetry
  with `--telemetry <boat> param|broach|beam <file>`). The limits are
  proposals, for you to sign off:

  | Scenario | Sea | Result | Proposed limit |
  |---|---|---|---|
  | Parametric roll: container ship slow ahead | 8 m head sea, as long as she is (11.9 s, half her roll) | none: 2 degrees die away | rolls at least 5, at most 40 (known miss) |
  | Broaching: go-fast at dead slow (20 kt), helmsman holding the course | 1.5 m, 3 s, 45 degrees off the stern | thrown 37 degrees off, rolls 19 | off at least 20 (she can broach), roll at most 45 |
  | Beam sea: yacht stopped, stabilisers working | 3 m swell on the beam at her roll period | rolls 11 degrees, turns 39 from beam-on | roll at most 20, turn at most 20 (known miss) |

  - **No parametric roll.** Her hull (the browser's) is box-sided with
    hardly any flare, 0.8 m at most, so a wave passing along her barely
    changes her GM: up 16% with the crest amidships and 39% in the trough
    (8 m wave), where a real container ship's falls on the crest. The model
    can roll her parametrically only if her bow and stern are given flare,
    which changes how she looks: your call.
  - **Broaching** comes where it should: slow, in short steep seas well off
    the stern (sweep: 38 degrees off course in 1.5 m and 3 s at 20 kt; over
    she goes in 2 m and 3 s, a breaking sea; at speed she runs straight,
    within 16 degrees).
  - **Lying stopped**, the yacht turns about 30 degrees off beam-on, either
    way, and stays there; in longer waves (9 s) 60 to 80. A boat lying
    stopped falls beam-on. The model has a steady second-order turning
    moment where the real one (the mean wave drift moment) is missing: with
    A5's wave drift forces.
  - The yacht's roll in a beam swell stays small at any period (11 degrees at
    3 m), with no peak at her roll period: her roll is damped at 0.40 of
    critical (bilge keels, zero-speed fins and the browser's 0.35 for a hull
    with bilge keels). A real 50 m yacht's is nearer 0.1 to 0.2 without fins;
    whether hers should roll more is a feel call.

**Still to do in M2:**
- your call on the abuse that should capsize the go-fast (now: full power and
  more than half helm in a 2.5 m sea);
- your sign-off on the scenario limits above, and whether the container
  ship gets a flared bow and stern;
- a side-by-side video at the helm in rough seas (needs you at the helm).

**Moved on to A5:** the mean wave drift forces, which are also what should
let a boat lying stopped settle beam-on.

### 3. What I need from you

**Decisions**
1. **Vessel data:** keep the JSON as the source and add a Data Asset editor on
   top (recommended), or move fully to Data Assets and give up building
   SimCore outside Unreal (which ends the parity checks).
2. **Target values:** are the boats generic types, or based on real vessels?
   If real, which ones? That sets the M1 targets.
3. **Damage and sinking** (M10): wanted, or out of scope?
4. **How controls are used:** mouse-click on 3D controls, gaze, or both
   (M3); and whether the yacht gets a docking joystick.
5. **Seats and walking:** which seats beyond the helm; doors and ladders, or
   free walking (M6).
6. **Look against speed:** whether Lumen in wheelhouses is worth losing frame
   rate on the M5, or fill lights only (M8). Two shadow cascades instead of
   three (Phase 1) is still open.
7. **Multiplayer and VR:** goals or not. Both change long-term choices; neither
   is needed for M1–M8.
8. **Branches:** whether `phase1/review` and this branch get merged to `main`
   now, and whether to push them to the private GitHub repo.

**Data, if you have it**

- Real specs for any boat modelled on a real vessel:
  - GM or roll period;
  - speed at each RPM;
  - engine power and RPM;
  - turning circle;
  - crash-stop distance;
  - the propeller's size.

**Assets, later (all free)**

- From Fab, through your Epic account (I can't sign in for you):
  - Megascans surfaces for the first wheelhouse (painted steel, teak,
    non-slip deck, brushed steel, leather/vinyl);
  - Megaplants, if you want to test cheaper trees.
- Interior models, if you have preferences (helm chair, wheel, gauges, VHF);
  otherwise I build simple ones and fetch CC0 ones.
- Freesound sounds if you want specific ones; otherwise I list CC0
  candidates for you to download.

**Hardware details**

- Any helm hardware you'd use: a gamepad, a wheel, a throttle quadrant, a
  joystick. Name the model so I can map it.
- For VR only: the PC's GPU and the headset model.
