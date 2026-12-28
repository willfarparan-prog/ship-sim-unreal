// Plays the browser's docking runs (Tools/export/dock.mjs) again in C++ and
// compares: where she goes, what the fenders and lines carry, what is said and
// how it is marked. Build and run with Tools/parity/dock.sh.
#include "BoatDef.h"
#include "Collision.h"
#include "DockingMission.h"
#include "Sea.h"
#include "Vessel.h"
#include "World.h"

#include <cstdio>
#include <fstream>
#include <sstream>

using namespace ss;

static std::string ReadText(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	if (!in)
	{
		std::fprintf(stderr, "could not read %s\n", path.c_str());
		std::exit(2);
	}
	return buf.str();
}

static Json ReadJson(const std::string& path)
{
	Json j;
	if (!Json::Parse(ReadText(path), j))
	{
		std::fprintf(stderr, "bad JSON in %s\n", path.c_str());
		std::exit(2);
	}
	return j;
}

static int failures = 0;
static void Fail(const std::string& what)
{
	if (failures++ < 25) std::printf("  FAIL %s\n", what.c_str());
}
static void Same(const std::string& what, const std::string& got, const std::string& want)
{
	if (got != want) Fail(what + ": \"" + got + "\" (browser \"" + want + "\")");
}

struct Harness : MissionWorld
{
	Vessel* v = nullptr;
	TestSea* sea = nullptr;
	const Pier* pier = nullptr;
	std::vector<Basin> basins;
	std::vector<std::pair<int, std::string>> said;
	double impact = 0;
	int ticks = 0;

	Vessel* Boat(const char*) override { return v; }
	void Drive(const char*) override {}
	void Place(Vessel& b, double x, double z, double heading) override
	{
		b.throttleCmd = b.engine = b.steerCmd = b.steer = 0;
		b.Place(x, z, heading);
		impact = 0;
	}
	void SetWind(int, double knots, double from) override
	{
		sea->windSpeed = knots * kKnot;
		sea->windFrom = from;
	}
	void AddPier(const Pier& p) override
	{
		pier = &p;
		if (p.hasBasin) basins.push_back(p.basin);
	}
	void AddLine(Line&) override {}
	void RemoveLine(Line&) override {}
	void Flash(const std::string& text) override { said.push_back({ticks, text}); }
	double Impact(const Vessel&) override { return impact; }
	double DistanceToCoast(double, double, double r) override { return r; }
};

