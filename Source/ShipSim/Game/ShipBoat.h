// A floating thing's model: a boat or a buoy.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "ShipBoat.generated.h"

UCLASS()
class AShipBoat : public AActor
{
	GENERATED_BODY()

public:
	AShipBoat();
	/** Show /Game/Boats/SM_<Name>, shifted by Offset from the actor (cm). */
	void SetModel(const FString& Name, const FVector& Offset);

	/** Take the window glass out (for looking from the helm). */
	void SetClearGlass(bool bClear);

	/** The model's own little lamps lit or dark: a boat's navigation lamps, a buoy's flasher. */
	void SetLamps(bool bOn);
	/** The yacht's blue lights under the hull. */
	void SetUnderwaterLamps(bool bOn);
	bool HasUnderwaterLamps();

	/** Make the decks something to stand on (the model's own triangles), for walking about. */
	void SetWalkable();
	/** Put her here, moving at Velocity (cm/s): a walker leaving her deck keeps that speed. */
	void Place(const FVector& Location, const FQuat& Rotation, const FVector& Velocity, const FVector& InSpin = FVector::ZeroVector);
	/** How fast a point on her (world, cm) is moving, cm/s: her speed plus her turning, rolling and pitching. */
	FVector PointVelocity(const FVector& At) const;
	/** Her rate of turn about each axis, rad/s (world). */
	FVector Spin = FVector::ZeroVector;

	UPROPERTY(VisibleAnywhere, Category = "Boat")
	TObjectPtr<UStaticMeshComponent> Mesh;

private:
	UPROPERTY(Transient)
	TArray<TObjectPtr<class UMaterialInstanceDynamic>> LampMats;
	TArray<FLinearColor> LampColours;
	UPROPERTY(Transient)
	TArray<TObjectPtr<class UMaterialInstanceDynamic>> UwMats;
	TArray<FLinearColor> UwColours;
	int32 LampsOn = -1, UwOn = -1;  // -1: not set yet
	bool bLooked = false;
	void FindLamps();
};
