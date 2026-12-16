#include "Vessel.h"

#include "Lines.h"
#include "Sky.h"  // SmoothStep

#include <algorithm>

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
// The trim (radians, about 4 degrees) a planing hull's lift is set for: her
// lift grows with the angle her bottom meets the water at, so a column coming
// down onto the water at w m/s meets it w/u steeper and is pushed back
// harder (and one lifting away, less). At speed that damps her pitching and
// her landings far more than the water's own resistance does.
static constexpr double kPlaningTrim = 0.07;
// How far her vertical still points up (the cosine of her heel) when her
// engines run as usual; they die away from here to on her beam ends.
static constexpr double kEnginesStop = 0.34;
// A deckhouse keeps the sea out until she lies over far enough for it to come
// in at the doors and windows: from this heel (degrees) it starts to flood...
static constexpr double kHouseFloods = 50;
// ...and by this one it is full, and pushes no more.
static constexpr double kHouseFull = 80;

const char* ForceParts::Name(int part)
{
	static const char* const names[Count] = {"weight", "buoyancy", "slam", "deckwater", "waves", "resistance",
		"hull", "damping", "stabilisers", "wind", "thrust", "rudder", "other", "flood"};
	return part >= 0 && part < Count ? names[part] : "?";
}

Vessel::Vessel(const BoatDef& InDef, Sea& InSea) : def(&InDef), sea(&InSea)
{
	Build(1);
}

void Vessel::SetLoad(double InLoad)
{
	const double x = pos.x, z = pos.z, hdg = Heading();
	Build(InLoad);
	Place(x, z, hdg);
}

