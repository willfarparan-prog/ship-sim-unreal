// The small everyday things, a tile at a time round the camera: street lights,
// traffic signals, hydrants, cabinets, manholes, bins and cafe tables along the
// real roads, and the street lights, wooden power poles with their wires and the
// bus shelters OpenStreetMap has (Content/Data/street.bin, Tools/props/street.py)
// where it has them; lifeguard towers, umbrellas,
// chairs, towels and sand fences on the town beaches; mooring posts, ladders,
// life rings and lobster traps at the marinas; wheel stops in the parking lots.
// The models are free Fab ones (Tools/props), brought in by Tools/unreal/
// setup.py's "props" step, which writes Content/Data/props.json: each model's
// role, size and foot. Without it there are no props.
#pragma once

#include "CoreMinimal.h"
#include "Async/Future.h"
#include "GameFramework/Actor.h"

#include "ShipProps.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;

UCLASS()
class AShipProps : public AActor
{
	GENERATED_BODY()

public:
	AShipProps();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Keep the tiles round the camera (sim metres) furnished. */
	void Show(double CameraX, double CameraZ);

	/** Only in street mode, give nearby lamp posts and street furniture
	 *  solid bases and light the nearest stretches of road at night. */
	void Street(const FVector& At, double Night, bool Active);

	/** One thing: which model, where its foot goes (sim metres; x and z from its
	 *  tile's centre), turned how far about the vertical (Unreal yaw, radians), and
	 *  how much bigger than the model's own real size. A stretch of wire instead
	 *  runs from there to (EX, EY, EZ) further on, Scale metres thick. */
	struct FProp
	{
		uint16 Kind;
		float X, Y, Z, Yaw, Scale;
		float EX = 0, EY = 0, EZ = 0;
	};

private:
	struct FRoadside
	{
		FVector Foot, Half, Lamp;
		FQuat Facing;
	};
	TMap<FIntPoint, TArray<FRoadside>> Roadside;
	UPROPERTY(Transient)
	TArray<TObjectPtr<class UBoxComponent>> Obstacles;
	UPROPERTY(Transient)
	TArray<TObjectPtr<class UPointLightComponent>> Lights;
	FVector LastStreet = FVector(1e10);
	bool bStreetDirty = true;
	struct FPlace;
	TSharedPtr<FPlace, ESPMode::ThreadSafe> Place;  // what furnishing a tile reads (from any thread)
	TMap<FIntPoint, TArray<UInstancedStaticMeshComponent*>> Tiles;  // (held by Parts)
	TMap<FIntPoint, TFuture<TArray<FProp>>> Pending;
	TArray<double> Culls;  // how far off each model is drawn (m)
	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInstanceDynamic> WireMaterial;
	bool bOn = true;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Parts;
};
