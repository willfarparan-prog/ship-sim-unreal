#include "Bridge.h"

#include "ChartMap.h"

#include <cstdio>
#include <cstdarg>

namespace ss
{
const double kScopeRange[kScopeRanges] = {0.25, 0.5, 0.75, 1.5, 3, 6, 12};
const double kScopeRing[kScopeRanges] = {0.05, 0.1, 0.25, 0.5, 1, 2, 4};

namespace
{
constexpr double kDeg = kPi / 180;
constexpr double kNmM = 1852;

std::string Fmt(const char* format, ...)
{
	char text[160];
	va_list args;
	va_start(args, format);
	std::vsnprintf(text, sizeof text, format, args);
	va_end(args);
	return text;
}

std::string Pad3(double degrees) { return Fmt("%03d", static_cast<int>(JsRound(Wrap360(degrees))) % 360); }

/** 12,345 */
std::string Grouped(double value)
{
	const std::string digits = Fmt("%.0f", std::fabs(value));
	std::string out;
	for (size_t i = 0; i < digits.size(); i++)
	{
		if (i && (digits.size() - i) % 3 == 0) out += ',';
		out += digits[i];
	}
	return (value < -0.5 ? "-" : "") + out;
}

/** A point `r` from (cx, cy) on bearing `a` (radians, 0 up, clockwise). */
P2 On(double cx, double cy, double a, double r) { return {cx + std::sin(a) * r, cy - std::cos(a) * r}; }

void Face(Picture& p, double cx, double cy, double r)
{
	p.Disc(cx, cy, r, Rgb(0x0b141c));
	p.Ring(cx, cy, r, 2, Rgb(0x3a4a58));
}

void Needle(Picture& p, double cx, double cy, double a, double len, Colour colour, double width = 2.5)
{
	const P2 tip = On(cx, cy, a, len);
	p.Line(cx, cy, tip.x, tip.y, width, colour);
}

void Spoke(Picture& p, double cx, double cy, double a, double from, double to, double width, Colour colour)
{
	// A tick with square ends.
	const double ox = std::cos(a) * width / 2, oy = std::sin(a) * width / 2;
	const P2 A = On(cx, cy, a, from), B = On(cx, cy, a, to);
	p.Fill({{A.x - ox, A.y - oy}, {B.x - ox, B.y - oy}, {B.x + ox, B.y + oy}, {A.x + ox, A.y + oy}}, colour);
}

void Quadratic(std::vector<P2>& out, P2 control, P2 to)
{
	const P2 from = out.back();
	for (int i = 1; i <= 12; i++)
	{
		const double t = i / 12.0, u = 1 - t;
		out.push_back({u * u * from.x + 2 * u * t * control.x + t * t * to.x, u * u * from.y + 2 * u * t * control.y + t * t * to.y});
	}
}

} // namespace

double ScopeRandom::Next()
{
	state += 0x6d2b79f5u;
	uint32_t t = (state ^ (state >> 15)) * (1u | state);
	t = (t + (t ^ (t >> 7)) * (61u | t)) ^ t;
	return (t ^ (t >> 14)) / 4294967296.0;
}

// --- Radar and chart --------------------------------------------------------

void DrawRadar(Picture& p, const ScopeView& view, int range, double sweep, ScopeRandom& random)
{
	const double w = p.w, h = p.h;
	const double R = w / 2 - 4;
	const double rangeM = kScopeRange[range] * kNmM;
	const double scale = R / rangeM;
	const double rot = view.heading * kDeg;  // head up
	const double cs = std::cos(rot), sn = std::sin(rot);
	const double x = view.x, z = view.z;
	const auto toS = [&](double wx, double wz) {
		const double dx = (wx - x) * scale, dz = (wz - z) * scale;
		return P2{w / 2 + dx * cs + dz * sn, h / 2 - dx * sn + dz * cs};
	};

	p.Disc(w / 2, h / 2, R, Rgb(0x04130c));
	p.ClipCircle(w / 2, h / 2, R);

	// Land echoes: the coast lights up; inland returns are weaker.
	std::vector<P2> pts;
	if (view.world)
		for (const CoastPoly& poly : view.world->coast)
		{
			if (!(poly.maxX > x - rangeM && poly.minX < x + rangeM && poly.maxZ > z - rangeM && poly.minZ < z + rangeM)) continue;
			pts.clear();
			for (size_t i = 0; i + 1 < poly.pts.size(); i += 2) pts.push_back(toS(poly.pts[i], poly.pts[i + 1]));
			p.Fill(pts, Rgb(0xd6aa28, 0.45));
			p.Stroke(pts, 2.5, Rgb(0xffd65a, 0.95), true);
		}

	// Sea clutter near the boat, more in a bigger sea.
	const double hs = view.sigHeight;
	const double clutterR = std::min(R, hs * 450 * scale);
	if (clutterR > 3)
	{
		const int n = std::min(260, static_cast<int>(JsRound(hs * 70)));
		for (int i = 0; i < n; i++)
		{
			const double a1 = random.Next();
			const double a2 = random.Next();
			const double rr = clutterR * std::sqrt(a1) * (0.15 + 0.85 * a2);
			const double a = random.Next() * kPi * 2;
			p.Rect(w / 2 + std::cos(a) * rr, h / 2 + std::sin(a) * rr, 1.3, 1.3, Rgb(0xffd65a, 0.55));
		}
	}
	// Rain: a squall paints a patch of speckle, which the eye may not see
	// at all in the murk (and which can hide a small boat inside it).
	for (const ScopeRain& cell : view.rain)
	{
		const double k = cell.rate / 50;
		if (k < 0.05 || std::hypot(cell.x - x, cell.z - z) > rangeM + cell.r * 2) continue;
		const P2 at = toS(cell.x, cell.z);
		const double rr = cell.r * 1.1 * scale;
		const Colour speck = Rgb(0xffd65a, JsRound((0.2 + 0.35 * std::min(k, 1.0)) * 100) / 100);
		const int n = static_cast<int>(std::min(450.0, JsRound(rr * rr * 0.07 * std::min(k, 1.5)) + 8));
		for (int i = 0; i < n; i++)
		{
			const double q = rr * 0.6 * std::sqrt(std::max(0.0, -std::log(random.Next() + 1e-6)));
			const double a = random.Next() * kPi * 2;
			p.Rect(at.x + std::cos(a) * q, at.y + std::sin(a) * q, 1.6, 1.6, speck);
		}
	}
	// Buoys and boats.
	if (view.world)
		for (const Buoy& b : view.world->buoys)
		{
			if (std::fabs(b.x - x) > rangeM || std::fabs(b.z - z) > rangeM) continue;
			const P2 at = toS(b.x, b.z);
			p.Rect(at.x - 1.5, at.y - 1.5, 3, 3, Rgb(0xffd65a));
		}
	// The channel marks: steel buoys and piles show as small returns, lighthouses bigger.
	if (view.world)
		for (const NavAid& m : view.world->navaids)
		{
			if (std::fabs(m.x - x) > rangeM || std::fabs(m.z - z) > rangeM) continue;
			const P2 at = toS(m.x, m.z);
			const double size = m.kind == NavAid::Kind::Lighthouse ? 4 : 2.4;
			p.Rect(at.x - size / 2, at.y - size / 2, size, size, Rgb(0xffd65a));
		}
	for (const ScopeShip& o : view.ships)
	{
		if (std::hypot(o.x - x, o.z - z) > rangeM * 1.05) continue;
		const P2 at = toS(o.x, o.z);
		const double len = std::max(3.0, o.L * scale);
		p.Ellipse(at.x, at.y, std::max(1.6, o.B * scale), len / 2, (o.heading - view.heading) * kDeg, Rgb(0xffe27a));
		// Its course vector, 6 minutes ahead.
		const P2 end = toS(o.x + o.vx * 360, o.z + o.vz * 360);
		p.Line(at.x, at.y, end.x, end.y, 1, Rgb(0x8fd3ff, 0.8));
	}
	// Sweep with an afterglow.
	const double a0 = sweep - kPi / 2;
	p.Glow(w / 2, h / 2, R, a0 - 0.9, a0, Rgb(0x50ff8c, 0.22));
	// Range rings, heading line, bearing scale.
	const double ring = kScopeRing[range];
	const int rings = static_cast<int>(JsRound(kScopeRange[range] / ring));
	for (int i = 1; i <= rings; i++) p.Ring(w / 2, h / 2, R * i / rings, 1, Rgb(0x78ffaa, 0.28));
	p.Line(w / 2, h / 2, w / 2, h / 2 - R, 1, Rgb(0xffffff, 0.8));
	p.NoClip();
	p.Ring(w / 2, h / 2, R, 2, Rgb(0x3a4a58));
	// North mark.
	const double na = -rot;
	p.Text("N", w / 2 + std::sin(na) * (R - 8), h / 2 - std::cos(na) * (R - 8), 9, Rgb(0xff6b5a));
	p.Text(Fmt("%g nm · rings %g", kScopeRange[range], ring), 6, h - 8, 9, Rgb(0x8fe0a8), -1);
	p.Text("H UP", w - 6, 10, 9, Rgb(0x8fe0a8), 1);
}

void DrawChartView(Picture& p, const ScopeView& view, int range, const Waypoint* waypoint)
{
	const double w = p.w, h = p.h;
	const double rangeM = kScopeRange[range] * kNmM;
	const double k = w / 2 / rangeM;
	const double R = rangeM * 1.5;
	const auto toS = [&](double wx, double wz) { return P2{w / 2 + (wx - view.x) * k, h / 2 + (wz - view.z) * k}; };

	MapView chart;
	chart.x = view.x;
	chart.z = view.z;
	chart.scale = k;
	chart.ox = w / 2;
	chart.oy = h / 2;
	DrawChart(p, chart, view, waypoint, {R, true, 7});

	// Heading line and the 6-minute COG/SOG vector.
	const double hx = std::sin(view.heading * kDeg), hz = -std::cos(view.heading * kDeg);
	p.Line(w / 2, h / 2, w / 2 + hx * w, h / 2 + hz * w, 1, Rgb(0xffffff, 0.7));
	p.Line(w / 2, h / 2, w / 2 + view.vx * 360 * k, h / 2 + view.vz * 360 * k, 2, Rgb(0x41d7ff));
	// Anchor and its swing circle.
	const Anchor& a = view.anchor;
	if (a.state != AnchorState::Up)
	{
		const P2 at = toS(a.x, a.z);
		const double reach = std::sqrt(std::max(a.chain * a.chain - a.depth * a.depth, 1.0));
		p.Dashed(Picture::ArcPoints(at.x, at.y, reach * k, 0, kPi * 2, p.scale), 2, a.dragging ? Rgb(0xff6b5a) : Rgb(0xffffff, 0.6), 3, 3);
		const Colour white = Rgb(0xffffff);
		p.Ring(at.x, at.y - 4, 1.5, 1, white);
		p.Line(at.x, at.y - 2.5, at.x, at.y + 5, 1.4, white);
		p.Line(at.x - 3, at.y - 1, at.x + 3, at.y - 1, 1.2, white);
		p.Arc(at.x, at.y + 0.5, 4.5, 0.35, kPi - 0.35, 1.4, white);
	}
	p.Text(Fmt("%g nm · N UP", kScopeRange[range]), 6, h - 8, 9, Rgb(0xcfe3f1), -1);
}

// --- Dials ------------------------------------------------------------------

void DrawTelegraph(Picture& p, int order, double engine)
{
	const double cx = p.w / 2, cy = 62, r = 54;
	Face(p, cx, cy, r);
	const auto angOf = [](double i) { return (i - 4) * 28 * kDeg; };
	static const char* const labels[kTelegraphSteps] = {"FULL", "HALF", "SLOW", "D.S.", "STOP", "D.S.", "SLOW", "HALF", "FULL", "NAV"};
	for (int i = 0; i < kTelegraphSteps; i++)
	{
		const double a0 = angOf(i) - 14 * kDeg - kPi / 2, a1 = a0 + 28 * kDeg;
		std::vector<P2> wedge = Picture::ArcPoints(cx, cy, r - 2, a0, a1, p.scale);
		wedge.insert(wedge.begin(), {cx, cy});
		p.Fill(wedge, i == order ? Rgb(0xffb347, 0.35) : i < 4 ? Rgb(0xd0483a, 0.12) : i > 4 ? Rgb(0x3ee07a, 0.1) : Rgb(0xffffff, 0.08));
		p.Stroke(wedge, 1, Rgb(0x2a3846), true);
		const double a = angOf(i);
		const P2 at = On(cx, cy, a, r - 14);
		p.Text(labels[i], at.x, at.y, 7.5, Rgb(i == order ? 0xffffff : 0x9fb3c2), 0, true, a);
	}
	p.Text("ASTERN", cx - 30, cy + 26, 8, Rgb(0xe07a70));
	p.Text("AHEAD", cx + 30, cy + 26, 8, Rgb(0x6fe39b));
	// Answer pointer: where the engine actually is.
	double k = 4;
	for (int i = 0; i < kTelegraphSteps - 1; i++)
	{
		const double a = kTelegraph[i].throttle, b = kTelegraph[i + 1].throttle;
		if (engine >= a && engine <= b) k = i + (b > a ? (engine - a) / (b - a) : 0);
	}
	Needle(p, cx, cy, angOf(k), r - 22, Rgb(0x8fd3ff), 2);
	Needle(p, cx, cy, angOf(order), r - 6, Rgb(0xffb347), 3.5);
	p.Disc(cx, cy, 4, Rgb(0xffb347));
}

void DrawRpm(Picture& p, double size, double rpm, double max, const std::string& label, bool twoWay)
{
	const double cx = size / 2, cy = size / 2 + 4, r = size / 2 - 6;
	Face(p, cx, cy, r);
	const double span = 240 * kDeg, a0 = -span / 2;
	const auto toA = [&](double v) { return twoWay ? v / max * (span / 2) : a0 + v / max * span; };
	// red line near the top
	p.Arc(cx, cy, r - 5, toA(max * 0.92) - kPi / 2, toA(max) - kPi / 2, 4, Rgb(0xd0483a));
	if (twoWay) p.Arc(cx, cy, r - 5, toA(-max) - kPi / 2, toA(-max * 0.92) - kPi / 2, 4, Rgb(0xd0483a));
	const int n = 10;
	for (int i = 0; i <= n; i++)
	{
		const double v = twoWay ? -max + 2 * max * i / n : max * i / n;
		Spoke(p, cx, cy, toA(v), r - 2, r - (i % 2 ? 6 : 9), i % 2 ? 1 : 2, Rgb(0x8aa1b3));
	}
	Needle(p, cx, cy, toA(Clamp(rpm, twoWay ? -max * 1.05 : 0, max * 1.05)), r - 8, Rgb(0xffb347));
	p.Disc(cx, cy, 3.5, Rgb(0xffb347));
	p.Text(label, cx, cy + r * 0.42, 9, Rgb(0x8aa1b3));
	p.Text(Fmt("%.0f", JsRound(rpm) + 0.0), cx, cy + r * 0.7, 12, Rgb(0xffffff));
}

void DrawSteering(Picture& p, const std::string& control, double steer, double steerCmd, double engine, double maxSteerDeg)
{
	const double w = p.w, h = p.h;
	const double d = steer / kDeg;
	if (control == "azimuth")
	{
		// Both pods, seen from above: where they push and how hard.
		for (const int k : {-1, 1})
		{
			const double cx = w / 2 + k * 44, cy = h / 2, r = 36;
			Face(p, cx, cy, r);
			for (int a = 0; a < 360; a += 30) Spoke(p, cx, cy, a * kDeg, r - 2, r - 6, 1, Rgb(0x4a5c6c));
			const double ang = engine >= 0 ? -steer : kPi - steer;
			Needle(p, cx, cy, ang, 8 + 24 * std::fabs(engine), Rgb(engine >= 0 ? 0xffb347 : 0xe07a70), 4);
			p.Text(k < 0 ? "P" : "S", cx, cy + r - 9, 8, Rgb(0x8aa1b3));
		}
		p.Text(Fmt("%.0f° %s", std::fabs(d), steer > 0.01 ? "stbd" : steer < -0.01 ? "port" : ""), w / 2, h / 2, 10, Rgb(0xffffff));
		return;
	}
	// Rudder (or outboard) angle indicator: a half dial, port red, stbd green.
	const double cx = w / 2, cy = h - 10, r = h - 18, max = maxSteerDeg;
	const auto toA = [&](double v) { return v / max * 70 * kDeg; };
	p.Arc(cx, cy, r, -kPi / 2 - 70 * kDeg, -kPi / 2, 9, Rgb(0xd0483a, 0.75));
	p.Arc(cx, cy, r, -kPi / 2, -kPi / 2 + 70 * kDeg, 9, Rgb(0x3ee07a, 0.7));
	for (double v = -max; v <= max + 0.1; v += max > 30 ? 5 : 4) Spoke(p, cx, cy, toA(v), r - 5, r + 5, 1, Rgb(0x0b141c));
	const double side = std::sin(70 * kDeg) * (r + 4) + 8, up = std::cos(70 * kDeg) * (r + 4);
	p.Text(Fmt("%g", max), cx - side, cy - up, 8, Rgb(0xe07a70));
	p.Text(Fmt("%g", max), cx + side, cy - up, 8, Rgb(0x6fe39b));
	// Order (triangle) and actual (needle).
	const double ao = toA(steerCmd * max);
	p.Fill({On(cx, cy, ao, r - 8), On(cx, cy, ao - 0.06, r + 8), On(cx, cy, ao + 0.06, r + 8)}, Rgb(0xffb347));
	Needle(p, cx, cy, toA(d), r - 4, Rgb(0xffffff), 3);
	p.Text(Fmt("%.0f° %s", std::fabs(d), d > 0.5 ? "STBD" : d < -0.5 ? "PORT" : "MID"), cx, cy - r * 0.38, 12, Rgb(0xffffff));
	p.Text(control == "outboards" ? "DRIVES" : "RUDDER", cx, cy - r * 0.12, 8, Rgb(0x8aa1b3));
}

void DrawCompass(Picture& p, double heading, bool showCog, double cog, bool showCourse, double course)
{
	const double w = p.w, cx = w / 2, cy = w / 2, r = w / 2 - 4;
	Face(p, cx, cy, r);
	// Card: turns so the heading is at the lubber line (top).
	for (int d = 0; d < 360; d += 5)
	{
		const double a = (d - heading) * kDeg;
		const bool big = d % 10 == 0;
		Spoke(p, cx, cy, a, r - 2, r - (big ? 9 : 5), big ? 1.5 : 1, Rgb(big ? 0xcfe3f1 : 0x6c8294));
		if (d % 30 == 0)
		{
			const std::string label = d == 0 ? "N" : d == 90 ? "E" : d == 180 ? "S" : d == 270 ? "W" : Fmt("%d", d / 10);
			const P2 at = On(cx, cy, a, r - 18);
			p.Text(label, at.x, at.y, d % 90 == 0 ? 12 : 9, Rgb(d == 0 ? 0xff6b5a : 0xcfe3f1));
		}
	}
	// COG (cyan) and autopilot course (magenta) marks on the rim.
	const auto mark = [&](double degrees, Colour colour) {
		const double a = (degrees - heading) * kDeg;
		p.Fill({On(cx, cy, a, r - 11), On(cx, cy, a - 0.07, r + 1), On(cx, cy, a + 0.07, r + 1)}, colour);
	};
	if (showCog) mark(cog, Rgb(0x41d7ff));
	if (showCourse) mark(course, Rgb(0xff4fa3));
	// Lubber line and ship.
	p.Line(cx, cy - r - 2, cx, cy - r + 14, 2.5, Rgb(0xffb347));
	p.Fill({{cx, cy - 16}, {cx + 7, cy + 10}, {cx - 7, cy + 10}}, Rgb(0xffffff, 0.25));
	p.Text(Pad3(heading) + "°", cx, cy + 2, 20, Rgb(0xffffff));
	p.Text("HDG T", cx, cy + 19, 8, Rgb(0x8aa1b3));
}

void DrawRot(Picture& p, double rot, double length)
{
	const double w = p.w;
	const double span = length > 100 ? 60 : length > 30 ? 150 : 300;  // deg/min full scale
	p.Rect(4, 4, w - 8, 12, Rgb(0x0b141c));
	const double x0 = w / 2, k = Clamp(rot / span, -1, 1) * (w / 2 - 6);
	p.Rect(std::min(x0, x0 + k), 5, std::fabs(k), 10, Rgb(rot < 0 ? 0xd0483a : 0x3ee07a));
	p.Rect(x0 - 0.5, 3, 1, 14, Rgb(0xcfe3f1));
	p.Text(Fmt("ROT %s%.0f°/min", rot >= 0 ? "+" : "", rot), x0, 24, 9, Rgb(0xcfe3f1));
}

void DrawDepth(Picture& p, const std::vector<double>& trace, double underKeel, double length)
{
	const double w = p.w, h = p.h;
	p.Rect(0, 0, w, h, Rgb(0x0b141c));
	double max = 10;
	for (const double d : trace) max = std::max(max, std::min(d, 200.0));
	max *= 1.1;
	if (!trace.empty())
	{
		std::vector<P2> bed{{0, h}};
		for (size_t i = 0; i < trace.size(); i++) bed.push_back({i / 119.0 * w, Clamp(trace[i], 0, max) / max * h});
		bed.push_back({(trace.size() - 1) / 119.0 * w, h});
		p.Fill(bed, Rgb(0x7a5a34));
	}
	const double shoal = length > 100 ? 5 : length > 30 ? 2.5 : 1.2;
	p.Dashed({{0, shoal / max * h}, {w, shoal / max * h}}, 1, Rgb(0xff6b5a, 0.8), 3, 3);
	p.Text(Fmt(underKeel >= 100 ? "%.0f m under keel" : "%.1f m under keel", underKeel), w - 4, 9, 10, Rgb(underKeel < shoal ? 0xff6b5a : 0xffffff), 1);
	p.Text("DEPTH", 4, 9, 8, Rgb(0x8aa1b3), -1);
}

void DrawWind(Picture& p, double relX, double relZ, double trueSpeed, double trueFrom)
{
	const double cx = 29, cy = p.h / 2, r = 26;
	Face(p, cx, cy, r);
	// Boat outline.
	std::vector<P2> hull{{cx, cy - 12}};
	Quadratic(hull, {cx + 7, cy - 2}, {cx + 5, cy + 11});
	hull.push_back({cx - 5, cy + 11});
	Quadratic(hull, {cx - 7, cy - 2}, {cx, cy - 12});
	p.Stroke(hull, 1.5, Rgb(0x6c8294));
	// Apparent wind: it comes from the opposite way to the air's motion.
	const double aws = std::hypot(relX, relZ);
	const double awa = std::atan2(-relX, relZ);  // relative bearing it comes from, + = starboard
	if (aws > 0.2)
	{
		const P2 tip = On(cx, cy, awa, r - 3), in = On(cx, cy, awa, 9);
		p.Line(tip.x, tip.y, in.x, in.y, 3, Rgb(0xffb347));
	}
	const double deg = Wrap180(awa / kDeg);
	p.Text("WIND", 64, 9, 8, Rgb(0x8aa1b3), -1);
	p.Text(Fmt("App %.0f kt %.0f° %s", aws / kKnot, std::fabs(deg), deg > 1 ? "stbd" : deg < -1 ? "port" : "ahead"), 64, 24, 11, Rgb(0xffffff), -1);
	p.Text(Fmt("True %.0f kt from ", trueSpeed / kKnot) + Pad3(trueFrom) + "°", 64, 40, 10, Rgb(0xcfe3f1), -1);
}

// --- Words ------------------------------------------------------------------

std::vector<Row> EngineRows(const Vessel& v)
{
	const Systems& s = v.systems;
	const SystemsDef& cfg = *s.cfg;
	std::vector<Row> rows;
	if (cfg.telegraph) rows.push_back({{"Order", Ink::Key}, {std::string(" ") + kTelegraph[s.order].name}});
	else rows.push_back({{"Throttle", Ink::Key}, {Fmt(" %s %.0f%%%s", v.throttleCmd >= 0 ? "Ahead" : "Astern", std::fabs(v.throttleCmd * 100), s.engines.size() > 2 ? " (all)" : s.engines.size() > 1 ? " (both)" : "")}});
	const bool big = cfg.fuelLitres > 1e6;
	const double percent = s.fuel / cfg.fuelLitres * 100;
	rows.push_back({{"Fuel", Ink::Key}, {Fmt(" %.0f%% · ", percent) + (big ? Fmt("%.0f t", s.fuel * 0.86 / 1000) : Grouped(JsRound(s.fuel)) + " L")}});
	std::string burn = big ? Fmt(" %.1f t/day", s.burn * 0.86 * 24 / 1000) : Fmt(" %.0f L/h", s.burn);
	if (s.burn > 1)
	{
		const double hours = s.fuel / s.burn;
		burn += hours > 48 ? Fmt(" · %.0f days left", hours / 24) : Fmt(" · %.1f h left", hours);
	}
	rows.push_back({{"Burn", Ink::Key}, {burn}});
	return rows;
}

std::vector<Row> NavRows(const Vessel& v, const Waypoint* waypoint)
{
	std::vector<Row> rows;
	rows.push_back({{"STW", Ink::Key}, {Fmt(" %.1f kt · ", v.speed / kKnot)}, {"SOG", Ink::Key}, {Fmt(" %.1f kt", v.sog / kKnot)}});
	const double drift = std::hypot(v.current.x, v.current.z) / kKnot;
	const double set = Wrap360(std::atan2(v.current.x, -v.current.z) / kDeg);
	rows.push_back({{"COG", Ink::Key}, {" " + Pad3(v.cog) + "° · "}, {"Set", Ink::Key}, {drift > 0.05 ? " " + Pad3(set) + Fmt("° %.1f kt", drift) : std::string(" slack")}});
	double lat = 0, lon = 0;
	Unproject(v.pos.x, v.pos.z, lat, lon);
	rows.push_back({{"GPS", Ink::Key}, {Fmt(" %.4f°%s %.4f°%s", std::fabs(lat), lat >= 0 ? "N" : "S", std::fabs(lon), lon >= 0 ? "E" : "W")}});
	std::string wpt = " none (set one on the map, M)";
	if (waypoint)
	{
		const double dx = waypoint->x - v.pos.x, dz = waypoint->z - v.pos.z;
		const double away = std::hypot(dx, dz), nm = away / kNmM;
		wpt = " " + Pad3(Wrap360(std::atan2(dx, -dz) / kDeg)) + (nm < 10 ? Fmt("° · %.2f nm", nm) : Fmt("° · %.1f nm", nm));
		// Speed made good toward it.
		const double vmg = (v.vel.x * dx + v.vel.z * dz) / std::max(away, 1.0) / kKnot;
		const double eta = vmg > 0.5 ? nm / vmg : 0;
		if (eta >= 1) wpt += Fmt(" · ETA %dh%02d", static_cast<int>(eta), static_cast<int>(JsRound(std::fmod(eta, 1.0) * 60)));
		else if (eta > 0) wpt += Fmt(" · ETA %.0f min", JsRound(eta * 60));
	}
	rows.push_back({{"WPT", Ink::Key}, {wpt}});
	return rows;
}

int ScopeTarget(const Mover& own, const std::vector<Mover>& others, double rangeNm)
{
	int best = -1;
	Encounter bestE;
	bool risky = false;
	for (size_t i = 0; i < others.size(); i++)
	{
		const Encounter e = EncounterOf(own, others[i]);
		if (e.range > rangeNm * kNmM) continue;
		const bool risk = e.cpa < 0.5 * kNmM && e.tcpa > 0 && e.tcpa < 1200;
		const bool better = best < 0 || (risk && !risky) || (risk == risky && (risk ? e.tcpa < bestE.tcpa : e.range < bestE.range));
		if (!better) continue;
		best = static_cast<int>(i);
		bestE = e;
		risky = risk;
	}
	return best;
}

std::vector<Row> TargetRows(const std::string& name, const Encounter& e, const Encounter& first, double visibility)
{
	const double cpa = e.cpa / kNmM;
	const bool danger = cpa < 0.25 && e.tcpa > 0 && e.tcpa < 1200;
	const bool risky = e.cpa < 0.5 * kNmM && e.tcpa > 0 && e.tcpa < 1200;
	// Rule 19: in restricted visibility, with her not in sight, nobody stands on.
	const bool unseen = visibility < 3704 && e.range > visibility;
	std::vector<Row> rows;
	rows.push_back({{name, Ink::Key},
		{" " + Pad3(e.bearing) + Fmt("° %.2f nm · ", e.range / kNmM)},
		{Fmt("CPA %.2f nm", cpa) + (e.tcpa > 0 ? Fmt(" in %.0f min", e.tcpa / 60) : std::string(" (opening)")), danger ? Ink::Bad : Ink::Plain}});
	if (risky)
	{
		const bool act = unseen || first.role == EncounterRole::GiveWay || first.role == EncounterRole::Both;
		rows.push_back({{unseen ? DescribeRestricted(e) : DescribeEncounter(first), act ? Ink::Bad : Ink::Dim}});
	}
	return rows;
}

// --- The console's memory ---------------------------------------------------

void Bridge::Update(double dt, double underKeel)
{
	// The depth trace keeps running with the console hidden.
	traceT += dt;
	if (traceT > 0.5)
	{
		traceT = 0;
		depthTrace.push_back(underKeel);
		if (depthTrace.size() > 120) depthTrace.erase(depthTrace.begin());
	}
	sweep = std::fmod(sweep + dt * kPi * 2 / 2.5, kPi * 2);
}

void Bridge::NewBoat()
{
	depthTrace.clear();
}

void Bridge::StepRange(int d)
{
	range = std::max(0, std::min(kScopeRanges - 1, range + d));
}
} // namespace ss
