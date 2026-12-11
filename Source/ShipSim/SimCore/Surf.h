// The beaches: the shape of a sandy beach, the sea bed off it and the surf that
// breaks on it. The boats float on these numbers (here), the water material
// draws them (Tools/unreal/surf.hlsl, kept in step by hand) and the beach mesh
// is built to them (Game/ShipWorld).
//
// Distances are from the coastline (World::shore), + out to sea. Which shores
// are sandy beaches is World's call (Segment::wa, wb: 0 not at all, 1 fully).
//
// The sea bed off a beach shelves away as sand settles (Dean's equilibrium
// profile, h = A x^(2/3)), steeper right at the water's edge and with a sand bar
// out where the bigger waves break. The surf comes in square to the beach (the
// crests follow the lines of equal distance from it), slowing as the water
// shallows (shallow-water speed, sqrt(g h)), so the crests close up; it grows
// as it slows (Green's law, H ~ h^(-1/4)), steepens, and breaks once it is
// about three quarters as high as the water is deep; then it runs in as a bore
// of white water, smaller as the water shallows, to nothing at the edge.
// Every crest has its own height, in sets of bigger ones.
#pragma once

#include <cstdint>
#include <vector>

namespace ss
{
class World;

namespace surf
{
constexpr double kPlainWaterline = 7.0;   // m off the coastline where an ordinary shore meets the sea
constexpr double kBeachWaterline = 27.6;  // m off it where a sandy beach does (the beach rises inland of it)
constexpr double kDeanA = 0.12;           // m^(1/3): the profile's steepness, fine to medium sand
constexpr double kDeanS0 = 0.373;         // m: makes the slope at the edge 1 in 9, the beach face's
constexpr double kBarAt = 90, kBarWidth = 16, kBarHeight = 0.9;  // the sand bar: where, how wide, how high (m)
constexpr double kGamma = 0.75;           // breaking: wave height over depth
constexpr double kSurfFull = 250;         // m out from the edge where the surf is at full height
constexpr double kSurfFrom = 450;         // m out where it begins
constexpr double kFarBlend0 = 250, kFarBlend1 = 600;  // m out over which the profile gives way to the depth survey

/** Where the water meets the shore (m off the coastline), for a shore this much a sandy beach. */
inline double Waterline(double w) { return kPlainWaterline + (kBeachWaterline - kPlainWaterline) * w; }
/** The beach's sea bed s metres out from its waterline (m deep). */
double Profile(double s);
/** The depth (m) d metres off the coastline (+ out to sea) of a shore this much
 *  a beach (w), where the depth survey reads `grid`. 0 where it is dry. */
double BedDepth(double d, double w, double grid);

struct Params
{
	double height = 0.7;  // m: the surf's height before it feels the bottom
	double period = 8;    // s
};
/** The surf's height and period for the open sea's significant height (m) and swell period (s). */
Params ParamsFor(double sigHeight, double swellPeriod);

struct Wave
{
	double eta = 0;       // m: the surface, above or below still water
	double slope = 0;     // m a metre outward (d eta / d d)
	double breaking = 0;  // 0..1: unbroken, breaking, broken white water
	double age = 0;       // s since this crest passed
	double front = 0;     // 0..1 of a wave length: the share of it that is the front face
	double cycle = 0;     // 0..1 through this wave (0 the trough before it)
	double crest = 0;     // which crest (a whole number)
	double height = 0;    // m: this crest's height here
};
/** The surf at sim (x, z), d metres off the coastline of a shore this much a
 *  beach, the survey's depth there `grid`, at sea time t (seconds, wrapped at an
 *  hour as the material's clock is). */
Wave Sample(double d, double w, double grid, double x, double z, double t, const Params& p);
/** One row of the shore's mesh, round each island: d metres off the coastline
 *  (+ out to sea), h above still water, its colour (linear) and how wet (0..1),
 *  for a sandy beach and for an ordinary shore. A shore partly a beach lies
 *  between the two. From the back of the dune, over the dry sand to the
 *  waterline and down the beach's sea bed (Profile). */
struct ShoreRow
{
	double beachD, beachH;
	float beachColour[4];
	double plainD, plainH;
	float plainColour[4];
};
const std::vector<ShoreRow>& ShoreRows();

/** The surf's height at (x, z) (0 away from beaches): what the boats feel. */
double HeightAt(const World& world, double x, double z, double t, const Params& p);
} // namespace surf
} // namespace ss
