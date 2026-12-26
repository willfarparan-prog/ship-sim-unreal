#include "Hydro.h"

#include "Sky.h"  // SmoothStep

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
	constexpr double kNu = 1.19e-6;  // sea water's kinematic viscosity, m^2/s
	constexpr double kWake = 0.45;   // how much of the stern's sideways motion reaches the rudder
}

void Hydro::Init(const BoatDef& d, double mass, const Vec3& cg, const Vec3& inertia, double bollardPull, double topSpeed)
{
	planing = d.physics.planing != 0;
	length = d.L;
	vTop = std::max(topSpeed, 1.0);
	pull = bollardPull;
	Fit(d, mass, d.T, cg, inertia, mass);

	// Resistance at top speed is what the screws still give there, so she
	// reaches the speed she is rated for. Friction comes from the ITTC line;
	// the rest is wave-making.
	const double atTop = Thrust(1, vTop);
	frictionScale = 1;
	frictionScale = std::min(1.0, 0.7 * atTop / std::max(Friction(vTop), 1.0));
	waveK = std::max(atTop - Friction(vTop), 0.0) / (WaveShape(vTop) * vTop * vTop);
}

void Hydro::Fit(const BoatDef& d, double mass, double draft, const Vec3& cg, const Vec3& inertia, double fullMass)
{
	// How hard the waterplane resists being pitched (N m a radian).
	pitchStiffness = 0;
	for (const PillarDef& pl : d.pillars)
		if (!pl.house) pitchStiffness += kRho * kGrav * pl.area * (pl.z - cg.z) * (pl.z - cg.z);
	const double volume = mass / kRho;
	// Wetted area (Denny and Mumford).
	wetted = 1.7 * d.L * draft + volume / std::max(draft, 0.1);
	// Lighter, she makes smaller waves (the Admiralty coefficient's displacement^(2/3)).
	waveScale = mass == fullMass ? 1.0 : std::pow(mass / fullMass, 2.0 / 3.0);

	// Added mass. Sideways a hull drags much more water with it than ahead:
	// more the deeper and finer she is.
	const double Cb = Clamp(volume / (d.L * d.B * draft), 0.3, 0.9);
	const double sway = Clamp(1.4 * draft / (d.B * Cb), 0.3, 1.0);
	addedMass = Vec3(mass * sway, mass * (planing ? 0.3 : 0.7), mass * 0.07);
	addedInertia = Vec3(inertia.x * (planing ? 0.25 : 0.6), inertia.y * (planing ? 0.2 : 0.6), inertia.z * 0.12);
	heaveScale = std::sqrt(1 + addedMass.y / mass);
	rollInertia = inertia.z + addedInertia.z;
	yawInertia = inertia.y + addedInertia.y;
	// A real hull swings several times before settling: the damping is held to a
	// share of critical (more for a planing hull), worked from the stiffness the
	// waterplane and the weights give her (GM = KB + BM - KG).
	double under = 0, moment = 0, waterplane = 0;
	for (const PillarDef& pl : d.pillars)
	{
		const double deep = draft - pl.y;
		if (pl.house || deep <= 0) continue;
		under += pl.area * deep;
		moment += pl.area * deep * (pl.y + deep / 2);
		waterplane += pl.area * pl.x * pl.x;
	}
	const double GM = under > 0 ? (moment + waterplane) / under - cg.y : 1;
	const double natural = std::sqrt(mass * kGrav * std::max(GM, 0.1) / rollInertia);
	// A hull with bilge keels (the yacht) is made to stop rolling: far more.
	rollRate = d.physics.hasBilge ? 2 * 0.35 * natural : std::min(d.physics.rollDamping, 2 * (planing ? 0.2 : 0.12) * natural);
}

double Hydro::Friction(double u) const
{
	const double v = std::fabs(u);
	const double Re = std::max(v * length / kNu, 1e5);
	const double l = std::log10(Re) - 2;
	const double Cf = 0.075 / (l * l);
	return 0.5 * kRho * wetted * Cf * 1.15 * v * v * frictionScale;  // 1.15: the hull's form
}

