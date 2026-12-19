// The foam map: a square of sea round the camera (Box: centre, size), fixed to
// the water, which remembers the foam from frame to frame (Game/ShipOcean,
// drawn into one render target from the other each frame).
//   R  whitecap foam left behind: what was there, fading with time constant
//      FoamP.z, plus what a breaking crest lays down while it passes (where the
//      surface is squeezed: the Jacobian J of the sideways motion of tiles 0 and
//      1, as M_Ocean works it out). A crest sweeping by leaves a thin trail;
//      only water that breaks for a while turns solid.
//   G  its age: seconds since a crest last broke here
//   B  foam against the hulls (Hull0..7: the boats near the camera), fading faster
// The foam drifts down the wind, and is smeared a little along it each frame,
// so old foam draws out into streaks.
struct FFoam
{
	float Hash(float2 p)
	{
		p -= 256.0 * floor(p / 256.0);
		float3 p3 = frac(float3(p.xyx) * 0.1031);
		p3 += dot(p3, p3.yzx + 33.33);
		return frac((p3.x + p3.y) * p3.z);
	}
	float Value(float2 p)
	{
		float2 i = floor(p), f = frac(p);
		f = f * f * (3 - 2 * f);
		return lerp(lerp(Hash(i), Hash(i + float2(1, 0)), f.x), lerp(Hash(i + float2(0, 1)), Hash(i + 1), f.x), f.y);
	}
	float3 Old(Texture2D t, SamplerState s, float2 uv)
	{
		if (any(uv < 0) || any(uv > 1)) return float3(0, 0, 0);
		return t.SampleLevel(s, uv, 0).rgb;
	}
	/** Foam along the waterline of a hull: pose (x, z from the box centre, cos, sin of heading), dims (half length, half beam, strength, band). */
	float Hull(float2 rel, float4 pose, float4 dims)
	{
		if (dims.z <= 0) return 0;
		float2 d = rel - pose.xy;
		// Heading h: forward is (sin h, -cos h) in sim x, z.
		float2 fwd = float2(pose.w, -pose.z);
		float along = dot(d, fwd);
		float across = abs(d.x * fwd.y - d.y * fwd.x);
		float s = along / dims.x;
		if (abs(s) > 1.6) return 0;
		// The waterplane: fine at the bow, near full beam to a square transom.
		float hb = dims.y * (s > 0 ? saturate(1 - pow(saturate(s), 1.8)) : 1 - 0.18 * pow(saturate(-s), 4));
		float outside = max(across - hb, abs(along) - dims.x * (s > 0 ? 1 : 0.98));
		if (outside < -0.4) return 0;  // under the hull
		float band = exp(-max(outside, 0) / dims.w);
		// Heaviest where the bow parts the water, thinning aft.
		float bow = 1 + 1.2 * smoothstep(0.35, 1.0, s) * saturate(dims.z * 1.5);
		return band * dims.z * bow;
	}
};
FFoam f;

float size = Box.z, dt = Box.w;
float2 rel = (UV - 0.5) * size;  // metres from the box centre, sim x and z
float2 sim = Box.xy + rel;

// --- What was here: moved with the box and with the wind drift, smeared along the wind ---
float2 uvp = UV + BoxWrap.zw;
float2 tap = Streak.xy * Streak.z;
float3 prev = 0.5 * f.Old(Prev, PrevSampler, uvp) + 0.25 * f.Old(Prev, PrevSampler, uvp - tap) + 0.25 * f.Old(Prev, PrevSampler, uvp + tap);

