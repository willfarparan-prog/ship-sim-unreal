// The beaches' sea bed and surf, number for number SimCore/Surf.cpp (keep the
// two in step). setup.py puts this in front of ocean_offset, ocean_normal and
// ocean_colour.
//
// The shore maps (Game/ShipOcean, SimCore/ShoreField): R the open sea's share
// of the waves, G how much of a sandy beach the nearest shore is, B the
// distance from the coastline (m, minus on land). Near: fine, round the
// camera; Shore: coarse and wide.
struct FSurf
{
	float Smooth(float a, float b, float x)
	{
		float t = saturate((x - a) / (b - a));
		return t * t * (3 - 2 * t);
	}
	float TwoThirds(float s) { return pow(max(s, 0), 2.0 / 3.0); }
	float Waterline(float w) { return 7.0 + 20.6 * w; }
	// The beach's sea bed s metres out from its waterline.
	float Profile(float s)
	{
		if (s <= 0) return 0;
		float bar = 0.9 * exp(-pow((s - 90.0) / 16.0, 2));
		return max(0.12 * (TwoThirds(s + 0.373) - 0.5182) - bar, 0);
	}
	// The depth d metres off the coastline of a shore this much a beach (w), the survey reading `grid`.
	float Bed(float d, float w, float grid)
	{
		grid = max(grid, 0);
		if (w <= 0) return grid;
		float s = d - Waterline(w);
		float beach = 0;
		if (s > 0)
		{
			float bed = Profile(s);
			float nearBed = min(bed, max(grid, 0.5 * bed));
			beach = lerp(nearBed, grid, Smooth(250.0, 600.0, s));
		}
		return lerp(grid, beach, min(w, 1));
	}
	float Hash01(uint n)
	{
		n = (n ^ 61u) ^ (n >> 16);
		n *= 9u;
		n ^= n >> 4;
		n *= 0x27d4eb2du;
		n ^= n >> 15;
		return float(n & 0xffffffu) / 16777216.0;
	}
	// Distance from the coastline, how much a beach, and the open sea's share of the waves, at sim (x, z).
	float3 Field(Texture2D nearT, SamplerState nearS, float4 nearBox, Texture2D shoreT, SamplerState shoreS, float4 shoreBox, float2 sim)
	{
		float3 r = float3(30000, 0, 1);
		float2 suv = (sim - shoreBox.xy) / shoreBox.zw;
		if (all(suv > 0) && all(suv < 1))
		{
			float4 t = shoreT.SampleLevel(shoreS, suv, 0);
			r = float3(t.b, t.g, t.r);
		}
		float2 nuv = (sim - nearBox.xy) / nearBox.z;
		if (nearBox.w > 0.5 && all(nuv > 0) && all(nuv < 1))
		{
			float4 t = nearT.SampleLevel(nearS, nuv, 0);
			float k = 1 - smoothstep(0.42, 0.49, max(abs(nuv.x - 0.5), abs(nuv.y - 0.5)));
			r = lerp(r, float3(t.b, t.g, t.r), k);
		}
		return r;
	}
	// The surf at sim (x, z): the surface (m) and its rise per metre outward;
	// info: breaking (0..1), seconds since the crest passed, the front's share of
	// the wave, how far through the wave; more: the crest's number, its height
	// here, the wave's speed (m/s). `soft` (m): the front is never steeper than this
	// much smearing allows (the mesh's spacing, a pixel's size).
	void Wave(float d, float w, float grid, float2 sim, float t, float4 surfP, float soft, out float eta, out float slope, out float4 info, out float3 more)
	{
		eta = 0;
		slope = 0;
		info = float4(0, 99, 0.5, 0);
		more = 0;
		if (w <= 0.001 || surfP.x <= 0) return;
		float s = d - Waterline(w);
		if (s <= 0 || s >= 450) return;
		float h = Bed(d, w, grid);
		if (h <= 0.02) return;
		float T = surfP.y;
		float tau = 1.3825 * (TwoThirds(s + 0.373) - 0.5182);
		float wob = 0.08 * sin(0.021 * sim.x + 0.013 * sim.y) + 0.05 * sin(-0.017 * sim.x + 0.029 * sim.y + 1.3);
		float theta = (t + tau) / T + wob;
		float n = floor(theta);
		float v = theta - n;
		uint ni = uint(n);
		float set = 0.72 + 0.28 * sin(6.2831853 * n / 9 + 1.7) + 0.25 * (Hash01(ni) - 0.5);
		float along = 0.85 + 0.15 * sin(0.035 * sim.x - 0.02 * sim.y + 6.2831853 * Hash01(ni + 17u));
		float An = surfP.x * set * along;
		float hRef = Profile(450.0);
		float ks = pow(hRef / max(h, 0.05), 0.25);
		float fadeIn = min(w, 1) * (1 - Smooth(250.0, 450.0, s));
		float Hs = An * ks;
		float Hn = min(Hs, 0.75 * h) * fadeIn;
		float Hmean = min(surfP.x * ks, 0.75 * h) * fadeIn;
		float r = Hs / (0.75 * h);
		float B = Smooth(0.85, 1.1, r);
		if (s < 90.0)
		{
			float hb = Profile(90.0);
			float rb = An * pow(hRef / hb, 0.25) / (0.75 * hb);
			B = max(B, 0.6 * Smooth(0.85, 1.1, rb));
		}
		B *= min(w, 1);
		float sh = Smooth(0.3, 0.85, r);
		float ha = 0.12 * TwoThirds(s + 0.373);
		float cw = sqrt(9.81 * ha);
		float c = lerp(0.5 - 0.12 * sh, 0.14, B);
		c = clamp(max(c, soft / max(cw * T, 1)), 0.05, 0.5);
		float pw = lerp(1 + 0.6 * sh, 1.0, B);
		float g, dg;
		if (v < c)
		{
			g = 0.5 - 0.5 * cos(3.14159265 * v / c);
			dg = 0.5 * 3.14159265 / c * sin(3.14159265 * v / c);
		}
		else
		{
			g = 0.5 + 0.5 * cos(3.14159265 * (v - c) / (1 - c));
			dg = -0.5 * 3.14159265 / (1 - c) * sin(3.14159265 * (v - c) / (1 - c));
		}
		float f = pow(max(g, 0), pw);
		float df = g > 1e-6 ? pw * pow(g, pw - 1) * dg : 0;
		float mean = 0.5 / (1 + 0.4 * (pw - 1));
		eta = Hn * f - Hmean * mean;
		slope = Hn * df / (T * cw);
		info = float4(B, (v >= c ? v - c : v + 1 - c) * T, c, v);
		more = float3(n, Hn, cw);
	}
};
FSurf shoreSurf;
