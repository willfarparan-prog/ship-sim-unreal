// A T-head pier as data (the browser's missions/pier.js): what boats hit, the
// fenders along its face, the bollards lines are made fast to, and the boxes
// it is drawn from. The head's face (away from the shore) is the berth.
#pragma once

#include "Fenders.h"
#include "World.h"

#include <vector>

namespace ss
{
struct Bollard { double x, y, z; };
/** A slab of deck: its middle, and its size along the shore and out from it. */
struct DeckBox { double x, z, lenAlong, lenOut; };

struct Pier
{
	double shoreX = 0, shoreZ = 0;
	double alongX = 1, alongZ = 0;  // unit vector along the shore
	double outX = 0, outZ = 1;      // from the shore out over the water
	double centreX = 0, centreZ = 0, deck = 2, faceOff = 0;
	double faceX = 0, faceZ = 0, faceLength = 0;  // the middle of the berth face
	std::vector<Segment> obstacles;
	std::vector<FenderLine> fenders;
	std::vector<Bollard> bollards;
	std::vector<DeckBox> boxes;
	double runAX = 0, runAZ = 0, runBX = 0, runBZ = 0;  // the ends of the fender run
	// A marked berth (where the boat's centre lies alongside), and a dredged basin.
	bool hasBerth = false;
	double berthX = 0, berthZ = 0, berthLength = 0;
	bool hasBasin = false;
	Basin basin;

	/** The point s metres along the face, o metres out from it. */
	void OnFace(double s, double o, double& x, double& z) const;
	/** Is (x, z) within r of anything solid here? */
	bool Near(double x, double z, double r) const;
};

Pier THeadPier(double shoreX, double shoreZ, double alongX, double alongZ, double outX, double outZ, double reach = 60, double headLength = 90);
} // namespace ss
