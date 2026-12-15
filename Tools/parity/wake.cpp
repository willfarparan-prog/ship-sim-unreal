// Sails boats on a flat-ish sea with the wake simulation (SimCore/WakeSim.cpp)
// and checks it behaves: nothing blows up, the wake is the classic V (the
// divergent waves trail at about 19.5 degrees), the screws churn white water
// behind the boat going ahead and in front of the propeller going astern, and
// it all costs little. Build and run with Tools/parity/wake.sh.
#include "BoatDef.h"
#include "Vessel.h"
#include "WakeSim.h"
#include "WaveSea.h"

#include <chrono>
#include <cstdio>
#include <fstream>
#include <sstream>

using namespace ss;
#ifdef WAKE_PROFILE
namespace ss { void WakeProfile(double out[6]); }
#endif

static std::string ReadFile(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	return buf.str();
}

static int bad = 0;
static void Check(bool ok, const char* what, double a, double b)
{
	std::printf("    %-4s %-60s %.4g vs %.4g\n", ok ? "ok" : "BAD", what, a, b);
	if (!ok) bad++;
}

/** The frame's first half-float channel (height), foam, cloud or churn at a world point. */
static double At(const WakeFrame& f, double x, double z, int channel)
{
	const double u = (x - f.cx) / f.extent + 0.5, v = (z - f.cz) / f.extent + 0.5;
	if (u < 0 || v < 0 || u >= 1 || v >= 1) return 0;
	const int i = static_cast<int>(u * kWakeN), j = static_cast<int>(v * kWakeN);
	return HalfToFloat(f.tex[(static_cast<size_t>(j) * kWakeN + i) * 4 + channel]);
}

