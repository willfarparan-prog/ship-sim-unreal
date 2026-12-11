// The sand of the shores (M_Beach, on Game/ShipWorld's shore meshes; surf.hlsl
// goes in front). Three Poly Haven scans (Tools/textures/fetch.sh), laid in
// the shore's own coordinates so tracks run along the beach:
//   Aer*   a raked beach, tractor tracks and footprints, 20 m a repeat;
//   Sand*  dry trampled sand, 2 m;
//   Damp*  damp packed sand, 2 m.
// Each: C colour, N normal (DirectX: red along u, green along v), M AO /
// roughness / metal, H height. The scans give the pattern; the colour is the
// mesh's (SimCore/Surf::ShoreRows) times the scans' light and dark.
//
// Inputs: VO the way out to sea and VT the way along the shore (sim x, z), VA
// metres along the shore (whole 64s, the rest), VD metres off the coastline
// and how much a beach, VC the vertex colour and VW its alpha (inland of the
// coastline how overgrown, the two back rows the land's own colour; seaward how
// wet an ordinary shore is), NG the surface's normal, CV toward the camera, PD
// the pixel's depth (cm), PA where it is (cm), SunDirection toward the sun,
// SimTime and SurfP the sea's clock and surf (as the water has them),
// BeachTune: depth of the relief (m), detail contrast, wet band gain, debug (1
// wetness, 2 the shore's coordinates, 3 seaweed red, scrub green, overgrown
// blue); BeachMore: how much seaweed, how much scrub.
// Outputs: the base colour; N the normal (world), Rough, Spec, AO.
struct FSand
{
	float Hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
	float Noise(float2 p)
	{
		float2 i = floor(p), f = frac(p);
		float2 u = f * f * (3 - 2 * f);
		return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), u.x), lerp(Hash(i + float2(0, 1)), Hash(i + 1), u.x), u.y);
	}
	float Lum(float3 c) { return dot(c, float3(0.2126, 0.7152, 0.0722)); }
	float Hash01(uint n)  // as surf.hlsl's (a struct cannot reach shoreSurf)
	{
		n = (n ^ 61u) ^ (n >> 16);
		n *= 9u;
		n ^= n >> 4;
		n *= 0x27d4eb2du;
		n ^= n >> 15;
		return float(n & 0xffffffu) / 16777216.0;
	}
	// Dune scrub cover at a point (in the shore's metres), from how overgrown
	// the row is: clumps with ragged edges, and a tuft here and there on the sand.
	float Scrub(float2 q, float landF, float amount)
	{
		float clump = Noise(q / float2(7.0, 3.5) + 1.7) * 0.65 + Noise(q / float2(2.2, 1.6) + 8.2) * 0.35;
		float cover = saturate((landF * amount * 1.15 - 0.55 + (clump - 0.5) * 0.9) * 5);
		// (Two grids at an angle, multiplied, so a tuft is round, not a square cell.)
		float2 r = float2(q.x * 0.8 - q.y * 0.6, q.x * 0.6 + q.y * 0.8);
		float tuft = Noise(q / 1.3 + 4.4) * Noise(r / 0.9 + 7.3);
		cover = max(cover, smoothstep(0.64, 0.72, tuft) * saturate((landF - 0.12) * 6) * amount);
		return max(cover, smoothstep(0.7, 0.92, landF));
	}
	// How far up the beach (m, sideways) crest n's swash runs: about half the
	// breaker's height up a 1 in 9 face, crest by crest as the surf has them.
	float Reach(float n, float2 sim, float4 surfP, float w)
	{
		uint ni = uint(n);
		float set = 0.72 + 0.28 * sin(6.2831853 * n / 9 + 1.7) + 0.25 * (Hash01(ni) - 0.5);
		float along = 0.85 + 0.15 * sin(0.035 * sim.x - 0.02 * sim.y + 6.2831853 * Hash01(ni + 17u));
		return 9.0 * 0.45 * surfP.x * set * along * w;
	}
};
FSand sand;

