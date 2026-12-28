// The bridge console against the browser's: draws the same test scenes and
// compares the pictures pixel by pixel (the browser's are kept at one pixel
// to a unit), then where the words go and what they say.
// Give a folder to also write each pair as a .png: browser left, ours right.
#include "BoatDef.h"
#include "Vessel.h"
#include "Bridge.h"
#include "FftSea.h"
#include "WaveSea.h"

#include <cstdio>
#include <cstring>
#include <fstream>
#include <memory>
#include <sstream>

using namespace ss;

static std::string ReadFile(const std::string& path)
{
	std::ifstream f(path, std::ios::binary);
	if (!f) { std::fprintf(stderr, "cannot read %s\n", path.c_str()); std::exit(2); }
	std::ostringstream s;
	s << f.rdbuf();
	return s.str();
}

// --- A bare PNG writer, for looking at the pictures -------------------------

static uint32_t Crc(const std::string& s)
{
	uint32_t c = 0xffffffffu;
	for (const unsigned char ch : s)
	{
		c ^= ch;
		for (int i = 0; i < 8; i++) c = c >> 1 ^ (0xedb88320u & (0u - (c & 1)));
	}
	return c ^ 0xffffffffu;
}
static std::string Be(uint32_t v) { return {static_cast<char>(v >> 24), static_cast<char>(v >> 16), static_cast<char>(v >> 8), static_cast<char>(v)}; }
static void Png(const std::string& path, int w, int h, const std::vector<uint8_t>& rgb)
{
	std::string raw;
	for (int y = 0; y < h; y++)
	{
		raw += '\0';
		raw.append(reinterpret_cast<const char*>(&rgb[static_cast<size_t>(y) * w * 3]), static_cast<size_t>(w) * 3);
	}
	std::string z = "\x78\x01";
	for (size_t at = 0; at < raw.size(); at += 65535)
	{
		const size_t n = std::min<size_t>(65535, raw.size() - at);
		z += static_cast<char>(at + n >= raw.size());
		z += {static_cast<char>(n), static_cast<char>(n >> 8), static_cast<char>(~n), static_cast<char>(~n >> 8)};
		z += raw.substr(at, n);
	}
	uint32_t a = 1, b = 0;
	for (const unsigned char ch : raw) { a = (a + ch) % 65521; b = (b + a) % 65521; }
	z += Be(b << 16 | a);
	std::ofstream f(path, std::ios::binary);
	f << "\x89PNG\r\n\x1a\n";
	const auto chunk = [&](const char* type, const std::string& data) {
		f << Be(static_cast<uint32_t>(data.size())) << type << data << Be(Crc(std::string(type) + data));
	};
	chunk("IHDR", Be(w) + Be(h) + std::string("\x08\x02\0\0\0", 5));
	chunk("IDAT", z);
	chunk("IEND", "");
}

