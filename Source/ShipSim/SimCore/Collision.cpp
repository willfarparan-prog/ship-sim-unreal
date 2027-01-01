#include "Collision.h"

#include "Vessel.h"

namespace ss
{
static constexpr double kRestitution = 0.15;
static constexpr double kHitFriction = 0.3;

static double InvMass(const Vessel& v, const Vec3& r, const Vec3& n)
{
	Vec3 rn = r.Cross(n).Rotated(v.q.Inverse());
	rn = Vec3(rn.x / v.I.x, rn.y / v.I.y, rn.z / v.I.z).Rotated(v.q);
	return 1 / v.mass + n.Dot(rn.Cross(r));
}

static Vec3 PointVelocity(const Vessel& v, const Vec3& r) { return v.omega.Rotated(v.q).Cross(r) + v.vel; }

static void ApplyImpulse(Vessel& v, const Vec3& r, const Vec3& J)
{
	v.vel += J * (1 / v.mass);
	const Vec3 rn = r.Cross(J).Rotated(v.q.Inverse());
	v.omega.x += rn.x / v.I.x;
	v.omega.y += rn.y / v.I.y;
	v.omega.z += rn.z / v.I.z;
}

static double Resolve(Vessel& v, const Vec3& r, const Vec3& n, double pen, Vessel* other, const Vec3& rOther)
{
	// Push apart (split between two boats by mass).
	const double share = other ? other->mass / (v.mass + other->mass) : 1;
	v.pos.x += n.x * pen * share;
	v.pos.z += n.z * pen * share;
	if (other)
	{
		other->pos.x -= n.x * pen * (1 - share);
		other->pos.z -= n.z * pen * (1 - share);
	}

	Vec3 vp = PointVelocity(v, r);
	if (other) vp -= PointVelocity(*other, rOther);
	const double vn = vp.Dot(n);
	if (vn >= 0) return 0;

	double k = InvMass(v, r, n);
	if (other) k += InvMass(*other, rOther, n);
	const double j = (-(1 + kRestitution) * vn) / k;

	Vec3 t = vp - n * vn;
	t.y = 0;
	const double vt = t.Length();
	double jt = 0;
	if (vt > 1e-4)
	{
		t *= 1 / vt;
		double kt = InvMass(v, r, t);
		if (other) kt += InvMass(*other, rOther, t);
		jt = std::min(kHitFriction * j, vt / kt);
	}

	const Vec3 J = n * j - t * jt;
	ApplyImpulse(v, r, J);
	if (other) ApplyImpulse(*other, rOther, -J);
	// Hard enough, and she is holed there (the game's forces: Flooding).
	v.flooding.Hit(v, r, -vn, false);
	if (other) other->flooding.Hit(*other, rOther, -vn, false);
	return -vn;
}

static void Closest(double ax, double az, double bx, double bz, double x, double z, double& ox, double& oz)
{
	const double dx = bx - ax, dz = bz - az;
	const double len2 = dx * dx + dz * dz;
	const double t = len2 > 0 ? Clamp(((x - ax) * dx + (z - az) * dz) / len2, 0, 1) : 0;
	ox = ax + dx * t;
	oz = az + dz * t;
}

double CollideShore(Vessel& v, const std::vector<const Segment*>& shore)
{
	const double R = v.radius;
	double impact = 0;
	for (const Segment* ob : shore)
	{
		if (v.pos.x < ob->minX - R || v.pos.x > ob->maxX + R || v.pos.z < ob->minZ - R || v.pos.z > ob->maxZ + R) continue;
		for (const Vec3& p : v.contactPoints)
		{
			const Vec3 r = p.Rotated(v.q);
			const double wx = v.pos.x + r.x, wz = v.pos.z + r.z;
			double cx = 0, cz = 0;
			Closest(ob->ax, ob->az, ob->bx, ob->bz, wx, wz, cx, cz);
			const double dx = wx - cx, dz = wz - cz;
			const double d = std::hypot(dx, dz);
			if (d >= ob->r) continue;
			const Vec3 n = d > 1e-6 ? Vec3(dx / d, 0, dz / d) : Vec3(-(ob->bz - ob->az), 0, ob->bx - ob->ax).Normalized();
			impact = std::max(impact, Resolve(v, r, n, ob->r - d, nullptr, Vec3()));
		}
	}
	return impact;
}

double CollidePair(Vessel& a, Vessel& b)
{
	if (std::hypot(a.pos.x - b.pos.x, a.pos.z - b.pos.z) > a.radius + b.radius) return 0;
	double impact = 0;
	Vessel* order[2][2] = {{&a, &b}, {&b, &a}};
	for (auto& pair : order)
	{
		Vessel& p = *pair[0];
		Vessel& q = *pair[1];
		const Capsule cap = q.GetCapsule();
		for (const Vec3& pt : p.contactPoints)
		{
			const Vec3 ra = pt.Rotated(p.q);
			const double wx = p.pos.x + ra.x, wz = p.pos.z + ra.z;
			double cx = 0, cz = 0;
			Closest(cap.ax, cap.az, cap.bx, cap.bz, wx, wz, cx, cz);
			const double ex = wx - cx, ez = wz - cz;
			const double d = std::hypot(ex, ez);
			if (d >= cap.r || d <= 1e-6) continue;
			const Vec3 n(ex / d, 0, ez / d);
			// Contact point on q, relative to q's centre of gravity.
			const Vec3 rb(cx - q.pos.x + n.x * cap.r, ra.y + p.pos.y - q.pos.y, cz - q.pos.z + n.z * cap.r);
			impact = std::max(impact, Resolve(p, ra, n, cap.r - d, &q, rb));
		}
	}
	return impact;
}
} // namespace ss