// --- The squeeze here now ---
float2 suv = (sim - ShoreBox.xy) / ShoreBox.zw;
float shore = 1;
if (all(suv > 0) && all(suv < 1)) shore = Shore.SampleLevel(ShoreSampler, suv, 0).r;
float amp = Shelter * shore;
float3 shc = ShelterCurve.SampleLevel(ShelterCurveSampler, float2((saturate(amp) * 32 + 0.5) / 33, 0.5), 0).rgb;
float ht = 0.5 / 256.0;
float2 c0 = (rel + BoxOff.xy) / TileSize.x + ht;
float2 c1 = (rel + BoxOff.zw) / TileSize.y + ht;
float w0 = SeaBlend.x, w1 = SeaBlend.y;
float4 x0 = w0 * X00.SampleLevel(X00Sampler, c0, 0) + w1 * X10.SampleLevel(X10Sampler, c0, 0);
float4 x1 = w0 * X01.SampleLevel(X01Sampler, c1, 0) + w1 * X11.SampleLevel(X11Sampler, c1, 0);
float4 D0 = (w0 * D00.SampleLevel(D00Sampler, c0, 0) + w1 * D10.SampleLevel(D10Sampler, c0, 0)) * shc.x;
float4 D1 = (w0 * D01.SampleLevel(D01Sampler, c1, 0) + w1 * D11.SampleLevel(D11Sampler, c1, 0)) * shc.y;
float cross01 = x0.w * shc.x + x1.w * shc.y;
float J = (1 + D0.z + D1.z) * (1 + D0.w + D1.w) - cross01 * cross01;
// The squeeze measured against the sea here, not the open ocean's: shelter
// scales each tile, and with it how far J strays from 1. (A floor, so the
// calmest corners don't foam over their ripples.)
float jScale = max(sqrt(shc.x * shc.x * JParts.x + shc.y * shc.y * JParts.y) / max(JParts.z, 1e-4), 0.25);
J = 1 + (J - 1) / jScale;

// A crest breaks where J falls below the threshold, ragged as M_Ocean draws it
// (the same noise: gp is the sea-fixed position M_Ocean uses, 1024 m round).
float2 gp = float2(-(rel.y + BoxWrap.y), rel.x + BoxWrap.x);
float rag = f.Value(gp * 0.75) * 0.6 + f.Value(gp * 2.25 + 9.0) * 0.4;
float thr = FoamP.x + (rag - 0.5) * FoamP.y * 3.0;
// Only crests that really break, by the same test M_Ocean draws them with: the
// threshold leaves Monahan's share of the sea breaking, and any looser edge
// (this had half a step more) lets about six times as much through, so the
// remembered foam piled up until the map was white nearly everywhere.
// A crest breaks in bursts, not all the way across the sea: only while it
// crosses one of the breaking zones (about half the sea, some 20 m across,
// fixed to the water and drifting slowly with JParts.w, a clock), so each
// break lasts a second or two and the foam it throws is left behind on the
// water as the crest runs on, not carried along with it.
float zone = f.Value(gp / 16.0 + float2(JParts.w * 0.011, JParts.w * 0.007)) * 0.7 + f.Value(gp / 8.0 + 5.0 - float2(JParts.w * 0.009, 0)) * 0.3;
float gate = smoothstep(0.47, 0.53, zone);
float now = FoamP.x > -0.5 ? smoothstep(thr, thr - FoamP.y, J) * gate : 0;

float faded = prev.r * exp(-dt / max(FoamP.z, 0.5));
float foam = saturate(faded + now * dt * 2.6);
float age = now > 0.25 ? 0 : min(prev.g + dt, 120);

// --- Against the hulls ---
float contact = 0;
contact = max(contact, f.Hull(rel, Hull0, HullDim0));
contact = max(contact, f.Hull(rel, Hull1, HullDim1));
contact = max(contact, f.Hull(rel, Hull2, HullDim2));
contact = max(contact, f.Hull(rel, Hull3, HullDim3));
contact = max(contact, f.Hull(rel, Hull4, HullDim4));
contact = max(contact, f.Hull(rel, Hull5, HullDim5));
contact = max(contact, f.Hull(rel, Hull6, HullDim6));
contact = max(contact, f.Hull(rel, Hull7, HullDim7));
float hull = max(prev.b * exp(-dt / Streak.w), saturate(contact));

return float3(foam, age, hull);
