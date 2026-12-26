// The surface normal per pixel from the three FFT tiles (slopes, and how the
// sideways motion squeezes the surface), the boat's wake, and small wind
// ripples; also the squeeze (J) now and a moment ago, for whitecaps.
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
	// Value noise repeating every `per` cells, so a pattern laid on the sea's
	// wrapped position (1024 m) shows no seam.
	float ValueP(float2 p, float per)
	{
		float2 i = floor(p), f = frac(p);
		f = f * f * (3 - 2 * f);
		float2 a = i - per * floor(i / per), b = a + 1;
		b -= per * floor(b / per);
		return lerp(lerp(Hash(a), Hash(float2(b.x, a.y)), f.x), lerp(Hash(float2(a.x, b.y)), Hash(b), f.x), f.y);
	}
	float2 Hash2(float2 p)
	{
		p -= 1024.0 * floor(p / 1024.0);
		float3 p3 = frac(float3(p.xyx) * float3(0.1031, 0.1030, 0.0973));
		p3 += dot(p3, p3.yzx + 33.33);
		return frac((p3.xx + p3.yz) * p3.zy);
	}
	// Distance to the nearest and second nearest of a jittered grid of points
	// that wander with t, and the offset from the nearest.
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
	// The squeeze (a, b, c) in tile c (0 or 1) of a history copy, bilinear by
	// hand: the two tiles sit side by side and both repeat.
	float3 Sq(Texture2D t, float2 uv, int c)
	{
		float2 f = frac(uv) * 256.0;
		float2 i0 = floor(f);
		float2 w = f - i0;
		int2 a = int2(i0) & 255;
		int2 b = (a + 1) & 255;
		int o = c * 256;
		float3 v00 = t.Load(int3(o + a.x, a.y, 0)).xyz;
		float3 v10 = t.Load(int3(o + b.x, a.y, 0)).xyz;
		float3 v01 = t.Load(int3(o + a.x, b.y, 0)).xyz;
		float3 v11 = t.Load(int3(o + b.x, b.y, 0)).xyz;
		return lerp(lerp(v00, v10, w.x), lerp(v01, v11, w.x), w.y);
	}
	float HistJ(Texture2D t, float2 uv0, float2 uv1, float3 shc)
	{
		float3 q = Sq(t, uv0, 0) * shc.x + Sq(t, uv1, 1) * shc.y;
		return (1 + q.x) * (1 + q.y) - q.z * q.z;
	}
};
FNoise noise;

float2 sim = float2(Origin.x + P.y, Origin.y - P.x);
float2 suv = (sim - ShoreBox.xy) / ShoreBox.zw;
float shore = 1;
if (all(suv > 0) && all(suv < 1)) shore = Shore.SampleLevel(ShoreSampler, suv, 0).r;
float amp = Shelter * shore;
// Each tile's share of the open-sea waves here (FftSpectrum::shelterCurve): a
// short fetch makes short steep chop, not a small copy of the ocean.
float3 shc = ShelterCurve.SampleLevel(ShelterCurveSampler, float2((saturate(amp) * 32 + 0.5) / 33, 0.5), 0).rgb;
float footprint = max(max(length(ddx(P)), length(ddy(P))), 1e-3); // metres a pixel

