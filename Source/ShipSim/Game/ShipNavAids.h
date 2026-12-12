// The channel marks and lighthouses of SimCore/NavAids (Content/Data/navaids.json):
// instanced meshes from /Game/Navaids (Tools/navaids, setup.py "navaids"). The
// buoys near the eye ride the waves and lean with them; the rest stand at rest.
// At night each lit mark flashes its own character (its glows go to AShipLights).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NavLights.h"

#include <vector>

#include "ShipNavAids.generated.h"

namespace ss { class WaveSea; }
class UInstancedStaticMeshComponent;

UCLASS()
class AShipNavAids : public AActor
{
	GENERATED_BODY()

public:
	AShipNavAids();
	/** Once a frame, with the sea at the time drawn: rides the near buoys and works out the lights. */
	void Show(ss::WaveSea& Sea, const ss::Vec3& Eye, double Night, double Vis, double Dt);
	/** This frame's glows of the lit marks, nearest first. */
	const std::vector<ss::Glow>& Glows() const { return Lights; }

private:
	enum EModel : int32 { BuoyRed, BuoyGreen, BuoySafe, BuoyYellow, DayRed, DayGreen, LightRed, LightGreen, BeaconYellow, Lighthouse, ModelCount };
	struct FMark
	{
		int32 Index = 0, Model = 0, Instance = 0;  // in World().navaids, the mesh, its instance
		FTransform Rest;
		double Shelter = 1, Lamp = 0, Scale = 1;
		bool bRiding = false;
		FVector LampAt = FVector::ZeroVector;  // where its lamp is now (Unreal)
	};
	void Build(const ss::WaveSea& Sea);

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Models;
	TArray<FMark> Marks;
	TArray<double> LampHeight;  // by model, m above the waterline at scale 1
	std::vector<ss::Glow> Lights;
	std::vector<std::pair<double, int32>> Order;
	double Clock = 0;
	bool bBuilt = false;
};