void Vessel::Build(double InLoad)
{
	const BoatDef& d = *def;
	const PhysicsDef& p = d.physics;
	pillars.clear();
	flares.clear();
	flowPoints.clear();
	contactPoints.clear();
	pillarFlow.clear();
	flowWas.clear();
	flowVel.clear();
	flowAcc.clear();
	orbOk = false;

	// Mass properties from the hull itself, at her design draught.
	double vol = 0, mz = 0, area = 0;
	for (const PillarDef& pl : d.pillars)
	{
		if (pl.house) continue;
		const double depth = Clamp(d.T - pl.y, 0, pl.top - pl.y);
		vol += pl.area * depth;
		mz += pl.area * depth * pl.z;
		area += pl.area;
	}
	fullMass = kRho * vol;
	const double lcb = mz / vol;
	fullCg = Vec3(0, classicHydro ? p.classicKG : p.KG, lcb + p.trimAft);

	// How she is loaded (the browser's forces know only her design load).
	load = classicHydro ? 1.0 : Clamp(InLoad, 0.0, 1.0);
	if (load >= 1)
	{
		mass = fullMass;
		cg = fullCg;
		draft = d.T;
	}
	else
	{
		// Her lightship is what is left of her full-load weight and G without the cargo.
		const LoadDef& ld = p.load;
		const double cargoFull = ld.deadweight * fullMass, light = fullMass - cargoFull;
		const Vec3 cargoAtFull(0, ld.cargoKG, fullCg.z + ld.cargoLCG);
		const Vec3 lightG = (fullCg * fullMass - cargoAtFull * cargoFull) * (1 / light);
		// Part-laden, the cargo's centre is lower (holds and tanks fill from the bottom).
		const double cargo = cargoFull * load;
		const Vec3 cargoG(0, ld.cargoFloor + load * (ld.cargoKG - ld.cargoFloor), cargoAtFull.z);
		// With little cargo she takes ballast water to stay down and upright.
		const double water = ld.ballast * fullMass * std::max(0.0, 1 - 2 * load);
		const Vec3 waterG(0, ld.ballastKG, fullCg.z + ld.ballastLCG);
		mass = light + cargo + water;
		cg = (lightG * light + cargoG * cargo + waterG * water) * (1 / mass);
		// Slack tanks part-way through: their free surfaces act as if G were higher.
		cg.y += ld.slackFSM * (fullMass / mass) * 4 * load * (1 - load);
		// Her draught, level: where the hull displaces her weight.
		const double want = mass / kRho;
		double lo = 0, hi = d.T * 1.5;
		for (int it = 0; it < 40; it++)
		{
			const double t = (lo + hi) / 2;
			double v = 0;
			for (const PillarDef& pl : d.pillars)
				if (!pl.house) v += pl.area * Clamp(t - pl.y, 0, pl.top - pl.y);
			(v < want ? lo : hi) = t;
		}
		draft = (lo + hi) / 2;
	}
	fullness = Clamp(mass / (kRho * d.L * d.B * std::max(draft, 0.1)), 0.3, 0.9);
	windCoef = WindCoefficients{p.windCdt, p.windCdl, p.windDelta};

	// Windage: more of her stands out of the water the lighter she floats.
	const double wl = draft - cg.y;
	const double above = std::max(d.profileTop - draft, 0.5);
	windSide = d.L * above * 0.5 * p.windSide;
	windFront = d.B * above * 0.7 * p.windFront;
	windCE = Vec3(0, wl + above * 0.35, ((d.profileMinZ + d.profileMaxZ) / 2 - cg.z) * 0.6 + p.windCEz);
	for (double sf : {0.12, 0.31, 0.5, 0.69, 0.88}) flowPoints.emplace_back(0, wl - draft * 0.5, -d.L / 2 + sf * d.L - cg.z);

	const double m = mass;
	I = Vec3(m * std::pow(p.kPitch * d.L, 2), m * std::pow(p.kYaw * d.L, 2), m * std::pow(p.kRoll * d.B, 2));
	totalArea = area;

	for (const Vec3& pt : d.waterline) contactPoints.push_back(pt - cg);
	radius = d.L / 2 + d.B;

	// Each column's footprint. The hull's stand in rows across her, evenly
	// spaced along, so each is as long as the spacing; a house's columns
	// stand in rows across too, but not evenly along, so each is as wide as
	// its share of its row.
	std::vector<double> zs;
	for (const PillarDef& pl : d.pillars)
		if (!pl.house) zs.push_back(pl.z);
	std::sort(zs.begin(), zs.end());
	zs.erase(std::unique(zs.begin(), zs.end(), [](double a, double b) { return std::fabs(a - b) < 1e-6; }), zs.end());
	const auto footprint = [&](const PillarDef& pl, double& dx, double& dz)
	{
		const double square = std::sqrt(pl.area);
		if (!pl.house)
		{
			dz = square;
			double gap = 1e30;
			for (double z : zs)
				if (std::fabs(z - pl.z) > 1e-6) gap = std::min(gap, std::fabs(z - pl.z));
			if (gap < 1e30) dz = gap;
			dx = pl.area / dz;
			return;
		}
		double left = 1e30, right = 1e30;
		for (const PillarDef& o : d.pillars)
		{
			if (!o.house || &o == &pl || std::fabs(o.z - pl.z) > 1e-6) continue;
			if (o.x < pl.x) left = std::min(left, pl.x - o.x);
			else right = std::min(right, o.x - pl.x);
		}
		if (left >= 1e30 && right >= 1e30) dx = square;
		else dx = left >= 1e30 ? right : right >= 1e30 ? left : (left + right) / 2;
		dx = Clamp(dx, 0.2 * square, 5 * square);
		dz = pl.area / dx;
	};

	for (const PillarDef& pl : d.pillars)
	{
		const double mi = (m * pl.area) / area;
		Pillar out;
		footprint(pl, out.dx, out.dz);
		out.r = Vec3(pl.x, pl.y, pl.z) - cg;
		out.area = pl.area;
		out.lenClassic = pl.capped ? pl.top - pl.y : pl.top - pl.y + kAboveDeck;
		// An open deck holds the sea off as high as its bulwark (the water that
		// comes over it is DeckWater's): the nearest stretch of gunwale.
		double bulwark = 0;
		if (!pl.capped)
		{
			double best = 1e30;
			for (const EdgeDef& e : d.edges)
			{
				const double dist = std::hypot(e.x - pl.x, e.z - pl.z);
				if (dist < best)
				{
					best = dist;
					bulwark = Clamp(e.y - pl.top, 0, 3);
				}
			}
		}
		out.len = pl.top - pl.y + bulwark;
		out.damp = 2 * p.heaveDamping * std::sqrt(kRho * kGrav * pl.area * mi);
		out.water = 0;
		out.vy = 0;
		out.house = pl.house;
		out.draft = std::max(draft - pl.y, 0.1);
		out.push = out.pushVy = 0;
		pillars.push_back(out);
	}

	// The flare, each side of each station, beside the outermost hull column
	// there, and as high as that column reaches (its bulwark too).
	for (const FlareDef& f : d.flare)
		for (const double side : {1.0, -1.0})
		{
			int beside = -1;
			for (size_t i = 0; i < d.pillars.size(); i++)
			{
				const PillarDef& pl = d.pillars[i];
				if (pl.house || std::fabs(pl.z - f.z) > f.dz / 2 || pl.x * side <= 0) continue;
				if (beside < 0 || pl.x * side > d.pillars[beside].x * side) beside = static_cast<int>(i);
			}
			if (beside < 0) continue;
			std::vector<std::pair<double, double>> poly = f.pts;
			const double top = std::max(d.pillars[beside].y + pillars[beside].len, poly.back().second);
			if (top > poly.back().second + 1e-3) poly.emplace_back(poly.back().first, top);
			// A fan from the top of the columns' side.
			const auto at = [&](double x, double y) { return Vec3(x * side, y, f.z - f.dz / 2) - cg; };
			const Vec3 hinge = at(poly.front().first, top);
			Flare out;
			out.dz = f.dz;
			out.pillar = beside;
			for (size_t i = 0; i + 1 < poly.size(); i++)
			{
				const Vec3 a = at(poly[i].first, poly[i].second), b = at(poly[i + 1].first, poly[i + 1].second);
				if ((a - hinge).Cross(b - hinge).Length() < 1e-6) continue;
				out.tris.insert(out.tris.end(), {hinge, a, b});
			}
			if (!out.tris.empty()) flares.push_back(out);
		}

	for (const Pillar& pl : pillars)
	{
		int best = 0;
		for (size_t i = 1; i < flowPoints.size(); i++)
			if (std::fabs(flowPoints[i].z - pl.r.z) < std::fabs(flowPoints[best].z - pl.r.z)) best = static_cast<int>(i);
		pillarFlow.push_back(best);
	}

	propR = p.prop - cg;
	rudderR = p.rudder - cg;
	clr = Vec3(0, p.clrY - cg.y, 0);

	vMax = p.topSpeedKts * kKnot;
	T0 = p.bollardPull;
	kU = (0.5 * T0) / (vMax * vMax);
	kV = 0.5 * kRho * 0.9 * d.L * d.T * p.swayDrag;
	cV = 0.5 * kRho * d.L * d.T * p.hullLift;
	cR = 0.017 * kRho * d.T * std::pow(d.L, 3) * p.yawDamping;
	kR2 = (kRho * d.T * std::pow(d.L, 4)) / 64;
	rudderArea = p.rudderArea;
	if (load >= 1) hydro.Init(d, mass, cg, I, T0, vMax);
	else
	{
		// Calibrated at her design load, then fitted to this one.
		const Vec3 Ifull(fullMass * std::pow(p.kPitch * d.L, 2), fullMass * std::pow(p.kYaw * d.L, 2), fullMass * std::pow(p.kRoll * d.B, 2));
		hydro.Init(d, fullMass, fullCg, Ifull, T0, vMax);
		hydro.Fit(d, mass, draft, cg, I, fullMass);
	}

	stabilisers.Init(*this);
	// (her engines, fuel and the like are kept when she is loaded again)
	if (systems.engines.empty()) systems.Init(*this);
	else systems.Refit(*this);
	shallow.Init(*this);
	flooding.Init(*this, load);
	drift.Reset();
}

