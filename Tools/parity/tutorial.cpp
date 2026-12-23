// Plays the browser's tutorial runs (Tools/export/tutorial.mjs) again in C++
// and compares: where the go-fast goes, what is said, the readings and how it
// is marked. Build and run with Tools/parity/tutorial.sh.
#include "BoatDef.h"
#include "Collision.h"
#include "TutorialMission.h"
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
	const World* world = nullptr;
	std::vector<std::pair<int, std::string>> said;
	double impact = 0;
	int ticks = 0, camera = 0;

	Vessel* Boat(const char*) override { return v; }
	void Drive(const char*) override {}
	void Place(Vessel& b, double x, double z, double heading) override
	{
		b.throttleCmd = b.engine = b.steerCmd = b.steer = 0;
		b.systems.Reset();
		b.Place(x, z, heading);
		impact = 0;
	}
	void SetWind(int, double knots, double from) override
	{
		sea->windSpeed = knots * kKnot;
		sea->windFrom = from;
	}
	void AddPier(const Pier&) override {}
	void AddLine(Line&) override {}
	void RemoveLine(Line&) override {}
	void Flash(const std::string& text) override { said.push_back({ticks, text}); }
	double Impact(const Vessel&) override { return impact; }
	double DistanceToCoast(double x, double z, double r) override { return world->DistanceToCoast(x, z, r); }
	int CameraMode() override { return camera; }
};

