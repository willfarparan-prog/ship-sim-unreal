// The water piled against the hull: thin, lifted water that the light gets
// through (greener and brighter than the deep sea, most of all toward the
// sun), the sky it reflects, and the white water streaming aft in it.
// Opacity: only lifted water shows (the game's vertex alpha), foam more.
struct FBowNoise
{
	float Hash(float2 p)
	{
		float3 p3 = frac(float3(p.xyx) * 0.1031);
		p3 += dot(p3, p3.yzx + 33.33);
		return frac((p3.x + p3.y) * p3.z);
	}
	float Value(float2 p)
	{
		float2 i = floor(p), f = frac(p);
		float2 u = f * f * (3 - 2 * f);
		return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), u.x), lerp(Hash(i + float2(0, 1)), Hash(i + 1), u.x), u.y);
	}
};
FBowNoise nz;
float3 L = normalize(SunDirection.xyz);
float NdV = saturate(dot(n, V));
float F = 0.02 + 0.98 * pow(1 - NdV, 5);
float sunUp = smoothstep(-0.05, 0.1, L.z);
float3 sun = SunColour.rgb;
float3 light = Ambient + sun * max(L.z, 0) * 0.12;
// The same water as the sea round it (ocean_colour.hlsl), milkier inshore.
float3 deep = lerp(float3(0.006, 0.030, 0.055), float3(0.008, 0.045, 0.045), Murk);
float3 scatter = lerp(float3(0.012, 0.13, 0.12), float3(0.02, 0.14, 0.10), Murk);
float3 glow = Murk * float3(0.010, 0.030, 0.028);
float sss = pow(saturate(dot(V, -normalize(L + n * 0.4))), 3) * sunUp;
float3 body = deep * light + scatter * (light * 0.55 + sun * sss * 0.5);
body += glow * (light + sun * max(L.z, 0) * 0.35);
float3 H = normalize(L + V);
float3 spec = sun * pow(max(dot(n, H), 0), 400) * 16 * F * sunUp;
float3 col = lerp(body, Sky, F) + spec;

// White water, carried aft along the hull at the speed the water passes it
// and fanning out from the stem as the wave spreads: long streaks leaning
// outward. Thick, a churned mass of lumps; thin, curling threads and patches.
// Sized with the wave (U^2/g): big ships tear bigger patches.
float along = Flow.x - FlowPast;
float fan = Flow.y / (1 + 0.12 * max(Flow.x, 0) / Scale);
float2 sp = float2(along * 0.55, fan * 2.2) / Scale;
float2 warp = float2(nz.Value(sp * 0.7 + 3), nz.Value(sp * 0.7 + 7)) - 0.5;
float streak = nz.Value(float2(along * 0.25, fan * 3) / Scale) * 0.65 + nz.Value(float2(along * 0.6, fan * 6) / Scale + 9) * 0.35;
float fine = nz.Value(sp * 9 + float2(0, Time * 1.5)) * 0.5 + nz.Value(sp * 19 - float2(Time * 2.1, 0)) * 0.5;
float d = Foam * (0.55 + 0.8 * streak);
float2 q = sp * 1.6 + warp * 2.2;
float lumps = nz.Value(q) * 0.5 + nz.Value(q * 2.3 + 5) * 0.3 + nz.Value(q * 5.1 + float2(Time * 0.8, 0)) * 0.2;
float cov = smoothstep(0.92 - d, 1.12 - d, lumps);
float rid = 1 - abs(nz.Value(q * 1.3 + 11 + warp) * 2 - 1);
float threads = smoothstep(0.8, 0.96, rid) * smoothstep(0.05, 0.4, d) * smoothstep(0.3, 0.6, nz.Value(q * 0.6 + 21) + d * 0.4);
float foam = max(cov, threads * 0.75) * (0.8 + 0.2 * fine);
// Once the pattern is only a few pixels across, an even shade.
foam = lerp(foam, d * 0.8, smoothstep(0.15, 0.6, length(fwidth(sp * 4.1))));
foam = saturate(foam);

// Foam: sunlit tops warm white, faces turned away blue from the sky, thin
// foam tinted by the bubbly water under it.
float diffuse = max(dot(n, L), 0);
float upF = saturate(n.z * 0.5 + 0.5);
float lit = max(L.z, 0);
float3 foamCol = float3(0.95, 0.97, 0.98) * (Ambient * (0.75 + 0.35 * upF) + sun * lit * (0.15 + 0.85 * diffuse) * 0.28);
float3 tint = scatter + float3(0, 0.015, 0.06);
float3 under = tint * (light * 2.4 + sun * lit * 0.8) + light * 0.03;
foamCol = lerp(under + light * 0.12, foamCol, smoothstep(0.2, 0.8, foam));
foamCol *= lerp(float3(0.82, 0.88, 0.94), 1.04, smoothstep(0.25, 0.8, lumps * 0.7 + fine * 0.3));
// Bubbles under the surface light the water up turquoise before it turns white.
col = lerp(col, under, clamp(Foam * 0.6, 0, 0.5));
col = lerp(col, foamCol, foam);
Opacity = saturate(Alpha * lerp(0.8, 1.0, foam));
return col;
