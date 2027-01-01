# Ship Sim (Unreal)

The Unreal Engine 5.8 port of the browser simulator in `~/Desktop/Ship Sim/Browser Game`.
Every outside source (models, textures, plants, sounds) lives in
`~/Desktop/Ship Sim/Assets` (or `SHIPSIM_ASSETS`); `~/Desktop/Ship Sim/SOURCES.md` lists
them all and says which tool reads each.
Miami to the Bahamas at true scale, five boats, and AI traffic that keeps the
Rules of the Road.

## Play

- **Quickest:** double-click `Play.command`.
- **In the editor:** open `ShipSim.uproject`, then press the green Play button
  (Esc stops).

| Key | Does | Gamepad |
|---|---|---|
| W / S | throttle (ships: telegraph orders) | triggers, d-pad up/down |
| A / D | wheel | left stick |
| X | centre the wheel | |
| Z | all stop | B |
| Q / E | bow thruster | LB / RB |
| T, [ ] | autopilot (off, heading, NAV with a waypoint), course | X, d-pad left/right |
| G, I, R | anchor, engines, right the boat | |
| 1-5 | tug, tanker, container ship, speedboat (the Apache), yacht; 5 again goes to Frickie's yacht, if she is built | |
| V | chase / helm / top / Ocean Drive (free sailing) | Y |
| Tab | leave the helm and walk about; near a helm, take it (see Walking about) | right-stick click |
| Esc | the pause menu: map, missions, career and saves, weather, graphics, controls | |
| M | the full-screen map (pauses the game) | Back (View) |
| Shift+M, H | the small chart's range, key help | |
| B | bridge console: show or hide it in this view | |
| C, ; ' | console: radar or chart, scope range | |
| , . K | wind down / up, sea state (these switch to fixed weather) | |
| Y | weather: fixed, trade wind, cold front, squalls, sea fog | |
| U, O | weather clock (real time, 10x, 60x, stopped), time of day | |
| P | the jobs (tutorial, docking, towing): a briefing, the arrows for another job; again to leave it | Start |
| Enter | take the helm, or try again after the result | A |
| L | your navigation lights; on a job, the lines ashore or the towline | left-stick click (lines) |
| N | traffic: off, light, normal, busy | |
| Space | horn (hold) | A |
| 6 7 8 9 | signals: one, two, three short blasts, one prolonged | |
| - = 0 F | VHF channel down / up, channel 16, dual watch | |
| J | sound volume: 25, 50, 75, 100 %, off (remembered) | |
| drag, scroll | look, zoom (on a trackpad: swipe two fingers to look, pinch to zoom) | right stick |

## Traffic

Up to 6, 12 (the default) or 20 ships sail the lanes within 16 km of you:
container ships, bulk carriers, tankers, cruise ships, coasters, yachts,
sportfishers, sailing yachts and fishing boats. They keep the collision
regulations toward each other and toward you, and sound their whistle signals
(heard within about two miles, and shown as text). Top right: the ship that matters most,
her closest point of approach, and what the rules ask of you. The chart shows
each one with where she will be in six minutes.

It is cheap by design: each ship is a point that thinks once a second, about
0.002 ms of one processor core a frame for 20 of them, and the nine ship models
are a few hundred triangles each.

## Layout

- `Source/ShipSim/SimCore` - the physics, plain C++ with no Unreal types.
- `Source/ShipSim/Game` - sea, coast, boats, cameras, controls, instruments.
- `Content/Data` - boats, coastline, depths, shipping lanes and traffic ship
  models exported from the browser game.
- `Tools/export` - the exporters (node); `bowwave.mjs` writes each hull's
  sections (`Content/Data/bowwave.json`) and the bow-wave reference runs,
  `tutorial.mjs` the tutorial's.
- `Tools/parity` - `run.sh` checks the C++ physics against the browser's runs;
  `smoke.sh` sails every boat headless; `tutorial.sh` checks the tutorial against
  the browser's runs; `bowwave.sh` checks the water against the hulls, frame by
  frame, against the browser's; `traffic.sh` checks the traffic does
  exactly what the browser's does, and that nobody runs aground or collides;
  `fftsea.sh` checks the sea (spectrum, FFT, what the boats read against what the
  water draws); `wake.sh` checks the wake simulation (stable, V-shaped, churn
  behind the screws, cost); `hullwater.sh` checks where the water meets each
  hull, and that the big ships make way into a long head sea; `spray.sh` checks the spray and what it costs;
  `bowspray.sh` checks the bow wave the game draws and the spray off it (height,
  soundness, that a rough sea throws more, cost);
  `weather.sh` checks the weather (wind, squalls, fog, forecasts, sun and moon)
  against the browser's, from the same seeds; `lights.sh` checks which lamps
  show from where, and the buoys' flashes; `sound.sh` checks the sound's pitches,
  knocks and radio calls against the browser's, and its loudness band by band;
  `bridge.sh` checks the console's radar, chart and dials against pictures drawn
  by the browser, and their words; `cockpit.sh` draws and times every
  wheelhouse screen; `map.sh` draws and times the full-screen map and checks
  its clicks, panning, zoom and boat dragging; `dock.sh` checks the pier, fenders, mooring
  lines and docking job against four runs of the browser's. `all.sh` runs every
  check and prints a line each (about 15 minutes).
- `Tools/perf` - `bench.sh <label> [flags]` times a picture run with Unreal's
  CSV profiler (`UNCAPPED=1`: without the 60 fps cap, so GPU times show the
  work; `TRACE=1`: also an Unreal Insights trace) and `summary.py` prints the
  frame, thread and GPU-pass times and each of the game's named scopes
  (`Game/ShipProfile.h`), side by side for several runs. Each run uses fixed
  weather at 3 pm and the same traffic (`-ShipTrafficSeed=1`). See
  `Docs/AGENT_LOG.md` for measured numbers. `plot_telemetry.py` draws a
  telemetry CSV (see Measuring the boats).
- `Tools/plants` - `fetch.sh` downloads the trees (see Palms and trees).
- `Tools/roads` - `fetch.sh` downloads OpenStreetMap's Florida and Bahamas
  extracts, `extract.py` writes `Content/Data/roads.bin` and `paved.py`
  `Content/Data/paved.bin` (see Roads).
- `Tools/textures/ground.py` - packs the road and grass scans (see Roads).
- `Tools/walker` - `install.sh` copies in Epic's mannequin, `rig.py` rigs your
  own character onto it (see Walking about).
- `Tools/unreal/setup.py` - rebuilds the boat meshes, materials and level
  (`SHIPSIM_STEPS=ocean` rebuilds only the water material, `foam` only the foam
  map's, `wakes` only the
  bow-wave, spray and trail materials, `wakefield` only the graphics card's wake grids).

## Driving on Ocean Drive

Double-click `Drive.command` to start on foot in South Beach, or press **V**
three times from the chase camera while free sailing. Walk up to either side of
the orange Cayo GT and press **F** when the prompt appears. Stop and press **F**
again to get out. The boat continues sailing while you are away.

| Key | On the street | Gamepad |
|---|---|---|
| WASD | Walk toward the car, then accelerate, steer and brake. Hold S to reverse. | Left stick, RT / LT for gas and brake |
| F | Enter or leave near a door | X |
| V | First or third person on foot. Chase, driver’s seat, hood, then high chase while driving. | Y |
| Mouse | Look around on foot or from the driver’s seat, or orbit the chase camera | Right stick |
| Space | Jump on foot or use the handbrake | A |
| R | Reset the car and walker to Ocean Drive | |
| Tab | Return to the boat and end the drive | Right-stick click |
| O / H | Change time of day / toggle help | |

The car uses the roads, land, bridges and city blocks around you. Landmark
collisions use approximate footprints. Posts, hydrants, bins and barriers have
collision nearby. Foliage and some smaller props are decorative.
The car resets when you leave street mode. Saves record the marine simulation.

The Cayo GT is an original two-seat supercar inspired by the Lamborghini
Huracán EVO AWD. Its seven-speed automatic shifts near 8,400 rpm. The rear
wheels steer opposite the fronts in tight turns and in the same direction
at speed. Ease off the throttle before a bend to leave room for braking.
Use Space to break rear grip, then release it to straighten out.

The driving model targets the [EVO's acceleration, braking and wheelbase](https://lamborghinimontreal.com/en/models/huracan/huracan-evo)
and [Car and Driver's skidpad result](https://www.caranddriver.com/reviews/a30257761/2020-lamborghini-huracan-evo-by-the-numbers/).
On level ground the simulation reaches 100 km/h in 2.9 s, 200 km/h in
9.0 s and about 328 km/h at full speed. It takes about 32 m to brake
from 100 km/h with S. Steering uses a simplified two-axle model with
a 1.10 g cornering limit on rolling tyres.

From chase view, press **V** once to sit behind the wheel. The digital
cluster shows speed in mph, current gear and engine rpm. The amber bar
fills toward red as the engine approaches its shift point. Move the mouse
to look around. The view recentres while moving. Press **H** to hide the
key guide while keeping the instruments visible.

The driver uses the same character mesh you walk with, posed at the wheel.
To examine the model from outside, orbit the chase camera while stopped.
For studio views of the parked car, run the following command. The two
renders go in `Saved/Car`.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b Tools/car/CayoGT.blend -P Tools/car/preview.py
```

The editable model is `Tools/car/CayoGT.blend`. Regenerate it and its three
GLBs (body, road wheel and steering wheel) from the project root with the commands below. The first command
overwrites the Blender file, so save any hand edits under a separate name.

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b --python-exit-code 1 -P Tools/car/cayo.py
"$UE/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/car/import_car.py" -unattended
```

Here `UE` is the UE 5.8 install directory. The imported assets live in
`Content/Cars`. Compile `Tools/car/test_drive.cpp` with its first-line command
to test the handling. Launch the game with `-ShipDriveTest -ShipShots=<folder>`
to exercise the keys, take pictures and exit. Set `-abslog=<folder>/run.log`
and use `python3 Tools/car/verify.py <folder>` to check the results.

## Walking about

Tab leaves the helm and puts you on deck. WASD walks (relative to the camera),
Shift runs, Space jumps, the mouse (or two fingers on a trackpad) looks, the
wheel (or a pinch) zooms, V switches first and
third person; on a gamepad the left stick walks, RT runs, A jumps. You ride the
boat as she moves, turns, rolls and pitches. Back at a helm, a prompt says Tab
takes it (from elsewhere it says how far the helm is). Jobs and the number
keys put you back at the helm.

The deck acts on you as it would on a person:

- You won't walk off a drop of more than 1.6 m (over the side, off the bridge
  wing); jump to go anyway. In the water you tread for a few seconds, then
  climb back where you last stood.
- What you feel is gravity less the deck's acceleration, split into what
  presses you into the deck and what slides you across it: a planing boat
  banking into a turn barely moves you, a hard flat turn or a deck rolled over
  in a beam sea does. Past 0.3 of that (against what presses you down) you
  stagger, past 0.8 you are thrown off your feet; standing still you brace and
  hold on, so it takes 0.55 and 1.3. A deck dropping away faster than you can
  fall (a fast boat off a crest) lifts you off it.
- Jumping, you keep the speed of the very spot you left, her turning included,
  and landing your speed is taken against the deck, so a jump on a fast boat
  lands where it should without skidding. A long drop (about 6 m) winds you
  for a moment.

`-ShipWalk` starts on foot. `-ShipWalkTest` runs a scripted walk, run and jump
that saves pictures to `-ShipShots`. `-ShipWalkStress` (with `-ShipShots`, a
`-ShipBoat` and a `-ShipSea`) runs full ahead with the wheel swinging hard over
(`-ShipStressSteer=` how far) while you stand 20 s, walk, run and jump in circles
20 s and run at her sides 12 s, then logs how far you slid, how often you were
knocked down and how you went overboard.

`AShipWalker` (`Source/ShipSim/Game/ShipWalker.*`) is a Character with
Unreal's character movement, standing on the boats' own meshes (complex
collision). It animates with Epic's mannequin clips and `ABP_Unarmed` (foot IK
included), with the walk slowed to 1.8 m/s and the run to 4.5 m/s.

    Tools/walker/install.sh       # Epic's mannequin and clips, from the engine's templates
    SHIPSIM_STEPS=walker "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

The `walker` step makes the decks walkable, slows the clips and writes the
mannequin's bones to `Saved/Walker/manny.json`. Without your own character the
walker is the mannequin. To be someone else, rig a glTF model onto the
mannequin's skeleton and import it (`/Game/Characters/Jason/SKM_Jason` is
used when it exists):

    python3 -I Tools/walker/rig.py ["<model.glb>"] [--height 183] [--name Jason]
    SHIPSIM_STEPS=jason "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

`rig.py` (needs numpy) finds the trunk, arms and legs by slicing the model,
fits the mannequin's joints to it, weights the skin by distance and smooths it
over the surface. `Saved/Walker/rig-front.png` and `rig-side.png` show the
result. It expects one person standing in an A or T pose, facing +Z in glTF.
Jason (`Assets/Characters/jason-duval-gta-vi`) is a GTA VI likeness, so like Frickie's
yacht he is for private play only; `.gitignore` keeps `Content/Characters`
(him and Epic's mannequin) out of the repository.

## The Apache

The speedboat is a replica of the yellow Apache 47 offshore racer, #69: 14.4 m,
deep V, three engines, 80 knots (92 mph) flat out. Press 4, or start with
`-ShipBoat=4`. She takes the old speedboat's place everywhere, saves included.

She is modelled in Blender from photographs (`Tools/apache`: `hull.py` the shape,
`livery.py` the paint, `apache_blender.py` the model, renders and export,
`build.py` her numbers):

    B=/Applications/Blender.app/Contents/MacOS/Blender
    $B -b --factory-startup -P Tools/apache/apache_blender.py -- --render side top hero
    $B -b --factory-startup -P Tools/apache/apache_blender.py
    python3 Tools/apache/build.py
    SHIPSIM_STEPS=apache "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"
    Tools/apache/shots.sh side -ShipLook=90 -ShipPitch=4 -ShipZoom=0.6

- **In place of the old one:** `Content/Data/Extra/apache.json` has
  `"replaces": "speedboat"`, so she takes that boat's slot and id; without it an
  extra boat joins the end of the list. `"model"` names her mesh. If the mesh is not
  imported the old speedboat is back. `boats.json` keeps the old boat, which the
  checks against the browser game use.
- **Paint:** a base coat under a clear coat. The game widens the coat's roughness
  to 0.07 (`APACHE_COAT` in setup.py) so the sun flares on it, and keeps her
  pictures at full size, since the streamer left the lettering in blocks.
- **Reflections:** high, ultra and Realistic lighting sharpen the sky she mirrors
  from 128 to 512 pixels a face (`Game/ShipSettings`; `-ShipMirror=<pixels>` tests
  it). Realistic adds ray-traced reflections.
- **Estimates:** weight (6.3 t), centre of gravity, fuel and cockpit depth, and the
  small lettering on the badges, which the photographs do not show clearly.

## Frickie's yacht

A sixth boat, 78 m, with her own bottom (keel, bulbous bow, bilge keels,
stabiliser fins, twin screws and rudders, bow thruster, underwater lights) and a
helm on the flybridge using the superyacht's consoles. Press 5 until you are
aboard, or start with `-ShipBoat=6`.

`Tools/frickie/build.py` (needs numpy) reads
`Assets/Boats/frickies-yacht/source/yacht.zip` and writes the model to
`Saved/Frickie` and her numbers to `Content/Data/Extra/frickie.json`. Then
import the model:

    python3 -I Tools/frickie/build.py
    SHIPSIM_STEPS=frickie "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

The model is the yacht from GTA: The Ballad of Gay Tony, so it is for private
play only and `.gitignore` keeps it out of the repository. Without the imported
mesh the game has its five boats as before. `Content/Data/Extra/*.json` adds
boats the same way: each holds the boat, her bow-wave sections, lamps and
wheelhouse.

## The sport superyacht

A seventh boat, 85 m overall, sleek and quick: 30 knots flat out (20 within
half a minute), twin screws and rudders, a hard-over turn at full speed heels
her about 5 degrees. The helm is in the wheelhouse behind the upper windscreen,
using the superyacht's consoles. Press 5 until you are aboard (superyacht,
Frickie's yacht, then her), or start with `-ShipBoat=7`.

`Tools/superyacht/build.py` (needs numpy; borrows `Tools/frickie`'s reader and
tools) reads `Assets/Boats/super_yacht02/source/super-yacht02.fbx` and its
teak picture, scales her to 85 m, paints her bottom, adds navigation lamps,
screws, rudders and decks inside her (the model is a shell, and you would drop
through it walking about), and writes the model to `Saved/Superyacht2` and her
numbers to `Content/Data/Extra/superyacht2.json`. Then import the model:

    python3 -I Tools/superyacht/build.py
    SHIPSIM_STEPS=superyacht2 "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

Her centre of gravity is set for a GM of 4.5 m, not the 2 m of the slower
yachts: with 2 m she rolls over turning hard at 30 knots. She is semi-planing
(`"planing": 0.02`): at speed her bow lifts about 3 degrees and skims, so her
bow wave stays low; as a plain displacement hull, at 30 knots it stood as high
as her portholes.

## Sea sounds

Under the synthesised engines and wind, the sea itself: two looping recordings
from the user's Cactus Sound Lab "Mediterraneo Sound Pack" (Standard Fab
License, so kept out of git), small waves lapping in a calm and breaking seas
mixed in as the sea builds, fainter the higher the camera and muffled in the
wheelhouse. The J key's volume covers them too. Without the pack the game is
as before.

    python3 -I Tools/seasounds/prepare.py [path/to/mediterraneo_soundpack.unitypackage]
    SHIPSIM_STEPS=seasounds "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

`prepare.py` takes the two recordings out of the package, makes each loop
without a seam and evens their loudness. `-ShipSoundDump=<file.wav>` now also
writes `<file>-mix.wav`, everything the game played. The model is the
user's own download and is kept out of git like Frickie's.

## Build

Unreal builds the code when you open the project. Each file compiles on its own
(`bUseUnity = false`: many keep helpers of the same name in anonymous
namespaces). From a terminal:

    "<UE_5.8>/Engine/Build/BatchFiles/Mac/Build.sh" ShipSimEditor Mac Development -project="$PWD/ShipSim.uproject"

Unreal 5.8.1 only accepts Xcode up to 26.9. This Mac has Xcode 27.2, so
`Engine/Config/Apple/Apple_SDK.json` was changed (`MaxVersion` 27.9.0; the
original is beside it as `Apple_SDK.json.orig`). An engine update may undo it.

Drawing anything also needs Apple's Metal Toolchain, which Xcode 27 does not
install by itself: `xcodebuild -downloadComponent MetalToolchain`.

## Source control

Git, pushed to a private GitHub repo (`willfarparan-prog/ship-sim-unreal`,
branch `main`). Only what Unreal can't rebuild is kept: `Source`, `Config`,
`Content`, `Tools`, the project file, this README and `Play.command`;
`.gitignore` leaves out `Binaries`, `Intermediate`, `Saved` and
`DerivedDataCache`, and the downloads that can be fetched again: the
OpenStreetMap extracts (`Tools/roads/osm`), the Python tools' `.venv`, and the
licensed scans the roads are textured with (`Tools/textures/ground`,
`Content/Textures/Ground`; see Roads). The landmark models (`Tools/landmarks/models`, `.glb` and
`.npz`) are in Git LFS, set in `.gitattributes`: install `git-lfs` and run
`git lfs install` once before cloning, or `git lfs pull` after, else they are
only small pointer files. GitHub refuses any other file over 100 MB, so add
big textures or meshes to LFS before committing them. `Play.command` finds the
engine under your home folder, or wherever `SHIPSIM_UE` points.

## Ship physics

The boats are our own rigid bodies (`SimCore/Vessel`), not Chaos, so they are
sub-stepped rather than run on Unreal's async physics tick: `Vessel::Tick(dt)`
takes any `dt` as ticks of 1/60 s or less, each in four substeps (1/240 s).
The game feeds it fixed 1/60 s ticks and drops anything over 0.1 s a frame.

The hull and screw forces are in `SimCore/Hydro`:

- **Resistance**: ITTC-57 skin friction plus wave-making that climbs with speed
  (a planing hull has a hump to get over). Top speeds are as rated.
- **Propeller**: the lever asks for thrust; shaft revs are its square root, and
  the pull falls as the water comes at the screw faster for its revs. Single
  screws walk the stern to port going astern.
- **Rudder**: in the screw's wash, with the angle changed by the stern's own
  sideways motion, drag, and stall past about 35 degrees.
- **Added mass** on all six axes, from each hull's proportions.
- **Roll damping** linear, more with way on, and with the square of the rate;
  **yaw damping** with speed, with the square of the rate, and a little at rest.

A planing hull also lifts her bow as she gets up (about 8 degrees at 20 kt,
under 3 flat out).

Buoyancy is a grid of columns standing up the hull (`boats.json` pillars). Each
is a box with its own footprint, and the water surface cuts it exactly at any
attitude (`Vessel::Submerged`), so the righting arm is right far over and
upside down. Above the waterline the hull is often wider than the columns (a
flared bow or stern): each station has a flare panel each side, from the
columns' side out to the hull's (`boats.json` `flare`, `Vessel::Flare`), cut the
same way. An open deck's columns end at the bulwark; water over it is
`DeckWater`. Passing waves push each stretch of hull by the water's
acceleration there (five points along her), the added mass with it. Deckhouses flood from 50 to 80 degrees of heel. Short waves push
less the deeper the hull (each fades as exp(-k depth), taken per column at half
its draft), so a loaded ship barely feels chop. A planing bottom's lift grows
with how fast it comes down onto the water (it meets it steeper than her
running trim), which damps a go-fast's pitching and landings at speed; and a
boat's engines stop once she lies on her beam ends. A bottom coming down on the
water faster than 1.2 m/s is **slammed**: a jolt, and at the bow some way lost.
The columns don't damp roll; that is `Hydro::RollDamping` alone, held to a share
of critical so a boat swings a few times before settling (much more for the
yacht, which has bilge keels).

