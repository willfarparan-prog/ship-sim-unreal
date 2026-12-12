// Concrete built things drawn in vertex colours (M_Built: the docking job's
// pier, Game/ShipPier): their colour, given the grain of the concrete scans
// (Tools/textures/ground.py) where it is a light, grey colour - fresh concrete
// up top, older and stained low down by the water; other colours (rubber,
// timber, paint) as they are. Projected from the three axes, so no UVs are needed.
// Inputs: ConcreteC/N, OldConcreteC/N; VC the vertex colour; WorldPos (cm); NG
// the vertex normal. Returns the base colour; N (world) and Roughness.
float3 p = WorldPos.xyz / 100;
float h = WorldPos.z / 100;
float3 Ng = normalize(NG);
float3 wt = pow(abs(Ng), 4);
wt /= wt.x + wt.y + wt.z;
float old = saturate((2.0 - h) / 2.5);
float4 cx = lerp(ConcreteC.Sample(ConcreteCSampler, p.yz / 2), OldConcreteC.Sample(OldConcreteCSampler, p.yz / 1.5), old);
float4 cy = lerp(ConcreteC.Sample(ConcreteCSampler, p.xz / 2), OldConcreteC.Sample(OldConcreteCSampler, p.xz / 1.5), old);
float4 cz = lerp(ConcreteC.Sample(ConcreteCSampler, p.xy / 2), OldConcreteC.Sample(OldConcreteCSampler, p.xy / 1.5), old);
float4 c = cx * wt.x + cy * wt.y + cz * wt.z;
float3 mean = lerp(ConcreteC.SampleLevel(ConcreteCSampler, 0.5, 12).rgb, OldConcreteC.SampleLevel(OldConcreteCSampler, 0.5, 12).rgb, old);
float3 grain = c.rgb / max(mean, 0.01);

float lum = dot(VC.rgb, float3(0.2126, 0.7152, 0.0722));
float sat = max(VC.r, max(VC.g, VC.b)) - min(VC.r, min(VC.g, VC.b));
float concrete = saturate((lum - 0.06) * 12) * (1 - saturate(sat * 6));
float3 colour = VC.rgb * lerp(1, grain, concrete);
// The tide's dark band on the piles.
colour *= 1 - 0.45 * concrete * (1 - smoothstep(0.3, 1.2, h));

// Detail normals, from the top face's scan only (the sides keep their own).
float2 nz = lerp(ConcreteN.Sample(ConcreteNSampler, p.xy / 2).rg, OldConcreteN.Sample(OldConcreteNSampler, p.xy / 1.5).rg, old) * 2 - 1;
float3 nT = normalize(float3(nz * concrete * wt.z, 1));
N = normalize(float3(nT.x, nT.y, 0) + Ng * nT.z);
Roughness = lerp(0.8, c.a, concrete);
return colour;
