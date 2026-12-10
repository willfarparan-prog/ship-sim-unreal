// Draws the water against the hulls (ss::BowWave: a strip down each side of
// every boat near the camera) and the foam trails behind your boats and the
// nearest traffic (ss::Ribbon). The session runs them (FShipSession::FlyWakes);
// this only puts them on screen, each a procedural mesh refilled every frame.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProceduralMeshComponent.h"

#include "ShipWakes.generated.h"

class FShipSession;
class UMaterialInstanceDynamic;
namespace ss { class BowWave; class Ribbon; }

UCLASS()
class AShipWakes : public AActor
{
	GENERATED_BODY()

public:
	AShipWakes();

	/** This frame's strips and trails; the sun as the sea is lit (Unreal's axes) for their materials. */
	void Show(const FShipSession& Session, const FVector& SunToward, const FLinearColor& SunColour, class UTexture* FoamDetail);

private:
	struct FPiece
	{
		UProceduralMeshComponent* Mesh = nullptr;
		UMaterialInstanceDynamic* Material = nullptr;
		int32 Size = 0;  // the ribbon's points the mesh was made for
	};
	TArray<FPiece> Bows, Trails;  // a boat each, then the traffic's trails after the boats' own

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> Meshes;  // kept alive
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> Materials;

	FPiece Make(const TCHAR* Material);
	void ShowBow(FPiece& Piece, const ss::BowWave& Bow, double Murk, const FVector& SunToward, const FLinearColor& SunColour);
	void ShowTrail(FPiece& Piece, const ss::Ribbon& Trail, const FVector& SunToward, const FLinearColor& SunColour);

	// Scratch, reused.
	TArray<FVector> Verts, Normals;
	TArray<FVector2D> UVs;
	TArray<FLinearColor> Colours;
	TArray<int32> Index;
};
