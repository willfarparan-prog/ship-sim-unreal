// The light leaving the water toward the eye: the sea, whitecaps and the
// foam, bubbles and boils of the boat's wake.
struct FNoise
{
	float Hash(float2 p)
	{
		p -= 256.0 * floor(p / 256.0);
		float3 p3 = frac(float3(p.xyx) * 0.1031);
		p3 += dot(p3, p3.yzx + 33.33);
		return frac((p3.x + p3.y) * p3.z);
	}
	float Value(float2 p)
	{
		float2 i = floor(p), f = frac(p);
		f = f * f * (3 - 2 * f);
		return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), f.x), lerp(Hash(i + float2(0, 1)), Hash(i + 1), f.x), f.y);
	}
	float2 Hash2(float2 p)
	{
		p -= 1024.0 * floor(p / 1024.0);
		float3 p3 = frac(float3(p.xyx) * float3(0.1031, 0.1030, 0.0973));
		p3 += dot(p3, p3.yzx + 33.33);
		return frac((p3.xx + p3.yz) * p3.zy);
	}
	float4 Cells(float2 p, float t)
	{
		float2 i = floor(p), f = frac(p);
		float d1 = 8, d2 = 8;
		float2 o1 = 0;
		for (int y = -1; y <= 1; y++)
			for (int x = -1; x <= 1; x++)
			{
				float2 g = float2(x, y);
				float2 h = Hash2(i + g);
				float2 pt = g + 0.5 + 0.4 * sin(t + 6.2831 * h) - f;
				float dd = dot(pt, pt);
				if (dd < d1) { d2 = d1; d1 = dd; o1 = pt; }
				else if (dd < d2) d2 = dd;
			}
		return float4(sqrt(d1), sqrt(d2), -o1);
	}
};
FNoise noise;

float2 sim = float2(Origin.x + P.y, Origin.y - P.x);
float2 duv = (sim - DepthBox.xy) / DepthBox.zw;
float depth = 400, murk = 0;
if (all(duv > 0) && all(duv < 1))
{
	float4 dm = Depth.SampleLevel(DepthSampler, duv, 0);
	depth = dm.r;
	murk = dm.g;
}
// Off the beaches the sea bed shelves up to the sand (surf.hlsl): the survey's
// grid is far too coarse to show it.
float gridDepth = depth;
float3 fld = shoreSurf.Field(Near, NearSampler, NearBox, Shore, ShoreSampler, ShoreBox, sim);
if (fld.y > 0.001 && fld.x < 1000) depth = shoreSurf.Bed(fld.x, fld.y, depth);
float fw = max(max(length(ddx(P)), length(ddy(P))), 1e-3); // metres a pixel covers

float3 L = normalize(SunDirection.xyz);
// The cloud layer (clouds.hlsl). Its shadow crossing the sea takes the sun
// off the water here, glitter and all, and the clouds show in the water's
// reflection, blurred as much as the sky is by the roughness.
SunColour.rgb *= cloudLayer.Shade(Clouds, CloudsSampler, WPos, L, CloudP);
if (R.z > 0 && CloudP.w > 0)
{
	// Rays that leave level run into other waves, which mirror the sky higher up.
	float3 Rc = normalize(float3(R.xy, sqrt(R.z * R.z + 0.02)));
	float reach = cloudLayer.Reach(WPos, Rc);
	float mipR = clamp(log2(max(reach * max(0.65, 3.5 * sqrt(max(SlopeVar * 0.5, 0.0))) / (2000000.0 / 512.0), 1.0)), 0.0, 8.0);
	float4 cr = cloudLayer.Seen(Clouds, CloudsSampler, WPos, Rc, CloudP, CloudL.rgb, L, mipR);
	// The captured sky has the clouds in it already, sharp and as they stand
	// over the camera. So look at it broadly (three wide samples, kept off the
	// black lower half), take out the clouds' share, and put back the cloud
	// that stands where this water looks.
	float3 up = normalize(float3(R.xy, max(R.z, 0.0) + 0.45));
	float3 side = normalize(float3(-R.y, R.x, 0.0) + float3(1e-4, 0, 0));
	float3 broad = (MaterialExpressionSkyLightEnvMapSample(up, 0.45)
		+ MaterialExpressionSkyLightEnvMapSample(normalize(up + side * 0.55), 0.45)
		+ MaterialExpressionSkyLightEnvMapSample(normalize(up - side * 0.55), 0.45)) / 3.0;
	float cover = saturate(CloudP.z);
	// (The sky is strengthened by WaterTune.w below. A grey cloud base is mirrored
	// weaker than its brightness: the waves hide part of it from each other, and
	// set beside storm photographs the sea under it was half as contrasty.)
	float3 cloudCol = cr.rgb / max(WaterTune.w, 0.01) * lerp(0.9, 0.5, smoothstep(0.5, 0.95, cover));
	float3 blue = max((broad - cover * cloudCol) / max(1 - cover, 0.15), dot(broad, float3(0.25, 0.6, 0.15)) * float3(0.46, 0.66, 0.92));
	Sky = lerp(Sky, lerp(blue, cloudCol, cr.a), CloudP.w * smoothstep(0.03, 0.2, cover));
	// Under cloud the water (and the foam on it) is lit by the cloud base it
	// mirrors, not just by the sky light's broad average, which under broken
	// cloud is far dimmer than the overcast overhead: the sea came out slate
	// grey, darker than the grey cloud in it, where photographs keep it blue.
	Ambient = lerp(Ambient, max(Ambient, cr.rgb * 1.0), cr.a * CloudP.w * smoothstep(0.03, 0.2, cover));
}
float sunUp = smoothstep(-0.05, 0.1, L.z);
float NdV = saturate(dot(N, V));
// How much of the sky a rough sea mirrors (Bruneton, Neyret and Holzschuch
// 2010): its facets lean, so toward the horizon it is far from a flat mirror's
// all, about a third in a breeze. sg is the facets' spread of slope, one axis.
float sg = sqrt(max(SlopeVar * 0.5, 0.0));
float fresnel = 0.02 + 0.98 * pow(1 - NdV, 5 * exp(-2.69 * sg)) / (1 + 22.7 * pow(sg, 1.5));
float diffuse = saturate(dot(N, L));
float3 light = Ambient + SunColour.rgb * saturate(L.z);

float J = Squeeze.x;
float wakeFoam = WakeData.x, aer = WakeData.y, boil = WakeData.z, boilCentre = WakeData.w;
float2 wp = WakePos;

