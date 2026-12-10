// A job in the game: the tutorial, towing or docking (the browser's mission wiring in
// main.js): it sets the scene, pauses behind the briefing and the result, and
// keeps what the screen needs. The job itself is SimCore's, and is ticked by
// the session.
#pragma once

#include "CoreMinimal.h"

#include "DockingMission.h"
#include "TowMission.h"
#include "TutorialMission.h"

#include <memory>

class FShipSession;
struct FSimBoat;

class FShipJob : public ss::MissionWorld
{
public:
	enum class ECard : uint8 { None, Briefing, Result };
	/** In the order the browser's Missions page lists them. */
	enum class EKind : uint8 { Tutorial, Towing, Docking };
	static constexpr int32 kKinds = 3;
	static const TCHAR* MissionId(EKind Kind);
	/** A fresh mission of that kind, not started (for its title and blurb). */
	static std::unique_ptr<ss::Mission> Make(EKind Kind);
	/** A yellow mark round an anchorage, and where its lamp is as drawn. */
	struct FMarkBuoy { double X = 0, Z = 0, Shelter = 1; ss::Vec3 Lamp; };

	std::unique_ptr<ss::Mission> Mission;  // null in free sailing
	EKind Kind = EKind::Tutorial;          // this job, or the last one looked at
	ECard Card = ECard::None;
	ss::Debrief Result;
	int32 Best = -1;          // the best mark so far, -1 for none
	bool bNewBest = false;
	TArray<FString> Unlocked; // what this result has earned (boats and jobs, by name)
	int32 Camera = 0;         // the view the player is looking from (the tutorial watches it)
	const ss::Pier* Pier = nullptr;  // standing while the job is
	TArray<ss::Line*> Ropes;
	TArray<FMarkBuoy> Buoys;
	int32 Changes = 0;        // counts up when what stands or hangs changes
	FString Message;          // what the crew last said
	double MessageLeft = 0;

	void Open(FShipSession& InSession, EKind Which);  // set the scene and show the briefing
	void Begin() { Card = ECard::None; }
	void Close();                        // back to free sailing
	void Retry();
	void LinesKey();
	/** After each tick: has it just ended? */
	void AfterTick();
	/** The docking job, if that is the one on. */
	ss::DockingMission* Docking() const { return Mission && Kind == EKind::Docking ? static_cast<ss::DockingMission*>(Mission.get()) : nullptr; }
	/** A card is up: the sea waits behind it. */
	bool Paused() const { return Card != ECard::None; }

	// What the mission asks of the game.
	ss::Vessel* Boat(const char* Id) override;
	void Drive(const char* Id) override;
	void Place(ss::Vessel& V, double X, double Z, double HeadingDeg) override;
	void SetWind(int Preset, double Knots, double FromDeg) override;
	void AddPier(const ss::Pier& NewPier) override;
	void AddLine(ss::Line& Rope) override;
	void RemoveLine(ss::Line& Rope) override;
	void Flash(const std::string& Text) override;
	double Impact(const ss::Vessel& V) override;
	double DistanceToCoast(double X, double Z, double R) override;
	int CameraMode() override { return Camera; }

private:
	FSimBoat* Of(const ss::Vessel& V);

	FShipSession* Session = nullptr;
	bool bWeatherWasChanging = false;
};
