#include "Roads.h"

#include "World.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <unordered_map>

namespace ss
{
bool RoadSet::Load(const unsigned char* data, size_t size)
{
	roads.clear();
	x.clear();
	z.clear();
	junction.clear();
	sides.clear();
	if (size < 12 || std::memcmp(data, "RDS2", 4) != 0) return false;
	int32_t numRoads = 0, numPoints = 0;
	std::memcpy(&numRoads, data + 4, 4);
	std::memcpy(&numPoints, data + 8, 4);
	if (numRoads < 0 || numPoints < 0 || size != 12 + static_cast<size_t>(numRoads) * 22 + static_cast<size_t>(numPoints) * 10) return false;
	const unsigned char* at = data + 12;
	roads.resize(numRoads);
	for (Road& r : roads)
	{
		uint16_t half = 0;
		int32_t first = 0, count = 0;
		r.kind = at[0];
		r.lanes = at[1];
		r.flags = at[2];
		r.layer = static_cast<int8_t>(at[3]);
		std::memcpy(&half, at + 4, 2);
		std::memcpy(&r.style, at + 6, 2);
		r.verge[0] = at[8] / 10.f;
		r.walk[0] = at[9] / 10.f;
		r.verge[1] = at[10] / 10.f;
		r.walk[1] = at[11] / 10.f;
		r.look = at[12];
		std::memcpy(&first, at + 14, 4);
		std::memcpy(&count, at + 18, 4);
		r.half = half / 100.f;
		r.first = first;
		r.count = count;
		at += 22;
		if (first < 0 || count < 0 || first + count > numPoints) return false;
	}
	x.resize(numPoints);
	z.resize(numPoints);
	junction.resize(numPoints);
	std::memcpy(x.data(), at, numPoints * 4);
	std::memcpy(z.data(), at + numPoints * 4, numPoints * 4);
	at += numPoints * 8;
	for (int i = 0; i < numPoints; i++) junction[i] = at[i] / 10.f;
	sides.assign(at + numPoints, at + 2 * numPoints);
	return true;
}

bool PavedSet::Load(const unsigned char* data, size_t size)
{
	areas.clear();
	x.clear();
	z.clear();
	index.clear();
	if (size < 16 || std::memcmp(data, "PAV1", 4) != 0) return false;
	int32_t numAreas = 0, numPoints = 0, numIndex = 0;
	std::memcpy(&numAreas, data + 4, 4);
	std::memcpy(&numPoints, data + 8, 4);
	std::memcpy(&numIndex, data + 12, 4);
	if (numAreas < 0 || numPoints < 0 || numIndex < 0 || numIndex % 3 != 0
		|| size != 16 + static_cast<size_t>(numAreas) * 24 + static_cast<size_t>(numPoints) * 8 + static_cast<size_t>(numIndex) * 4) return false;
	const unsigned char* at = data + 16;
	areas.resize(numAreas);
	for (Area& a : areas)
	{
		a.kind = at[0];
		std::memcpy(&a.axis, at + 4, 4);
		std::memcpy(&a.first, at + 8, 4);
		std::memcpy(&a.count, at + 12, 4);
		std::memcpy(&a.ringFirst, at + 16, 4);
		std::memcpy(&a.ringCount, at + 20, 4);
		at += 24;
		if (a.kind > Pier || a.first < 0 || a.count < 0 || a.first + a.count > numIndex || a.ringFirst < 0 || a.ringCount < 0
			|| a.ringFirst + a.ringCount > numPoints) return false;
	}
	x.resize(numPoints);
	z.resize(numPoints);
	index.resize(numIndex);
	std::memcpy(x.data(), at, numPoints * 4);
	std::memcpy(z.data(), at + numPoints * 4, numPoints * 4);
	std::memcpy(index.data(), at + numPoints * 8, numIndex * 4);
	for (int i : index)
		if (i < 0 || i >= numPoints) return false;
	return true;
}

namespace roads
{
namespace
{
constexpr double kLook = 400;      // m: how far to look for the coast
constexpr double kOutBeach = 250;  // m: a road this far out over a beach's sea is left out
constexpr double kOutShore = 150;  // m: ... over other water, unless a bridge or causeway
constexpr double kWrap = 48;       // m: the markings repeat every 12 m, so UV along wraps at 48
constexpr double kWrapAfter = 480; // m: half-float UVs stay within a quarter metre below 512
constexpr double kFill = 60;       // m: the longest a stretch of road gets between points
constexpr double kFillBridge = 12; // m: ... on a bridge, for the shape of its rise
constexpr double kDeck = 1.2, kParapet = 0.9;
constexpr double kPierEvery = 32;

double Smooth(double t)
{
	t = Clamp(t, 0, 1);
	return t * t * (3 - 2 * t);
}


/** Triangles being gathered into one map square's mesh. */
struct Sink
{
	RoadMesh* mesh;
	/** One vertex: position, normal, UV0 to UV2, and the way UV0.x grows (tx, tz). */
	int Vertex(double x, double y, double z, double nx, double ny, double nz, double u, double v, double a1, double b1, double a2, double b2, double tx, double tz)
	{
		RoadMesh& m = *mesh;
		m.pos.insert(m.pos.end(), {static_cast<float>(x - m.ox), static_cast<float>(y), static_cast<float>(z - m.oz)});
		const double l = std::max(std::sqrt(nx * nx + ny * ny + nz * nz), 1e-9);
		m.normal.insert(m.normal.end(), {static_cast<float>(nx / l), static_cast<float>(ny / l), static_cast<float>(nz / l)});
		m.uv0.insert(m.uv0.end(), {static_cast<float>(u), static_cast<float>(v)});
		m.uv1.insert(m.uv1.end(), {static_cast<float>(a1), static_cast<float>(b1)});
		m.uv2.insert(m.uv2.end(), {static_cast<float>(a2), static_cast<float>(b2)});
		m.uv3.insert(m.uv3.end(), {static_cast<float>(tx), static_cast<float>(tz)});
		return m.Vertices() - 1;
	}
	void Quad(int a, int b, int c, int d) { mesh->index.insert(mesh->index.end(), {a, b, c, a, c, d}); }
	/** A flat quad of four corners (x, y, z) facing (nx, ny, nz), its UVs in metres
	 *  (across from the first corner to the second, down to the fourth). */
	void Face(const double (&p)[4][3], double nx, double ny, double nz, double surface)
	{
		const double across = std::hypot(p[1][0] - p[0][0], p[1][1] - p[0][1], p[1][2] - p[0][2]);
		const double down = std::hypot(p[3][0] - p[0][0], p[3][1] - p[0][1], p[3][2] - p[0][2]);
		const double hl = std::max(std::hypot(p[1][0] - p[0][0], p[1][2] - p[0][2]), 1e-9);
		const double tx = (p[1][0] - p[0][0]) / hl, tz = (p[1][2] - p[0][2]) / hl;
		int v[4];
		for (int i = 0; i < 4; i++)
			v[i] = Vertex(p[i][0], p[i][1], p[i][2], nx, ny, nz, i == 1 || i == 2 ? across : 0, i >= 2 ? down : 0, 0, 0, 0, surface, tx, tz);
		Quad(v[0], v[1], v[2], v[3]);
	}
};

struct Sample
{
	double s, x, z, y, marks;
	double side[2];  // the verge and sidewalk's width here, left and right (less at a junction)
	bool water;      // over water (the stretch from here to the next sample)
};
} // namespace

Fit FitPoint(const World& world, bool bridge, bool causeway, double& x, double& z)
{
	static thread_local std::vector<const Segment*> nearby;
	world.ShoreNear(x, z, kLook, nearby);
	const bool land = world.IsLand(x, z);
	double best = kLook * kLook, t = 0;
	const Segment* seg = nullptr;
	for (const Segment* s : nearby)
	{
		const double dx = s->bx - s->ax, dz = s->bz - s->az;
		const double l2 = dx * dx + dz * dz;
		const double u = l2 > 0 ? Clamp(((x - s->ax) * dx + (z - s->az) * dz) / l2, 0, 1) : 0;
		const double ex = x - s->ax - dx * u, ez = z - s->az - dz * u;
		if (ex * ex + ez * ez < best)
		{
			best = ex * ex + ez * ez;
			seg = s;
			t = u;
		}
	}
	if (!seg) return land ? Fit::Land : bridge || causeway ? Fit::Water : Fit::Far;
	const double d = land ? std::sqrt(best) : -std::sqrt(best);  // metres inland of the coastline
	if (bridge) return d >= 0 ? Fit::Land : Fit::Water;
	const double beach = seg->wa + (seg->wb - seg->wa) * t;
	// Behind the dune on a beach (it is 50 m inland: Surf::ShoreRows), else just off the edge.
	const double margin = 3 + 53 * beach;
	if (d >= margin) return Fit::Land;
	if (beach > 0.2 || d >= 0)
	{
		if (d < -kOutBeach) return Fit::Dropped;
		// Inland, square to that stretch of coastline.
		const double dx = seg->bx - seg->ax, dz = seg->bz - seg->az;
		const double l = std::max(std::sqrt(dx * dx + dz * dz), 1e-9);
		const double out = world.coast[seg->poly].outward;
		x -= -dz / l * out * (margin - d);
		z -= dx / l * out * (margin - d);
		return Fit::Shifted;
	}
	return causeway || -d < kOutShore ? Fit::Water : Fit::Far;
}

Fitted FitPaved(const PavedSet& paved, const World& world)
{
	Fitted f;
	const size_t n = paved.x.size();
	f.x.assign(paved.x.begin(), paved.x.end());
	f.z.assign(paved.z.begin(), paved.z.end());
	f.fit.assign(n, Fit::Far);
	std::vector<uint8_t> pier(n, 0);
	for (const PavedSet::Area& a : paved.areas)
		if (a.kind == PavedSet::Pier)
		{
			for (int k = a.first; k < a.first + a.count; k++) pier[paved.index[k]] = 1;
			for (int k = a.ringFirst; k < a.ringFirst + a.ringCount; k++) pier[k] = 1;
		}
	for (size_t i = 0; i < n; i++)
	{
		if (pier[i]) f.fit[i] = world.IsLand(f.x[i], f.z[i]) ? Fit::Land : Fit::Water;
		else f.fit[i] = FitPoint(world, false, false, f.x[i], f.z[i]);
	}
	return f;
}

int Tier(const RoadSet::Road& road)
{
	return road.kind <= RoadSet::Link || (road.flags & (RoadSet::Bridge | RoadSet::Causeway)) ? 0 : 1;
}

Fitted FitAll(const RoadSet& set, const World& world)
{
	const size_t numPoints = set.x.size();
	Fitted out;
	std::vector<Fit>& fit = out.fit;
	std::vector<double>& x = out.x;
	std::vector<double>& z = out.z;
	fit.resize(numPoints);
	x.resize(numPoints);
	z.resize(numPoints);
	for (const RoadSet::Road& r : set.roads)
		for (int i = r.first; i < r.first + r.count; i++)
		{
			x[i] = set.x[i];
			z[i] = set.z[i];
			fit[i] = FitPoint(world, r.flags & RoadSet::Bridge, r.flags & RoadSet::Causeway, x[i], z[i]);
		}

	// Main roads mostly off the land, and where every road's points are (to half a metre).
	const auto main = [&](const RoadSet::Road& r) { return r.kind <= RoadSet::Link || (r.flags & RoadSet::Bridge); };
	const auto onLand = [&](int i) { return fit[i] == Fit::Land || fit[i] == Fit::Shifted; };
	const int numRoads = static_cast<int>(set.roads.size());
	std::vector<char> wet(numRoads, 0);
	std::unordered_map<long long, std::vector<int>> at;
	const auto key = [&](int i) { return (std::llround(set.x[i] * 2.0) << 32) ^ (std::llround(set.z[i] * 2.0) & 0xffffffffLL); };
	for (int r = 0; r < numRoads; r++)
	{
		const RoadSet::Road& road = set.roads[r];
		int off = 0;
		for (int i = road.first; i < road.first + road.count; i++) off += !onLand(i);
		wet[r] = main(road) && off * 2 >= road.count;
		for (int i = road.first; i < road.first + road.count; i++) at[key(i)].push_back(r);
	}
	// Each run of wet main roads joined end to end; where it touches the land.
	std::vector<char> seen(numRoads, 0);
	std::vector<int> group, queue;
	std::vector<std::pair<double, double>> contacts;
	for (int start = 0; start < numRoads; start++)
	{
		if (!wet[start] || seen[start]) continue;
		group.clear();
		contacts.clear();
		queue.assign(1, start);
		seen[start] = 1;
		bool far = false;
		double length = 0;
		while (!queue.empty())
		{
			const int r = queue.back();
			queue.pop_back();
			group.push_back(r);
			const RoadSet::Road& road = set.roads[r];
			for (int i = road.first; i < road.first + road.count; i++)
			{
				far = far || fit[i] == Fit::Far;
				if (i > road.first) length += std::hypot(set.x[i] - set.x[i - 1], set.z[i] - set.z[i - 1]);
				if (onLand(i) && (i == road.first || i == road.first + road.count - 1)) contacts.emplace_back(x[i], z[i]);
				for (int other : at[key(i)])
				{
					if (other == r) continue;
					if (wet[other] && !seen[other])
					{
						seen[other] = 1;
						queue.push_back(other);
					}
					else if (!wet[other])
					{
						// Where it meets a road on land.
						const RoadSet::Road& o = set.roads[other];
						for (int j = o.first; j < o.first + o.count; j++)
							if (key(j) == key(i) && onLand(j)) contacts.emplace_back(x[j], z[j]);
					}
				}
			}
		}
		if (!far || length > 8000 || contacts.size() < 2) continue;
		// Land at both ends: two places it reaches land with water between them.
		bool links = false;
		for (size_t a = 0; a < contacts.size() && !links; a++)
			for (size_t b = a + 1; b < contacts.size() && !links; b++)
			{
				const double ax = contacts[a].first, az = contacts[a].second, bx = contacts[b].first, bz = contacts[b].second;
				if (std::hypot(bx - ax, bz - az) < 400) continue;
				int water = 0;
				for (double t : {0.25, 0.5, 0.75}) water += !world.IsLand(ax + (bx - ax) * t, az + (bz - az) * t);
				links = water >= 2;
			}
		if (!links) continue;
		for (int r : group)
			for (int i = set.roads[r].first; i < set.roads[r].first + set.roads[r].count; i++)
				if (fit[i] == Fit::Far) fit[i] = Fit::Water;
	}
	// Bridges: the pieces joined end to end are one bridge, as high as its whole
	// length over water calls for, ramping down only at its free ends.
	out.rise.assign(numRoads, 0.f);
	out.ramp.assign(numRoads, 1.f);
	out.fromEnd.assign(numPoints, 0.f);
	{
		const auto isBridge = [&](int r) { return (set.roads[r].flags & RoadSet::Bridge) && set.roads[r].count >= 2; };
		const auto endKey = [&](int i) { return (std::llround(set.x[i] * 2.0) << 32) ^ (std::llround(set.z[i] * 2.0) & 0xffffffffLL); };
		std::unordered_map<long long, std::vector<int>> ends;
		for (int r = 0; r < numRoads; r++)
			if (isBridge(r))
			{
				ends[endKey(set.roads[r].first)].push_back(r);
				ends[endKey(set.roads[r].first + set.roads[r].count - 1)].push_back(r);
			}
		std::vector<char> done(numRoads, 0);
		std::vector<int> pieces, stack;
		std::unordered_map<long long, double> dist;
		for (int start = 0; start < numRoads; start++)
		{
			if (!isBridge(start) || done[start]) continue;
			pieces.clear();
			stack.assign(1, start);
			done[start] = 1;
			double length = 0;
			int water = 0, points = 0, layer = 1;
			while (!stack.empty())
			{
				const int r = stack.back();
				stack.pop_back();
				pieces.push_back(r);
				const RoadSet::Road& road = set.roads[r];
				layer = std::max<int>(layer, road.layer);
				for (int i = road.first; i < road.first + road.count; i++)
				{
					points++;
					water += !onLand(i);
					if (i > road.first) length += std::hypot(set.x[i] - set.x[i - 1], set.z[i] - set.z[i - 1]);
				}
				for (int e : {road.first, road.first + road.count - 1})
					for (int other : ends[endKey(e)])
						if (!done[other])
						{
							done[other] = 1;
							stack.push_back(other);
						}
			}
			double rise = water * 3 >= points ? Clamp(0.045 * length, 3, 21) : 5.5 * layer;
			rise = std::min(rise, length / 3);
			const double ramp = Clamp(rise * 15, 8, length / 2);
			// Distances from the free ends (those no other piece meets), along the pieces.
			dist.clear();
			for (int r : pieces)
				for (int e : {set.roads[r].first, set.roads[r].first + set.roads[r].count - 1})
					dist[endKey(e)] = ends[endKey(e)].size() == 1 ? 0.0 : 1e9;
			for (size_t pass = 0; pass <= pieces.size(); pass++)
			{
				bool changed = false;
				for (int r : pieces)
				{
					const RoadSet::Road& road = set.roads[r];
					double l = 0;
					for (int i = road.first + 1; i < road.first + road.count; i++) l += std::hypot(set.x[i] - set.x[i - 1], set.z[i] - set.z[i - 1]);
					double& a = dist[endKey(road.first)];
					double& b = dist[endKey(road.first + road.count - 1)];
					if (a + l < b - 1e-6) { b = a + l; changed = true; }
					if (b + l < a - 1e-6) { a = b + l; changed = true; }
				}
				if (!changed) break;
			}
			for (int r : pieces)
			{
				const RoadSet::Road& road = set.roads[r];
				out.rise[r] = static_cast<float>(rise);
				out.ramp[r] = static_cast<float>(ramp);
				double l = 0;
				for (int i = road.first + 1; i < road.first + road.count; i++) l += std::hypot(set.x[i] - set.x[i - 1], set.z[i] - set.z[i - 1]);
				const double a = dist[endKey(road.first)], b = dist[endKey(road.first + road.count - 1)];
				double s = 0;
				for (int i = road.first; i < road.first + road.count; i++)
				{
					if (i > road.first) s += std::hypot(set.x[i] - set.x[i - 1], set.z[i] - set.z[i - 1]);
					out.fromEnd[i] = static_cast<float>(std::min({a + s, b + (l - s), 1e6}));
				}
			}
		}
	}

	// The rest of the far ones are left out.
	for (Fit& f : fit)
		if (f == Fit::Far) f = Fit::Dropped;
	// The squares each road spans (with room for its width and embankments).
	out.span.resize(4 * set.roads.size());
	for (size_t r = 0; r < set.roads.size(); r++)
	{
		const RoadSet::Road& road = set.roads[r];
		double x0 = 1e30, z0 = 1e30, x1 = -1e30, z1 = -1e30;
		for (int i = road.first; i < road.first + road.count; i++)
		{
			x0 = std::min(x0, x[i]);
			x1 = std::max(x1, x[i]);
			z0 = std::min(z0, z[i]);
			z1 = std::max(z1, z[i]);
		}
		const double pad = road.Outer() + 8;
		int* sp = &out.span[4 * r];
		sp[0] = static_cast<int>(SquareOf(x0 - pad));
		sp[1] = static_cast<int>(SquareOf(z0 - pad));
		sp[2] = static_cast<int>(SquareOf(x1 + pad));
		sp[3] = static_cast<int>(SquareOf(z1 + pad));
	}
	return out;
}

std::unordered_set<long long> Around(double x, double z, const double radius[2])
{
	std::unordered_set<long long> keys;
	for (int tier = 0; tier < 2; tier++)
	{
		const double r = radius[tier];
		if (r <= 0) continue;
		for (long long a = SquareOf(x - r); a <= SquareOf(x + r); a++)
			for (long long b = SquareOf(z - r); b <= SquareOf(z + r); b++)
			{
				const double dx = std::max({a * kSquare - x, 0.0, x - (a + 1) * kSquare});
				const double dz = std::max({b * kSquare - z, 0.0, z - (b + 1) * kSquare});
				if (dx * dx + dz * dz < r * r) keys.insert(SquareKey(a, b, tier));
			}
	}
	return keys;
}

std::vector<RoadStrip> Strips(const RoadSet& set, const Fitted& fitted)
{
	std::vector<RoadStrip> strips;
	const auto onLand = [&](int i) { return fitted.fit[i] == Fit::Land || fitted.fit[i] == Fit::Shifted; };
	for (const RoadSet::Road& road : set.roads)
	{
		if (road.flags & RoadSet::Bridge) continue;
		for (int i = road.first; i + 1 < road.first + road.count; i++)
			if (onLand(i) && onLand(i + 1))
				strips.push_back({static_cast<float>(fitted.x[i]), static_cast<float>(fitted.z[i]), static_cast<float>(fitted.x[i + 1]), static_cast<float>(fitted.z[i + 1]), road.Outer()});
	}
	return strips;
}

std::vector<RoadMesh> Build(const RoadSet& set, const Fitted& fitted, const std::unordered_set<long long>* only, RoadStats* stats,
	const PavedSet* paved, const Fitted* pavedFit)
{
	std::vector<RoadMesh> meshes;
	std::unordered_map<long long, int> meshOf;
	RoadStats st;
	const auto meshAt = [&](double x, double z, int tier) -> RoadMesh& {
		const long long a = SquareOf(x), b = SquareOf(z);
		const long long key = SquareKey(a, b, tier);
		auto it = meshOf.find(key);
		if (it == meshOf.end())
		{
			it = meshOf.emplace(key, static_cast<int>(meshes.size())).first;
			RoadMesh& m = meshes.emplace_back();
			m.ox = (a + 0.5) * kSquare;
			m.oz = (b + 0.5) * kSquare;
			m.tier = tier;
			m.key = key;
		}
		return meshes[it->second];
	};

	const std::vector<double>& allX = fitted.x;
	const std::vector<double>& allZ = fitted.z;
	const std::vector<Fit>& allFit = fitted.fit;
	std::vector<double> px, pz, ps;
	std::vector<Fit> fit;
	std::vector<Sample> samples;
	std::vector<double> cuts;
	for (size_t ri = 0; ri < set.roads.size(); ri++)
	{
		const RoadSet::Road& road = set.roads[ri];
		const int n = road.count;
		if (n < 2) continue;
		const bool bridge = road.flags & RoadSet::Bridge;
		const int tier = Tier(road);
		if (only)
		{
			// Only roads reaching one of the squares wanted.
			const int* sp = &fitted.span[4 * ri];
			bool wanted = false;
			for (int a = sp[0]; a <= sp[2] && !wanted; a++)
				for (int b = sp[1]; b <= sp[3] && !wanted; b++) wanted = only->count(SquareKey(a, b, tier)) > 0;
			if (!wanted) continue;
		}
		px.resize(n);
		pz.resize(n);
		fit.resize(n);
		for (int i = 0; i < n; i++)
		{
			px[i] = allX[road.first + i];
			pz[i] = allZ[road.first + i];
			fit[i] = allFit[road.first + i];
		}
		for (int i = 0; i + 1 < n; i++)
		{
			const double l = std::hypot(set.x[road.first + i + 1] - set.x[road.first + i], set.z[road.first + i + 1] - set.z[road.first + i]);
			st.km += l / 1000;
			if (fit[i] == Fit::Dropped || fit[i + 1] == Fit::Dropped) st.kmDropped += l / 1000;
			else if (bridge) st.kmBridge += l / 1000;
			else if (fit[i] == Fit::Water && fit[i + 1] == Fit::Water) st.kmEmbankment += l / 1000;
			else if (fit[i] == Fit::Shifted || fit[i + 1] == Fit::Shifted) st.kmShifted += l / 1000;
			else st.kmLand += l / 1000;
		}

		// Each run of points that are kept.
		for (int a = 0; a < n;)
		{
			if (fit[a] == Fit::Dropped)
			{
				a++;
				continue;
			}
			int b = a;
			while (b + 1 < n && fit[b + 1] != Fit::Dropped) b++;
			const int first = a, last = b;
			a = b + 1;
			if (last == first) continue;
			// Distances along it.
			ps.assign(1, 0.0);
			for (int i = first; i < last; i++) ps.push_back(ps.back() + std::hypot(px[i + 1] - px[i], pz[i + 1] - pz[i]));
			const double length = ps.back();
			if (length < 8) continue;
			int waterPoints = 0;
			for (int i = first; i <= last; i++) waterPoints += fit[i] == Fit::Water;
			const bool overWater = waterPoints * 2 >= last - first + 1;

			// Where the samples go: every point, either side of each junction (where
			// the markings stop and start), and at least every kFill metres.
			cuts.clear();
			for (int i = first; i <= last; i++)
			{
				const double s = ps[i - first];
				cuts.push_back(s);
				const double r = set.junction[road.first + i];
				if (r > 0)
					for (double e : {r, r + std::max({road.Side(0), road.Side(1), 3.0f})})
					{
						if (s - e > 0) cuts.push_back(s - e);
						if (s + e < length) cuts.push_back(s + e);
					}
			}
			std::sort(cuts.begin(), cuts.end());
			const double fill = bridge ? kFillBridge : kFill;
			samples.clear();
			int seg = 0;
			double prev = -1;
			const auto add = [&](double s) {
				if (s - prev < 0.5 && !samples.empty()) return;
				prev = s;
				while (seg + 1 < last - first && ps[seg + 1] < s) seg++;
				const double l = ps[seg + 1] - ps[seg];
				const double t = l > 1e-9 ? Clamp((s - ps[seg]) / l, 0, 1) : 0;
				const int i = first + seg;
				Sample q;
				q.s = s;
				q.x = px[i] + (px[i + 1] - px[i]) * t;
				q.z = pz[i] + (pz[i + 1] - pz[i]) * t;
				q.water = fit[i] == Fit::Water && fit[i + 1] == Fit::Water;
				q.y = kLand + kLift;
				q.marks = 1;
				q.side[0] = road.Side(0);
				q.side[1] = road.Side(1);
				samples.push_back(q);
			};
			for (size_t k = 0; k < cuts.size(); k++)
			{
				add(cuts[k]);
				if (k + 1 < cuts.size())
				{
					const int steps = static_cast<int>(std::ceil((cuts[k + 1] - cuts[k]) / fill));
					for (int j = 1; j < steps; j++) add(cuts[k] + (cuts[k + 1] - cuts[k]) * j / steps);
				}
			}
			const int ns = static_cast<int>(samples.size());
			if (ns < 2) continue;

			// Heights: a bridge rises over its middle, higher and longer over water.
			// (The whole bridge's, FitAll: this piece may be one of several.)
			const double rise = bridge ? fitted.rise[ri] : 0, ramp = bridge ? fitted.ramp[ri] : 1;
			for (Sample& q : samples)
			{
				if (bridge)
				{
					double fromEnd = 1e9;
					for (int i = first; i <= last; i++) fromEnd = std::min(fromEnd, fitted.fromEnd[road.first + i] + std::abs(q.s - ps[i - first]));
					q.y += rise * Smooth(fromEnd / ramp);
				}
				for (int i = first; i <= last; i++)
				{
					const double r = set.junction[road.first + i];
					if (r <= 0) continue;
					const double off = std::abs(q.s - ps[i - first]) - r;
					q.marks = std::min(q.marks, Clamp(off / 3, 0, 1));
					// The verges and sidewalks stop at the other road's kerb, cut at 45
					// degrees so they meet its own at the corner.
					const int leaves = set.sides[road.first + i];
					for (int side = 0; side < 2; side++)
						if (leaves & (1 << side)) q.side[side] = std::min(q.side[side], std::max(off, 0.0));
				}
			}

			// The carriageway: two vertices a sample (again where the UV wraps), mitred
			// at the bends; then the verge and sidewalk either side, up a kerb (they stop
			// at the kerb of any road they meet). Main roads sit a few millimetres over
			// streets, so the through road wins at a junction.
			const double lift = 0.003 * (7 - road.kind);
			const double surface = road.kind == RoadSet::Street ? 1 : 0;
			const double half = road.half;
			Sink sink{nullptr};
			int carL = -1, carR = -1;
			int sideV[2][2] = {{-1, -1}, {-1, -1}};  // [side][kerb, outside]
			int kerbV[2][2] = {{-1, -1}, {-1, -1}};  // [side][top, foot] of the kerb at the last sample
			int bermV[2][2] = {{-1, -1}, {-1, -1}};  // [side][top, foot] of the lawn behind the sidewalk
			double v0 = 0;  // where UV along starts for this piece
			RoadMesh* current = nullptr;
			std::vector<double> sideX(ns), sideZ(ns);
			for (int i = 0; i < ns; i++)
			{
				const int i0 = std::max(i - 1, 0), i1 = std::min(i + 1, ns - 1);
				double tx = samples[i1].x - samples[i0].x, tz = samples[i1].z - samples[i0].z;
				double tl = std::max(std::hypot(tx, tz), 1e-9);
				tx /= tl;
				tz /= tl;
				// Scale for the mitre against the stretch ahead (or behind at the end).
				const int j0 = i < ns - 1 ? i : i - 1;
				double sx = samples[j0 + 1].x - samples[j0].x, sz = samples[j0 + 1].z - samples[j0].z;
				const double sl = std::max(std::hypot(sx, sz), 1e-9);
				const double miter = 1 / std::max(tx * sx / sl + tz * sz / sl, 0.5);
				// Right of the way of travel is (-tz, tx) with x east and z south.
				sideX[i] = -tz * miter;
				sideZ[i] = tx * miter;
			}
			// The verge and sidewalk's two vertices at sample i on one side (0 left, 1 right).
			const auto sidePair = [&](int i, int side, double nx, double nz, double rx, double rz, int (&out)[2]) {
				const Sample& q = samples[i];
				const double sign = side ? 1 : -1, full = road.Side(side), w = q.side[side];
				const double kx = q.x + sign * sideX[i] * half, kz = q.z + sign * sideZ[i] * half;
				const double ox = q.x + sign * sideX[i] * (half + w), oz = q.z + sign * sideZ[i] * (half + w);
				const double look = ((road.look & (side ? RoadSet::RoughRight : RoadSet::RoughLeft)) ? 1 : 0) + ((road.look & RoadSet::Pavers) ? 2 : 0) + (side ? 0 : 4);
				out[0] = sink.Vertex(kx, q.y + kKerb, kz, nx, 1, nz, full - w, q.s - v0, road.verge[side], road.walk[side], look, 4, sign * rx, sign * rz);
				out[1] = sink.Vertex(ox, q.y + kKerb - kKerbFall, oz, nx, 1, nz, full, q.s - v0, road.verge[side], road.walk[side], look, 4, sign * rx, sign * rz);
			};
			// A side's concrete faces from sample i to j: the kerb, down to just under the
			// asphalt; its outside edge, down to the land (on the ground only); and, at
			// a road's end, the end of it. The kerb and the lawn behind the sidewalk are
			// strips, two vertices a sample shared with the stretch before (kerbV, bermV;
			// -1 where the last stretch drew none, or in another mesh).
			const auto sideFaces = [&](int i, int j, int side, bool ground) {
				const double sign = side ? 1 : -1;
				// Out from the road's middle at sample k (mitred), and along the road there.
				const auto outAt = [&](int k, double& ux, double& uz) {
					const double l = std::max(std::hypot(sideX[k], sideZ[k]), 1e-9);
					ux = sign * sideX[k] / l;
					uz = sign * sideZ[k] / l;
				};
				const auto kerbPair = [&](int k, int (&out)[2]) {
					const Sample& q = samples[k];
					double ux, uz;
					outAt(k, ux, uz);
					const double tx = sign * uz, tz = -sign * ux;  // along the way of travel
					const double kx = q.x + sign * sideX[k] * half, kz = q.z + sign * sideZ[k] * half;
					out[0] = sink.Vertex(kx, q.y + kKerb, kz, -ux, 0, -uz, q.s - v0, 0, 0, 0, 0, 3, tx, tz);
					out[1] = sink.Vertex(kx, q.y - 0.03, kz, -ux, 0, -uz, q.s - v0, kKerb + 0.03, 0, 0, 0, 3, tx, tz);
				};
				const double look = ((road.look & (side ? RoadSet::RoughRight : RoadSet::RoughLeft)) ? 1 : 0) + (side ? 0 : 4);
				const auto bermPair = [&](int k, int (&out)[2]) {
					const Sample& q = samples[k];
					double ux, uz;
					outAt(k, ux, uz);
					const double nx = ux * 0.2, nz = uz * 0.2;
					const double ox = q.x + sign * sideX[k] * (half + q.side[side]), oz = q.z + sign * sideZ[k] * (half + q.side[side]);
					out[0] = sink.Vertex(ox, q.y + kKerb - kKerbFall, oz, nx, 1, nz, 1, q.s - v0, 100, 0, look, 4, ux, uz);
					out[1] = sink.Vertex(ox + sign * sideX[k] * kBerm, kLand - 0.03, oz + sign * sideZ[k] * kBerm, nx, 1, nz, 1 + kBerm, q.s - v0, 100, 0, look, 4, ux, uz);
				};
				int next[2];
				if (kerbV[side][0] < 0) kerbPair(i, kerbV[side]);
				kerbPair(j, next);
				sink.Quad(kerbV[side][0], next[0], next[1], kerbV[side][1]);
				kerbV[side][0] = next[0];
				kerbV[side][1] = next[1];
				const double full = road.Side(side);
				const bool lawn = ground && samples[i].side[side] >= full - 0.01 && samples[j].side[side] >= full - 0.01;
				if (!lawn) bermV[side][0] = bermV[side][1] = -1;
				if (!ground) return;
				if (lawn)
				{
					// Behind the sidewalk the lawn slopes down to the land, as yards are graded to it.
					if (bermV[side][0] < 0) bermPair(i, bermV[side]);
					bermPair(j, next);
					sink.Quad(bermV[side][0], next[0], next[1], bermV[side][1]);
					bermV[side][0] = next[0];
					bermV[side][1] = next[1];
					return;
				}
				// (cut back at a junction: straight down)
				const Sample& A = samples[i];
				const Sample& B = samples[j];
				const double oax = A.x + sign * sideX[i] * (half + A.side[side]), oaz = A.z + sign * sideZ[i] * (half + A.side[side]);
				const double obx = B.x + sign * sideX[j] * (half + B.side[side]), obz = B.z + sign * sideZ[j] * (half + B.side[side]);
				const double lx = obx - oax, lz = obz - oaz, ll = std::max(std::hypot(lx, lz), 1e-9);
				const double outx = -lz / ll * sign, outz = lx / ll * sign;  // out from the road
				const double low = kLand - 0.05;
				const double edge[4][3] = {{oax, A.y + kKerb - kKerbFall, oaz}, {obx, B.y + kKerb - kKerbFall, obz}, {obx, low, obz}, {oax, low, oaz}};
				sink.Face(edge, outx, 0, outz, 3);
			};
			const auto sideEnd = [&](int i, int side, double away) {
				const Sample& q = samples[i];
				if (q.side[side] <= 0.01 || q.water) return;
				const double sign = side ? 1 : -1;
				const double kx = q.x + sign * sideX[i] * half, kz = q.z + sign * sideZ[i] * half;
				const double ox = q.x + sign * sideX[i] * (half + q.side[side]), oz = q.z + sign * sideZ[i] * (half + q.side[side]);
				const double end[4][3] = {{kx, q.y + kKerb, kz}, {ox, q.y + kKerb - kKerbFall, oz}, {ox, kLand - 0.05, oz}, {kx, kLand - 0.05, kz}};
				sink.Face(end, sideZ[i] * away, 0, -sideX[i] * away, 3);
			};
			for (int i = 0; i + 1 < ns; i++)
			{
				const Sample& A = samples[i];
				const Sample& B = samples[i + 1];
				const double mx = (A.x + B.x) / 2, mz = (A.z + B.z) / 2;
				RoadMesh& m = meshAt(mx, mz, tier);
				const double segLen = B.s - A.s;
				const double slope = segLen > 1e-6 ? (B.y - A.y) / segLen : 0;
				const double dx = (B.x - A.x) / std::max(segLen, 1e-6), dz = (B.z - A.z) / std::max(segLen, 1e-6);
				const double nx = -dx * slope, nz = -dz * slope;
				const double rx = -dz, rz = dx;  // right, square to this stretch
				const double code = road.lanes + 16 * road.style;
				// New vertices at A when the mesh changes or the UV must wrap.
				if (&m != current || A.s - v0 > kWrapAfter)
				{
					current = &m;
					sink.mesh = &m;
					v0 = A.s - std::fmod(A.s, kWrap);
					carL = sink.Vertex(A.x - sideX[i] * half, A.y + lift, A.z - sideZ[i] * half, nx, 1, nz, -half, A.s - v0, half, code, A.marks, surface, rx, rz);
					carR = sink.Vertex(A.x + sideX[i] * half, A.y + lift, A.z + sideZ[i] * half, nx, 1, nz, half, A.s - v0, half, code, A.marks, surface, rx, rz);
					for (int side = 0; side < 2; side++)
					{
						if (road.Side(side) > 0) sidePair(i, side, nx, nz, rx, rz, sideV[side]);
						kerbV[side][0] = kerbV[side][1] = bermV[side][0] = bermV[side][1] = -1;
					}
				}
				const int l2 = sink.Vertex(B.x - sideX[i + 1] * half, B.y + lift, B.z - sideZ[i + 1] * half, nx, 1, nz, -half, B.s - v0, half, code, B.marks, surface, rx, rz);
				const int r2 = sink.Vertex(B.x + sideX[i + 1] * half, B.y + lift, B.z + sideZ[i + 1] * half, nx, 1, nz, half, B.s - v0, half, code, B.marks, surface, rx, rz);
				sink.Quad(carL, l2, r2, carR);
				carL = l2;
				carR = r2;
				for (int side = 0; side < 2; side++)
				{
					if (road.Side(side) <= 0) continue;
					int next[2];
					sidePair(i + 1, side, nx, nz, rx, rz, next);
					// Both still or both cut away: nothing to draw.
					if (A.side[side] > 0.01 || B.side[side] > 0.01)
					{
						if (side) sink.Quad(sideV[side][0], next[0], next[1], sideV[side][1]);
						else sink.Quad(sideV[side][1], next[1], next[0], sideV[side][0]);
						const double high = std::max(A.y, B.y) - kLand - kLift;
						sideFaces(i, i + 1, side, !(A.water && B.water) && high < 0.6);
					}
					else kerbV[side][0] = kerbV[side][1] = bermV[side][0] = bermV[side][1] = -1;
					if (i == 0 && !bridge) sideEnd(0, side, -1);
					if (i + 2 == ns && !bridge) sideEnd(ns - 1, side, 1);
					sideV[side][0] = next[0];
					sideV[side][1] = next[1];
				}

				// The outside edges, sidewalks and all.
				const double hA0 = half + A.side[0], hA1 = half + A.side[1], hB0 = half + B.side[0], hB1 = half + B.side[1];
				const double ax0 = A.x - sideX[i] * hA0, az0 = A.z - sideZ[i] * hA0, ax1 = A.x + sideX[i] * hA1, az1 = A.z + sideZ[i] * hA1;
				const double bx0 = B.x - sideX[i + 1] * hB0, bz0 = B.z - sideZ[i + 1] * hB0, bx1 = B.x + sideX[i + 1] * hB1, bz1 = B.z + sideZ[i + 1] * hB1;
				const double above = std::min(A.y, B.y) - kLand - kLift;
				if (bridge && above > 0.6)
				{
					// The deck's edges with their parapets, and its underside.
					const double faceL[4][3] = {{ax0, A.y + kParapet, az0}, {bx0, B.y + kParapet, bz0}, {bx0, B.y - kDeck, bz0}, {ax0, A.y - kDeck, az0}};
					const double faceR[4][3] = {{ax1, A.y + kParapet, az1}, {bx1, B.y + kParapet, bz1}, {bx1, B.y - kDeck, bz1}, {ax1, A.y - kDeck, az1}};
					const double under[4][3] = {{ax0, A.y - kDeck, az0}, {bx0, B.y - kDeck, bz0}, {bx1, B.y - kDeck, bz1}, {ax1, A.y - kDeck, az1}};
					sink.Face(faceL, -rx, 0, -rz, 3);
					sink.Face(faceR, rx, 0, rz, 3);
					sink.Face(under, 0, -1, 0, 3);
					// A pier every kPierEvery metres, down to the sea bed or the ground.
					const double firstPier = std::ceil(A.s / kPierEvery) * kPierEvery;
					for (double s = firstPier; s < B.s; s += kPierEvery)
					{
						const double t = (s - A.s) / std::max(segLen, 1e-6);
						const double cx = A.x + (B.x - A.x) * t, cz = A.z + (B.z - A.z) * t, top = A.y + (B.y - A.y) * t - kDeck;
						if (top - kLand < 2) continue;
						const double bottom = overWater ? -4.0 : kLand;
						const double w = half * 0.8, d = 0.9;
						const double c[4][2] = {{cx - rx * w - dx * d, cz - rz * w - dz * d}, {cx + rx * w - dx * d, cz + rz * w - dz * d},
							{cx + rx * w + dx * d, cz + rz * w + dz * d}, {cx - rx * w + dx * d, cz - rz * w + dz * d}};
						for (int k = 0; k < 4; k++)
						{
							const int k2 = (k + 1) % 4;
							const double fx = (c[k][1] - c[k2][1]), fz = (c[k2][0] - c[k][0]);
							const double face[4][3] = {{c[k][0], top, c[k][1]}, {c[k2][0], top, c[k2][1]}, {c[k2][0], bottom, c[k2][1]}, {c[k][0], bottom, c[k][1]}};
							sink.Face(face, fx, 0, fz, 3);
						}
					}
				}
				else if (!bridge && A.water && B.water)
				{
					// A causeway's embankment of rock, down into the water either side.
					constexpr double out = 3.5, toe = -1.0;
					const double top = kKerb - kKerbFall;
					const double faceL[4][3] = {{ax0, A.y + top, az0}, {bx0, B.y + top, bz0}, {bx0 - rx * out, toe, bz0 - rz * out}, {ax0 - rx * out, toe, az0 - rz * out}};
					const double faceR[4][3] = {{ax1, A.y + top, az1}, {bx1, B.y + top, bz1}, {bx1 + rx * out, toe, bz1 + rz * out}, {ax1 + rx * out, toe, az1 + rz * out}};
					sink.Face(faceL, -rx, 0.9, -rz, 2);
					sink.Face(faceR, rx, 0.9, rz, 2);
				}
			}
		}
	}
	// The paved ground: lots and yards just over the land (under the roads' verges and
	// sidewalks, the lots over the yards), what falls in the sea left out; piers'
	// decks over the water, their edges and posts down into it.
	if (paved && pavedFit && pavedFit->x.size() == paved->x.size())
	{
		constexpr double kWrapLot = 54;  // the lots' pattern repeats every 18 m across, 2.7 m along
		const std::vector<double>& PX = pavedFit->x;
		const std::vector<double>& PZ = pavedFit->z;
		for (const PavedSet::Area& area : paved->areas)
		{
			if (area.count < 3 || area.ringCount < 1) continue;
			const bool pier = area.kind == PavedSet::Pier;
			const int tier = area.kind == PavedSet::Yard || pier ? 0 : 1;
			const double ax = std::cos(area.axis), az = std::sin(area.axis);
			// "Across" as the roads have it: (az, -ax) to the axis's (ax, az).
			const double ox = paved->x[area.ringFirst], oz = paved->z[area.ringFirst];
			const auto Wrap = [&](double v) { return v - kWrapLot * std::floor(v / kWrapLot); };
			const double phaseA = Wrap(ox * ax + oz * az), phaseB = Wrap(ox * az - oz * ax);
			const double surface = pier ? 3 : area.kind == PavedSet::Lot ? 5 : area.kind == PavedSet::ConcreteLot ? 6 : 7;
			const double y = pier ? kPierDeck : kLand + (area.kind == PavedSet::Yard ? 0.04 : 0.06);
			Sink sink{nullptr};
			// Corners shared by the triangles in the same square: (mesh, point) to vertex.
			std::unordered_map<long long, int> shared;
			for (int k = area.first; k + 2 < area.first + area.count; k += 3)
			{
				const int c[3] = {paved->index[k], paved->index[k + 1], paved->index[k + 2]};
				bool keep = true;
				for (int v : c)
				{
					const Fit f = pavedFit->fit[v];
					if (!pier && f != Fit::Land && f != Fit::Shifted) keep = false;
				}
				if (!keep) continue;
				const double cx = (PX[c[0]] + PX[c[1]] + PX[c[2]]) / 3, cz = (PZ[c[0]] + PZ[c[1]] + PZ[c[2]]) / 3;
				if (only && !only->count(SquareKey(SquareOf(cx), SquareOf(cz), tier))) continue;
				sink.mesh = &meshAt(cx, cz, tier);
				const long long meshNo = sink.mesh - meshes.data();
				int v[3];
				for (int i = 0; i < 3; i++)
				{
					const long long key = (meshNo << 32) | static_cast<unsigned>(c[i]);
					if (const auto it = shared.find(key); it != shared.end())
					{
						v[i] = it->second;
						continue;
					}
					const double dx = PX[c[i]] - ox, dz = PZ[c[i]] - oz;
					v[i] = shared[key] = pier ? sink.Vertex(PX[c[i]], y, PZ[c[i]], 0, 1, 0, dx * ax + dz * az, dx * az - dz * ax, 0, 0, 0, surface, ax, az)
								: sink.Vertex(PX[c[i]], y, PZ[c[i]], 0, 1, 0, 0, 0, phaseA, phaseB, 0, surface, ax, az);
				}
				sink.mesh->index.insert(sink.mesh->index.end(), {v[0], v[1], v[2]});
			}
			if (!pier) continue;
			// The deck's edge, half a metre deep, and a post every 6 m round it.
			const int rc = area.ringCount;
			double ring = 0;
			for (int i = 0; i < rc; i++)
			{
				const int j = (i + 1) % rc;
				ring += PX[area.ringFirst + i] * PZ[area.ringFirst + j] - PX[area.ringFirst + j] * PZ[area.ringFirst + i];
			}
			const double sign = ring > 0 ? 1 : -1;  // > 0: the ring runs anticlockwise in (x, z), out is to its right
			double run = 0;
			for (int i = 0; i < rc; i++)
			{
				const int a = area.ringFirst + i, b = area.ringFirst + (i + 1) % rc;
				const double ex = PX[b] - PX[a], ez = PZ[b] - PZ[a];
				const double el = std::hypot(ex, ez);
				if (el < 0.05) continue;
				const double nx = ez / el * sign, nz = -ex / el * sign;
				const double mx = (PX[a] + PX[b]) / 2, mz = (PZ[a] + PZ[b]) / 2;
				if (only && !only->count(SquareKey(SquareOf(mx), SquareOf(mz), tier)))
				{
					run += el;
					continue;
				}
				sink.mesh = &meshAt(mx, mz, tier);
				const double face[4][3] = {{PX[a], y, PZ[a]}, {PX[b], y, PZ[b]}, {PX[b], y - 0.5, PZ[b]}, {PX[a], y - 0.5, PZ[a]}};
				sink.Face(face, nx, 0, nz, 3);
				for (double s = std::ceil(run / 6) * 6 - run; s < el; s += 6)
				{
					const double postX = PX[a] + ex / el * s - nx * 0.5, postZ = PZ[a] + ez / el * s - nz * 0.5;
					const double r = 0.2;
					const double q[4][2] = {{postX - r, postZ - r}, {postX + r, postZ - r}, {postX + r, postZ + r}, {postX - r, postZ + r}};
					const double fn[4][2] = {{0, -1}, {1, 0}, {0, 1}, {-1, 0}};
					for (int k = 0; k < 4; k++)
					{
						const int k2 = (k + 1) % 4;
						const double post[4][3] = {{q[k][0], y - 0.5, q[k][1]}, {q[k2][0], y - 0.5, q[k2][1]}, {q[k2][0], -4.0, q[k2][1]}, {q[k][0], -4.0, q[k][1]}};
						sink.Face(post, fn[k][0], 0, fn[k][1], 3);
					}
				}
				run += el;
			}
		}
	}

	// Drop the squares left empty.
	meshes.erase(std::remove_if(meshes.begin(), meshes.end(), [&](const RoadMesh& m) { return m.index.empty() || (only && !only->count(m.key)); }), meshes.end());
	for (const RoadMesh& m : meshes)
	{
		st.meshes++;
		st.vertices += m.Vertices();
		st.triangles += static_cast<int>(m.index.size() / 3);
	}
	if (stats) *stats = st;
	return meshes;
}
} // namespace roads
} // namespace ss
