# South Beach: the way to 100 buildings

The goal (user, 2026-12-24): at least 100 highly realistic South Beach buildings, the most famous first,
modelled in Blender a few at a time, imported only when they are right there. This is the list and its state.

States: `game` in the game; `blender` modelled, renders waiting for the user's OK; `building` being modelled; `-` not started.
Sizes are the map's: front x depth of the outline's box, and its height where it has one (? = measure it).

## How each one is made

One building = two files, `Tools/landmarks/<module>.py` (sources, sizes, place, lights, props) and
`Tools/landmarks/<module>_blender.py` (the model). `kit_test.py` + `kit_test_blender.py` are a small
working example; `deco.py` (map, kerbs, lights, props) and `deco_kit.py` (Blender) are the toolkit:
read both before starting. `.claude/skills/miami-landmark/SKILL.md` has the quality bar.

1. **Place.** `Tools/roads/.venv/bin/python Tools/landmarks/deco.py osm <way>` prints the outline in
   game metres (x east, z south); `deco.py near <way>` the neighbours; `deco.py plan <module>` the
   building in its own frame. Seen from the street, `SITE["front_south"]` is the LEFT end of the front
   and `"front_north"` the RIGHT end, whichever way it faces; `back_hint` is a point inside the lot.
   Set `W`, `D`, `H`, `OSM_WAYS` (its own ways), `LOT`, `FOOTPRINT`, `SUN` (compass, height) so that the
   picture's sun is on the front. Map outlines can be wrong or take in a neighbour: check the width.
2. **Look.** Google Street View in Chrome: `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=LAT,LON&heading=H&pitch=P&fov=90`.
   Close, across the street, both sides, the cross street if on a corner, and the newest date there is
   (today's colours and signs win). Look and measure only: save nothing of Google's as a texture.
3. **Measure.** `deco.pano(module, url)` gives the camera of a Street View address; pick corners off the
   screenshot and fit camera and sizes together with `solve_cam.py` (its docstring says how), W known.
   Every bay, storey, ledge, sign and door is a named constant with where it came from; say which are
   estimates.
4. **Model** the real thing, not a likeness: every ledge, band, flute, relief, rail, lamp, awning, sign
   (right words, right lettering, right place), door and shop window; the porch or terrace as it is
   today with its café, planting and steps; side walls and back with their windows; the roof with
   parapet, coping, plant and stair house. Colours sampled from the newest daylight pictures and
   corrected for shade. Pave from the front out to the game's kerb (`walk_to_kerb`), and only as wide as
   the lot. Palms where the real ones are, clear of the sign.
5. **Night.** Real neon tubes in the colours they are today, and a light beside every glow (emission
   lights nothing in the game). At most 16 lights. The preview is set to the game's brightness: a wash
   of about 25 lm per 5 m of ledge, porch lamps 60-100, sign spill 5-15. Nothing burnt out.
6. **Render and compare.** `Tools/landmarks/bl.sh <module> [--reuse] [--draft] [--audit] --render <views>`.
   Views: `standard_views()` plus `match` (the solved Street View camera, its size) and what else shows
   the building. Draft while working. Lay `match` beside the screenshot and fix what differs; repeat until
   a stranger would name the building. `--audit` shows in magenta what the game would leave out (faces
   seen from behind): none may show from outside, above or behind.
7. **Budget.** 80,000-250,000 triangles (never over 400,000); `GEOMETRY` prints the count.

Signs: `sign()` makes letters.py's 1930s capitals dead level (G, J, Q, ' . - are in the kit); older
modules that call `letters.lay_out` themselves get uneven ones, so use the kit's `_lay_out`.
Write sizes, solved cameras and picture dates into `<module>.py` as you find them: a usage limit can
stop the work at any time.

Planting: never single leaves. `hedge(... kind=)`, `bush`, `clump`, `ball`, `pot`, `planter` and `tree` lay
sprig cards (material Sprig, 2 triangles each; kinds small, broad, lance, bloom, frond). A real tree in the
pavement is modelled at its real size and density: `tree(x, y, h, spread, stems, kind, size, greens, fork,
clear=, rough=0.3)` (12,000-30,000 triangles; rough
makes the dips between its boughs: 0 is a clipped ball, which no street tree is), then check that the front still reads from the road. The real palms have ONE
trunk: `coconut(x, y, h, lean, fr)`, 22,000 triangles since 2026-12-27 (narrow leaflets that hang, straw-coloured old fronds; hotels 1-8 but the Waldorf Towers still have the stiffer one until they are rebuilt), for the ones by the building; `deco.palm` (a pair of
trunks, no triangles here) only where the real ones stand in pairs or far off.
Corner lots: `walk_round(x_far, y_far, y_back, right=)` paves both streets and the rounded, yellow-painted kerb.
Also: `awning(retract=True)`, `umbrella(base="square")`, `sign(back=True)` for letters that stand free.
Lit windows at night: vary them (`room`), no rows of equal white.

