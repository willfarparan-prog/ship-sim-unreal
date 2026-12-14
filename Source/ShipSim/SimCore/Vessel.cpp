#include "Vessel.h"

#include "Lines.h"
#include "Sky.h"  // SmoothStep

namespace ss
{
static constexpr double kAboveDeck = 30;  // m, how far up an open column floats
// The hull's yaw damping against the browser's: a little less, as the rudder's
// own sideways motion now damps the swing too. Set for about the same turning
// circles.
static constexpr double kYawGain = 0.9;
// Slamming: a bottom coming down on the water faster than this (m/s) is struck.
static constexpr double kSlamStart = 1.2;
// A planing hull's lift on each side of her V for each degree she heels that
// side down (or up): heeling flattens the deadrise under the low side and
// steepens it under the high one (Savitsky's deadrise correction gives a few
// per cent a degree at a go-fast's lift coefficient). It is what holds a deep V
// up in a hard turn at speed.
static constexpr double kDeadriseLift = 0.05;

const char* ForceParts::Name(int part)
{
	static const char* const names[Count] = {"weight", "buoyancy", "slam", "deckwater", "waves", "resistance",
		"hull", "damping", "stabilisers", "wind", "thrust", "rudder", "other"};
	return part >= 0 && part < Count ? names[part] : "?";
}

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
		out.draft = std::max(d.T - pl.y, 0.1);
		out.push = out.pushVy = 0;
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
	hydro.Init(d, mass, cg, I, T0, vMax);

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
	for (Pillar& pl : pillars) pl.vy = pl.pushVy = 0;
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
		const double prev = pl.water, prevPush = pl.push;
		if (classicHydro) pl.water = pl.push = sea->SampleHeight(r.x, r.z);
		else pl.water = sea->SampleHeights(r.x, r.z, 0.5 * pl.draft, pl.push);
		pl.vy = dt > 0 ? Clamp((pl.water - prev) / dt, -5, 5) : 0;
		pl.pushVy = dt > 0 ? Clamp((pl.push - prevPush) / dt, -5, 5) : 0;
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
	// However long a step is asked for, it is taken in ticks no longer than
	// kTick (each of kSubsteps), so a slow frame cannot upset the sums.
	const int ticks = std::max(1, static_cast<int>(std::ceil(dt / kTick - 1e-6)));
	const double each = dt / ticks;
	// The sea's clock stands at the end of the step: each tick sees its own moment.
	const double end = sea->time;
	for (int i = 0; i < ticks; i++)
	{
		sea->time = end - each * (ticks - 1 - i);
		systems.Update(*this, each, waypoint);
		Step(each);
	}
	sea->time = end;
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
	partSum = ForceParts();
	for (int i = 0; i < n; i++) Substep(h);
	for (int i = 0; i < ForceParts::Count; i++)
	{
		forces.force[i] = partSum.force[i] * (1.0 / n);
		forces.moment[i] = partSum.moment[i] * (1.0 / n);
	}

	const Vec3 rel = (vel - waterVel).Rotated(q.Inverse());
	speed = -rel.z;
	sog = std::hypot(vel.x, vel.z);
	if (sog > 0.05) cog = Wrap360(Rad2Deg(std::atan2(vel.x, -vel.z)));
	else cog = Heading();
}

