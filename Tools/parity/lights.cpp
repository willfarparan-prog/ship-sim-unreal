// Checks the C++ navigation and buoy lights against what the browser draws in
// the same cases, then that the boats' lamps obey the arcs from every bearing. Build and run with Tools/parity/lights.sh.
#include "NavLights.h"
#include "Vessel.h"
#include "SimJson.h"

#include <cmath>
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

static int failures = 0;

static void Fail(const char* what, const std::string& where, double a, double b)
{
	if (failures < 25) std::printf("  MISMATCH %s at %s: C++ %.7g, expected %.7g\n", what, where.c_str(), a, b);
	failures++;
}

static Vec3 V3(const Json& a) { return {a.At(0).Num(), a.At(1).Num(), a.At(2).Num()}; }

// The browser keeps its glows in 32 bit floats.
static size_t Compare(const std::vector<Glow>& got, const Json& want, const std::string& where)
{
	if (got.size() != want.Size()) Fail("number of glows", where, double(got.size()), double(want.Size()));
	for (size_t i = 0; i < got.size() && i < want.Size(); i++)
	{
		const Json& w = want.At(i);
		const double a[6] = {got[i].pos.x, got[i].pos.y, got[i].pos.z, got[i].r, got[i].g, got[i].b};
		for (int k = 0; k < 6; k++)
			if (std::fabs(a[k] - w.At(k).Num()) > (k < 3 ? 2e-3 : 2e-6)) Fail(k < 3 ? "position" : "colour", where, a[k], w.At(k).Num());
	}
	return want.Size();
}

int main(int argc, char** argv)
{
	ss::Vessel::classicHydro = true;  // the recorded runs were made with the browser's forces
	const std::string root = argc > 1 ? argv[1] : ".";
	Json ref;
	if (!Json::Parse(ReadText(root + "/Tools/parity/reference-lights.json"), ref)) return 2;
	NavLightData data;
	if (!data.Load(ReadText(root + "/Content/Data/lights.json")))
	{
		std::printf("FAILED: Content/Data/lights.json did not load\n");
		return 1;
	}

	std::vector<Glow> out;
	size_t total = 0;

	int before = failures;
	for (size_t n = 0; n < ref["fleet"].Size(); n++)
	{
		const Json& c = ref["fleet"].At(n);
		const Json& q = c["q"];
		out.clear();
		FleetGlows(data.boats[c["id"].Str()], V3(c["pos"]), Quat(q.At(0).Num(), q.At(1).Num(), q.At(2).Num(), q.At(3).Num()),
			c["L"].Num(), c["anchored"].Truthy(), V3(c["eye"]), c["night"].Num(), c["vis"].Num(), out);
		total += Compare(out, c["glows"], "your boats, case " + std::to_string(n));
	}
	std::printf("== Your boats: %zu cases: %s\n", ref["fleet"].Size(), failures == before ? "ok" : "FAILED");

	before = failures;
	for (size_t n = 0; n < ref["traffic"].Size(); n++)
	{
		const Json& c = ref["traffic"].At(n);
		const int type = TrafficTypeIndex(c["type"].Str());
		out.clear();
		TrafficGlows(data.traffic[type], c["x"].Num(), c["y"].Num(), c["z"].Num(), c["heading"].Num(), V3(c["eye"]), c["night"].Num(), c["vis"].Num(), out);
		total += Compare(out, c["glows"], "traffic, case " + std::to_string(n));
	}
	std::printf("== Traffic: %zu cases: %s\n", ref["traffic"].Size(), failures == before ? "ok" : "FAILED");

	before = failures;
	for (size_t n = 0; n < ref["buoys"].Size(); n++)
	{
		const Json& c = ref["buoys"].At(n);
		const std::string where = "buoys, step " + std::to_string(n);
		out.clear();
		for (size_t i = 0; i < c["spots"].Size(); i++)
		{
			const Json& s = c["spots"].At(i);
			const std::string type = s["type"].Str();
			const bool lit = BuoyNight(c["night"].Num(), c["vis"].Num()) > 0.05 && BuoyFlashing(type, int(i), c["time"].Num());
			if (lit != c["lit"].At(i).Truthy()) Fail("flash", where, lit, c["lit"].At(i).Truthy());
			if (lit) BuoyGlow(type, Vec3(s["x"].Num(), -0.3 + BuoyLampHeight(type), s["z"].Num()), V3(c["eye"]), c["night"].Num(), c["vis"].Num(), out);
		}
		total += Compare(out, c["glows"], where);
	}
	std::printf("== Buoys: %zu steps: %s\n", ref["buoys"].Size(), failures == before ? "ok" : "FAILED");

	// The lamps all round each boat under way: a white light from every
	// bearing, green from ahead to 112.5 to starboard, red the same to port.
	std::printf("== Your boats from every bearing\n");
	for (const auto& [id, list] : data.boats)
	{
		before = failures;
		for (int deg = 0; deg < 360; deg++)
		{
			const double b = Deg2Rad(deg + 0.25);
			out.clear();
			FleetGlows(list, Vec3(), Quat(), 100, false, Vec3(std::sin(b) * 400, 10, -std::cos(b) * 400), 1, 30000, out);
			int white = 0, red = 0, green = 0;
			for (const Glow& g : out) (g.g > g.r ? green : g.b > 0.5 * g.r ? white : red)++;
			const double rel = deg + 0.25;
			if (white < 1) Fail("white lights", id + " at " + std::to_string(deg), white, 1);
			if ((green > 0) != (rel <= 112.5)) Fail("green", id + " at " + std::to_string(deg), green, rel <= 112.5);
			if ((red > 0) != (rel >= 247.5)) Fail("red", id + " at " + std::to_string(deg), red, rel >= 247.5);
		}
		std::printf("  %-10s %zu lamps: %s\n", id.c_str(), list.size(), failures == before ? "ok" : "FAILED");
	}

	if (failures)
	{
		std::printf("\n%d checks FAILED.\n", failures);
		return 1;
	}
	std::printf("\n%zu glows compared. All checks passed.\n", total);
	return 0;
}