namespace
{
	// The part of a tetrahedron under level water, added to vol and to mom (the
	// volume times its centre). d is each corner's depth under the surface.
	void AddTet(const Vec3& a, const Vec3& b, const Vec3& c, const Vec3& e, double sign, double& vol, Vec3& mom)
	{
		const double v = std::fabs((b - a).Dot((c - a).Cross(e - a))) / 6 * sign;
		vol += v;
		mom += (a + b + c + e) * (v / 4);
	}

	void ClipTet(const Vec3 (&p)[4], const double (&d)[4], double& vol, Vec3& mom)
	{
		int wet[4], dry[4], nw = 0, nd = 0;
		for (int i = 0; i < 4; i++)
		{
			if (d[i] > 0) wet[nw++] = i;
			else dry[nd++] = i;
		}
		// Where the surface crosses the edge from corner i to corner j.
		const auto cut = [&](int i, int j) { return p[i] + (p[j] - p[i]) * (d[i] / (d[i] - d[j])); };
		if (nw == 0) return;
		if (nw == 4) AddTet(p[0], p[1], p[2], p[3], 1, vol, mom);
		else if (nw == 1)
		{
			const int i = wet[0];
			AddTet(p[i], cut(i, dry[0]), cut(i, dry[1]), cut(i, dry[2]), 1, vol, mom);
		}
		else if (nw == 3)
		{
			// All of it, less the dry tip.
			const int k = dry[0];
			AddTet(p[0], p[1], p[2], p[3], 1, vol, mom);
			AddTet(p[k], cut(k, wet[0]), cut(k, wet[1]), cut(k, wet[2]), -1, vol, mom);
		}
		else
		{
			// A wedge: the triangles (i, ik, il) and (j, jk, jl), in three pieces.
			const int i = wet[0], j = wet[1], k = dry[0], l = dry[1];
			const Vec3 a0 = p[i], a1 = cut(i, k), a2 = cut(i, l);
			const Vec3 b0 = p[j], b1 = cut(j, k), b2 = cut(j, l);
			AddTet(a0, a1, a2, b0, 1, vol, mom);
			AddTet(a1, a2, b0, b1, 1, vol, mom);
			AddTet(a2, b0, b1, b2, 1, vol, mom);
		}
	}
} // namespace

