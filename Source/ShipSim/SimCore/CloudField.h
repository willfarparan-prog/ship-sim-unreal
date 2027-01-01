// The cloud layer's map: a square of cumulus that repeats seamlessly, made once
// at start-up, that the sky dome, the water's reflection and the clouds'
// shadows on the sea all read, so the same cloud is overhead, mirrored in the
// water and shading it.
//
//   R  the clouds: noise of many sizes, warped so the clumps are not round,
//      and evened out so a value is its rank: the share of the square above
//      t is 1 - t, so drawing cloud where R > 1 - cover covers that share of
//      the sky, as the weather's cover says
//   G  the same, finer (four times the cells), for edges up close
//   B  the clouds' tops: how far above the threshold a texel lies, smoothed,
//      for the thickness that darkens their bases
//   A  R squared: in the smaller mips its mean says how widely R spreads inside
//      a texel, so a blurred look still finds the right share of cloud
//
// The square is kCloudTileKm across on a layer kCloudHeightM up.
#pragma once

#include <cstdint>
#include <vector>

namespace ss
{
constexpr int kCloudFieldN = 512;
constexpr double kCloudTileKm = 20.0;
constexpr double kCloudHeightM = 2000.0;

/** Every mip level, largest first, as half-float RGBA; levels[m] is (N >> m) squared texels. */
std::vector<std::vector<uint16_t>> MakeCloudField(int n = kCloudFieldN);

/** The full-size level as floats (RGBA), for checking. */
std::vector<float> CloudFieldLevel0(int n = kCloudFieldN);
}