// --- The three FFT tiles ---
float2 q = float2(P.y, -P.x);
float2 c0 = (q + TileOff01.xy) / TileSize.x;
float2 c1 = (q + TileOff01.zw) / TileSize.y;
float2 c2 = (q + TileOff2.xy) / TileSize.z;
float ht = 0.5 / 256.0;
float w0 = SeaBlend.x, w1 = SeaBlend.y;
float4 x0 = w0 * X00.Sample(X00Sampler, c0 + ht) + w1 * X10.Sample(X10Sampler, c0 + ht);
float4 x1 = w0 * X01.Sample(X01Sampler, c1 + ht) + w1 * X11.Sample(X11Sampler, c1 + ht);
float4 x2 = w0 * X02.Sample(X02Sampler, c2 + ht) + w1 * X12.Sample(X12Sampler, c2 + ht);
float4 D0 = (w0 * D00.Sample(D00Sampler, c0 + ht) + w1 * D10.Sample(D10Sampler, c0 + ht)) * shc.x;
float4 D1 = (w0 * D01.Sample(D01Sampler, c1 + ht) + w1 * D11.Sample(D11Sampler, c1 + ht)) * shc.y;
float4 D2 = (w0 * D02.Sample(D02Sampler, c2 + ht) + w1 * D12.Sample(D12Sampler, c2 + ht)) * shc.z;
float cross01 = x0.w * shc.x + x1.w * shc.y;
float a01 = D0.z + D1.z;
float b01 = D0.w + D1.w;
// (The chop tiles drawn steeper, to their share of the sea's slope: ChopSlope,
// worked out in Game/ShipOcean. Only the shading.)
float2 slope = D0.xy + (D1.xy + D2.xy) * ChopSlope;
float height = x0.y * shc.x + x1.y * shc.y + x2.y * shc.z;
// Slope of the displaced surface: the sideways squeeze steepens the crests.
// (Sim axes: x east, y up, z south.)
float3 ns = float3(-slope.x / max(1 + a01 + D2.z, 0.25), 1, -slope.y / max(1 + b01 + D2.w, 0.25));
// In a gale the crests are not even: the wind pushes their tops forward, so
// the face down the wind is steep and the back gentle (Toffoli and others,
// wind-sea asymmetry). Only the shading: the boats float on the even waves.
float2 downS = float2(WindDir.y, -WindDir.x);  // down the wind, sim x, z
float alongS = dot(float2(-ns.x, -ns.z), downS);
float gale = smoothstep(0.0, 0.7, height / max(SigHeight, 0.3)) * smoothstep(28.0, 50.0, Wind);
float2 tilt = downS * alongS * gale * (alongS < 0 ? 0.8 : -0.35);
ns.x -= tilt.x;
ns.z -= tilt.y;
float J = (1 + a01) * (1 + b01) - cross01 * cross01; // below 1 where crests squeeze together
// The squeeze measured against the sea here, not the open ocean's: shelter
// scales each tile, and with it how far J strays from 1. (A floor, so the
// calmest corners don't foam over their ripples.)
float jScale = max(sqrt(shc.x * shc.x * JParts.x + shc.y * shc.y * JParts.y) / max(JParts.z, 1e-4), 0.25);
float Jn = 1 + (J - 1) / jScale;

// --- Every boat's wake (Game/ShipWakeField): two grids round the camera ---
// Height and slope (from the texels either side), the fine grid over the
// coarse; and the foam the hulls churn up. (Your own boat's bubbles and boils
// still come from its own simulation, below.)
float gridFoam = 0;
float2 gridN = 0;
if (max(WakeBoxF.w, WakeBoxC.w) > 0.5)
{
	float2 wF = (sim - WakeBoxF.xy) / WakeBoxF.z + 0.5, wC = (sim - WakeBoxC.xy) / WakeBoxC.z + 0.5;
	float fF = WakeBoxF.w > 0.5 ? 1 - smoothstep(0.38, 0.46, max(abs(wF.x - 0.5), abs(wF.y - 0.5))) : 0;
	float fC = WakeBoxC.w > 0.5 ? 1 - smoothstep(0.38, 0.46, max(abs(wC.x - 0.5), abs(wC.y - 0.5))) : 0;
	float3 gC = 0, gF = 0;  // height, slope x, slope z
	float foamC = 0, foamF = 0;
	if (fC > 0)
	{
		float t = 1.0 / WakeBoxC.w, cm = WakeBoxC.z * t;
		float2 m = WakeC.SampleLevel(WakeCSampler, wC, 0).rg;
		gC = float3(m.r, (WakeC.SampleLevel(WakeCSampler, wC + float2(t, 0), 0).r - WakeC.SampleLevel(WakeCSampler, wC - float2(t, 0), 0).r) / (2 * cm),
		            (WakeC.SampleLevel(WakeCSampler, wC + float2(0, t), 0).r - WakeC.SampleLevel(WakeCSampler, wC - float2(0, t), 0).r) / (2 * cm)) * fC;
		foamC = m.g * fC;
	}
	if (fF > 0)
	{
		float t = 1.0 / WakeBoxF.w, cm = WakeBoxF.z * t;
		float2 m = WakeF.SampleLevel(WakeFSampler, wF, 0).rg;
		gF = float3(m.r, (WakeF.SampleLevel(WakeFSampler, wF + float2(t, 0), 0).r - WakeF.SampleLevel(WakeFSampler, wF - float2(t, 0), 0).r) / (2 * cm),
		            (WakeF.SampleLevel(WakeFSampler, wF + float2(0, t), 0).r - WakeF.SampleLevel(WakeFSampler, wF - float2(0, t), 0).r) / (2 * cm));
		foamF = m.g;
	}
	float3 g = lerp(gC, gF, fF) * shore;
	height += g.x;
	gridN = -g.yz;
	gridFoam = lerp(foamC, foamF, fF) * shore;
}