// Inside the water: deep blue, bluer still where light passes through the crests.
// Deep water sends back very little, nearly all of it blue; the bay's silt, more and greener.
// Clear open ocean (the Gulf Stream, the Bahamas, the Sargasso Sea) gives back about 3 %
// of the blue light falling on it, 0.5 % of the green and almost none of the red
// (ocean-colour measurements of oligotrophic water), so from a ship's deck it is
// navy, and the light on it is the sky it mirrors. (It was a third as blue again
// in green, and ten times the red: a grey teal beside photographs from cruise
// ships, twice as bright and with the waves' reflections washed into it.)
float3 deep = lerp(float3(0.0005, 0.005, 0.05), float3(0.012, 0.034, 0.032), murk) * WaterTune.z;
float3 scatter = lerp(float3(0.002, 0.02, 0.10), float3(0.032, 0.105, 0.078), murk) * WaterTune.z;
float toSun = saturate(dot(-V.xy, L.xy) * 0.5 + 0.5);
float crest = saturate((1 - N.z) * 6) * toSun * toSun;
// The sunlight the water takes in goes by how each face of the waves is
// turned to the sun (a face toward it gathers more, as a slope of ground
// does), so seen from above the waves' faces show light and dark: how a
// wake's V and a swell's lines are seen from a boat's deck or the air. Not all
// of it: under the surface the light spreads, which evens it out.
float3 lightIn = Ambient + SunColour.rgb * lerp(saturate(L.z), saturate(dot(N, L)), 0.65);
float3 body = lerp(deep, scatter, saturate(0.12 + 0.55 * crest + 0.2 * NdV * NdV)) * lightIn;
// The thin tops of the waves, squeezed into a crest, glow green with the
// sun behind them.
float h01 = saturate(Height / (SigHeight + 0.05) + 0.5);
float steep = saturate(1 - N.z * N.z);
float thin = h01 * h01 * (0.35 + 0.65 * smoothstep(0.02, 0.25, steep)) * (0.6 + 0.4 * saturate((1 - J) * 2));
float3 lt = normalize(L + N * 0.4);
float sss = pow(saturate(dot(V, -lt)), 3) * thin * sunUp;
// (with the sun down only the sky lights them, and that glow would show up as bright green spots)
float3 thinLight = Ambient * lerp(0.12, 1.0, sunUp) + SunColour.rgb * saturate(L.z);
body += scatter * float3(0.8, 1.25, 0.95) * (thinLight * thin * 0.3 + SunColour.rgb * sss * 0.5);
// Looking toward the sun, the tops of the waves facing you are lit through from
// behind: the clear turquoise that gives a crest its shape. Most with a low sun.
float2 vh = V.xy / max(length(V.xy), 1e-4), lh = L.xy / max(length(L.xy), 1e-4);
float against = saturate(-dot(vh, lh));
float top = smoothstep(0.6, 0.92, saturate(Height / (SigHeight + 0.05) + 0.5));
float face = smoothstep(0.01, 0.22, dot(N.xy, vh));
// (a blue-green glow, faint: stronger it showed as green blotches, like weed)
float3 clear = lerp(float3(0.016, 0.12, 0.13), float3(0.035, 0.17, 0.10), murk);
float backlit = against * against * top * face * sunUp * (1 - 0.55 * saturate(L.z));
body += clear * SunColour.rgb * backlit * 1.1;
// Under a grey sky the light comes from everywhere, and the thin top of a big
// wave turned toward you still glows blue-green with it, while the troughs
// between the big waves see less of the sky and lie darker: the waves' relief
// in a storm photograph, sun or none.
float big = smoothstep(0.6, 4.0, SigHeight);
float faceYou = smoothstep(-0.05, 0.3, dot(N.xy, vh));
body += scatter * float3(0.75, 1.2, 1.1) * Ambient * thin * faceYou * 1.4 * big;
body *= lerp(1.0, lerp(0.5, 1.15, smoothstep(0.15, 0.85, h01)), big);

// Over the shallows the sand shows through.
// (Off the beaches the open Atlantic comes right in: clear water.)
float3 K = lerp(float3(0.38, 0.060, 0.025), float3(0.60, 0.22, 0.30), murk * (1 - 0.8 * saturate(fld.y)));
float cosT = sqrt(saturate(1 - (1 - NdV * NdV) / 1.7956));
float3 through = exp(-K * max(depth, 0) * (1 + 1 / max(cosT, 0.2)));
// White carbonate sand: what makes the shallows turquoise once the water has taken the red.
float3 sandUnder = lerp(float3(0.55, 0.52, 0.42), float3(0.62, 0.62, 0.56), saturate(fld.y));
body = body * (1 - through) + sandUnder * light * through;

// Hulls under the surface show through (Game/ShipUnderwater draws the boats on
// their own, colour in RGB and depth in A), bent a little by the waves and
// fading with the light's path through the water, red first.
if (UnderOn > 0.5)
{
	float wz = PixelZ;  // cm along the view to this bit of water
	float2 ruv = ScreenUV + N.xy * (0.03 / (1 + wz * 0.0001));
	float4 under = Under.SampleLevel(UnderSampler, ruv, 0);
	if (under.a > 2e5 || under.a < wz)
	{
		ruv = ScreenUV;
		under = Under.SampleLevel(UnderSampler, ruv, 0);
	}
	if (under.a < 2e5 && under.a > wz)
	{
		float path = (under.a - wz) * 0.01;
		float3 Th = exp(-K * path * 1.6);
		body = body * (1 - Th) + under.rgb * UnderGain * Th;
	}
	// UnderOn 2 (testing): red where a hull is in the picture, green where it lies beyond this water.
	if (UnderOn > 1.5) body = float3(under.a < 2e5 ? 4 : 0, under.a > wz && under.a < 2e5 ? 4 : 0, wz < 20000 ? 2 : 0);
}

