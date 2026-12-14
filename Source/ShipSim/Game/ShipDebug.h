// Measuring the boats in the game (milestone M1): the per-tick telemetry
// file, a fixed sea that comes the same every run, and the force and wave
// overlays with their panel of numbers.
//
//   -ShipTelemetry=<file>          a CSV row per sim tick of the boat you drive (SimCore/Telemetry.h)
//   -ShipFixedSea=<Hs>,<Tp>,<dir>  fixed weather: a wind sea of that height (m) and peak
//                                  period (s) from dir (degrees), the wind with it, no swell
//   ShipSim.Debug.Forces 0/1       (-ShipForces=1) forces, G, B, M, the waterline, and a panel
//   ShipSim.Debug.Waves 0/1        (-ShipWaveOverlay=1) the CPU sea's heights and orbital
//                                  velocities on a grid round her
// The overlays are left out of shipping builds.
#pragma once

#include "CoreMinimal.h"

#include "Stability.h"

#include <cstdio>
#include <map>

class FShipSession;
class UCanvas;
class UWorld;

class FShipDebug
{
public:
	FShipDebug() = default;
	FShipDebug(const FShipDebug&) = delete;
	FShipDebug& operator=(const FShipDebug&) = delete;
	~FShipDebug() { End(); }

	/** Before FShipSession::Start: the fixed sea, if asked for. */
	void BeforeStart(FShipSession& Session);
	/** After it: the telemetry file and the overlays' flags. */
	void AfterStart(FShipSession& Session);
	/** Close the telemetry file. */
	void End();
	/** Once a frame, after the boats are placed: the overlays in the world. */
	void Draw(UWorld* InWorld, FShipSession& Session);
	/** In the HUD: the forces' numbers, right side above the chart. */
	void Panel(UCanvas* Canvas, float Scale, FShipSession& Session);

private:
	FILE* Telemetry = nullptr;
	FString TelemetryPath;
	double AskedHs = 0;
	/** Each boat's calm-water stability, measured once when first wanted. */
	std::map<const ss::BoatDef*, ss::StabilityReport> Stability;
	const ss::StabilityReport& StabilityOf(const ss::BoatDef& Def);
	void DrawForces(UWorld* InWorld, FShipSession& Session);
	void DrawWaves(UWorld* InWorld, FShipSession& Session);
};
