#include "Draw2D.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
constexpr double kPi2 = 6.283185307179586;
constexpr int kSub = 4;  // sample rows to a pixel when filling
}

Colour Rgb(uint32_t hex, double a)
{
	return {((hex >> 16) & 255) / 255.f, ((hex >> 8) & 255) / 255.f, (hex & 255) / 255.f, static_cast<float>(a)};
}

void Picture::Begin(double width, double height, double pixelsPerUnit)
{
	w = width;
	h = height;
	scale = pixelsPerUnit;
	pw = std::max(1, static_cast<int>(std::lround(width * scale)));
	ph = std::max(1, static_cast<int>(std::lround(height * scale)));
	bgra.assign(static_cast<size_t>(pw) * ph * 4, 0);
	cover.assign(static_cast<size_t>(pw) * ph, 0.f);
	labels.clear();
	clip = false;
	x0 = y0 = 1 << 30;
	x1 = y1 = -1;
}

void Picture::ClipCircle(double cx, double cy, double r)
{
	clip = true;
	ccx = cx * scale;
	ccy = cy * scale;
	cr = r * scale;
}

void Picture::Touch(int ax, int ay, int bx, int by)
{
	x0 = std::min(x0, ax);
	y0 = std::min(y0, ay);
	x1 = std::max(x1, bx);
	y1 = std::max(y1, by);
}

void Picture::Put(size_t i, Colour c, float amount)
{
	const float sa = c.a * amount;
	if (sa <= 0) return;
	uint8_t* p = &bgra[i * 4];
	const float da = p[3] / 255.f;
	const float oa = sa + da * (1 - sa);
	const float under = da * (1 - sa);
	const float src[3] = {c.b, c.g, c.r};
	for (int k = 0; k < 3; k++) p[k] = static_cast<uint8_t>(std::min(255.f, (src[k] * sa * 255 + p[k] * under) / oa + 0.5f));
	p[3] = static_cast<uint8_t>(std::min(255.f, oa * 255 + 0.5f));
}

template <class F>
void Picture::InkWith(F colourAt)
{
	for (int y = y0; y <= y1; y++)
		for (int x = x0; x <= x1; x++)
		{
			const size_t i = static_cast<size_t>(y) * pw + x;
			float k = cover[i];
			if (k <= 0) continue;
			cover[i] = 0;
			if (clip)
			{
				const double d = std::hypot(x + 0.5 - ccx, y + 0.5 - ccy);
				k *= static_cast<float>(std::min(1.0, std::max(0.0, cr + 0.5 - d)));
			}
			Put(i, colourAt(x, y), std::min(k, 1.f));
		}
	x0 = y0 = 1 << 30;
	x1 = y1 = -1;
}

void Picture::Ink(Colour c)
{
	InkWith([c](int, int) { return c; });
}

void Picture::Fill(const std::vector<P2>& pts, Colour c)
{
	Cover(pts);
	if (x1 >= 0) Ink(c);
}

void Picture::FillLinear(const std::vector<P2>& pts, P2 a, P2 b, const std::vector<Stop>& stops)
{
	if (stops.empty()) return;
	Cover(pts);
	if (x1 < 0) return;
	// Along the gradient, in pixels: t = ((p - a) . (b - a)) / |b - a|^2.
	const double ax = a.x * scale, ay = a.y * scale, dx = (b.x - a.x) * scale, dy = (b.y - a.y) * scale;
	const double len2 = std::max(1e-9, dx * dx + dy * dy);
	InkWith([&](int x, int y) {
		const double t = ((x + 0.5 - ax) * dx + (y + 0.5 - ay) * dy) / len2;
		if (t <= stops.front().at) return stops.front().colour;
		for (size_t i = 1; i < stops.size(); i++)
		{
			if (t > stops[i].at) continue;
			const Stop& s0 = stops[i - 1];
			const Stop& s1 = stops[i];
			const float f = static_cast<float>(s1.at > s0.at ? (t - s0.at) / (s1.at - s0.at) : 1);
			// Mixed with straight alpha weighted, as the canvas does (premultiplied).
			const float a0 = s0.colour.a * (1 - f), a1 = s1.colour.a * f, sa = a0 + a1;
			if (sa <= 0) return Colour{0, 0, 0, 0};
			return Colour{(s0.colour.r * a0 + s1.colour.r * a1) / sa, (s0.colour.g * a0 + s1.colour.g * a1) / sa, (s0.colour.b * a0 + s1.colour.b * a1) / sa, sa};
		}
		return stops.back().colour;
	});
}

