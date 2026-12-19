#include "ShipSettings.h"

#include "ShipGameMode.h"
#include "ShipOcean.h"
#include "ShipPlants.h"
#include "ShipTraffic.h"
#include "ShipWorld.h"

#include "Engine/Engine.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"

namespace
{
	const TCHAR* kGraphics = TEXT("ShipSim.Graphics");
	const TCHAR* kWeather = TEXT("ShipSim.Weather");

	struct FPresetRows { const TCHAR* Name; int32 DrawKm; const TCHAR* Resolution; const TCHAR* Shadows; const TCHAR* Trees; const TCHAR* Water; bool bWakeSim, bSpray, bBowWaves, bUnderwater, bBuildings; };
	const FPresetRows kPresets[] = {
		{TEXT("low"), 4, TEXT("auto"), TEXT("off"), TEXT("near"), TEXT("low"), false, false, false, false, true},
		{TEXT("medium"), 8, TEXT("auto"), TEXT("low"), TEXT("near"), TEXT("medium"), true, true, true, true, true},
		{TEXT("high"), 15, TEXT("auto"), TEXT("high"), TEXT("far"), TEXT("high"), true, true, true, true, true},
		{TEXT("ultra"), 30, TEXT("100"), TEXT("high"), TEXT("all"), TEXT("ultra"), true, true, true, true, true},
	};
}

const TArray<FString>& FShipSettings::Presets() { static const TArray<FString> L = {TEXT("low"), TEXT("medium"), TEXT("high"), TEXT("ultra")}; return L; }
const TArray<int32>& FShipSettings::DrawKms() { static const TArray<int32> L = {2, 4, 8, 15, 30}; return L; }
const TArray<FString>& FShipSettings::Resolutions() { static const TArray<FString> L = {TEXT("auto"), TEXT("50"), TEXT("75"), TEXT("100")}; return L; }
const TArray<FString>& FShipSettings::ShadowLevels() { static const TArray<FString> L = {TEXT("off"), TEXT("low"), TEXT("high")}; return L; }
const TArray<FString>& FShipSettings::TreeLevels() { static const TArray<FString> L = {TEXT("near"), TEXT("far"), TEXT("all")}; return L; }
const TArray<FString>& FShipSettings::LightingLevels() { static const TArray<FString> L = {TEXT("standard"), TEXT("shadows"), TEXT("realistic")}; return L; }
const TArray<FString>& FShipSettings::WaterLevels() { static const TArray<FString> L = {TEXT("low"), TEXT("medium"), TEXT("high"), TEXT("ultra")}; return L; }

double FShipSettings::TreeDistance(const FString& Level)
{
	// The scanned trees drawn into every shadow cascade cost the M5 about 1 ms
	// of GPU; near the camera is where their shadows and sway show.
	return Level == TEXT("all") ? 0 : Level == TEXT("far") ? 1500 : 300;
}

void FShipSettings::Load(bool bKeep)
{
	*this = FShipSettings();
	// Testing: -ShipLighting=<level>, over the saved choice.
	FString Wanted;
	const bool bWanted = FParse::Value(FCommandLine::Get(), TEXT("ShipLighting="), Wanted) && LightingLevels().Contains(Wanted);
	if (bWanted) Lighting = Wanted;
	// Testing: -ShipWater=<level>, over the saved choice (and a test run's medium).
	FString WaterWanted;
	const bool bWaterWanted = FParse::Value(FCommandLine::Get(), TEXT("ShipWater="), WaterWanted) && WaterLevels().Contains(WaterWanted);
	if (bWaterWanted) Water = WaterWanted;
	// Testing: -ShipQuality=<preset> (low, medium, high, ultra), over the saved choice.
	FString QualityWanted;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipQuality="), QualityWanted) && Presets().Contains(QualityWanted))
	{
		SetPreset(QualityWanted);
		if (bWaterWanted) Water = WaterWanted;
		Preset = Match();
		return;
	}
	if (!bKeep) return;
	GConfig->GetString(kGraphics, TEXT("Preset"), Preset, GGameUserSettingsIni);
	GConfig->GetInt(kGraphics, TEXT("DrawKm"), DrawKm, GGameUserSettingsIni);
	GConfig->GetString(kGraphics, TEXT("Resolution"), Resolution, GGameUserSettingsIni);
	GConfig->GetString(kGraphics, TEXT("Shadows"), Shadows, GGameUserSettingsIni);
	GConfig->GetString(kGraphics, TEXT("Trees"), Trees, GGameUserSettingsIni);
	if (!TreeLevels().Contains(Trees)) Trees = TEXT("near");
	if (!bWaterWanted) GConfig->GetString(kGraphics, TEXT("Water"), Water, GGameUserSettingsIni);
	if (!WaterLevels().Contains(Water)) Water = FShipSettings().Water;
	if (!bWanted) GConfig->GetString(kGraphics, TEXT("Lighting"), Lighting, GGameUserSettingsIni);
	if (!LightingLevels().Contains(Lighting)) Lighting = FShipSettings().Lighting;
	GConfig->GetBool(kGraphics, TEXT("WakeSim"), bWakeSim, GGameUserSettingsIni);
	GConfig->GetBool(kGraphics, TEXT("BowWaves"), bBowWaves, GGameUserSettingsIni);
	GConfig->GetBool(kGraphics, TEXT("Spray"), bSpray, GGameUserSettingsIni);
	GConfig->GetBool(kGraphics, TEXT("Underwater"), bUnderwater, GGameUserSettingsIni);
	GConfig->GetBool(kGraphics, TEXT("Buildings"), bBuildings, GGameUserSettingsIni);
	GConfig->GetBool(kGraphics, TEXT("Minimap"), bMinimap, GGameUserSettingsIni);
	// A saved preset takes that preset's current values, so retuning a preset reaches people who picked it.
	if (Presets().Contains(Preset))
	{
		SetPreset(Preset);
		if (bWaterWanted)
		{
			Water = WaterWanted;
			Preset = Match();
		}
	}
}

