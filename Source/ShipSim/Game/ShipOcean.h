// The water: a disc of mesh that follows the camera, shaped and lit by the
// material M_Ocean from the same FFT snapshots the boats float on.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "Async/Future.h"
#include "WakeSim.h"
#include "RippleDetail.h"
#include "WaveSea.h"

#include <memory>
#include <vector>

#include "ShipOcean.generated.h"

class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UTexture2D;
class UTexture2DDynamic;
class UTextureRenderTarget2D;

/**
 * A hull for the foam against it: the middle of her wet length (sim metres),
 * which way she heads (degrees), half that length and her half beam, how hard
 * the water works on her (0..1), her length (m), and how far out the water's
 * edge lies at eight points from the wet length's after end forward, starboard
 * and port (m).
 */
struct FFoamHull
{
	double X = 0, Z = 0, Heading = 0, HalfLength = 1, HalfBeam = 1, Strength = 0, Length = 2;
	float Out[2][8] = {};
	/** The usual ship's waterplane, for one whose sections aren't known: fine at the bow, near full beam to a square transom. */
	void Plan()
	{
		for (int32 K = 0; K < 8; K++)
		{
			const double S = K / 3.5 - 1;
			Out[0][K] = Out[1][K] = HalfBeam * (S > 0 ? 1 - FMath::Pow(S, 1.8) : 1 - 0.18 * FMath::Pow(-S, 4.0));
		}
	}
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
	/** The cloud layer's map (SimCore/CloudField), which the sky, the water and the sun's light function share. */
	class UTexture* CloudFieldTexture() const;
	/** The cloud layer as Tools/unreal/clouds.hlsl reads it: P its drift (squares), cover and how much shows, L the light on it. */
	void SetClouds(const FLinearColor& P, const FLinearColor& L);
	/** The sun's colour at a place (Unreal axes), in the shadow of any cloud (clouds.hlsl's Shade). */
	FLinearColor SunAt(const FVector& Place) const;
	/** The sand's material (AShipWorld::BeachMaterial): given the sea's clock, the surf and the sun too. */
	void SetBeach(UMaterialInstanceDynamic* M);
	/** The hulls near the camera this frame, for the foam against them (the nearest eight are drawn). */
	void SetHulls(TArray<FFoamHull> InHulls) { Hulls = MoveTemp(InHulls); }
	/** Testing (-ShipFoamMap=0): no foam map, the whitecaps from the squeeze history alone. */
	bool bFoamMap = true;
	/** The Graphics page's water quality: 0 low, 1 medium (both for a laptop), 2 high, 3 ultra (a strong graphics card). */
	void SetQuality(int32 Level);
	int32 QualityLevel() const { return Quality; }
	/** The water's material, whose parameters others reuse (Game/ShipSpindrift). */
	UMaterialInstanceDynamic* WaterMaterial() const { return Material; }

private:
	void Build();
	/** The disc of mesh: Angles points round, rings Inner metres apart at the middle. */
	void MakeSurface(int32 Angles, double Inner);
	int32 Quality = 1;
	/** Keep the shore maps round sim (X, Z): the coarse one far and wide, the fine one round the camera. */
	void UpdateShoreMaps(double X, double Z);
	/** One frame of the foam map round sim (X, Z), Dt seconds on (M_FoamAccum). */
	void StepFoam(const ss::WaveSea& Sea, const ss::FftSpectrum& Spec, const FLinearColor& Blend, double X, double Z, double Dt);
	/** How much steeper the chop tiles are drawn (see ShipOcean.cpp). */
	double ChopSlope(const ss::FftSpectrum& Spec, double WindMs);
	uint32 ChopGeneration = 0;
	const ss::FftSpectrum* ChopSpec = nullptr;
	double ChopFactor = 1;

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
	/** The spectrum the shelter curve texture was made from. */
	std::shared_ptr<const ss::FftSpectrum> CurveSpec;
	/** The foam map, drawn from one into the other each frame, and the material that draws it. */
	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> FoamTargets[2];
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> FoamMaterial;
	/** Bubbles, lumps, streaks and speckle (SimCore/FoamDetail). */
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> DetailTexture;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> CloudTexture;
	std::shared_ptr<const std::vector<std::vector<uint16_t>>> CloudLevels;
	FLinearColor CloudP = FLinearColor(0.f, 0.f, 0.f, 0.f);
	/** The small waves (SimCore/RippleDetail), still: what the water shows if M_Ripple is missing. */
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> RippleTexture;
	/** The same waves drawn each frame, each at its own speed (M_Ripple), 11 m and 3.1 m across,
	 *  and the list of them it reads. */
	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> RippleTargets[2];
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> RippleMaterials[2];
	UPROPERTY(Transient)
	TObjectPtr<UTexture2DDynamic> RippleWaveTable;
	/** The waves (nx, ny, phase at 0) and each one's turns an hour at each size, for the phases each frame. */
	std::vector<ss::RippleWave> RippleWaveList;
	std::vector<double> RippleTurns[2];
	/** The wave table as uploaded: row 0 the waves, rows 1 and 2 their phases now (half floats). */
	std::shared_ptr<std::vector<uint16_t>> RippleTableData;
	int64 RippleFrame = 0;
	/** The whitecaps' threshold measured from the sea (Show), the copy and spectrum it came from. */
	double MeasuredThreshold = 0;
	const void* MeasuredFrom = nullptr;
	std::shared_ptr<const ss::FftSpectrum> MeasuredSpec;
	bool ShotLogged = false;
	/** Size the ripple targets for the water quality. */
	void SizeRipples();
	int32 FoamFront = 0;
	bool bFoamLive = false;
	double FoamX = 0, FoamZ = 0, FoamTime = 0;
	FLinearColor ShoreBoxValue = FLinearColor(1e9, 1e9, 12000, 12000);
	TArray<FFoamHull> Hulls;

	double ShoreX = 1e12, ShoreZ = 1e12;
	/** The snapshot each slot of the wave textures holds. */
	std::shared_ptr<const ss::SeaSnapshot> HeldSnap[2];
	const void* HistoryHeld[3] = {nullptr, nullptr, nullptr};
	uint32 WakeHeld = 0;
};
