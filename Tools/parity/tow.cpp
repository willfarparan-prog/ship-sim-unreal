// Plays the browser's towing runs (Tools/export/tow.mjs) again in C++ and
// compares: where both ships go, what the towline carries, what is said and
// how it is marked. Build and run with Tools/parity/tow.sh.
#include "BoatDef.h"
#include "Collision.h"
#include "TowMission.h"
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
	Vessel* tug = nullptr;
	Vessel* ship = nullptr;
	TestSea* sea = nullptr;
	const World* world = nullptr;
	std::vector<std::pair<int, std::string>> said;
	double tugImpact = 0, shipImpact = 0;
	int ticks = 0;

	Vessel* Boat(const char* id) override { return std::string(id) == "tug" ? tug : ship; }
	void Drive(const char*) override {}
	void Place(Vessel& b, double x, double z, double heading) override
	{
		b.throttleCmd = b.engine = b.steerCmd = b.steer = 0;
		b.systems.Reset();
		b.Place(x, z, heading);
		(&b == tug ? tugImpact : shipImpact) = 0;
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
	double Impact(const Vessel& v) override { return &v == tug ? tugImpact : shipImpact; }
	double DistanceToCoast(double x, double z, double r) override { return world->DistanceToCoast(x, z, r); }
};

int main(int argc, char** argv)
{
	ss::Vessel::classicHydro = true;  // the recorded runs were made with the browser's forces
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::vector<BoatDef> boats = LoadBoats(ReadJson(root + "/Content/Data/boats.json"));
	const Json ref = ReadJson(root + "/Tools/parity/reference-tow.json");
	const std::string bin = ReadText(root + "/Content/Data/bathy.bin");
	World world;
	// The browser's own coast (Tools/export/world.mjs): the game's has real shores spliced in.
	world.Load(ReadJson(root + "/Tools/parity/browser-world.json"), ReadJson(root + "/Content/Data/bathy.json"),
		reinterpret_cast<const unsigned char*>(bin.data()), bin.size());
	const BoatDef* tugDef = nullptr;
	const BoatDef* shipDef = nullptr;
	for (const BoatDef& b : boats)
	{
		if (b.id == "tug") tugDef = &b;
		if (b.id == "container") shipDef = &b;
	}

	// The columns of a row, and how close each must be.
	const char* names[] = {"tick", "tug x", "tug z", "tug heading", "roll", "tug sog", "impact", "ship x", "ship z",
		"ship heading", "ship sog", "ukc", "step", "spares", "tension", "length"};
	const double tol[] = {0, 0.1, 0.1, 0.2, 0.2, 0.02, 0.02, 0.1, 0.1, 0.1, 0.01, 0.05, 0, 0, 5000, 0.05};
	constexpr size_t kColumns = 16;
	double worst[kColumns] = {};
	int rowsChecked = 0, wordsChecked = 0;

	for (const char* each : {"robot", "snatch", "rolled", "girt", "ram", "drift", "aground"})
	{
		const std::string name = each;
		const Json& want = ref[each];
		TestSea sea;
		sea.depth = [&](double x, double z) { return world.ChartedDepth(x, z); };
		Vessel tug(*tugDef, sea), ship(*shipDef, sea);
		Harness h;
		h.sea = &sea;
		h.world = &world;
		h.tug = &tug;
		h.ship = &ship;
		TowMission mission;
		std::vector<const Segment*> near;
		size_t row = 0, readout = 0;
		mission.Start(h);

		const auto tick = [&] {
			sea.time += kTick;
			for (Vessel* v : {&tug, &ship})
			{
				v->neighbours.clear();
				v->neighbours.push_back((v == &tug ? ship : tug).AsNeighbour());
				v->Tick(kTick);
				world.ShoreNear(v->pos.x, v->pos.z, v->radius + 10, near);
				double& impact = v == &tug ? h.tugImpact : h.shipImpact;
				impact = std::max(impact * std::exp(-kTick * 1.5), CollideShore(*v, near));
			}
			const double hit = CollidePair(tug, ship);
			if (hit > 0)
			{
				h.tugImpact = std::max(h.tugImpact, hit);
				h.shipImpact = std::max(h.shipImpact, hit);
			}
			mission.Tick(kTick, h);
			h.ticks++;
			if (h.ticks % 120 == 0)
			{
				if (row >= want["rows"].Size()) return Fail(name + ": ran longer than the browser's");
				const Json& r = want["rows"].At(row++);
				double pitch = 0, roll = 0;
				tug.Attitude(pitch, roll);
				const Line* tl = mission.towline.get();
				const double got[kColumns] = {double(h.ticks), tug.pos.x, tug.pos.z, tug.Heading(), roll, tug.sog, h.tugImpact,
					ship.pos.x, ship.pos.z, ship.Heading(), ship.sog, ship.shallow.ukc, double(mission.step), double(mission.spares),
					tl ? tl->tension : -1, tl ? tl->length : -1};
				rowsChecked++;
				for (size_t c = 0; c < kColumns; c++)
				{
					double d = std::fabs(got[c] - r.At(c).Num());
					if (c == 3 || c == 9) d = std::fabs(Wrap180(got[c] - r.At(c).Num()));
					worst[c] = std::max(worst[c], d);
					if (d > tol[c] + 1e-5)
					{
						char text[160];
						std::snprintf(text, sizeof(text), "%s t=%.0f %s: %.4f (browser %.4f)", name.c_str(), h.ticks * kTick, names[c], got[c], r.At(c).Num());
						Fail(text);
					}
				}
			}
			if (h.ticks % 600 == 0 && readout < want["readouts"].Size())
			{
				Same(name + " reading at " + std::to_string(h.ticks / 60) + " s", mission.Readout(), want["readouts"].At(readout++).At(1).Str());
				wordsChecked++;
			}
		};

		const auto holdHeading = [](Vessel& v, double hdg, double gain) {
			const double err = std::fmod(v.Heading() - hdg + 540, 360.0) - 180;
			v.steerCmd = std::max(-1.0, std::min(1.0, -err / gain));
		};
		const auto running = [&] { return mission.status == MissionStatus::Running; };
		const auto lines = [&] { mission.LinesKey(h); };
		const auto underBow = [&] {
			const Vec3 fwd = Vec3(0, 0, -1).Rotated(ship.q);
			const Vec3 bow = mission.BowWorld();
			const double hookAft = -Fitting(tug, "hook").z;
			h.Place(tug, bow.x + fwd.x * (25 - hookAft), bow.z + fwd.z * (25 - hookAft), ship.Heading());
			tug.vel = ship.vel;
			tick();
		};
		const auto sail = [&](double seconds) {
			for (int i = 0; i < seconds / kTick && running(); i++) tick();
		};
		const int run40 = static_cast<int>(JsRound(40 * 60 / kTick));

		if (name == "drift")
		{
			lines();  // far too soon
			for (int i = 0; i < run40 + 600 && running(); i++) tick();
		}
		else if (name == "aground")
		{
			ship.pos.x -= 900;
			for (int i = 0; i < run40 + 600 && running(); i++) tick();
		}
		else if (name == "ram")
		{
			const double x = ship.pos.x + 260, z = ship.pos.z + 40;
			h.Place(tug, x, z, Bearing(ship.pos.x - x, ship.pos.z - z));
			for (int i = 0; i < 300 / kTick && running(); i++)
			{
				tug.throttleCmd = 1;
				holdHeading(tug, Bearing(ship.pos.x - tug.pos.x, ship.pos.z - tug.pos.z), 30);
				tick();
			}
		}
		else
		{
			for (int i = 0; i < 60 / kTick; i++) tick();
			underBow();
			lines();
			const double tow = Bearing(mission.anchorageX - ship.pos.x, mission.anchorageZ - ship.pos.z);
			const double ux = std::sin(Deg2Rad(tow)), uz = -std::cos(Deg2Rad(tow));
			if (name == "snatch")
			{
				for (int round = 0; round < 2; round++)
				{
					lines();  // already fast: not yet
					sail(80);
					mission.towline->length = mission.towline->Span() * 0.7;
					for (int i = 0; i < 30 / kTick && running() && mission.towline; i++) tick();
					sail(5);
					if (!running()) break;
					underBow();
					tug.vel.x += 3;
					lines();  // not matched
					tug.vel = ship.vel;
					lines();
				}
			}
			else if (name == "rolled")
			{
				sail(80);
				tug.vel.x += ux * 18;
				tug.vel.z += uz * 18;
				sail(90);
			}
			else if (name == "girt")
			{
				for (int i = 0; i < 200 / kTick && running(); i++)
				{
					tug.throttleCmd = i * kTick < 90 ? 0.25 : 1;
					holdHeading(tug, i * kTick < 90 ? tow : tow + 100, 20);
					tick();
				}
			}
			else
			{
				double thr = 0;
				bool early = false;
				for (int i = 0; i < run40 && running(); i++)
				{
					const std::string at = mission.Current() ? mission.Current()->id : "";
					Line* tl = mission.towline.get();
					const double togo = (mission.anchorageX - ship.pos.x) * ux + (mission.anchorageZ - ship.pos.z) * uz;
					if ((at == "tow" || at == "anchor") && tl)
					{
						holdHeading(tug, tow, 20);
						if (tl->winch.on) thr = 0.12;
						else
						{
							const double wanted = std::min(6 * kKnot, 0.85 + std::sqrt(2 * 0.0005 * std::max(togo, 0.0)));
							const double tonnes = tl->tension / 9.81e3;
							const double keep = std::max(0.0, std::min(1.0, 0.12 + (0.5 - tonnes) / 30));
							if (tl->Span() < tl->length) thr = std::min(thr, 0.2);
							thr = ship.sog < wanted ? std::min(1.0, thr + kTick / 60) : keep;
						}
						tug.throttleCmd = thr;
					}
					if (at == "slip")
					{
						if (!early)
						{
							early = true;
							lines();  // she still has way on
						}
						tug.throttleCmd = 0.15;
						holdHeading(tug, tow + 70, 20);
						if (ship.sog < 0.25 * kKnot) lines();
					}
					tick();
				}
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
	else std::printf("all towing checks passed\n");
	return failures ? 1 : 0;
}
