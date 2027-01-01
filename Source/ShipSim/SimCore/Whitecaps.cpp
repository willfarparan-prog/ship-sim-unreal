#include "Whitecaps.h"

#include "Half.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace ss
{
double SqueezeBelow(const std::vector<uint16_t>& squeeze, int n, double l0, double l1, double share, double s0, double s1)
{
	if (n <= 0 || squeeze.size() < static_cast<size_t>(2 * n) * n * 4) return 1;
	constexpr int kSide = 96;  // 9216 points, about 10 m apart
	std::vector<double> js;
	js.reserve(kSide * kSide);
	// Each tile read as the graphics card reads it, blending the four texels
	// round the point: the finest waves' squeeze is softened, as it is on screen.
	const auto read = [&](int tile, double x, double z, double v[3]) {
		const double l = tile == 0 ? l0 : l1;
		const double fx = x / l * n - 0.5, fz = z / l * n - 0.5;
		const double ix = std::floor(fx), iz = std::floor(fz);
		const double wx = fx - ix, wz = fz - iz;
		v[0] = v[1] = v[2] = 0;
		for (int dj = 0; dj < 2; dj++)
			for (int di = 0; di < 2; di++)
			{
				int i = (static_cast<int>(ix) + di) % n, j = (static_cast<int>(iz) + dj) % n;
				if (i < 0) i += n;
				if (j < 0) j += n;
				const uint16_t* t = squeeze.data() + (static_cast<size_t>(j) * 2 * n + tile * n + i) * 4;
				const double w = (di ? wx : 1 - wx) * (dj ? wz : 1 - wz);
				for (int c = 0; c < 3; c++) v[c] += w * HalfToFloat(t[c]);
			}
	};
	uint32_t h = 2463534242u;
	for (int b = 0; b < kSide; b++)
		for (int a = 0; a < kSide; a++)
		{
			h ^= h << 13; h ^= h >> 17; h ^= h << 5;
			const double x = (a + (h & 0xffff) / 65536.0) * 1024.0 / kSide;
			const double z = (b + (h >> 16) / 65536.0) * 1024.0 / kSide;
			double p[3], q[3];
			read(0, x, z, p);
			read(1, x, z, q);
			const double xx = s0 * p[0] + s1 * q[0];
			const double zz = s0 * p[1] + s1 * q[1];
			const double xz = s0 * p[2] + s1 * q[2];
			js.push_back((1 + xx) * (1 + zz) - xz * xz);
		}
	const size_t k = std::min(js.size() - 1, static_cast<size_t>(std::max(share, 0.0) * js.size()));
	std::nth_element(js.begin(), js.begin() + static_cast<std::ptrdiff_t>(k), js.end());
	return js[k];
}
}
