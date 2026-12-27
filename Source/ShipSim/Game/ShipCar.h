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
	void Lamps(bool bOn, bool bNight, double ExposureStops = 0);
	static constexpr int32 Cockpit = 1, Hood = 2, HighChase = 3, ViewCount = 4;
	bool HasInstruments() const { return CameraIndex == Cockpit && Display != nullptr; }
	int32 SpeedMPH() const { return FMath::RoundToInt(std::hypot(Motion.speed, Motion.lateral) * 2.23694); }
	FString GearText() const { return Motion.speed < -.1 ? TEXT("R") : FString::Printf(TEXT("D%d"), Motion.gear); }
	void View(class ACameraActor* Camera, double Dt, double Look, double Tilt, bool Snap);
	int32 CameraIndex = 0;
	ss::Car Motion;

private:
	UPROPERTY()
	TObjectPtr<class UStaticMeshComponent> SteeringWheel;
	UPROPERTY()
	TObjectPtr<class UMaterialInterface> Windows;
	UPROPERTY()
	TObjectPtr<class UMaterialInterface> Clear;
	UPROPERTY()
	TObjectPtr<class UMaterialInstanceDynamic> Instruments;
	UPROPERTY()
	TObjectPtr<class UTextureRenderTarget2D> Display;
	UPROPERTY()
	TObjectPtr<class UPointLightComponent> CabinLight;
	int32 WindowSlot = INDEX_NONE;
	bool bInside = false;
	int32 LastMPH = -1, LastGear = 0, LastRev = -1;
	bool bLastBrake = false;
	void DrawInstruments();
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
