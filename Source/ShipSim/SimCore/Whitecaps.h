// How far the surface must be squeezed for a crest to break, measured from the
// waves themselves.
//
// A crest breaks where the Jacobian J of the waves' sideways motion falls low
// (the surface bunching up); Monahan's whitecap cover says what share of the
// sea that should be at each wind. Read off a normal distribution with the
// spectrum's spread of J, the threshold is far off in a big sea: J's low tail
// is not normal once the waves are steep, and a storm then broke on a fifth of
// the crests it should. This finds the J below which that share of the sea
// lies, from a snapshot's squeeze copy (SeaSnapshot::squeeze).
#pragma once

#include <cstdint>
#include <vector>

namespace ss
{
/**
 * The J below which `share` of the open sea lies: J = (1 + Dxx)(1 + Dzz) - Dxz^2
 * from tiles 0 and 1 together (squeeze: 2N x N half RGBA, tile 0 on the left,
 * tile 1 on the right; tiles l0 and l1 metres across), at a fixed scatter of
 * points over a kilometre. s0 and s1 scale each tile, as shelter does
 * (FftSpectrum::shelterCurve), as the water material scales them.
 */
double SqueezeBelow(const std::vector<uint16_t>& squeeze, int n, double l0, double l1, double share, double s0 = 1, double s1 = 1);
}
