// Checks the C++ traffic against the browser's recorded runs (the same
// seeded random numbers must give the same ships doing the same things),
// then sails busy seas headless: nobody aground, nobody hit, and what it
// costs. Build and run with Tools/parity/traffic.sh.
#include "BoatDef.h"
#include "Traffic.h"
#include "Vessel.h"
#include "WaveSea.h"
#include "World.h"

#include <chrono>
#include <cstdio>
#include <fstream>
#include <set>
#include <sstream>

using namespace ss;

static std::string ReadFile(const std::string& path)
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
	if (!Json::Parse(ReadFile(path), j))
	{
		std::fprintf(stderr, "bad JSON in %s\n", path.c_str());
		std::exit(2);
	}
	return j;
}

static int bad = 0;
static void Check(bool ok, const std::string& text)
{
	std::printf("   %s %s\n", ok ? "ok  " : "FAIL", text.c_str());
	if (!ok) bad++;
}

static long long seed = 7;
static double Random()
{
	seed = (seed * 16807) % 2147483647;
	return seed / 2147483647.0;
}

/** How far apart the C++ and the browser are on one ship: metres, degrees. */
struct Diff
{
	double pos = 0, hdg = 0, speed = 0;
	void Take(const TrafficShip& s, const Json& want, size_t at)
	{
		pos = std::max(pos, std::hypot(s.x - want.At(at).Num(), s.z - want.At(at + 1).Num()));
		hdg = std::max(hdg, std::fabs(AngleTo(s.heading, want.At(at + 2).Num())));
		speed = std::max(speed, std::fabs(s.speed - want.At(at + 3).Num()));
	}
	bool Ok() const { return pos < 0.5 && hdg < 0.05 && speed < 0.01; }
	std::string Text() const
	{
		char buf[96];
		std::snprintf(buf, sizeof buf, "worst %.4f m, %.4f deg, %.5f m/s", pos, hdg, speed);
		return buf;
	}
};

static TrafficShip& PlaceShip(Traffic& tr, const Json& o)
{
	TrafficAdd a;
	a.type = TrafficTypeIndex(o["type"].Str());
	a.x = o["x"].Num();
	a.z = o["z"].Num();
	a.hdg = o["hdg"].Num();
	a.kts = o["kts"].Num();
	a.speed = a.kts * kKnot;
	a.ignoreRules = o["ignoreRules"].Truthy();
	const double h = a.hdg * kPi / 180;
	a.path = {{a.x, a.z}, {a.x + std::sin(h) * 40000, a.z - std::cos(h) * 40000}};
	TrafficShip& s = tr.Add(a);
	if (o["stopped"].Truthy())
	{
		s.speed = s.cruise = 0;
		s.path.clear();
		s.cmdSpeed = 0;
		s.ignoreRules = true;
	}
	return s;
}

static bool Overlap(const TrafficShip& a, const Segment& b)
{
	const Segment h = Traffic::Hull(a);
	double best = 1e30;
	for (int i = 0; i <= 40; i++)
	{
		const double t = i / 40.0, px = h.ax + (h.bx - h.ax) * t, pz = h.az + (h.bz - h.az) * t;
		const double dx = b.bx - b.ax, dz = b.bz - b.az, l2 = dx * dx + dz * dz;
		const double u = l2 > 0 ? Clamp(((px - b.ax) * dx + (pz - b.az) * dz) / l2, 0, 1) : 0;
		best = std::min(best, std::hypot(b.ax + dx * u - px, b.az + dz * u - pz));
	}
	return best - h.r - b.r < 0;
}

