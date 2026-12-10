// Spray (SimCore/Spray.cpp): the drops each boat throws at speed in a seaway,
// and what it costs. Build and run with Tools/parity/spray.sh.
#include "BoatDef.h"
#include "Spray.h"
#include "Vessel.h"
#include "WaveSea.h"

#include <chrono>
#include <cstdio>
#include <fstream>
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
	Json jb;
	Json::Parse(ReadFile(data + "boats.json"), jb);
	const std::vector<BoatDef> boats = LoadBoats(jb);
	int bad = 0;
	for (int preset : {1, 2})
	{
		std::printf("%s\n", kSeaPresets[preset].name);
		for (const BoatDef& def : boats)
		{
			WaveSea sea;
			const SeaState& st = kSeaPresets[preset];
			sea.windKts = st.windKts;
			sea.heightScale = st.heightScale;
			sea.choppiness = st.choppiness;
			sea.swellHeight = st.swellHeight;
			sea.swellPeriod = st.swellPeriod;
			sea.Build();
			Vessel v(def, sea);
			v.Place(0, 0, 90);
			Spray spray;
			double peak = 0, sum = 0, cost = 0, maxY = 0, speedSum = 0;
			int frames = 0, slams = 0;
			for (int i = 1; i <= 90 * 60; i++)
			{
				sea.time = i * kTick;
				v.throttleCmd = 1.0;
				v.Tick(kTick);
				if (i % 2 == 0)  // 30 Hz is plenty for the test
				{
					const auto t0 = std::chrono::steady_clock::now();
					spray.Emit(v, 2 * kTick);
					spray.Update(2 * kTick);
					cost += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
					if (i > 30 * 60)
					{
						peak = std::max(peak, static_cast<double>(spray.Drops().size()));
						sum += spray.Drops().size();
						frames++;
						for (const Drop& d : spray.Drops())
						{
							maxY = std::max(maxY, d.y - sea.SampleHeight(d.x, d.z));
							if (!std::isfinite(d.x + d.y + d.z)) bad++;
						}
						if (spray.LastSlam().amount > 0) slams++;
					}
				}
				speedSum += 0;
			}
			(void)speedSum;
			std::printf("  %-9s %5.1f kt  drops %5.0f avg %5.0f peak, highest %4.1f m, slams %3d, emit+fly %.3f ms a frame\n", def.id.c_str(), v.speed / kKnot, frames ? sum / frames : 0.0,
			            peak, maxY, slams, cost / (90 * 30));
		}
	}
	return bad ? 1 : 0;
}
