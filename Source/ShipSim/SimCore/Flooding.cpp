#include "Flooding.h"

#include "Sky.h"  // SmoothStep
#include "Vessel.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
	constexpr double kDischarge = 0.6;  // a sharp-edged hole's discharge coefficient
	// Closing speeds (m/s) a hull takes without being holed: against a quay,
	// a rock face or another hull (about 3 kt), and run aground (about 4 kt:
	// a bottom often slides up a bank unhurt).
	constexpr double kHoleSide = 1.5, kHoleBottom = 2.0;
	// The hole's size: this share of her midship section (B T) for each
	// (m/s over the limit)^2, up to the most.
	constexpr double kHoleSize = 0.004, kHoleMost = 0.05;
	// Vents, hatches and doors a room takes the sea through once its deck is
	// under: this share of its deck area, many times more as she lies on her
	// beam ends and the doors go under.
	constexpr double kVents = 0.001, kDoors = 30;
	// The engines stop as the water in their room rises past these shares of it.
	constexpr double kEnginesWet = 0.15, kEnginesDrowned = 0.35;
	// She is lost once every deck is this far under the sea.
	constexpr double kSunk = 2.0;
}

void Flooding::Init(const Vessel& v, double load)
{
	const BoatDef& d = *v.def;
	const PhysicsDef& p = d.physics;
	rooms.clear();
	breaches.clear();
	deckLen.assign(v.pillars.size(), 0);
	// The hull's stations, bow to stern.
	std::vector<double> zs;
	for (size_t i = 0; i < v.pillars.size(); i++)
	{
		const Vessel::Pillar& pl = v.pillars[i];
		if (pl.house) continue;
		deckLen[i] = std::max(d.pillars[i].top - d.pillars[i].y, 0.05);
		zs.push_back(pl.r.z);
	}
	std::sort(zs.begin(), zs.end());
	zs.erase(std::unique(zs.begin(), zs.end(), [](double a, double b) { return std::fabs(a - b) < 1e-6; }), zs.end());
	if (zs.empty()) return;
	// A bulkhead every 25 m or so, three rooms at least (fore peak, middle, aft).
	const int n = std::clamp(static_cast<int>(std::lround(d.L / 25)) + 3, 3, std::min(10, static_cast<int>(zs.size())));
	rooms.resize(n);
	const auto roomOf = [&](double z)
	{
		const size_t i = std::lower_bound(zs.begin(), zs.end(), z - 1e-6) - zs.begin();
		return std::min(static_cast<int>(i * n / zs.size()), n - 1);
	};
	for (Room& r : rooms)
	{
		r.zFore = 1e30;
		r.zAft = -1e30;
	}
	// The engines are aft, by the screws.
	engineRoom = roomOf(Clamp(v.propR.z, zs.front(), zs.back()));
	const double loaded = Clamp(load, 0.0, 1.0);
	permeability = p.load.permeability + (p.load.permeabilityLoaded - p.load.permeability) * loaded;
	for (size_t i = 0; i < v.pillars.size(); i++)
	{
		const Vessel::Pillar& pl = v.pillars[i];
		if (pl.house) continue;
		Room& r = rooms[roomOf(pl.r.z)];
		r.pillars.push_back(static_cast<int>(i));
		r.zFore = std::min(r.zFore, pl.r.z - pl.dz / 2);
		r.zAft = std::max(r.zAft, pl.r.z + pl.dz / 2);
		r.deckArea += pl.area;
	}
	for (int k = 0; k < n; k++)
	{
		Room& r = rooms[k];
		const double mu = k == engineRoom ? 0.85 : permeability;
		for (int i : r.pillars) r.capacity += v.pillars[i].area * deckLen[i] * mu;
	}
	pumpRate = p.load.pumps > 0 ? p.load.pumps : 0.01 + 0.0006 * d.L;
	Reset();
}

void Flooding::Reset()
{
	breaches.clear();
	for (Room& r : rooms)
	{
		r.water = 0;
		r.level = -1e30;
		r.centre = Vec3();
		r.inflow = 0;
	}
	volume = inflow = pumping = 0;
	centre = Vec3();
	engines = 1;
	sunk = false;
}

int Flooding::RoomAt(double z) const
{
	if (rooms.empty()) return -1;
	int best = 0;
	double gap = 1e30;
	for (int i = 0; i < static_cast<int>(rooms.size()); i++)
	{
		const Room& r = rooms[i];
		if (z >= r.zFore && z <= r.zAft) return i;
		const double g = std::min(std::fabs(z - r.zFore), std::fabs(z - r.zAft));
		if (g < gap)
		{
			gap = g;
			best = i;
		}
	}
	return best;
}

void Flooding::Hole(const Vec3& r, double area)
{
	const int room = RoomAt(r.z);
	if (room < 0 || area <= 0) return;
	for (Breach& b : breaches)
		if (b.room == room)
		{
			// Struck again: a bigger hole, as low as the lower of the two.
			b.area += area;
			if (r.y < b.r.y) b.r = r;
			return;
		}
	breaches.push_back({room, r, area, 0});
}

