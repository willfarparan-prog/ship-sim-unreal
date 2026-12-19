// The cloud layer, 2 km up (SimCore/CloudField's map, 20 km square, repeating).
// The sky dome (M_Clouds), the water's reflection (ocean_colour.hlsl) and the
// clouds' shadows on the land and boats (M_CloudShadow) all read the same map,
// so the cloud overhead is the one mirrored in the water and the one whose
// shadow crosses the sea. Positions and directions are the engine's (cm, z up).
//   CloudP: x, y how far the layer has drifted (in squares), z the cover 0..1,
//           w how much of it shows (none in thick fog)
//   CloudL: the light on the clouds (the sun's tint times its strength)
struct FCloudLayer
{
	// How far the ray from p along d runs before it meets the layer.
	float Reach(float3 p, float3 d)
	{
		return max(200000.0 - p.z, 1000.0) / max(d.z, 0.015);
	}
	// Where on the map the ray from p along d meets the layer.
	float2 Uv(float3 p, float3 d, float2 drift)
	{
		return (p.xy + d.xy * Reach(p, d)) / 2000000.0 + drift;
	}
	// x how much cloud, y how thick it is, at a place on the map; mip blurs it
	// (log2 of the texels it covers). The map's R is each texel's rank, so
	// R above 1 - cover is that share of the sky.
	float2 Density(Texture2D T, SamplerState S, float2 uv, float cover, float mip)
	{
		float4 a = T.SampleLevel(S, uv, mip);
		float thr = 1 - cover;
		float r = a.r + (a.g - 0.5) * 0.12 * (1 - saturate(mip / 4));
		// Soft by how much the map varies within the blur (A is R squared's mean).
		float soft = 0.05 + 1.7 * sqrt(max(a.a - a.r * a.r, 0.0));
		float dens = smoothstep(thr - soft, thr + soft, r);
		float thick = saturate((a.b - thr) / 0.3 + 0.25);
		return float2(dens, thick);
	}
	// The cloud seen from p along d: its colour, and in a how much it hides
	// what lies behind. toSun is the direction toward the sun.
	float4 Seen(Texture2D T, SamplerState S, float3 p, float3 d, float4 cp, float3 light, float3 toSun, float mip)
	{
		if (d.z <= 0.0 || cp.w <= 0.0) return float4(0, 0, 0, 0);
		float cover = saturate(cp.z);
		float2 uv = Uv(p, d, cp.xy);
		float2 c = Density(T, S, uv, cover, mip);
		if (c.x < 0.002) return float4(0, 0, 0, 0);
		// The side toward the sun is lit, the far side and the thick middle
		// grey: the map a little toward the sun says which way an edge faces.
		float2 sunward = normalize(toSun.xy + float2(1e-4, 0));
		float2 c2 = Density(T, S, uv + sunward * 0.005, cover, mip + 1);
		float lit = saturate(0.6 + (c.y - c2.y) * 2.5 + (c.x - c2.x) * 0.5);
		float3 shadow = float3(0.42, 0.46, 0.53);
		float3 col = lerp(shadow, float3(1, 1, 1), saturate(lit * (1.0 - 0.5 * c.y) + 0.12));
		// Thin edges with the sun behind them glow.
		float toward = saturate(dot(d, toSun));
		col += (1 - c.y) * pow(toward, 12) * 0.8;
		// An overcast is a grey ceiling, brighter toward the sun, with
		// darker rolls where it is thick.
		float over = smoothstep(0.75, 1.0, cover);
		// (An overcast is about three times as bright overhead as at the horizon,
		// CIE's overcast sky: it is what shows the waves' faces under it.)
		float3 grey = float3(1.2, 1.24, 1.3) * (0.85 + 0.3 * pow(toward, 3)) * (1.05 - 0.25 * c.y) * (0.55 + 1.1 * d.z);
		col = lerp(col, grey, over * 0.9);
		// Far off the layer lies in the haze, and toward the horizon an
		// overcast reaches all the way down.
		float horizon = smoothstep(0.0, lerp(0.12, 0.035, over), d.z);
		return float4(col * light, c.x * lerp(0.9, 1.0, over) * horizon * cp.w);
	}
	// How much of the sun gets through the layer to p (1 under a clear sky).
	float Shade(Texture2D T, SamplerState S, float3 p, float3 toSun, float4 cp)
	{
		if (toSun.z <= 0.02 || cp.w <= 0.0) return 1;
		float2 c = Density(T, S, Uv(p, toSun, cp.xy), saturate(cp.z), 1.5);
		return 1 - c.x * lerp(0.72, 0.94, c.y) * cp.w;
	}
};
FCloudLayer cloudLayer;
