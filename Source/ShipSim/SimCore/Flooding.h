// Damage and flooding (the game's forces only): the hull below the deck is cut
// by watertight bulkheads into compartments along her length, each made of the
// hull's own columns. A hard collision or grounding holes the compartment it
// strikes; the sea runs in through the hole as fast as the head of water over
// it drives it (Torricelli: Q = Cd A sqrt(2 g h)), and back out if the water
// inside stands higher. Inside, the water lies level at whatever height holds
// it at her attitude, so it runs to the low side as she heels (its free
// surface) and weighs her down where it lies: she lists, trims, loses
// stability and, if enough compartments fill, sinks. Pumps take some out. A
// compartment whose deck goes under the sea takes water in through its vents
// and hatches (down-flooding), more once she lies far over and her doors go
// under: so flooding spreads as she settles, and a capsized boat fills.
// Water in the engine room stops the engines.
#pragma once

#include "SimMath.h"

#include <vector>

namespace ss
{
class Vessel;

class Flooding
{
public:
	struct Room
	{
		std::vector<int> pillars;   // the hull's columns in it
		double zFore = 0, zAft = 0; // its bulkheads, body z from G
		double capacity = 0;        // m^3 of water it can hold (its permeability counted)
		double deckArea = 0;        // m^2
		double water = 0;           // m^3 in it now
		double level = -1e30;       // world height of the water's surface in it
		Vec3 centre;                // the water's centre, from G (world axes)
		double inflow = 0;          // m^3/s through holes and openings, last step (- out)
	};
	struct Breach { int room = 0; Vec3 r; double area = 0, flow = 0; };

	std::vector<Room> rooms;
	std::vector<Breach> breaches;
	/** Which room the engines are in. */
	int engineRoom = -1;
	/** How much of a room's volume water can fill (the rest is cargo, machinery, structure). */
	double permeability = 0.85;
	/** m^3/s her bilge pumps move, all together. */
	double pumpRate = 0;
	bool pumps = true;

	// Together, from the last Update.
	double volume = 0;  // m^3 of floodwater
	Vec3 centre;        // its centre, from G (world axes)
	double inflow = 0, pumping = 0;  // m^3/s
	/** 1 while the engines run as usual, down to 0 once the engine room is flooded. */
	double engines = 1;
	/** Lost: the deck has gone under for good. */
	bool sunk = false;

	void Init(const Vessel& v, double load);
	void Reset();
	/** A hole of `area` m^2 at r (body axes, from G), in the room there. */
	void Hole(const Vec3& r, double area);
	/**
	 * Struck at r (world axes, from G) closing at `speed` m/s: holed if it
	 * was hard enough, on her side at the waterline or, aground, in her bottom.
	 */
	void Hit(const Vessel& v, const Vec3& r, double speed, bool bottom);
	/** Once a step: the flows, the pumps, and where the water lies. */
	void Update(Vessel& v, double dt);
	double Tonnes() const { return volume * kRho / 1000; }
	bool Holed() const { return !breaches.empty(); }
	/** The room at body z (from G), or -1 outside her. */
	int RoomAt(double z) const;

private:
	/** Water (m^3) below world height h in room i, and its centre from G (world). */
	double Below(const Vessel& v, const Room& room, double h, Vec3& c) const;
	void Settle(const Vessel& v, Room& room);
	std::vector<double> deckLen;  // each hull column's height to its deck
};
} // namespace ss
