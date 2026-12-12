# ShipSim architecture

How the Unreal ship simulator is put together: the classes, how they talk, the
order things happen in each frame, and where the data for ships, waves,
weather and input comes from and goes. Written from the code on branch
`phase1/review` (December 2026). The README covers controls, tools and the
testing flags; this file covers structure.

## The two halves

```
Source/ShipSim/
  SimCore/   plain C++20, namespace ss, no Unreal types. The simulation:
             boats, sea, weather, traffic, missions, instruments, sound
             synthesis. Also builds on its own with clang (Tools/parity),
             where it is checked against recorded runs of the browser game.
  Game/      Unreal code. Owns the actors, reads input, steps SimCore,
             and draws what SimCore says. The only place Unreal axes appear.
```

The rule that holds it together: **SimCore never includes Unreal headers**.
Units are SI, axes are the sim's (x east, y up, z south, metres from the
seaward end of Government Cut). `Game/ShipData.h` converts to Unreal
(centimetres, X north, Y east, Z up; a reflection, so axial vectors such as
spin change sign: `Spin = -DirToUE(omega.Rotated(q))`).

There is one module (`ShipSim`, `bUseUnity = false` because many files keep
same-named helpers in anonymous namespaces) and no Blueprints in the game
loop: the level `/Game/Maps/Miami` holds a sun, sky, fog and post-process
volume; everything else is spawned from C++ in `AShipGameMode::BeginPlay`.
No Data Assets: tuning lives in JSON under `Content/Data`, exported from the
browser game by `Tools/export`.

## Classes (Game)

