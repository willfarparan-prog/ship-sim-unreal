// How each boat handles, in numbers: speeds for the telegraph, the turning
// circle, the crash stop, roll decay, and whether long time steps give the same
// answer. "old" is the browser sim's forces, "new" Hydro.h. Fails if anything
// blows up or a long step drifts from the 1/60 s run.
// Build and run with Tools/parity/handling.sh.
#include "BoatDef.h"
#include "Sea.h"
#include "Vessel.h"

#include <cstdio>
#include <fstream>
#include <sstream>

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

void Run(Vessel& v, TestSea& sea, double seconds, double dt = kTick)
{
	const int n = static_cast<int>(JsRound(seconds / dt));
	for (int i = 0; i < n; i++)
	{
		sea.time += dt;
		v.Tick(dt);
	}
}

double Settle(const BoatDef& boat, double lever)
{
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	v.throttleCmd = lever;
	Run(v, sea, boat.L > 100 ? 2400 : 600);
	return v.speed / kKnot;
}

void Turn(const BoatDef& boat, double& advance, double& tactical, double& knots)
{
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	v.throttleCmd = 1;
	Run(v, sea, boat.L > 100 ? 2400 : 600);
	const double x0 = v.pos.x, z0 = v.pos.z, h0 = v.Heading();
	v.steerCmd = 1;
	advance = tactical = 0;
	double turned = 0, last = h0;
	for (int i = 0; i < 60 * 900 && turned < 360; i++)
	{
		sea.time += kTick;
		v.steerCmd = 1;
		v.Tick(kTick);
		const double h = v.Heading();
		turned += std::fabs(Wrap180(h - last));
		last = h;
		if (advance == 0 && turned >= 90) advance = std::hypot(0.0, v.pos.z - z0);
		if (tactical == 0 && turned >= 180) tactical = std::fabs(v.pos.x - x0);
	}
	knots = v.speed / kKnot;
}

void Stop(const BoatDef& boat, double& metres, double& seconds, double& swung)
{
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	v.throttleCmd = 1;
	Run(v, sea, boat.L > 100 ? 2400 : 600);
	const double x0 = v.pos.x, z0 = v.pos.z, h0 = v.Heading();
	v.throttleCmd = -1;
	seconds = 0;
	while (v.speed > 0.1 && seconds < 1800)
	{
		Run(v, sea, 1);
		seconds += 1;
	}
	metres = std::hypot(v.pos.x - x0, v.pos.z - z0);
	swung = Wrap180(v.Heading() - h0);
}

// Heeled 10 degrees in still water and let go.
void Roll(const BoatDef& boat, double& period, double& settle)
{
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	Run(v, sea, 20);
	v.q = v.q * Quat::AxisAngle(Vec3(0, 0, 1), Deg2Rad(10));
	v.q.Normalize();
	double pitch = 0, roll = 0, was = 0, firstCross = -1, lastCross = -1, peak = 0;
	int crossings = 0;
	period = 0;
	settle = 0;
	v.Attitude(pitch, was);
	for (int i = 1; i <= 60 * 120; i++)
	{
		Run(v, sea, kTick);
		v.Attitude(pitch, roll);
		const double t = i * kTick;
		if ((roll < 0) != (was < 0))
		{
			if (firstCross < 0) firstCross = t;
			else crossings++;
			lastCross = t;
		}
		peak = std::fabs(roll);
		if (peak > 2) settle = t;
		was = roll;
	}
	if (crossings > 0) period = 2 * (lastCross - firstCross) / crossings;
}

struct End { double x, z, heading, worstRoll, worstPitch; bool finite, sane; };