bool Vessel::Submerged(const Pillar& pl, const Quat& q, double y, double water, double& vol, Vec3& centre)
{
	vol = 0;
	centre = Vec3();
	// The box's corners, from G (world axes); corner k is +x if bit 0, +y
	// (up the column) if bit 1, +z if bit 2.
	const Vec3 ex = Vec3(pl.dx, 0, 0).Rotated(q), ey = Vec3(0, pl.len, 0).Rotated(q), ez = Vec3(0, 0, pl.dz).Rotated(q);
	const Vec3 base = pl.r.Rotated(q) - ex * 0.5 - ez * 0.5;
	Vec3 c[8];
	double d[8];
	int under = 0;
	for (int k = 0; k < 8; k++)
	{
		c[k] = base + (k & 1 ? ex : Vec3()) + (k & 2 ? ey : Vec3()) + (k & 4 ? ez : Vec3());
		d[k] = water - (y + c[k].y);
		if (d[k] > 0) under++;
	}
	if (under == 0) return false;
	if (under == 8)
	{
		vol = pl.area * pl.len * (pl.house ? HouseTight(q) : 1);
		centre = base + (ex + ey + ez) * 0.5;
		return vol > 0;
	}
	// Six tetrahedra round the diagonal from corner 0 to corner 7.
	static constexpr int kTets[6][4] = {{0, 1, 3, 7}, {0, 1, 5, 7}, {0, 2, 3, 7}, {0, 2, 6, 7}, {0, 4, 5, 7}, {0, 4, 6, 7}};
	Vec3 mom;
	for (const auto& t : kTets)
	{
		const Vec3 p[4] = {c[t[0]], c[t[1]], c[t[2]], c[t[3]]};
		const double dd[4] = {d[t[0]], d[t[1]], d[t[2]], d[t[3]]};
		ClipTet(p, dd, vol, mom);
	}
	if (vol <= 1e-12)
	{
		vol = 0;
		return false;
	}
	centre = mom * (1 / vol);
	if (pl.house) vol *= HouseTight(q);
	return vol > 0;
}

