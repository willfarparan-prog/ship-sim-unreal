#include "Environment.h"

#include "Vessel.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
	// Bessel functions I1 and K1 (Abramowitz and Stegun 9.8.3-9.8.8), for Ursell's barrier.
	double BesselI1(double x)
	{
		if (x <= 3.75)
		{
			const double t = (x / 3.75) * (x / 3.75);
			return x * (0.5 + t * (0.87890594 + t * (0.51498869 + t * (0.15084934 + t * (0.02658733 + t * (0.00301532 + t * 0.00032411))))));
		}
		const double t = 3.75 / x;
		return std::exp(x) / std::sqrt(x) *
			(0.39894228 + t * (-0.03988024 + t * (-0.00362018 + t * (0.00163801 + t * (-0.01031555 + t * (0.02282967 + t * (-0.02895312 + t * (0.01787654 - t * 0.00420059))))))));
	}

	double BesselK1(double x)
	{
		if (x <= 2)
		{
			const double t = (x / 2) * (x / 2);
			return std::log(x / 2) * BesselI1(x) +
				(1 / x) * (1 + t * (0.15443144 + t * (-0.67278579 + t * (-0.18156897 + t * (-0.01919402 + t * (-0.00110404 - t * 0.00004686))))));
		}
		const double t = 2 / x;
		return std::exp(-x) / std::sqrt(x) *
			(1.25331414 + t * (0.23498619 + t * (-0.03655620 + t * (0.01504268 + t * (-0.00780353 + t * (0.00325614 - t * 0.00068245))))));
	}

	// The yaw moment of the drift turning her toward beam-on, as a share of
	// the beam-on force times her length (Faltinsen's figures for a ship in
	// short waves give 0.05 to 0.1 at 45 degrees off).
	constexpr double kDriftYaw = 0.08;
	// The drift and added resistance are steady pushes; neither may outgrow
	// this share of her weight (they are fitted to ordinary seas, not surf).
	constexpr double kDriftMax = 0.05;
} // namespace

double Reflection(double kT)
{
	if (kT <= 1e-3) return 0;
	if (kT >= 15) return 1;
	const double i = kPi * BesselI1(kT), k = BesselK1(kT);
	return i / std::sqrt(i * i + k * k);
}

void WindLoad(const Vessel& v, const WindCoefficients& c, const Vec3& windRel, Vec3& FB, Vec3& TB)
{
	const double V2 = windRel.x * windRel.x + windRel.z * windRel.z;
	if (V2 < 1e-6) return;
	const double q = 0.5 * kRhoAir * V2;
	// Where the wind comes from, off the bow (0 ahead, pi astern), and which side.
	const double eps = std::atan2(std::fabs(windRel.x), windRel.z);
	const double side = windRel.x < 0 ? 1 : -1;  // + from starboard
	const double AL = std::max(v.windSide, 1e-3), AF = std::max(v.windFront, 1e-3);
	// The fore-and-aft drag on the lateral area, for the cross-force term.
	const double cdlL = c.cdl * AF / AL;
	const double s2 = std::sin(2 * eps);
	const double denom = 1 - 0.5 * c.delta * (1 - cdlL / c.cdt) * s2 * s2;
	const double fx = -side * c.cdt * std::sin(eps) / denom * q * AL;  // pushed to leeward
	const double fz = c.cdl * std::cos(eps) / denom * q * AF;          // + aft (a head wind)
	// The centre of effort moves 0.18 L along her as the wind goes from ahead to astern.
	const double armZ = v.windCE.z + 0.18 * v.def->L * (eps - kPi / 2) / kPi;
	FB.x += fx;
	FB.z += fz;
	TB.y += armZ * fx;
	TB.z += -v.windCE.y * fx;
	TB.x += v.windCE.y * fz;
}

void WaveDrift::Update(const Vessel& v, Sea& sea)
{
	sea.Trains(v.pos.x, v.pos.z, trains);
	force = Vec3();
	yaw = motionK = 0;
	double energy = 0;
	for (const WaveTrain& w : trains) energy += w.zeta2;
	hs = std::sqrt(8 * energy);
	if (energy <= 0) return;

	const Quat qInv = v.q.Inverse();
	const double L = v.def->L, B = v.def->B, T = std::max(v.draft, 0.1);
	const double u = v.speed;
	// How bluff her bow is to a head sea: the waterline's entrance, from her fullness.
	const double bow = Clamp(1.5 * (v.fullness - 0.45), 0.1, 0.6);
	double fx = 0, fz = 0, n = 0, motion = 0;
	for (const WaveTrain& w : trains)
	{
		if (w.zeta2 <= 0 || w.period <= 0.1) continue;
		const double om = 2 * kPi / w.period;
		const double k = om * om / kGrav;
		const double a = Deg2Rad(w.towardDeg);
		// The way the waves run, in her axes (x starboard, z aft).
		const Vec3 d = Vec3(std::sin(a), 0, -std::cos(a)).Rotated(qInv);
		const double R = Reflection(k * T);
		const double p = 0.5 * kRho * kGrav * w.zeta2 * R * R;
		// Beam-on, her side turns them back; end-on her bow, the more for her way on.
		fx += p * L * d.x * std::fabs(d.x);
		const double speedUp = std::max(0.0, 1 + 2 * om * u * d.z / kGrav);
		fz += p * B * bow * d.z * std::fabs(d.z) * speedUp;
		// Off the bow or quarter: turned toward beam-on (+ yaw turns her to port).
		n += -kDriftYaw * p * L * L * d.x * d.z;
		// Gerritsma-Beukelman, met at the encounter frequency.
		const double omE = std::max(std::fabs(om + k * u * d.z), 0.3 * om);
		motion += w.zeta2 * k * d.z / omE;
	}
	const double cap = kDriftMax * v.mass * kGrav;
	force = Vec3(Clamp(fx, -cap, cap), 0, Clamp(fz, -cap, cap));
	yaw = Clamp(n, -cap * L, cap * L);
	motionK = motion / energy;
}
} // namespace ss