void FShipSettings::Save() const
{
	GConfig->SetString(kGraphics, TEXT("Preset"), *Preset, GGameUserSettingsIni);
	GConfig->SetInt(kGraphics, TEXT("DrawKm"), DrawKm, GGameUserSettingsIni);
	GConfig->SetString(kGraphics, TEXT("Resolution"), *Resolution, GGameUserSettingsIni);
	GConfig->SetString(kGraphics, TEXT("Shadows"), *Shadows, GGameUserSettingsIni);
	GConfig->SetString(kGraphics, TEXT("Trees"), *Trees, GGameUserSettingsIni);
	GConfig->SetString(kGraphics, TEXT("Water"), *Water, GGameUserSettingsIni);
	GConfig->SetString(kGraphics, TEXT("Lighting"), *Lighting, GGameUserSettingsIni);
	GConfig->SetBool(kGraphics, TEXT("WakeSim"), bWakeSim, GGameUserSettingsIni);
	GConfig->SetBool(kGraphics, TEXT("BowWaves"), bBowWaves, GGameUserSettingsIni);
	GConfig->SetBool(kGraphics, TEXT("Spray"), bSpray, GGameUserSettingsIni);
	GConfig->SetBool(kGraphics, TEXT("Underwater"), bUnderwater, GGameUserSettingsIni);
	GConfig->SetBool(kGraphics, TEXT("Buildings"), bBuildings, GGameUserSettingsIni);
	GConfig->SetBool(kGraphics, TEXT("Minimap"), bMinimap, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

void FShipSettings::SetPreset(const FString& Name)
{
	for (const FPresetRows& P : kPresets)
		if (Name == P.Name)
		{
			DrawKm = P.DrawKm;
			Resolution = P.Resolution;
			Shadows = P.Shadows;
			Trees = P.Trees;
			Water = P.Water;
			bWakeSim = P.bWakeSim;
			bSpray = P.bSpray;
			bBowWaves = P.bBowWaves;
			bUnderwater = P.bUnderwater;
			bBuildings = P.bBuildings;
		}
	Preset = Match();
}

FString FShipSettings::Match() const
{
	for (const FPresetRows& P : kPresets)
		if (DrawKm == P.DrawKm && Resolution == P.Resolution && Shadows == P.Shadows && Trees == P.Trees && Water == P.Water && bWakeSim == P.bWakeSim && bSpray == P.bSpray &&
			bBowWaves == P.bBowWaves && bUnderwater == P.bUnderwater && bBuildings == P.bBuildings)
			return P.Name;
	return TEXT("custom");
}

void FShipSettings::Apply(AShipGameMode& Game) const
{
	UWorld* World = Game.GetWorld();
	const auto Exec = [World](const FString& Command) { GEngine->Exec(World, *Command); };
	// Resolution: a share of the pixels, upscaled by Unreal's TSR. Auto is
	// 70%, the level tuned for a laptop's 60 frames a second.
	Exec(FString(TEXT("r.ScreenPercentage ")) + (Resolution == TEXT("auto") ? FString(TEXT("70")) : Resolution));
	// Shadows: off, the laptop's level (low), or Unreal's highest.
	Exec(FString::Printf(TEXT("sg.ShadowQuality %d"), Shadows == TEXT("off") ? 0 : Shadows == TEXT("low") ? 2 : 3));
	// The rest of Unreal's effects follow the quality preset (custom keeps medium's).
	const int32 Level = Preset == TEXT("low") ? 1 : Preset == TEXT("high") || Preset == TEXT("ultra") ? 3 : 2;
	for (const TCHAR* Group : {TEXT("sg.AntiAliasingQuality"), TEXT("sg.PostProcessQuality"), TEXT("sg.ReflectionQuality"), TEXT("sg.EffectsQuality")})
		Exec(FString::Printf(TEXT("%s %d"), Group, Level));
	// Lighting. Ray tracing is compiled in by Config/DefaultEngine.ini but used by Realistic alone.
	const bool bReal = Lighting == TEXT("realistic"), bSharp = bReal || Lighting == TEXT("shadows");
	Exec(FString::Printf(TEXT("r.Shadow.Virtual.Enable %d"), bSharp ? 1 : 0));
	Exec(FString::Printf(TEXT("r.DynamicGlobalIlluminationMethod %d"), bReal ? 1 : 0));  // Lumen, or none
	Exec(FString::Printf(TEXT("r.ReflectionMethod %d"), bReal ? 1 : 2));                 // Lumen, or screen space
	// The sky that polished paint mirrors (the Apache's clear coat): at the engine's 128 pixels
	// a face clouds smear into haze, at 512 they show their shapes. 0 is the engine's own.
	// Testing: -ShipMirror=<pixels>, whatever the settings.
	const bool bMirror = bReal || Level == 3;
	int32 Mirror = bMirror ? 512 : 0;
	FParse::Value(FCommandLine::Get(), TEXT("ShipMirror="), Mirror);
	Exec(FString::Printf(TEXT("r.SkyLight.RealTimeReflectionCapture.ResolutionOverride %d"), Mirror));
	Exec(FString::Printf(TEXT("r.SkyLight.RealTimeReflectionCapture.VolumetricCloudResolutionDivider %d"), Mirror > 128 ? 1 : 2));
	// Finer than the engine's: at its own, sills and rails throw jagged shadows along a wall.
	if (bSharp)
	{
		Exec(TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional -1.5"));
		// Off: the yellow overflow notes. The one seen here (a large mesh's pages marked by
		// one thread rather than many) only costs a little time.
		Exec(TEXT("r.Shadow.Virtual.AllowScreenOverflowMessages 0"));
	}
	if (bReal)
	{
		Exec(TEXT("r.Lumen.HardwareRayTracing 1"));  // traces the meshes themselves: no distance fields to build
		Exec(TEXT("sg.GlobalIlluminationQuality 2"));  // High: Epic is too dear for a laptop
		// Less speckle at night, round the neon and the lit windows.
		Exec(TEXT("r.Lumen.ScreenProbeGather.MaxRayIntensity 4"));
		Exec(TEXT("r.Lumen.ScreenProbeGather.DownsampleFactor 8"));
		Exec(TEXT("r.Lumen.ScreenProbeGather.TracingOctahedronResolution 8"));
		Exec(TEXT("r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated 24"));
	}

	// What the game draws: land and buildings out to the draw distance, the traffic too.
	for (TActorIterator<AShipWorld> It(World); It; ++It) It->SetLook(DrawKm * 1000.0, bBuildings);
	if (Game.TrafficActor) Game.TrafficActor->DrawDistance = DrawKm * 1000.0;
	if (Game.PlantsActor) Game.PlantsActor->SetDetailDistance(TreeDistance(Trees));
	if (Game.Ocean) Game.Ocean->SetQuality(WaterLevels().IndexOfByKey(Water));
	Game.Session.bWakeSim = bWakeSim;
	Game.Session.bSpray = bSpray;
	Game.Session.bBowWaves = bBowWaves;
}

void FShipWeatherPrefs::Load(bool bKeep)
{
	*this = FShipWeatherPrefs();
	if (!bKeep) return;
	FString Mode;
	if (GConfig->GetString(kWeather, TEXT("Mode"), Mode, GGameUserSettingsIni)) bChanging = Mode != TEXT("fixed");
	GConfig->GetInt(kWeather, TEXT("Story"), Story, GGameUserSettingsIni);
	GConfig->GetDouble(kWeather, TEXT("StartHour"), StartHour, GGameUserSettingsIni);
	GConfig->GetDouble(kWeather, TEXT("Clock"), Clock, GGameUserSettingsIni);
}

void FShipWeatherPrefs::Save() const
{
	GConfig->SetString(kWeather, TEXT("Mode"), bChanging ? TEXT("changing") : TEXT("fixed"), GGameUserSettingsIni);
	GConfig->SetInt(kWeather, TEXT("Story"), Story, GGameUserSettingsIni);
	GConfig->SetDouble(kWeather, TEXT("StartHour"), StartHour, GGameUserSettingsIni);
	GConfig->SetDouble(kWeather, TEXT("Clock"), Clock, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}
