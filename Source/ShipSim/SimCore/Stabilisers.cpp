#include "Stabilisers.h"

#include "Vessel.h"

namespace ss
{
static constexpr double kFinLift = 2.7;  // per radian, a low aspect-ratio fin

void Stabilisers::Init(const Vessel& v)
{
	p = &v.def->physics;
	kBilge = p->hasBilge ? kRho * p->bilgeCd * p->bilgeArea * std::pow(p->bilgeR, 3) : 0;
	on = p->hasFins;
	if (!p->hasFins) return;
	// The roll's natural frequency, from the hull pillars.
	const double T = v.draft;
	double vol = 0, mom = 0, iwp = 0;
	for (const Vessel::Pillar& pl : v.pillars)
	{
		if (pl.house) continue;
		const double y = pl.r.y + v.cg.y;
		const double d = std::max(0.0, std::min(T - y, pl.len));
		if (d <= 0) continue;
		vol += pl.area * d;
		mom += pl.area * d * (y + d / 2);
		iwp += pl.area * pl.r.x * pl.r.x;
	}
	const double gm = std::max(iwp / vol + mom / vol - v.cg.y, 0.1);
	wn = std::sqrt((v.mass * kGrav * gm) / v.I.z);
}

void Stabilisers::Update(const Vessel& v, double dt)
{
	if (!p->hasFins) return;
	double target = 0;
	if (on)
	{
		const double u = v.speed;
		const double dyn = 0.5 * kRho * (u * u + p->finZero * p->finZero);
		const double perRad = 2 * dyn * p->finArea * kFinLift * p->finArm;
		double pitch = 0, roll = 0;
		v.Attitude(pitch, roll);
		roll = Deg2Rad(roll);
		const double want = -v.I.z * (2 * p->finDamping * wn * v.omega.z - p->finHold * wn * wn * roll);
		const double most = Deg2Rad(p->finMaxAngle);
		target = perRad > 0 ? Clamp(want / perRad, -most, most) : 0;
	}
	const double r = Deg2Rad(p->finRate) * dt;
	angle += Clamp(target - angle, -r, r);
}

double Stabilisers::RollMoment(double u, double wz)
{
	double m = -kBilge * wz * std::fabs(wz);
	if (p->hasFins && angle != 0)
		m += 2 * 0.5 * kRho * (u * u + p->finZero * p->finZero) * p->finArea * kFinLift * angle * p->finArm;
	moment = m;
	return m;
}
} // namespace ss
