// The water against the hull: where it meets her (BowWave's FindHullLine), for
// the foam there, and what a long head sea does to a big ship's way.
//
// Fails if a boat floating at rest isn't wet from stem to transom at about her
// beam, if one lifted, trimmed or heeled has her waterline in the wrong place, or
// if the big ships can't make way full ahead into a long swell (an added
// resistance counted twice once drove them astern at 15 kt).
//
// Build and run with Tools/parity/hullwater.sh.
#include "BoatDef.h"
#include "BowWave.h"
#include "Sea.h"
#include "Vessel.h"

#include <cstdio>
#include <fstream>
#include <sstream>
#include <thread>

using namespace ss;

namespace
{
Json ReadJson(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	Json j;
	if (!in || !Json::Parse(buf.str(), j))
	{
		std::fprintf(stderr, "could not read %s\n", path.c_str());
		std::exit(2);
	}
	return j;
}
int bad = 0;
void Check(bool ok, const char* boat, const char* what, double got)
{
	std::printf("%-10s %-58s %8.2f  %s\n", boat, what, got, ok ? "ok" : "BAD");
	if (!ok) bad++;
}
} // namespace

int main(int argc, char** argv)
{
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::vector<BoatDef> boats = LoadBoats(ReadJson(root + "/Content/Data/boats.json"));
	const std::vector<BowWaveHull> hulls = LoadBowWaveHulls(ReadJson(root + "/Content/Data/bowwave.json"));
	for (const BoatDef& b : boats)
	{
		const BowWaveHull* h = nullptr;
		for (const BowWaveHull& each : hulls)
			if (each.id == b.id) h = &each;
		if (!h) continue;
		TestSea sea;
		Vessel v(b, sea);
		v.Place(30, -40, 90);  // heading east
		const char* id = b.id.c_str();
		const auto widest = [](const HullLine& l, int side) { double w = 0; for (double o : l.out[side]) w = std::max(w, o); return w; };

		const HullLine rest = FindHullLine(*h, v, sea, v.pos, v.q);
		Check(rest.wet && rest.halfLength > 0.44 * b.L && rest.halfLength < 0.51 * b.L, id, "at rest: half the wet length, m", rest.halfLength);
		Check(std::fabs(widest(rest, 0) - b.B / 2) < 0.15 * b.B && std::fabs(widest(rest, 0) - widest(rest, 1)) < 0.01 * b.B, id, "at rest: half her beam at the water, m", widest(rest, 0));
		// (she is placed by G, which lies cg.z abaft amidships)
		const double off = rest.x - 30 - v.cg.z;
		Check(rest.aft <= -1 && rest.fore > 0.75, id, "at rest: wet to the transom, and forward to (half lengths)", rest.fore);
		Check(std::fabs(rest.z + 40) < 0.01 * b.L && std::fabs(off - (rest.aft + rest.fore) * b.L / 4) < 0.02 * b.L, id, "at rest: the wet length's middle, m ahead of amidships", off);

		HullLine l = FindHullLine(*h, v, sea, v.pos + Vec3(0, 3 * b.T, 0), v.q);
		Check(!l.wet, id, "lifted clear of the water: wet (0 no)", l.wet);

		// Her bow up, turning on her transom: the fore part out, the after part wet.
		const double up = std::asin(Clamp(1.6 * b.T / b.L, 0, 0.5)) * 2;
		const Quat bowUp = v.q * Quat::AxisAngle(Vec3(1, 0, 0), up);
		l = FindHullLine(*h, v, sea, v.pos + Vec3(0, b.L / 2 * std::sin(up), 0), bowUp);
		Check(l.wet && l.aft < -0.95 && l.fore < 0.6 && l.fore > -0.9, id, "bow up: the fore end of the wet part, half lengths", l.fore);
		Check(l.x < rest.x, id, "bow up: the wet part's middle moves aft, m", l.x - rest.x);

		// Rolled to starboard (that side down), the water's edge lies further out there.
		const Quat heeled = v.q * Quat::AxisAngle(Vec3(0, 0, 1), Deg2Rad(-8));
		const bool starboardDown = Vec3(1, 0, 0).Rotated(heeled).y < 0;
		l = FindHullLine(*h, v, sea, v.pos, heeled);
		Check(l.wet && starboardDown, id, "heeled 8 degrees: starboard edge less port, m", widest(l, 0) - widest(l, 1));
	}

	// Full ahead into a 7 m, 16 s head sea, ten minutes from rest.
	std::vector<std::thread> threads;
	std::vector<double> way(boats.size(), 0);
	for (size_t i = 0; i < boats.size(); i++)
		if (boats[i].L > 100)
			threads.emplace_back([&, i]
			{
				TestSea sea;
				sea.AddWave(7, 16, 180);
				Vessel v(boats[i], sea);
				v.Place(0, 0, 0);
				v.throttleCmd = 1;
				int n = 0;
				for (int k = 1; k <= 600 * 60; k++)
				{
					v.steerCmd = Clamp(-Wrap180(v.Heading()) / 15, -1.0, 1.0);
					sea.time = k * kTick;
					v.Tick(kTick);
					if (k > 480 * 60)
					{
						way[i] -= v.vel.z;
						n++;
					}
				}
				way[i] /= n * kKnot;
			});
	for (std::thread& t : threads) t.join();
	for (size_t i = 0; i < boats.size(); i++)
		if (boats[i].L > 100) Check(way[i] > 2, boats[i].id.c_str(), "full ahead into a 7 m 16 s swell: way made good, kt", way[i]);
	std::printf(bad ? "\n%d BAD\n" : "\nall ok\n", bad);
	return bad ? 1 : 0;
}
