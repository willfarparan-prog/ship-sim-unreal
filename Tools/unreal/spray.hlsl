// Spray (M_Spray, Game/ShipSpray): a quad for each drop, wisp of mist or lump of
// torn white water, turned to face the camera. Lit like the white water it came
// off, so it is grey in the shade, dark at night, and bright with the sun
// beyond it, as spray is.
// Age 0..1 of its life, Seed a random number, Kind 0 a drop, 0.5 mist, 1 torn
// water, A how much it shows. N bulges toward the camera across the quad.
float2 c = UV * 2 - 1;
float r2 = dot(c, c);
float mark;
if (Kind < 0.25)
{
	// A burst of droplets in each sprite, not one soft disc, which piles up into mist.
	float m = 1 - smoothstep(0.0, 1.0, r2);
	float2 g = UV * 9.0, i = floor(g);
	float h = frac(sin(dot(i + floor(Seed * 97.0), float2(12.9898, 78.233))) * 43758.5453);
	float2 o = float2(h, frac(h * 7.31)) - 0.5;
	float bead = smoothstep(0.42, 0.18, length(frac(g) - 0.5 - o * 0.5)) * step(0.3, h);
	mark = m * (0.16 + 1.5 * bead);
}
else
{
	// Torn water: ragged from the start, it opens into holes and threads of drops
	// as it flies apart. Mist is the same, softer and never thick.
	float2 at = UV * lerp(0.13, 0.2, Kind) + frac(Seed * float2(37.13, 91.71));
	float4 big = FoamDetail.Sample(FoamDetailSampler, at);
	float4 small = FoamDetail.Sample(FoamDetailSampler, at * 2.9 + 0.37);
	float ball = 1 - smoothstep(0.05, 1.0, r2);
	float stuff = ball * 1.15 + (big.g - 0.56) * 1.7 + (small.g - 0.56) * 0.7 - 0.12;
	float th = lerp(0.3, 0.95, Age);
	float torn = smoothstep(th, th + 0.4, stuff);
	float drops = smoothstep(0.3, 0.7, small.r * 0.7 + small.a * 0.6);
	torn *= lerp(1.0, 0.25 + 0.95 * drops, smoothstep(0.0, 0.6, Age + (1 - ball) * 0.5));
	float soft = ball * ball * (0.45 + 0.9 * big.g * big.g);
	mark = lerp(soft, torn, step(0.75, Kind)) * smoothstep(1.0, 0.8, r2);
}
Opacity = saturate(mark * A) * Fade;
float3 L = normalize(SunDirection.xyz);
float up = smoothstep(0.0, 0.3, L.z) * lerp(saturate(L.z), 1, 0.35);
float wrap = saturate(dot(normalize(N), L) * 0.5 + 0.5);
float beyond = pow(saturate(dot(-V, L)), 5);
return float3(0.94, 0.96, 0.98) * (Ambient * 1.0 + SunColour.rgb * up * (0.16 + 0.5 * wrap + 0.8 * beyond));
