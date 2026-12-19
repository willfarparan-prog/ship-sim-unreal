# The sea's look: targets and how to check it

The game's sea set beside photographs of the real open ocean. The plan has five
phases: 0 references, 1 the surface, 2 foam as bubbles, 3 sky and lighting,
4 storm and spray. Phases 0 and 1 are done (December 2026).

## Checking it

`Tools/sea/shots.sh <label> <sea 0-3> <deck|down|low|sun> [hour] [flags]` takes
two pictures of open water 9 km off South Beach, with nothing else in view:

| view | camera | to set beside |
|---|---|---|
| deck | 25 m up, 22 degrees down, away from the sun | a photo from a ship's deck |
| down | 30 m up, 35 degrees down, away from the sun | foam seen from above |
| low | 4 m up, 6 degrees down | a small boat's view |
| sun | as deck, toward the sun | the glitter |

Pictures go to `Saved/SeaLook/<label>/`. The user's reference photographs are
kept in `Saved/SeaLook/reference/` (not in git): `moderate-overcast` (a
moderate sea under bright overcast) and `gale-foam` (a gale, looking down on
streaky foam). Flags that help:
- `-ShipQuality=<low|medium|high|ultra>`: a whole preset.
- `-ShipWater=<level>`: the water's quality alone.
- `-ShipClouds=<0..1>`: cloud cover in fixed weather. Both photographs are overcast.
- `-ShipLiveRipples=0`: the old still ripple square, to time the live one.
- `-ShipWaterTune`, `-ShipWaterDebug`, `-ShipFoamDebug`: see the README.

The quality presets: Low and Medium are tuned for the fanless MacBook Air at
60 fps. High and Ultra may assume a stronger graphics card; on the Air, Ultra
runs at about 29 fps, which is enough to judge how it looks.

## Targets by Beaufort force

What the sea should show at each force, in plain terms after the WMO's
descriptions, with whitecap cover from Monahan and O'Muircheartaigh
(3.84e-6 U^3.41, with U the wind in m/s at 10 m). The game's four sea states
are marked.

| force (kt) | game | the look | whitecap cover |
|---|---|---|---|
| 2 (4-6) | Calm, 4 kt | small wavelets, glassy crests, none breaking | 0 |
| 3 (7-10) | | large wavelets, a crest breaking here and there | about 0.1 % |
| 4 (11-16) | | small waves growing longer, whitecaps fairly often | about 0.4 % |
| 5 (17-21) | Moderate, 18 kt | moderate waves, many whitecaps, a little spray | about 0.8 % |
| 6 (22-27) | | big waves forming, white crests everywhere, some spray | about 2 % |
| 7 (28-33) | Rough, 30 kt | the sea heaps up; foam from breaking crests starts to blow downwind in streaks | about 4 % |
| 8 (34-40) | | longer, higher waves; crest edges tear off as spray; foam in clear streaks | about 8 % |
| 9 (41-47) | | high waves, dense foam streaks, crests tumble; spray starts to cut visibility | about 14 % |
| 10 (48-55) | Storm, 50 kt | very high waves with overhanging crests; the sea looks white; visibility down | about 25 % |

Whitecap cover counts the white of fresh foam and old foam together. Most of
it is old foam (stage B): lacier, greyer and longer-lived than the breaking
crest (stage A). Under all the foam lies a bubble cloud. It makes the water
paler and turquoise round fresh foam, and it lasts longer than the white on
top (Phase 2).

## What the photographs show (the targets for each phase)

Measured in bands down the picture (mean colour, and the spread of brightness
that shows the waves):
- **Moderate, overcast**: the water is a grey teal, about (75-90, 125-135,
  135-147) in sRGB down to the near field. Brightness spread 32-47: lit faces
  stand clearly against dark troughs. A few small, broken whitecaps lie along
  the crests.
- **Gale**: slate blue, (60-75, 105-122, 135-154). Foam lies on the front of
  each crest and trails downwind as marbled lace. Paler bubbly water covers
  big areas, and the water glows turquoise under fresh foam.

## Found in Phase 0

