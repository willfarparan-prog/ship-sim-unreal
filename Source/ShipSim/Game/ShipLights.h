// Navigation and buoy lights seen at night: a small glow for each lamp showing
// to the camera, the same size on screen however far off (a light is seen long
// after the boat carrying it is lost), fading with range and thick weather.
// Which lamps show is decided by SimCore/NavLights; this draws them as one
// mesh of little squares facing the camera, refilled every frame.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProceduralMeshComponent.h"

#include "NavLights.h"
#include "ShipSession.h"

#include "ShipLights.generated.h"

class ACameraActor;
class AShipBoat;
class UMaterialInstanceDynamic;

UCLASS()
class AShipLights : public AActor
{
	GENERATED_BODY()

public:
	AShipLights();

	/**
	 * Draw the lamps showing to a camera at `Eye` (sim metres). bFromHelm: don't
	 * draw your own boat's from her own bridge. Stops: the camera's extra
	 * exposure, which the lamps must not brighten with.
	 */
	void Show(FShipSession& Session, const ss::Vec3& Eye, ACameraActor* Camera, const TArray<TObjectPtr<AShipBoat>>& Boats,
		const TArray<TObjectPtr<AShipBoat>>& Buoys, bool bFromHelm, double Stops, double Dt,
		const std::vector<ss::Glow>* NavGlows = nullptr);

private:
	static constexpr int32 kMaxDraw = 512;

	void Build();

	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> Mesh;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Material;

	ss::NavLightData Data;
	std::vector<ss::Glow> Glows;
	TArray<FVector> Verts;
	TArray<FVector2D> UVs;
	TArray<FLinearColor> Colours;
	double Clock = 0;  // for the buoys' flashes
	int32 Drawn = 0;
	bool bBuilt = false, bData = false;
};
