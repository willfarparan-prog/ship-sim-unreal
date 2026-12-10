#include "DockingMission.h"

#include "Vessel.h"

#include <cstdio>

namespace ss
{
// The bay shore of South Beach, and the way out over the water.
static constexpr double kShoreX = -2363, kShoreZ = -951;
static constexpr double kAlongX = 0.36486, kAlongZ = 0.93106;  // toward the SSE
static constexpr double kOutX = -0.93106, kOutZ = 0.36486;     // toward the WSW

/** One value into a printf format. */
static std::string Text(const char* format, double value)
{
	char out[96];
	std::snprintf(out, sizeof(out), format, value);
	return out;
}

DockingMission::DockingMission()
{
	id = "dock-yacht";
	title = "Alongside at Miami Beach Marina";
	boat = "yacht";
	where = "South Beach, Biscayne Bay side";
	blurb = "50 m superyacht \xc2\xb7 berth starboard side to on the T-head, 12 kt blowing off the pier";
	timeLimit = 20 * 60;
	par = 5 * 60;
	briefing = {
		"The owner is ashore for dinner on South Beach. Bring Seraphine in from the bay and lay her starboard side to on the outer face of the marina T-head, between the white berth marks, bow to the north-northwest.",
		"The wind is 12 kt from the east-southeast, blowing straight off the berth: stop short of the pier and she will blow away from it. Come in at a shallow angle, use the bow thruster (Q / E) and the engines to walk her sideways, and touch the fenders as gently as you can.",
		"When she is lying against the fenders, stopped, press L and the crew put four lines ashore (head line, springs, stern line) and heave them snug. Hold her there until they are fast.",
		"Judged on: berthing speed (under 0.1 m/s is a pilot's landing), no hard contact, time (par 5 min), lying on the marks, and not crushing the fenders.",
	};
	pier = THeadPier(kShoreX, kShoreZ, kAlongX, kAlongZ, kOutX, kOutZ, 60, 90);
	berthHeading = Bearing(-kAlongX, -kAlongZ);  // bow up the pier, toward the NNW
	objectives = {
		{"approach", "Make your approach to the T-head", "Approaching the berth"},
		{"alongside", "Come alongside starboard side to, on the marks, stopped", "Alongside"},
		{"lines", "Press L to send the lines ashore", "Lines ashore"},
		{"secure", "Hold her alongside while the crew make fast", "All fast - finished with engines"},
	};
}

void DockingMission::Start(MissionWorld& world)
{
	yacht = world.Boat("yacht");
	if (!yacht) return;
	const BoatDef& d = *yacht->def;
	world.SetWind(1, 12, 110);  // a moderate sea, 12 kt from the ESE
	// The berth: her centre when she lies against the fenders, mid-pier.
	pier.OnFace(0, d.B / 2 + 0.9, pier.berthX, pier.berthZ);
	pier.berthLength = d.L;
	pier.hasBerth = true;
	// The marina keeps a dredged basin off the T-head.
	pier.basin = {pier.berthX, pier.berthZ, 150, 5};
	pier.hasBasin = true;
	world.AddPier(pier);
	// Out in the bay, 450 m off and south of the pier, heading in.
	double px = 0, pz = 0, ax = 0, az = 0;
	pier.OnFace(320, 430, px, pz);
	pier.OnFace(-20, 40, ax, az);
	world.Place(*yacht, px, pz, Bearing(ax - px, az - pz));
	world.Drive("yacht");
	yacht->fenders = &pier.fenders;
	marks = {{pier.berthX, pier.berthZ, berthHeading, d.L, "Berth"}};
	step = 0;
	objectives[0].state = ObjectiveState::Active;
	Begin();
	world.Flash(Current()->text);
}

DockingMission::Geometry DockingMission::Where() const
{
	Geometry g;
	if (!yacht) return g;
	const double dx = yacht->pos.x - pier.faceX, dz = yacht->pos.z - pier.faceZ;
	g.along = dx * kAlongX + dz * kAlongZ;
	g.off = dx * kOutX + dz * kOutZ;
	g.gap = g.off - yacht->def->B / 2;
	g.headingOut = AngleDiff(yacht->Heading(), berthHeading);
	return g;
}

void DockingMission::Tick(double dt, MissionWorld& world)
{
	if (!yacht || !Clock(dt)) return;
	const Vessel& v = *yacht;
	const Geometry g = Where();

	// Hard contact with the pier (or anything): count each blow once.
	const double hit = world.Impact(v);
	if (hit > 0.15 && !inContact)
	{
		contacts++;
		worstContact = std::max(worstContact, hit);
		world.Flash(Text("Contact! %.2f m/s", hit));
	}
	inContact = hit > 0.1;
	if (hit > 1.0) return Fail(Text("Heavy contact at %.1f kt - she is holed", hit / kKnot));
	// Landing on the fenders far too fast crushes them and dents her topsides.
	if (v.fender.maxHit > 0.75) return Fail(Text("Landed on the pier at %.2f m/s - fenders crushed, hull damaged", v.fender.maxHit));
	double pitch = 0, roll = 0;
	v.Attitude(pitch, roll);
	if (std::fabs(roll) > 60) return Fail("Capsized");

	const std::string at = Current() ? Current()->id : "";
	if (at == "approach")
	{
		if (std::hypot(v.pos.x - pier.berthX, v.pos.z - pier.berthZ) < 150) Advance(world);
	}
	else if (at == "alongside")
	{
		const bool ok = std::fabs(g.along) < 8 && g.headingOut < 10 && g.gap < 0.9 + 1.0 && v.sog < 0.25;
		hold = ok ? hold + dt : 0;
		if (hold > 2) Advance(world);
	}
	else if (at == "secure")
	{
		int live = 0;
		bool fast = true;
		for (const auto& l : lines)
			if (!l->parted)
			{
				live++;
				if (l->winch.on) fast = false;
			}
		if (!live) return Fail("Every line parted - she has blown off the berth");
		const bool still = v.sog < 0.1 && g.gap < 2.5;
		hold = fast && still ? hold + dt : 0;
		if (hold > 5)
		{
			final = g;
			hasFinal = true;
			Advance(world);
		}
	}
	for (const auto& l : lines)
		if (l->parted && !l->told)
		{
			l->told = true;
			world.Flash(l->name + " parted!");
			Note(FormatTime(time) + "  " + l->name + " parted");
		}
}

void DockingMission::LinesKey(MissionWorld& world)
{
	if (!yacht || status != MissionStatus::Running) return;
	const std::string at = Current() ? Current()->id : "";
	if (!lines.empty()) return world.Flash("The lines are already ashore");
	if (at != "lines" && at != "alongside") return world.Flash("Too far off to get a line ashore");
	const Geometry g = Where();
	if (g.gap > 3 || std::fabs(g.along) > 25) return world.Flash(Text("Too far off to get a line ashore (%.1f m)", g.gap));
	SendLines(world);
	if (at == "alongside") Advance(world);  // alongside done in passing
	Advance(world);
}

void DockingMission::SendLines(MissionWorld& world)
{
	Vessel& v = *yacht;
	const double fwdX = -kAlongX, fwdZ = -kAlongZ;  // her bow points this way along the pier
	struct Run { const char* name; const char* fitting; double ahead; };
	static constexpr Run kRuns[] = {
		{"Head line", "fwdStbd", 10},
		{"Forward spring", "fwdStbd", -14},
		{"Aft spring", "aftStbd", 14},
		{"Stern line", "aftStbd", -10},
	};
	for (const Run& run : kRuns)
	{
		const Vec3 r = Fitting(v, run.fitting);
		const Vec3 p = r.Rotated(v.q) + v.pos;
		// The bollard nearest the point `ahead` metres forward of the fairlead.
		const double tx = p.x + fwdX * run.ahead, tz = p.z + fwdZ * run.ahead;
		const Bollard* best = &pier.bollards.front();
		for (const Bollard& b : pier.bollards)
			if (std::hypot(b.x - tx, b.z - tz) < std::hypot(best->x - tx, best->z - tz)) best = &b;
		auto line = std::make_unique<Line>();
		line->name = run.name;
		line->a.body = &v;
		line->a.r = r;
		line->b.at = Vec3(best->x, best->y, best->z);
		line->breakingLoad = 1.8e5;  // 28 mm polyester
		line->stretch = 0.18;
		line->damping = 0.3;
		line->Weigh();
		line->length = line->Span() + 1.5;  // a little slack as it goes over
		line->Haul(0.25, 20e3, 2);          // the crew on the capstans: snug, not bar tight
		line->Attach();
		world.AddLine(*line);
		lines.push_back(std::move(line));
	}
	world.Flash("Lines ashore - crew heaving in");
}

std::string DockingMission::Readout() const
{
	if (!yacht || status != MissionStatus::Running) return std::string();
	const Vessel& v = *yacht;
	const Geometry g = Where();
	const std::string at = Current() ? Current()->id : "";
	if (at == "approach")
		return Text("Berth %.0f m \xc2\xb7 ", JsRound(std::hypot(v.pos.x - pier.berthX, v.pos.z - pier.berthZ))) + Text("%.1f kt", v.sog / kKnot);
	std::string side = Text("Off the fenders %.1f m \xc2\xb7 ", std::max(0.0, g.gap - 0.9)) + (g.along > 0 ? "astern of" : "ahead of") +
		Text(" the mark %.1f m \xc2\xb7 ", std::fabs(g.along)) + Text("heading %.0f\xc2\xb0 out \xc2\xb7 ", g.headingOut) + Text("%.2f m/s", v.sog);
	if (at != "secure") return side;
	side += "\n";
	for (size_t i = 0; i < lines.size(); i++)
	{
		const Line& l = *lines[i];
		if (i) side += " \xc2\xb7 ";
		side += l.name.substr(0, l.name.find(' ')) + " " + (l.parted ? "PARTED" : l.winch.on ? "heaving" : Text("%.0f kN", l.tension / 1000));
	}
	return side;
}

std::vector<ScoreItem> DockingMission::ScoreItems() const
{
	const double hit = yacht->fender.maxHit;
	const Geometry g = hasFinal ? final : Where();
	const double t = endTime;
	const double contact = std::max(0.0, 20 - contacts * 10 - worstContact * 20);
	int parted = 0;
	for (const auto& l : lines) parted += l->parted;
	const std::string blows = contacts ? std::to_string(contacts) + Text(" (worst %.2f m/s)", worstContact) : std::string("none");
	std::string rubber = Text("squeezed %.0f cm", yacht->fender.peakSqueeze * 100);
	if (parted) rubber += " \xc2\xb7 " + std::to_string(parted) + " line" + (parted > 1 ? "s" : "") + " parted";
	return {
		{"Berthing speed", Text("%.2f m/s at the fenders", hit), Scale(hit, 0.1, 0.45, 30), 30},
		{"Hard contact", blows, contact, 20},
		{"Time", FormatTime(t) + " (par " + FormatTime(par) + ")", Scale(t, par, par * 3, 20), 20},
		{"On the marks", Text("%.1f m ", std::fabs(g.along)) + (g.along > 0 ? "astern" : "ahead"), Scale(std::fabs(g.along), 1.5, 8, 15), 15},
		{"Fenders and lines", rubber, std::max(0.0, Scale(yacht->fender.peakSqueeze, 0.4, 0.9, 15) - parted * 5), 15},
	};
}

void DockingMission::Stop(MissionWorld& world)
{
	for (const auto& l : lines)
	{
		l->Release();
		world.RemoveLine(*l);
	}
	lines.clear();
	if (yacht) yacht->fenders = nullptr;
}
} // namespace ss