void Picture::Cover(const std::vector<P2>& pts)
{
	const size_t n = pts.size();
	if (n < 3) return;
	// The edges that cross each row of pixels.
	if (rows.size() < static_cast<size_t>(ph)) rows.resize(ph);
	int top = ph, bottom = -1;
	for (size_t i = 0; i < n; i++)
	{
		const double a = pts[i].y * scale, b = pts[(i + 1) % n].y * scale;
		if (a == b) continue;
		const double lo = std::min(a, b), hi = std::max(a, b);
		if (hi <= 0 || lo >= ph) continue;
		const int first = std::max(0, static_cast<int>(std::floor(lo)));
		const int last = std::min(ph - 1, static_cast<int>(std::floor(hi)));
		for (int y = first; y <= last; y++) rows[y].push_back(i);
		top = std::min(top, first);
		bottom = std::max(bottom, last);
	}
	std::vector<std::pair<double, int>> cross;
	for (int y = top; y <= bottom; y++)
	{
		if (rows[y].empty()) continue;
		int rx0 = pw, rx1 = -1;
		for (int s = 0; s < kSub; s++)
		{
			const double sy = y + (s + 0.5) / kSub;
			cross.clear();
			for (const size_t i : rows[y])
			{
				const P2& a = pts[i];
				const P2& b = pts[(i + 1) % n];
				const double ay = a.y * scale, by = b.y * scale;
				if ((ay <= sy) == (by <= sy)) continue;
				cross.push_back({(a.x + (b.x - a.x) * (sy - ay) / (by - ay)) * scale, by > ay ? 1 : -1});
			}
			std::sort(cross.begin(), cross.end());
			int winding = 0;
			for (size_t k = 0; k + 1 < cross.size(); k++)
			{
				winding += cross[k].second;
				if (!winding) continue;
				const double from = std::max(0.0, cross[k].first), to = std::min<double>(pw, cross[k + 1].first);
				if (to <= from) continue;
				const int a = static_cast<int>(from), b = std::min(pw - 1, static_cast<int>(to));
				float* row = &cover[static_cast<size_t>(y) * pw];
				for (int x = a; x <= b; x++) row[x] += static_cast<float>(std::max(0.0, std::min<double>(x + 1, to) - std::max<double>(x, from)) / kSub);
				rx0 = std::min(rx0, a);
				rx1 = std::max(rx1, b);
			}
		}
		if (rx1 >= rx0) Touch(rx0, y, rx1, y);
	}
	for (int y = top; y <= bottom; y++) rows[y].clear();
}

void Picture::Stroke(const std::vector<P2>& pts, double width, Colour c, bool closed)
{
	Mark(pts, width, closed);
	if (x1 >= 0) Ink(c);
}

void Picture::Strokes(const std::vector<std::vector<P2>>& lines, double width, Colour c)
{
	for (const std::vector<P2>& line : lines) Mark(line, width, false);
	if (x1 >= 0) Ink(c);
}

