// The small waves finer than the FFT tiles, as a square of water that repeats
// seamlessly, for the water material's normals: a few hundred waves, 6 to 120
// across the square, mostly running along +u (turn it down the wind), with the
// same slope energy in every octave.
//
//   R  slope along u
//   G  slope along v
//   B  slope squared (R^2 + G^2 before averaging), so a mip knows how much
//      slope it has lost and can blur the reflection by that instead
//   A  height, for what it's worth
//
// R and G are scaled so each has a root-mean-square of 1 at full size.
#pragma once

#include <cstdint>
#include <vector>

namespace ss
{
constexpr int kRippleN = 512;

/** One of the small waves: whole wave numbers across the square (nx, ny), and its phase (0..1). */
struct RippleWave
{
	int nx = 0, ny = 0;
	float phase = 0;
};

/** The waves the square is made of, and the factors (fx, fy) that give each slope a root-mean-square of 1.
 *  The water draws them on the graphics card each frame (Tools/unreal/ripple.hlsl), each running
 *  at its own speed; the texture below is the same square, still. */
std::vector<RippleWave> RippleWaves(float& fx, float& fy, int n = kRippleN);

/** The full-size level as floats (RGBA), for checking. */
std::vector<float> RippleDetailLevel0(int n = kRippleN);

/** Every mip level, largest first, as half-float RGBA; levels[m] is (n >> m) squared texels. */
std::vector<std::vector<uint16_t>> MakeRippleDetail(int n = kRippleN);
}