Left out: the coupling between sway and yaw added mass (the Munk moment).

`Vessel::classicHydro` switches back to the browser sim's simpler forces; the
tests that compare with its recorded runs set it. `Tools/parity/handling.sh`
prints each boat's telegraph speeds, turning circle, crash stop and roll, old
against new, and fails if a long time step ends anywhere else than short ones.

### Measuring the boats

`Tools/parity/handling.sh` also measures each boat (the extra boats in
`Content/Data/Extra` too) and checks the numbers against
`Tools/parity/handling-targets.json`:

- **Stability** (`SimCore/Stability`): she is heeled 0 to 180 degrees in calm
  water on the same columns the sim floats her on, let sink and trim until her
  weight is carried, and the righting moment read off. It prints the GZ curve,
  GM (from the curve's slope, and from KB + BM - KG), the biggest righting arm
  and its angle, the angle of vanishing stability, and the IMO areas under the
  curve.
- **Natural periods**: she is pushed in heave, pitch and roll in still water
  and let go; the period and damping ratio are measured, beside the undamped
  periods worked from her inertias.
- **The steady heel in a hard turn**, beside the textbook figure for her GM and
  turn (tan heel = V^2 (KG - T/2) / (g R GM)).
- **The rough run** (2.5 m and 1.5 m seas, 35 kt of wind; full ahead, hard
  over each way, then full astern), and again at half power and half helm.

- **Three sea-state scenarios** (`kSeaways` in `handling.cpp`): the container
  ship slow ahead into an 8 m head sea as long as she is (parametric roll); the
  go-fast at dead slow in a short steep sea 45 degrees off her stern, a helmsman
  holding the course (broaching); the yacht stopped beam-on to a 3 m swell at
  her roll period.
- A **table of targets**: each number, its range and `ok`, `FAIL` (red in a
  terminal) or `KNOWN`. The ranges come from the IMO stability code and
  manoeuvring standards for the ships and typical values for the type; see the
  file's `about`. A miss the boat has today on purpose is listed under `known`
  with the milestone that is to fix it, so it prints `KNOWN` and doesn't fail
  the run; one that starts passing says to take it off. Any other miss fails.

The game's centre of gravity can differ from the browser's: `physics.tuned.KG`
in `boats.json` (from `Tools/export/tuned.json`, which `boats.mjs` writes in)
is the game's, `physics.KG` the browser's, which its forces and the checks
against its recorded runs keep.

Options: `--only <boat id>`; `--targets <file>`;
`--telemetry <boat id> <turn|stop|zigzag|rough|param|broach|beam> <file.csv>` writes one
scenario's telemetry (see below) and stops.

Every `Vessel` keeps what each source of force did over its last step
(`Vessel::forces`: weight, buoyancy, slam, deck water, waves, resistance, the
hull's side force, damping, stabilisers, wind, thrust, rudder, the rest), in
body axes, plus each column's push. They add up to the net force; recording
them changes no sum (`handling.sh`'s numbers are the same to the last digit).

**Telemetry**: `-ShipTelemetry=<file.csv>` writes a row per tick for the boat
you drive: position, attitude, speeds and rates, helm and engine, rpm, wetted
share, slam, deck water, and each source's force and moment (kN, kN m).
`python3 Tools/perf/plot_telemetry.py <file.csv> [panels]` draws it as an SVG
of stacked panels and the track (no extra packages; open it in a browser).

**Fixed sea**: `-ShipFixedSea=<Hs>,<Tp>,<from>` (metres, seconds, degrees):
fixed weather, no swell, a wind sea of that height and peak period from that
direction. The same flag gives the same waves every run.

**Overlays** (not in shipping builds): `ShipSim.Debug.Forces 1` in the
console, or `-ShipForces=1`, draws on your boat each column's push, G, the
centre of buoyancy and the metacentre, the waterline where the sea meets the
hull, and arrows for the resistance, hull, waves, wind, thrust and rudder
forces, with a panel of the numbers (heel, trim, GZ now and GM, Froude number,
wetted share, slam, each force). `ShipSim.Debug.Waves 1` (`-ShipWaveOverlay=1`)
draws the sea's sampled height and water velocity on a grid round the boat, to
check against the drawn water.

What the numbers showed first time (the ten known misses, the go-fast
capsize traced, the ships' heel in turns, the waves' jerky push in the game)
is in `Docs/ROADMAP_AUDIT.md`, section "M1 done".

## Graphics

The game caps itself at 60 frames a second and by default draws at 70%
resolution and upscales, to go easy on a fanless MacBook Air. The pause menu's
**Graphics** page sets it (`Game/ShipSettings`, kept in GameUserSettings.ini):
Quality presets (low, medium, high, ultra) or custom, water quality (low and
medium for the Air; high and ultra, a finer sea mesh and both ripple sizes drawn
every frame, may assume a stronger graphics card: about 29 fps on the Air), draw distance (2-30 km;
farther land, buildings and traffic are not drawn), resolution (auto = 70%, or
50/75/100%), shadows, tree shadows and sway (near = within 300 m, the
low and medium presets; far = 1.5 km, high; all, ultra), AI traffic, sound
volume, and switches for the wake
simulation, bow waves, spray, see-through water, buildings and the small
chart.

### The sea

Built on the browser's sea: a Tessendorf FFT ocean, three cascades of 256 x
256 (tiles about 1 km, 185 m and 30 m across in a moderate sea; in a big sea the first grows
with the swell, but the other two stop at 300 m and 45 m so the chop and its whitecaps stay sharp), a JONSWAP wind sea
(peak 3.3, the North Sea's: the energy bunches round the peak, so the big waves
come in sets, scaled back to the same height as the browser's) with directional
spreading plus swell, choppy waves that lean and break, foam
where the surface folds over and where it breaks (`SimCore/FftSea`, `WaveSea`).
The surface is made on a worker thread twenty times a second (about 11% of one
core) and the **boats float on those very numbers**: the water material draws
the same snapshots, blended in time, so a hull and the wave under it agree
(`Tools/parity/fftsea.sh` checks it). The water's velocity is a centred
difference at each snapshot, blended between, so the waves' push on a hull
changes every tick rather than in a step twenty times a second. The textures are uploaded in half floats.

**Shelter is fetch, not a smaller ocean** (`FftSpectrum::shelterCurve`). The
shelter number at a spot stands for how much open water the wind has upwind of
it. Where it is short (a harbour, a channel, behind a cay), JONSWAP's fetch laws
give a young sea: the long waves are gone, but the short chop is as tall as, or
taller than, out at sea, so a sheltered harbour in a blow gets short steep
whitecapped chop rather than a small copy of the swell. The swell, from far off,
just shrinks with the shelter. Each sea builds the table (33 steps of shelter,
one curve a tile, a small part of the 8 ms a sea takes to build); the boats and the water shader read the same one.
The browser still scales each tile in a straight line, so the two games' seas
differ in sheltered water (open water is unchanged except for the peak).
Testing flags: `-ShipPeak=1` (plain Pierson-Moskowitz, as the browser),
`-ShipSeaFilm=<n>` (n chase pictures half a second apart from 12 s, then quit).
`Tools/sea/shots.sh` takes the same views of open water each time, to set beside
photographs of the real sea; `Docs/sea-look.md` has the targets for each wind
force and what the photographs show.

**Water colour** (`ocean_colour.hlsl`). The water is mostly what it reflects:
deep open water sends back very little, nearly all blue (about 3 % of the blue
light, 0.5 % of the green, almost no red: navy from a ship's deck; the bay's
silt, more and greener), and the sky light's reflection does the rest, by
Fresnel. A face that reflects steeply downward mirrors the next wave instead of
the sky, which is what draws the waves' shapes; one only a little below the flat
bounces off the next wave at a glancing angle, up to the sky, and stays bright.
The chop tiles are drawn steeper in the shading, to their share of the slope Cox
and Munk measured (x1.1 in a moderate sea, x1.7 rough; logged as "Sea slope"). The reflection's blur is capped, because
the sky light's lower half is black; far off the reflection is lifted only by
the lean of the facets you can see, from the slope finer than the pixel (Cox
and Munk's whole variance, once everything is finer than it). Testing flags: `-ShipWaterDebug=n` (1 reflection, 2 water
colour, 3 Fresnel, 4 roughness, 5 the wake's foam, bubbles and boil as red,
green and blue, 6 the slopes), `-ShipChopSlope=<factor>` (fixes the chop's
steepening), `-ShipOvercast=<stops>` (the exposure's lift under cloud by
day, 0.6 by default), `-ShipWaterTune=blur,lift,colour,reflection`,
`-ShipClouds=<0..1>` (cloud cover in fixed weather), `-ShipAerosol=<optical
depth>[,<Angstrom exponent>,<asymmetry>]` (fixes the sky's haze, which otherwise
follows the visibility).

**Against the hulls and behind them.** The bow-wave strips and the wake's foam
are drawn with the foam detail texture at real foam sizes, so they read as
threads and holes rather than haze, and each spray sprite is a burst of
droplets rather than a soft disc.

Once the prop wash eases, the wake's foam is the same lace as the whitecaps
leave (below), covering less of the water as it ages; only the freshest churn
at the stern stays dense.

**Sun glitter** (`ocean_colour.hlsl`). From the sea's slope statistics (Cox and
Munk, as Bruneton 2010): a lobe only where facets finer than a pixel can turn the
sun to the eye. Near the camera it breaks into flashes, as many as facets catch
the sun in each pixel and each brighter the rarer they are; far off it is a sheen.
The waves the FFT cannot draw at a pixel's size (slope lost to distance) widen
it. **Gusts**: moving patches tens to hundreds of metres across roughen the
ripples more or less (cat's paws), strongest in light air.
`-ShipLook=<degrees>` swings the film camera round (about 140 faces the
afternoon sun on the yacht's default heading).

**Crests.** Looking toward the sun, the wave tops facing you glow turquoise
(`ocean_colour.hlsl`). From a fresh breeze up, `FShipSession::Spindrift` puffs
spray off high, sharp crests round you. From force 7, spindrift
(`Game/ShipSpindrift`, drawn on the graphics card from the foam map by
`Tools/unreal/spindrift.hlsl` and M_Spindrift) smokes off every breaking crest
out to about 380 m on high and 480 m on ultra (none on low), and a low spray
haze thickens over the sea. In a gale the crests' faces down the wind are
steeper than their backs (shading only; the boats float on the even waves). `-ShipSpindrift=0` turns the
spindrift off, for timing.

**Horizon.** The haze is the sky's own: aerosol in its air (Mie scattering,
1.2 km deep), its optical depth from the weather's haze visibility less clean
air's share (0.10 at the default 30 km, about Miami's in winter), bluer than
grey (Angstrom exponent 0.8) and less sharply forward than the engine's
(asymmetry 0.7). It brightens the sky above the horizon as the CIE clear sky
does and veils what is far off; the weather fog carries only the fog and rain,
stops short of the sky in clear air and veils it too in thick weather.

**Ripples** (`SimCore/RippleDetail`). Waves finer than the FFT tiles: a
repeating square of 220 waves (slopes, slope squared) laid four times (11 m and
3.1 m across, turned either side of the wind), as strong as Cox and Munk's slope
variance for the wind. They are drawn on the graphics card each frame
(`M_Ripple`, `Tools/unreal/ripple.hlsl`, 256 or 512 square by water quality), each
wave at its own speed, sqrt(g k + 7.4e-5 k^3) with surface tension, so they never
slide as a block; the phases are worked out on the CPU in doubles. Below ultra the
two sizes take turns a frame (about 0.2 ms to draw on the Air at medium; the fps did not change). Mips smooth them with
distance and the slope lost widens the reflection's blur. Testing:
`-ShipRipples=<gain>`, `-ShipLiveRipples=0` (the old still square).

**Foam** (`Tools/unreal/foam_accum.hlsl`, `M_FoamAccum`, `AShipOcean::StepFoam`;
drawn in `ocean_colour.hlsl`). Foam is bubbles, and it is drawn as three
layers of them, each tied to the waves that made it.

*Where a crest breaks.* A crest breaks where the Jacobian of the waves'
sideways motion (J, tiles 0 and 1) falls below a threshold. The threshold is
measured, not assumed: each new squeeze copy, `SimCore/Whitecaps` samples J
over the sea (each tile scaled by the shelter there, as the shader scales it)
and takes the value below which Monahan's breaking share lies (0.44 of his
whitecap cover, 3.84e-6 U^3.41, at most 9%). A normal distribution put it far
off: about a fifth of the sea broke off South Beach in a 30 knot blow, almost
none in a storm. A crest breaks only while it crosses one of the **breaking
zones**, about half the sea, some 20 m across, fixed to the water and
drifting slowly (`JParts.w` is their clock), so a break lasts a second or two
and its foam is left on the water behind the crest instead of travelling with
it. (The share measured is doubled to make up for the zones.)

*The foam map.* A square 1 km round the camera (1 m texels, two half-float
render targets drawn one from the other each frame), fixed to the water:
- **R:** foam left behind: fading with a time constant of 0.7 wave periods (3-12 s), plus what a breaking crest lays down while it passes, by the same strict test the shader draws the crest with. (Any looser edge let about six times as much through and the map filled up.)
- **G:** its age.
- **B:** a separate **hull-contact mask**: a band along each hull's waterline (the eight nearest boats and traffic ships), stronger with speed through the water and sea state, fading in about 2.5 s, so a moving hull leaves foam down its sides. Your boats' line is where the water really meets their sections this frame (`FindHullLine` in `SimCore/BowWave`), so a bow lifted clear, or a boat in the air, has no foam under it, and the wakes' foam keeps to the same wet part; traffic ships have a fixed waterplane, fine at the bow, full to the transom.

Each frame the map drifts down the wind at 3% of the wind speed and is
smeared half a texel either way along it. Beyond it the whitecaps fall back
to three snapshots of J from a few seconds ago.

*The layers.*
- **A, the breaking crest:** a band along the top of the wave, spilling down its downwind face, with a sharp front edge and a frayed back. Below a gale it is a spill of fine lace; only from about 45 knots does the most squeezed tip heap up solid white.
- **B, the lace it leaves:** a net of foam threads round holes of every size (the contours of FoamDetail's lumps), drawn out down the wind about three times their width, with a thin see-through film of small bubbles round the threads and loose bubbles off their edges. It covers about 60% of the water where the foam is fresh, down to a quarter as it ages (the threshold is that share of the net's measured values, so there are holes however fresh it is), lies mostly on the backs of the wave tops, bunches up where a passing wave squeezes the surface and thins where it stretches, and fades over ten seconds or so to a few threads. Far off it is marbled, not a flat sheet. Between the breaks, faint fine threads gather where the waves squeeze the surface together, so they ride the wave pattern.
- **C, the bubble cloud:** under the foam, from a lower threshold on R (so it lasts about twice as long and spreads a little wider), light bouncing round the bubbles glows turquoise, in plumes drawn down the wind.

About 0.2% of the view is white at 18 kt, 4% at 30 kt and 15% at 50 kt
(`Tools/sea/shots.sh` with `-ShipSea=1..3`, the deck view). The **detail
texture** (`SimCore/FoamDetail`, 512 x 512, repeating, with mips, made in C++
at start-up in about a quarter of a second so it tiles exactly and packs four
patterns in one) holds: R bubble froth (dart-thrown bubbles in twelve sizes,
some pressed into their neighbours, walls of varying thickness, some burst),
G lumps (warped noise), B streaks stretched 8:1, A speckle (bright rings). It
also draws the bow waves, wakes, hull foam and surf.
`-ShipPitch=<degrees>` and `-ShipZoom=<times>` aim the film camera. Testing
flags: `-ShipFoamMap=0` (no map: history whitecaps, no hull foam),
`-ShipFoamDebug` (the layers: the crest breaking now red, the foam it left
green, the bubble cloud blue, hull foam adding to blue). The log line
`SHIPSIM whitecaps:` gives the wind, the breaking share, the shelter and the
measured and normal-spread thresholds.

### Beaches and surf

**Which shores are beaches** (`World::ClassifyBeaches`). A stretch of coast is a
sandy beach if four of five lines fanned 90 degrees out to sea from it run
12 km without meeting land: the ocean sides of Miami Beach, Key Biscayne and
the Bahamas, not Biscayne Bay, the harbours or the sounds. Cuba and PortMiami are
never beaches (Government Cut's jetties are rubble mounds of `Game/ShipRocks`, not
land). Each coastline point
gets a weight 0-1 (`CoastPoly::beach`, `Segment::wa/wb`) that everything below
blends by, so a beach fades into an ordinary shore.

**The beach** (`Game/ShipWorld::BuildShore`, rows in `SimCore/Surf::ShoreRows`).
The browser's 6 m strip is replaced, round every island, by rows parallel to
the coastline: a low dune 50 m inland, about 35 m of dry sand, a 1 in 9 beach
face, the waterline 27.6 m off the coastline (7 m on an ordinary shore, as
before) and the sand shelving away under water. Small islands get a narrower
beach. Each edge of the coastline has its own vertices, which carry where they
lie on the shore for the sand's material (below). The two rows at the back are
the island's own colour, so the beach runs into the land with no seam; the
colour's alpha says how overgrown each inland row is (seaward, how wet an
ordinary shore is).

**The sea bed off a beach** (`Surf::Profile`, `BedDepth`). The depth survey's
400 m cells cannot show a beach, so off a beach the bed follows Dean's
equilibrium profile, h = 0.12 s^(2/3) (s metres from the waterline), with a
sand bar 90 m out, and blends back into the survey 250-600 m out.
`World::ChartedDepth` uses it, so boats ground on it and the depth sounder
reads it; the water shader colours by it, so the shallows go from white sand
through turquoise to the deeper blue. The beach water is the clear open
Atlantic's, not the bay's. The browser has no such bed, so
`Tools/parity/tutorial.sh`, whose "beach" run drives onto Miami Beach, turns it
off (`World::beachBeds`).

**Shore maps** (`SimCore/ShoreField`, `AShipOcean::UpdateShoreMaps`). Two
half-float maps of the exact distance to the coastline (seeded from the
segments, then Danielsson's sweeps) and the beach weight: 12 km at 23 m round
the camera (it also fades the FFT waves at the shore, as the old 8-bit map did)
and 2 km at 2 m for the surf. Both are made on a worker thread as the camera
moves on (the first at once: about 40 ms and 8 ms).

**Surf** (`SimCore/Surf::Sample`, `Tools/unreal/surf.hlsl`; the two agree).
Waves come in square to the beach. Each crest's arrival comes from the
shallow-water travel time, so crests close up as the water shoals; heights come
in sets of nine with each crest its own, and vary along the shore. A wave grows
as it slows (Green's law), steepens and leans forward, and breaks once it is
three quarters as high as the water is deep, mostly on the bar for the big ones
and inside 40 m for the rest; then it runs in as a bore of white water to
nothing at the edge. The surf is 0.3 + a quarter of the open sea's significant
height (0.25-1.8 m), its period 0.7 of the swell's (6-10 s). The water shader
draws the height, the leaning face, a tumbling roller on each breaking crest and
the foam it leaves, carried shoreward and thinning to lace; the boats feel the
same height (`WaveSea::shoreHeight`). Testing: `-ShipSurf=0` (no surf).

**The sand** (`M_Beach`, `Tools/unreal/beach.hlsl`). Three scans from Poly
Haven, all CC0: *Aerial Beach 03* by Rob Tuytel (a raked beach with tractor
tracks and footprints, 20 m a repeat), *Sand 03* by Charlotte Baglioni (dry
trampled sand, 2 m) and *Damp Beach Sand* by Dimitrios Savva (2 m).
`Tools/textures/fetch.sh` downloads them (about 29 MB, left out of git); the
setup script's `beach` step brings them in as `Content/Textures/Beach` (once:
`SHIPSIM_REIMPORT=1` brings them in again) and makes the material. They are laid in the shore's own coordinates, metres along
the coast and metres out to sea (in the mesh's UVs: half floats, so the
distance along is split into whole 64s and the rest, and wraps every 4000 m),
so the tracks run along every beach. The colour is the mesh's sand times the
scans' light and dark, patchy over tens of metres; trampled lumpy patches come
and go with the raked stripes. Within 30 m of the camera the relief is drawn in
parallax, about 5 cm deep, and shades itself away from the sun, so a low sun
throws long little shadows. The wet sand follows the surf on the water
(`surf.hlsl`'s timing): each crest's swash runs up the face and back, a thin
sheet with foam lace on its front; the sand it leaves shines like glass for a
couple of seconds; below the reach of the bigger waves a ragged band stays
soaked and darker, the damp scan's texture, with damp sand a few metres above
it. Dune scrub, dark sea grape and straw-green sea oats, grows in clumps on
the dune and thickens into the land behind, with a tuft here and there on the
slope; each clump shades the sand away from the sun. A line of sargassum lies
just above the reach of the bigger waves, golden brown and in clumps, with an
older, darker, sparser line a few metres higher and the odd stray strand
between; some beaches get more than others. Testing:
`-ShipBeachTune=relief,contrast,wetband,debug[,seaweed,scrub]` (default
`0.05,1,1,0,1,1`; debug 1 paints the soaked sand red, the glassy film green and
the swash blue, 2 the shore's coordinates, 3 the seaweed red, the scrub green
and how overgrown blue).

### Palms and trees

`Game/ShipPlants` plants the land in 500 m tiles round the camera, out to
about 3.3 km. Each tile is worked out on another thread from the coastline,
the beaches and the building footprints (the same data the land is drawn from),
so the same place always grows the same plants:

- coconut palms in groves along the back of the sandy beaches, 10-16 m tall and
  leaning out to sea, and the odd one on an ordinary shore;
- behind a beach in town, a row of date palms every 14 m;
- on the land, trees and bushes in patches, thickest in a green fringe behind
  the coast, sparse among the buildings and never inside one.

The palms are drawn from 3.5 km, the trees from 2.2 km and the bushes from
1.1 km; together they cost about a frame a second. The palms are ordinary
meshes (about 2,000 triangles) in hierarchical instances; the trees and bushes
are Poly Haven's full scans (1-2 million triangles a tree) drawn with Nanite,
which keeps the leaves' area as it simplifies them far off. Both masters,
`M_PlantSway` (cut-out leaves that sway in the wind, more the higher up) and
`M_PlantSolid` (trunks and branches), light the leaves through from behind.
Plants cast shadows and sway only near the camera, as the Graphics page's
"Tree shadows and sway" says. Shadows go by 125 m square (each tile's plants
are split that way): every square with any part that near keeps them, so
nothing that near loses its shadow. Sway stops
per plant (Unreal's `WorldPositionOffsetDisableDistance`). On the M5 the trees
drawn into every shadow cascade were the biggest single shadow cost; turn it
up on a faster machine.
Testing: `-ShipPlants=0` plants nothing; `-ShipPlantDetail=<m>` sets the
distance (0 = everywhere) over the setting.

The models are left out of git (`Content/Plants`): the setup script's `plants`
step brings them in.

- **Trees and bushes:** *Island Tree 01-03* and *Searsia Lucida*, from Poly
  Haven (CC0). `Tools/plants/fetch.sh` downloads them as glTF, with the leaves'
  cut-out maps (about 260 MB).
- **Palms:** the coconut palm and date palm from your plants folder
  (`Assets/Plants`, or `SHIPSIM_PLANTS`), read straight from
  their zips. Where they came from, and on what licence, is not yet known, so
  keep them out of git and out of anything shared until it is.

Then:

    SHIPSIM_STEPS=plants "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

Without the models the game simply has no plants.

### Roads

**Where they come from** (`Tools/roads`). Every road of Miami, the Keys and
the Bahamas the game shows, from OpenStreetMap (data (c) OpenStreetMap
contributors, ODbL). `fetch.sh` downloads Geofabrik's Florida and Bahamas
extracts (about 700 MB, into `Tools/roads/osm`, left out of git) and sets up a
Python `.venv` with pyosmium; `extract.py` keeps the motorways down to
residential streets inside the game's charts and writes `Content/Data/roads.bin`
(about 7 MB, kept in git, so nobody needs the downloads to play).

**Full width.** Each road is drawn as wide as it is: its lanes (3.0-3.66 m by
kind, OSM's `lanes` where given), shoulders, parking lanes (`parking:*`), the
median of a divided road, and either side a kerb, a verge and a sidewalk
(OSM's `sidewalk` where given). Miami's are its usual ones - a grass swale and
a 1.5-2 m concrete walk on the streets, wide walks and no grass on the main
roads; South Beach and downtown/Brickell get 3 m paver walks; the Bahamas
rough verges and few sidewalks; bridges a narrow walk and parapets; causeways
rough verges and rock embankments down to the water. The verge and sidewalk
stand 15 cm up a concrete kerb from the road, falling 5 cm to their outside
edge, which is closed down to the ground like their ends. They are cut back at a
junction so the corners meet, and the markings fade out across it.

**Fitting them to the game's coast** (`SimCore/Roads`). The coastline is
coarser than OSM's, so each point is checked against the land: a road a little
off it is moved inland, one over water is a bridge (raised in one smooth arch
across its whole chain of pieces, on piers) or, if it runs between two shores,
a causeway on an embankment; roads on islands the game doesn't have (Venetian
Islands, Star and Fisher Islands' streets, Paradise Island; about 8%) are left
out. The city's boxes that stood on a road are taken away.
`Tools/parity/roads.sh` checks the build, its cost and draws maps of downtown,
South Beach, Nassau and Bimini.

**Paved ground** (`Tools/roads/paved.py`, `PavedSet` in `SimCore/Roads`). From
the same extracts: the surface parking lots within 3 km of the coast (striped in
9 ft stalls either side of their aisles, along each lot's longest side, with
oil where the cars stand), the ports' yards (PortMiami's whole island, Port
Everglades, Nassau, Freeport) and the coastal airports' aprons in big concrete
slabs, and the concrete piers out over the water on posts (OSM's wooden docks
are left out until there is a wood scan). Lots and yards are cut in triangles of
30 m at most, so what falls in the game's coarser sea is left out; they are built
into the roads' squares.

**Seawalls** (`Game/ShipWorld::BuildShore`, `M_Seawall`,
`Tools/unreal/seawall.hlsl`). An ordinary shore (not a beach) that runs within
300 m of streets for most of its length is the town's bulkhead: the shore's 8 m
of sand stood nearly on end, in weathered concrete with a lighter cap, dirt run
down from it and the tide's dark slimy band. Mangrove and park shores, with no
streets near, keep their sand. The docking job's pier is in the concrete scans
too (`M_Built`, `Tools/unreal/built.hlsl`).

**Streaming.** The roads are built in 2 km squares round the camera, up to
four a frame, nearest first: main roads, bridges and causeways out to the draw
distance (8 km at most), streets to 3 km; the port yards and piers with the main
roads, the parking lots with the streets. Downtown, the busiest place, is about
660 000 vertices; with the paved ground and seawalls the game still holds 60
frames a second downtown (at most about 2 ms of GPU a frame).

**The material** (`M_Road`, `Tools/unreal/road.hlsl`). Scanned asphalt (main
roads darker and fresher), concrete and herringbone-paver walks, mown lawn and
wild grass verges, and old concrete on bridges and seawalls, all from one shared
sampler and only what each pixel needs. Drawn on top: the lane markings (double
yellow, 3 m dashes on 12 m, edge lines, one-way roads), crosswalks and stop
bars at junctions of marked roads, wheel-polished paths and the oil line down
each lane, patches of newer asphalt, the walks' 5 ft joints and driveways
across the swale. The islands' open land (`M_Ground`, `Tools/unreal/ground.hlsl`)
keeps its colours but takes the grain of the grass scans.

**The scans.** They are licensed Megascans, so they are not in git. To set them
up, put the downloaded folders in `Assets/Textures` (or give the folder as
the argument), then

    Tools/roads/.venv/bin/python Tools/textures/ground.py
    SHIPSIM_STEPS=roads "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

`ground.py` packs each into a colour map (AO folded in, roughness in alpha) and
a DirectX normal map at 1024; the `roads` step imports them into
`Content/Textures/Ground` (`SHIPSIM_REIMPORT=1` imports them again) and builds
`M_Road`, `M_Ground`, `M_Seawall` and `M_Built`. Without the scans (a fresh
clone) the game draws the roads in flat colours and the land, shores and pier as
before.
Testing: `-ShipNoRoads` leaves the roads out.

### Wakes, prop wash and spray

- **Your boat's wake** (`SimCore/WakeSim`) is the browser's iWave simulation: a
  512 x 512 patch that follows your boat (360 m across for the small boats up to
  1.7 km for the tankers), stepped 30 times a second on its own thread. The hull
  pushes the water aside, so the Kelvin V and the transverse waves appear
  without being drawn. The same waves lift and tilt the boats and the water
  material, and a hard slam by the bow lays white water down. It costs about
  5 ms a step, 30 steps a second: 15% of one core. A planing hull presses only
  with its after part, deepest at the transom, as a wedge about three times her
  draft at rest, so a fast speedboat still leaves a V.
- **Every boat's wake** (`Game/ShipWakeField`, `Tools/unreal/wake_*.hlsl`): the
  same wave equation, on the graphics card, on two square grids round your
  boat (or round the camera when it is more than 700 m from her): a fine one of
  0.7 m cells and a coarse one of 2.8 m cells. Each of up to 16 boats nearest
  the camera, yours and the traffic, presses her hull into them as she goes, so
  every one leaves a Kelvin V of diverging and transverse waves that cross and
  add up with the others' and run on long after she has passed; the hulls and
  screws churn foam into it that fades over half a minute. Each grid steps 30
  times a second in two passes (`M_WakeSrc` the hulls, `M_WakeStep` the waves
  and foam). With it on, the water draws its heights, slopes and foam, while
  your boat still floats on its own simulation and keeps its bubbles and boils.
  Water quality High: 768 cells each (about 540 m and 2.2 km across), Ultra
  1024, Medium the coarse grid alone (512 cells, 1.4 km), Low off as before.
  Cost on the Air (High): about 1.0 ms of GPU a frame (2.2 ms on a frame that
  takes two steps) and 0.05 ms on the game thread. `-ShipWakeField=0..3`
  forces a level for tests, `-ShipWakeFieldLog` logs what is in the grids.
- **The long wake** (`M_WakeScar`, `Tools/unreal/wake_scar.hlsl`): a third grid,
  of 5 m cells, 3.8 km across at Medium, 5.1 km at High and 7.7 km at Ultra,
  remembers what each boat leaves once her waves and foam have gone: large
  bubbles that rise out within a minute (the milky turquoise just astern),
  fine bubbles that stay down for ten minutes or so (the paler band behind a
  ship for kilometres), and the slick her turbulence brings up, which damps the
  ripples for up to half an hour in a light wind and less as it rises, so the
  band is smoother than the sea round it and shows as a lighter streak toward
  the horizon. Each spreads slowly sideways, so an old wake is wider and
  fainter, and boats' wakes add up where they cross. It steps four times a
  second; a pause stops its clock rather than wiping it. Its cost is within
  the run-to-run noise of the frame times. `-ShipWakeScar=0` leaves it out.
- **Prop wash**: the screws beat a jet of bubbles into the water behind the
  boat (in front of the propeller when you go astern), growing with throttle:
  white churned water at the stern, a milky turquoise cloud that lasts half a
  minute behind a big ship, a rough, boiling surface.
- **Spray** (`SimCore/Spray`, `Game/ShipSpray`): drops, mist and ragged lumps of
  torn white water. It comes off the bow wave itself (`SimCore/BowWave`'s
  `Throw`): small lumps toss off the crest as it tumbles; a bow driving into a
  wave throws a sheet, more and faster the harder she hits; a planing boat flings
  sheets sideways from where her bottom meets the water, and her drives throw a
  rooster tail. Slams further aft come from the hull. All of it blows downwind.
  `M_Spray` (`Tools/unreal/spray.hlsl`) tears the lumps open as they fly and
  lights them by the sun and sky, so they are dark at night; each is smeared
  along its motion past the camera, not over the sea. At most 3000 pieces.
- **Bow waves** (`SimCore/BowWave`, `Game/ShipWakes`): the water a bow throws up,
  down each side of every boat near the camera. It starts where she really enters
  the water, opens out as a wedge, leans over its face and breaks into lumps that
  run aft; white where it tumbles, dark as the sea where it does not. Its height
  is that of a steady bow wave for her speed, draught and how fast her forebody
  opens, less what breaking takes out: about 1.3 m on the tug, 1.9 m on the yacht
  and 2.8 m on the container ship at full ahead in a calm. It reads her hull from
  33 sections exported from the browser's models. The browser's own coarser strip
  is still there for `Tools/parity/bowwave.sh`, which holds it to a tenth of a
  millimetre (`Vessel::classicHydro`); the game draws the finer one (the skin),
  which `Tools/parity/bowspray.sh` checks. About 0.3 ms of processor a boat; with
  the new spray and foam band, about 0.7 ms more of GPU a frame on the Air than
  the old strip (`Tools/perf/bench.sh`, 2026-12-22).
  The breaking crest also leaves a white band on the sea, running off at about 20
  degrees (`Tools/unreal/wake_src.hlsl`); traffic ships leave one too.
  Drawn with `M_BowWave`, in the sea's own colours and light. Off on the Graphics
  page, or beyond about 900 m.
- **Foam trails** (`SimCore/Ribbon`): a ribbon of foam behind each of your
  boats and the four nearest traffic ships under way within 1.5 km, spreading and
  fading over half a minute or so. Behind the boat you drive it takes over where
  the wake simulation's patch ends. The trail is drawn a little toward the
  camera (`M_Ribbon`), since the sea's mesh coarsens with distance and would
  hide it.
- **Hulls through the water** (`Game/ShipUnderwater`, the browser's
  `water/underwater.js`): the sea is opaque, so each frame a scene capture draws
  just the boats within about a mile, from the camera, into a half-size picture
  with their depth; the water material looks up what lies behind each water
  pixel and lets the hull show through, bent a little by the waves and losing
  red first, then green and blue, as the sea bed does. A keel shows metres down
  on the Bahamas banks and is gone within a metre or two in murky water. From
  above, a flared hull hides most of its own underbody. "See-through water" on
  the Graphics page turns it off; its cost is within the run-to-run noise of
  the frame times.
- Testing flags: `-ShipUnderwater=0` (no see-through water), `-ShipUnderDebug`
  (paints the water red where a hull is in the picture, yellow where it lies
  below that water), `-ShipBowWaves=0` (no bow waves, to compare),
  `-ShipTrafficWait=<s>` (lie off the traffic ship that much longer before its
  picture) and `-ShipVisitPitch=<radians>` (look down on her from higher).
  With `-ShipSeaFilm`, `-ShipViews=<yaw>,<pitch>,<zoom>,<along>,<up>;...` takes a
  picture from each of those angles in one run instead (`view-0.png` and on;
  `along` is what it looks at, 1 her stem and -1 her stern, `up` metres above her
  middle), and `-ShipBurst` holds each until spray is flying.
  `-ShipAt=<x>,<z>,<heading>,<knots>` starts her heading that way at that speed.
  With the bow waves and trails, a full picture run held 60 frames a second at
  11.9 ms of GPU a frame.

Measured on this MacBook Air (M5) with `-ShipShots`: 60 frames a second held with
every boat at speed and astern, GPU 12-14 ms a frame at the 70% render scale,
so there is not a lot of headroom. Weather stays in that range: about 11.5 ms in
fog and 12-14 ms otherwise. Repeat runs differ by half a millisecond or more, so
that figure cannot show small costs. If it warms up, lower `r.ScreenPercentage`
in `AShipGameMode::BeginPlay`.

To look at it without playing: `-ShipShots=<folder>` (pictures, then quits),
with `-ShipBoat=1..5`, `-ShipSea=0..3`, `-ShipThrottle=-1..1` (ships take a
telegraph order: half ahead or slow astern).

### Weather, fog and the time of day

`SimCore/Weather` is the browser's `sim/weather.js`, number for number (it
keeps the same random numbers in the same order, so a seed gives the same day:
`Tools/parity/weather.sh` replays six seeded days against the browser's). Four
stories: **trade wind**, **cold front** (the wind backs and freshens, a squall
line comes through about five hours in, then it veers north-west and blows),
**squalls**, **sea fog**. Each shapes the wind and its direction, cloud, swell,
haze, fog and showers over the hours, with a slow random wander of the wind, the
trade wind's afternoon freshening, rain and squall cells that drift down on you
with a gust front ahead of them, and fog banks that drift with the wind.

- **The boats** feel the wind where they are at once (a squall's gust front
  pushes them and whitens the crests); **the waves** follow the wind averaged over a
  quarter of an hour. The FFT sea is rebuilt in small steps, at most every 20
  seconds (about one frame's work on the game thread each time), at a tile size
  that stays put for the day, so the waves grow rather than jump.
- **The traffic** sees the visibility: under two miles the ships slow to a
  safe speed, sound Rule 35 fog signals and treat each other by Rule 19. A fog
  signal from a ship you cannot see shows as text with its bearing.
- **Drawing** (`Game/ShipWeather`): the fog is the level's exponential height
  fog, its density set from the visibility (contrast falls to 5% at the
  visibility) and its depth from whether it is fog or rain; white by day, dark at
  night. The sun and moon move with the hour (the browser's path: the sun 65
  degrees up at noon, the moon about nine hours behind it); the sky atmosphere
  does the sunset, a second atmosphere light is the moon, and the exposure
  opens up a little at night and by up to 3 stops at dusk and dawn (a fixed
  exposure would draw the real twilight sky black; `-ShipTwilight=` tunes it).
  Stars come out at night; rain falls past the lens in three
  layers of streaks, leaning with the wind; each squall cell has a grey
  curtain of rain you can watch coming. All of it is a few draws and a few
  hundred shader operations a pixel, and none of it costs the processor anything
  worth measuring.
- **Clouds** come from one map (`SimCore/CloudField`: 512 by 512, 20 km square,
  repeating, made at start-up in about a tenth of a second) that drifts with the
  wind. Its values are ranked, so the weather's cover is exactly the share of
  sky that is cloud. Everything that shows a cloud reads the same map, so the
  cloud overhead is the one mirrored in the water and the one whose shadow
  crosses the sea:
  - **The sky.** With high or ultra water they are Unreal's volumetric clouds
    (`M_CloudVolume`, `Tools/unreal/cloud_volume.hlsl`): a layer 1.2 km up and
    2.4 km deep, each cloud with a flat base and a top as high as it is wide,
    carved by the engine's 3D noise; an overcast is an even grey sheet. On low
    and medium (the MacBook Air) they are a flat layer 2 km up drawn on the sky
    dome (`M_Clouds`, `Tools/unreal/clouds.hlsl`), lit toward the sun and grey
    in its thick middle.
  - **The water's reflection.** The sky light captures the sky with its clouds,
    so the water reflects a broad average of that capture, takes out the
    clouds' share and puts back the cloud from the map where each wave looks,
    blurred as much as the waves' slopes spread it (`ocean_colour.hlsl`).
  - **Shadows.** The sun's light function (`M_CloudShadow`) takes the sun off
    land and boats under a cloud, the water takes it off its glitter, and the
    boats' bow waves dim with the same lookup on the processor
    (`AShipOcean::SunAt`).
  - **Light.** Under an overcast the sky light captures the grey ceiling, so
    everything is lit grey and flat; the haze turns grey with it, warmer and
    dimmer as the sun goes down.

  With clouds off (`Clouds=False` under `[ShipSim]` in
  `Config/DefaultGame.ini`) the weather is unchanged: cloud cover still dims
  the sun and hides the stars, only the drawn clouds are gone. Testing flags:
  `-ShipClouds=<0..1>` (cover in fixed weather), `-ShipCloudVolume=0/1` (the
  flat layer or the volumetric clouds, whatever the water quality),
  `-ShipCloudLight=<strength>` (how bright the flat clouds are; 1.5).
- **Keys**: Y changes the story (fixed weather, then each story), U the
  clock (real time, 10x, 60x, stopped), O jumps to dawn, morning, afternoon,
  dusk or night. K and , . go back to fixed weather and the sea states. The
  panel shows the time, the wind where you are, the visibility and the
  conditions.
- Testing flags: `-ShipWeather=0..4` (fixed, trades, front, squalls, fog),
  `-ShipHour=`, `-ShipClock=` (weather seconds a second), `-ShipSkip=` (hours
  the day runs before the start), `-ShipWeatherSeed=`, `-ShipStorm=<metres east>`
  (a squall cell there), `-ShipQuick` (only the first pictures),
  `-ShipTrafficSeed=<n>` (the same traffic every run), `-ShipMaxFps=<n>` (the
  frame cap, 60 by default; 0 for none). Giving `-ShipSea=` and no
  `-ShipWeather=` keeps fixed weather.

### Navigation lights

After dark (and in thick weather) lights come on (`SimCore/NavLights`, the
browser's rules; `Game/ShipLights` draws them). A light is a glow a few pixels
across at any distance, fading with its range and with fog or rain.

- **Arcs, Rule 21**: masthead light 112.5 degrees either side of ahead, green
  and red sidelights from ahead to abaft the beam on their own sides, sternlight
  over the rest. At anchor, white lights only. A trawler shows green over white.
- **Your boats**: L switches yours (the game reminds you at nightfall); the
  others' crews light up at dusk. From your own helm you don't see your own.
- **Traffic**: every ship, out to about 6 miles on a clear night.
- **Buoys**: red and green flash every 4 s, yellow likewise, the safe-water mark
  Morse A; they light at dusk or when visibility drops under 1500 m.
- Both games carry the same lamps: the tug and yacht have sternlights and the
  speedboat an all-round white on a staff (an `'allround'` arc).
- The little lamp fittings on your boats and the buoys light and go dark with
  them. Night with busy traffic holds 60 frames a second.
- Testing flag: `-ShipDark` starts with your own lights off.

### Channel marks, beacons and lighthouses

Beyond the tutorial's nine buoys, 434 aids to navigation (`SimCore/NavAids`,
`Game/ShipNavAids`, `Content/Data/navaids.json`):
- **Where:** every mark OpenStreetMap has in the game's waters (about 150,
  from (c) OpenStreetMap contributors, ODbL: Fishermans Channel's lights,
  PortMiami's turning basins, the lighthouses), and mock marks laid along the
  real channels where it has none. The mock channels are Government Cut inside
  the jetties, the Intracoastal down Biscayne Bay from Haulover to Card Sound,
  the Miami River, Bear Cut, Dinner Key, Port Everglades, Hillsboro, Boca Raton
  and Lake Worth inlets, and in the Bahamas Freeport, Lucaya, Bimini, West End,
  Nassau and Chub Cay. US waters are IALA-B: red to starboard coming in from
  sea, even numbers.
- **What:** lighted buoys in the ship channels, timber daybeacons and light
  beacons (red triangle, green square) in the bay, yellow special marks,
  safe-water buoys off the big inlets, and lighthouses.
- **How:** instanced meshes. The buoys within 1.5 km ride and lean with the
  waves; the beacons' boards face along their channel.
- **At night:** each lit mark flashes its own character (Fl, Fl(2), Q, Iso,
  Mo(A)...), and the lighthouses carry 15 to 20 miles.
- **On the chart, radar and minimap:** the marks, with the channels as dashed
  lines on the chart.

`Tools/navaids/build.py` remakes the positions from the OSM extracts
(`Tools/roads/fetch.sh`):

    Tools/roads/.venv/bin/python -I Tools/navaids/build.py

`Tools/navaids/models.py` builds the models as small glbs in
`Tools/navaids/models` (kept in git): daybeacons, light beacons (lamp at 6 m),
a yellow diamond beacon, red and green pillar buoys (lamp 2.87 m), a red and
white safe-water buoy (lamp 3.6 m), a yellow special buoy (lamp 2.41 m) and a
white lighthouse (lamp 30 m). They are at real size, with the pivot at mean
water level, and one material (`M_NavPaint`) paints them all by vertex colour.
The red lateral buoy the game prefers, PK25, is someone else's model and stays
out of git. Put `PK25_Lateral_Navigation_Buoy_Red.fbx` in `Tools/navaids/pk25/`
and `models.py` extracts its textures and makes a green twin. Without it, the
pillar buoys stand in.

    Tools/roads/.venv/bin/python -I Tools/navaids/models.py
    SHIPSIM_STEPS=navaids "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

### Marinas

Nineteen real marinas round the coast (their places from OpenStreetMap), from
Miami (Miami Outboard Club, Key Biscayne Yacht Club, Crandon, Grove Harbour)
up to Riviera Beach, down the Keys to Flamingo, and across the Bahamas (Bimini,
Berry Islands, New Providence, the Abacos), each with a small waterfront: a
dock or float out over the water, a boat or two alongside, a building or two
set back on the land and props along the edge (`Game/ShipMarinas`,
`Content/Data/marinas.json`, 89 things). Each suits its place: a working
harbour gets a warehouse, a container wall and crates; a resort a beach
restaurant, umbrellas and deck chairs; a fishing camp a fisherman's house,
barrels and crates. **No
model is used more than three times in the whole world**, so it doesn't repeat
(the layout asserts it and the game enforces it again). Plants keep clear of
the buildings. `-ShipMarinas=0` leaves them out.

The 33 models are free on Fab under Creative Commons Attribution (CC BY 4.0),
credited in `Tools/marinas/assets.json` and below; they stay out of git. Two
are left out (`"skip"` in `assets.json`): Rowboat Rescue is a whole scene
(sea, shadows, light beams) round the boat, and the forklift RAWscan lies on
its side on a patch of its scanned ground. To
set them up, download each one from its Fab page (the `.glb` where there is
one; the file each wants is in `assets.json`) and then:

    python3 -I Tools/marinas/gather.py        # ~/Downloads -> $SHIPSIM_ASSETS/Fab/Marinas/<slug>, with CREDIT.txt
    SHIPSIM_STEPS=marinas "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"
    Tools/roads/.venv/bin/python -I Tools/marinas/layout.py

The import step makes one mesh per model in `/Game/Marinas` (Nanite for the
dense ones) and writes their sizes to `Saved/Marinas/bounds.json`;
`layout.py` scales each to its real size (in `assets.json`; `"trim"` sizes a
model without its stray far-off vertices, `"sink"` puts a scan's own patch of
ground under the sand), finds a straight stretch of shore with open water near
each marina (a sheltered one before an open sandy beach), and lays the kit out
along it: the dock and boats from where the water starts (about 6.5 m off the
coastline, 27.6 m off a sandy beach, as `SimCore/Surf` draws the shore), the
buildings set back on the land, clear of each other and of the game's own
buildings. Testing: `-ShipFrom=dx,dz` puts the chase camera that way from the
boat and `-ShipLookAt=x,z` aims it at a spot (with `-ShipSeaFilm` for pictures
of a marina from the water).

Credits (all CC BY 4.0, from fab.com): Dock Pier by Pixol3d; Sea House by
a9908244; Wooden deck A by Quad studio; Beach restaurant by Andres Mora;
Warehouse Building by Hephaestus Studio; Hut by Arshadarif; Wooden House by
Helindu.Art; Free Small Old House, Backyard Utility Shed and Simple Old Shed by
Jimbogies; Old Fisherman's House and Rusty ship bar by Arhidrona; Coastal Fog
Signal Building and Lighthouse Keepers Quarters Row by Abhijit Dengale; Wooden
Garden Shed by KenVeel; Container scan No. 8 by 3Dystopia; Fishing Boat by
Charlie catling; small boat by Jean Christophe Perret; Rowboat Rescue by
nheitzman; Wooden Boat 1 JFG by JamyzGenius; Old Beach props by ThunderPWN;
Pallet+Boxes+Forklift RAWscan by Spogna; Big Crate by Polytricity; Pile Of
Crates Basic and Rope & Chain Fence by Rosbergen Designs; Wooden Barrel by From
The Void; Rusty and Oil Stained Oil Barrel by Sunbox Games; Pallet wooden 02v1
by Simple Assets Store; Rustic Wooden Picnic Table by TDR Store; Bench
Baltimore US by Kirler3; Deck Chair by Malovsky Store; Umbrella Open by
Muhammad Furqan Tahir; Marine Lamp - Tappi by Francesco Coldesina.

### Landmarks

Real Miami buildings, modelled one at a time to match photographs and survey
drawings, stand in for the city's boxes on their own lots. The first is the
Colony Hotel, 736 Ocean Drive (1935, Henry Hohauser): its OpenStreetMap
footprint (11.9 m front, 37.8 m deep, 16.1 m to the top of the fin), the
front measured off recent straight-on photographs of the restored hotel
(white, sky blue and cobalt; the fin 1.1 m wide), the sides off the HABS
elevation (FLA,13-MIAM,18-1).

The second is the Carlyle, 1250 Ocean Drive (1941, Kiehnel & Elliott):
- **Footprint:** OpenStreetMap way 380861944. A 21.0 m front block on Ocean
  Drive, a light court in its south side, and a wider back block to 40.4 m along
  13th Street.
- **Front:** measured off a straight-on Commons photograph (2016), scaled from the
  frontage; storeys come out at 3.15 m.
- **What's on it:** three fluted pylons with half-round hoods, stepped tops and
  flagpoles, pierced grilles, wrap-around corner windows under rounded eyebrows,
  and the ring-motif porch railing.
- **Night:** after a 2018 photograph. White floodlights at each pylon's foot, the
  red-pink neon "The CARLYLE" on its teal strip, and a café under lavender
  umbrellas.
- **Estimates:** the ground floor's height and how far things stand out from the
  front.

Next door to the Colony stands the Beacon Hotel, 720 Ocean Drive (1936, Harry O. Nelson):
- **Footprint:** OpenStreetMap way 380861901 (five storeys). Its outline also takes
  in the low building to the north; the hotel's tower is the south 12.3 m, and
  the neighbour stands beside it as a plain two-storey block.
- **Front:** widths of the middle from the straight-on HABS photograph
  (FLA,13-MIAM,12-1); the wings and heights from a 2023 Commons photograph. It is
  18 m to the parapet.
- **What's on it:** the recessed middle bay with its five-arched crown, chevron
  capitals on the pylons, strips of circles and diamonds, speed lines under the
  windows, half-round bowls on the wings, fountain panels, and "BEACON HOTEL" in
  aluminium letters.
- **Night:** after "Beacon Hotel at Night". White neon up the pilasters, blue on
  the bay's edges and round the crown with a blue wash, cyan rims on the bowls,
  the letters lit white. Under the canvas canopy, cobalt café umbrellas and a
  string of bulbs along the porch.

The third is a park, not a building: the Miami Circle at Brickell Point, 401
Brickell Avenue. A ring of basins cut in the limestone about 2,000 years ago
was found here in 1998, buried again in 2003, and has been a park since 2011.
- **Park:** from OpenStreetMap. The outline is way 217385717 (0.87 ha). The
  riverwalk follows ways 618950093 and 992923009, the seawall way 1167456395.
  The paths, the drive loop by the bridge and the palms along the river are
  mapped too.
- **Circle:** centred on the mapped ring path, the edge of a coral-flagstone
  disc 18.7 m across with a ragged rubble rim. Its rings are measured off the
  overhead Commons photograph "Miami Circle aerial view.JPG": a ring of muhly
  grass 11.3-14.5 m across, a gravel ring 8.8-11.3 m across over the buried
  ring of basins, and a disc of grass in the middle.
- **Around it:** rough oolite boulders and cut-block seats along the walk, an
  interpretive plaque or two, a hedge along Icon Brickell, all placed from the
  Commons photographs.
- **Night:** warm globe lamps along the riverwalk (500 lm each).
- **Estimates:** the walk's width (5-7 m), the lamps' spacing and height, the
  hedge, the boulders' sizes, and the 24 dark stones in the gravel (one per
  basin).
- **Caveat:** the game's coastline here is coarse. It has no Miami River, and
  the bay shore is about 300 m east of the real one, so the seawall stands on
  land for now.

Two doors south of the Beacon stands the Celino, 640 Ocean Drive: Henry
Hohauser's Park Central Hotel (1937), renamed in 2021:
- **Footprint:** OpenStreetMap way 255394411 ("Park Central Hotel"). A 15.2 m
  front on Ocean Drive and 36.4 m deep.
- **Front:** widths measured off a recent straight-on photograph of the hotel
  (wings, cobalt pylons and the middle as fractions of the frontage). Storeys
  and details come from the Commons photographs "Park Central Hotel (Miami
  Beach).jpg" and "Miami Beach - Park Central Hotel (2011).jpg". Seven storeys,
  24 m to the wings' parapet.
- **What's on it:** today's colours. White wings with a pair of windows a floor
  between ledges. A lavender-grey middle with white chevron fins between cobalt
  pylons, and an oval and flagpole on top. A cobalt band with three portholes
  and "PARK CENTRAL HOTEL", and ribbon windows on the wings. "PARK CENTRAL"
  runs down the south side. The terrace café has white umbrellas.
- **Night:** after a recent night photograph. Blue floodlights up the pylons, a
  blue oval, warm portholes and cyan-white letters, and magenta and cyan under
  the ground floor.
- **Estimates:** the ground floor's height, how far the middle and pylons stand
  out, and the sides and back.

Downtown, across Biscayne Boulevard from Bayfront Park, rises the Waldorf
Astoria Hotel & Residences, 300 Biscayne Boulevard (Sieger Suarez Architects
with Carlos Ott; opening 2028). It is modelled finished, as the renders and its
glazed lower cubes show. In December 2026 the top is still being clad.
- **Site:** OpenStreetMap way 1459955388, the one-acre lot between NE 3rd Street
  and the Holiday Inn (45 m on Biscayne, 90 m deep). The tower is square with
  the street grid at the lot's north end, as the satellite view shows, while
  Biscayne runs 10 degrees off north in front of it.
- **Tower:** nine cubes of eleven storeys, 35.2 m each, to the 317 m roof
  (Wikipedia, Dezeen, CTBUH). Each cube sits 1-3 m out of line with the one
  below, and the top one 4.5 m. A recessed amenity storey separates the cubes,
  with warm soffits under the overhangs. A column of recessed balconies with
  glass rails runs down one corner of each cube. The WA monogram is near the
  top of the east and west faces, and red aircraft lights mark the roof
  corners.
- **Glass:** a new curtain-wall material, `M_LandmarkCurtainGlass` (`Curtain`
  in `kit.py`). It is dark blue coated glass between mullions, with a slab line
  at each 3.2 m storey. By day it reflects the sky and the city below, worked
  out in the shader from the view and the Fresnel term, since the game has no
  reflections to borrow. Each pane is tipped a hair, so the reflection breaks
  up pane by pane as on a real tower. At night rooms are lit by chance: about
  a quarter of the residences and half of the amenity floors, brighter toward
  each storey's ceiling, some warm, some cooler white. An alpha under 0.04
  makes opaque coloured glass instead: the podium's pale blue-grey panels,
  with teal ones in clusters, as in the 2026 photographs.
- **Podium and street:** parking floors behind the coloured glass, a glazed
  lobby, a bronze canopy on Biscayne with warm lights under it, a pool deck
  with palms on the roof, and coconut palms along the sidewalk.
- **Sources:** the Commons photographs "Waldorf astoria 1/2/3.jpg" (July to
  October 2026) and "Waldorf Astoria Hotel and Residences Construction Downtown
  Miami*.jpg", the Dezeen renders (13 May 2022), and satellite imagery.
- **Estimates:** no drawings are public. The cube's plan, 33 x 33 m, comes from
  the photographs (width against a cube's height) and the floor area. Each
  cube's offset comes from the renders. The podium is 31 m high and 62 m
  deep. The lobby, the canopy and the pool are placed, not surveyed, and so
  are which corners carry the balconies and which faces the monogram.

The United States Post Office, 1300 Washington Avenue (1937, Howard Lovewell
Cheney), stands on the corner of 13th Street as it is today: the round lobby
with its lantern, the eagle over the marble doorway, UNITED STATES POST OFFICE
round the frieze, the two wings and the tiled arcade on Washington Avenue.
- **Plan:** OpenStreetMap way 316984493 set against the aerial view: the drum
  14.3 m across at its cornice, the south wing 18.8 m along 13th Street.
- **Heights and entrance:** a pinhole camera fitted to four Google Street View
  views (August 2026) from known points of that plan: wing coping 8.05 m, drum
  cornice 11.45 m, lantern rail 17.25 m, doors 1.07-3.5 m, 6 x 11 glass
  blocks. Nothing from Google is kept in the project.
- **Details:** those views and Wikimedia Commons photographs: the eagle, the
  lettering, the lantern's grilles, the roof's six tile medallions, the pink
  veined marble, the coral stone, the iron gates and rails.
- **Surfaces:** pink marble, coral limestone, blue-green Ludowici tile and
  bronze are painted by `Tools/textures/postoffice.py` (our own work, not
  scans). Glass blocks, steel casements with blinds, and palm leaves have their
  own materials. Its painted parts use `Enamel`: the shared `Paint` material
  has no colour connected and renders black.
- **Night:** no neon, since the building has none. Floodlights in the planters
  wash the drum, the lantern windows, glass blocks, doors and some offices
  glow, and there are lamps under the arcade, by the ramp and on the flag.
- **Estimates:** how far things stand out from their walls, the north pavilion,
  the back of the building, the flagpole's height, and the palms and planting.
  The lobby inside (the murals and the gold post boxes) is not modelled.

Run `Tools/textures/postoffice.py` once before importing it (its textures are
not in git).

`Tools/landmarks/<name>.py` builds each one from `kit.py` (boxes, extruded
outlines, tubes), `letters.py` (channel letters with neon tubes inside
each stroke) and `parts.py` (windows set in a wall, café umbrellas); `build.py` writes the glTF and `Content/Data/landmarks.json`
(where it stands, its lot, its lights), and `--preview` draws it without the
engine:

    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py [--preview]
    SHIPSIM_STEPS=landmarks "$UE/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

The import makes `/Game/Landmarks/SM_<Name>` and its `M_Landmark*` materials, chosen by the
mesh's slot names; each vertex's alpha tells the material more. Ground (parks,
plazas) uses the game's own ground scans, picked by alpha: lawn, pavers,
concrete slabs, coral flagstone (keystone grain in Voronoi stones with mortar
joints), rough oolite, and mulch. Stucco is
painted render (Poly Haven's White Stucco by Amal Kumar), stone the painted
keystone's pitted grain (Rough Concrete by Dimitrios Savva) on upright faces
and terrazzo (Terrazzo Tiles by Amal Kumar) on floors, all CC0, fetched by
`Tools/textures/fetch.sh` and packed by `Tools/textures/ground.py`; the
alpha stains them with the old concrete scan, more low down. Paint's
alpha is its roughness. Glass shows a room behind each pane, chosen by the
alpha: blinds, curtains or dark, lit warm at night. Neon is a tube
(alpha 1) with a white-hot core or an LED strip (alpha 0.5). Curtain is a tower's curtain wall
(see the Waldorf Astoria above).

Canvas (awnings, umbrellas) is built with both its sides; the shadow map
can't let sunlight through it, so the faces looking down glow a little with
the daylight instead, and the tops a little. A landmark can also set out the game's own props
(`"props"` in `landmarks.json`: a street prop from `props.json` by name, or
any mesh, such as a palm): the Colony's café on the sidewalk has the bistro
tables and chairs under four white umbrellas, potted palms by the steps and two
coconut palms either side, and the city's own trees keep off its lot and the
sidewalk in front.

`Game/ShipLandmarks` places each one, gives its glass, neon and canvas their
own material instances and turns them up with the dark (`Night`) and the day
(`Daylight`). Its lights come
on with them: violet-blue rect lights washing the walls from the LED strips,
the signs' spill, the wall lamps by the door, the light under the canopy, the
café's magenta strip along the canopy's edge, a violet or magenta lamp under
each umbrella (the LED ring round its rim) and a green one in each planter,
within 1.2 km of the camera and
without shadows. The city's boxes, footprints (chart, plants) and the props'
wall dressing give way to each lot. Testing: `-ShipLandmarks=0` hides them, and
`Tools/landmarks/shots.sh` takes a picture from the game (`-ShipLookUp=<m>`
aims the camera that high above `-ShipLookAt`):

    Tools/landmarks/shots.sh colony-night -1418.4,-1625.3 0.66,0.75 1.25 21.5 -ShipLookUp=8
    Tools/landmarks/shots.sh carlyle-night -1274.72,-2327.91 0.99,0.143 1.9 21.0 -ShipLookUp=7
    Tools/landmarks/shots.sh beacon-night -1425.12,-1586.42 0.976,0.218 1.45 21.0 -ShipLookUp=8
    Tools/landmarks/shots.sh celino-night -1444.88,-1503.56 0.975,0.222 2.0 21.0 -ShipLookUp=11
    Tools/landmarks/shots.sh waldorf-night -7154.9,-1720.2 0.94,0.34 18 21.5 -ShipLookUp=160
    Tools/landmarks/shots.sh postoffice-night -1507,-2396 0.73,0.68 1.5 21.0 -ShipLookUp=9

**The Marlin Hotel**, 1200 Collins Avenue at 12th Street (L. Murray Dixon, 1939),
`Tools/landmarks/marlin.py`, as it is today. Footprint from OpenStreetMap (way
255402268, 13.67 x 40.7 m); front measured from Wikimedia Commons photos, the
12th Street side from street-level imagery of August 2026 (looked at, not copied;
no textures or models taken). Rounded corners, the stepped tower with carved
panels and flag, MARLIN and OSTERIA POSITANO lettering, blue awnings, the
coral-rock terrace with tables and flowers, palms. At night: a magenta roofline,
violet floods and ledge strips, lit windows, warm lamps under the awning.
Estimates: depths and projections, corner radius (1.6 m), the north side, the
back and the roof.

**The Plymouth Hotel**, 336 21st Street at Park Avenue (Anton Skislewicz, 1940),
`Tools/landmarks/plymouth.py`, as it is today: the fluted 22 m pylon and round
corner drum, slit windows, ribbon windows with their eyebrows, peach PLYMOUTH on
the two marquees, peach-edged cream awnings and umbrellas behind the marble
terrace rail, the old pole sign (PLYMOUTH HOTEL, PRIVATE POOL IN PATIO), hedges,
palms, the corner's street tree, the pool court behind. Footprint from
OpenStreetMap (way 255437948), moved 3 m to where the panoramas put the walls;
the street fronts triangulated from Google Street View of August 2026 and checked
by rendering the model from the same viewpoints; details from Wikimedia Commons
photos (P. Hughes, CC BY 4.0) and the 1940s postcards there (all looked at, not
copied; no textures or models taken). At night: the walls and pylon washed warm,
lit windows, lanterns, peach neon letters, the lit sign, lamps under umbrellas
and awnings, the pool glowing. Estimates: depths and projections, the court side,
the pool, the roof; the lighting's colours (from a dusk photograph).

    Tools/landmarks/shots.sh plymouth-night -1318.9,-3785.0 -0.385,-0.923 2.1 21.2 -ShipLookUp=10

**The blocks round The Marlin** (Collins Avenue and 12th Street),
`Tools/landmarks/collins_12th.py`: every building OpenStreetMap has there, at its
real footprint, in one model (`facades.py`: recessed windows, eyebrows,
balconies, shopfronts, awnings, parapets, roofs), with paving between them, the
1240 Collins car park and palms. They replace the city's scattered stand-in boxes
there; nowhere else yet. Heights are OpenStreetMap's where it has them, else
Miami-Dade County's roof heights (`blocks/collins_12th_heights.json`, from its
BuildingFootprint_UBIDFolio layer, where its outline fits the building),
else storeys counted on street-level imagery of August 2026, else a typical two
or three (the run prints how many of each). Fronts, colours and signs are
simplified: these are neighbours, not landmarks. `osm_block.py` reads them from
the local extract into `blocks/collins_12th.json` ((c) OpenStreetMap
contributors, ODbL). For another block, add it to `BLOCKS` there.

    Tools/roads/.venv/bin/python -I Tools/landmarks/osm_block.py collins_12th
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py collins_12th

**The Cardozo Hotel**, 1300 Ocean Drive at 13th Street (Henry Hohauser, 1939),
`Tools/landmarks/cardozo.py`, as it is today: the white Streamline front with its
rounded corners and wrapping windows, eyebrows, the pink keystone bays, cream
medallions, the three flagpoles on their fluted brackets, CARDOZO HOTEL over the
porch, the canopy slab on pink columns, the stone rail, salmon awnings, the café
under white umbrellas, the pink barrel awning into the court, palms, white pots
and the sea grape at the north end. Footprint from OpenStreetMap (way
380861903); both street faces measured off Google Street View of August 2026 and
checked by rendering the model from the same viewpoints; the ground floor's
layout also from the 1980 HABS photograph (FL-322, public domain); details from
Wikimedia Commons and the hotel's own pictures (all looked at, not copied; no
textures or models taken). At night, as in the hotel's photographs: rose light up
the piers of both faces, white letters, lit windows, porch lamps, strings of
bulbs on the rail. Estimates: depths and projections, the back wing and court,
the roof.

    Tools/landmarks/shots.sh cardozo-night -1275.0,-2361.0 0.70,0.71 1.5 21.2 -ShipLookUp=7

**The Breakwater Hotel**, 940 Ocean Drive (Anton Skislewicz, 1939),
`Tools/landmarks/breakwater.py`, as it is today: the three white floors banded in
blue, casements that turn the front corners, the striped bars and roof shades
beside the tower, the stepped white shoulders, the two angled blue fins with
BREAKWATER in silver letters and neon, the prow of V-shaped ledges below them,
the standing BREAKWATER over the middle awning, the porch with its blue
balustrade, and the café under coloured umbrellas. Footprint from OpenStreetMap
(way 380875541: a 25.9 m front, 37.9 m deep). Measured off Google Street View of
August 2026 (looked at, not copied; no textures or models taken): three cameras
fitted to points on the front, the front view unwarped into an elevation and the
tower triangulated. Storeys are 3.1 m, the fins reach 21.3 m, the front is
symmetric to about 0.1 m. Tower detail after a 2003 Commons photograph. At
night, after "Ocean drive - miami beach - florida.jpg" (alyssa BLACK, CC BY-SA
2.0, looked at): blue neon letters, amber strips up the fins, white lines up the
tower, blue ledge strips, lit windows and the café's colours. Estimates: depths
and projections, the side and back walls, the roof, the porch behind the
umbrellas.

    Tools/landmarks/shots.sh breakwater-night -1360,-1902.2 0.976,0.219 1.55 21.0 -ShipLookUp=9

**The Webster**, 1220 Collins Avenue (the 1939 Hotel Webster by Henry Hohauser),
`Tools/landmarks/webster.py`, as it is today, and the first landmark modelled in
Blender (`Tools/landmarks/webster_blender.py`): bevelled stucco, the carved band
round the splayed middle bay and the two carved panels, steel casements with
their glazing bars, the bowed marquee with THE WEBSTER in exposed tube neon, the
neon rails at both corners, the porch with its scalloped brackets, door, fans and
banners, clipped hedges and the flag. Soft shadow is baked into the vertex
colours, since the game has no bounced light. Footprint from OpenStreetMap (way
255402013: 13.2 m on Collins, 40.2 m deep), roof top from Miami-Dade County.
Measured off Google Street View of August 2026 (looked at, not copied; no
textures or models taken): two cameras solved with the dimensions, both to 3
pixels. At night, after photographs on the web: pink neon at the corners, the
pale blue sign, the middle bay washed white, warm windows and porch, and a soft
street-lamp fill on the lower front. Estimates:
the back, the side windows behind the first bay, the roof, the porch floor's
height, and the carving's detail (drawn after the real one).

Its textures: the shop is seen through the windows (rooms with mannequins, rails
and shelves modelled and rendered by `webster_interiors.py`; invented, not the
real displays), the stucco carries the Poly Haven scan's grain with rain streaks
and grime painted by place, and the hedge is cards of scanned leaves (Poly Haven's
searsia lucida, CC0; both painted by `Tools/textures/webster_maps.py`). They come
into the game as `M_LandmarkShopGlass`, `M_LandmarkPlaster` and
`M_LandmarkFoliage`. After changing a room or a map:

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/webster_interiors.py
    Tools/roads/.venv/bin/python -I Tools/textures/webster_maps.py

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/webster_blender.py -- --render day night
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py webster
    Tools/landmarks/shots.sh webster-night -1392.81,-2271.35 0.987,0.159 1.0 21.2 -ShipLookUp=9.5

**Casa Casuarina (Versace Mansion)**, 1116 Ocean Drive. Reconstructed in Blender
from the hotel's exterior photographs, Wikimedia Commons detail photographs
(Vadelmavene, Prayitno, and Daniel Di Palma), the exterior published by
L'Est Republicain in December 2025, and the 2020–21 SKLARarchitecture survey.
OpenStreetMap ways 380875533 and 380875537 anchor the placement and street
heading; the estimated survey span (19.873 m) is preserved. Concealed elevations,
fine ornament and the pool are approximate.

The paired planter palms have curved, scarred trunks and staggered fronds
modelled after the exterior photos, with separate taller ground palms. They
are original geometry and use the packed project-authored bark map. Stucco and
keystone grain use existing Poly Haven CC0 maps. The building retains its packed
colour, normal, roughness and weathering maps on dedicated Casa materials in
Unreal. At night: pink wall washes, warm portal and terrace lamps, occupied
windows and warm bulbs around the front planters.

    /Applications/Blender.app/Contents/MacOS/Blender -b Saved/Landmarks/casa_casuarina/casa_casuarina.blend -P Tools/landmarks/casa_casuarina_export.py
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py casa_casuarina
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py collins_12th

The block refresh drops the two Casa placeholders after the landmark has been
registered. Use `SHIPSIM_STEPS=landmarks`,
`SHIPSIM_LANDMARKS="SM_CasaCasuarina SM_Collins12th"`, and
`SHIPSIM_LANDMARKS_REUSE_MATERIALS=1` with the setup command to import the
mansion and refresh the block mesh without rebuilding shared materials.

**The Dyer Federal Building**, 300 NE 1st Avenue, downtown Miami (the 1931-33
U.S. Post Office and Courthouse by Phineas E. Paist and Harold D. Steward, later
the David W. Dyer Federal Building and Courthouse), `Tools/landmarks/dyer.py`,
modelled in Blender (`Tools/landmarks/dyer_blender.py`) as it is today: empty
since 2008, its keystone grey with weather. Twelve Corinthian columns with carved
capitals before arched windows and carved panels, the entablature and the attic
with its windows, the carved crest with the eagle, shields and pelicans over the
middle bays, the pilastered end blocks, the two entrance pavilions with their
steps, lanterns, bronze doors and gates, the north and south fronts, the back,
the tile roofs, flagpoles, palms and planting (about 880,000 triangles). Soft
shadow is baked into the vertex colours. Footprint from OpenStreetMap (way
435378449: 77.7 m on NE 1st Avenue, 68 m deep). Measured off Google Street View
of October 2026 (looked at, not copied; no textures taken), a straight-on
Wikimedia Commons photograph of 2022, Paist and Steward's perspective of about
1930 and the HABS FL-523 photographs; the model was rendered from the Street
View camera and laid over the frame to check it. At night: warm uplights at the
columns' feet and on the crest and attic (added for the game; the empty building
is not lit like this today), the entrance lanterns and the doorways. The windows
stay dark. Left out: the construction hoarding along the sidewalk, and the
inscription on the frieze (its letters are gone; a dark band is left). Estimates:
every depth behind the front, the north and south fronts' bays, the back, the
courtyard, and the carvings' detail.

Its textures are painted by `Tools/textures/dyer_maps.py`: cut keystone with its
fossil pits and course joints, rain streaks and grime by place, and barrel roof
tile. They come into the game as `M_LandmarkAshlar` (the joints where the vertex
alpha says, none on carving) and `M_LandmarkTerracotta`:

    Tools/roads/.venv/bin/python -I Tools/textures/dyer_maps.py
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/dyer_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py dyer
    Tools/landmarks/shots.sh dyer-day -7505.14,-1731.17 0.9999,-0.016 2.4 8.3 -ShipLookUp=10

**One Thousand Museum**, 1000 Biscayne Boulevard, downtown Miami (Zaha Hadid
Architects with O'Donnell Dannwolf Partners, 2019, 62 storeys, 216 m),
`Tools/landmarks/one_thousand_museum.py`, modelled in Blender
(`Tools/landmarks/one_thousand_museum_blender.py`): a white glass-fibre-reinforced-concrete
exoskeleton round dark blue curtain wall, 38 m square. On each face two ribs stand on splayed
legs, cross in an X at 48% of the height and swing out to the corner columns at 72%; curved
balconies fill the bays beside them, and the crown is a saddle with a 17 m helipad. The curved
garage podium wraps its west and north sides. Place and podium from OpenStreetMap (ways
992535455 and 1105396201); height and storeys from ZHA and Dezeen; the form from Wikimedia
Commons photographs and Google's aerial view. Estimates (no drawings are public): the plan, each
rib's curve, the podium's height, the balcony shapes and the arches (their fins, the entrance and
the podium's perforated skin are not modelled). About 95,000 triangles, in `Enamel` (the exoskeleton),
`Curtain` (the glass; the game lights its panes at night) and `Ground`; the roots of the legs are
washed by LED lights at night. Notes in `Tools/landmarks/one_thousand_museum_notes.md`:

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/one_thousand_museum_blender.py -- --render bay night_bay street night_street base crown
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py one_thousand_museum
    Tools/landmarks/shots.sh otm-east -7254.5,-2462.5 1,0 12 9 -ShipLookUp=105

**The Southeast Financial Center**, 200 S Biscayne Boulevard, downtown Miami (1984,
Skidmore, Owings and Merrill's tower for the Southeast Banking Corporation, 233 m,
55 storeys), `Tools/landmarks/sefc.py`, modelled in Blender
(`Tools/landmarks/sefc_blender.py`). Its plan is a grid of 15 ft (4.572 m) bays:
7 on the east (Biscayne) face, 8 on the south, 14 on the west and the tower nine
deep, with the south-east notch and a six-step diagonal staircase at the north-east
corner. The crown steps down a bay every two floors toward the south-east corner,
with terraces and parapets. Two 6.1 m lobby storeys, then 53 floors of 4.11 m; every
bay has a granite pier and spandrel round a 2x2 bronze-mullioned window set 0.30 m
deep; the west face has a two-bay blank granite spine; the lobby has dark granite
piers, a plinth and band and three glass panes per bay. The garage ("the Cube")
stands behind it, with its glazed banking hall. About 121,000 triangles. At night
about 30% of the rooms are lit (the game's Curtain glass rule) with warm light
along the lobby; no crown lighting was found in any photograph, so there is none.
Footprint from OpenStreetMap (way 398246359). Measured from Wikipedia and
Wikimedia Commons photographs, ESRI imagery, CBRE floor plans and Google Earth 3D
views of 2025 (looked at, not copied; no textures taken); the crown was checked
against Earth from the east and south. Estimates: the garage's size, grid and
window pitch, the granite colour, the lobby glazing, roof equipment and terrace
parapets. Each bay carries hairline panel joints in its granite, and the dirt varies bay by bay
(heavier near the pavement); red aviation lights sit on the mast and the screen's
corners (required for a tower this tall, not seen in the photographs). Left out: the
plaza's glass canopy (removed 2020-21), the garage roof mural, the plaza's
triangular paving.

**Gesù Catholic Church**, 118 NE 2nd Street, downtown Miami (parish of 1896; this
church laid 1920, dedicated 1925; Mediterranean Revival; National Register 1974),
`Tools/landmarks/gesu.py`, modelled in Blender (`Tools/landmarks/gesu_blender.py`).
The plan is OpenStreetMap way 435520111 (its 43.1 m is the cross): a three-arch
portico 22.44 m wide on NE 1st Avenue (steps, round columns, a panelled parapet over a
dark deep cornice), a 29 x 43 m nave with seven tall round-arched windows a side
(white archivolts, roundels, a red base band with barred basement windows, a side door
with a hood), two corner towers with paired belfry arches and hipped clay-tile roofs,
the central tower in four stages (three small windows, a triple belfry, a clock, a lantern
and the cross), the tile roof with its octagonal skylight and dormers, and the
three-storey rectory at the east end with a gable to NE 2nd Street, an iron-gated arched
door, brass lanterns and a balcony. About 36,000 triangles; the roofs use the Dyer
building's clay-tile texture (`Terracotta`). At night the windows glow (the game's Glass
rule) and the front, towers and north side are floodlit warm. Measured from Wikimedia
Commons photographs (including the NW-corner view the model was matched to by eye),
Wikipedia, ESRI imagery and Google Earth 3D views (looked at, not copied; no textures
taken). Estimates: every height but the cross tip (eaves 11.8 m, ridge 18.2 m, corner
towers 24 m, central tower stages), window and arch sizes, the portico's depth, the
roof pitch, the rectory's back and east sides, and the floodlights (assumed). Wall
colours are set paler than the photographs because the game's Stucco reads warmer than
Blender's. Left out: the street trees, the traffic signal and pole, the lettering on the
rectory's sign, the lattice panels on the towers (plain squares instead), and any
interior.

**The Olympia Theater**, 174 E Flagler Street, downtown Miami (1926, Kiehnel and
Elliott; the Gusman Center's office tower), `Tools/landmarks/olympia.py`, modelled in
Blender (`Tools/landmarks/olympia_blender.py`). The tower faces north onto Flagler,
30.02 m wide (OpenStreetMap way 467892172, a Bing trace), ten storeys of buff-tan
brick: eight window rows at 3.3 m (nine columns in three groups of three) between a
belt course and a crown row under a dentilled terra-cotta cornice with a small
pediment and two masts. Windows have maroon sashes, sills, lintels and 0.30 m
reveals. The ground floor sits behind today's white Urban Umbrella shed (posts with
curved arms), with the green-and-cream OLYMPIA marquee (a bulb chase, a warm tube
round the sign and a lit end panel), the octagonal ticket kiosk (white base and coping,
wood-framed windows with maroon blinds, slatted transoms, painted pilasters, a coral
frieze with gold scrolls, a teal dentilled cornice, scrolled cresting and onion
finials), a roll-down shutter, a grille, the film-festival poster case and the
shopfronts (closed and dark at night). About 41,000 triangles; the brick is the tiling `T_Brick` set painted by
`Tools/textures/olympia_maps.py` (material `Brick`). Measured with a camera solve on
Street View panorama frames of October 2026 (looked at, not copied; no textures
taken), then matched by rendering from the same camera. Estimates: the tower's depth
(17.5 m), the side and back walls and roof, how far the marquee and shed project,
the kiosk's depth, the carving on the cornice and pediment, and the ground floor
behind the shed. At night about 55% of the rooms are lit, the marquee and sign glow
with warm spill on the facade, and lamps sit under the shed.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/sefc_blender.py -- --render day night street plaza
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py sefc
    Tools/landmarks/shots.sh sefc-close -7038.4,-1117.7 1,0.4 5 9 -ShipLookUp=60

**The Burdines flagship (now Ross Dress for Less)**, 22 E Flagler Street, downtown Miami
(rebuilt 1936-38 out of the Biscayne Hotel; opened 13 November 1938),
`Tools/landmarks/burdines.py`, modelled in Blender (`Tools/landmarks/burdines_blender.py`).
The Streamline Moderne department store faces north onto Flagler: a pale weathered
concrete front 41.4 m wide (then a splayed corner to 44.4 m; OpenStreetMap way 467891287, a
Bing trace) and seven storeys (21 m, 22.4 m over the left block), with five rows of
ribbon bands of glass block (8 in blocks, a pair of white casement sashes in each,
0.25 m reveals), a tall glass-block stair strip (11.8-17.8 m along, four columns), narrow
slits at the east end, a flat cream canopy over a grey panelled ground storey (side entry,
two pairs of glass doors round a white pier, a poster display), Ross's blue channel
letters and oval signs, blue bollards, a double-globe lamp post, a bare street tree,
planters and coconut palms. About 54,000 triangles. Measured with a camera solve on
Street View panorama frames of August 2026 (looked at, not copied; no textures taken),
with the panorama's own horizon offset (5 degrees) fitted to where the wall meets the
pavement, then matched by rendering from the same camera. History from Learning from
Miami, the Miami New Times and Wikipedia. Estimates: the walls' depth, the east, west
and back walls and their windows, the low wing to SE 1st Street (17.5 m), the roof
fittings, the canopy's projection (1.0 m), the door recesses, the posters, and where the
street furniture stands. The rounded west corner is modelled as a chamfer. The blocks use
the `BlockDim` kind (`M_LandmarkBlockDimGlass`: dark at night but for the odd lit room);
the doors, the display and the sign light the sidewalk.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/burdines_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py burdines
    Tools/landmarks/shots.sh burdines-day -7616.1,-1343.7 0.05,-1 1.5 12.5 -ShipLookUp=10

**Paramount Miami Worldcenter**, 851 NE 1st Avenue, Miami (2019, Elkus Manfredi),
`Tools/landmarks/paramount.py`, modelled in Blender (`Tools/landmarks/paramount_blender.py`).
Sources: OpenStreetMap way 992535952 (the podium outline, 44 x 92 m; 210 m, 58 levels),
Google Maps satellite imagery (the tower's oval plan, about 41 x 66 m), Wikipedia (700 ft),
Phillip Pessar's Wikimedia Commons photographs (Dec 2021, Dec 2022, March 2019 and
January 2020, CC BY 2.0) and Google Street View of Aug-Oct 2026, used to measure and to
check the model from the same cameras. The podium (27.4 m) has glazed retail, a white
garage wall with a louvre strip and faceted bay windows on its top three storeys; the
tower is an oval of cobalt curtain wall (south and east) and stacked white balconies with
glass balustrades (west and north), sparse cantilevered notch balconies, a white fascia
that sweeps from low on the glass side to high on the balcony side, and a crown with a
picket-fence rim, a plunge pool and a glass pavilion. Which sides carry balconies, the
notch balconies, the crown's sweep and rooftop, storey height (3.52 m) and every depth are
estimates; the tower's plan is read from satellite imagery that leans with height. No
textures or models are taken from elsewhere. At night the rooms light (Curtain), the
crown fascia has a white LED line, and the retail has warm lights on the sidewalk.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/paramount_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py paramount
    Tools/landmarks/shots.sh paramount-day -7452,-2271 -0.9,0.42 11 12.5 -ShipLookUp=100

**1111 Lincoln Road**, Miami Beach (2010, Herzog & de Meuron for Robert Wennett),
`Tools/landmarks/lincoln_1111.py`, modelled in Blender (`Tools/landmarks/lincoln_1111_blender.py`).
Sources: OpenStreetMap way 297682282 (51.6 x 45.5 m, turned 1.2 degrees from east; 8 levels),
Herzog & de Meuron's project page (37.8 m, floor heights 2.4 to 10.4 m, 300 cars),
Architectural Record (June 2010), the architects' section and plan drawings, Wikimedia Commons
("1111 Lincoln Road at night", "Parkhaus Lincoln Road") and Google Street View of Aug 2025 and
Aug 2026, from which the deck levels were solved with a camera fit (to about 1 m) and the
model checked from the same cameras. Five cast-concrete decks and the roof, with no outer
walls, stand on tapered wedge columns that lean in the plane of each face, alone or in V
pairs; ramps wind up between decks around an open stair; steel cable rails, parked cars on
every deck, a glazed retail floor with mullions under a board-marked canopy, the blue-glass
boutique set back between decks 3 and 4 on Alton Road, and a roof with a core, a penthouse
and a planted oval. The column pattern, the ramps and stair, the boutique's depth, the
roof layout (it can't be seen from the street), the north and east ground-floor walls, the
sign's position and every colour are estimates. No textures or models are taken from
elsewhere. At night the shops glow (Curtain, with rect lights under the canopy), the
columns have warm uplights and the "1111" sign is red neon.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/lincoln_1111_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py lincoln_1111
    Tools/landmarks/shots.sh lincoln-day -2338.2,-3102.6 0.03,1 2.6 12.5 -ShipLookUp=20

**Lincoln Road Mall**, Miami Beach (Morris Lapidus, 1960; National Register 2011),
`Tools/landmarks/lincoln_road_mall.py`, modelled in Blender (`Tools/landmarks/lincoln_road_mall_blender.py`).
The whole pedestrian mall, Alton Road to Washington Avenue: 911 m long, 30.5 m between the
building lines, turned 1.56 degrees from east. Sources: OpenStreetMap (the building faces on both
sides for the width, the mall's footways for the axis, 70 planting beds, 14 pools and fountains,
17 shelters and the seven cross streets, kept in `lincoln_road_mall_osm.py`; OpenStreetMap
contributors, ODbL), Wikipedia, The Cultural Landscape Foundation (Lapidus's 1960 plan, the 1997
Schwartz replanting, Raymond Jungles's 2010 water-garden block), and Google Maps satellite imagery
and Street View of 2021 and 2025. Eight blocks of flagstone paving in rose and grey with sidewalk
bands and zebra-striped centre walks, zebra crossings on asphalt over each cross street, curbed
planting beds carpeted with groundcover and planted with the game's own tropical-plant meshes (about
1,734 clumps, low at the edges and taller in the middle), pools with copings, Lapidus's white shelters
(the long curved one by Lenox), lamp posts and cafe terraces with umbrellas and the game's bistro
sets; the palms (coconut and date) are the game's own too, in rows down both sidewalks and in the
larger beds, with island trees in the five largest beds. The frontage buildings are the game's. Every block's paving
colours and stripe pattern, the plant mix, the cafes' places, the lamps, the shelters' heights and
the Jungles block's water (OSM maps only its planting) are estimates. No textures or models are taken
from elsewhere. At night the lamps glow warm, each cafe has an umbrella light and the pools glow
aqua: 105 lights in all.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/lincoln_road_mall_blender.py -- --render street_m aerial_m night_street_m
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py lincoln_road_mall
    Tools/landmarks/shots.sh mall-day -2330,-3085 -1,0 0.9 12.5 -ShipLookUp=4

**The Clevelander**, 1020 Ocean Drive, Miami Beach. The approved Blender model
stands on the east frontage of OpenStreetMap way 688392280; the game uses its
13.24 m frontage and 39.80 m depth with separate footprints for the main block
and rear wing. The patio, saucer bar, pool and modelled palms are part of the
landmark. Ocean Drive and the neighboring buildings come from the game. A
tapered entrance apron continues the existing sidewalk to the frontage.
A local map check identified one generic park box directly opposite the hotel
with no corresponding building; its clearance leaves the actual Welcome
Center footprint alone.

References include the hotel's official photo gallery, P. Hughes's Wikimedia
Commons photographs (2021, CC BY-SA 4.0; 2023, CC BY 4.0), and Urban Florida
Photographer's February 2026 photograph. No reference photograph is used as
a texture. The local CC0 Poly Haven scans are White Stucco (Amal Kumar),
Terrazzo Tiles (Amal Kumar), and Rough Concrete (Dimitrios Savva); the
remaining material maps and palm geometry are original. Crown height, window
details, pool and patio measurements are estimates. The in-game materials use
reflective tinted glazing with a room-light mask. At night the neon sign and
palm wraps glow, with local violet and rose facade washes and warm bar lighting.

    /Applications/Blender.app/Contents/MacOS/Blender -b Saved/Landmarks/clevelander/clevelander.blend --python-exit-code 1 -P Tools/landmarks/clevelander_export.py
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py clevelander

Import with `SHIPSIM_STEPS=landmarks SHIPSIM_LANDMARKS=SM_Clevelander`.
The Clevelander material bridge writes only its own Unreal assets.

**Panorama Tower**, 1101 Brickell Bay Drive / 1100 Brickell Bay Dr, Miami (2018,
Moshe Cosicher / FONS for Florida East Coast Realty), `Tools/landmarks/panorama.py`,
modelled in Blender (`Tools/landmarks/panorama_blender.py`, previews in
`panorama_pictures.py`). Sources: OpenStreetMap ways 918579004 (the 85-level tower,
265 m) and 13333747 (the 18-level podium), Wikipedia (roof 252 m, mast 265 m), and
Wikimedia Commons photos of the east, south and west faces. The tower plan is the OSM
outline (about 69 x 33 m, chamfered, with a large cut at the north-east corner); the
podium is a hotel arc along the bay with louvred garage walls behind it. The facade is
blue curtain wall at the ends and corners and cream balcony bays between taupe piers on
the wide faces, with a slim white double belt about 139 m up and a blind plant crown
with glass tabs. Pier and bay positions, balcony depth, belt height, podium height and
cladding, and the west face's layout are estimates from photos. No textures or models
are taken from elsewhere. At night the rooms light (Curtain), the crown edge and glass
tabs glow blue, and the base has warm lobby lights and green uplights.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/panorama_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py panorama
    Tools/landmarks/shots.sh panorama-day -7330.6,-113.6 0.970,0.245 20 9 -ShipLookUp=125

**New World Center**, 500 17th Street, Miami Beach (Frank Gehry, built 2008-2010,
opened January 2011, home of the New World Symphony), `Tools/landmarks/newworld.py`,
modelled in Blender (`Tools/landmarks/newworld_blender.py`, previews in
`newworld_pictures.py`). Sources: OpenStreetMap way 277037894 (concert hall, about
91 x 43.5 m, its front on the park to the east), Esri World Imagery at zoom 20 (looked
at and measured for the roof plan, entrance and wallcast wall, no texture taken),
Wikipedia and ArchDaily (the glass wall is 80 ft, the wallcast screen 7,000 sq ft), and
Wikimedia Commons photographs (the east-face panorama, the lobby, night views of the
glass wall and canopy, and the wallcast). The east face is a 24.4 m glass wall of 2 m
panes in steel mullions with slim blades standing proud every 4 m and heavy round steel
columns at the foot, the sign NEW WORLD CENTER on the glass about 16 m up, a wavy white
canopy and folded white box at the doors, then the 17.6 m blank white wallcast wall; the
roof carries white vessels, a tilted box, the atrium skylight and plant, with a roof
garden on the lower north block. The plaza, lawn, paths, palms and lamp posts of
SoundScape Park in front are included. Roof forms, the canopy and folded box sizes,
column spacing, the west and north walls and the lamps are estimates (no drawings are
public). No textures or models are taken from elsewhere. At night the glass wall's rooms
glow, the wallcast shows a blue-white projection that lights the lawn, and the canopy,
columns and lamp posts are lit.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/newworld_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py newworld
    Tools/landmarks/shots.sh nw-day -1577.3,-3210.4 0.93,-0.37 3.4 9 -ShipLookUp=11

**The Bass Museum of Art**, 2100 Collins Avenue / 2121 Park Avenue, Miami Beach (the
1930 Art Deco library by Russell Pancoast, Collins Park; Arata Isozaki's 2001 addition
to the north), `Tools/landmarks/bass.py`, modelled in Blender
(`Tools/landmarks/bass_blender.py`). Sources: OpenStreetMap way 483322279 (the plan, at
bearing 20.5 degrees, the front on the park to the east-south-east), Wikimedia Commons
photographs of the front, entrance and relief panels, and Street View panoramas on Park
Avenue (the north block's skewed west wall and its 14.2 m top). The front is cream
coursed keystone: two low wings, two pylons with steel windows in reveals and carved
bird finials, and the recessed entrance with two bays (banners), a deep door recess,
three relief panels, BASS / MVSEVM / OF ART on the pier, terracotta wall lanterns, a
six-riser stair and steel rails; behind it the stone stem, the white stucco gallery
band, arm and west wing, and the tall white north block with its blue-green clerestory.
The plaza, lawn, lamp posts, palms and Park Avenue's stone wall are included. The stone
is the new `Coursed` material (0.4 m courses, `Tools/textures/bass_maps.py`, made here,
no texture taken from elsewhere) with its weathering (salmon stains, streaks under every
ledge and sill, grime at the foot) baked into the vertex colour. Every height on the
front (pylons 9.4 m, the upper mass 9.9 m, the wings 5.6 m: about 0.5 m), the relief
detail, the banners (they change), the wings' window positions, everything behind the
front, the south-west wing's loggia, the roofs and the white blocks' windows are
estimates. At night the entrance, pylons and relief are washed warm, the lanterns glow,
and the lamp posts light the plaza.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/bass_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py bass
    Tools/landmarks/shots.sh bass-front -1233.05,-3841.49 0.9367,0.3502 2.0 9.5 -ShipLookUp=7

**Miami Beach City Hall**, 1700 Convention Center Drive (William Lane, 1977),
`Tools/landmarks/city_hall.py`, modelled in Blender (`Tools/landmarks/city_hall_blender.py`).
Sources: OpenStreetMap way 296949744 (the plan: a 48.2 m east front, the north-east
corner a quarter-ellipse drum) and Street View panoramas on Convention Center Drive
(Aug 2026), solved as cameras: two panoramas agree on the fascia top (15.1 m), the L4
slab (12.35 m), the L3 and L2 window bands (8.8 to 10.5 and 4.95 to 6.5 m) and the 7.55 m
pier pitch to about 0.3 m. Wikimedia Commons has no photograph of this building. White
painted concrete tiers stepping out over a recessed ground floor, bronze-framed ribbon
windows, the sailboat roundel on its raised wall over the glazed entrance lobby, the big
square column, the double-height portico with its balconies, the mural on the drum, the
circular skylight, the lawn berm with its ficus hedge, the herringbone-paver forecourt,
the round MIAMI BEACH / CITY HALL agave planter, palms and lamp posts. All materials are
the shared landmark ones (Stucco with the weathering baked in). Estimates: the plan's
position (the OSM edge may be the wall or the roof edge; the model sits between, up to
about 2 m off), the west and north faces and everything behind the front (copied from the
east pattern), the ground floor behind the berm, the portico's depth and balconies, the
roof, skylight and equipment, the berm, all planting, and the mural's drawing (a stand-in
figure). At night the offices glow, the lobby and portico are lit, the roundel wall,
column and mural are flooded, and hedge uplights wash the front.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/city_hall_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py city_hall
    Tools/landmarks/shots.sh ch-front-day -1761.4,-3333.4 1,0 2.6 8.5 -ShipLookUp=8

**Trinity Episcopal Cathedral**, 464 NE 16th Street at N Bayshore Drive, Miami (H. Hastings
Mundy, 1922-25; National Register 1980), `Tools/landmarks/trinity_cathedral.py`, modelled in
Blender (`Tools/landmarks/trinity_cathedral_blender.py`). Sources, looked at and measured
from, no textures taken: OpenStreetMap way 435577886 (plan, 28.3 m tower), nine Google Street
View frames from three panoramas (Oct and Aug 2026, Jul 2022) solved as cameras, Google's
2026 aerial, Wikimedia Commons and the National Register nomination 80000945. Positions agree
to about 0.4 m. Romanesque Revival in cream stucco: the gabled west front with its rose window
behind the great cross, blind arcades on colonnettes, the porch of three round arches with
Corinthian columns, carved panels and mosaics, a ten-bay nave with aisles, the faceted apse,
the bracketed bell tower, the eight-sided stair turret and copper-coloured standing-seam
roofs; the steps, paving, NE 16th Street's fence, signs, flagpole, fountain, palms and lawns.
All materials are the shared landmark ones. Estimates: every depth and projection, the ground
level (0.3 m) and scale (2%), the ridge, the south side and the hidden parts of the east end
(mirrored from the north), the mosaics' figures and the carvings (own compositions in the real
layout), the small print on the signs, all planting, and the night lighting (from one
photograph). The south-east wing OSM still draws is gone and is not modelled. At night twin
floodlights in the front beds wash the west front warm, the glass doors glow and a lantern
lights each side door; the tower and the sides stay dim.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/trinity_cathedral_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py trinity_cathedral
    Tools/landmarks/shots.sh trinity-day -6942,-3140.6 -0.99997,0.0079 1.9 16 -ShipLookUp=12

**Miami-Dade Cultural Center**, 101 West Flagler Street, Miami (Philip Johnson with John
Burgee, 1983-84), `Tools/landmarks/cultural_center.py`, modelled in Blender
(`Tools/landmarks/cultural_center_blender.py`), as it is in August 2026. Sources, looked at
and measured from, no textures taken: OpenStreetMap (ways 294683752, 311357449, 436041128,
463464161, 463464166, 648249520, 463464157), Google's 2026 aerial, eight Street View frames
solved as cameras, and public panoramas on the plaza. The whole block: the Main Library with
its arcades, balconies, frieze windows and tiled hip roof; HistoryMiami's north and south
buildings; the stepped, arcaded ramp on Flagler Street over its pool court; the ramp and
stairs on NW 1st Street; the grand stair, both skybridges, the loggia, pavilion, garden gates,
lampposts and cafe tables on the plaza; and the sidewalks with their royal palms and trees.
The roofs are modelled barrel tile. The plaza's buff and red quarry tile is a new material,
`Quarry` (`Tools/textures/cultural_maps.py` paints it, 28 six-inch tiles a repeat, the pattern
counted off photographs). The street trees are modelled trunks with the game's own Searsia
boughs (Poly Haven). Estimates: every depth and projection, the plaza's level (0.3 m), roof
slopes, the overall height (3%), NW 1st Street's ramp (0.5 m, from one frame), the pool court,
the garden court, the library's rear doors, the skybridges' far ends (each lands on a plain
pier, since the buildings they reach are not in the game), the sculpture, the small banners'
artwork, planting, and all the night lighting (no night photograph was used). At night the
lampposts and arcade lanterns glow, with a low wash on the library's street fronts.

    Tools/roads/.venv/bin/python -I Tools/textures/cultural_maps.py
    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/cultural_center_blender.py -- --render day night street plaza
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py cultural_center
    Tools/landmarks/shots.sh cultural-plaza -7991.8,-1398.3 0.9369,-0.3495 1.78 14 -ShipLookUp=9

**South Beach and Mid-Beach lifeguard towers**, 25 stands from South Pointe to about 57th Street,
`Tools/landmarks/lifeguard.py`, modelled in Blender (`Tools/landmarks/lifeguard_blender.py`),
one landmark each (`lifeguard_01` to `lifeguard_25`, `SM_Lifeguard01` to `25`; the module
writes its own 17 GLBs and landmarks.json entries, `build.py` is not used). Positions:
OpenStreetMap's `emergency=lifeguard` ways, each moved onto the real stand in ESRI imagery
(the OSM points are off by up to 37 m; the result is good to about 1.5 m), facing the sea
along the OSM footprint edge. Designs: the lighthouse at South Pointe, the lilac "100"
stand south of 1st Street, 5th Street's sailboat, 6th Street's green barrel roof,
8th Street's green, yellow and orange stripes, 10th Street's round pink, and 13th
Street's red and white stripes with stars are matched to Wikimedia Commons photographs
(looked at, not copied). The other ten (1st, 2nd, 4th, 12th, 14th, 15th, 16th, 17th, 21st
and 24th Street) are guesses from their roof colours seen from above on the common cabin
form; 4th and 17th Street's colours come from two photos of unknown location. Every
dimension is an estimate (about 4.3 x 6.5 m with the stair, deck 1.8 m up, cabin walls
2.25 m). Dark at night, as the real ones are. `ShipProps.cpp` skips its generic
380 m stand within 250 m of a `lifeguard*` landmark (`ShipLandmarks::NearNamed`), so
there are none but the real ones from South Pointe to 57th Street. The eight north of
24th Street (OSM 25.805 to 25.826 N) are placed the same way (ESRI imagery to about 2 m;
the Mid-Beach Park one is a choice between two objects on the sand). Photographed: 35th
Street (royal blue, lime), 41st Street (mint) and Mid-Beach Park (magenta, orange roof);
30th Street is round with a white roof in the air picture (the colours are the old
square stand's, a guess); the 45th, 48th, 53rd and 57th Street stands are guesses from
their roofs. Street numbers other than 35th and 41st are inferred from the order along
the beach.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/lifeguard_blender.py -- --render front_08 three_11 photo_09 row night_three_08
    Tools/roads/.venv/bin/python -I Tools/landmarks/lifeguard.py
    Tools/landmarks/shots.sh lg8 -1156.6,-1670.6 0.75,0.55 0.6 12.5 -ShipLookUp=4.5

**The Essex House**, 1001 Collins Avenue at 10th Street, Henry Hohauser's 1938 Streamline
Moderne hotel, `Tools/landmarks/essex_house.py`, modelled in Blender
(`Tools/landmarks/essex_house_blender.py`): the Collins front with its speed lines,
eyebrows and portholes, the three octagon windows, the rounded corners with their curved
casements, the porch on columns with its tables, the walled courtyard on 10th Street, the
corner's thin coconut palm, both ESSEX HOUSE signs in the hotel's own Deco lettering and
the double-faced ESSEX spire. Sources: OpenStreetMap way 435747736, Google Street View
(August 2026) and satellite imagery (measurements only, no textures), a dusk photograph on
Booking.com (the neon's colours) and the Miami Design Preservation League (architect,
date). Measured by fitting the cameras to the panoramas (about 1 px): the 27.2 m Collins
front, floors, windows, eyebrows, the 12.75 m parapet, the spire's top at about 21 m and
the porch columns. Estimates: how far the eyebrows and canopy stand out, window reveals,
the porch's inside and furniture, the courtyard wing's windows, everything on the north and
east sides and the roof, and all planting. The porch's neon script is abstract (the
restaurant's name and posters are left out). At night the signs and spire glow, soft washes
light the walls from the ledges, the porch and lobby are warm and half the rooms are lit.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/essex_house_blender.py -- --render day night street match_corner
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py essex_house
    Tools/landmarks/shots.sh essex-corner -1427,-1989 -0.84,0.546 1.9 16 -ShipLookUp=9

**The Ralston Building**, 40 NE 1st Avenue at NE 1st Street, downtown Miami: eight storeys
of 1917, for under a year the tallest in the city, `Tools/landmarks/ralston.py`, modelled
in Blender (`Tools/landmarks/ralston_blender.py`) as it is today: the cream and yellow
tower with its verdigris Corinthian capitals, frieze of swags, bracketed cove and row of
spires, two iron balconies, "WORLD PRECIOUS METALS" and the WPM globe signs; the
three-storey corner wing with its pent roof of barrel tile, blue roughcast panels and band
of long panels; the brown scalloped awning on rods, the arched entrance hood at number 40,
the jeweller's windows and the Tipsy Flamingo bar. Sources: OpenStreetMap way 454120011
(the 19.33 m front; its 44.1 m height tag is wrong), Google Street View (March and August
2026, measurements only, no textures), Wikimedia Commons "Architectural Detail Ralston
Building Downtown Miami 1917" (the ornament) and Wikipedia (history). Measured by fitting
four cameras to the panoramas together (about 3 px): windows, floors, pilasters, cornices,
awning and signs. Estimates: how far the awning (1.4 m), eaves (0.9 m), balconies and crown
stand out, the light court's depth, the west wall and fire escape, the roofs, the far end
of NE 1st Street's ground storey (trucks hide it), the lobbies, and the lighting: no night
photograph was found. `LIGHT` and `GAME_STUCCO` in `ralston.py` bring the game's lamps and
stucco to the Blender renders. The surfaces wear the landmarks' Poly Haven scans.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/ralston_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py ralston
    Tools/landmarks/shots.sh ralston-corner -7489,-1450 0.72,-0.69 1.45 21.3 -ShipLookUp=14

**The Ingraham Building**, 25 SE 2nd Avenue at SE 1st Street, downtown Miami: Schultze &
Weaver's twelve-storey Florentine palazzo of 1926-27, `Tools/landmarks/ingraham.py`,
modelled in Blender (`Tools/landmarks/ingraham_blender.py`) as it is today: every limestone
block with its joints, the arched entrance with its coffered lobby, green "IB" canopy, brass
doors and four spiked lanterns, the cartouche and medallions, the wrought-iron window
grilles, the two-storey arcade with its colonnettes, the painted bracketed eave under a
hipped barrel-tile roof, the green awnings, today's shopfronts and Fratelli Milano's tables
under SE 1st Street's trees. Sources: the National Register nomination (88002958: history,
materials, the surveyed 51.79 m front), OpenStreetMap way 467891279, Google Street View
(March and August 2026) and satellite imagery (measurements only, no textures) and Wikimedia
Commons, Category:Ingraham Building (details and colours). Measured by fitting cameras to
the panoramas: bays, storeys, openings, cornices and the eave, to about 6 cm on SE 2nd
Avenue and 10 cm on SE 1st Street. Estimates: every projection but the eave's, the east,
north and light-court walls, the roof's slope and pavilion, the lobby's size, the shops'
insides, the carvings' relief, the exact spots of trees and furniture, and the night
lighting (no night photograph was found). `LIGHT` and `in_game()` in `ingraham.py` bring the
game's lamps and colours to the photographs; `climb()` follows the game's sidewalk up to its
kerb. The street trees are modelled trunks with the game's own Searsia boughs, and the
surfaces wear the landmarks' Poly Haven scans.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/ingraham_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py ingraham
    Tools/landmarks/shots.sh ing-night -7304,-1279.4 -0.75,0.66 1.6 21.3 -ShipLookUp=9

**The Miami-Dade County Courthouse**, 73 West Flagler Street, downtown Miami (A. Ten Eyck
Brown with August Geiger, 1925-28; 110 m, Florida's tallest building for 34 years),
`Tools/landmarks/courthouse.py`, modelled in Blender (`Tools/landmarks/courthouse_blender.py`)
as it stands in 2026, just emptied of its courts: the granite base block by block, the fluted
Doric porticoes on Flagler and 1st Streets with their coffered ceilings, wall lanterns and
bronze doors, the engaged columns of the sides, the second base with its leafy capitals, the
shaft's steel casements, the eight-sided crown with four carved pediments, and the stepped lead
roof; round it the steps, the slate terrace and its cast-stone balustrade, the ramp, the Flagler
statue, the flags, the bronze lamps, hedges and palms. Sources: the National Register
nomination (88002983: materials, storeys, the base 168 ft square), OpenStreetMap way 294683600
(place and bearing), Google Street View (2026, all four sides) and satellite imagery
(measurements only, no textures), and Wikimedia Commons photographs. Measured by fitting
cameras to the panoramas and an aerial, to about 0.15 m up to the shaft's top; the crown's
heights are good to 0.5-1 m. Estimates: every depth and projection, the portico past its
columns, the carvings' relief, the roof's tiers, the exact spots of the furniture, which windows
are lit, and all the floodlighting (no dated night photograph was found). Compromises: the
garage doors stand at street level, as the game's ground cannot dip; the game's date palms
stand in for sabal palms; and the pavement runs 2 to 6 m further out than the real one, to the
game's kerbs (`KERBS` and `settle()`). It wears the landmarks' Poly Haven scans.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/courthouse_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py courthouse
    Tools/landmarks/shots.sh court-day -7800.3,-1403.7 0.42,0.907 8.2 15 -ShipLookUp=48

**Miami Tower**, 100 SE 2nd Street, downtown Miami (I. M. Pei & Partners, 1987, as CenTrust
Tower), `Tools/landmarks/miami_tower.py`, modelled in Blender
(`Tools/landmarks/miami_tower_blender.py`, about 648k triangles) as it stands in 2026: the three
curved tiers of white bands and glass, the straight street fronts and cut-corner entrance, the
glass crown with City National Bank's signs, the louvred garage, the sky terrace with its pool,
grove and standing stones, the royal palms and floodlight poles, and the Metromover's track
through the building. Sources: OpenStreetMap ways 300232867, 300232868 and 300232869 (the plan),
Google Earth and Street View (looked at and measured only), Wikipedia, the CTBUH, Color Kinetics
(the lighting) and Wikimedia Commons photographs ("CNBFL Miami Tower and Orlando Building.jpg",
"Miami Tower 2.jpg", "Miami Tower cropped.jpg", "Miami Tower Downtown Miami Built 1986.jpg",
"Bank of America Tower Miami red.jpg", "Centrust Tower - Downtown Miami (5043225102).jpg").
Estimates: the bands' projection, the depth of the ground floor's recesses, the louvres, the roof
plant, the sizes of the plants, the interiors and the night colours of the street fronts.
Compromises: the west kerb stands 0.9 m nearer the tower than the real one, because the game's
SE 1st Avenue does; its corner is squarer than the real one; and the Metromover's track ends at a
pier on either side. No textures or models are taken from elsewhere but the game's own date palms.
At night floodlights wash the curved front red, green, blue and amber, as in the 2021 photograph,
and the pool, sky lobby and entrance are lit.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/miami_tower_blender.py -- --render day curve night_curve street
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py miami_tower
    Tools/landmarks/shots.sh miami-tower-night -7437.8,-1137.5 0.45,0.89 12 21.3 -ShipLookUp=100

**The Freedom Tower** (the Miami News Tower), 600 Biscayne Boulevard, Miami: Schultze &
Weaver's 1925 Spanish Renaissance Revival tower after Seville's Giralda, restored and reopened
by Miami Dade College in 2025 (`Tools/landmarks/freedom_tower.py`, modelled by
`freedom_tower_blender.py`, about 950k triangles). Sources, no textures taken: the National
Historic Landmark nomination (NPS 79000665), OpenStreetMap way 290629021, camera solves over
Google Street View (2026) and Wikimedia Commons close views. Modelled: the scored base, the
carved portal and banners, the shaft, the scalloped walk, bell stage, lantern, copper dome and
galleon, the tiled rear wing, steps, planters and palms. Floodlit at night, with a warm
doorway and street lamps. Estimates: projections and reveals, the west side and rear roofs,
the carvings and the night lighting.

**The Alfred I. duPont Building**, 169 East Flagler Street, downtown Miami (Marsh &
Saxelbye, 1937-39; seventeen storeys for the Florida National Bank & Trust Company),
`Tools/landmarks/dupont.py`, modelled in Blender (`Tools/landmarks/dupont_blender.py`): the
black granite street storey slab by slab, its two recessed entrances with reeded jambs, brass
doors and agave grilles and a lobby behind them, the octagonal windows, the shops; the tall
banking floor with its cast grilles, incised name and carved belt; the green window strips,
pleated Deco parapets and stepped crown, stained by rain as in 2026. Sources: the National
Register nomination (88002984: architects, storeys, materials), OpenStreetMap way 467891295
(place, 52.9 by 43.55 m), Google Street View (2021-2026; measurements only, no textures) and
Wikimedia Commons photographs (Category:Alfred I. DuPont Building). Measured by fitting
cameras to the panoramas, to about 0.1 m below the belt and 0.3 m at the top. Estimates: every
depth and projection, the light court, the sides of the set-back storeys, the roof and its
machine room (up to OSM's 79.2 m; the crown measures 75.6), the lobby's size, the shops'
insides, the bank's window mural, the street's trees and furniture, and all the night
lighting (no night photograph was found): warm lamps in the lobby, under the entrances'
soffits, on the gilt names, in the shops, at the street posts and washing up the stone.
Compromises: the sidewalk shed that has hidden the street storey since 2026 is left out, so the
shops are those of 2021-2024; two shops go unnamed; Flagler Street's pavement runs to the
game's kerb, 6.95 m out. It wears the landmarks' Poly Haven scans.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/dupont_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py dupont
    Tools/landmarks/shots.sh dupont-day -7340,-1385 -0.50,0.866 6.5 15 -ShipLookUp=40

**The Adrienne Arsht Center for the Performing Arts**, 1300 Biscayne Boulevard, Miami (Cesar
Pelli, 2006), `Tools/landmarks/arsht.py`, modelled in Blender (`Tools/landmarks/arsht_blender.py`,
helpers in `arsht_kit.py`) as it stands in 2026: the Ziff Ballet Opera House and the Knight
Concert Hall in their stepped granite, each with a glass wall you see through into a lobby of
galleries, stairs and lamps; the marquees with their bulbs; the stair towers; the Carnival Tower
(the 1929 Sears tower); the Carnival Arts Bridge over the boulevard; the Thomson Plaza's zigzag
paving, benches, royal palms and shade trees; the corner LED screens. Sources: OpenStreetMap ways
314061996, 316752905 and 199543159 (plans), fourteen Google Earth views whose addresses state the
camera (`arsht_measure.py`: roof corners to about 0.2-0.6 m), Street View of 2026 and Wikimedia
Commons photographs (measurements only, no textures). Estimates: the lobbies, the Ziff's north
side, the backs of the parapets, the entrance drives' height and every lamp's strength. The
posters on the screens are our own. Compromise: the pavements run to the game's own kerbs
(`GAME_WEST`, `GAME_EAST`), as its Biscayne Boulevard is about 4 m narrower than the real one.
186 lights. The see-through glass is a mesh of its own, `SM_ArshtGlass` (`arsht_glass.py`, with the
screens), without Nanite, which does not draw translucent surfaces; its material is `M_LandmarkClearGlass`, and the lobbies
and screens wear `M_LandmarkLobbyGlass`. It wears the landmarks' Poly Haven scans, and its trees'
leaves are the game's own Searsia (Poly Haven).

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/arsht_blender.py -- day ziff knight night_ziff
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py arsht arsht_glass
    Tools/landmarks/shots.sh arsht-ziff -7248,-2800 0.31,0.95 3.3 21.3 -ShipLookUp=14

To import one new building without rewriting every landmark material, set
`SHIPSIM_LANDMARKS="SM_Arsht SM_ArshtGlass" SHIPSIM_LANDMARKS_KEEP=1` with the landmarks step.

**The Delano**, 1685 Collins Avenue at 17th Street, Miami Beach (Robert Swartburg, 1947; reopened
in 2026), `Tools/landmarks/delano.py`, modelled in Blender (`Tools/landmarks/delano_blender.py`):
the white pleated tower with its corner windows, the fin that climbs to a diamond crown with
ribbed wings and thin metal lettering, the portico with its white drapes and bowed canopy, the
gridded lobby doors, octagonal portholes and studs, and a forecourt of grey pavers, clipped
trees, palms, topiary, a lantern pier, a bell desk and a luggage cart. Sources: OpenStreetMap way
263592326 (place and outline), two Wikimedia Commons photographs ("Delano South Beach.jpg" and
"Miami Beach - Delano Hotel, under renovation.jpg"), Google Street View (July 2024 and August
2026) and satellite imagery (measurements only, no textures). Measured by fitting cameras to
them, to about 0.2 m across and 0.5 m in height. Estimates: every projection, the portico's
inside, the back, most of the south side, the roof's plant, the exact spots of the planting, and
all the night lighting (no night photograph of the front was found). The parasol, bell desk and
cart are street life, not copied from a photograph; the game's date palms stand in for sabal
palms; the pool garden behind is not modelled. The porch's ceiling wears the canvas material,
whose undersides glow by day, as the standard lighting has no bounced light. Its windows wear a
material of their own (`M_LandmarkPaneGlass`, kind `Pane`): curtains and shades hang behind the
glass, a furnished room goes on behind them and shifts as one walks by, and the sky lies over it;
the rooms are invented. The rest wears the landmarks' Poly Haven scans.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/delano_blender.py -- --render day night street match
    Tools/roads/.venv/bin/python -I Tools/landmarks/build.py delano
    Tools/landmarks/shots.sh delano-night -1200.5,-3253.45 -0.85,0.53 3.0 21.3 -ShipLookUp=31

**South Beach, the first ten of a hundred** (`Tools/landmarks/SOUTH_BEACH.md` has the list, the order
and the recipe). All ten are modelled in Blender with one toolkit, `Tools/landmarks/deco_kit.py`
(walls along a line with openings, ledges, windows with curtains, letters, awnings, umbrellas, café
furniture, palms and plants), each in two files: `<name>.py` (sources, sizes, cameras, lights) and
`<name>_blender.py` (the model). Sizes come from Street View panoramas solved together, with
OpenStreetMap's front width as the scale. Pictures were only looked at and measured; none is used as a
texture.

- **The Tides**, 1220 Ocean Drive (L. Murray Dixon, 1936), `tides.py`: ten beige storeys and a roof
  tower, the keystone portal with three pink panels and portholes, amber floods. The hotel is closed
  (August 2026); the café on its terrace is the one of May 2017. Invented: which rooms are lit, the
  pool deck. Left out: the footbridge over the alley.
- **Waldorf Towers**, 860 Ocean Drive at 9th Street (Albert Anis, 1937), `waldorf_towers.py`: the round
  corner with its glass lantern, orange ledges washed blue, red neon names on both streets, the
  striped awning and magenta porch, the big fig tree at the corner.
- **The Leslie**, 1244 Ocean Drive (Albert Anis, 1937), `leslie.py`: yellow and white, the fluted centre
  with its bay windows, a wide canopy, yellow awnings and rattan chairs. LESLIE is not lit itself:
  grey letters on a lit wall, as in a picture of November 2020. The café's lamps are a guess.
- **The Avalon**, 700 Ocean Drive at 7th Street (Albert Anis, 1941), `avalon.py`: white with sea-green
  edges, the yellow corner tower, AVALON in open letters on both streets, green strips on the ledges by
  night, the silver buttonwood wound with green lights.
- **The Cavalier**, 1320 Ocean Drive, `cavalier.py`: a white centre bay with painted panels in relief,
  gold seahorses on the doors, navy awnings. By night white floods, aqua corners and a gold café, as in
  the hotel's own picture; the light on the name is a guess.
- **The Starlite**, 750 Ocean Drive, `starlite.py`: turquoise bands, a tiled tower with three pink box
  windows, red neon letters on the ledge and a blue blade sign, a dress shop and a gelato counter. Night
  colours are matched by eye to visitors' pictures. The shopfronts have no glass.
- **The Boulevard**, 740 Ocean Drive, `boulevard.py`: white with a red-edged stepped bay and its ship
  relief, BOULEVARD HOTEL in red neon, red awnings and umbrellas, the café with its menu board. The front
  is 12.19 m, not the map's 13.30 m (Street View and the Starlite next door agree). Which rooms are lit
  is partly a guess.
- **Hotel Victor**, 1144 Ocean Drive, `victor.py`: L. Murray Dixon's white tower of 1937 with its grooved
  pylon, rounded eyebrows and porthole rings, the later south wing, the raised pool court with its shops, the
  Mercato Mare terrace and the Café Americano corner. Eight panoramas of August 2026 (2.9 px); the map draws
  the front 1.4 m too wide. Night: an orange strip along every ledge, pale blue letters, from photographs.
  Guesses: the alley side, the roofs, the middle of the pool deck and how strong the lights are.
- **Congress Hotel**, 1036 Ocean Drive, `congress.py`: white, with CONGRESS down both faces of a sharp fin,
  HOTEL on the bowed canopy, blue-edged eyebrows and two cast panels of scrolls beside the door of the Surf
  Style shop. Three panoramas of August 2026 (2.0 px); the front is taken as 40 ft, 12.19 m (map 12.06).
  Night, from photographs: no neon, two blue floods on the canopy, warm lamps. Guesses: both sides behind
  the first 7 m, the back, the roof, the shop's inside. The shop windows have no glass.
- **The Edison**, 960 Ocean Drive, on the corner of 10th Street, `edison.py`: Henry Hohauser's Mediterranean
  hotel of 1935, with its arcades, twisted column, pierced parapet, the red EDISON blade, the café under big
  umbrellas and the palm court. Seven panoramas of August 2026 (1.4 px); front 15.65 m (map 15.40). Night:
  the blade follows a photograph; the lilac floods are real lamps but their colour is a guess, as are the
  rooms, the court's far end and the roofs.
- **News Cafe**, 800 Ocean Drive, on the corner of 8th Street, `news_cafe.py`: a white three-storey block with
  pierced concrete screens along its balconies, green awnings and umbrellas hung with bulbs, the terrace in its
  low hedges, the palms and clipped beds at the corner. Seven panoramas of August 2026 (1.2 px); front 14.29 m.
  Night on the terrace follows photographs in the Miami Herald and on Tripadvisor. Guesses: the north side, the
  rooms, the roof's plant, the upper floors and 8th Street by night. The café's front and its big window on 8th
  Street have no glass.
- **National Hotel**, 1677 Collins Avenue, next to the Delano, `national.py` (Roy France, 1940): eleven storeys in
  two pale blocks with a grey middle set back between them, its maroon stripes, the domed cupola, two NATIONAL
  signs, the porch with its fretted columns, the drive with royal and pygmy date palms and the bronze figure;
  behind, the long pool with its cabanas and the pool wing, whose roof is painted with water lilies. Two panoramas
  of August 2026 (0.7 px) and a visitor's of 2017 (2.3 px); front 27.50 m, the pole's tip at 58.2 m. Night follows
  the hotel's own two pictures. Guesses: the sides, the back, the roofs, the wing and the pool court (from pictures
  taken from the air), and the rooms.
- **The Raleigh**, 1775 Collins Avenue, on the corner of 18th Street, `raleigh.py` (L. Murray Dixon, 1940): the
  rounded corner with its open terrace under the roof, the tall pylon with two fins, the stepped crown with the red
  "R", carved strips over the top windows, the pink keystone entrance with its striped curtains, the front garden
  and drive; behind, the black-edged pool, the round bath house and the palm court. It has been shut since 2017 and
  is a bare shell today; this is the working hotel of 2014 to 2017, measured on the shell. Four pictures solved
  together (2.0 px for the walls); front 27.35 m (the map's outline is 4 per cent larger), 39.1 m high. Guesses: the
  porch's depth, the terrace's height, the back and south sides' windows, the garden's layout, the crown's
  setbacks (from the satellite) and how the "R" glows at night.

Their leaves are the `Sprig` material (`M_LandmarkSprig`): cut-out cards of small twigs, drawn by
`Tools/textures/deco_sprigs.py` and tinted by vertex colour. The Tides, the Leslie, the
Cavalier and Hotel Victor stood as plain boxes in the `collins_12th` block; it leaves them out now, but only if it is built
after them, in a command of its own.

    Tools/landmarks/bl.sh tides --render day night street match
    Tools/roads/.venv/bin/python Tools/landmarks/build.py tides waldorf_towers leslie avalon cavalier starlite boulevard victor congress edison news_cafe national raleigh
    Tools/roads/.venv/bin/python Tools/landmarks/build.py collins_12th
    Tools/landmarks/shots.sh tides-night -1297.9,-2249.4 0.989,0.148 2.6 21.3 -ShipLookUp=18

### Street, beach and dock props

`Game/ShipProps` furnishes the land round the camera, a 500 m tile at a time
(worked out on other threads; within about 1.1 km, cleared past 1.5 km), from
the real roads and coast:

- Where OpenStreetMap has them (`Content/Data/street.bin`, from
  `Tools/props/street.py`): the street lights, moved to the kerbside of the
  nearest road with the arm out over it; the wooden power poles along the power
  lines, each crossarm square to its line, strung pole to pole with three wires
  from the crossarm ends and the top and a cable lower down, sagging between
  (the engine's cylinder, stretched); the bus shelters, open side to the road
  (where a stop isn't mapped with or without one, on the bigger roads with room
  on the sidewalk). Within 3 km of the coast that is about 2,500 lights, 8,150
  poles with 6,800 spans of wire, 3,700 signals and 3,700 stops.
- Along the roads: street lights where the map has none near (main roads both
  sides, staggered, the arm over the road; streets one side; motorways every
  60 m), fire hydrants at the kerb, electrical cabinets, manholes in the lanes and
  patches and cracks on the asphalt, weeds along the kerb and dry leaves. A landmark's lot
  gets none of the small things, only its lights, signals, signs and hydrants. Nothing
  goes on a slip road or in another road's surface. The sidewalks and verges
  stand up a 15 cm concrete kerb from the road (`kKerb` in `SimCore/Roads.h`),
  their outside edge and ends closed down to the ground.
- At the junctions: a traffic signal on each approach where the map has signals,
  ONE WAY at the end of a one-way street (along it, facing the cross street, the
  arrow the way the traffic goes, as US signs stand), now and then a NO U-TURN.
  Signals step back from the junction until they are off the other roads (a
  divided road is two).
- In town, on the sidewalks: bins, newspaper boxes, bike racks, bollards,
  planters, and by the shop fronts cafe tables and menu boards; dumpsters out the
  back; a neon OPEN sign or a vine on a few walls. Barriers across a street's end
  at the water; a wheel stop at the head of each space in the parking lots.
- On the town beaches: a lifeguard tower every 380 m with a flag, umbrellas and
  loungers, towels and coolers, boards and floats nearer the water, a canoe
  pulled up now and then, bins at the back, sand fence along the dune with gaps
  for paths, dune grass, driftwood and wrack at the tide line, tropical plants
  behind. (Quiet beaches out of town get a towel or two.)
- At the marinas: mooring posts along the water's edge either side of the dock, a
  swim ladder off the end of the dock and a life ring on it (`"deck"` in
  `marinas.json`, from `Tools/marinas/layout.py`), lobster traps stacked up, an
  old anchor and a bin.

`-ShipProps=0` leaves them out. Testing: `-ShipPropsSurvey=x0,z0,x1,z1` logs how
many of each there are over that area and where a few went; `-ShipNoHud`
takes pictures without the panels.

The 63 models are free on Fab under Creative Commons Attribution (CC BY 4.0),
listed with their role and real size in `Tools/props/assets.json` and credited
below; they stay out of git (`Content/Props/`). To set them up, download each
from its Fab page (the file each wants is in `assets.json`), then:

    python3 -I Tools/props/gather.py           # ~/Downloads -> $SHIPSIM_ASSETS/Fab/Props/<Category>/<slug>/source, with CREDIT.txt
    Tools/roads/.venv/bin/python -I Tools/props/prepare.py   # packs split into one .glb per thing, foot on the origin (Saved/Props/pieces)
    Tools/roads/.venv/bin/python -I Tools/props/street.py    # the mapped lights, poles, lines, signals and stops (needs Tools/roads/fetch.sh's maps)
    SHIPSIM_STEPS=props "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

The props step skips models already in `/Game/Props`: `SHIPSIM_PROPS="Slug
..."` brings those in again, `SHIPSIM_REIMPORT=1` all of them. It scales each to its
real size (`"fit"`; `"shape"` stretches one, such as the wheel stop, to its real
proportions), puts the plants' masked material on see-through (masked or blended)
slots (Unreal's glTF import leaves those plain grey; `"own_material"` on every
slot, the solid one on the opaque ones, for the surfboards, road signs and the
mast-arm signal, which it draws black or white), its solid one on an .obj's
(which it leaves untextured) and on an FBX whose picture didn't come with it
(`"picture"`, the signal on a palette), caps textures at 1024,
turns Nanite on for all of them and writes `Content/Data/props.json`. Over Miami
Beach they cost the GPU about 1 ms a frame, over the streets inland strung with
power lines 1-2 ms (`Tools/perf/bench.sh`, alternating runs with and without
`-ShipProps=0`).

Left out (`"skip"` in `assets.json`): the 66-prop street pack and the old cafe
furniture (each one merged mesh), a drain grate, conduit, an electricity meter,
a wooden post, a seaweed-covered block and a weathered asphalt slab (scans that
did not fit anywhere yet), the cherry neon sign (its FBX gives Unreal no mesh)
and a coil of rope (only a Blender file downloads). Not found free on Fab:
parking pay stations, speed bumps, road reflectors, crosswalk buttons, bike-share
docks, beach showers, dune walkovers, jet skis, kayak racks, volleyball nets,
cleats, shore-power pedestals, fish-cleaning tables, coconuts and palm fronds,
sargassum, sea grape and bougainvillea, oil stains and road paint. An old tyre
stands in for the fenders (hung along the sides of the piers), and the green
channel buoy is also recoloured red (`"recolour"`), a pair of each marking the
way into each marina.

`prepare.py` also takes an .obj: `"colour"` names its picture when it came
without its .mtl, `"recolour"` makes copies in another hue, `"upright"` stands
it up (y up from z up), and `"strip"` drops material keys from a .glb (dotted
for nested ones). For a pole it measures the top crossarm (`"arm"` in
`props.json`: the way it runs, its ends, its height), which the wires hang
from.

Credits (all CC BY 4.0, from fab.com): Traffic Light by Rozcraft; Traffic
lights by DemuriaGT; Urban Bus Stop Shelter by AshenCut; Bus Station Bench by
dimension Dazzle; Concrete Block Photogrammetry by Incg5764; Road Street Light
by Ngooi Wong; Street Lamp by Krayton Gaming; Street Lamp by dimension Dazzle;
Urban Street Light by Full Barrel Productions; Vintage Industrial Electrical
Cabinet - Distressed Mint Green by Tejay21; Electric Box 2 LOWPOLY by
sixonetwo; Electric Box Scan 3 LOWPOLY by sixonetwo; Manhole Cover by
PuerNoctis; Manhole Cover - RealityScan by ChewyPixels; Fire Hydrant by
Haytham918; LA Hydrant Scan 1 MEDPOLY by sixonetwo; Fire Hydrant by
lightyeager3d; Wood Utility Poles by Eleanie; CC0 - Bicycle Stand 4 by plaggy;
Newspaper Box With Mat by Andrei Ghenoiu; Bollard scan No. 1 by 3Dystopia;
Bollard scan No. 3 by 3Dystopia; Traffic Barriers and Bollards Pack by Zarrar
Abbas; Dumpster by Helindu.Art; Welcome Sign Restaurant by Volume Art Studios;
Bistrot table and chair by Romain Ferre; Modern Rough Stone Planter - Free
Minimalist Concrete Garden Pot Low Poly by Robs Worthwhile; Australian &
American Road Signs Asset Pack by Joshua Grech; CC0 - Neon Sign Open by plaggy;
Neon Lamp - Open Sign by Mint Chips 3D; rustic beach fence by Punttulanbro;
Outdoor Trash Can by Full Barrel Productions; 32 Gallon Trash Can by Full
Barrel Productions; Trashbin by papaya795; Free Galvanized Steel Garbage Trash
Bin by 3DLAKOUR; Fullman Cooler by Full Barrel Productions; Towel laying flat
on the ground by marc sawyer; Bath Towel on Ground by marc sawyer; Towels I by
SKRUNDA; Towels pile by Axonite; Game Ready | Free Surfboards by Saritasa;
Canoe by nheitzman; Beach chair by Yacob; Game Ready | Free Inflatable Rings by
Saritasa; 5 Different Flag Assets by Incg5764; Greenland Dock Mooring Post by
artfletch; CC0 - Anchor by plaggy; Swimming Pool Floaty - Tubes by Unreal
Designer; Inflatable Buoy by Apprentice Raccoon; CC0 - Pool Ladder 3 by plaggy;
Box Cage by Dom Baker; West India Quay Green Buoy by artfletch; Used tire /
tyre by Susan King; Driftwood 流木 by DIGITALCA; Dry Leaves Ground Scan by
commonspence; Tropical Plants Pack M02P by MozzarellaARC; Vines & Climbing
Plants — 25 Game-Ready 3D Props (FBX + GLB) by Qavex Studio; Snail Vine - Free
Download by Unreality3D; Grass Vegitation Mix by UJJWAL CHAUHAN; Game ready
grass by Charlie catling; Cracked Pavement Decal by Kirler3; Decal - Ground
Cracks - Game Ready by Polytricity; Patch in asfalt road - free by
matousekfoto. The lifeguard tower is your own model (Buildings/Miami
Beach/lifeguard-tower); the beach umbrella and deck chair are the marinas'
(above).

### Shore rock, breakwaters and the sea bed

The rock of the shore and of the shallows down to 20 ft (6.1 m), laid a tile at a
time round the camera (`Game/ShipRocks`; `-ShipRocks=0` none), placed from public
surveys rather than by eye. Google Earth and Google Maps can't be used as a source
(Google's terms don't allow taking data from them), so the placement comes from:

- **The kind of shore:** NOAA's Environmental Sensitivity Index for South Florida
  (2013), which surveyed every shoreline from Boca Raton through the Keys: riprap
  (6B, 8C), seawalls (1B, 8B; with a riprap toe where both), limestone rock and
  scarps (2A, 8A), shell and coral rubble beaches (5), sand, mangroves and flats.
  The game's coastline is simplified (its edges a median 1.4 km long, often a few
  hundred metres off the real shore), so each 10 m of it takes the kind of the real
  shore nearest it within 250 m (smoothed over 50 m). Round Government Cut the
  coastline is OpenStreetMap's own (`Tools/coast/government_cut.py`, which
  `Tools/export/world.mjs` splices in): South Pointe and the South Beach ocean shore
  up to Mid-Beach (200 to 370 m east of the browser's), Fisher Island, Dodge Island
  (PortMiami), the Coast Guard base's island and Terminal Island; the coastline's
  spurs out along the two jetties are cut off, so the jetties are the rubble mounds
  below and not sand. In the Bahamas, and in Florida
  north of the survey, OpenStreetMap's beaches, mangroves, bare rock and cliffs; any
  other Bahamas shore with open water 250 m off is taken for the islands' usual
  ironshore (a guess; the sheltered ones are left alone). Over the game's coast that
  comes to about 22 km of riprap, 69 km of seawall (2 km with a riprap toe), 8 km of
  limestone and rubble, 278 km of mangroves and 120 km of sand in Florida, and
  1,700 km of ironshore guessed round the Bahamas. Where the game draws that guessed
  shore as a sand beach (1,275 km of it) no rock is laid: only on the 392 km it draws
  as a rocky bank.
- **Breakwaters, jetties and groynes:** OpenStreetMap's (613 near the game's coast),
  where they really stand: a rubble mound, its crest 1.4 m above the water (a groyne's
  0.6 m) and 4 m across (2 m), its sides at 1 in 1.5 down to the sea bed, armoured in
  1.9 m stones (1.3 m). Where OpenStreetMap says concrete, broken slabs with a few
  tetrapods and dolosse among them; where it says concrete armour units, mostly those.
  (None of the area's are tagged as armour units: the ones in Florida that are stand
  in Tampa Bay.)
- **The sea bed:** the Unified Florida Reef Tract Map (FWC and FWRI) for Florida's
  hard bottom: flat limestone pavement as low ledges with a few boulders, patch and
  aggregate reef as heaped boulders, ridges, reef rubble, and scattered coral and
  rock; in the Bahamas OpenStreetMap's reefs. The 11,266 patches with any part
  shallower than 9 m on the game's depth grid are kept; rocks go only where the bed
  is 0.4 to 6.1 m down, and none stands out of the water.

Seawalls follow the survey too: an edge of the game's coast is walled where most of
it is surveyed as seawall, and not where it is surveyed as riprap, rock, mangroves
or sand (`Game/ShipWorld`; elsewhere the old rule, near roads). Along riprap,
quarried stone (some of the city's broken concrete in it) is tipped from the top
of the bank to 4 m beyond the water's edge; in front of a seawall it heaps against
the wall's foot. On a limestone shore the rock comes in outcrops, not scattered
evenly: some 24 m stretches have one (on a beach about half of them, 8 to 20 m long,
at the water's edge; on a rocky bank most, longer), low, jagged ledges where the sea
wets them and broken boulders above and below, in the pale grey and cream of the
Keys' and Bahamas' limestone. The rocks in the water are drawn through it
as the hulls are (`Game/ShipUnderwater`, within 700 m), those all under it grown over
olive-brown with algae and coral (bare, the pale scans read as sand), so a patch reef
shows as dark heads on white sand where the water is clear, as round the Bahamas.
The game's water over Florida's inshore reefs is marked murky (the depth grid's murk:
93% of the shallow patches), which hides them; they show only close to the surface
there. `-ShipRocksLog` lists each tile as it is laid.

They cost the GPU about 3 ms a frame at Government Cut, the busiest spot (two
jetties and riprap all round), and a quarter of a millisecond over a reef
(`Tools/perf/bench.sh`, alternating runs with and without `-ShipRocks=0`). Shadows
are cast only within 220 m and only by rocks standing 0.4 m or more out of the water.
The rocks all under it are drawn only in the picture of what's under the water, and
every material the props and rocks steps bring in is marked for Nanite (unmarked,
the game drew every copy at full detail: 60 ms more). `-ShipRocksUnder=0` leaves
the rocks out of that picture.

The models are 14 free Fab scans (Creative Commons Attribution) and two of the
project's own: the tetrapod and the dolos (Fab has none free), made by
`Tools/rocks/armour.py` with a tileable concrete picture of its own. The rocks step
puts every model on one material of the project's (`M_RockScan`: the scan's colour,
normal and roughness maps, and a tint the game sets for limestone and algae; the
scans' own glTF materials drew plain grey in the game). Limestone
stands in for coral rock (the Keys' Key Largo limestone is fossil reef); Fab's free
corals are stylised. They stay out of git (`Content/Rocks/`), and so do the surveys
(`Tools/rocks/src/`). To set them up, download each from its Fab page (the file
each wants is in `Tools/rocks/assets.json`) and NOAA's
[South Florida ESI shapefiles](https://response.restoration.noaa.gov/sites/default/files/esimaps/gisdata/SouthFlorida_2013_Shapefiles.zip)
into `Tools/rocks/src/` (unzipped, the `esil` lines into `src/esi/`), then:

    python3 -I Tools/props/gather.py --table=Tools/rocks/assets.json      # ~/Downloads -> $SHIPSIM_ASSETS/Fab/Rocks/<Category>/<slug>/source
    Tools/roads/.venv/bin/python -I Tools/rocks/armour.py                 # the tetrapod and dolos (Tools/rocks/models)
    Tools/roads/.venv/bin/python -I Tools/props/prepare.py --table=Tools/rocks/assets.json
    Tools/roads/.venv/bin/python -I Tools/rocks/fetch.py                  # the reef tract map's hard bottom (Tools/rocks/src/fwc)
    Tools/roads/.venv/bin/python -I Tools/rocks/build.py                  # -> Content/Data/rocks.bin (needs Tools/roads/fetch.sh's maps)
    SHIPSIM_STEPS=rocks "<UE_5.8>/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py"

The rocks step works as the props step (`SHIPSIM_ROCKS="Slug ..."` brings some in
again) and writes `Content/Data/rocks.json`; `SHIPSIM_STEPS=rockmats` only puts the
models on `M_RockScan` again. `rocks.bin` names stretches of the game's coast by
their edges, so run `Tools/rocks/build.py` again whenever `Tools/export/world.mjs`
changes the coastline: until then the game leaves out the shore rock of any island
whose coast has changed (and says so in the log), rather than lay it on the wrong
edges. Left out: the quarry debris scan (a
whole quarry floor, not pieces); the rock wall scan is brought in but not laid yet
(a standing face, for scarps: lying down it reads as a streak). Sources: NOAA Office of Response and Restoration,
Environmental Sensitivity Index, South Florida 2013 (public domain); Florida Fish and
Wildlife Conservation Commission, Unified Florida Reef Tract Map (public);
(c) OpenStreetMap contributors (ODbL). Model credits (CC BY 4.0, from fab.com):
Beach Stone Rocks Scan and Rocks Set Stone Collection Scan and Rock Pile Scan Dry 1
by PersScans; A Small Boulder by Nash33; Rock Wall Scan and Quarry Concrete Debris
Scan by commonspence; Beach Rock formation 02 by lascoyt; Skinny Beach Rock
Photoscan by sixonetwo; Stone - photogrammetry by Zygomir; rock Photogrammetry by
tosbin; Concrete block by matousekfoto; Concrete Block Photogrammetry by Incg5764;
Concrete scan No. 3 and No. 4 by 3Dystopia; Concrete rubble with steel bars 01 by
archiwum-xyz.

### Sound

All of it is synthesised as it plays, with no recordings (`SimCore/SoundSim`, the
browser's `audio/sound.js`, `audio/radio.js` and horn; `Game/ShipSound` plays
it).

- **Your boat**: engines that follow each shaft's revs (a slow ship's main engine
  thumps under the generators' hum), water along the hull, the apparent wind,
  slams in a seaway, a crunch on contact and a scrape over the bottom. From the
  helm view the outside is muffled; from outside it fades with distance.
- **Horns**: yours at its own pitch (Space, or 6-9 for the signals), and the
  whistle of any ship within two miles, including fog signals.
- **VHF**: other stations come on from time to time, as static and a babble with
  the words on screen. A ship signalling you also calls on 13. WX1 shows the
  weather report.
- One difference from the browser: the volume key turns the horns down too.
- To listen without playing: `Tools/parity/sound.sh <folder>` writes five .wav
  files. Testing flags: `-ShipSoundDump=<file.wav>` records the game,
  `-ShipVhf=<n>` starts on a channel (0 is 16, 9 is WX1).
- No rain sound: the browser has none either.

### Bridge console

Along the bottom in the helm view (`SimCore/Bridge`, the browser's
`ui/bridge.js`, painted by `SimCore/Draw2D`; `Game/ShipConsole` lays it out and
takes the mouse). Press B for it in the chase or top view, or to hide it.

- **Panels**: engine telegraph or throttle lever with RPM and fuel; rudder, drive
  or azimuth indicator with the wheel, helm orders, bow thruster and autopilot;
  gyro compass and rate of turn; radar (head up) or chart (north up) with the
  target that matters and its closest approach; speed, position, depth trace and
  wind; lights, anchor, horn signals, VHF and alarms.
- **Mouse**: everything on it can be clicked; drag the wheel and the lever.
- **Radar**: land, buoys, ships with six-minute course lines, sea clutter in a
  bigger sea, and squalls as speckle.
- While it is up the small chart and the key list are hidden, as in the browser.
- The scope and the dials are repainted in turn, about 30 times a second each,
  for under 1 ms a frame; 60 frames a second held.
- In fog, the traffic panel and the console now say that nobody stands on for a
  ship out of sight (Rule 19).
- Testing flags: `-ShipChart`, `-ShipRange=0..6`, `-ShipClick=<names>` (presses
  those buttons), `-ShipDrag=Lever|Wheel`. After changing the browser's console,
  redo the reference pictures with `Tools/export/bridge.mjs`.

### Wheelhouse instruments

Every boat's helm, as the browser's `src/cockpit` builds it (`Game/ShipCockpit`).
The consoles and housings come over as one model (`SM_cockpit_<boat>`) and the
moving parts as their own (`SM_cockpit_<boat>_p<n>`): the wheel turns with the
helm, telegraph and throttle levers follow their orders, the bow thruster lever
and the tug's azimuth heads swing and tilt. The helm view sits at the eye and
looks down at the angle each layout was built for.

- **Screens**: radar, ECDIS, conning page, echo sounder, engine pages, rudder,
  rate of turn, RPM, speed, gyro, wind and clock repeaters, autopilot, VHF,
  alarm tiles, the telegraph plate, the tug's azimuth indicators, the go-fast's
  white gauges and switch panel, and the overhead LED repeaters. The faces are
  drawn by `SimCore/CockpitFaces` (the browser's `cockpit/draw.js`, line for line)
  and lettered with Unreal's Roboto and DroidSansMono on a render target per
  screen. The radar and chart screens show the console's own radar and chart.
- Each screen repaints at its own rate (the radar 12 times a second, the chart 3),
  ten at most a frame and slower outside the helm view. Painting costs 3-4.5 ms
  on the frames that paint and 60 frames a second held on every boat. Only the
  boat you drive keeps her screens lit.
- By night the displays dim and switch to their night colours, as in the browser;
  `M_Screen` is unlit and follows the exposure so they do not flare.
- The console stays up over the lower screens in the helm view, as in the
  browser: press B to see the whole helm.
- To bring a changed layout over: run `node Tools/export/receive.mjs`; in a page
  of the browser game's dev server run
  `await import('http://127.0.0.1:4399/cockpit-page.js?'+Date.now())`; then run
  `Tools/unreal/setup.py` with `SHIPSIM_STEPS=cockpits`. `Tools/parity/cockpit.sh
  <folder>` draws every face on its own, timed, as pictures.

### The pause menu

**Esc** pauses the game, its sound too, and opens the browser's pause menu
(`Game/ShipMenu`) on the page you last had: **Map**, **Missions** (each job's
boat, where, a blurb, your best and its stars, or what unlocks it; Briefing
starts it, and Abandon leaves the one you are on), **Career** (below),
**Weather** (now and the forecast; changing or fixed, the clock, the start
time, the four weather stories; Start this weather), **Graphics** (above) and
**Controls** (keys and the gamepad). Esc again, or Resume, goes back to the
water. Testing flag: `-ShipMenuPages` pictures every page and saves and
reloads slot 1.

### Tutorial, career and saves

- **The tutorial** (`SimCore/TutorialMission`), "First time at the helm": the
  go-fast off Miami Beach in a light breeze, one thing at a time: open the
  throttle, steer for the sea buoy, change the view, open her up to 20 kt, run
  in between the channel buoys (red right returning), slow down before the
  jetties, stop. Each step names the key and the gamepad control. It is the
  first job P offers. `Tools/parity/tutorial.sh` checks it against the
  browser's runs.
- **Career** (`Game/ShipCareer`): you start with the go-fast and earn the fleet:
  the tutorial earns the tug, the tow earns the superyacht, the docking earns
  the tanker, and 5 stars in all earn the container ship. Locked boats say what
  unlocks them. Free play (Career page) unlocks every boat without touching your
  progress. Reset career takes two clicks.
- **Saves** (`Game/ShipSaves`): three slots on the Career page. A save keeps
  every boat where she is and how she is moving, her engines, fuel, anchor,
  autopilot, lights and radio, the boat you drive, the view and the waypoint
  (not during a job; the weather isn't kept). Written as JSON to
  `Saved/SaveGames/ShipSim-1..3.json`.
- Picture runs (`-ShipShots=`) neither read nor write your progress, settings
  or saves (they use `ShipSimTest-N.json`) and sail in free play;
  `-ShipCareer` gives them a fresh career. `-ShipJob=tut|tutbrief` starts the
  tutorial.

### The map

**M** (or the pad's View button, or the Map tab of the pause menu) opens the
browser's pause-menu map over the whole chart, Miami to the Exumas, and the
game stands still until M or Esc again (or Resume).

- Drag to pan; the wheel or + / - zoom (about the pointer). The tools along the
  top: zoom, centre on your boat, the whole map, clear the waypoint.
- **Click to set a waypoint** (click it again to clear it). The NAV autopilot
  steers for it, allowing for the current and wind, and says when it is reached:
  T steps off, heading, NAV; the console's NAV button takes it too. It shows as a
  pink diamond and dashed line on the map, on the small chart (on its rim when
  off it) and on the console and wheelhouse charts, and as range, bearing and
  ETA on the HUD and the console's nav rows.
- **Drag a boat to move it**, and the white handle on your bow to turn her: she
  is put down stopped, in the nearest clear water. Not during a job.
- Position, range and bearing from your boat under the pointer, a graticule
  every half degree, the places' names and a scale bar.
- `SimCore/ChartMap` draws it (the same code draws the console's chart);
  `Game/ShipMap` lays out the page and takes the mouse. It is painted on the
  CPU only when it changes: about 9 ms at 1600 x 1000.
- Testing flags: `-ShipMap` (opens it at 8 s for `map.png`),
  `-ShipMapClick=U,V`, `-ShipMapMove=U,V` (0..1 across the map) and
  `-ShipWaypoint=X,Z` (metres), with `-ShipShots=`.

### Docking

**Alongside at Miami Beach Marina**, the browser's docking job: press **P**. You
are put in the superyacht 530 m off the marina's T-head with 12 knots blowing off
the berth; lay her starboard side to between the white marks, press L with her on
the fenders and stopped, and hold her while the crew heave the four lines tight.
Q / E is the bow thruster.

- **The pier** is solid, on piles, with fenders that give and then push back,
  bollards, berth marks and a dredged basin off its face (`SimCore/Pier`,
  `Fenders`; `Game/ShipPier` draws it). It exists only while the job does.
- **Mooring lines** stretch, are hauled by the crew's capstans, turn from white
  to amber to red as the load climbs, and part (`SimCore/Lines`).
- **Judged** on berthing speed, hard contact, time (par 5:00, limit 20 min),
  lying on the marks, and the fenders and lines. Over 0.75 m/s onto the fenders,
  or a knock over 1 m/s on anything solid, fails it. Your best mark is
  remembered.
- During the job the boat, the weather (a moderate sea) and R are locked; P twice
  leaves it, and the weather you had comes back. The berth is marked on both
  charts.
- Testing flags: `-ShipJob=brief|run|dock|ram|walk` and
  `-ShipKeys="P@2,Enter@4"` (key names and seconds), with `-ShipShots=`.

### Towing

**Dead ship off Bal Harbour**, the browser's towing job: press **P**, then an
arrow key on the briefing. The container ship (220 m, 66,000 t) has lost her
engine two miles off Bal Harbour and is drifting toward the shoals in 22 knots
from the east; you have the harbour tug, 70 t of bollard pull.

- Come up under her bow, stern to her, match her drift, and press **L** with
  your hook within 40 m of her bow: the towline is passed and paid out to 110 m.
- Tow her to the anchorage (the yellow ring on the charts, with yellow buoys
  round it). Inside it at under 2 kt she lets go her anchor; ease off while it
  brings her up, then **L** again to slip the tow.
- **The towline** is nylon: it stretches, snatches and parts past its breaking
  load (about 200 t). You have one spare. Let it get round abeam while you go
  ahead and it girts the tug: heeled hard over, and past 60 degrees rolled.
- **Fails** on grounding her (inside the 12 m line), a holed tug (over 1.5 m/s
  of contact), a girted tug, a parted line with no spare, or the time limit
  (40 min). Judged on time (par 18 min), the towline's peak load, contact, the
  tug's heel, how near the centre she anchors and the water kept under her keel.
- She shows not-under-command lights and your tug the towing lights; the
  traffic gives way accordingly. The HUD's traffic panel leaves her out while
  the job runs, since she is the work in hand.
- `SimCore/TowMission`; `Tools/parity/tow.sh` checks it against the browser's
  runs. Testing flags: `-ShipJob=towbrief|tow|towline|towdone`.

## Not ported yet

Nothing: everything in the browser game is ported. As in the browser, traffic
ships have foam trails but no bow-wave strips, and only your five boats show
through the water.
