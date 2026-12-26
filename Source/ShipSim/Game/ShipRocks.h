// The rock of the shore and the shallows, a tile at a time round the camera
// (Content/Data/rocks.bin, Tools/rocks/build.py):
// - along the game's coast, the kind of shore NOAA's survey (Florida) or
//   OpenStreetMap (the Bahamas) has the real one nearest it: riprap down the
//   bank, a riprap toe in front of a seawall, jagged limestone ledges and
//   boulders (the Keys' and the Bahamas' ironshore), coral rubble on a rubble
//   beach;
// - breakwaters, jetties and groynes where OpenStreetMap has them, rock, or
//   concrete, or tetrapods and dolosse where it says concrete armour units;
// - on the sea bed down to 20 ft (6.1 m), where the Unified Florida Reef Tract
//   Map (or, in the Bahamas, OpenStreetMap) has hard bottom: flat limestone
//   pavement ledges, patch reef mounds, aggregate reef, ridges, rubble and
//   scattered coral rock.
// Under the water they show through it as the hulls do (Game/ShipUnderwater).
// The models are free Fab scans and two of the project's own (Tools/rocks),
// brought in by Tools/unreal/setup.py's "rocks" step, which writes
// Content/Data/rocks.json. Without it there are no rocks.
#pragma once

#include "CoreMinimal.h"
#include "Async/Future.h"
#include "GameFramework/Actor.h"

#include "ShipRocks.generated.h"

class UInstancedStaticMeshComponent;
class UPrimitiveComponent;
class UStaticMesh;

UCLASS()
class AShipRocks : public AActor
{
	GENERATED_BODY()

public:
	AShipRocks();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Keep the tiles round the camera (sim metres) laid. */
	void Show(double CameraX, double CameraZ);
	/** The rocks in the water near the camera (since the last Show), for Game/ShipUnderwater
	 *  to draw through it. */
	const TArray<UPrimitiveComponent*>& InTheWater() const { return Wet; }

	/** The kind of shore most of one edge of the game's coast is (rocks.bin's runs:
	 *  1 riprap, 2 limestone rock, 3 rubble beach, 4 seawall, 5 seawall with a
	 *  riprap toe, 6 mangroves, 7 sand, 8 flats, 9 limestone rock guessed; 0 none
	 *  known). Polygon and edge as in ss::World::coast. */
	static int32 EdgeKind(int32 Poly, int32 Edge);

	/** One rock: which model, where its foot is (sim metres; x and z from its tile's
	 *  centre), turned how (Unreal yaw, then a tilt about the two level axes, radians),
	 *  how many times its model's size across and up (below 0: all of it under the water),
	 *  and whether its foot is in the water. */
	struct FRock
	{
		uint16 Kind;
		bool bUnder;
		uint8 Tint = 0;  // 1: the Keys' and Bahamas' pale limestone
		float X, Y, Z, Yaw, TiltA, TiltB, Across, Up;
	};

private:
	struct FPlace;
	TSharedPtr<FPlace, ESPMode::ThreadSafe> Place;
	// By tile (x, z) and layer (0 the shore's and breakwaters', 1 the sea bed's).
	TMap<FIntVector, TArray<UInstancedStaticMeshComponent*>> Tiles;
	TMap<FIntVector, TFuture<TArray<FRock>>> Pending;
	TArray<UPrimitiveComponent*> Wet;
	bool bOn = true;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Parts;
	// The models' materials recoloured: grown over with algae, for the rocks all under
	// the water, or the pale limestone of a limestone shore; each (model * 2 + 1 for
	// limestone)'s slots, from UnderFirst's index on.
	UPROPERTY(Transient)
	TArray<TObjectPtr<class UMaterialInstanceDynamic>> UnderMaterials;
	TMap<int32, int32> UnderFirst;
};
