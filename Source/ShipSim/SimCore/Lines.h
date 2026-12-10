// Ropes: mooring lines and towlines (the browser's sim/lines.js). A line is
// slack until its ends are further apart than its length; past that it
// stretches like a spring and pulls them together. Pulled past its breaking
// load it parts. A winch can heave it in or pay it out.
#pragma once

#include "SimMath.h"

#include <string>

namespace ss
{
class Vessel;

/** One end: on a boat (r, body coordinates from her CG) or ashore (at, world metres). */
struct LineEnd
{
	Vessel* body = nullptr;
	Vec3 r;
	Vec3 at;
};

class Line
{
public:
	struct Winch { bool on = false; double rate = 0, hold = 0, min = 1, max = 0; };

	std::string name = "line";
	LineEnd a, b;
	double length = 0, breakingLoad = 0, stretch = 0.2, damping = 0.3;
	double tension = 0, peak = 0;  // N
	bool parted = false;
	bool told = false;             // the player has heard that it parted
	Winch winch;

	/** Call once the ends are set: the mass the damping works against. */
	void Weigh();
	/** Distance between the ends now. */
	double Span() const;
	void Ends(Vec3& outA, Vec3& outB) const;
	/** Share of the breaking load carried. */
	double Load() const { return breakingLoad > 0 ? tension / breakingLoad : 0; }
	/** Heave in (rate > 0, m/s) until the tension is hold or it is down to min m. */
	void Haul(double rate, double hold, double minLength, double maxLength = 1e30);
	/** Once a tick: the winch. */
	void Update(double dt);
	/** Tension now, and the unit vector from end a toward end b. */
	double Solve(Vec3& dir);
	/** Adds this line's pull on a boat to her world force and torque. */
	void Force(Vessel& body, Vec3& F, Vec3& Tq);
	/** Make it fast on its boats. */
	void Attach();
	/** Let go. */
	void Release();

private:
	double mass = 1e5;
};

/** Where lines are made fast on a boat ("bow", "fwdStbd"...), from her CG. */
Vec3 Fitting(const Vessel& v, const char* name);
} // namespace ss
