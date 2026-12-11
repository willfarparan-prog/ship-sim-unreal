// Checks the C++ sim against the browser's recorded runs, outside Unreal.
// Build and run with Tools/parity/run.sh.
#include "BoatDef.h"
#include "Sea.h"
#include "Vessel.h"

#include <cstdio>
#include <fstream>
#include <functional>
#include <sstream>

using namespace ss;

static Json ReadJson(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	Json j;
	if (!in || !Json::Parse(buf.str(), j))
	{
		std::fprintf(stderr, "could not read %s\n", path.c_str());
		std::exit(2);
	}
	return j;
}

static const char* kColumns[] = {"t", "x", "z", "y", "heading", "pitch", "roll", "knots", "deck", "ground"};
// The browser's own tolerances (scripts/reference.mjs); the last two are extra.
static const double kTol[] = {1e-6, 0.01, 0.01, 0.005, 0.01, 0.01, 0.01, 0.005, 0.05, 2.0};

struct Worst
{
	double diff[10] = {};
	int failures = 0;
	void Check(const char* run, const std::vector<double>& got, const Json& want)
	{
		for (size_t c = 1; c < got.size(); c++)
		{
			double d = std::fabs(got[c] - want.At(c).Num());
			if (c == 4) d = std::fabs(Wrap180(got[c] - want.At(c).Num()));
			diff[c] = std::max(diff[c], d);
			if (d > kTol[c] && failures++ < 8)
				std::printf("  %s t=%g %s: %.4f (browser %.4f)\n", run, got[0], kColumns[c], got[c], want.At(c).Num());
		}
	}
};

static std::vector<double> Row(double t, const Vessel& v)
{
	double pitch = 0, roll = 0;
	v.Attitude(pitch, roll);
	return {t, v.pos.x, v.pos.z, v.pos.y, v.Heading(), pitch, roll, v.speed / kKnot};
}

struct Scenario
{
	std::string id;
	double seconds;
	std::function<void(TestSea&, const BoatDef&)> sea;
	std::function<void(int, Vessel&)> helm;  // i = tick number, from 1
	bool hasWaypoint = false;
};