int main(int argc, char** argv)
{
	ss::Vessel::classicHydro = true;  // the recorded runs were made with the browser's forces
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::vector<BoatDef> boats = LoadBoats(ReadJson(root + "/Content/Data/boats.json"));
	const Json ref = ReadJson(root + "/Tools/parity/reference-tutorial.json");
	const std::string bin = ReadText(root + "/Content/Data/bathy.bin");
	World world;
	// The browser's own coast (Tools/export/world.mjs): the game's has real shores spliced in.
	world.Load(ReadJson(root + "/Tools/parity/browser-world.json"), ReadJson(root + "/Content/Data/bathy.json"),
		reinterpret_cast<const unsigned char*>(bin.data()), bin.size());
	// The browser has no beach under water: its "beach" run hits the coastline
	// where the game's go-fast runs aground on the sand first.
	world.beachBeds = false;
	const BoatDef* def = nullptr;
	for (const BoatDef& b : boats)
		if (b.id == "speedboat") def = &b;

	const char* names[] = {"tick", "x", "z", "heading", "speed", "sog", "impact", "throttle", "step", "depth"};
	const double tol[] = {0, 0.1, 0.1, 0.2, 0.02, 0.02, 0.02, 0.001, 0, 0.05};
	constexpr size_t kColumns = 10;
	double worst[kColumns] = {};
	int rowsChecked = 0, wordsChecked = 0;
	double lineX = 0, lineZ = 0;
	Project(25.7628, -80.13, lineX, lineZ);  // well inside, on the channel line

	for (const char* each : {"robot", "fast", "wide", "beach", "idle"})
	{
		const std::string name = each;
		const Json& want = ref[each];
		TestSea sea;
		sea.depth = [&](double x, double z) { return world.ChartedDepth(x, z); };
		Vessel v(*def, sea);
		Harness h;
		h.sea = &sea;
		h.world = &world;
		h.v = &v;
		TutorialMission mission;
		std::vector<const Segment*> near;
		size_t row = 0, readout = 0;
		mission.Start(h);

		const auto tick = [&] {
			sea.time += kTick;
			v.neighbours.clear();
			v.Tick(kTick);
			world.ShoreNear(v.pos.x, v.pos.z, v.radius + 10, near);
			h.impact = std::max(h.impact * std::exp(-kTick * 1.5), CollideShore(v, near));
			mission.Tick(kTick, h);
			h.ticks++;
			if (h.ticks % 60 == 0)
			{
				if (row >= want["rows"].Size()) return Fail(name + ": ran longer than the browser's");
				const Json& r = want["rows"].At(row++);
				const double got[kColumns] = {double(h.ticks), v.pos.x, v.pos.z, v.Heading(), v.speed, v.sog, h.impact, v.throttleCmd,
					double(mission.step), v.shallow.depth};
				rowsChecked++;
				for (size_t c = 0; c < kColumns; c++)
				{
					double d = std::fabs(got[c] - r.At(c).Num());
					if (c == 3) d = std::fabs(Wrap180(got[c] - r.At(c).Num()));
					worst[c] = std::max(worst[c], d);
					if (d > tol[c] + 1e-5)
					{
						char text[160];
						std::snprintf(text, sizeof(text), "%s t=%.0f %s: %.4f (browser %.4f)", name.c_str(), h.ticks * kTick, names[c], got[c], r.At(c).Num());
						Fail(text);
					}
				}
			}
			if (h.ticks % 300 == 0 && readout < want["readouts"].Size())
			{
				Same(name + " reading at " + std::to_string(h.ticks / 60) + " s", mission.Readout(), want["readouts"].At(readout++).At(1).Str());
				wordsChecked++;
			}
		};
		const auto holdHeading = [&](double hdg) {
			const double err = std::fmod(v.Heading() - hdg + 540, 360.0) - 180;
			v.steerCmd = std::max(-1.0, std::min(1.0, -err / 20));
		};
		const auto toward = [&](double x, double z) { return Bearing(x - v.pos.x, z - v.pos.z); };
		const auto running = [&] { return mission.status == MissionStatus::Running; };
		const Mark buoy = mission.marks[0];
		const int limit = static_cast<int>(JsRound(13 * 60 / kTick));

		if (name == "idle")
		{
			for (int i = 0; i < limit && running(); i++) tick();
		}
		else if (name == "beach")
		{
			for (int i = 0; i < limit && running(); i++)
			{
				v.throttleCmd = i * kTick < 2 ? 0 : 0.7;
				holdHeading(300);
				tick();
			}
		}
		else
		{
			const double off = name == "wide" ? -200 : 0;  // metres north of the line
			for (int i = 0; i < limit && running(); i++)
			{
				const std::string id = mission.Current() ? mission.Current()->id : "";
				const double t = i * kTick;
				if (id == "throttle") v.throttleCmd = t < 3 ? 0 : 0.5;
				else if (id == "buoy")
				{
					v.throttleCmd = 0.5;
					holdHeading(toward(buoy.x, buoy.z));
				}
				else if (id == "camera")
				{
					if (t > 40) h.camera = 1;
					holdHeading(toward(lineX, lineZ + off));
				}
				else if (id == "speed")
				{
					v.throttleCmd = 0.85;
					holdHeading(toward(lineX, lineZ + off));
				}
				else if (id == "channel")
				{
					v.throttleCmd = name == "fast" ? 1 : 0.55;
					holdHeading(toward(lineX, lineZ + off));
				}
				else if (id == "slow")
				{
					v.throttleCmd = name == "fast" ? 0 : -1;
					holdHeading(270);
				}
				else if (id == "stop")
				{
					v.throttleCmd = v.speed > 0.8 * kKnot ? -0.4 : 0;
					holdHeading(270);
				}
				tick();
			}
		}

		// What was said, and when.
		const Json& said = want["said"];
		if (h.said.size() != said.Size()) Fail(name + ": " + std::to_string(h.said.size()) + " messages, browser " + std::to_string(said.Size()));
		for (size_t i = 0; i < h.said.size() && i < said.Size(); i++)
		{
			Same(name + " message", h.said[i].second, said.At(i).At(1).Str());
			if (std::abs(h.said[i].first - static_cast<int>(said.At(i).At(0).Num())) > 2) Fail(name + " message time: " + h.said[i].second);
			wordsChecked++;
		}
		if (row != want["rows"].Size()) Fail(name + ": " + std::to_string(row) + " rows, browser " + std::to_string(want["rows"].Size()));

		const Debrief d = mission.GetDebrief();
		const Json& w = want["debrief"];
		const std::string status = mission.status == MissionStatus::Complete ? "complete" : mission.status == MissionStatus::Failed ? "failed" : "running";
		Same(name + " status", status, w["status"].Str());
		Same(name + " reason", d.reason, w["reason"].Str());
		Same(name + " grade", d.grade, w["grade"].Str());
		if (d.score != static_cast<int>(w["score"].Num())) Fail(name + " score: " + std::to_string(d.score) + " (browser " + std::to_string(static_cast<int>(w["score"].Num())) + ")");
		if (d.stars != static_cast<int>(w["stars"].Num())) Fail(name + " stars");
		if (std::fabs(d.time - w["time"].Num()) > 0.05) Fail(name + " time");
		if (d.items.size() != w["items"].Size()) Fail(name + " items");
		for (size_t i = 0; i < d.items.size() && i < w["items"].Size(); i++)
		{
			Same(name + " item", d.items[i].label, w["items"].At(i)["label"].Str());
			Same(name + " item detail", d.items[i].detail, w["items"].At(i)["detail"].Str());
			if (std::fabs(d.items[i].points - w["items"].At(i)["points"].Num()) > 0.05) Fail(name + " points for " + d.items[i].label);
			wordsChecked++;
		}
		if (d.log.size() != w["log"].Size()) Fail(name + " log length");
		for (size_t i = 0; i < d.log.size() && i < w["log"].Size(); i++)
		{
			Same(name + " log", d.log[i], w["log"].At(i).Str());
			wordsChecked++;
		}
		std::printf("%-8s %s%s%s %d/100 after %.0f s\n", name.c_str(), status.c_str(), d.reason.empty() ? "" : ": ", d.reason.c_str(), d.score, h.ticks * kTick);
		mission.Stop(h);
	}

	std::printf("largest differences:");
	for (size_t c = 1; c < kColumns; c++) std::printf(" %s %.4f%s", names[c], worst[c], c + 1 < kColumns ? "," : "\n");
	std::printf("%d moments and %d readings, messages and marks compared\n", rowsChecked, wordsChecked);
	if (failures) std::printf("%d FAILURES\n", failures);
	else std::printf("all tutorial checks passed\n");
	return failures ? 1 : 0;
}