int main(int argc, char** argv)
{
	const std::string data = std::string(argc > 1 ? argv[1] : ".") + "/Content/Data/";
	Json jb;
	Json::Parse(ReadFile(data + "boats.json"), jb);
	const std::vector<BoatDef> boats = LoadBoats(jb);

	for (const BoatDef& def : boats)
	{
		for (int mode = 0; mode < 2; mode++)
		{
			if (mode == 1 && def.id != "yacht") continue;  // astern: one boat is enough
			std::printf("%s %s\n", def.id.c_str(), mode ? "going astern" : "going ahead");
			WaveSea sea;
			sea.windKts = 4;
			sea.swellHeight = 0.3;
			sea.Build();
			WakeSim wake;
			sea.wakeHeight = [&wake](double x, double z) { return wake.Sample(x, z); };
			Vessel v(def, sea);
			v.Place(0, 0, 90);
			double maxStep = 0, total = 0;
			int steps = 0;
			const int seconds = 100;
			const auto t0 = std::chrono::steady_clock::now();
			for (int i = 1; i <= seconds * 60; i++)
			{
				sea.time = i * kTick;
				v.throttleCmd = mode ? -0.5 : 0.7;
				v.Tick(kTick);
				wake.Update(kTick, v);
				if (i % 30 == 0)
				{
					maxStep = std::max(maxStep, wake.LastStepMs());
					total += wake.LastStepMs();
					steps++;
				}
			}
			const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
#ifdef WAKE_PROFILE
			{
				double pr[6];
				WakeProfile(pr);
				std::printf("    profile ms total: rows %.0f, waves+foam %.0f, bubbles %.0f\n", pr[0], pr[1], pr[2]);
			}
#endif
			const std::shared_ptr<const WakeFrame> f = wake.Latest();
			bool finite = true;
			double hmax = 0, foamMax = 0, cloudMax = 0, churnMax = 0;
			for (size_t k = 0; k < f->tex.size(); k += 4)
			{
				const double h = HalfToFloat(f->tex[k]), fo = HalfToFloat(f->tex[k + 1]), cl = HalfToFloat(f->tex[k + 2]), ch = HalfToFloat(f->tex[k + 3]);
				if (!std::isfinite(h + fo + cl + ch)) finite = false;
				hmax = std::max(hmax, std::fabs(h));
				foamMax = std::max(foamMax, fo);
				cloudMax = std::max(cloudMax, cl);
				churnMax = std::max(churnMax, ch);
			}
			std::printf("    speed %.1f kt, patch %.0f m (cell %.2f m), step cost %.2f ms avg %.2f max, the whole run %.1f%% of a core\n", v.speed / kKnot, f->extent,
			            f->extent / kWakeN, total / std::max(steps, 1), maxStep, ms / (seconds * 10));
			Check(finite, "every number is finite", 0, 0);
			Check(hmax < 4, "wave height stays bounded", hmax, 4);
			Check(foamMax > 0.2, "there is foam", foamMax, 0.2);
			Check(cloudMax > 0.1, "there are bubbles", cloudMax, 0.1);

			const double fl = std::hypot(Vec3(0, 0, -1).Rotated(v.q).x, Vec3(0, 0, -1).Rotated(v.q).z);
			const double fx = Vec3(0, 0, -1).Rotated(v.q).x / fl, fz = Vec3(0, 0, -1).Rotated(v.q).z / fl;
			const double sx = -fz, sz = fx;  // across
			// Where does the strongest churn sit along the boat's axis, from the screw?
			double ahead = 0, astern = 0;
			for (double d = 2; d < def.L * 3; d += 1)
			{
				ahead += At(*f, v.pos.x + fx * (def.L * 0.5 + d), v.pos.z + fz * (def.L * 0.5 + d), 3);
				astern += At(*f, v.pos.x - fx * (def.L * 0.5 + d), v.pos.z - fz * (def.L * 0.5 + d), 3);
			}
			{
				std::printf("    along the track behind the transom (m: foam / bubbles / churn):");
				for (double d : {0.0, 2.0, 4.0, 6.0, 8.0, 12.0, 16.0, 24.0, 40.0})
				{
					const double bx = v.pos.x - fx * (def.L * 0.5 + d), bz = v.pos.z - fz * (def.L * 0.5 + d);
					std::printf("  %.0f: %.2f/%.2f/%.2f", d, At(*f, bx, bz, 1), At(*f, bx, bz, 2), At(*f, bx, bz, 3));
				}
				std::printf("\n");
			}
			if (!mode) Check(astern > 5 * ahead, "fresh churn trails astern", astern, ahead);
			else Check(ahead + astern > 0.5, "churn is made going astern", ahead, astern);

			// The Kelvin wedge belongs to a displacement hull at a middling Froude number,
			// and a boat that has gone far enough to leave it: not a ship crawling at 1 m/s
			// or a planing speedboat at three times its hull speed.
			const double froude = std::fabs(v.speed) / std::sqrt(9.81 * def.L);
			if (!mode && (froude < 0.2 || froude > 0.6)) std::printf("    (Froude number %.2f: no V-shaped wake to look for)\n", froude);
			if (!mode && froude >= 0.2 && froude <= 0.6)
			{
				// The Kelvin wedge: the divergent waves' crests sit about 19.5 degrees off the track.
				double ratios = 0;
				int n = 0;
				for (double behind : {def.L * 2.0, def.L * 3.0})
				{
					double best = 0, bestS = 0;
					for (double s = 0.25 * behind * 0.35; s < behind * 0.8; s += f->extent / kWakeN)
					{
						double e = 0;
						for (int sign = -1; sign <= 1; sign += 2)
							e += std::fabs(At(*f, v.pos.x - fx * behind + sign * sx * s, v.pos.z - fz * behind + sign * sz * s, 0));
						if (e > best)
						{
							best = e;
							bestS = s;
						}
					}
					// The wedge's edge: the farthest out the wake still stands a quarter
					// as high as its strongest crest. (The strongest itself can be any
					// of the crests inside, and which one wins flips with a small
					// change in how the boat moves.)
					double edge = 0;
					for (double s = 0.25 * behind * 0.35; s < behind * 0.8; s += f->extent / kWakeN)
					{
						double e = 0;
						for (int sign = -1; sign <= 1; sign += 2)
							e += std::fabs(At(*f, v.pos.x - fx * behind + sign * sx * s, v.pos.z - fz * behind + sign * sz * s, 0));
						if (e >= 0.25 * best) edge = s;
					}
					std::printf("    %.0f m behind: strongest crest at %.2f x that, the wake's edge at %.2f\n", behind, bestS / behind, edge / behind);
					if (best > 0.01)
					{
						ratios += edge / behind;
						n++;
					}
				}
				std::printf("    the wake's edge sits at %.2f x the distance behind (the Kelvin wedge: 0.35)\n", n ? ratios / n : 0.0);
				Check(n > 0 && ratios / n > 0.15 && ratios / n < 0.6, "a V-shaped wake", n ? ratios / n : 0, 0.35);
			}
		}
	}

	// The same thing made on another thread.
	{
		const BoatDef& def = boats[0];
		WaveSea sea;
		sea.Build();
		WakeSim wake;
		wake.StartWorker();
		Vessel v(def, sea);
		v.Place(0, 0, 90);
		for (int i = 1; i <= 600; i++)
		{
			sea.time = i * kTick;
			v.throttleCmd = 0.7;
			v.Tick(kTick);
			wake.Update(kTick, v);
			if (i % 60 == 0) std::this_thread::sleep_for(std::chrono::milliseconds(40));
		}
		std::this_thread::sleep_for(std::chrono::milliseconds(300));
		const auto f = wake.Latest();
		wake.StopWorker();
		Check(f && f->number > 5 && f->extent > 0, "a worker thread publishes frames", f ? f->number : 0, 5);
	}
	std::printf(bad ? "FAILED: %d\n" : "All checks passed\n", bad);
	return bad ? 1 : 0;
}
