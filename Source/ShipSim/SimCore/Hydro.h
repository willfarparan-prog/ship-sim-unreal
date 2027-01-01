// The hull and screw forces: resistance that changes with speed, a propeller
// that loses bite as the water comes at it, a rudder that feels the stern's own
// motion, added mass on all six axes, and roll and yaw damping. Body axes as in
// Vessel: x to starboard, y up, z aft (so forward is -z).
//
// Vessel::classicHydro switches back to the browser sim's simpler forces, which
// the recorded runs in Tools/parity were made with.
#pragma once

#include "BoatDef.h"
#include "SimMath.h"

namespace ss
{
class Hydro
{
public:
	/** Added mass: x sway, y heave, z surge (kg). */
	Vec3 addedMass;
	/** Added inertia: x pitch, y yaw, z roll (kg m^2). */
	Vec3 addedInertia;
	/** What heave damping is scaled by, so its damping ratio stays as designed. */
	double heaveScale = 1;

	/** At her full-load (design) condition: calibrates the resistance so she makes her rated top speed. */
	void Init(const BoatDef& d, double mass, const Vec3& cg, const Vec3& inertia, double bollardPull, double topSpeed);
	/**
	 * Fits what depends on how she is loaded, keeping Init's calibration:
	 * added mass, the waterplane, the roll damping her GM sets, and the
	 * resistance (wetted area, and wave-making by displacement^(2/3)).
	 * draft: her mean draught; fullMass: her full-load displacement (kg).
	 */
	void Fit(const BoatDef& d, double mass, double draft, const Vec3& cg, const Vec3& inertia, double fullMass);

	/**
	 * Bow-up moment (N m) on a planing hull at speed u: she squats and lifts her nose over the hump, then runs flatter.
	 * pitch: her bow-up angle now (rad); the moment fades once she is thrown well past the trim it makes.
	 */
	double TrimMoment(double u, double pitch) const;

	/** Water's drag along the hull at speed u through it (N, opposing u): skin friction and wave-making. */
	double Resistance(double u) const;
	/** The screws' thrust (N, + ahead) at lever `lever` (-1..1) with the water passing at u. */
	double Thrust(double lever, double u) const;
	/** Shaft speed as a fraction of full for a lever setting. */
	static double Revs(double lever);

	struct RudderForce { double side = 0, drag = 0; };
	/**
	 * The rudder at `angle` (rad, + to starboard). u: speed ahead; sideways:
	 * how fast the rudder itself moves to starboard through the water.
	 */
	static RudderForce Rudder(double area, double angle, double u, double sideways, double thrust);

	/** Roll damping moment (N m) at roll rate p (rad/s, body z) and speed u. */
	double RollDamping(double p, double u) const;
	/** Extra yaw damping (N m) at yaw rate r that works with no way on. */
	double YawDamping(double r) const;

private:
	double length = 1, wetted = 1, frictionScale = 1, waveK = 0, waveScale = 1, vTop = 1, pull = 0;
	double rollInertia = 1, yawInertia = 1, rollRate = 0.15, pitchStiffness = 0;
	bool planing = false;

	double Friction(double u) const;
	double WaveShape(double u) const;
};
} // namespace ss
