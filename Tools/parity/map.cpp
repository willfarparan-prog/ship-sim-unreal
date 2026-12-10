// The full-screen map drawn on its own: the whole chart, then zoomed on
// Government Cut with a waypoint and a boat being dragged, timed. Words are
// shown as marks (Unreal letters them). Tools/parity/map.sh ~/Desktop/map
#include "ChartMap.h"
#include "SimJson.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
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


static void Save(const std::string& path, const Picture& p)
{
	std::vector<uint8_t> rgb(static_cast<size_t>(p.pw) * p.ph * 3);
	for (int i = 0; i < p.pw * p.ph; i++)
	{
		const float a = p.bgra[i * 4 + 3] / 255.f;
		for (int c = 0; c < 3; c++) rgb[i * 3 + c] = static_cast<uint8_t>(p.bgra[i * 4 + 2 - c] * a);
	}
	for (const Label& l : p.labels)
	{
		const double w = l.size * 0.55 * l.text.size() * p.scale, x = (l.align < 0 ? l.x : l.align == 0 ? l.x - w / p.scale / 2 : l.x - w / p.scale) * p.scale;
		for (int py = static_cast<int>((l.y - l.size * 0.35) * p.scale); py < (l.y + l.size * 0.35) * p.scale; py++)
			for (int px = static_cast<int>(x); px < x + w; px++)
				if (px >= 0 && py >= 0 && px < p.pw && py < p.ph)
					for (int c = 0; c < 3; c++) rgb[(static_cast<size_t>(py) * p.pw + px) * 3 + c] = static_cast<uint8_t>((rgb[(static_cast<size_t>(py) * p.pw + px) * 3 + c] + 220) / 2);
	}
	Png(path, p.pw, p.ph, rgb);
}

int main(int argc, char** argv)
{
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::string out = argc > 2 ? argv[2] : "";
	Json jw, jd;
	Json::Parse(ReadFile(root + "/Content/Data/world.json"), jw);
	Json::Parse(ReadFile(root + "/Content/Data/bathy.json"), jd);
	const std::string bin = ReadFile(root + "/Content/Data/bathy.bin");
	World world;
	world.Load(jw, jd, reinterpret_cast<const unsigned char*>(bin.data()), bin.size());
	if (world.places.empty()) { std::fprintf(stderr, "no place names loaded\n"); return 1; }

	// You off Government Cut heading out, another boat inside, a ship passing.
	ScopeView seen;
	seen.world = &world;
	seen.x = 600;
	seen.z = 150;
	seen.heading = 95;
	seen.vx = 6;
	seen.ships.push_back({-900, 400, 0, 0, 280, 30, 8, false});
	seen.ships.push_back({3000, -1500, 0, -7, 0, 290, 32, true});
	std::vector<MapBoat> boats{{-900, 400, 280, "Harbor tug"}, {600, 150, 95, "Superyacht"}};
	const int active = 1;
	const Waypoint wp{9000, 4000};

	BigMap map;
	map.Resize(1500, 860);
	map.Fit(world);
	Picture p;
	int fails = 0;
	const auto draw = [&](const char* name, double density) {
		const auto t0 = std::chrono::steady_clock::now();
		p.Begin(map.w, map.h, density);
		map.Draw(p, world, seen, &wp, boats, active);
		const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
		std::printf("%-10s %4dx%-4d %6.1f ms  %zu words\n", name, p.pw, p.ph, ms, p.labels.size());
		if (!out.empty()) Save(out + "/" + name + ".png", p);
	};
	draw("whole", 1);
	draw("whole-half", 0.5);

	// Click sets the waypoint where clicked; on it again clears it.
	map.Centre(600, 150);
	map.ZoomBy(4);
	map.Down(900, 300, boats, active);
	BigMap::Action a = map.Up(boats, nullptr);
	double cx, cz;
	map.view.ToWorld(900, 300, cx, cz);
	if (a.kind != BigMap::Action::SetWaypoint || std::fabs(a.x - cx) > 0.01) { std::puts("FAIL click did not set the waypoint"); fails++; }
	const Waypoint set{a.x, a.z};
	map.Down(902, 301, boats, active);
	if (map.Up(boats, &set).kind != BigMap::Action::ClearWaypoint) { std::puts("FAIL click on the waypoint did not clear it"); fails++; }
	// Dragging the empty chart pans it and sets nothing.
	const double was = map.view.x;
	map.Down(400, 400, boats, active);
	map.Move(300, 400);
	if (map.Up(boats, nullptr).kind != BigMap::Action::None || std::fabs(map.view.x - (was + 100 / map.view.scale)) > 1e-6) { std::puts("FAIL drag did not pan"); fails++; }
	// The wheel zooms about the pointer.
	double bx, bz, ax, az;
	map.view.ToWorld(1000, 200, bx, bz);
	map.Wheel(-300, 1000, 200);
	map.view.ToWorld(1000, 200, ax, az);
	if (std::hypot(ax - bx, az - bz) > 1e-6) { std::puts("FAIL zoom moved the point under the pointer"); fails++; }
	// Dragging your boat moves her; her bow handle turns her.
	map.Centre(600, 150);
	P2 me = map.view.ToScreen(600, 150);
	map.Down(me.x, me.y, boats, active);
	map.Move(me.x + 60, me.y + 20);
	draw("dragging", 1);
	a = map.Up(boats, &wp);
	if (a.kind != BigMap::Action::MoveBoat || a.boat != active) { std::puts("FAIL drag did not move your boat"); fails++; }
	const double hr = 95 * kPi / 180;
	map.Down(me.x + std::sin(hr) * 30, me.y - std::cos(hr) * 30, boats, active);
	map.Move(me.x, me.y - 40);
	a = map.Up(boats, &wp);
	if (a.kind != BigMap::Action::MoveBoat || a.heading != 0) { std::printf("FAIL the handle turned her to %d, not 0\n", a.heading); fails++; }
	map.Hover(me.x + 200, me.y);
	draw("cut", 1);
	for (const Row& r : map.Info(world, boats, active, &wp))
	{
		std::string line;
		for (const Span& s : r) line += s.text;
		std::printf("  info: %s\n", line.c_str());
	}
	std::puts(fails ? "map checks FAILED" : "all map checks passed");
	return fails ? 1 : 0;
}