float A = VA.x * 64.0 + VA.y;
float d = VD.x;
float w = saturate(VD.y);
float2 q = float2(A, d);  // metres along the shore, metres out to sea
float dist = PD * 0.01;
float2 sim = float2(PA.y, -PA.x) * 0.01;

// The shore's frame in Unreal's axes: along it, out to sea, up from it.
float3 Ng = normalize(NG);
float3 Tw = float3(-VT.y, VT.x, 0);
float3 Ow = float3(-VO.y, VO.x, 0);
Tw = normalize(Tw - Ng * dot(Ng, Tw));
Ow = normalize(Ow - Ng * dot(Ng, Ow) - Tw * dot(Tw, Ow));

float2 dqx = ddx(q), dqy = ddy(q);
#define AER(T, at) T.SampleGrad(T##Sampler, (at) / 20.0, dqx / 20.0, dqy / 20.0)
#define SND(T, at) T.SampleGrad(T##Sampler, (at) / 2.0, dqx / 2.0, dqy / 2.0)
#define DMP(T, at) T.SampleGrad(T##Sampler, (at) / 2.0 + 0.37, dqx / 2.0, dqy / 2.0)

// Where the sand is trampled lumpy, and where the rake's stripes show clean.
float trample = saturate(sand.Noise(q / float2(41, 17) + 3.7) * 1.6 - 0.3);

// --- Relief: tracks, footprints and lumps, near by (parallax) ---
// Heights 0..1 (1 the top); the rays go down from the top through them.
float relief = BeachTune.x * (1 - smoothstep(12.0, 30.0, dist));
float3 V = normalize(CV);
float3 Vt = float3(dot(V, Tw), dot(V, Ow), max(dot(V, Ng), 0.08));
float2 off = 0;
float hHit = 1;
float kS = lerp(0.25, 0.5, trample);
if (relief > 0.002)
{
	const int steps = 14;
	float2 dir = -Vt.xy / Vt.z * relief;
	float hPrev = 1, rayPrev = 1;
	float2 at = q;
	[loop] for (int i = 1; i <= steps; i++)
	{
		float ray = 1 - float(i) / steps;
		float2 here = q + dir * (float(i) / steps);
		float h = AER(AerH, here).r * (1 - kS) + SND(SandH, here).r * kS;
		if (h >= ray)
		{
			// Between this step and the last, where the ray met the surface.
			float a0 = rayPrev - hPrev, a1 = h - ray;
			float k = a0 / max(a0 + a1, 1e-4);
			at = q + dir * ((float(i) - 1 + k) / steps);
			hHit = lerp(rayPrev, ray, k);
			break;
		}
		hPrev = h;
		rayPrev = ray;
		at = here;
		hHit = ray;
	}
	off = at - q;
}
float2 q2 = q + off;

// Shadow of the relief itself, toward the sun (long at evening).
float shade = 0;
float3 L = normalize(SunDirection.xyz);
float3 Lt = float3(dot(L, Tw), dot(L, Ow), dot(L, Ng));
if (relief > 0.002 && Lt.z > 0.02)
{
	float2 toSun = Lt.xy / Lt.z * relief;
	float lenSun = length(toSun);
	if (lenSun > 0.5) toSun *= 0.5 / lenSun;
	[loop] for (int j = 1; j <= 8; j++)
	{
		float t = float(j) / 8 * (1 - hHit);
		float2 here = q2 + toSun * t;
		float h = AER(AerH, here).r * (1 - kS) + SND(SandH, here).r * kS;
		shade = max(shade, (h - (hHit + t)) * 10);
	}
	shade = saturate(shade) * smoothstep(0.02, 0.12, L.z);
}