// --- Whitecaps ---
// A crest breaks where the surface is squeezed hardest (J low, the Jacobian of
// the waves' sideways motion), in stretches tens of metres long; the foam it
// throws stays on the water while the wave runs on, trailing behind it,
// thinning into lace and drawn out into streaks down the wind. Near the camera
// the foam map remembers it (FoamMap, Tools/unreal/foam_accum.hlsl: decaying
// from frame to frame, drifting and smeared along the wind); beyond it, look
// back in time at this very spot: was a crest breaking here a few seconds ago?
float2 gp = float2(P.x - Origin.w, P.y + Origin.z); // metres, fixed to the sea
float2 wd = WindDir.xy;
float along = dot(gp, wd);
float across = dot(gp, float2(-wd.y, wd.x));
// (Frequencies whose period divides 1024 m, so foam_accum.hlsl, centred elsewhere, gets the same rag.)
float rag = noise.Value(gp * 0.75) * 0.6 + noise.Value(gp * 2.25 + 9.0) * 0.4;
float thr = FoamP.x + (rag - 0.5) * FoamP.y * 3.0;
// A crest breaks in bursts, not all the way across the sea: only while it
// crosses one of the breaking zones (about half the sea, some 20 m across,
// fixed to the water and drifting slowly with JParts.w, a clock), so each
// break lasts a second or two and the foam it throws is left behind on the
// water as the crest runs on, not carried along with it.
float zone = noise.Value(gp / 16.0 + float2(JParts.w * 0.011, JParts.w * 0.007)) * 0.7 + noise.Value(gp / 8.0 + 5.0 - float2(JParts.w * 0.009, 0)) * 0.3;
float gate = smoothstep(0.47, 0.53, zone);
float brk0 = smoothstep(thr, thr - FoamP.y, J) * gate;
// The foam map, faded out over the last tenth of the box.
float2 fuv = (sim - FoamBox.xy) / FoamBox.z + 0.5;
float inMap = FoamBox.w > 0.5 ? 1 - smoothstep(0.4, 0.5, max(abs(fuv.x - 0.5), abs(fuv.y - 0.5))) : 0;
float3 fm = inMap > 0 ? FoamMap.SampleLevel(FoamMapSampler, fuv, 0).rgb : float3(0, 0, 0);
float resid = 0, age = 0;
if (FoamP.x > -0.5 && inMap < 1)
{
	for (int h = 0; h < 3; h++)
	{
		float jh = h == 0 ? Squeeze.y : (h == 1 ? Squeeze.z : Squeeze.w);
		float tau = FoamTau[h];
		float bh = smoothstep(thr + FoamP.y * 2.0, thr - FoamP.y, jh) * gate * exp(-tau / FoamP.z);
		if (bh > resid) { resid = bh; age = tau; }
	}
}
resid = lerp(resid, fm.r, inMap);
age = lerp(age, fm.g, inMap);
// The foam map's foam is an amount, topped up by each crest that breaks and
// fading over a few seconds, not the share of the sea it covers: a passing
// crest brings it up again before it is gone, so most of a rough sea holds
// some. Only the top of it shows as foam (B); a little lower, as the bubble
// cloud (C), which so lasts about twice as long and (four taps 2.5 m out)
// spreads wider.
float cloudW = resid;
if (inMap > 0)
{
	float o = 2.5 / FoamBox.z;
	float spread = FoamMap.SampleLevel(FoamMapSampler, fuv + float2(o, o), 0).r + FoamMap.SampleLevel(FoamMapSampler, fuv + float2(-o, o), 0).r
	             + FoamMap.SampleLevel(FoamMapSampler, fuv + float2(o, -o), 0).r + FoamMap.SampleLevel(FoamMapSampler, fuv - float2(o, o), 0).r;
	cloudW = lerp(cloudW, 0.5 * cloudW + 0.125 * spread, inMap);
}
// How much it takes to show: set by eye against Monahan's whitecap cover at
// each wind (FoamP.w, 0 at 6 knots to 1 from 45): a big sea breaks less often
// at any one spot, its crests far apart, but each break leaves more.
float showAt = 0.38;
// No patches laid over it: there is foam where a crest broke, and only there.
// And it moves with each wave that passes under it: bunched up where the
// surface is squeezed (J below 1, on the crests' faces), drawn thin where
// it is stretched.
float comp = clamp(1 + (1 - J) * 1.6, 0.45, 1.6);
cloudW = saturate(max(smoothstep(showAt * 0.75, showAt + 0.5, cloudW * comp), brk0 * 1.1));
// The lace shows down to a much lower amount than the cloud (its share of
// the water falls with it, and with age, so the tail is a few thin threads):
// a whitecap's trail fades over ten seconds or so, not three.
resid = pow(smoothstep(0.1, 1.0, saturate(resid * comp)), 0.85);

// The bubble cloud: light bounces round the bubbles instead of sinking into
// the deep, so churned water glows turquoise, milky where it is thick. It
// sits under the surface, so the sky and the sun still shine off the top.
float cloudIn = aer * 1.5 + boil * 1.2 + saturate(wakeFoam) * 0.5;
if (cloudIn > 0.003)
{
	float2 pw = wp * 0.14 + float2(noise.Value(wp * 0.07 + 4.0), noise.Value(wp * 0.07 + 9.0)) * 1.6;
	float plume = noise.Value(pw) * 0.6 + noise.Value(pw * 2.7 + float2(3.0, 2.0 * sin(SimTime * 0.04))) * 0.4;
	// (Far off a pixel spans many plumes: their average, not a flicker.)
	plume = lerp(plume, 0.55, smoothstep(1.5, 8.0, fw));
	float cloud = 1 - exp(-cloudIn * (0.15 + 1.9 * plume * plume));
	float3 tint = scatter + float3(0, 0.015, 0.06);
	float3 bubbleCol = tint * (light * 2.0 + SunColour.rgb * saturate(L.z) * 0.7) + light * 0.02;
	float3 milky = float3(0.5, 0.75, 0.8) * (Ambient * 0.8 + SunColour.rgb * saturate(L.z) * 0.18);
	bubbleCol = lerp(bubbleCol, milky, smoothstep(0.55, 0.95, cloud) * 0.3);
	// The upwelling centres of the boils are the brightest.
	bubbleCol *= 1 + 0.4 * boil * (1 - smoothstep(0, 0.7, boilCentre));
	body = lerp(body, bubbleCol, cloud * 0.75);
}

// And under the whitecaps: pale where the crest has just broken, turquoise
// with the sun on it, greyer under a dull sky, fading over tens of seconds.
if (cloudW > 0.003)
{
	float3 tint = scatter + float3(0.0, 0.018, 0.045);
	float3 cb = tint * (light * 1.8 + SunColour.rgb * saturate(L.z) * 0.6) + Ambient * 0.03;
	cb = lerp(cb, float3(0.45, 0.66, 0.72) * (Ambient * 0.7 + SunColour.rgb * saturate(L.z) * 0.2), smoothstep(0.6, 1.0, cloudW) * 0.3);
	// (in plumes, drawn down the wind like the foam over them, not an even glow)
	float pl = noise.Value(float2(across / 5.0, along / 13.0) + 17.0) * 0.6 + noise.Value(float2(across / 2.0, along / 5.0) + 3.0) * 0.4;
	body = lerp(body, cb, cloudW * 0.38 * lerp(0.3, 1.25, smoothstep(0.25, 0.75, pl)));
}