- **The storm looked calmer than the rough sea.** Its waves were really
  10.8 m high, but all three FFT tiles were sized from the 580 m swell, so the
  smallest was 120 m across. The chop shorter than 1.2 m was gone, and the
  squeeze that makes whitecaps was 3 m a texel, so storm foam came out as
  blocks. Now the two smaller tiles stop at 300 m and 45 m
  (`SimCore/FftSea`). Calm, moderate and rough seas are unchanged.
- **An overcast sky makes the sea darker, not paler.** The game's clouds dim
  the sky light. A real overcast is a bright grey dome that turns the sea
  silver-grey. The fix is Phase 3; the water's own colour was tuned for a
  clear sky.
- **Foam comes out as flat blobs with hard, smooth outlines.** Some are nearly
  rectangular where the foam map's cells show. That is Phase 2.

## Done in Phase 1

- **Sun glitter** follows the sea's own slope statistics (Cox and Munk, as in
  Bruneton, Neyret and Holzschuch 2010). There is a smooth lobe only where
  facets finer than a pixel can turn the sun toward the eye. Near the camera
  it breaks into flashes: as many as the facets catching the sun in each
  pixel, each brighter the rarer they are. Far off it becomes a sheen again.
  It used to be dots up to 14 times as bright over the whole sea.
