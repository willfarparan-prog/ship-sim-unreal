#include "Vessel.h"

#include "Lines.h"

namespace ss
{
static constexpr double kAboveDeck = 30;  // m, how far up an open column floats

Vessel::Vessel(const BoatDef& InDef, Sea& InSea) : def(&InDef), sea(&InSea)
{
	const BoatDef& d = *def;
	const PhysicsDef& p = d.physics;

	// Mass properties from the hull itself.
	double vol = 0, mz = 0, area = 0;
	for (const PillarDef& pl : d.pillars)
	{
		if (pl.house) continue;
		const double depth = Clamp(d.T - pl.y, 0, pl.top - pl.y);
		vol += pl.area * depth;
		mz += pl.area * depth * pl.z;
		area += pl.area;
	}
	mass = kRho * vol;
	const double lcb = mz / vol;
	cg = Vec3(0, p.KG, lcb + p.trimAft);

	// Windage.
	const double wl = d.T - p.KG;
	const double above = std::max(d.profileTop - d.T, 0.5);
	windSide = d.L * above * 0.5 * p.windSide;
	windFront = d.B * above * 0.7 * p.windFront;
	windCE = Vec3(0, wl + above * 0.35, ((d.profileMinZ + d.profileMaxZ) / 2 - cg.z) * 0.6 + p.windCEz);
	for (double sf : {0.12, 0.31, 0.5, 0.69, 0.88}) flowPoints.emplace_back(0, wl - d.T * 0.5, -d.L / 2 + sf * d.L - cg.z);

	const double m = mass;
	I = Vec3(m * std::pow(p.kPitch * d.L, 2), m * std::pow(p.kYaw * d.L, 2), m * std::pow(p.kRoll * d.B, 2));
	totalArea = area;

	for (const Vec3& pt : d.waterline) contactPoints.push_back(pt - cg);
	radius = d.L / 2 + d.B;

	for (const PillarDef& pl : d.pillars)
	{
		const double mi = (m * pl.area) / area;
		Pillar out;
		out.r = Vec3(pl.x, pl.y, pl.z) - cg;
		out.area = pl.area;
		out.len = pl.capped ? pl.top - pl.y : pl.top - pl.y + kAboveDeck;
		out.damp = 2 * p.heaveDamping * std::sqrt(kRho * kGrav * pl.area * mi);
		out.water = 0;
		out.vy = 0;
		out.house = pl.house;
		pillars.push_back(out);
	}

	propR = p.prop - cg;
	rudderR = p.rudder - cg;
	clr = Vec3(0, p.clrY - p.KG, 0);

	vMax = p.topSpeedKts * kKnot;
	T0 = p.bollardPull;
	kU = (0.5 * T0) / (vMax * vMax);
	kV = 0.5 * kRho * 0.9 * d.L * d.T * p.swayDrag;
	cV = 0.5 * kRho * d.L * d.T * p.hullLift;
	cR = 0.017 * kRho * d.T * std::pow(d.L, 3) * p.yawDamping;
	kR2 = (kRho * d.T * std::pow(d.L, 4)) / 64;
	rudderArea = p.rudderArea;

	stabilisers.Init(*this);
	systems.Init(*this);
	shallow.Init(*this);
}

void Vessel::Place(double x, double z, double headingDeg)
{
	const double h = sea->SampleHeight(x, z);
	pos = Vec3(x, h - def->T + def->physics.KG, z);
	q = Quat::AxisAngle(Vec3(0, 1, 0), -Deg2Rad(headingDeg));
	// Start out drifting with the current.
	double cx = 0, cz = 0;
	sea->Current(x, z, cx, cz);
	vel = Vec3(cx, 0, cz);
	omega = Vec3();
	orbOk = false;
	for (Pillar& pl : pillars) pl.vy = 0;
	deckWater.Reset();
	stabilisers.angle = 0;
	systems.Moved();
	// Picked up and put down elsewhere: any lines are let go.
	while (!lines.empty()) lines.back()->Release();
	fender = Berthing();
	shallow.Reset();
	SampleWater(0);
	wetFrac0 = WettedFraction();
}

void Vessel::Reset()
{
	const double hdg = Heading();
	throttleCmd = 0;
	engine = 0;
	steerCmd = 0;
	steer = 0;
	systems.Reset();
	Place(pos.x, pos.z, hdg);
}

Capsule Vessel::GetCapsule() const
{
	Capsule c;
	c.r = def->B / 2;
	const Vec3 a = Vec3(0, 0, -(def->L / 2 - c.r) - cg.z).Rotated(q);
	const Vec3 b = Vec3(0, 0, def->L / 2 - c.r - cg.z).Rotated(q);
	c.ax = pos.x + a.x;
	c.az = pos.z + a.z;
	c.bx = pos.x + b.x;
	c.bz = pos.z + b.z;
	return c;
}

Neighbour Vessel::AsNeighbour() const
{
	Neighbour n;
	n.pos = pos;
	n.vel = vel;
	n.heading = Heading();
	n.speed = speed;
	n.L = def->L;
	n.B = def->B;
	return n;
}

double Vessel::Heading() const
{
	const Vec3 f = Vec3(0, 0, -1).Rotated(q);
	return Wrap360(Rad2Deg(std::atan2(f.x, -f.z)));
}

void Vessel::Attitude(double& pitch, double& roll) const
{
	const Vec3 e = EulerYXZ(q);
	pitch = Rad2Deg(e.x);
	roll = -Rad2Deg(e.z);
}

void Vessel::SampleWater(double dt)
{
	for (Pillar& pl : pillars)
	{
		const Vec3 r = pl.r.Rotated(q) + pos;
		const double prev = pl.water;
		pl.water = sea->SampleHeight(r.x, r.z);
		pl.vy = dt > 0 ? Clamp((pl.water - prev) / dt, -5, 5) : 0;
	}
	const Vec3 r = propR.Rotated(q) + pos;
	propWater = sea->SampleHeight(r.x, r.z) - r.y;
}

double Vessel::WettedFraction() const
{
	double wet = 0;
	for (const Pillar& pl : pillars)
	{
		if (pl.house) continue;
		const Vec3 r = pl.r.Rotated(q) + pos;
		if (pl.water > r.y) wet += pl.area;
	}
	return wet / totalArea;
}

void Vessel::Tick(double dt, const Waypoint* waypoint)
{
	systems.Update(*this, dt, waypoint);
	Step(dt);
}

void Vessel::Step(double dt)
{
	const PhysicsDef& p = def->physics;
	// Engine and steering gear lag behind the helm.
	const double er = dt / p.engineLag;
	const double cmd = systems.Power() > 0 ? throttleCmd : 0;
	engine += Clamp(cmd - engine, -er, er);
	const double target = steerCmd * Deg2Rad(p.maxSteer);
	const double sr = Deg2Rad(p.steerRate) * dt;
	steer += Clamp(target - steer, -sr, sr);

	SampleWater(dt);
	SampleFlow(dt);
	shallow.Update(*this, dt);
	deckWater.Update(*this, dt);
	stabilisers.Update(*this, dt);
	// Winches on the lines (each line once: by the boat at its first end).
	for (Line* ln : lines)
		if ((ln->a.body ? ln->a.body : ln->b.body) == this) ln->Update(dt);
	const int n = std::max(1, static_cast<int>(JsRound(dt / (kTick / kSubsteps))));
	const double h = dt / n;
	for (int i = 0; i < n; i++) Substep(h);

	const Vec3 rel = (vel - waterVel).Rotated(q.Inverse());
	speed = -rel.z;
	sog = std::hypot(vel.x, vel.z);
	if (sog > 0.05) cog = Wrap360(Rad2Deg(std::atan2(vel.x, -vel.z)));
	else cog = Heading();
}

void Vessel::SampleFlow(double dt)
{
	Vec3 sum;
	for (const Vec3& fp : flowPoints)
	{
		const Vec3 r = fp.Rotated(q) + pos;
		double ox = 0, oz = 0;
		sea->Orbital(r.x, r.z, def->T * 0.5, ox, oz);
		sum.x += ox;
		sum.z += oz;
	}
	sum *= 1.0 / flowPoints.size();
	if (orbOk && dt > 0)
	{
		waterAcc = Vec3((sum.x - orb.x) / dt, 0, (sum.z - orb.z) / dt);
		const double len = waterAcc.Length();
		if (len > 8) waterAcc *= 8 / len;
	}
	else waterAcc = Vec3();
	orb = sum;
	orbOk = dt > 0;
	double cx = 0, cz = 0;
	sea->Current(pos.x, pos.z, cx, cz);
	current = Vec3(cx, 0, cz);
	waterVel = Vec3(sum.x + cx, 0, sum.z + cz);
	// Gusts: two slow beats, about +-15%.
	const double t = sea->time;
	gust = 1 + 0.1 * std::sin(t * 0.31 + mass * 1e-3) + 0.06 * std::sin(t * 1.13 + 2.1);
}

void Vessel::Substep(double h)
{
	const PhysicsDef& p = def->physics;
	const double m = mass;
	const Quat qInv = q.Inverse();

	Vec3 F(0, -m * kGrav, 0);  // world force at G
	Vec3 Tq;                   // world torque about G
	const Vec3 omegaW = omega.Rotated(q);

	const Vec3 vB = (vel - waterVel).Rotated(qInv);
	const double u = -vB.z;
	const double sv = vB.x;

	// Buoyancy.
	double wetArea = 0, wetVol = 0;
	Vec3 B;  // centre of the displaced water (world, from G) x volume
	for (const Pillar& pl : pillars)
	{
		Vec3 r = pl.r.Rotated(q);
		const double depth = pl.water - (pos.y + r.y);
		if (depth <= 0) continue;
		const double d = std::min(depth, pl.len);
		if (!pl.house) wetArea += pl.area;
		wetVol += pl.area * d;
		const double vy = vel.y + (omegaW.z * r.x - omegaW.x * r.z) - pl.vy;
		double fy = kRho * kGrav * pl.area * d - pl.damp * vy * std::min(d / def->T, 1.0);
		if (p.planing != 0 && u > 0) fy += 0.5 * kRho * pl.area * p.planing * u * u * std::min(d / 0.25, 1.0);
		// Push at the centre of the submerged part, up the hull's own vertical.
		r = Vec3(pl.r.x, pl.r.y + d * 0.5, pl.r.z).Rotated(q);
		B += r * (pl.area * d);
		F.y += fy;
		Tq.x += -r.z * fy;
		Tq.z += r.x * fy;
	}
	wetFrac = wetArea / totalArea;
	const double wet = Clamp(wetFrac / wetFrac0, 0, 1);
	// Water shipped on deck weighs the boat down where it lies.
	if (deckWater.volume > 0)
	{
		const double fy = -kRho * kGrav * deckWater.volume;
		const Vec3 r = deckWater.centroid.Rotated(q);
		F.y += fy;
		Tq.x += -r.z * fy;
		Tq.z += r.x * fy;
	}
	// Froude-Krylov: passing waves push the hull.
	if (wetVol > 0)
	{
		const double fx = kRho * wetVol * waterAcc.x;
		const double fz = kRho * wetVol * waterAcc.z;
		B *= 1 / wetVol;
		F.x += fx;
		F.z += fz;
		Tq.x += B.y * fz;
		Tq.y += B.z * fx - B.x * fz;
		Tq.z += -B.y * fx;
	}

	// Hydrodynamic forces in the body frame.
	Vec3 FB, TB;
	const double dragScale = (p.planing != 0 ? 0.3 + 0.7 * wet : wet) * shallow.drag;
	FB.z += kU * u * std::fabs(u) * dragScale;

	const double fs = -(kV * sv * std::fabs(sv) + cV * std::fabs(u) * sv) * wet * shallow.sway;
	FB.x += fs;
	TB.z += -clr.y * fs;

	const double yawRate = omega.y;
	TB.y += -(cR * std::fabs(u) * yawRate + kR2 * yawRate * std::fabs(yawRate)) * wet * shallow.sway;
	TB.x += -I.x * p.pitchDamping * omega.x * wet;
	TB.z += -I.z * p.rollDamping * omega.z * wet;
	TB.z += stabilisers.RollMoment(std::max(u, 0.0), omega.z) * wet;

	// Wind.
	const double wa = Deg2Rad(sea->windFrom);
	const double U = sea->windSpeed * gust;
	windRel = Vec3(-U * std::sin(wa) - vel.x, 0, U * std::cos(wa) - vel.z).Rotated(qInv);
	const double fwx = 0.5 * kRhoAir * 0.9 * windSide * windRel.x * std::fabs(windRel.x);
	const double fwz = 0.5 * kRhoAir * 0.7 * windFront * windRel.z * std::fabs(windRel.z);
	FB.x += fwx;
	FB.z += fwz;
	TB.y += windCE.z * fwx;
	TB.z += -windCE.y * fwx;
	TB.x += windCE.y * fwz;

	// Propulsion.
	if (propWater > 0)
	{
		const double lvl = engine;
		const double thrust = (lvl >= 0 ? lvl * T0 * (1 - 0.5 * std::max(u, 0.0) / vMax) : lvl * T0 * 0.6) * systems.Power();
		// Twin screws with one engine stopped push off the centreline.
		TB.y += systems.ThrustX() * thrust;
		if (p.vectorSteering)
		{
			const double fx = -std::sin(steer) * thrust;
			const double fz = -std::cos(steer) * thrust;
			FB.x += fx;
			FB.z += fz;
			TB.x += propR.y * fz;
			TB.y += propR.z * fx - propR.x * fz;
			TB.z += -propR.y * fx;
		}
		else
		{
			FB.z += -thrust;
			TB.x += propR.y * -thrust;
			// Rudder in the propeller wash.
			const double flow = std::pow(std::max(u, 0.0), 2) + (std::max(thrust, 0.0) * 2) / (kRho * std::max(rudderArea, 1.0));
			const double lift = 0.5 * kRho * rudderArea * 1.3 * std::sin(2 * steer) * flow;
			FB.x += -lift;
			TB.y += rudderR.z * -lift;
			TB.z += -rudderR.y * -lift;
		}
	}

	systems.ThrusterForce(u, FB, TB);
	systems.AnchorForce(*this, F, Tq);
	// Mooring lines and towlines, and fenders she is lying against.
	for (Line* ln : lines) ln->Force(*this, F, Tq);
	if (fenders) FenderForce(*this, *fenders, F, Tq);
	shallow.Apply(*this, F, Tq, FB, TB);

	// Body-frame force/torque -> world.
	F += FB.Rotated(q);
	Tq += TB.Rotated(q);

	// Semi-implicit Euler, with added mass per body axis.
	Vec3 Fb = F.Rotated(qInv);
	Fb.x /= m * 1.6;
	Fb.y /= m * 1.0;
	Fb.z /= m * 1.08;
	vel += Fb.Rotated(q) * h;
	pos += vel * h;

	const Vec3 tB = Tq.Rotated(qInv);
	Vec3& w = omega;
	const double gx = w.y * I.z * w.z - w.z * I.y * w.y;
	const double gy = w.z * I.x * w.x - w.x * I.z * w.z;
	const double gz = w.x * I.y * w.y - w.y * I.x * w.x;
	w.x += ((tB.x - gx) / I.x) * h;
	w.y += ((tB.y - gy) / I.y) * h;
	w.z += ((tB.z - gz) / I.z) * h;

	const double ang = w.Length() * h;
	if (ang > 1e-9)
	{
		q = q * Quat::AxisAngle(w.Normalized(), ang);
		q.Normalize();
	}
}
} // namespace ss