// --- The boat's own wake: slopes, foam, bubbles ---
float wakeFoam = 0, aer = 0, boil = 0;
float2 wakeN = 0;
// (Where the bubbles' patterns are laid: as the boat's own simulation lays them.)
float2 wp = sim + (WakeBox.z > 0 ? WakeAnchor.xy - WakeBox.xy : float2(0, 0));
if (WakeBox.z > 0)
{
	float2 wuv = (sim - WakeBox.xy) / WakeBox.z + 0.5;
	float2 e = abs(wuv - 0.5);
	float wf = 1 - smoothstep(0.4, 0.5, max(e.x, e.y));
	if (wf > 0)
	{
		float texel = WakeBox.w;
		float cellM = WakeBox.z * texel;
		float hx0 = Wake.SampleLevel(WakeSampler, wuv - float2(texel, 0), 0).r;
		float hx1 = Wake.SampleLevel(WakeSampler, wuv + float2(texel, 0), 0).r;
		float hz0 = Wake.SampleLevel(WakeSampler, wuv - float2(0, texel), 0).r;
		float hz1 = Wake.SampleLevel(WakeSampler, wuv + float2(0, texel), 0).r;
		float4 wk = Wake.SampleLevel(WakeSampler, wuv, 0);
		if (max(WakeBoxF.w, WakeBoxC.w) < 0.5)
		{
			wakeN = -float2(hx1 - hx0, hz1 - hz0) / (2 * cellM) * wf;
			height += wk.r * wf;
		}
		wakeFoam = wk.g * wf;
		aer = wk.b * wf;
		boil = wk.a * wf;
		wp = (wuv - 0.5) * WakeBox.z + WakeAnchor.xy;
	}
}
// --- The long wake (Game/ShipWakeField, Tools/unreal/wake_scar.hlsl) ---
// Every boat's bubbles, large and fine, and the slick, for kilometres behind
// her: the turquoise band, then a paler, smoother strip to the horizon.
float scarSlick = 0;
float aerBoat = aer;
if (ScarBox.w > 0.5)
{
	float2 su = (sim - ScarBox.xy) / ScarBox.z + 0.5;
	float sf = (1 - smoothstep(0.4, 0.48, max(abs(su.x - 0.5), abs(su.y - 0.5)))) * shore;
	if (sf > 0)
	{
		float3 sc = Scar.SampleLevel(ScarSampler, su, 0).rgb * sf;
		aer = max(aer, sc.r + sc.g);
		scarSlick = sc.b;
	}
}
// --- The surf on the beaches (surf.hlsl) ---
// Its slope lies along the way out from the shore (the distance map's gradient).
float surfBreak = 0;
float3 fld = shoreSurf.Field(Near, NearSampler, NearBox, Shore, ShoreSampler, ShoreBox, sim);
if (fld.y > 0.001 && fld.x < 600)
{
	float2 duv = (sim - DepthBox.xy) / DepthBox.zw;
	float grid = 400;
	if (all(duv > 0) && all(duv < 1)) grid = Depth.SampleLevel(DepthSampler, duv, 0).r;
	float eta, sl;
	float4 info;
	float3 more;
	shoreSurf.Wave(fld.x, fld.y, grid, sim, SimTime, SurfP, footprint * 2.0, eta, sl, info, more);
	if (abs(sl) > 1e-5)
	{
		float ddx_ = shoreSurf.Field(Near, NearSampler, NearBox, Shore, ShoreSampler, ShoreBox, sim + float2(1, 0)).x - fld.x;
		float ddz_ = shoreSurf.Field(Near, NearSampler, NearBox, Shore, ShoreSampler, ShoreBox, sim + float2(0, 1)).x - fld.x;
		float2 gd = float2(ddx_, ddz_) / max(length(float2(ddx_, ddz_)), 1e-4);
		sl = clamp(sl, -1.2, 1.2);
		ns.x -= sl * gd.x;
		ns.z -= sl * gd.y;
	}
	height += eta;
	surfBreak = info.x;
}
// Turbulence and bubbles flatten the finest ripples (and broken surf).
float slick = max(smoothstep(0.02, 0.5, boil + 0.5 * aerBoat), surfBreak * 0.6);
// A ship's slick damps the ripples less than the oil Cox and Munk spread: in
// radar images ship wakes are 3 to 6 dB darker (the ripples' slopes about half).
slick = max(slick, 0.8 * smoothstep(0.0, 1.0, scarSlick));

