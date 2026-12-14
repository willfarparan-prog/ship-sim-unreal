#include "Stability.h"

#include "Sea.h"
#include "Vessel.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
	/** The columns' push in still water with G at height y and the boat turned by q: the upward force (N) and its moment about G (world axes). */
	void StillWater(const Vessel& v, double y, const Quat& q, double& lift, Vec3& moment)
	{
		lift = 0;
		moment = Vec3();
		for (const Vessel::Pillar& pl : v.pillars)
		{
			// As Vessel::Substep: depth straight down from the column's foot,
			// no more than the column, pushing at the middle of what is under.
			const double wet = -(y + pl.r.Rotated(q).y);
			if (wet <= 0) continue;
			const double d = std::min(wet, pl.len);
			const double fy = kRho * kGrav * pl.area * d;
			const Vec3 r = Vec3(pl.r.x, pl.r.y + d * 0.5, pl.r.z).Rotated(q);
			lift += fy;
			moment.x += -r.z * fy;
			moment.z += r.x * fy;
		}
	}

	Quat Turned(double heel, double trim)
	{
		// Heel about her own fore-and-aft line, then trim about the level athwartships line.
		return Quat::AxisAngle(Vec3(1, 0, 0), trim) * Quat::AxisAngle(Vec3(0, 0, 1), heel);
	}

	/**
	 * Let her sink and trim at this heel until her weight is carried and
	 * nothing pitches her: y and trim are the start and the answer. False if it
	 * found no such place.
	 */
	bool Float(const Vessel& v, double heel, double& y, double& trim)
	{
		const double weight = v.mass * kGrav;
		const double tolF = 1e-6 * weight, tolM = 1e-6 * weight * v.def->L;
		const double dy = 1e-3 * std::max(v.def->T, 0.1), dt = 1e-4;
		const double maxDy = 0.25 * std::max(v.def->T, 0.5), maxDt = Deg2Rad(2);
		const auto residual = [&](double yy, double tt, double& f, double& m)
		{
			double lift = 0;
			Vec3 moment;
			StillWater(v, yy, Turned(heel, tt), lift, moment);
			f = lift - weight;
			m = moment.x;
		};
		for (int it = 0; it < 80; it++)
		{
			double f = 0, m = 0;
			residual(y, trim, f, m);
			if (std::fabs(f) < tolF && std::fabs(m) < tolM) return true;
			double fy1, my1, ft1, mt1;
			residual(y + dy, trim, fy1, my1);
			residual(y, trim + dt, ft1, mt1);
			const double a = (fy1 - f) / dy, b = (ft1 - f) / dt, c = (my1 - m) / dy, d = (mt1 - m) / dt;
			const double det = a * d - b * c;
			double sy, st;
			if (std::fabs(det) > 1e-12 * std::fabs(a * d) && std::fabs(det) > 0)
			{
				sy = -(d * f - b * m) / det;
				st = -(-c * f + a * m) / det;
			}
			else
			{
				// No grip on the trim (she lies on her beam ends): sink alone.
				sy = a != 0 ? -f / a : -maxDy;
				st = 0;
			}
			y += Clamp(sy, -maxDy, maxDy);
			trim = Clamp(trim + Clamp(st, -maxDt, maxDt), -Deg2Rad(60), Deg2Rad(60));
		}
		double f = 0, m = 0;
		residual(y, trim, f, m);
		return std::fabs(f) < 1e-3 * weight;
	}
}

double StabilityReport::GZAt(double heelDeg) const
{
	if (curve.empty()) return 0;
	const double h = std::fabs(heelDeg);
	const double s = heelDeg < 0 ? -1 : 1;
	for (size_t i = 1; i < curve.size(); i++)
		if (curve[i].heel >= h)
		{
			const Point& a = curve[i - 1];
			const Point& b = curve[i];
			const double k = (h - a.heel) / std::max(b.heel - a.heel, 1e-9);
			return s * (a.GZ + (b.GZ - a.GZ) * k);
		}
	return s * curve.back().GZ;
}

