#include "TutorialMission.h"

#include "Vessel.h"
#include "World.h"

#include <cstdio>

namespace ss
{
namespace
{
	constexpr double kLat = 25.7628;  // Miami Harbor channel centreline (world/places.js)
	constexpr double kGateLon[4] = {-80.088, -80.096, -80.104, -80.112};
	constexpr double kHalf = 78;      // the buoys are about 78 m either side of the line

	struct Spot { double x = 0, z = 0; };
	Spot At(double lon)
	{
		Spot s;
		Project(kLat, lon, s.x, s.z);
		return s;
	}
	const Spot& SeaBuoy() { static const Spot s = At(-80.078); return s; }
	const Spot& Gate(int i) { static const Spot g[4] = {At(kGateLon[0]), At(kGateLon[1]), At(kGateLon[2]), At(kGateLon[3])}; return g[i]; }
	const Spot& Inside() { static const Spot s = At(-80.1135); return s; }   // past the last pair
	const Spot& Jetties() { static const Spot s = At(-80.118); return s; }   // slow down before here

	std::string Printf(const char* format, double a, double b = 0, double c = 0)
	{
		char out[200];
		std::snprintf(out, sizeof(out), format, a, b, c);
		return out;
	}
	/** As the browser's String(Math.round(a)).padStart(3, '0'), wrapped when asked. */
	std::string Degrees(double a, bool wrap)
	{
		char out[8];
		const int n = static_cast<int>(JsRound(a));
		std::snprintf(out, sizeof(out), "%03d", wrap ? n % 360 : n);
		return out;
	}
}

TutorialMission::TutorialMission()
{
	id = "tutorial";
	title = "First time at the helm";
	boat = "speedboat";
	where = "Off Miami Beach, at the Government Cut sea buoy";
	blurb = "Go-fast \xc2\xb7 learn the throttle, the wheel and the views, then run in through the channel buoys";
	timeLimit = 12 * 60;
	par = 5 * 60;
	briefing = {
		"You have the go-fast: a 12.5 m offshore powerboat with twin outboards, 70 kt flat out. She is lying stopped a mile off Miami Beach in a light breeze. We'll take her in to Government Cut, one thing at a time.",
		"Throttle: hold W to open it, S to close it and go astern. On a gamepad, the right trigger opens it and the left closes it. Z (or B) is all stop.",
		"Steering: A and D turn the wheel to port and starboard; on a gamepad, the left stick. A small boat answers quickly: small movements.",
		"Views: V (or Y) goes from the chase camera to the helm seat and to a free camera. Drag the mouse, or the right stick, to look round.",
		"A planing boat with the throttle closed carries her way a long time: to stop, give her a touch astern and come back to neutral.",
		"Coming in from sea in the Americas the red buoys stay on your right (\"red right returning\") and the green on your left. Keep between them.",
	};
	objectives = {
		{"throttle", "Open the throttle: hold W (gamepad: right trigger)", "Throttle open"},
		{"buoy", "Steer for the sea buoy, to the west: A / D (left stick)", "At the sea buoy"},
		{"camera", "Change the view: V (gamepad: Y)", "Changed the view"},
		{"speed", "Open her up to 20 kt toward the channel", "Up to 20 kt"},
		{"channel", "Run in between the buoys: red on your right", "Through the channel buoys"},
		{"slow", "Slow to under 5 kt before the jetties: S (left trigger)", "Slowed for the jetties"},
		{"stop", "Take the way off her: a touch astern (S), then all stop (Z / gamepad B)", "Stopped - well done"},
	};
}

void TutorialMission::Start(MissionWorld& world)
{
	v = world.Boat("speedboat");
	if (!v) return;
	world.SetWind(0, 8, 100);  // calm, a light breeze from the east
	world.Place(*v, SeaBuoy().x + 1300, SeaBuoy().z + 350, 0);
	world.Drive("speedboat");
	cam0 = world.CameraMode();
	Mark buoy;
	buoy.x = SeaBuoy().x;
	buoy.z = SeaBuoy().z;
	buoy.r = 150;
	buoy.label = "Sea buoy";
	marks = {buoy};
	for (Objective& o : objectives) o.state = ObjectiveState::Pending;
	objectives[0].state = ObjectiveState::Active;
	step = 0;
	gates = {{-1, -1, -1, -1}};
	bumps = 0;
	bumping = false;
	fastAtJetties = -1;
	topSpeed = 0;
	Begin();
	world.Flash(Current()->text);
}

void TutorialMission::Tick(double dt, MissionWorld& world)
{
	if (!v || !Clock(dt)) return;
	topSpeed = std::max(topSpeed, v->speed);
	if (v->shallow.ground.touching && v->sog > 3 * kKnot) return Fail("Ran aground");
	// Knocks: counted, a hard one ends it.
	const double impact = world.Impact(*v);
	const bool hit = impact > 0.3;
	if (hit && !bumping) bumps++;
	bumping = hit;
	if (impact > 2.5) return Fail("Hit something hard");
	// The channel buoys: where she crosses each pair's line.
	for (int i = 0; i < 4; i++)
		if (gates[i] < 0 && step >= 1 && v->pos.x < Gate(i).x) gates[i] = std::fabs(v->pos.z - Gate(i).z);
	if (fastAtJetties < 0 && v->pos.x < Jetties().x && step <= 5)
	{
		fastAtJetties = v->speed;
		world.Flash(Printf("Too fast past the jetties (%.0f kt): slow down", v->speed / kKnot));
	}
	const Objective* now = Current();
	if (!now) return;
	const std::string& id = now->id;
	if (id == "throttle") { if (v->throttleCmd > 0.3) Advance(world); }
	else if (id == "buoy") { if (std::hypot(v->pos.x - SeaBuoy().x, v->pos.z - SeaBuoy().z) < 150) Advance(world); }
	else if (id == "camera") { if (world.CameraMode() != cam0) Advance(world); }
	else if (id == "speed") { if (v->speed > 20 * kKnot) Advance(world); }
	else if (id == "channel") { if (v->pos.x < Inside().x) Advance(world); }
	else if (id == "slow") { if (v->speed < 5 * kKnot) Advance(world); }
	else if (id == "stop") { if (std::fabs(v->throttleCmd) < 0.1 && std::fabs(v->speed) < 1 * kKnot) Advance(world); }
}

std::string TutorialMission::Readout() const
{
	if (!v || status != MissionStatus::Running) return std::string();
	const std::string kts = Printf("%.1f kt \xc2\xb7 throttle %.0f%%", v->speed / kKnot, JsRound(v->throttleCmd * 100));
	const std::string id = Current() ? Current()->id : std::string();
	if (id == "buoy")
	{
		const double d = std::hypot(v->pos.x - SeaBuoy().x, v->pos.z - SeaBuoy().z);
		const double brg = Bearing(SeaBuoy().x - v->pos.x, SeaBuoy().z - v->pos.z);
		return Printf("Sea buoy %.0f m, bearing ", JsRound(d)) + Degrees(brg, true) + "\xc2\xb0 \xc2\xb7 heading " + Degrees(v->Heading(), false) + "\xc2\xb0 \xc2\xb7 " + kts;
	}
	if (id == "channel")
	{
		int made = 0, passed = 0;
		for (double g : gates)
		{
			if (g < 0) continue;
			passed++;
			if (g < kHalf) made++;
		}
		const double off = v->pos.z - SeaBuoy().z;  // + south of the line
		const std::string side = std::fabs(off) < 15 ? std::string("on the line")
			: Printf("%.0f m ", JsRound(std::fabs(off))) + (off > 0 ? "south (green side)" : "north (red side)");
		return Printf("Buoys %.0f/%.0f passed inside \xc2\xb7 ", made, passed) + side + " \xc2\xb7 " + kts;
	}
	return kts;
}

std::vector<ScoreItem> TutorialMission::ScoreItems() const
{
	const double t = endTime;
	int made = 0;
	for (double g : gates)
		if (g >= 0 && g < kHalf) made++;
	const bool slowed = fastAtJetties < 0;
	return {
		{"Time", FormatTime(t) + " (par " + FormatTime(par) + ")", Scale(t, par, timeLimit, 30), 30},
		{"Inside the channel", Printf("%.0f of 4 pairs of buoys", made), made * 10.0, 40},
		{"Speed at the jetties", slowed ? std::string("slowed down in time") : Printf("%.0f kt", fastAtJetties / kKnot),
			slowed ? 15.0 : Scale(fastAtJetties, 5 * kKnot, 25 * kKnot, 15), 15},
		{"No bumps", bumps ? Printf("%.0f", bumps) : std::string("none"), std::max(0.0, 15.0 - bumps * 8), 15},
	};
}
} // namespace ss
