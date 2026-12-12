#include "ChartMap.h"

#include "SimMath.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <limits>

namespace ss
{
namespace
{
constexpr double kDeg = kPi / 180;
constexpr double kNmM = 1852;
constexpr double kHandle = 30;  // px from your boat to its turning handle

std::string Fixed(double v, int digits)
{
	char b[64];
	std::snprintf(b, sizeof b, "%.*f", digits, v);
	return b;
}
std::string Pad3(double degrees)
{
	char b[16];
	std::snprintf(b, sizeof b, "%03d", static_cast<int>(JsRound(Wrap360(degrees))) % 360);
	return b;
}
/** JavaScript's String(n) for the scale bar's steps. */
std::string Num(double v)
{
	char b[32];
	std::snprintf(b, sizeof b, "%g", v);
	return b;
}

std::vector<P2> Turned(const std::vector<P2>& shape, double x, double y, double a)
{
	std::vector<P2> out;
	out.reserve(shape.size());
	const double c = std::cos(a), s = std::sin(a);
	for (const P2& q : shape) out.push_back({x + q.x * c - q.y * s, y + q.x * s + q.y * c});
	return out;
}

/** Text whose (x, y) is the browser's baseline: Picture's labels sit on their middle line. */
Label& Words(Picture& p, const std::string& s, double x, double baseline, double size, Colour c, int align, bool bold)
{
	p.Text(s, x, baseline - size * 0.35, size, c, align, bold, 0);
	return p.labels.back();
}
} // namespace

Colour WaypointColour() { return Rgb(0xff4fa3); }

P2 MapView::ToScreen(double wx, double wz) const
{
	const double dx = (wx - x) * scale, dz = (wz - z) * scale;
	const double c = std::cos(rot), s = std::sin(rot);
	return {ox + dx * c + dz * s, oy - dx * s + dz * c};
}

void MapView::ToWorld(double sx, double sy, double& wx, double& wz) const
{
	const double px = sx - ox, py = sy - oy;
	const double c = std::cos(rot), s = std::sin(rot);
	wx = x + (px * c - py * s) / scale;
	wz = z + (px * s + py * c) / scale;
}

void DrawDiamond(Picture& p, double x, double y, double r, Colour c)
{
	const std::vector<P2> pts{{x, y - r}, {x + r, y}, {x, y + r}, {x - r, y}};
	p.Fill(pts, c);
	p.Stroke(pts, 1.5, Rgb(0x000000, 0.6), true);
}

void DrawArrow(Picture& p, double x, double y, double a, double r, double alpha)
{
	const std::vector<P2> arrow = Turned({{0, -r * 1.25}, {r * 0.85, r}, {0, r * 0.45}, {-r * 0.85, r}}, x, y, a);
	p.Stroke(arrow, 3.5, Rgb(0x000000, 0.22 * alpha), true);  // a soft shadow
	p.Fill(arrow, Rgb(0xffffff, alpha));
	p.Stroke(arrow, 1.2, Rgb(0x000000, 0.7 * alpha), true);
}

void DrawChart(Picture& p, const MapView& at, const ScopeView& view, const Waypoint* waypoint, const ChartOptions& o)
{
	const double w = p.w, h = p.h;
	const double k = at.scale, R = o.radius;
	const auto toS = [&at](double wx, double wz) { return at.ToScreen(wx, wz); };

	p.Rect(0, 0, w, h, Rgb(0x1c3a50));
	if (view.world)
	{
		std::vector<const CoastPoly*> visible;
		const double minArea = 1 / (k * k);  // skip specks smaller than a pixel
		for (const CoastPoly& poly : view.world->coast)
			if (poly.maxX > at.x - R && poly.minX < at.x + R && poly.maxZ > at.z - R && poly.minZ < at.z + R && poly.area > minArea)
				visible.push_back(&poly);

		// Shallows: a light band along every shore.
		const double band = std::max(260 * k, 6.0);  // ~130 m off the beach, or 3 px
		std::vector<std::vector<P2>> shore;
		for (const CoastPoly* poly : visible)
		{
			const size_t n = poly->pts.size() / 2;
			shore.assign(1, {});
			for (size_t i = 0; i <= n; i++)
			{
				const size_t j = i % n;
				if (!shore.back().empty() && poly->cut[(i + n - 1) % n]) shore.push_back({});
				shore.back().push_back(toS(poly->pts[2 * j], poly->pts[2 * j + 1]));
			}
			p.Strokes(shore, band, Rgb(0x56aac4, 0.45));
		}
		std::vector<P2> pts;
		for (const CoastPoly* poly : visible)
		{
			pts.clear();
			for (size_t i = 0; i + 1 < poly->pts.size(); i += 2) pts.push_back(toS(poly->pts[i], poly->pts[i + 1]));
			const bool made = poly->name == "PortMiami" || poly->name == "Government Cut south jetty";
			p.Fill(pts, Rgb(made ? 0x77786f : poly->region == "bahamas" ? 0x6c7856 : poly->region == "cuba" ? 0x5f6c52 : 0x5d6b55));
		}

		// Building footprints, when zoomed in enough to see them.
		if (o.footprints && k > 0.05)
			for (const Footprint& f : view.world->footprints)
			{
				if (f.x < at.x - R || f.x > at.x + R || f.z < at.z - R || f.z > at.z + R) continue;
				const double c = std::cos(f.angle), s = std::sin(f.angle);
				const auto corner = [&](double u, double v) { return toS(f.x + u * c - v * s, f.z + u * s + v * c); };
				p.Fill({corner(-f.hw, -f.hd), corner(f.hw, -f.hd), corner(f.hw, f.hd), corner(-f.hw, f.hd)}, Rgb(0x9aa595));
			}

		// The channels' centre lines, dashed, and their marks: buoys as dots, daybeacons as
		// a red triangle or a green square, lighthouses as a yellow star of light.
		if (k > 0.004)
			for (const NavRoute& r : view.world->routes)
			{
				std::vector<P2> line;
				for (size_t i = 0; i + 1 < r.pts.size(); i += 2) line.push_back(toS(r.pts[i], r.pts[i + 1]));
				p.Dashed(line, 1, Rgb(0xc77dff, 0.55), 4, 4);
			}
		for (const NavAid& m : view.world->navaids)
		{
			const bool light = m.kind == NavAid::Kind::Lighthouse;
			if (!light && k <= 0.02) continue;
			const P2 q = toS(m.x, m.z);
			if (q.x < -8 || q.x > w + 8 || q.y < -8 || q.y > h + 8) continue;
			const Colour c = Rgb(m.colour == NavAid::Colour::Red ? 0xff4b3e : m.colour == NavAid::Colour::Green ? 0x3ee07a
				: m.colour == NavAid::Colour::Yellow ? 0xffd23f : 0xffffff);
			if (light)
			{
				p.Disc(q.x, q.y, 3.5, Rgb(0xffd65a));
				p.Disc(q.x, q.y, 1.5, Rgb(0x1a2b3c));
				if (k > 0.004 && !m.name.empty()) p.Text(m.name, q.x + 7, q.y - 5, 10, Rgb(0xffd65a), -1);
			}
			else if (m.kind == NavAid::Kind::Buoy)
				p.Disc(q.x, q.y, 2, c);
			else if (m.colour == NavAid::Colour::Red)
				p.Fill({{q.x, q.y - 3}, {q.x + 2.6, q.y + 1.6}, {q.x - 2.6, q.y + 1.6}}, c);
			else
				p.Fill({{q.x - 2, q.y - 2}, {q.x + 2, q.y - 2}, {q.x + 2, q.y + 2}, {q.x - 2, q.y + 2}}, c);
			if (k > 0.25 && !m.num.empty()) p.Text(m.num, q.x + 5, q.y + 4, 9, c, -1);
		}

		if (k > 0.02)
			for (const Buoy& b : view.world->buoys)
			{
				const P2 q = toS(b.x, b.z);
				if (q.x < -4 || q.x > w + 4 || q.y < -4 || q.y > h + 4) continue;
				p.Disc(q.x, q.y, 2, Rgb(b.type == "red" ? 0xff4b3e : b.type == "green" ? 0x3ee07a : 0xffffff));
			}
	}

	// A mission's berth (a bar along the pier face) or anchorage (a dashed ring).
	for (const ScopeMark& m : view.marks)
	{
		const P2 q = toS(m.x, m.z);
		if (m.r > 0)
		{
			p.Dashed(Picture::ArcPoints(q.x, q.y, std::max(6.0, m.r * k), 0, kPi * 2, p.scale), 2, Rgb(0xffd23f), 5, 4);
			if (k > 0.05) p.Text("ANCHORAGE", q.x + 8, q.y - 8, 11, Rgb(0xffd23f), -1);
			continue;
		}
		const double a = m.heading * kDeg - at.rot, half = std::max(5.0, m.length / 2 * k);
		p.Line(q.x - std::sin(a) * half, q.y + std::cos(a) * half, q.x + std::sin(a) * half, q.y - std::cos(a) * half, 4, Rgb(0xffd23f));
		if (k > 0.05) p.Text("BERTH", q.x + 8, q.y - 8, 11, Rgb(0xffd23f), -1);
	}

	// The waypoint, and a dashed line to it from you.
	if (waypoint)
	{
		const P2 wp = toS(waypoint->x, waypoint->z), me = toS(view.x, view.z);
		p.Dashed({me, wp}, 2, WaypointColour(), 6, 5);
		DrawDiamond(p, wp.x, wp.y, 7, WaypointColour());
	}

	// AI traffic: grey marks sized to the ship (at least a dot), with a
	// short line for her course; then your other boats, then you.
	const auto boatMark = [&](P2 q, double a, double r, Colour colour) {
		p.Fill(Turned({{0, -r * 1.3}, {r * 0.75, r}, {-r * 0.75, r}}, q.x, q.y, a), colour);
	};
	for (const ScopeShip& s : view.ships)
	{
		if (!s.traffic) continue;
		const P2 q = toS(s.x, s.z);
		if (q.x < -40 || q.x > w + 40 || q.y < -40 || q.y > h + 40) continue;
		const double r = std::max(2.5, std::min(6.0, s.L * k * 0.5));
		const double a = s.heading * kDeg - at.rot;
		const double speed = std::hypot(s.vx, s.vz);
		if (k * speed * 360 > 6) p.Line(q.x, q.y, q.x + std::sin(a) * k * speed * 360, q.y - std::cos(a) * k * speed * 360, 1, Rgb(0xc9d4de, 0.55));
		boatMark(q, a, r, Rgb(0xc9d4de));
	}
	for (const ScopeShip& s : view.ships)
		if (!s.traffic) boatMark(toS(s.x, s.z), s.heading * kDeg - at.rot, 5, Rgb(0x66e0ff));
	const P2 me = toS(view.x, view.z);
	DrawArrow(p, me.x, me.y, view.heading * kDeg - at.rot, o.arrow);
}

std::string RangeBearing(double fx, double fz, double tx, double tz)
{
	const double dx = tx - fx, dz = tz - fz;
	const double d = std::hypot(dx, dz) / kNmM;
	return Fixed(d, d < 10 ? 2 : 1) + " nm · " + Pad3(std::atan2(dx, -dz) / kDeg) + "°";
}

// --- The full-screen map ----------------------------------------------------------

BigMap::BigMap()
{
	// Graticule every half degree, as polylines in world metres.
	for (double lat = 23; lat <= 27.5 + 1e-9; lat += 0.5)
	{
		Line line{{}, Fixed(lat, 1) + "°N", true};
		for (int i = 0; -81 + i * 0.1 <= -75.4 + 1e-9; i++)
		{
			P2 q;
			Project(lat, -81 + i * 0.1, q.x, q.y);
			line.pts.push_back(q);
		}
		graticule.push_back(line);
	}
	for (double lon = -81; lon <= -75.5 + 1e-9; lon += 0.5)
	{
		Line line{{}, Fixed(std::fabs(lon), 1) + "°W", false};
		for (int i = 0; 22.9 + i * 0.1 <= 27.7 + 1e-9; i++)
		{
			P2 q;
			Project(22.9 + i * 0.1, lon, q.x, q.y);
			line.pts.push_back(q);
		}
		graticule.push_back(line);
	}
}

void BigMap::Resize(double width, double height)
{
	w = std::max(1.0, width);
	h = std::max(1.0, height);
	view.ox = w / 2;
	view.oy = h / 2;
}

void BigMap::Fit(const World& world)
{
	double minX = std::numeric_limits<double>::max(), maxX = -minX, minZ = minX, maxZ = -minX;
	for (const CoastPoly& poly : world.coast)
	{
		minX = std::min(minX, poly.minX);
		maxX = std::max(maxX, poly.maxX);
		minZ = std::min(minZ, poly.minZ);
		maxZ = std::max(maxZ, poly.maxZ);
	}
	if (minX > maxX) return;
	view = {(minX + maxX) / 2, (minZ + maxZ) / 2, std::min(w / (maxX - minX), h / (maxZ - minZ)) * 0.95, 0, w / 2, h / 2};
	fitted = true;
}

void BigMap::ZoomBy(double factor) { view.scale = std::clamp(view.scale * factor, 4e-4, 2.0); }

void BigMap::Wheel(double delta, double sx, double sy)
{
	double bx, bz, ax, az;
	view.ToWorld(sx, sy, bx, bz);
	view.scale = std::clamp(view.scale * std::exp(-delta * 0.0015), 4e-4, 2.0);
	view.ToWorld(sx, sy, ax, az);
	view.x += bx - ax;
	view.z += bz - az;
}

void BigMap::Centre(double x, double z)
{
	view.x = x;
	view.z = z;
	view.scale = std::max(view.scale, 0.02);
}

P2 BigMap::Handle(const MapBoat& b, double heading) const
{
	const P2 q = view.ToScreen(b.x, b.z);
	const double a = heading * kDeg;
	return {q.x + std::sin(a) * kHandle, q.y - std::cos(a) * kHandle};
}

int BigMap::GrabAt(double sx, double sy, const std::vector<MapBoat>& boats, int active, int& boat) const
{
	boat = -1;
	if (active < 0 || active >= static_cast<int>(boats.size())) return 0;
	const P2 hd = Handle(boats[active], boats[active].heading);
	if (std::hypot(hd.x - sx, hd.y - sy) < 10)
	{
		boat = active;
		return 2;
	}
	// Your own boat first, then the nearest of the others.
	double best = 14;
	for (int pass = 0; pass < 2; pass++)
		for (int i = 0; i < static_cast<int>(boats.size()); i++)
		{
			if ((pass == 0) != (i == active)) continue;
			const P2 q = view.ToScreen(boats[i].x, boats[i].z);
			const double d = std::hypot(q.x - sx, q.y - sy);
			if (d < best)
			{
				best = d;
				boat = i;
			}
		}
	return boat >= 0 ? 1 : 0;
}

void BigMap::Down(double sx, double sy, const std::vector<MapBoat>& boats, int active)
{
	down = true;
	moved = false;
	downX = sx;
	downY = sy;
	viewX = view.x;
	viewZ = view.z;
	grab = GrabAt(sx, sy, boats, active, grabBoat);
	ghost = grab != 0;
	if (ghost)
	{
		const MapBoat& b = boats[grabBoat];
		ghostBoat = grabBoat;
		gx = b.x;
		gz = b.z;
		ghostHeading = static_cast<int>(JsRound(b.heading)) % 360;
	}
	Hover(sx, sy);
}

void BigMap::Move(double sx, double sy)
{
	Hover(sx, sy);
	if (!down) return;
	const double dx = sx - downX, dy = sy - downY;
	if (std::hypot(dx, dy) > 4) moved = true;
	if (!moved) return;
	if (grab)
	{
		double wx, wz;
		view.ToWorld(sx, sy, wx, wz);
		if (grab == 1)
		{
			gx = wx;
			gz = wz;
		}
		else ghostHeading = static_cast<int>(JsRound(Wrap360(std::atan2(wx - gx, -(wz - gz)) / kDeg))) % 360;
	}
	else
	{
		view.x = viewX - dx / view.scale;
		view.z = viewZ - dy / view.scale;
	}
}

BigMap::Action BigMap::Up(const std::vector<MapBoat>& boats, const Waypoint* waypoint, bool cancel)
{
	(void)boats;
	Action out;
	if (!down) return out;
	down = false;
	if (grab)
	{
		if (moved && !cancel) out = {Action::MoveBoat, gx, gz, ghostBoat, ghostHeading};
		ghost = false;
	}
	else if (!moved && !cancel)
	{
		// A click: on the waypoint clears it, anywhere else sets it there.
		if (waypoint)
		{
			const P2 q = view.ToScreen(waypoint->x, waypoint->z);
			if (std::hypot(q.x - downX, q.y - downY) < 14) return {Action::ClearWaypoint};
		}
		out.kind = Action::SetWaypoint;
		view.ToWorld(downX, downY, out.x, out.z);
	}
	grab = 0;
	return out;
}

void BigMap::Draw(Picture& p, const World& world, const ScopeView& seen, const Waypoint* waypoint, const std::vector<MapBoat>& boats, int active) const
{
	const MapView& v = view;
	DrawChart(p, v, seen, waypoint, {std::hypot(w, h) / v.scale, true, 10});

	// Graticule.
	std::vector<P2> pts;
	for (const Line& g : graticule)
	{
		pts.clear();
		for (const P2& q : g.pts) pts.push_back(v.ToScreen(q.x, q.y));
		p.Stroke(pts, 1, Rgb(0xffffff, 0.08));
		if (g.lat)
		{
			const P2 q = pts.front();
			Words(p, g.label, 6, std::min(h - 6, std::max(12.0, q.y - 3)), 10, Rgb(0xffffff, 0.35), -1, true);
		}
		else Words(p, g.label, pts.back().x, 14, 10, Rgb(0xffffff, 0.35), 0, true);
	}

	// Place names.
	for (const Place& pl : world.places)
	{
		if (pl.kind == "town" && v.scale < 0.0012) continue;
		const P2 q = v.ToScreen(pl.x, pl.z);
		if (q.x < -50 || q.x > w + 50 || q.y < -20 || q.y > h + 20) continue;
		if (pl.kind == "water")
		{
			p.Text(pl.name, q.x, q.y, 12, Rgb(0xa0d2e6, 0.55), 0, false, 0);
			p.labels.back().italic = true;
		}
		else
		{
			const bool city = pl.kind == "city";
			p.Disc(q.x, q.y, city ? 3 : 2, Rgb(0xffffff));
			p.Text(pl.name, q.x + 6, q.y, city ? 13 : 11, Rgb(0xffffff), -1, true, 0);
			p.labels.back().outline = true;
		}
	}

	// Scale bar.
	const double target = 120 / v.scale / kNmM;
	const double steps[] = {0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 50, 100};
	double nm = steps[0];
	for (const double s : steps)
		if (s <= target) nm = s;
	const double px = nm * kNmM * v.scale;
	const Colour white = Rgb(0xffffff);
	p.Line(16, h - 18, 16 + px, h - 18, 2, white);
	p.Line(16, h - 23, 16, h - 13, 2, white);
	p.Line(16 + px, h - 23, 16 + px, h - 13, 2, white);
	Words(p, Num(nm) + " nm  (" + Fixed(nm * kNmM / 1000, nm < 1 ? 2 : 1) + " km)", 16, h - 28, 11, white, -1, true);

	// Your boat's turning handle, and the boat being dragged.
	if (active < 0 || active >= static_cast<int>(boats.size())) return;
	const MapBoat& a = boats[active];
	if (!ghost || ghostBoat != active)
	{
		const P2 q = v.ToScreen(a.x, a.z), hd = Handle(a, a.heading);
		p.Line(q.x, q.y, hd.x, hd.y, 1.5, Rgb(0xffffff, 0.7));
		p.Disc(hd.x, hd.y, 4.5, white);
	}
	if (ghost && ghostBoat >= 0 && ghostBoat < static_cast<int>(boats.size()))
	{
		const MapBoat& b = boats[ghostBoat];
		const P2 from = v.ToScreen(b.x, b.z), to = v.ToScreen(gx, gz);
		const bool onLand = world.IsLand(gx, gz);
		p.Dashed({from, to}, 1.5, Rgb(0xffffff, 0.8), 5, 4);
		DrawArrow(p, to.x, to.y, ghostHeading * kDeg, 11, 0.85);
		if (ghostBoat == active)
		{
			const double hr = ghostHeading * kDeg;
			p.Line(to.x, to.y, to.x + std::sin(hr) * kHandle, to.y - std::cos(hr) * kHandle, 1.5, Rgb(0xffffff, 0.7));
		}
		Label& l = Words(p, b.name + " · " + Pad3(ghostHeading) + "°" + (onLand ? " · on land, will go to nearest water" : ""), to.x + 14, to.y + 4, 12,
			onLand ? Rgb(0xff8a8a) : white, -1, true);
		l.outline = true;
	}
}

std::vector<Row> BigMap::Info(const World& world, const std::vector<MapBoat>& boats, int active, const Waypoint* waypoint) const
{
	(void)world;
	std::vector<Row> rows;
	if (active < 0 || active >= static_cast<int>(boats.size())) return rows;
	const MapBoat& a = boats[active];
	if (hovering)
	{
		double x, z, lat, lon;
		view.ToWorld(hx, hy, x, z);
		Unproject(x, z, lat, lon);
		rows.push_back({{Fixed(std::fabs(lat), 3) + "°" + (lat >= 0 ? "N" : "S") + " " + Fixed(std::fabs(lon), 3) + "°" + (lon >= 0 ? "E" : "W")}});
		rows.push_back({{"From boat", Ink::Key}, {" " + RangeBearing(a.x, a.z, x, z)}});
		int boat = -1;
		const int over = ghost ? 0 : GrabAt(hx, hy, boats, active, boat);
		if (over) rows.push_back({{boats[boat].name, Ink::Key}, {over == 2 ? " drag to turn" : " drag to move"}});
	}
	if (waypoint) rows.push_back({{"Waypoint", Ink::Key}, {" " + RangeBearing(a.x, a.z, waypoint->x, waypoint->z)}});
	if (rows.empty()) rows.push_back({{"Hover the map for position, range and bearing", Ink::Dim}});
	return rows;
}
} // namespace ss
