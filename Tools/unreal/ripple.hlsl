// One frame of the small waves (M_Ripple, drawn by Game/ShipOcean into a render
// target for each size of them): the square of SimCore/RippleDetail, but each
// wave running at its own speed, sqrt(g k + (tension / density) k^3), so the
// short ones lag the long ones and the pattern never slides as a block.
// Waves, a texel a wave: row 0 (nx, ny, slope along u, slope along v), row Row
// its phase now (worked out on the CPU each frame, Game/ShipOcean).
// Out: slope along u, slope along v (each a root-mean-square of 1), slope squared.
float2 slope = 0;
int count = (int)WaveCount;
int row = (int)Row;
[loop]
for (int w = 0; w < count; w++)
{
	float4 wave = Waves.Load(int3(w, 0, 0));
	float at = dot(wave.xy, UV) + Waves.Load(int3(w, row, 0)).x;
	slope += wave.zw * cos(6.2831853 * at);
}
return float3(slope, dot(slope, slope));
