// The town's seawalls (M_Seawall, on Game/ShipWorld's shore meshes where an
// ordinary shore runs along a road): the shore's rows stood nearly on end, a
// bulkhead of weathered concrete (Tools/textures/ground.py's scans) with a
// lighter cap, dirt run down from it, and the tide's dark slimy band; past its
// foot the sea bed in the mesh's colour.
// Inputs: OldConcreteC/N, ConcreteC/N (colour with roughness in alpha, DirectX
// normal); VA metres along the shore (whole 64s, the rest); VD metres off the
// coastline (and how much a beach: none here); VT the way along the shore (sim
// x, z); VC the vertex colour; WorldPos (cm); NG the vertex normal; PD the
// pixel's depth (cm). Returns the base colour; N (world) and Roughness.
struct FWall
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
};
FWall W;

float A = VA.x * 64.0 + VA.y;
float h = WorldPos.z / 100;  // metres above the sea
float d = VD.x;
float dist = PD * 0.01;
float3 Ng = normalize(NG);
float3 Tu = float3(-VT.y, VT.x, 0);
Tu = normalize(Tu - Ng * dot(Ng, Tu) + float3(1e-5, 0, 0));
float3 Tv = cross(Tu, Ng);
Tv *= Tv.z > 0 ? -1 : 1;  // down the face

// On the face: metres along, metres down from the top.
float2 q = float2(A, 2.5 - h);
float2 dqx = ddx(q), dqy = ddy(q);
#define TEX(T, at, m) T.SampleGrad(T##Sampler, (at) / (m), dqx / (m), dqy / (m))
#define NRM(T, at, m) (T.SampleGrad(T##Sampler, (at) / (m), dqx / (m), dqy / (m)).rg * 2 - 1)

// The cap: a smoother pour along the top, 35 cm deep.
float cap = smoothstep(2.1, 2.2, h);
float4 c = TEX(OldConcreteC, q, 1.5);
float2 n = NRM(OldConcreteN, q, 1.5);
if (cap > 0.01)
{
	c = lerp(c, TEX(ConcreteC, q, 2.0), cap);
	n = lerp(n, NRM(ConcreteN, q, 2.0), cap);
	c.rgb *= lerp(1.0, 1.12, cap);
}
// A cool grey, as Miami's bulkheads are; the cap brighter.
float grey = dot(c.rgb, float3(0.3, 0.59, 0.11));
float3 colour = lerp(c.rgb, grey * float3(0.97, 1.0, 1.03), 0.75) * lerp(1.0, 1.35, cap) * (0.85 + 0.3 * W.Value(float2(A / 23, 0.5)));
// Dirt and rust run down from the cap, in streaks.
float streak = smoothstep(0.55, 0.85, W.Value(float2(A * 1.7, h * 0.12)) * 0.7 + W.Value(float2(A * 6.1, 3.3)) * 0.3);
colour *= 1 - 0.3 * streak * (1 - cap) * saturate((2.2 - h) / 1.5);
// The tide: damp dark from a metre up, black-green slime and barnacles at the water.
float damp = 1 - smoothstep(0.5, 1.1 + 0.2 * W.Value(float2(A / 3, 1.5)), h);
float slime = 1 - smoothstep(0.1, 0.5 + 0.15 * W.Value(float2(A / 2, 7.5)), h);
colour = lerp(colour, colour * 0.6, damp);
colour = lerp(colour, float3(0.035, 0.045, 0.03) * (0.7 + 0.6 * W.Value(q * float2(3, 9))), slime);
float Rough = lerp(c.a, 0.3, max(damp * 0.6, slime));

// Past the wall's foot (under water): the sea bed as the shore's rows colour it.
float bed = smoothstep(0.85, 1.3, d);
colour = lerp(colour, VC.rgb * 0.8, bed);
Rough = lerp(Rough, 0.6, bed);
n *= (1 - bed) * (1 - smoothstep(60.0, 400.0, dist));

float3 nT = normalize(float3(n, 1));
N = normalize(Tu * nT.x + Tv * nT.y + Ng * nT.z);
Roughness = Rough;
return colour;