void Picture::Glow(double cx, double cy, double r, double a0, double a1, Colour c)
{
	const double px = cx * scale, py = cy * scale, pr = r * scale, span = a1 - a0;
	if (span <= 0) return;
	const int bx0 = std::max(0, static_cast<int>(px - pr)), bx1 = std::min(pw - 1, static_cast<int>(px + pr) + 1);
	const int by0 = std::max(0, static_cast<int>(py - pr)), by1 = std::min(ph - 1, static_cast<int>(py + pr) + 1);
	for (int y = by0; y <= by1; y++)
		for (int x = bx0; x <= bx1; x++)
		{
			const double dx = x + 0.5 - px, dy = y + 0.5 - py, d = std::hypot(dx, dy);
			if (d > pr + 0.5) continue;
			double a = std::fmod(std::atan2(dy, dx) - a0, kPi2);
			if (a < 0) a += kPi2;
			if (a > span) continue;
			Put(static_cast<size_t>(y) * pw + x, c, static_cast<float>(a / span * std::min(1.0, pr + 0.5 - d)));
		}
}

void Picture::Mark(const std::vector<P2>& pts, double width, bool closed)
{
	const size_t n = pts.size();
	if (n < 2) return;
	const double half = width * scale / 2;
	const float thin = static_cast<float>(std::min(1.0, width * scale));
	const size_t segments = closed ? n : n - 1;
	for (size_t i = 0; i < segments; i++)
	{
		const double ax = pts[i].x * scale, ay = pts[i].y * scale;
		const double bx = pts[(i + 1) % n].x * scale, by = pts[(i + 1) % n].y * scale;
		const double pad = half + 1;
		if (std::max(ax, bx) < -pad || std::min(ax, bx) > pw + pad || std::max(ay, by) < -pad || std::min(ay, by) > ph + pad) continue;
		const double dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy;
		const int ry0 = std::max(0, static_cast<int>(std::floor(std::min(ay, by) - pad)));
		const int ry1 = std::min(ph - 1, static_cast<int>(std::ceil(std::max(ay, by) + pad)));
		for (int y = ry0; y <= ry1; y++)
		{
			// Only the stretch of the row the line can reach.
			double from = std::min(ax, bx), to = std::max(ax, bx);
			if (std::fabs(dy) > 1e-9)
			{
				const double ta = std::min(1.0, std::max(0.0, (y + 0.5 - pad - ay) / dy));
				const double tb = std::min(1.0, std::max(0.0, (y + 0.5 + pad - ay) / dy));
				from = std::min(ax + dx * ta, ax + dx * tb);
				to = std::max(ax + dx * ta, ax + dx * tb);
			}
			const int rx0 = std::max(0, static_cast<int>(std::floor(from - pad)));
			const int rx1 = std::min(pw - 1, static_cast<int>(std::ceil(to + pad)));
			if (rx1 < rx0) continue;
			for (int x = rx0; x <= rx1; x++)
			{
				const double px = x + 0.5 - ax, py = y + 0.5 - ay;
				const double t = len2 > 0 ? std::min(1.0, std::max(0.0, (px * dx + py * dy) / len2)) : 0;
				const double d = std::hypot(px - dx * t, py - dy * t);
				const float k = static_cast<float>(std::min(1.0, std::max(0.0, half + 0.5 - d))) * thin;
				float& at = cover[static_cast<size_t>(y) * pw + x];
				if (k > at) at = k;
			}
			Touch(rx0, y, rx1, y);
		}
	}
}

void Picture::Line(double ax, double ay, double bx, double by, double width, Colour c) { Stroke({{ax, ay}, {bx, by}}, width, c); }

void Picture::Dashed(const std::vector<P2>& pts, double width, Colour c, double on, double off)
{
	double left = on;
	bool pen = true;
	std::vector<P2> dash;
	for (size_t i = 0; i + 1 < pts.size(); i++)
	{
		P2 at = pts[i];
		const P2 to = pts[i + 1];
		double len = std::hypot(to.x - at.x, to.y - at.y);
		if (pen && dash.empty()) dash.push_back(at);
		while (len > left)
		{
			const double t = left / len;
			at = {at.x + (to.x - at.x) * t, at.y + (to.y - at.y) * t};
			len -= left;
			if (pen)
			{
				dash.push_back(at);
				Stroke(dash, width, c);
				dash.clear();
				left = off;
			}
			else
			{
				dash.push_back(at);
				left = on;
			}
			pen = !pen;
		}
		left -= len;
		if (pen) dash.push_back(to);
	}
	Stroke(dash, width, c);
}

