#include "Spray.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
constexpr double G = 9.81;
inline double Smooth(double e0, double e1, double x)
{
	const double t = Clamp((x - e0) / (e1 - e0), 0, 1);
	return t * t * (3 - 2 * t);
}
} // namespace

void Spray::Spawn(double x, double y, double z, double vx, double vy, double vz, double life, double size, double floorY, int kind, double strength)
{
	if (static_cast<int>(drops.size()) >= max) return;
	Drop d;
	d.x = x;
	d.y = y;
	d.z = z;
	d.vx = static_cast<float>(vx);
	d.vy = static_cast<float>(vy);
	d.vz = static_cast<float>(vz);
	d.life = static_cast<float>(life);
	d.size = static_cast<float>(size);
	d.floorY = static_cast<float>(floorY);
	d.kind = kind;
	d.seed = static_cast<float>(Rand());
	d.strength = static_cast<float>(strength);
	drops.push_back(d);
}

Spray::State& Spray::Setup(const Vessel& v)
{
	State st;
	const BoatDef& def = *v.def;
	// The waterline's outward normals: the side points sorted bow to stern,
	// the slope of the half width along them.
	struct Side { std::vector<size_t> idx; };
	Side sides[2];
	for (size_t i = 0; i < v.contactPoints.size(); i++)
	{
		const Vec3& cp = v.contactPoints[i];
		if (std::fabs(cp.x) < 1e-3) continue;
		sides[cp.x > 0 ? 0 : 1].idx.push_back(i);
	}
	for (Side& s : sides)
		std::sort(s.idx.begin(), s.idx.end(), [&](size_t a, size_t b) { return v.contactPoints[a].z < v.contactPoints[b].z; });
	std::vector<double> dhw(v.contactPoints.size(), 0.0);
	for (const Side& s : sides)
		for (size_t k = 0; k < s.idx.size(); k++)
		{
			const Vec3& a = v.contactPoints[s.idx[k > 0 ? k - 1 : k]];
			const Vec3& b = v.contactPoints[s.idx[k + 1 < s.idx.size() ? k + 1 : k]];
			const double dz = b.z - a.z;
			dhw[s.idx[k]] = std::fabs(dz) > 1e-6 ? (std::fabs(b.x) - std::fabs(a.x)) / dz : 0;
		}
	for (size_t i = 0; i < v.contactPoints.size(); i++)
	{
		Pt pt;
		pt.r = v.contactPoints[i];
		const double zm = pt.r.z + v.cg.z;  // back to model coordinates
		pt.s = Clamp((zm + def.L / 2) / def.L, 0, 1);
		if (std::fabs(pt.r.x) < 1e-3)
		{
			pt.n = Vec3(0, 0, -1);
			pt.centre = true;
		}
		else pt.n = Vec3(pt.r.x > 0 ? 1 : -1, 0, -dhw[i]).Normalized();
		st.pts.push_back(pt);
	}
	st.scale = std::sqrt(def.L / 12);
	// Bigger hulls throw bigger lumps of water, within reason.
	st.drop = Clamp(st.scale, 0.8, 1.3);
	st.planing = def.physics.planing != 0;
	return states.emplace(&v, std::move(st)).first->second;
}