| Class | Kind | Job |
|---|---|---|
| `AShipGameMode` | GameModeBase, ticks | The game loop. Reads keys/pad/mouse, owns `FShipSession`, spawns every actor below, places boats and camera each frame, runs the test harness (`-Ship*` flags). |
| `FShipSession` | plain struct | The running game with nothing drawn: `ss::WaveSea`, the player's boats (`FSimBoat` = `ss::Vessel` + interpolation + shelter), `ss::Traffic`, `ss::Weather`, `ss::WakeSim`, `ss::Spray`, bow waves, trails, the job. Owns the fixed-tick accumulator. |
| `AShipBoat` | Actor | A boat's or buoy's mesh (from setup.py's imported glbs), lamps, clear glass at the helm, `PointVelocity` for the walker. Kinematic: placed each frame, not simulated by Chaos. |
| `AShipCockpit` | Actor | One per boat: wheelhouse model, moving parts (`rig(node, axis, signal, gain)`), instrument screens painted by `ss::CockpitFaces` into transient textures. Only the driven boat's is awake. |
| `AShipOcean` | Actor | The water disc that follows the camera; uploads FFT snapshots (displacement + derivatives, 3 cascades x 9 mips, half floats) to `UTexture2DDynamic`s for `M_Ocean`; shore distance maps; the 1 km foam accumulation (two RGBA16f render targets, `M_FoamAccum`). |
| `AShipWakes` | Actor | Procedural meshes for bow-wave strips (`ss::BowWave`) and foam trails (`ss::Ribbon`), refilled each frame. |
| `AShipSpray` | Actor | One procedural mesh of camera-facing drop streaks (`ss::Spray`). |
| `AShipUnderwater` | Actor | Scene capture of only the boats into a half-size RGBA32f target so `M_Ocean` can show hulls through the water. |
| `AShipWeather` | Actor | Drives the level's sun, a spawned moon, fog, exposure, clouds and rain from `ss::Weather` and `ss::Sky`. |
| `AShipLights` | Actor | Night glows of nav lights and buoys (`ss::NavLights`), one instanced mesh. |
| `AShipNavAids` | Actor | 434 channel marks and lighthouses (instanced); near buoys ride the waves. |
| `AShipTraffic` | Actor | One vertex-coloured procedural mesh per AI ship, pooled; ships within 2 km ride the waves. |
| `AShipWorld` | Actor | Coast, beaches, buildings and roads from `land.bin` / `roads.bin`, in tiers by distance. |
| `AShipPlants` | Actor | Palms, trees, bushes in 500 m tiles round the camera, worked out on the thread pool, drawn as (H)ISM, Nanite for the scanned trees. |
| `AShipPier` | Actor | What a job places: pier, fenders, bollards, mooring lines and towlines. |
| `AShipSound` | Actor | `UShipSynth` (a synth component fed by `ss::SoundDirector`) plus two looping sea recordings. |
| `AShipWalker` / `UShipWalkerMovement` | Character | On foot (Tab): character movement based on the kinematic boats, deck forces, edge stop. |
| `AShipHUD` | HUD | Canvas-drawn instruments; hosts `UShipConsole` (bridge console), `UShipMenu` (pause menu) and `UShipMap` (full-screen map). |
| `FShipSettings`, `FShipWeatherPrefs`, `FShipSaves`, `FShipCareer`, `FShipJob` | structs | Graphics/weather choices (GameUserSettings.ini), three JSON save slots, career progress, job wiring. |
| `FShipTrackpad` | IInputProcessor | Mac trackpad swipes and pinches, which Unreal otherwise only reports as wheel ticks. |

## SimCore by area

- **Boats**: `BoatDef` (from `boats.json`, plus `Data/Extra/*.json` for the
  extra yachts), `Vessel` (6-DOF rigid body), `Hydro` (resistance, propeller,
  rudder, added mass, damping), `Shallow` (squat, bank effect, grounding),
  `DeckWater`, `Stabilisers`, `Systems` (engines, telegraph, fuel, thruster,
  autopilot, anchor, alarms), `Lines`, `Fenders`, `Collision`.
- **Sea**: `Sea` (interface; `TestSea` for exact reference runs), `FftSea`
  (Tessendorf FFT, JONSWAP wind sea + swell, 3 cascades of 256^2),
  `WaveSea` (snapshots on a worker thread, the CPU sampler the boats use),
  `Surf`, `ShoreField`, `WakeSim` (CPU wave sim round the player's boat on a
  worker thread), `BowWave`, `Ribbon`, `Spray`, `FoamDetail`, `RippleDetail`.
- **World**: `World` (coast, depth grid `bathy.bin`, dredged channels, Gulf
  Stream current, places), `Roads`, `NavAids`, `NavLights`, `Pier`.
- **Weather**: `Weather` (story-driven wind, cloud, swell, fog, squall cells;
  seeded and deterministic), `Sky`.
- **Traffic**: `Traffic` (cheap point ships on routes), `Colregs`.
- **Jobs**: `Mission` and `TutorialMission`, `TowMission`, `DockingMission`.
- **Instruments and sound**: `Bridge`, `ChartMap`, `CockpitFaces`, `Draw2D`,
  `SoundSim`.

## A frame, in order

Unreal ticks the game mode (the other actors do not tick; the game mode
calls them). With the menu open only the menu is read. Otherwise
`AShipGameMode::Tick(Dt)`:

1. **Input** - `ReadInput`: polled keys, gamepad and mouse (no Enhanced
   Input; direct `IsInputKeyDown` / `WasInputKeyJustPressed`). Builds an
   `FHelm` and calls `Session.ApplyHelm`; on foot, `ReadWalkInput` drives the
   walker instead.
2. **Simulation** - `Session.Advance(Dt)`:
   1. `StepWeather` (at most 0.1 s): weather story, wind where you are; the FFT
      spectrum is rebuilt when the averaged sea has moved enough, at most
      every 20 s.
   2. Surf parameters follow the sea.
   3. **Fixed ticks**: `Accumulator += min(Dt, 0.1)`; while it holds
      `kTick` (1/60 s), `Session::Tick()`: decide which boats are live
      (within 3 km, or a job's casualty), then for each live boat
      `Vessel::Tick(kTick)` (systems, then `Step`: sample the water at every
      buoyancy pillar once, then **4 substeps** of semi-implicit Euler at
      240 Hz), shore and traffic collisions, then boat-boat collisions, then
      the job's tick. Game time slows down rather than spiralling when frames
      exceed 0.1 s.
   4. `RunTraffic` (variable step): AI ships, COLREGs, sound signals, notes.
   5. `WakeSim.Update` (hands the boat to its worker thread).
   6. `FlySpray` and spindrift.
   7. Shelter targets refreshed once a second.
3. `Bridge.Update` (console state).
4. **PlaceActors** - each boat drawn at its pose interpolated between the last
   two ticks (`Session.Pose`: lerp + normalised quaternion blend, using
   `Accumulator / kTick`); buoys, traffic and pier sampled at
   `RenderTime()` = the moment the interpolated poses show.
5. **PlaceCamera** - chase / helm / top / walker camera; then, all drawn at
   `RenderTime()`: hull list for the foam map, `AShipOcean::Show`,
   `AShipPlants::Show`, `AShipSpray::Show`, `AShipWeather::Show`,
   `Session.FlyWakes` + `AShipWakes::Show`, `AShipUnderwater::Show`,
   `AShipNavAids::Show`, `AShipLights::Show`, `AShipSound::Show`.
6. **Cockpit** - the driven boat's instruments sampled and, on their own
   schedules and a per-frame budget, repainted.
7. Test harness (`RunScreenshots`) when `-ShipShots` is given.
8. Later in the frame Unreal calls `AShipHUD::DrawHUD`.

Every scope above is named for Unreal Insights and CSV profiles
(`Game/ShipProfile.h`, `Tools/perf/bench.sh`).

### Threads

| Thread | Work |
|---|---|
| Game | everything above |
| `WaveSea` worker (std::thread) | evolves FFT snapshots 0.2 s ahead, 20 a second |
| `WakeSim` worker | the wake wave simulation round the player's boat |
| Unreal thread pool | plant tiles (`Async`), shore maps |
| Render / RHI | Unreal's; `AShipOcean` enqueues texture uploads |
| Audio | `UShipSynth` generates samples from `SoundDirector` targets (locked) |

## Data flow

### Ships

`Content/Data/boats.json` (+ `Extra/*.json`) -> `ShipData::Boats()` ->
`ss::BoatDef` -> `ss::Vessel` (mass, centre of gravity, inertia, pillars,
windage worked out from the hull's buoyancy pillars and the `physics` block)
-> `FSimBoat` in `FShipSession::Boats`. Each tick `Vessel` reads the sea
through the `ss::Sea` interface (heights, pressure-depth heights, orbital
velocity, current, depth) and writes `pos`, `q`, `vel`, `omega`. The game
reads those (interpolated) to place `AShipBoat`, the camera, the walker's
base, the instruments (`ss::SampleCockpit`), sound and wakes. Meshes come from
`Tools/export` glbs imported by `Tools/unreal/setup.py`.

### Waves

```
WaveSea::Build (wind, swell, tile)  ->  FftSpectrum (shared_ptr, generation)
        worker thread: EvolveSnapshot every 1/20 s, 0.2 s ahead
                -> SeaSnapshot {cpu heights + displacements, half-float GPU copies, squeeze}
   boats:  WaveSea::SampleHeight(s) / Orbital -> SampleFft on the two snapshots
           round sea.time (fixed-point iteration for the sideways displacement)
           + wake height (WakeSim) + surf (Surf.h)
   water:  AShipOcean::Show -> the same two snapshots uploaded to textures,
           blended in M_Ocean by SeaBlend, tiled by TileSize/TileOff
```

Physics and visuals read **the same snapshots**, so the CPU sampler matches
the drawn surface by construction (`Tools/parity/fftsea.sh` checks it). The
surf is the exception kept in step by hand (`Surf.h` and
`Tools/unreal/surf.hlsl`).

`WaveSea.shelter` and `WaveSea.time` are shared, mutable "sampling state":
each caller sets them before sampling and restores them after (boats use
their own shelter; drawing uses `RenderTime()`).

### Weather

`ss::Weather` (story, seed, hour) -> `Wx.local` (wind, gusts, cloud,
visibility, rain where you are) and `Wx.sea` (wind averaged over 15 min,
swell). The session feeds the first to the boats and the foam at once and
rebuilds the FFT spectrum from the second in steps. `AShipWeather` turns
`Wx` and `ss::Sky` into light, fog, exposure, clouds and rain;
`Daylight`/`Night` drive lamps and screens; `Traffic.env.visibility` slows the
AI ships in fog.

### Input

Polled each frame in `AShipGameMode::ReadInput` / `ReadWalkInput` /
`ReadMenuInput` / `ReadJobKeys` / `ReadSoundKeys` from the player controller.
The console and map take the mouse through `UShipConsole::Click` and
`UShipMap`. `FShipTrackpad` adds trackpad gestures. Results go to `FHelm`
(throttle, telegraph steps, wheel, stick, thruster), camera fields, or the
walker.

## Testing

- `Tools/parity/*.sh` (18 checks): build SimCore with clang and compare it
  with recorded browser runs (boats, traffic, weather, docking, towing,
  tutorial, sound, lights, bridge, map, roads, FFT sea, wake, spray) and
  report handling, step-size stability (`handling.sh`) and per-boat cost
  (`smoke.sh`). `Tools/parity/all.sh` runs them all.
- `-ShipShots=<dir>`: a scripted picture run (chase, bow, helm, traffic,
  small craft) that logs frame rate and GPU time, then quits.
  `Tools/perf/bench.sh` wraps it with the CSV profiler (and an Insights trace
  with `TRACE=1`).
- Many `-Ship*` flags set up scenes; see the README.
