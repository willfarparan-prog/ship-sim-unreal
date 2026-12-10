// The helm's instrument faces drawn on their own, for looking at beside the
// browser's (Tools/parity/cockpit.sh): every face in Content/Data/cockpits.json
// is drawn from one made-up snapshot of a boat under way and written as a
// .png. The words are Unreal's to draw, so here each is only a small mark at
// its place, sized as the letters would be.
#include "CockpitFaces.h"
#include "SimJson.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <set>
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

int main(int argc, char** argv)
{
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::string out = argc > 2 ? argv[2] : "";
	Json layouts;
	if (!Json::Parse(ReadFile(root + "/Content/Data/cockpits.json"), layouts)) return 2;

	// A boat making 14 kn with a little port helm on, at dusk, twin engines.
	CockpitData d;
	d.t = 3.2;
	d.hdg = 47.3;
	d.cog = 49.1;
	d.sog = 14.2;
	d.stw = 13.6;
	d.rot = -11;
	d.rudder = -12;
	d.rudderCmd = -15;
	d.maxRudder = 35;
	d.steerFrac = -0.43;
	d.engine = 0.62;
	d.thrCmd = 0.62;
	d.rpm = {3900, 3850};
	d.maxRpm = 6000;
	d.engNames = {"Port", "Stbd"};
	d.engState = {EngineState::Running, EngineState::Running};
	d.order = 7;
	d.depth = 14.6;
	d.ukc = 11.2;
	d.aws = 21;
	d.awa = -35;
	d.tws = 14;
	d.twd = 110;
	d.hs = 1.4;
	d.apMode = ApMode::Hdg;
	d.apCourse = 47;
	d.fuel = 0.64;
	d.burn = 220;
	d.thruster = 0.3;
	d.ch = 0;
	d.lat = 25.7612;
	d.lon = -80.1311;
	d.hours = 18.45;
	d.clock = "18:27:00";
	d.alarms = {"Off course"};
	d.az = {-12, -12};
	d.oilPsi = 59;
	d.waterF = 160;
	d.volts = 14.2;
	d.radarRange = "3 NM";
	d.radarRings = "0.5";
	for (int i = 0; i < 120; i++) d.depthTrace.push_back(12 + 3 * std::sin(i * 0.1));

	std::set<std::string> done;
	int faces = 0;
	double ms = 0;
	FaceOut face;
	for (size_t b = 0; b < layouts.Size(); b++)
	{
		const Json& boat = layouts.items[b];
		const Json& screens = boat["screens"];
		for (size_t k = 0; k < screens.Size(); k++)
		{
			const Json& s = screens.At(k);
			FaceSpec spec;
			const Json& f = s["face"];
			spec.name = f.At(0).Str();
			for (size_t i = 1; i < f.Size(); i++)
			{
				const Json& a = f.At(i);
				if (a.type == Json::Type::Str) spec.s.push_back(a.s);
				else if (a.type == Json::Type::Num) spec.n.push_back(a.n);
				else
					for (const Json& x : a.items) spec.n.push_back(x.Num());
			}
			const double W = s["px"].Num();
			const double H = std::max(8.0, std::round(W * s["h"].Num() / s["w"].Num()));
			const auto t0 = std::chrono::steady_clock::now();
			if (!DrawFace(face, spec, W, H, d)) { std::fprintf(stderr, "no face %s\n", spec.name.c_str()); return 1; }
			ms += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
			faces++;
			std::string key = spec.name;
			for (const std::string& x : spec.s) key += "_" + x;
			for (size_t i = 0; i < spec.n.size() && i < 1; i++) key += "_" + std::to_string(static_cast<int>(spec.n[i]));
			for (char& c : key)
				if (c == ' ' || c == '/' || c == '\xc2' || c == '\xb7') c = '-';
			if (out.empty() || !done.insert(key).second) continue;
			const Picture& p = face.pic;
			std::vector<uint8_t> rgb(static_cast<size_t>(p.pw) * p.ph * 3);
			for (int i = 0; i < p.pw * p.ph; i++)
			{
				const float a = p.bgra[i * 4 + 3] / 255.f;
				for (int c = 0; c < 3; c++) rgb[i * 3 + c] = static_cast<uint8_t>(p.bgra[i * 4 + 2 - c] * a);
			}
			const auto mark = [&](double x, double y, double w, double h, uint8_t r, uint8_t g, uint8_t bl) {
				for (int py = static_cast<int>(y); py < y + h; py++)
					for (int px = static_cast<int>(x); px < x + w; px++)
						if (px >= 0 && py >= 0 && px < p.pw && py < p.ph)
						{
							uint8_t* q = &rgb[(static_cast<size_t>(py) * p.pw + px) * 3];
							q[0] = static_cast<uint8_t>((q[0] + r) / 2);
							q[1] = static_cast<uint8_t>((q[1] + g) / 2);
							q[2] = static_cast<uint8_t>((q[2] + bl) / 2);
						}
			};
			for (const FaceImage& im : face.images) mark(im.x, im.y, im.w, im.h, 40, 90, 140);
			for (const Label& l : p.labels)
			{
				const double w = l.size * 0.55 * l.text.size();
				const double x = l.align < 0 ? l.x : l.align == 0 ? l.x - w / 2 : l.x - w;
				mark(x, l.y - l.size * 0.35, w, l.size * 0.7, static_cast<uint8_t>(l.colour.r * 255), static_cast<uint8_t>(l.colour.g * 255), static_cast<uint8_t>(l.colour.b * 255));
			}
			Png(out + "/" + key + ".png", p.pw, p.ph, rgb);
		}
	}
	std::printf("%d faces drawn, %.2f ms each on average\n", faces, ms / std::max(1, faces));
	return 0;
}