void Vessel::SampleFlow(double dt)
{
	// The waves' acceleration is how the water's velocity changes at a fixed
	// spot, so it is taken where the flow points were a step ago. Differenced
	// along the hull's own track it also took the waves' slopes she runs across
	// for a push: several times the real one for a boat at 40 kt, enough to roll
	// a go-fast over. (The browser's forces keep the old way.)
	const bool fixedSpots = !classicHydro && orbOk && dt > 0 && flowWas.size() == flowPoints.size();
	flowWas.resize(flowPoints.size());
	Vec3 sum, then;
	for (size_t i = 0; i < flowPoints.size(); i++)
	{
		const Vec3 r = flowPoints[i].Rotated(q) + pos;
		double ox = 0, oz = 0;
		sea->Orbital(r.x, r.z, def->T * 0.5, ox, oz);
		sum.x += ox;
		sum.z += oz;
		if (fixedSpots)
		{
			sea->Orbital(flowWas[i].x, flowWas[i].z, def->T * 0.5, ox, oz);
			then.x += ox;
			then.z += oz;
		}
		flowWas[i] = r;
	}
	sum *= 1.0 / flowPoints.size();
	then *= 1.0 / flowPoints.size();
	if (orbOk && dt > 0)
	{
		const Vec3& now = fixedSpots ? then : sum;
		waterAcc = Vec3((now.x - orb.x) / dt, 0, (now.z - orb.z) / dt);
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

	// Each source's share of the force and moment, for the overlay and telemetry:
	// what the running totals gained since the last mark. (Read only: the sums
	// themselves are untouched.)
	Vec3 markF, markT, FB, TB;
	const auto mark = [&](int part)
	{
		const Vec3 f = F.Rotated(qInv) + FB, t = Tq.Rotated(qInv) + TB;
		partSum.force[part] += f - markF;
		partSum.moment[part] += t - markT;
		markF = f;
		markT = t;
	};
	mark(ForceParts::Weight);

	// Buoyancy.
	double wetArea = 0, wetVol = 0;
	Vec3 B;  // centre of the displaced water (world, from G) x volume
	double slamAll = 0, slamBow = 0;
	// The columns don't damp the roll (hydro.RollDamping does that): through
	// them it was damped many times over, and she never swung.
	const Vec3 rollW = classicHydro ? Vec3() : Vec3(0, 0, omega.z).Rotated(q);
	// How far she heels, degrees (+ starboard side up), for a planing hull's lift.
	const double heel = Rad2Deg(std::asin(Clamp(Vec3(1, 0, 0).Rotated(q).y, -1, 1)));
	for (Pillar& pl : pillars)
	{
		Vec3 r = pl.r.Rotated(q);
		pl.fy = 0;
		const double wetDepth = pl.water - (pos.y + r.y);
		if (wetDepth <= 0) continue;
		// Deeper in, short waves push less (the surface itself still wets her).
		const double depth = classicHydro ? wetDepth : std::max(0.0, wetDepth + (pl.push - pl.water) * std::min(wetDepth / pl.draft, 1.0));
		const double d = std::min(depth, pl.len);
		if (!pl.house) wetArea += pl.area;
		wetVol += pl.area * d;
		const double rising = vel.y + (omegaW.z * r.x - omegaW.x * r.z);
		const double vy = rising - (rollW.z * r.x - rollW.x * r.z) - pl.pushVy;
		const double damp = classicHydro ? pl.damp : pl.damp * hydro.heaveScale;
		double fy = kRho * kGrav * pl.area * d - damp * vy * std::min(d / def->T, 1.0);
		if (p.planing != 0 && u > 0)
		{
			double lift = 0.5 * kRho * pl.area * p.planing * u * u * std::min(d / 0.25, 1.0);
			if (!classicHydro && pl.r.x != 0) lift *= Clamp(1 - kDeadriseLift * heel * (pl.r.x > 0 ? 1 : -1), 0, 2);
			fy += lift;
		}
		// Slamming: struck as the bottom comes down on the water, a V hull less
		// than a flat one.
		const double zone = std::max(0.15, 0.25 * pl.draft), closing = pl.vy - rising - kSlamStart;
		if (!classicHydro && !pl.house && wetDepth < zone && closing > 0)
		{
			const double hit = std::min(kRho * (p.planing != 0 ? 0.8 : 1.2) * pl.area * closing * closing * (1 - wetDepth / zone),
				2 * kRho * kGrav * pl.area * pl.draft);
			fy += hit;
			slamAll += hit;
			if (pl.r.z < -0.2 * def->L) slamBow += hit;
		}
		// Push at the centre of the submerged part, up the hull's own vertical.
		r = Vec3(pl.r.x, pl.r.y + d * 0.5, pl.r.z).Rotated(q);
		B += r * (pl.area * d);
		pl.fy = fy;
		F.y += fy;
		Tq.x += -r.z * fy;
		Tq.z += r.x * fy;
	}
	wetFrac = wetArea / totalArea;
	slam = slamAll;
	partSum.force[ForceParts::Slam] += Vec3(0, slamAll, 0).Rotated(qInv);
	mark(ForceParts::Buoyancy);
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
	mark(ForceParts::DeckWater);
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
	buoyCentre = B.Rotated(qInv);
	mark(ForceParts::Waves);

	// Hydrodynamic forces in the body frame.
	const double dragScale = (p.planing != 0 ? 0.3 + 0.7 * wet : wet) * shallow.drag;
	// The rising keel at the bow turns part of a slam against her way.
	if (u > 0) FB.z += 0.3 * slamBow;
	if (classicHydro) FB.z += kU * u * std::fabs(u) * dragScale;
	else FB.z += (u >= 0 ? 1 : -1) * hydro.Resistance(u) * dragScale;
	mark(ForceParts::Resistance);

	const double fs = -(kV * sv * std::fabs(sv) + cV * std::fabs(u) * sv) * wet * shallow.sway;
	FB.x += fs;
	// Where the side force acts. A planing hull's skidding V lifts her outer
	// side and leans her into the turn, which the browser sets with a centre of
	// lateral resistance above G; that only comes as she gets up on the plane.
	// Slower, it acts level with G, or her drive and the hull leaned her over
	// together and she capsized turning hard from a standstill.
	double clrY = clr.y;
	if (!classicHydro && p.planing != 0) clrY *= SmoothStep(std::max(u, 0.0) / std::sqrt(kGrav * def->L), 1.0, 2.0);
	TB.z += -clrY * fs;
	mark(ForceParts::Hull);

	const double yawRate = omega.y;
	// (a planing hull riding bow-up grips harder with what is left in the water)
	const double yawGain = classicHydro ? 1.0 : (p.planing != 0 ? 1.5 : kYawGain);
	TB.y += -(cR * std::fabs(u) * yawRate + kR2 * yawRate * std::fabs(yawRate)) * yawGain * wet * shallow.sway;
	if (classicHydro)
	{
		TB.x += -I.x * p.pitchDamping * omega.x * wet;
		TB.z += -I.z * p.rollDamping * omega.z * wet;
	}
	else
	{
		TB.x += -(I.x + hydro.addedInertia.x) * p.pitchDamping * omega.x * wet;
		// (a planing hull runs with much of her bottom dry, and its lift damps the
		// roll all the same: less only once she is truly flying)
		TB.z += hydro.RollDamping(omega.z, u) * (p.planing != 0 ? Clamp(wet / 0.5, 0, 1) : wet);
		TB.y += hydro.YawDamping(yawRate) * wet;
		// (the lift is under her: none once she is on her beam ends)
		TB.x += hydro.TrimMoment(u, std::asin(Clamp(Vec3(0, 0, -1).Rotated(q).y, -1, 1))) * wet * std::max(Vec3(0, 1, 0).Rotated(q).y, 0.0);
		// The water a wave accelerates carries the added mass along too.
		mark(ForceParts::Damping);
		const Vec3 accB = waterAcc.Rotated(qInv);
		FB.x += hydro.addedMass.x * accB.x * wet;
		FB.z += hydro.addedMass.z * accB.z * wet;
		mark(ForceParts::Waves);
	}
	mark(ForceParts::Damping);
	TB.z += stabilisers.RollMoment(std::max(u, 0.0), omega.z) * wet;
	mark(ForceParts::Stabilisers);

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
	mark(ForceParts::Wind);

	// Propulsion.
	if (propWater > 0)
	{
		const double lvl = engine;
		const double thrust = classicHydro
			? (lvl >= 0 ? lvl * T0 * (1 - 0.5 * std::max(u, 0.0) / vMax) : lvl * T0 * 0.6) * systems.Power()
			: hydro.Thrust(lvl, u) * systems.Power();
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
			mark(ForceParts::Thrust);
			// Rudder in the propeller wash.
			double lift = 0;
			if (classicHydro)
			{
				const double flow = std::pow(std::max(u, 0.0), 2) + (std::max(thrust, 0.0) * 2) / (kRho * std::max(rudderArea, 1.0));
				lift = 0.5 * kRho * rudderArea * 1.3 * std::sin(2 * steer) * flow;
			}
			else
			{
				// The rudder moves sideways with the sway and the swing.
				const double side = sv + omega.y * rudderR.z - omega.z * rudderR.y;
				const Hydro::RudderForce rf = Hydro::Rudder(rudderArea, steer, u, side, thrust);
				lift = rf.side;
				FB.z += rf.drag;
				// Prop walk: a single right-handed screw kicks the stern to
				// port going astern, and a little to starboard going ahead.
				if (def->systems.engines.size() == 1)
				{
					const double walk = thrust >= 0 ? 0.008 * thrust : 0.04 * thrust;
					FB.x += walk;
					TB.y += propR.z * walk;
				}
			}
			FB.x += -lift;
			TB.y += rudderR.z * -lift;
			TB.z += -rudderR.y * -lift;
			mark(ForceParts::Rudder);
		}
	}
	mark(ForceParts::Thrust);

	systems.ThrusterForce(u, FB, TB);
	systems.AnchorForce(*this, F, Tq);
	// Mooring lines and towlines, and fenders she is lying against.
	for (Line* ln : lines) ln->Force(*this, F, Tq);
	if (fenders) FenderForce(*this, *fenders, F, Tq);
	shallow.Apply(*this, F, Tq, FB, TB);
	mark(ForceParts::Other);

	// Body-frame force/torque -> world.
	F += FB.Rotated(q);
	Tq += TB.Rotated(q);

	// Semi-implicit Euler, with added mass per body axis.
	Vec3 Fb = F.Rotated(qInv);
	const Vec3 added = classicHydro ? Vec3(m * 0.6, 0, m * 0.08) : hydro.addedMass;
	Fb.x /= m + added.x;
	Fb.y /= m + added.y;
	Fb.z /= m + added.z;
	vel += Fb.Rotated(q) * h;
	pos += vel * h;

	const Vec3 tB = Tq.Rotated(qInv);
	Vec3& w = omega;
	const Vec3 J = classicHydro ? I : I + hydro.addedInertia;
	const double gx = w.y * J.z * w.z - w.z * J.y * w.y;
	const double gy = w.z * J.x * w.x - w.x * J.z * w.z;
	const double gz = w.x * J.y * w.y - w.y * J.x * w.x;
	w.x += ((tB.x - gx) / J.x) * h;
	w.y += ((tB.y - gy) / J.y) * h;
	w.z += ((tB.z - gz) / J.z) * h;

	const double ang = w.Length() * h;
	if (ang > 1e-9)
	{
		q = q * Quat::AxisAngle(w.Normalized(), ang);
		q.Normalize();
	}
}
} // namespace ss
