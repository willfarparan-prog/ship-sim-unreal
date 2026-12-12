#include "NavAids.h"

#include "NavLights.h"
#include "SimJson.h"
#include "World.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
NavAid::Colour ColourNamed(const std::string& s, NavAid::Colour def)
{
	if (s == "red") return NavAid::Colour::Red;
	if (s == "green") return NavAid::Colour::Green;
	if (s == "yellow") return NavAid::Colour::Yellow;
	if (s == "safe") return NavAid::Colour::Safe;
	if (s == "white") return NavAid::Colour::White;
	return def;
}

LampColour LampOf(NavAid::Colour c)
{
	switch (c)
	{
	case NavAid::Colour::Red: return LampColour::Red;
	case NavAid::Colour::Green: return LampColour::Green;
	case NavAid::Colour::Yellow: return LampColour::Yellow;
	default: return LampColour::White;
	}
}

void ReadCharacter(const std::string& s, NavAid& m)
{
	m.group = 1;
	if (s == "F") m.flash = NavAid::Flash::Fixed;
	else if (s.rfind("VQ", 0) == 0) m.flash = NavAid::Flash::VeryQuick;
	else if (s.rfind("Q", 0) == 0) m.flash = NavAid::Flash::Quick;
	else if (s.rfind("Iso", 0) == 0) m.flash = NavAid::Flash::Iso;
	else if (s.rfind("Oc", 0) == 0) m.flash = NavAid::Flash::Occult;
	else if (s.rfind("Mo", 0) == 0) m.flash = NavAid::Flash::MorseA;
	else m.flash = NavAid::Flash::Flash;  // Fl, LFl, Al and the rest
	const size_t open = s.find('(');
	if (open != std::string::npos && m.flash == NavAid::Flash::Flash)
	{
		const int n = std::atoi(s.c_str() + open + 1);
		if (n > 1)
		{
			m.flash = NavAid::Flash::Group;
			m.group = std::min(n, 5);
		}
	}
}
} // namespace

int LoadNavAids(const Json& doc, const World& world, std::vector<NavAid>& marks, std::vector<NavRoute>& routes)
{
	marks.clear();
	routes.clear();
	int dropped = 0;
	for (const Json& j : doc["marks"].items)
	{
		NavAid m;
		m.x = j["x"].Num();
		m.z = j["z"].Num();
		const std::string kind = j["kind"].Str();
		m.kind = kind == "beacon" ? NavAid::Kind::Beacon : kind == "lighthouse" ? NavAid::Kind::Lighthouse : NavAid::Kind::Buoy;
		m.colour = ColourNamed(j["colour"].Str(), m.kind == NavAid::Kind::Lighthouse ? NavAid::Colour::White : NavAid::Colour::Yellow);
		m.lit = j["lit"].Truthy();
		if (m.lit)
		{
			ReadCharacter(j["light"].Str("Fl"), m);
			m.period = std::max(0.5, j["period"].Num(m.flash == NavAid::Flash::Quick ? 1 : m.flash == NavAid::Flash::MorseA ? 8 : 4));
			const NavAid::Colour body = m.colour == NavAid::Colour::Safe ? NavAid::Colour::White : m.colour;
			m.light = ColourNamed(j["lightColour"].Str(), body);
		}
		m.range = j["range"].Num(0);
		m.num = j["num"].Str();
		m.name = j["name"].Str();
		m.mock = j["src"].Str() == "mock";
		// A pile can stand at the water's edge, but nothing stands on land (the game's coastline is coarser than the chart's).
		if (m.kind != NavAid::Kind::Lighthouse && world.IsLand(m.x, m.z))
		{
			dropped++;
			continue;
		}
		marks.push_back(std::move(m));
	}
	for (const Json& j : doc["channels"].items)
	{
		NavRoute r;
		r.name = j["name"].Str();
		r.half = j["half"].Num(30);
		for (const Json& p : j["pts"].items)
		{
			r.pts.push_back(p.At(0).Num());
			r.pts.push_back(p.At(1).Num());
		}
		if (r.pts.size() >= 4) routes.push_back(std::move(r));
	}
	return dropped;
}

bool NavFlashing(const NavAid& m, int index, double time)
{
	if (!m.lit) return false;
	const double period = m.period;
	const double t = std::fmod(time + std::fmod(index * 1.37, period), period);
	switch (m.flash)
	{
	case NavAid::Flash::Fixed: return true;
	case NavAid::Flash::Iso: return t < period / 2;
	case NavAid::Flash::Occult: return t < period * 0.75;
	case NavAid::Flash::Quick: return std::fmod(t, 1.0) < 0.3;
	case NavAid::Flash::VeryQuick: return std::fmod(t, 0.5) < 0.18;
	case NavAid::Flash::MorseA: return t < 0.45 || (t >= 1.05 && t < 2.55);
	case NavAid::Flash::Group:
	{
		// 0.5 s flashes 1 s apart, then dark for the rest of the period.
		const double inGroup = std::fmod(t, 1.0);
		return t < m.group * 1.0 && inGroup < 0.5;
	}
	default:
		// Lighthouses' flashes last a little longer than a buoy's 0.4 s.
		return t < (m.kind == NavAid::Kind::Lighthouse ? 0.6 : 0.4);
	}
}

double NavRange(const NavAid& m)
{
	if (m.range > 0) return m.range * 1852;
	switch (m.kind)
	{
	case NavAid::Kind::Lighthouse: return 18 * 1852;
	case NavAid::Kind::Beacon: return 4 * 1852;
	default: return 3.5 * 1852;
	}
}

void NavGlow(const NavAid& m, const Vec3& lamp, const Vec3& eye, double night, double vis, std::vector<Glow>& out)
{
	const double on = BuoyNight(night, vis);
	if (on <= 0.05 || !m.lit) return;
	const double d = std::hypot(lamp.x - eye.x, lamp.z - eye.z);
	const double k = on * LightFade(d, NavRange(m), vis);
	if (k < 0.01) return;
	// Lighted buoys and beacons as the tutorial's buoys; lighthouses brighter and bigger.
	const bool big = m.kind == NavAid::Kind::Lighthouse;
	AddLampGlow(out, lamp, LampOf(m.light), 3 * k * (big ? 1.6 : 1.0), big ? 22.f : 11.f);
}
} // namespace ss
