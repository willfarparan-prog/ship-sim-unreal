---
name: miami-landmark
description: Model any building or 3D object for ShipSim in Blender at AAA, highly realistic quality, check it there, then bring it into the game. Use whenever the user asks to add, model, render, replicate or refine a building, landmark, prop or any other 3D asset for the game (e.g. "do the Breakwater next", "make the Carlyle", "build me a fuel dock", "fix the fin on the Colony").
---

# Building for ShipSim: Blender first, AAA quality

**Every new building or 3D model is made in Blender on this Mac first, and goes into the game
only after the user has seen the Blender renders and said OK.** This covers landmarks,
props and anything else in 3D. `webster.py` + `webster_blender.py` are the pattern for the
pipeline; The Colony (`colony.py`) still holds the lighting values and layout. Older
landmarks built with the Python kit: render a change in Blender before importing it, and
rebuild one in Blender only if asked. One thing at a time, finished and checked.

## The quality bar

AAA game, extremely highly realistic. A shape with flat colour is not finished.

- **Geometry:** real depth and bevelled edges. Window frames, glazing bars, sills, reveals,
  mouldings, carvings, rails, doors and hardware are modelled, not painted on.
- **Colour:** sampled from current photos, with the real variation across a surface. No
  single flat fill on any large area.
- **Texture:** PBR maps (colour, normal, roughness, and metal or ambient occlusion where they
  matter), UV-unwrapped at real-world scale, for stucco, stone, wood, metal, tile, glass,
  fabric and paving.
- **Wear:** dirt under sills, rain streaks, grime at the base, uneven paint. Subtle.
- **Surroundings:** planting, paving, furniture, lamps and street life where the real place
  has them.
- **Judge it in the game too.** Cycles flatters: Standard and Sharp shadows have no Lumen
  bounced light on the development Air. The final game targets Realistic with Lumen on a
  gaming PC. Make the lighting work in both; if a game shot falls short of the render,
  improve it or say plainly what the selected renderer can't do.

## What the user expects

- **Exact dimensions.** Measure everything off photos and drawings, scaled to the real
  frontage and height. Don't guess proportions, and say which numbers are estimates (depths
  and projections can't be measured in a straight-on photo).
