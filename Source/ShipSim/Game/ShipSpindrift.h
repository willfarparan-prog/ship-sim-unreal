// Spindrift: spray torn off the breaking crests by a gale and blown down the
// wind. The quads are placed by their material (M_Spindrift,
// Tools/unreal/spindrift.hlsl) on the graphics card, from the same foam map and
// waves the water draws, so this actor only keeps it beside the water's mesh
// and hands it the water's parameters each frame.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProceduralMeshComponent.h"
#include "ShipSpindrift.generated.h"

class AShipOcean;
class UMaterialInstanceDynamic;

UCLASS()
class AShipSpindrift : public AActor
{
	GENERATED_BODY()

public:
	AShipSpindrift();

	/** Show it for wind `WindMs` (m/s) over the water `Ocean` (off when the spray is turned off). */
	void Show(AShipOcean* Ocean, double WindMs, bool bOn);

private:
	void Build(int32 Cells, double CellM);

	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> Mesh;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Material;
	int32 Built = 0;
	double Cell = 6;
};
