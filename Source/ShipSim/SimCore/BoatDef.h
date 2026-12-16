// A boat as the sim knows it, read from Content/Data/boats.json
// (written by Tools/export/boats.mjs from the browser's fleet).
#pragma once

#include "SimJson.h"
#include "SimMath.h"

#include <string>
#include <utility>
#include <vector>

namespace ss
{
struct PillarDef { double x = 0, y = 0, z = 0, area = 0, top = 0; bool house = false, capped = false; };
struct CellDef { double x = 0, z = 0, floor = 0, area = 0, tau = 6; };
/** The hull's flare at one station of the columns: the section from the
 *  waterline breadth out to the deck edge (x, y pairs, starboard, model
 *  coordinates), dz long. */
struct FlareDef { double z = 0, dz = 0; std::vector<std::pair<double, double>> pts; };
struct EdgeDef { double x = 0, y = 0, z = 0, len = 0, sillY = 0, ports = 0; };

struct PhysicsDef
{
	// KG is the centre of gravity's height the game uses: a tuned figure where
	// boats.json has one (physics.tuned), else the browser's; classicKG is the
	// browser's, for its forces (Vessel::classicHydro) and its recorded runs.
	double KG = 0, classicKG = 0, kRoll = 0, kPitch = 0, kYaw = 0;
	double topSpeedKts = 10, bollardPull = 0;
	bool vectorSteering = false;
	double maxSteer = 35, steerRate = 3, engineLag = 2, rudderArea = 0;
	double trimAft = 0, windSide = 1, windFront = 1, windCEz = 0;
	double swayDrag = 1, hullLift = 1, yawDamping = 1;
	double heaveDamping = 0.35, pitchDamping = 0.15, rollDamping = 0.15;
	double clrY = 0, planing = 0;
	bool autoCenter = false;  // the wheel springs back when let go
	Vec3 prop, rudder;
	bool hasBilge = false;
	double bilgeArea = 0, bilgeR = 0, bilgeCd = 5;
	bool hasFins = false;
	double finArea = 0, finArm = 0, finMaxAngle = 25, finRate = 40, finZero = 0, finDamping = 0.3, finHold = 0;
};

struct SystemsDef
{
	std::vector<std::string> engines;
	double engineSep = 0, maxRpm = 0, idleRpm = 0, startTime = 1;
	double fuelLitres = 0, burnFull = 0;
	bool telegraph = false;
	std::string control;
	bool hasThruster = false;
	double thrusterForce = 0, thrusterAt = 0;
	double hornF = 200;
	double anchorMaxDepth = 50, anchorChain = 100;
};

/** Where a line can be made fast, model coordinates. */
struct FittingDef { std::string name; Vec3 at; };

struct BoatDef
{
	std::string id, name, blurb;
	double L = 0, B = 0, T = 0, deckBow = 0;
	PhysicsDef physics;
	double profileTop = 0, profileMinZ = 0, profileMaxZ = 0;
	std::vector<PillarDef> pillars;  // hull columns, then deckhouse columns
	std::vector<FlareDef> flare;     // above the waterline, outside the columns (not the browser's forces)
	std::vector<Vec3> waterline;     // model coordinates
	std::vector<Vec3> fenderPoints;  // the waterline again, about a metre apart
	double fenderStep = 1;           // and how far apart that is
	std::vector<FittingDef> fittings;
	std::vector<CellDef> cells;
	std::vector<EdgeDef> edges;
	double deckCapacity = 0;
	SystemsDef systems;
	Vec3 eye;
	double chaseDist = 50, chaseHeight = 0.3, chaseTarget = 5;
	double spawnX = 0, spawnZ = 0, spawnHeading = 0;

	static BoatDef FromJson(const Json& j);
};

/** Every boat in boats.json. */
std::vector<BoatDef> LoadBoats(const Json& root);
} // namespace ss
