// Plays the browser's bow-wave runs (Tools/export/bowwave.mjs) again in C++
// and compares the strip along each hull: where its corners are, how white
// and how see-through. Build and run with Tools/parity/bowwave.sh.
#include "BoatDef.h"
#include "BowWave.h"
#include "Sea.h"
#include "Vessel.h"

#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>

using namespace ss;

static std::string ReadText(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	if (!in)
	{
		std::fprintf(stderr, "could not read %s\n", path.c_str());
		std::exit(2);
	}
	return buf.str();
}

static Json ReadJson(const std::string& path)
{
	Json j;
	if (!Json::Parse(ReadText(path), j))
	{
		std::fprintf(stderr, "bad JSON in %s\n", path.c_str());
		std::exit(2);
	}
	return j;
}

int main(int argc, char** argv)
{
	ss::Vessel::classicHydro = true;  // the recorded runs were made with the browser's forces
	const std::string root = argc > 1 ? argv[1] : ".";
	const std::vector<BoatDef> boats = LoadBoats(ReadJson(root + "/Content/Data/boats.json"));
	const std::vector<BowWaveHull> hulls = LoadBowWaveHulls(ReadJson(root + "/Content/Data/bowwave.json"));
	const Json ref = ReadJson(root + "/Tools/parity/reference-bowwave.json");
	int failures = 0, frames = 0;
	long values = 0;
	double worstP = 0, worstF = 0, worstA = 0, worstPos = 0;
	const Json& runs = ref["runs"];
	for (size_t r = 0; r < runs.Size(); r++)
	{
		const Json& run = runs.At(r);
		const std::string id = run["id"].Str();
		const BoatDef* def = nullptr;
		const BowWaveHull* hull = nullptr;
		for (const BoatDef& b : boats)
			if (b.id == id) def = &b;
		for (const BowWaveHull& h : hulls)
			if (h.id == id) hull = &h;
		if (!def || !hull)
		{
			std::printf("  FAIL no data for %s\n", id.c_str());
			failures++;
			continue;
		}
		TestSea sea;
		sea.AddWave(1.2, 6, 200);
		Vessel v(*def, sea);
		v.Place(0, 0, 20);
		BowWave wave(*hull);
		const Json& want = run["frames"];
		size_t next = 0;
		double boatP = 0, boatF = 0, boatA = 0;
		for (int i = 0; i < 20 * 60 && next < want.Size(); i++)
		{
			v.throttleCmd = 1;
			v.steerCmd = i > 600 ? 0.4 : 0;
			sea.time += kTick;
			v.Tick(kTick);
			wave.Update(v, kTick, sea);
			const Json& w = want.At(next);
			if (static_cast<int>(w["i"].Num()) != i) continue;
			next++;
			frames++;
			const Json& pos = w["pos"];
			const double dPos = std::hypot(v.pos.x - pos.At(0).Num(), v.pos.z - pos.At(2).Num());
			worstPos = std::max(worstPos, dPos);
			if (wave.visible != w["visible"].Truthy())
			{
				std::printf("  FAIL %s frame %d: drawn %d, browser %d\n", id.c_str(), i, wave.visible, w["visible"].Truthy());
				failures++;
			}
			const Json& P = w["P"];
			const Json& F = w["F"];
			const Json& A = w["A"];
			for (int k = 0; k < BowWave::kVerts; k++)
			{
				for (int c = 0; c < 3; c++) boatP = std::max(boatP, std::abs(wave.position[k * 3 + c] - P.At(k * 3 + c).Num()));
				boatF = std::max(boatF, std::abs(wave.foam[k] - F.At(k).Num()));
				boatA = std::max(boatA, std::abs(wave.alpha[k] - A.At(k).Num()));
				values += 5;
			}
		}
		std::printf("%-10s %zu frames: corners within %.4f m, foam %.4f, alpha %.4f (boat %.4f m from the browser's)\n", id.c_str(), next, boatP, boatF,
			boatA, worstPos);
		worstP = std::max(worstP, boatP);
		worstF = std::max(worstF, boatF);
		worstA = std::max(worstA, boatA);
		if (boatP > 0.005 || boatF > 0.005 || boatA > 0.005)
		{
			std::printf("  FAIL %s differs\n", id.c_str());
			failures++;
		}
	}
	std::printf("%d frames, %ld values compared; worst: corners %.4f m, foam %.4f, alpha %.4f\n", frames, values, worstP, worstF, worstA);
	if (failures)
	{
		std::printf("%d bow-wave checks failed\n", failures);
		return 1;
	}
	std::printf("all bow-wave checks passed\n");
	return 0;
}
