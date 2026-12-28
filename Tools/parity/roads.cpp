// The roads (SimCore/Roads) against the coastline: how much is kept, moved
// inland, put on embankments, bridged or left out, what the meshes cost to
// build, and checks on them. With a folder, also draws maps of Miami, Miami Beach
// and Nassau from above (roads-*.ppm): land grey, sea blue, roads as they are
// fitted (white on land, yellow moved inland, brown on embankments, red
// bridges), roads left out in magenta, at their real places.
//
//   Tools/parity/roads.sh [folder]
#include "Roads.h"
#include "World.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>

using namespace ss;

static std::string ReadFile(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	return buf.str();
}

struct Picture
{
	int w, h;
	double x0, z0, mpp;  // top-left (sim metres) and metres a pixel
	std::vector<unsigned char> rgb;
	Picture(int W, int H, double X0, double Z0, double M) : w(W), h(H), x0(X0), z0(Z0), mpp(M), rgb(W * H * 3) {}
	void Dot(double x, double z, int r, int g, int b, int size = 1)
	{
		const int px = static_cast<int>((x - x0) / mpp), pz = static_cast<int>((z - z0) / mpp);
		for (int dz = 0; dz < size; dz++)
			for (int dx = 0; dx < size; dx++)
			{
				const int X = px + dx - size / 2, Z = pz + dz - size / 2;
				if (X < 0 || Z < 0 || X >= w || Z >= h) continue;
				unsigned char* c = &rgb[(Z * w + X) * 3];
				c[0] = static_cast<unsigned char>(r);
				c[1] = static_cast<unsigned char>(g);
				c[2] = static_cast<unsigned char>(b);
			}
	}
	void Line(double ax, double az, double bx, double bz, int r, int g, int b, int size)
	{
		const double l = std::hypot(bx - ax, bz - az);
		const int n = std::max(1, static_cast<int>(l / (mpp * 0.5)));
		for (int i = 0; i <= n; i++) Dot(ax + (bx - ax) * i / n, az + (bz - az) * i / n, r, g, b, size);
	}
	void Save(const std::string& file) const
	{
		std::ofstream out(file, std::ios::binary);
		out << "P6\n" << w << " " << h << "\n255\n";
		out.write(reinterpret_cast<const char*>(rgb.data()), rgb.size());
	}
};

static void Map(const World& world, const RoadSet& set, const std::vector<roads::Fit>& fits, const std::vector<double>& fx, const std::vector<double>& fz,
	const std::string& file, double cx, double cz, double size, int px)
{
	Picture pic(px, px, cx - size / 2, cz - size / 2, size / px);
	for (int Z = 0; Z < px; Z++)
		for (int X = 0; X < px; X++)
		{
			const bool land = world.IsLand(pic.x0 + (X + 0.5) * pic.mpp, pic.z0 + (Z + 0.5) * pic.mpp);
			unsigned char* c = &pic.rgb[(Z * px + X) * 3];
			c[0] = land ? 90 : 25;
			c[1] = land ? 95 : 55;
			c[2] = land ? 80 : 95;
		}
	for (const RoadSet::Road& r : set.roads)
	{
		const bool bridge = r.flags & RoadSet::Bridge;
		const int thick = r.kind <= RoadSet::Primary ? 3 : r.kind <= RoadSet::Tertiary ? 2 : 1;
		double lx = 0, lz = 0;
		roads::Fit lf = roads::Fit::Land;
		for (int i = 0; i < r.count; i++)
		{
			const double x = fx[r.first + i], z = fz[r.first + i];
			const double ox = set.x[r.first + i], oz = set.z[r.first + i];
			const roads::Fit f = fits[r.first + i];
			if (i > 0)
			{
				if (f == roads::Fit::Dropped || lf == roads::Fit::Dropped)
					pic.Line(lx, lz, ox, oz, 230, 0, 230, thick);
				else
				{
					int R = 235, G = 235, B = 235;
					if (bridge) R = 240, G = 40, B = 40;
					else if (f == roads::Fit::Water && lf == roads::Fit::Water) R = 170, G = 120, B = 60;
					else if (f == roads::Fit::Shifted || lf == roads::Fit::Shifted) R = 250, G = 220, B = 40;
					pic.Line(lx, lz, x, z, R, G, B, thick);
				}
			}
			lx = f == roads::Fit::Dropped ? ox : x;
			lz = f == roads::Fit::Dropped ? oz : z;
			lf = f;
		}
	}
	pic.Save(file);
	std::printf("  drew %s\n", file.c_str());
}

