#include "Colregs.h"

#include "SimMath.h"

#include <algorithm>
#include <cmath>

namespace ss
{
double BearingOf(double dx, double dz) { return std::fmod(std::atan2(dx, -dz) / (kPi / 180) + 360, 360.0); }

double AngleTo(double a, double b) { return std::fmod(std::fmod(a - b, 360.0) + 540, 360.0) - 180; }

Encounter EncounterOf(const Mover& own, const Mover& tgt)
{
	Encounter out;
	const double rx = tgt.x - own.x, rz = tgt.z - own.z;
	const double vx = tgt.vx - own.vx, vz = tgt.vz - own.vz;
	const double vv = vx * vx + vz * vz;
	const double t = vv > 1e-6 ? -(rx * vx + rz * vz) / vv : 0;
	const double tc = std::max(t, 0.0);
	out.range = std::hypot(rx, rz);
	out.bearing = BearingOf(rx, rz);
	out.cpa = std::hypot(rx + vx * tc, rz + vz * tc);
	out.tcpa = t;
	out.rel = std::fmod(out.bearing - own.hdg + 360, 360.0);
	out.aspect = std::fmod(out.bearing + 180 - tgt.hdg + 720, 360.0);

	const double ownSpeed = std::hypot(own.vx, own.vz);
	const double tgtSpeed = std::hypot(tgt.vx, tgt.vz);

	// Rule 18: a difference in status decides it, whatever the geometry.
	// (A target lying stopped counts as unable to keep out of the way.)
	const NavStatus tgtLevel = tgt.status == NavStatus::Power && tgtSpeed < 0.3 ? NavStatus::NotUnderCommand : tgt.status;
	const NavStatus ownLevel = own.status == NavStatus::Power && ownSpeed < 0.3 ? NavStatus::NotUnderCommand : own.status;
	if (tgtLevel != ownLevel)
	{
		out.kind = EncounterKind::Status;
		out.role = tgtLevel > ownLevel ? EncounterRole::GiveWay : EncounterRole::StandOn;
		return out;
	}
	// Rule 13: coming up from abaft her beam, and faster than she is.
	const auto abaft = [](double a) { return a > 112.5 && a < 247.5; };
	if (abaft(out.aspect) && ownSpeed > tgtSpeed + 0.2)
	{
		out.kind = EncounterKind::Overtaking;
		out.role = EncounterRole::GiveWay;
		return out;
	}
	if (abaft(out.rel) && tgtSpeed > ownSpeed + 0.2)
	{
		out.kind = EncounterKind::Overtaken;
		out.role = EncounterRole::StandOn;
		return out;
	}
	// Rule 14: head-on, each ahead of the other on reciprocal courses.
	const auto ahead = [](double a) { return a < 8 || a > 352; };
	if (ahead(out.rel) && ahead(out.aspect) && std::fabs(AngleTo(own.hdg, tgt.hdg + 180)) < 15)
	{
		out.kind = EncounterKind::HeadOn;
		out.role = EncounterRole::Both;
		return out;
	}
	// Rule 15: crossing. She is on our starboard side: we give way.
	out.kind = EncounterKind::Crossing;
	out.role = out.rel < 180 ? EncounterRole::GiveWay : EncounterRole::StandOn;
	return out;
}

bool HoldEncounter(HeldEncounter& held, bool had, const Mover& own, const Mover& tgt, const Encounter& now)
{
	constexpr double mile = 1852;
	if (now.tcpa <= 0 || now.tcpa > 1500 || now.cpa > 0.75 * mile) return false;
	const int state = (std::hypot(own.vx, own.vz) < 0.3 ? 1 : 0) + (std::hypot(tgt.vx, tgt.vz) < 0.3 ? 2 : 0);
	if (had && held.state == state) return true;
	// Risk begins closer than it ends, so it does not flicker at the edge.
	if (now.cpa >= 0.5 * mile || now.tcpa >= 1200) return false;
	held = {now, state};
	return true;
}

std::string DescribeEncounter(const Encounter& e)
{
	const std::string side = e.rel < 180 ? "starboard" : "port";
	switch (e.kind)
	{
	case EncounterKind::HeadOn: return "head-on - both alter to starboard (Rule 14)";
	case EncounterKind::Overtaking: return "you are overtaking - keep clear (Rule 13)";
	case EncounterKind::Overtaken: return "being overtaken - stand on (Rules 13, 17)";
	case EncounterKind::Crossing:
		return e.role == EncounterRole::GiveWay ? "crossing from " + side + " - give way (Rule 15)" : "crossing from " + side + " - stand on (Rule 17)";
	case EncounterKind::Status:
		return e.role == EncounterRole::GiveWay ? "she cannot manoeuvre - keep clear (Rule 18)" : "she must keep clear of you (Rule 18)";
	default: return "";
	}
}

std::string DescribeRestricted(const Encounter& e)
{
	if (e.kind == EncounterKind::Overtaking) return "not in sight - you are overtaking: keep well clear (Rule 19)";
	const bool forward = e.rel < 80 || e.rel > 280;
	return forward ? "not in sight - no stand-on ship: act early, not to port for her (Rule 19)"
		: "not in sight - no stand-on ship: act early, not toward her (Rule 19)";
}
} // namespace ss
