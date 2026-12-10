// Bilge keels and active fin stabilisers (the browser's sim/stabilisers.js).
#pragma once

namespace ss
{
class Vessel;
struct PhysicsDef;

class Stabilisers
{
public:
	double angle = 0;   // fin angle, rad
	double moment = 0;  // N m, last substep
	bool on = false;

	void Init(const Vessel& v);
	void Update(const Vessel& v, double dt);
	/** Roll moment (body z) at forward speed u through the water. */
	double RollMoment(double u, double wz);

private:
	const PhysicsDef* p = nullptr;
	double kBilge = 0, wn = 0;
};
} // namespace ss
