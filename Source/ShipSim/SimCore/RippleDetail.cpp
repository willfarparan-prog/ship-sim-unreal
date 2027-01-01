#include "RippleDetail.h"

#include "Half.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ss
{
namespace
{
	double Rand(uint32_t& s)
	{
		s ^= s << 13;
		s ^= s >> 17;
		s ^= s << 5;
		return (s & 0xffffffu) / 16777216.0;
	}
}

std::vector<RippleWave> RippleWaves(float& fx, float& fy, int n)
{
	constexpr int kWaves = 220;
	std::vector<RippleWave> waves;
	uint32_t seed = 12345;
	double vx = 0, vy = 0;
	for (int w = 0; w < kWaves; w++)
	{
		// Wave number spread evenly in its logarithm; direction about +u, some every way.
		const double mag = 6 * std::pow(20.0, (w + Rand(seed)) / kWaves);
		const double spread = (Rand(seed) + Rand(seed) + Rand(seed) - 1.5) * 1.5;
		const int nx = static_cast<int>(std::lround(mag * std::cos(spread))), ny = static_cast<int>(std::lround(mag * std::sin(spread)));
		const double k = std::hypot(nx, ny);
		if (k < 1) continue;
		const int phase = static_cast<int>(Rand(seed) * n) % n;
		waves.push_back({nx, ny, static_cast<float>(phase) / n});
		// A cosine's square averages a half.
		vx += 0.5 * (nx / k) * (nx / k);
		vy += 0.5 * (ny / k) * (ny / k);
	}
	fx = static_cast<float>(1 / std::sqrt(vx));
	fy = static_cast<float>(1 / std::sqrt(vy));
	return waves;
}

std::vector<float> RippleDetailLevel0(int n)
{
	constexpr double kTau = 6.283185307179586;
	// A sine table of n steps: with whole wave numbers every phase is one of them.
	std::vector<float> sine(n);
	for (int i = 0; i < n; i++) sine[i] = static_cast<float>(std::sin(kTau * i / n));
	std::vector<float> out(static_cast<size_t>(n) * n * 4, 0.f);
	float fx = 1, fy = 1;
	for (const RippleWave& wave : RippleWaves(fx, fy, n))
	{
		const int nx = wave.nx, ny = wave.ny;
		const double k = std::hypot(nx, ny);
		const int phase = static_cast<int>(std::lround(wave.phase * n)) % n;
		const float dx = static_cast<float>(nx / k), dy = static_cast<float>(ny / k);
		const float height = static_cast<float>(1 / k);
		for (int y = 0; y < n; y++)
		{
			int at = ((ny * y + phase) % n + n) % n;
			const int step = ((nx % n) + n) % n;
			float* row = &out[static_cast<size_t>(y) * n * 4];
			for (int x = 0; x < n; x++)
			{
				const float c = sine[(at + n / 4) % n];
				row[x * 4] += dx * c;
				row[x * 4 + 1] += dy * c;
				row[x * 4 + 3] += height * sine[at];
				at += step;
				if (at >= n) at -= n;
			}
		}
	}
	for (size_t i = 0; i < out.size(); i += 4)
	{
		out[i] *= fx;
		out[i + 1] *= fy;
		out[i + 2] = out[i] * out[i] + out[i + 1] * out[i + 1];
		out[i + 3] *= 0.1f;
	}
	return out;
}

std::vector<std::vector<uint16_t>> MakeRippleDetail(int n)
{
	std::vector<float> level = RippleDetailLevel0(n);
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
