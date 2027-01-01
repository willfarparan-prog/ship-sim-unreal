// The finer bow wave the game draws and the spray it throws (SimCore/BowWave's
// skin and Throw): how high each boat's bow wave stands at full ahead in a calm,
// that the skin holds together in any sea, that the spray off a bow grows with
// the sea, and what it costs. Build and run with Tools/parity/bowspray.sh.
#include "BoatDef.h"
#include "BowWave.h"
#include "Spray.h"
#include "Vessel.h"
#include "WaveSea.h"

#include <atomic>
#include <cstdio>
#include <ctime>
#include <fstream>
#include <sstream>
#include <thread>

using namespace ss;

/** This thread's own processor time (ms): what else is running doesn't count. */
static double Clock()
{
	timespec t;
	clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t);
	return t.tv_sec * 1e3 + t.tv_nsec * 1e-6;
}

static Json ReadJson(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	Json j;
	Json::Parse(buf.str(), j);
	return j;
}

struct Result
{
	double kt = 0, high = 0, amount = 0, drops = 0, lumps = 0, flung = 0, peak = 0, ms = 0;
	int bad = 0;
};

/** Full ahead into the sea, starting at her service speed (m/s): 12 s to settle, then half a minute measured. */
static Result Run(const BoatDef& def, const BowWaveHull& hull, int preset, double speed)
{
	Result out;
	WaveSea sea;
	const SeaState& st = kSeaPresets[preset];
	sea.windKts = st.windKts;
	sea.heightScale = preset < 0 ? 0 : st.heightScale;
	sea.choppiness = st.choppiness;
	sea.swellHeight = st.swellHeight;
	sea.swellPeriod = st.swellPeriod;
	sea.Build();
	Vessel v(def, sea);
	v.Place(0, 0, sea.windFrom);
	const double head = Deg2Rad(sea.windFrom);
	v.vel = Vec3(std::sin(head) * speed, 0, -std::cos(head) * speed);
	Spray spray;
	BowWave wave(hull);
	wave.spray = &spray;
	int frames = 0;
	double cost = 0;
	for (int i = 1; i <= 42 * 60; i++)
	{
		sea.time = i * kTick;
		v.throttleCmd = speed > 0 ? 1 : 0;
		v.Tick(kTick);
		if (i % 2) continue;  // 30 frames a second
		const double t0 = Clock();
		wave.Update(v, 2 * kTick, sea);
		cost += Clock() - t0;
		spray.Update(2 * kTick);
		if (i < 12 * 60) continue;
		frames++;
		double high = 0;
		if (wave.visible)
			for (int k = 0; k < BowWave::kSkin; k++)
			{
				const float x = wave.skinPos[k * 3], y = wave.skinPos[k * 3 + 1], z = wave.skinPos[k * 3 + 2];
				const float n = wave.skinNormal[k * 3] + wave.skinNormal[k * 3 + 1] + wave.skinNormal[k * 3 + 2];
				const bool near = std::hypot(x - v.pos.x, z - v.pos.z) < def.L * 1.2 + 10 && std::abs(y) < 40;
				if (!std::isfinite(x + y + z + n + wave.skinFoam[k] + wave.skinChurn[k] + wave.skinBody[k]) || !near) out.bad++;
				if (wave.skinBody[k] > 0.5f || wave.skinFoam[k] > 0.5f) high = std::max(high, y - (preset ? sea.SampleHeight(x, z) : 0));
				if (preset > 0 && k % 7) k += 6;  // (the sea is slow to ask: a seventh of them will do)
			}
		out.high += high;
		out.amount += wave.breaker.amount;
		double lumps = 0;
		for (const Drop& d : spray.Drops())
		{
			if (!std::isfinite(d.x + d.y + d.z)) out.bad++;
			lumps += d.kind == 2;
			out.flung = std::max(out.flung, d.y - d.floorY);
		}
		out.lumps += lumps;
		out.drops += spray.Drops().size();
		out.peak = std::max(out.peak, static_cast<double>(spray.Drops().size()));
	}
	out.kt = v.speed / kKnot;
	out.high /= frames;
	out.amount /= frames;
	out.drops /= frames;
	out.lumps /= frames;
	out.ms = cost / (42 * 30);
	return out;
}

int main(int argc, char** argv)
{
	const std::string data = std::string(argc > 1 ? argv[1] : ".") + "/Content/Data/";
	const std::vector<BoatDef> boats = LoadBoats(ReadJson(data + "boats.json"));
	const std::vector<BowWaveHull> hulls = LoadBowWaveHulls(ReadJson(data + "bowwave.json"));
	// Calm, moderate, rough, storm; and stopped in a calm.
	std::vector<Result> all(boats.size() * 5);
	const auto service = [](const std::string& id) { return id == "speedboat" ? 30.0 : id == "tug" ? 6.0 : id == "tanker" ? 7.2 : id == "container" ? 9.8 : 8.7; };
	std::vector<std::thread> jobs;
	std::atomic<size_t> next{0};
	for (unsigned w = 0; w < std::max(2u, std::thread::hardware_concurrency() - 2); w++)
		jobs.emplace_back([&] {
			for (size_t j; (j = next++) < all.size();)
			{
				const BoatDef& def = boats[j / 5];
				const int p = static_cast<int>(j % 5);
				for (const BowWaveHull& h : hulls)
					if (h.id == def.id) all[j] = Run(def, h, p % 4, p < 4 ? service(def.id) : 0);
			}
		});
	for (std::thread& t : jobs) t.join();
	int failures = 0;
	const auto check = [&](bool ok, const char* id, const char* what) {
		if (!ok)
		{
			std::printf("  FAIL %s: %s\n", id, what);
			failures++;
		}
	};
	const char* names[5] = {"calm", "moderate", "rough", "storm", "stopped"};
	for (size_t b = 0; b < boats.size(); b++)
	{
		const char* id = boats[b].id.c_str();
		for (int p = 0; p < 5; p++)
		{
			const Result& r = all[b * 5 + p];
			std::printf("%-10s %-9s %5.1f kt  stands %4.2f m  breaking %.2f  in the air %5.0f (%4.0f lumps, %5.0f at most), up to %4.1f m  %.3f ms a frame\n", id, names[p], r.kt,
				r.high, r.amount, r.drops, r.lumps, r.peak, r.flung, r.ms);
			check(r.bad == 0, id, "a corner or a drop is not where it can be");
			check(r.ms < 1.0, id, "costs too much");
		}
		const Result *r = &all[b * 5], &still = all[b * 5 + 4];
		const double U = r[0].kt * kKnot, stagnation = U * U / (2 * 9.81);
		// A steady wave cannot stand higher than U^2 / 2g; one that shows at all is a hand high.
		check(r[0].high > 0.1 && r[0].high < 0.95 * stagnation + 0.3, id, "the bow wave's height in a calm");
		check(still.high < 0.1 && still.drops < 1, id, "a bow wave or spray with no way on");
		// (A planing boat flings sheets off her sides all the time, faster in a calm: for her it is the bursts that grow.)
		const bool planes = boats[b].physics.planing != 0;
		check(planes ? r[2].peak > 1.5 * r[0].peak : r[2].drops > 1.3 * r[0].drops, id, "a rough sea should throw more spray than a calm");
		check(r[2].flung > r[0].flung, id, "a rough sea should throw it higher than a calm");
	}
	std::printf(failures ? "%d bow-spray checks failed\n" : "all bow-spray checks passed\n", failures);
	return failures ? 1 : 0;
}
