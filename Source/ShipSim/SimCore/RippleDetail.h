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

/** The full-size level as floats (RGBA), for checking. */
std::vector<float> RippleDetailLevel0(int n = kRippleN);

/** Every mip level, largest first, as half-float RGBA; levels[m] is (n >> m) squared texels. */
std::vector<std::vector<uint16_t>> MakeRippleDetail(int n = kRippleN);
}