int main(int argc, char** argv)
{
	ss::Vessel::classicHydro = true;  // the recorded runs were made with the browser's forces
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::vector<BoatDef> boats = LoadBoats(ReadJson(root + "/Content/Data/boats.json"));
	const Json extra = ReadJson(root + "/Tools/parity/reference-extra.json");
	const Waypoint wp{600, -900};
	int failed = 0;

	const auto still = [](TestSea&, const BoatDef&) {};
	const std::vector<Scenario> reference = {
		{"full-ahead", 90, still, [](int, Vessel& v) { v.throttleCmd = 1; }},
		{"turn", 120, still, [](int i, Vessel& v) { v.throttleCmd = 1; v.steerCmd = (i * kTick - kTick) >= 40 ? 1 : 0; }},
		{"crash-stop", 120, still, [](int i, Vessel& v) { v.throttleCmd = (i * kTick - kTick) < 60 ? 1 : -1; }},
		{"head-sea", 40, [](TestSea& s, const BoatDef&) { s.AddWave(2, 6, 180); }, [](int, Vessel& v) { v.throttleCmd = 0.5; }},
		{"beam-sea", 40, [](TestSea& s, const BoatDef&) { s.AddWave(2, 8, 270); }, [](int, Vessel& v) { v.throttleCmd = 0; }},
		{"beam-wind", 60, [](TestSea& s, const BoatDef&) { s.windSpeed = 30 * 0.514444; s.windFrom = 90; }, [](int, Vessel& v) { v.throttleCmd = 0; }},
	};
	const std::vector<Scenario> extras = {
		{"shoal", 150,
		 [](TestSea& s, const BoatDef& d) {
			 const double L = d.L, T = d.T;
			 s.depth = [L, T](double, double z) { return z > -L ? 3 * T : std::max(0.5 * T, 3 * T + (z + L) * 0.04); };
		 },
		 [](int, Vessel& v) { v.throttleCmd = 1; }},
		{"bank", 90,
		 [](TestSea& s, const BoatDef& d) {
			 const double B = d.B, T = d.T;
			 s.depth = [B, T](double x, double) { return x > 1.5 * B ? 0.4 * T : 1.6 * T; };
		 },
		 [](int, Vessel& v) { v.throttleCmd = 0.5; }},
		{"autopilot", 150,
		 [](TestSea& s, const BoatDef&) { s.currentX = 0.8; s.currentZ = -0.4; s.windSpeed = 15 * kKnot; s.windFrom = 45; },
		 [&wp](int i, Vessel& v) {
			 if (i == 1) { v.systems.SetOrder(v, 9); v.systems.SetAutopilot(v, ApMode::Nav, &wp); }
		 },
		 true},
		{"anchor", 150,
		 [](TestSea& s, const BoatDef&) {
			 s.depth = [](double, double) { return 15.0; };
			 s.windSpeed = 25 * kKnot; s.windFrom = 0; s.currentX = 0.5; s.currentZ = 0.2;
		 },
		 [](int i, Vessel& v) { if (i == 60 || i == 5400) v.systems.ToggleAnchor(v); }},
		{"engines", 60, still,
		 [](int i, Vessel& v) {
			 v.systems.thrusterCmd = i <= 1800 ? 1 : 0;
			 v.throttleCmd = i <= 1200 ? 0.2 : 0.5;
			 if (i == 1200 || i == 2400) v.systems.ToggleEngine(0);
		 }},
		{"heavy-sea", 60,
		 [](TestSea& s, const BoatDef&) {
			 s.AddWave(5, 9, 180); s.AddWave(3, 7, 250, 1);
			 s.windSpeed = 35 * kKnot; s.windFrom = 20;
		 },
		 [](int, Vessel& v) { v.throttleCmd = 0.4; }},
		{"passing", 60,
		 [](TestSea& s, const BoatDef& d) { const double T = d.T; s.depth = [T](double, double) { return 1.5 * T; }; },
		 [](int i, Vessel& v) {
			 v.throttleCmd = 0.3;
			 Neighbour o;
			 o.pos = Vec3(2 * v.def->B, 0, v.def->L - 3 * i * kTick);
			 o.vel = Vec3(0, 0, -3);
			 o.speed = 3;
			 o.L = v.def->L;
			 o.B = v.def->B;
			 v.neighbours = {o};
		 }},
	};

	for (const BoatDef& boat : boats)
	{
		const Json ref = ReadJson(root + "/Tools/parity/reference/" + boat.id + ".json");
		std::printf("%s\n", boat.id.c_str());
		Worst worst;

		// The numbers worked out from the hull.
		{
			TestSea sea;
			Vessel v(boat, sea);
			const Json& d = ref["derived"];
			const auto check = [&](const char* name, double got, double want) {
				if (std::fabs(got - want) > std::max(1e-3, std::fabs(want) * 1e-9))
				{
					std::printf("  derived %s: %.4f (browser %.4f)\n", name, got, want);
					worst.failures++;
				}
			};
			check("mass", v.mass, d["massKg"].Num());
			check("cg.y", v.cg.y, d["cg"].At(1).Num());
			check("cg.z", v.cg.z, d["cg"].At(2).Num());
			check("Ix", v.I.x, d["inertia"].At(0).Num());
			check("Iy", v.I.y, d["inertia"].At(1).Num());
			check("Iz", v.I.z, d["inertia"].At(2).Num());
			check("pillars", v.pillars.size(), d["pillars"].Num());
			check("windSide", v.windSide, d["windSide"].Num());
			check("windFront", v.windFront, d["windFront"].Num());
			check("windCE.y", v.windCE.y, d["windCE"].At(1).Num());
			check("windCE.z", v.windCE.z, d["windCE"].At(2).Num());
			check("kU", v.kU, d["kU"].Num());
			check("kV", v.kV, d["kV"].Num());
			check("cV", v.cV, d["cV"].Num());
			check("cR", v.cR, d["cR"].Num());
			check("kR2", v.kR2, d["kR2"].Num());
		}

		const auto run = [&](const Scenario& sc, const Json& rows, bool isExtra) {
			TestSea sea;
			sc.sea(sea, boat);
			Vessel v(boat, sea);
			v.Place(0, 0, 0);
			const int ticks = static_cast<int>(JsRound(sc.seconds / kTick));
			const double every = isExtra ? 1.0 : ref["runs"][sc.id.c_str()]["every"].Num(1);
			const int each = static_cast<int>(JsRound(every / kTick));
			size_t row = isExtra ? 0 : 1;
			if (!isExtra) worst.Check(sc.id.c_str(), Row(0, v), rows.At(0));
			for (int i = 1; i <= ticks; i++)
			{
				sc.helm(i, v);
				sea.time = i * kTick;
				v.Tick(kTick, sc.hasWaypoint ? &wp : nullptr);
				if (i % each == 0)
				{
					std::vector<double> got = Row(i * kTick, v);
					if (isExtra)
					{
						got[0] = i / 60;
						got.push_back(v.deckWater.volume);
						got.push_back(v.shallow.groundN / 1000);
					}
					worst.Check(sc.id.c_str(), got, rows.At(row++));
				}
			}
			if (row != rows.Size())
			{
				std::printf("  %s: %zu rows, browser has %zu\n", sc.id.c_str(), row, rows.Size());
				worst.failures++;
			}
		};
		for (const Scenario& sc : reference) run(sc, ref["runs"][sc.id.c_str()]["rows"], false);
		for (const Scenario& sc : extras) run(sc, extra[boat.id.c_str()][sc.id.c_str()], true);

		std::printf("  %s  largest difference: x %.4f m, z %.4f m, y %.4f m, heading %.4f, pitch %.4f, roll %.4f deg, speed %.4f kt, deck %.3f m3, ground %.2f kN\n",
		            worst.failures ? "FAIL" : "ok  ", worst.diff[1], worst.diff[2], worst.diff[3], worst.diff[4], worst.diff[5], worst.diff[6], worst.diff[7],
		            worst.diff[8], worst.diff[9]);
		if (worst.failures) failed++;
	}
	std::printf(failed ? "\n%d boat(s) differ\n" : "\nall boats match the browser sim\n", failed);
	return failed ? 1 : 0;
}