// The sky off the top of the water. A face that reflects steeply downward
// mirrors the next wave instead, met nearly head on, so its dark water: what
// draws the waves' shapes. A ray only a little below the flat meets the next
// wave at a glancing angle and bounces again, mostly up to the bright sky low
// down, so those faces stay bright. (Darkening everything from 17 degrees up
// down, as before, dimmed exactly the faces turned away from you, the ones that
// mirror most, and the sea came out half as contrasty as photographs, its
// brightest faces grey.) Far off this averages out.
float rz = 2 * dot(N, V) * N.z - V.z;
float seen = lerp(smoothstep(-0.35, -0.05, rz), 1, saturate(fw / 5));
float3 offSea = deep * light * 1.5 + Sky * 0.5;  // (it mirrors the sky too, and more of it the flatter the view)
float3 colour = lerp(body, lerp(offSea, Sky * WaterTune.w, seen), fresnel);
// Testing (-ShipWaterDebug=n): 1 the sky reflection alone, 2 the water's own colour, 3 the Fresnel weight, 4 the roughness,
// 5 the wake's foam (red), bubbles (green) and boil (blue) as they come in, 6 the slopes: the facet's
// tilt (red, 1 at 0.5), the slope spread finer than the pixel (green, 1 at 0.25) and the roughness (blue).
if (WaterDebug > 5.5 && WaterDebug < 6.5)
	return float3(saturate(length(N.xy) / max(N.z, 0.1) * 2), saturate(sqrt(SlopeVar) * 4), Roughness);
if (WaterDebug > 0.5)
	if (WaterDebug < 5.5) return WaterDebug < 1.5 ? Sky : (WaterDebug < 2.5 ? body : (WaterDebug < 3.5 ? fresnel.xxx : (WaterDebug < 4.5 ? Roughness.xxx : saturate(float3(wakeFoam, aer, boil)))));

// The sun's glitter (Cox and Munk; Bruneton, Neyret and Holzschuch 2010). The
// sun is seen in the facets finer than the pixel, whose slopes spread round
// the drawn normal with variance SlopeVar. Their average is a smooth lobe
// that sits only where the waves can tilt the sun toward the eye; close to,
// that average breaks into separate flashes, as few as the facets that catch
// the sun in a pixel, so each is brighter the rarer they are. Far off there
// are thousands a pixel and it is the smooth sheen again.
float3 H = normalize(L + V);
float3 T1 = normalize(cross(N, abs(N.x) < 0.9 ? float3(1, 0, 0) : float3(0, 1, 0)));
float3 T2 = cross(N, T1);
float hn = max(dot(H, N), 0.05);
float2 zh = float2(dot(H, T1), dot(H, T2)) / hn;  // the slope a facet needs, against the drawn normal
float s2 = max(SlopeVar * 0.5, 0.0003);            // each axis
float pz = exp(-dot(zh, zh) / (2 * s2)) / (6.28318 * s2);
float F = 0.02 + 0.98 * pow(1 - saturate(dot(V, H)), 5);
float lobe = min(F * pz / (4 * max(NdV, 0.08) * hn * hn * hn * hn), 60.0);
// How many facets catch the sun in this pixel (m): the lobe's share of the
// pixel's area over a facet's size, a few centimetres. The flashes are fixed
// to the sea and each lasts about a tenth of a second.
float2 sq = float2(P.x - Origin.w, P.y + Origin.z);
float pixelArea = max(length(ddx(P)) * length(ddy(P)), 1e-6);
float m = pz * pixelArea * 0.9;
float glint = 1;
if (lobe > 1e-4 && m < 64)
{
	float across_ = max(min(length(ddx(P)), length(ddy(P))), 1e-3);
	float lev = log2(max(across_ * 1.6, 0.01));
	float lev0 = floor(lev), levF = lev - lev0;
	float flashes = 0;
	for (int g = 0; g < 2; g++)
	{
		float cell = exp2(lev0 + g);
		float2 turned = float2(sq.x * 0.798 - sq.y * 0.602, sq.x * 0.602 + sq.y * 0.798) / cell;
		float2 id = floor(turned);
		float tick = floor(SimTime * 9 + noise.Hash(id + 5.1) * 9);
		float h = noise.Hash(id + frac(tick * 0.618) * 97.0);
		// A cell's facets: Poisson with mean m (cells are about a pixel): one flash for m small, more as it grows.
		float k = m < 1 ? step(h, m) : floor(m + sqrt(m) * (noise.Hash(id + tick * 0.37 + 31.0) * 2 - 1) * 1.7 + 0.5);
		float2 off = (float2(noise.Hash(id + 13.7), noise.Hash(id + 29.3)) - 0.5) * 0.5;
		float shape = smoothstep(0.5, 0.15, length(frac(turned) - 0.5 - off));
		flashes += (g == 0 ? 1 - levF : levF) * max(k, 0) / max(m, 1e-3) * shape * 3.4;  // (the dots cover about 0.3 of a cell)
	}
	glint = lerp(min(flashes, 30.0), 1, smoothstep(8.0, 64.0, m));
}
colour += SunColour.rgb * lobe * glint * saturate(L.z * 4);

