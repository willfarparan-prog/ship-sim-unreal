#include "NavLights.h"

#include "SimJson.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
// nav-glow.js LAMP.
constexpr double kLampRgb[4][3] = {{1, 0.97, 0.85}, {0.15, 1, 0.35}, {1, 0.12, 0.06}, {1, 0.78, 0.15}};
// Your boats' and the buoys' lamps burn three times over (GlowPoints.gain).
constexpr double kGain = 3;
constexpr int kMaxFleet = 64;

void Add(std::vector<Glow>& out, const Vec3& pos, LampColour colour, double k, float px)
{
	const double* c = kLampRgb[static_cast<int>(colour)];
	Glow g;
	g.pos = pos;
	g.r = c[0] * k;
	g.g = c[1] * k;
	g.b = c[2] * k;
	g.px = px;
	out.push_back(g);
}

LampColour ColourOf(const std::string& name)
{
	if (name == "green") return LampColour::Green;
	if (name == "red") return LampColour::Red;
	if (name == "yellow") return LampColour::Yellow;
	return LampColour::White;
}
LampArc ArcOf(const std::string& name)
{
	if (name == "starboard") return LampArc::Starboard;
	if (name == "port") return LampArc::Port;
	if (name == "stern") return LampArc::Stern;
	if (name == "allround") return LampArc::AllRound;
	return LampArc::Masthead;
}
} // namespace

void NavLightData::AddBoat(const std::string& id, const Json& lamps)
{
	std::vector<Lamp>& list = boats[id];
	list.clear();
	for (const Json& l : lamps.items)
		list.push_back({{l["x"].Num(), l["y"].Num(), l["z"].Num()}, ColourOf(l["colour"].Str()), ArcOf(l["arc"].Str())});
}

bool NavLightData::Load(const std::string& text)
{
	Json doc;
	if (!Json::Parse(text, doc)) return false;
	boats.clear();
	const Json& fleet = doc["boats"];
	for (size_t i = 0; i < fleet.Size() && i < fleet.keys.size(); i++) AddBoat(fleet.keys[i], fleet.At(i));
	const Json& ships = doc["traffic"];
	for (int t = 0; t < kTrafficTypeCount; t++)
	{
		const Json& from = ships[kTrafficTypes[t].id];
		if (from.IsNull()) return false;
		TrafficLightPlan& p = traffic[t];
		p = TrafficLightPlan();
		for (const Json& m : from["mast"].items) p.mast.push_back({m.At(0).Num(), m.At(1).Num()});
		p.sideX = from["side"].At(0).Num();
		p.sideY = from["side"].At(1).Num();
		p.sideZ = from["side"].At(2).Num();
		p.sternY = from["stern"].At(0).Num();
		p.sternZ = from["stern"].At(1).Num();
		for (const Json& r : from["round"].items) p.round.push_back({r.At(0).Num(), r.At(1).Num(), ColourOf(r.At(2).Str())});
	}
	return !boats.empty();
}

double LightFade(double d, double range, double vis)
{
	return std::min(1.0, std::max(0.0, 1.5 - d / range)) * std::exp((-2.3 * d) / std::max(vis, 1.0));
}

