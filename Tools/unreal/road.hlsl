// The roads (SimCore/Roads, M_Road), from scanned surfaces (Tools/textures/ground.py):
// asphalt with US lane markings, kerbs, grass verges and sidewalks, bridge
// concrete and the rock of causeway embankments. What each UV holds is in
// SimCore/Roads.h (RoadMesh); the surface is UV2.y:
//   0 a main road's asphalt, 1 a street's, 2 embankment rock, 3 bridge and pier
//   concrete, 4 verge and sidewalk, 5 a parking lot's asphalt, 6 a parking lot's
//   concrete, 7 a port yard's or apron's concrete.
// Inputs: <surface>C (colour, roughness in alpha) and <surface>N (DirectX normal)
// for AspMain, AspStreet, Walk, Walk2, Pavers, Lawn, Wild, Concrete, OldConcrete;
// UV0..UV3; WorldPos (absolute, cm); NG the vertex normal; PD the pixel's depth (cm).
// Returns the base colour; N (world space), Roughness and AO as outputs.
struct FRoad
{
	float Hash(float2 p)
	{
		p -= 1024.0 * floor(p / 1024.0);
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
	// How much of the pixel a line of half width hw at c covers (box-filtered:
	// a line thinner than the pixel fades with its share of it).
	float Line(float x, float c, float hw, float fw)
	{
		return saturate((hw - abs(x - c)) / fw + 0.5) * saturate(2 * hw / fw);
	}
	// Dashes 'on' metres long every 'period', blurred to their share far off.
	float Dash(float v, float period, float on, float fw)
	{
		float t = frac(v / period) * period;
		float sharp = saturate(min(t, on - t) / fw + 0.5) * step(t, on + fw);
		return lerp(sharp, on / period, saturate(fw * 2 / period));
	}
};
FRoad R;

float dist = PD * 0.01;
float2 wp = WorldPos.xy / 100;  // metres
float patch = R.Value(wp / 37) * 0.6 + R.Value(wp / 9 + 13) * 0.3 + R.Value(wp * 0.9 + 71) * 0.1;
int surface = (int)round(UV2.y);

// The frame for the normal maps: Tu the way UV0.x grows (UV3, in sim x and z;
// Unreal's x is sim -z, its y sim x), Tv the way UV0.y grows.
float3 Ng = normalize(NG);
float3 Tu = float3(-UV3.y, UV3.x, 0);
Tu = normalize(Tu - Ng * dot(Ng, Tu) + float3(1e-5, 0, 0));
float3 Tv = cross(Tu, Ng);
int look = (int)round(UV2.x);
if (surface == 4 && (look & 4)) Tv = -Tv;  // the left side's UV0.x runs leftwards
if (surface == 2 || surface == 3) Tv *= Tv.z > 0 ? -1 : 1;  // faces: UV0.y runs down

// Lots and yards: metres along and across their axis (UV3), from the world
// position (their UVs would be too coarse), less where their pattern starts (UV1).
float2 sim = float2(WorldPos.y, -WorldPos.x) / 100;
float2 lot = float2(dot(sim, UV3), dot(sim, float2(UV3.y, -UV3.x))) - UV1;
float2 q = surface >= 5 ? lot : UV0;
float2 dqx = ddx(q), dqy = ddy(q);
#define TEX(T, at, m) T.SampleGrad(T##Sampler, (at) / (m), dqx / (m), dqy / (m))
#define NRM(T, at, m) (T.SampleGrad(T##Sampler, (at) / (m), dqx / (m), dqy / (m)).rg * 2 - 1)

float3 colour = 0.3;
float2 nxy = 0;
Roughness = 0.9;
AO = 1;
// Detail in the normals fades out with distance (the colour carries it there).
float detail = 1 - smoothstep(60.0, 400.0, dist);

if (surface <= 1)
{
	// --- Asphalt: fresh and dark on the main roads, older and greyer on streets ---
	float4 c;
	if (surface == 0)
	{
		c = TEX(AspMainC, q, 2.0);
		nxy = NRM(AspMainN, q, 2.0);
	}
	else
	{
		c = TEX(AspStreetC, q, 4.0);
		nxy = NRM(AspStreetN, q, 4.0);
	}
	// Sun-bleached grey, the main roads' a little darker and fresher.
	colour = lerp(c.rgb, dot(c.rgb, float3(0.3, 0.59, 0.11)), 0.35) * (surface == 0 ? 0.8 : 0.95);
	colour *= 0.82 + 0.36 * patch;
	Roughness = c.a;

	float u = UV0.x, v = UV0.y;
	float halfWidth = UV1.x;
	float code = round(UV1.y);
	float lanes = max(fmod(code, 16), 1);
	int style = (int)floor(code / 16);
	float fu = max(fwidth(u), 1e-3), fv = max(fwidth(v), 1e-3);
	// Lanes of up to 3.66 m from the middle out; what is left either side is shoulder or parking.
	float lw = min(3.66, 2 * max(halfWidth - 0.3, 0.5) / lanes);
	float inner = lanes * lw / 2;

	// Wear, seen from tens of metres: polished wheel paths, the dark oil line down
	// each lane's middle, and patches of newer, blacker asphalt.
	if (abs(u) < inner)
	{
		float across = (u + inner) / lw;  // lanes from the left edge
		float t = (frac(across) - 0.5) * lw;  // metres from this lane's middle
		float wheel = exp(-pow((abs(t) - 0.85) / 0.35, 2));
		float oil = exp(-pow(t / 0.3, 2));
		colour *= (1 + 0.08 * wheel) * (1 - 0.12 * oil);
		Roughness -= 0.06 * wheel;
		float2 cell = float2(floor(v / 8), floor(across));
		float2 inCell = float2(frac(v / 8), frac(across));
		float h = R.Hash(cell + 17.3 * floor(wp / 400));
		if (h > 0.94 && all(inCell > float2(0.1, 0.08)) && all(inCell < float2(0.1 + 0.8 * frac(h * 13.7), 0.92)))
			colour *= 0.82;
	}

	// Lane markings.
	float white = 0, yellow = 0;
	float dash = R.Dash(v, 12, 3, fv);
	if (style & 4)
	{
		// One way: dashed lines between the lanes, yellow on the left edge, white on the right.
		for (int k = 1; k < 8; k++)
			if (k < lanes) white = max(white, R.Line(u, -inner + k * lw, 0.06, fu) * dash);
		if (style & 2)
		{
			yellow = max(yellow, R.Line(u, -inner, 0.075, fu));
			white = max(white, R.Line(u, inner, 0.075, fu));
		}
	}
	else
	{
		if (style & 1)
		{
			// Two way: a double yellow line down the middle, dashed white between the lanes each side.
			yellow = max(R.Line(u, -0.15, 0.06, fu), R.Line(u, 0.15, 0.06, fu));
			float each = max(floor(lanes / 2), 1);
			for (int k = 1; k < 4; k++)
				if (k < each) white = max(white, max(R.Line(u, k * lw, 0.06, fu), R.Line(u, -k * lw, 0.06, fu)) * dash);
		}
		if (style & 2) white = max(white, max(R.Line(u, inner, 0.075, fu), R.Line(u, -inner, 0.075, fu)));
	}
	// Paint wears, and gives way at the junctions.
	float wear = 0.7 + 0.3 * R.Value(float2(v * 0.7, u * 3));
	float show = saturate(UV2.x) * wear;
	white *= show;
	yellow *= show;
	// At a junction of marked roads: a crosswalk of wide white bars just short of
	// the other road, and a stop bar across the lanes coming in.
	float m = UV2.x;
	if (style != 0 && m > 0.04 && m < 0.97 && abs(u) < halfWidth - 0.25)
	{
		float bars = R.Line(frac((u + 0.3) / 1.2) * 1.2, 0.3, 0.3, fu);
		float band = smoothstep(0.06, 0.12, m) * (1 - smoothstep(0.74, 0.8, m));
		white = max(white, bars * band * wear);
		// The lanes coming in are those on the right of the way towards the junction
		// (the markings fade towards it).
		float towards = dot(float2(ddx(m), ddy(m)), float2(ddx(v), ddy(v))) < 0 ? 1 : -1;
		bool coming = (style & 4) ? towards > 0 : u * towards > 0;
		if (coming && abs(u) < inner) white = max(white, (smoothstep(0.83, 0.85, m) - smoothstep(0.92, 0.94, m)) * wear);
	}
	float paint = max(white, yellow);
	colour = lerp(colour, float3(0.62, 0.62, 0.6), white);
	colour = lerp(colour, float3(0.6, 0.42, 0.06), yellow);
	Roughness = lerp(Roughness, 0.55, paint);
	nxy *= 1 - 0.7 * paint;
}
else if (surface == 4)
{
	// --- Kerb, verge, sidewalk, out from the kerb ---
	float d = UV0.x;
	float verge = UV1.x, walk = UV1.y;
	const float kerb = 0.18;
	float4 c;
	if (d < kerb)
	{
		// The kerb's concrete top, a shadowed lip at the road.
		c = TEX(WalkC, q, 2.0);
		c.rgb *= 1.15 * lerp(0.55, 1.0, saturate(d / 0.04));
		nxy = NRM(WalkN, q, 2.0) * 0.5;
	}
	else if (d < kerb + verge)
	{
		// Grass: Miami's mown swales, or rough grass by motorways, on causeways and in the Bahamas.
		float sandy = saturate(R.Value(wp / 6 + 4.1) * 2.2 - 1.45);  // worn patches where cars park
		if (look & 1)
		{
			c = TEX(WildC, q, 1.0);
			nxy = NRM(WildN, q, 1.0);
		}
		else
		{
			c = TEX(LawnC, q, 1.0);
			nxy = NRM(LawnN, q, 1.0);
			c.rgb = lerp(c.rgb, c.rgb * float3(1.15, 1.05, 0.7), sandy);
		}
		c.rgb *= 0.85 + 0.3 * patch;
		// Driveways across the swale, one to most 16 m lots (fifty feet).
		if (!(look & 3))
		{
			float lot = floor(q.y / 16);
			float h = R.Hash(float2(lot, (look & 4) ? 3.1 : 7.9) + 31.7 * floor(wp / 500));
			float at = frac(q.y / 16) * 16;
			float drive = h > 0.35 ? (smoothstep(4.0, 4.1, at) - smoothstep(7.6, 7.7, at)) : 0;
			if (drive > 0)
			{
				float4 cd = TEX(Walk2C, q, 1.0);
				c = lerp(c, cd * float4(0.95, 0.95, 0.95, 1), drive);
				nxy = lerp(nxy, NRM(Walk2N, q, 1.0), drive);
			}
		}
	}
	else
	{
		// The sidewalk, its joints square to the kerb: concrete slabs of two ages, or pavers.
		float2 s = float2(d - kerb - verge, q.y);
		float fs = max(fwidth(s.y), 1e-3);
		if (look & 2)
		{
			c = TEX(PaversC, s, 2.0);
			nxy = NRM(PaversN, s, 2.0);
		}
		else if (R.Value(wp / 160) > 0.55)
		{
			c = TEX(Walk2C, s, 1.0);
			nxy = NRM(Walk2N, s, 1.0);
		}
		else
		{
			c = TEX(WalkC, s, 2.0);
			nxy = NRM(WalkN, s, 2.0);
		}
		c.rgb *= 0.9 + 0.2 * patch;
		// Scored joints every 1.5 m (five feet), down the middle of a wide one.
		if (!(look & 2))
		{
			float joint = R.Line(frac(s.y / 1.5) * 1.5, 0.75, 0.012, fs);
			if (walk > 2.4) joint = max(joint, R.Line(s.x, walk / 2, 0.012, max(fwidth(s.x), 1e-3)));
			c.rgb *= 1 - 0.35 * joint;
		}
	}
	colour = c.rgb;
	Roughness = c.a;
}
else if (surface >= 5 && surface <= 6)
{
	// --- A parking lot: rows of 9 ft stalls, 18 ft deep, either side of a 23 ft aisle ---
	float4 c = surface == 5 ? TEX(AspStreetC, q, 4.0) : TEX(ConcreteC, q, 2.0);
	nxy = surface == 5 ? NRM(AspStreetN, q, 4.0) : NRM(ConcreteN, q, 2.0);
	colour = lerp(c.rgb, dot(c.rgb, float3(0.3, 0.59, 0.11)), 0.4) * (0.85 + 0.3 * patch);
	Roughness = c.a;
	float fx = max(fwidth(q.x), 1e-3), fy = max(fwidth(q.y), 1e-3);
	float across = frac(q.y / 18) * 18;  // 0-5.5 a row of stalls, 5.5-11 the next, 11-18 the aisle
	float inStalls = step(across, 11);
	float stall = frac(q.x / 2.7) * 2.7;
	float lines = R.Line(stall, 0.05, 0.05, fx) * inStalls;
	lines = max(lines, R.Line(across, 5.5, 0.05, fy));  // where the two rows meet
	// Oil under where the cars stand, more in some stalls; the aisle polished.
	float2 cell = float2(floor(q.x / 2.7), floor(q.y / 18) * 2 + step(5.5, across));
	float busy = R.Hash(cell + 7.7);
	float2 inStall = float2(stall - 1.35, across - (across < 5.5 ? 2.2 : 8.3));
	float oil = exp(-dot(inStall / float2(0.6, 1.2), inStall / float2(0.6, 1.2))) * inStalls * busy;
	colour *= 1 - 0.35 * oil;
	Roughness = lerp(Roughness, 0.45, oil * 0.6);
	float paint = lines * (0.6 + 0.4 * R.Value(q * float2(0.7, 2.1)));
	colour = lerp(colour, float3(0.66, 0.66, 0.62), paint);
	Roughness = lerp(Roughness, 0.55, paint);
	nxy *= 1 - 0.7 * paint;
}
else if (surface == 7)
{
	// --- A port's yard or an apron: big poured slabs, oil and rust, worn by the straddle carriers ---
	float4 c = TEX(ConcreteC, q, 2.0);
	float2 n = NRM(ConcreteN, q, 2.0);
	float old = smoothstep(0.45, 0.8, R.Value(q / 31) * 0.7 + R.Value(q / 7.3 + 3) * 0.3) * 0.7;
	if (old > 0.01)
	{
		c = lerp(c, TEX(OldConcreteC, q, 1.5), old);
		n = lerp(n, NRM(OldConcreteN, q, 1.5), old);
	}
	// A cool, pale grey, sun-bleached.
	float grey = dot(c.rgb, float3(0.3, 0.59, 0.11));
	colour = lerp(c.rgb, grey * float3(0.98, 1.0, 1.02), 0.7) * 1.05 * (0.9 + 0.2 * patch);
	float fx = max(fwidth(q.x), 1e-3), fy = max(fwidth(q.y), 1e-3);
	float joint = max(R.Line(frac(q.x / 6) * 6, 3, 0.02, fx), R.Line(frac(q.y / 6) * 6, 3, 0.02, fy));
	colour *= 1 - 0.25 * joint;
	// Small dark drips of oil and hydraulic fluid.
	float stain = smoothstep(0.72, 0.86, R.Value(q / 1.4 + 11) * 0.65 + R.Value(q / 0.35) * 0.35);
	colour *= 1 - 0.4 * stain;
	// The container rows' faded yellow lines, every 13 m, in some yards.
	float rows = smoothstep(0.5, 0.6, R.Value(q / 90 + 4.4));
	float row = R.Line(frac(q.y / 13) * 13, 0.5, 0.05, fy) * rows * (0.3 + 0.35 * R.Value(q * float2(0.3, 1.7)));
	colour = lerp(colour, float3(0.55, 0.43, 0.12), row);
	Roughness = lerp(c.a, 0.45, stain * 0.5);
	nxy = n * (1 - row);
}
else if (surface == 3)
{
	// --- Bridge concrete; weathered and stained by the sea towards the water ---
	float h = WorldPos.z / 100;  // metres above the sea
	float4 c = TEX(ConcreteC, q, 2.0);
	float2 n = NRM(ConcreteN, q, 2.0);
	float old = saturate(1.2 - h / 5 + 0.3 * (R.Value(q / 3) - 0.5));
	if (old > 0.01)
	{
		float4 o = TEX(OldConcreteC, q, 1.5);
		c = lerp(c, o, old);
		n = lerp(n, NRM(OldConcreteN, q, 1.5), old);
	}
	colour = c.rgb * (0.9 + 0.2 * patch);
	// The tide's dark wet band and green slime just over the water.
	float wet = saturate((1.0 - h) / 0.6);
	colour = lerp(colour, colour * float3(0.42, 0.45, 0.36), wet);
	Roughness = lerp(c.a, 0.35, wet);
	nxy = n;
}
else
{
	// --- Rip-rap: grey-brown limestone boulders of a metre or two ---
	float rocks = R.Value(wp * 0.7) * 0.6 + R.Value(wp * 2.3 + 5) * 0.4;
	float h = WorldPos.z / 100;
	Roughness = lerp(0.95, 0.4, saturate((0.6 - h) / 0.5));
	colour = lerp(float3(0.10, 0.095, 0.085), float3(0.36, 0.34, 0.30), rocks) * (0.8 + 0.4 * patch);
	colour *= lerp(1.0, 0.45, saturate((0.6 - h) / 0.5));  // wet at the water
	AO = 0.6 + 0.4 * rocks;
	nxy = float2(R.Value(wp * 1.7) - 0.5, R.Value(wp * 1.7 + 9) - 0.5) * 1.2;
}

nxy *= detail;
float3 nT = normalize(float3(nxy, 1));
N = normalize(Tu * nT.x + Tv * nT.y + Ng * nT.z);
return colour;
