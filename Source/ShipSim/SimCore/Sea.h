// What a boat asks of the sea (see the browser's sim/README.md), and the
// simple exact sea used by the reference runs.
#pragma once

#include "SimMath.h"

#include <functional>
#include <vector>

namespace ss
{
class Sea
{
public:
	virtual ~Sea() = default;
	double time = 0;       // s
	double windSpeed = 0;  // m/s
	double windFrom = 0;   // degrees the wind blows from

	/** Surface height (m) at world (x, z). */
	virtual double SampleHeight(double x, double z) = 0;
	/** The waves' horizontal water velocity `down` metres below the surface. */
	virtual void Orbital(double x, double z, double down, double& ox, double& oz) = 0;
	/** Surface current (m/s). */
	virtual void Current(double x, double z, double& ox, double& oz) = 0;
	/** Charted depth (m below mean sea level), 0 on land. */
	virtual double DepthAt(double x, double z) = 0;
};

/** Still water or regular Airy waves, from a formula (sim/test-sea.js). */
class TestSea : public Sea
{
public:
	struct Wave { double amp, om, k, dx, dz, phase; };
	std::vector<Wave> waves;
	double currentX = 0, currentZ = 0;
	std::function<double(double, double)> depth = [](double, double) { return 1000.0; };

	void AddWave(double height, double period, double towardDeg, double phase = 0)
	{
		const double om = 2 * kPi / period;
		const double k = om * om / kGrav;
		const double a = towardDeg * kPi / 180;
		waves.push_back({height / 2, om, k, std::sin(a), -std::cos(a), phase});
	}
	double SampleHeight(double x, double z) override
	{
		double h = 0;
		for (const Wave& w : waves) h += w.amp * std::cos(w.k * (w.dx * x + w.dz * z) - w.om * time + w.phase);
		return h;
	}
	void Orbital(double x, double z, double down, double& ox, double& oz) override
	{
		ox = oz = 0;
		for (const Wave& w : waves)
		{
			const double u = w.amp * w.om * std::exp(-w.k * down) * std::cos(w.k * (w.dx * x + w.dz * z) - w.om * time + w.phase);
			ox += u * w.dx;
			oz += u * w.dz;
		}
	}
	void Current(double, double, double& ox, double& oz) override { ox = currentX; oz = currentZ; }
	double DepthAt(double x, double z) override { return depth(x, z); }
};
} // namespace ss
