// The Rules of the Road (the browser's sim/colregs.js): closest point of
// approach, what kind of meeting it is and who gives way. x east, z south,
// headings in degrees true, velocities in m/s.
#pragma once

#include <string>

namespace ss
{
/** Status under Rule 18: higher stands on against lower. */
enum class NavStatus : int { Power = 0, Sailing = 1, Fishing = 2, Restricted = 3, NotUnderCommand = 4, Anchored = 5 };
enum class EncounterKind { None, HeadOn, Crossing, Overtaking, Overtaken, Status, Channel, Fog };
enum class EncounterRole { None, GiveWay, StandOn, Both };

/** A ship as the Rules see her. */
struct Mover
{
	double x = 0, z = 0, vx = 0, vz = 0, hdg = 0;
	NavStatus status = NavStatus::Power;
};

struct Encounter
{
	double range = 0, bearing = 0;  // m, degrees true
	double cpa = 0, tcpa = 0;       // m, s (tcpa < 0: opening)
	double rel = 0;                 // her bearing off our bow, 0..360
	double aspect = 0;              // our bearing off her bow
	EncounterKind kind = EncounterKind::None;
	EncounterRole role = EncounterRole::None;
};

/** Bearing (degrees true) of the vector (dx, dz). */
double BearingOf(double dx, double dz);
/** a - b, wrapped to -180..180. */
double AngleTo(double a, double b);
Encounter EncounterOf(const Mover& own, const Mover& tgt);
/** What is kept of a meeting: who gives way, as first judged. */
struct HeldEncounter
{
	Encounter e;
	int state = 0;  // who was stopped: 1 you, 2 her
};
/**
 * Who gives way is settled when risk of collision first arises, and holds as
 * the bearing changes. had: whether `held` has an earlier judgement. now:
 * EncounterOf(own, tgt). Returns whether there is one to keep, in `held`.
 * Judged afresh once she is past or the risk has gone, and when either of you
 * stops or gets under way (Rule 18).
 */
bool HoldEncounter(HeldEncounter& held, bool had, const Mover& own, const Mover& tgt, const Encounter& now);
/** "crossing from starboard - give way (Rule 15)". */
std::string DescribeEncounter(const Encounter& e);
/** Rule 19: not in sight in restricted visibility. */
std::string DescribeRestricted(const Encounter& e);
} // namespace ss