- **Gusts (cat's paws).** Moving patches tens to hundreds of metres across
  roughen the ripples more or less, blown downwind at about the wind's speed.
  They are strongest in light air.
- **Live ripples.** The 220 small waves are drawn on the graphics card each
  frame (`M_Ripple`, `Tools/unreal/ripple.hlsl`), each at its own speed with
  surface tension for the shortest. They used to be a still square sliding as
  a block. Below Ultra the two sizes are drawn on alternate frames. On the Air
  at Medium that costs about 0.2 ms to draw and up to 1 ms of GPU time in all.
  The frame rate did not change (two runs each way, `Tools/perf/bench.sh`).
- **Water colour** is bluer and brighter: open water leans blue, not cyan. The
  glow through crests facing the sun is fainter, because stronger it showed as
  green blotches.
- **Water quality** (the Graphics page's new Water row): a finer mesh on High
  and Ultra (0.75 m and 0.5 m rings at the middle, 384 and 512 points round),
  and bigger ripple targets.

## Done in Phase 2: foam as bubbles

The README's **Foam** section describes how it works now. What changed, and
what was learned on the way:

- **The storm hardly broke because of a bug.** The water material kept the
  shelter curve (each wave tile's share of the sea against shelter) from the
  first sea it drew. A storm started after the 18 knot sea was drawn with the
  18 knot sea's curve, which made its short waves about three times too gentle.
  The curve, the wave textures and the measured threshold are now keyed to the
  spectrum and snapshot objects themselves. Keying them to numbers failed
  because each sea counts its own, so another sea could have the same number.
- **The breaking threshold is measured.** Before, it assumed a normal spread of
  J, which let 2 to 6 times Monahan's share break in moderate and rough seas
  and far too little in a storm (`SimCore/Whitecaps`).
- **Foam follows the waves.** No noise patches are laid over the sea. A crest
  breaks in bursts as it crosses a breaking zone, and its foam stays on the
  water behind it. The lace bunches up where a passing wave squeezes the
  surface and thins where it stretches.
- **Lace, not blobs.** The solid white "slugs" turned out to be the remembered
  foam (layer B), for two reasons:
  - Its threshold sat below most of the pattern's values, so it covered about
    85 % of the water.
  - It switched to its blurred average only a few metres from the camera, and
    when the foam was fresh that average came out solid.

  Now the threshold is the measured quantile of the lace net for the share
  wanted, so there are always holes. The net is the contours of the lumps,
  stretched down the wind.
- **The texture is made in C++, not baked in Blender.** It has to tile exactly
  and pack four patterns into one texture, and it is generated in about a
  quarter of a second at start-up.
- **Cost:** about 0.2 ms more GPU time a frame on the Air. Alternating runs
  with the old shader (rough sea, uncapped) showed no change in frame rate.
- **White in the deck view:**

  | Sea | Game | Monahan's cover |
  |---|---|---|
  | Moderate (18 kt) | 0.2 % | 0.8 % |
  | Rough (30 kt) | 4 % | 4.3 % |
  | Storm (50 kt) | 15 % | 25 % |

  A storm in photographs looks about that white, because the old foam's film
  is thin.

## Done in Phase 3: clouds in the sky, the water and the light

The README's **Clouds** passage describes how it works now. What changed, and
what was learned on the way:

- **Under an overcast the sea had gone navy.** The water reflected the clear
  sky's blue whatever the cover. Now the sky light captures the cloud, and the
  water comes out a silver grey with the photograph's soft contrast.
- **Rough water's Fresnel.** Toward the horizon the sea reflects much less than
  a flat mirror would, because its facets lean every way (Bruneton, Neyret and
  Holzschuch 2010). Without that the far sea came out whiter than the sky
  above it.
- **Flat clouds looked cut out of paper.** High and ultra now draw Unreal's
  volumetric clouds, shaped by the same map. The flat layer stays for the Air.
- **Blotches in the reflection had three causes:**
  - Blurring the map before deciding what is cloud thresholded the blur. The
    map now stores each value's square too, so a blurred look knows how widely
    the values spread and softens to match.
  - Rays leaving nearly level fell off the cloud layer onto the plain sky. They
    run into the next wave, which mirrors higher up, so they are lifted.
  - The captured sky already held the clouds, sharp, and the map's clouds were
    laid over it a second time. Now only a broad average of the capture is used,
    with the clouds' share taken out.

  Also, a face that mirrors the next wave darkened too sharply, drawing
  hard-edged dark patches; it is softer now.
- **A band along the horizon under the 3D clouds** was the haze stopping at
  60 km (it was cut off there so clear air would not darken the sky). The cut
  now lies past the farthest cloud, and under cloud the haze is lit grey, so it
  matches the pale sky at the horizon under any cover.
- **Single Layer Water was tried** against the unlit water, by the speedboat and
  out at sea. It did not mirror the boat (screen-space reflections miss at such
  low angles) and its waves looked more like plastic. It would also lose the
  foam and sky work, so the unlit water stays.
- **Against the moderate overcast photograph** the sky and the water's grey are
  right, but the photograph's water is still more teal and its waves stand out
  more. That is the surface's colour and the waves' contrast, not the clouds.
- **Cost on the Air** (chase view, uncapped, two alternating pairs): the
  volumetric clouds take 15.8 to 17.4 ms of GPU time a frame (38.5 to 35.3
  fps). That is why low and medium keep the flat layer; it costs too little to
  measure. The rest of Phase 3 (the reflection, the shadows) runs on both.

## Done in Phase 4: the storm

Compared with the gale photograph (`Tools/sea` shots at deck and low height,
measured band by band with the foam left out):

- **The storm water was too grey and too flat.** The photograph's water runs
  from rgb (73, 122, 154) near the horizon to (43, 86, 113) close by, with a
  brightness spread of 23 to 41; the game's ran from (137, 145, 153) to
  (67, 93, 111) with a spread of 11 to 22. Two causes: the grey cloud base was
  mirrored at nearly full strength, and the water's own colour gave the big
  waves no relief. Now a heavy overcast is mirrored at half strength
  (`ocean_colour.hlsl`, `cloudCol`), the thin tops of big waves turned toward
  you glow blue-green in the sky's light, and the troughs between big waves
  lie darker. The spread close by is now about 23 to 25, as in the photograph;
  the far bands are still paler than it.
- **Spindrift** (`Game/ShipSpindrift`, `Tools/unreal/spindrift.hlsl`): from
  force 7 the wind tears spray off breaking crests and carries it down the wind,
  low over the water. (Puffs that rose metres and swelled looked like vape
  clouds to the user; it now skims within a metre or two, in thin streaks
  a few metres long.) It is drawn wholly on the graphics card: one quad for each
  cell of a grid fixed to the sea round the camera, puffing now and then from
  a random spot, shown only where the foam map says a crest broke in the last
  second or two. Each streak lengthens and lifts a little as it blows away,
  broken up by noise. Out to about 380 m round the camera on high (128 x 128
  cells of 6 m), 480 m on ultra, 250 m on medium, none on low. The CPU spindrift
  (`FShipSession::Spindrift`, drops within 145 m) stays for the close spray.
- **Storm foam in streaks**: the foam a crest leaves covered too much of the
  water in a gale. From about 38 kt it now covers about two thirds as much,
  and the wind combs it into streaks about five times as long as they are
  wide (`ocean_colour.hlsl`, `gale`). Tried from force 7 as well, the rough
  sea looked too streaky to the user, so calm, moderate and rough seas are as
  they were.
- **Sharper crests**: in a gale the face of a crest down the wind is steeper
  and its back gentler (wind-sea asymmetry). This is only in the shading
  (`ocean_normal.hlsl`): the boats still float on the even waves the physics
  shares.
- **Spray haze**: a second, low fog layer, some metres deep, thickens from
  34 kt to a storm (`ShipWeather.cpp`, `SetSecondFogDensity`).
- **The overcast sky** is brighter toward the sun and overhead, as the CIE
  overcast sky is (`clouds.hlsl`).
- **Cost on the Air** (storm, water quality High, uncapped, alternating runs):
  the spindrift adds about 0.15 ms of GPU time (16.6 to 16.8 ms); the frame
  rate stays at 35 to 36 fps. `-ShipSpindrift=0` turns it off for such tests.

Still to come: breaking crests are still the shape of the squeezed patch,
with no plunging lip, and the spray is not lit by the sun from behind.

## Kelvin wakes (W1 and W2)

The wake simulation made the right waves, but they hardly showed. Measured
across the track (a probe on `SimCore/WakeSim`): the yacht at 17 kt left
0.37 m waves 50 m back, nothing past the patch's edge 180 m back; the planing
speedboat at 74 kt only 2 to 3 cm. With only the sky's reflection drawn
(`-ShipWaterDebug=1`) the feathered V was plain behind the yacht, so it was the
shading that hid it: seen from above, the water's own colour did not change
with the slope.

- **The water's colour now follows the light on each facet**
  (`ocean_colour.hlsl`, `lightIn`: the sun's N.L for two thirds of it), so
  wave faces turned to the sun are lighter, and a wake's crests show from any
  height. In a moderate sea (`water.py`, deck view, no clouds) the near water
  is a little lighter, (16, 72, 100) against (10, 65, 92), with a bit more
  contrast between facets (spread 9.5 against 5.6 before); still to be set
  side by side with the moderate photograph.
- **A planing hull** presses only with its after part, as a wedge about three
  times her draft at rest (`WakeSim.cpp`, `plane`), not a fraction of her
  displacement: the speedboat's waves at 74 kt grew from 2 to 3 cm to 3 to 5 cm.
  They stay small: at that speed her transverse waves would be over 900 m long,
  so what shows is the diverging waves and the foam.
- **Every boat's wake** runs on two grids on the graphics card
  (`Game/ShipWakeField`, see the README): the traffic ships leave V-wakes and
  foam trails as your boat does, the wakes cross and add up, and they run on to
  the coarse grid's edge, about 800 m off. The 9 x 9 wave kernel is the CPU's
  four separable terms multiplied out; it is fully symmetric, so the shader
  keeps 15 weights. Two bugs on the way: a material's emissive is clipped at
  zero unless it allows negative values (every trough was lost), and grids
  centred on the camera left the boat at their edge in a high chase view.
- **Cost on the Air** (yacht, High, uncapped, three alternating pairs): the
  canvas draws went from 0.7 to 1.7 ms of GPU, the whole frame from about 13.8
  to 15.0 ms; the game thread spends 0.05 ms on it.

- **The wake's foam came out in square blocks** 2 to 4 m across, lined up with
  the map. The foam itself was smooth (`-ShipWaterDebug=5` draws the wake's
  foam, bubbles and boil as red, green and blue); the blocks came from the
  position its lace patterns are laid on, which runs to 8 km and which the
  water material kept in half floats, to the nearest 2 to 4 m. `M_Ocean` now
  works in full 32-bit floats (`float_precision_mode`): about 0.05 ms more in
  the base pass on the Air, and the open sea measures the same as before at
  either precision. The wake foam's noise layers are also turned to different
  angles and cut more softly, so no square grid shows through.
- **The sea under cloud came out slate grey and dark.** There is no rough-sea
  photograph, so the rough sea (cloud 0.7) was set beside both overcast ones.
  Near the camera it was (36, 48, 58) where they are about (31-60, 79-109,
  89-128). Taken apart with `-ShipWaterDebug`: under cloud the water's own
  colour fell to (3, 27, 40) while the grey cloud it mirrors stayed bright
  (about 178), so even the 2 % the water reflects straight down greyed it.
  Two changes, both only under cloud:
  - the water and its foam are lit at least as brightly as the cloud base
    they mirror (`ocean_colour.hlsl`, `Ambient`), not only by the sky light's
    broad average, which under broken cloud is far dimmer;
  - the exposure opens up by day as a camera or the eye would, up to 0.6 of a
    stop under broken-to-full cloud and half that under a storm's heavy sky,
    which should stay dark as the gale photograph is (`ShipWeather.cpp`,
    `-ShipOvercast=<stops>` to try others).
  Near the camera, rough is now (48, 71, 91), a moderate sea under cloud
  (47, 74, 95), and the storm (56, 84, 104) against the gale photograph's
  (43, 86, 113). Under a clear sky nothing changes (measured the same).
- **Still flatter than the photographs:** the spread of brightness between
  facets was 10 to 20 in every sea state, under cloud or not, where both
  photographs show 23 to 41. See "Contrast and the open ocean's colour" below.

## Long wakes (W3 and W4)

Photographs (`Saved/SeaLook/reference/wakes`, licences in `list.txt`): from a
ferry's stern deck (Marcin Sochacki, CC BY-SA 4.0) the wake is white foam near
the ship, then a green-turquoise band with lace in it about 1.5 times as bright
as the sea beside it, then a paler streak 10 to 15 % brighter that runs on to
the horizon; from a cruise ship at sunset (Rennett Stowe, CC BY 2.0) a foam band
narrowing to the horizon; from the air (US Navy, public domain) a carrier's
wake trailing away as a smooth, lighter band. Before, every wake ended within
half a minute of foam: about 250 m behind a yacht at 17 kt.

What lasts behind a ship, and what it is made of:
- **Large bubbles**, driven down by the screws and the hull, rise out within a
  minute or so: the milky turquoise just astern.
- **Fine bubbles** stay down for minutes (acoustic measurements of ships'
  bubble wakes, Trevorrow et al. 1994: 5 to 15 minutes): the paler band.
- **The slick**: the turbulence brings the surface film up, and it damps the
  ripples. In radar images ships' wakes are 3 to 6 dB darker (the ripples'
  slopes about half) for tens of minutes in light winds, less in strong. The
  water draws it as 0.8 of a full Cox and Munk slick (the ripples' slope
  variance down to 0.4 of the clean sea's), lasting 30 minutes at no wind,
  15 at 6 m/s and 6 at 12 m/s.

They run on a third grid (`Game/ShipWakeField`, `wake_scar.hlsl`, 5 m cells,
3.8 to 7.7 km across by water quality), stepped four times a second: each boat
adds to the strip her stern has crossed since the last step, as much as her
screws churn; each amount fades at its own rate and spreads sideways at
0.15 m2/s. The water adds the bubbles to the wake's bubble cloud and the slick
to its ripple damping.

Measured, the yacht at full speed after four minutes (`wake.sh`, sped up four
times with `-ExecCmds="slomo 4"`), camera ahead of her looking back over her,
low: the wake's brightness against the sea beside it, row by row (the slick's
line found in the slopes debug, `-ShipWaterDebug=6`):

| | near (under 300 m) | middle | far, by the horizon |
|---|---|---|---|
| ferry photograph | foam, about 2x | 1.5x | 1.10 to 1.15x |
| yacht, before | foam to 250 m | nothing | nothing |
| yacht, now | 1.14 to 1.23x | 1.05 to 1.10x | 1.00 to 1.03x |

From above, the yacht's wake is a pale turquoise line for the whole four
minutes, about 2 km. The ferry is three times her beam and her wake its width;
by the horizon a yacht's narrow strip is a pixel or two.

A bug on the way: the wake grids restart after a jump in time (over a second
between frames); sped up for the tests, the hitch as a picture is taken counted
as one, and the long wake was wiped just before every picture. A pause now
stops the long wake's clock instead (a jump to a new place still clears it, as
its grid jumps too).

Cost (yacht, High, uncapped, two alternating pairs): 15.0 and 19.6 ms of GPU a
frame with it, 15.9 and 19.6 without: within the noise. Parity: 13 of 17, the
same four failing as before.

Still to do: foam lasts half a minute (`kFoamLife`) where the ferry's lace runs
on for perhaps a minute or two; the breaking crests along a big ship's wake
edges are not drawn.

## Contrast and the open ocean's colour

The aim is the open ocean from a cruise ship's deck: deep navy water, lit only
by the sky it mirrors on the wave tops, with whitecaps and foam. Only causes
with a physical reason were kept; nothing was steepened or brightened just to
add contrast. New references (Saved/SeaLook/reference, sources in SOURCES.txt):
Atlantic Ocean from a cruise ship to the Bahamas (Wikimedia Commons) and NOAA's
Beaufort-scale photographs, taken from ships (Force 2, 5, 7 and 10 match calm,
moderate, rough and storm).

Where the flatness came from (debug views 1 to 3 and 6, five bands each):

- **Not the ripples, not the reflection's lift.** Ripples from 0 to 4 times and
  the lift at 0 moved the spread by 1 or 2 at most.
- **The "next wave" darkening.** Faces reflecting anything below 17 degrees above
  the flat were darkened as if they mirrored the next wave. Those are the faces
  turned away from you, the ones with the most Fresnel, so the darkening cancelled
  the very contrast the Fresnel makes. A ray a little below the flat meets the
  next wave at a glancing angle and is mostly reflected again, up to the sky; only
  steep ones meet a wave face head on and show its dark water. Now the darkening
  runs from 20 degrees below the flat (all) to 3 below (none).
- **The chop too gentle for the wind.** The FFT tiles carried 33 % of Cox and
  Munk's slope variance in a moderate sea, 16 % rough and 8 % in a storm (the
  Pierson-Moskowitz tail doesn't grow with the wind, and the big seas are scaled
  down). The ripples carry 60 %, so the tiles should carry 40 %: the two chop
  tiles are now drawn steeper by the square root of the shortfall, x1.12
  moderate, x1.66 rough, x1.84 storm (wind capped at 15 m/s, where Cox and Munk
  stopped measuring; at most x2). Shading only: boats float on the waves as they
  are.
- **The water's own colour.** Clear open ocean gives back about 3 % of the blue
  light, 0.5 % of the green and almost none of the red. Ours gave back four
  times the green and ten times the red for its blue: a grey teal (27, 72, 96)
  near the ship where the cruise photograph shows navy (3, 28, 114), twice as
  bright, so the reflections on the faces were washed into it. The open-ocean
  colours now follow those ratios at the same blue; the bay's silt (murk) is
  unchanged.

Results, deck view, moderate sea, brightness spread by band (far to near):

| | spread | nearest band |
|---|---|---|
| before, under no cloud | 13.6 / 12.8 / 16.0 / 10.2 / 9.1 | (27, 72, 96) |
| now, no cloud | 17.0 / 23.5 / 24.8 / 15.4 / 12.5 | (5, 28, 98) |
| cruise photograph | 38.5 / 24.7 / 23.6 / 18.9 / 14.7 | (3, 28, 114) |
| now, cloud 0.7 | 17.9 / 23.9 / 24.6 / 17.8 / 14.0 | (40, 49, 94) |
| now, rough, cloud 0.7 | 19.0 / 27.5 / 23.1 / 31.9 / 18.4 | (41, 48, 84) |
| now, storm, cloud 0.9 | 26.4 / 30.6 / 38.7 / 44.2 / 28.7 | (55, 66, 110) |

Still off:

- **The far sea under a clear sky was half as bright as the photograph's** (71
  against 146 just below the horizon): see "The far sea" below.