// The detail texture (FoamDetail: R bubble walls, G lumps, B streaks, A
// speckle), with its slopes worked out here, outside the branches below.
float2 dgx = ddx(gp), dgy = ddy(gp);
float2 rot = float2(dot(dgx, float2(-wd.y, wd.x)), dot(dgx, wd));
float2 roty = float2(dot(dgy, float2(-wd.y, wd.x)), dot(dgy, wd));
// Which side of a squeezed patch this is: J's slope over the sea (from its
// change across the pixel), +1 on its downwind side, where a breaking crest
// tumbles forward, -1 on the side it leaves behind.
float2 gJ = float2(dgy.y * ddx(J) - dgx.y * ddy(J), dgx.x * ddy(J) - dgy.x * ddx(J)) / (dgx.x * dgy.y - dgx.y * dgy.x + 1e-6);
float front = dot(gJ, wd) / (length(gJ) + 1e-4);
#define DETAIL(at, scale) FoamDetail.SampleGrad(FoamDetailSampler, (at) / (scale), dgx / (scale), dgy / (scale))
// Streaks: the texture's v down the wind, 60 m by 125 m a repeat (ridges 1.5 m apart, 25 m long).
float4 streakT = FoamDetail.SampleGrad(FoamDetailSampler, float2(across / 60.0, along / 125.0), rot / float2(60, 125), roty / float2(60, 125));
// The texture drawn out down the wind (sx metres across it, sy along).
#define DETAILW(a, b, sx, sy) FoamDetail.SampleGrad(FoamDetailSampler, float2((a) / (sx), (b) / (sy)), rot / float2(sx, sy), roty / float2(sx, sy))
// Gale: foam blown into long thin streaks down the wind.
float wob = (noise.Value(float2(across / 25.0, along / 40.0)) - 0.5) * 14.0;
float ridge = 1 - abs(noise.Value(float2((across + wob) / 5.0, along / 45.0)) * 2.0 - 1.0);
float lines = smoothstep(0.74, 0.97, ridge);
float lineBreak = smoothstep(0.42, 0.8, noise.Value(float2(across / 18.0, along / 11.0) + 21.0));
float windrow = lines * lineBreak * smoothstep(0.6, 1.0, FoamP.w) * (0.4 + 0.6 * saturate(resid * 3.0));
resid = max(resid, windrow * 0.45);
// Between the breaks: once there is wind enough to break a crest now and
// then, the last threads of old foam lie all over the sea, gathered where the
// waves squeeze the surface together (J well below 1; its spread is sigmaJ,
// FoamP.y / 0.45), so they ride the wave pattern as it runs.
float conv = FoamP.x > -0.5 ? smoothstep(1.1, 2.3, (1 - J) / max(FoamP.y / 0.45, 1e-3)) * smoothstep(0.03, 0.2, FoamP.w) : 0;
float whiteAmt = max(max(brk0, resid), conv);
float nearF = 1 - smoothstep(0.03, 0.2, fw);
// The froth at four sizes: a web of foam metres across (the lace), bubbles
// a metre down to centimetres, and lumps.
float4 dHuge = DETAIL(gp + 13.0, 64.0), dBig = DETAIL(gp, 22.0), dMid = DETAIL(gp + 31.0, 7.0), dSmall = DETAIL(gp + 57.0, 2.6);
// How far each size is blurred at this pixel (0 sharp, 1 a flat grey): the
// pattern is thresholded only while it can be seen, else its average is used.
// (A tile s metres across has texels s / 512 m; its thinnest walls go grey
// from about one texel a pixel.)
float blurHuge = smoothstep(0.0025, 0.0125, fw / 64.0), blurBig = smoothstep(0.0025, 0.0125, fw / 22.0);
if (whiteAmt > 0.002)
{
	// The lace's net (B, and the crest's own, A, at a finer size).
	float ageF = saturate(age / max(FoamP.z * 1.6, 0.1));
	float drawn = lerp(0.1, 0.4, smoothstep(0.45, 0.9, FoamP.w)) * (0.5 + 0.5 * ageF);
	// Old foam is torn and drawn out: its clumps and holes stretched down the
	// wind about three times their width, their sides wavering.
	// In a gale the wind combs it much further, into streaks about five times
	// as long as they are wide, and it covers less of the water: lines down
	// the wind, not sheets (Beaufort 8 and up; FoamP.w 0.8 is about 38 kt, so
	// a rough sea, 30 kt, is left as it was).
	float tw = (noise.Value(gp / 9.0 + 2.0) - 0.5) * 4.0;
	float gale = smoothstep(0.8, 1.0, FoamP.w);
	float2 comb = float2(1 / (1 + 0.25 * gale), 1 + 0.9 * gale);
	float4 sHuge = DETAILW(across + tw + 13.0, along, 40.0 * comb.x, 120.0 * comb.y);
	float4 sBig = DETAILW(across + tw, along + 7.0, 12.0 * comb.x, 36.0 * comb.y);
	float4 sMid = DETAILW(across + tw * 0.5 + 31.0, along, 4.0 * comb.x, 11.0 * comb.y);
	float marble = sHuge.g * 0.3 + sBig.g * 0.45 + sMid.g * 0.25;
	float threads = sBig.r * 0.6 + sMid.r * 0.4;
	// The lace is a net: threads of foam along the contours of the clumps
	// (where the lumps' field crosses its middle), round holes of every size
	// where it is high or low, threaded with bubble walls, drawn out down the
	// wind as it ages.
	float veinB = 1 - saturate(abs(sBig.g - 0.59) / 0.22), veinH = 1 - saturate(abs(sHuge.g - 0.59) / 0.3);
	float web = veinB * 0.45 + veinH * 0.3 + threads * 0.25 + marble * 0.15 + (streakT.b - 0.4) * drawn * 0.3;

	// --- A: the breaking crest ---
	// A heap of tumbling white, solid in its middle; toward its edge it frays
	// into separate clumps and then single bubbles, never a smooth outline.
	float lump = dBig.g * 0.5 + dMid.g * 0.3 + dSmall.g * 0.2;
	// (Its outline is the crest's own, from J: the noise only roughens it.)
	// Its front edge is sharp, where it tumbles down the face; behind, it
	// frays out into the lace it leaves (wider, and the noise rougher).
	float back = saturate(-front) * (1 - smoothstep(0.3, 1.5, fw));
	// Solid only in the most squeezed middle of the patch (how far J has gone
	// past the threshold), so the heap is the crest's tip, not all of it.
	float deep = saturate((thr - J) / (FoamP.y * 3.0)) * gate;
	float e = deep * 1.25 + (lump - 0.5) * (0.45 + 0.4 * back) + (dHuge.g - 0.5) * 0.15;
	float core = smoothstep(0.86 + 0.08 * back, 1.02 + 0.05 * back, e);
	float froth = saturate(dMid.r * 0.7 + dSmall.r * 0.5 + dBig.r * 0.4);
	// (Holes through it wherever the froth is thin: a heap of bubbles, not a sheet.)
	float fray = smoothstep(0.22 + 0.25 * saturate(front), 0.72, e) * smoothstep(0.42, 0.78, froth + (e - 0.5) * 0.55 + (lump - 0.5) * 0.4);
	// It is the crest itself breaking: a band along the top of the wave and
	// spilling down its front face (the face turned downwind); the rest of the
	// squeezed patch, behind it and down its back, holds what it left (B).
	float faceDown = smoothstep(-0.06, 0.12, dot(N.xy, wd));
	float onTop = smoothstep(0.5, 0.74, h01) * lerp(0.45, 1.0, faceDown);
	// Only a gale's crests heap up solid; below that a breaking crest is a
	// spill of lace, the same net as the foam it leaves but finer (metres, not
	// tens of metres), denser where it is breaking hardest.
	float solidW = smoothstep(0.5, 0.95, FoamP.w);
	float veinM = 1 - saturate(abs(dMid.g - 0.59) / 0.22), veinS = 1 - saturate(abs(dSmall.g - 0.59) / 0.22);
	float webA = veinM * 0.45 + veinS * 0.3 + (dMid.r * 0.6 + dSmall.r * 0.4) * 0.25 + lump * 0.15;
	float shareA = saturate(deep * 0.8 + brk0 * 0.4) * lerp(0.5, 0.72, FoamP.w);
	float thA = 0.563 + (0.5 - shareA) * 0.56;
	// (a crisp outline, but thick only along its middle: thinner, the water
	// showing through, toward its edges)
	float laceA = max(smoothstep(thA - 0.02, thA + 0.03, webA) * lerp(0.5, 1.0, smoothstep(thA + 0.03, thA + 0.2, webA)), smoothstep(thA - 0.1, thA - 0.02, webA) * (0.2 + 0.2 * dSmall.r));
	float covA = max(max(core, fray) * solidW, laceA) * smoothstep(0.02, 0.15, brk0) * smoothstep(0.25, 0.7, onTop);

	// --- B: the foam it leaves ---
	// First a bubbly film that covers the water; as it ages the walls burst,
	// the bubbles open into a web of holes a metre or more across, then into
	// threads, and the wind draws what is left into streaks.
	// How much of the water it covers: about 60% where the foam is fresh and
	// thick, down to a quarter as it ages; the threshold is that share of the
	// web's values (measured on FoamDetail: middle 0.56, about 0.56 wider per
	// unit of share), so there are holes however fresh it is.
	float share = saturate(resid) * lerp(0.6, 0.27, ageF) * lerp(1.0, 0.65, gale);
	float th = 0.563 + (0.5 - share) * 0.56;
	float laceSharp = smoothstep(th - 0.02, th + 0.03, web) * lerp(0.55, 1.0, smoothstep(th + 0.03, th + 0.2, web)) * smoothstep(0.01, 0.06, share);
	// Round the thick threads, a thin film of small bubbles the water shows
	// through, and loose bubbles scattered off their edges.
	float film = smoothstep(th - 0.1, th - 0.02, web) * smoothstep(0.01, 0.06, share);
	float specks = smoothstep(0.35, 0.8, dSmall.a + dMid.a * 0.5) * smoothstep(th - 0.24, th - 0.06, web);
	laceSharp = max(laceSharp, max(film * (0.15 + 0.2 * dSmall.r), specks * 0.7 * nearF) * smoothstep(0.01, 0.06, share));
	// (blurred to grey: the share of the sea it covers instead)
	// (still marbled, so far off it is not a flat sheet)
	float laceAvg = min(share * 1.6 * smoothstep(0.32, 0.72, sHuge.g * 0.6 + sBig.g * 0.4), 0.7);
	// (The web is mostly the clumps' smooth marbling, which stays sharp out to
	// a metre or two a pixel; only then its average. Earlier, fresh foam went
	// over to the average a few metres from the camera, a solid white slab.)
	float lace = lerp(laceSharp, laceAvg, smoothstep(1.5, 7.0, fw));
	// A film thins as it ages: water shows through more and more.
	float filmOp = lerp(0.95, 0.5, ageF);
	// Up close, the lace is itself a froth: bubble walls, dark in the cells.
	float cells = smoothstep(0.1, 0.55, dMid.r * 0.75 + dSmall.r * 0.45 + dSmall.a * 0.3);
	lace *= lerp(1, 0.35 + 0.75 * cells, nearF * (0.5 + 0.5 * ageF));
	float covB = lace * filmOp * smoothstep(0.03, 0.25, resid);
	float farAmt0 = smoothstep(2.0, 10.0, fw);
	// It lies mostly on the backs of the wave tops: the crests have run on
	// from under what they threw.
	float backFace = smoothstep(0.08, -0.1, dot(N.xy, wd)) * smoothstep(0.3, 0.65, h01);
	covB *= lerp(1.0, lerp(0.6, 1.2, backFace), 1 - farAmt0);
	// Where it broke but is not on the crest: dense fresh lace, not a sheet.
	float fresh = brk0 * (1 - smoothstep(0.25, 0.7, onTop) * smoothstep(0.35, 0.75, deep));
	float thF = 0.563 + (0.5 - fresh * lerp(0.42, 0.3, gale)) * 0.56;
	covB = max(covB, smoothstep(thF - 0.03, thF + 0.05, web) * smoothstep(0.02, 0.1, fresh) * 0.95);
	// The gale's streaks: thin broken lines of foam down the wind.
	// (broken into the lace's threads up close; a soft band, not a line, far off)
	float strand = smoothstep(0.35, 0.75, streakT.b * 0.3 + dMid.r * 0.4 + dBig.r * 0.4 + (dMid.g - 0.5) * 0.4);
	covB = max(covB, windrow * lerp(lerp(0.6, 0.8, gale) * strand, 0.25, smoothstep(0.3, 2.0, fw)));

	// The threads between the breaks: a faint net, only near enough to see.
	// (thin threads only, along the net's veins, never a filled patch: faded
	// in and out by the squeeze, so there is no outline to see)
	// (fine, and drawn out down the wind five or six times their width, as
	// the wind combs what is left into streaks)
	float4 sLine = DETAILW(across + tw * 0.4 + 19.0, along, 3.0, 17.0);
	float4 sFine = DETAILW(across + tw * 0.2 + 7.0, along + 3.0, 1.1, 6.5);
	float veinL = 1 - saturate(abs(sLine.g - 0.59) / 0.22), veinF = 1 - saturate(abs(sFine.g - 0.59) / 0.22);
	float lines = max(smoothstep(0.88, 0.98, veinL), smoothstep(0.9, 0.985, veinF) * 0.6) * (0.55 + 0.45 * smoothstep(0.25, 0.7, sFine.r + dSmall.a * 0.5));
	covB = max(covB, lines * conv * 0.24 * (1 - smoothstep(0.7, 3.0, fw)));

	// Far off the crests are bright specks, the old foam a faint wash.
	float farAmt = smoothstep(2.0, 10.0, fw);
	covA = lerp(covA, saturate(brk0 * lerp(0.55, 0.85, solidW)), farAmt);
	covB = lerp(covB, saturate(resid * resid * 0.3 * (0.3 + 1.4 * marble) * lerp(1.0, 0.6, gale)), farAmt);

	// --- The colour of the white ---
	// Lit like the water's surface: bright on faces toward the sun, grey-blue
	// on those turned away. Fresh foam is the brightest white on the sea,
	// heaped, each lump lit on its sunward side; old lace thinner and greyer.
	float3 white = float3(0.93, 0.95, 0.96) * (Ambient * 1.1 + SunColour.rgb * (0.2 + 0.65 * diffuse) * saturate(L.z));
	white *= lerp(float3(0.5, 0.58, 0.66), float3(1.12, 1.11, 1.08), saturate(0.55 + 2.2 * (diffuse - saturate(L.z))));
	float2 sunward = L.xy / max(length(L.xy), 1e-3);
	float4 dLit = DETAIL(gp + 31.0 + sunward * 0.45, 7.0);
	float heap = 1 + clamp((dMid.g - dLit.g) * 2.4, -0.32, 0.32) * (1 - smoothstep(0.3, 2.0, fw));
	float3 wA = white * heap * lerp(float3(0.82, 0.89, 0.95), float3(1.05, 1.05, 1.05), smoothstep(0.25, 0.75, lump));
	// Inside it, the tumbling water's streaks and bubble walls, faint.
	wA *= lerp(1.0, 0.88 + 0.16 * smoothstep(0.25, 0.8, streakT.b * 0.45 + dMid.r * 0.35 + dSmall.r * 0.2), nearF);
	float3 wB = white * lerp(float3(0.74, 0.82, 0.9), float3(0.98, 0.99, 1.0), smoothstep(0.2, 0.8, web * 0.7 + cells * 0.3)) * lerp(1.0, 0.86, ageF);
	colour = lerp(colour, wB, saturate(covB));
	colour = lerp(colour, wA, saturate(covA));
}