void Flooding::Hit(const Vessel& v, const Vec3& r, double speed, bool bottom)
{
	if (Vessel::classicHydro || rooms.empty()) return;
	const double over = speed - (bottom ? kHoleBottom : kHoleSide);
	if (over <= 0) return;
	const BoatDef& d = *v.def;
	const double section = d.B * std::max(v.draft, 0.1);
	const double area = std::min(kHoleSize * section * over * over, kHoleMost * section);
	Vec3 b = r.Rotated(v.q.Inverse());
	b.x = Clamp(b.x, -0.45 * d.B, 0.45 * d.B);
	// In her bottom aground; struck on her side, below the waterline, the
	// deeper the harder the blow.
	b.y = bottom ? 0.1 - v.cg.y : v.draft - v.cg.y - std::min(0.2 + 0.2 * over, 0.6) * v.draft;
	Hole(b, area);
}

double Flooding::Below(const Vessel& v, const Room& room, double h, Vec3& c) const
{
	double total = 0;
	Vec3 mom;
	const int k = static_cast<int>(&room - rooms.data());
	const double mu = k == engineRoom ? 0.85 : permeability;
	for (int i : room.pillars)
	{
		Vessel::Pillar pl = v.pillars[i];
		pl.len = deckLen[i];
		pl.house = false;
		double vol = 0;
		Vec3 at;
		if (!Vessel::Submerged(pl, v.q, v.pos.y, h, vol, at)) continue;
		total += vol * mu;
		mom += at * (vol * mu);
	}
	c = total > 0 ? mom * (1 / total) : Vec3();
	return total;
}

void Flooding::Settle(const Vessel& v, Room& room)
{
	if (room.water <= 1e-6)
	{
		room.water = 0;
		room.level = -1e30;
		room.centre = Vec3();
		return;
	}
	const double reach = v.def->L + 2 * v.def->B + 50;
	double lo = v.pos.y - reach, hi = v.pos.y + reach;
	if (room.water >= room.capacity * 0.999)
	{
		Below(v, room, hi, room.centre);
		room.level = hi;
		return;
	}
	// The level that holds this much water at her attitude now.
	Vec3 c;
	for (int it = 0; it < 32; it++)
	{
		const double mid = (lo + hi) / 2;
		if (Below(v, room, mid, c) < room.water) lo = mid;
		else hi = mid;
	}
	room.level = (lo + hi) / 2;
	Below(v, room, room.level, room.centre);
}

void Flooding::Update(Vessel& v, double dt)
{
	if (Vessel::classicHydro || rooms.empty() || dt <= 0) return;
	Sea& sea = *v.sea;
	for (Room& r : rooms) r.inflow = 0;

	// Through the holes.
	for (Breach& b : breaches)
	{
		Room& r = rooms[b.room];
		const Vec3 w = b.r.Rotated(v.q) + v.pos;
		const double outside = std::max(sea.SampleHeight(w.x, w.z) - w.y, 0.0);
		const double inside = std::max(r.level - w.y, 0.0);
		const double head = outside - inside;
		b.flow = (head >= 0 ? 1 : -1) * kDischarge * b.area * std::sqrt(2 * kGrav * std::fabs(head));
		r.inflow += b.flow;
	}

	// Down-flooding through a deck gone under.
	const double tight = Vessel::HouseTight(v.q);
	bool allUnder = true;
	for (Room& r : rooms)
	{
		double top = 0, n = 0;
		for (int i : r.pillars)
		{
			top += v.pillars[i].r.y + deckLen[i];
			n++;
		}
		const Vec3 deck = Vec3(0, top / std::max(n, 1.0), (r.zFore + r.zAft) / 2).Rotated(v.q) + v.pos;
		const double over = sea.SampleHeight(deck.x, deck.z) - deck.y;
		if (over < kSunk) allUnder = false;
		if (over <= 0) continue;
		const double open = kVents * r.deckArea * (1 + kDoors * (1 - tight));
		r.inflow += kDischarge * open * std::sqrt(2 * kGrav * over);
	}

	// The pumps, on the rooms with water in, the fullest first served most;
	// at half rate with the engine room drowned (the emergency generator).
	double wet = 0;
	for (const Room& r : rooms) wet += r.water;
	const double capacity = pumps ? pumpRate * (engines > 0.5 ? 1.0 : 0.5) : 0;
	pumping = 0;
	volume = inflow = 0;
	Vec3 mom;
	for (Room& r : rooms)
	{
		const double pumped = wet > 0 ? std::min(capacity * r.water / wet, r.water / dt + std::max(r.inflow, 0.0)) : 0;
		r.water = Clamp(r.water + (r.inflow - pumped) * dt, 0.0, r.capacity);
		pumping += pumped;
		inflow += r.inflow;
		Settle(v, r);
		volume += r.water;
		mom += r.centre * r.water;
	}
	centre = volume > 0 ? mom * (1 / volume) : Vec3();
	if (engineRoom >= 0)
	{
		const Room& e = rooms[engineRoom];
		engines = 1 - SmoothStep(e.capacity > 0 ? e.water / e.capacity : 0, kEnginesWet, kEnginesDrowned);
	}
	if (allUnder && volume > 0) sunk = true;
}
} // namespace ss
