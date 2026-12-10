// The rubber along a pier face (the browser's sim/fenders.js): a straight run
// of fenders a hull can lie against. They push back harder the further they
// are squeezed, give back less than they take, and the boat keeps a record of
// how gently she came alongside.
#pragma once

#include "SimMath.h"

#include <vector>

namespace ss
{
class Vessel;

struct FenderLine
{
	double ax = 0, az = 0, bx = 0, bz = 0;
	double reach = 0.8, travel = 0.44;
	double load = 60e3;  // N per metre of face at rated deflection
	double rebound = 0.5;
	double minX = 0, maxX = 0, minZ = 0, maxZ = 0;
};

FenderLine MakeFenderLine(double ax, double az, double bx, double bz, double reach, double travel, double load, double rebound = 0.5);

/** How a boat has been landing on fenders. */
struct Berthing
{
	bool touching = false;
	double hitSpeed = 0, maxHit = 0;  // m/s closing when first touching
	double force = 0, peakForce = 0;  // N
	double squeeze = 0, peakSqueeze = 0;  // m
};

/** The fenders' push on a boat, added to her world force and torque. */
void FenderForce(Vessel& v, const std::vector<FenderLine>& fenders, Vec3& F, Vec3& Tq);
} // namespace ss
