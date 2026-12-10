// What a job puts in the world (the browser's world/piers.js and ropes.js, and
// the yellow buoys of buoys.js): a concrete pier on piles with black rubber
// fenders, bollards and berth marks; mooring lines and towlines that sag when
// slack and redden as they near breaking; the marks round an anchorage.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "ShipPier.generated.h"

class FShipSession;
namespace ss { class WaveSea; }
class UMaterialInterface;
class UProceduralMeshComponent;

UCLASS()
class AShipPier : public AActor
{
	GENERATED_BODY()

public:
	AShipPier();
	/** Once a frame, after the boats are posed, with the sea at the time drawn. */
	void Show(FShipSession& Session, ss::WaveSea& Sea);

private:
	void BuildPier(const FShipSession& Session);
	void BuildBuoys(int32 Count);

	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> Deck;
	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> Rope;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> Marks;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> Material;
	int32 Built = -1;  // FShipJob::Changes when last built
};
