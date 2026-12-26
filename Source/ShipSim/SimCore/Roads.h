// The real roads (OpenStreetMap, Tools/roads/extract.py writes roads.bin),
// fitted to the game's coastline and made into meshes: the road surface, the
// embankments of causeways, bridge decks with their parapets and piers.
//
// The coastline is coarse (Natural Earth with a hand-traced Miami), so a road
// can fall in the sea or on the sand. Near a sandy beach it is pushed inland
// behind the dune; on other shores a road a little way out over the water is
// drawn on an embankment (as the causeways and bay islands are); one far out
// that is no bridge or causeway is left out.
#pragma once

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <unordered_set>
#include <vector>

namespace ss
{
class World;

struct RoadSet
{
	enum Kind : uint8_t { Motorway, Trunk, Primary, Secondary, Tertiary, Link, Street };
	enum Flag : uint8_t { OneWay = 1, Bridge = 2, Causeway = 4, Roundabout = 8 };
	enum Style : uint16_t { CentreLine = 1, EdgeLines = 2, LaneLines = 4 };
	/** look: 1 left verge rough grass (else lawn), 2 right verge rough, 4 brick-paver sidewalks. */
	enum Look : uint8_t { RoughLeft = 1, RoughRight = 2, Pavers = 4 };
	struct Road
	{
		uint8_t kind = 0, lanes = 1, flags = 0;
		int8_t layer = 0;
		float half = 3;  // half the carriageway, kerb to kerb, m
		uint16_t style = 0;
		float verge[2] = {0, 0}, walk[2] = {0, 0};  // m, left and right of the way of travel
		uint8_t look = 0;
		int first = 0, count = 0;
		/** Kerb to the outside of the sidewalk, on side 0 (left) or 1 (right). */
		float Side(int side) const { return verge[side] + walk[side]; }
		/** Half the whole width, sidewalks and all, on the wider side. */
		float Outer() const { return half + (Side(0) > Side(1) ? Side(0) : Side(1)); }
	};
	std::vector<Road> roads;
	std::vector<float> x, z;           // sim metres
	std::vector<float> junction;       // metres: half carriageway of the widest other road meeting at the point (0: none)
	std::vector<uint8_t> sides;        // where those roads leave: 1 left, 2 right