void FleetGlows(const std::vector<Lamp>& lamps, const Vec3& pos, const Quat& q, double length, bool anchored,
	const Vec3& eye, double night, double vis, std::vector<Glow>& out)
{
	if (night <= 0.02) return;
	const double d = std::hypot(pos.x - eye.x, pos.z - eye.z);
	const bool big = length > 50;
	// The eye's bearing from her bow (0 ahead, 90 on her starboard beam).
	const Vec3 c = (eye - pos).Rotated(q.Inverse());
	const double rel = Wrap360(Rad2Deg(std::atan2(c.x, -c.z)));
	int count = 0;
	for (const Lamp& l : lamps)
	{
		bool show;
		if (anchored) show = l.colour == LampColour::White;
		else if (l.arc == LampArc::AllRound) show = true;
		else if (l.arc == LampArc::Masthead) show = rel <= 112.5 || rel >= 247.5;
		else if (l.arc == LampArc::Starboard) show = rel <= 112.5;
		else if (l.arc == LampArc::Port) show = rel >= 247.5;
		else show = rel > 112.5 && rel < 247.5;
		if (!show) continue;
		const double range = l.arc == LampArc::Masthead ? (big ? 11000 : 3700) : (big ? 5500 : 3700);
		const double k = night * LightFade(d, range, vis);
		if (k < 0.01 || ++count > kMaxFleet) continue;
		Add(out, pos + l.pos.Rotated(q), l.colour, k * kGain, 11);
	}
}

void TrafficGlows(const TrafficLightPlan& plan, double x, double y, double z, double heading,
	const Vec3& eye, double night, double vis, std::vector<Glow>& out)
{
	const double dx = x - eye.x, dz = z - eye.z;
	const double d = std::hypot(dx, dz);
	if (night <= 0.02 || d > 12000) return;
	const double fade = night * std::min(1.0, 1.6 - d / 8000) * std::exp((-2.3 * d) / std::max(vis, 1.0));
	if (fade <= 0) return;
	const double rel = Wrap360(Rad2Deg(std::atan2(-dx, dz)) - heading);  // the eye's bearing from her bow
	const double s = std::sin(Deg2Rad(heading)), c = std::cos(Deg2Rad(heading));
	const auto put = [&](double lx, double ly, double lz, LampColour colour) {
		// Local (x starboard, z aft) to world.
		Add(out, Vec3(x + lx * c - lz * s, ly + y, z + lx * s + lz * c), colour, fade, 9);
	};
	const bool ahead = rel <= 112.5 || rel >= 247.5;
	if (ahead)
		for (const auto& m : plan.mast) put(0, m.y, m.z, LampColour::White);
	if (rel <= 112.5) put(plan.sideX, plan.sideY, plan.sideZ, LampColour::Green);
	if (rel >= 247.5) put(-plan.sideX, plan.sideY, plan.sideZ, LampColour::Red);
	if (!ahead) put(0, plan.sternY, plan.sternZ, LampColour::White);
	for (const auto& r : plan.round) put(0, r.y, r.z, r.colour);
}

void AddLampGlow(std::vector<Glow>& out, const Vec3& pos, LampColour colour, double k, float px) { Add(out, pos, colour, k, px); }

double BuoyNight(double night, double vis) { return std::max(night, vis < 1500 ? 0.6 : 0.0); }

// US buoy characters: Fl R 4s and Fl G 4s (0.4 s every 4 s), Fl Y 4s, and on the
// safe water mark Morse A, short-long, every 8 s. Each buoy keeps its own beat.
bool BuoyFlashing(const std::string& type, int index, double time)
{
	const bool safe = type == "safe";
	const double period = safe ? 8 : 4;
	const double phase = std::fmod(index * 1.37, period);
	const double t = std::fmod(time + phase, period);
	if (safe) return (t >= 0 && t < 0.45) || (t >= 1.05 && t < 2.55);
	return t >= 0 && t < 0.4;
}

void BuoyGlow(const std::string& type, const Vec3& lamp, const Vec3& eye, double night, double vis, std::vector<Glow>& out)
{
	const double on = BuoyNight(night, vis);
	if (on <= 0.05) return;
	const LampColour colour = type == "red" ? LampColour::Red : type == "green" ? LampColour::Green
		: type == "safe" ? LampColour::White : LampColour::Yellow;
	// Lighted buoys carry 3 to 4 miles on a clear night.
	const double k = on * LightFade(std::hypot(lamp.x - eye.x, lamp.z - eye.z), 6500, vis);
	if (k >= 0.01) Add(out, lamp, colour, k * kGain, 11);
}
} // namespace ss
