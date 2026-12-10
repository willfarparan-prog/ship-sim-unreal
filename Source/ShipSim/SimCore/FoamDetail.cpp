#include "FoamDetail.h"

#include "Half.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ss
{
namespace
{
	uint32_t Hash(uint32_t x, uint32_t y, uint32_t seed)
	{
		uint32_t h = x * 0x8da6b343u ^ y * 0xd8163841u ^ seed * 0xcb1ab31fu;
		h ^= h >> 13;
		h *= 0x5bd1e995u;
		h ^= h >> 15;
		return h;
	}
	double Unit(uint32_t h) { return (h & 0xffffffu) / 16777216.0; }
	int Wrap(int i, int p) { return ((i % p) + p) % p; }

	/** Value noise with `p` cells across the square, repeating every p cells in both directions. */
	double Value(double u, double v, int pu, int pv, uint32_t seed)
	{
		const double x = u * pu, y = v * pv;
		const int ix = static_cast<int>(std::floor(x)), iy = static_cast<int>(std::floor(y));
		double fx = x - ix, fy = y - iy;
		fx = fx * fx * (3 - 2 * fx);
		fy = fy * fy * (3 - 2 * fy);
		const auto at = [&](int i, int j) { return Unit(Hash(Wrap(i, pu), Wrap(j, pv), seed)); };
		const double a = at(ix, iy), b = at(ix + 1, iy), c = at(ix, iy + 1), d = at(ix + 1, iy + 1);
		return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
	}

	/** Distances to the nearest and second nearest of p x p jittered points (repeating), in cells. */
	void Cells(double u, double v, int p, uint32_t seed, double& d1, double& d2)
	{
		const double x = u * p, y = v * p;
		const int ix = static_cast<int>(std::floor(x)), iy = static_cast<int>(std::floor(y));
		d1 = d2 = 9;
		for (int j = -1; j <= 1; j++)
			for (int i = -1; i <= 1; i++)
			{
				const uint32_t h = Hash(Wrap(ix + i, p), Wrap(iy + j, p), seed);
				const double px = ix + i + 0.1 + 0.8 * Unit(h), py = iy + j + 0.1 + 0.8 * Unit(h * 2654435761u + 1);
				const double d = std::hypot(px - x, py - y);
				if (d < d1) { d2 = d1; d1 = d; }
				else if (d < d2) d2 = d;
			}
	}

	double Smooth(double a, double b, double x)
	{
		const double t = std::clamp((x - a) / (b - a), 0.0, 1.0);
		return t * t * (3 - 2 * t);
	}
}

std::vector<float> FoamDetailLevel0(int n)
{
	std::vector<float> out(static_cast<size_t>(n) * n * 4);
	for (int y = 0; y < n; y++)
		for (int x = 0; x < n; x++)
		{
			const double u = (x + 0.5) / n, v = (y + 0.5) / n;
			// Bubbles: the walls between cells are the foam, the cells themselves the
			// thinner film; a big froth with a small one inside it.
			double d1, d2, e1, e2;
			Cells(u + 0.04 * (Value(u, v, 8, 8, 11) - 0.5), v + 0.04 * (Value(u, v, 8, 8, 12) - 0.5), 24, 1, d1, d2);
			Cells(u, v, 61, 2, e1, e2);
			const double big = 1 - Smooth(0.0, 0.22, d2 - d1);
			const double small = 1 - Smooth(0.0, 0.18, e2 - e1);
			const double bubbles = std::clamp(0.62 * big + 0.5 * small + 0.12 * (1 - Smooth(0.2, 0.6, d1)), 0.0, 1.0);
			// Lumps: four octaves.
			double lumps = 0, amp = 0.5, norm = 0;
			for (int o = 0; o < 4; o++)
			{
				const int p = 4 << o;
				lumps += amp * Value(u, v, p, p, 20 + o);
				norm += amp;
				amp *= 0.5;
			}
			lumps /= norm;
			// Streaks: ridged noise, eight times as long along v, the line wandering a little.
			const double wander = (Value(u, v, 3, 2, 31) - 0.5) * 0.12;
			const double r1 = 1 - std::abs(Value(u + wander, v, 40, 5, 32) * 2 - 1);
			const double r2 = 1 - std::abs(Value(u + wander * 0.5, v, 96, 12, 33) * 2 - 1);
			const double streaks = std::clamp(0.65 * std::pow(r1, 3) + 0.35 * std::pow(r2, 3), 0.0, 1.0);
			// Speckle: small single bubbles.
			double s1, s2;
			Cells(u, v, 140, 3, s1, s2);
			const double speckle = (1 - Smooth(0.08, 0.3, s1)) * Smooth(0.25, 0.75, Unit(Hash(static_cast<uint32_t>(std::floor(u * 140)), static_cast<uint32_t>(std::floor(v * 140)), 4)));
			float* t = &out[(static_cast<size_t>(y) * n + x) * 4];
			t[0] = static_cast<float>(bubbles);
			t[1] = static_cast<float>(lumps);
			t[2] = static_cast<float>(streaks);
			t[3] = static_cast<float>(speckle);
		}
	return out;
}

std::vector<std::vector<uint16_t>> MakeFoamDetail(int n)
{
	std::vector<float> level = FoamDetailLevel0(n);
	std::vector<std::vector<uint16_t>> levels;
	for (int size = n;; size /= 2)
	{
		std::vector<uint16_t> halfs(level.size());
		for (size_t i = 0; i < level.size(); i++) halfs[i] = FloatToHalf(level[i]);
		levels.push_back(std::move(halfs));
		if (size == 1) break;
		// The next level: each texel the mean of four.
		const int h = size / 2;
		std::vector<float> next(static_cast<size_t>(h) * h * 4);
		for (int y = 0; y < h; y++)
			for (int x = 0; x < h; x++)
				for (int c = 0; c < 4; c++)
				{
					const auto at = [&](int i, int j) { return level[(static_cast<size_t>(j) * size + i) * 4 + c]; };
					next[(static_cast<size_t>(y) * h + x) * 4 + c] = 0.25f * (at(2 * x, 2 * y) + at(2 * x + 1, 2 * y) + at(2 * x, 2 * y + 1) + at(2 * x + 1, 2 * y + 1));
				}
		level = std::move(next);
	}
	return levels;
}
}
