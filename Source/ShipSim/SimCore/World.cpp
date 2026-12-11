#include "World.h"

#include "Surf.h"

#include <cstring>

namespace ss
{
static constexpr double kShoreR = 5;      // collision radius of the coastline
static constexpr double kSegCell = 1000;
static constexpr double kPolyCell = 5000;

static long long CellKey(long long i, long long j) { return i * 1000003LL + j; }

template <class F>
static void ForCells(double x0, double z0, double x1, double z1, double size, F fn)
{
	const long long i0 = static_cast<long long>(std::floor(x0 / size)), i1 = static_cast<long long>(std::floor(x1 / size));
	const long long j0 = static_cast<long long>(std::floor(z0 / size)), j1 = static_cast<long long>(std::floor(z1 / size));
	for (long long i = i0; i <= i1; i++)
		for (long long j = j0; j <= j1; j++) fn(CellKey(i, j));
}

void World::Load(const Json& world, const Json& bathy, const unsigned char* bin, size_t binSize)
{
	coast.clear();
	shore.clear();
	segGrid.clear();
	polyGrid.clear();
	for (const Json& c : world["coast"].items)
	{
		CoastPoly p;
		p.minX = p.minZ = 1e30;
		p.maxX = p.maxZ = -1e30;
		for (const Json& v : c["pts"].items) p.pts.push_back(v.Num());
		const size_t n = p.pts.size() / 2;
		for (size_t i = 0; i < n; i++)
		{
			p.minX = std::min(p.minX, p.pts[2 * i]);
			p.maxX = std::max(p.maxX, p.pts[2 * i]);
			p.minZ = std::min(p.minZ, p.pts[2 * i + 1]);
			p.maxZ = std::max(p.maxZ, p.pts[2 * i + 1]);
		}
		p.name = c["name"].Str();
		p.region = c["region"].Str();
		p.area = c["area"].Num();
		std::vector<bool> cut(n, false);
		for (const Json& v : c["cut"].items)
			if (v.Num() < n) cut[static_cast<size_t>(v.Num())] = true;
		for (size_t i = 0; i < n; i++)
		{
			if (cut[i]) continue;
			const size_t j = (i + 1) % n;
			Segment s;
			s.ax = p.pts[2 * i];
			s.az = p.pts[2 * i + 1];
			s.bx = p.pts[2 * j];
			s.bz = p.pts[2 * j + 1];
			s.r = kShoreR;
			s.poly = static_cast<int>(coast.size());
			s.vertex = static_cast<int>(i);
			s.minX = std::min(s.ax, s.bx) - s.r;
			s.maxX = std::max(s.ax, s.bx) + s.r;
			s.minZ = std::min(s.az, s.bz) - s.r;
			s.maxZ = std::max(s.az, s.bz) + s.r;
			const int id = static_cast<int>(shore.size());
			shore.push_back(s);
			ForCells(s.minX, s.minZ, s.maxX, s.maxZ, kSegCell, [&](long long k) { segGrid[k].push_back(id); });
		}
		p.cut = cut;
		const int id = static_cast<int>(coast.size());
		ForCells(p.minX, p.minZ, p.maxX, p.maxZ, kPolyCell, [&](long long k) { polyGrid[k].push_back(id); });
		coast.push_back(std::move(p));
	}
	stamps.assign(shore.size(), 0);
	ClassifyBeaches();

	footprints.clear();
	for (const Json& f : world["footprints"].items) footprints.push_back({f.At(0).Num(), f.At(1).Num(), f.At(2).Num(), f.At(3).Num(), f.At(4).Num()});

	buoys.clear();
	for (const Json& b : world["buoys"].items) buoys.push_back({b["x"].Num(), b["z"].Num(), b["type"].Str()});
	zones.clear();
	for (const Json& z : world["zones"].items) zones.push_back({z["name"].Str(), z["x"].Num(), z["z"].Num(), z["r"].Num()});
	places.clear();
	for (const Json& q : world["places"].items) places.push_back({q["name"].Str(), q["kind"].Str(), q["x"].Num(), q["z"].Num()});
	channels.clear();
	for (const Json& d : world["dredged"].items)
	{
		Channel c;
		c.half = d["half"].Num();
		c.depth = d["depth"].Num();
		c.slope = d["slope"].Num(5);
		c.minX = c.minZ = 1e30;
		c.maxX = c.maxZ = -1e30;
		for (const Json& q : d["pts"].items)
		{
			c.pts.push_back(q.At(0).Num());
			c.pts.push_back(q.At(1).Num());
			c.minX = std::min(c.minX, q.At(0).Num());
			c.maxX = std::max(c.maxX, q.At(0).Num());
			c.minZ = std::min(c.minZ, q.At(1).Num());
			c.maxZ = std::max(c.maxZ, q.At(1).Num());
		}
		const double pad = c.half + c.depth * c.slope;
		c.minX -= pad;
		c.maxX += pad;
		c.minZ -= pad;
		c.maxZ += pad;
		channels.push_back(std::move(c));
	}

	gridW = static_cast<int>(bathy["w"].Num());
	gridH = static_cast<int>(bathy["h"].Num());
	gridMinX = bathy["minX"].Num();
	gridMinZ = bathy["minZ"].Num();
	gridSizeX = bathy["sizeX"].Num(1);
	gridSizeZ = bathy["sizeZ"].Num(1);
	const size_t n = static_cast<size_t>(gridW) * gridH;
	if (binSize == n * 2 * sizeof(float))
	{
		depths.resize(n);
		murk.resize(n);
		std::memcpy(depths.data(), bin, n * sizeof(float));
		std::memcpy(murk.data(), bin + n * sizeof(float), n * sizeof(float));
	}
}

static bool Inside(const std::vector<double>& pts, double x, double z)
{
	bool c = false;
	const size_t n = pts.size() / 2;
	for (size_t i = 0, j = n - 1; i < n; j = i++)
	{
		const double xi = pts[2 * i], zi = pts[2 * i + 1], xj = pts[2 * j], zj = pts[2 * j + 1];
		if ((zi > z) != (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) c = !c;
	}
	return c;
}

bool World::IsLand(double x, double z) const
{
	const auto it = polyGrid.find(CellKey(static_cast<long long>(std::floor(x / kPolyCell)), static_cast<long long>(std::floor(z / kPolyCell))));
	if (it == polyGrid.end()) return false;
	for (int id : it->second)
	{
		const CoastPoly& p = coast[id];
		if (x < p.minX || x > p.maxX || z < p.minZ || z > p.maxZ) continue;
		if (Inside(p.pts, x, z)) return true;
	}
	return false;
}

void World::ShoreNear(double x, double z, double r, std::vector<const Segment*>& out) const
{
	out.clear();
	const unsigned mark = ++stamp;
	ForCells(x - r, z - r, x + r, z + r, kSegCell, [&](long long k) {
		const auto it = segGrid.find(k);
		if (it == segGrid.end()) return;
		for (int id : it->second)
		{
			if (stamps[id] == mark) continue;
			stamps[id] = mark;
			out.push_back(&shore[id]);
		}
	});
}

double World::DistanceToCoast(double x, double z, double maxR) const
{
	double best = maxR;
	ForCells(x - maxR, z - maxR, x + maxR, z + maxR, kSegCell, [&](long long k) {
		const auto it = segGrid.find(k);
		if (it == segGrid.end()) return;
		for (int id : it->second)
		{
			const Segment& s = shore[id];
			const double dx = s.bx - s.ax, dz = s.bz - s.az;
			const double l2 = dx * dx + dz * dz;
			const double t = l2 > 0 ? Clamp(((x - s.ax) * dx + (z - s.az) * dz) / l2, 0, 1) : 0;
			best = std::min(best, std::hypot(x - s.ax - dx * t, z - s.az - dz * t));
		}
	});
	return best;
}

// Sandy beaches: every shore that faces the open sea (the Florida and Bahamas
// sides of the Straits and the ocean sides of the islands), not the bays,
// sounds and harbours behind them, nor made land or Cuba. A stretch of coast
// counts if four of five lines out to sea from its middle, fanned over 90
// degrees, run 12 km without meeting land (Biscayne Bay is not the open sea).
void World::ClassifyBeaches()
{
	constexpr double kOpen = 12000, kStep = 500;
	for (CoastPoly& p : coast)
	{
		const size_t n = p.pts.size() / 2;
		double area2 = 0;
		for (size_t i = 0; i < n; i++)
		{
			const size_t j = (i + 1) % n;
			area2 += p.pts[2 * i] * p.pts[2 * j + 1] - p.pts[2 * j] * p.pts[2 * i + 1];
		}
		p.outward = area2 > 0 ? -1 : 1;
		std::vector<float> seg(n, 0);
		const bool sandy = p.region != "cuba" && p.name != "PortMiami" && p.name.find("jetty") == std::string::npos;
		for (size_t i = 0; sandy && i < n; i++)
		{
			if (i < p.cut.size() && p.cut[i]) continue;
			const size_t j = (i + 1) % n;
			const double ax = p.pts[2 * i], az = p.pts[2 * i + 1];
			const double dx = p.pts[2 * j] - ax, dz = p.pts[2 * j + 1] - az;
			const double len = std::hypot(dx, dz);
			if (len < 1) continue;
			const double nx = -dz / len * p.outward, nz = dx / len * p.outward;
			const double mx = ax + dx / 2, mz = az + dz / 2;
			// Government Cut's jetties are rock.
			if (mx > -1700 && mx < 100 && mz > -600 && mz < 0) continue;
			int open = 0;
			for (double a : {-0.8, -0.4, 0.0, 0.4, 0.8})
			{
				const double rx = nx * std::cos(a) - nz * std::sin(a), rz = nx * std::sin(a) + nz * std::cos(a);
				bool clear = true;
				for (double t = 60; t <= kOpen && clear; t += kStep) clear = !IsLand(mx + rx * t, mz + rz * t);
				open += clear ? 1 : 0;
			}
			seg[i] = open >= 4 ? 1.f : (open == 3 ? 0.5f : 0.f);
		}
		p.beach.assign(n, 0);
		for (size_t i = 0; i < n; i++) p.beach[i] = 0.5f * (seg[(i + n - 1) % n] + seg[i]);
	}
	for (Segment& s : shore)
	{
		const CoastPoly& p = coast[s.poly];
		const size_t n = p.beach.size();
		s.wa = p.beach[s.vertex];
		s.wb = p.beach[(s.vertex + 1) % n];
	}
}

bool World::CoastInfo(double x, double z, double maxR, double& d, double& w) const
{
	double best = maxR * maxR;
	bool found = false;
	w = 0;
	ForCells(x - maxR, z - maxR, x + maxR, z + maxR, kSegCell, [&](long long k) {
		const auto it = segGrid.find(k);
		if (it == segGrid.end()) return;
		for (int id : it->second)
		{
			const Segment& s = shore[id];
			const double dx = s.bx - s.ax, dz = s.bz - s.az;
			const double l2 = dx * dx + dz * dz;
			const double t = l2 > 0 ? Clamp(((x - s.ax) * dx + (z - s.az) * dz) / l2, 0, 1) : 0;
			const double ex = x - s.ax - dx * t, ez = z - s.az - dz * t;
			const double dd = ex * ex + ez * ez;
			if (dd < best)
			{
				best = dd;
				w = s.wa + (s.wb - s.wa) * t;
				found = true;
			}
		}
	});
	d = found ? std::sqrt(best) : maxR;
	return found;
}

double World::SeabedDepth(double x, double z) const
{
	if (depths.empty()) return 200;
	const double fx = Clamp(((x - gridMinX) / gridSizeX) * gridW - 0.5, 0, gridW - 1.001);
	const double fz = Clamp(((z - gridMinZ) / gridSizeZ) * gridH - 0.5, 0, gridH - 1.001);
	const int i = static_cast<int>(std::floor(fx)), j = static_cast<int>(std::floor(fz));
	const double tx = fx - i, tz = fz - j;
	const size_t k = static_cast<size_t>(j) * gridW + i;
	const std::vector<float>& d = depths;
	return (d[k] + (d[k + 1] - d[k]) * tx) * (1 - tz) + (d[k + gridW] + (d[k + gridW + 1] - d[k + gridW]) * tx) * tz;
}

double World::ChartedDepth(double x, double z, const std::vector<Basin>* basins) const
{
	double natural = SeabedDepth(x, z);
	// The depth grid runs a little way inland: the coastline decides.
	if (natural < 12 && IsLand(x, z)) return 0;
	// Off a sandy beach the sea bed shelves up to the sand (Surf.h): the
	// survey's grid is far too coarse to show it.
	if (beachBeds && natural < 25)
	{
		double d = 0, w = 0;
		if (CoastInfo(x, z, surf::kFarBlend1 + surf::kBeachWaterline, d, w) && w > 0) natural = surf::BedDepth(d, w, natural);
	}
	double best = 0;
	for (const Channel& c : channels)
	{
		if (x < c.minX || x > c.maxX || z < c.minZ || z > c.maxZ) continue;
		double off = 1e30;
		for (size_t i = 0; i + 3 < c.pts.size(); i += 2)
		{
			const double ax = c.pts[i], az = c.pts[i + 1], bx = c.pts[i + 2], bz = c.pts[i + 3];
			const double len = std::hypot(bx - ax, bz - az);
			const double ux = (bx - ax) / len, uz = (bz - az) / len;
			const double t = Clamp((x - ax) * ux + (z - az) * uz, 0, len);
			off = std::min(off, std::hypot(ax + ux * t - x, az + uz * t - z));
		}
		best = std::max(best, c.depth - std::max(0.0, off - c.half) / c.slope);
	}
	if (basins)
		for (const Basin& b : *basins)
		{
			const double r = std::hypot(x - b.x, z - b.z);
			if (r < b.r + b.depth * b.slope) best = std::max(best, b.depth - std::max(0.0, r - b.r) / b.slope);
		}
	return std::max(best, natural);
}

// --- Projection (world/geo.js): transverse Mercator ----------------------
static constexpr double kD2R = kPi / 180;
static constexpr double kLat0 = 25.5, kLon0 = -78.2;
static constexpr double kOriginLat = 25.763, kOriginLon = -80.117;

static double EarthRadius()
{
	const double A = 6378137, E2 = 0.00669437999014;
	const double s0 = std::sin(kLat0 * kD2R);
	const double W = 1 - E2 * s0 * s0;
	return std::sqrt(((A * (1 - E2)) / std::pow(W, 1.5)) * (A / std::sqrt(W)));
}

void Project(double lat, double lon, double& x, double& z)
{
	static const double R = EarthRadius();
	const auto grid = [](double atLat, double atLon, double& e, double& n) {
		const double phi = atLat * kD2R, lam = (atLon - kLon0) * kD2R;
		e = R * std::atanh(std::cos(phi) * std::sin(lam));
		n = R * (std::atan2(std::tan(phi), std::cos(lam)) - kLat0 * kD2R);
	};
	double oe = 0, on = 0, e = 0, n = 0;
	grid(kOriginLat, kOriginLon, oe, on);
	grid(lat, lon, e, n);
	x = e - oe;
	z = -(n - on);
}

void Unproject(double x, double z, double& lat, double& lon)
{
	static const double R = EarthRadius();
	const double phi = kOriginLat * kD2R, lam = (kOriginLon - kLon0) * kD2R;
	const double oe = R * std::atanh(std::cos(phi) * std::sin(lam));
	const double on = R * (std::atan2(std::tan(phi), std::cos(lam)) - kLat0 * kD2R);
	const double e = (x + oe) / R;
	const double d = (-z + on) / R + kLat0 * kD2R;
	lat = std::asin(std::sin(d) / std::cosh(e)) / kD2R;
	lon = kLon0 + std::atan2(std::sinh(e), std::cos(d)) / kD2R;
}

static double Smooth(double a, double b, double x)
{
	const double t = Clamp((x - a) / (b - a), 0, 1);
	return t * t * (3 - 2 * t);
}

void World::CurrentAt(double x, double z, double& ox, double& oz) const
{
	ox = oz = 0;
	double lat = 0, lon = 0;
	Unproject(x, z, lat, lon);
	if (lat < 24.2 || lat > 27.6) return;
	const double core = lat < 25.2 ? -80.0 + (25.2 - lat) * 0.35 : -79.85 - (lat - 25.2) * 0.04;
	const double d = (lon - core) / 0.2;
	double speed = 3.4 * kKnot * std::exp(-d * d);
	if (speed < 0.01) return;
	speed *= Smooth(20, 120, SeabedDepth(x, z));
	const double set = lat < 25.2 ? 45 - (lat - 24.2) * 30 : 15 - std::min(lat - 25.2, 1.3) * 4;
	const double a = (set * kPi) / 180;
	ox = std::sin(a) * speed;
	oz = -std::cos(a) * speed;
}

std::string World::ZoneAt(double x, double z) const
{
	const Zone* best = nullptr;
	for (const Zone& zn : zones)
		if ((!best || zn.r < best->r) && std::hypot(x - zn.x, z - zn.z) < zn.r) best = &zn;
	if (best) return best->name;
	return x < 60000 ? "Straits of Florida" : "Atlantic Ocean";
}

void World::ClearWater(double& x, double& z, double L) const
{
	const auto ok = [&](double px, double pz) { return !IsLand(px, pz) && DistanceToCoast(px, pz, L) >= L * 0.6; };
	if (ok(x, z)) return;
	for (double r = 25; r < 4000; r += 25)
		for (int a = 0; a < 16; a++)
		{
			const double px = x + std::cos((a / 16.0) * kPi * 2) * r;
			const double pz = z + std::sin((a / 16.0) * kPi * 2) * r;
			if (ok(px, pz))
			{
				x = px;
				z = pz;
				return;
			}
		}
}
} // namespace ss
