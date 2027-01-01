// How thick the cloud is at a point (extinction, a metre), for M_CloudVolume.
// P is the place (cm), H its height in the layer 0..1 (Game/ShipWeather sets
// the layer: 1.2 km up, 2.4 km deep). The map is the flat layer's
// (SimCore/CloudField, clouds.hlsl), so the clouds stand where the water
// mirrors them and where their shadows say.
Glow = float3(0, 0, 0);
float2 at = P.xy + CloudP.xy * 2000000.0;
float4 a = Clouds.SampleLevel(CloudsSampler, at / 2000000.0, 0);
float cover = saturate(CloudP.z);
float thr = 1 - cover;
float over = smoothstep(0.75, 1.0, cover);
float inside = a.r + (a.g - 0.5) * 0.12 - thr;
if (inside < -0.02) return float3(0, 0, 0);
// A flat base, and a top as high as the clump is deep; an overcast is an even sheet.
float top = lerp(0.14 + 0.5 * smoothstep(0.0, 0.45, a.b - thr) * lerp(0.7, 1.4, cover), 0.4, over);
float body = saturate(inside / 0.12 + 0.1) * smoothstep(0.0, 0.04, H) * (1 - smoothstep(top * 0.45, top, H));
if (body <= 0.0) return float3(0, 0, 0);
// Carved into billows, big and small, most near the top and edges.
float3 q = float3(at, P.z);
float big = Shape.SampleLevel(ShapeSampler, q / 260000.0, 0).r;
float small = Shape.SampleLevel(ShapeSampler, q / 61000.0, 0).r;
float fine = Shape.SampleLevel(ShapeSampler, q / 23000.0 + 0.37, 0).r;
float carve = ((1 - big) * 0.65 + (1 - small) * 0.45 + (1 - fine) * 0.25) * lerp(1.0, 0.45, over);
float d = saturate((body - carve * (1.25 - 0.6 * body)) * 1.8);
float ext = d * lerp(0.024, 0.014, over) * CloudP.w;
// Light in a thick overcast has bounced so often that it comes out of the base
// grey, from every side: more bounces than the engine follows.
Glow = ext * CloudL.rgb * over * float3(0.2, 0.207, 0.217);
return ext.xxx;
