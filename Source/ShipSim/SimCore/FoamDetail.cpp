#include "FoamDetail.h"

#include "Half.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <thread>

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

namespace
{
	/** Periodic value noise, several octaves, from `p` cells across. */
	double Fbm(double u, double v, int p, int octaves, uint32_t seed)
	{
		double sum = 0, amp = 0.5, norm = 0;
		for (int o = 0; o < octaves; o++)
		{
			sum += amp * Value(u, v, p << o, p << o, seed + o);
			norm += amp;
			amp *= 0.5;
		}
		return sum / norm;
	}

	/**
	 * A froth of bubbles of many sizes, packed on a square that repeats: each
	 * bubble a centre and radius in texels. Bigger bubbles go in first; a new one
	 * may press a quarter into its neighbours, as packed bubbles flatten
	 * against each other into cells.
	 */
	struct FFroth
	{
		struct FBubble { double x, y, r; uint32_t id; };
		std::vector<FBubble> Bubbles;
		std::vector<std::vector<int>> Grid;
		int N = 0, G = 0;
		double Cell = 1;

		FFroth(int n, double rMin, double rMax, uint32_t seed) : N(n)
		{
			Cell = rMax * 1.6;
			G = std::max(1, static_cast<int>(n / Cell));
			Cell = static_cast<double>(n) / G;
			Grid.assign(static_cast<size_t>(G) * G, {});
			uint32_t h = seed;
			const auto next = [&h]() { h = h * 1664525u + 1013904223u; return Unit(h >> 4 ^ h << 7); };
			// Radii by size class, big first: many more small bubbles than big ones.
			for (int pass = 0; pass < 12; pass++)
			{
				const double t = pass / 11.0;
				const double r = rMax * std::pow(rMin / rMax, t);
				const int tries = static_cast<int>(1.5 * n * n / (r * r));
				for (int k = 0; k < tries; k++)
				{
					const double x = next() * n, y = next() * n, rr = r * (0.85 + 0.3 * next());
					if (Fits(x, y, rr)) Add(x, y, rr, static_cast<uint32_t>(Bubbles.size()) * 2654435761u + seed);
				}
			}
		}
		double Wrapped(double d) const { return d - N * std::round(d / N); }
		bool Fits(double x, double y, double r) const
		{
			const int gx = static_cast<int>(x / Cell), gy = static_cast<int>(y / Cell);
			for (int j = -1; j <= 1; j++)
				for (int i = -1; i <= 1; i++)
					for (int b : Grid[static_cast<size_t>(Wrap(gy + j, G)) * G + Wrap(gx + i, G)])
					{
						const FBubble& o = Bubbles[b];
						if (std::hypot(Wrapped(o.x - x), Wrapped(o.y - y)) < 0.75 * (o.r + r)) return false;
					}
			return true;
		}
		void Add(double x, double y, double r, uint32_t id)
		{
			Grid[static_cast<size_t>(static_cast<int>(y / Cell) % G) * G + static_cast<int>(x / Cell) % G].push_back(static_cast<int>(Bubbles.size()));
			Bubbles.push_back({x, y, r, id});
		}
		/**
		 * At (x, y): the three bubbles whose power distance |p - c|^2 - r^2 is
		 * least (the walls of packed bubbles lie where two are equal), and the
		 * distances to the walls with the second and third.
		 */
		void Nearest(double x, double y, int& b1, double& wall2, double& wall3, int& b2) const
		{
			double P[3] = {1e30, 1e30, 1e30};
			int I[3] = {-1, -1, -1};
			double dx[3] = {}, dy[3] = {};
			const int gx = static_cast<int>(std::floor(x / Cell)), gy = static_cast<int>(std::floor(y / Cell));
			for (int j = -2; j <= 2; j++)
				for (int i = -2; i <= 2; i++)
					for (int b : Grid[static_cast<size_t>(Wrap(gy + j, G)) * G + Wrap(gx + i, G)])
					{
						const FBubble& o = Bubbles[b];
						const double ex = Wrapped(o.x - x), ey = Wrapped(o.y - y);
						const double p = ex * ex + ey * ey - o.r * o.r;
						int k = 3;
						while (k > 0 && p < P[k - 1]) k--;
						if (k == 3) continue;
						for (int m = 2; m > k; m--) { P[m] = P[m - 1]; I[m] = I[m - 1]; dx[m] = dx[m - 1]; dy[m] = dy[m - 1]; }
						P[k] = p; I[k] = b; dx[k] = ex; dy[k] = ey;
					}
			b1 = I[0];
			b2 = I[1];
			// The distance to the wall (radical line) between bubbles a and b.
			const auto wall = [&](int k) { return (P[k] - P[0]) / std::max(2 * std::hypot(dx[k] - dx[0], dy[k] - dy[0]), 1e-6); };
			wall2 = I[1] >= 0 ? wall(1) : 1e9;
			wall3 = I[2] >= 0 ? wall(2) : 1e9;
		}
	};

