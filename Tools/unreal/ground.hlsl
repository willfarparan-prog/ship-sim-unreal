// The open land of the islands (M_Ground, Game/ShipWorld's island tops): their
// vertex colour, given the grain of scanned grass (Tools/textures/ground.py):
// mown lawn and rough grass in patches tens of metres across, at two scales so
// the scans' 1 m repeat doesn't show. The colour's alpha is how wet the sand is,
// as M_Land's. Sandy and pale colours (no grass) only get the grain, faintly.
// Inputs: LawnC, LawnN, WildC, WildN; VC the vertex colour, VW its alpha; WorldPos (cm); NG the
// vertex normal; PD the pixel's depth (cm). Returns the base colour; N (world
// space) and Roughness as outputs.
struct FGround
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
	float Lum(float3 c) { return dot(c, float3(0.2126, 0.7152, 0.0722)); }
};
FGround G;

float dist = PD * 0.01;
float2 wp = WorldPos.xy / 100;
float3 base = VC.rgb;
float3 Ng = normalize(NG);

// Lawn or rough grass, in patches.
float m = G.Value(wp / 23) * 0.65 + G.Value(wp / 7 + 3.3) * 0.35;
float wild = smoothstep(0.38, 0.62, m);
// Two scales of each, the larger turned, so the 1 m repeat breaks up.
float2 a = wp, b = float2(wp.x * 0.8 - wp.y * 0.6, wp.x * 0.6 + wp.y * 0.8) / 4.3;
float4 lawn = lerp(LawnC.Sample(LawnCSampler, a), LawnC.Sample(LawnCSampler, b), 0.4);
float4 rough = lerp(WildC.Sample(WildCSampler, a), WildC.Sample(WildCSampler, b), 0.4);
float4 grass = lerp(lawn, rough, wild);
// The scans' own average (their last mip), to take only their variation.
float3 mean = lerp(LawnC.SampleLevel(LawnCSampler, 0.5, 12).rgb, WildC.SampleLevel(WildCSampler, 0.5, 12).rgb, wild);
float3 grain = grass.rgb / max(mean, 0.01);

// Grassy land (greener than it is red, not pale sand) takes the grass's colour
// too, kept as bright as the land's own; the rest only its grain.
float green = saturate((base.g - base.r * 0.92) * 25) * saturate((base.g - base.b * 1.15) * 25) * saturate(Ng.z * 4 - 3);
float near = 1 - smoothstep(150.0, 1500.0, dist);
float3 colour = base * lerp(1, grain, lerp(0.35, 0.8, near) * saturate(Ng.z * 4 - 3));
float3 tinted = grass.rgb * (G.Lum(base) / max(G.Lum(mean), 0.01));
colour = lerp(colour, tinted, 0.45 * green);
// Big soft patches of sun-browned and lusher grass.
colour *= 0.88 + 0.24 * G.Value(wp / 61 + 9.1);

float2 nl = LawnN.Sample(LawnNSampler, a).rg * 2 - 1;
float2 nw = WildN.Sample(WildNSampler, a).rg * 2 - 1;
float2 nxy = lerp(nl, nw, wild) * (1 - smoothstep(40.0, 300.0, dist)) * saturate(Ng.z * 4 - 3);
// Unreal's x and y run with the world UV's u and v.
float3 Tu = normalize(float3(1, 0, 0) - Ng * Ng.x);
float3 Tv = normalize(float3(0, 1, 0) - Ng * Ng.y - Tu * dot(Tu, float3(0, 1, 0)));
float3 nT = normalize(float3(nxy, 1));
N = normalize(Tu * nT.x + Tv * nT.y + Ng * nT.z);
Roughness = lerp(0.95, 0.3, VW);
return colour;
