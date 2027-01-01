// Real buildings modelled one by one (Tools/landmarks: the Colony Hotel on
// Ocean Drive first), from Content/Data/landmarks.json: where each stands, the
// lot it clears of the city's stand-in boxes (and of plants and props), and its
// night lights. The meshes are /Game/Landmarks/SM_<Name> (setup.py "landmarks").
// By night the neon and the windows glow (their materials' Glow) and the
// lights that wash the walls come on, near the camera.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "World.h"

#include <vector>

#include "ShipLandmarks.generated.h"

class UMaterialInstanceDynamic;
class ULocalLightComponent;
class UStaticMeshComponent;

namespace ShipLandmarks
{
	/** A landmark's lot, as the city's footprints are given (centre, half sizes, angle). */
	struct FLot
	{
		double X = 0, Z = 0, HW = 0, HD = 0, C = 1, S = 0;
		/** Whether a box of half sizes (HX, HZ) round (X, Z) stands on it. */
		bool Covers(double PX, double PZ, double HX = 0, double HZ = 0) const;
	};
	/** Buildings and terraces, excluding open areas of their lots. */
	const std::vector<FLot>& Buildings();
	/** Every landmark's lot (Content/Data/landmarks.json; empty without it). */
	const std::vector<FLot>& Lots();
	bool Covers(double X, double Z, double HX = 0, double HZ = 0);
	/** Whether a landmark whose name starts with Prefix has its origin within Range metres of (X, Z)
	 *  (the real lifeguard towers keep the generic ones off their stretch of beach). */
	bool NearNamed(const char* Prefix, double X, double Z, double Range);
	/** Whether the city's stand-in box at (X, Z) gives way: it stands on a lot, or
	 *  in a block modelled whole (landmarks.json's "clears"). */
	bool Replaces(double X, double Z);
	/** The world's building footprints with the landmarks' lots cleared and each
	 *  landmark's own footprint put in (for the chart, the plants and the props). */
	void Adjust(std::vector<ss::Footprint>& Footprints);
}

UCLASS()
class AShipLandmarks : public AActor
{
	GENERATED_BODY()

public:
	AShipLandmarks();
	virtual void BeginPlay() override;
	/** Once a frame: Night 0 day .. 1 night (FShipSession::Night), Daylight 0 .. 1 (FShipSession::Daylight). */
	void Show(double CameraX, double CameraZ, double Night, double Daylight);

private:
	struct FLight
	{
		TObjectPtr<ULocalLightComponent> Light;
		float Full = 0;  // its intensity at full night
	};
	struct FPlaced
	{
		double X = 0, Z = 0;  // the middle, sim metres
		TObjectPtr<UStaticMeshComponent> Mesh;
		TArray<TObjectPtr<UMaterialInstanceDynamic>> Glowing;
		TArray<FLight> Lights;
		bool bLit = false;
	};
	TArray<FPlaced> Placed;
	double LastNight = -1;
	double LastDay = -1;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> Keep;  // the components and instances, for the GC
};
