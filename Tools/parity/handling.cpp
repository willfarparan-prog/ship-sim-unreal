// How each boat handles, in numbers: speeds for the telegraph, the turning
// circle, the crash stop, her stability (GZ curve, GM) and natural periods, and
// whether long time steps give the same answer, and three sea-state scenarios
// (parametric roll, broaching, a beam sea). "old" is the browser sim's
// forces, "new" Hydro.h. Then a table of the new numbers against each boat's
// targets in Tools/parity/handling-targets.json.
//
// Fails if anything blows up, a long step drifts from the 1/60 s run, or a
// number leaves its target (unless that target is listed as known).
//
// Build and run with Tools/parity/handling.sh [options]:
//   --only <boat id>           one boat
//   --targets <file>           other targets
//   --telemetry <boat id> <turn|stop|rough|zigzag|param|broach|beam|lie|lieballast|headsea|flood|flood2> <file.csv>
//                              write one scenario's telemetry and stop
#include "BoatDef.h"
#include "Sea.h"
#include "Stability.h"
#include "Telemetry.h"
#include "Vessel.h"

#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <sstream>
#include <unistd.h>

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

/** boats.json, then the extra boats in Content/Data/Extra (as the game). */
std::vector<BoatDef> AllBoats(const std::string& root)
{
	std::vector<BoatDef> boats = LoadBoats(ReadJson(root + "/Content/Data/boats.json"));
	std::vector<std::string> extras;
	std::error_code ec;
	for (const auto& e : std::filesystem::directory_iterator(root + "/Content/Data/Extra", ec))
		if (e.path().extension() == ".json") extras.push_back(e.path().string());
	std::sort(extras.begin(), extras.end());
	for (const std::string& f : extras) boats.push_back(BoatDef::FromJson(ReadJson(f)["boat"]));
	return boats;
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

double Settle(const BoatDef& boat, double lever, double load = 1)
{
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	if (load < 1) v.SetLoad(load);
	v.throttleCmd = lever;
	Run(v, sea, boat.L > 100 ? 2400 : 600);
	return v.speed / kKnot;
}

// Full ahead, then hard over (to starboard) until she has turned a full
// circle. heel: the most she leans once she has turned 90 degrees, in the
// steady turn, degrees, + outward (to port); outward: whether she leans out.
void Turn(const BoatDef& boat, double& advance, double& tactical, double& knots, double& heel, double& radius, double& sog)
{
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	v.throttleCmd = 1;
	Run(v, sea, boat.L > 100 ? 2400 : 600);
	const double x0 = v.pos.x, z0 = v.pos.z, h0 = v.Heading();
	v.steerCmd = 1;
	advance = tactical = heel = 0;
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
		if (turned >= 90)
		{
			double pitch = 0, roll = 0;
			v.Attitude(pitch, roll);
			if (std::fabs(roll) > std::fabs(heel)) heel = -roll;
		}
	}
	knots = v.speed / kKnot;
	// The steady turn's radius: her speed over her rate of turn.
	radius = std::fabs(v.omega.y) > 1e-6 ? v.sog / std::fabs(v.omega.y) : 0;
	sog = v.sog;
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

// Pushed off her rest in still water and let go: heave (down a twentieth of
// her draught), pitch (1 degree bow down) or roll (10 degrees). The period from
// the zero crossings, the damping ratio from the first two swings, and when it
// stays under a fifth of the push. Period 0: she doesn't swing back past rest.
struct Swing { double period = 0, zeta = 0, settle = 0; };
enum class Axis { Heave, Pitch, Roll };
Swing Oscillate(const BoatDef& boat, Axis axis)
{
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	Run(v, sea, 30);
	const auto read = [&]
	{
		double pitch = 0, roll = 0;
		v.Attitude(pitch, roll);
		return axis == Axis::Heave ? v.pos.y : (axis == Axis::Pitch ? pitch : roll);
	};
	const double rest = read();
	double push = 0;
	if (axis == Axis::Heave)
	{
		push = 0.05 * boat.T;
		v.pos.y -= push;
	}
	else
	{
		push = axis == Axis::Pitch ? 1 : 10;
		const Vec3 about = axis == Axis::Pitch ? Vec3(1, 0, 0) : Vec3(0, 0, 1);
		v.q = v.q * Quat::AxisAngle(about, Deg2Rad(axis == Axis::Pitch ? -push : push));
		v.q.Normalize();
	}
	Swing out;
	double was = read() - rest, firstCross = -1, lastCross = -1, peak = 0;
	std::vector<double> peaks;
	int crossings = 0;
	for (int i = 1; i <= 60 * 120; i++)
	{
		Run(v, sea, kTick);
		const double x = read() - rest, t = i * kTick;
		if ((x < 0) != (was < 0))
		{
			if (firstCross < 0) firstCross = t;
			else crossings++;
			lastCross = t;
			peaks.push_back(peak);
			peak = 0;
		}
		peak = std::max(peak, std::fabs(x));
		if (std::fabs(x) > 0.2 * std::fabs(push)) out.settle = t;
		was = x;
	}
	if (crossings > 0) out.period = 2 * (lastCross - firstCross) / crossings;
	// Peaks one period apart: the first (the push itself) and the one after the second crossing.
	const double p0 = std::fabs(push), p2 = peaks.size() > 2 ? peaks[2] : 0;
	if (p2 > 0)
	{
		const double delta = std::log(p0 / p2);
		out.zeta = delta / std::sqrt(4 * kPi * kPi + delta * delta);
	}
	else out.zeta = 1;
	return out;
}

struct End { double x, z, heading, worstRoll, worstPitch; bool finite, sane; };

// Hard turns, a head and a beam sea and a gale, stepped dt at a time.
End Rough(const BoatDef& boat, double dt, double nudge = 0, std::ofstream* tape = nullptr, double power = 1, double helm = 1)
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
		v.throttleCmd = t < 90 ? power : -1;
		v.steerCmd = t < 30 ? 0 : (t < 60 ? helm : -helm);
		sea.time = t + dt;
		v.Tick(dt);
		if (tape) *tape << TelemetryRow(v, sea.time);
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
// The sea-state scenarios (A5): one boat on a steady heading (north) in a
// regular sea, its height, period and the way it runs (degrees, toward),
// at a steady throttle, the helm amidships or a helmsman holding the course.
struct Seaway { const char* boat; double height, period, toward, throttle, seconds, seedRoll; bool helmsman; };
// Parametric roll: the container ship slow ahead into a head sea as long as
// she is (8 m high, 11.9 s, about half her 23 s roll), rolled 2 degrees to
// start it. Broaching: the go-fast at dead slow (about 20 kt, twice the
// waves' speed) in a short steep sea 45 degrees off her stern, her helmsman
// holding the course (full helm 15 degrees off). Beam sea: the yacht stopped,
// a 3 m swell on her beam at her own roll period.
const std::map<std::string, Seaway> kSeaways = {
	{"param", {"container", 8, 11.9, 180, 0.12, 900, 2, true}},
	{"broach", {"speedboat", 1.5, 3, 45, 0.12, 180, 0, true}},
	{"beam", {"yacht", 3, 6.5, 90, 0, 300, 0, false}},
};
struct SeawayEnd { double worstRoll = 0, worstYaw = 0; };
SeawayEnd RunSeaway(const BoatDef& boat, const Seaway& s, std::ofstream* tape = nullptr)
{
	TestSea sea;
	sea.AddWave(s.height, s.period, s.toward);
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	if (s.seedRoll != 0) v.q = v.q * Quat::AxisAngle(Vec3(0, 0, 1), Deg2Rad(s.seedRoll));
	SeawayEnd out;
	const int n = static_cast<int>(JsRound(s.seconds / kTick));
	for (int i = 0; i < n; i++)
	{
		v.throttleCmd = s.throttle;
		v.steerCmd = s.helmsman ? Clamp(-Wrap180(v.Heading()) / 15, -1.0, 1.0) : 0;
		sea.time = (i + 1) * kTick;
		v.Tick(kTick);
		if (tape) *tape << TelemetryRow(v, sea.time);
		double pitch = 0, roll = 0;
		v.Attitude(pitch, roll);
		out.worstRoll = std::max(out.worstRoll, std::fabs(roll));
		out.worstYaw = std::max(out.worstYaw, std::fabs(Wrap180(v.Heading())));
	}
	return out;
}

// Lying stopped, engines off, in a steady wind on her starboard beam and no
// sea: how fast she drifts once she has settled to it (knots, over the last
// third), and how she comes to lie (the wind's angle off her bow, degrees).
struct Lie { double driftKn = 0, windOffBow = 0; };
Lie LieStopped(const BoatDef& boat, double load = 1, std::ofstream* tape = nullptr)
{
	TestSea sea;
	sea.windSpeed = 30 * kKnot;
	sea.windFrom = 90;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	if (load < 1) v.SetLoad(load);
	const double seconds = boat.L > 100 ? 900 : 300;
	const int n = static_cast<int>(JsRound(seconds / kTick));
	Vec3 from;
	for (int i = 0; i < n; i++)
	{
		sea.time = (i + 1) * kTick;
		v.Tick(kTick);
		if (tape) *tape << TelemetryRow(v, sea.time);
		if (i == 2 * n / 3) from = v.pos;
	}
	Lie out;
	out.driftKn = std::hypot(v.pos.x - from.x, v.pos.z - from.z) / (seconds / 3) / kKnot;
	out.windOffBow = std::fabs(Wrap180(sea.windFrom - v.Heading()));
	return out;
}

// Full ahead into a head sea, a helmsman holding her course: the speed she
// keeps (knots, the mean of the last quarter). Ships in a 3 m, 8 s sea; the
// small boats in 1.5 m, 5 s.
double HeadSea(const BoatDef& boat, std::ofstream* tape = nullptr)
{
	TestSea sea;
	const bool ship = boat.L > 100;
	sea.AddWave(ship ? 3 : 1.5, ship ? 8 : 5, 180);
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	v.throttleCmd = 1;
	const double seconds = ship ? 2400 : 600;
	const int n = static_cast<int>(JsRound(seconds / kTick));
	double sum = 0;
	int count = 0;
	for (int i = 0; i < n; i++)
	{
		v.steerCmd = Clamp(-Wrap180(v.Heading()) / 15, -1.0, 1.0);
		sea.time = (i + 1) * kTick;
		v.Tick(kTick);
		if (tape) *tape << TelemetryRow(v, sea.time);
		if (i >= 3 * n / 4)
		{
			sum += v.speed;
			count++;
		}
	}
	return sum / std::max(count, 1) / kKnot;
}

// Holed below the waterline in the room at midships (and with two, the one
// abaft it too), each hole 1% of her midship section, pumps going, in calm
// water: where she ends up after 20 minutes (ships) or 5 (the rest).
struct Holed { double tonnes = 0, list = 0, trim = 0, freeboard = 0; bool sunk = false; };
Holed Hole(const BoatDef& boat, int rooms, std::ofstream* tape = nullptr)
{
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	const int mid = v.flooding.RoomAt(0);
	for (int k = 0; k < rooms && mid + k < static_cast<int>(v.flooding.rooms.size()); k++)
	{
		const Flooding::Room& r = v.flooding.rooms[mid + k];
		v.flooding.Hole(Vec3(0.45 * boat.B, 0.3 * v.draft - v.cg.y, (r.zFore + r.zAft) / 2), 0.01 * boat.B * v.draft);
	}
	const double seconds = boat.L > 100 ? 1200 : 300;
	const int n = static_cast<int>(JsRound(seconds / kTick));
	for (int i = 0; i < n; i++)
	{
		sea.time = (i + 1) * kTick;
		v.Tick(kTick);
		if (tape) *tape << TelemetryRow(v, sea.time);
	}
	Holed out;
	double pitch = 0, roll = 0;
	v.Attitude(pitch, roll);
	out.tonnes = v.flooding.Tonnes();
	out.list = std::fabs(roll);
	out.trim = pitch;
	out.sunk = v.flooding.sunk;
	// The least freeboard left: her deck edge's height over the water, all round.
	out.freeboard = 1e30;
	for (const Vessel::Pillar& pl : v.pillars)
	{
		if (pl.house) continue;
		const Vec3 top = (pl.r + Vec3(0, pl.len, 0)).Rotated(v.q) + v.pos;
		out.freeboard = std::min(out.freeboard, top.y - sea.SampleHeight(top.x, top.z));
	}
	return out;
}

// One scenario run for its telemetry, a row a tick.
bool Tape(const BoatDef& boat, const std::string& scenario, const std::string& file)
{
	std::ofstream out(file);
	if (!out) return false;
	out << TelemetryHeader();
	if (scenario == "rough")
	{
		Rough(boat, kTick, 0, &out);
		return true;
	}
	if (kSeaways.count(scenario))
	{
		RunSeaway(boat, kSeaways.at(scenario), &out);
		return true;
	}
	if (scenario == "lie" || scenario == "lieballast")
	{
		LieStopped(boat, scenario == "lie" ? 1 : 0, &out);
		return true;
	}
	if (scenario == "headsea")
	{
		HeadSea(boat, &out);
		return true;
	}
	if (scenario == "flood" || scenario == "flood2")
	{
		Hole(boat, scenario == "flood" ? 1 : 2, &out);
		return true;
	}
	TestSea sea;
	Vessel v(boat, sea);
	v.Place(0, 0, 0);
	v.throttleCmd = 1;
	// Up to speed first, unrecorded.
	Run(v, sea, boat.L > 100 ? 2400 : 600);
	const double t0 = sea.time, h0 = v.Heading();
	const double length = scenario == "turn" ? (boat.L > 100 ? 1200 : 240) : (scenario == "stop" ? (boat.L > 100 ? 900 : 120) : (boat.L > 100 ? 1500 : 300));
	double side = 1;
	for (int i = 0; i < static_cast<int>(length / kTick); i++)
	{
		const double t = sea.time - t0;
		if (scenario == "turn") v.steerCmd = t > 10 ? 1 : 0;
		else if (scenario == "stop") v.throttleCmd = t > 10 ? -1 : 1;
		else if (scenario == "zigzag")
		{
			// 20/20: helm 20 degrees one way until she has swung 20 off the course, then the other.
			const double off = Wrap180(v.Heading() - h0);
			if (side > 0 && off > 20) side = -1;
			if (side < 0 && off < -20) side = 1;
			v.steerCmd = t > 10 ? side * std::min(20 / boat.physics.maxSteer, 1.0) : 0;
		}
		else return false;
		sea.time += kTick;
		v.Tick(kTick);
		out << TelemetryRow(v, sea.time - t0);
	}
	return true;
}

using Metrics = std::map<std::string, double>;

const char* const kOrder[] = {"top_kn", "advance_L", "tactical_L", "turn_heel_deg", "stop_L", "roll_s", "heave_s", "pitch_s", "GM_m",
	"GZmax_deg", "vanish_deg", "area30", "area40", "area30_40", "GZ30_m", "rough_roll_deg", "rough_half_roll_deg", "param_roll_deg", "broach_yaw_deg", "broach_roll_deg", "beam_roll_deg", "beam_yaw_deg",
	"drift_kn", "lie_deg", "head_loss_kn", "draft_ballast_m", "GM_ballast_m", "vanish_ballast_deg", "GM_half_m", "top_ballast_kn",
	"drift_ballast_kn", "flood1_t", "flood1_list_deg", "flood1_trim_deg", "flood1_freeboard_m", "flood1_sunk", "flood2_sunk"};
}

