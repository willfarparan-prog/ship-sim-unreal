// The water: a disc of mesh that follows the camera, shaped and lit by the
// material M_Ocean from the same FFT snapshots the boats float on.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "Async/Future.h"
#include "WakeSim.h"
#include "WaveSea.h"

#include <memory>
#include <vector>

#include "ShipOcean.generated.h"

class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UTexture2D;
class UTexture2DDynamic;
class UTextureRenderTarget2D;

/** A hull for the foam against it: where it lies (sim metres), which way it heads (degrees), its waterline, how hard the water works on it (0..1). */
struct FFoamHull
{
	double X = 0, Z = 0, Heading = 0, HalfLength = 1, HalfBeam = 1, Strength = 0;
};

/** A shore map made on a worker thread (SimCore/ShoreField): where it lies and its cells. */
struct FShoreMap
{
	std::shared_ptr<const std::vector<uint16_t>> Data;
	double MinX = 0, MinZ = 0, Span = 0;
	int32 N = 0;
};

UCLASS()
class AShipOcean : public AActor
{
	GENERATED_BODY()

public:
	AShipOcean();
	virtual void PostRegisterAllComponents() override;

	/** Centre the water on sim (X, Z) and set the waves as at Sea.time. */
	void Show(ss::WaveSea& Sea, double X, double Z, double Shelter, const ss::WakeSim* Wake = nullptr);
	/** The boats drawn on their own with their depth (AShipUnderwater), to show through the water; null: none. */
	void SetUnder(class UTexture* Picture, bool bOn);
	/** The light the water is drawn in (SetSun), for the bow waves and trails. */
	FVector SunToward = FVector(-0.469, -0.611, 0.637);
	FLinearColor SunColour = FLinearColor(2.5f, 2.3f, 2.05f, 0.f);
	/** The foam detail texture, for the water against the hulls too. */
	class UTexture* FoamDetailTexture() const;
	/** Where the light comes from (Unreal axes, toward the sun or moon) and its colour. */
	void SetSun(const FVector& Toward, const FLinearColor& Colour);
	/** The sand's material (AShipWorld::BeachMaterial): given the sea's clock, the surf and the sun too. */
	void SetBeach(UMaterialInstanceDynamic* M);
	/** The hulls near the camera this frame, for the foam against them (the nearest eight are drawn). */
	void SetHulls(TArray<FFoamHull> InHulls) { Hulls = MoveTemp(InHulls); }
	/** Testing (-ShipFoamMap=0): no foam map, the whitecaps from the squeeze history alone. */
	bool bFoamMap = true;

private:
	void Build();
	/** Keep the shore maps round sim (X, Z): the coarse one far and wide, the fine one round the camera. */
	void UpdateShoreMaps(double X, double Z);
	/** One frame of the foam map round sim (X, Z), Dt seconds on (M_FoamAccum). */
	void StepFoam(const ss::WaveSea& Sea, const ss::FftSpectrum& Spec, const FLinearColor& Blend, double X, double Z, double Dt);

	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> Surface;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Material;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Beach;
	/** The sea's snapshots as the material reads them: [slot * 3 + tile]. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTexture2DDynamic>> SeaX;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTexture2DDynamic>> SeaD;
	/** The squeeze a few seconds ago, for the foam. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTexture2DDynamic>> HistoryTex;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> WakeTexture;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> DepthTexture;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> ShoreTexture;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> NearTexture;
	TFuture<FShoreMap> ShoreJob, NearJob;
	bool bShoreMade = false, bNearMade = false;
	double NearX = 1e12, NearZ = 1e12;
	/** Each tile's share of the waves against shelter, for the sea being drawn (FftSpectrum::shelterCurve). */
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> CurveTexture;
	uint32 CurveGeneration = 0;
	/** The foam map, drawn from one into the other each frame, and the material that draws it. */
	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> FoamTargets[2];
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> FoamMaterial;
	/** Bubbles, lumps, streaks and speckle (SimCore/FoamDetail). */
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> DetailTexture;
	/** The small waves (SimCore/RippleDetail). */
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> RippleTexture;
	int32 FoamFront = 0;
	bool bFoamLive = false;
	double FoamX = 0, FoamZ = 0, FoamTime = 0;
	FLinearColor ShoreBoxValue = FLinearColor(1e9, 1e9, 12000, 12000);
	TArray<FFoamHull> Hulls;

	double ShoreX = 1e12, ShoreZ = 1e12;
	int64 HeldIndex[2] = {-1, -1};   // the snapshot each slot holds
	uint32 HeldGeneration[2] = {0, 0};
	const void* HistoryHeld[3] = {nullptr, nullptr, nullptr};
	uint32 WakeHeld = 0;
};