bool Vessel::Submerged(const Flare& f, const Quat& q, double y, double water, double& vol, Vec3& centre)
{
	vol = 0;
	centre = Vec3();
	const Vec3 ez = Vec3(0, 0, f.dz).Rotated(q);
	Vec3 mom;
	for (size_t i = 0; i + 2 < f.tris.size(); i += 3)
	{
		// The prism's corners (0-2 forward, 3-5 aft) and their depths.
		Vec3 c[6];
		double d[6];
		int under = 0;
		for (int k = 0; k < 3; k++)
		{
			c[k] = f.tris[i + k].Rotated(q);
			c[k + 3] = c[k] + ez;
		}
		for (int k = 0; k < 6; k++)
		{
			d[k] = water - (y + c[k].y);
			if (d[k] > 0) under++;
		}
		if (under == 0) continue;
		static constexpr int kTets[3][4] = {{0, 1, 2, 3}, {1, 2, 3, 4}, {2, 3, 4, 5}};
		for (const auto& t : kTets)
		{
			const Vec3 p[4] = {c[t[0]], c[t[1]], c[t[2]], c[t[3]]};
			const double dd[4] = {d[t[0]], d[t[1]], d[t[2]], d[t[3]]};
			ClipTet(p, dd, vol, mom);
		}
	}
	if (vol <= 1e-12)
	{
		vol = 0;
		return false;
	}
	centre = mom * (1 / vol);
	return true;
}

double Vessel::HouseTight(const Quat& q)
{
	const double up = Vec3(0, 1, 0).Rotated(q).y;
	return SmoothStep(up, std::cos(Deg2Rad(kHouseFull)), std::cos(Deg2Rad(kHouseFloods)));
}

