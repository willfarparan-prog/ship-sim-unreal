// The world the boats sail in (the browser's world/ code): coastline, depths
// with the dredged channel, the Gulf Stream, buoys and place names.
// World x east, z south, metres from the seaward end of Government Cut.
#pragma once

#include "NavAids.h"
#include "SimJson.h"
#include "SimMath.h"

#include <string>
#include <unordered_map>
#include <vector>

namespace ss
{
struct Segment
{
	double ax, az, bx, bz, r, minX, maxX, minZ, maxZ;
	int poly = -1, vertex = -1;  // the island, and its point at a
	float wa = 0, wb = 0;         // how much a sandy beach the shore is at a and b (0..1)
};
struct CoastPoly
{
	std::vector<double> pts;
	double minX, maxX, minZ, maxZ;
	std::string name, region;  // for the chart: whose land it is
	std::vector<bool> cut;     // edges where the land runs on off the map
	double area = 0;
	/** How much a sandy beach the shore is at each point (0..1): shores that face the open sea. */
	std::vector<float> beach;
	/** +1 if the left of each edge (a to b) is the sea: the outward normal is outward * (-dz, dx). */
	double outward = 1;
};
/** A building seen from above, for the chart. */
struct Footprint { double x, z, hw, hd, angle; };
struct Buoy { double x, z; std::string type; };
struct Zone { std::string name; double x, z, r; };
/** A name on the chart: a city, a town, or a stretch of water. */
struct Place { std::string name, kind; double x, z; };
struct Channel { std::vector<double> pts; double half, depth, slope, minX, maxX, minZ, maxZ; };
/** A dredged round basin (a marina), with side slopes down to the sea bed. */
struct Basin { double x = 0, z = 0, r = 0, depth = 0, slope = 5; };

class World
{
public:
	std::vector<CoastPoly> coast;
	std::vector<Segment> shore;
	std::vector<Buoy> buoys;
	std::vector<Footprint> footprints;
	std::vector<Zone> zones;
	std::vector<Place> places;
	std::vector<Channel> channels;
	/** The channel marks and lighthouses beyond the tutorial's buoys, and the channels' centre lines (NavAids.h; may be empty). */
	std::vector<NavAid> navaids;
	std::vector<NavRoute> routes;

	// The sea-bed grid: depth (m) and murk (0..1), row by row from the north.
	std::vector<float> depths, murk;
	int gridW = 0, gridH = 0;
	double gridMinX = 0, gridMinZ = 0, gridSizeX = 1, gridSizeZ = 1;

	void Load(const Json& world, const Json& bathy, const unsigned char* bin, size_t binSize);

	bool IsLand(double x, double z) const;
	/** Shoreline segments within r of (x, z). */
	void ShoreNear(double x, double z, double r, std::vector<const Segment*>& out) const;
	double DistanceToCoast(double x, double z, double maxR) const;
	/** The distance to the nearest coastline within maxR (false: none) and how much a sandy beach it is there. */
	bool CoastInfo(double x, double z, double maxR, double& d, double& w) const;
	/** Off sandy beaches the sea bed shelves up to the sand (Surf.h); off, the survey's
	 *  grid alone, as the browser has it (Tools/parity/tutorial.cpp). */
	bool beachBeds = true;
	/** The natural sea bed (no dredging). */
	double SeabedDepth(double x, double z) const;
	/** Charted depth: 0 on land, else the sea bed with the dredged channels (and basins). */
	double ChartedDepth(double x, double z, const std::vector<Basin>* basins = nullptr) const;
	/** The Gulf Stream (m/s). */
	void CurrentAt(double x, double z, double& ox, double& oz) const;
	std::string ZoneAt(double x, double z) const;
	/** The nearest spot with clear water round a hull of length L. */
	void ClearWater(double& x, double& z, double L) const;

private:
	std::unordered_map<long long, std::vector<int>> segGrid, polyGrid;
	void ClassifyBeaches();
	mutable std::vector<unsigned> stamps;
	mutable unsigned stamp = 0;
};

/** Latitude and longitude (degrees) to sim metres. */
void Project(double lat, double lon, double& x, double& z);
/** Sim metres to latitude and longitude (degrees). */
void Unproject(double x, double z, double& lat, double& lon);
} // namespace ss
