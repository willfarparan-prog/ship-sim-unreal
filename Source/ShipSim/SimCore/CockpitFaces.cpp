#include "CockpitFaces.h"

#include "SimMath.h"
#include "SoundSim.h"
#include "Vessel.h"
#include "World.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <functional>
#include <limits>

namespace ss
{
namespace
{
constexpr double kDeg = kPi / 180;
using Pts = std::vector<P2>;

// --- Words and numbers as the browser writes them ------------------------------------

std::string Fixed(double v, int digits)
{
	char b[64];
	std::snprintf(b, sizeof b, "%.*f", digits, v);
	return b;
}

/** JavaScript's String(n) for the round numbers the dials label. */
std::string Num(double v)
{
	if (std::fabs(v - std::round(v)) < 1e-9) return std::to_string(static_cast<long long>(std::llround(v)));
	char b[64];
	std::snprintf(b, sizeof b, "%.10g", v);
	return b;
}

std::string Pad3(double n)
{
	char b[16];
	std::snprintf(b, sizeof b, "%03d", static_cast<int>(JsRound(Wrap360(n))) % 360);
	return b;
}

std::string PadStart(std::string s, size_t n, char c)
{
	while (s.size() < n) s.insert(s.begin(), c);
	return s;
}

std::string Upper(std::string s)
{
	for (char& c : s)
		if (c >= 'a' && c <= 'z') c = static_cast<char>(c - 'a' + 'A');
	return s;
}

bool StartsWith(const std::string& s, const char* p) { return s.rfind(p, 0) == 0; }
bool Contains(const std::string& s, const char* p) { return s.find(p) != std::string::npos; }
bool AnyAlarm(const CockpitData& d, const std::function<bool(const std::string&)>& test) { return std::any_of(d.alarms.begin(), d.alarms.end(), test); }

Colour C(uint32_t hex, double a = 1) { return Rgb(hex, a); }

/** The browser's txt(): (x, y) the middle of the letters; weights from 600 are bold. */
void Txt(Picture& p, const std::string& s, double x, double y, double size, Colour c = C(0xffffff), int align = 0, int weight = 600, bool mono = false)
{
	p.Text(s, x, y, size, c, align, weight >= 600, 0);
	p.labels.back().mono = mono;
}

// --- Shapes ------------------------------------------------------------------------------

/** A 2D transform as the canvas keeps one: x' = a x + c y + e, y' = b x + d y + f. */
struct Xf
{
	double a = 1, b = 0, c = 0, d = 1, e = 0, f = 0;
	P2 operator()(double x, double y) const { return {a * x + c * y + e, b * x + d * y + f}; }
	Xf Translate(double tx, double ty) const
	{
		Xf r = *this;
		r.e += a * tx + c * ty;
		r.f += b * tx + d * ty;
		return r;
	}
	Xf Rotate(double t) const
	{
		const double cs = std::cos(t), sn = std::sin(t);
		Xf r = *this;
		r.a = a * cs + c * sn;
		r.b = b * cs + d * sn;
		r.c = -a * sn + c * cs;
		r.d = -b * sn + d * cs;
		return r;
	}
	/** transform(1, 0, k, 1, 0, 0) */
	Xf Skew(double k) const
	{
		Xf r = *this;
		r.c = a * k + c;
		r.d = b * k + d;
		return r;
	}
};

void FillRect(Picture& p, const Xf& m, double x, double y, double w, double h, Colour c)
{
	p.Fill({m(x, y), m(x + w, y), m(x + w, y + h), m(x, y + h)}, c);
}

Pts RoundRect(double x, double y, double w, double h, double r)
{
	r = std::max(0.0, std::min({r, w / 2, h / 2}));
	if (r <= 0) return {{x, y}, {x + w, y}, {x + w, y + h}, {x, y + h}};
	Pts out;
	const auto corner = [&](double cx, double cy, double a0) {
		const Pts arc = Picture::ArcPoints(cx, cy, r, a0, a0 + kPi / 2, 1);
		out.insert(out.end(), arc.begin(), arc.end());
	};
	corner(x + w - r, y + r, -kPi / 2);
	corner(x + w - r, y + h - r, 0);
	corner(x + r, y + h - r, kPi / 2);
	corner(x + r, y + r, kPi);
	return out;
}

/** The browser's box(): a rounded rectangle, filled and/or outlined 1.5 wide. */
void Box(Picture& p, double x, double y, double w, double h, const Colour* fill, const Colour* stroke, double r = 4)
{
	const Pts pts = RoundRect(x, y, w, h, r);
	if (fill) p.Fill(pts, *fill);
	if (stroke) p.Stroke(pts, 1.5, *stroke, true);
}
void Box(Picture& p, double x, double y, double w, double h, Colour fill, Colour stroke, double r = 4) { Box(p, x, y, w, h, &fill, &stroke, r); }
void BoxFill(Picture& p, double x, double y, double w, double h, Colour fill, double r = 4) { Box(p, x, y, w, h, &fill, nullptr, r); }

/** A quadratic curve's points after `from`. */
void Quad(Pts& pts, P2 ctrl, P2 to, int n = 12)
{
	const P2 from = pts.back();
	for (int i = 1; i <= n; i++)
	{
		const double t = static_cast<double>(i) / n, u = 1 - t;
		pts.push_back({u * u * from.x + 2 * u * t * ctrl.x + t * t * to.x, u * u * from.y + 2 * u * t * ctrl.y + t * t * to.y});
	}
}

// --- Seven-segment digits (LED and LCD repeaters) -------------------------------------

const char* Segs(char ch)
{
	switch (ch)
	{
	case '0': return "abcdef";
	case '1': return "bc";
	case '2': return "abdeg";
	case '3': return "abcdg";
	case '4': return "bcfg";
	case '5': return "acdfg";
	case '6': return "acdefg";
	case '7': return "abc";
	case '8': return "abcdefg";
	case '9': return "abcdfg";
	case '-': return "g";
	case 'E': return "adefg";
	case 'r': return "eg";
	case 'o': return "cdeg";
	case 'F': return "aefg";
	case 'P': return "abefg";
	case 'S': return "acdfg";
	case 't': return "defg";
	case 'b': return "cdefg";
	case 'd': return "bcdeg";
	case 'A': return "abcefg";
	case 'H': return "bcefg";
	case 'L': return "def";
	case 'n': return "ceg";
	case 'U': return "bcdef";
	default: return "";
	}
}

Pts SegPts(char k, double w, double h, double t, const Xf& m)
{
	const double g = t * 0.25;  // gap at the joints
	const auto hz = [&](double x0, double x1, double y) -> Pts {
		return {m(x0 + g, y), m(x0 + g + t / 2, y - t / 2), m(x1 - g - t / 2, y - t / 2), m(x1 - g, y), m(x1 - g - t / 2, y + t / 2), m(x0 + g + t / 2, y + t / 2)};
	};
	const auto vt = [&](double x, double y0, double y1) -> Pts {
		return {m(x, y0 + g), m(x + t / 2, y0 + g + t / 2), m(x + t / 2, y1 - g - t / 2), m(x, y1 - g), m(x - t / 2, y1 - g - t / 2), m(x - t / 2, y0 + g + t / 2)};
	};
	const double mid = h / 2;
	switch (k)
	{
	case 'a': return hz(0, w, t / 2);
	case 'g': return hz(0, w, mid);
	case 'd': return hz(0, w, h - t / 2);
	case 'f': return vt(t / 2, 0, mid);
	case 'b': return vt(w - t / 2, 0, mid);
	case 'e': return vt(t / 2, mid, h);
	default: return vt(w - t / 2, mid, h);  // c
	}
}

/** Seven-segment text; (x, y) is the right (or left, or middle) end of the figures' middle line. */
double Seg7(Picture& p, const std::string& str, double x, double y, double h, Colour on, const Colour* off = nullptr, int align = 1)
{
	const double w = h * 0.52, t = h * 0.13, adv = w + h * 0.2;
	struct Ch { char ch; char dot = 0; };
	std::vector<Ch> chars;
	for (const char ch : str)
	{
		if (ch == '.' || ch == ':')
		{
			if (!chars.empty()) chars.back().dot = ch;
		}
		else chars.push_back({ch});
	}
	const double width = chars.size() * adv - h * 0.2;
	const double x0 = align > 0 ? x - width : align == 0 ? x - width / 2 : x;
	const Xf base = Xf().Translate(x0, y - h / 2).Skew(-0.07);
	for (size_t i = 0; i < chars.size(); i++)
	{
		const Xf m = base.Translate(i * adv, 0);
		const std::string lit = Segs(chars[i].ch);
		for (const char k : std::string("abcdefg"))
		{
			const bool isOn = lit.find(k) != std::string::npos;
			if (!isOn && !off) continue;
			p.Fill(SegPts(k, w, h, t, m), isOn ? on : *off);
		}
		if (chars[i].dot == '.') FillRect(p, m, w + h * 0.04, h - t, t, t, on);
		else if (chars[i].dot == ':')
		{
			FillRect(p, m, w + h * 0.04, h * 0.28, t, t, on);
			FillRect(p, m, w + h * 0.04, h * 0.66, t, t, on);
		}
	}
	return width;
}

// --- Analog dials ---------------------------------------------------------------------

struct Zone { double from, to; Colour col; double wid; };

/** The browser's dial() options. Angles are degrees clockwise from 12 o'clock. */
struct Dial
{
	double value = 0, min = 0, max = 1, a0 = -135, a1 = 135, major = 0, minor = 0, labels = 0;
	std::function<std::string(double)> fmt;
	std::vector<Zone> zones;
	bool noFace = false;
	enum Bezel { None, Black, Chrome } bezel = Black;
	Colour face = C(0x0b0c0d), ink = C(0xf4f4f4), needle = C(0xff4a1c), hubColor = C(0x1a1a1a);
	bool hasTitleInk = false;
	Colour titleInk;
	std::string title, units;
	bool hasDigital = false;
	std::string digital;
	Colour digitalInk = C(0xffb000);
	double cx = std::numeric_limits<double>::quiet_NaN(), cy = cx, R = cx;
	double hub = 0.09, needleLen = 0.86, labelR = 0.64, labelSize = 0.17, titleY = 0.38;
};

void DrawDial(Picture& p, double S, const Dial& o)
{
	const double cx = std::isnan(o.cx) ? S / 2 : o.cx;
	const double cy = std::isnan(o.cy) ? S / 2 : o.cy;
	const double R = std::isnan(o.R) ? S * 0.46 : o.R;
	const double span = o.max - o.min;
	const auto ang = [&](double v) { return (o.a0 + (Clamp(v, o.min - span * 0.02, o.max + span * 0.02) - o.min) / span * (o.a1 - o.a0)) * kDeg; };
	const auto circle = [&](double r) { return Picture::ArcPoints(cx, cy, r, 0, 2 * kPi, 1); };
	if (!o.noFace)
	{
		if (o.bezel == Dial::Chrome)
			p.FillLinear(circle(R * 1.07), {cx - R, cy - R}, {cx + R, cy + R}, {{0, C(0xf6f6f6)}, {0.45, C(0x8d8d8d)}, {0.55, C(0xd9d9d9)}, {1, C(0x5a5a5a)}});
		else if (o.bezel == Dial::Black) p.Fill(circle(R * 1.06), C(0x1b1d1f));
		p.Fill(circle(R), o.face);
	}
	// Coloured arcs.
	for (const Zone& z : o.zones) p.Arc(cx, cy, R * 0.86, ang(z.from) - kPi / 2, ang(z.to) - kPi / 2, R * z.wid, z.col);
	// Ticks.
	const auto tick = [&](double v, double len, double wid) {
		const double a = ang(v), s = std::sin(a), k = -std::cos(a);
		p.Line(cx + s * R * 0.92, cy + k * R * 0.92, cx + s * R * (0.92 - len), cy + k * R * (0.92 - len), wid, o.ink);
	};
	const auto each = [&](double step, const std::function<void(double)>& fn) {
		if (step <= 0) return;
		for (int i = 0; o.min + i * step <= o.max + 1e-6; i++) fn(o.min + i * step);
	};
	each(o.minor, [&](double v) { tick(v, 0.07, R * 0.012); });
	each(o.major, [&](double v) { tick(v, 0.15, R * 0.028); });
	const double lr = R * o.labelR;
	each(o.labels, [&](double v) {
		const double a = ang(v);
		Txt(p, o.fmt ? o.fmt(v) : Num(v), cx + std::sin(a) * lr, cy - std::cos(a) * lr, R * o.labelSize, o.ink, 0, 700);
	});
	if (!o.title.empty()) Txt(p, o.title, cx, cy + R * o.titleY, R * 0.11, o.hasTitleInk ? o.titleInk : o.ink, 0, 600);
	if (!o.units.empty()) Txt(p, o.units, cx, cy - R * 0.32, R * 0.1, o.hasTitleInk ? o.titleInk : o.ink, 0, 500);
	if (o.hasDigital)
	{
		BoxFill(p, cx - R * 0.3, cy + R * 0.5, R * 0.6, R * 0.2, C(0x050505), 2);
		Txt(p, o.digital, cx, cy + R * 0.6, R * 0.15, o.digitalInk, 0, 700, true);
	}
	// Needle (with a soft shadow under it) and hub.
	const double a = ang(o.value), L = R * o.needleLen;
	const auto needle = [&](const Xf& m) { return Pts{m(-R * 0.03, R * 0.14), m(-R * 0.012, -L), m(R * 0.012, -L), m(R * 0.03, R * 0.14)}; };
	p.Fill(needle(Xf().Translate(cx, cy + R * 0.02).Rotate(a)), C(0x000000, 0.25));
	p.Fill(needle(Xf().Translate(cx, cy).Rotate(a)), o.needle);
	p.Fill(circle(R * o.hub), o.hubColor);
	// Glass glare.
	if (!o.noFace)
	{
		p.ClipCircle(cx, cy, R);
		p.FillLinear({{cx - R, cy - R}, {cx + R, cy - R}, {cx + R, cy + R}, {cx - R, cy + R}}, {cx - R, cy - R}, {cx + R * 0.2, cy + R * 0.2},
			{{0, C(0xffffff, 0.13)}, {0.5, C(0xffffff, 0.03)}, {0.5, C(0xffffff, 0)}, {1, C(0xffffff, 0)}});
		p.NoClip();
	}
}

/** Square ship-type repeater housing: dark grey bezel with a label plate. */
void ShipBezel(Picture& p, double W, double H, const std::string& label)
{
	p.Rect(0, 0, W, H, C(0x26292c));
	p.Rect(W * 0.04, H * 0.04, W * 0.92, H * 0.92, C(0x121416));
	if (!label.empty()) Txt(p, label, W / 2, H * 0.92, H * 0.045, C(0x9aa3ab), 0, 600);
}

// --- Ship analog repeaters ----------------------------------------------------------

/** Rudder angle indicator: half-dial over the top, port red, starboard green. */
void RudderIndicator(Picture& p, double W, double H, double rudder, double rudderCmd, double maxRudder)
{
	ShipBezel(p, W, H, "RUDDER ANGLE");
	const double max = std::ceil(maxRudder / 5) * 5;
	Dial o;
	o.noFace = true;
	o.cx = W / 2;
	o.cy = H * 0.74;
	o.R = W * 0.42;
	o.min = -max;
	o.max = max;
	o.a0 = -80;
	o.a1 = 80;
	o.value = rudder;
	o.major = 10;
	o.minor = 5;
	o.labels = 10;
	o.fmt = [](double v) { return Num(std::fabs(v)); };
	o.zones = {{-max, -0.5, C(0xe8352b), 0.09}, {0.5, max, C(0x2fbf4a), 0.09}};
	o.needle = C(0xf2f2f2);
	o.labelSize = 0.13;
	DrawDial(p, W, o);
	Txt(p, "PORT", W * 0.2, H * 0.83, H * 0.05, C(0xe8352b), 0, 700);
	Txt(p, "STBD", W * 0.8, H * 0.83, H * 0.05, C(0x2fbf4a), 0, 700);
	// Ordered angle: a small yellow mark.
	const double a = (-80 + (Clamp(rudderCmd, -max, max) + max) / (2 * max) * 160) * kDeg;
	const double R = W * 0.42;
	p.Disc(W / 2 + std::sin(a) * R * 0.98, H * 0.74 - std::cos(a) * R * 0.98, W * 0.018, C(0xffd21f));
}

/** Rate of turn: half-dial, degrees a minute to port and starboard. */
void RotIndicator(Picture& p, double W, double H, const CockpitData& d, double max)
{
	ShipBezel(p, W, H, "RATE OF TURN °/min");
	Dial o;
	o.noFace = true;
	o.cx = W / 2;
	o.cy = H * 0.74;
	o.R = W * 0.42;
	o.min = -max;
	o.max = max;
	o.a0 = -80;
	o.a1 = 80;
	o.value = d.rot;
	o.major = max / 3;
	o.minor = max / 12;
	o.labels = max / 3;
	o.fmt = [](double v) { return Num(std::fabs(JsRound(v))); };
	o.zones = {{-max, -0.5, C(0xe8352b), 0.09}, {0.5, max, C(0x2fbf4a), 0.09}};
	o.needle = C(0xf2f2f2);
	o.labelSize = 0.13;
	DrawDial(p, W, o);
	Txt(p, "PORT", W * 0.2, H * 0.83, H * 0.05, C(0xe8352b), 0, 700);
	Txt(p, "STBD", W * 0.8, H * 0.83, H * 0.05, C(0x2fbf4a), 0, 700);
}

double Rpm(const CockpitData& d, int i) { return i < static_cast<int>(d.rpm.size()) ? d.rpm[i] : 0; }

/** Shaft RPM; ships read ahead and astern either side of zero at the top. */
void RpmIndicator(Picture& p, double W, double H, const CockpitData& d, int i, const std::string& label)
{
	ShipBezel(p, W, H, label);
	const bool twoWay = d.twoWay;
	const double max = d.maxRpm;
	const double step = max > 1000 ? 500 : max > 150 ? 50 : 20;
	const double top = std::ceil(max / step) * step;
	Dial o;
	o.noFace = true;
	o.cx = W / 2;
	o.cy = H * 0.5;
	o.R = W * 0.4;
	o.min = twoWay ? -top : 0;
	o.max = top;
	o.a0 = -135;
	o.a1 = 135;
	o.value = Rpm(d, i);
	o.major = step;
	o.minor = step / 5;
	o.labels = step;
	o.fmt = [max](double v) { return Num(std::fabs(max > 1000 ? v / 100 : v)); };
	if (twoWay) o.zones = {{-top, -1, C(0xe8352b), 0.05}, {1, top, C(0x2fbf4a), 0.05}};
	else o.zones = {{max * 0.95, top, C(0xe8352b), 0.06}};
	o.needle = C(0xf2f2f2);
	o.labelSize = 0.12;
	o.hasDigital = true;
	o.digital = Num(JsRound(Rpm(d, i)));
	o.title = twoWay ? "ASTERN  ·  AHEAD" : max > 1000 ? "× 100" : "";
	o.titleY = twoWay ? 0.3 : -0.42;
	DrawDial(p, W, o);
}

/** Gyro compass repeater: the card turns under a fixed lubber line. */
void CompassRepeater(Picture& p, double W, double H, const CockpitData& d, const std::string& label)
{
	ShipBezel(p, W, H, label);
	const double cx = W / 2, cy = H * 0.47, R = W * 0.4;
	p.Disc(cx, cy, R, C(0x0b0c0d));
	for (int a = 0; a < 360; a++)
	{
		const double len = a % 10 == 0 ? 0.14 : a % 5 == 0 ? 0.09 : 0.045;
		const double turn = (-d.hdg + a) * kDeg;
		const Xf m = Xf().Translate(cx, cy).Rotate(turn);
		FillRect(p, m, -R * (a % 10 ? 0.005 : 0.009), -R * 0.98, R * (a % 10 ? 0.01 : 0.018), R * len, C(0xe9e9e9));
		if (a % 30 == 0)
		{
			const std::string lbl = a % 90 == 0 ? std::string(1, "NESW"[a / 90]) : std::to_string(a);
			const P2 at = m(0, -R * 0.7);
			p.Text(lbl, at.x, at.y, R * (a % 90 == 0 ? 0.17 : 0.12), a == 0 ? C(0xff5040) : C(0xe9e9e9), 0, true, turn);
		}
	}
	// Lubber line and ship's head.
	p.Fill({{cx, cy - R * 1.02}, {cx - R * 0.06, cy - R * 1.13}, {cx + R * 0.06, cy - R * 1.13}}, C(0xffb000));
	p.Rect(cx - R * 0.008, cy - R * 0.98, R * 0.016, R * 0.3, C(0xffb000));
	Box(p, cx - R * 0.33, cy - R * 0.18, R * 0.66, R * 0.36, C(0x050505), C(0x333333), 3);
	const Colour off = C(0xffb000, 0.08);
	Seg7(p, Fixed(d.hdg, 1), cx + R * 0.26, cy, R * 0.22, C(0xffb000), &off);
}

/** Apparent wind: a rose relative to the bow, with true wind in figures. */
void WindIndicator(Picture& p, double W, double H, const CockpitData& d)
{
	ShipBezel(p, W, H, "WIND");
	const double cx = W / 2, cy = H * 0.47, R = W * 0.4;
	p.Disc(cx, cy, R, C(0x0b0c0d));
	p.Arc(cx, cy, R * 0.88, (-60 - 90) * kDeg, (-20 - 90) * kDeg, R * 0.08, C(0xe8352b));
	p.Arc(cx, cy, R * 0.88, (20 - 90) * kDeg, (60 - 90) * kDeg, R * 0.08, C(0x2fbf4a));
	for (int a = 0; a < 360; a += 10)
	{
		FillRect(p, Xf().Translate(cx, cy).Rotate(a * kDeg), -R * 0.007, -R * 0.98, R * 0.014, R * (a % 30 == 0 ? 0.14 : 0.07), C(0xdddddd));
		if (a % 30 == 0) Txt(p, std::to_string(a > 180 ? 360 - a : a), cx + std::sin(a * kDeg) * R * 0.7, cy - std::cos(a * kDeg) * R * 0.7, R * 0.11, C(0xdddddd), 0, 600);
	}
	// Boat outline.
	Pts hull{{cx, cy - R * 0.4}};
	Quad(hull, {cx + R * 0.2, cy - R * 0.05}, {cx + R * 0.14, cy + R * 0.35});
	hull.push_back({cx - R * 0.14, cy + R * 0.35});
	Quad(hull, {cx - R * 0.2, cy - R * 0.05}, {cx, cy - R * 0.4});
	p.Stroke(hull, R * 0.03, C(0x7d8a95));
	if (d.aws > 0.3)
	{
		const Xf m = Xf().Translate(cx, cy).Rotate(d.awa * kDeg);
		p.Fill({m(0, -R * 0.5), m(-R * 0.07, -R * 0.95), m(R * 0.07, -R * 0.95)}, C(0xffb000));
	}
	Txt(p, "AWS " + Fixed(d.aws, 0) + " kn", cx, cy + R * 0.58, R * 0.11, C(0xffb000), 0, 700);
}

/** Speed log: one-way dial with a digital readout. */
void SpeedIndicator(Picture& p, double W, double H, const CockpitData& d, double max)
{
	ShipBezel(p, W, H, "SPEED  kn");
	const double step = max > 40 ? 10 : max > 20 ? 5 : 2;
	Dial o;
	o.noFace = true;
	o.cx = W / 2;
	o.cy = H * 0.5;
	o.R = W * 0.4;
	o.min = -step;
	o.max = max;
	o.a0 = -135;
	o.a1 = 135;
	o.value = d.stw;
	o.major = step;
	o.minor = step / 2;
	o.labels = step;
	o.needle = C(0xf2f2f2);
	o.labelSize = 0.12;
	o.hasDigital = true;
	o.digital = Fixed(d.stw, 1);
	o.title = "LOG · STW";
	o.titleY = -0.42;
	DrawDial(p, W, o);
}

/** Analog ship's clock from the sim's time of day. */
void ClockFace(Picture& p, double W, double H, const CockpitData& d)
{
	ShipBezel(p, W, H, "SHIP TIME");
	const double cx = W / 2, cy = H * 0.47, R = W * 0.4;
	p.Disc(cx, cy, R, C(0xf2f0ea));
	for (int k = 0; k < 60; k++) FillRect(p, Xf().Translate(cx, cy).Rotate(k * 6 * kDeg), -R * 0.01, -R * 0.96, R * 0.02, R * (k % 5 ? 0.06 : 0.14), C(0x111111));
	for (int k = 1; k <= 12; k++) Txt(p, std::to_string(k), cx + std::sin(k * 30 * kDeg) * R * 0.7, cy - std::cos(k * 30 * kDeg) * R * 0.7, R * 0.17, C(0x111111), 0, 700);
	const double h = d.hours;
	const auto hand = [&](double a, double len, double w, Colour col) { FillRect(p, Xf().Translate(cx, cy).Rotate(a), -w / 2, -len, w, len + R * 0.1, col); };
	hand(std::fmod(h, 12) / 12 * 2 * kPi, R * 0.5, R * 0.06, C(0x111111));
	hand(std::fmod(h, 1) * 2 * kPi, R * 0.82, R * 0.035, C(0x111111));
	hand(std::fmod(h * 60, 1) * 2 * kPi, R * 0.85, R * 0.012, C(0xcc2222));
}

/** Azimuth thruster indicator (Schottel style): thrust direction and power. */
void AzimuthIndicator(Picture& p, double W, double H, const CockpitData& d, int i, const std::string& label)
{
	ShipBezel(p, W, H, label);
	const double cx = W / 2, cy = H * 0.46, R = W * 0.4;
	p.Disc(cx, cy, R, C(0x0b0c0d));
	for (int a = 0; a < 360; a += 5)
		FillRect(p, Xf().Translate(cx, cy).Rotate(a * kDeg), -R * 0.007, -R * 0.98, R * 0.014, R * (a % 45 == 0 ? 0.16 : a % 15 == 0 ? 0.1 : 0.05), C(0xdddddd));
	for (const int a : {0, 90, 180, 270}) Txt(p, std::to_string(a), cx + std::sin(a * kDeg) * R * 0.7, cy - std::cos(a * kDeg) * R * 0.7, R * 0.12, C(0xdddddd), 0, 700);
	// Hull plan, bow up.
	Pts hull{{cx, cy - R * 0.45}};
	Quad(hull, {cx + R * 0.24, cy - R * 0.2}, {cx + R * 0.2, cy + R * 0.38});
	hull.push_back({cx - R * 0.2, cy + R * 0.38});
	Quad(hull, {cx - R * 0.24, cy - R * 0.2}, {cx, cy - R * 0.45});
	p.Fill(hull, C(0x2d3a44));
	// Thrust arrow, length with power.
	const double L = R * (0.3 + 0.55 * std::fabs(d.engine));
	const Xf m = Xf().Translate(cx, cy).Rotate((i < static_cast<int>(d.az.size()) ? d.az[i] : 0) * kDeg);
	FillRect(p, m, -R * 0.035, -L + R * 0.12, R * 0.07, L - R * 0.12, C(0xffb000));
	p.Fill({m(0, -L - R * 0.04), m(-R * 0.11, -L + R * 0.16), m(R * 0.11, -L + R * 0.16)}, C(0xffb000));
	p.Disc(cx, cy, R * 0.07, C(0xdddddd));
	// RPM bar under it.
	const double bx = W * 0.15, by = H * 0.85, bw = W * 0.7;
	Box(p, bx, by - H * 0.02, bw, H * 0.04, C(0x050505), C(0x444444), 2);
	p.Rect(bx + 2, by - H * 0.015, (bw - 4) * Clamp(std::fabs(Rpm(d, i)) / d.maxRpm, 0, 1), H * 0.03, C(0x2fbf4a));
}

// --- Digital repeaters and LCD panels --------------------------------------------

/** Overhead digital repeater: a label and big LED figures. */
void DigitalRepeater(Picture& p, double W, double H, const std::string& label, const std::string& value, const std::string& units, Colour color = C(0xff3b1f))
{
	p.Rect(0, 0, W, H, C(0x1c1e20));
	p.Rect(W * 0.03, H * 0.08, W * 0.94, H * 0.84, C(0x050505));
	Txt(p, label, W * 0.07, H * 0.24, H * 0.13, C(0x9aa3ab), -1, 700);
	if (!units.empty()) Txt(p, units, W * 0.93, H * 0.24, H * 0.12, C(0x9aa3ab), 1, 600);
	const Colour off = C(0xff3c1e, 0.06);
	Seg7(p, value, W * 0.92, H * 0.6, H * 0.46, color, &off);
}

/** Small backlit LCD (autopilot, VHF): dark figures on a lit green-grey glass. */
void Lcd(Picture& p, double x, double y, double w, double h, bool night)
{
	const Pts pts = RoundRect(x, y, w, h, 3);
	if (night) p.FillLinear(pts, {x, y}, {x, y + h}, {{0, C(0x3a1a08)}, {1, C(0x2a1205)}});
	else p.FillLinear(pts, {x, y}, {x, y + h}, {{0, C(0xb9c6a8)}, {1, C(0x9fae8c)}});
	p.Stroke(pts, 1.5, C(0x111111), true);
}

/** Autopilot control unit (Anschütz / Simrad style). */
void AutopilotPanel(Picture& p, double W, double H, const CockpitData& d)
{
	p.Rect(0, 0, W, H, C(0x202326));
	Txt(p, "AUTOPILOT", W * 0.05, H * 0.1, H * 0.07, C(0xc9d0d6), -1, 700);
	const Colour ink = d.night ? C(0xff9b3d) : C(0x141a10);
	Lcd(p, W * 0.05, H * 0.18, W * 0.9, H * 0.5, d.night);
	const bool off = d.apMode == ApMode::Off;
	Txt(p, off ? "STBY" : d.apMode == ApMode::Hdg ? "AUTO" : "NAV", W * 0.09, H * 0.27, H * 0.08, ink, -1, 800);
	Txt(p, "HDG", W * 0.09, H * 0.43, H * 0.06, ink, -1, 700);
	Seg7(p, PadStart(Fixed(d.hdg, 0), 3, '0'), W * 0.5, H * 0.47, H * 0.17, ink);
	Txt(p, off ? "MAN" : "SET", W * 0.56, H * 0.43, H * 0.06, ink, -1, 700);
	Seg7(p, off ? "---" : Pad3(d.apCourse), W * 0.92, H * 0.47, H * 0.17, ink);
	Txt(p, "RUD " + Fixed(std::fabs(d.rudder), 0) + "° " + (d.rudder > 0.5 ? "S" : d.rudder < -0.5 ? "P" : ""), W * 0.09, H * 0.6, H * 0.06, ink, -1, 700);
	// Buttons.
	const char* labels[] = {"STBY", "AUTO", "NAV", "< 1", "1 >"};
	const bool lit[] = {off, d.apMode == ApMode::Hdg, d.apMode == ApMode::Nav, false, false};
	for (int k = 0; k < 5; k++)
	{
		const double bx = W * (0.05 + k * 0.184);
		Box(p, bx, H * 0.75, W * 0.165, H * 0.18, C(0x34383c), C(0x111111), 4);
		Txt(p, labels[k], bx + W * 0.0825, H * 0.84, H * 0.065, lit[k] ? C(0xffb000) : C(0xd7dde2), 0, 700);
	}
}

/** Fixed VHF with DSC (Sailor / Icom style). */
void VhfPanel(Picture& p, double W, double H, const CockpitData& d)
{
	p.Rect(0, 0, W, H, C(0x1b1d20));
	const Colour ink = d.night ? C(0xff9b3d) : C(0x141a10);
	Lcd(p, W * 0.25, H * 0.12, W * 0.5, H * 0.66, d.night);
	const VhfChannel& ch = kVhfChannels[d.ch >= 0 && d.ch < kVhfCount ? d.ch : 0];
	std::string name = ch.name;
	const bool a = !name.empty() && name.back() == 'A';
	name.erase(std::remove(name.begin(), name.end(), 'A'), name.end());
	Seg7(p, name, W * 0.6, H * 0.42, H * 0.36, ink);
	if (a) Txt(p, "A", W * 0.63, H * 0.55, H * 0.12, ink, -1, 800);
	Txt(p, "HI", W * 0.29, H * 0.25, H * 0.1, ink, -1, 800);
	Txt(p, "DSC", W * 0.29, H * 0.68, H * 0.09, ink, -1, 700);
	Txt(p, Upper(ch.use).substr(0, 22), W * 0.71, H * 0.68, H * 0.07, ink, 1, 600);
	// Knobs and the red distress button.
	for (const double x : {0.11, 0.88})
	{
		p.Disc(W * x, H * 0.45, H * 0.17, C(0x0c0c0c));
		p.Ring(W * x, H * 0.45, H * 0.17, 2, C(0x444444));
	}
	Box(p, W * 0.82, H * 0.76, W * 0.13, H * 0.16, C(0xb3140d), C(0x330000), 3);
	Txt(p, "DISTRESS", W * 0.885, H * 0.84, H * 0.06, C(0xffffff), 0, 800);
	Txt(p, "VHF  DSC", W * 0.5, H * 0.88, H * 0.08, C(0xaab3bb), 0, 700);
}

struct Tile { const char* label; bool on; };

/** Alarm panel: a grid of lit tiles; active ones flash red. */
void AlarmPanel(Picture& p, double W, double H, const CockpitData& d, const std::vector<Tile>& tiles)
{
	p.Rect(0, 0, W, H, C(0x1e2124));
	const int cols = static_cast<int>((tiles.size() + 1) / 2);
	const double tw = W / cols, th = H / 2;
	const bool flash = static_cast<long long>(std::floor(d.t * 2)) % 2 == 0;
	for (size_t k = 0; k < tiles.size(); k++)
	{
		const double x = (k % cols) * tw, y = (k / cols) * th;
		const bool on = tiles[k].on;
		Box(p, x + tw * 0.06, y + th * 0.1, tw * 0.88, th * 0.8, on ? (flash ? C(0xd0261b) : C(0x6a1712)) : C(0x2a2d30), C(0x0c0c0c), 3);
		Txt(p, tiles[k].label, x + tw / 2, y + th / 2, th * 0.22, on ? C(0xffffff) : C(0x7f878e), 0, 700);
	}
}

/** Rocker switch panel with lit labels (the go-fast's dash). */
void SwitchPanel(Picture& p, double W, double H, const std::vector<Tile>& sw)
{
	p.FillLinear({{0, 0}, {W, 0}, {W, H}, {0, H}}, {0, 0}, {0, H}, {{0, C(0x2a2c2f)}, {1, C(0x141517)}});
	const double tw = W / sw.size();
	for (size_t k = 0; k < sw.size(); k++)
	{
		const double x = k * tw + tw * 0.15;
		const bool on = sw[k].on;
		Box(p, x, H * 0.12, tw * 0.7, H * 0.6, C(0x0a0a0a), C(0x3a3a3a), 4);
		BoxFill(p, x + tw * 0.08, on ? H * 0.16 : H * 0.42, tw * 0.54, H * 0.26, on ? C(0x3fd0ff) : C(0x1d1f21), 2);
		Txt(p, sw[k].label, k * tw + tw / 2, H * 0.86, H * 0.13, on ? C(0xbfefff) : C(0x8c949b), 0, 700);
	}
}

// --- Screens ---------------------------------------------------------------------------

void PanelField(Picture& p, double x, double y, double w, double h, const std::string& label, const std::string& value, const std::string& unit, Colour color = C(0xe8f3ff))
{
	Box(p, x, y, w, h, C(0x0d1720), C(0x24384a), 3);
	Txt(p, label, x + w * 0.05, y + h * 0.27, h * 0.22, C(0x7fa6c4), -1, 600);
	Txt(p, value, x + w * 0.95 - (unit.empty() ? 0 : w * 0.18), y + h * 0.66, h * 0.4, color, 1, 700, true);
	if (!unit.empty()) Txt(p, unit, x + w * 0.95, y + h * 0.7, h * 0.2, C(0x7fa6c4), 1, 600);
}

/** Radar (Furuno FAR style): the PPI from the bridge's radar, data on the right. */
void RadarScreen(FaceOut& out, double W, double H, const CockpitData& d)
{
	Picture& p = out.pic;
	p.Rect(0, 0, W, H, C(0x000308));
	const double S = H * 0.94;
	out.images.push_back({0, (H - S) / 2, (H - S) / 2, S, S});
	const double x = H + 8, w = W - x - 8, fh = H * 0.085;
	Txt(p, "X-BAND  TX", x, fh * 0.45, fh * 0.3, C(0x5ee08a), -1, 700);
	Txt(p, d.radarRange, x + w, fh * 0.45, fh * 0.3, C(0xe8f3ff), 1, 700);
	const std::vector<std::array<std::string, 3>> rows = {
		{"HDG", Fixed(d.hdg, 1), "°T"}, {"SPD", Fixed(d.stw, 1), "kn"}, {"COG", Fixed(d.cog, 1), "°T"},
		{"SOG", Fixed(d.sog, 1), "kn"}, {"RINGS", d.radarRings, "NM"}, {"MODE", "H UP RM", ""},
	};
	for (size_t k = 0; k < rows.size(); k++) PanelField(p, x, fh * (1 + k * 1.08), w, fh, rows[k][0], rows[k][1], rows[k][2]);
	const double y0 = fh * 7.7;
	const char* knobs[] = {"GAIN", "SEA", "RAIN"};
	const double level[] = {0.72, 0.35 + d.hs * 0.06, 0.2};
	for (int k = 0; k < 3; k++)
	{
		const double y = y0 + k * fh * 0.62;
		Txt(p, knobs[k], x, y, fh * 0.26, C(0x7fa6c4), -1, 600);
		Box(p, x + w * 0.3, y - fh * 0.12, w * 0.68, fh * 0.24, C(0x0d1720), C(0x24384a), 2);
		p.Rect(x + w * 0.3 + 2, y - fh * 0.08, (w * 0.68 - 4) * level[k], fh * 0.16, C(0x5ee08a));
	}
	Txt(p, FormatLatLon(d.lat, d.lon, 3), x, H - fh * 0.9, fh * 0.26, C(0xe8f3ff), -1, 600, true);
	Txt(p, d.clock, x, H - fh * 0.45, fh * 0.26, C(0xe8f3ff), -1, 600, true);
}

/** ECDIS / chart plotter: the chart, with own-ship data alongside. */
void ChartScreen(FaceOut& out, double W, double H, const CockpitData& d, const std::string& style)
{
	Picture& p = out.pic;
	p.Rect(0, 0, W, H, C(0x0b1218));
	if (style == "garmin")
	{
		// Garmin: the chart fills the screen under a strip of data boxes.
		const double top = H * 0.16;
		out.images.push_back({1, 0, top, W, H - top});
		const std::array<std::string, 3> cells[] = {
			{"SOG", Fixed(d.sog, 1), "kn"}, {"COG", Pad3(d.cog), "°T"}, {"DEPTH", d.depth > 99 ? "---" : Fixed(d.depth, 1), "m"}, {"WATER", "26.4", "°C"},
		};
		const double cw = W / 4;
		for (int k = 0; k < 4; k++)
		{
			p.Rect(k * cw, 0, cw, top, k % 2 ? C(0x0f1114) : C(0x141619));
			Txt(p, cells[k][0], k * cw + 8, top * 0.27, top * 0.2, C(0x9fb0bd), -1, 600);
			Txt(p, cells[k][1], k * cw + cw - 26, top * 0.64, top * 0.42, C(0xffffff), 1, 700);
			Txt(p, cells[k][2], k * cw + cw - 6, top * 0.7, top * 0.18, C(0x9fb0bd), 1, 600);
		}
		return;
	}
	const double side = W * 0.26;
	out.images.push_back({1, 0, 0, W - side, H});
	const double x = W - side + 6, w = side - 12, fh = H * 0.095;
	Txt(p, "ECDIS", x, fh * 0.45, fh * 0.32, C(0xe8f3ff), -1, 800);
	Txt(p, "N UP  TM", x + w, fh * 0.45, fh * 0.26, C(0x7fa6c4), 1, 600);
	const std::array<std::string, 3> rows[] = {
		{"HDG", Fixed(d.hdg, 1), "°"}, {"COG", Fixed(d.cog, 1), "°"}, {"SOG", Fixed(d.sog, 1), "kn"},
		{"DEPTH", d.depth > 999 ? "---" : Fixed(d.depth, 1), "m"}, {"ROT", Fixed(d.rot, 0), "°/m"},
	};
	for (int k = 0; k < 5; k++) PanelField(p, x, fh * (1 + k * 1.06), w, fh, rows[k][0], rows[k][1], rows[k][2]);
	const std::string ll = FormatLatLon(d.lat, d.lon, 3);
	const size_t space = ll.find(' ');
	Txt(p, ll.substr(0, space), x, H - fh * 1.55, fh * 0.26, C(0xe8f3ff), -1, 600, true);
	Txt(p, space == std::string::npos ? "" : ll.substr(space + 1), x, H - fh * 1.15, fh * 0.26, C(0xe8f3ff), -1, 600, true);
	Txt(p, d.clock + " LT", x, H - fh * 0.6, fh * 0.26, C(0xe8f3ff), -1, 600, true);
}

std::string Side(double v) { return v > 0.5 ? "S" : v < -0.5 ? "P" : ""; }

/** Conning display (Kongsberg / Böning style): everything the helmsman needs. */
void ConningScreen(Picture& p, double W, double H, const CockpitData& d)
{
	p.Rect(0, 0, W, H, C(0x0a1117));
	const double u = H / 20;
	Txt(p, "CONNING", u * 0.6, u * 0.8, u * 0.7, C(0xe8f3ff), -1, 800);
	Txt(p, d.clock, W - u * 0.6, u * 0.8, u * 0.7, C(0xe8f3ff), 1, 600, true);
	// Heading tape (only what falls inside it).
	const double ty = u * 1.8, th = u * 2.4;
	Box(p, u * 0.5, ty, W - u, th, C(0x0d1720), C(0x24384a), 3);
	const double ppd = (W - u) / 60;
	for (int a = static_cast<int>(std::floor(d.hdg - 32)); a <= d.hdg + 32; a++)
	{
		const double x = W / 2 + (a - d.hdg) * ppd;
		if (x - 1 < u * 0.5 || x + 1 > W - u * 0.5) continue;
		const bool big = ((a % 10) + 10) % 10 == 0;
		const double tall = big ? th * 0.4 : ((a % 5) + 5) % 5 == 0 ? th * 0.25 : th * 0.13;
		p.Rect(x - 1, ty + th - tall, 2, tall, C(0xcfe3f1));
		if (big && x - u > u * 0.5 && x + u < W - u * 0.5) Txt(p, Pad3(a), x, ty + th * 0.3, u * 0.6, C(0xcfe3f1), 0, 700);
	}
	p.Fill({{W / 2, ty + th * 0.55}, {W / 2 - u * 0.35, ty + th}, {W / 2 + u * 0.35, ty + th}}, C(0xffb000));
	// Big figures.
	const double fy = u * 4.8;
	const std::array<std::string, 2> cells[] = {
		{"HEADING", Fixed(d.hdg, 1) + "°"}, {"STW", Fixed(d.stw, 1) + " kn"}, {"SOG", Fixed(d.sog, 1) + " kn"}, {"COG", Fixed(d.cog, 1) + "°"},
	};
	const double cw = (W - u) / 4;
	for (int k = 0; k < 4; k++)
	{
		Box(p, u * 0.5 + k * cw + 3, fy, cw - 6, u * 3, C(0x0d1720), C(0x24384a), 3);
		Txt(p, cells[k][0], u * 0.5 + k * cw + cw / 2, fy + u * 0.6, u * 0.55, C(0x7fa6c4), 0, 600);
		Txt(p, cells[k][1], u * 0.5 + k * cw + cw / 2, fy + u * 1.9, u * 1.2, C(0xe8f3ff), 0, 700, true);
	}
	// Rudder and ROT bars.
	const auto bar = [&](double y, const std::string& label, double val, double max, const std::string& col) {
		const double x0 = u * 3.2, bw = W - x0 - u * 0.7;
		Txt(p, label, u * 0.6, y + u * 0.6, u * 0.55, C(0x7fa6c4), -1, 600);
		Box(p, x0, y, bw, u * 1.2, C(0x0d1720), C(0x24384a), 2);
		const double f = Clamp(val / max, -1, 1), mid = x0 + bw / 2;
		p.Rect(std::min(mid, mid + f * bw / 2), y + 2, std::fabs(f * bw / 2), u * 1.2 - 4, f < 0 ? C(0xe8352b) : C(0x2fbf4a));
		p.Rect(mid - 1, y, 2, u * 1.2, C(0xcfe3f1));
		Txt(p, col, x0 + bw - u * 0.3, y + u * 0.6, u * 0.5, C(0xe8f3ff), 1, 700, true);
	};
	bar(u * 8.3, "RUDDER", d.rudder, d.maxRudder, Fixed(std::fabs(d.rudder), 1) + "° " + Side(d.rudder));
	bar(u * 9.9, "ROT", d.rot, 60, Fixed(std::fabs(d.rot), 0) + "°/m " + Side(d.rot));
	// Propulsion.
	const double py = u * 11.7;
	const size_t n = d.rpm.size();
	for (size_t k = 0; k < n; k++)
	{
		const double pw = (W - u) / n, x = u * 0.5 + k * pw + 3;
		Box(p, x, py, pw - 6, u * 2.6, C(0x0d1720), C(0x24384a), 3);
		Txt(p, n > 1 ? d.engNames[k] + " RPM" : "SHAFT RPM", x + u * 0.3, py + u * 0.55, u * 0.5, C(0x7fa6c4), -1, 600);
		Txt(p, Num(JsRound(d.rpm[k])), x + pw - u * 0.9, py + u * 1.6, u * 1.1, C(0xe8f3ff), 1, 700, true);
		if (d.telegraph && k == 0) Txt(p, Upper(kTelegraph[d.order].name), x + u * 0.3, py + u * 2.1, u * 0.5, C(0xffb000), -1, 700);
	}
	// Bottom row: wind, depth, autopilot, position.
	const double by = u * 14.8, bw = (W - u) / 4;
	const std::string ap = d.apMode == ApMode::Off ? "HAND" : std::string(d.apMode == ApMode::Nav ? "NAV" : "AUTO") + " " + Pad3(d.apCourse) + "°";
	const std::array<std::string, 2> bottom[] = {
		{"WIND", Fixed(d.tws, 0) + " kn " + Pad3(d.twd) + "°"},
		{"DEPTH", d.depth > 999 ? "---" : Fixed(d.depth, 1) + " m"},
		{"AUTOPILOT", ap},
		{"UKC", d.ukc > 999 ? "---" : Fixed(d.ukc, 1) + " m"},
	};
	for (int k = 0; k < 4; k++)
	{
		Box(p, u * 0.5 + k * bw + 3, by, bw - 6, u * 2.4, C(0x0d1720), C(0x24384a), 3);
		Txt(p, bottom[k][0], u * 0.5 + k * bw + bw / 2, by + u * 0.55, u * 0.5, C(0x7fa6c4), 0, 600);
		Txt(p, bottom[k][1], u * 0.5 + k * bw + bw / 2, by + u * 1.55, u * 0.75, k == 3 && d.ukc < 3 ? C(0xff5040) : C(0xe8f3ff), 0, 700, true);
	}
	Txt(p, FormatLatLon(d.lat, d.lon, 4), W / 2, H - u * 1.2, u * 0.6, C(0xcfe3f1), 0, 600, true);
	if (!d.alarms.empty())
	{
		BoxFill(p, u * 0.5, H - u * 0.95, W - u, u * 0.85, static_cast<long long>(std::floor(d.t * 2)) % 2 ? C(0x6a1712) : C(0xd0261b), 2);
		Txt(p, Upper(d.alarms[0]), W / 2, H - u * 0.52, u * 0.5, C(0xffffff), 0, 700);
	}
}

/** Engine page in the style of Mercury VesselView on the go-fast's MFD. */
void EngineScreen(Picture& p, double W, double H, const CockpitData& d, const std::string& title)
{
	p.Rect(0, 0, W, H, C(0x060708));
	const double u = H / 20;
	// Two tachometer arcs.
	for (size_t k = 0; k < d.rpm.size(); k++)
	{
		const double r = d.rpm[k];
		const double cx = W * (k == 0 ? 0.25 : 0.75), cy = H * 0.42, R = H * 0.3;
		p.Arc(cx, cy, R, 0.75 * kPi, 2.25 * kPi, R * 0.16, C(0x26292c));
		const double f = Clamp(std::fabs(r) / d.maxRpm, 0, 1);
		if (f > 0) p.Arc(cx, cy, R, 0.75 * kPi, 0.75 * kPi + f * 1.5 * kPi, R * 0.16, f > 0.94 ? C(0xe8352b) : C(0xf4f4f4));
		p.Arc(cx, cy, R, 0.75 * kPi + 0.94 * 1.5 * kPi, 2.25 * kPi, R * 0.04, C(0xe8352b));
		Txt(p, Num(JsRound(std::fabs(r))), cx, cy, R * 0.42, C(0xffffff), 0, 700);
		Txt(p, "RPM", cx, cy + R * 0.38, R * 0.14, C(0x9aa3ab), 0, 600);
		Txt(p, Upper(d.engNames[k]), cx, cy - R * 0.45, R * 0.15, C(0x9aa3ab), 0, 700);
		const EngineState st = d.engState[k];
		Txt(p, st == EngineState::Running ? (d.engine >= 0 ? "F" : "R") : st == EngineState::Starting ? "CRANK" : "OFF", cx, cy + R * 0.75, R * 0.2,
			st == EngineState::Running ? C(0x5ee08a) : C(0xffb000), 0, 800);
	}
	// Speed in the middle, mph like the boat's own dash.
	Txt(p, Fixed(d.sog * 1.15078, 0), W / 2, H * 0.36, u * 2.6, C(0xffffff), 0, 800);
	Txt(p, "MPH", W / 2, H * 0.48, u * 0.7, C(0x9aa3ab), 0, 600);
	// Bottom strip: fuel, flow, oil, temperature, battery.
	const double by = H * 0.76;
	const std::array<std::string, 2> items[] = {
		{"FUEL", Num(JsRound(d.fuel * 100)) + "%"},
		{"FUEL FLOW", Fixed(d.burn / 3.785, 0) + " gph"},
		{"OIL", Fixed(d.oilPsi, 0) + " psi"},
		{"TEMP", Fixed(d.waterF, 0) + "°F"},
		{"BATT", Fixed(d.volts, 1) + " V"},
	};
	const double iw = W / 5;
	for (int k = 0; k < 5; k++)
	{
		Box(p, k * iw + 4, by, iw - 8, H * 0.2, C(0x111316), C(0x2a2d30), 4);
		Txt(p, items[k][0], k * iw + iw / 2, by + H * 0.05, u * 0.65, C(0x9aa3ab), 0, 600);
		Txt(p, items[k][1], k * iw + iw / 2, by + H * 0.13, u * 1.1, C(0xffffff), 0, 700);
	}
	Txt(p, title, W / 2, u * 0.8, u * 0.6, C(0x5f676e), 0, 700);
}

/** Echo sounder: the depth under the keel over the last minute. */
void EchoScreen(Picture& p, double W, double H, const CockpitData& d)
{
	p.Rect(0, 0, W, H, C(0x04101c));
	const double u = H / 12;
	Txt(p, "ECHO SOUNDER", u * 0.4, u * 0.6, u * 0.5, C(0xcfe3f1), -1, 700);
	Txt(p, d.depth > 999 ? "---" : Fixed(d.depth, 1) + " m", W - u * 0.4, u * 0.7, u * 0.8, C(0xffffff), 1, 800, true);
	const double top = u * 1.4, hgt = H - top - u * 0.3;
	const std::vector<double> vals = d.depthTrace.empty() ? std::vector<double>{d.ukc} : d.depthTrace;
	double max = 10;
	for (const double x : vals) max = std::max(max, std::min(x, 200.0));
	max *= 1.15;
	Pts pts{{0, H}};
	for (size_t k = 0; k < vals.size(); k++) pts.push_back({static_cast<double>(k) / std::max<size_t>(1, vals.size() - 1) * W, top + std::min(vals[k], 200.0) / max * hgt});
	pts.push_back({W, H});
	p.FillLinear(pts, {0, top}, {0, H}, {{0, C(0xff6a1f)}, {0.15, C(0xc22d1f)}, {1, C(0x3a0d10)}});
	for (int k = 1; k < 4; k++)
	{
		p.Rect(0, top + k / 4.0 * hgt, W, 1, C(0xcfe3f1, 0.2));
		Txt(p, Fixed(max * k / 4, 0), W - 4, top + k / 4.0 * hgt - u * 0.25, u * 0.38, C(0xcfe3f1), 1, 500);
	}
}

/**
 * Engine order plate under a fore-and-aft telegraph lever, seen from above
 * with ahead at the top. pos[k] gives each order's place along the plate
 * (-1 bottom .. 1 top) so the labels sit where the lever's knob stops.
 */
void TelegraphPlate(Picture& p, double W, double H, const CockpitData& d, const std::vector<double>& pos)
{
	p.Rect(0, 0, W, H, C(0x16181a));
	p.Rect(W * 0.44, H * 0.03, W * 0.12, H * 0.94, C(0x050505));  // the lever's slot
	for (int k = 0; k < kTelegraphSteps; k++)
	{
		const double y = H / 2 - (k < static_cast<int>(pos.size()) ? pos[k] : 0) * H * 0.46;
		const bool on = k == d.order;
		const Colour col = k < 4 ? C(0xe8352b) : k > 4 ? C(0x2fbf4a) : C(0xf2f2f2);
		std::string words = kTelegraph[k].name;
		for (const char* cut : {" astern", " ahead"})
		{
			const size_t at = words.find(cut);
			if (at != std::string::npos) words.erase(at, std::string(cut).size());
		}
		Box(p, W * 0.6, y - H * 0.035, W * 0.37, H * 0.07, on ? col : C(0x26292c), C(0x000000), 2);
		Txt(p, Upper(words), W * 0.785, y, H * 0.036, on ? C(0x000000) : col, 0, 800);
		p.Rect(W * 0.3, y - 1, W * 0.12, 2, col);
	}
	Txt(p, "AHEAD", W * 0.2, H * 0.1, H * 0.04, C(0x5ee08a), 0, 800);
	Txt(p, "ASTERN", W * 0.2, H * 0.9, H * 0.04, C(0xff6b5a), 0, 800);
}

// --- The go-fast's white-faced gauges, the alarm tiles and switches --------------------

void GoFastGauge(Picture& p, double W, const CockpitData& d, const std::string& which)
{
	Dial o;
	o.face = C(0xf4f2ec);
	o.ink = C(0x111111);
	o.needle = C(0xd8231c);
	o.bezel = Dial::Chrome;
	o.hubColor = C(0x222222);
	if (which == "tach0" || which == "tach1" || which == "tach2")
	{
		const int i = which.back() - '0';
		o.value = std::fabs(Rpm(d, i)) / 1000;
		o.min = 0;
		o.max = 7;
		o.a0 = -130;
		o.a1 = 130;
		o.major = 1;
		o.minor = 0.5;
		o.labels = 1;
		o.zones = {{6.2, 7, C(0xd8231c), 0.08}};
		o.title = i == 0 ? "PORT RPM×1000" : i + 1 < static_cast<int>(d.rpm.size()) ? "CENTRE RPM×1000" : "STBD RPM×1000";
	}
	else if (which == "heading")
	{
		o.value = d.hdg;
		o.min = 0;
		o.max = 360;
		o.a0 = 0;
		o.a1 = 360;
		o.major = 30;
		o.minor = 10;
		o.labels = 90;
		o.fmt = [](double v) { return v < 360 ? std::string(1, "NESW"[static_cast<int>(v) / 90]) : std::string(); };
		o.title = "HEADING";
		o.labelSize = 0.2;
	}
	else if (which == "mph")
	{
		o.value = d.sog * 1.15078;
		o.min = 0;
		o.max = 100;
		o.a0 = -130;
		o.a1 = 130;
		o.major = 10;
		o.minor = 5;
		o.labels = 20;
		o.title = "MPH";
		o.labelSize = 0.15;
	}
	else
	{
		// The small ones.
		o.a0 = -60;
		o.a1 = 60;
		o.labelSize = 0.22;
		o.titleY = 0.5;
		if (which == "fuel")
		{
			o.value = d.fuel;
			o.min = 0;
			o.max = 1;
			o.major = 0.25;
			o.labels = 0.5;
			o.fmt = [](double v) { return v == 0 ? std::string("E") : v == 1 ? std::string("F") : std::string("½"); };
			o.title = "FUEL";
			o.zones = {{0, 0.12, C(0xd8231c), 0.12}};
		}
		else if (which == "oil")
		{
			o.value = d.oilPsi;
			o.min = 0;
			o.max = 100;
			o.major = 25;
			o.labels = 50;
			o.title = "OIL PSI";
		}
		else if (which == "temp")
		{
			o.value = d.waterF;
			o.min = 100;
			o.max = 250;
			o.major = 50;
			o.labels = 150;
			o.title = "TEMP °F";
			o.zones = {{220, 250, C(0xd8231c), 0.12}};
		}
		else
		{
			o.value = d.volts;
			o.min = 8;
			o.max = 18;
			o.major = 2;
			o.labels = 4;
			o.title = "VOLTS";
		}
	}
	DrawDial(p, W, o);
}

std::vector<Tile> ShipAlarms(const CockpitData& d)
{
	return {
		{"ME STOP", d.engState.empty() || d.engState[0] != EngineState::Running},
		{"LOW FUEL", d.fuel < 0.1},
		{"SHALLOW", AnyAlarm(d, [](const std::string& a) { return StartsWith(a, "Shallow"); })},
		{"OFF COURSE", AnyAlarm(d, [](const std::string& a) { return Contains(a, "Off course"); })},
		{"NAV LTS", !d.lights},
		{"HEAVY ROLL", AnyAlarm(d, [](const std::string& a) { return a == "Heavy roll"; })},
		{"ANCHOR", AnyAlarm(d, [](const std::string& a) { return a == "Anchor dragging"; })},
		{"BNWAS", false},
	};
}

std::vector<Tile> GoFastSwitches(const CockpitData& d)
{
	return {
		{"NAV", d.lights},
		{"ANCHOR", false},
		{"BILGE", d.fuel >= 0 && AnyAlarm(d, [](const std::string& a) { return StartsWith(a, "Water"); })},
		{"BLOWER", std::any_of(d.engState.begin(), d.engState.end(), [](EngineState s) { return s == EngineState::Starting; })},
		{"HORN", false},
		{"U/W LTS", d.underwaterLights},
		{"WIPER", false},
		{"TABS", true},
	};
}
} // namespace

std::string FormatLatLon(double lat, double lon, int digits)
{
	return Fixed(std::fabs(lat), digits) + "°" + (lat >= 0 ? "N" : "S") + " " + Fixed(std::fabs(lon), digits) + "°" + (lon >= 0 ? "E" : "W");
}

void SampleCockpit(CockpitData& d, const Vessel& v, double dt, const CockpitEnv& env)
{
	const Systems& s = v.systems;
	const SystemsDef& cfg = *s.cfg;
	const PhysicsDef& p = v.def->physics;
	d.t += dt;
	d.hdg = v.Heading();
	d.cog = v.cog;
	d.sog = v.sog / kKnot;
	d.stw = v.speed / kKnot;
	d.rot = s.rot;
	d.maxRudder = p.maxSteer;
	d.rudder = Rad2Deg(v.steer);
	d.rudderCmd = v.steerCmd * p.maxSteer;
	d.steerFrac = v.steerCmd;
	d.engine = v.engine;
	d.thrCmd = v.throttleCmd;
	d.twoWay = d.telegraph = cfg.telegraph;
	d.maxRpm = cfg.maxRpm;
	d.rpm.clear();
	d.engNames.clear();
	d.engState.clear();
	for (const Engine& e : s.engines)
	{
		d.rpm.push_back(e.rpm * (cfg.telegraph && v.engine < 0 ? -1 : 1));
		d.engNames.push_back(e.name);
		d.engState.push_back(e.state);
	}
	d.order = s.order;
	d.depth = s.depth;
	d.ukc = s.underKeel;
	d.aws = std::hypot(v.windRel.x, v.windRel.z) / kKnot;
	d.awa = Rad2Deg(std::atan2(-v.windRel.x, v.windRel.z));
	d.tws = env.windSpeed / kKnot;
	d.twd = env.windFrom;
	d.hs = env.sigHeight;
	d.apMode = s.ap.mode;
	d.apCourse = s.ap.course;
	d.fuel = cfg.fuelLitres > 0 ? s.fuel / cfg.fuelLitres : 0;
	d.burn = s.burn;
	d.thruster = s.thruster;
	d.ch = env.vhf;
	d.lights = env.lights;
	d.underwaterLights = env.underwaterLights;
	Unproject(v.pos.x, v.pos.z, d.lat, d.lon);
	d.hours = env.hours;
	const int hh = static_cast<int>(std::floor(d.hours));
	const int mm = static_cast<int>(std::floor((d.hours - hh) * 60));
	const int ss = static_cast<int>(std::floor(((d.hours - hh) * 60 - mm) * 60));
	char clock[32];
	std::snprintf(clock, sizeof clock, "%02d:%02d:%02d", hh, mm, ss);
	d.clock = clock;
	d.alarms = s.alarms;
	d.night = env.daylight < 0.35;
	// Thrust direction of each azimuth unit / outdrive, degrees off the bow.
	const double az = std::fmod(-Rad2Deg(v.steer) + (v.engine < -0.02 ? 180 : 0) + 360, 360.0);
	d.az.assign(s.engines.size(), az > 180 ? az - 360 : az);
	// Engine sensors that the sim doesn't model, from how hard they run.
	const bool running = std::any_of(s.engines.begin(), s.engines.end(), [](const Engine& e) { return e.state == EngineState::Running; });
	const double load = std::fabs(v.engine);
	const double was = d.waterF > 0 ? d.waterF : 75;
	d.oilPsi = running ? 28 + 50 * load : 0;
	d.waterF = running ? std::min(165.0, was + dt * 4) : std::max(75.0, was - dt * 0.5);
	d.volts = running ? 14.2 : 12.5;
	d.radarRange = Num(env.rangeNm) + " NM";
	d.radarRings = Num(env.ringsNm);
	if (env.depthTrace) d.depthTrace = *env.depthTrace;
	else d.depthTrace.clear();
}

bool DrawFace(FaceOut& out, const FaceSpec& f, double W, double H, const CockpitData& d)
{
	out.pic.Begin(W, H, 1);
	out.images.clear();
	Picture& p = out.pic;
	const auto str = [&](size_t i, const char* def) { return i < f.s.size() ? f.s[i] : std::string(def); };
	const auto num = [&](size_t i, double def) { return i < f.n.size() ? f.n[i] : def; };
	const std::string& n = f.name;
	if (n == "radar") RadarScreen(out, W, H, d);
	else if (n == "chart") ChartScreen(out, W, H, d, str(0, "ecdis"));
	else if (n == "conning") ConningScreen(p, W, H, d);
	else if (n == "echo") EchoScreen(p, W, H, d);
	else if (n == "engines") EngineScreen(p, W, H, d, str(0, "VESSELVIEW"));
	else if (n == "rudder") RudderIndicator(p, W, H, d.rudder, d.rudderCmd, d.maxRudder);
	else if (n == "rot") RotIndicator(p, W, H, d, num(0, 60));
	else if (n == "rpm") RpmIndicator(p, W, H, d, static_cast<int>(num(0, 0)), str(0, "RPM"));
	else if (n == "speed") SpeedIndicator(p, W, H, d, num(0, 20));
	else if (n == "compass") CompassRepeater(p, W, H, d, str(0, "GYRO"));
	else if (n == "wind") WindIndicator(p, W, H, d);
	else if (n == "clock") ClockFace(p, W, H, d);
	else if (n == "azimuth") AzimuthIndicator(p, W, H, d, static_cast<int>(num(0, 0)), str(0, ""));
	else if (n == "repeater")
	{
		const std::string what = str(0, "hdg");
		if (what == "stw") DigitalRepeater(p, W, H, "SPEED", Fixed(d.stw, 1), "KN");
		else if (what == "depth") DigitalRepeater(p, W, H, "DEPTH", d.depth > 999 ? "---" : Fixed(d.depth, 1), "M");
		else if (what == "tws") DigitalRepeater(p, W, H, "WIND", Fixed(d.tws, 0), "KN");
		else DigitalRepeater(p, W, H, "HEADING", Fixed(d.hdg, 1), "°");
	}
	else if (n == "autopilot") AutopilotPanel(p, W, H, d);
	else if (n == "vhf") VhfPanel(p, W, H, d);
	else if (n == "shipAlarms") AlarmPanel(p, W, H, d, ShipAlarms(d));
	else if (n == "goFastSwitches") SwitchPanel(p, W, H, GoFastSwitches(d));
	else if (n == "telegraph") TelegraphPlate(p, W, H, d, f.n);
	else if (n == "bowThruster")
	{
		RudderIndicator(p, W, H, d.thruster * 100, d.thruster * 100, 100);
		p.Rect(0, H * 0.86, W, H * 0.1, C(0x121416));
		Txt(p, "BOW THRUSTER %", W / 2, H * 0.92, H * 0.045, C(0x9aa3ab));
	}
	else if (n == "gauge") GoFastGauge(p, W, d, str(0, "mph"));
	else return false;
	return true;
}
} // namespace ss