double Hydro::WaveShape(double u) const
{
	const double v = std::fabs(u);
	if (planing)
	{
		// A hump where she climbs over her own bow wave, then she is up and over.
		const double Fn = v / std::sqrt(kGrav * length);
		const double x = (Fn - 0.9) / 0.45;
		return 1 + 2.5 * std::exp(-x * x);
	}
	// Little at slow speed, steep as she nears the speed her length allows.
	const double r = std::min(v / vTop, 1.35);
	return 0.25 + 0.75 * r * r * r * r;
}

double Hydro::Resistance(double u) const
{
	return Friction(u) + waveK * waveScale * WaveShape(u) * u * u;
}

double Hydro::Revs(double lever)
{
	return std::sqrt(std::min(std::fabs(lever), 1.0));
}

double Hydro::Thrust(double lever, double u) const
{
	const double n = Revs(lever);
	if (n < 1e-3) return 0;
	// A screw's pull falls as the water comes at it faster for its revs (the
	// advance ratio); half the bollard pull is left at full revs and top speed.
	if (lever > 0)
	{
		const double J = u / (n * vTop);
		return pull * n * n * Clamp(1 - 0.5 * J, -0.15, 1.1);
	}
	const double J = -u / (n * vTop);  // + once she is going astern
	return -0.6 * pull * n * n * Clamp(1 - 0.6 * J, -0.15, 1.1);
}

Hydro::RudderForce Hydro::Rudder(double area, double angle, double u, double sideways, double thrust)
{
	RudderForce out;
	if (area <= 0) return out;
	const double wash = std::max(thrust, 0.0) * 2 / (kRho * std::max(area, 1.0));
	if (u < -0.2 && thrust <= 0)
	{
		// Going astern the water meets it from behind: weak, and the same way round.
		const double q = 0.5 * kRho * area * u * u * 0.6;
		out.side = -q * 1.3 * std::sin(2 * angle);
		out.drag = -q * std::sin(angle) * std::sin(angle);
		return out;
	}
	const double ahead = std::max(u, 0.0);
	const double flow2 = ahead * ahead + wash;
	if (flow2 < 1e-6) return out;
	const double flow = std::sqrt(flow2);
	// The angle the water really meets it at: the helm, plus the stern's own swing.
	const double a = Clamp(angle + std::atan2(kWake * sideways, std::max(flow, 0.5)), -1.2, 1.2);
	const double stall = 1 - 0.35 * SmoothStep(std::fabs(a), Deg2Rad(35), Deg2Rad(52));
	const double q = 0.5 * kRho * area * flow2;
	out.side = q * 1.3 * std::sin(2 * a) * stall;
	out.drag = q * 0.9 * std::sin(a) * std::sin(a);
	return out;
}

double Hydro::RollDamping(double p, double u) const
{
	// Linear (waves it makes), more with way on (the hull and rudder act as
	// wings), and with the square of the rate (eddies off the bilges). A planing
	// bottom is a far better wing: rolling changes the angle each side meets the
	// water at, and its lift slope (Savitsky's, about 0.7 a radian on her
	// planing area) damps her near critically at full speed.
	const double lift = 1 + (planing ? 6.0 : 0.8) * std::min(std::fabs(u) / vTop, 1.0);
	return -rollInertia * p * (rollRate * lift + 0.5 * std::fabs(p));
}

double Hydro::TrimMoment(double u, double pitch) const
{
	if (!planing || u <= 0) return 0;
	const double Fn = u / std::sqrt(kGrav * length);
	const double x = (Fn - 1.0) / 0.5;
	const double degrees = 3.0 * SmoothStep(Fn, 0.35, 0.9) + 3.0 * std::exp(-x * x);
	// The moment is the water pressing up under her forebody. Once a crest has
	// thrown her bow well past the trim it makes there is nothing under it to
	// push, and she drops back instead of rearing on up (it held a go-fast at
	// 40-50 degrees bow-up with her bow clear of the water).
	const double over = Rad2Deg(pitch) - degrees;
	return pitchStiffness * Deg2Rad(degrees) * (1 - SmoothStep(over, 4.0, 12.0));
}

double Hydro::YawDamping(double r) const
{
	return -yawInertia * 0.012 * r;
}
} // namespace ss
