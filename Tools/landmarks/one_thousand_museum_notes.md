# One Thousand Museum (1000 Biscayne Blvd): research notes, nothing modelled yet

Status 2026-12-20: research only. No Blender script, no `one_thousand_museum.py`, nothing added to `build.py`.

## Place (game metres, x east, z south, from `project()` in Tools/roads/extract.py)
- Helipad / tower centre: about (-7274.7, -2463.4). OSM way 1105396201 is a 17 m circle,
  `building:part`, height 220. That circle is the helipad, not the tower outline.
- The podium is OSM way 992535455 (`building:part`, 12 levels, no height). It is an L that
  wraps the west and north sides:
  (-7253.5,-2492.1) (-7252.8,-2481.3) (-7292.8,-2480.8) (-7292.3,-2443.0)
  (-7313.9,-2442.6) (-7316.5,-2445.4) (-7317.8,-2490.7).
  The tower stands in the notch x[-7292.5,-7253.2] z[-2481,-2443] (about 39.5 x 38 m).
- NE 10th St is the south edge. OSM centreline z about -2431 to -2433 (it runs 1.9 degrees off east).
  Biscayne Blvd is about 55-75 m east (x -7227 to -7197). Museum Park is across Biscayne.

## Sizes
- 62 storeys, 216 m to the roof (709 ft: Dezeen/ZHA; Wikipedia says 707 ft, Commons says 210 m).
  The helipad is on the roof.
- Plan: nearly square, about 38-41 m (aerial top view: crown about 41 x 43 m against a 17 m
  helipad; base legs fill the 39.5 x 38 m notch). Estimate.
- 83 residences. GFRC exoskeleton (1,000 or 5,000 pieces, sources differ), white and smooth.
- Podium: perforated white panel skin over a parking garage, curved ("bulbous"), a pool and
  garden on its roof, a big arch at the street entrance. Height not found; my estimate is
  about 33-38 m.

## Form (from Commons photos, estimates, not measured)
- Photos: One_Thousand_Museum_March_2019.jpg, One_Thousand_Museum_Tower_Downtown_Miami_-_Tower.jpg,
  One_Thousand_Museum_August_2017.jpg, 1000_Museum_construction_December_2016.jpg,
  1000_Museum_2020-03_03.jpg and _05.jpg, One_Thousand_Museum_(50741507697).jpg,
  The_World_Famous_One_Thousand_Museum_2_of_2_(50736774251).jpg.
  Open them with Special:FilePath/<name>?width=1600.
- At the base, columns fan out into big splayed legs with arched openings. Some of the openings
  are filled with vertical curved fins. A big triangular drive-through opening sits on one side.
- The legs converge to the four corners by about 20-25% of the height.
- On each face two ribs peel off, curve inwards and cross in an X at about 48% of the height.
  They then diverge to the crown corners. Between the ribs is flush dark-blue glass curtain wall.
- Stacks of curved, fan-shaped white balcony slabs sit at the corners (floors from about
  20% up to the X level). Above that the face has wide curved balcony bands.
- The top edge is a concave saddle (corners higher than the middle). The roof carries a
  circular helipad about 17 m across.

## Still to do
1. Check the orientation of each face against Street View, and measure the rib curves on each.
2. Write one_thousand_museum.py (SITE, W, D, lights) and one_thousand_museum_blender.py.
   Pattern: dyer.py / dyer_blender.py, and waldorf.py for the Curtain glass.
3. Render day, night, street and match. Send them and wait for the OK. Then import
   (the importer rebuilds every landmark, so stage only this building's files).
