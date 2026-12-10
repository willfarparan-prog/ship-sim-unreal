// Towing (the browser's missions/tow.js): a 220 m container ship has lost her
// engine off Bal Harbour and is drifting toward the shoals in a fresh
// easterly. Get the tug's towline onto her bow, drag her out to the anchorage
// and bring her up so she can anchor.
//
// One tug of 70 t bollard pull against 66,000 t of ship: a nylon towline that
// stretches, snatches and parts past its breaking load, and a tug dragged over
// on her side if the line gets round abeam while she goes ahead (girting).
#pragma once

#include "Lines.h"
#include "Mission.h"

#include <memory>

namespace ss
{
class TowMission : public Mission
{
public:
	TowMission();

	void Start(MissionWorld& world) override;
	void Tick(double dt, MissionWorld& world) override;
	void LinesKey(MissionWorld& world) override;
	std::string Readout() const override;
	void Stop(MissionWorld& world) override;
	Vessel* Casualty() const override { return ship; }
	bool StatusOf(const Vessel& v, NavStatus& out) const override;

	double anchorageX = 0, anchorageZ = 0, anchorageR = 350;
	std::unique_ptr<Line> towline;
	int spares = 1, contacts = 0, parted = 0;
	double worstContact = 0, maxHeel = 0, peakLoad = 0;
	double closestToBeach = 1e30, leastWater = 1e30;

	/** The towing hook and the casualty's bow, where they are now. */
	Vec3 HookWorld() const;
	Vec3 BowWorld() const;
	const Vessel* Tug() const { return tug; }

protected:
	std::vector<ScoreItem> ScoreItems() const override;

private:
	void Slip(MissionWorld& world);

	Vessel* tug = nullptr;
	Vessel* ship = nullptr;
	Vec3 hook, bow;
	bool inContact = false;
	double hold = 0, final = 0;
};
} // namespace ss
