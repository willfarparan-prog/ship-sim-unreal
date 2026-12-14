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

/**
 * What each source of force did over the last step, for the force overlay and
 * telemetry. Forces at G and moments about G, both in body axes (x starboard,
 * y up, z aft), each the mean over the step's substeps. The parts add up to
 * the net force and moment.
 */
struct ForceParts
{
	enum Part
	{
		Weight,
		Buoyancy,     // the columns' push, heave damping and planing lift
		Slam,         // part of Buoyancy, kept apart as well (not in the sum)
		DeckWater,    // water shipped on deck
		Waves,        // Froude-Krylov and the added mass the waves carry
		Resistance,   // drag along the hull, and the bow's slam against her way
		Hull,         // the side force on the hull (sway)
		Damping,      // roll, pitch and yaw damping, and a planing hull's trim moment
		Stabilisers,  // bilge keels and fins
		Wind,
		Thrust,       // the screws or drives, prop walk
		Rudder,       // lift and drag, and a single screw's prop walk
		Other,        // bow thruster, anchor, lines, fenders, the bottom
		Count
	};
	Vec3 force[Count], moment[Count];
	static const char* Name(int part);
};

class Vessel
{
public:
	struct Pillar { Vec3 r; double area, len, damp, water, vy; bool house; double draft, push, pushVy, fy = 0; };
	/** The slamming force on the hull in the last substep (N). */
	double slam = 0;
	/** The forces by source over the last step (see ForceParts); each column's
	 *  upward push is in its Pillar::fy, the centre of the displaced water in buoyCentre. */
	ForceParts forces;
	/** Where the displaced water's centre was in the last substep (body axes, from G). */
	Vec3 buoyCentre;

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
	/** The force parts summed over this step's substeps so far. */
	ForceParts partSum;

	void Step(double dt);
	void SampleWater(double dt);
	void SampleFlow(double dt);
	double WettedFraction() const;
	void Substep(double h);
};
} // namespace ss
