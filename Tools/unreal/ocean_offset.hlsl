// World position offset (cm): the surface the boats float on. Three FFT tiles
// (the browser's FFT sea, made on the CPU 20 times a second), each held as two
// snapshots that are blended here, plus the waves the boat makes itself.
// P is metres from the middle of the mesh, in Unreal's X (north) and Y (east).
float2 sim = float2(Origin.x + P.y, Origin.y - P.x);
float2 suv = (sim - ShoreBox.xy) / ShoreBox.zw;
float shore = 1;
if (all(suv > 0) && all(suv < 1)) shore = Shore.SampleLevel(ShoreSampler, suv, 0).r;
float amp = Shelter * shore;
// Each tile's share of the open-sea waves here (FftSpectrum::shelterCurve): a
// short fetch makes short steep chop, not a small copy of the ocean.
float3 shc = ShelterCurve.SampleLevel(ShelterCurveSampler, float2((saturate(amp) * 32 + 0.5) / 33, 0.5), 0).rgb;

// Waves shorter than a mesh cell would alias: read a mip as coarse as the cell.
float3 lod = max(log2(Spacing.x * 256.0 / TileSize.xyz) + 0.5, 0);
float2 q = float2(P.y, -P.x); // sim x east, z south, from the mesh middle
float ht = 0.5 / 256.0;
float2 uv0 = (q + TileOff01.xy) / TileSize.x + ht;
float2 uv1 = (q + TileOff01.zw) / TileSize.y + ht;
float2 uv2 = (q + TileOff2.xy) / TileSize.z + ht;
float w0 = SeaBlend.x, w1 = SeaBlend.y;
float3 d = shc.x * (w0 * X00.SampleLevel(X00Sampler, uv0, lod.x).xyz + w1 * X10.SampleLevel(X10Sampler, uv0, lod.x).xyz)
         + shc.y * (w0 * X01.SampleLevel(X01Sampler, uv1, lod.y).xyz + w1 * X11.SampleLevel(X11Sampler, uv1, lod.y).xyz)
         + shc.z * (w0 * X02.SampleLevel(X02Sampler, uv2, lod.z).xyz + w1 * X12.SampleLevel(X12Sampler, uv2, lod.z).xyz);

// Every boat's wake (Game/ShipWakeField): two grids round the camera, the
// fine one over the coarse, each faded out before its edge (where it soaks
// up the waves). With them on, they draw your boat's wake too.
bool wakeGrids = max(WakeBoxF.w, WakeBoxC.w) > 0.5;
if (wakeGrids)
{
	float2 wF = (sim - WakeBoxF.xy) / WakeBoxF.z + 0.5, wC = (sim - WakeBoxC.xy) / WakeBoxC.z + 0.5;
	float fF = WakeBoxF.w > 0.5 ? 1 - smoothstep(0.38, 0.46, max(abs(wF.x - 0.5), abs(wF.y - 0.5))) : 0;
	float fC = WakeBoxC.w > 0.5 ? 1 - smoothstep(0.38, 0.46, max(abs(wC.x - 0.5), abs(wC.y - 0.5))) : 0;
	float hC = fC > 0 ? WakeC.SampleLevel(WakeCSampler, wC, 0).r * fC : 0;
	float hF = fF > 0 ? WakeF.SampleLevel(WakeFSampler, wF, 0).r : 0;
	d.y += lerp(hC, hF, fF) * shore;
}
// The waves the boat makes: the free surface of its wake simulation plus the
// hull's own pressure at its edge (summed on the CPU). (Only without the grids.)
if (WakeBox.z > 0 && !wakeGrids)
{
	float2 wuv = (sim - WakeBox.xy) / WakeBox.z + 0.5;
	float2 e = abs(wuv - 0.5);
	float wf = 1 - smoothstep(0.4, 0.5, max(e.x, e.y));
	if (wf > 0) d.y += Wake.SampleLevel(WakeSampler, wuv, 0).r * wf;
}
// The surf on the beaches (surf.hlsl): square to the shore, slowing and
// steepening as it shoals, then breaking. The boats feel the same (SimCore/Surf).
float3 fld = shoreSurf.Field(Near, NearSampler, NearBox, Shore, ShoreSampler, ShoreBox, sim);
if (fld.y > 0.001 && fld.x < 600)
{
	float2 duv = (sim - DepthBox.xy) / DepthBox.zw;
	float grid = 400;
	if (all(duv > 0) && all(duv < 1)) grid = Depth.SampleLevel(DepthSampler, duv, 0).r;
	float eta, sl;
	float4 info;
	float3 more;
	shoreSurf.Wave(fld.x, fld.y, grid, sim, SimTime, SurfP, Spacing.x * 2.0, eta, sl, info, more);
	d.y += eta;
}
// Sim (x east, y up, z south) to Unreal (X north, Y east, Z up), in cm.
return float3(-d.z, d.x, d.y) * 100;
