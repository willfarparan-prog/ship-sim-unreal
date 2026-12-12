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

	/** Plants cast shadows and sway in the wind only within this many metres of
	 *  the camera; 0 means everywhere. Shadows go by 125 m square: every square
	 *  with any part this near keeps them, so nothing this near loses its shadow. */
	void SetDetailDistance(double Metres);
	double DetailDistance = 300;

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
	/** One model's plants in one square of a tile, and whether they cast shadows now. */
	struct FPart
	{
		UInstancedStaticMeshComponent* Mesh = nullptr;
		double X0 = 0, Z0 = 0, X1 = 0, Z1 = 0;  // the square, sim metres
		bool bShadow = false;
	};
	TMap<FIntPoint, TArray<FPart>> Tiles;
	TMap<FIntPoint, TFuture<TArray<FPlant>>> Pending;
	double DetailOverride = -1;  // -ShipPlantDetail, when given
	/** Whether a part casts shadows with the camera at X, Z. */
	bool WantShadow(const FPart& Part, double X, double Z) const;
	bool bOn = true;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Parts;
};
