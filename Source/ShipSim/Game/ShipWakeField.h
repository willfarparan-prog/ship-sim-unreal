// Every boat's wake, on the graphics card: a wave simulation on two square
// grids that follow the camera (a fine one, 0.7 m cells, and a coarse one,
// 2.8 m cells, four times as wide), in which each boat near the camera presses
// on the water as it moves. The waves obey the same equation as your own
// boat's wake (SimCore/WakeSim, iWave): so every boat leaves the Kelvin V of
// diverging and transverse waves, the wakes cross and add up, and they run on
// long after the boat has gone. The hulls churn foam into it too.
//
// Each step (30 a second), for each grid: M_WakeSrc (the boats' pressure on
// the surface), M_WakeStep (the wave operator and the foam), then, once a
// frame, M_WakeDraw (a copy the water material can filter). Tools/unreal/
// wake_*.hlsl hold the shaders. The water material (M_Ocean) draws heights,
// slopes and foam from them in place of your boat's own simulation, which
// still makes its bubbles and boils, and which the boats float on.
//
// And a third grid, coarser and kilometres across, for what a wake leaves once
// its waves and foam have gone: the bubbles, large and fine, and the slick
// (M_WakeScar, Tools/unreal/wake_scar.hlsl), stepped four times a second. The
// water draws them as the turquoise band behind each boat and the paler,
// smoother strip that runs on behind a ship for kilometres.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ShipWakeField.generated.h"

class UMaterialInstanceDynamic;
class UTextureRenderTarget2D;

/** A hull pressing on the water, in sim metres (x east, z south). */
struct FWakeHull
{
	double X = 0, Z = 0;
	double Heading = 0;          // degrees; forward is (sin, -cos)
	double HalfLength = 1, HalfBeam = 1;
	double Depth = 0;            // depth of water pushed aside now (m)
	double Draft = 0;            // draft at rest (m)
	double Plane = 0;            // 0 displacement .. 1 fully planing
	double Speed = 0;            // m/s through the water
	double Churn = 0;            // 0..1, how hard the screws work
	double WetAft = -1, WetFore = 1;  // the part of her in the water, shares of half her length (fore below aft: none)
	// The breaking crest of her bow wave (ss::BowWave::Breaker): metres aft of the
	// stem where it leaves the hull, its width, how much (0..1).
	double CrestAt = 0, CrestWide = 1, Crest = 0;
};

UCLASS()
class AShipWakeField : public AActor
{
	GENERATED_BODY()

public:
	AShipWakeField();

	/** Level 0 off (the water draws your boat's own simulation, as before), 1 the coarse grid, 2 both, 3 both, larger. */
	void SetQuality(int32 Level);
	/** Step the grids by Dt seconds round the camera (sim x, z) and hand them to `Water`; WindMs breaks up the slicks. */
	void Show(UMaterialInstanceDynamic* Water, const TArray<FWakeHull>& Hulls, double CamX, double CamZ, double Dt, double WindMs = 6);

private:
	struct FGrid
	{
		int32 N = 0;
		double Cell = 1;
		double CX = 0, CZ = 0;
		bool bLive = false;
		int32 Front = 0;
		UTextureRenderTarget2D* State[2] = {nullptr, nullptr};
		UTextureRenderTarget2D* Src = nullptr;
		UTextureRenderTarget2D* Draw = nullptr;
	};

	void Build(FGrid& G, int32 N, double Cell);
	void StepGrid(FGrid& G, const TArray<const FWakeHull*>& Near, double CamX, double CamZ);
	void StepScar(const TArray<FWakeHull>& Hulls, double CamX, double CamZ, double WindMs);
	UTextureRenderTarget2D* Target(int32 N, bool bFull);

	FGrid Grids[2];  // fine, coarse
	FGrid Scar;      // the long wake (State, Draw; no Src)
	int32 Level = -1;
	double Acc = 0;
	double ScarAcc = 0;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextureRenderTarget2D>> Targets;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> SrcMat;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> StepMat;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> DrawMat;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ScarMat;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ScarDrawMat;
};