	/** roads.bin; false if it is not one. */
	bool Load(const unsigned char* data, size_t size);
};

/** The paved ground (OpenStreetMap, Tools/roads/paved.py writes paved.bin): parking
 *  lots, port yards and aprons, cut in triangles; and the concrete piers. */
struct PavedSet
{
	enum Kind : uint8_t { Lot, ConcreteLot, Yard, Pier };
	struct Area
	{
		uint8_t kind = 0;
		float axis = 0;  // radians from sim x towards z: the way its longest side runs
		int first = 0, count = 0;          // its triangles' corners in 'index'
		int ringFirst = 0, ringCount = 0;  // its outline, points in order
	};
	std::vector<Area> areas;
	std::vector<float> x, z;  // sim metres
	std::vector<int> index;
	/** paved.bin; false if it is not one. */
	bool Load(const unsigned char* data, size_t size);
};
/** One piece of the roads, for one square of the map: triangles in sim metres
 *  (x east, y up, z south) from (ox, oz). */
struct RoadMesh
{
	double ox = 0, oz = 0;
	long long key = 0;  // roads::SquareKey of its square and tier
	/** 0: motorways to tertiary roads, bridges and causeways (seen from far off); 1: streets. */
	int tier = 0;
	std::vector<float> pos, normal;  // 3 a vertex
	// UV2.y, the surface: 0 a main road's asphalt, 1 a street's, 2 embankment rock,
	// 3 bridge and pier concrete, 4 verge and sidewalk, 5 a parking lot's asphalt,
	// 6 a parking lot's concrete, 7 a port yard's or apron's concrete.
	// Asphalt: UV0 metres across from the middle (signed, right positive), metres
	//   along (wrapping); UV1 half carriageway, lanes + 16 x style; UV2.x how much
	//   the markings show (0 at a junction).
	// Verge and sidewalk: UV0 metres out from the kerb, metres along; UV1 the verge
	//   and sidewalk widths; UV2.x 1 rough grass, + 2 pavers, + 4 mirrored (left side).
	// Rock and concrete: UV0 metres across and down the face (a pier's deck: metres
	//   along and across it).
	// Lots and yards: UV1 where their pattern starts, metres along and across their
	//   axis (wrapped at 54); UV3 the axis. (The material works out the rest from
	//   the world position: their UVs would be too coarse in half floats.)
	// UV3: the way UV0.x grows, in sim x and z (for the normal maps).
	std::vector<float> uv0, uv1, uv2, uv3;  // 2 a vertex
	std::vector<int> index;
	int Vertices() const { return static_cast<int>(pos.size() / 3); }
};

/** A stretch of road on land, for keeping the city's boxes off it. */
struct RoadStrip { float ax, az, bx, bz, half; };

struct RoadStats
{
	double km = 0, kmLand = 0, kmShifted = 0, kmEmbankment = 0, kmBridge = 0, kmDropped = 0;
	int meshes = 0, vertices = 0, triangles = 0;
};

namespace roads
{
/** Height of the land (the browser's LAND_H) and of a road surface on it. */
constexpr double kLand = 2.5, kLift = 0.2;
/** How far the kerb raises the verge and sidewalk over the road beside them (m),
 *  and how much lower their outside edge is (they fall a little towards it). */
constexpr double kKerb = 0.15, kKerbFall = 0.05;
/** How far the lawn behind a sidewalk slopes down to the land (m). */
constexpr double kBerm = 1.5;
/** The map squares the meshes are cut into (m). */
constexpr double kSquare = 2000;

/** What becomes of one point of a road against the coast: on land, moved inland,
 *  over water near the shore (an embankment, or a bridge), left out, or far out over
 *  the water (left out unless the road links land to land: FitAll). */
enum class Fit : uint8_t { Land, Shifted, Water, Dropped, Far };
/** Fit (x, z) to the coastline: it may move it inland. */
Fit FitPoint(const World& world, bool bridge, bool causeway, double& x, double& z);
/** Every point of every road fitted to the coast once, and the squares each road spans. */
struct Fitted
{
	std::vector<double> x, z;
	std::vector<Fit> fit;
	std::vector<int> span;  // 4 a road: the squares it spans, a0, b0, a1, b1
	// Bridges: each road's rise over the ground and the length of its ramps (m),
	// and how far each point is from the bridge's ends, through the other pieces
	// of the same bridge (so a bridge in several pieces rises once).
	std::vector<float> rise, ramp, fromEnd;
};
/** Fit every point (FitPoint), with the causeways the map doesn't name found: a run
 *  of main roads out over the water that reaches land across it at both ends stays,
 *  as an embankment (the Venetian Causeway). */
Fitted FitAll(const RoadSet& set, const World& world);

/** 0: seen from far off (motorways to tertiary roads, bridges, causeways); 1: streets. */
int Tier(const RoadSet::Road& road);
/** The map square of (x, z) and a key for it with a tier. */
inline long long SquareOf(double v) { return static_cast<long long>(std::floor(v / kSquare)); }
inline long long SquareKey(long long a, long long b, int tier) { return ((a + 100000) * 200003 + (b + 100000)) * 2 + tier; }

/** Every point of the paved ground fitted to the coast: lots and yards as roads
 *  are (Land, Shifted inland, or out over the water and left out); a pier's points
 *  Land or Water. (Only x, z and fit are filled.) */
Fitted FitPaved(const PavedSet& paved, const World& world);
/** A pier's deck, over the water (m). */
constexpr double kPierDeck = 2.3;
/** The meshes of the squares in 'only' (each a SquareKey; every square if null),
 *  with the paved ground if given. */
std::vector<RoadMesh> Build(const RoadSet& set, const Fitted& fitted, const std::unordered_set<long long>* only = nullptr, RoadStats* stats = nullptr,
	const PavedSet* paved = nullptr, const Fitted* pavedFit = nullptr);
/** The squares (SquareKeys) to draw round (x, z): a square of tier t if any of it
 *  is within radius[t]. */
std::unordered_set<long long> Around(double x, double z, const double radius[2]);
/** The stretches of road on land (not bridges). */
std::vector<RoadStrip> Strips(const RoadSet& set, const Fitted& fitted);
} // namespace roads
} // namespace ss
