// AI traffic (the browser's sim/traffic.js): ships and boats that sail the
// lanes round the player and keep the Rules of the Road. Cheap by design.
// Each is a point that moves along its heading with a lag on its rudder and
// engine; once a second, each on its own beat, it looks round and picks a
// course and speed. No waves, no forces. Ships exist only in a bubble round
// the player.
#pragma once

#include "Colregs.h"
#include "World.h"

#include <functional>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace ss
{
class Vessel;

/** acc: m/s^2. turnR: turning circle radius in lengths. */
struct TrafficType
{
	const char* id;
	const char* label;
	double L, B, draft, ktsMin, ktsMax, acc, turnR;
	NavStatus status;
};
constexpr int kTrafficTypeCount = 9;
extern const TrafficType kTrafficTypes[kTrafficTypeCount];
int TrafficTypeIndex(const std::string& id);

constexpr int kDensityCount = 4;
extern const int kDensityShips[kDensityCount];      // off, light, normal, busy
extern const char* const kDensityNames[kDensityCount];

struct Pt { double x = 0, z = 0; };

struct Route
{
	std::string name;
	std::vector<Pt> pts;
	std::vector<std::pair<int, double>> types;  // type index, weight
	int oneWay = 0;                             // 1 forwards only, -1 backwards only
	double keepRight = 0;                       // m to starboard of the line
	int channel = 0;                            // legs from the first point that are narrow
	double weight = 1;
	std::vector<double> cum;                    // distance along to each point
};

/** The lanes, from Content/Data/traffic.json. */
std::vector<Route> LoadRoutes(const Json& j);
/** Within `half` m of the line of a narrow channel? */
bool InChannel(const std::vector<Route>& routes, double x, double z, double half);
/** Safe passing distance between two hulls (Rule 8). */
double SafeDistance(double La, double Lb);

/** Something to keep the Rules toward: another ship, or one of your boats. */
struct TrafficTarget
{
	int id = 0;  // yours are negative
	Mover m;
	double L = 0, B = 0;
	std::string name;
};

enum class Narrow { Open, Channel, Tight };

struct TrafficSituation { EncounterKind kind; EncounterRole role; };

struct TrafficAvoid
{
	bool on = false;
	double hdg = 0, speed = 0, until = 0, t0 = 0;
	EncounterKind why = EncounterKind::None;
	bool lastResort = false;
	int id = 0;
};

struct TrafficShip
{
	int id = 0;
	int type = 0;
	const TrafficType* T = nullptr;
	std::string name;
	double x = 0, z = 0, vx = 0, vz = 0;
	double heading = 0, speed = 0, rot = 0;
	double cruise = 0, cmdHdg = 0, cmdSpeed = 0;
	NavStatus status = NavStatus::Power;
	std::vector<Pt> path;  // empty: hold the heading
	int leg = 1, channelLegs = 0, channelFrom = 0;
	TrafficAvoid avoid;
	std::map<int, TrafficSituation> roles;              // set once, until past and clear
	std::map<std::pair<int, std::string>, double> signals;
	double think = 0, contact = 0;
	bool ignoreRules = false, done = false;
	Narrow narrow = Narrow::Open;
	double vis = 1e30;
	bool fogStarted = false;
	double fogT = 0;
	std::string route;
	// For drawing: heave, pitch and roll on the waves.
	double y = 0, pitch = 0, roll = 0;
};

struct TrafficEvent
{
	enum class Kind { Signal, Contact, Fog };
	Kind kind = Kind::Signal;
	int shipId = 0;
	std::string ship, label, text;
	double x = 0, z = 0, L = 0;
	std::vector<double> blasts;  // seconds each
	int targetId = 0;
	std::string targetName;
};

/** The world, as the traffic asks about it. Only isClear is required. */
struct TrafficEnv
{
	std::function<bool(double x, double z, double r)> isClear;  // open water r from shore
	std::function<double(double x, double z)> depth;
	std::function<double(double x, double z)> visibility;
};

struct TrafficAdd
{
	int type = 0;
	double x = 0, z = 0, hdg = 0;
	double kts = -1, speed = -1;  // < 0: chosen for her
	std::vector<Pt> path;
	std::string name;
	bool ignoreRules = false;
};

class Traffic
{
public:
	TrafficEnv env;
	std::function<double()> random;  // 0..1
	std::vector<std::unique_ptr<TrafficShip>> ships;
	std::vector<TrafficEvent> events;  // the owner reads and clears these
	int count = 12;
	double time = 0;

	void SetRoutes(std::vector<Route> InRoutes);
	const std::vector<Route>& Routes() const { return routes; }
	void SetCount(int n);
	void Clear();
	TrafficShip& Add(const TrafficAdd& o);
	/** One frame. focus: the player (null: none). others: your boats. */
	void Update(double dt, const Pt* focus, const std::vector<TrafficTarget>& others);
	/** Something hit her: engines stopped for a while. */
	void Struck(TrafficShip& s, int byId, const std::string& byName);
	/** Her hull as a capsule, bow to stern. */
	static Segment Hull(const TrafficShip& s);

	struct LanePath
	{
		std::vector<Pt> path;
		int leg = 1;
		Pt start;
		double hdg = 0;
		int channelLegs = 0, channelFrom = 0;
	};
	LanePath PathAlong(const Route& route, double at, int dir) const;

private:
	struct Nav { double hdg, legHdg, speed; };
	struct Item
	{
		size_t t;  // into targets
		Encounter e;
		double dSafe;
		TrafficSituation sit;
	};

	std::vector<Route> routes;
	std::vector<TrafficTarget> targets;
	double spawnT = 0;
	bool seeded = false;
	int seedTries = 0;
	int nextId = 0;

	TrafficShip* Spawn(double fx, double fz, double rMin, double rMax);
	TrafficShip* Launch(double fx, double fz, double rMin, double rMax);
	int Pick(const std::vector<std::pair<int, double>>& weights);
	bool RoomAt(double x, double z, double L) const;
	bool ClearRun(double x, double z, double hdg, double dist, const TrafficType& T) const;
	void Separate();
	void Move(TrafficShip& s, double dt);
	Nav Navigate(TrafficShip& s);
	bool InChannelLeg(const TrafficShip& s) const;
	void BuildTargets(const TrafficShip& s, const std::vector<TrafficTarget>& others);
	void Decide(TrafficShip& s, const std::vector<TrafficTarget>& others);
	void Guard(TrafficShip& s, const Nav& nav);
	bool RunClear(const TrafficShip& s, double hdg) const;
	double DSafe(const TrafficShip& s, const TrafficTarget& t) const;
	void KeepClear(TrafficShip& s, const Nav& nav, const Item& item, double horizon);
	void Alter(TrafficShip& s, double hdg, double speed, const Item& item, double alt);
	void StandOn(TrafficShip& s, const Item& item, double emergency);
	bool NotPast(const TrafficShip& s, const Nav& nav) const;
	bool Clears(const TrafficShip& s, double hdg, double speed, double horizon) const;
	bool ClearAhead(const TrafficShip& s, double hdg) const;
	void FogSignal(TrafficShip& s);
	void Signal(TrafficShip& s, std::vector<double> blasts, const char* text, const TrafficTarget& target, double every = 60);
};

/** Your boat against the traffic, shared out by mass. Returns the impact (m/s). */
double CollideTraffic(Vessel& v, Traffic& traffic, int boatId, const std::string& boatName);
} // namespace ss
