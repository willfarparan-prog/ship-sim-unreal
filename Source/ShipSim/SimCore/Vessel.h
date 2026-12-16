// The rigid-body boat on the sea (the browser's sim/vessel-sim.js): pillar
// buoyancy, hull forces, wind, propulsion and steering. Fixed ticks of
// kTick, each integrated in kSubsteps.
#pragma once

#include "BoatDef.h"
#include "DeckWater.h"
#include "Environment.h"
#include "Fenders.h"
#include "Flooding.h"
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
		Flood,        // water in her compartments (Flooding)
		Count
	};
	Vec3 force[Count], moment[Count];
	static const char* Name(int part);
};

class Vessel
{
public:
	/**
	 * A column of the hull: a box standing on its foot r (body axes, from G),
	 * dx wide and dz long, reaching len up her own vertical: to the deck, or to
	 * the top of the bulwark round an open deck. lenClassic is the browser's
	 * forces' reach (30 m over an open deck), which they measure straight down
	 * from the foot.
	 */
	struct Pillar { Vec3 r; double area, len, lenClassic, dx, dz, damp, water, vy; bool house; double draft, push, pushVy, fy = 0; };
	/**
	 * How much of a column is under water, and where: the box cut by the level
	 * water at height water, with her turned by q and G at height y. vol in m^3;
	 * centre from G, world axes. A deckhouse's column counts only as much as
	 * the house still keeps the sea out (HouseTight). False if dry.
	 */
	static bool Submerged(const Pillar& pl, const Quat& q, double y, double water, double& vol, Vec3& centre);
	/**
	 * The hull's flare on one side at one station: the section between the
	 * columns' side and the hull's: triangles (three corners each, body axes
	 * from G) across the hull at the station's forward end, each the face of a
	 * prism dz long. pillar is the column beside it, whose water it shares.
	 */
	struct Flare { std::vector<Vec3> tris; double dz = 0; int pillar = 0; };
	/** The part of a flare under the level water at height water: as Submerged. */
	static bool Submerged(const Flare& f, const Quat& q, double y, double water, double& vol, Vec3& centre);
	std::vector<Flare> flares;
	/** How much of her deckhouses still keeps the sea out, turned by q: 1 until she lies far over, 0 once they have flooded. */
	static double HouseTight(const Quat& q);
	/** The slamming force on the hull in the last substep (N). */
	double slam = 0;
	/** The forces by source over the last step (see ForceParts); each column's
	 *  upward push is in its Pillar::fy, the centre of the displaced water in buoyCentre. */
	ForceParts forces;
	/** Where the displaced water's centre was in the last substep (body axes, from G). */
	Vec3 buoyCentre;

	const BoatDef* def;
	Sea* sea;

	// From the hull, as she is loaded.
	double mass = 0;
	/** How full of cargo she is (0 in ballast, 1 her design load), her mean
	 *  draught there (m), her block coefficient and her full-load displacement (kg). */
	double load = 1, draft = 0, fullness = 0.6, fullMass = 0;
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
	/** Blendermann's wind coefficients for her (the game's forces). */
	WindCoefficients windCoef;
	/** The waves' steady drift and added resistance (the game's forces). */
	WaveDrift drift;
	/** Her compartments, any holes, and the water in them (the game's forces). */
	Flooding flooding;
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
	/**
	 * Load her (0 in ballast .. 1 full, her design condition): her weight, G,
	 * draught, windage and inertia change, and she is put back afloat where
	 * she is at her new draught (as Place: lines let go). The browser's forces
	 * (classicHydro) know only her design load.
	 */
	void SetLoad(double load);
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
	/** Each flow point's water velocity a step ago and its acceleration (world):
	 *  each stretch of hull takes the waves' push from its own (new forces). */
	std::vector<Vec3> flowVel, flowAcc;
	/** The flow point nearest each column along the hull. */
	std::vector<int> pillarFlow;
	/** The force parts summed over this step's substeps so far. */
	ForceParts partSum;
	/** Her mass and G at full load, which the others are worked from. */
	Vec3 fullCg;

	/** The hull's columns, flare, mass and everything worked from them, at a load. */
	void Build(double load);
	void Step(double dt);
	void SampleWater(double dt);
	void SampleFlow(double dt);
	double WettedFraction() const;
	void Substep(double h);
};
} // namespace ss
