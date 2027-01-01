#include "Systems.h"

#include "Vessel.h"

#include <cstdio>

namespace ss
{
const TelegraphOrder kTelegraph[kTelegraphSteps] = {
	{"Full astern", -0.7}, {"Half astern", -0.45}, {"Slow astern", -0.25}, {"Dead slow astern", -0.12},
	{"Stop", 0},
	{"Dead slow ahead", 0.12}, {"Slow ahead", 0.25}, {"Half ahead", 0.45}, {"Full ahead", 0.7}, {"Nav full", 1},
};

void Systems::Init(const Vessel& v)
{
	cfg = &v.def->systems;
	engines.clear();
	const int n = static_cast<int>(cfg->engines.size());
	for (int i = 0; i < n; i++)
	{
		Engine e;
		e.name = cfg->engines[i];
		e.x = n > 1 ? (2.0 * i / (n - 1) - 1) * cfg->engineSep : 0;  // evenly across, the outer ones engineSep off the middle
		e.rpm = cfg->idleRpm;
		engines.push_back(e);
	}
	fuel = cfg->fuelLitres;
	Refit(v);
}

void Systems::Refit(const Vessel& v)
{
	if (cfg->hasThruster)
	{
		thrusterZ = -v.def->L / 2 + cfg->thrusterAt * v.def->L - v.cg.z;
		thrusterY = v.draft * 0.4 - v.cg.y;
	}
	bow = Vec3(0, v.def->deckBow - 0.5, -v.def->L / 2 + 0.03 * v.def->L) - v.cg;
}

int Systems::Running() const
{
	int n = 0;
	for (const Engine& e : engines)
		if (e.state == EngineState::Running) n++;
	return n;
}

double Systems::Power() const
{
	if (fuel <= 0) return 0;
	return static_cast<double>(Running()) / engines.size();
}

double Systems::ThrustX() const
{
	double sum = 0;
	int n = 0;
	for (const Engine& e : engines)
		if (e.state == EngineState::Running) { sum += e.x; n++; }
	return n ? sum / n : 0;
}

void Systems::ToggleEngine(int i)
{
	if (i < 0 || i >= static_cast<int>(engines.size())) return;
	Engine& e = engines[i];
	if (e.state == EngineState::Off && fuel > 0)
	{
		e.state = EngineState::Starting;
		e.t = 0;
	}
	else e.state = EngineState::Off;
}

void Systems::ToggleAllEngines()
{
	bool anyOn = false;
	for (const Engine& e : engines) anyOn = anyOn || e.state != EngineState::Off;
	for (int i = 0; i < static_cast<int>(engines.size()); i++)
		if (anyOn ? engines[i].state != EngineState::Off : engines[i].state == EngineState::Off) ToggleEngine(i);
}

void Systems::StepOrder(Vessel& v, int d) { SetOrder(v, order + d); }

void Systems::SetOrder(Vessel& v, int i)
{
	order = std::max(0, std::min(kTelegraphSteps - 1, i));
	v.throttleCmd = kTelegraph[order].throttle;
}

void Systems::SetAutopilot(const Vessel& v, ApMode mode, const Waypoint* wp)
{
	if (mode == ApMode::Nav && !wp) mode = ApMode::Hdg;
	ap.mode = mode;
	ap.offCourse = false;
	if (mode == ApMode::Hdg) ap.course = JsRound(v.Heading());
}

void Systems::NudgeCourse(const Vessel& v, double d)
{
	if (ap.mode == ApMode::Off) SetAutopilot(v, ApMode::Hdg, nullptr);
	if (ap.mode == ApMode::Nav) ap.mode = ApMode::Hdg;
	ap.course = Wrap360(JsRound(ap.course) + d);
}

void Systems::ToggleAnchor(const Vessel& v)
{
	if (anchor.state == AnchorState::Up)
	{
		if (depth > cfg->anchorMaxDepth)
		{
			char text[96];
			std::snprintf(text, sizeof text, "Too deep to anchor (%.0f m, max %.0f m)", depth, cfg->anchorMaxDepth);
			Flash(text);
			return;
		}
		const Vec3 p = bow.Rotated(v.q) + v.pos;
		anchor.state = AnchorState::Down;
		anchor.x = p.x;
		anchor.z = p.z;
		anchor.depth = depth;
		// Five times the depth of chain, as much as the locker holds.
		anchor.chain = std::min(cfg->anchorChain, std::max(depth * 5, 15.0));
		anchor.dragging = false;
	}
	else if (anchor.state == AnchorState::Down) anchor.state = AnchorState::Weighing;
}

void Systems::AnchorForce(const Vessel& v, Vec3& F, Vec3& Tq)
{
	if (anchor.state == AnchorState::Up) return;
	const Vec3 r = bow.Rotated(v.q);
	const double bx = v.pos.x + r.x;
	const double bz = v.pos.z + r.z;
	const double dx = anchor.x - bx;
	const double dz = anchor.z - bz;
	const double d = std::hypot(dx, dz);
	// Horizontal reach of the chain; it comes taut over the last tenth.
	const double reach = std::sqrt(std::max(anchor.chain * anchor.chain - anchor.depth * anchor.depth, 1.0));
	const double slack = reach * 0.85;
	if (d <= slack || d < 1e-3) return;
	const double m = v.mass;
	const double k = (m * 4 * kPi * kPi) / (40 * 40);  // springs back over ~40 s
	const Vec3 w = v.omega.Rotated(v.q);
	const double vx = v.vel.x + (w.y * r.z - w.z * r.y);
	const double vz = v.vel.z + (w.x * r.y - w.y * r.x);
	const double ux = dx / d;
	const double uz = dz / d;
	const double vAlong = vx * ux + vz * uz;
	// Once the chain is straight it hardly stretches at all.
	double f = k * (d - slack) + (d > reach ? 9 * k * (d - reach) : 0) - 2 * std::sqrt(k * m) * 0.6 * vAlong;
	// Pulled harder than it holds, the anchor drags after the boat.
	const double hold = m * kGrav * 0.05;
	anchor.dragging = f > hold;
	if (anchor.dragging)
	{
		const double pull = std::min(slack + hold / k, reach + (hold - k * (reach - slack)) / (10 * k));
		anchor.x = bx + ux * pull;
		anchor.z = bz + uz * pull;
		f = hold;
	}
	f = std::max(f, 0.0);
	const double fx = ux * f;
	const double fz = uz * f;
	F.x += fx;
	F.z += fz;
	Tq.x += r.y * fz;
	Tq.y += r.z * fx - r.x * fz;
	Tq.z += -r.y * fx;
}

void Systems::ThrusterForce(double u, Vec3& FB, Vec3& TB) const
{
	if (!cfg->hasThruster || std::fabs(thruster) < 0.01) return;
	// Tunnel thrusters lose grip as the boat gathers way.
	const double eff = Clamp(1 - std::fabs(u) / (5 * kKnot), 0, 1);
	const double fx = thruster * cfg->thrusterForce * eff;
	FB.x += fx;
	TB.y += thrusterZ * fx;
	TB.z += -thrusterY * fx;
}

void Systems::Flash(const std::string& text)
{
	message = text;
	messageT = 4;
}

void Systems::Moved()
{
	anchor.state = AnchorState::Up;
	anchor.dragging = false;
	hasLastHdg = false;
}

void Systems::Reset()
{
	for (Engine& e : engines)
	{
		e.state = EngineState::Running;
		e.rpm = cfg->idleRpm;
	}
	fuel = cfg->fuelLitres;
	order = kTelegraphStop;
	thrusterCmd = thruster = 0;
	ap.mode = ApMode::Off;
	anchor.state = AnchorState::Up;
	hasLastHdg = false;
}

void Systems::Update(Vessel& v, double dt, const Waypoint* waypoint)
{
	const double L = v.def->L;

	// Engines: cranking, then running at a speed set by the throttle.
	for (Engine& e : engines)
	{
		if (e.state == EngineState::Starting)
		{
			e.t += dt;
			e.rpm = cfg->idleRpm * 0.25 * (0.8 + 0.2 * std::sin(e.t * 30));
			if (e.t >= cfg->startTime) e.state = EngineState::Running;
		}
		const double revs = Vessel::classicHydro ? std::fabs(v.engine) : Hydro::Revs(v.engine);
		const double target = e.state == EngineState::Running ? cfg->idleRpm + (cfg->maxRpm - cfg->idleRpm) * revs
		                      : e.state == EngineState::Off   ? 0
		                                                      : e.rpm;
		e.rpm += (target - e.rpm) * std::min(1.0, dt * 2.5);
	}
	if (fuel <= 0)
		for (Engine& e : engines) e.state = EngineState::Off;
	// Fuel: propeller law (load ~ rpm^3), plus a little at idle.
	const double load = std::fabs(v.engine);
	burn = cfg->burnFull * (static_cast<double>(Running()) / engines.size()) * (0.04 + 0.96 * load * load * load);
	fuel = std::max(0.0, fuel - (burn * dt) / 3600);

	if (cfg->hasThruster) thruster += Clamp(thrusterCmd - thruster, -dt * 0.6, dt * 0.6);

	// Rate of turn (deg/min), smoothed.
	const double hdg = v.Heading();
	if (hasLastHdg && dt > 0)
	{
		const double r = (Wrap180(hdg - lastHdg) / dt) * 60;
		rot += (r - rot) * std::min(1.0, dt * 2);
	}
	lastHdg = hdg;
	hasLastHdg = true;

	depth = v.shallow.depth;
	underKeel = depth - v.draft - v.shallow.squat;

	// Autopilot.
	if (ap.mode == ApMode::Nav)
	{
		if (!waypoint) ap.mode = ApMode::Hdg;
		else
		{
			const double dx = waypoint->x - v.pos.x;
			const double dz = waypoint->z - v.pos.z;
			const double dist = std::hypot(dx, dz);
			const double brg = std::fmod((std::atan2(dx, -dz) * 180) / kPi + 360, 360.0);
			// Allow for drift: steer so the course over the ground is the bearing.
			const double drift = v.sog > 1 ? Wrap180(hdg - v.cog) : 0;
			ap.drift = !ap.driftSet ? drift : ap.drift + (drift - ap.drift) * std::min(1.0, dt * 0.3);
			ap.driftSet = true;
			ap.course = std::fmod(brg + ap.drift + 360, 360.0);
			if (dist < std::max(180.0, L * 2))
			{
				ap.mode = ApMode::Hdg;
				ap.course = JsRound(brg);
				Flash("Waypoint reached - holding heading");
			}
		}
	}
	if (ap.mode != ApMode::Off)
	{
		const double err = Wrap180(ap.course - hdg);
		const PhysicsDef& p = v.def->physics;
		const double td = Clamp(L / 7, 1.5, 32);
		const double kp = L > 100 ? 1.2 : 1.6;
		const double limit = std::min(p.maxSteer, L > 100 ? 20.0 : 25.0);
		const double rudder = Clamp(kp * err - td * (rot / 60) * kp, -limit, limit);
		v.steerCmd = rudder / p.maxSteer;
		ap.offCourse = std::fabs(err) > 20 && std::fabs(rot) < 20;
	}

	// Anchor: chain comes in at about 0.3 m/s.
	if (anchor.state == AnchorState::Weighing)
	{
		anchor.chain -= dt * 0.3 * (L > 100 ? 1 : 2);
		if (anchor.chain <= anchor.depth) anchor.state = AnchorState::Up;
	}

	if (messageT > 0) messageT -= dt;

	// Alarms.
	alarms.clear();
	char text[96];
	const double shoal = L > 100 ? 5 : L > 30 ? 2.5 : 1.2;
	if (underKeel < shoal)
	{
		std::snprintf(text, sizeof text, "Shallow: %.1f m under keel", underKeel);
		alarms.push_back(text);
	}
	const int running = Running();
	if (running < static_cast<int>(engines.size())) alarms.push_back(running ? "Engine stopped" : "All engines stopped");
	if (fuel / cfg->fuelLitres < 0.1) alarms.push_back(fuel <= 0 ? "Out of fuel" : "Low fuel");
	if (anchor.state == AnchorState::Down && anchor.dragging) alarms.push_back("Anchor dragging");
	if (v.deckWater.Tonnes() > 0.5)
	{
		std::snprintf(text, sizeof text, "Water on deck %.1f t", v.deckWater.Tonnes());
		alarms.push_back(text);
	}
	if (ap.mode != ApMode::Off && ap.offCourse) alarms.push_back("Autopilot: off course");
	double pitch = 0, roll = 0;
	v.Attitude(pitch, roll);
	if (std::fabs(roll) > 25) alarms.push_back("Heavy roll");
}
} // namespace ss
