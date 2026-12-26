#include "Telemetry.h"

#include "Vessel.h"

#include <cstdio>

namespace ss
{
namespace
{
	// The boat's state: name, then how to read it.
	const char* const kState[] = {
		"t",          // s
		"x", "z",     // m east, south of Government Cut
		"heave",      // m, + up from where she was put on the water
		"heading", "pitch", "roll",  // deg; pitch + bow up, roll + starboard down
		"speed_kn",   // through the water, ahead
		"sog_kn", "cog",
		"sway",       // m/s through the water, + to starboard
		"vel_y",      // m/s, + up
		"roll_rate", "pitch_rate", "yaw_rate",  // deg/s, the same senses as roll, pitch and heading
		"throttle", "engine", "helm", "rudder_deg",
		"rpm",        // mean of the engines
		"wet",        // share of the hull's columns in the water
		"prop_depth", // m, the screw or drive under the surface (- out of it)
		"slam_kn",    // kN
		"deck_water_t",
		"wind_rel_kn",
	};
}

std::string TelemetryHeader()
{
	std::string s;
	for (const char* c : kState)
	{
		if (!s.empty()) s += ',';
		s += c;
	}
	// Each source's force (kN, body axes: x starboard, y up, z aft) and moment about G (kN m).
	for (int i = 0; i < ForceParts::Count; i++)
		for (const char* axis : {"fx", "fy", "fz", "mx", "my", "mz"})
		{
			s += ',';
			s += ForceParts::Name(i);
			s += '_';
			s += axis;
		}
	return s + '\n';
}

std::string TelemetryRow(const Vessel& v, double t)
{
	double pitch = 0, roll = 0;
	v.Attitude(pitch, roll);
	const Vec3 rel = (v.vel - v.waterVel).Rotated(v.q.Inverse());
	double rpm = 0;
	for (const Engine& e : v.systems.engines) rpm += e.rpm;
	if (!v.systems.engines.empty()) rpm /= static_cast<double>(v.systems.engines.size());
	const double values[] = {
		t, v.pos.x, v.pos.z, v.pos.y - v.cg.y + v.def->T,
		v.Heading(), pitch, roll,
		v.speed / kKnot, v.sog / kKnot, v.cog,
		rel.x, v.vel.y,
		-Rad2Deg(v.omega.z), Rad2Deg(v.omega.x), -Rad2Deg(v.omega.y),
		v.throttleCmd, v.engine, v.steerCmd, Rad2Deg(v.steer),
		rpm, v.wetFrac, v.propWater, v.slam / 1000, v.deckWater.Tonnes(),
		std::hypot(v.windRel.x, v.windRel.z) / kKnot,
	};
	static_assert(sizeof(values) / sizeof(values[0]) == sizeof(kState) / sizeof(kState[0]), "a value for each column");
	std::string s;
	char buf[48];
	for (const double x : values)
	{
		std::snprintf(buf, sizeof buf, s.empty() ? "%.4f" : ",%.4f", x);
		s += buf;
	}
	for (int i = 0; i < ForceParts::Count; i++)
	{
		const Vec3& f = v.forces.force[i];
		const Vec3& m = v.forces.moment[i];
		std::snprintf(buf, sizeof buf, ",%.3f,%.3f,%.3f", f.x / 1000, f.y / 1000, f.z / 1000);
		s += buf;
		std::snprintf(buf, sizeof buf, ",%.3f,%.3f,%.3f", m.x / 1000, m.y / 1000, m.z / 1000);
		s += buf;
	}
	return s + '\n';
}
} // namespace ss
