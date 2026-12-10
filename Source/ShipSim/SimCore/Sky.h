// Where the sun and moon are and how much light reaches the sea, from the
// hour of the day and the cloud: the browser's sky.js and night-sky.js
// numbers (without the drawing). x east, y up, z south.
#pragma once

#include "SimMath.h"

#include <algorithm>
#include <cmath>

namespace ss
{
/** three.js's smoothstep(x, min, max). */
inline double SmoothStep(double x, double lo, double hi)
{
	const double t = std::min(std::max((x - lo) / (hi - lo), 0.0), 1.0);
	return t * t * (3 - 2 * t);
}

/** A direction from the hour of day: rises in the east at 06:00, `peakDeg` high at noon, sets in the west at 18:00. */
inline Vec3 SkyDirection(double hour, double peakDeg)
{
	const double elev = Deg2Rad(peakDeg * std::sin((kPi * (hour - 6)) / 12));
	const double az = Deg2Rad(90 + (hour - 6) * 15);
	return Vec3(std::sin(az) * std::cos(elev), std::sin(elev), -std::cos(az) * std::cos(elev)).Normalized();
}
inline Vec3 SunDirection(double hour) { return SkyDirection(hour, 65); }
/** The moon follows the sun's path about nine hours behind it. */
inline Vec3 MoonDirection(double hour) { return SkyDirection(hour - 9, 58); }

/** Sunlight after the atmosphere, 0..9 a channel (reddening as the sun sinks). */
inline void SunColour(double sunY, double rgb[3])
{
	const double elev = std::asin(std::min(std::max(sunY, -1.0), 1.0));
	const double elevDeg = std::max(elev * 180 / kPi, -2.0);
	const double airMass = 1 / (std::max(std::sin(elev), 0.0) + 0.50572 * std::pow(elevDeg + 6.07995, -1.6364));
	const double intensity = 9 * SmoothStep(elevDeg, -2, 3);
	rgb[0] = std::exp(-airMass * 0.045) * intensity;
	rgb[1] = std::exp(-airMass * 0.11) * intensity;
	rgb[2] = std::exp(-airMass * 0.26) * intensity;
}

/** How much of the sunlight falls on things (0 at night .. 1): darker under cloud. */
inline double DaylightFor(double sunY, double clouds) { return SmoothStep(sunY, -0.12, 0.35) * (1 - 0.45 * clouds * clouds); }
/** 0 day .. 1 full night (civil to nautical twilight). */
inline double NightDark(double sunY) { return SmoothStep(-sunY, -0.02, 0.2); }
/** 0..1: how much moonlight reaches the sea. */
inline double MoonLight(double moonY, double clouds) { return SmoothStep(moonY, -0.02, 0.15) * (1 - 0.8 * clouds * clouds); }
/** For the lights: 0 day .. 1 night (or thick weather). */
inline double NightForLights(double daylight, double visibility) { return std::max(1 - SmoothStep(daylight, 0.04, 0.45), visibility < 1000 ? 0.5 : 0.0); }
/** Sunlight dimmed by the cloud. */
inline double CloudDim(double clouds) { return 1 - 0.6 * clouds * clouds; }
} // namespace ss
