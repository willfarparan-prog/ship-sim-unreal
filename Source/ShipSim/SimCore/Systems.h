// The boat's own systems: engines, telegraph, fuel, bow thruster, autopilot,
// anchor and alarms (the browser's sim/systems.js).
#pragma once

#include "BoatDef.h"

#include <string>
#include <vector>

namespace ss
{
class Vessel;

struct TelegraphOrder { const char* name; double throttle; };
constexpr int kTelegraphSteps = 10;
constexpr int kTelegraphStop = 4;
extern const TelegraphOrder kTelegraph[kTelegraphSteps];

struct Waypoint { double x = 0, z = 0; };
enum class EngineState { Off, Starting, Running };
struct Engine { std::string name; double x = 0; EngineState state = EngineState::Running; double t = 0, rpm = 0; };
enum class ApMode { Off, Hdg, Nav };
struct Autopilot { ApMode mode = ApMode::Off; double course = 0, drift = 0; bool driftSet = false, offCourse = false; };
enum class AnchorState { Up, Down, Weighing };
struct Anchor { AnchorState state = AnchorState::Up; double x = 0, z = 0, chain = 0, depth = 0; bool dragging = false; };

class Systems
{
public:
	const SystemsDef* cfg = nullptr;
	int order = kTelegraphStop;
	std::vector<Engine> engines;
	double fuel = 0;  // litres aboard
	double burn = 0;  // litres per hour
	double thrusterCmd = 0, thruster = 0;
	Autopilot ap;
	double rot = 0;  // rate of turn, degrees per minute
	Anchor anchor;
	// The yacht's blue lights under the hull: on or off here; the boat's model
	// shows them, and says whether she has any (the browser's vessels/vessel.js).
	bool underwaterLights = true, hasUnderwaterLights = false;
	double depth = 200, underKeel = 200;
	std::vector<std::string> alarms;
	std::string message;
	double messageT = 0;
	Vec3 bow;  // where the anchor chain leaves, body frame
	double thrusterZ = 0, thrusterY = 0;

	void Init(const Vessel& v);
	/** Where the thruster and bow are from G again, after she is loaded differently. */
	void Refit(const Vessel& v);
	int Running() const;
	double Power() const;
	double ThrustX() const;
	void ToggleEngine(int i);
	void ToggleAllEngines();
	void StepOrder(Vessel& v, int d);
	void SetOrder(Vessel& v, int i);
	void SetAutopilot(const Vessel& v, ApMode mode, const Waypoint* wp);
	void NudgeCourse(const Vessel& v, double d);
	void ToggleAnchor(const Vessel& v);
	void AnchorForce(const Vessel& v, Vec3& F, Vec3& Tq);
	void ThrusterForce(double u, Vec3& FB, Vec3& TB) const;
	void Flash(const std::string& text);
	void Moved();
	void Reset();
	void Update(Vessel& v, double dt, const Waypoint* waypoint);

private:
	double lastHdg = 0;
	bool hasLastHdg = false;
};
} // namespace ss
