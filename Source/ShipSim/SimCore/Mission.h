// A job to do with one boat, judged the way a pilot would (the browser's
// missions/mission.js). It sets the scene through a MissionWorld, checks its
// objectives one after another each tick, and hands back a debrief.
#pragma once

#include "Colregs.h"

#include <string>
#include <vector>

namespace ss
{
class Vessel;
class Line;
struct Pier;

/** What a mission asks of the game. */
class MissionWorld
{
public:
	virtual ~MissionWorld() = default;
	virtual Vessel* Boat(const char* id) = 0;
	virtual void Drive(const char* id) = 0;
	virtual void Place(Vessel& v, double x, double z, double headingDeg) = 0;
	/** The sea state (0 calm .. 3 storm) and the wind. */
	virtual void SetWind(int preset, double knots, double fromDeg) = 0;
	/** Make a pier solid and seen. It stays the mission's. */
	virtual void AddPier(const Pier& pier) = 0;
	virtual void AddLine(Line& line) = 0;
	virtual void RemoveLine(Line& line) = 0;
	virtual void Flash(const std::string& text) = 0;
	/** The speed of the boat's last knock against something solid, m/s. */
	virtual double Impact(const Vessel& v) = 0;
	/** Metres to the nearest shore, looking up to r. */
	virtual double DistanceToCoast(double x, double z, double r) = 0;
	/** Which view the player is looking from (any number; the tutorial watches it change). */
	virtual int CameraMode() { return 0; }
};

enum class ObjectiveState { Pending, Active, Done, Failed };
struct Objective
{
	std::string id, text, done;
	ObjectiveState state = ObjectiveState::Pending;
};

struct ScoreItem { std::string label, detail; double points = 0; int of = 0; };

struct Debrief
{
	bool complete = false;
	std::string reason, grade;
	double time = 0;
	int score = 0, stars = 0;
	std::vector<ScoreItem> items;
	std::vector<std::string> log;
};

/** Marks for the chart: a berth (a bar `length` long), or an area (a ring of radius r). */
struct Mark { double x = 0, z = 0, heading = 0, length = 0; std::string label; double r = 0; };

enum class MissionStatus { Ready, Running, Complete, Failed };

class Mission
{
public:
	std::string id, title, boat, where, blurb;
	std::vector<std::string> briefing;
	double timeLimit = 0, par = 0;  // seconds

	std::vector<Objective> objectives;
	int step = 0;
	double time = 0, endTime = 0;
	MissionStatus status = MissionStatus::Ready;
	std::string reason;
	std::vector<Mark> marks;
	std::vector<std::string> log;

	virtual ~Mission() = default;
	virtual void Start(MissionWorld& world) = 0;
	/** One physics tick. */
	virtual void Tick(double dt, MissionWorld& world) = 0;
	/** The player pressed the key for the lines. */
	virtual void LinesKey(MissionWorld&) {}
	/** A live reading for the current objective; may be two lines. */
	virtual std::string Readout() const { return std::string(); }
	/** Take down whatever Start put up. */
	virtual void Stop(MissionWorld&) {}
	/** A boat the job has disabled, if any: she must be sailed however far off you are. */
	virtual Vessel* Casualty() const { return nullptr; }
	/** How the traffic should see this boat, if the job changes it (Rule 18). */
	virtual bool StatusOf(const Vessel&, NavStatus&) const { return false; }

	const Objective* Current() const;
	Debrief GetDebrief() const;

protected:
	void Begin();
	/** False once it is over. */
	bool Clock(double dt);
	void Advance(MissionWorld& world);
	/** Back to an earlier objective (a towline parted). */
	void GoBack(const char* objective, MissionWorld& world);
	void Fail(const std::string& why);
	void Note(const std::string& text) { log.push_back(text); }
	virtual std::vector<ScoreItem> ScoreItems() const { return {}; }
};

/** m:ss */
std::string FormatTime(double seconds);
/** Points on a straight scale: full at or below good, none at or past bad. */
double Scale(double value, double good, double bad, double points);
/** Compass heading of a direction (x east, z south), degrees. */
double Bearing(double x, double z);
/** The smaller angle between two headings, degrees. */
double AngleDiff(double a, double b);
} // namespace ss
