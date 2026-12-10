// The tutorial (the browser's missions/tutorial.js): first time at the helm,
// in the go-fast, off Miami Beach in a light breeze. One thing at a time:
// open the throttle, steer for the sea buoy, change the view, open her up to
// 20 kt, run in through the channel buoys, slow down before the jetties,
// stop. Each step says the key and the gamepad control for it.
//
// IALA region B (the Americas): coming in from sea, red buoys are on your
// starboard (right) hand: "red right returning".
#pragma once

#include "Mission.h"

#include <array>

namespace ss
{
class TutorialMission : public Mission
{
public:
	TutorialMission();

	void Start(MissionWorld& world) override;
	void Tick(double dt, MissionWorld& world) override;
	std::string Readout() const override;

	/** The pairs of channel buoys, from seaward in: where she crossed each pair's line, metres off it (-1 not yet). */
	std::array<double, 4> gates{{-1, -1, -1, -1}};
	int bumps = 0;
	double fastAtJetties = -1;  // her speed passing the jetties when not slowed yet, -1 none
	double topSpeed = 0;

protected:
	std::vector<ScoreItem> ScoreItems() const override;

private:
	Vessel* v = nullptr;
	int cam0 = 0;
	bool bumping = false;
};
} // namespace ss