int main(int argc, char** argv)
{
	ss::Vessel::classicHydro = true;  // the recorded runs were made with the browser's forces
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::string out = argc > 2 ? argv[2] : "";
	const std::string data = root + "/Content/Data/", parity = root + "/Tools/parity/";
	Json scenes, ref, jb, jw, jd;
	Json::Parse(ReadFile(parity + "bridge-scenes.json"), scenes);
	Json::Parse(ReadFile(parity + "reference-bridge.json"), ref);
	const std::string pixels = ReadFile(parity + "reference-bridge.bin");
	Json::Parse(ReadFile(data + "boats.json"), jb);
	// The browser's own coast (Tools/export/world.mjs): the game's has real shores spliced in.
	Json::Parse(ReadFile(parity + "browser-world.json"), jw);
	Json::Parse(ReadFile(data + "bathy.json"), jd);
	const std::string bin = ReadFile(data + "bathy.bin");
	World world;
	world.Load(jw, jd, reinterpret_cast<const unsigned char*>(bin.data()), bin.size());
	const std::vector<BoatDef> boats = LoadBoats(jb);

	int failed = 0;
	const auto check = [&failed](bool ok, const std::string& what) {
		if (!ok) { std::printf("FAIL  %s\n", what.c_str()); failed++; }
	};

	// --- Pictures --------------------------------------------------------------
	int pictures = 0, words = 0;
	double worst = 0;
	const auto compare = [&](const std::string& name, const Picture& p) {
		const Json& im = ref["images"][name.c_str()];
		const int w = static_cast<int>(im["w"].Num()), h = static_cast<int>(im["h"].Num());
		if (w * 2 != p.pw || h * 2 != p.ph) { check(false, name + ": size"); return; }
		const unsigned char* theirs = reinterpret_cast<const unsigned char*>(pixels.data()) + static_cast<size_t>(im["at"].Num());
		double sum = 0;
		int far = 0, used = 0;
		std::vector<uint8_t> view(static_cast<size_t>(w * 2 + 6) * h * 3, 255);
		for (int y = 0; y < h; y++)
			for (int x = 0; x < w; x++)
			{
				// Ours, brought down the same way: colour weighted by opacity.
				double mine[4] = {0, 0, 0, 0};
				for (int j = 0; j < 2; j++)
					for (int i = 0; i < 2; i++)
					{
						const uint8_t* q = &p.bgra[(static_cast<size_t>(y * 2 + j) * p.pw + x * 2 + i) * 4];
						const double a = q[3] / 255.0;
						mine[0] += q[2] * a / 4;
						mine[1] += q[1] * a / 4;
						mine[2] += q[0] * a / 4;
						mine[3] += q[3] / 4.0;
					}
				const unsigned char* t = theirs + (static_cast<size_t>(y) * w + x) * 4;
				double d = 0;
				for (int c = 0; c < 4; c++) d = std::max(d, std::fabs(mine[c] - t[c]));
				if (mine[3] > 1 || t[3] > 1)
				{
					used++;
					sum += d;
					if (d > 48) far++;
				}
				for (int c = 0; c < 3; c++)
				{
					view[(static_cast<size_t>(y) * (w * 2 + 6) + x) * 3 + c] = t[c];
					view[(static_cast<size_t>(y) * (w * 2 + 6) + w + 6 + x) * 3 + c] = static_cast<uint8_t>(std::min(255.0, mine[c] + 0.5));
				}
			}
		const double mean = sum / std::max(1, used), share = 100.0 * far / std::max(1, used);
		worst = std::max(worst, share);
		if (!out.empty()) Png(out + "/" + name + ".png", w * 2 + 6, h, view);
		std::printf("  %-18s mean %5.2f of 255   %5.2f%% of pixels well off\n", name.c_str(), mean, share);
		check(mean < 8 && share < 4, name + ": picture");
		pictures++;

		// The words: the same ones, in the same places.
		std::vector<const Json*> want;
		for (const Json& v : ref["labels"][name.c_str()].items)
			if (v["text"].Str() != "\u2693") want.push_back(&v);  // the anchor sign is drawn, not written
		check(want.size() == p.labels.size(), name + ": " + std::to_string(p.labels.size()) + " words, browser " + std::to_string(want.size()));
		for (size_t i = 0; i < want.size() && i < p.labels.size(); i++)
		{
			const Label& l = p.labels[i];
			const Json& v = *want[i];
			check(l.text == v["text"].Str() && std::fabs(l.x - v["x"].Num()) < 0.01 && std::fabs(l.y - v["y"].Num()) < 0.01 && std::fabs(l.size - v["size"].Num()) < 0.01,
				name + ": '" + l.text + "', browser '" + v["text"].Str() + "'");
			words++;
		}
	};

	Picture p;
	for (const Json& s : scenes["scopes"].items)
	{
		ScopeView view;
		view.x = s["x"].Num();
		view.z = s["z"].Num();
		view.heading = s["heading"].Num();
		view.vx = s["vx"].Num();
		view.vz = s["vz"].Num();
		view.world = &world;
		view.sigHeight = s["hs"].Num();
		for (const Json& o : s["ships"].items)
		{
			const double a = Deg2Rad(o["heading"].Num()), speed = o["speed"].Num();
			view.ships.push_back({o["x"].Num(), o["z"].Num(), std::sin(a) * speed, -std::cos(a) * speed, o["heading"].Num(), o["L"].Num(), o["B"].Num(), o["traffic"].Truthy()});
		}
		for (const Json& c : s["rain"].items) view.rain.push_back({c["x"].Num(), c["z"].Num(), c["r"].Num(), c["rain"].Num() * c["I"].Num()});
		if (s["anchor"]["depth"].Truthy())
		{
			const Json& a = s["anchor"];
			view.anchor = {AnchorState::Down, a["x"].Num(), a["z"].Num(), a["chain"].Num(), a["depth"].Num(), a["dragging"].Truthy()};
		}
		p.Begin(kScopeSize, kScopeSize, 2);
		const int range = static_cast<int>(s["range"].Num());
		ScopeRandom random{static_cast<uint32_t>(s["seed"].Truthy() ? s["seed"].Num() : 1)};
		if (s["mode"].Str() == "radar") DrawRadar(p, view, range, s["sweep"].Num(), random);
		else DrawChartView(p, view, range);
		compare(s["name"].Str(), p);
	}
	for (const Json& t : scenes["telegraph"].items)
	{
		p.Begin(118, 118, 2);
		DrawTelegraph(p, static_cast<int>(t["order"].Num()), t["engine"].Num());
		compare(t["name"].Str(), p);
	}
	for (const Json& r : scenes["rpm"].items)
	{
		const double size = r["size"].Num();
		const bool twoWay = r["twoWay"].Truthy();
		p.Begin(size, size, 2);
		DrawRpm(p, size, r["rpm"].Num() * (twoWay && r["engine"].Num() < 0 ? -1 : 1), r["max"].Num(), r["label"].Str(), twoWay);
		compare(r["name"].Str(), p);
	}
	for (const Json& s : scenes["steering"].items)
	{
		p.Begin(160, 70, 2);
		DrawSteering(p, s["control"].Str(), s["steer"].Num(), s["steerCmd"].Num(), s["engine"].Num(), s["maxSteer"].Num());
		compare(s["name"].Str(), p);
	}
	for (const Json& c : scenes["compass"].items)
	{
		p.Begin(140, 140, 2);
		DrawCompass(p, c["heading"].Num(), c["sog"].Num() > 0.3, c["cog"].Num(), c["ap"].Truthy(), c["course"].Num());
		compare(c["name"].Str(), p);
	}
	for (const Json& r : scenes["rot"].items)
	{
		p.Begin(140, 30, 2);
		DrawRot(p, r["rot"].Num(), r["L"].Num());
		compare(r["name"].Str(), p);
	}
	for (const Json& d : scenes["depth"].items)
	{
		std::vector<double> trace;
		for (int i = 0; i < static_cast<int>(d["count"].Num()); i++) trace.push_back(d["from"].Num() + d["step"].Num() * i);
		p.Begin(176, 40, 2);
		DrawDepth(p, trace, d["underKeel"].Num(), d["L"].Num());
		compare(d["name"].Str(), p);
	}
	for (const Json& w : scenes["wind"].items)
	{
		p.Begin(176, 58, 2);
		DrawWind(p, w["x"].Num(), w["z"].Num(), w["speed"].Num(), w["from"].Num());
		compare(w["name"].Str(), p);
	}

	// --- The words beside them ---------------------------------------------------
	const auto line = [](const Row& row) {
		std::string s;
		for (const Span& span : row) s += span.text;
		return s;
	};
	const auto same = [&](const std::vector<Row>& rows, const Json& want, const std::string& what) {
		check(rows.size() == want.Size(), what + ": " + std::to_string(rows.size()) + " lines, browser " + std::to_string(want.Size()));
		for (size_t i = 0; i < rows.size() && i < want.Size(); i++)
		{
			check(line(rows[i]) == want.At(i).Str(), what + ": '" + line(rows[i]) + "', browser '" + want.At(i).Str() + "'");
			words++;
		}
	};
	WaveSea sea;
	for (const Json& w : scenes["words"].items)
	{
		const std::string name = w["name"].Str();
		for (const BoatDef& def : boats)
		{
			if (def.id != w["boat"].Str()) continue;
			Vessel v(def, sea);
			v.pos = {w["x"].Num(), 0, w["z"].Num()};
			v.speed = w["speed"].Num();
			v.sog = w["sog"].Num();
			v.cog = w["cog"].Num();
			v.current = {w["cx"].Num(), 0, w["cz"].Num()};
			v.throttleCmd = w["throttle"].Num();
			v.systems.order = static_cast<int>(w["order"].Num());
			v.systems.fuel = w["fuel"].Num() * def.systems.fuelLitres;
			v.systems.burn = w["burn"].Num();
			same(EngineRows(v), ref["words"][name.c_str()]["engine"], name + " engines");
			std::vector<Row> nav = NavRows(v, nullptr);
			nav.pop_back();  // the waypoint line is worded for a map we don't have
			same(nav, ref["words"][name.c_str()]["nav"], name + " navigation");
		}
	}
	for (const Json& t : scenes["targets"].items)
	{
		const auto mover = [](const Json& o) {
			const double a = Deg2Rad(o["heading"].Num()), speed = o["speed"].Num();
			return Mover{o["x"].Num(), o["z"].Num(), std::sin(a) * speed, -std::cos(a) * speed, o["heading"].Num(), NavStatus::Power};
		};
		const Mover own = mover(t["own"]), other = mover(t["other"]);
		std::vector<Row> rows{{{"No targets in range", Ink::Dim}}};
		if (ScopeTarget(own, {other}, t["range"].Num()) == 0)
		{
			const Encounter e = EncounterOf(own, other);
			rows = TargetRows("MV Test", e, e, t["visibility"].Num());
		}
		same(rows, ref["targets"][t["name"].Str().c_str()], t["name"].Str());
	}

	std::printf("%d pictures (worst %.2f%% of pixels well off), %d words and lines checked\n", pictures, worst, words);
	std::printf(failed ? "%d checks FAILED\n" : "all bridge checks passed\n", failed);
	return failed ? 1 : 0;
}
