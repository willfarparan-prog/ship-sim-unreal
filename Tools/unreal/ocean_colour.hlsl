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
float sunUp = smoothstep(-0.05, 0.1, L.z);
float NdV = saturate(dot(N, V));
float fresnel = 0.02 + 0.98 * pow(1 - NdV, 5);
float diffuse = saturate(dot(N, L));
float3 light = Ambient + SunColour.rgb * saturate(L.z);

float J = Squeeze.x;
float wakeFoam = WakeData.x, aer = WakeData.y, boil = WakeData.z, boilCentre = WakeData.w;
float2 wp = WakePos;

// Inside the water: deep blue, greener where light passes through the crests.
// Deep water sends back very little, mostly blue; the bay's silt, more and greener.
float3 deep = lerp(float3(0.004, 0.016, 0.034), float3(0.012, 0.034, 0.032), murk) * WaterTune.z;
float3 scatter = lerp(float3(0.012, 0.080, 0.095), float3(0.032, 0.105, 0.078), murk) * WaterTune.z;
float toSun = saturate(dot(-V.xy, L.xy) * 0.5 + 0.5);
float crest = saturate((1 - N.z) * 6) * toSun * toSun;
float3 body = lerp(deep, scatter, saturate(0.12 + 0.55 * crest + 0.2 * NdV * NdV)) * light;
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
float top = smoothstep(0.52, 0.9, saturate(Height / (SigHeight + 0.05) + 0.5));
float face = smoothstep(0.01, 0.22, dot(N.xy, vh));
float3 clear = lerp(float3(0.010, 0.17, 0.15), float3(0.035, 0.17, 0.10), murk);
float backlit = against * against * top * face * sunUp * (1 - 0.55 * saturate(L.z));
body += clear * SunColour.rgb * backlit * 1.1;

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

// The bubble cloud: light bounces round the bubbles instead of sinking into
// the deep, so churned water glows turquoise, milky where it is thick. It
// sits under the surface, so the sky and the sun still shine off the top.
float cloudIn = aer * 1.5 + boil * 1.2 + saturate(wakeFoam) * 0.5;
if (cloudIn > 0.003)
{
	float2 pw = wp * 0.14 + float2(noise.Value(wp * 0.07 + 4.0), noise.Value(wp * 0.07 + 9.0)) * 1.6;
	float plume = noise.Value(pw) * 0.6 + noise.Value(pw * 2.7 + float2(3.0, 2.0 * sin(SimTime * 0.04))) * 0.4;
	float cloud = 1 - exp(-cloudIn * (0.15 + 1.9 * plume * plume));
	float3 tint = scatter + float3(0, 0.015, 0.06);
	float3 bubbleCol = tint * (light * 2.0 + SunColour.rgb * saturate(L.z) * 0.7) + light * 0.02;
	float3 milky = float3(0.5, 0.75, 0.8) * (Ambient * 0.8 + SunColour.rgb * saturate(L.z) * 0.18);
	bubbleCol = lerp(bubbleCol, milky, smoothstep(0.55, 0.95, cloud) * 0.3);
	// The upwelling centres of the boils are the brightest.
	bubbleCol *= 1 + 0.4 * boil * (1 - smoothstep(0, 0.7, boilCentre));
	body = lerp(body, bubbleCol, cloud * 0.75);
}

// The sky off the top of the water. A face that would reflect downward, or
// barely above the flat, reflects the next wave instead of the sky: darker,
// which is what draws the waves' shapes. Far off this averages out.
float rz = 2 * dot(N, V) * N.z - V.z;
float seen = lerp(smoothstep(-0.06, 0.18, rz), 1, saturate(fw / 5));
float3 offSea = deep * light * 1.5 + Sky * 0.22;
float3 colour = lerp(body, lerp(offSea, Sky * WaterTune.w, seen), fresnel);
// Testing (-ShipWaterDebug=n): 1 the sky reflection alone, 2 the water's own colour, 3 the Fresnel weight, 4 the roughness.
if (WaterDebug > 0.5)
	return WaterDebug < 1.5 ? Sky : (WaterDebug < 2.5 ? body : (WaterDebug < 3.5 ? fresnel.xxx : Roughness.xxx));