// --- The scans ---
float4 aC = AER(AerC, q2), aM = AER(AerM, q2);
float4 sC = SND(SandC, q2), sM = SND(SandM, q2);
float4 wC = DMP(DampC, q2), wM = DMP(DampM, q2);
float2 aN = AER(AerN, q2).rg * 2 - 1;
float2 sN = SND(SandN, q2).rg * 2 - 1;
float2 wN = DMP(DampN, q2).rg * 2 - 1;
float aAvg = sand.Lum(AerC.SampleLevel(AerCSampler, float2(0.5, 0.5), 14).rgb);
float sAvg = sand.Lum(SandC.SampleLevel(SandCSampler, float2(0.5, 0.5), 14).rgb);
float wAvg = sand.Lum(DampC.SampleLevel(DampCSampler, float2(0.5, 0.5), 14).rgb);
float contrast = BeachTune.y;
float aVar = pow(max(sand.Lum(aC.rgb) / max(aAvg, 1e-3), 0.05), 0.8 * contrast);
float sVar = pow(max(sand.Lum(sC.rgb) / max(sAvg, 1e-3), 0.05), lerp(0.35, 0.6, trample) * contrast);
float wVar = pow(max(sand.Lum(wC.rgb) / max(wAvg, 1e-3), 0.05), 0.6 * contrast);

// --- Colour: the mesh's sand, patchy over tens of metres, times the scans ---
float m1 = sand.Noise(q / float2(23, 9));
float m2 = sand.Noise(q / float2(71, 31) + 5.3);
float m3 = sand.Noise(q / float2(197, 60) + 11.1);
float tone = 1 + 0.14 * (m1 - 0.5) + 0.12 * (m2 - 0.5) + 0.10 * (m3 - 0.5);
float3 colour = VC.rgb * tone * lerp(float3(1.02, 1.0, 0.95), float3(0.98, 1.0, 1.04), m2);
colour *= aVar * sVar;

// --- Wet: the swash, the soaked band and the damp above it ---
float wl = shoreSurf.Waterline(w);
float up = wl - d;  // metres up the beach from the still waterline (<0: under water)
float wet = up < 0 ? 1 : 0, damp = wet, film = 0, cover = 0, foam = 0, Rsat = 0;
if (w > 0.01)
{
	float H0 = SurfP.x;
	float T = max(SurfP.y, 1);
	float wob = 0.08 * sin(0.021 * sim.x + 0.013 * sim.y) + 0.05 * sin(-0.017 * sim.x + 0.029 * sim.y + 1.3);
	// The bore reaches the waterline about a seventh of the way through its wave.
	float theta = SimTime / T + wob - 0.14;
	float n = floor(theta);
	float p = theta - n;
	float R = H0 > 0 ? sand.Reach(n, sim, SurfP, w) : 0;
	float Rp = H0 > 0 ? sand.Reach(n - 1, sim, SurfP, w) : 0;
	const float pr = 0.3, pd = 0.92;  // up to here it runs up; by here it is back
	float x = p < pr ? R * sin(1.5707963 * p / pr) : (p < pd ? R * cos(1.5707963 * (p - pr) / (pd - pr)) : 0);
	cover = up > 0 ? smoothstep(0.0, 0.12, x - up) : 0;
	// Seconds since the water left this spot (this wave, or the last).
	float since = 99;
	if (up > 0 && up < R && p > pr)
	{
		float pout = pr + (pd - pr) * acos(saturate(up / R)) / 1.5707963;
		if (p > pout) since = (p - pout) * T;
	}
	if (since > 98 && up > 0 && up < Rp)
	{
		float pout = pr + (pd - pr) * acos(saturate(up / Rp)) / 1.5707963;
		since = (p + 1 - pout) * T;
	}
	film = exp(-since / 1.8) * (1 - cover);
	// The bigger waves keep a band soaked, its top edge ragged; above it the
	// sand is damp a few metres more.
	Rsat = 9.0 * 0.45 * H0 * 1.05 * w * BeachTune.z + 0.4
		+ (sand.Noise(float2(A / 3.1, 0.5)) - 0.5) * 0.8 + (sand.Noise(float2(A / 11.0, 7.5)) - 0.5) * 1.2;
	float soaked = 1 - smoothstep(Rsat - 0.12, Rsat + 0.12, up);
	float above = 1 - smoothstep(Rsat, Rsat + 3.0, up);
	wet = max(max(wet, soaked), film);
	damp = max(damp, above);
	// The front's lace as it runs up, and bubbles left in the sheet.
	if (cover > 0)
	{
		float lace = sand.Noise(q2 * float2(1.7, 3.1)) * 0.6 + sand.Noise(q2 * float2(5.3, 7.9) + 2.1) * 0.4;
		float edge = smoothstep(0.6, 0.0, x - up) * (p < pr + 0.08 ? 1 : 0.35);
		foam = saturate(smoothstep(0.45, 0.75, lace) * edge + smoothstep(0.7, 0.9, lace) * 0.3) * cover;
	}
}
// An ordinary shore keeps the mesh's wet edge.
float edgeWet = d > 0 ? VW : 0;
wet = lerp(edgeWet, wet, saturate(w * 3));
damp = lerp(edgeWet, damp, saturate(w * 3));

