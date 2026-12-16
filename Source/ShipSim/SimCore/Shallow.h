// Shallow water and close quarters: squat, heavier steering, bank effect,
// ship-to-ship interaction and grounding (the browser's sim/shallow.js).
#pragma once

#include "SimMath.h"

#include <vector>

namespace ss
{
class Vessel;

struct GroundRecord
{
	bool aground = false, touching = false, holed = false;
	double contactSpeed = 0, worst = 0, force = 0, time = 0;
};

/** Another hull close enough to pull on this one. */
struct Neighbour { Vec3 pos, vel; double heading = 0, speed = 0, L = 0, B = 0; };

class Shallow
{
public:
	double depth = 1000, ukc = 1000;
	double squat = 0, squatF = 0, drag = 1, sway = 1;
	double bank = 0, fy = 0, ny = 0;
	bool nearGround = false;
	double groundN = 0;
	GroundRecord ground;

	void Init(const Vessel& v);
	void Reset();
	void Update(Vessel& v, double dt);
	void Apply(const Vessel& v, Vec3& F, Vec3& Tq, Vec3& FB, Vec3& TB);

private:
	struct Point { Vec3 r; double bed = -1e30; };
	std::vector<Point> points;
	/** Where she pressed hardest on the bottom in the last substep (world, from G). */
	Vec3 hardest;
	double cb = 0.6, kGround = 0, cGround = 0;
	bool planing = false;
};
} // namespace ss
