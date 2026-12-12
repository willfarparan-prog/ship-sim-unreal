// Palms, trees and bushes on the land, made a tile at a time round the camera.
// The models come from Tools/unreal/setup.py's "plants" step (/Game/Plants);
// without them there are no plants.
#pragma once

#include "CoreMinimal.h"
#include "Async/Future.h"
#include "GameFramework/Actor.h"

#include <vector>

#include "ShipPlants.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;

UCLASS()
class AShipPlants : public AActor
{
	GENERATED_BODY()

public:
	AShipPlants();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Keep the tiles round the camera (sim metres) planted. */
	void Show(double CameraX, double CameraZ);

	/** One plant: which model, where (sim metres from its tile's centre), turned
	 *  (radians), how big, and how far it leans which way (radians, sim x and z). */
	struct FPlant
	{
		uint8 Kind;
		float X, Y, Z, Yaw, Scale, LeanX, LeanZ;
	};
	/** A building seen from above (ss::World::footprints), to keep plants out of. */
	struct FBlock
	{
		double X, Z, HW, HD, C, S;
	};

private:
	struct FPlace;
	TSharedPtr<FPlace, ESPMode::ThreadSafe> Place;  // what planting a tile reads (from any thread)
	TMap<FIntPoint, TArray<UInstancedStaticMeshComponent*>> Tiles;
	TMap<FIntPoint, TFuture<TArray<FPlant>>> Pending;
	bool bOn = true;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Parts;
};
