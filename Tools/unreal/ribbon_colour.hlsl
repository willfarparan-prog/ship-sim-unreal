// The foam trail behind the boats you are not driving and the traffic (the
// browser's vessels/wake.js): dense churn down the middle, broken streaks
// toward the edges, fading with age (the vertex alpha). U runs across the
// trail, V along it. Opacity in the second output.
struct FRibbonNoise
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
};
FRibbonNoise nz;
float across = 1 - abs(UV.x - 0.5) * 2;
// Blobs about three times longer than wide, as the browser paints its texture.
float2 q = float2(UV.x * 26, UV.y * 9);
float blobs = nz.Value(q) * 0.6 + nz.Value(q * 2.3 + 7) * 0.4;
float dots = smoothstep(0.62 - 0.3 * across, 0.8 - 0.3 * across, blobs);
float a = dots * (0.25 + 0.55 * across) * smoothstep(0.0, 0.15, across);
Opacity = saturate(a * Alpha);
// Lit as the sea's own foam is (ocean_colour.hlsl): the sky all round, the sun from above.
float3 L = normalize(SunDirection.xyz);
return float3(0.9, 0.92, 0.94) * (Ambient * 1.1 + SunColour.rgb * saturate(L.z) * 0.3);