// --- Dune scrub: sea grape and sea oats, thickening into the land behind ---
float landF = d < 0 ? saturate(VW) : 0;
float scrub = 0, leaf = 0;
float3 scrubColour = 0;
float2 bumpy = float2(sand.Noise(q2 * 9.0 + 1.1), sand.Noise(q2 * 9.0 + 5.7)) - 0.5;
if (landF > 0.001)
{
	scrub = sand.Scrub(q2, landF, BeachMore.y);
	leaf = sand.Noise(q2 * 6.0 + 2.3) * 0.6 + sand.Noise(q2 * 17.0) * 0.4;
	float kind = sand.Noise(q / 3.0 + 6.1);  // dark glossy sea grape, or straw-coloured sea oats
	scrubColour = lerp(float3(0.085, 0.12, 0.04), float3(0.25, 0.25, 0.11), smoothstep(0.45, 0.85, kind)) * (0.55 + 0.9 * leaf);
	// Into the land's own colour at the back, where the island's top takes over.
	// (The two back rows, alpha 1 and 0.85, are in the land's colour.)
	scrubColour = lerp(scrubColour, VC.rgb * (0.8 + 0.4 * leaf), smoothstep(0.86, 0.97, landF));
	// Each clump shades the sand on its far side from the sun.
	if (L.z > 0.02)
	{
		float2 toward = normalize(Lt.xy + 1e-4) * lerp(0.9, 0.25, saturate(Lt.z));
		float behind = sand.Scrub(q2 + toward, landF, BeachMore.y);
		colour *= 1 - 0.5 * behind * (1 - scrub) * smoothstep(0.02, 0.12, L.z);
	}
}