// --- Ripples, finer than the smallest tile ---
// A repeating square of small waves (Ripple: slopes and slope squared, from
// SimCore/RippleDetail) laid four times: two sizes, each turned either side of
// the wind and sliding its own way, so they cross and never look still. The
// turning and sliding use whole numbers, so the wrapped position and clock
// never show a seam. Far off the mips smooth the slopes away, and what they
// lose blurs the reflection instead.
float2 u = float2(P.x - Origin.w, P.y + Origin.z); // metres, Unreal axes
float windAngle = atan2(WindDir.y, WindDir.x);
// Gusts (cat's paws): the wind is never even. Patches tens to hundreds of
// metres across, blown down the wind at about its speed, roughen the ripples
// more or less, so the sea shows darker and lighter bands far out. In light
// air they are most of what you see; in a gale the whole sea is rough anyway.
// (The three sizes run at different speeds, so the patches change shape as they
// go. The shader's clock wraps hourly, when the pattern jumps once.)
float3 gs = Wind * 0.514 * 0.8 * float3(1.0, 1.25, 0.8);
float gust = noise.ValueP((u - WindDir.xy * SimTime * gs.x) / 128.0, 8.0) * 0.55
           + noise.ValueP((u - WindDir.xy * SimTime * gs.y) / 64.0 + 3.7, 16.0) * 0.3
           + noise.ValueP((u - WindDir.xy * SimTime * gs.z) / 32.0 + 9.1, 32.0) * 0.15;
gust = smoothstep(0.22, 0.82, gust);
float gustSpread = lerp(0.85, 0.3, saturate((Wind - 6) / 30));
float gustK = lerp(1 - gustSpread, 1 + gustSpread * 0.8, gust);
// Slope variance in ripples: Cox and Munk's for the wind (m/s), less what the
// FFT tiles carry already; less where sheltered, nearly flat where churned.
float mss = (0.003 + 0.00512 * min(Wind, 35) * 0.514) * 0.6 * lerp(0.45, 1, amp) * (1 - 0.75 * slick) * gustK;
float perLayer = sqrt(mss / 8) * RippleGain;  // each component of each of the four
float2 rip = 0;
float lost = 0;
for (int j = 0; j < 4; j++)
{
	// Tile about 11 m (j 0, 1) or 3.1 m (j 2, 3) across.
	float across = j < 2 ? 11.0 : 3.1;
	float angle = windAngle + (j == 0 ? 0.35 : j == 1 ? -0.55 : j == 2 ? 0.8 : -0.2);
	float2 ab = round(float2(cos(angle), sin(angle)) * 1024.0 / across);
	float size = 1024.0 / length(ab);
	float2 axis = ab / length(ab);
	float2 uv = float2(dot(ab, u), dot(float2(-ab.y, ab.x), u)) / 1024.0;
	// (Each wave in it runs at its own speed: M_Ripple draws them every frame.)
	uv += float2(0.37, 0.61) * j;
	float4 t = j < 2 ? Ripple.Sample(RippleSampler, uv) : RippleFine.Sample(RippleFineSampler, uv);
	rip += (axis * t.r + float2(-axis.y, axis.x) * t.g) * perLayer;
	lost += max(t.b - dot(t.rg, t.rg), 0) * perLayer * perLayer;
}

