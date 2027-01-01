// Spray thrown off the hulls near you: each drop is drawn as a small streak
// (a quad turned to face the camera and stretched along its motion, which is
// what the eye sees of a fast drop in one frame), mist and lumps of torn white
// water as ragged puffs (M_Spray, Tools/unreal/spray.hlsl), in the sea's light. One mesh section, refilled
// every frame; the drops themselves are flown by ss::Spray.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProceduralMeshComponent.h"

#include "Spray.h"

#include "ShipSpray.generated.h"

UCLASS()
class AShipSpray : public AActor
{
	GENERATED_BODY()

public:
	AShipSpray();

	/** The light it is drawn in, as the sea is (Unreal's axes), and the foam detail texture. */
	void Light(const FVector& SunToward, const FLinearColor& SunColour, class UTexture* FoamDetail);
	/** Draw the drops for a camera at `Camera` (sim metres). */
	void Show(const ss::Spray& Spray, const ss::Vec3& Camera);

private:
	static constexpr int32 kMaxDraw = 3000;

	void Build();

	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> Mesh;

	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInstanceDynamic> Material;

	FVector LastEye = FVector::ZeroVector, EyeVel = FVector::ZeroVector;  // the camera's own motion (cm, m/s)
	TArray<FVector> Verts, Normals;
	TArray<FVector2D> UVs;
	TArray<FLinearColor> Colours;
	int32 Drawn = 0;
	bool bBuilt = false;
};
