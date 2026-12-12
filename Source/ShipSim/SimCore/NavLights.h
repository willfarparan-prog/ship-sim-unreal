// ---------------------------------------------------------------------------
// Lights seen at night: which lamps a boat, a traffic ship or a buoy shows to
// an eye, how bright, and when a buoy flashes. The rules of the browser's
// world/nav-glow.js, world/traffic-view.js and buoys.js without the drawing
// (Tools/parity/lights.sh compares them). Lamp positions come from
// Content/Data/lights.json (Tools/export/lights.mjs).
//
// Rule 21 arcs, by the eye's bearing from her bow: masthead light 112.5
// degrees either side of ahead, green sidelight to starboard and red to port
// from right ahead to 22.5 degrees abaft the beam, sternlight over the other
// 135 degrees. At anchor: her white lights all round and no sidelights.
// ---------------------------------------------------------------------------
#pragma once

#include "SimMath.h"
#include "Traffic.h"

#include <map>
#include <string>
#include <vector>

namespace ss
{
struct Json;

enum class LampColour { White, Green, Red, Yellow };
enum class LampArc { Masthead, Starboard, Port, Stern, AllRound };

struct Lamp
{
	Vec3 pos;  // in the boat's body frame (x starboard, y up, z aft)
	LampColour colour = LampColour::White;
	LampArc arc = LampArc::Masthead;
};

/** One glow to draw: where, its colour already times its brightness, and how big. */
struct Glow
{
	Vec3 pos;  // world
	double r = 0, g = 0, b = 0;
	float px = 11;  // across, in pixels of a screen 1000 high
};

/** Where one kind of traffic ship carries her lights (x starboard, z aft). */
struct TrafficLightPlan
{
	struct Mast { double y, z; };
	struct Round { double y, z; LampColour colour; };  // all-round (a trawler's green over white)
	std::vector<Mast> mast;
	double sideX = 0, sideY = 0, sideZ = 0;
	double sternY = 0, sternZ = 0;
	std::vector<Round> round;
};

struct NavLightData
{
	std::map<std::string, std::vector<Lamp>> boats;  // by boat id
	TrafficLightPlan traffic[kTrafficTypeCount];     // as kTrafficTypes
	bool Load(const std::string& json);
	/** One boat's lamps, as lights.json lists them. */
	void AddBoat(const std::string& id, const Json& lamps);
};

/** 0..1: a light of nominal range `range` seen from d metres through air of visibility `vis`. */
double LightFade(double d, double range, double vis);

/** One of your boats, as seen from `eye`. `length` sets how far her lights carry. */
void FleetGlows(const std::vector<Lamp>& lamps, const Vec3& pos, const Quat& q, double length, bool anchored,
	const Vec3& eye, double night, double vis, std::vector<Glow>& out);

/** A traffic ship at (x, y, z), heading in degrees, as seen from `eye`. */
void TrafficGlows(const TrafficLightPlan& plan, double x, double y, double z, double heading,
	const Vec3& eye, double night, double vis, std::vector<Glow>& out);

/** The buoys' photocell: how strongly they light in this darkness or thick weather (0: off). */
double BuoyNight(double night, double vis);
/** Is buoy number `index` (red, green, safe or yellow) showing at `time` seconds? */
bool BuoyFlashing(const std::string& type, int index, double time);
/** The glow of a flashing buoy whose lamp is at `lamp`. */
void BuoyGlow(const std::string& type, const Vec3& lamp, const Vec3& eye, double night, double vis, std::vector<Glow>& out);
/** Adds a glow of a lamp of this colour, k times its full brightness (3 at most), px across. */
void AddLampGlow(std::vector<Glow>& out, const Vec3& pos, LampColour colour, double k, float px);
/** Height of a buoy's lamp above its waterline origin, m. */
inline double BuoyLampHeight(const std::string& type) { return type == "safe" ? 3.55 : 3.8; }
} // namespace ss