	/**
	 * Foam seen close: bright walls between the bubbles (the liquid in them
	 * catches the light), heavier where three meet, the thin film over each
	 * bubble faint, brightest at its rim, and here and there a wall burst so two
	 * bubbles open into one hole. The walls wander, not ruled straight.
	 */
	double FrothAt(const FFroth& froth, double x, double y, double n, uint32_t seed)
	{
		const double u = x / n, v = y / n;
		const double wx = x + (Fbm(u, v, 6, 3, seed + 1) - 0.5) * 9.0, wy = y + (Fbm(u, v, 6, 3, seed + 2) - 0.5) * 9.0;
		int b1, b2;
		double w2, w3;
		froth.Nearest(wx, wy, b1, w2, w3, b2);
		if (b1 < 0) return 0;
		const FFroth::FBubble& A = froth.Bubbles[b1];
		const double rB = b2 >= 0 ? froth.Bubbles[b2].r : A.r;
		// Walls thicken with the bubbles' size and vary along their length.
		const double thick = (0.55 + 0.09 * std::sqrt(A.r + rB)) * (0.6 + 0.8 * Fbm(u, v, 24, 2, seed + 3));
		double wall = 1 - Smooth(thick * 0.4, thick * 1.5, w2);
		// A burst wall: the two bubbles one hole (a seed for each pair of them).
		const uint32_t lo = std::min(A.id, b2 >= 0 ? froth.Bubbles[b2].id : A.id), hi = std::max(A.id, b2 >= 0 ? froth.Bubbles[b2].id : A.id);
		if (Unit(Hash(lo, hi, seed + 7)) < 0.16) wall *= 0.12;
		// Plateau borders: where three walls meet, a fat node.
		const double node = 1 - Smooth(thick * 0.9, thick * 2.6, std::max(w2, w3));
		// The film: a rim of light just inside each wall, the middle clear; the
		// smallest bubbles' films too small to see apart, so they read as paler froth.
		const double film = 0.22 * std::exp(-w2 / std::max(0.22 * A.r, 0.6)) + 0.18 * Smooth(4.0, 1.5, A.r);
		const double grain = 0.85 + 0.3 * Unit(A.id);
		return std::clamp(std::max(wall, node) * grain + film * (1 - wall), 0.0, 1.0);
	}
}

std::vector<float> FoamDetailLevel0(int n)
{
	std::vector<float> out(static_cast<size_t>(n) * n * 4);
	const double k = n / 512.0;
	// Two froths: big bubbles over a fine one (radius about 2 to 24 texels, and 1.2 to 5).
	// (built side by side: most of the work is packing the fine one)
	std::unique_ptr<FFroth> fineP;
	std::thread fineBuild([&] { fineP = std::make_unique<FFroth>(n, 1.2 * k, 5.0 * k, 202); });
	const FFroth coarse(n, 2.0 * k, 24.0 * k, 101);
	fineBuild.join();
	const FFroth& fine = *fineP;
	// (rows shared out among the cores: about a second's work on one)
	const auto rows = [&](int y0, int y1) {
	for (int y = y0; y < y1; y++)
		for (int x = 0; x < n; x++)
		{
			const double u = (x + 0.5) / n, v = (y + 0.5) / n;
			// Bubbles: the big froth, and in the gaps of burst film, the fine one.
			const double big = FrothAt(coarse, x + 0.5, y + 0.5, n, 11);
			const double small = FrothAt(fine, x + 0.5, y + 0.5, n, 23);
			// (the fine froth only in patches, so between them the water shows)
			const double bubbles = std::clamp(std::max(big, 0.75 * small * Smooth(0.42, 0.62, Fbm(u, v, 5, 3, 41))), 0.0, 1.0);
			// Lumps: clumps of foam, marbled a little: noise pushed about by noise.
			const double qx = Fbm(u, v, 4, 3, 50), qy = Fbm(u + 0.37, v + 0.11, 4, 3, 54);
			const double lumps = std::clamp((Fbm(u + 0.08 * (qx - 0.5), v + 0.08 * (qy - 0.5), 4, 5, 20) - 0.5) * 1.25 + 0.5, 0.0, 1.0);
			// Streaks: ridged noise, eight times as long along v, the line wandering a little.
			const double wander = (Value(u, v, 3, 2, 31) - 0.5) * 0.12;
			const double r1 = 1 - std::abs(Value(u + wander, v, 40, 5, 32) * 2 - 1);
			const double r2 = 1 - std::abs(Value(u + wander * 0.5, v, 96, 12, 33) * 2 - 1);
			const double streaks = std::clamp(0.65 * std::pow(r1, 3) + 0.35 * std::pow(r2, 3), 0.0, 1.0);
			// Speckle: small single bubbles, a bright rim round a darker middle.
			double s1, s2;
			Cells(u, v, 140, 3, s1, s2);
			const double ring = Smooth(0.05, 0.13, s1) * (1 - Smooth(0.16, 0.26, s1));
			const double speckle = ring * Smooth(0.25, 0.75, Unit(Hash(static_cast<uint32_t>(std::floor(u * 140)), static_cast<uint32_t>(std::floor(v * 140)), 4)));
			float* t = &out[(static_cast<size_t>(y) * n + x) * 4];
			t[0] = static_cast<float>(bubbles);
			t[1] = static_cast<float>(lumps);
			t[2] = static_cast<float>(streaks);
			t[3] = static_cast<float>(speckle);
		}
	};
	const int threads = std::clamp(static_cast<int>(std::thread::hardware_concurrency()), 1, 16);
	std::vector<std::thread> pool;
	for (int i = 0; i < threads; i++) pool.emplace_back(rows, n * i / threads, n * (i + 1) / threads);
	for (std::thread& t : pool) t.join();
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
