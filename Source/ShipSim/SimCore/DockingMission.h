// Docking (the browser's missions/docking.js): bring the superyacht alongside
// the T-head at Miami Beach Marina, starboard side to, with 12 knots blowing
// off the berth, and make her fast.
#pragma once

#include "Lines.h"
#include "Mission.h"
#include "Pier.h"

#include <memory>
#include <vector>

namespace ss
{
class DockingMission : public Mission
{
public:
	DockingMission();

	void Start(MissionWorld& world) override;
	void Tick(double dt, MissionWorld& world) override;
	void LinesKey(MissionWorld& world) override;
	std::string Readout() const override;
	void Stop(MissionWorld& world) override;

	Pier pier;
	double berthHeading = 0;
	std::vector<std::unique_ptr<Line>> lines;
	int contacts = 0;
	double worstContact = 0;

	/** Where she lies against the berth: along the face (m), off it (m), heading out (deg). */
	struct Geometry { double along = 0, off = 0, gap = 0, headingOut = 0; };
	Geometry Where() const;
	const Vessel* Yacht() const { return yacht; }

protected:
	std::vector<ScoreItem> ScoreItems() const override;

private:
	void SendLines(MissionWorld& world);

	Vessel* yacht = nullptr;
	bool inContact = false;
	double hold = 0;
	Geometry final;
	bool hasFinal = false;
};
} // namespace ss