int main(int argc, char** argv)
{
	ss::Vessel::classicHydro = true;  // the recorded runs were made with the browser's forces
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::string data = root + "/Content/Data/";
	// The browser's runs are played on the browser's own coast (Tools/export/world.mjs);
	// the seas with nothing to match, further down, on the game's, with its real shores.
	World world, browserWorld;
	{
		const std::string bin = ReadFile(data + "bathy.bin");
		const Json bathy = ReadJson(data + "bathy.json");
		const unsigned char* grid = reinterpret_cast<const unsigned char*>(bin.data());
		world.Load(ReadJson(data + "world.json"), bathy, grid, bin.size());
		browserWorld.Load(ReadJson(root + "/Tools/parity/browser-world.json"), bathy, grid, bin.size());
		browserWorld.beachBeds = false;  // the browser has no beach under water
	}
	const std::vector<Route> routes = LoadRoutes(ReadJson(data + "traffic.json"));
	const Json ref = ReadJson(root + "/Tools/parity/reference-traffic.json");

	const auto envOf = [](const World& w) {
		TrafficEnv e;
		e.isClear = [&w](double x, double z, double r) { return !w.IsLand(x, z) && w.DistanceToCoast(x, z, r) >= r; };
		e.depth = [&w](double x, double z) { return w.ChartedDepth(x, z); };
		return e;
	};
	TrafficEnv env = envOf(browserWorld);

	std::printf("== The rule encounters, against the browser's\n");
	const Json& duels = ref["duels"];
	for (size_t d = 0; d < duels.Size(); d++)
	{
		const Json& duel = duels.At(d);
		Traffic tr;
		tr.random = Random;
		tr.env.isClear = [](double, double, double) { return true; };
		tr.env.depth = [](double, double) { return 1000.0; };
		tr.count = 0;
		TrafficShip& A = PlaceShip(tr, duel["a"]);
		TrafficShip& B = PlaceShip(tr, duel["b"]);
		Diff diff;
		size_t sample = 0, signal = 0;
		bool same = A.name == duel["names"].At(0).Str() && B.name == duel["names"].At(1).Str();
		for (int i = 0; i < 6000; i++)
		{
			tr.Update(0.5, nullptr, {});
			for (const TrafficEvent& e : tr.events)
			{
				const Json& want = duel["signals"].At(signal++);
				if (e.text != want.At(2).Str() || i != static_cast<int>(want.At(0).Num()) || (e.shipId == A.id ? 0 : 1) != static_cast<int>(want.At(1).Num())) same = false;
			}
			tr.events.clear();
			if (i % 120 == 119)
			{
				const Json& want = duel["samples"].At(sample++);
				diff.Take(A, want, 0);
				diff.Take(B, want, 4);
			}
		}
		same = same && signal == duel["signals"].Size();
		Check(same && diff.Ok(), duel["name"].Str() + ": " + std::to_string(signal) + " signals, " + diff.Text());
	}

	std::printf("== Busy seas, against the browser's\n");
	const Json& runs = ref["runs"];
	for (size_t r = 0; r < runs.Size(); r++)
	{
		const Json& run = runs.At(r);
		seed = 11;
		Traffic tr;
		tr.random = Random;
		tr.env = env;
		tr.SetRoutes(routes);
		tr.SetCount(kDensityShips[3]);
		const Pt focus{run["focus"]["x"].Num(), run["focus"]["z"].Num()};
		const std::vector<TrafficTarget> you = {{-1, {focus.x, focus.z, 0, 0, 90, NavStatus::Power}, 50, 10, "you"}};
		const int frames = static_cast<int>(run["minutes"].Num()) * 60 * 30;
		size_t sample = 0;
		int events = 0, firstOff = -1;
		Diff diff;
		for (int i = 1; i <= frames; i++)
		{
			tr.Update(1.0 / 30, &focus, you);
			events += static_cast<int>(tr.events.size());
			tr.events.clear();
			if (i % 900 != 0) continue;
			const Json& want = run["samples"].At(sample++);
			bool same = tr.ships.size() == want["ships"].Size() && events == static_cast<int>(want["events"].Num());
			for (size_t k = 0; same && k < tr.ships.size(); k++)
			{
				const Json& w = want["ships"].At(k);
				const TrafficShip& s = *tr.ships[k];
				same = s.id == static_cast<int>(w.At(0).Num()) && w.At(1).Str() == s.T->id && w.At(2).Str() == s.name;
				if (same) diff.Take(s, w, 3);
			}
			if ((!same || !diff.Ok()) && firstOff < 0) firstOff = static_cast<int>(sample);
		}
		std::string text = run["name"].Str() + ", " + std::to_string(static_cast<int>(run["minutes"].Num())) + " min: " + std::to_string(events) + " signals, " + diff.Text();
		if (firstOff >= 0) text += ", parts company at sample " + std::to_string(firstOff);
		Check(firstOff < 0, text);
	}

	std::printf("== The advice on the bridge, against the browser's\n");
	{
		static const char* kKinds[] = {"none", "head-on", "crossing", "overtaking", "overtaken", "status"};
		static const char* kRoles[] = {"none", "give-way", "stand-on", "both"};
		const Json& meetings = ref["meetings"];
		int steps = 0, kept = 0, off = 0;
		for (size_t m = 0; m < meetings.Size(); m++)
		{
			const double hdg = meetings.At(m)["hdg"].Num();
			const Json& list = meetings.At(m)["steps"];
			HeldEncounter held;
			bool had = false;
			for (size_t i = 0; i < list.Size(); i++)
			{
				const Json& o = list.At(i)["own"];
				const Json& t = list.At(i)["tgt"];
				const Mover own{o.At(0).Num(), o.At(1).Num(), o.At(2).Num(), o.At(3).Num(), 0, NavStatus::Power};
				const Mover tgt{t.At(0).Num(), t.At(1).Num(), t.At(2).Num(), t.At(3).Num(), hdg, NavStatus::Power};
				had = HoldEncounter(held, had, own, tgt, EncounterOf(own, tgt));
				const Json& want = list.At(i)["held"];
				const bool same = had ? !want.IsNull() && want.At(0).Str() == kKinds[static_cast<int>(held.e.kind)]
						&& want.At(1).Str() == kRoles[static_cast<int>(held.e.role)] && static_cast<int>(want.At(2).Num()) == held.state
					: want.IsNull();
				steps++;
				if (had) kept++;
				if (!same) off++;
			}
		}
		Check(off == 0 && kept > 500, std::to_string(meetings.Size()) + " meetings, " + std::to_string(steps) + " looks, " + std::to_string(kept)
			+ " with a judgement kept, " + std::to_string(off) + " unlike the browser's");
	}

	std::printf("== Busy seas, on their own\n");
	env = envOf(world);
	const auto busy = [&](const char* name, double x, double z, int minutes, long long s0) {
		seed = s0;
		Traffic tr;
		tr.random = Random;
		tr.env = env;
		tr.SetRoutes(routes);
		tr.SetCount(kDensityShips[3]);
		const Pt focus{x, z};
		const std::vector<TrafficTarget> you = {{-1, {x, z, 0, 0, 90, NavStatus::Power}, 50, 10, "you"}};
		const Segment mine{x - 20, z, x + 20, z, 5, x - 25, x + 25, z - 5, z + 5};
		double total = 0, worst = 0;
		int frames = 0, aground = 0, overlaps = 0, hitYou = 0;
		std::set<int> seen;
		for (int i = 1; i <= minutes * 60 * 30; i++)
		{
			const auto t0 = std::chrono::steady_clock::now();
			tr.Update(1.0 / 30, &focus, you);
			const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
			total += ms;
			worst = std::max(worst, ms);
			frames++;
			tr.events.clear();
			if (i % 30 != 0) continue;
			for (size_t a = 0; a < tr.ships.size(); a++)
			{
				const TrafficShip& s = *tr.ships[a];
				seen.insert(s.id);
				if (world.IsLand(s.x, s.z)) aground++;
				if (Overlap(s, mine)) hitYou++;
				for (size_t b = a + 1; b < tr.ships.size(); b++)
					if (Overlap(s, Traffic::Hull(*tr.ships[b]))) overlaps++;
			}
		}
		char buf[200];
		std::snprintf(buf, sizeof buf, "%s, %d min: %zu ships passed through; %d aground, %d overlaps, %d on you; %.4f ms a frame, %.2f ms at worst", name, minutes,
			seen.size(), aground, overlaps, hitYou, total / frames, worst);
		Check(aground == 0 && overlaps == 0 && hitYou == 0 && total / frames < 0.5, buf);
	};
	// project(25.7628, -80.09) and (25.12, -77.36), from the reference runs.
	busy("Off Government Cut", runs.At(0)["focus"]["x"].Num(), runs.At(0)["focus"]["z"].Num(), 60, 7);
	busy("Off Nassau", runs.At(1)["focus"]["x"].Num(), runs.At(1)["focus"]["z"].Num(), 30, 99);

	std::printf("== Hitting and being hit\n");
	{
		const std::vector<BoatDef> boats = LoadBoats(ReadJson(data + "boats.json"));
		for (const BoatDef& def : boats)
		{
			WaveSea sea;
			sea.windKts = 0;
			sea.heightScale = 0;
			sea.swellHeight = 0;
			sea.Build();
			Vessel v(def, sea);
			v.Place(0, 0, 0);
			Traffic tr;
			tr.random = Random;
			tr.env.isClear = [](double, double, double) { return true; };
			tr.count = 0;
			TrafficAdd a;  // a tanker steaming at you from the east
			a.type = TrafficTypeIndex("tanker");
			a.x = 400;
			a.z = 0;
			a.hdg = 270;
			a.kts = 8;
			a.ignoreRules = true;
			const TrafficShip& s = tr.Add(a);
			double hardest = 0, top = 0;
			bool struck = false, fine = true;
			for (int i = 1; i <= 120 * 60; i++)
			{
				sea.time = i * kTick;
				v.Tick(kTick);
				hardest = std::max(hardest, CollideTraffic(v, tr, -1, def.name));
				tr.Update(kTick, nullptr, {});
				for (const TrafficEvent& e : tr.events) struck = struck || e.kind == TrafficEvent::Kind::Contact;
				tr.events.clear();
				top = std::max(top, std::hypot(v.vel.x, v.vel.z));
				fine = fine && std::isfinite(v.pos.x + v.pos.z + v.vel.x) && std::isfinite(s.x + s.z);
			}
			char buf[200];
			std::snprintf(buf, sizeof buf, "%-9s hit at %.1f m/s, thrown to %.1f m/s at most; the tanker %s and ends %.0f m along", def.id.c_str(), hardest, top,
				struck ? "stopped her engines" : "did not notice", 400 - s.x);
			Check(fine && hardest > 0.2 && struck && top < 12, buf);
		}
	}

	std::printf(bad ? "\n%d check(s) failed\n" : "\nAll checks passed\n", bad);
	return bad ? 1 : 0;
}
