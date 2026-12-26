#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Car.h"
#include "ShipCar.generated.h"

UCLASS()
class AShipCar : public AActor
{
	GENERATED_BODY()
public:
	AShipCar();
	bool Park();
	void SeatDriver(class USkeletalMesh* Mesh);
	bool NearDoor(const FVector& Feet) const;
	bool ExitPoint(FVector& Out) const;
	bool Ground(FVector& At) const;
	void Drive(double Dt, double Pedal, double Wheel, bool Handbrake);
	void Lamps(bool bOn, bool bNight);
	void View(class ACameraActor* Camera, double Dt, double Look, double Tilt, bool Snap);
	int32 CameraIndex = 0;
	ss::Car Motion;

private:
	UPROPERTY()
	TObjectPtr<class UStaticMeshComponent> Body;
	UPROPERTY()
	TObjectPtr<class UPoseableMeshComponent> Driver;
	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY()
	TArray<TObjectPtr<class USpotLightComponent>> Beams;
	UPROPERTY()
	TObjectPtr<class UMaterialInstanceDynamic> BrakeLights;
	UPROPERTY()
	TObjectPtr<class UPointLightComponent> TailSpill;
	double ViewYaw = 0, Orbit = 0, Elevation = 0, Recenter = 0;
	void Pose();
};
