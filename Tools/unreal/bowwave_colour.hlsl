// The water a bow throws up (SimCore/BowWave's skin): the same water as the sea
// round it (ocean_colour.hlsl), lifted, with the white water tumbling down its
// face and streaming aft in it. White water is not paint on a green sheet: it is
// a heap of bubbles and drops, lit like snow, over water so full of bubbles that
// it is milky; only where nothing breaks does the lifted water itself show, as
// dark as the sea, with a little light through its thin top.
// Foam: how white (0..1), Churn: how full of bubbles the water under it is,
// Body: how solidly the lifted water shows. Grain: the size of its lumps (m).
struct FBowFoam
{
	// Which way the lumps lean: their height's slope over the surface, from the
	// screen's derivatives (Mikkelsen's surface gradient), so each is lit on its
	// sunward side.
	float3 Bump(float3 N, float3 P, float h, float much)
	{
		float3 sx = ddx(P), sy = ddy(P);
		float3 r1 = cross(sy, N), r2 = cross(N, sx);
		float det = dot(sx, r1);
		float3 g = sign(det) * (ddx(h) * r1 + ddy(h) * r2);
		return normalize(max(abs(det), 1e-5) * N - clamp(g * much, -2.5 * abs(det), 2.5 * abs(det)));
	}
};
FBowFoam bow;
float3 L = normalize(SunDirection.xyz);
float sunUp = smoothstep(-0.05, 0.1, L.z), high = saturate(L.z);
float3 sun = SunColour.rgb;
float3 light = Ambient + sun * high;

// --- The white water ---
// Carried aft along the hull with the water, fanning out as the wave spreads,
// in the foam detail texture (SimCore/FoamDetail: R bubble walls, G lumps, B
// streaks, A speckle) at the size real foam is, at three sizes, the smaller
// ones running over the larger as it tumbles.
float along = Flow.x - FlowPast * 0.75;
float2 at = float2(along, Flow.y);
float fw = max(max(length(ddx(WPos)), length(ddy(WPos))) * 0.01, 1e-3);  // metres a pixel covers
float4 big = FoamDetail.Sample(FoamDetailSampler, at / (7.5 * Grain) + float2(0.37, Time * 0.012));
float4 mid = FoamDetail.Sample(FoamDetailSampler, at / (2.7 * Grain) + float2(Time * 0.05, 0.61 - Time * 0.07));
float4 fine = FoamDetail.Sample(FoamDetailSampler, at / 1.05 + float2(0.13 - Time * 0.09, Time * 0.13));
float4 torn = FoamDetail.Sample(FoamDetailSampler, float2(Flow.y / (3.4 * Grain), along / (13.0 * Grain)));
float d = saturate(Foam);
float lump = big.g * 0.45 + mid.g * 0.35 + fine.g * 0.2;                      // middle about 0.56
float froth = mid.r * 0.45 + fine.r * 0.4 + fine.a * 0.25;
// Thick foam is a solid heap; as it thins it opens into holes, then threads,
// drawn out along the flow, then single bubbles.
float field = 0.56 + (lump - 0.56) * 1.5 + (froth - 0.45) * 0.5 + (torn.b - 0.4) * 0.45 * (1 - 0.6 * d);
float th = lerp(0.98, 0.28, smoothstep(0.0, 0.95, d));
float cov = smoothstep(th - 0.03, th + lerp(0.08, 0.16, d), field) * smoothstep(0.02, 0.12, d);
float film = smoothstep(th - 0.2, th, field) * (0.15 + 0.3 * smoothstep(0.35, 0.75, froth)) * smoothstep(0.02, 0.2, d);
float solid = smoothstep(0.85, 1.0, d) * 0.7;
cov = lerp(cov * lerp(0.82, 1.0, smoothstep(0.25, 0.6, froth)), max(cov, 0.93), solid);
float white = saturate(max(cov, film));
// (Too far off to see the holes: the share of the water they leave covered.)
white = lerp(white, saturate(d * 1.05), smoothstep(0.12, 0.6, fw / Grain));

// Its lumps stand up from the surface.
float heapH = (big.g * 0.5 + mid.g * 0.32 + fine.g * 0.1 + fine.r * 0.05) * 30.0 * Grain;  // cm
float3 nf = bow.Bump(n, WPos, heapH, lerp(0.5, 1.0, d) * (1 - smoothstep(0.1, 0.5, fw / Grain)));
// Light gets into a heap of bubbles and spreads: no side of it is dark, and it
// is as white as the foam lying on the sea beside it.
float3 nl = normalize(nf + float3(0, 0, 1.3));
float diffuse = saturate(dot(nl, L));
float wrap = saturate(dot(nl, L) * 0.6 + 0.4);
float upF = saturate(nf.z * 0.5 + 0.5);
float3 snow = float3(0.95, 0.96, 0.97) * (Ambient * lerp(1.0, 1.25, upF) + sun * (0.2 + 0.32 * wrap + 0.52 * diffuse) * smoothstep(0.0, 0.3, L.z) * lerp(high, 1, 0.35));
// The hollows between its lumps are bluer and darker.
float hollow = smoothstep(0.4, 0.62, lump * 0.6 + froth * 0.4);
snow *= lerp(float3(0.62, 0.75, 0.84), float3(1.08, 1.08, 1.07), hollow);

// --- The water ---
float NdV = saturate(dot(n, V));
float F = 0.02 + 0.98 * pow(1 - NdV, 5) * 0.75;
// (as ocean_colour.hlsl's: deep, scatter, WaterTune.z)
float3 deep = lerp(float3(0.0005, 0.005, 0.05), float3(0.012, 0.034, 0.032), Murk) * 1.3;
float3 scatter = lerp(float3(0.002, 0.02, 0.10), float3(0.032, 0.105, 0.078), Murk) * 1.3;
float3 lightIn = Ambient + sun * lerp(high, saturate(dot(n, L)), 0.65);
float3 body = lerp(deep, scatter, saturate(0.16 + 0.2 * NdV * NdV)) * lightIn;
// Its thin top lets the sun through, blue-green, only with the sun beyond it.
float through = pow(saturate(dot(V, -normalize(L + n * 0.4))), 3) * sunUp;
body += lerp(float3(0.012, 0.10, 0.12), float3(0.035, 0.17, 0.10), Murk) * sun * through * 0.5 * saturate(1 - d);
// Bubbles in it: pale and milky, the more the harder it is churned.
float3 tint = scatter + float3(0.004, 0.026, 0.055);
float3 milk = lerp(tint * (light * 2.0 + sun * high * 0.6), float3(0.17, 0.38, 0.45) * (Ambient * 0.75 + sun * high * 0.25), smoothstep(0.25, 0.9, Churn) * 0.6);
float cloud = saturate(Churn * 1.15) * lerp(0.55, 1.0, smoothstep(0.35, 0.75, big.g * 0.6 + torn.g * 0.4));
body = lerp(body, milk, cloud * 0.8);
float3 col = lerp(body, Sky * 1.2, F * lerp(0.6, 0.15, cloud));  // (torn up: it mirrors little)
float3 H = normalize(L + V);
col += sun * pow(max(dot(n, H), 0), 260) * 7 * (0.02 + 0.98 * pow(1 - saturate(dot(V, H)), 5)) * sunUp * (1 - cloud * 0.6);

col = lerp(col, snow, white);
// The lifted water hides what is behind it, its edge as ragged as its foam;
// white water has its own edges.
float ragged = smoothstep(0.0, 0.55, Body + (lump - 0.56) * 0.9 * (1 - Body) * Body * 4);
Opacity = saturate(max(ragged * 0.97, white));
return col;
