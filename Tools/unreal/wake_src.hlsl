// The wake grid's first pass (M_WakeSrc, Game/ShipWakeField): every boat near
// the camera presses on the water. One cell a pixel. Returns
//   R  the surface plus each hull's pressure (as a depth of water pushed
//      aside, times the gain): what the wave operator works on next
//      (Tools/unreal/wake_step.hlsl), as in SimCore/WakeSim's row pass
//   G  foam made here this second: churned where a hull cuts the surface,
//      most at the bow, and in the screw race behind the transom
//   B  how hard the screw race stirs the water here
// Grid: cells across, cell size (m). Boats: up to 16, BoatP{k} (x, z from the
// grid's middle, sim metres; forward x, z), BoatD{k} (half length, half beam,
// depth pushed aside, planing 0..1), BoatE{k} (speed m/s, churn 0..1, draft at
// rest, on), BoatF{k} (the part of her length in the water: its after and fore
// ends as shares of half her length; fore below aft: none of it), where alone
// she churns foam; then the breaking crest of her bow wave (SimCore/BowWave),
// which runs off her side at about 20 degrees and leaves a band of foam on the sea
// each side of her: metres aft of the stem where it leaves the hull, and how
// wide its white water is (whole tenths of a metre) plus how much there is, 0..1
// (in one number: a fifth set for every boat costs 2 ms a frame).
// The hull's shape is SimCore/WakeSim's: a fine entry, a full body,
// a square transom; planing, only the after part, deepest at the transom.
float n = Grid.x, cell = Grid.y;
int2 ij = int2(floor(UV * n));
float h = State.Load(int3(ij, 0)).r;
float2 c = (float2(ij) + 0.5 - 0.5 * n) * cell;
float press = 0, foam = 0, stir = 0;
const float gain = 0.35;
float4 bp[16] = {BoatP0, BoatP1, BoatP2, BoatP3, BoatP4, BoatP5, BoatP6, BoatP7, BoatP8, BoatP9, BoatP10, BoatP11, BoatP12, BoatP13, BoatP14, BoatP15};
float4 bd[16] = {BoatD0, BoatD1, BoatD2, BoatD3, BoatD4, BoatD5, BoatD6, BoatD7, BoatD8, BoatD9, BoatD10, BoatD11, BoatD12, BoatD13, BoatD14, BoatD15};
float4 be[16] = {BoatE0, BoatE1, BoatE2, BoatE3, BoatE4, BoatE5, BoatE6, BoatE7, BoatE8, BoatE9, BoatE10, BoatE11, BoatE12, BoatE13, BoatE14, BoatE15};
float4 bf[16] = {BoatF0, BoatF1, BoatF2, BoatF3, BoatF4, BoatF5, BoatF6, BoatF7, BoatF8, BoatF9, BoatF10, BoatF11, BoatF12, BoatF13, BoatF14, BoatF15};
for (int k = 0; k < 16; k++)
{
	if (be[k].w < 0.5) continue;
	float halfL = bd[k].x, halfB = bd[k].y, depth = bd[k].z, plane = bd[k].w;
	float speed = be[k].x, churn = be[k].y;
	float2 d = c - bp[k].xy;
	float2 f = bp[k].zw;
	float t = dot(d, f) / halfL;
	float v = d.x * -f.y + d.y * f.x;
	float washLen = 0.6 + 0.08 * speed;
	// The bow's breaking crest: foam along a line that leaves the hull and runs aft and out.
	float some = frac(bf[k].w), wide = floor(bf[k].w) * 0.1, past = (1 - t) * halfL - bf[k].z;
	if (some > 0.01 && past > -bf[k].z)
	{
		float w = max(wide, 0.9 * cell), off = (abs(v) - halfB * (t > 0 ? sqrt(max(1 - t * t, 0)) : 1) - 0.36 * max(past, 0) - 0.4 * wide) / w;
		// (it has died down to a third 1.4 U^2/g on, sooner on the plane)
		float U2g = speed * speed / 9.81, run = 1.4 * lerp(U2g, min(U2g, 0.5 * halfL), plane) + 0.1;
		// (thickest where it first tumbles; the water it crosses keeps it)
		if (abs(off) < 2.5 && past < 3.5 * run)
			foam += some * exp(-off * off - max(past, 0) / run) * smoothstep(-bf[k].z - 0.01, 0, past) * smoothstep(1.0, 5.0, speed) * min(2.6 * speed / w, 9.0) * 0.45;
	}
	// (Nothing to do this far off: quick out.)
	if (abs(t) > 1.2 + washLen || abs(v) > halfB * (1.0 + 0.35 * washLen) + 2 * cell) continue;
	float vlim = max(halfB, 1.2 * cell);
	float fN = 0;
	if (abs(t) < 1 && abs(v) < vlim)
	{
		float hw = t > 0 ? halfB * sqrt(1 - t * t) : halfB * pow(1 - pow(-t, 8.0), 0.125);
		hw = max(hw, 1.2 * cell);
		float across = saturate(1 - (v / hw) * (v / hw));
		float ends = smoothstep(1.0, 0.85, t) * smoothstep(-1.0, -0.97, t);
		fN = depth * smoothstep(0.0, 1.0, across) * ends;
		if (plane > 0)
		{
			float wetFront = 1 - 1.3 * plane;
			float wedge = be[k].z * 3.0 * saturate((wetFront - t) / (wetFront + 1)) * smoothstep(0.0, 1.0, across) * ends;
			fN += (wedge - fN) * plane;
		}
		float rel = fN / max(depth, 1e-3);
		float skin = rel > 0 ? 1 - smoothstep(0.05, 0.6, rel) : 0;
		// (only where she is in the water, and its fore end is the bow)
		float aft = bf[k].x, fore = bf[k].y;
		skin *= fore > aft ? smoothstep(aft - 0.08, aft, t) * (1 - smoothstep(fore, fore + 0.08, t)) : 0;
		float bow = smoothstep(-0.3, 0.8, 2 * (t - aft) / max(fore - aft, 0.05) - 1);
		foam += skin * smoothstep(0.4, 4.0, speed) * (0.15 + 0.8 * bow);
	}
	press += fN;
	// The screw race: a widening, turbulent strip behind the transom.
	float behind = -1 - t;
	if (behind >= 0 && behind < washLen)
	{
		float washW = halfB * (0.45 + 0.35 * behind);
		float wash = (1 - smoothstep(0.0, washLen, behind)) * (1 - smoothstep(0.6 * washW, washW, abs(v)));
		foam += wash * churn * 0.35;
		stir += wash * churn;
	}
}
return float3(h + gain * press, foam, stir);
