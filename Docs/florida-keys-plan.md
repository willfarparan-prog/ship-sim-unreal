# Plan: extending the world to the Florida Keys

Status: planning only. Nothing is built yet. Decided 2026-12-11: the map goes as
far west as **Key West and the Marquesas**. The Dry Tortugas are left out for now.

## Where the world ends today

- **Land:** `scripts/build-world.mjs` in the browser game clips Natural Earth 10m
  to the box 80.95°W–75.45°W, 22.95°N–27.65°N. The Florida mainland is cut about
  85 km west of Government Cut, just past Long Key.
- **Depths:** `Content/Data/bathy.json` is 1024 × 848 cells of 400 m, covering
  x -74 to 335.6 km and z -185 to 154.2 km. The GEBCO cut behind it
  (`src/water/gebco-miami-bahamas.i16`) starts at 80.8°W, around Islamorada.
- **What's in so far:** Key Largo and the upper Keys exist, but only as rough
  Natural Earth outlines.

Sim coordinates (+x east, +z south, metres from Government Cut):

| Place | x (km) | z (km) | From Government Cut |
|---|---|---|---|
| Key Largo (Tavernier) | -42 | 83 | 93 km |
| Islamorada | -53 | 93 | 107 km |
| Marathon | -100 | 115 | 153 km |
| Seven Mile Bridge (middle) | -109 | 116 | 159 km |
| Key West | -172 | 131 | 216 km |
| Marquesas | -205 | 128 | 242 km |
| Nassau (already in) | 278 | 79 | 289 km |

## New limits

- **Map box west edge:** 80.95°W → about **82.35°W**, roughly 228 km west of
  Government Cut. That leaves about 10 km of sea past the Marquesas, so the map
  doesn't end right at the last island.
- **Havana (82.36°W):** it sits almost exactly on that line. Either stop Cuba's
  coast just short of it, or move the edge to 82.5°W to take in all of Havana.
- **Depth grid:** minX -74 km → about **-230 km**, so about 1414 × 848 cells at
  400 m.
- **Fine Keys depth tile:** 50–100 m cells from Key Largo to the Marquesas. It
  shows Hawk Channel, the bridge channels, the reef edge and the Florida Bay
  banks, none of which a 400 m grid can resolve.
- **Projection:** keep the current centre (`geo.js`, LAT0 25.5, LON0 -78.2).
  - The scale error rises from under 0.1% to about 0.16% at Key West.
  - Re-centring would move every hand-placed coordinate, save and parity
    reference run.

## Data to fetch (ask before each download)

- **GEBCO 2025:** a cut covering about 82.4°W–80.8°W and 24.2°N–25.5°N. Public
  domain, the same source as the current one.
- **Keys shoreline:** NOAA shoreline or ENC data, both public domain. Natural
  Earth misses most of the Keys and every bridge.
- **Fine Keys depths:** a NOAA/NCEI coastal elevation model. Check which ones
  exist and how fine they are before choosing.
- **Natural Earth 10m land and minor islands:** download again if they're no
  longer on disk. `build-world.mjs` takes their folder as its argument.
- **The Overseas Highway:** may come from the OpenStreetMap road extracts that
  `Tools/roads` already uses.

## Phases

Same order as the Miami world: dimensions first, then flat land, then plain
buildings.

### 1. Dimensions

- Widen the map box in `build-world.mjs` and the depth grid in `src/water/bathy.js`.
- Add places and zones:
  - Tavernier, Islamorada, Long Key, Marathon, Big Pine, Key West, the Marquesas
  - Hawk Channel, Florida Bay, the Seven Mile Bridge
- Check that the full-screen map (`ChartMap`/`ShipMap`), the console chart and the
  minimap handle the wider area.

### 2. Flat land and water

- **Coastline:** new Keys coastline in the shared world data. The region rule
  (`lon < -79.6 && lat > 24.4` means Florida) already covers the Keys.
- **Depths:** the reef line, Hawk Channel, and the Florida Bay shallows (1–2 m
  deep, with mud banks), so the keel clearance and groundings matter there.
- **Shelter:** the reef should shelter Hawk Channel from ocean swell. Shelter
  only comes from dry land now, so it has to learn that a shallow reef blocks
  waves.
- **Current:** extend the Florida Current along the reef (`current.js`).
- **Surf:** breaking surf on the reef crest (`Surf`/`ShoreField`).

### 3. Plain buildings and structures

- **Towns:** blocks for Key West and Marathon.
- **Overseas Highway bridges:**
  - Real channel clearances (Moser Channel, Seven Mile Bridge: 65 ft).
  - Pilings boats can hit: bridges are a new kind of object, so they need their
    own collision (`Collision`).
  - Draw them as repeated copies of one mesh (instanced) so they stay cheap.
- **Lights and marks:**
  - Reef lights: Carysfort, Alligator, Sombrero, American Shoal, Sand Key, plus
    the Key West light.
  - Key West Main Ship Channel and Hawk Channel markers (`lights.json`).

### 4. Life

- **Traffic routes:**
  - Cruise ships into Key West by the Main Ship Channel.
  - Ships rounding the Keys in the Straits.
  - The Key West–Fort Myers ferry.
  - Dive and fishing boats on the reef.
- **Plants:** mangroves as a new plant type.
- **Missions:**
  - The Miami → Key West delivery, about 135 nm.
  - Bridge passages and reef mooring buoys.
  - Docking at Key West.

### 5. Unreal

- **Shared data:** world data changes go through the browser pipeline
  (`build-world.mjs` → `Tools/export/world.mjs` → `Content/Data`). Both games
  stay on the same world, and the parity checks (`traffic.sh`, `map.sh`, and
  the rest) keep working.
- **Unreal-only visuals:** bridges and mangroves.
- **Cost check:** alternate runs with the Keys on and off, and judge by GPU ms
  rather than one pair of frame rates (the laptop drifts as it warms).

## Expected cost

Not much beyond what the game already needs.

- **Per frame:** unchanged. The sea (FFT), foam, wakes, spray and the
  see-through-water view all work around the camera, whatever the map size.
- **Memory:** the depth texture grows from about 14 MB to about 19 MB, and the
  fine Keys tile adds 4–14 MB. The land data (`land.bin`, about 2 MB now) may
  reach 3–5 MB.
- **Loading:** all land is built at startup (`AShipWorld::Build`), so load time
  rises a little. If it becomes noticeable, load land in tiles near the camera,
  the way `ShipPlants` already does.
- **Distance from origin:** not new. Key West (216 km) is closer than Nassau
  (289 km), which already works.
- **The real cost:** in the Keys you're nearly always within a few km of land,
  so plants, beaches, surf and bridges stay loaded around you. Expect about what
  cruising off Miami Beach costs today.