void Spray::Emit(Vessel& v, double dt, bool bowWave)
{
	slam = Slam();
	if (dt <= 0) return;
	auto found = states.find(&v);
	State& st = found != states.end() ? found->second : Setup(v);
	Sea& sea = *v.sea;
	const double sc = st.scale;
	const Vec3 w = v.omega.Rotated(v.q);  // world angular velocity
	// Ease off as the pool fills, so a busy boat thins out rather than stopping dead.
	const double budget = 1 - Smooth(max * 0.5, max * 0.95, static_cast<double>(drops.size()));
	double slamBest = 0;
	for (Pt& pt : st.pts)
	{
		const Vec3 r = pt.r.Rotated(v.q);
		const Vec3 p = r + v.pos;
		const double water = sea.SampleHeight(p.x, p.z);
		const double imm = water - p.y;  // how far the waterline point is under the surface
		// How fast the water is climbing here, smoothed over ~0.1 s.
		const double raw = (imm - pt.prevImm) / dt;
		pt.prevImm = imm;
		pt.dImm += (raw - pt.dImm) * (1 - std::exp(-dt / 0.1));
		const double dImm = pt.dImm;
		if (imm < -0.6 * sc) continue;  // clear of the water
		const Vec3 pv = w.Cross(r) + v.vel;  // point velocity
		Vec3 n = pt.n.Rotated(v.q);
		n.y = 0;
		n = n.Normalized();
		const double into = pv.Dot(n);  // speed the hull face pushes into the water

		// Once a planing hull is up, only a small patch aft is wet and its
		// spray leaves the chines, not the bow face.
		const double skim = st.planing ? Smooth(6, 16, v.speed) : 0;
		double rate = 0;
		if (!bowWave) rate += std::min(std::pow(std::max(0.0, into - 3), 2) * 4, 60.0) * (1 - 0.85 * skim);
		if (!bowWave || pt.s >= 0.5) rate += std::pow(std::max(0.0, dImm - 1.5), 2) * 8 * (pt.s < 0.5 ? 1 : 0.4);
		if (st.planing && v.speed > 7 && imm > -0.15 && !pt.centre) rate += (v.speed - 7) * 0.9 * (pt.s < 0.75 ? 1 : 0.3);
		rate *= budget;
		if (rate <= 0) continue;
		// A hard slam leaves white water on the sea: tell whoever draws it.
		const double slamW = std::max(0.0, dImm - 1.5);
		if (pt.s < 0.5 && slamW > 0.8 && slamW > slamBest)
		{
			slamBest = slamW;
			slam.x = p.x + n.x * (pt.pad + 0.8 + 0.3 * slamW);
			slam.z = p.z + n.z * (pt.pad + 0.8 + 0.3 * slamW);
			slam.r = Clamp(0.06 * v.def->L + 0.5 * slamW, 1.2, 6);
			slam.amount = Smooth(0.8, 3, slamW) * std::min(dt * 8, 0.5);
		}
		pt.acc += rate * dt / sc;
		int guard = 0;
		while (pt.acc >= 1 && guard++ < 6)
		{
			pt.acc -= 1;
			const double kick = std::min(std::max({into, dImm * 0.7, st.planing ? v.speed * 0.25 : 0.0}), 8 * sc + 2);
			// One splash: a handful of drops flung out and up together, so
			// they read as a sheet breaking up, plus now and then a wisp of mist.
			const double out0 = 0.35 + Rand() * 0.45;
			const double up0 = 0.3 + Rand() * 0.5;
			const int k = 6 + static_cast<int>(Rand() * 6);
			for (int d = 0; d < k; d++)
			{
				const double out = (out0 + (Rand() - 0.5) * 0.2) * kick;
				const double up = (up0 + (Rand() - 0.5) * 0.25) * kick + Rand() * 1.0;
				Spawn(p.x + n.x * (pt.pad + 0.15 * sc) + (Rand() - 0.5) * 0.4 * sc, water + 0.05, p.z + n.z * (pt.pad + 0.15 * sc) + (Rand() - 0.5) * 0.4 * sc,
				      v.vel.x * 0.8 + n.x * out + (Rand() - 0.5) * 0.6, up, v.vel.z * 0.8 + n.z * out + (Rand() - 0.5) * 0.6, 0.8 + Rand() * 1.2,
				      (0.025 + Rand() * Rand() * 0.09) * st.drop, water);
			}
			if (Rand() < 0.12 && kick > 4)
				Spawn(p.x + n.x * (pt.pad + 0.4 * sc), water + 0.3, p.z + n.z * (pt.pad + 0.4 * sc), v.vel.x * 0.85 + n.x * out0 * kick * 0.5, up0 * kick * 0.5,
				      v.vel.z * 0.85 + n.z * out0 * kick * 0.5, 1.0 + Rand() * 0.8, (0.4 + Rand() * 0.4) * st.drop, water, 1);
		}
	}

	// Rooster tail: racing outboards near the surface throw a plume up and back.
	// (Her surface drives do at speed even in flat water, half out as they run.)
	const double rooster = v.propWater < 0.6 ? 1 : bowWave ? 0.6 * Smooth(14, 26, v.speed) : 0;
	if (st.planing && v.speed > 9 && v.engine > 0.3 && rooster > 0)
	{
		const Vec3 f = Vec3(0, 0, -1).Rotated(v.q);
		const Vec3 p = v.propR.Rotated(v.q) + v.pos;
		const double water = sea.SampleHeight(p.x, p.z);
		st.roost += (v.speed - 9) * v.engine * 16 * rooster * dt;
		int guard = 0;
		while (st.roost >= 1 && guard++ < 12)
		{
			st.roost -= 1;
			const double up = 2.5 + Rand() * (2 + v.speed * 0.12);
			const double back = (0.2 + Rand() * 0.25) * v.speed;
			const bool mist = Rand() < 0.25;
			Spawn(p.x + (Rand() - 0.5) * 0.6, water + 0.1, p.z + (Rand() - 0.5) * 0.6, v.vel.x - f.x * back + (Rand() - 0.5) * 1.5, up,
			      v.vel.z - f.z * back + (Rand() - 0.5) * 1.5, 1.2 + Rand() * 1.2, mist ? 0.5 + Rand() * 0.5 : 0.06 + Rand() * Rand() * 0.18, water, mist);
		}
	}
}

void Spray::Update(double dt, double windX, double windZ)
{
	// Drops are heavy for their size and barely slowed by the air; mist is caught by it at once.
	// A lump of torn water lies between: it sheds its drops and slows as it does. All of them go the way the wind blows.
	const float drags[3] = {static_cast<float>(std::exp(-dt * 0.25)), static_cast<float>(std::exp(-dt * 1.6)), static_cast<float>(std::exp(-dt * 0.8))};
	const float falls[3] = {1.f, 0.25f, 0.85f};
	const float wx = static_cast<float>(windX), wz = static_cast<float>(windZ);
	const float fdt = static_cast<float>(dt);
	size_t n = 0;
	for (size_t i = 0; i < drops.size(); i++)
	{
		Drop d = drops[i];
		const float drag = drags[d.kind];
		d.age += fdt;
		d.vy -= static_cast<float>(G) * fdt * falls[d.kind];
		d.vx = wx + (d.vx - wx) * drag;
		d.vy *= drag;
		d.vz = wz + (d.vz - wz) * drag;
		d.x += d.vx * dt;
		d.y += d.vy * dt;
		d.z += d.vz * dt;
		const bool dead = d.age > d.life || (d.age > 0.1f && d.vy < 0 && d.y < d.floorY - 0.2f);
		if (!dead) drops[n++] = d;
	}
	drops.resize(n);
}
} // namespace ss
