#include "CloudField.h"

#include "Half.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numeric>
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

	/** Value noise with p cells across the square, repeating every p cells. */
	double Value(double u, double v, int p, uint32_t seed)
	{
		const double x = u * p, y = v * p;
		const int ix = static_cast<int>(std::floor(x)), iy = static_cast<int>(std::floor(y));
		double fx = x - ix, fy = y - iy;
		fx = fx * fx * (3 - 2 * fx);
		fy = fy * fy * (3 - 2 * fy);
		const auto at = [&](int i, int j) { return Unit(Hash(Wrap(i, p), Wrap(j, p), seed)); };
		const double a = at(ix, iy), b = at(ix + 1, iy), c = at(ix, iy + 1), d = at(ix + 1, iy + 1);
		return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
	}

	/** Octaves from `cells` across the square up, each twice as fine and half as strong. */
	double Fbm(double u, double v, int cells, int octaves, uint32_t seed)
	{
		double n = 0, amp = 0.5, sum = 0;
		for (int o = 0; o < octaves; o++, cells *= 2, amp *= 0.5)
		{
			n += amp * Value(u, v, cells, seed + o);
			sum += amp;
		}
		return n / sum;
	}

	/** The clouds at (u, v) on the square, before they are evened out: cumulus
	 * in clumps about a kilometre across (24 cells across 20 km), warped so they are
	 * lumpy rather than round, gathered into larger groups with gaps between. */
	double Raw(double u, double v, int base, uint32_t seed)
	{
		const double wu = Fbm(u, v, base / 2, 3, seed + 40) - 0.5, wv = Fbm(u, v, base / 2, 3, seed + 50) - 0.5;
		const double du = u + 0.6 * wu / base, dv = v + 0.6 * wv / base;
		// Each octave twice as fine and well under half as strong, so the clumps
		// keep their shape and only their edges are ragged.
		double n = 0, amp = 0.5, sum = 0;
		int cells = base;
		for (int o = 0; o < 6; o++, cells *= 2, amp *= 0.42)
		{
			n += amp * Value(du, dv, cells, seed + o);
			sum += amp;
		}
		const double groups = Fbm(u, v, std::max(base / 8, 1), 2, seed + 60);
		return n / sum + 0.15 * (groups - 0.5);
	}

	/** Each value replaced by its rank among them all, 0..1. */
	void Even(std::vector<float>& out, int n, int channel)
	{
		const size_t count = static_cast<size_t>(n) * n;
		std::vector<uint32_t> order(count);
		std::iota(order.begin(), order.end(), 0u);
		std::sort(order.begin(), order.end(), [&](uint32_t a, uint32_t b) { return out[a * 4 + channel] < out[b * 4 + channel]; });
		for (size_t r = 0; r < count; r++) out[order[r] * 4 + channel] = static_cast<float>((r + 0.5) / count);
	}
}

std::vector<float> CloudFieldLevel0(int n)
{
	std::vector<float> out(static_cast<size_t>(n) * n * 4, 0.f);
	const auto rows = [&](int y0, int y1) {
		for (int y = y0; y < y1; y++)
			for (int x = 0; x < n; x++)
			{
				const double u = (x + 0.5) / n, v = (y + 0.5) / n;
				float* t = &out[(static_cast<size_t>(y) * n + x) * 4];
				t[0] = static_cast<float>(Raw(u, v, 24, 11));
				t[1] = static_cast<float>(Raw(u, v, 96, 23));
			}
	};
	const int threads = std::clamp(static_cast<int>(std::thread::hardware_concurrency()), 1, 16);
	std::vector<std::thread> pool;
	for (int i = 0; i < threads; i++) pool.emplace_back(rows, n * i / threads, n * (i + 1) / threads);
	for (std::thread& t : pool) t.join();
	Even(out, n, 0);
	Even(out, n, 1);
	// The tops: the clouds' rank smoothed over about 300 m (a box of 9 texels, twice), so a
	// clump's middle stands higher than its edge.
	std::vector<float> a(static_cast<size_t>(n) * n), b(a.size());
	for (size_t i = 0; i < a.size(); i++) a[i] = out[i * 4];
	for (int pass = 0; pass < 2; pass++)
	{
		for (int y = 0; y < n; y++)
			for (int x = 0; x < n; x++)
			{
				float s = 0;
				for (int k = -4; k <= 4; k++) s += a[static_cast<size_t>(y) * n + Wrap(x + k, n)];
				b[static_cast<size_t>(y) * n + x] = s / 9;
			}
		for (int y = 0; y < n; y++)
			for (int x = 0; x < n; x++)
			{
				float s = 0;
				for (int k = -4; k <= 4; k++) s += b[static_cast<size_t>(Wrap(y + k, n)) * n + x];
				a[static_cast<size_t>(y) * n + x] = s / 9;
			}
	}
	for (size_t i = 0; i < a.size(); i++)
	{
		out[i * 4 + 2] = a[i];
		out[i * 4 + 3] = out[i * 4] * out[i * 4];
	}
	return out;
}

std::vector<std::vector<uint16_t>> MakeCloudField(int n)
{
	std::vector<float> level = CloudFieldLevel0(n);
	std::vector<std::vector<uint16_t>> levels;
	for (int size = n;; size /= 2)
	{
		std::vector<uint16_t> halfs(level.size());
		for (size_t i = 0; i < level.size(); i++) halfs[i] = FloatToHalf(level[i]);
		levels.push_back(std::move(halfs));
		if (size == 1) break;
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