int main(int argc, char** argv)
{
	ss::Vessel::classicHydro = true;  // the recorded runs were made with the browser's forces
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::vector<BoatDef> boats = LoadBoats(ReadJson(root + "/Content/Data/boats.json"));
	const Json ref = ReadJson(root + "/Tools/parity/reference-dock.json");
	const std::string bin = ReadText(root + "/Content/Data/bathy.bin");
	World world;
	// The browser's own coast (Tools/export/world.mjs): the game's has real shores spliced in.
	world.Load(ReadJson(root + "/Tools/parity/browser-world.json"), ReadJson(root + "/Content/Data/bathy.json"),
		reinterpret_cast<const unsigned char*>(bin.data()), bin.size());
	const BoatDef* def = nullptr;
	for (const BoatDef& b : boats)
		if (b.id == "yacht") def = &b;

	// The columns of a row, and how close each must be.
	const char* names[] = {"tick", "x", "z", "y", "heading", "roll", "sog", "impact", "fender force", "squeeze", "maxHit", "step"};
	const double tol[] = {0, 0.05, 0.05, 0.02, 0.1, 0.1, 0.02, 0.02, 2000, 0.01, 0.01, 0};
	int rowsChecked = 0, wordsChecked = 0;

	for (const std::string& name : {std::string("robot"), std::string("snatch"), std::string("crash"), std::string("angle")})
	{
		const Json& want = ref[name.c_str()];
		TestSea sea;
		Harness h;
		h.sea = &sea;
		sea.depth = [&](double x, double z) { return world.ChartedDepth(x, z, &h.basins); };
		Vessel v(*def, sea);
		h.v = &v;
		DockingMission mission;
		std::vector<const Segment*> near;
		size_t row = 0, readout = 0;
		double worst[12] = {}, worstLine = 0;
		mission.Start(h);

		const auto tick = [&] {
			sea.time += kTick;
			v.Tick(kTick);
			world.ShoreNear(v.pos.x, v.pos.z, v.radius + 10, near);
			for (const Segment& s : h.pier->obstacles) near.push_back(&s);
			h.impact = std::max(h.impact * std::exp(-kTick * 1.5), CollideShore(v, near));
			mission.Tick(kTick, h);
			h.ticks++;
			if (h.ticks % 30 == 0)
			{
				const Json& r = want["rows"].At(row++);
				double pitch = 0, roll = 0;
				v.Attitude(pitch, roll);
				std::vector<double> got = {double(h.ticks), v.pos.x, v.pos.z, v.pos.y, v.Heading(), roll, v.sog, h.impact,
					v.fender.force, v.fender.squeeze, v.fender.maxHit, double(mission.step)};
				for (const auto& l : mission.lines) got.insert(got.end(), {l->tension, l->length, l->parted ? 1.0 : 0.0});
				rowsChecked++;
				if (got.size() != r.Size())
				{
					Fail(name + " row " + std::to_string(row) + ": " + std::to_string(got.size()) + " values, browser " + std::to_string(r.Size()));
					return;
				}
				for (size_t c = 0; c < got.size(); c++)
				{
					double d = std::fabs(got[c] - r.At(c).Num());
					if (c == 4) d = std::fabs(Wrap180(got[c] - r.At(c).Num()));
					// Lines: tension (N), length (m), parted.
					const double allowed = c < 12 ? tol[c] : ((c - 12) % 3 == 0 ? 2000 : (c - 12) % 3 == 1 ? 0.02 : 0);
					if (c < 12) worst[c] = std::max(worst[c], d);
					else if ((c - 12) % 3 == 0) worstLine = std::max(worstLine, d);
					if (d > allowed + 1e-5)
					{
						char text[160];
						std::snprintf(text, sizeof(text), "%s t=%.1f %s: %.4f (browser %.4f)", name.c_str(), h.ticks * kTick,
							c < 12 ? names[c] : "line", got[c], r.At(c).Num());
						Fail(text);
					}
				}
			}
			if (h.ticks % 300 == 0)
			{
				Same(name + " reading", mission.Readout(), want["readouts"].At(readout++).At(1).Str());
				wordsChecked++;
			}
		};

		const Pier& pier = mission.pier;
		const double outX = pier.outX, outZ = pier.outZ;
		const int total = static_cast<int>(JsRound((name == "robot" ? 200 : name == "snatch" ? 130 : name == "crash" ? 400 : 150) / kTick));
		const auto running = [&] { return mission.status == MissionStatus::Running; };
		double px = 0, pz = 0;
		if (name == "robot" || name == "snatch")
		{
			mission.LinesKey(h);  // far too soon
			pier.OnFace(30, 100, px, pz);
			h.Place(v, px, pz, mission.berthHeading);
			for (int i = 0; i < 120; i++) tick();
			pier.OnFace(0.5, def->B / 2 + 0.9 + 1.2, px, pz);
			h.Place(v, px, pz, mission.berthHeading);
			v.vel.x -= outX * 0.12;
			v.vel.z -= outZ * 0.12;
			int sent = -1;
			for (int i = 0; i < total && running(); i++)
			{
				if (sent < 0 && (v.fender.touching || (mission.Current() && mission.Current()->id == "lines")))
				{
					mission.LinesKey(h);
					sent = i;
				}
				if (name == "snatch" && sent >= 0 && i == sent + 120)
				{
					mission.LinesKey(h);  // already ashore
					v.vel.x += outX * 3.5;
					v.vel.z += outZ * 3.5;
				}
				tick();
			}
		}
		else if (name == "crash")
		{
			for (int i = 0; i < total && running(); i++)
			{
				v.throttleCmd = 0.35;
				const double err = std::fmod(v.Heading() - Bearing(pier.berthX - v.pos.x, pier.berthZ - v.pos.z) + 540, 360.0) - 180;
				v.steerCmd = Clamp(-err / 30, -1, 1);
				tick();
			}
		}
		else
		{
			pier.OnFace(35, def->B / 2 + 5, px, pz);
			const double hdg = std::fmod(mission.berthHeading + 18, 360.0);
			h.Place(v, px, pz, hdg);
			v.vel.x += std::sin(Deg2Rad(hdg)) * 1.4;
			v.vel.z -= std::cos(Deg2Rad(hdg)) * 1.4;
			for (int i = 0; i < total && running(); i++)
			{
				const double t = i * kTick;
				v.throttleCmd = t > 15 && t < 40 ? -0.4 : 0;
				v.systems.thrusterCmd = t > 30 && t < 70 ? 1 : t > 90 && t < 100 ? -1 : 0;
				v.steerCmd = t > 50 && t < 80 ? -0.5 : 0;
				tick();
			}
		}

		if (row != want["rows"].Size()) Fail(name + ": ran " + std::to_string(row) + " rows, browser " + std::to_string(want["rows"].Size()));
		const Json& said = want["said"];
		if (said.Size() != h.said.size()) Fail(name + ": " + std::to_string(h.said.size()) + " messages, browser " + std::to_string(said.Size()));
		for (size_t i = 0; i < std::min(said.Size(), h.said.size()); i++, wordsChecked++)
		{
			Same(name + " message", h.said[i].second, said.At(i).At(1).Str());
			if (std::abs(h.said[i].first - static_cast<int>(said.At(i).At(0).Num())) > 2) Fail(name + " message \"" + h.said[i].second + "\" came at another time");
		}
		const Debrief d = mission.GetDebrief();
		const Json& w = want["debrief"];
		const std::string status = d.complete ? "complete" : mission.status == MissionStatus::Failed ? "failed" : "running";
		Same(name + " status", status, w["status"].Str());
		Same(name + " reason", d.reason, w["reason"].Str());
		Same(name + " grade", d.complete || mission.status == MissionStatus::Failed ? d.grade : w["grade"].Str(), w["grade"].Str());
		if (d.score != static_cast<int>(w["score"].Num())) Fail(name + " score " + std::to_string(d.score));
		if (d.stars != static_cast<int>(w["stars"].Num())) Fail(name + " stars");
		if (d.items.size() != w["items"].Size()) Fail(name + " marked items");
		for (size_t i = 0; i < std::min(d.items.size(), w["items"].Size()); i++, wordsChecked++)
		{
			const Json& it = w["items"].At(i);
			Same(name + " item", d.items[i].label + " | " + d.items[i].detail, it["label"].Str() + " | " + it["detail"].Str());
			if (std::fabs(d.items[i].points - it["points"].Num()) > 0.2) Fail(name + " points for " + d.items[i].label);
		}
		if (d.log.size() != w["log"].Size()) Fail(name + " log length");
		for (size_t i = 0; i < std::min(d.log.size(), w["log"].Size()); i++, wordsChecked++) Same(name + " log", d.log[i], w["log"].At(i).Str());
		mission.Stop(h);
		if (!v.lines.empty() || v.fenders) Fail(name + ": lines or fenders left on her after the job");

		std::printf("%-7s %-8s %3d/100 · furthest apart: %.4f m, %.3f deg, fenders %.0f N, lines %.0f N\n", name.c_str(), status.c_str(), d.score,
			std::max(worst[1], worst[2]), worst[4], worst[8], worstLine);
	}

	std::printf("%d moments and %d readings, messages and marks compared\n", rowsChecked, wordsChecked);
	std::printf(failures ? "%d DOCKING CHECKS FAILED\n" : "all docking checks passed\n", failures);
	return failures ? 1 : 0;
}
