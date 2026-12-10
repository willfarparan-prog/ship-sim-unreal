// Sails every boat at its starting spot on the game's sea with the real
// coast and depths, headless: nothing should blow up, and it shows what the
// physics costs. Build and run with Tools/parity/smoke.sh.
#include "BoatDef.h"
#include "Collision.h"
#include "Vessel.h"
#include "WaveSea.h"
#include "World.h"

#include <chrono>
#include <cstdio>
#include <fstream>
#include <memory>
#include <sstream>

using namespace ss;

static std::string ReadFile(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	return buf.str();
}

int main(int argc, char** argv)
{
	const std::string data = std::string(argc > 1 ? argv[1] : ".") + "/Content/Data/";
	Json jb, jw, jd;
	Json::Parse(ReadFile(data + "boats.json"), jb);
	Json::Parse(ReadFile(data + "world.json"), jw);
	Json::Parse(ReadFile(data + "bathy.json"), jd);
	const std::string bin = ReadFile(data + "bathy.bin");
	World world;
	world.Load(jw, jd, reinterpret_cast<const unsigned char*>(bin.data()), bin.size());
	const std::vector<BoatDef> boats = LoadBoats(jb);

	int bad = 0;
	for (int preset = 0; preset < kSeaStates; preset++)
	{
		WaveSea sea;
		sea.world = &world;
		const SeaState& st = kSeaPresets[preset];
		sea.windKts = st.windKts;
		sea.heightScale = st.heightScale;
		sea.choppiness = st.choppiness;
		sea.swellHeight = st.swellHeight;
		sea.swellPeriod = st.swellPeriod;
		sea.Build();
		std::printf("%s: Hs %.1f m\n", st.name, sea.SignificantHeight());
		for (const BoatDef& def : boats)
		{
			Vessel v(def, sea);
			double x = def.spawnX, z = def.spawnZ;
			world.ClearWater(x, z, def.L);
			sea.time = 0;
			const double shelter = sea.ShelterAt(x, z);
			sea.shelter = shelter;
			v.Place(x, z, def.spawnHeading);
			std::vector<const Segment*> near;
			double maxRoll = 0, maxPitch = 0, impact = 0;
			const auto t0 = std::chrono::steady_clock::now();
			const int seconds = 60;
			for (int i = 1; i <= seconds * 60; i++)
			{
				sea.time = i * kTick;
				v.throttleCmd = 0.4;
				v.Tick(kTick);
				world.ShoreNear(v.pos.x, v.pos.z, v.radius + 10, near);
				impact = std::max(impact, CollideShore(v, near));
				double pitch = 0, roll = 0;
				v.Attitude(pitch, roll);
				maxRoll = std::max(maxRoll, std::fabs(roll));
				maxPitch = std::max(maxPitch, std::fabs(pitch));
			}
			const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
			const bool ok = std::isfinite(v.pos.x + v.pos.y + v.pos.z) && std::fabs(v.pos.y) < 40 && maxRoll < 100;
			if (!ok) bad++;
			std::printf("  %-9s %s shelter %.2f depth %5.1f m  %5.1f kt  moved %4.0f m  roll %4.1f pitch %4.1f  hit %.1f m/s  %s  cost %.1f%% of a core  (%s)\n",
			            def.id.c_str(), ok ? "ok " : "BAD", shelter, v.shallow.depth, v.speed / kKnot, std::hypot(v.pos.x - x, v.pos.z - z), maxRoll, maxPitch, impact,
			            v.shallow.ground.touching ? "aground" : "afloat ", ms / (seconds * 10), world.ZoneAt(x, z).c_str());
		}
	}
	return bad ? 1 : 0;
}
