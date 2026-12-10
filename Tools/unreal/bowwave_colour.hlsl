// The water piled against the hull: thin, lifted water that the light gets
// through (greener and brighter than the deep sea, most of all toward the
// sun), the sky it reflects, and the white water streaming aft in it.
// Opacity: only lifted water shows (the game's vertex alpha), foam more.
float3 L = normalize(SunDirection.xyz);
float NdV = saturate(dot(n, V));
float F = 0.02 + 0.98 * pow(1 - NdV, 5);
float sunUp = smoothstep(-0.05, 0.1, L.z);
float3 sun = SunColour.rgb;
float3 light = Ambient + sun * max(L.z, 0) * 0.12;
// The same water as the sea round it (ocean_colour.hlsl), milkier inshore.
float3 deep = lerp(float3(0.0034, 0.0136, 0.029), float3(0.0102, 0.029, 0.027), Murk);
float3 scatter = lerp(float3(0.0102, 0.068, 0.081), float3(0.027, 0.089, 0.066), Murk);
float3 glow = Murk * float3(0.010, 0.030, 0.028);
float sss = pow(saturate(dot(V, -normalize(L + n * 0.4))), 3) * sunUp;
float3 body = deep * light + scatter * (light * 0.55 + sun * sss * 0.5);
body += glow * (light + sun * max(L.z, 0) * 0.35);
float3 H = normalize(L + V);
float3 spec = sun * pow(max(dot(n, H), 0), 400) * 16 * F * sunUp;
float3 col = lerp(body, Sky, F) + spec;

// White water, carried aft along the hull at the speed the water passes it
// and fanning out from the stem as the wave spreads. Drawn with the foam
// detail texture (SimCore/FoamDetail: R bubbles, G lumps, B streaks, A
// speckle) at the size real foam is, whatever the wave's: threads and holes
// with crisp edges, not a smear. Its mips smooth it with distance.
float along = Flow.x - FlowPast;
float fan = Flow.y / (1 + 0.12 * max(Flow.x, 0) / Scale);
float grow = clamp(sqrt(Scale), 1, 3);  // a little coarser off a big ship
float4 streaks = FoamDetail.Sample(FoamDetailSampler, float2(fan / (7 * grow), along / (26 * grow)));
float4 lumpy = FoamDetail.Sample(FoamDetailSampler, float2(along, fan) / (5.5 * grow) + float2(0.37, Time * 0.03));
float4 froth = FoamDetail.Sample(FoamDetailSampler, float2(along, fan) / (1.9 * grow) + float2(Time * 0.11, 0.61));
float d = saturate(Foam);
float lumps = streaks.b * 0.4 + lumpy.g * 0.4 + froth.r * 0.2;
float cov = smoothstep(0.86 - d * 0.5, 0.94 - d * 0.5, lumps) * smoothstep(0.02, 0.25, d);
// Torn: bubble walls left standing where it thins.
float walls = smoothstep(0.35, 0.7, froth.r + froth.a * 0.4 + (d - 0.7));
float foam = saturate(cov * (0.3 + 0.7 * walls) + smoothstep(0.85, 1.2, d + (lumpy.g - 0.55) * 0.9) * 0.45 * walls);
float fine = froth.g;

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
// Clear water between the foam lets the hull and sea behind show.
Opacity = saturate(Alpha * lerp(0.45, 1.0, foam));
return col;
