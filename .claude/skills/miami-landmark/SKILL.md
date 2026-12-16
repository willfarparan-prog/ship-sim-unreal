---
name: miami-landmark
description: Build a real Miami building as an exact, photo-matched landmark for ShipSim (Tools/landmarks), with working neon and night lights, and bring it into the game. Use when the user asks to add, model, replicate or refine a real building (e.g. "do the Breakwater next", "make the Carlyle", "fix the fin on the Colony").
---

# Building a Miami landmark

The Colony Hotel (`Tools/landmarks/colony.py`) is the reference build: copy its structure and
its lighting values. One building at a time, finished, in the game, and checked against the
user's photos before the next one.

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
- **After each round,** send day, night and along-the-street pictures (SendUserFile, render).

Standing rules:
- Ask before any download, naming the files, the source and the size.
- The user downloads Fab assets themselves (it needs their sign-in).
- Never bypass CAPTCHAs or Cloudflare.
- Stop only processes you started.

## Steps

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
4. **Model** `Tools/landmarks/<name>.py`, laid out like colony.py:
   - the docstring lists the sources
   - constants (m), then colours (sRGB)
   - `body`, `front_wall`, `ground_floor`, `front` (steps, paving out to y=-9), eyebrows and
     ledges, `parapet`, signs, `cafe`, `street` (palms), `lighting`
   - `build()`, `SITE`, `NEON_BRIGHTNESS`

   Add the name to `LANDMARKS` in `build.py`.
5. **Preview.** Run `Tools/roads/.venv/bin/python -I Tools/landmarks/build.py <name> --preview`.
   Read `Saved/Landmarks/<name>_front.png` and compare it with the photo. Fix the geometry
   here; it's seconds, not minutes.
6. **Import** (about 2 min; check for `LogPython: Error` and the `SHIPSIM landmark` line):
   ```
   UE="$HOME/Desktop/Will Personal/Wills Game EXP/UE_5.8"
   SHIPSIM_STEPS=landmarks "$UE/Engine/Binaries/Mac/UnrealEditor-Cmd" "$PWD/ShipSim.uproject" -run=pythonscript -script="$PWD/Tools/unreal/setup.py" -unattended -nosplash -stdout -FullStdOutLogOutput > Saved/Landmarks/import.log 2>&1
   ```
   A new material or C++ change also needs a build:
   `"$UE/Engine/Build/BatchFiles/Mac/Build.sh" ShipSimEditor Mac Development -project="$PWD/ShipSim.uproject"`
7. **Shoot in game** (about 1 min each):
   `Tools/landmarks/shots.sh <label> <look x,z> <from dx,dz> <zoom> <hour> -ShipLookUp=<m>`.
   Read `Saved/Landmarks/shots/<label>/film-0.png`.
   - `<look>` is the front's middle in game metres.
   - `<from>` is the outward front normal for head-on; mix in the street direction for an
     along-the-street view.
   - Colony examples: look `-1418.4,-1625.3`; head-on `0.978,0.208 1.3`; along the street
     `0.62,0.78 1.35`; café close `0.80,0.60 0.65 … -ShipLookUp=4`.
   - Hours: 8–8.5 lights an east front, 12.5 is noon, 21–21.5 is night.
   - Check: head-on by day and night, along the street by night, and a close-up of the street
     level.
8. **Document** it in README.md's "### Landmarks" section: sources, credits for any texture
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
- **Shared parts (`parts.py`):** `window(m, x0, x1, z0, z1, panes, face, y, frame, sill, deep, glass)`
  (y = the wall's face plane; deep slightly under 0 puts glass on a wall with no hole) and
  `umbrella(m, cx, cy, r, z, glow, canvas, bulb, lumens)`. Per-building pieces to copy:
  colony.py (`eyebrow`, `stripes`, `wave`, fin letters), carlyle.py (fluted pylons with
  half-round hoods, pierced grilles, ring railing, script "The"), beacon.py (recessed bay
  with arched crown, neon-lined pilasters, speed lines, bowls, fountain panels, canvas
  canopy, loggia), celino.py (a tall seven-storey front: pylons with floodlights at their
  foot, chevron fins, portholes, a vertical sign down a side wall). Letters so far:
  A B C E H K L N O P R T Y, script h e, and " " for a space.
- **Previews:** a tall front needs `PREVIEWS` in the module (beacon.py frames 18 m).
- **Props** in `Content/Data/props.json`: `BistroSet`, `StonePlanter`, `TropicalPlants_17`.
  Coconut palm mesh: `/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm` (scale about 2).
- **Textures:** Poly Haven CC0 scans packed by `Tools/textures/ground.py` (T_Stucco,
  T_Keystone, T_Terrazzo), wired in setup.py's `lm_wall_material`. A new scan is added to
  `fetch.sh`, `PH_SURFACES` and `LM_SCANS`.

## Lighting values that work

There is no Lumen GI and exposure is fixed. Emissive surfaces light nothing, so every glow
needs a real light beside it.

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
- **Dark canvas.** Its undersides go dark because there is no bounce light. The Fabric
  material glows with `Day` on down faces (Through = 1.7) and a little on tops (0.30
  baseline), or tops look grey.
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
  not be found" while it compiles). Wait for `pgrep -f "UnrealEditor.*ShipSim.uproject"`
  to clear, and retry a shot that leaves no film-0.png.
- **Names in C++.** `FFrame` clashes with UE (it became `FLandmarkFrame`). macOS sed has no
  `\b`; use perl or Python for edits.
- **Parks and open sites** (`miami_circle.py`): frame them with x east and y north from a
  corner (`back_hint` to the north). Set `LOT`, use `FOOTPRINT = None` (nothing to draw as a
  building) and `PREVIEWS`. Lawn, pavers, flagstone, rock and mulch use the `Ground` material
  (`kit.GROUND` alphas, the game's ground scans). Grass blades use `Fabric`.
- **Check the game's coastline first.** It is coarse: the Miami River isn't there, and
  Brickell's shore is about 300 m too far east. A waterfront site may stand on land.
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
  - Paint and Glass go nearly black in shade: there are no reflections and no GI.
  - Tip each pane's normal about 0.7 degrees so the reflection breaks up.
  - Choose which rooms are lit in Python (`waldorf.lit()`), since the material
    lights 55% of panes by its own rule.
  - Shots: the camera sits zoom x 22 m from the target, level with it. A 317 m
    tower needs zoom 18 and `-ShipLookUp` at mid-height.
  - An east face is in the sun only up to about 8.5 h.
- **Lots.** A lot clears the city's boxes, trees and wall dressing (`ShipLandmarks::Covers`).
  Make sure the lot (`build.py`) covers the sidewalk in front.
