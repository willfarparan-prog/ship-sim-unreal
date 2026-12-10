#include "Ribbon.h"

#include "Sea.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
	double Smoothstep(double x, double lo, double hi)
	{
		if (x <= lo) return 0;
		if (x >= hi) return 1;
		const double t = (x - lo) / (hi - lo);
		return t * t * (3 - 2 * t);
	}
}

void Ribbon::Configure(double inWidth, double inLife, double inSpread, double inInterval)
{
	width = inWidth;
	life = inLife;
	spread = inSpread;
	interval = inInterval;
	max = static_cast<size_t>(std::ceil(life / interval)) + 2;
	position.assign(max * 2 * 3, 0);
	alpha.assign(max * 2, 0);
	along.assign(max * 2, 0);
	Clear();
}

void Ribbon::Clear()
{
	points.clear();
	haveLast = false;
	visible = false;
	drawn = 0;
}

void Ribbon::Update(double dt, Sea& sea, double sternX, double sternZ, double fwdX, double fwdZ, double speed, bool propWet, bool near)
{
	if (position.empty()) Configure(width, life, spread, interval);
	timer += dt;
	for (Point& p : points) p.age += dt;
	while (!points.empty() && points.front().age > life) points.pop_front();

	if (timer >= interval)
	{
		timer = 0;
		const double strength = std::min(std::max(std::abs(speed) / 4, 0.0), 1.0) * (propWet ? 1 : 0.2);
		const double step = haveLast ? std::hypot(sternX - lastX, sternZ - lastZ) : 0;
		// A jump no boat could make in one interval (moved by hand, or reset):
		// break the ribbon rather than stretch it across the gap.
		if (step > 60 * interval + 20 && !points.empty()) points.back().end = true;
		travelled += step;
		lastX = sternX;
		lastZ = sternZ;
		haveLast = true;
		if (strength > 0.02)
		{
			// The first point after a break starts clear too, so nothing is drawn across the gap.
			const bool start = !points.empty() && points.back().end;
			points.push_back({sternX, sternZ, fwdX, fwdZ, 0, std::abs(speed), strength, travelled, start, false});
			if (points.size() > max) points.pop_front();
		}
		// Break the ribbon so a stopped boat does not drag a strip behind it.
		else if (!points.empty()) points.back().end = true;
	}

	frame++;
	visible = near && points.size() > 1;
	drawn = visible ? static_cast<int>(points.size()) : 0;
	if (!visible) return;
	for (size_t i = 0; i < points.size(); i++)
	{
		Point& p = points[i];
		const double t = p.age / life;
		const double half = (width + p.age * (0.4 + spread * p.speed)) * 0.5;
		// Perpendicular to the boat's heading when the point was dropped.
		const double nx = -p.dz, nz = p.dx;
		const double lx = p.x + nx * half, lz = p.z + nz * half;
		const double rx = p.x - nx * half, rz = p.z - nz * half;
		// The sea under each edge, refreshed every other frame (alternate points each frame).
		if (!p.sampled || ((i + frame) & 1) == 0 || i == points.size() - 1)
		{
			p.hl = sea.SampleHeight(lx, lz);
			p.hr = sea.SampleHeight(rx, rz);
			p.sampled = true;
		}
		const size_t v = i * 2;
		position[v * 3] = static_cast<float>(lx);
		position[v * 3 + 1] = static_cast<float>(p.hl + 0.06);
		position[v * 3 + 2] = static_cast<float>(lz);
		position[v * 3 + 3] = static_cast<float>(rx);
		position[v * 3 + 4] = static_cast<float>(p.hr + 0.06);
		position[v * 3 + 5] = static_cast<float>(rz);
		const double fadeIn = std::min(p.age / 0.6, 1.0);
		double a = (1 - t) * (1 - t) * p.strength * fadeIn * (p.end || p.start ? 0 : 1);
		if (simHalf > 0)
		{
			const double d = std::max(std::abs(p.x - simX), std::abs(p.z - simZ));
			a *= Smoothstep(d, simHalf * 0.75, simHalf);
		}
		alpha[v] = alpha[v + 1] = static_cast<float>(a);
		along[v] = along[v + 1] = static_cast<float>(p.dist / (width * 4));
	}
}
}  // namespace ss