void Picture::Rect(double x, double y, double width, double height, Colour c)
{
	const double ax = x * scale, ay = y * scale, bx = (x + width) * scale, by = (y + height) * scale;
	const int rx0 = std::max(0, static_cast<int>(std::floor(ax))), rx1 = std::min(pw - 1, static_cast<int>(std::ceil(bx)) - 1);
	const int ry0 = std::max(0, static_cast<int>(std::floor(ay))), ry1 = std::min(ph - 1, static_cast<int>(std::ceil(by)) - 1);
	if (rx1 < rx0 || ry1 < ry0) return;
	for (int py = ry0; py <= ry1; py++)
		for (int px = rx0; px <= rx1; px++)
			cover[static_cast<size_t>(py) * pw + px] = static_cast<float>(
				std::max(0.0, std::min<double>(px + 1, bx) - std::max<double>(px, ax)) * std::max(0.0, std::min<double>(py + 1, by) - std::max<double>(py, ay)));
	Touch(rx0, ry0, rx1, ry1);
	Ink(c);
}

std::vector<P2> Picture::ArcPoints(double cx, double cy, double r, double a0, double a1, double pixelsPerUnit)
{
	const double span = std::min(kPi2, std::fabs(a1 - a0));
	const int n = std::max(6, std::min(720, static_cast<int>(std::ceil(span * r * pixelsPerUnit / 3))));
	std::vector<P2> out;
	out.reserve(n + 1);
	for (int i = 0; i <= n; i++)
	{
		const double a = a0 + (a1 - a0) * i / n;
		out.push_back({cx + std::cos(a) * r, cy + std::sin(a) * r});
	}
	return out;
}

void Picture::Disc(double cx, double cy, double r, Colour c) { Fill(ArcPoints(cx, cy, r, 0, kPi2, scale), c); }

void Picture::Ring(double cx, double cy, double r, double width, Colour c) { Stroke(ArcPoints(cx, cy, r, 0, kPi2, scale), width, c); }

void Picture::Arc(double cx, double cy, double r, double a0, double a1, double width, Colour c)
{
	// A slice of a ring, so that wide arcs end square.
	std::vector<P2> band = ArcPoints(cx, cy, r + width / 2, a0, a1, scale);
	const std::vector<P2> inner = ArcPoints(cx, cy, std::max(0.0, r - width / 2), a1, a0, scale);
	band.insert(band.end(), inner.begin(), inner.end());
	Fill(band, c);
}

void Picture::Sector(double cx, double cy, double r, double a0, double a1, Colour c)
{
	std::vector<P2> pts = ArcPoints(cx, cy, r, a0, a1, scale);
	pts.push_back({cx, cy});
	Fill(pts, c);
}

void Picture::Ellipse(double cx, double cy, double rx, double ry, double rotation, Colour c)
{
	const int n = std::max(10, std::min(96, static_cast<int>(std::max(rx, ry) * scale * 2)));
	const double cs = std::cos(rotation), sn = std::sin(rotation);
	std::vector<P2> pts;
	pts.reserve(n);
	for (int i = 0; i < n; i++)
	{
		const double a = kPi2 * i / n, x = std::cos(a) * rx, y = std::sin(a) * ry;
		pts.push_back({cx + x * cs - y * sn, cy + x * sn + y * cs});
	}
	Fill(pts, c);
}

void Picture::Text(const std::string& s, double x, double y, double size, Colour c, int align, bool bold, double angle)
{
	labels.push_back({s, x, y, size, c, align, bold, angle});
}
} // namespace ss