StabilityReport MeasureStability(const BoatDef& boat)
{
	TestSea sea;
	const Vessel v(boat, sea);
	StabilityReport out;
	out.tonnes = v.mass / 1000;
	out.KG = boat.physics.KG;

	// From the hull's shape at her design draught, as Hydro::Init.
	double under = 0, moment = 0, waterplane = 0, area = 0, areaZ = 0;
	for (const PillarDef& pl : boat.pillars)
	{
		const double deep = boat.T - pl.y;
		if (pl.house || deep <= 0) continue;
		under += pl.area * deep;
		moment += pl.area * deep * (pl.y + deep / 2);
		waterplane += pl.area * pl.x * pl.x;
		area += pl.area;
		areaZ += pl.area * pl.z;
	}
	const double lcf = area > 0 ? areaZ / area : 0;
	double longPlane = 0;
	for (const PillarDef& pl : boat.pillars)
		if (!pl.house && boat.T - pl.y > 0) longPlane += pl.area * (pl.z - lcf) * (pl.z - lcf);
	if (under > 0)
	{
		out.KB = moment / under;
		out.BM = waterplane / under;
		out.GMshape = out.KB + out.BM - out.KG;
		out.GML = out.KB + longPlane / under - out.KG;
	}

	// The curve: at each heel, float her and take the moment that rights her.
	const double weight = v.mass * kGrav;
	// Upright first, from her design draught.
	double y = boat.physics.KG - boat.T, trim = 0;
	Float(v, 0, y, trim);
	const double y0 = y;
	for (int deg = 0; deg <= 180; deg++)
	{
		const double heel = Deg2Rad(deg);
		StabilityReport::Point p{static_cast<double>(deg), 0, 0, 0, false};
		p.floats = Float(v, heel, y, trim);
		double lift = 0;
		Vec3 m;
		StillWater(v, y, Turned(heel, trim), lift, m);
		// Heeled to starboard (+ about z), a righting moment turns her back (- about z).
		p.GZ = -m.z / weight;
		p.trim = Rad2Deg(trim);
		p.sinkage = y0 - y;
		out.curve.push_back(p);
	}

	const std::vector<StabilityReport::Point>& c = out.curve;
	if (c.size() > 1) out.GM = c[1].GZ / std::sin(Deg2Rad(c[1].heel));
	for (const StabilityReport::Point& p : c)
		if (p.GZ > out.maxGZ)
		{
			out.maxGZ = p.GZ;
			out.maxGZAngle = p.heel;
		}
	for (size_t i = 1; i < c.size(); i++)
		if (c[i].heel > out.maxGZAngle && c[i].GZ < 0)
		{
			// Between the last positive and the first negative.
			const double k = c[i - 1].GZ / (c[i - 1].GZ - c[i].GZ);
			out.vanishing = c[i - 1].heel + k * (c[i].heel - c[i - 1].heel);
			break;
		}
	const auto areaTo = [&](double from, double to)
	{
		double s = 0;
		for (size_t i = 1; i < c.size(); i++)
		{
			const double a = std::max(c[i - 1].heel, from), b = std::min(c[i].heel, to);
			if (b <= a) continue;
			s += 0.5 * (out.GZAt(a) + out.GZAt(b)) * Deg2Rad(b - a);
		}
		return s;
	};
	out.area30 = areaTo(0, 30);
	out.area40 = areaTo(0, 40);
	out.area30to40 = areaTo(30, 40);
	out.GZ30 = out.GZAt(30);

	// Undamped natural periods from the inertias the sim uses.
	const double wetPlane = area;  // the columns through the waterline
	const double rollJ = v.I.z + v.hydro.addedInertia.z, pitchJ = v.I.x + v.hydro.addedInertia.x;
	if (out.GM > 0) out.rollPeriod = 2 * kPi * std::sqrt(rollJ / (weight * out.GM));
	if (wetPlane > 0) out.heavePeriod = 2 * kPi * std::sqrt((v.mass + v.hydro.addedMass.y) / (kRho * kGrav * wetPlane));
	if (out.GML > 0) out.pitchPeriod = 2 * kPi * std::sqrt(pitchJ / (weight * out.GML));
	return out;
}
} // namespace ss
