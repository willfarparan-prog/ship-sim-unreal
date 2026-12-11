#include "Surf.h"

#include "SimMath.h"
#include "World.h"

#include <algorithm>
#include <cmath>

namespace ss::surf
{
namespace
{
double Smooth(double a, double b, double x)
{
	const double t = std::min(std::max((x - a) / (b - a), 0.0), 1.0);
	return t * t * (3 - 2 * t);
}

double Lerp(double a, double b, double t) { return a + (b - a) * t; }

/** A whole number to 0..1, the same as surf.hlsl's. */
double Hash01(uint32_t n)
{
	n = (n ^ 61u) ^ (n >> 16);
	n *= 9u;
	n ^= n >> 4;
	n *= 0x27d4eb2du;
	n ^= n >> 15;
	return static_cast<double>(n & 0xffffffu) / 16777216.0;
}

/** s^(2/3), and at the edge's offset. */
double TwoThirds(double s) { return std::cbrt(s * s); }
} // namespace

double Profile(double s)
{
	if (s <= 0) return 0;
	const double bar = kBarHeight * std::exp(-std::pow((s - kBarAt) / kBarWidth, 2));
	return std::max(kDeanA * (TwoThirds(s + kDeanS0) - TwoThirds(kDeanS0)) - bar, 0.0);
}

double BedDepth(double d, double w, double grid)
{
	grid = std::max(grid, 0.0);
	if (w <= 0) return grid;
	const double s = d - Waterline(w);
	double beach = 0;
	if (s > 0)
	{
		const double bed = Profile(s);
		// The survey's coarse grid smears the shallows out to sea; near the beach
		// the profile wins, unless the survey has it shallower (a bank).
		const double nearBed = std::min(bed, std::max(grid, 0.5 * bed));
		beach = Lerp(nearBed, grid, Smooth(kFarBlend0, kFarBlend1, s));
	}
	return Lerp(grid, beach, std::min(w, 1.0));
}

Params ParamsFor(double sigHeight, double swellPeriod)
{
	Params p;
	p.height = Clamp(0.3 + 0.25 * sigHeight, 0.25, 1.8);
	p.period = Clamp(0.7 * swellPeriod, 6.0, 10.0);
	return p;
}

Wave Sample(double d, double w, double grid, double x, double z, double t, const Params& p)
{
	Wave out;
	if (w <= 0.001 || p.height <= 0) return out;
	const double s = d - Waterline(w);
	if (s <= 0 || s >= kSurfFrom) return out;
	const double h = BedDepth(d, w, grid);
	if (h <= 0.02) return out;
	const double T = p.period;

	// When each crest gets here: the time it takes to run in to the edge over
	// the profile's bottom at the shallow-water speed (the bar left out).
	const double tau = 1.5 / std::sqrt(kGrav * kDeanA) * (TwoThirds(s + kDeanS0) - TwoThirds(kDeanS0));
	// The crests wander a little from square to the beach along it.
	const double wob = 0.08 * std::sin(0.021 * x + 0.013 * z) + 0.05 * std::sin(-0.017 * x + 0.029 * z + 1.3);
	const double theta = (t + tau) / T + wob;
	const double n = std::floor(theta);
	const double v = theta - n;
	const uint32_t ni = static_cast<uint32_t>(static_cast<int64_t>(n));

	// This crest's height: in sets of about nine, each its own, and higher in
	// stretches along the beach.
	const double set = 0.72 + 0.28 * std::sin(2 * kPi * n / 9 + 1.7) + 0.25 * (Hash01(ni) - 0.5);
	const double along = 0.85 + 0.15 * std::sin(0.035 * x - 0.02 * z + 2 * kPi * Hash01(ni + 17));
	const double An = p.height * set * along;

	const double hRef = Profile(kSurfFrom);
	const double ks = std::pow(hRef / std::max(h, 0.05), 0.25);  // shoaling
	const double fadeIn = std::min(w, 1.0) * (1 - Smooth(kSurfFull, kSurfFrom, s));
	const double Hs = An * ks;                         // as high as it would be unbroken
	const double Hn = std::min(Hs, kGamma * h) * fadeIn;
	const double Hmean = std::min(p.height * ks, kGamma * h) * fadeIn;
	const double r = Hs / (kGamma * h);
	double B = Smooth(0.85, 1.1, r);
	// Shoreward of the bar the white water of the waves that broke on it lingers
	// over the trough, though they reform there.
	if (s < kBarAt)
	{
		const double hb = Profile(kBarAt);
		const double rb = An * std::pow(hRef / hb, 0.25) / (kGamma * hb);
		B = std::max(B, 0.6 * Smooth(0.85, 1.1, rb));
	}
	B *= std::min(w, 1.0);

	// The shape: a swell rounded on top, peaking and steepening as it shoals,
	// then a bore with a steep front and a long back.
	const double sh = Smooth(0.3, 0.85, r);
	const double c = Lerp(0.5 - 0.12 * sh, 0.14, B);
	const double pw = Lerp(1 + 0.6 * sh, 1.0, B);
	double g, dg;
	if (v < c)
	{
		g = 0.5 - 0.5 * std::cos(kPi * v / c);
		dg = 0.5 * kPi / c * std::sin(kPi * v / c);
	}
	else
	{
		g = 0.5 + 0.5 * std::cos(kPi * (v - c) / (1 - c));
		dg = -0.5 * kPi / (1 - c) * std::sin(kPi * (v - c) / (1 - c));
	}
	const double f = std::pow(std::max(g, 0.0), pw);
	const double df = g > 1e-6 ? pw * std::pow(g, pw - 1) * dg : 0;
	const double mean = 0.5 / (1 + 0.4 * (pw - 1));
	const double ha = kDeanA * TwoThirds(s + kDeanS0);
	const double dvdd = 1 / (T * std::sqrt(kGrav * ha));

	out.eta = Hn * f - Hmean * mean;
	out.slope = Hn * df * dvdd;
	out.breaking = B;
	out.age = (v >= c ? v - c : v + 1 - c) * T;
	out.front = c;
	out.cycle = v;
	out.crest = n;
	out.height = Hn;
	return out;
}

const std::vector<ShoreRow>& ShoreRows()
{
	static const std::vector<ShoreRow> rows = [] {
		// Linear colours: the dune, dry sand, the beach face and sand under water;
		// an ordinary shore's sand, wet sand and sea bed (the browser's land.js).
		// Alpha: inland of the coastline how overgrown (dune scrub, giving way to the
		// land's own colour on the first two rows: Game/ShipWorld puts it there); seaward
		// how wet an ordinary shore is.
		const float back[4] = {0.55f, 0.51f, 0.40f, 1}, dune75[4] = {0.55f, 0.51f, 0.40f, 0.85f};
		const float dune45[4] = {0.55f, 0.51f, 0.40f, 0.65f}, dune20[4] = {0.55f, 0.51f, 0.40f, 0.4f};
		const float dry05[4] = {0.62f, 0.56f, 0.44f, 0.15f}, dry[4] = {0.62f, 0.56f, 0.44f, 0};
		const float under[4] = {0.34f, 0.31f, 0.25f, 1};
		const float sand[4] = {0.694f, 0.584f, 0.37f, 0}, wetSand[4] = {0.397f, 0.323f, 0.188f, 0.6f};
		const float seabed[4] = {0.205f, 0.254f, 0.195f, 1};
		std::vector<ShoreRow> r;
		const auto add = [&](double bd, double bh, const float* bc, double pd, double ph, const float* pc) {
			ShoreRow row{bd, bh, {bc[0], bc[1], bc[2], bc[3]}, pd, ph, {pc[0], pc[1], pc[2], pc[3]}};
			r.push_back(row);
		};
		// The dune (rising above the land behind it, 2.5 m), then the dry sand.
		add(-50, 2.50, back, 0, 2.5, sand);
		add(-46, 3.00, dune75, 0, 2.5, sand);
		add(-42, 3.25, dune45, 0, 2.5, sand);
		add(-37, 2.95, dune20, 0, 2.5, sand);
		add(-32, 2.72, dry05, 0, 2.5, sand);
		add(-14, 2.68, dry, 0, 2.5, sand);
		add(4, 2.62, dry, 0, 2.5, sand);
		// The beach face, 1 in 9, packed a little darker toward the water. (How wet
		// it is the beach material works out from the surf: Tools/unreal/beach.hlsl.)
		const float mid[4] = {0.60f, 0.54f, 0.43f, 0}, face[4] = {0.57f, 0.51f, 0.40f, 0}, low[4] = {0.54f, 0.48f, 0.38f, 0};
		const float plainMid[4] = {0.595f, 0.497f, 0.309f, 0.2f}, plainMid2[4] = {0.496f, 0.41f, 0.249f, 0.4f};
		add(10, 1.95, mid, 2, 1.77, plainMid);
		add(16, 1.28, face, 4, 1.03, plainMid2);
		add(22, 0.62, low, 6, 0.30, wetSand);
		add(kBeachWaterline, 0.0, low, 8, -0.3, wetSand);
		// Under water, down the profile.
		const double s[] = {4, 10, 20, 35, 55};
		const double plain[][2] = {{10, -0.9}, {13, -1.8}, {16, -2.6}, {20, -3.8}, {24, -5.0}};
		for (int i = 0; i < 5; i++) add(kBeachWaterline + s[i], -Profile(s[i]), under, plain[i][0], plain[i][1], i < 4 ? wetSand : seabed);
		add(180, -8, under, 40, -9, seabed);
		return r;
	}();
	return rows;
}

double HeightAt(const World& world, double x, double z, double t, const Params& p)
{
	const double grid = world.SeabedDepth(x, z);
	if (grid > 25) return 0;
	double d = 0, w = 0;
	if (!world.CoastInfo(x, z, kSurfFrom + kBeachWaterline + 10, d, w) || w <= 0) return 0;
	if (d <= Waterline(w) || world.IsLand(x, z)) return 0;
	return Sample(d, w, grid, x, z, std::fmod(t, 3600.0), p).eta;
}
} // namespace ss::surf
