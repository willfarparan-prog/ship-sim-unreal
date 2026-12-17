// What a boat asks of the sea (see the browser's sim/README.md), and the
// simple exact sea used by the reference runs.
#pragma once

#include "SimMath.h"

#include <functional>
#include <vector>

namespace ss
{
/**
 * One train of waves, as the boats' steady (second-order) forces need it: the
 * waves' drift push and their added resistance. zeta2 is the mean square of
 * the amplitude it stands for: (H/2)^2 for a regular wave of height H, and
 * Hs^2/8 for an irregular sea of significant height Hs (twice its variance).
 */
struct WaveTrain { double zeta2 = 0, period = 1, towardDeg = 0; };

class Sea
{
public:
	virtual ~Sea() = default;
	double time = 0;       // s
	double windSpeed = 0;  // m/s
	double windFrom = 0;   // degrees the wind blows from

	/** Surface height (m) at world (x, z). */
	virtual double SampleHeight(double x, double z) = 0;
	/** The surface height, and in `pushing` the height its pressure amounts to
	 *  `down` metres under the water: short waves are barely felt down there. */
	virtual double SampleHeights(double x, double z, double down, double& pushing)
	{
		(void)down;
		return pushing = SampleHeight(x, z);
	}
	/** The waves' horizontal water velocity `down` metres below the surface. */
	virtual void Orbital(double x, double z, double down, double& ox, double& oz) = 0;
	/** Surface current (m/s). */
	virtual void Current(double x, double z, double& ox, double& oz) = 0;
	/** Charted depth (m below mean sea level), 0 on land. */
	virtual double DepthAt(double x, double z) = 0;
	/** The wave trains running at (x, z) now (none by default: a calm). */
	virtual void Trains(double x, double z, std::vector<WaveTrain>& out)
	{
		(void)x;
		(void)z;
		out.clear();
	}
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
	double SampleHeights(double x, double z, double down, double& pushing) override
	{
		double h = 0;
		pushing = 0;
		for (const Wave& w : waves)
		{
			const double e = w.amp * std::cos(w.k * (w.dx * x + w.dz * z) - w.om * time + w.phase);
			h += e;
			pushing += e * std::exp(-w.k * down);
		}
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
	void Trains(double, double, std::vector<WaveTrain>& out) override
	{
		out.clear();
		for (const Wave& w : waves)
		{
			// (back from the direction it runs: dx = sin a, dz = -cos a)
			const double toward = std::atan2(w.dx, -w.dz) * 180 / kPi;
			out.push_back({w.amp * w.amp, 2 * kPi / w.om, toward});
		}
	}
};
} // namespace ss