- **Today's look,** from the user's own photos when they send them. Those win over old
  drawings (the Colony's HABS 1980 colours were wrong for today).
- **Night is the showpiece.** Neon as real as in their photos, walls washed by LED strips,
  warm windows, and street life (café umbrellas, tables, coloured party lights).
- **Signs read from the street,** not just head-on. Letters on a fin's sides stand proud
  (0.18 m), full size, and clear of eyebrows (see the pitfalls).
- **After each round,** list the full paths of the day, night and along-the-street renders so the user can open them.

## Sources for models and textures

Fab.com (Quixel Megascans included), Poly Haven, and anything else that fits and whose
licence allows it.

- **Fab:** the user is signed in to Fab in their own Google Chrome. Search fab.com, compare
  the options and give the user the links to open, add and download there themselves.
- **Ask before each download or "add to library":** the name, the source, the size, the
  licence and the price, several in one question if you can. Never buy without a yes to that
  item and price. Leave sign-in and passwords to the user.
- **Licences:** check each listing. Some content is limited to Unreal only, so it goes
  straight into the game, not through Blender. Keep raw downloads out of git (`Saved/`),
  and check before committing anything made from them: the repo is on GitHub.
- **Fit them in:** rescale, retexture and light downloaded assets to match, and credit them
  in the README. The building itself is modelled from its own photos, not a stand-in.

Standing rules:
- Ask before any download, naming the files, the source and the size.
- Never bypass CAPTCHAs or Cloudflare.
- Stop only processes you started.

## Steps

Run shell commands from the project root. For Python tools outside Blender and Unreal,
use `Tools/roads/.venv/bin/python -I`: it has NumPy, Pillow, mapbox_earcut and osmium.
The default `python3` lacks the last three. Blender and Unreal use their own Python
environments; do not run their scripts with the roads environment.

1. **Sources.**
   - OSM: the building's way (footprint corners, `height`, levels). Find it on
     openstreetmap.org, or read the local extract `Tools/roads/osm/florida-latest.osm.pbf`.
   - Photos: the user's, plus Wikimedia Commons straight-on views.
   - HABS/HAER drawings (loc.gov, public domain) for the sides and back. loc.gov sits behind
     Cloudflare: if it blocks, use the Commons copies.
2. **Place.** Turn the front's south and north corners (lat, lon) into game metres with
   `project(lat, lon)` in `Tools/roads/extract.py` (x east, z south). Put them in `SITE`
   (`front_south`, `front_north`); add `back_hint` if the street isn't on the east.
   `W` = the distance between them; `D` = the depth.
3. **Measure the front.**
   - Scale a straight-on photo in x by the frontage and in z by the height (each axis on its
     own, since photos are rarely square-on).
   - Write the bays, floor levels, eyebrow heights, sign sizes and fin width as named
     constants with a comment on where each comes from.
   - Note the facade's symmetry and use it.
4. **Model in Blender.** `Tools/landmarks/<name>_blender.py` builds it (see "Modelling in
   Blender" below); `Tools/landmarks/<name>.py` holds the sources (docstring), dimensions,
   `SITE`, `lights()`, `NEON_BRIGHTNESS` and a `build()` that loads what Blender wrote.
   Add the name to `LANDMARKS` in `build.py`.
5. **Show it and wait.** Render day, night, along the street and a match against the photo
   (`-- --render day night street match`), compare with the photos, and fix what's off. Send
   the renders and the `.blend` path, then wait for the user's OK before importing.
6. **Package the approved model.** Replace `<name>` with the module name:
   `Tools/roads/.venv/bin/python -I Tools/landmarks/build.py <name>`.
   This reads the Blender geometry and writes `Tools/landmarks/models/SM_<Name>.glb`
   and `Content/Data/landmarks.json` (placement, lots, lights and props). Run it again
   after changing geometry or placement; the Unreal import does not run it for you.
7. **Import** (about 2 min; check for `LogPython: Error` and the `SHIPSIM landmark` line):
   ```
   UE="$HOME/Desktop/Will Personal/Wills Game EXP/UE_5.8"
   SHIPSIM_STEPS=landmarks "$UE/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py" -unattended -nosplash -stdout -FullStdOutLogOutput > Saved/Landmarks/import.log 2>&1
   ```
   By default this imports every landmark mesh and rebuilds the shared materials.
   `SHIPSIM_LANDMARKS="SM_Webster"` limits mesh imports to those asset names, but shared
   materials are still rebuilt. Check for other sessions before running it.
   C++ changes also need a build (material-only changes are rebuilt by the import):
   `"$UE/Engine/Build/BatchFiles/Mac/Build.sh" ShipSimEditor Mac Development -project="$PWD/ShipSim.uproject"`
8. **Shoot in game** (about 1 min each):
   `Tools/landmarks/shots.sh <label> <look x,z> <from dx,dz> <zoom> <hour> -ShipLookUp=<m>`.
   Read `Saved/Landmarks/shots/<label>/film-0.png`.
   - Use a fresh label for each run: `shots.sh` deletes that label's existing output
     folder, including its pictures and log, before starting Unreal.
   - Set `-ShipLighting=shadows` for the Air's development check and
     `-ShipLighting=realistic` for the final target check. Include the preset in the
     label. Check both when hardware permits; report any preset not tested.
   - `<look>` is the front's middle in game metres.
   - `<from>` is the outward front normal for head-on; mix in the street direction for an
     along-the-street view.
   - Colony examples: look `-1418.4,-1625.3`; head-on `0.978,0.208 1.3`; along the street
     `0.62,0.78 1.35`; café close `0.80,0.60 0.65 … -ShipLookUp=4`.
   - Hours: 8–8.5 lights an east front, 12.5 is noon, 21–21.5 is night.
   - Check: head-on by day and night, along the street by night, and a close-up of the street
     level.
9. **Document** it in README.md's "### Landmarks" section: sources, credits for any texture
   or model, and what lights there are.

## Toolkit (Tools/landmarks)

- **`kit.Mesh` methods:**
  - `box(lo, hi, mat, colour, alpha, skip)`
  - `prism(outline, z0, z1, …, smooth)`: plan extruded up
  - `slab_y(outline_xz, y0, y1, …, holes)`: a front wall with window holes
  - `slab_x`: side walls
  - `wall_ring(ring, z0, z1)`: a band round a plan edge
  - `tube(path, r, …, sides, closed, caps)`
  - `quad`, `tri`
  - `light(kind="rect"|"point", at, aim, width, height, colour, lumens, reach, barn)`
  - `props.append({"kind": <props.json name> | "mesh": <path>, "at", "yaw", "scale"})`
- **Shape helpers:** `rounded_rect(x0, y0, x1, y1, r, corners)`, `arc`, `stroke_outline`.
- **Letters:** `letters.lay_out(text, sw, gap, wide)` → `(glyphs, width)`;
  `channel_letter(m, strokes, place(u, v, d), depth, face, neon, sw, tube_r)` makes a channel
  letter with a neon tube in each stroke.
- **Model frame:** x along the front (south corner 0 → W), y into the lot (front wall at 0,
  the street at −y), z up from the sidewalk.
- **Materials** (slot name = material; vertex alpha means):
  - Stucco: stain, more = dirtier
  - Paint: roughness
  - Glass: which room is behind the pane
  - Neon: 1 = tube with a hot core, 0.5 = LED strip
  - Fabric: canvas, both sides
  - Stone: keystone on walls, terrazzo on floors
  - Curtain: a tower's curtain-wall glass: rooms as Glass, under 0.04 opaque coloured glass
  - Shop: a window onto a room rendered in Blender (uv: its atlas), alpha = night glow
  - Plaster: stucco with weathering painted by place (webster.py's `world_uv`)
  - Foliage: cut-out cards of scanned leaves (uv: leaf.png)
  - Shop and Plaster's atlases are The Webster's own: another building needs its own set
- **Shared parts (`parts.py`):** `window(m, x0, x1, z0, z1, panes, face, y, frame, sill, deep, glass)`
  (y = the wall's face plane; deep slightly under 0 puts glass on a wall with no hole) and
  `umbrella(m, cx, cy, r, z, glow, canvas, bulb, lumens)`. Per-building pieces to copy:
  colony.py (`eyebrow`, `stripes`, `wave`, fin letters), carlyle.py (fluted pylons with
  half-round hoods, pierced grilles, ring railing, script "The"), beacon.py (recessed bay
  with arched crown, neon-lined pilasters, speed lines, bowls, fountain panels, canvas
  canopy, loggia), celino.py (a tall seven-storey front: pylons with floodlights at their
  foot, chevron fins, portholes, a vertical sign down a side wall). Letters so far:
  A B C D E F H I K L M N O P R S T U Y, script h e, and " " for a space.
- **Previews:** a tall front needs `PREVIEWS` in the module (beacon.py frames 18 m).
- **Props** in `Content/Data/props.json`: `BistroSet`, `StonePlanter`, `TropicalPlants_17`.
  Coconut palm mesh: `/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm` (scale about 2).
- **Textures:** Poly Haven CC0 scans packed by `Tools/textures/ground.py` (T_Stucco,
  T_Keystone, T_Terrazzo), wired in setup.py's `lm_wall_material`. A new scan is added to
  `fetch.sh`, `PH_SURFACES` and `LM_SCANS`.

## Modelling in Blender

The Blender script models, textures, bakes soft shadow, writes `models/<name>_geo.npz` and
renders to `Saved/Landmarks/<name>/` with a `.blend` the user can open.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P Tools/landmarks/<name>_blender.py -- --render day night street match

- **Measure with a camera solve:** pick window corners off a Street View
  screenshot and fit camera position, yaw, focal length and the dimensions
  together (the URL's `fov` is vertical). A second panorama gives depths.
- **Match render:** render from the solved camera and lay it beside the screenshot.
- **Rectangular walls with windows:** build them as a grid of cells; ear-clipped
  ones leave slivers that the bevel turns inside out.
- **Bevel normals:** where a face is narrower than the bevel, hardened normals can
  point inward and shade black; fall back to the face normal.
- **Triangles:** subdivide only where the baked shadow changes (about 400k here).
- **Textures:** use image maps (Blender's procedural ones do not transfer). The importer
  does not take a model's own materials (`import_materials` is False): each texture set
  needs a material in setup.py's landmarks step (`LM_SURFACES` for a tinted tiling one).
  Write the Blender preview materials with the same maps and sums as the game's.
- **Windows:** render what is behind them in Blender and put it on the panes
  (`webster_interiors.py`). **Weathering:** draw an atlas by place
  (`Tools/textures/webster_maps.py`). **Leaves:** cards cut from scanned leaf textures
  already in the asset folder.

## Lighting values that work

Standard and Sharp shadows have no Lumen GI; Realistic enables Lumen GI and reflections.
Development on the Air uses the lower lighting modes, while the final gaming-PC target
is Realistic. Every glow still needs a real light beside it so it reads correctly without
Lumen; with Lumen, check that emissive spill plus those lights does not wash out the scene.
The values below are the established starting points for the non-Lumen modes.

- **Neon:** `NEON_BRIGHTNESS = 9`. Letter tubes white-blue (175,200,255); fin edges and
  parapet wave blue (60,100,255).
- **Wall wash:**
  - an LED strip box on each eyebrow or ledge top, violet-blue (88,70,255)
  - with a rect light at `[W/2, -0.35, z]`, `aim [0, 0.55, 1]`, width W, 1300 lm, reach the
    storey height + 2
  - parapet: 900 lm
- **Sign spill:** 90–110 lm rect lights in front of the fin and sign, 200 lm on the fin's
  sides. Any more and the letters wash out.
- **Windows** light themselves (Glass alpha). Wall lamps: 220 lm warm point lights.
- **Café:**
  - magenta strip (255,46,190) under the canopy's edge plus a 900 lm rect light
  - per umbrella: a violet (96,40,255) or magenta LED ring with a 750 lm point light under
    the canopy, and a 180 lm warm one at table height
  - a green (60,255,110) 120 lm light in each planter
  - warm bulbs (255,178,105) on the ribs
- Lights are on only at night, within 1.2 km, with no shadows (`Game/ShipLandmarks.cpp`).

## Pitfalls already paid for

- **Eyebrows vs fin letters.** Eyebrows meet a fin's sides and hide side letters. Space the
  letters so all of them fall between eyebrows; for the Colony, a 1.70 m pitch with the top
  at 15.42. Brute-force the pitch and top in a few lines of Python.
- **Low sign spill.** Strong spill lights wash out white-fin letters at night (350 lm → 90).
- **Dark canvas.** Without Lumen, its undersides go dark because there is no bounce light.
  The Fabric material glows with `Day` on down faces (Through = 1.7) and a little on tops
  (0.30 baseline), or tops look grey. Check this compensation in Realistic too.
- **Walls hiding the street.** A tall terrace wall in front hid the café. Keep street level
  open, with the paving out to y = −9, where it meets the game's sidewalk.
- **Palms.** Place them so they frame the front, not cover the sign; check from the street
  view.
- **First night render.** The first one is always too bright: start low and raise. The
  Carlyle's pylon floods at 900 lm turned the whole front white; 220 lm was right, and
  umbrella lamps 200–260 lm when the café isn't the colour show.
- **OSM outlines traced from Bing** can take in the building next door (the Beacon's
  20.7 m rectangle is the 12.3 m hotel plus a low neighbour). Check the width against a
  photo, e.g. window width over wing width, before trusting it. Point SITE's
  `front_north` at the hotel's own corner: build.py scales the model by that distance / W.
- **Recessed bays:** the body's front wall must sit behind the bay's glass, or the
  windows vanish (`back = BAY_Y + WALL_T + 0.05`, with side strips closing the gap).
- **Another session using Unreal:** the import and the shots fail (or show "module could
  not be found" while it compiles). Wait for
  `pgrep -f "Contents/MacOS/UnrealEditor(-Cmd)? .*ShipSim.uproject"`
  to clear, and retry a shot that leaves no film-0.png.
- **Names in C++.** `FFrame` clashes with UE (it became `FLandmarkFrame`). macOS sed has no
  `\b`; use perl or Python for edits.
- **Parks and open sites** (`miami_circle.py`): frame them with x east and y north from a
  corner (`back_hint` to the north). Set `LOT`, use `FOOTPRINT = None` (nothing to draw as a
  building) and `PREVIEWS`. Lawn, pavers, flagstone, rock and mulch use the `Ground` material
  (`kit.GROUND` alphas, the game's ground scans). Grass blades use `Fabric`.
- **Check the game's coastline first.** The Miami River and Brickell shore now have
  OpenStreetMap replacements (`Tools/coast/build.py`, added in commit `5096d01`). Other
  stretches can still be coarse. Inspect the current site's land and water before
  placing a waterfront landmark; do not assume the old Miami River/Brickell offset.
- **`-ShipLookUp` is an absolute height.** The land is about 2.5 m up, so look at 3+ m or the
  camera ends up under the ground.
- **Other sessions** may be building another landmark in the same folder. Edit `build.py`,
  `kit.py` and `setup.py` with targeted replacements, never whole-file writes. Don't shoot while
  their build runs (the module goes missing).
- **Big dark-coloured surfaces render black in Paint** (glossy, it mirrors the sky):
  the Celino's cobalt pylons and band. Use Stucco with the colour and a low alpha
  (0.12); keep Paint for rails, frames and letters.
- **Side-wall signs read mirrored** if the letters' u runs along +y on the south
  face (x = 0): seen from the south, right is −y, so place u along −y there.
- **Towers and curtain walls** (`waldorf.py`):
  - Glaze them with `Curtain` (`M_LandmarkCurtainGlass`). It reflects the sky in
    the shader; alpha picks the room as with Glass, and under 0.04 gives opaque
    coloured glass.
  - In non-Lumen modes, Paint and Glass can look nearly black in shade; do not rely on
    Realistic's Lumen GI and reflections to make them readable. Check both modes.
  - Tip each pane's normal about 0.7 degrees so the reflection breaks up.
  - Choose which rooms are lit in Python (`waldorf.lit()`), since the material
    lights 55% of panes by its own rule.
  - Shots: the camera sits zoom x 22 m from the target, level with it. A 317 m
    tower needs zoom 18 and `-ShipLookUp` at mid-height.
  - An east face is in the sun only up to about 8.5 h.
- **Lots.** A lot clears the city's boxes, trees and wall dressing (`ShipLandmarks::Covers`).
  Make sure the lot (`build.py`) covers the sidewalk in front.
- **Rounded Streamline corners** (`marlin.py`): walk the plan as one line (`Path`:
  point, direction and way out at any s) and build walls, holes, ledges, neon, rails
  and curved lettering along it. When clipping `samples()` to a slab's ends, allow
  1e-4: it rounds to 5 places and the last piece is otherwise lost (a gap).
- **Canvas lets light through** (two-sided foliage): a point lamp under an awning
  shows as bright blotches on top of it. Use rect lamps aimed down.
- **Sign faces by day:** dark `Paint` mirrors the sky; put letter faces in Stucco
  (alpha 0.12). Keep floods and ledge lamps behind or clear of the letters.
- **Narrow streets:** pave only to the game's road edge (at the Marlin 4.3 m out on
  Collins and 3.3 m on 12th Street), not to y = -9 as the Colony does.
- **Side walls from street-level imagery:** panoramas square on to the wall give
  window columns (metres from the front) and storey heights to about 0.2 m. Look and
  measure only; take no textures.
- **Is Unreal free?** `pgrep -f "UnrealEditor.*ShipSim"` also matches another
  session's waiting script. Use
  `pgrep -f "Contents/MacOS/UnrealEditor(-Cmd)? .*ShipSim.uproject"`.
- **Textures read by a Custom node need `never_stream`.** The streamer cannot tell
  how large they are drawn and keeps a low mip: thin rain streaks vanished and
  shop interiors went soft (`webster_texture` in setup.py).
- **The landmarks import step affects shared assets.** Without `SHIPSIM_LANDMARKS`, it
  imports every landmark mesh. With that filter, it still rebuilds all shared landmark
  materials, so another session's assets can change. Review the diff and stage only
  intended files when committing is authorized.
- **`Paint`/`Fabric` black-material bug: fixed in source, not yet confirmed in game.**
  setup.py now uses the vertex colour's unnamed output with checked `wire()` calls,
  rather than the invalid "RGB" output. Verify after reimport before treating the
  imported materials as fixed. `Enamel` remains a usable Paint fallback;
  post_office.py still moves its Paint parts to Enamel at the end of `build()`.
- **Carvings, tile, marble, glass blocks** (`post_office.py`): painted textures from
  `Tools/textures/postoffice.py`; materials `Marble`, `Coral`, `Tile`, `Bronze`,
  `Block`, `Casement`, `Leaf`.
