#include "Fenders.h"

#include "Vessel.h"

namespace ss
{
FenderLine MakeFenderLine(double ax, double az, double bx, double bz, double reach, double travel, double load, double rebound)
{
	FenderLine f;
	f.ax = ax;
	f.az = az;
	f.bx = bx;
	f.bz = bz;
	f.reach = reach;
	f.travel = travel;
	f.load = load;
	f.rebound = rebound;
	f.minX = std::min(ax, bx) - reach;
	f.maxX = std::max(ax, bx) + reach;
	f.minZ = std::min(az, bz) - reach;
	f.maxZ = std::max(az, bz) + reach;
	return f;
}

void FenderForce(Vessel& v, const std::vector<FenderLine>& fenders, Vec3& F, Vec3& Tq)
{
	if (fenders.empty()) return;
	const BoatDef& d = *v.def;
	Berthing& rec = v.fender;
	const double R = d.L / 2 + d.B;
	double total = 0, squeeze = 0, closing = 0;
	bool touching = false;
	const Vec3 w = v.omega.Rotated(v.q);
	for (const FenderLine& fl : fenders)
	{
		if (v.pos.x < fl.minX - R || v.pos.x > fl.maxX + R || v.pos.z < fl.minZ - R || v.pos.z > fl.maxZ + R) continue;
		const double dx = fl.bx - fl.ax, dz = fl.bz - fl.az;
		const double len2 = dx * dx + dz * dz;
		for (const Vec3& model : d.fenderPoints)
		{
			// Felt a little above the waterline, round the hull a metre apart.
			const Vec3 r = (Vec3(model.x, model.y + 0.4, model.z) - v.cg).Rotated(v.q);
			const double px = v.pos.x + r.x, pz = v.pos.z + r.z;
			const double t = len2 > 0 ? ((px - fl.ax) * dx + (pz - fl.az) * dz) / len2 : 0;
			if (t < 0 || t > 1) continue;  // fenders only along the face itself
			const double ex = px - (fl.ax + dx * t), ez = pz - (fl.az + dz * t);
			const double dist = std::hypot(ex, ez);
			if (dist >= fl.reach || dist < 1e-6) continue;
			const double nx = ex / dist, nz = ez / dist;
			const double s = fl.reach - dist;
			touching = true;
			squeeze = std::max(squeeze, s);
			// Speed of this point of the hull toward the pier (+ = closing).
			const Vec3 pv = w.Cross(r) + v.vel;
			const double vn = -(pv.x * nx + pv.z * nz);
			closing = std::max(closing, vn);
			const double x = s / fl.travel;
			double f = fl.load * (x <= 1 ? x : 1 + 20 * (x - 1)) * d.fenderStep;
			if (vn < 0) f *= fl.rebound;
			const double fx = nx * f, fz = nz * f;
			F.x += fx;
			F.z += fz;
			Tq.x += r.y * fz;
			Tq.y += r.z * fx - r.x * fz;
			Tq.z += -r.y * fx;
			total += f;
		}
	}
	if (touching && !rec.touching)
	{
		rec.hitSpeed = closing;
		rec.maxHit = std::max(rec.maxHit, closing);
	}
	rec.touching = touching;
	rec.force = total;
	rec.squeeze = squeeze;
	rec.peakForce = std::max(rec.peakForce, total);
	rec.peakSqueeze = std::max(rec.peakSqueeze, squeeze);
}
} // namespace ss
