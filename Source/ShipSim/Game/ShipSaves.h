// Saved games (the browser's game/saves.js): three slots, each a JSON file
// in Saved/SaveGames. A save keeps every boat as it was (where she is, how
// she lies, her way through the water, the helm and throttle, engines, fuel,
// anchor, autopilot, radio), which boat you were driving, your lights, the
// view and the waypoint.
//
// Not kept: the weather (it changes on its own), the AI traffic (it is made
// afresh round you) and jobs (a job starts from its briefing; you can't save
// in the middle of one).
#pragma once

#include "CoreMinimal.h"

class AShipGameMode;

struct FShipSaves
{
	static constexpr int32 kSlots = 3;
	/** Test runs keep their saves apart from the player's. */
	static bool bTesting;
	struct FInfo { bool bUsed = false; FString Boat, Where; FDateTime SavedAt; };

	static FInfo Peek(int32 Slot);
	static bool Write(int32 Slot, AShipGameMode& Game);
	/** Put the boats back as the save had them. */
	static bool Load(int32 Slot, AShipGameMode& Game);
	static void Delete(int32 Slot);
};
