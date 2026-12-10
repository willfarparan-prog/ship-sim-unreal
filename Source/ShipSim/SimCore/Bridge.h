// The bridge console (the browser's ui/bridge.js): radar, chart, dials and
// the words beside them. Each Draw fills one Picture the size of the
// browser's canvas for it; who shows them lays them out and takes the clicks.
#pragma once

#include "Colregs.h"
#include "Draw2D.h"
#include "Vessel.h"
#include "World.h"

#include <string>
#include <vector>

namespace ss
{
constexpr int kScopeRanges = 7;
extern const double kScopeRange[kScopeRanges];  // nm
extern const double kScopeRing[kScopeRanges];   // ring spacing, nm
constexpr double kScopeSize = 176;              // the radar's drawing units

/** Another boat or ship, as the scopes see her. */
struct ScopeShip { double x = 0, z = 0, vx = 0, vz = 0, heading = 0, L = 10, B = 3; bool traffic = false; };
/** A squall: how hard it rains in it (mm/h now), and how wide. */
struct ScopeRain { double x = 0, z = 0, r = 0, rate = 0; };

/** A mission's mark on the chart: a berth, or (r > 0) a ring round an anchorage. */
struct ScopeMark { double x = 0, z = 0, heading = 0, length = 0, r = 0; };

struct ScopeView
{
	double x = 0, z = 0, heading = 0, vx = 0, vz = 0;  // you
	const World* world = nullptr;
	std::vector<ScopeShip> ships;
	std::vector<ScopeRain> rain;
	double sigHeight = 0;  // of the sea, m: clutter near the boat
	Anchor anchor;
	std::vector<ScopeMark> marks;
};

/** A repeatable 0..1, as the browser tests use (mulberry32). */
struct ScopeRandom
{
	uint32_t state = 1;
	double Next();
};

/** Radar, head up. */
void DrawRadar(Picture& p, const ScopeView& view, int range, double sweep, ScopeRandom& random);
/** The electronic chart, north up. */
void DrawChartView(Picture& p, const ScopeView& view, int range, const Waypoint* waypoint = nullptr);

void DrawTelegraph(Picture& p, int order, double engine);
/** `twoWay` reads ahead and astern either side of zero (ships). */
void DrawRpm(Picture& p, double size, double rpm, double max, const std::string& label, bool twoWay);
/** `control` is the boat's: rudder, outboards or azimuth. Angles in radians. */
void DrawSteering(Picture& p, const std::string& control, double steer, double steerCmd, double engine, double maxSteerDeg);
void DrawCompass(Picture& p, double heading, bool showCog, double cog, bool showCourse, double course);
void DrawRot(Picture& p, double rot, double length);
/** `trace` is the water under the keel, newest last (up to 120). */
void DrawDepth(Picture& p, const std::vector<double>& trace, double underKeel, double length);
/** `relX`, `relZ`: the air's motion past the boat, in its own frame. */
void DrawWind(Picture& p, double relX, double relZ, double trueSpeed, double trueFrom);

/** A stretch of words in one style, and a line of them. */
enum class Ink { Plain, Key, Dim, Bad };
struct Span { std::string text; Ink ink = Ink::Plain; };
using Row = std::vector<Span>;

std::vector<Row> EngineRows(const Vessel& v);
std::vector<Row> NavRows(const Vessel& v, const Waypoint* waypoint);

/**
 * The target that matters most on the scope: the soonest closest approach
 * inside half a mile, else the nearest within `rangeNm`. -1 if there is none.
 */
int ScopeTarget(const Mover& own, const std::vector<Mover>& others, double rangeNm);
/** Her bearing, range and CPA, and what the Rules ask. `first` is the meeting as first judged. */
std::vector<Row> TargetRows(const std::string& name, const Encounter& now, const Encounter& first, double visibility);

/** What the console remembers: which scope, its range, the depth trace. */
class Bridge
{
public:
	bool show[3] = {false, true, false};  // chase, helm, top
	bool chart = false;
	int range = 3;
	double sweep = 0;  // radians
	std::vector<double> depthTrace;

	void Update(double dt, double underKeel);
	void NewBoat();
	void StepRange(int d);

private:
	double traceT = 0;
};
} // namespace ss