// To Unreal's axes (X north, Y east, Z up).
float3 n = float3(-ns.z, ns.x, ns.y);
n.xy -= rip * n.z;
n.y += wakeN.x + gridN.x;
n.x -= wakeN.y + gridN.y;
// Boils: water welling up behind the screws in smooth domes.
float4 bc = float4(1, 1, 0, 0);
if (boil > 0.01)
{
	float2 bw = float2(noise.Value(wp * 0.3 + 1.0), noise.Value(wp * 0.3 + 8.0)) - 0.5;
	bc = noise.Cells(wp / max(BoilScale, 0.3) + bw * 1.4, SimTime * 1.3);
	float kb = boil * 0.16 * smoothstep(0, 0.5, bc.x) * smoothstep(0, 0.12, bc.y - bc.x);
	n.y += bc.z * kb;
	n.x -= bc.w * kb;
}
n = normalize(n);
float facing = dot(n, V);
if (facing < 0.03) n = normalize(n + V * (0.03 - facing));

float3 r = reflect(-V, n);
// What the pixel can no longer resolve blurs the reflection instead.
// (the ripple slopes the mips smoothed away add to it)
Roughness = saturate(sqrt(0.0036 + 2 * lost) + 0.3 * saturate(footprint / 12) + 0.003 * Wind * saturate(footprint));
// The slope variance finer than this pixel (both axes together), for the sun's
// glitter (ocean_colour.hlsl): the ripples the mips smoothed away, what the
// FFT tiles lose to theirs (tile 2's texels are about 0.1 m), and the
// capillary waves finer than any texture.
float fftLost = 0.4 * mss / 0.6 * saturate(log2(max(footprint / (TileSize.z / 256.0), 1.0)) / 9.0);
// (lost is both axes already: the ripples' four layers carry mss between them, so
// with all of them finer than the pixel, far off, this comes to mss / 0.6, Cox
// and Munk's whole slope variance. Counted twice, as it was, it came to 1.6
// times theirs, which tilted the far sea's reflection up into the darker sky and
// flattened its Fresnel: the far sea half as bright as photographs.)
SlopeVar = lost + fftLost + 0.0015 * (1 - 0.75 * slick);
// The sky light's lower half is black, so the blur is held back (SkyRough): at
// that cap a reflection 2 degrees up still comes out within a tenth of the sharp
// sky. (WaterTune.y lifted it further with roughness, 0.45 by default, a
// workaround from before the cap; it aimed the far sea 15 to 30 degrees up, into
// sky three times darker than the haze it mirrors. Now 0: the tilted facets'
// own lean, below, is what lifts it.)
SkyRough = min(Roughness, WaterTune.x);
// Toward the horizon only the facets leaning this way are seen, and they mirror
// the sky well above it.
float lean = 1.6 * sqrt(SlopeVar * 0.5) * pow(saturate(1 - abs(V.z)), 4);
Reflection = normalize(float3(r.xy, abs(r.z) + 0.015 + WaterTune.y * Roughness * Roughness + lean));

// --- Crests breaking now, and a moment ago ---
float4 sq = float4(Jn, 2, 2, 2);
// (Inside the foam map, which remembers the foam itself, the history is not needed.)
float2 fuv = abs((sim - FoamBox.xy) / FoamBox.z);
bool inMap = FoamBox.w > 0.5 && max(fuv.x, fuv.y) < 0.4;
if (FoamP.x > -0.5 && footprint < 8 && !inMap)
{
	sq.y = 1 + (noise.HistJ(Hist0, c0, c1, shc) - 1) / jScale;
	sq.z = 1 + (noise.HistJ(Hist1, c0, c1, shc) - 1) / jScale;
	sq.w = 1 + (noise.HistJ(Hist2, c0, c1, shc) - 1) / jScale;
}
Squeeze = sq;
WakeData = float4(max(wakeFoam, gridFoam), aer, boil, bc.x);
WakePos = wp;
Height = height;
return n;
