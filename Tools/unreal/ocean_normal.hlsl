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
float2 slope = D0.xy + D1.xy + D2.xy;
float height = x0.y * shc.x + x1.y * shc.y + x2.y * shc.z;
// Slope of the displaced surface: the sideways squeeze steepens the crests.
// (Sim axes: x east, y up, z south.)
float3 ns = float3(-slope.x / max(1 + a01 + D2.z, 0.25), 1, -slope.y / max(1 + b01 + D2.w, 0.25));
float J = (1 + a01) * (1 + b01) - cross01 * cross01; // below 1 where crests squeeze together
// The squeeze measured against the sea here, not the open ocean's: shelter
// scales each tile, and with it how far J strays from 1. (A floor, so the
// calmest corners don't foam over their ripples.)
float jScale = max(sqrt(shc.x * shc.x * JParts.x + shc.y * shc.y * JParts.y) / max(JParts.z, 1e-4), 0.25);
float Jn = 1 + (J - 1) / jScale;

// --- The boat's own wake: slopes, foam, bubbles ---
float wakeFoam = 0, aer = 0, boil = 0;
float2 wakeN = 0, wp = 0;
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
		wakeN = -float2(hx1 - hx0, hz1 - hz0) / (2 * cellM) * wf;
		float4 wk = Wake.SampleLevel(WakeSampler, wuv, 0);
		height += wk.r * wf;
		wakeFoam = wk.g * wf;
		aer = wk.b * wf;
		boil = wk.a * wf;
		wp = (wuv - 0.5) * WakeBox.z + WakeAnchor.xy;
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
float slick = max(smoothstep(0.02, 0.5, boil + 0.5 * aer), surfBreak * 0.6);

// --- Ripples, finer than the smallest tile ---
// A repeating square of small waves (Ripple: slopes and slope squared, from
// SimCore/RippleDetail) laid four times: two sizes, each turned either side of
// the wind and sliding its own way, so they cross and never look still. The
// turning and sliding use whole numbers, so the wrapped position and clock
// never show a seam. Far off the mips smooth the slopes away, and what they
// lose blurs the reflection instead.
float2 u = float2(P.x - Origin.w, P.y + Origin.z); // metres, Unreal axes
float windAngle = atan2(WindDir.y, WindDir.x);
// Slope variance in ripples: Cox and Munk's for the wind (m/s), less what the
// FFT tiles carry already; less where sheltered, nearly flat where churned.
float mss = (0.003 + 0.00512 * min(Wind, 35) * 0.514) * 0.6 * lerp(0.45, 1, amp) * (1 - 0.75 * slick);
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
	// Slides down its own direction at about the speed of its middle waves.
	float speed = (j < 2 ? 1.3 : 0.65) * (1 + 0.17 * j);
	uv -= float2(round(speed * 3600 / size) / 3600 * SimTime, 0);
	uv += float2(0.37, 0.61) * j;
	float4 t = Ripple.Sample(RippleSampler, uv);
	rip += (axis * t.r + float2(-axis.y, axis.x) * t.g) * perLayer;
	lost += max(t.b - dot(t.rg, t.rg), 0) * perLayer * perLayer;
}

// To Unreal's axes (X north, Y east, Z up).
float3 n = float3(-ns.z, ns.x, ns.y);
n.xy -= rip * n.z;
n.y += wakeN.x;
n.x -= wakeN.y;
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
// The sky light's lower half is black, so the blur is held back (SkyRough) and
// a rough sea looks a little higher up the sky, as its tilted facets do.
SkyRough = min(Roughness, WaterTune.x);
Reflection = normalize(float3(r.xy, abs(r.z) + 0.015 + WaterTune.y * Roughness * Roughness));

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
WakeData = float4(wakeFoam, aer, boil, bc.x);
WakePos = wp;
Height = height;
return n;
