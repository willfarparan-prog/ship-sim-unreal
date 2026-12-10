// 16-bit floats, for the textures the water material reads.
#pragma once

#include <cstdint>
#include <cstring>

namespace ss
{
/** The nearest half-precision float (round to nearest, ties up). */
inline uint16_t FloatToHalf(float f)
{
#if defined(__aarch64__) && defined(__clang__)
	const __fp16 h = static_cast<__fp16>(f);
	uint16_t u;
	std::memcpy(&u, &h, 2);
	return u;
#else
	uint32_t x;
	std::memcpy(&x, &f, 4);
	const uint32_t sign = (x >> 16) & 0x8000u;
	const int32_t e = static_cast<int32_t>((x >> 23) & 0xffu) - 127 + 15;
	uint32_t m = x & 0x7fffffu;
	if (e >= 31) return static_cast<uint16_t>(sign | 0x7c00u);  // too big (or not a number): infinity
	if (e <= 0)
	{
		if (e < -10) return static_cast<uint16_t>(sign);  // too small
		m |= 0x800000u;                                    // a subnormal half
		const uint32_t shift = static_cast<uint32_t>(14 - e);
		uint32_t h = m >> shift;
		if ((m >> (shift - 1)) & 1u) h++;
		return static_cast<uint16_t>(sign | h);
	}
	uint32_t h = sign | (static_cast<uint32_t>(e) << 10) | (m >> 13);
	if (m & 0x1000u) h++;  // may carry into the exponent, which is right
	return static_cast<uint16_t>(h);
#endif
}

inline float HalfToFloat(uint16_t h)
{
	const uint32_t sign = static_cast<uint32_t>(h & 0x8000u) << 16;
	const uint32_t e = (h >> 10) & 0x1fu;
	const uint32_t m = h & 0x3ffu;
	uint32_t x;
	if (e == 0)
	{
		if (m == 0) x = sign;
		else
		{
			// A subnormal half: normalise it.
			uint32_t mm = m, ee = 113;
			while (!(mm & 0x400u)) { mm <<= 1; ee--; }
			x = sign | (ee << 23) | ((mm & 0x3ffu) << 13);
		}
	}
	else if (e == 31) x = sign | 0x7f800000u | (m << 13);
	else x = sign | ((e + 112) << 23) | (m << 13);
	float f;
	std::memcpy(&f, &x, 4);
	return f;
}
} // namespace ss
