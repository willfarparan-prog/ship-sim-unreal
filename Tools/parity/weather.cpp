// Checks the C++ weather against the browser's recorded runs (the same seed
// must give the same wind, squalls, fog and forecasts along the same track),
// and measures what it costs. Build and run with Tools/parity/weather.sh.
#include "SimJson.h"
#include "Sky.h"
#include "Weather.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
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

static int failures = 0;
static double worst = 0;

// |a-b| relative to the scale of the numbers (and to `floor`).
static bool Close(double a, double b, double tol, double floor = 1e-3)
{
	const double err = std::fabs(a - b) / std::max(std::max(std::fabs(a), std::fabs(b)), floor);
	worst = std::max(worst, err);
	return err <= tol;
}

static void Check(bool ok, const char* what, const std::string& where, double a, double b)
{
	if (ok) return;
	if (failures < 25) std::printf("  MISMATCH %s at %s: C++ %.9g, browser %.9g\n", what, where.c_str(), a, b);
	failures++;
}

static double Inf(double v) { return v < 0 ? kInfinity : v; }

// The signed difference between two compass angles, degrees.
static double AngleTo360(double a, double b) { return std::fmod(std::fmod(a - b, 360) + 540, 360) - 180; }

int main(int argc, char** argv)
{
	const std::string root = argc > 1 ? argv[1] : ".";
	const Json ref = ReadJson(root + "/Tools/parity/reference-weather.json");

	std::printf("== The helpers\n");
	for (const Json& t : ref["fns"]["tile"].items)
		Check(Close(TileFor(t.At(0).Num(), t.At(1).Num()), t.At(2).Num(), 1e-9), "tile", "helper", TileFor(t.At(0).Num(), t.At(1).Num()), t.At(2).Num());
	for (const Json& t : ref["fns"]["heightScale"].items)
		Check(Close(HeightScaleFor(t.At(0).Num()), t.At(1).Num(), 1e-9), "heightScale", "helper", HeightScaleFor(t.At(0).Num()), t.At(1).Num());
	for (const Json& t : ref["fns"]["rainVis"].items)
	{
		const double v = RainVisibility(t.At(0).Num());
		const double r = Inf(t.At(1).Num());
		Check((std::isinf(v) && std::isinf(r)) || Close(v, r, 1e-9), "rainVis", "helper", v, r);
	}
	std::printf("  %s\n", failures ? "FAILED" : "ok");

	std::printf("== The sun, the moon and the light\n");
	{
		const int before = failures;
		for (const Json& k : ref["sky"].items)
		{
			char where[64];
			std::snprintf(where, sizeof where, "hour %.2f, cloud %.1f", k["hour"].Num(), k["clouds"].Num());
			const double hour = k["hour"].Num(), clouds = k["clouds"].Num();
			const Vec3 sun = SunDirection(hour), moon = MoonDirection(hour);
			const Vec3 pairs[2] = {sun, moon};
			const char* keys[2] = {"sun", "moon"};
			for (int j = 0; j < 2; j++)
			{
				const Json& r = k[keys[j]];
				Check(Close(pairs[j].x, r.At(0).Num(), 1e-9, 1e-6) && Close(pairs[j].y, r.At(1).Num(), 1e-9, 1e-6) && Close(pairs[j].z, r.At(2).Num(), 1e-9, 1e-6), keys[j], where, pairs[j].y, r.At(1).Num());
			}
			double rgb[3];
			SunColour(sun.y, rgb);
			for (int c = 0; c < 3; c++) Check(Close(rgb[c], k["rgb"].At(c).Num(), 1e-6, 1e-6), "sun colour", where, rgb[c], k["rgb"].At(c).Num());
			const double daylight = DaylightFor(sun.y, clouds);
			Check(Close(daylight, k["daylight"].Num(), 1e-9, 1e-6), "daylight", where, daylight, k["daylight"].Num());
			Check(Close(NightDark(sun.y), k["dark"].Num(), 1e-9, 1e-6), "dark", where, NightDark(sun.y), k["dark"].Num());
			Check(Close(MoonLight(moon.y, clouds), k["moonLight"].Num(), 1e-9, 1e-6), "moonLight", where, MoonLight(moon.y, clouds), k["moonLight"].Num());
			Check(Close(NightForLights(daylight, 30000), k["night"].Num(), 1e-9, 1e-6), "night", where, NightForLights(daylight, 30000), k["night"].Num());
			Check(Close(CloudDim(clouds), k["dim"].Num(), 1e-9, 1e-6), "dim", where, CloudDim(clouds), k["dim"].Num());
		}
		std::printf("  %zu hours and covers: %s\n", ref["sky"].Size(), failures == before ? "ok" : "FAILED");
	}

	double totalMs = 0;
	long totalSteps = 0, totalSamples = 0, totalCells = 0, forecasts = 0;
	for (const Json& run : ref["runs"].items)
	{
		const std::string story = run["story"].Str();
		const double dt = run["dt"].Num();
		const int seed = static_cast<int>(run["seed"].Num());
		const int hours = static_cast<int>(run["hours"].Num());
		char name[96];
		std::snprintf(name, sizeof name, "%s, seed %d, step %g s, %d h", story.c_str(), seed, dt, hours);
		std::printf("== %s\n", name);
		const int before = failures;

		Weather w(StoryIndex(story), run["startHour"].Num(), seed);
		Check(Close(w.tile, run["tile"].Num(), 1e-9), "tile", name, w.tile, run["tile"].Num());
		const long steps = std::lround((hours * 3600.0) / dt);
		const long every = std::lround(600 / dt);
		size_t si = 0, fi = 0;
		double fx = 0, fz = 0;
		double maxWind = 0, minVis = 1e9, maxRain = 0, maxSquall = 0;
		size_t maxCells = 0;
		const auto t0 = std::chrono::steady_clock::now();
		double spent = 0;
		for (long i = 1; i <= steps; i++)
		{
			fx += 8 * 0.514444 * dt;
			const auto a = std::chrono::steady_clock::now();
			w.Update(dt, &fx, &fz);
			spent += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - a).count();
			if (i % every) continue;
			if (si >= run["samples"].Size()) break;
			const Json& s = run["samples"].At(si++);
			char where[160];
			std::snprintf(where, sizeof where, "%s, t = %.0f s", name, w.time);
			Check(Close(w.time, s["t"].Num(), 1e-9), "time", where, w.time, s["t"].Num());
			Check(Close(w.Hour(), s["hour"].Num(), 1e-9), "hour", where, w.Hour(), s["hour"].Num());
			const auto cmp = [&](const char* label, const WxLocal& c, const Json& j) {
				const double v[7] = {c.windSpeed, c.windFrom, c.rain, c.clouds, c.squall, c.fogVis, c.visibility};
				static const char* names[7] = {"windSpeed", "windFrom", "rain", "clouds", "squall", "fogVis", "visibility"};
				for (int k = 0; k < 7; k++)
				{
					const double r = k == 5 ? Inf(j.At(k).Num()) : j.At(k).Num();
					const bool ok = (std::isinf(v[k]) && std::isinf(r)) || (k == 1 ? std::fabs(AngleTo360(v[k], r)) < 1e-4 : Close(v[k], r, 1e-6));
					char what[64];
					std::snprintf(what, sizeof what, "%s %s", label, names[k]);
					Check(ok, what, where, v[k], r);
				}
			};
			cmp("local", w.local, s["local"]);
			const Json& sea = s["sea"];
			Check(Close(w.sea.windSpeed, sea.At(0).Num(), 1e-6), "sea windSpeed", where, w.sea.windSpeed, sea.At(0).Num());
			Check(std::fabs(AngleTo360(w.sea.windFrom, sea.At(1).Num())) < 1e-4, "sea windFrom", where, w.sea.windFrom, sea.At(1).Num());
			Check(Close(w.sea.swellHeight, sea.At(2).Num(), 1e-6), "swellHeight", where, w.sea.swellHeight, sea.At(2).Num());
			Check(Close(w.sea.swellPeriod, sea.At(3).Num(), 1e-6), "swellPeriod", where, w.sea.swellPeriod, sea.At(3).Num());
			Check(std::fabs(AngleTo360(w.sea.swellFrom, sea.At(4).Num())) < 1e-4, "swellFrom", where, w.sea.swellFrom, sea.At(4).Num());
			static const double grid[4][2] = {{0, 0}, {3000, 0}, {0, -3000}, {-5000, 2000}};
			for (int g = 0; g < 4; g++)
			{
				WxLocal c;
				w.At(fx + grid[g][0], fz + grid[g][1], c);
				cmp("grid", c, s["grid"].At(g));
			}
			// The cells: the same number, the same ones, in the same places.
			const Json& cells = s["cells"];
			Check(cells.Size() == w.cells.size(), "cell count", where, static_cast<double>(w.cells.size()), static_cast<double>(cells.Size()));
			for (size_t c = 0; c < cells.Size() && c < w.cells.size(); c++)
			{
				const Json& j = cells.At(c);
				const WxCell& m = w.cells[c];
				Check(m.id == static_cast<int>(j.At(0).Num()), "cell id", where, m.id, j.At(0).Num());
				Check(Close(m.x, j.At(1).Num(), 1e-6, 100), "cell x", where, m.x, j.At(1).Num());
				Check(Close(m.z, j.At(2).Num(), 1e-6, 100), "cell z", where, m.z, j.At(2).Num());
				Check(Close(m.r, j.At(3).Num(), 1e-9), "cell r", where, m.r, j.At(3).Num());
				Check(Close(m.rain, j.At(4).Num(), 1e-9), "cell rain", where, m.rain, j.At(4).Num());
				Check(Close(m.gust, j.At(5).Num(), 1e-9), "cell gust", where, m.gust, j.At(5).Num());
				Check(Close(m.I, j.At(8).Num(), 1e-6), "cell I", where, m.I, j.At(8).Num());
			}
			totalCells += static_cast<long>(w.cells.size());
			maxCells = std::max(maxCells, w.cells.size());
			maxWind = std::max(maxWind, w.local.windSpeed / 0.514444);
			minVis = std::min(minVis, w.local.visibility);
			maxRain = std::max(maxRain, w.local.rain);
			maxSquall = std::max(maxSquall, w.local.squall);
			totalSamples++;
			if (si % 6 == 1 && fi < run["forecasts"].Size())
			{
				const Json& f = run["forecasts"].At(fi++);
				const std::string mine = w.Forecast();
				const bool ok = mine == f["text"].Str();
				if (!ok && failures < 25) std::printf("  FORECAST differs at t = %.0f s\n    C++: %s\n    JS : %s\n", w.time, mine.c_str(), f["text"].Str().c_str());
				if (!ok) failures++;
				forecasts++;
			}
		}
		totalMs += spent;
		totalSteps += steps;
		(void)t0;
		std::printf("  %zu samples; peak wind %.0f kt, worst visibility %.0f m, heaviest rain %.0f mm/h, strongest squall %.2f, up to %zu cells at once: %s\n", si, maxWind,
		            minVis, maxRain, maxSquall, maxCells, failures == before ? "ok" : "FAILED");
		if (si != run["samples"].Size())
		{
			std::printf("  FAILED: %zu samples, the browser recorded %zu\n", si, run["samples"].Size());
			failures++;
		}
	}

	std::printf("== What it costs\n");
	std::printf("  %ld updates, %.3f ms in all: %.4f ms an update (a frame at 60 Hz is 16.7 ms)\n", totalSteps, totalMs, totalMs / static_cast<double>(totalSteps));
	// A frame's worth of calls: the weather at a boat, 60 times a second, each of 60 boats.
	{
		Weather w(1, 9.5, 3);
		double fx = 0, fz = 0;
		for (int i = 0; i < 20000; i++) w.Update(1, &fx, &fz);
		WxLocal c;
		const auto a = std::chrono::steady_clock::now();
		double sink = 0;
		for (int i = 0; i < 60000; i++)
		{
			w.At(i * 7.0, i * 3.0, c);
			sink += c.visibility;
		}
		const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - a).count();
		std::printf("  60000 point queries with %zu cells about: %.3f ms (%.5f ms each)%s\n", w.cells.size(), ms, ms / 60000, sink < 0 ? "!" : "");
	}
	std::printf("  worst relative difference seen: %.2e\n", worst);
	std::printf("\n%d forecasts and %ld samples compared. ", static_cast<int>(forecasts), totalSamples);
	std::printf("%s\n", failures ? "FAILED" : "All checks passed.");
	(void)totalCells;
	return failures ? 1 : 0;
}
