// Spray: drops of water thrown off a hull (the port of the browser's
// water/spray.js). Each boat near the camera checks points round its
// waterline against the same sea it floats on:
//   - bow spray, where the hull face drives into the water faster than ~3 m/s;
//   - slamming, where the hull plunges down into a wave;
//   - sheets off the chines of a planing hull;
//   - the rooster tail behind a racing outboard.
// Drops fly on ballistic paths with a little air drag and vanish when they
// fall back into the sea. Nothing here draws: the game reads Drops().
#pragma once

#include "Vessel.h"

#include <cstdint>
#include <unordered_map>
#include <vector>

namespace ss
{
struct Drop
{
	double x = 0, y = 0, z = 0;
	float vx = 0, vy = 0, vz = 0;
	float age = 0, life = 1, size = 0.05f, floorY = 0;
	int kind = 0;        // 0 a drop, 1 mist (a faint cloud of droplets), 2 a lump of torn white water
	float strength = 1;  // how much denser than usual it is drawn
	float seed = 0;      // 0..1, its own shape
};

class Spray
{
public:
	explicit Spray(int InMax = 3000) : max(InMax) { drops.reserve(InMax); }

	/** Throw spray off one boat. `bowWave`: the water against her bow is drawn and throws its own (SimCore/BowWave), so only the rest. */
	void Emit(Vessel& v, double dt, bool bowWave = false);
	/** Fly the drops, in a wind blowing (windX, windZ) m/s. */
	void Update(double dt, double windX = 0, double windZ = 0);
	/** How full the pool is, 0..1. */
	double Full() const { return static_cast<double>(drops.size()) / max; }
	void Clear() { drops.clear(); }

	const std::vector<Drop>& Drops() const { return drops; }
	/** Drops thrown by the last Emit for the boat last asked about that slammed hard: where and how hard (0 = none). */
	struct Slam { double x = 0, z = 0, r = 0, amount = 0; };
	Slam LastSlam() const { return slam; }
	/** One drop: where, its velocity, how long it flies, how big, and the water under it. */
	void Spawn(double x, double y, double z, double vx, double vy, double vz, double life, double size, double floorY, int kind = 0, double strength = 1);

private:
	struct Pt { Vec3 r, n; double s = 0, prevImm = 0, acc = 0, pad = 0, dImm = 0; bool centre = false; };
	struct State { std::vector<Pt> pts; double roost = 0, scale = 1, drop = 1; bool planing = false; };

	int max;
	std::vector<Drop> drops;
	std::unordered_map<const Vessel*, State> states;
	uint32_t rng = 0x9e3779b9u;
	Slam slam;

	double Rand()
	{
		rng ^= rng << 13;
		rng ^= rng >> 17;
		rng ^= rng << 5;
		return (rng & 0xffffff) / 16777216.0;
	}
	State& Setup(const Vessel& v);
};
} // namespace ss