- **Under cloud the far sea is too bright and grey**, against the Beaufort
  photographs. Their colours are old film, so this one is less certain.
- **The default fair weather has a good deal of cloud**, so the sea mirrors
  grey and reads slightly lavender far off; with no cloud it is the cruise
  photographs' blue.

Still to come: the traffic's foam is one broad band at first; the grids do
not yet lift or tilt boats other than by your own boat's simulation.

## The far sea

Under a clear sky the far sea was 0.14 as bright as the sky just above the
horizon, where both cruise photographs show 0.35 to 0.38. The sky light's
capture was not the cause: sampled sharp 2 degrees up it is (185, 197, 196)
against the drawn sky's (200, 207, 203), and blurred as the water blurs it,
(166, 181, 182). Where the reflection pointed was: the far sea mirrored sky 15
to 30 degrees up (debug views of the reflection's height, in bands), three
times darker than the haze low down.

- **The reflection's lift** (WaterTune.y, 0.45 times the roughness squared) was
  a workaround from before the blur was capped, for the black lower half
  bleeding in. At the cap it no longer does, so the lift is now 0.
- **The slope finer than the pixel was counted twice** (`2 * lost`, where
  `lost` already holds both axes). Far off, where every slope is finer than
  the pixel, that made 1.6 times Cox and Munk's whole variance; now it comes to
  exactly theirs. Less of it leans the far reflection less and flattens the
  far Fresnel less. (The sun's glitter is narrower for it; it still looks right
  from the sun view.)

Far sea against the sky above the horizon: 0.14 became 0.25 (the sea a little
farther in, 0.12 to 0.19; the photographs 0.30 to 0.38), far band 71 to 96 (the
photograph 146), and the brightness spread
by band (far to near) 23.7 / 28.9 / 27.2 / 17.1 / 13.3 against the
photograph's 38.5 / 24.7 / 23.6 / 18.9 / 14.7.

What was left was the sky itself (see "The sky" below).

## The sky

Measured from the sky light's capture (the sky the water mirrors, the same as
the drawn sky within a tenth): ten elevations a picture, three azimuths, and
six columns of known brightness to undo the tone map, so the numbers are
linear. Against the CIE standard clear sky (ISO 15469 type 12) for our sun at
14:00 (56 degrees up), brightness against the horizon's:

| away from the sun | 5 | 10 | 20 | 30 | 60 | 88 degrees |
|---|---|---|---|---|---|---|
| engine's air (aerosol 0.005) | 0.85 | 0.60 | 0.36 | 0.25 | 0.17 | 0.19 |
| now (0.10, Angstrom 0.8, asymmetry 0.7) | 1.10 | 0.95 | 0.67 | 0.52 | 0.42 | 0.68 |
| CIE clear sky | 0.96 | 0.81 | 0.57 | 0.44 | 0.40 | 0.72 |

Toward the sun the glare 4 degrees from it was 4.1 times the horizon with the
engine's grey aerosol at asymmetry 0.8 (at 0.07); at 0.7 and bluer it is 1.6,
the CIE sky's 1.8. Near the horizon the sky's colour, blue against red 1.22 and
green against red 1.13, is the cruise photograph's 1.22 and 1.10 (the engine's
air was bluer there, 1.45 and 1.27). The horizon is now a pale, slightly warm
white (about 6000 K), within what clear-sky measurements give looking away from
a high sun; the photograph's is bluer, as cameras often make it.

The aerosol's optical depth follows the weather's haze visibility (3 / V less
clean air's 0.0136 a km, over 1.2 km, between 0.03 and 0.6), and the height fog
now carries only the fog and the rain, so the haze is not counted twice. The
skyline 4 km off reads as before.

Far sea, clear sky, moderate sea, deck view: far band 96 to 108, brightness
spread 22.8 / 27.8 / 26.8 / 16.9 / 13.9 (the photograph 38.5 / 24.7 / 23.6 /
18.9 / 14.7), and the sea toward the horizon is the haze's pale blue-grey over
navy.

In sea fog the water seemed to stay navy out to the horizon. The fog does reach
it (the engine fogs the opaque water from depth like anything else); most of a
deck view is water within 300 m, where a few kilometres of fog keeps most of the
contrast. Two real errors were fixed: the engine fades by 2 to the minus
density times distance, not e, so the fog was 1.44 times too thin (now divided
by ln 2, the storm spray's too); and the sun on the water now dims through the
fog layer (about 0.6 through 4 km of fog with the sun 25 degrees up), which
also takes the glitter out. The water near the ship is still a fairly
saturated blue in fog, its colour being set from clear-sky photographs.