// --- The surf's white water (surf.hlsl) ---
// The breaking crest's tumbling roller, then the foam it leaves, carried in
// toward the beach and thinning to lace before the next wave; inside the bar
// some always lies about.
if (fld.y > 0.001 && fld.x < 600)
{
	float eta_, sl_;
	float4 si;
	float3 sm;
	shoreSurf.Wave(fld.x, fld.y, gridDepth, sim, SimTime, SurfP, fw * 2.0, eta_, sl_, si, sm);
	float B = si.x;
	if (B > 0.02)
	{
		float age_ = si.y, c_ = si.z, v_ = si.w;
		float roller = smoothstep(c_ - 0.09, c_ - 0.01, v_) * (1 - smoothstep(c_ + 0.01, c_ + 0.12, v_));
		float trail = exp(-age_ / 3.2);
		float amount = B * saturate(max(roller * 1.15, trail * 0.9) + 0.22);
		// The pattern rides in with the water the crest carries, new for each wave.
		float ddx_ = shoreSurf.Field(Near, NearSampler, NearBox, Shore, ShoreSampler, ShoreBox, sim + float2(1, 0)).x - fld.x;
		float ddz_ = shoreSurf.Field(Near, NearSampler, NearBox, Shore, ShoreSampler, ShoreBox, sim + float2(0, 1)).x - fld.x;
		float2 gd = float2(ddx_, ddz_) / max(length(float2(ddx_, ddz_)), 1e-4);
		float2 gu = float2(-gd.y, gd.x);  // out to sea, Unreal axes
		uint crestN = uint(sm.x);
		float2 fp = gp + gu * (age_ * sm.z * 0.8) + float2(shoreSurf.Hash01(crestN) * 37.0, shoreSurf.Hash01(crestN + 5u) * 53.0);
		float4 s1 = DETAIL(fp, 7.0), s2 = DETAIL(fp + 13.0, 2.6), s3 = DETAIL(fp + 29.0, 22.0);
		float cover = s3.g * 0.35 + s1.g * 0.3 + s1.r * 0.2 + s2.r * 0.15 + s2.a * 0.1;
		float th = 1.0 - 0.72 * amount;
		float sf = smoothstep(th - 0.05, th + 0.18, cover);
		// The roller itself is nearly solid.
		sf = max(sf, roller * B * smoothstep(0.25, 0.6, s1.g * 0.6 + s2.r * 0.4));
		sf = lerp(sf, saturate(amount * 1.1), smoothstep(0.5, 4.0, fw));  // far off: a wash of white
		float3 scol = float3(0.93, 0.95, 0.96) * (Ambient * 1.1 + SunColour.rgb * (0.25 + 0.6 * diffuse) * saturate(L.z));
		scol *= lerp(float3(0.8, 0.88, 0.94), float3(1.04, 1.04, 1.04), smoothstep(0.2, 0.75, cover));
		// The water under it is full of bubbles: milky turquoise.
		colour = lerp(colour, scatter * 1.8 * light + Ambient * 0.08, B * 0.3 * (1 - sf));
		colour = lerp(colour, scol, saturate(sf));
	}
}