// --- The seaweed: a fresh line of sargassum where the bigger waves reached,
// and an older, drier one higher up; in clumps, heavier on some beaches ---
float weed = 0, weedOld = 0, weedNear = 0;
float3 weedColour = 0;
if (w > 0.01 && BeachMore.x > 0)
{
	float amount = BeachMore.x * w * lerp(0.5, 1.1, smoothstep(0.25, 0.65, sand.Noise(float2(A / 350.0, 3.3))));
	float c1 = Rsat + 1.3 + (sand.Noise(float2(A / 17.0, 1.1)) - 0.5) * 1.6;
	float half1 = 0.35 + 0.55 * sand.Noise(float2(A / 9.0, 2.2));
	float band1 = 1 - smoothstep(0.0, half1, abs(up - c1));
	float c2 = Rsat + 5.5 + (sand.Noise(float2(A / 23.0, 4.4)) - 0.5) * 3.0;
	float band2 = (1 - smoothstep(0.0, 0.6, abs(up - c2))) * 0.5;
	float clumps = smoothstep(0.3, 0.7, sand.Noise(float2(A / 3.7, d / 1.3) + 9.9));
	float strands = sand.Noise(q2 * 7.0) * 0.55 + sand.Noise(q2 * float2(23, 15)) * 0.45;
	float dense1 = band1 * lerp(0.35, 1.0, clumps) * amount;
	float dense2 = band2 * clumps * amount;
	// (The strands' noise is mostly 0.3-0.7, seldom over 0.85: denser, a lower
	// bar to clear; away from the lines, only a stray strand.)
	float bar1 = 0.86 - 0.7 * dense1, bar2 = 0.86 - 0.7 * dense2;
	weed = smoothstep(bar1, bar1 + 0.08, strands) * (1 - cover);
	weedOld = smoothstep(bar2, bar2 + 0.08, strands) * (1 - weed) * (1 - cover);
	weedNear = saturate(max(dense1, dense2) * 1.5) * (1 - cover);
	float3 fresh = lerp(float3(0.26, 0.14, 0.035), float3(0.42, 0.25, 0.07), sand.Noise(q2 * 3.1 + 7.7)) * (0.6 + 0.6 * strands);
	float3 old = float3(0.075, 0.05, 0.03) * (0.7 + 0.6 * strands);
	weedColour = lerp(old, fresh, weed / max(weed + weedOld, 1e-4));
	// The sand among the strands lies in their shade.
	colour *= 1 - 0.25 * weedNear * (1 - weed - weedOld);
}

float3 wetColour = colour / max(aVar * sVar, 0.05) * 0.55 * wVar;
colour = lerp(colour, colour * 0.84, damp * (1 - wet));
colour = lerp(colour, wetColour, wet);
colour *= 1 - 0.45 * shade * (1 - wet);

// Normal: the dry scans, the damp one where wet; the water sheet smooths it.
float kA = lerp(1.0, 0.6, trample);
float2 nxy = aN * kA + sN * kS * 1.2;
nxy = lerp(nxy, wN * 0.7, wet);
nxy *= 1 - cover;
nxy = lerp(nxy, bumpy * 1.6, saturate(scrub + weed + weedOld));
float3 nT = normalize(float3(nxy, 1));
N = normalize(Tw * nT.x + Ow * nT.y + Ng * nT.z);

float roughDry = saturate(lerp(aM.g, sM.g, 0.5) * 1.05);
Rough = lerp(roughDry, 0.32 * wM.g + 0.05, wet);
Rough = lerp(Rough, 0.05, max(film, cover));
Spec = lerp(0.35, 0.5, max(wet, cover));
AO = lerp(aM.r * lerp(1, sM.r, 0.5), 1, wet);

colour = lerp(colour, scrubColour, scrub);
Rough = lerp(Rough, lerp(0.8, 0.45, smoothstep(0.35, 0.75, 1 - leaf)), scrub);
AO = lerp(AO, 0.55 + 0.45 * leaf, scrub);
float weedAll = weed + weedOld;
colour = lerp(colour, weedColour, weedAll);
Rough = lerp(Rough, lerp(0.85, 0.45, weed / max(weedAll, 1e-4)), weedAll);
Spec = lerp(Spec, 0.35, saturate(scrub + weedAll));
AO = lerp(AO, 0.7, weedAll);

// The sheet of water running up: thin, clear, a little green, foam on its front.
float3 sheet = wetColour * 0.8 * float3(0.8, 0.95, 0.95);
colour = lerp(colour, sheet, cover * 0.85);
colour = lerp(colour, float3(0.82, 0.84, 0.84), foam);
Rough = lerp(Rough, 0.6, foam);

if (BeachTune.w > 0.5 && BeachTune.w < 1.5) colour = float3(wet, film, cover);
if (BeachTune.w > 1.5 && BeachTune.w < 2.5) colour = float3(frac(A / 20), frac(d / 20), w);
if (BeachTune.w > 2.5) colour = float3(weed + weedOld * 0.5, scrub, landF);
return colour;