// Hard turns, a head and a beam sea and a gale, stepped dt at a time.
End Rough(const BoatDef& boat, double dt, double nudge = 0)
{
	TestSea sea;
	sea.AddWave(2.5, 8, 180);
	sea.AddWave(1.5, 6, 260, 1);
	sea.windSpeed = 35 * kKnot;
	sea.windFrom = 40;
	Vessel v(boat, sea);
	v.Place(nudge, 0, 0);
	End out{0, 0, 0, 0, 0, true, true};
	double fastest = 0, spin = 0, height = 0;
	const int n = static_cast<int>(JsRound(120 / dt));
	for (int i = 0; i < n; i++)
	{
		const double t = i * dt;
		v.throttleCmd = t < 90 ? 1 : -1;
		v.steerCmd = t < 30 ? 0 : (t < 60 ? 1 : -1);
		sea.time = t + dt;
		v.Tick(dt);
		double pitch = 0, roll = 0;
		v.Attitude(pitch, roll);
		out.worstRoll = std::max(out.worstRoll, std::fabs(roll));
		out.worstPitch = std::max(out.worstPitch, std::fabs(pitch));
		out.finite = out.finite && std::isfinite(v.pos.x + v.pos.y + v.pos.z + roll + pitch + v.speed);
		// A sum that is blowing up shows as absurd speeds, spins or heights.
		fastest = std::max(fastest, std::fabs(v.speed) / v.vMax);
		spin = std::max(spin, v.omega.Length());
		height = std::max(height, std::fabs(v.pos.y));
	}
	// (A small boat tumbling in a capsize can spin hard; a sum blowing up goes far past this.)
	out.sane = fastest < 2 && spin < 15 && height < 30;
	if (!out.sane) std::printf("    speed %.1f x top, spin %.1f rad/s, height %.1f m\n", fastest, spin, height);
	out.x = v.pos.x;
	out.z = v.pos.z;
	out.heading = v.Heading();
	return out;
}
}

int main(int argc, char** argv)
{
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::vector<BoatDef> boats = LoadBoats(ReadJson(root + "/Content/Data/boats.json"));
	int failed = 0;
	for (const BoatDef& boat : boats)
	{
		std::printf("%s (L %.0f m)\n", boat.id.c_str(), boat.L);
		for (const bool classic : {true, false})
		{
			Vessel::classicHydro = classic;
			const char* name = classic ? "old" : "new";
			double advance, tactical, turnKnots, metres, seconds, swung, period, settle;
			Turn(boat, advance, tactical, turnKnots);
			Stop(boat, metres, seconds, swung);
			Roll(boat, period, settle);
			std::printf("  %s: knots at dead slow/slow/half/full/nav %.1f %.1f %.1f %.1f %.1f | turn: advance %.1f L, tactical %.1f L, slows to %.1f kt\n",
				name, Settle(boat, 0.12), Settle(boat, 0.25), Settle(boat, 0.45), Settle(boat, 0.7), Settle(boat, 1.0),
				advance / boat.L, tactical / boat.L, turnKnots);
			std::printf("       crash stop %.1f L in %.0f s, swinging %.0f deg | roll period %.1f s, under 2 deg after %.0f s\n",
				metres / boat.L, seconds, swung, period, settle);
		}
		// The same rough scenario on the old forces, for comparison.
		Vessel::classicHydro = true;
		const End before = Rough(boat, kTick);
		Vessel::classicHydro = false;
		std::printf("  rough, old forces: worst roll %.1f pitch %.1f deg\n", before.worstRoll, before.worstPitch);
		// Long steps (new forces) must land where the short ones do.
		const End base = Rough(boat, kTick);
		// A boat tumbling in a capsize is chaotic: moved a thousandth of a
		// millimetre at the start it ends somewhere else. Allow that much.
		const End nudged = Rough(boat, kTick, 1e-6);
		const double chaos = std::hypot(nudged.x - base.x, nudged.z - base.z);
		std::printf("  moved 0.001 mm at the start, ends %.1f m away\n", chaos);
		for (const double dt : {kTick, 0.05, 0.1, 0.5, 2.0})
		{
			const End e = Rough(boat, dt);
			const double off = std::hypot(e.x - base.x, e.z - base.z);
			// (A capsize is the sea's doing, not the sums': it is reported, not failed.)
			const bool ok = e.finite && e.sane && off < std::max(1.0, 2 * chaos);
			if (!ok) failed++;
			std::printf("  step %5.3f s: %s, worst roll %4.1f pitch %4.1f deg, ends %.1f m from the 1/60 run\n",
				dt, ok ? "ok" : "FAIL", e.worstRoll, e.worstPitch, off);
		}
	}
	std::printf(failed ? "\n%d FAILED\n" : "\nall stable\n", failed);
	return failed ? 1 : 0;
}
