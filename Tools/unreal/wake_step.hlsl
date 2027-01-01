// The wake grid's second pass (M_WakeStep, Game/ShipWakeField): one step of
// the waves, the same linear deep-water equation as SimCore/WakeSim (iWave):
//   h_next = h A - h_prev B - C (K * src)
// with K the same 9 x 9 vertical-derivative kernel (fully symmetric, so 15
// weights by |dx|, |dy|), src the surface plus the hulls' pressure
// (Tools/unreal/wake_src.hlsl). That is what makes a wake the classic V of
// diverging and transverse waves, for every boat at once. And the foam: it
// drifts a little, fades, spills where the waves are steep, and is churned in
// by the hulls and their screws.
// State: R surface (m), G last step's, B foam. Grid: cells across, cell size,
// and the shift (cells) since the last step: the grid follows the camera in
// whole cells, so this pass reads the old one there. Step: A, B, C and the
// step's length (s). FoamFade: per step.
float n = Grid.x;
int2 ij = int2(floor(UV * n));
int2 o = ij + int2(Grid.zw);
int N = int(n);
const float w[25] = {
	0.869744, 0.118755, -0.094156, 0.001255, -0.00739,
	0.118755, -0.04314, -0.090479, 0.024578, -0.014021,
	-0.094156, -0.090479, 0.015581, -0.009401, -0.005912,
	0.001255, 0.024578, -0.009401, 0.000536, -0.004633,
	-0.00739, -0.014021, -0.005912, -0.004633, -0.008599};
float conv = 0;
for (int dy = -4; dy <= 4; dy++)
{
	int y = o.y + dy;
	if (y < 0 || y >= N) continue;
	for (int dx = -4; dx <= 4; dx++)
	{
		int x = o.x + dx;
		if (x < 0 || x >= N) continue;
		conv += w[abs(dy) * 5 + abs(dx)] * Src.Load(int3(x, y, 0)).r;
	}
}
bool inside = all(o >= 0) && all(o < N);
float3 st = inside ? State.Load(int3(o, 0)).rgb : float3(0, 0, 0);
float3 sr = inside ? Src.Load(int3(o, 0)).rgb : float3(0, 0, 0);
float hn = st.r * Step.x - st.g * Step.y - Step.z * conv - 2e-4 * st.r;
float hold = st.r;
// Soak up waves near the edges so nothing bounces back.
float em = max(abs(ij.x + 0.5 - 0.5 * n), abs(ij.y + 0.5 - 0.5 * n)) / (0.5 * n);
if (em > 0.8)
{
	float edge = smoothstep(0.8, 1.0, em);
	hn *= 1 - 0.06 * edge;
	hold *= 1 - 0.06 * edge;
}
// The screw race breaks up passing waves.
hn *= 1 - 0.02 * saturate(sr.b);
// Foam.
float4 nb = float4(
	o.x > 0 ? State.Load(int3(o - int2(1, 0), 0)).b : 0, o.x < N - 1 ? State.Load(int3(o + int2(1, 0), 0)).b : 0,
	o.y > 0 ? State.Load(int3(o - int2(0, 1), 0)).b : 0, o.y < N - 1 ? State.Load(int3(o + int2(0, 1), 0)).b : 0);
float4 nh = float4(
	o.x > 0 ? State.Load(int3(o - int2(1, 0), 0)).r : 0, o.x < N - 1 ? State.Load(int3(o + int2(1, 0), 0)).r : 0,
	o.y > 0 ? State.Load(int3(o - int2(0, 1), 0)).r : 0, o.y < N - 1 ? State.Load(int3(o + int2(0, 1), 0)).r : 0);
float spread = 0.25 * (nb.x + nb.y + nb.z + nb.w);
float foam = (st.b + (spread - st.b) * 0.05) * FoamFade;
float slope = length(float2(nh.y - nh.x, nh.w - nh.z)) / (2 * Grid.y);
if (slope > 0.42) foam += smoothstep(0.42, 0.75, slope) * smoothstep(0.0, 0.3, st.r) * Step.w * 2;
foam += sr.g * Step.w;
return float3(clamp(hn, -4.0, 4.0), hold, saturate(foam));