int main(int argc, char** argv)
{
	const std::string data = std::string(argc > 1 ? argv[1] : ".") + "/Content/Data/";
	Json jw, jd;
	Json::Parse(ReadFile(data + "world.json"), jw);
	Json::Parse(ReadFile(data + "bathy.json"), jd);
	const std::string bin = ReadFile(data + "bathy.bin");
	World world;
	world.Load(jw, jd, reinterpret_cast<const unsigned char*>(bin.data()), bin.size());

	const std::string rb = ReadFile(data + "roads.bin");
	RoadSet set;
	if (!set.Load(reinterpret_cast<const unsigned char*>(rb.data()), rb.size()))
	{
		std::printf("FAIL: roads.bin missing or unreadable (Tools/roads/extract.py)\n");
		return 1;
	}
	std::printf("roads.bin: %zu roads, %zu points, %.1f MB\n", set.roads.size(), set.x.size(), rb.size() / 1e6);

	const std::string pb = ReadFile(data + "paved.bin");
	PavedSet paved;
	if (!paved.Load(reinterpret_cast<const unsigned char*>(pb.data()), pb.size()))
	{
		std::printf("FAIL: paved.bin missing or unreadable (Tools/roads/paved.py)\n");
		return 1;
	}
	std::printf("paved.bin: %zu areas, %zu triangles, %.1f MB\n", paved.areas.size(), paved.index.size() / 3, pb.size() / 1e6);

	const auto since = [](std::chrono::steady_clock::time_point t) { return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t).count(); };
	auto t0 = std::chrono::steady_clock::now();
	const roads::Fitted fitted = roads::FitAll(set, world);
	const double msFit = since(t0);
	t0 = std::chrono::steady_clock::now();
	const std::vector<RoadStrip> strips = roads::Strips(set, fitted);
	const double msStrips = since(t0);
	t0 = std::chrono::steady_clock::now();
	RoadStats st;
	const roads::Fitted pavedFit = roads::FitPaved(paved, world);
	const double msPavedFit = since(t0);
	t0 = std::chrono::steady_clock::now();
	const std::vector<RoadMesh> meshes = roads::Build(set, fitted, nullptr, &st, &paved, &pavedFit);
	const double ms = since(t0);
	{
		size_t kept[4] = {0, 0, 0, 0}, all[4] = {0, 0, 0, 0};
		for (const PavedSet::Area& a : paved.areas)
			for (int k = a.first; k + 2 < a.first + a.count; k += 3)
			{
				all[a.kind]++;
				bool on = true;
				for (int i = 0; i < 3; i++)
				{
					const roads::Fit f = pavedFit.fit[paved.index[k + i]];
					on = on && (a.kind == PavedSet::Pier || f == roads::Fit::Land || f == roads::Fit::Shifted);
				}
				kept[a.kind] += on;
			}
		std::printf("paved fitted in %.0f ms; triangles kept: lots %zu of %zu, concrete lots %zu of %zu, yards %zu of %zu, piers %zu of %zu\n", msPavedFit,
			kept[0], all[0], kept[1], all[1], kept[2], all[2], kept[3], all[3]);
	}
	std::printf("fitted in %.0f ms, strips in %.0f ms; every square built in %.0f ms: %d meshes (%zu far-seen), %d vertices, %d triangles\n", msFit, msStrips, ms, st.meshes,
		static_cast<size_t>(std::count_if(meshes.begin(), meshes.end(), [](const RoadMesh& m) { return m.tier == 0; })), st.vertices, st.triangles);
	std::printf("%.0f km of road: %.0f on land, %.0f moved inland, %.0f on embankments, %.0f bridges, %.0f left out (%.1f%%)\n", st.km, st.kmLand,
		st.kmShifted, st.kmEmbankment, st.kmBridge, st.kmDropped, 100 * st.kmDropped / std::max(st.km, 1.0));

	int bad = 0;
	size_t biggest = 0;
	for (const RoadMesh& m : meshes)
	{
		biggest = std::max(biggest, static_cast<size_t>(m.Vertices()));
		for (size_t i = 0; i < m.pos.size(); i += 3)
			if (!std::isfinite(m.pos[i]) || !std::isfinite(m.pos[i + 1]) || std::abs(m.pos[i]) > roads::kSquare || std::abs(m.pos[i + 2]) > roads::kSquare ||
				m.pos[i + 1] < -5 || m.pos[i + 1] > 40)
			{
				if (bad++ < 5) std::printf("FAIL: a vertex out of place in the square at %.0f, %.0f: %.1f %.1f %.1f\n", m.ox, m.oz, m.pos[i], m.pos[i + 1], m.pos[i + 2]);
			}
		for (int v : m.index)
			if (v < 0 || v >= m.Vertices()) bad++;
		for (size_t i = 1; i < m.uv0.size(); i += 2)
			if ((m.uv0[i] < -0.01f && m.uv2[i] != 3) || std::abs(m.uv0[i]) > 540) bad++;  // (a pier's deck: across it either way)
		if (m.uv1.size() != m.uv0.size() || m.uv2.size() != m.uv0.size() || m.uv3.size() != m.uv0.size() || m.normal.size() != m.pos.size()) bad++;
	}
	std::printf("largest square: %zu vertices; %zu stretches of road on land for the city\n", biggest, strips.size());

	// What the game draws at once (ShipWorld: main roads to 8 km, streets to 3 km),
	// in the busiest places; built alone, each square must match the whole build.
	std::unordered_map<long long, int> whole;
	for (const RoadMesh& m : meshes) whole[m.key] = m.Vertices();
	const struct { const char* name; double lat, lon; } places[] = {{"downtown Miami", 25.774, -80.193}, {"South Beach", 25.78, -80.13}, {"Nassau", 25.07, -77.34}};
	for (const auto& p : places)
	{
		double x = 0, z = 0;
		Project(p.lat, p.lon, x, z);
		const double radius[2] = {8000, 3000};
		const std::unordered_set<long long> keys = roads::Around(x, z, radius);
		t0 = std::chrono::steady_clock::now();
		RoadStats near;
		const std::vector<RoadMesh> part = roads::Build(set, fitted, &keys, &near, &paved, &pavedFit);
		const double msPart = since(t0);
		int mismatched = 0;
		for (const RoadMesh& m : part)
			mismatched += whole.count(m.key) == 0 || whole[m.key] != m.Vertices();
		size_t expected = 0;
		for (long long k : keys) expected += whole.count(k);
		std::printf("drawn round %s: %zu squares, %d meshes, %d vertices, built in %.0f ms\n", p.name, keys.size(), near.meshes, near.vertices, msPart);
		if (mismatched || expected != part.size())
		{
			std::printf("FAIL: %d squares built alone differ from the whole build (%zu of %zu)\n", mismatched, part.size(), expected);
			bad++;
		}
		// Downtown, the busiest, is 1.32 million: 660 000 before the kerbs and the lawns
		// behind the sidewalks (strips of two vertices a sample, each side of a road).
		if (near.vertices > 1400000)
		{
			std::printf("FAIL: too many vertices at once round %s\n", p.name);
			bad++;
		}
	}
	// Mostly roads on islands the coarse coastline leaves out (Star Island, Paradise Island, the Keys).
	if (st.kmDropped > 0.1 * st.km)
	{
		std::printf("FAIL: more than 10%% of the road left out\n");
		bad++;
	}

	if (argc > 2)
	{
		const std::string out = argv[2];
		const std::vector<roads::Fit>& fits = fitted.fit;
		const std::vector<double>& fx = fitted.x;
		const std::vector<double>& fz = fitted.z;
		Map(world, set, fits, fx, fz, out + "/roads-miami.ppm", -5000, -3000, 16000, 1600);
		Map(world, set, fits, fx, fz, out + "/roads-beach.ppm", -1500, -4500, 5000, 1250);
		double nx = 0, nz = 0;
		Project(25.075, -77.34, nx, nz);
		Map(world, set, fits, fx, fz, out + "/roads-nassau.ppm", nx, nz, 14000, 1400);
		Project(25.73, -79.28, nx, nz);
		Map(world, set, fits, fx, fz, out + "/roads-bimini.ppm", nx, nz, 8000, 1000);
	}
	std::printf(bad ? "FAILED (%d)\n" : "ok\n", bad);
	return bad ? 1 : 0;
}
