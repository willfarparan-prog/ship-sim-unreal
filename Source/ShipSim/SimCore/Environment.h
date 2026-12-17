// The weather's steady pushes on a hull (the game's forces; the browser's,
// Vessel::classicHydro, keep their own):
//
// - Wind, by Blendermann's method (1994): the side and fore-and-aft forces
//   from the apparent wind's angle, with the cross-force bump between them
//   (a wind 30-60 degrees off the bow pushes sideways nearly as hard as one
//   on the beam), and the centre of effort moving forward as the wind comes
//   ahead and aft as it comes astern. That is what makes a ship stopped in a
//   wind fall off and lie the way she does.
// - The waves' mean drift: a hull that turns waves back is pushed down-wave by
//   them (the reflected waves carry momentum away). Short waves against a deep
//   hull reflect; long ones pass under (Ursell's barrier). Beam-on it pushes
//   her sideways, end-on it is added resistance, which way on makes greater
//   (Faltinsen's speed factor), and quartering it turns her toward beam-on.
// - Added resistance from her own motions (after Gerritsma and Beukelman):
//   the energy her heaving and pitching radiates comes out of the waves she
//   meets, as a pull aft in a head sea. Taken from the very damping the columns
//   give on the hull's own vertical speed, so a ship that pitches hard slows
//   and one that rides easily doesn't.
#pragma once

#include "Sea.h"
#include "SimMath.h"

#include <vector>

namespace ss
{
class Vessel;

/** Blendermann's coefficients for one hull: transverse and longitudinal drag, the cross-force parameter. */
struct WindCoefficients
{
	double cdt = 0.9;    // side force on the lateral area, beam-on
	double cdl = 0.7;    // fore-and-aft force on the frontal area, end-on
	double delta = 0.6;  // how much a wind at an angle adds (0: none)
};

/**
 * The wind's force at G and moment about G in body axes (x starboard, y up,
 * z aft), from the air's velocity relative to the boat in body axes.
 */
void WindLoad(const Vessel& v, const WindCoefficients& c, const Vec3& windRel, Vec3& FB, Vec3& TB);

/** Ursell's reflection coefficient of a deep barrier: how much of a wave of
 *  wavenumber k a hull of draft T turns back (0 long waves, 1 short). */
double Reflection(double kT);

class WaveDrift
{
public:
	/** The mean drift force (body, N) and yaw moment (N m) from the last Update. */
	Vec3 force;
	double yaw = 0;
	/**
	 * Gerritsma-Beukelman: the pull aft (N) is this times the power her
	 * heave and pitch damping dissipates (W): k cos(beta) / omega_e, by
	 * the energy of each train.
	 */
	double motionK = 0;
	/** The significant height of all the trains together (m), for the readouts. */
	double hs = 0;

	/** Once a step: the trains at her position, and the steady push they give her. */
	void Update(const Vessel& v, Sea& sea);
	void Reset() { force = Vec3(); yaw = motionK = hs = 0; }

private:
	std::vector<WaveTrain> trains;
};
} // namespace ss
