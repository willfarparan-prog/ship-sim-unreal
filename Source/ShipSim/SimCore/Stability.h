// How stable a boat is in calm water, from the same buoyancy columns the sim
// floats her on: the righting-arm (GZ) curve, GM, and the natural periods the
// weights and the waterplane give her. Measures; changes nothing.
//
// At each heel she is let sink and trim until she floats level with her
// weight again, and the righting arm is the moment that tries to bring her
// back divided by her weight. So it is what the sim does, columns measured
// straight down and all, not what a real hull of her lines would do.
#pragma once

#include "BoatDef.h"

#include <vector>

namespace ss
{
struct StabilityReport
{
	struct Point { double heel, GZ, trim, sinkage; bool floats; };
	double tonnes = 0;
	/** Her mean draught at this load, m. */
	double draft = 0;
	double KG = 0, KB = 0, BM = 0;
	/** Metacentric height from the hull's shape (KB + BM - KG), m. */
	double GMshape = 0;
	/** From the slope of the GZ curve at the upright (what the sim really gives), m. */
	double GM = 0;
	/** Longitudinal metacentric height, m. */
	double GML = 0;
	/** Heel 0 to 180 degrees, every degree. */
	std::vector<Point> curve;
	double maxGZ = 0, maxGZAngle = 0;
	/** Where the righting arm first goes negative past its maximum; 180 if never. */
	double vanishing = 180;
	/** Area under the curve 0-30, 0-40 and 30-40 degrees (m rad): the IMO criteria. */
	double area30 = 0, area40 = 0, area30to40 = 0;
	/** Righting arm at 30 degrees, m. */
	double GZ30 = 0;
	/** Undamped natural periods (s) from the weights, added mass and stiffness. */
	double rollPeriod = 0, heavePeriod = 0, pitchPeriod = 0;
	/** Righting arm at a heel (degrees, either side), interpolated. */
	double GZAt(double heelDeg) const;
};

/** At a load (Vessel::SetLoad: 0 in ballast .. 1 full, her design condition). */
StabilityReport MeasureStability(const BoatDef& boat, double load = 1);
} // namespace ss
