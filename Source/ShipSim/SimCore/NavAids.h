// ---------------------------------------------------------------------------
// Aids to navigation beyond the tutorial's buoys: the channel buoys, the piled
// daybeacons and light beacons of the bay and the waterway, and the
// lighthouses (Content/Data/navaids.json, Tools/navaids/build.py: the marks
// OpenStreetMap has, from (c) OpenStreetMap contributors, ODbL, and mock ones
// laid along the real channels where it has none). US waters are IALA-B: red
// to starboard coming in from sea, green to port.
//
// The flash of each light by its character: Fl (one flash a period), Fl(2),
// Fl(3) (groups), Q and VQ (quick, very quick), Iso (half on), Oc (on, dark a
// quarter), Mo(A) (short-long) and F (fixed).
// ---------------------------------------------------------------------------
#pragma once

#include "SimMath.h"

#include <string>
#include <vector>

namespace ss
{
struct Json;
struct Glow;
class World;

struct NavAid
{
	enum class Kind { Buoy, Beacon, Lighthouse };
	enum class Colour { Red, Green, Yellow, Safe, White };
	enum class Flash { Fixed, Flash, Group, Quick, VeryQuick, Iso, Occult, MorseA };
	double x = 0, z = 0;
	Kind kind = Kind::Buoy;
	Colour colour = Colour::Red;
	bool lit = false;
	Flash flash = Flash::Flash;
	int group = 1;              // flashes in a group (Fl(2): 2)
	double period = 4;          // s
	Colour light = Colour::White;  // the lamp's colour
	double range = 0;           // nautical miles (0: by kind)
	std::string num, name;
	bool mock = false;
};

/** A channel's centre line, for the chart. */
struct NavRoute
{
	std::string name;
	double half = 30;
	std::vector<double> pts;  // x0, z0, x1, z1, ...
};

/** Reads navaids.json into the marks and routes, leaving out any mark on land. Returns how many were left out. */
int LoadNavAids(const Json& doc, const World& world, std::vector<NavAid>& marks, std::vector<NavRoute>& routes);

/** Is mark number `index` showing its light at `time` s (each keeps its own beat)? */
bool NavFlashing(const NavAid& mark, int index, double time);
/** The glow of a lit mark whose lamp is at `lamp`, as seen from `eye`. */
void NavGlow(const NavAid& mark, const Vec3& lamp, const Vec3& eye, double night, double vis, std::vector<Glow>& out);
/** The nominal range of its light, m. */
double NavRange(const NavAid& mark);
} // namespace ss
