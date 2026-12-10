// ---------------------------------------------------------------------------
// The simulation core: plain C++ with no Unreal types, ported from the
// browser sim (ship-sim/src/sim). It builds inside the game module and on
// its own with clang (Tools/parity), which checks it against the browser's
// reference runs.
//
// Same units and axes as the browser: metres, kilograms, seconds. World x
// east, y up, z south. Body frame x starboard, y up, z aft (bow toward -z),
// origin at the centre of gravity. Unreal's axes are only used in Game/.
// ---------------------------------------------------------------------------
#pragma once

#include <algorithm>
#include <cmath>

namespace ss
{
constexpr double kPi = 3.14159265358979323846;
constexpr double kRho = 1025.0;     // sea water, kg/m3
constexpr double kRhoAir = 1.225;
constexpr double kGrav = 9.81;
constexpr double kKnot = 0.514444;  // m/s

inline double Deg2Rad(double d) { return d * kPi / 180.0; }
inline double Rad2Deg(double r) { return r * 180.0 / kPi; }
inline double Clamp(double v, double lo, double hi) { return std::max(lo, std::min(hi, v)); }
inline double Sign(double v) { return v > 0 ? 1.0 : (v < 0 ? -1.0 : 0.0); }
/** JavaScript's Math.round (halves go up), so the port matches. */
inline double JsRound(double v) { return std::floor(v + 0.5); }
/** 0..360 */
inline double Wrap360(double a) { return std::fmod(std::fmod(a, 360.0) + 360.0, 360.0); }
/** -180..180 */
inline double Wrap180(double a) { return std::fmod(std::fmod(a + 180.0, 360.0) + 360.0, 360.0) - 180.0; }

struct Quat;

struct Vec3
{
	double x = 0, y = 0, z = 0;
	Vec3() = default;
	Vec3(double InX, double InY, double InZ) : x(InX), y(InY), z(InZ) {}

	Vec3 operator+(const Vec3& o) const { return {x + o.x, y + o.y, z + o.z}; }
	Vec3 operator-(const Vec3& o) const { return {x - o.x, y - o.y, z - o.z}; }
	Vec3 operator*(double s) const { return {x * s, y * s, z * s}; }
	Vec3 operator-() const { return {-x, -y, -z}; }
	Vec3& operator+=(const Vec3& o) { x += o.x; y += o.y; z += o.z; return *this; }
	Vec3& operator-=(const Vec3& o) { x -= o.x; y -= o.y; z -= o.z; return *this; }
	Vec3& operator*=(double s) { x *= s; y *= s; z *= s; return *this; }
	double Dot(const Vec3& o) const { return x * o.x + y * o.y + z * o.z; }
	Vec3 Cross(const Vec3& o) const { return {y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x}; }
	double Length() const { return std::sqrt(x * x + y * y + z * z); }
	Vec3 Normalized() const { const double l = Length(); return l > 0 ? *this * (1.0 / l) : Vec3(); }
	/** This vector turned by a unit quaternion. */
	inline Vec3 Rotated(const Quat& q) const;
};

struct Quat
{
	double x = 0, y = 0, z = 0, w = 1;
	Quat() = default;
	Quat(double InX, double InY, double InZ, double InW) : x(InX), y(InY), z(InZ), w(InW) {}

	static Quat AxisAngle(const Vec3& axis, double angle)
	{
		const double h = angle / 2, s = std::sin(h);
		return {axis.x * s, axis.y * s, axis.z * s, std::cos(h)};
	}
	Quat Inverse() const { return {-x, -y, -z, w}; }
	Quat operator*(const Quat& b) const
	{
		return {x * b.w + w * b.x + y * b.z - z * b.y,
		        y * b.w + w * b.y + z * b.x - x * b.z,
		        z * b.w + w * b.z + x * b.y - y * b.x,
		        w * b.w - x * b.x - y * b.y - z * b.z};
	}
	void Normalize()
	{
		double l = std::sqrt(x * x + y * y + z * z + w * w);
		if (l == 0) { x = y = z = 0; w = 1; return; }
		l = 1.0 / l;
		x *= l; y *= l; z *= l; w *= l;
	}
};

inline Vec3 Vec3::Rotated(const Quat& q) const
{
	const double tx = 2 * (q.y * z - q.z * y);
	const double ty = 2 * (q.z * x - q.x * z);
	const double tz = 2 * (q.x * y - q.y * x);
	return {x + q.w * tx + q.y * tz - q.z * ty,
	        y + q.w * ty + q.z * tx - q.x * tz,
	        z + q.w * tz + q.x * ty - q.y * tx};
}

/** Pitch (x), yaw (y), roll (z) in radians, Euler order YXZ as in the browser. */
inline Vec3 EulerYXZ(const Quat& q)
{
	const double x2 = q.x + q.x, y2 = q.y + q.y, z2 = q.z + q.z;
	const double xx = q.x * x2, xy = q.x * y2, xz = q.x * z2;
	const double yy = q.y * y2, yz = q.y * z2, zz = q.z * z2;
	const double wx = q.w * x2, wy = q.w * y2, wz = q.w * z2;
	const double m11 = 1 - (yy + zz), m13 = xz + wy;
	const double m21 = xy + wz, m22 = 1 - (xx + zz), m23 = yz - wx;
	const double m31 = xz - wy, m33 = 1 - (xx + yy);
	Vec3 e;
	e.x = std::asin(-Clamp(m23, -1, 1));
	if (std::fabs(m23) < 0.9999999)
	{
		e.y = std::atan2(m13, m33);
		e.z = std::atan2(m21, m22);
	}
	else
	{
		e.y = std::atan2(-m31, m11);
		e.z = 0;
	}
	return e;
}
} // namespace ss
