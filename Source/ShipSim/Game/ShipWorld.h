// The coast and the city blocks, drawn from Content/Data/land.bin, and the
// real roads (Content/Data/roads.bin, SimCore/Roads).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include <memory>
#include <vector>

#include "ShipWorld.generated.h"

class UProceduralMeshComponent;
namespace ss
{
struct CoastPoly;
struct PavedSet;
struct RoadMesh;
struct RoadSet;
struct RoadStrip;
namespace roads { struct Fitted; }
}

UCLASS()
class AShipWorld : public AActor
{
	GENERATED_BODY()

public:
	AShipWorld();
	virtual void PostRegisterAllComponents() override;
	/** Brings in the roads' squares round the camera, and lets go of those left behind. */
	virtual void Tick(float DeltaSeconds) override;

	/** Build a local, query-only copy of the nearby street and ground triangles. */
	void StreetCollision(const FVector& At);
	void ClearStreetCollision();
	/** Draw the land and the city out to this far (metres), and the buildings or not (the Graphics page). */
	void SetLook(double DrawMetres, bool bBuildings);
	/** The sand's material (M_Beach): the sea's clock, surf and sun go to it (AShipOcean::SetBeach). */
	class UMaterialInstanceDynamic* BeachMaterial();
	/** The roads and the paved ground, fitted to the coast (null if not there), for Game/ShipProps. */
	std::shared_ptr<const ss::RoadSet> GetRoads() const { return Roads; }
	std::shared_ptr<const ss::roads::Fitted> GetRoadFit() const { return RoadFit; }
	std::shared_ptr<const ss::PavedSet> GetPaved() const { return Paved; }
	std::shared_ptr<const ss::roads::Fitted> GetPavedFit() const { return PavedFit; }
	/** Which edges of each coast polygon (ss::World::coast) are seawalls. */
	const TArray<TArray<uint8>>& GetWalls() const { return Walls; }

private:
	TArray<TArray<uint8>> Walls;
	void Build();
	/** Wall: for each edge of the coastline (point i to i + 1), a seawall along it (an
	 *  ordinary shore in town), drawn in WallMaterial. */
	void BuildShore(const ss::CoastPoly& P, class UMaterialInterface* Material, const FLinearColor& Land, const TArray<uint8>& Wall,
		class UMaterialInterface* WallMaterial);
	/** Reads and fits the roads; the stretches on land go to Strips, to keep the city's boxes off them. */
	void LoadRoads(std::vector<ss::RoadStrip>& Strips);
	void UpdateRoads(const FVector& Camera);
	UProceduralMeshComponent* MakeRoadPart(const ss::RoadMesh& Mesh);
	TArray<bool> IsBuilding;  // beside Parts

	// The roads, drawn a 2 km square at a time round the camera (SimCore/Roads):
	// main roads, bridges and causeways out to 8 km, streets to 3 km.
	std::shared_ptr<ss::RoadSet> Roads;
	std::shared_ptr<ss::roads::Fitted> RoadFit;
	// The paved ground in the same squares: parking lots, port yards, piers (may be missing).
	std::shared_ptr<ss::PavedSet> Paved;
	std::shared_ptr<ss::roads::Fitted> PavedFit;
	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> StreetFloor;
	TSet<int64> RoadEmpty;     // squares built with nothing in them
	TArray<int64> RoadPending; // squares wanted and not built yet, nearest last
	FVector2D RoadAt = FVector2D(1e12, 1e12);  // where the camera was when RoadPending was made (sim x, z)
	double RoadDraw = 8000;    // the draw distance (SetLook), m
	UPROPERTY(Transient)
	TMap<int64, TObjectPtr<UProceduralMeshComponent>> RoadParts;
	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInterface> RoadMaterial;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> Parts;
	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInstanceDynamic> Beach;
};
