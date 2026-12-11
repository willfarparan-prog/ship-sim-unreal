#include "ShoreField.h"

#include "Half.h"
#include "World.h"

#include <algorithm>
#include <cmath>

namespace ss
{
std::vector<uint16_t> MakeShoreField(const World& world, double minX, double minZ, double span, int n, double reach)
{
	const double cell = span / n;
	const int M = static_cast<int>(std::ceil(reach / cell));
	const int NN = n + 2 * M;
	const double gx0 = minX - M * cell, gz0 = minZ - M * cell;
	const size_t count = static_cast<size_t>(NN) * NN;

	// Each cell remembers the nearest point of the coastline found so far
	// (relative to its own grid origin, in floats) and how much a beach it is.
	std::vector<float> sx(count), sz(count), sw(count, 0), d2(count, 1e30f);
	std::vector<uint8_t> has(count, 0);
	const auto Centre = [&](int i, int j, double& cx, double& cz) {
		cx = (i + 0.5) * cell;
		cz = (j + 0.5) * cell;
	};

	// Seed the cells along every stretch of coast near the square with their
	// exact nearest points.
	const double lo = -cell, hi = NN * cell + cell;
	for (const Segment& s : world.shore)
	{
		const double ax = s.ax - gx0, az = s.az - gz0, bx = s.bx - gx0, bz = s.bz - gz0;
		if (std::max(ax, bx) < lo || std::min(ax, bx) > hi || std::max(az, bz) < lo || std::min(az, bz) > hi) continue;
		const double dx = bx - ax, dz = bz - az;
		const double l2 = dx * dx + dz * dz;
		const int steps = std::max(1, static_cast<int>(std::ceil(std::sqrt(l2) / (cell * 0.5))));
		for (int k = 0; k <= steps; k++)
		{
			const double px = ax + dx * k / steps, pz = az + dz * k / steps;
			const int ci = static_cast<int>(std::floor(px / cell)), cj = static_cast<int>(std::floor(pz / cell));
			for (int dj = -1; dj <= 1; dj++)
				for (int di = -1; di <= 1; di++)
				{
					const int i = ci + di, j = cj + dj;
					if (i < 0 || j < 0 || i >= NN || j >= NN) continue;
					double cx, cz;
					Centre(i, j, cx, cz);
					const double t = l2 > 0 ? std::min(std::max(((cx - ax) * dx + (cz - az) * dz) / l2, 0.0), 1.0) : 0;
					const double qx = ax + dx * t, qz = az + dz * t;
					const double dd = (cx - qx) * (cx - qx) + (cz - qz) * (cz - qz);
					const size_t c = static_cast<size_t>(j) * NN + i;
					if (dd < d2[c])
					{
						d2[c] = static_cast<float>(dd);
						sx[c] = static_cast<float>(qx);
						sz[c] = static_cast<float>(qz);
						sw[c] = static_cast<float>(s.wa + (s.wb - s.wa) * t);
						has[c] = 1;
					}
				}
		}
	}

	// Hand the nearest points on to the neighbours, both ways down the square
	// (Danielsson's sweeps), so every cell ends with the nearest it can reach.
	const auto Test = [&](int i, int j, int ni, int nj) {
		if (ni < 0 || nj < 0 || ni >= NN || nj >= NN) return;
		const size_t k = static_cast<size_t>(j) * NN + i, kn = static_cast<size_t>(nj) * NN + ni;
		if (!has[kn]) return;
		const float cx = static_cast<float>((i + 0.5) * cell), cz = static_cast<float>((j + 0.5) * cell);
		const float dx = cx - sx[kn], dz = cz - sz[kn];
		const float dd = dx * dx + dz * dz;
		if (dd < d2[k])
		{
			d2[k] = dd;
			sx[k] = sx[kn];
			sz[k] = sz[kn];
			sw[k] = sw[kn];
			has[k] = 1;
		}
	};
	for (int j = 0; j < NN; j++)
	{
		for (int i = 0; i < NN; i++)
		{
			Test(i, j, i - 1, j);
			Test(i, j, i - 1, j - 1);
			Test(i, j, i, j - 1);
			Test(i, j, i + 1, j - 1);
		}
		for (int i = NN - 1; i >= 0; i--) Test(i, j, i + 1, j);
	}
	for (int j = NN - 1; j >= 0; j--)
	{
		for (int i = NN - 1; i >= 0; i--)
		{
			Test(i, j, i + 1, j);
			Test(i, j, i + 1, j + 1);
			Test(i, j, i, j + 1);
			Test(i, j, i - 1, j + 1);
		}
		for (int i = 0; i < NN; i++) Test(i, j, i - 1, j);
	}

	// Which cells of the square are land: fill each island row by row.
	std::vector<uint8_t> land(static_cast<size_t>(n) * n, 0);
	std::vector<double> cross;
	for (const CoastPoly& p : world.coast)
	{
		if (p.maxX < minX || p.minX > minX + span || p.maxZ < minZ || p.minZ > minZ + span) continue;
		const int N = static_cast<int>(p.pts.size() / 2);
		for (int row = 0; row < n; row++)
		{
			const double rz = minZ + (row + 0.5) * cell;
			if (rz < p.minZ || rz > p.maxZ) continue;
			cross.clear();
			for (int i = 0, j = N - 1; i < N; j = i++)
			{
				const double xi = p.pts[2 * i], zi = p.pts[2 * i + 1], xj = p.pts[2 * j], zj = p.pts[2 * j + 1];
				if ((zi > rz) != (zj > rz)) cross.push_back(((xj - xi) * (rz - zi)) / (zj - zi) + xi);
			}
			std::sort(cross.begin(), cross.end());
			for (size_t k = 0; k + 1 < cross.size(); k += 2)
			{
				const int c0 = std::max(0, static_cast<int>(std::ceil((cross[k] - minX) / cell - 0.5)));
				const int c1 = std::min(n - 1, static_cast<int>(std::floor((cross[k + 1] - minX) / cell - 0.5)));
				for (int c = c0; c <= c1; c++) land[static_cast<size_t>(row) * n + c] ^= 1;
			}
		}
	}

	std::vector<uint16_t> out(static_cast<size_t>(n) * n * 4);
	for (int j = 0; j < n; j++)
		for (int i = 0; i < n; i++)
		{
			const size_t g = static_cast<size_t>(j + M) * NN + (i + M);
			const size_t o = static_cast<size_t>(j) * n + i;
			double d = has[g] ? std::sqrt(static_cast<double>(d2[g])) : 30000.0;
			d = std::min(d, 30000.0);
			if (land[o]) d = -d;
			out[4 * o] = FloatToHalf(static_cast<float>(d > 0 ? std::min(d / kShoreFade, 1.0) : 0.0));
			out[4 * o + 1] = FloatToHalf(has[g] ? sw[g] : 0.f);
			out[4 * o + 2] = FloatToHalf(static_cast<float>(d));
			out[4 * o + 3] = 0;
		}
	return out;
}
} // namespace ss