// --- Foam against the hulls (the foam map's B, its own mask) ---
// Thick and bubbly where the hull meets the water, fraying outward; what the
// hull leaves behind as it moves fades in a few seconds.
float hullF = fm.b * inMap;
if (hullF > 0.01)
{
	float cover = dSmall.r * 0.4 + dMid.g * 0.35 + dBig.g * 0.2 + dSmall.a * 0.2;
	float th = 1 - 0.95 * saturate(hullF);
	float surf = smoothstep(th, th + 0.25, cover);
	surf = max(surf, smoothstep(0.75, 1.0, hullF) * smoothstep(0.25, 0.6, dMid.g * 0.6 + dSmall.r * 0.4));
	surf *= 0.55 + 0.45 * saturate(hullF * 1.5);  // thin foam is see-through
	surf = lerp(surf, saturate(hullF) * 0.55, smoothstep(0.3, 3.0, fw));
	float3 hcol = float3(0.9, 0.92, 0.94) * (Ambient * 1.1 + SunColour.rgb * (0.15 + 0.85 * diffuse) * saturate(L.z) * 0.5);
	hcol *= lerp(float3(0.76, 0.84, 0.92), float3(1.06, 1.06, 1.06), smoothstep(0.2, 0.75, cover));
	colour = lerp(colour, hcol, saturate(surf));
}
#undef DETAIL

