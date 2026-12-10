// Collisions in the water plane (the browser's world/collision.js): boats
// against the shore and against each other, with impulses that include spin.
#pragma once

#include "World.h"

#include <vector>

namespace ss
{
class Vessel;

/** Returns the closing speed of the hardest contact (m/s). */
double CollideShore(Vessel& v, const std::vector<const Segment*>& shore);
double CollidePair(Vessel& a, Vessel& b);
} // namespace ss