Audit: look at the pictures, and count magenta loosely (red and blue both well above green), shaded pixels too:
a strict threshold passed the Leslie with cracks beside its bays and one-sided fan blades.
Signs at night: the name must read from the front and from along the street, whether the letters are lit or only
the wall behind them is.

Rules: touch only your own two files (plus `models/<module>_geo.npz` and `Saved/Landmarks/<module>/`).
Not `build.py`, `kit.py`, `setup.py`, `deco.py`, `deco_kit.py`, `landmarks.json` or README: others are using
them; work round a fault in your own file and report it. No Unreal, no import, no commits, no
downloads. Blender only through `bl.sh` (it queues for the Mac's two places).

## Importing: two things that would go wrong

- `FOOTPRINT` is one rectangle (x0, y0, x1, y1). The game cannot read a list of corners: for an
  L or a U set `FOOTPRINT = None` and `FOOTPRINTS = [rectangle, ...]`.
- The game's own verge and sidewalk climb 5 cm from their outer edge to the kerb and would cover flat paving
  there: `deco.load` raises what stands on them by the same (`deco.lift`), so pave flat in Blender, at 0.03 (paving at 0.0
  flickers through the game's: `WALK_UP`, as in tides.py). A corner's kerb: radius 1.0, or the game's square
  corner shows outside it.
- Letters with outline tubes a few pixels wide vanish at night from across the street: make their faces
  `kind="Neon", alpha=0.42` (a soft glow) with the tubes on top, as the Edison's blade has.
- A sidewalk is `Stone` 0.22, never `Ground` 0.45: the game multiplies that one by a dark concrete scan,
  and rose squares come out maroon (the Tides and the Leslie, first import).
- Leaves are lit more strongly in the game than in Blender: the material holds them back (1.45 against the
  preview's 2.3). A lamp close to a pale crown still turns it white.
- Warm off-white and grey stucco goes tan in the game's sun: compare with the neighbour in a photo and in a game shot,
  and lift green and blue in `GAME_TINT` (`_stucco` in national.py). Tall fronts' floods: 65 at the foot, 22 in the middle;
  a sign's glow on its wall: 10.
- Letters that are dark by day cannot take the Neon face (it is pale by day): give their outline tubes a radius of 0.017
  instead of 0.011, and a tall single letter 0.028 in a deep red (255, 44, 26), which the tube's white core pales.
- Lamps among plants: warm white, 15 to 25 lm. Green-tinted ones turn the leaves neon green.
- Pink keystone goes brown under the decks' 0.62 in `_stone`: give it its own rule (raleigh.py, 0.92).
- Coloured canvas comes out paler than in Blender (the game lights cloth from behind). Leave the model's
  colours and set `GAME_TINT = {"Fabric": (0.55, 0.50, 0.42)}` in `<name>.py`: only strong colours take it.
  Reds turn coral, canvas and enamel alike: boulevard.py's `_game()` is a tint that deepens only those.
- Red neon on a wall washed red disappears: keep the wash behind the letters to 13 to 30 lm.
- Lit letters that are white by day but coloured by night: a `Neon` face shows about a third of its colour by day,
  so keep the tint light (Hotel Victor's pale blue: 194, 220, 255).
- A ledge light's `reach` counts from its middle: make it half the strip's length plus about 3 m, or the game shows
  a dome of light in the middle of the wall (Hotel Victor: 3.4 was too short for 8.8 m, now 7.5).
- Lapped boards need a drawn shadow line (victor_blender.py `boards`): 3 cm lips alone break into specks.
- Brick red paving goes salmon: tint `Stone` as victor.py's `_paving()` does.
- Wide undersides (balconies, deep ledges) go black by day, for no light comes up from the street: news_cafe.py's
  `build()` moves them from `Stucco` to `Fabric`, whose faces that look down glow with the daylight, at 0.36 of their colour.
- Pale concrete paving goes white by mid-morning: tint it 0.58 (news_cafe.py `_paving()`).
- A clipped hedge: news_cafe_blender.py's `clipped()` (pointed leaves, four shades in a card, half of them upright);
  whole rosettes in one shade read as stars.
- Look for the game's own street trees before choosing a camera: one stands right across from the Boulevard.
- Lights that were right in the game, in lumens: a ledge's wash 25 to 90 a piece, a facade flood 150 on beige (460
  burned out) but 60 on a white front, or painted panels bleach, a lamp on a tree 70 (260 turned it white), a porch 100, a neon porch 260. Lights and props
  are read from landmarks.json: after `build.py <name>` they need no import, only the mesh does.
- `collins_12th` is the older block of simple buildings from Washington Avenue to Ocean Drive. It
  leaves out what stands on a landmark's lot, but only when it is built again: after `build.py <name>`
  run `build.py collins_12th` too, as a second command (it reads the saved landmarks.json, so in the
  same command it misses the new hotel: the Cavalier), and import SM_Collins12th with the new hotel. Otherwise its
  stand-in is inside the new model (the Tides and the Leslie had one each).

## Notes for the next ones (seen in Street View, 2026-12-25)

- **Cavalier** (13 x 38 m; the Cardozo, in the game, is next door on the left, a big tree between them).
  Dec 2023 panorama at 25.784330,-80.129890, heading 280, square on. Three storeys, no neon tower: pale blue
  side bays, a white centre bay standing proud with three window columns, painted carved panels (teal, coral,
  gold) between the windows and in vertical strips, CAVALIER incised in a grey panel at the top, flagpole, navy
  awnings, cream umbrellas, rattan chairs, blue lamps on the front, double doors with gold seahorse-like figures.
- **Starlite** (12 x 39 m; Boulevard on its left, Wet Willie's on its right). Dec 2023 panorama at
  25.777680,-80.131190, heading 283. Four storeys, cream; turquoise bands round the window rows, a lilac tiled
  tower at the right with a turquoise frame, three pink box windows stepping off its edge, a vertical STARLITE
  blade on the tower, STARLITE HOTEL in standing letters on a pink ledge, white umbrellas (yellow in 2017).
- **Boulevard** (14 x 38 m; the Colony, in the game, is on its left). May 2017 panorama at
  25.7775458,-80.131223, heading 283 (and the edge of the Starlite's of 2023). Three storeys, white; a red-edged
  stepped bay at the right with a ship relief at its top, BOULEVARD HOTEL in big red neon letters above long red
  awnings, white cafe chairs.

- **Toolkit faults** found by Hotel Victor's builder: `umbrella` ribs can break through the canvas (look from above),
  the kit's glass is opaque (a glass rail: edges, joints and clamps only), `tiles(keep=)` leaves gaps along curves.

## In the game before this list (18)

- The Colony, 736 Ocean Drive
- The Carlyle, 1250 Ocean Drive
- The Beacon, 720 Ocean Drive
- The Breakwater, 940 Ocean Drive
- The Cardozo, 1300 Ocean Drive
- The Clevelander, 1020 Ocean Drive
- Casa Casuarina (Versace Mansion), 1116 Ocean Drive
- The Celino (the Park Central, renamed 2021), 640 Ocean Drive
- The Marlin, 1200 Collins Avenue
- The Webster, 1220 Collins Avenue
- Essex House, 1001 Collins Avenue
- Plymouth Hotel, 336 21st Street
- Delano, 1685 Collins Avenue
- Bass Museum, 2100 Collins Avenue
- New World Center, 500 17th Street
- 1111 Lincoln Road, 1111 Lincoln Road
- Miami Beach Post Office, 1300 Washington Avenue
- Miami Beach City Hall, 1700 Convention Center Drive

## To build, in order (102)

| # | Building | Address | Module | OSM way | Map size (m) | State |
|--|--|--|--|--|--|--|
| 1 | The Tides | 1220 Ocean Drive | `tides` | 435564762 | 28 x 29, h 41.1 | in game |
| 2 | Waldorf Towers | 860 Ocean Drive | `waldorf_towers` | 380861939 | 14 x 39, h ? | in game |
| 3 | The Leslie | 1244 Ocean Drive | `leslie` | 380861927 | 16 x 40, h ? | in game |
| 4 | The Avalon | 700 Ocean Drive | `avalon` | 380861898 | 22 x 39, h ? | in game |
| 5 | The Cavalier | 1320 Ocean Drive | `cavalier` | 255402236 | 13 x 38, h ? | in game |
| 6 | Hotel Victor | 1144 Ocean Drive | `victor` | 301712972 | 42.3 x 39, h 27 (map 1.4 m too wide) | in game |
| 7 | The Starlite | 750 Ocean Drive | `starlite` | 380861941 | 12 x 39, h ? | in game |
| 8 | The Boulevard | 740 Ocean Drive | `boulevard` | 380861902 | 14 x 38, h ? | in game |
| 9 | Congress Hotel | 1036 Ocean Drive | `congress` | 380875534 | 12.2 x 38.2, h 13.3 | in game |
| 10 | Edison Hotel | 960 Ocean Drive | `edison` | 380875540 | 15.7 x 37.5, h 19.0 | in game |
| 11 | News Cafe | 800 Ocean Drive | `news_cafe` | 380861924 | 14.3 x 38.7, h 10.3 | in game |
| 12 | National Hotel | 1677 Collins Avenue | `national` | 263592327 | 27.5 x 104.3, h 58.2 | in game |
| 13 | The Raleigh | 1775 Collins Avenue | `raleigh` | 263592316 | 27.4 x 36.8, h 39.1 (map 4 % too big) | in game |
| 14 | Loews / St. Moritz | 1601 Collins Avenue | `loews` | 100348830 | 70 x 136, h ? | - |
| 15 | The Betsy | 1440 Ocean Drive | `betsy` | 337803266 | 36 x 36, h ? | - |
| 16 | Winter Haven | 1400 Ocean Drive | `winter_haven` | 380861954 | 14 x 40, h ? | - |
| 17 | Crescent Hotel | 1420 Ocean Drive | `crescent` | 380861934 | 13 x 39, h ? | - |
| 18 | McAlpin Hotel | 1424 Ocean Drive | `mcalpin` | 380861913 | 13 x 39, h ? | - |
| 19 | SLS (Ritz Plaza) | 1701 Collins Avenue | `sls` | 263592319 | 27 x 54, h ? | - |
| 20 | The Wolfsonian | 1001 Washington Avenue | `wolfsonian` | 449002308 | 30 x 31, h ? | - |
| 21 | Old City Hall | 1130 Washington Avenue | `old_city_hall` | 436108380 | 16 x 52, h 42.9 | - |
| 22 | Esme / Clay Hotel, Espanola Way | 1438 Washington Avenue | `esme` | 827412350 | 23 x 39, h ? | - |
| 23 | Mango's Tropical Cafe | 900 Ocean Drive | `mangos` | 255402204 | 28 x 38, h ? | - |
| 24 | The Pelican | 826 Ocean Drive | `pelican` | 380861917 | 14 x 39, h 19.7 | - |
| 25 | Art Deco Welcome Center | 1001 Ocean Drive | `deco_center` | 380875536 | 30 x 36, h ? | - |
| 26 | The Setai | 2001 Collins Avenue | `setai` | 411892062 | 38 x 74, h ? | - |
| 27 | Shelborne | 1801 Collins Avenue | `shelborne` | 917311823 | 29 x 76, h ? | - |
| 28 | Joe's Stone Crab | 11 Washington Avenue | `joes` | ? | ? | - |
| 29 | Portofino Tower | 300 South Pointe Drive | `portofino` | 117915459 | 62 x 68, h 151.2 | - |
| 30 | Continuum I | 100 South Pointe Drive | `continuum_one` | 301906634 | 45 x 61, h 149.1 | - |
| 31 | Continuum II | 200 South Pointe Drive | `continuum_two` | 301920897 | 27 x 47, h 130.0 | - |
| 32 | W South Beach | 2201 Collins Avenue | `w_south_beach` | 436039254 | 49 x 120, h 70.4 | - |
| 33 | 1 Hotel South Beach | 2341 Collins Avenue | `one_hotel` | 89640206 | 122 x 177, h 18 floors | - |
| 34 | Sagamore | 1671 Collins Avenue | `sagamore` | 263592328 | 21 x 142, h ? | - |
| 35 | Ritz-Carlton (DiLido) | 1 Lincoln Road | `ritz_carlton` | 207799793 | 72 x 163, h ? | - |
| 36 | Surfcomber | 1717 Collins Avenue | `surfcomber` | 263592315 | 41 x 101, h ? | - |
| 37 | Shore Club | 1901 Collins Avenue | `shore_club` | 590909936 | 67 x 131, h ? | - |
| 38 | Nautilus | 1825 Collins Avenue | `nautilus` | 590909927 | 28 x 97, h ? | - |
| 39 | Colony Theatre | 1040 Lincoln Road | `colony_theatre` | 589360337 | 21 x 35, h ? | - |
| 40 | Lincoln Theatre | 541 Lincoln Road | `lincoln_theatre` | 120105957 | 36 x 46, h 4 floors | - |
| 41 | The Gabriel (Park Central annex) | 650 Ocean Drive | `gabriel` | 255394360 | 13 x 38, h ? | - |
| 42 | Majestic Hotel | 660 Ocean Drive | `majestic` | 255394287 | 14 x 39, h ? | - |
| 43 | Heathcote | 626 Ocean Drive | `heathcote` | 255394200 | 12 x 19, h 3 floors | - |
| 44 | Beach Park Hotel | 600 Ocean Drive | `beach_park` | 380861919 | 31 x 43, h ? | - |
| 45 | Wet Willie's | 760 Ocean Drive | `wet_willies` | 1178292583 | 14 x 39, h ? | - |
| 46 | Shore Park Hotel | 820 Ocean Drive | `shore_park` | 380861937 | 13 x 39, h ? | - |
| 47 | Casa Grande | 834 Ocean Drive | `casa_grande` | 380861904 | 28 x 38, h ? | - |
| 48 | Netherland | 1330 Ocean Drive | `netherland` | 380861921 | 23 x 38, h ? | - |
| 49 | Penguin Hotel | 1420 Ocean Drive | `penguin` | 380861905 | 13 x 39, h ? | - |
| 50 | Marriott Pulse (Ocean Drive) | 1410 Ocean Drive | `pulse` | 380861906 | 28 x 38, h ? | - |
| 51 | Ocean Plaza | 1430 Ocean Drive | `ocean_plaza` | 380861935 | 13 x 39, h ? | - |
| 52 | Gale / Regent | 1690 Collins Avenue | `gale` | 207940948 | 21 x 66, h ? | - |
| 53 | Albion Hotel | 1650 James Avenue | `albion` | 276999175 | 45 x 59, h ? | - |
| 54 | Royal Palm | 1545 Collins Avenue | `royal_palm` | 917283053 | 41 x 146, h ? | - |
| 55 | The Tony (Tiffany) | 801 Collins Avenue | `tony` | 435578344 | 26 x 41, h 19.1 | - |
| 56 | Hotel of South Beach / Shelley | 844 Collins Avenue | `shelley` | 255394175 | 13 x 40, h 13.5 | - |
| 57 | The Kent | 1131 Collins Avenue | `kent` | 640953799 | 16 x 41, h 14.3 | - |
| 58 | Fairwind | 1000 Collins Avenue | `fairwind` | 255402267 | 12 x 41, h ? | - |
| 59 | Whitelaw | 808 Collins Avenue | `whitelaw` | 255394219 | 12 x 41, h ? | - |
| 60 | Chesterfield | 855 Collins Avenue | `chesterfield` | 255394242 | 13 x 42, h ? | - |
| 61 | Sherbrooke | 901 Collins Avenue | `sherbrooke` | 435236734 | 14 x 41, h 16.3 | - |
| 62 | Blue Moon | 944 Collins Avenue | `blue_moon` | 435587482 | 28 x 41, h 19.1 | - |
| 63 | Haddon Hall | 1500 Collins Avenue | `haddon_hall` | 435583521 | 39 x 49, h 23.5 | - |
| 64 | Marseilles | 1741 Collins Avenue | `marseilles` | 255437899 | 13 x 74, h ? | - |
| 65 | Dorset | 1720 Collins Avenue | `dorset` | 381126191 | 28 x 32, h ? | - |
| 66 | The Catalina | 1732 Collins Avenue | `catalina` | 288310687 | 29 x 39, h ? | - |
| 67 | Redbury | 1776 Collins Avenue | `redbury` | 381126195 | 28 x 55, h ? | - |
| 68 | Claremont | 1700 Collins Avenue | `claremont` | 381126194 | 28 x 36, h ? | - |
| 69 | South Seas | 1751 Collins Avenue | `south_seas` | 263592318 | 15 x 98, h ? | - |
| 70 | Richmond | 1757 Collins Avenue | `richmond` | 263592317 | 15 x 96, h ? | - |
| 71 | Greystone | 1920 Collins Avenue | `greystone` | 381126193 | 17 x 42, h 4 floors | - |
| 72 | Berkeley Shore | 1610 Collins Avenue | `berkeley_shore` | 435733155 | 18 x 49, h 14.0 | - |
| 73 | Jewish Museum of Florida | 301 Washington Avenue | `jewish_museum` | 435731605 | 29 x 34, h 13.5 | - |
| 74 | Temple Emanu-El | 1701 Washington Avenue | `emanu_el` | 435238971 | 71 x 74, h 32.2 | - |
| 75 | Miami Beach Community Church | 1620 Drexel Avenue | `community_church` | 255427150 | 18 x 31, h ? | - |
| 76 | Hotel Astor | 956 Washington Avenue | `astor` | 435237864 | 28 x 36, h 16.1 | - |
| 77 | Kenmore Village | 1050 Washington Avenue | `kenmore` | 435568987 | 25 x 36, h 18.6 | - |
| 78 | The Goodtime Hotel | 601 Washington Avenue | `goodtime` | 435575285 | 38 x 166, h 11.6 | - |
| 79 | Moxy | 915 Washington Avenue | `moxy` | 919072632 | 23 x 30, h ? | - |
| 80 | Miami City Ballet | 2200 Liberty Avenue | `city_ballet` | 435567152 | 36 x 84, h 16.4 | - |
| 81 | Regional Library | 227 22nd Street | `library` | 435728599 | 42 x 71, h 16.6 | - |
| 82 | Convention Center | 1901 Convention Center Drive | `convention_center` | 76689875 | 266 x 410, h ? | - |
| 83 | Puerto Sagua | 700 Collins Avenue | `puerto_sagua` | 255394306 | 15 x 16, h ? | - |
| 84 | The Century | 140 Ocean Drive | `century` | 380861945 | 13 x 32, h ? | - |
| 85 | Barbizon | 530 Ocean Drive | `barbizon` | 380861943 | 29 x 44, h ? | - |
| 86 | The Fritz | 524 Ocean Drive | `fritz` | 380861949 | 12 x 37, h ? | - |
| 87 | Bentley South Beach | 510 Ocean Drive | `bentley` | 567675306 | 37 x 44, h ? | - |
| 88 | Ocean Five | 436 Ocean Drive | `ocean_five` | 380861916 | 13 x 32, h ? | - |
| 89 | The Balfour | 350 Ocean Drive | `balfour` | 263075233 | 28 x 32, h 3 floors | - |
| 90 | South Pointe Tower | 400 South Pointe Drive | `south_pointe_tower` | 263002505 | 23 x 71, h 95.3 | - |
| 91 | Apogee | 800 South Pointe Drive | `apogee` | 117915448 | 34 x 77, h 86.1 | - |
| 92 | Murano at Portofino | 1000 South Pointe Drive | `murano` | 237435613 | 40 x 81, h 37 floors | - |
| 93 | Murano Grande | 400 Alton Road | `murano_grande` | 117915438 | 40 x 96, h 127 m | - |
| 94 | ICON South Beach | 450 Alton Road | `icon` | 481648934 | 75 x 89, h ? | - |
| 95 | Mondrian | 1100 West Avenue | `mondrian` | 262990050 | 60 x 83, h 17 floors | - |
| 96 | Five Park | 501 West Avenue | `five_park` | 1180320017 | 67 x 105, h ? | - |
| 97 | The Abbey | 300 21st Street | `abbey` | 435540119 | 21 x 34, h 20.5 | - |
| 98 | Townhouse | 150 20th Street | `townhouse` | 268373081 | 33 x 43, h ? | - |
| 99 | Greenview | 1671 Washington Avenue | `greenview` | 255427145 | 14 x 39, h ? | - |
| 100 | Cadet Hotel | 1701 James Avenue | `cadet` | 435731596 | 27 x 32, h 10.4 | - |
| 101 | Aqua Hotel | 1530 Collins Avenue | `aqua` | 435845136 | 29 x 56, h 17.5 | - |
| 102 | Parisian | 1510 Collins Avenue | `parisian` | 433295494 | 12 x 48, h 13 | - |