int main(int argc, char** argv)
{
	std::string root = ".", only, targetsFile;
	std::string tapeBoat, tapeScenario, tapeFile;
	for (int i = 1; i < argc; i++)
	{
		const std::string a = argv[i];
		if (a == "--only" && i + 1 < argc) only = argv[++i];
		else if (a == "--targets" && i + 1 < argc) targetsFile = argv[++i];
		else if (a == "--telemetry" && i + 3 < argc)
		{
			tapeBoat = argv[++i];
			tapeScenario = argv[++i];
			tapeFile = argv[++i];
		}
		else root = a;
	}
	if (targetsFile.empty()) targetsFile = root + "/Tools/parity/handling-targets.json";
	const std::vector<BoatDef> boats = AllBoats(root);

	if (!tapeFile.empty())
	{
		for (const BoatDef& boat : boats)
			if (boat.id == tapeBoat)
			{
				if (!Tape(boat, tapeScenario, tapeFile))
				{
					std::fprintf(stderr, "could not write %s, or no scenario '%s' (turn, stop, rough, zigzag, param, broach, beam, lie, lieballast, headsea, flood, flood2)\n", tapeFile.c_str(), tapeScenario.c_str());
					return 2;
				}
				std::printf("%s: %s telemetry in %s\n", boat.id.c_str(), tapeScenario.c_str(), tapeFile.c_str());
				return 0;
			}
		std::fprintf(stderr, "no boat '%s'\n", tapeBoat.c_str());
		return 2;
	}

	int failed = 0;
	std::vector<std::pair<std::string, Metrics>> measured;
	for (const BoatDef& boat : boats)
	{
		if (!only.empty() && boat.id != only) continue;
		Metrics m;
		std::printf("%s (L %.0f m)\n", boat.id.c_str(), boat.L);
		for (const bool classic : {true, false})
		{
			Vessel::classicHydro = classic;
			const char* name = classic ? "old" : "new";
			double advance, tactical, turnKnots, turnHeel, turnRadius, turnSog, metres, seconds, swung;
			Turn(boat, advance, tactical, turnKnots, turnHeel, turnRadius, turnSog);
			// What the textbook gives for that turn: tan(heel) = V^2 (KG - T/2) / (g R GM).
			const StabilityReport st0 = MeasureStability(boat);
			const double V = turnSog, R = std::max(turnRadius, 1.0);
			const double textbook = Rad2Deg(std::atan(V * V * (boat.physics.KG - boat.T / 2) / (kGrav * R * std::max(st0.GM, 0.01))));
			Stop(boat, metres, seconds, swung);
			const Swing roll = Oscillate(boat, Axis::Roll);
			const double full = Settle(boat, 1.0);
			std::printf("  %s: knots at dead slow/slow/half/full/nav %.1f %.1f %.1f %.1f %.1f | turn: advance %.1f L, tactical %.1f L, slows to %.1f kt, heels %.1f deg %s (textbook %.1f out)\n",
				name, Settle(boat, 0.12), Settle(boat, 0.25), Settle(boat, 0.45), Settle(boat, 0.7), full,
				advance / boat.L, tactical / boat.L, turnKnots, std::fabs(turnHeel), turnHeel >= 0 ? "out" : "in", textbook);
			std::printf("       crash stop %.1f L in %.0f s, swinging %.0f deg | roll period %.1f s, damping %.2f of critical, under 2 deg after %.0f s\n",
				metres / boat.L, seconds, swung, roll.period, roll.zeta, roll.settle);
			if (!classic)
			{
				m["top_kn"] = full;
				m["advance_L"] = advance / boat.L;
				m["tactical_L"] = tactical / boat.L;
				m["turn_heel_deg"] = turnHeel;  // + outward
				m["stop_L"] = metres / boat.L;
				m["roll_s"] = roll.period;
			}
		}
		Vessel::classicHydro = false;
		const Swing heave = Oscillate(boat, Axis::Heave), pitch = Oscillate(boat, Axis::Pitch);
		m["heave_s"] = heave.period;
		m["pitch_s"] = pitch.period;
		std::printf("  new: heave period %.1f s (damping %.2f), pitch period %.1f s (damping %.2f)\n", heave.period, heave.zeta, pitch.period, pitch.zeta);

		// Stability in calm water, from the same columns.
		const StabilityReport st = MeasureStability(boat);
		std::printf("  stability: %.0f t, KG %.2f KB %.2f BM %.2f m; GM %.2f m (from the hull's shape %.2f), GM long %.0f m\n",
			st.tonnes, st.KG, st.KB, st.BM, st.GM, st.GMshape, st.GML);
		std::printf("       biggest righting arm %.2f m at %.0f deg, vanishes at %.0f deg | area to 30 %.3f, to 40 %.3f, 30-40 %.3f m rad | GZ at 30 %.2f m\n",
			st.maxGZ, st.maxGZAngle, st.vanishing, st.area30, st.area40, st.area30to40, st.GZ30);
		std::printf("       undamped periods from the inertias: roll %.1f s, heave %.1f s, pitch %.1f s\n", st.rollPeriod, st.heavePeriod, st.pitchPeriod);
		std::printf("       GZ (m) every 10 deg:");
		for (int d = 0; d <= 180; d += 10) std::printf(" %.2f", st.curve[d].GZ);
		std::printf("\n");
		bool floats = true;
		for (const StabilityReport::Point& p : st.curve) floats = floats && p.floats;
		if (!floats) std::printf("       (at some heels she found no level to float at)\n");
		m["GM_m"] = st.GM;
		m["GZmax_deg"] = st.maxGZAngle;
		m["vanish_deg"] = st.vanishing;
		m["area30"] = st.area30;
		m["area40"] = st.area40;
		m["area30_40"] = st.area30to40;
		m["GZ30_m"] = st.GZ30;

		// The same rough scenario on the old forces, for comparison.
		Vessel::classicHydro = true;
		const End before = Rough(boat, kTick);
		Vessel::classicHydro = false;
		std::printf("  rough, old forces: worst roll %.1f pitch %.1f deg\n", before.worstRoll, before.worstPitch);
		// Long steps (new forces) must land where the short ones do.
		const End base = Rough(boat, kTick);
		m["rough_roll_deg"] = base.worstRoll;
		// The same sea at half power and half helm: what a sensible skipper does.
		const End half = Rough(boat, kTick, 0, nullptr, 0.5, 0.5);
		m["rough_half_roll_deg"] = half.worstRoll;
		std::printf("  rough at half power and helm: worst roll %.1f pitch %.1f deg\n", half.worstRoll, half.worstPitch);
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
		// The sea-state scenarios this boat stars in.
		for (const auto& [name, s] : kSeaways)
		{
			if (boat.id != s.boat) continue;
			const SeawayEnd e = RunSeaway(boat, s);
			std::printf("  %s: %.1f m %.1f s sea toward %.0f deg, throttle %.2f: worst roll %.1f deg, %.1f deg off her course\n",
				name.c_str(), s.height, s.period, s.toward, s.throttle, e.worstRoll, e.worstYaw);
			m[name + "_roll_deg"] = e.worstRoll;
			if (name != "param") m[name + "_yaw_deg"] = e.worstYaw;
		}
		// Wind, waves and loading (M5).
		const Lie lie = LieStopped(boat);
		const Lie lieLight = LieStopped(boat, 0);
		m["drift_kn"] = lie.driftKn;
		m["lie_deg"] = lie.windOffBow;
		m["drift_ballast_kn"] = lieLight.driftKn;
		std::printf("  stopped in a 30 kt beam wind: drifts %.2f kt, lies with the wind %.0f deg off her bow; in ballast %.2f kt, %.0f deg\n",
			lie.driftKn, lie.windOffBow, lieLight.driftKn, lieLight.windOffBow);
		const double head = HeadSea(boat), calm = m["top_kn"];
		m["head_loss_kn"] = calm - head;
		std::printf("  full ahead into a %s head sea: %.1f kt (calm %.1f), %.1f kt lost\n", boat.L > 100 ? "3 m 8 s" : "1.5 m 5 s", head, calm, calm - head);
		const StabilityReport light = MeasureStability(boat, 0), partLaden = MeasureStability(boat, 0.5);
		const double topLight = Settle(boat, 1.0, 0);
		m["draft_ballast_m"] = light.draft;
		m["GM_ballast_m"] = light.GM;
		m["vanish_ballast_deg"] = light.vanishing;
		m["GM_half_m"] = partLaden.GM;
		m["top_ballast_kn"] = topLight;
		std::printf("  loading: full %.0f t, draught %.2f m, KG %.2f, GM %.2f | half %.0f t, %.2f m, KG %.2f, GM %.2f (slack tanks) | ballast %.0f t, %.2f m, KG %.2f, GM %.2f, vanishes at %.0f deg, %.1f kt flat out\n",
			st.tonnes, boat.T, st.KG, st.GM, partLaden.tonnes, partLaden.draft, partLaden.KG, partLaden.GM, light.tonnes, light.draft, light.KG, light.GM, light.vanishing, topLight);
		const Holed one = Hole(boat, 1), two = Hole(boat, 2);
		m["flood1_t"] = one.tonnes;
		m["flood1_list_deg"] = one.list;
		m["flood1_trim_deg"] = one.trim;
		m["flood1_freeboard_m"] = one.freeboard;
		m["flood1_sunk"] = one.sunk ? 1 : 0;
		m["flood2_sunk"] = two.sunk ? 1 : 0;
		std::printf("  holed amidships: %.0f t in, list %.1f deg, trim %.1f deg, least freeboard %.2f m%s | two rooms: %.0f t, list %.1f, trim %.1f, freeboard %.2f m%s\n",
			one.tonnes, one.list, one.trim, one.freeboard, one.sunk ? ", SUNK" : "", two.tonnes, two.list, two.trim, two.freeboard, two.sunk ? ", SUNK" : "");
		measured.emplace_back(boat.id, m);
	}
	std::printf(failed ? "\n%d FAILED to stay stable\n" : "\nall stable\n", failed);

	// The new numbers against the targets.
	const Json targets = ReadJson(targetsFile);
	const bool colour = isatty(1);
	const char* red = colour ? "\033[31m" : "";
	const char* amber = colour ? "\033[33m" : "";
	const char* green = colour ? "\033[32m" : "";
	const char* plain = colour ? "\033[0m" : "";
	int missed = 0, known = 0, fixed = 0;
	std::printf("\nTargets (%s)\n", targetsFile.c_str());
	std::printf("%-12s %-19s %9s   %-17s %s\n", "boat", "metric", "value", "target", "");
	for (const auto& [id, m] : measured)
	{
		const Json& t = targets["boats"][id.c_str()];
		if (t.IsNull())
		{
			std::printf("%-12s (no targets)\n", id.c_str());
			continue;
		}
		for (const char* key : kOrder)
		{
			const auto it = m.find(key);
			if (it == m.end()) continue;
			const Json& range = t["targets"][key];
			const double x = it->second;
			char want[32] = "-";
			bool in = true;
			if (!range.IsNull())
			{
				const Json& lo = range.At(0);
				const Json& hi = range.At(1);
				if (!lo.IsNull() && !hi.IsNull()) std::snprintf(want, sizeof want, "%g to %g", lo.Num(), hi.Num());
				else if (!lo.IsNull()) std::snprintf(want, sizeof want, "at least %g", lo.Num());
				else if (!hi.IsNull()) std::snprintf(want, sizeof want, "at most %g", hi.Num());
				in = (lo.IsNull() || x >= lo.Num()) && (hi.IsNull() || x <= hi.Num());
			}
			const bool isKnown = !t["known"][key].IsNull();
			const char* verdict = range.IsNull() ? "" : (in ? (isKnown ? "ok, but listed as known: take it off" : "ok") : (isKnown ? "KNOWN" : "FAIL"));
			const char* tint = range.IsNull() ? plain : (in ? green : (isKnown ? amber : red));
			if (!range.IsNull() && !in && !isKnown) missed++;
			if (!range.IsNull() && !in && isKnown) known++;
			if (!range.IsNull() && in && isKnown) fixed++;
			std::printf("%-12s %-19s %9.3g   %-17s %s%s%s", id.c_str(), key, x, want, tint, verdict, plain);
			if (!in && isKnown) std::printf(" (%s)", t["known"][key].Str().c_str());
			std::printf("\n");
		}
	}
	std::printf("\n%d outside their targets, %d known, %d known that now pass\n", missed, known, fixed);
	std::printf(failed || missed ? "FAILED\n" : "all stable, all targets met or known\n");
	return failed || missed ? 1 : 0;
}
