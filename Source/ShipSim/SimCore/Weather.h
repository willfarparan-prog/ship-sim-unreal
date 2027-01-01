// Weather that changes over a voyage: the port of the browser's sim/weather.js
// (read that file's header for the ideas). Plain numbers, no drawing.
//
//   the story    keyframed wind, cloud, swell, haze, fog and showers over the
//                hours, blended smoothly, plus a slow wander of the wind
//   squalls      rain cells that drift downwind, with gust fronts ahead
//   fog          banks that drift with the wind
//   visibility   from the clear air, the fog and the rain
//   the sea      follows the wind averaged over a quarter of an hour
//
// x east, z south, metres, seconds, wind speeds in m/s, directions in degrees
// true the wind blows FROM. The same random numbers as the browser's, in the
// same order, so a seed gives the same weather (Tools/parity/weather.sh).
#pragma once

#include <cstdint>
#include <limits>
#include <string>
#include <utility>
#include <vector>

namespace ss
{
constexpr double kInfinity = std::numeric_limits<double>::infinity();

enum WxField { kWind, kFrom, kClouds, kSwell, kPeriod, kSwellFrom, kHaze, kFog, kShowers, kSquall, kWxFields };

struct WxKey
{
	double hours;
	std::vector<std::pair<int, double>> set;  // fields this key changes; the rest carry on
};

struct Story
{
	const char* id;
	const char* label;
	const char* blurb;
	std::vector<WxKey> keys;
	double diurnal = 0;  // kt: the afternoon freshening
	double line = -1;    // hours: a squall line passes (< 0: none)
};
constexpr int kStoryCount = 4;
const Story& StoryAt(int index);
/** The story called `id` (or 0). */
int StoryIndex(const std::string& id);

/** The FFT tile size that holds the longest waves this wind and swell make. */
double TileFor(double windMs, double swellPeriod);
/** Fully developed seas are rare: the bigger winds raise less than the formula. */
double HeightScaleFor(double windKts);
/** Crests sharpen as the wind rises. */
double ChoppinessFor(double windKts);
/** Visibility in rain (m) for a rate in mm/h. */
double RainVisibility(double mmh);

/** Weather at one place. */
struct WxLocal
{
	double windSpeed = 0, windFrom = 0;  // m/s, degrees
	double rain = 0;                     // mm/h
	double clouds = 0;                   // 0..1
	double squall = 0;                   // 0..1: how near a squall's gust front
	double fogVis = kInfinity;           // m, in the fog alone
	double hazeVis = 30000;              // m, in the haze alone (no fog or rain)
	double visibility = 30000;           // m, all told
};

/** "fair", "showers", "fog and rain"...: the weather in a word or two. */
std::string WxConditions(const WxLocal& w);
/** "800 m", "2.5 nm" or "over 10 nm". */
std::string WxVisibilityText(double metres);

/** What the waves follow. */
struct WxSea
{
	double windSpeed = 0, windFrom = 0, swellHeight = 0, swellPeriod = 0, swellFrom = 0;
};

/** A shower or squall cell. */
struct WxCell
{
	int id = 0;
	double x = 0, z = 0, vx = 0, vz = 0, r = 0, rain = 0, gust = 0, life = 0, age = 0, I = 0;
};

class Weather
{
public:
	explicit Weather(int story = 0, double startHour = 16.5, int seed = 1) { Reset(story, startHour, seed); }

	void Reset(int story, double startHour, int seed);
	/** Advance the weather by dt seconds of its own clock; `focus` is where you are (or null). */
	void Update(double dt, const double* focusX, const double* focusZ);
	/** The weather at (x, z), now. */
	void At(double x, double z, WxLocal& out) const;
	/** The marine forecast, as the NOAA weather radio reads it. */
	std::string Forecast() const;

	/** Hour of the day (0..24). */
	double Hour() const;
	/** Move the clock to this hour of the day without changing the weather. */
	void SetHour(double h) { startHour = h - time / 3600; }

	int story = 0;
	double startHour = 16.5;
	int seed = 1;
	double time = 0;  // seconds of weather time since the start
	double tile = 1000;  // the FFT tile, fixed for the voyage
	WxLocal local;       // where you are, after Update
	WxSea sea;
	std::vector<WxCell> cells;

private:
	struct Base
	{
		double v[kWxFields] = {0};
		double windKts = -1, fromDeg = -1;
		bool hasWind = false;
	};
	std::vector<std::pair<double, std::vector<double>>> keys;  // hours, every field
	Base base;
	uint32_t rng = 0;
	double nSpeed = 0, nDir = 0;
	double fogX = 0, fogZ = 0;
	bool lineDone = false, seeded = false;
	int nextId = 0;

	double Rnd();
	double Gauss();
	void BaseAt(double hours, Base& out) const;
	void Cells(double dt, double fx, double fz);
	void Born(double x, double z, double age, double mx, double mz, double drift, const double* life, const double* radius, const double* rain,
	          const double* gust);
};
} // namespace ss
