// What the pause menu's Graphics and Weather pages choose (the browser's
// ui/settings.js and ui/weather-page.js), kept between runs in the game's
// user settings (GameUserSettings.ini, [ShipSim.Graphics] and
// [ShipSim.Weather]).
#pragma once

#include "CoreMinimal.h"

class AShipGameMode;

struct FShipSettings
{
	// Quality: low, medium, high, ultra, or custom when the rows below match none.
	FString Preset = TEXT("medium");
	int32 DrawKm = 8;                   // 2, 4, 8, 15, 30
	FString Resolution = TEXT("auto");  // auto, 50, 75, 100 (per cent)
	FString Shadows = TEXT("low");      // off, low, high
	FString Trees = TEXT("near");       // near, far, all: how far off plants cast shadows and sway
	bool bWakeSim = true, bBowWaves = true, bSpray = true, bUnderwater = true, bBuildings = true, bMinimap = true;

	static const TArray<FString>& Presets();     // without custom
	static const TArray<int32>& DrawKms();
	static const TArray<FString>& Resolutions();
	static const TArray<FString>& ShadowLevels();
	static const TArray<FString>& TreeLevels();
	/** How far off (m) plants cast shadows and sway at a Trees level; 0 is everywhere. */
	static double TreeDistance(const FString& Level);

	/** Saved choices; test runs (bKeep false) take the defaults. */
	void Load(bool bKeep);
	void Save() const;
	/** A quality preset's rows. */
	void SetPreset(const FString& Name);
	/** Which preset these rows match, or custom. */
	FString Match() const;
	/** Put them into effect: the renderer's settings and what the game draws. */
	void Apply(AShipGameMode& Game) const;
};

struct FShipWeatherPrefs
{
	bool bChanging = true;
	int32 Story = 0;          // ss::StoryAt
	double StartHour = 16.5;
	double Clock = 1;         // weather seconds a second: 0, 1, 10, 60

	void Load(bool bKeep);
	void Save() const;
};
