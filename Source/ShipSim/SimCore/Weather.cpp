#include "Weather.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace ss
{
namespace
{
constexpr double KT = 0.514444;
constexpr double D2R = 3.14159265358979323846 / 180.0;
constexpr double G = 9.81;
constexpr double kPiW = 3.14159265358979323846;

double Smooth(double t) { return t * t * (3 - 2 * t); }
double Clamp(double x, double a, double b) { return std::min(std::max(x, a), b); }
double Wrap360(double a) { return std::fmod(std::fmod(a, 360) + 360, 360); }
double AngleTo(double a, double b) { return std::fmod(std::fmod(a - b, 360) + 540, 360) - 180; }

const Story kStories[kStoryCount] = {
	{"trades", "Trade wind",
	 "The usual Miami weather: 15 knots from the east-southeast, fresher in the afternoon, and a passing shower now and then.",
	 {{0, {{kWind, 15}, {kFrom, 110}, {kClouds, 0.3}, {kSwell, 1.2}, {kPeriod, 10}, {kSwellFrom, 85}, {kHaze, 22000}, {kFog, 0}, {kShowers, 0.7}, {kSquall, 0.45}}}},
	 2.5,
	 -1},
	{"front", "Cold front",
	 "A winter cold front: the wind backs south and freshens ahead of it, a squall line comes through about five hours in, then the wind veers north-west and "
	 "blows hard behind it, with a short steep sea against the Gulf Stream. Clearing later.",
	 {{0, {{kWind, 12}, {kFrom, 135}, {kClouds, 0.25}, {kSwell, 1.0}, {kPeriod, 9}, {kSwellFrom, 90}, {kHaze, 18000}, {kFog, 0}, {kShowers, 0.15}, {kSquall, 0.4}}},
	  {2, {{kWind, 16}, {kFrom, 165}, {kClouds, 0.45}, {kHaze, 14000}}},
	  {4, {{kWind, 21}, {kFrom, 195}, {kClouds, 0.7}, {kHaze, 10000}, {kShowers, 0.4}, {kSquall, 0.6}}},
	  {5.1, {{kWind, 23}, {kFrom, 210}, {kClouds, 0.85}}},
	  {5.7, {{kWind, 28}, {kFrom, 300}, {kClouds, 0.9}, {kHaze, 9000}, {kShowers, 0.8}, {kSquall, 0.7}}},
	  {7.5, {{kWind, 26}, {kFrom, 320}, {kClouds, 0.55}, {kSwell, 2.0}, {kPeriod, 8}, {kSwellFrom, 330}, {kHaze, 25000}, {kShowers, 0.2}}},
	  {10, {{kWind, 20}, {kFrom, 340}, {kClouds, 0.25}, {kSwell, 1.8}, {kHaze, 40000}, {kShowers, 0}}},
	  {14, {{kWind, 15}, {kFrom, 375}, {kClouds, 0.15}, {kSwell, 1.3}, {kPeriod, 9}}}},
	 0,
	 5.4},
	{"squalls", "Squalls",
	 "Hot and humid, with squalls building all round: each one a dark wall of rain with a gust front ahead of it. Watch them on the radar and keep clear if you can.",
	 {{0, {{kWind, 13}, {kFrom, 120}, {kClouds, 0.5}, {kSwell, 1.3}, {kPeriod, 10}, {kSwellFrom, 95}, {kHaze, 15000}, {kFog, 0}, {kShowers, 3}, {kSquall, 1}}}},
	 1.5,
	 -1},
	{"fog", "Sea fog",
	 "Warm, moist air over cooler water: a light southerly and fog that closes in over a few hours, down to a few hundred metres in the banks, then lifts. Radar, "
	 "fog signals and a safe speed (Rules 6, 19 and 35).",
	 {{0, {{kWind, 7}, {kFrom, 175}, {kClouds, 0.6}, {kSwell, 0.6}, {kPeriod, 9}, {kSwellFrom, 100}, {kHaze, 9000}, {kFog, 4000}, {kShowers, 0}, {kSquall, 0}}},
	  {1.5, {{kFog, 1200}}},
	  {3, {{kFog, 400}, {kWind, 6}}},
	  {8, {{kFog, 350}, {kFrom, 185}}},
	  {10, {{kFog, 1500}, {kWind, 9}}},
	  {12, {{kFog, 0}, {kHaze, 14000}, {kClouds, 0.35}}}},
	 0,
	 -1},
};
} // namespace

const Story& StoryAt(int index) { return kStories[std::clamp(index, 0, kStoryCount - 1)]; }

int StoryIndex(const std::string& id)
{
	for (int i = 0; i < kStoryCount; i++)
		if (id == kStories[i].id) return i;
	return 0;
}

double TileFor(double windMs, double swellPeriod)
{
	const double wp = (0.855 * G) / std::max(windMs, 0.3);
	const double lp = (2 * kPiW * G) / (wp * wp);
	const double ls = (G * swellPeriod * swellPeriod) / (2 * kPiW);
	return Clamp(std::max(8 * lp, 6 * ls), 1000, 5000);
}

double HeightScaleFor(double windKts) { return Clamp(1 - ((windKts - 18) / 32) * 0.3, 0.7, 1); }

double ChoppinessFor(double kts) { return kts < 18 ? 0.4 + ((kts - 4) / 14) * 0.35 : std::min(0.95, 0.75 + ((kts - 18) / 32) * 0.2); }

double RainVisibility(double mmh) { return mmh > 0.05 ? 12000 * std::pow(mmh, -0.6) : kInfinity; }

std::string WxConditions(const WxLocal& w)
{
	if (w.fogVis < 4000) return w.rain > 2 ? "fog and rain" : "fog";
	if (w.rain > 25) return "heavy rain";
	if (w.rain > 5) return "rain";
	if (w.rain > 0.5) return "showers";
	if (w.clouds > 0.8) return "overcast";
	if (w.clouds > 0.45) return "cloudy";
	return "fair";
}

std::string WxVisibilityText(double metres)
{
	char buf[32];
	if (metres < 1852) std::snprintf(buf, sizeof buf, "%d m", static_cast<int>(std::floor(metres / 10 + 0.5)) * 10);
	else if (metres > 18000) return "over 10 nm";
	else std::snprintf(buf, sizeof buf, "%.1f nm", metres / 1852);
	return buf;
}

// mulberry32, as the browser's.
double Weather::Rnd()
{
	rng += 0x6d2b79f5u;
	uint32_t t = (rng ^ (rng >> 15)) * (1u | rng);
	t = (t + (t ^ (t >> 7)) * (61u | t)) ^ t;
	return (t ^ (t >> 14)) / 4294967296.0;
}

double Weather::Gauss()
{
	const double a = Rnd();
	const double b = Rnd();
	return std::sqrt(-2 * std::log(a + 1e-12)) * std::cos(2 * kPiW * b);
}

void Weather::Reset(int InStory, double InStartHour, int InSeed)
{
	story = std::clamp(InStory, 0, kStoryCount - 1);
	startHour = InStartHour;
	seed = InSeed;
	// (seed * 7919 + 17), as a 32-bit integer, like the browser's `a | 0`.
	rng = static_cast<uint32_t>(static_cast<int32_t>(static_cast<int64_t>(seed) * 7919 + 17));
	time = 0;
	cells.clear();
	nSpeed = nDir = 0;
	fogX = fogZ = 0;
	lineDone = false;
	nextId = 0;
	// Expand the keys so every one has every field.
	keys.clear();
	std::vector<double> prev(kWxFields, 0.0);
	for (const WxKey& k : StoryAt(story).keys)
	{
		for (const auto& kv : k.set) prev[kv.first] = kv.second;
		keys.push_back({k.hours, prev});
	}
	base = Base();
	BaseAt(0, base);
	// The FFT tile, fixed for the voyage: big enough for its windiest sea.
	double maxWind = 0, maxPeriod = 0;
	for (const auto& k : keys)
	{
		maxWind = std::max(maxWind, k.second[kWind] + (k.second[kSquall] > 0.3 ? 4 : 0));
		maxPeriod = std::max(maxPeriod, k.second[kPeriod]);
	}
	tile = TileFor(maxWind * KT, maxPeriod);
	sea.windSpeed = base.v[kWind] * KT;
	sea.windFrom = Wrap360(base.v[kFrom]);
	sea.swellHeight = base.v[kSwell];
	sea.swellPeriod = base.v[kPeriod];
	sea.swellFrom = Wrap360(base.v[kSwellFrom]);
	seeded = false;
	At(0, 0, local);
}

double Weather::Hour() const { return std::fmod(std::fmod(startHour + time / 3600, 24) + 24, 24); }

void Weather::BaseAt(double hours, Base& out) const
{
	const auto& k = keys;
	size_t i = 0;
	while (i + 1 < k.size() && k[i + 1].first <= hours) i++;
	const std::vector<double>& a = k[i].second;
	const bool hasNext = i + 1 < k.size();
	const double f = hasNext ? Smooth(Clamp((hours - k[i].first) / (k[i + 1].first - k[i].first), 0, 1)) : 0;
	const std::vector<double>& b = hasNext ? k[i + 1].second : a;
	for (int key = 0; key < kWxFields; key++)
	{
		if (key == kFog || key == kHaze)
		{
			// Blended as extinction (1/visibility), so fog thickens evenly.
			const double ea = a[key] != 0 ? 1 / a[key] : 0;
			const double eb = b[key] != 0 ? 1 / b[key] : 0;
			const double e = ea + (eb - ea) * f;
			out.v[key] = e > 1e-7 ? 1 / e : 0;
		}
		else out.v[key] = a[key] + (b[key] - a[key]) * f;
	}
}

void Weather::Update(double dt, const double* focusX, const double* focusZ)
{
	dt = std::max(dt, 0.0);
	time += dt;
	BaseAt(time / 3600, base);
	// Wander: Ornstein-Uhlenbeck, exact for any step.
	const double es = std::exp(-dt / 900);
	nSpeed = nSpeed * es + 1.6 * std::sqrt(1 - es * es) * Gauss();
	const double ed = std::exp(-dt / 1200);
	nDir = nDir * ed + 7 * std::sqrt(1 - ed * ed) * Gauss();
	// The trade wind freshens in the afternoon (strongest about 15:00).
	const double diurnal = StoryAt(story).diurnal * std::sin((2 * kPiW * (Hour() - 9)) / 24);
	base.windKts = std::max(1.0, base.v[kWind] + nSpeed + diurnal);
	base.fromDeg = Wrap360(base.v[kFrom] + nDir);
	base.hasWind = true;
	const double U = base.windKts * KT;
	const double th = base.fromDeg * D2R;
	// Fog banks drift with the wind.
	fogX += -std::sin(th) * U * dt;
	fogZ += std::cos(th) * U * dt;

	if (focusX && focusZ)
	{
		Cells(dt, *focusX, *focusZ);
		At(*focusX, *focusZ, local);
	}

	// The sea follows the wind averaged over a quarter of an hour or so.
	const double k = 1 - std::exp(-dt / 900);
	sea.windSpeed += (local.windSpeed - sea.windSpeed) * k;
	sea.windFrom = Wrap360(sea.windFrom + AngleTo(local.windFrom, sea.windFrom) * k);
	sea.swellHeight = base.v[kSwell];
	sea.swellPeriod = base.v[kPeriod];
	sea.swellFrom = Wrap360(base.v[kSwellFrom]);
}

void Weather::Born(double x, double z, double age, double mx, double mz, double drift, const double* life, const double* radius, const double* rain,
                   const double* gust)
{
	const double squall = base.v[kSquall];
	WxCell c;
	// The same order of draws as the browser's born().
	const double lifeV = life ? *life : (2400 + Rnd() * 2700) * (0.6 + 0.6 * std::min(squall, 1.0));
	c.id = ++nextId;
	c.x = x;
	c.z = z;
	c.vx = mx * drift;
	c.vz = mz * drift;
	c.r = radius ? *radius : 1400 + Rnd() * 2000 * std::min(1.3, 0.5 + squall);
	c.rain = rain ? *rain : (12 + Rnd() * 60) * squall;
	c.gust = gust ? *gust : (8 + Rnd() * 14) * squall * KT;
	c.life = lifeV;
	c.age = age * lifeV;
	c.I = 0;
	cells.push_back(c);
}

void Weather::Cells(double dt, double fx, double fz)
{
	const double th = base.fromDeg * D2R;
	const double mx = -std::sin(th);  // they drift downwind
	const double mz = std::cos(th);
	const double drift = 2 + 0.55 * base.windKts * KT;
	const double showers = base.v[kShowers];
	// Some already about when the voyage starts.
	if (!seeded)
	{
		seeded = true;
		const int n = static_cast<int>(std::floor(showers * 1.2 + 0.5));
		for (int i = 0; i < n; i++)
		{
			const double a = Rnd() * kPiW * 2;
			const double d = 5000 + Rnd() * 20000;
			const double age = Rnd() * 0.7;
			Born(fx + std::cos(a) * d, fz + std::sin(a) * d, age, mx, mz, drift, nullptr, nullptr, nullptr, nullptr);
		}
	}
	// New ones upwind, so they come down on you.
	if (showers > 0 && Rnd() < (showers * dt) / 3600)
	{
		const double up = 9000 + Rnd() * 14000;
		const double side = (Rnd() - 0.5) * 28000;
		Born(fx - mx * up - mz * side, fz - mz * up + mx * side, 0, mx, mz, drift, nullptr, nullptr, nullptr, nullptr);
	}
	// A front's squall line: a row of strong cells across the wind.
	const double line = StoryAt(story).line;
	if (line >= 0 && !lineDone)
	{
		const double lead = 18000 / drift;  // seconds for the line to reach you
		if (time >= line * 3600 - lead)
		{
			lineDone = true;
			for (int i = -8; i <= 8; i++)
			{
				const double x = fx - mx * 18000 - mz * i * 4200 + (Rnd() - 0.5) * 1500;
				const double z = fz - mz * 18000 + mx * i * 4200 + (Rnd() - 0.5) * 1500;
				const double life = 14400;
				const double radius = 3000 + Rnd() * 1000;
				const double rain = 50 + Rnd() * 40;
				const double gust = (20 + Rnd() * 8) * KT;
				Born(x, z, 0.1, mx, mz, drift, &life, &radius, &rain, &gust);
			}
		}
	}
	for (int i = static_cast<int>(cells.size()) - 1; i >= 0; i--)
	{
		WxCell& c = cells[i];
		c.age += dt;
		c.x += c.vx * dt;
		c.z += c.vz * dt;
		const double a = c.age / c.life;
		c.I = a < 0.25 ? Smooth(a / 0.25) : a > 0.6 ? 1 - Smooth(Clamp((a - 0.6) / 0.4, 0, 1)) : 1;
		if (a >= 1 || std::hypot(c.x - fx, c.z - fz) > 45000) cells.erase(cells.begin() + i);
	}
}

void Weather::At(double x, double z, WxLocal& out) const
{
	const double windKts = base.hasWind ? base.windKts : base.v[kWind];
	const double fromDeg = base.hasWind ? base.fromDeg : base.v[kFrom];
	const double U = windKts * KT;
	const double th = fromDeg * D2R;
	double wx = -std::sin(th) * U;  // the air's velocity
	double wz = std::cos(th) * U;
	double rain = 0;
	double clouds = base.v[kClouds];
	double squall = 0;
	double gx = 0, gz = 0, gMax = 0;  // the gusts out of the cells, summed
	for (const WxCell& c : cells)
	{
		if (c.I <= 0) continue;
		const double dx = x - c.x;
		const double dz = z - c.z;
		const double d = std::hypot(dx, dz);
		if (d > c.r * 4) continue;
		const double q = d / c.r;
		rain += c.rain * c.I * std::exp(-q * q * 1.2);
		clouds = std::max(clouds, std::min(0.97, 0.45 + 0.5 * c.I) * std::exp(-std::pow(q / 2.5, 2)));
		// The gust front: air pouring out of the cell, strongest just ahead of
		// the rain, running out a few kilometres in front of it.
		const double sp = std::hypot(c.vx, c.vz) != 0 ? std::hypot(c.vx, c.vz) : 1;
		const double nx = d > 1 ? dx / d : c.vx / sp;
		const double nz = d > 1 ? dz / d : c.vz / sp;
		const double ahead = (nx * c.vx + nz * c.vz) / sp;
		// Right under the core the downdraft spreads every way: no one outward
		// direction, so the wind there just runs along the track.
		const double core = Clamp(q / 0.5, 0, 1);
		const double ring = q < 0.8 ? 0.85 + 0.15 * (q / 0.8) : std::exp(-std::pow((q - 0.8) / (ahead > 0 ? 1.3 : 0.7), 2));
		const double g = c.gust * c.I * ring * (0.75 + 0.25 * ahead * core);
		if (g <= 0.01) continue;
		// Outward from the cell, bent along its track.
		gx += g * (nx * 0.65 * core + (c.vx / sp) * 0.35);
		gz += g * (nz * 0.65 * core + (c.vz / sp) * 0.35);
		gMax = std::max(gMax, g);
		squall = std::max(squall, (g / std::max(c.gust, 1.0)) * c.I);
	}
	// Where two outflows meet they do not simply add up.
	const double gl = std::hypot(gx, gz);
	const double k = gl > gMax * 1.15 ? (gMax * 1.15) / gl : 1;
	wx += gx * k;
	wz += gz * k;
	out.windSpeed = std::hypot(wx, wz);
	out.windFrom = Wrap360(std::atan2(-wx, wz) / D2R);
	out.rain = rain;
	out.clouds = clouds;
	out.squall = squall;
	// Fog: thicker and thinner in banks a few kilometres across.
	double fogVis = kInfinity;
	if (base.v[kFog] > 0)
	{
		const double fx = x - fogX;
		const double fz = z - fogZ;
		const double n = 0.5 + 0.22 * std::sin(fx / 2300 + 1.3) * std::cos(fz / 3100 - 0.4) + 0.16 * std::sin((fx + fz) / 1700 + 2.1) +
		                 0.12 * std::cos((fx - 0.6 * fz) / 4100 + 0.7);
		fogVis = base.v[kFog] * std::exp(2.2 * (n - 0.5));
	}
	out.fogVis = fogVis;
	const double haze = base.v[kHaze] != 0 ? base.v[kHaze] : 30000;
	out.hazeVis = haze;
	const double ext = 1 / haze + 1 / fogVis + 1 / RainVisibility(rain);
	out.visibility = 1 / ext;
}

std::string Weather::Forecast() const
{
	const double t = time / 3600;
	Base now, later, night;
	BaseAt(t, now);
	BaseAt(t + 3, later);
	BaseAt(t + 8, night);
	static const char* names[16] = {"north", "north-northeast", "northeast", "east-northeast", "east", "east-southeast", "southeast", "south-southeast",
	                                "south", "south-southwest", "southwest", "west-southwest", "west", "west-northwest", "northwest", "north-northwest"};
	const auto dirName = [](double d) { return std::string(names[static_cast<int>(std::floor(Wrap360(d) / 22.5 + 0.5)) % 16]); };
	const auto kt = [](double w) {
		char buf[32];
		std::snprintf(buf, sizeof buf, "%d knots", static_cast<int>(std::max(5.0, std::floor(w / 5 + 0.5) * 5)));
		return std::string(buf);
	};
	// Wind sea (fetch-limited near the coast) on top of the swell, in feet.
	const auto ft = [](const Base& k) { return std::max(1, static_cast<int>(std::floor(std::hypot(k.v[kSwell], 0.012 * std::pow(k.v[kWind] * KT, 2)) * 3.28 + 0.5))); };
	const double turn = AngleTo(later.v[kFrom], now.v[kFrom]);
	std::string wind = dirName(now.v[kFrom]) + " winds " + kt(now.v[kWind]);
	if (std::fabs(turn) > 25 || std::fabs(later.v[kWind] - now.v[kWind]) > 3)
	{
		const char* how = later.v[kWind] > now.v[kWind] + 3 ? "increasing to" : later.v[kWind] < now.v[kWind] - 3 ? "diminishing to" : "around";
		const std::string swing = turn > 25 ? ", veering " + dirName(later.v[kFrom]) : turn < -25 ? ", backing " + dirName(later.v[kFrom]) : "";
		wind += std::string(", ") + how + " " + kt(later.v[kWind]) + swing + " in the next few hours";
	}
	char seas[96];
	std::snprintf(seas, sizeof seas, "Seas %d feet", ft(now));
	std::string seasText = seas;
	if (ft(later) > ft(now) + 1)
	{
		std::snprintf(seas, sizeof seas, ", building to %d feet", ft(later));
		seasText += seas;
	}
	seasText += ".";
	std::string wx;
	const Story& s = StoryAt(story);
	if (now.v[kFog] > 0 || later.v[kFog] > 0)
	{
		const double v = std::min(now.v[kFog] != 0 ? now.v[kFog] : kInfinity, later.v[kFog] != 0 ? later.v[kFog] : kInfinity);
		wx = v < 1000 ? " Dense fog advisory: visibility one quarter mile or less in patchy dense fog." : " Patchy fog, visibility 1 to 3 miles.";
	}
	else if (s.line >= 0 && t < s.line) wx = " A cold front will move through the waters this evening, preceded by a line of strong squalls with gusts to 40 knots.";
	else if (now.v[kShowers] > 2) wx = " Numerous showers and thunderstorms; locally higher winds and seas in and near the squalls.";
	else if (now.v[kShowers] > 0.3) wx = " Scattered showers.";
	const std::string adv = later.v[kWind] >= 33 ? "Gale warning in effect. " : (later.v[kWind] >= 20 || now.v[kWind] >= 20) ? "Small craft advisory in effect. " : "";
	const std::string tonight = night.v[kWind] < later.v[kWind] - 4 ? " Later, winds " + dirName(night.v[kFrom]) + " " + kt(night.v[kWind]) + "." : "";
	return adv + "Coastal waters from Jupiter Inlet to Ocean Reef and the Straits of Florida: " + wind + ". " + seasText + wx + tonight +
	       " Gulf Stream: north 3 to 4 knots in the core.";
}
} // namespace ss
