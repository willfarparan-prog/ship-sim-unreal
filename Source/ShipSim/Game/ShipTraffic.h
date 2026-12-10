// Draws the AI traffic (SimCore/Traffic holds the ships): one small vertex
// coloured mesh a ship, from Content/Data/ships.bin. Only ships within 2 km
// ride the waves.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "Traffic.h"
#include "WaveSea.h"

#include "ShipTraffic.generated.h"

class UProceduralMeshComponent;

UCLASS()
class AShipTraffic : public AActor
{
	GENERATED_BODY()

public:
	/** Ships further off than this (metres) are not drawn: the Graphics page's draw distance. */
	double DrawDistance = 8000;
	AShipTraffic();
	/** Put the ships where the sim has them. Sea.time: the time being drawn. */
	void Show(ss::Traffic& Traffic, ss::WaveSea& Sea, const ss::Vec3& Eye, double Shelter, float Dt);

private:
	struct FKind
	{
		TArray<FVector> Verts, Normals;
		TArray<FLinearColor> Colors;
		TArray<int32> Index;
	};
	struct FDrawn
	{
		UProceduralMeshComponent* Part = nullptr;  // held by Parts
		int32 Type = 0;
		uint32 Frame = 0;
	};

	void Load();
	UProceduralMeshComponent* Make(int32 Type);
	static void Ride(ss::TrafficShip& Ship, ss::WaveSea& Sea, double Distance, float Dt);

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> Parts;
	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInterface> Material;

	TArray<FKind> Kinds;
	TMap<int32, FDrawn> Drawn;                        // by ship id
	TArray<UProceduralMeshComponent*> Spare[ss::kTrafficTypeCount];
	uint32 Frame = 0;
};
