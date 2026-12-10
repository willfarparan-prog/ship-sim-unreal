#include "DeckWater.h"

#include "Vessel.h"

namespace ss
{
void DeckWater::Reset()
{
	settle = 5;
	volume = 0;
	inflow = 0;
}

void DeckWater::Update(Vessel& v, double dt)
{
	if (dt <= 0) return;
	if (settle > 0)
	{
		settle -= dt;
		return;
	}
	const BoatDef& def = *v.def;
	Sea& sea = *v.sea;
	const Vec3& cg = v.cg;

	// World heights of the cell floors (the rotation's second row).
	const Quat& q = v.q;
	const double e1 = q.x * (q.y + q.y) + q.w * (q.z + q.z);
	const double e5 = 1 - (q.x * (q.x + q.x) + q.z * (q.z + q.z));
	const double e9 = q.y * (q.z + q.z) - q.w * (q.x + q.x);
	floorY.resize(def.cells.size());
	double lo = 1e30;
	for (size_t i = 0; i < def.cells.size(); i++)
	{
		const CellDef& c = def.cells[i];
		floorY[i] = v.pos.y + e1 * (c.x - cg.x) + e5 * (c.floor - cg.y) + e9 * (c.z - cg.z);
		lo = std::min(lo, floorY[i]);
	}

	const auto toWorld = [&](double x, double y, double z) { return (Vec3(x, y, z) - cg).Rotated(v.q) + v.pos; };

	// Exchange with the sea at each gunwale point (+ = onto the deck).
	const double hi = hasLevel ? level : -1e30;
	const double weirK = 0.45 * std::sqrt(2 * kGrav);
	double qnet = 0, qin = 0;
	int lower = 0;
	for (const EdgeDef& ed : def.edges)
	{
		const Vec3 w = toWorld(ed.x, ed.y, ed.z);
		const double top = w.y;
		const double hs = sea.SampleHeight(w.x, w.z);
		if (hs < hi) lower++;
		double flow = 0;
		const double up = std::max(hs, hi);
		if (up > top)
		{
			const double H = up - top;
			const double dn = std::min(hs, hi);
			const double r = dn > top ? (dn - top) / H : 0;
			flow += (hs >= hi ? 1 : -1) * weirK * std::pow(H, 1.5) * ed.len * std::pow(1 - std::pow(r, 1.5), 0.385);
		}
		if (ed.ports > 0)
		{
			const double sill = toWorld(ed.x, ed.sillY, ed.z).y;
			const double a = std::max(hs, sill);
			const double b = std::max(hi, sill);
			if (a != b) flow += Sign(a - b) * 0.6 * ed.ports * std::sqrt(2 * kGrav * std::fabs(a - b));
		}
		qnet += flow;
		if (flow > 0) qin += flow;
	}
	inflow = qin;
	// Scuppers, where the sea outside is lower than the water on deck.
	double qdrain = 0;
	if (hasLevel && lower > 0)
	{
		for (size_t i = 0; i < def.cells.size(); i++)
			if (hi > floorY[i]) qdrain += (def.cells[i].area * (hi - floorY[i])) / def.cells[i].tau;
		qdrain *= static_cast<double>(lower) / def.edges.size();
	}
	volume += (qnet - qdrain) * dt;
	volume = std::min(std::max(volume, 0.0), def.deckCapacity);
	if (volume < 0.005)
	{
		volume = 0;
		hasLevel = false;
		return;
	}

	// Level that holds this volume over the tilted deck (bisection).
	double a = lo, b = lo + 6;
	for (int it = 0; it < 18; it++)
	{
		const double mid = (a + b) / 2;
		double vol = 0;
		for (size_t i = 0; i < def.cells.size(); i++)
			if (mid > floorY[i]) vol += def.cells[i].area * (mid - floorY[i]);
		if (vol > volume) b = mid;
		else a = mid;
	}
	level = (a + b) / 2;
	hasLevel = true;

	double sx = 0, sy = 0, sz = 0, sw = 0;
	for (size_t i = 0; i < def.cells.size(); i++)
	{
		if (level <= floorY[i]) continue;
		const CellDef& c = def.cells[i];
		const double d = (level - floorY[i]) * c.area;
		sx += c.x * d;
		sy += (c.floor + (level - floorY[i]) / 2) * d;
		sz += c.z * d;
		sw += d;
	}
	if (sw > 0) centroid = Vec3(sx / sw, sy / sw, sz / sw) - cg;
}
} // namespace ss