void Vessel::Place(double x, double z, double headingDeg)
{
	const double h = sea->SampleHeight(x, z);
	pos = Vec3(x, h - draft + cg.y, z);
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
	flooding.Reset();
	drift.Reset();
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
	if (!classicHydro) drift.Update(*this, *sea);
	shallow.Update(*this, dt);
	deckWater.Update(*this, dt);
	flooding.Update(*this, dt);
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

	// Sunk: she settles under the surface and lies there (in deep water she
	// would go on to the bottom, far out of sight).
	if (flooding.sunk)
	{
		const double below = sea->SampleHeight(pos.x, pos.z) - 12 - pos.y;
		if (below > 0)
		{
			vel = Vec3();
			omega = Vec3();
			pos.y += below;
		}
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
	flowVel.resize(flowPoints.size());
	flowAcc.assign(flowPoints.size(), Vec3());
	Vec3 sum, then;
	for (size_t i = 0; i < flowPoints.size(); i++)
	{
		const Vec3 r = flowPoints[i].Rotated(q) + pos;
		double ox = 0, oz = 0;
		sea->Orbital(r.x, r.z, def->T * 0.5, ox, oz);
		sum.x += ox;
		sum.z += oz;
		const Vec3 here(ox, 0, oz);
		if (fixedSpots)
		{
			sea->Orbital(flowWas[i].x, flowWas[i].z, def->T * 0.5, ox, oz);
			then.x += ox;
			then.z += oz;
			Vec3 acc = (Vec3(ox, 0, oz) - flowVel[i]) * (1 / dt);
			const double len = acc.Length();
			if (len > 8) acc *= 8 / len;
			flowAcc[i] = acc;
		}
		flowVel[i] = here;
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
	// The same for each stretch of hull round a flow point (new forces).
	std::vector<double> segVol(flowPoints.size(), 0.0);
	std::vector<Vec3> segB(flowPoints.size());
	double slamAll = 0, slamBow = 0;
	// The power her own heaving and pitching radiates as waves (W): the
	// columns' damping on the hull's own vertical speed (the waves passing a
	// hull that doesn't move are the reflection's part, WaveDrift's).
	double radiated = 0;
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
		// The part of the column under water, and the middle of it (the browser's
		// forces: straight down from the foot, pushing up the column, which at a
		// large heel is far from the hull).
		double d = 0;
		Vec3 at;
		if (classicHydro)
		{
			if (wetDepth <= 0) continue;
			d = std::min(wetDepth, pl.lenClassic);
			at = Vec3(pl.r.x, pl.r.y + d * 0.5, pl.r.z).Rotated(q);
		}
		else
		{
			// Deeper in, short waves push less (the surface itself still wets her).
			const double level = pl.water + (pl.push - pl.water) * Clamp(wetDepth / pl.draft, 0, 1);
			double vol = 0;
			if (!Submerged(pl, q, pos.y, level, vol, at)) continue;
			d = vol / pl.area;
		}
		// (her wetted share counts the columns standing in the water)
		if (!pl.house && wetDepth > 0) wetArea += pl.area;
		wetVol += pl.area * d;
		const double rising = vel.y + (omegaW.z * r.x - omegaW.x * r.z);
		const double vy = rising - (rollW.z * r.x - rollW.x * r.z) - pl.pushVy;
		const double damp = classicHydro ? pl.damp : pl.damp * hydro.heaveScale;
		const double dampF = damp * vy * std::min(d / def->T, 1.0);
		double fy = kRho * kGrav * pl.area * d - dampF;
		const double own = rising - (rollW.z * r.x - rollW.x * r.z);
		radiated += damp * std::min(d / def->T, 1.0) * own * own;
		if (p.planing != 0 && u > 0)
		{
			double lift = 0.5 * kRho * pl.area * p.planing * u * u * std::min(d / 0.25, 1.0);
			if (!classicHydro)
			{
				// (she can't be sucked down: lifting away, the flow just leaves her)
				lift = std::max(0.0, lift * (1 - vy / (u * kPlaningTrim)));
				if (pl.r.x != 0) lift *= Clamp(1 - kDeadriseLift * heel * (pl.r.x > 0 ? 1 : -1), 0, 2);
			}
			fy += lift;
		}
		// Slamming: struck as the bottom comes down on the water, a V hull less
		// than a flat one.
		const double zone = std::max(0.15, 0.25 * pl.draft), closing = pl.vy - rising - kSlamStart;
		if (!classicHydro && !pl.house && wetDepth > 0 && wetDepth < zone && closing > 0)
		{
			const double hit = std::min(kRho * (p.planing != 0 ? 0.8 : 1.2) * pl.area * closing * closing * (1 - wetDepth / zone),
				2 * kRho * kGrav * pl.area * pl.draft);
			fy += hit;
			slamAll += hit;
			if (pl.r.z < -0.2 * def->L) slamBow += hit;
		}
		// Push at the centre of the submerged part.
		r = at;
		B += r * (pl.area * d);
		const size_t seg = static_cast<size_t>(pillarFlow[&pl - pillars.data()]);
		segVol[seg] += pl.area * d;
		segB[seg] += r * (pl.area * d);
		pl.fy = fy;
		F.y += fy;
		Tq.x += -r.z * fy;
		Tq.z += r.x * fy;
	}
	// The flare, in the water beside its column (not the browser's forces).
	if (!classicHydro)
		for (const Flare& f : flares)
		{
			Pillar& pl = pillars[f.pillar];
			double vol = 0;
			Vec3 at;
			if (!Submerged(f, q, pos.y, pl.water, vol, at)) continue;
			const double fy = kRho * kGrav * vol;
			wetVol += vol;
			B += at * vol;
			const size_t seg = static_cast<size_t>(pillarFlow[f.pillar]);
			segVol[seg] += vol;
			segB[seg] += at * vol;
			pl.fy += fy;
			F.y += fy;
			Tq.x += -at.z * fy;
			Tq.z += at.x * fy;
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
	// Water in her compartments weighs her down where it lies.
	if (flooding.volume > 0)
	{
		const double fy = -kRho * kGrav * flooding.volume;
		const Vec3& r = flooding.centre;
		F.y += fy;
		Tq.x += -r.z * fy;
		Tq.z += r.x * fy;
	}
	mark(ForceParts::Flood);
	// Froude-Krylov: passing waves push the hull.
	if (wetVol > 0)
	{
		B *= 1 / wetVol;
		// Each stretch of hull by the water's acceleration there (new forces):
		// all of her by one acceleration, pushing at a centre of buoyancy that
		// slides fore and aft as a wave runs along her, gave a steady yaw that
		// turned a boat lying stopped end-on to the sea.
		for (size_t i = 0; i < segVol.size(); i++)
		{
			const double vol = classicHydro ? (i == 0 ? wetVol : 0) : segVol[i];
			if (vol <= 0) continue;
			const Vec3 acc = classicHydro ? waterAcc : flowAcc[i];
			const Vec3 c = classicHydro ? B : segB[i] * (1 / vol);
			const double fx = kRho * vol * acc.x;
			const double fz = kRho * vol * acc.z;
			F.x += fx;
			F.z += fz;
			Tq.x += c.y * fz;
			Tq.y += c.z * fx - c.x * fz;
			Tq.z += -c.y * fx;
		}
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
		// (each stretch of hull carries its share, by the water it displaces)
		for (size_t i = 0; i < segVol.size() && wetVol > 0; i++)
		{
			const Vec3 accB = flowAcc[i].Rotated(qInv);
			const double share = segVol[i] / wetVol * wet;
			const double fx = hydro.addedMass.x * accB.x * share, fz = hydro.addedMass.z * accB.z * share;
			FB.x += fx;
			FB.z += fz;
			TB.y += flowPoints[i].z * fx - flowPoints[i].x * fz;
		}
		// The waves' steady drift, and the added resistance her pitching and
		// heaving brings in a head sea (Environment.h).
		FB.x += drift.force.x * wet;
		FB.z += drift.force.z * wet;
		TB.y += drift.yaw * wet;
		FB.z += Clamp(drift.motionK * radiated, -0.05 * m * kGrav, 0.05 * m * kGrav);
		mark(ForceParts::Waves);
	}
	mark(ForceParts::Damping);
	TB.z += stabilisers.RollMoment(std::max(u, 0.0), omega.z) * wet;
	mark(ForceParts::Stabilisers);

	// Wind.
	const double wa = Deg2Rad(sea->windFrom);
	const double U = sea->windSpeed * gust;
	windRel = Vec3(-U * std::sin(wa) - vel.x, 0, U * std::cos(wa) - vel.z).Rotated(qInv);
	if (classicHydro)
	{
		const double fwx = 0.5 * kRhoAir * 0.9 * windSide * windRel.x * std::fabs(windRel.x);
		const double fwz = 0.5 * kRhoAir * 0.7 * windFront * windRel.z * std::fabs(windRel.z);
		FB.x += fwx;
		FB.z += fwz;
		TB.y += windCE.z * fwx;
		TB.z += -windCE.y * fwx;
		TB.x += windCE.y * fwz;
	}
	else WindLoad(*this, windCoef, windRel, FB, TB);
	mark(ForceParts::Wind);

	// Propulsion.
	if (propWater > 0)
	{
		const double lvl = engine;
		// (laid on her beam ends the engines starve and stop: none past 90 degrees,
		// or a capsized boat drove on upside down)
		const double thrust = classicHydro
			? (lvl >= 0 ? lvl * T0 * (1 - 0.5 * std::max(u, 0.0) / vMax) : lvl * T0 * 0.6) * systems.Power()
			: hydro.Thrust(lvl, u) * systems.Power() * SmoothStep(Vec3(0, 1, 0).Rotated(q).y, 0, kEnginesStop) * flooding.engines;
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
	// (floodwater moves with her: it is weight she carries)
	const double mw = m + kRho * flooding.volume;
	Fb.x /= mw + added.x;
	Fb.y /= mw + added.y;
	Fb.z /= mw + added.z;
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
