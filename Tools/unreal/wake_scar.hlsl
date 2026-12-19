// The long wake (M_WakeScar, Game/ShipWakeField): what a hull leaves in the
// water behind it after its waves and foam have gone, on a coarse grid
// kilometres across that follows the camera. One cell a pixel. Three amounts:
//   R  large bubbles the screws and hull drive down, which rise out within a
//      minute or so: the milky turquoise just behind a boat
//   G  fine bubbles, which stay down for many minutes (acoustic measurements
//      of ships' bubble wakes, Trevorrow et al. 1994, find them for 5 to 15
//      minutes): the paler band that runs on for kilometres
//   B  the slick: the turbulence brings up the surface film, which damps the
//      ripples (Cox and Munk's slicks; ship wakes in radar images stay dark
//      for tens of minutes in light winds), so the band is smoother than the
//      sea round it
// Each fades at its own rate and spreads slowly sideways (the wake's turbulence
// mixing it out), keeping its total, so an old wake is wider and fainter.
// Each step a hull adds to the strip its stern has crossed since the last one,
// so a fast boat leaves no gaps.
// State: the last step's. Grid: cells across, cell size (m), and the shift
// (cells) since the last step. Fade: per step, for R, G, B; Fade.w the share
// that spreads to the neighbours per step. ScarA{k}: the stern's strip, from
// (x, z) to (x, z), sim metres from the grid's middle. ScarB{k}: its half
// width (m), large bubbles, fine bubbles, slick added (or w < 0, none).
float n = Grid.x, cell = Grid.y;
int N = int(n);
int2 ij = int2(floor(UV * n));
int2 o = ij + int2(Grid.zw);
float4 here = 0, nb = 0;
if (all(o >= 0) && all(o < N))
{
	here = State.Load(int3(o, 0));
	float4 l = o.x > 0 ? State.Load(int3(o - int2(1, 0), 0)) : here;
	float4 r = o.x < N - 1 ? State.Load(int3(o + int2(1, 0), 0)) : here;
	float4 d = o.y > 0 ? State.Load(int3(o - int2(0, 1), 0)) : here;
	float4 u = o.y < N - 1 ? State.Load(int3(o + int2(0, 1), 0)) : here;
	nb = 0.25 * (l + r + d + u);
}
float3 v = (here.rgb + (nb.rgb - here.rgb) * Fade.w) * Fade.rgb;
float2 c = (float2(ij) + 0.5 - 0.5 * n) * cell;
float4 sa[16] = {ScarA0, ScarA1, ScarA2, ScarA3, ScarA4, ScarA5, ScarA6, ScarA7, ScarA8, ScarA9, ScarA10, ScarA11, ScarA12, ScarA13, ScarA14, ScarA15};
float4 sb[16] = {ScarB0, ScarB1, ScarB2, ScarB3, ScarB4, ScarB5, ScarB6, ScarB7, ScarB8, ScarB9, ScarB10, ScarB11, ScarB12, ScarB13, ScarB14, ScarB15};
for (int k = 0; k < 16; k++)
{
	if (sb[k].w < 0) continue;
	float2 a = sa[k].xy, b = sa[k].zw;
	float2 ab = b - a;
	float len = length(ab);
	if (len < 1e-3) continue;
	float2 dir = ab / len;
	float2 rel = c - a;
	float along = dot(rel, dir);
	// (A cell takes what falls on it: the strip is at least a cell wide.)
	float sig = max(sb[k].x * 0.6, 0.6 * cell);
	float across = rel.x * -dir.y + rel.y * dir.x;
	if (abs(across) > 3 * sig) continue;
	// The share of this cell's length the strip covers, so that, step after
	// step, each cell along the track takes the same, however fast the boat.
	float cover = max(min(along + 0.5 * cell, len) - max(along - 0.5 * cell, 0.0), 0.0) / cell;
	if (cover <= 0) continue;
	float w = cover * exp(-0.5 * across * across / (sig * sig));
	v += w * sb[k].yzw;
}
return min(v, 4.0);
