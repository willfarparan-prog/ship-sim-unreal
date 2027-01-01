// Water against the hull (the browser's water/bowwave.js).
//
// The wake simulation is too coarse (a cell is 0.7 m or more) to show what
// happens right at the hull, so each boat near the camera gets a thin strip
// of water down each side, from the stem to the quarter, drawn over the sea:
//   - At the bow, the bow wave of Noblesse et al.: a crest whose height is
//     set by speed, draft and how bluff the bow is, reached along a parabola
//     from the stem, which then leaves the hull and runs off at ~20 degrees.
//     Bluff bows break it into heaving white water; fine bows throw a glassy
//     sheet that turns white only at its crest.
//   - Along the sides there is a low band of churned water.
//   - Whenever the hull and a wave meet hard (the water climbing the side
//     fast, as when the bow pitches into an oncoming crest), the water piles
//     up against it, by about Cr w^2 / 2g, Cr ~ 3 at a bow driving into it.
//     The heap is white, and the white water it throws down stays on the sea
//     around the bow (the wake simulation).
// The strip follows the real waterline: every frame each station finds the
// height where the water meets the hull section, so a planing bow that rises
// clear has no bow wave there. Only water lifted above the sea is drawn
// (alpha), so its edges melt into the ocean.
//
// Each boat's sections and how far her model reaches out at each height come
// from Content/Data/bowwave.json (Tools/export/bowwave.mjs).
//
// That is the browser's strip, which Tools/parity/bowwave.sh still checks
// (Vessel::classicHydro). The game draws a finer one, the skin, from the same
// stations: the crest leans out over its face and breaks up into lumps that run
// aft, it is white where the water tumbles and only milky where it does not, and
// it starts where the bow really enters the water. Its height is that of the
// steady wave less what breaking takes out of it, from the angle at which the
// whole forebody opens rather than the blunt nose of the stem alone. Spray comes
// off the crest as it tumbles, and in sheets off a bow that drives into a wave.
#pragma once

#include "SimJson.h"
#include "SimMath.h"

#include <cstdint>
#include <functional>
#include <string>
#include <vector>

namespace ss
{
class Sea;
class Spray;
class Vessel;

struct BowWaveHull
{
	struct Station
	{
		double s = 0, z = 0, w = 0, keel = 0, deck = 0, dhw = 0, profY0 = 0;
		std::vector<double> secX, secY;  // the section's outline, keel to deck
		std::vector<double> prof;        // how far out the model reaches, by height
	};
	std::string id;
	double entrance = 0;  // waterline half-angle at the stem, radians
	std::vector<Station> st;
	// Her foam ribbon (the browser's vessels/wake.js), for when she is not the boat you drive.
	double wakeWidth = 4, wakeLife = 30, wakeSpread = 0.25, wakeInterval = 0.25;
};
std::vector<BowWaveHull> LoadBowWaveHulls(const Json& root);

/**
 * Where the water meets a hull now, for the foam against it: her wet length
 * (between the foremost and the aftermost section the water reaches) and how
 * far out the water's edge lies along it, each side. A bow lifted clear, or a
 * boat in the air, has none there.
 */
struct HullLine
{
	static constexpr int N = 8;  // points along the wet length, from its after end forward
	bool wet = false;            // some of her is in the water
	double x = 0, z = 0;         // the middle of the wet length (world, m)
	double halfLength = 0;       // half the wet length (m)
	double out[2][N] = {};       // from the line through her middle to the water's edge (m): starboard, port
	double aft = -1, fore = 1;   // the wet length's ends as shares of half her length, + forward of amidships
};
/** The waterline of a hull lying at pos, turned by q, in the sea as it is now. */
HullLine FindHullLine(const BowWaveHull& hull, const Vessel& v, Sea& sea, const Vec3& pos, const Quat& q);

class BowWave
{
public:
	static constexpr int NS = 32;  // stations along the hull, packed toward the bow
	static constexpr int NR = 10;  // rows from the hull outwards
	static constexpr int kVerts = 2 * (NS + 1) * NR;

	explicit BowWave(const BowWaveHull& hull);

	/** A frame: the strip where the water meets the hull now. Positions are world minus the origin. */
	void Update(const Vessel& v, double dt, Sea& sea, double originX = 0, double originZ = 0);
	/** The same, with her drawn where she is drawn (between two ticks). */
	void Update(const Vessel& v, double dt, Sea& sea, const Vec3& pos, const Quat& q, double originX = 0, double originZ = 0);
	/** Not drawn: its saved waterlines go stale while away. */
	void Hide();

	// What to draw: kVerts of each (x, y, z interleaved for positions and normals).
	std::vector<float> position, normal, foam, alpha, flow;  // flow: metres aft of the stem, metres out
	static const std::vector<uint32_t>& Indices();
	bool visible = false;
	double flowPast = 0;  // how far the water has streamed past the hull (m), for the foam pattern
	double time = 0, scale = 1;

	// The skin (see the top), side by side: starboard, then port; each row from
	// the hull outwards. foam: how white; churn: how full of bubbles the water
	// under it is; body: how solidly the lifted water itself shows.
	static constexpr int MS = 3 * NS, MR = 18;
	static constexpr int kSkin = 2 * (MS + 1) * MR;
	std::vector<float> skinPos, skinNormal, skinFlow, skinFoam, skinChurn, skinBody;
	static const std::vector<uint32_t>& SkinIndices();
	double grain = 1;  // the size of the lumps on it (m), fixed for each boat

	/** The breaking crest, for the foam it leaves on the sea (Game/ShipWakeField): metres from where the bow enters the water. */
	struct Breaker
	{
		double enter = 0;   // where that is, metres aft of the stem
		double start = 0;   // the crest leaves the hull
		double width = 0;   // of the white water
		double amount = 0;  // 0..1, how much of it there is
	};
	Breaker breaker;

	// Optional: crest spray goes here; a slam's white water is handed on (to the wake simulation).
	Spray* spray = nullptr;
	std::function<void(double x, double z, double r, double amount)> splash;

private:
	const BowWaveHull& hull;
	std::vector<double> hgt, dImm, dImmS, slam, wl, crest, sprayAcc;
	double fwd = 0, lat = 0;
	bool fresh = true;
	uint32_t seed = 12345;
	double Random();
	void Normals();

	/** What a station hands to the skin. */
	struct Row
	{
		static constexpr int A = 4, K = 5;
		Vec3 p, n;
		double wet = 0, X = 0, h = 0, crest = 0, off = 0, cw = 0.5, Wc = 1, Wt = 1, slam = 0, ph = 0, rise = 0, end = 1, top = 0.1;
		double water[A] = {};  // the sea from the hull out to the strip's edge
		double climb[K] = {};  // how far the hull reaches out above the waterline, up to `top`
	};
	std::vector<Row> rows;
	double opening = 0;        // the forebody's half angle at the waterline, radians
	double entry[2] = {0, 0};  // where each side enters the water, metres aft of the stem, smoothed
	double tumble[2] = {0, 0}; // how much of each side's wave breaks, 0..1
	void Skin(double U, double plane);
	void Throw(const Vessel& v, double dt, const Row& r, int k, double ds, double tumbling, double wUp, double bowness, double whisk);
};
}  // namespace ss
