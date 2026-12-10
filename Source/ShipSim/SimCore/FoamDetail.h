// The foam's detail texture: a square of sea foam that repeats seamlessly, for
// the water material to draw whitecaps, wind streaks and the foam against the
// hulls with, instead of working out noise for every pixel.
//
//   R  bubbles: the walls of a froth of bubbles, two sizes, bright where they meet
//   G  lumps: soft clumps of foam (four octaves of noise)
//   B  streaks: thin ridges stretched eight times longer along v than across u,
//      for foam the wind has drawn out (sample it with v down the wind)
//   A  speckle: single small bubbles
#pragma once

#include <cstdint>
#include <vector>

namespace ss
{
constexpr int kFoamDetailN = 512;

/** Every mip level, largest first, as half-float RGBA; levels[m] is (N >> m) squared texels. */
std::vector<std::vector<uint16_t>> MakeFoamDetail(int n = kFoamDetailN);

/** The full-size level as floats (RGBA), for checking. */
std::vector<float> FoamDetailLevel0(int n = kFoamDetailN);
}
