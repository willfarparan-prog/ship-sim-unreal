#include "Shallow.h"

#include "Vessel.h"

namespace ss
{
static constexpr double kBankY = 0.04, kBankN = 0.008;
static constexpr double kPassY = 0.02, kPassN = 0.005;
static constexpr double kBottomFriction = 0.35;

static double Clamp01(double x) { return std::min(std::max(x, 0.0), 1.0); }

void Shallow::Init(const Vessel& v)
{
	const BoatDef& d = *v.def;
	cb = Clamp(v.mass / (kRho * d.L * d.B * v.draft), 0.3, 0.9);
	planing = d.physics.planing != 0;
	// Contact points: the keel and bilge pillars at each station.
	struct Station { double key; int keel, port, stbd; };
	std::vector<Station> stations;
	for (int i = 0; i < static_cast<int>(v.pillars.size()); i++)
	{
		const Vessel::Pillar& pl = v.pillars[i];
		if (pl.house) continue;
		const double key = JsRound(pl.r.z * 100);
		Station* s = nullptr;
		for (Station& have : stations)
			if (have.key == key) s = &have;
		if (!s)
		{
			stations.push_back({key, i, i, i});
			s = &stations.back();
		}
		if (pl.r.y < v.pillars[s->keel].r.y) s->keel = i;
		if (pl.r.x < v.pillars[s->port].r.x) s->port = i;
		if (pl.r.x > v.pillars[s->stbd].r.x) s->stbd = i;
	}
	std::vector<bool> used(v.pillars.size(), false);
	points.clear();
	for (const Station& s : stations)
		for (int i : {s.keel, s.port, s.stbd})
			if (!used[i])
			{
				used[i] = true;
				points.push_back({v.pillars[i].r, -1e30});
			}
	const double n = static_cast<double>(points.size());
	// The ground is about 20 times as stiff as the water under her.
	kGround = (20 * kRho * kGrav * v.totalArea) / n;
	cGround = 2 * 0.6 * std::sqrt((kGround * v.mass) / n);
	Reset();
}

void Shallow::Reset()
{
	depth = 1000;
	ukc = 1000;
	squat = 0;
	squatF = 0;
	drag = 1;
	sway = 1;
	bank = 0;
	fy = 0;
	ny = 0;
	nearGround = false;
	groundN = 0;
	ground = GroundRecord();
	for (Point& p : points) p.bed = -1e30;
}

void Shallow::Update(Vessel& v, double dt)
{
	Sea& sea = *v.sea;
	const double L = v.def->L, B = v.def->B, T = v.draft;
	const double px = v.pos.x, pz = v.pos.z;
	const Vec3 ahead3 = Vec3(0, 0, -1).Rotated(v.q);
	double fx = ahead3.x, fz = ahead3.z;
	double fl = std::hypot(fx, fz);
	if (fl == 0) fl = 1;
	fx /= fl;
	fz /= fl;
	const double sx = -fz, sz = fx;

	const double dC = sea.DepthAt(px, pz);
	const double dBow = sea.DepthAt(px + fx * 0.4 * L, pz + fz * 0.4 * L);
	const double dStern = sea.DepthAt(px - fx * 0.4 * L, pz - fz * 0.4 * L);
	const double h = (2 * dC + dBow + dStern) / 4;
	depth = dC;
	ukc = std::min({dC, dBow, dStern}) - T;
	const double sh = Clamp01((3 - h / T) / 2);
	const double nearD = B / 2 + B;
	const double farD = B / 2 + 3 * B;
	const double rise = std::max(dC - 0.5 * T, 1.0);
	const auto shoal = [&](double d) { return Clamp01((dC - d) / rise); };
	const auto side = [&](double k) {
		return 0.65 * shoal(sea.DepthAt(px + sx * nearD * k, pz + sz * nearD * k)) +
		       0.35 * shoal(sea.DepthAt(px + sx * farD * k, pz + sz * farD * k));
	};
	const double wS = side(1);
	const double wP = side(-1);
	bank = wS - wP;
	const double confined = (wS + wP) / 2;

	const double u = (v.vel.x - v.waterVel.x) * fx + (v.vel.z - v.waterVel.z) * fz;
	const double q2 = 0.5 * kRho * u * u;

	sway = 1 + 1.1 * sh * sh;
	drag = 1 + 0.4 * sh * sh;

	// Squat (Barrass).
	double want = 0;
	if (!planing)
	{
		const double S = 0.1 + 0.15 * confined;
		const double vk = std::fabs(u) / kKnot;
		want = ((cb * std::pow(S, 2.0 / 3.0) * std::pow(vk, 2.08)) / 30) * Clamp01((3 - h / T) / 1.6);
	}

	// Bank effect.
	const double deep = 1 + 2 * sh * sh;
	double Y = bank * kBankY * q2 * L * T * deep;
	double N = bank * kBankN * q2 * L * L * T * deep;

	// Other hulls.
	for (const Neighbour& o : v.neighbours)
	{
		const double dx = o.pos.x - px;
		const double dz = o.pos.z - pz;
		const double d0 = 0.5 * (B + o.B);
		const double reach = (L + o.L) / 2 + 8 * d0;
		if (std::fabs(dx) > reach || std::fabs(dz) > reach) continue;
		const double ahead = dx * fx + dz * fz;
		const double abeam = dx * sx + dz * sz;
		const double gap = std::fabs(abeam) - d0;
		const double xi = ahead / ((L + o.L) / 2);
		if (std::fabs(xi) > 2) continue;
		const double c = std::cos(Deg2Rad(o.heading - v.Heading()));
		const double par = c * c;
		const double U2 = o.speed * o.speed + u * u * std::min(1.0, o.L / L);
		const double g = (1 / (1 + std::pow(std::max(gap, 0.0) / d0, 2))) * par * (1 + 4 * sh * sh);
		const double k = 0.5 * kRho * U2 * L * T * g;
		double sgn = Sign(abeam);
		if (sgn == 0) sgn = 1;
		Y += sgn * kPassY * k * std::exp(-2 * xi * xi) * (1 - 1.5 * xi * xi);
		N += -sgn * kPassN * k * L * 2.3 * xi * std::exp(-2 * xi * xi);
	}

	// Ease them in over a second or two.
	const double a = 1 - std::exp(-dt / 1.5);
	fy += (Y - fy) * a;
	ny += (N - ny) * a;
	squat += (want - squat) * a;
	squatF = kRho * kGrav * v.totalArea * (squat / 1.5);

	// Sea bed under the contact points.
	nearGround = std::min({dC, dBow, dStern}) < T + 3 + B * 0.15 || groundN > 0;
	if (nearGround)
		for (Point& p : points)
		{
			const Vec3 r = p.r.Rotated(v.q);
			p.bed = -sea.DepthAt(px + r.x, pz + r.z);
		}

	// The grounding record.
	const bool was = ground.touching;
	ground.force = groundN;
	ground.touching = groundN > 0;
	ground.aground = groundN > 0.02 * v.mass * kGrav;
	if (ground.touching && !was)
	{
		ground.contactSpeed = std::hypot(v.vel.x, v.vel.z);
		ground.worst = std::max(ground.worst, ground.contactSpeed);
		if (ground.contactSpeed > 2.5) ground.holed = true;
		v.flooding.Hit(v, hardest, ground.contactSpeed, true);
	}
	ground.time = ground.aground ? ground.time + dt : 0;
}

void Shallow::Apply(const Vessel& v, Vec3& F, Vec3& Tq, Vec3& FB, Vec3& TB)
{
	FB.x += fy;
	TB.y += ny;
	if (squatF > 0)
	{
		const double zs = -0.058 * v.def->L * std::tanh((cb - 0.7) * 10);  // - is forward
		const Vec3 r = Vec3(0, 0, zs).Rotated(v.q);
		const double f = -squatF;
		F.y += f;
		Tq.x += -r.z * f;
		Tq.z += r.x * f;
	}
	groundN = 0;
	if (!nearGround) return;
	double most = 0;
	const Vec3 w = v.omega.Rotated(v.q);
	for (const Point& p : points)
	{
		const Vec3 r = p.r.Rotated(v.q);
		const double pen = p.bed - (v.pos.y + r.y);
		if (pen <= 0) continue;
		const double vx = v.vel.x + w.y * r.z - w.z * r.y;
		const double vy = v.vel.y + w.z * r.x - w.x * r.z;
		const double vz = v.vel.z + w.x * r.y - w.y * r.x;
		const double n = kGround * pen - cGround * vy;
		if (n <= 0) continue;
		groundN += n;
		if (n > most)
		{
			most = n;
			hardest = r;
		}
		const double f = (kBottomFriction * n) / std::sqrt(vx * vx + vz * vz + 0.0004);
		const double Fx = -f * vx;
		const double Fz = -f * vz;
		F.x += Fx;
		F.y += n;
		F.z += Fz;
		Tq.x += r.y * Fz - r.z * n;
		Tq.y += r.z * Fx - r.x * Fz;
		Tq.z += r.x * n - r.y * Fx;
	}
}
} // namespace ss