// The sun's glitter.
float3 H = normalize(L + V);
float a = max(Roughness, 0.14);
float a2 = a * a * a * a * 16;
a2 = clamp(a2, 0.002, 0.2);
float NdH = saturate(dot(N, H));
float denom = NdH * NdH * (a2 - 1) + 1;
float D = a2 / (3.14159 * denom * denom);
float F = 0.02 + 0.98 * pow(1 - saturate(dot(V, H)), 5);
float lobe = min(D * F / (4 * max(NdV, 0.25)), 1.6) * 0.55;
// Seen close, the sheen is a crowd of little facets flashing as they tilt: part
// of it stays smooth and the rest goes into sparkles, fixed to the sea, each a
// small dot winking on its own. Their average is about the sheen again. Sized
// by what a pixel covers across the view (far off it covers much more along it).
float2 sq = float2(P.x - Origin.w, P.y + Origin.z);
float across_ = max(min(length(ddx(P)), length(ddy(P))), 1e-3);
float lev = log2(max(across_ * 3.5, 0.1));
float lev0 = floor(lev), levF = lev - lev0;
float spark = 0;
for (int g = 0; g < 2; g++)
{
	// Turned and bent, so the dots never fall into rows.
	float cell = exp2(lev0 + g);
	float2 turned = float2(sq.x * 0.798 - sq.y * 0.602, sq.x * 0.602 + sq.y * 0.798) / cell;
	float2 at = turned + (float2(noise.Value(turned * 0.23 + 3.1), noise.Value(turned * 0.23 + 8.7)) - 0.5) * 2.6;
	float2 id = floor(at);
	float h = noise.Hash(id + 17.3), h2 = noise.Hash(id + 41.7);
	float wink = pow(0.5 + 0.5 * sin(SimTime * (3 + 5 * h2) + h * 40), 6);
	float2 off = (float2(frac(h * 13.7), frac(h2 * 29.3)) - 0.5) * 0.66;
	float dot_ = smoothstep(0.1 + 0.3 * frac(h * 7.9), 0.04, length(frac(at) - 0.5 - off));
	spark += (g == 0 ? 1 - levF : levF) * wink * dot_ * 38;
}
spark = lerp(min(spark, 14), 1, smoothstep(6.0, 40.0, fw));
colour += SunColour.rgb * 3.14159 * lobe * (0.45 + 0.55 * spark) * saturate(L.z * 4);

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
float seg = noise.Value(float2(across / 22.0, along / 7.0)) * 0.7 + noise.Value(float2(across / 9.0, along / 3.0) + 7.0) * 0.3;
float segMask = smoothstep(0.62 - 0.32 * FoamP.w, 0.82 - 0.3 * FoamP.w, seg);
// (Frequencies whose period divides 1024 m, so foam_accum.hlsl, centred elsewhere, gets the same rag.)
float rag = noise.Value(gp * 0.75) * 0.6 + noise.Value(gp * 2.25 + 9.0) * 0.4;
float thr = FoamP.x + (rag - 0.5) * FoamP.y * 3.0;
float brk0 = smoothstep(thr, thr - FoamP.y, J) * segMask;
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
		float bh = smoothstep(thr + FoamP.y * 2.0, thr - FoamP.y, jh) * exp(-tau / FoamP.z);
		if (bh > resid) { resid = bh; age = tau; }
	}
}
resid = lerp(resid, fm.r, inMap);
age = lerp(age, fm.g, inMap);
resid = pow(resid, 0.7) * segMask;
// The detail texture (FoamDetail: R bubbles, G lumps, B streaks, A speckle),
// with its slopes worked out here, outside the branches below.
float2 dgx = ddx(gp), dgy = ddy(gp);
float2 rot = float2(dot(dgx, float2(-wd.y, wd.x)), dot(dgx, wd));
float2 roty = float2(dot(dgy, float2(-wd.y, wd.x)), dot(dgy, wd));
#define DETAIL(at, scale) FoamDetail.SampleGrad(FoamDetailSampler, (at) / (scale), dgx / (scale), dgy / (scale))
// Streaks: the texture's v down the wind, 60 m by 125 m a repeat (ridges 1.5 m apart, 25 m long).
float4 streakT = FoamDetail.SampleGrad(FoamDetailSampler, float2(across / 60.0, along / 125.0), rot / float2(60, 125), roty / float2(60, 125));
// Gale: foam blown into long thin streaks down the wind.
float wob = (noise.Value(float2(across / 25.0, along / 40.0)) - 0.5) * 14.0;
float ridge = 1 - abs(noise.Value(float2((across + wob) / 5.0, along / 45.0)) * 2.0 - 1.0);
float lines = smoothstep(0.87, 0.99, ridge);
float lineBreak = smoothstep(0.48, 0.78, noise.Value(float2(across / 18.0, along / 14.0) + 21.0));
float windrow = lines * lineBreak * smoothstep(0.6, 1.0, FoamP.w) * (0.55 + 0.45 * saturate(resid * 3.0));
resid = max(resid, windrow * 0.7);
float whiteAmt = max(brk0, resid);
// Close up, foam is heaped bubbles, not a sheet of snow.
float nearF = 1 - smoothstep(0.03, 0.2, fw);
float4 dBig = DETAIL(gp, 22.0), dMid = DETAIL(gp + 31.0, 7.0), dSmall = DETAIL(gp + 57.0, 2.6);
if (whiteAmt > 0.002)
{
	float halo = smoothstep(0, 0.7, whiteAmt);
	colour = lerp(colour, scatter * 0.7 * light + Ambient * 0.12, halo * 0.35);  // lit by what lights the water, so it does not glow at dusk
	// Fresh: the tumbling white mass on the crest, lumpy, fraying into bubbles.
	float lump = dBig.g * 0.55 + dMid.g * 0.3 + dSmall.g * 0.15;
	float fine = dMid.r * 0.45 + dSmall.g * 0.35 + dSmall.a * 0.2;
	// (its edge torn by the bubbles, not a soft cotton blob)
	float freshCov = smoothstep(0, 0.22, brk0 * 1.2 - (1 - lump) * 0.55 - (1 - fine) * 0.5 + 0.2);
	// Holes torn in it where the lumps thin, so even a big patch is not a sheet.
	float tear = smoothstep(0.5, 0.8, (1 - dBig.g) * 0.6 + (1 - dMid.g) * 0.4);
	// Old: drawn out downwind into streaks, opening into lace and thinning.
	float ageF = saturate(age / max(FoamP.z * 1.6, 0.1));
	// The wind draws it into lines only in a real blow; below that it lies in patches.
	float drawn = lerp(0.12, 0.36, smoothstep(0.45, 0.9, FoamP.w)) * (0.6 + 0.4 * ageF);
	float marb = streakT.b * drawn + dMid.g * 0.3 + dBig.g * 0.2 + dBig.r * (0.62 - drawn) * 0.7 + dMid.r * (0.3 - 0.12 * ageF);
	float th = 1.05 - 0.75 * saturate(resid);
	float lace = smoothstep(th - 0.06, th + 0.22, marb);
	lace *= (0.88 - 0.38 * ageF) * smoothstep(0, 0.25, resid);  // old foam is a film: water shows through
	// As it ages the film between the bubbles bursts first: threads along the
	// walls, with dark water in the holes.
	// (the big tile's web is metres wide, so the holes show from the bridge too)
	float walls = smoothstep(0.18, 0.62, dBig.r * 0.6 + dMid.r * 0.45 + dSmall.r * 0.2 + (dMid.g - 0.55) * 0.5);
	lace *= lerp(1, walls * 1.3, saturate(0.45 + 0.55 * ageF));
	float wc = max(freshCov * (0.45 + 0.55 * walls), lace) * (1 - 0.55 * tear);
	// Holes a few metres across, ringed with froth, all through it.
	float holes = smoothstep(0.34, 0.62, dMid.r * 0.55 + dSmall.r * 0.45);
	wc *= lerp(1, 0.5 + 0.65 * holes, (1 - smoothstep(0.4, 3.0, fw)) * (1 - 0.6 * saturate(brk0)));
	// The gale's streaks: thin broken lines of foam down the wind.
	wc = max(wc, windrow * 0.55 * smoothstep(0.35, 0.8, streakT.b * 0.25 + dMid.r * 0.45 + dSmall.r * 0.4 + (dMid.g - 0.5) * 0.4));
	// Bubbles at the size the eye can make out from here: the bigger froth further off.
	float bub = lerp(dMid.r * 0.6 + dBig.r * 0.25 + dMid.a * 0.25, dSmall.r * 0.55 + dMid.r * 0.3 + dSmall.a * 0.25, nearF);
	wc *= lerp(1, smoothstep(0.12, 0.55, bub + wc * 0.3 - 0.12), 0.35 + 0.4 * nearF);
	// Far away the pattern is finer than a pixel: the breaking crests stay as
	// bright specks, the old lace only a faint wash.
	wc = lerp(wc, saturate((brk0 * 0.75 + resid * resid * 0.2) * saturate(dMid.g * 2.2 - 0.35)), smoothstep(0.6, 5.0, fw));
	float3 wcol = float3(0.93, 0.95, 0.96) * (Ambient * 1.1 + SunColour.rgb * (0.2 + 0.65 * diffuse) * saturate(L.z));
	wcol *= lerp(float3(0.8, 0.88, 0.94), float3(1.04, 1.04, 1.04), smoothstep(0.2, 0.75, lump * 0.6 + fine * 0.2 + marb * 0.2));
	wcol *= lerp(0.84, 1.06, smoothstep(0.1, 0.8, lump * 0.5 + bub * 0.5));
	// It lies on the waves and takes their shape: bright on faces toward the
	// sun, grey-blue on those turned away, and heaped, each lump lit on its
	// sunward side.
	wcol *= lerp(float3(0.5, 0.58, 0.66), float3(1.12, 1.11, 1.08), saturate(0.55 + 2.2 * (diffuse - saturate(L.z))));
	float2 sunward = L.xy / max(length(L.xy), 1e-3);
	float4 dLit = DETAIL(gp + 31.0 + sunward * 0.45, 7.0);
	wcol *= 1 + clamp((dMid.g - dLit.g) * 2.2, -0.3, 0.3) * (1 - smoothstep(0.3, 2.0, fw));
	colour = lerp(colour, wcol, saturate(wc));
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
	float2 warp = float2(noise.Value(wp * 0.21), noise.Value(wp * 0.21 + 17.0)) - 0.5;
	float m1 = 1 - abs(noise.Value(wp * 0.3 + warp * 2.5) * 2.0 - 1.0);
	float m2 = 1 - abs(noise.Value(wp * 0.85 + warp * 1.5 + 5.0) * 2.0 - 1.0);
	float coarse = noise.Value(wp * 0.35 + 5.0) * 0.6 + noise.Value(wp * 0.9 + 2.0) * 0.4;
	float cover = (m1 * 0.6 + m2 * 0.4) * 0.8 + coarse * 0.35;
	float th = 1 - 0.85 * wfm;
	float surf = smoothstep(th, th + 0.2, cover);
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
	float fine = noise.Value(wp * 2.5 + float2(0, SimTime * 0.7)) * 0.5 + noise.Value(wp * 5.3 - float2(SimTime * 0.9, 0)) * 0.5;
	surf = max(surf, smoothstep(0.75, 1.0, wfm) * smoothstep(0.3, 0.7, fine * 0.7 + coarse * 0.5) * (1 - max(hole1, hole2) * 0.3));
	foamCol *= lerp(float3(0.7, 0.8, 0.9), float3(1.08, 1.08, 1.08), smoothstep(0.25, 0.8, fine * 0.6 + coarse * 0.4));
	// Torn into threads and holes by the foam detail, so it reads as foam, not mist.
	float4 w1d = FoamDetail.SampleGrad(FoamDetailSampler, wp / 6.5, wgx / 6.5, wgy / 6.5);
	float4 w2d = FoamDetail.SampleGrad(FoamDetailSampler, wp / 2.1 + 0.43, wgx / 2.1, wgy / 2.1);
	float torn = smoothstep(0.28, 0.62, w1d.r * 0.3 + w1d.g * 0.25 + w2d.r * 0.35 + w2d.a * 0.2 + (wfm - 0.6) * 0.55);
	surf = saturate(surf * lerp(0.7, 1.3, torn));
	surf = lerp(surf, wfm * 0.5, smoothstep(0.3, 3.0, fw));
	colour = lerp(colour, foamCol, saturate(surf));
}

// A thin line of surf along the beaches.
float2 suv = (sim - ShoreBox.xy) / ShoreBox.zw;
float shore = 1;
if (all(suv > 0) && all(suv < 1)) shore = Shore.SampleLevel(ShoreSampler, suv, 0).r;
float lace2 = noise.Value(gp * 0.5) * 0.4 + noise.Value(gp * 1.5) * 0.35 + noise.Value(gp * 4) * 0.25;
float surfLine = saturate(1 - shore * 7) * smoothstep(0.45, 0.8, lace2) * 0.6 * (1 - saturate(fld.y));
float3 froth = float3(0.75, 0.78, 0.8) * (Ambient + SunColour.rgb * diffuse);
// Testing (-ShipFoamDebug): the foam map itself, whitecap foam red, hull foam blue, the box faint green.
if (FoamBox.w > 1.5) return float3(fm.r * 2, inMap * 0.15, fm.b * 2);
return lerp(colour, froth, saturate(surfLine));
