#include "Traffic.h"

#include "Collision.h"
#include "SimMath.h"
#include "Vessel.h"

#include <algorithm>
#include <cmath>

namespace ss
{
// The order matters throughout: the random choices follow the browser's.
const TrafficType kTrafficTypes[kTrafficTypeCount] = {
	{"container", "Container ship", 300, 48, 14, 15, 19, 0.012, 2.6, NavStatus::Power},
	{"bulk", "Bulk carrier", 225, 32, 12, 11, 14, 0.012, 2.6, NavStatus::Power},
	{"tanker", "Tanker", 245, 42, 14, 12, 15, 0.01, 2.8, NavStatus::Power},
	{"cruise", "Cruise ship", 295, 36, 8.5, 16, 20, 0.02, 2.2, NavStatus::Power},
	{"cargo", "General cargo", 105, 17, 6.5, 10, 13, 0.03, 2.5, NavStatus::Power},
	{"yacht", "Motor yacht", 36, 7.8, 2.2, 11, 16, 0.3, 3, NavStatus::Power},
	{"sportfish", "Sportfisher", 14, 4.8, 1.3, 18, 26, 1.0, 3, NavStatus::Power},
	{"sail", "Sailing yacht", 13, 4.2, 2.1, 5, 7, 0.15, 3, NavStatus::Sailing},
	{"trawler", "Fishing boat", 22, 6.5, 2.8, 3, 4.5, 0.2, 3, NavStatus::Fishing},
};

const int kDensityShips[kDensityCount] = {0, 6, 12, 20};
const char* const kDensityNames[kDensityCount] = {"off", "light", "normal", "busy"};

namespace
{
// Made-up names (no real ships), by type.
const std::vector<const char*> kShipNames[kTrafficTypeCount] = {
	{"Atlantic Meridian", "Gulfstream Express", "Caribe Horizon", "Northern Pioneer", "Coral Trader", "Blue Latitude", "Seaboard Venture", "Pacific Lark"},
	{"Iron Gannet", "Cape Halcyon", "Ocean Pelican", "Star Bonito"},
	{"Gulf Sentinel", "Torm Ridley", "Marine Aurora", "Key Petrel"},
	{"Island Majesty", "Sea Rhapsody", "Coral Serenade", "Ocean Jubilee", "Bahama Dawn", "Tropic Allure"},
	{"Haitian Star", "Lady Bimini", "Antilles Trader", "Caribbean Pride", "Island Supplier", "Abaco Freighter"},
	{"Sea Breeze", "Blue Moon", "Pegaso", "Aquila", "Lady M", "Solstice", "Serenity"},
	{"Reel Deal", "Knot Working", "Bluewater", "Hooked Up", "Sea Hunter", "Wahoo Too"},
	{"Windsong", "Second Wind", "Halcyon", "Tradewind", "Odyssey"},
	{"Miss Lorraine", "Captain Joe", "Gulf Harvester", "Sea Bounty"},
};

// Short trips across open water: sportfish, yacht, sail, trawler, cargo.
const std::vector<std::pair<int, double>> kSmallTrips = {{6, 3}, {5, 3}, {7, 2}, {8, 1}, {4, 1}};

constexpr double kBubble = 16000;      // ships live within this of you
constexpr double kDespawn = 22000;
constexpr double kSpawnMin = 6500;     // launched out of sight
constexpr double kPoorVis = 3704;      // restricted visibility: under two miles
constexpr double kSeedMin = 1500;      // except when the sea is first filled
constexpr double kRad = kPi / 180;

double SegDist(double ax, double az, double bx, double bz, double x, double z)
{
	const double dx = bx - ax, dz = bz - az;
	const double len2 = dx * dx + dz * dz;
	const double t = len2 > 0 ? std::min(std::max(((x - ax) * dx + (z - az) * dz) / len2, 0.0), 1.0) : 0;
	return std::hypot(ax + dx * t - x, az + dz * t - z);
}

/** Gap between two capsules, less their radii (negative: touching). */
double CapsuleGap(const Segment& a, const Segment& b)
{
	const auto cr = [](double px, double pz, double qx, double qz, double rx, double rz) {
		return (qx - px) * (rz - pz) - (qz - pz) * (rx - px);
	};
	const bool hit = cr(a.ax, a.az, a.bx, a.bz, b.ax, b.az) * cr(a.ax, a.az, a.bx, a.bz, b.bx, b.bz) < 0 &&
		cr(b.ax, b.az, b.bx, b.bz, a.ax, a.az) * cr(b.ax, b.az, b.bx, b.bz, a.bx, a.bz) < 0;
	const double d = hit ? 0 : std::min({SegDist(b.ax, b.az, b.bx, b.bz, a.ax, a.az), SegDist(b.ax, b.az, b.bx, b.bz, a.bx, a.bz),
		SegDist(a.ax, a.az, a.bx, a.bz, b.ax, b.az), SegDist(a.ax, a.az, a.bx, a.bz, b.bx, b.bz)});
	return d - a.r - b.r;
}

Pt PointAlong(const Route& route, double at)
{
	size_t i = 1;
	while (i < route.pts.size() - 1 && route.cum[i] < at) i++;
	const Pt& a = route.pts[i - 1];
	const Pt& b = route.pts[i];
	const double t = (at - route.cum[i - 1]) / (route.cum[i] - route.cum[i - 1]);
	return {a.x + (b.x - a.x) * t, a.z + (b.z - a.z) * t};
}

void SetVelocity(TrafficShip& s)
{
	s.vx = std::sin(s.heading * kRad) * s.speed;
	s.vz = -std::cos(s.heading * kRad) * s.speed;
}
} // namespace

int TrafficTypeIndex(const std::string& id)
{
	for (int i = 0; i < kTrafficTypeCount; i++)
		if (id == kTrafficTypes[i].id) return i;
	return -1;
}

std::vector<Route> LoadRoutes(const Json& j)
{
	std::vector<Route> out;
	const Json& list = j["routes"];
	for (size_t i = 0; i < list.Size(); i++)
	{
		const Json& in = list.At(i);
		Route r;
		r.name = in["name"].Str();
		const Json& pts = in["pts"];
		for (size_t k = 0; k < pts.Size(); k++) r.pts.push_back({pts.At(k).At(0).Num(), pts.At(k).At(1).Num()});
		const Json& types = in["types"];
		for (size_t k = 0; k < types.Size(); k++)
		{
			const int type = TrafficTypeIndex(types.At(k).At(0).Str());
			if (type >= 0) r.types.push_back({type, types.At(k).At(1).Num()});
		}
		r.oneWay = static_cast<int>(in["oneWay"].Num());
		r.keepRight = in["keepRight"].Num();
		r.channel = static_cast<int>(in["channel"].Num());
		r.weight = in["weight"].Num(1);
		if (r.pts.size() >= 2 && !r.types.empty()) out.push_back(std::move(r));
	}
	return out;
}

bool InChannel(const std::vector<Route>& routes, double x, double z, double half)
{
	for (const Route& r : routes)
		for (int i = 0; i < r.channel && i + 1 < static_cast<int>(r.pts.size()); i++)
		{
			const Pt& a = r.pts[i];
			const Pt& b = r.pts[i + 1];
			const double dx = b.x - a.x, dz = b.z - a.z;
			const double len = std::hypot(dx, dz);
			const double ux = dx / len, uz = dz / len;
			const double t = std::min(std::max((x - a.x) * ux + (z - a.z) * uz, 0.0), len);
			if (std::hypot(a.x + ux * t - x, a.z + uz * t - z) < half) return true;
		}
	return false;
}

double SafeDistance(double La, double Lb) { return std::min(1100.0, 150 + 1.5 * (La + Lb)); }

void Traffic::SetRoutes(std::vector<Route> InRoutes)
{
	routes = std::move(InRoutes);
	for (Route& r : routes)
	{
		r.cum.assign(1, 0.0);
		for (size_t i = 1; i < r.pts.size(); i++) r.cum.push_back(r.cum[i - 1] + std::hypot(r.pts[i].x - r.pts[i - 1].x, r.pts[i].z - r.pts[i - 1].z));
	}
}

void Traffic::SetCount(int n)
{
	count = n;
	if (!n) Clear();
}

void Traffic::Clear()
{
	ships.clear();
	seeded = false;
	seedTries = 0;
}

TrafficShip& Traffic::Add(const TrafficAdd& o)
{
	const TrafficType& T = kTrafficTypes[o.type];
	auto ship = std::make_unique<TrafficShip>();
	TrafficShip& s = *ship;
	const double kts = o.kts >= 0 ? o.kts : T.ktsMin + random() * (T.ktsMax - T.ktsMin);
	s.id = ++nextId;
	s.type = o.type;
	s.T = &T;
	if (!o.name.empty()) s.name = o.name;
	else
	{
		const auto& names = kShipNames[o.type];
		s.name = names[static_cast<size_t>(std::floor(random() * names.size()))];
	}
	s.x = o.x;
	s.z = o.z;
	s.heading = o.hdg;
	s.speed = o.speed >= 0 ? o.speed : kts * kKnot;
	s.cruise = kts * kKnot;
	s.cmdHdg = o.hdg;
	s.cmdSpeed = kts * kKnot;
	s.status = T.status;
	s.path = o.path;
	s.think = random();  // each thinks on its own beat
	s.ignoreRules = o.ignoreRules;
	SetVelocity(s);
	ships.push_back(std::move(ship));
	return s;
}

Traffic::LanePath Traffic::PathAlong(const Route& route, double at, int dir) const
{
	LanePath out;
	std::vector<Pt> pts = route.pts;
	std::vector<double> cum = route.cum;
	if (dir <= 0)
	{
		std::reverse(pts.begin(), pts.end());
		const double total = route.cum.back();
		for (double& c : cum) c = total - c;
		std::reverse(cum.begin(), cum.end());
	}
	const double off = route.keepRight;
	const int n = static_cast<int>(pts.size());
	// Each point moved to starboard of the line through it.
	for (int i = 0; i < n; i++)
	{
		double nx = 0, nz = 0;
		for (const int j : {i - 1, i})
		{
			if (j < 0 || j + 1 >= n) continue;
			const Pt& a = pts[j];
			const Pt& b = pts[j + 1];
			const double len = std::hypot(b.x - a.x, b.z - a.z);
			nx += -(b.z - a.z) / len;
			nz += (b.x - a.x) / len;
		}
		double m = std::hypot(nx, nz);
		if (m == 0) m = 1;
		out.path.push_back({pts[i].x + (nx / m) * off, pts[i].z + (nz / m) * off});
	}
	int leg = 1;
	while (leg < n - 1 && cum[leg] < at) leg++;
	const Pt a = out.path[leg - 1];
	const Pt b = out.path[leg];
	const double t = std::min(std::max((at - cum[leg - 1]) / (cum[leg] - cum[leg - 1]), 0.0), 1.0);
	out.leg = leg;
	out.start = {a.x + (b.x - a.x) * t, a.z + (b.z - a.z) * t};
	out.hdg = BearingOf(b.x - a.x, b.z - a.z);
	out.channelLegs = route.channel;
	out.channelFrom = dir > 0 ? 0 : (n - 1) - route.channel;
	return out;
}

int Traffic::Pick(const std::vector<std::pair<int, double>>& weights)
{
	double total = 0;
	for (const auto& w : weights) total += w.second;
	double r = random() * total;
	for (const auto& w : weights)
		if ((r -= w.second) <= 0) return w.first;
	return weights.back().first;
}

TrafficShip* Traffic::Spawn(double fx, double fz, double rMin, double rMax)
{
	TrafficShip* s = Launch(fx, fz, rMin, rMax);
	// Not launched heading straight for you, close by, with no time to act.
	if (s && rMin < kSpawnMin)
	{
		const double rx = fx - s->x, rz = fz - s->z;
		const double t = std::max(0.0, (rx * s->vx + rz * s->vz) / std::max(s->speed * s->speed, 1e-6));
		if (t < 15 * 60 && std::hypot(rx - s->vx * t, rz - s->vz * t) < 1000)
		{
			ships.pop_back();  // she was the last added
			return nullptr;
		}
	}
	return s;
}

TrafficShip* Traffic::Launch(double fx, double fz, double rMin, double rMax)
{
	std::vector<const Route*> near;
	for (const Route& r : routes)
		for (size_t i = 1; i < r.pts.size(); i++)
			if (SegDist(r.pts[i - 1].x, r.pts[i - 1].z, r.pts[i].x, r.pts[i].z, fx, fz) < rMax)
			{
				near.push_back(&r);
				break;
			}
	if (!near.empty() && random() < 0.7)
	{
		// On a lane: a spot on it in the ring.
		double total = 0;
		for (const Route* r : near) total += r->weight;
		double k = random() * total;
		const Route* route = near[0];
		for (const Route* r : near)
			if ((k -= r->weight) <= 0)
			{
				route = r;
				break;
			}
		std::vector<double> spots;
		const double len = route->cum.back();
		for (double at = 200; at < len - 200; at += 400)
		{
			const Pt p = PointAlong(*route, at);
			const double d = std::hypot(p.x - fx, p.z - fz);
			if (d >= rMin && d <= rMax) spots.push_back(at);
		}
		if (spots.empty()) return nullptr;
		const double at = spots[static_cast<size_t>(std::floor(random() * spots.size()))];
		const int dir = route->oneWay ? route->oneWay : (random() < 0.5 ? 1 : -1);
		const int type = Pick(route->types);
		LanePath lp = PathAlong(*route, dir > 0 ? at : route->cum.back() - at, dir);
		if (!RoomAt(lp.start.x, lp.start.z, kTrafficTypes[type].L)) return nullptr;
		TrafficAdd o;
		o.type = type;
		o.x = lp.start.x;
		o.z = lp.start.z;
		o.hdg = lp.hdg;
		o.path = std::move(lp.path);
		TrafficShip& s = Add(o);
		s.leg = lp.leg;
		s.channelLegs = lp.channelLegs;
		s.channelFrom = lp.channelFrom;
		s.route = route->name;
		return &s;
	}
	// A short trip across open water: mostly small craft.
	for (int tries = 0; tries < 5; tries++)
	{
		const int type = Pick(kSmallTrips);
		const TrafficType& T = kTrafficTypes[type];
		const double a = random() * kPi * 2;
		const double r = rMin + random() * (rMax - rMin);
		const double x = fx + std::cos(a) * r;
		const double z = fz + std::sin(a) * r;
		const double hdg = random() * 360;
		const double dist = 4000 + random() * 8000;
		if (!ClearRun(x, z, hdg, dist, T)) continue;
		if (!RoomAt(x, z, T.L)) continue;
		TrafficAdd o;
		o.type = type;
		o.x = x;
		o.z = z;
		o.hdg = hdg;
		o.path = {{x, z}, {x + std::sin(hdg * kRad) * dist, z - std::cos(hdg * kRad) * dist}};
		TrafficShip& s = Add(o);
		s.route = "open water";
		return &s;
	}
	return nullptr;
}

bool Traffic::RoomAt(double x, double z, double L) const
{
	for (const auto& s : ships)
		if (std::hypot(s->x - x, s->z - z) < std::max(800.0, 4 * std::max(L, s->T->L))) return false;
	return true;
}

bool Traffic::ClearRun(double x, double z, double hdg, double dist, const TrafficType& T) const
{
	const double sx = std::sin(hdg * kRad), sz = -std::cos(hdg * kRad);
	for (double d = 0; d <= dist; d += 250)
	{
		const double px = x + sx * d, pz = z + sz * d;
		if (!env.isClear(px, pz, std::max(60.0, T.B * 4))) return false;
		if (env.depth && env.depth(px, pz) < T.draft + 3) return false;
	}
	return true;
}

void Traffic::Update(double dt, const Pt* focus, const std::vector<TrafficTarget>& others)
{
	time += dt;
	// Fill the sea, and keep it filled.
	if (focus && count > 0)
	{
		spawnT -= dt;
		if (!seeded)
		{
			// A few tries a frame, so filling the sea never stalls a frame.
			seedTries += 3;
			for (int i = 0; i < 3 && static_cast<int>(ships.size()) < count; i++) Spawn(focus->x, focus->z, kSeedMin, kBubble);
			if (static_cast<int>(ships.size()) >= count || seedTries >= count * 4)
			{
				seeded = true;
				seedTries = 0;
			}
		}
		else if (spawnT <= 0)
		{
			spawnT = 2;
			if (static_cast<int>(ships.size()) < count) Spawn(focus->x, focus->z, kSpawnMin, kBubble);
		}
	}
	for (int i = static_cast<int>(ships.size()) - 1; i >= 0; i--)
	{
		TrafficShip& s = *ships[i];
		const double d = focus ? std::hypot(s.x - focus->x, s.z - focus->z) : 0;
		// Gone: far astern of you, or in port out of your sight, or too many.
		if (d > kDespawn || (s.done && d > 1500) || (static_cast<int>(ships.size()) > count && d > kSpawnMin))
		{
			ships.erase(ships.begin() + i);
			continue;
		}
		s.think -= dt;
		if (s.think <= 0)
		{
			s.think += 1;
			Decide(s, others);
		}
		Move(s, dt);
	}
	Separate();
}

/** Fail-safe: two hulls touching are pushed apart and both stop a while. */
void Traffic::Separate()
{
	for (size_t i = 0; i < ships.size(); i++)
	{
		TrafficShip& a = *ships[i];
		for (size_t j = i + 1; j < ships.size(); j++)
		{
			TrafficShip& b = *ships[j];
			const double reach = (a.T->L + b.T->L) / 2;
			const double dx = b.x - a.x, dz = b.z - a.z;
			if (dx > reach || dx < -reach || dz > reach || dz < -reach) continue;
			const double gap = CapsuleGap(Hull(a), Hull(b));
			if (gap >= 0) continue;
			double d = std::hypot(dx, dz);
			if (d == 0) d = 1;
			const double push = -gap / 2 + 0.5;
			a.x -= (dx / d) * push;
			a.z -= (dz / d) * push;
			b.x += (dx / d) * push;
			b.z += (dz / d) * push;
			Struck(a, b.id, b.name);
			Struck(b, a.id, a.name);
		}
	}
}

/** Helm and engine answering their orders, then the ship moves. */
void Traffic::Move(TrafficShip& s, double dt)
{
	const TrafficType& T = *s.T;
	if (s.contact > 0)
	{
		s.contact -= dt;
		s.cmdSpeed = 0;
	}
	// Speed: slow to gain, a little quicker to lose.
	const double dv = s.cmdSpeed - s.speed;
	const double brake = s.cmdSpeed < s.speed * 0.4 ? 3 : 1.5;  // ordered right down: full astern
	s.speed += std::max(-T.acc * brake * dt, std::min(T.acc * dt, dv));
	// Rate of turn: a P loop on heading, the rate lagging behind.
	const double maxRot = std::min(12.0, (std::max(s.speed, 1.5) / (T.turnR * T.L)) / kRad);
	const double Tr = std::min(std::max(T.L / 40, 1.0), 8.0);
	const double err = AngleTo(s.cmdHdg, s.heading);
	const double want = std::max(-maxRot, std::min(maxRot, (err * 0.8) / Tr));
	s.rot += (want - s.rot) * std::min(1.0, dt / Tr);
	s.heading = std::fmod(s.heading + s.rot * dt + 360, 360.0);
	SetVelocity(s);
	s.x += s.vx * dt;
	s.z += s.vz * dt;
}

/** Where the lane wants her: a course to steer and a speed. */
Traffic::Nav Traffic::Navigate(TrafficShip& s)
{
	if (s.path.empty()) return {s.cmdHdg, s.cmdHdg, s.cruise};
	const std::vector<Pt>& p = s.path;
	const int n = static_cast<int>(p.size());
	// Wheel over early enough to come round onto the next leg.
	while (s.leg < n)
	{
		const Pt& a = p[s.leg - 1];
		const Pt& b = p[s.leg];
		const double len = std::hypot(b.x - a.x, b.z - a.z);
		const double ux = (b.x - a.x) / len, uz = (b.z - a.z) / len;
		const double along = (s.x - a.x) * ux + (s.z - a.z) * uz;
		double lead = 30;
		if (s.leg + 1 < n)
		{
			const Pt& c = p[s.leg + 1];
			const double turn = std::fabs(AngleTo(BearingOf(c.x - b.x, c.z - b.z), BearingOf(ux, uz)));
			lead = std::max(30.0, s.T->turnR * s.T->L * std::tan(std::min(turn, 120.0) * kRad * 0.5));
		}
		if (along < len - lead) break;
		s.leg++;
	}
	if (s.leg >= n)
	{
		s.done = true;
		return {s.heading, s.heading, 0};
	}
	const Pt& a = p[s.leg - 1];
	const Pt& b = p[s.leg];
	const double len = std::hypot(b.x - a.x, b.z - a.z);
	const double ux = (b.x - a.x) / len, uz = (b.z - a.z) / len;
	// Line of sight: steer for a point some way ahead on the leg.
	const double along = (s.x - a.x) * ux + (s.z - a.z) * uz;
	const double cross = (s.x - a.x) * -uz + (s.z - a.z) * ux;  // + to starboard of the track
	const bool narrow = s.narrow != Narrow::Open;
	const double ahead = narrow ? std::max(1.5 * s.T->L, 200.0) : std::max(4 * s.T->L, 400.0);
	const double cut = narrow ? 50 : 30;
	const double legHdg = BearingOf(ux, uz);
	const double back = std::max(-cut, std::min(cut, std::atan2(cross, ahead) / kRad));
	double speed = s.cruise;
	// Harbour speed in the channel, and slowing for the end of the lane.
	if (InChannelLeg(s)) speed = std::min(speed, 10 * kKnot);
	if (s.leg == n - 1 && s.T->L > 60) speed = std::min(speed, std::max(3 * kKnot, (len - along) / 120));
	return {std::fmod(legHdg - back + 360, 360.0), legHdg, speed};
}

bool Traffic::InChannelLeg(const TrafficShip& s) const
{
	if (!s.channelLegs) return false;
	const int leg = s.leg - 1;
	return leg >= s.channelFrom && leg < s.channelFrom + s.channelLegs;
}

void Traffic::BuildTargets(const TrafficShip& s, const std::vector<TrafficTarget>& others)
{
	targets.clear();
	for (const auto& o : ships)
	{
		if (o.get() == &s) continue;
		targets.push_back({o->id, {o->x, o->z, o->vx, o->vz, o->heading, o->status}, o->T->L, o->T->B, o->name});
	}
	targets.insert(targets.end(), others.begin(), others.end());
}

/** Once a second: the lane, then the rules. */
void Traffic::Decide(TrafficShip& s, const std::vector<TrafficTarget>& others)
{
	// Narrow water. Tight: a channel with land close by, no room to turn
	// away. Channel: a ship in the outer channel: only small alterations.
	const bool area = InChannelLeg(s) || InChannel(routes, s.x, s.z, 1500);
	s.narrow = area && !env.isClear(s.x, s.z, 2000) ? Narrow::Tight : area && s.T->L >= 80 ? Narrow::Channel : Narrow::Open;
	Nav nav = Navigate(s);
	// Restricted visibility (fog, heavy rain): under two miles.
	const double vis = env.visibility ? env.visibility(s.x, s.z) : 1e30;
	s.vis = vis;
	if (vis < kPoorVis)
	{
		// Rules 6, 19(b): a safe speed for the visibility, but enough to steer.
		const double safe = std::max(s.cruise * std::max(vis / kPoorVis, 0.4), (s.T->L >= 80 ? 6 : 4) * kKnot);
		nav.speed = std::min(nav.speed, safe);
		FogSignal(s);
	}
	if (s.done)
	{
		s.cmdSpeed = 0;
		s.avoid.on = false;
		return;
	}
	if (s.ignoreRules)
	{
		s.cmdHdg = nav.hdg;
		s.cmdSpeed = nav.speed;
		return;
	}
	const bool big = s.T->L >= 80;
	const double scan = big ? 9000 : 4000;
	const double horizon = big ? 12 * 60 : 3 * 60;  // act this long before the CPA
	const double emergency = big ? 4 * 60 : 45;     // Rule 17(b)
	// Risk judged on the lane course and speed.
	const Mover own{s.x, s.z, std::sin(nav.hdg * kRad) * nav.speed, -std::cos(nav.hdg * kRad) * nav.speed, s.heading, s.status};

	Item giveWay{}, standOn{};
	bool bGiveWay = false, bStandOn = false;
	BuildTargets(s, others);
	for (size_t i = 0; i < targets.size(); i++)
	{
		const TrafficTarget& t = targets[i];
		const double dx = t.m.x - s.x, dz = t.m.z - s.z;
		if (std::fabs(dx) > scan || std::fabs(dz) > scan) continue;
		const Encounter e = EncounterOf(own, t.m);
		const double dSafe = DSafe(s, t);
		if (!(e.cpa < dSafe && e.tcpa > 0 && e.tcpa < horizon))
		{
			if (e.tcpa < 0 && e.range > dSafe) s.roles.erase(t.id);  // past and clear
			continue;
		}
		// The situation, as first seen, holds until she is past and clear.
		auto found = s.roles.find(t.id);
		if (found == s.roles.end())
		{
			TrafficSituation sit{e.kind, e.role};
			// Rule 19: not in sight in restricted visibility, nobody stands on.
			if (vis < kPoorVis && e.range > vis) sit = {EncounterKind::Fog, EncounterRole::Both};
			// Rule 9: a small boat must not impede a ship in a narrow channel.
			else if (s.T->L < 40 && t.L > 80 && t.m.status == NavStatus::Power && InChannel(routes, t.m.x, t.m.z, 1500))
				sit = {EncounterKind::Channel, EncounterRole::GiveWay};
			else if (s.T->L > 80 && t.L < 40 && s.status == NavStatus::Power && s.narrow != Narrow::Open && e.kind != EncounterKind::Status)
				sit = {EncounterKind::Channel, EncounterRole::StandOn};
			found = s.roles.emplace(t.id, sit).first;
		}
		const Item item{i, e, dSafe, found->second};
		if (item.sit.role == EncounterRole::GiveWay || item.sit.role == EncounterRole::Both)
		{
			if (!bGiveWay || e.tcpa < giveWay.e.tcpa) giveWay = item;
			bGiveWay = true;
		}
		else
		{
			if (!bStandOn || e.tcpa < standOn.e.tcpa) standOn = item;
			bStandOn = true;
		}
	}

	if (bGiveWay) KeepClear(s, nav, giveWay, horizon);
	else if (s.avoid.on && (time < s.avoid.until || NotPast(s, nav)))
	{
		// Rule 8(d): hold the alteration until finally past and clear,
		// running parallel to the lane once far enough off it.
		const bool held = time - s.avoid.t0 > (s.T->L >= 80 ? 90 : 20);
		if (held && !s.avoid.lastResort && Clears(s, nav.legHdg, s.avoid.speed, horizon)) s.avoid.hdg = nav.legHdg;
	}
	else
	{
		s.avoid.on = false;
		s.cmdHdg = nav.hdg;
		s.cmdSpeed = nav.speed;
	}

	if (bStandOn && !bGiveWay) StandOn(s, standOn, emergency);
	if (s.avoid.on)
	{
		s.cmdHdg = s.avoid.hdg;
		s.cmdSpeed = s.avoid.speed;
	}
	Guard(s, nav);
}

/** Is the next minute and a half on the ordered heading clear of the land? */
void Traffic::Guard(TrafficShip& s, const Nav& nav)
{
	if (RunClear(s, s.cmdHdg)) return;
	std::vector<double> tries = {nav.legHdg};
	for (int a = 10; a <= 90; a += 10)
	{
		tries.push_back(s.cmdHdg + a);
		tries.push_back(s.cmdHdg - a);
	}
	for (const double h : tries)
	{
		const double hdg = std::fmod(h + 360, 360.0);
		if (!RunClear(s, hdg)) continue;
		s.cmdHdg = hdg;
		if (s.avoid.on) s.avoid.hdg = hdg;
		return;
	}
	s.cmdSpeed = std::min(s.cmdSpeed, 0.6);
}

bool Traffic::RunClear(const TrafficShip& s, double hdg) const
{
	const double run = std::max({2 * s.T->L, s.speed * 90, 150.0});
	const double r = s.T->B / 2 + 10;
	const double sx = std::sin(hdg * kRad), sz = -std::cos(hdg * kRad);
	for (int i = 1; i <= 4; i++)
	{
		const double d = (run * i) / 4;
		if (!env.isClear(s.x + sx * d, s.z + sz * d, r)) return false;
	}
	return true;
}

/** Passing distance: open water, or a channel, where ships pass close. */
double Traffic::DSafe(const TrafficShip& s, const TrafficTarget& t) const
{
	if (s.narrow != Narrow::Open && InChannel(routes, t.m.x, t.m.z, 400)) return (s.T->B + t.B) / 2 + 40;
	return SafeDistance(s.T->L, t.L);
}

/**
 * Give way (Rules 8, 14, 15, 16): a bold alteration to starboard, early,
 * enough to pass safely; slowing too if that is not enough.
 */
void Traffic::KeepClear(TrafficShip& s, const Nav& nav, const Item& item, double horizon)
{
	const bool big = s.T->L >= 80;
	// Already altered and still good: hold it.
	if (s.avoid.on && Clears(s, s.avoid.hdg, s.avoid.speed, horizon))
	{
		s.avoid.until = std::max(s.avoid.until, time + 30);
		return;
	}
	const EncounterKind kind = item.sit.kind;
	const bool either = kind == EncounterKind::Overtaking || kind == EncounterKind::Status || kind == EncounterKind::Channel;
	// Which way she may turn (Rule 19(d) with the other not in sight).
	std::vector<int> sides = either ? std::vector<int>{1, -1} : std::vector<int>{1};
	if (kind == EncounterKind::Fog)
	{
		const double rel = item.e.rel;
		if (item.e.kind == EncounterKind::Overtaking) sides = {1, -1};
		else if (rel > 80 && rel < 180) sides = {-1};
		else sides = {1};
	}
	const int smallest = big ? 30 : 25;
	std::vector<int> alts;
	if (s.narrow == Narrow::Tight) alts.push_back(0);  // slow down on her own side of it
	else
	{
		std::vector<int> list;
		if (s.narrow != Narrow::Open) list = {5, 10, 20, 30, 40};
		else
			for (int a = smallest; a <= 90; a += 10) list.push_back(a);
		for (const int a : list)
			for (const int sg : sides) alts.push_back(sg * a);
	}
	// Altered from the lane's course (not from the steer back onto it).
	const double base = nav.legHdg;
	const bool narrow = s.narrow != Narrow::Open;
	const double openSteps[3] = {1, 0.6, 0.35};
	const double narrowSteps[3] = {0.6, 0.35, 0.15};
	for (int step = 0; step < 3; step++)
	{
		const double k = narrow ? narrowSteps[step] : openSteps[step];
		const double spd = std::max(nav.speed * k, std::min(nav.speed, narrow ? 0.6 : 1.5));
		for (const int a : alts)
		{
			const double hdg = a == 0 ? nav.hdg : std::fmod(base + a + 360, 360.0);
			if (a != 0 && !ClearAhead(s, hdg)) continue;
			if (!Clears(s, hdg, spd, horizon)) continue;
			Alter(s, hdg, spd, item, a);
			return;
		}
	}
	// Nothing clears everyone: hold her lane, or turn hard if there is
	// room, and take the way off her (Rule 8(e)).
	const double hard = std::fmod(base + 60 * sides[0] + 360, 360.0);
	const bool room = !narrow && ClearAhead(s, hard);
	const TrafficTarget& t = targets[item.t];
	const double sx = std::sin(nav.hdg * kRad), sz = -std::cos(nav.hdg * kRad);
	const double along = t.m.vx * sx + t.m.vz * sz;
	const bool still = std::hypot(t.m.vx, t.m.vz) < 0.5;
	const double follow = still ? 0 : along > 0 ? std::max(0.0, std::min(nav.speed, along - 0.3)) : std::min(nav.speed, 1.5);
	Alter(s, room ? hard : nav.hdg, room ? 0.6 : follow, item, room ? 60 * sides[0] : 0);
}

void Traffic::Alter(TrafficShip& s, double hdg, double speed, const Item& item, double alt)
{
	const bool turned = !s.avoid.on || std::fabs(AngleTo(hdg, s.avoid.hdg)) > 5;
	const TrafficTarget& t = targets[item.t];
	s.avoid = {true, hdg, speed, time + (s.T->L >= 80 ? 120 : 30), time, item.sit.kind, false, t.id};
	if (!turned) return;
	// Rule 34(a): in sight of one another, a ship altering course says so.
	if (item.e.range < std::min(4000.0, s.vis))
	{
		if (alt > 0) Signal(s, {1}, "one short blast: I am altering my course to starboard", t);
		else if (alt < 0) Signal(s, {1, 1}, "two short blasts: I am altering my course to port", t);
		if (speed < s.speed * 0.5 && s.T->L >= 80) Signal(s, {1, 1, 1}, "three short blasts: I am operating astern propulsion", t);
	}
}

/**
 * Stand on (Rule 17): keep course and speed. Five short blasts if the other
 * is not acting; if it is too late for her alone, act.
 */
void Traffic::StandOn(TrafficShip& s, const Item& item, double emergency)
{
	const TrafficTarget& t = targets[item.t];
	const Mover own{s.x, s.z, s.vx, s.vz, s.heading, s.status};
	const Encounter e = EncounterOf(own, t.m);
	if (e.tcpa <= 0) return;
	if (e.cpa < item.dSafe * 0.6 && e.tcpa < emergency * 1.5 && e.range < s.vis)
		Signal(s, {1, 1, 1, 1, 1}, "five short blasts: I doubt you are taking enough action to avoid collision", t, 120);
	if (e.cpa < item.dSafe * 0.4 && e.tcpa < emergency)
	{
		double turn = e.rel > 180 || e.rel < 22.5 ? 60 : -60;  // she's to port (or ahead): starboard
		if (s.narrow == Narrow::Tight) turn = 0;               // no room: take the way off her
		else if (s.narrow != Narrow::Open) turn /= 2;
		const double hdg = std::fmod(s.heading + turn + 360, 360.0);
		const double speed = std::min(s.speed, s.cruise * 0.3);
		if (!s.avoid.on || !s.avoid.lastResort)
		{
			const double order = turn != 0 && ClearAhead(s, hdg) ? hdg : s.heading;
			s.avoid = {true, order, speed, time + 60, time, EncounterKind::None, true, t.id};
			if (turn == 0) Signal(s, {1, 1, 1}, "three short blasts: I am operating astern propulsion", t);
			else if (turn > 0) Signal(s, {1}, "one short blast: I am altering my course to starboard", t);
			else Signal(s, {1, 1}, "two short blasts: I am altering my course to port", t);
		}
	}
}

/** Not yet past and clear of the ship she is keeping out of the way of. */
bool Traffic::NotPast(const TrafficShip& s, const Nav& nav) const
{
	const auto it = std::find_if(targets.begin(), targets.end(), [&](const TrafficTarget& o) { return o.id == s.avoid.id; });
	if (it == targets.end()) return false;
	const double rx = it->m.x - s.x, rz = it->m.z - s.z;
	if (std::hypot(rx, rz) < DSafe(s, *it)) return true;
	if (!s.avoid.lastResort && s.avoid.why == EncounterKind::Overtaking)
	{
		const double rel = std::fmod(BearingOf(rx, rz) - nav.legHdg + 360, 360.0);
		return !(rel > 112.5 && rel < 247.5);
	}
	return rx * (it->m.vx - s.vx) + rz * (it->m.vz - s.vz) < 0;
}

/** Would this course and speed pass everyone near at a safe distance? */
bool Traffic::Clears(const TrafficShip& s, double hdg, double speed, double horizon) const
{
	const double vx = std::sin(hdg * kRad) * speed, vz = -std::cos(hdg * kRad) * speed;
	for (const TrafficTarget& t : targets)
	{
		const double rx = t.m.x - s.x, rz = t.m.z - s.z;
		if (std::fabs(rx) > 9000 || std::fabs(rz) > 9000) continue;
		const double wx = t.m.vx - vx, wz = t.m.vz - vz;
		const double ww = wx * wx + wz * wz;
		const double tc = ww > 1e-6 ? -(rx * wx + rz * wz) / ww : 0;
		if (tc < 0 || tc > horizon * 1.5) continue;
		if (std::hypot(rx + wx * tc, rz + wz * tc) < DSafe(s, t)) return false;
	}
	return true;
}

/** Open, deep water ahead on this heading for a few minutes' run. */
bool Traffic::ClearAhead(const TrafficShip& s, double hdg) const
{
	const double run = std::max({1200.0, 6 * s.T->L, s.speed * 240});
	const double sx = std::sin(hdg * kRad), sz = -std::cos(hdg * kRad);
	for (int i = 1; i <= 5; i++)
	{
		const double d = (run * i) / 5;
		const double x = s.x + sx * d, z = s.z + sz * d;
		if (!env.isClear(x, z, std::max(40.0, s.T->B * 2))) return false;
		if (env.depth && env.depth(x, z) < s.T->draft + 2) return false;
	}
	return true;
}

/** Rule 35: sound signals in restricted visibility. */
void Traffic::FogSignal(TrafficShip& s)
{
	if (!s.fogStarted)
	{
		s.fogStarted = true;
		s.fogT = random() * 110;
	}
	s.fogT -= 1;  // Decide runs once a second
	if (s.fogT > 0) return;
	s.fogT = 105 + random() * 10;
	TrafficEvent e;
	e.kind = TrafficEvent::Kind::Fog;
	if (s.status != NavStatus::Power)
	{
		e.blasts = {5, 1, 1};
		e.text = "one prolonged and two short blasts (sailing, fishing, or not under command)";
	}
	else if (s.speed > 0.3)
	{
		e.blasts = {5};
		e.text = "one prolonged blast (a power-driven ship making way)";
	}
	else
	{
		e.blasts = {5, 5};
		e.text = "two prolonged blasts (under way but stopped)";
	}
	e.shipId = s.id;
	e.ship = s.name;
	e.label = s.T->label;
	e.x = s.x;
	e.z = s.z;
	e.L = s.T->L;
	events.push_back(std::move(e));
}

void Traffic::Signal(TrafficShip& s, std::vector<double> blasts, const char* text, const TrafficTarget& target, double every)
{
	const std::pair<int, std::string> key(target.id, text);
	const auto last = s.signals.find(key);
	if (last != s.signals.end() && time - last->second < every) return;
	s.signals[key] = time;
	TrafficEvent e;
	e.kind = TrafficEvent::Kind::Signal;
	e.shipId = s.id;
	e.ship = s.name;
	e.label = s.T->label;
	e.text = text;
	e.x = s.x;
	e.z = s.z;
	e.L = s.T->L;
	e.blasts = std::move(blasts);
	e.targetId = target.id;
	e.targetName = target.name;
	events.push_back(std::move(e));
}

void Traffic::Struck(TrafficShip& s, int byId, const std::string& byName)
{
	if (s.contact > 0)
	{
		s.contact = std::max(s.contact, 20.0);
		return;
	}
	s.contact = 45;
	s.speed = std::min(s.speed, 1.0);
	TrafficEvent e;
	e.kind = TrafficEvent::Kind::Contact;
	e.shipId = s.id;
	e.ship = s.name;
	e.label = s.T->label;
	e.x = s.x;
	e.z = s.z;
	e.L = s.T->L;
	e.targetId = byId;
	e.targetName = byName;
	events.push_back(std::move(e));
}

Segment Traffic::Hull(const TrafficShip& s)
{
	Segment out{};
	const double r = s.T->B / 2;
	const double h = s.T->L / 2 - r;
	const double sx = std::sin(s.heading * kRad) * h, sz = -std::cos(s.heading * kRad) * h;
	out.ax = s.x + sx;
	out.az = s.z + sz;
	out.bx = s.x - sx;
	out.bz = s.z - sz;
	out.r = r;
	out.minX = std::min(out.ax, out.bx) - r;
	out.maxX = std::max(out.ax, out.bx) + r;
	out.minZ = std::min(out.az, out.bz) - r;
	out.maxZ = std::max(out.az, out.bz) + r;
	return out;
}

double CollideTraffic(Vessel& v, Traffic& traffic, int boatId, const std::string& boatName)
{
	double impact = 0;
	std::vector<const Segment*> near(1);
	for (const auto& ship : traffic.ships)
	{
		TrafficShip& s = *ship;
		const double R = v.radius + s.T->L / 2;
		if (std::fabs(s.x - v.pos.x) > R || std::fabs(s.z - v.pos.z) > R) continue;
		const Segment cap = Traffic::Hull(s);
		near[0] = &cap;
		const double px = v.pos.x, pz = v.pos.z;
		const Vec3 vel0 = v.vel, om0 = v.omega;
		// Solved in her frame (she is moving), as if she could not be moved...
		v.vel.x -= s.vx;
		v.vel.z -= s.vz;
		const double hit = CollideShore(v, near);
		v.vel.x += s.vx;
		v.vel.z += s.vz;
		if (v.pos.x == px && v.pos.z == pz && hit == 0) continue;
		// ...then shared out by mass: a sportfisher gives, a tanker does not.
		const double mt = s.T->L * s.T->B * s.T->draft * 1025 * 0.65;
		const double k = mt / (mt + v.mass);
		const double dx = v.pos.x - px, dz = v.pos.z - pz;
		v.pos.x = px + dx * k;
		v.pos.z = pz + dz * k;
		s.x -= dx * (1 - k);
		s.z -= dz * (1 - k);
		v.vel = vel0 + (v.vel - vel0) * k;
		v.omega = om0 + (v.omega - om0) * k;
		if (hit > 0.2) traffic.Struck(s, boatId, boatName);
		impact = std::max(impact, hit);
	}
	return impact;
}
} // namespace ss
