// The rigid-body boat on the sea (the browser's sim/vessel-sim.js): pillar
// buoyancy, hull forces, wind, propulsion and steering. Fixed ticks of
// kTick, each integrated in kSubsteps.
#pragma once

#include "BoatDef.h"
#include "DeckWater.h"
#include "Fenders.h"
#include "Hydro.h"
#include "Sea.h"
#include "Shallow.h"
#include "Stabilisers.h"
#include "Systems.h"

#include <vector>

namespace ss
{
constexpr double kTick = 1.0 / 60.0;
constexpr int kSubsteps = 4;

class Line;

/** Centreline from bow to stern in world x/z, with a radius. */
struct Capsule { double ax = 0, az = 0, bx = 0, bz = 0, r = 0; };

class Vessel
{
public:
	struct Pillar { Vec3 r; double area, len, damp, water, vy; bool house; double draft, push, pushVy; };
	/** The slamming force on the hull in the last substep (N). */
	double slam = 0;

	const BoatDef* def;
	Sea* sea;

	// From the hull.
	double mass = 0;
	Vec3 cg, windCE, I;
	double windSide = 0, windFront = 0, totalArea = 0, radius = 0;
	std::vector<Vec3> flowPoints, contactPoints;
	std::vector<Pillar> pillars;
	Vec3 propR, rudderR, clr;
	double vMax = 0, T0 = 0, kU = 0, kV = 0, cV = 0, cR = 0, kR2 = 0, rudderArea = 0;

	/** The hull and screw forces (Hydro.h). */
	Hydro hydro;
	/** The browser sim's simpler forces instead, for the checks against its recorded runs. */
	static inline bool classicHydro = false;

	// State.
	Vec3 pos, vel, omega;
	Quat q;
	double throttleCmd = 0, engine = 0, steerCmd = 0, steer = 0;
	double propWater = 0, wetFrac = 1, wetFrac0 = 1;
	double speed = 0, sog = 0, cog = 0, gust = 1;
	Vec3 waterVel, current, waterAcc, windRel;

	DeckWater deckWater;
	Stabilisers stabilisers;
	Systems systems;
	Shallow shallow;
	std::vector<Neighbour> neighbours;
	// Ropes made fast on board, the fenders of a pier she may lie against,
	// and how she has been landing on them.
	std::vector<Line*> lines;
	const std::vector<FenderLine>* fenders = nullptr;
	Berthing fender;

	Vessel(const BoatDef& InDef, Sea& InSea);

	void Place(double x, double z, double headingDeg);
	/** Right the boat where it is. */
	void Reset();
	/** Advance by dt seconds; any length, taken as ticks of kTick or less. */
	void Tick(double dt, const Waypoint* waypoint = nullptr);
	double Heading() const;
	/** Pitch (+ bow up) and roll (+ starboard down), degrees. */
	void Attitude(double& pitch, double& roll) const;
	Capsule GetCapsule() const;
	Neighbour AsNeighbour() const;

private:
	Vec3 orb;
	bool orbOk = false;
	/** Where each flow point was at the last step (world), for the waves' own acceleration. */
	std::vector<Vec3> flowWas;

	void Step(double dt);
	void SampleWater(double dt);
	void SampleFlow(double dt);
	double WettedFraction() const;
	void Substep(double h);
};
} // namespace ss
