// The marinas: docks, dockside buildings, moored boats and props from free Fab
// models (Tools/marinas: assets.json, gather.py, layout.py), laid out at real
// marinas round the game's coast (Content/Data/marinas.json). The models are
// imported by Tools/unreal/setup.py's "marinas" step into /Game/Marinas and
// kept out of git; without them there is nothing to draw. No model stands in
// more than three places in the world.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "ShipMarinas.generated.h"

class UInstancedStaticMeshComponent;

UCLASS()
class AShipMarinas : public AActor
{
	GENERATED_BODY()

public:
	AShipMarinas();
	virtual void BeginPlay() override;

	/** No model is placed more often than this, however many marinas.json asks for. */
	static constexpr int32 MaxCopies = 3;

private:
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Models;
};