// --- The wake's foam ---
// White on top of the bubble cloud, in marbled streaks that are solid where
// the churn is fresh and break into lacier threads as it ages.
float3 foamCol = float3(0.9, 0.92, 0.94) * (Ambient * 1.1 + SunColour.rgb * (0.15 + 0.85 * diffuse) * saturate(L.z) * 0.5);
float2 wgx = ddx(wp), wgy = ddy(wp);  // outside the branch, for the detail's mips
if (wakeFoam > 0.002 || boil > 0.01)
{
	float wfm = saturate(max(wakeFoam, boil * 0.8));
	// (Value noise lies on a square grid: cut sharply it leaves square blobs,
	// lined up with the map. So each layer is turned to its own angle and
	// warped, and none is cut hard.)
	float2 pA = float2(dot(wp, float2(0.8, 0.6)), dot(wp, float2(-0.6, 0.8)));
	float2 pB = float2(dot(wp, float2(0.385, 0.923)), dot(wp, float2(-0.923, 0.385)));
	float2 pC = float2(dot(wp, float2(0.622, -0.783)), dot(wp, float2(0.783, 0.622)));
	float2 pD = float2(dot(wp, float2(-0.666, 0.746)), dot(wp, float2(-0.746, -0.666)));
	float2 warp = float2(noise.Value(pA * 0.21), noise.Value(pB * 0.21 + 17.0)) - 0.5;
	warp += (float2(noise.Value(pC * 0.63 + 3.0), noise.Value(pD * 0.63 + 9.0)) - 0.5) * 0.4;
	float m1 = 1 - abs(noise.Value(pB * 0.3 + warp * 2.5) * 2.0 - 1.0);
	float m2 = 1 - abs(noise.Value(pC * 0.85 + warp * 1.5 + 5.0) * 2.0 - 1.0);
	float coarse = noise.Value(pD * 0.35 + warp * 1.2 + 5.0) * 0.6 + noise.Value(pA * 0.9 + warp * 0.8 + 2.0) * 0.4;
	float cover = (m1 * 0.6 + m2 * 0.4) * 0.8 + coarse * 0.35;
	float th = 1 - 0.85 * wfm;
	float surf = smoothstep(th - 0.05, th + 0.3, cover);
	// A net of bubbles with the water showing through the holes, which close
	// up as the foam thickens.
	float4 lc = noise.Cells(wp * 1.6 + warp * 2.5 + 13.0, SimTime * 0.15);
	float4 lc2 = noise.Cells(wp * 3.7 + warp * 1.5 + 31.0, SimTime * 0.25);
	float hole1 = smoothstep(0.12, 0.6, lc.y - lc.x) * smoothstep(0.45, 0.8, noise.Value(wp * 0.6 + 21.0));
	float hole2 = smoothstep(0.1, 0.35, lc2.y - lc2.x) * smoothstep(0.3, 0.65, noise.Value(wp * 1.1 + 41.0));
	float openness = lerp(0.6, 0.15, smoothstep(0.4, 0.9, wfm));
	surf *= 1 - max(hole1, hole2) * openness;
	surf *= 0.6 + 0.4 * wfm; // thin foam is see-through
	// Fresh, dense churn: nearly solid, but still bubbly and torn.
	float fine = noise.Value(pC * 2.5 + warp * 0.7 + float2(0, SimTime * 0.7)) * 0.5 + noise.Value(pB * 5.3 + warp * 0.5 - float2(SimTime * 0.9, 0)) * 0.5;
	surf = max(surf, smoothstep(0.75, 1.0, wfm) * smoothstep(0.2, 0.8, fine * 0.7 + coarse * 0.5) * (1 - max(hole1, hole2) * 0.3));
	foamCol *= lerp(float3(0.7, 0.8, 0.9), float3(1.08, 1.08, 1.08), smoothstep(0.25, 0.8, fine * 0.6 + coarse * 0.4));
	// Torn into threads and holes by the foam detail, so it reads as foam, not mist.
	float4 w1d = FoamDetail.SampleGrad(FoamDetailSampler, wp / 6.5, wgx / 6.5, wgy / 6.5);
	float4 w2d = FoamDetail.SampleGrad(FoamDetailSampler, wp / 2.1 + 0.43, wgx / 2.1, wgy / 2.1);
	float torn = smoothstep(0.28, 0.62, w1d.r * 0.3 + w1d.g * 0.25 + w2d.r * 0.35 + w2d.a * 0.2 + (wfm - 0.6) * 0.55);
	surf = saturate(surf * lerp(0.7, 1.3, torn));
	// Once the churn eases it is the same lace as the whitecaps leave: a net
	// of threads round holes of every size (FoamDetail's lumps, their
	// contours), covering less of the water as the wake ages; only the
	// freshest prop wash stays a dense churn.
	float4 wn1 = FoamDetail.SampleGrad(FoamDetailSampler, wp / 14.0 + 0.21, wgx / 14.0, wgy / 14.0);
	float4 wn2 = FoamDetail.SampleGrad(FoamDetailSampler, wp / 34.0 + 0.67, wgx / 34.0, wgy / 34.0);
	float wvein1 = 1 - saturate(abs(wn1.g - 0.59) / 0.22), wvein2 = 1 - saturate(abs(wn2.g - 0.59) / 0.3);
	float wweb = wvein1 * 0.45 + wvein2 * 0.3 + (wn1.r * 0.6 + w1d.r * 0.4) * 0.25 + (wn1.g * 0.55 + wn2.g * 0.45) * 0.15;
	float wshare = pow(saturate(wfm / 0.7), 0.6) * 0.6;
	float wth = 0.563 + (0.5 - wshare) * 0.56;
	float wlace = smoothstep(wth - 0.02, wth + 0.03, wweb) * lerp(0.55, 1.0, smoothstep(wth + 0.03, wth + 0.2, wweb))
	            + smoothstep(wth - 0.1, wth - 0.02, wweb) * (0.15 + 0.2 * w2d.r);
	surf = lerp(saturate(wlace) * smoothstep(0.0, 0.06, wfm), surf, smoothstep(0.8, 0.97, wfm));
	surf = lerp(surf, wfm * 0.5, smoothstep(0.8, 4.0, fw));
	colour = lerp(colour, foamCol, saturate(surf));
}

// A thin line of surf along the beaches.
float2 suv = (sim - ShoreBox.xy) / ShoreBox.zw;
float shore = 1;
if (all(suv > 0) && all(suv < 1)) shore = Shore.SampleLevel(ShoreSampler, suv, 0).r;
float lace2 = noise.Value(gp * 0.5) * 0.4 + noise.Value(gp * 1.5) * 0.35 + noise.Value(gp * 4) * 0.25;
float surfLine = saturate(1 - shore * 7) * smoothstep(0.45, 0.8, lace2) * 0.6 * (1 - saturate(fld.y));
float3 froth = float3(0.75, 0.78, 0.8) * (Ambient + SunColour.rgb * diffuse);
// Testing (-ShipFoamDebug): the three layers of the whitecaps, the crest
// breaking now red, the foam it left green, the bubble cloud blue (hull foam
// adds to blue).
if (FoamBox.w > 1.5) return float3(brk0, resid, cloudW * 0.6 + fm.b) * 0.5;
return lerp(colour, froth, saturate(surfLine));
