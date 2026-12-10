// Career (the browser's game/career.js): you start with the go-fast and earn
// the rest of the fleet by doing the jobs. Progress is read from the jobs'
// best scores, so it can never disagree with them.
//
//   tutorial        "First time at the helm" (go-fast)  -> the tug, the tow
//   tow-container   the dead ship off Bal Harbour (tug) -> the superyacht, docking
//   dock-yacht      alongside at the marina (superyacht) -> the tanker
//   5 stars in all                                      -> the container ship
//
// A later job counts for the earlier ones. Free play unlocks everything (for
// trying boats out); it doesn't touch the career's progress. Kept in the
// game's user settings (GameUserSettings.ini, [ShipSim.Career]).
#pragma once

#include "CoreMinimal.h"

class FShipCareer
{
public:
	struct FBest { int32 Score = -1, Stars = 0; };

	bool bFreePlay = false;
	/** Testing runs neither read nor write the player's progress. */
	bool bKeep = true;

	void Load();
	FBest Best(const FString& Mission) const;
	/** A finished job's mark: kept if it beats the best. True if it did. */
	bool Record(const FString& Mission, int32 Score, int32 Stars);
	int32 Stars() const;

	bool BoatUnlocked(const FString& Boat) const;
	bool MissionUnlocked(const FString& Mission) const;
	/** How a boat or job is earned ("Finish the tutorial"). */
	static FString BoatHow(const FString& Boat);
	static FString MissionHow(const FString& Mission);

	void SetFreePlay(bool bOn);
	/** Everything earned and not yet announced, as "boats:tug", "missions:dock-yacht". Marks them seen. */
	TArray<FString> NewlyUnlocked();
	/** Forget the job bests and the unlocks (saved games stay). */
	void ResetProgress();

private:
	TMap<FString, FBest> Bests;
	TSet<FString> Seen;
	void Save() const;
};
