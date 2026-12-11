// The coast and the city blocks, drawn from Content/Data/land.bin.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "ShipWorld.generated.h"

class UProceduralMeshComponent;
namespace ss { struct CoastPoly; }

UCLASS()
class AShipWorld : public AActor
{
	GENERATED_BODY()

public:
	AShipWorld();
	virtual void PostRegisterAllComponents() override;

	/** Draw the land and the city out to this far (metres), and the buildings or not (the Graphics page). */
	void SetLook(double DrawMetres, bool bBuildings);

private:
	void Build();
	void BuildShore(const ss::CoastPoly& P, class UMaterialInterface* Material);
	TArray<bool> IsBuilding;  // beside Parts

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> Parts;
};
