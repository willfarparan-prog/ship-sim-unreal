#include "Lines.h"

#include "Vessel.h"

namespace ss
{
/** World position and velocity of a line end. */
static void EndState(const LineEnd& end, Vec3& pos, Vec3* vel)
{
	const Vessel* b = end.body;
	if (!b)
	{
		pos = end.at;
		if (vel) *vel = Vec3();
		return;
	}
	const Vec3 r = end.r.Rotated(b->q);
	pos = r + b->pos;
	if (vel) *vel = b->omega.Rotated(b->q).Cross(r) + b->vel;
}

void Line::Weigh()
{
	mass = 1e5;
	if (a.body) mass = a.body->mass;
	if (b.body) mass = a.body ? std::min(mass, b.body->mass) : b.body->mass;
}

double Line::Span() const
{
	Vec3 pa, pb;
	Ends(pa, pb);
	return (pb - pa).Length();
}

void Line::Ends(Vec3& outA, Vec3& outB) const
{
	EndState(a, outA, nullptr);
	EndState(b, outB, nullptr);
}

void Line::Haul(double rate, double hold, double minLength, double maxLength)
{
	winch = {true, rate, hold, minLength, maxLength};
}

void Line::Update(double dt)
{
	if (!winch.on || parted) return;
	if (winch.rate > 0)
	{
		if (tension >= winch.hold || length <= winch.min) winch.on = false;  // made fast
		else length = std::max(winch.min, length - winch.rate * dt);
	}
	else
	{
		length = std::min(winch.max, length - winch.rate * dt);
		if (length >= winch.max) winch.on = false;
	}
}

double Line::Solve(Vec3& dir)
{
	dir = Vec3();
	if (parted) return tension = 0;
	Vec3 pa, pb, va, vb;
	EndState(a, pa, &va);
	EndState(b, pb, &vb);
	dir = pb - pa;
	const double d = dir.Length();
	if (d < 1e-6) return tension = 0;
	dir *= 1 / d;
	const double over = d - length;
	if (over <= 0) return tension = 0;
	const double k = breakingLoad / (stretch * std::max(length, 1.0));
	const double rate = (vb - va).Dot(dir);
	const double t = std::max(0.0, k * over + 2 * damping * std::sqrt(k * mass) * rate);
	tension = t;
	peak = std::max(peak, t);
	if (t > breakingLoad)
	{
		parted = true;
		tension = 0;
		winch.on = false;
	}
	return tension;
}

void Line::Force(Vessel& body, Vec3& F, Vec3& Tq)
{
	Vec3 dir;
	const double t = Solve(dir);
	if (t <= 0) return;
	const LineEnd* end = a.body == &body ? &a : (b.body == &body ? &b : nullptr);
	if (!end) return;
	const Vec3 f = dir * (end == &a ? t : -t);  // end a is pulled toward b
	const Vec3 r = end->r.Rotated(body.q);
	F += f;
	Tq += r.Cross(f);
}

void Line::Attach()
{
	for (LineEnd* e : {&a, &b})
		if (e->body && std::find(e->body->lines.begin(), e->body->lines.end(), this) == e->body->lines.end())
			e->body->lines.push_back(this);
}

void Line::Release()
{
	for (LineEnd* e : {&a, &b})
	{
		if (!e->body) continue;
		auto& list = e->body->lines;
		const auto at = std::find(list.begin(), list.end(), this);
		if (at != list.end()) list.erase(at);
	}
	tension = 0;
}

Vec3 Fitting(const Vessel& v, const char* name)
{
	for (const FittingDef& f : v.def->fittings)
		if (f.name == name) return f.at - v.cg;
	return Vec3();
}
} // namespace ss
