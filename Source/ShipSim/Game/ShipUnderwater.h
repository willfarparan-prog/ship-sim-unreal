// Seeing the hulls through the water (the browser's water/underwater.js). The
// sea is drawn opaque, so the bottom of a hull, its rudder and propellers
// would vanish at the waterline. Each frame this draws just the boats, from
// the camera, into a half-size picture with its depth; the water material
// (ocean_colour.hlsl) looks up what lies behind each water pixel and, where a
// hull is there, lets it show through, losing red first, then green, then
// blue, as the sea bed does. So on the Bahamas banks you can see a keel metres
// down, while in Biscayne Bay it is gone within a metre or two.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "ShipUnderwater.generated.h"

class ACameraActor;
class AShipBoat;
class AShipOcean;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;

UCLASS()
class AShipUnderwater : public AActor
{
	GENERATED_BODY()

public:
	AShipUnderwater();

	/** This frame: the boats near enough to see, from where the camera is. Off: the water hides them, as before. */
	void Show(bool bOn, ACameraActor* Camera, const TArray<TObjectPtr<AShipBoat>>& Boats, const TArray<bool>& Near, AShipOcean* Ocean,
		const TArray<UPrimitiveComponent*>& Rocks);

private:
	UPROPERTY(Transient)
	TObjectPtr<USceneCaptureComponent2D> Capture;
	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> Target;
	FIntPoint Size = FIntPoint::ZeroValue;
	int32 WasOn = -1;
};
