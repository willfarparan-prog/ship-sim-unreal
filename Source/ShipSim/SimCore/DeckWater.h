// Water shipped on deck: over the gunwales, out through the freeing ports
// and scuppers, lying level and weighing the boat down where it lies
// (the browser's sim/deck-water.js).
#pragma once

#include "SimMath.h"

#include <vector>

namespace ss
{
class Vessel;

class DeckWater
{
public:
	double volume = 0;  // m^3
	double settle = 5;  // s after being placed before water can come aboard
	double level = 0;   // world height of the surface (only when volume > 0)
	bool hasLevel = false;
	double inflow = 0;
	Vec3 centroid;      // body frame, where the weight acts

	void Reset();
	void Update(Vessel& v, double dt);
	double Tonnes() const { return (volume * kRho) / 1000; }

private:
	std::vector<double> floorY;  // world height of each cell's floor
};
} // namespace ss
