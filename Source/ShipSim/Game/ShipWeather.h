// The look of the weather (sim/weather.js and sim/Sky.h decide it): where the
// sun and moon are, how bright and how thick the air is. Works on the lights,
// the fog and the exposure already in the level, and tells the water where
// the light comes from.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "ShipSession.h"

#include "ShipWeather.generated.h"

class ACameraActor;
class ADirectionalLight;
class AExponentialHeightFog;
class APostProcessVolume;
class AShipOcean;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UStaticMeshComponent;

UCLASS()
class AShipWeather : public AActor
{
	GENERATED_BODY()

public:
	AShipWeather();

	/** Once a frame, after the session has stepped. Camera is in sim metres. */
	void Show(const FShipSession& Session, const ss::Vec3& Camera, ACameraActor* View, AShipOcean* Ocean, double Dt);
	/** Extra exposure the camera has now (night and twilight), stops. */
	double ExposureStops() const { return Stops; }

private:
	void Find();
	void Light(const FShipSession& Session, AShipOcean* Ocean);
	void Air(const FShipSession& Session);
	void Rain(const FShipSession& Session, ACameraActor* View);
	void Shafts(const FShipSession& Session, const ss::Vec3& Camera);
	void Stars(const FShipSession& Session, const ss::Vec3& Camera);
	void Clouds(const FShipSession& Session, const ss::Vec3& Camera, double Dt);
	UStaticMeshComponent* MakeDome(const TCHAR* Name, const TCHAR* Material, TObjectPtr<UMaterialInstanceDynamic>& Mat);
	UProceduralMeshComponent* MakeMesh(const TCHAR* Name);

	UPROPERTY(Transient)
	TObjectPtr<ADirectionalLight> Sun;
	UPROPERTY(Transient)
	TObjectPtr<ADirectionalLight> Moon;
	UPROPERTY(Transient)
	TObjectPtr<AExponentialHeightFog> Haze;
	UPROPERTY(Transient)
	TObjectPtr<APostProcessVolume> Exposure;

	/** Rain streaks drawn over the view, on a quad that rides the camera. */
	UPROPERTY(Transient)
	TObjectPtr<UProceduralMeshComponent> RainQuad;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> RainMat;
	/** The grey curtain under each squall. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> ShaftMeshes;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> ShaftMats;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> StarDome;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> StarMat;
	/** Cumulus on a layer 2 km up, as thick as the cloud cover. */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> CloudDome;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> CloudMat;

	bool bFound = false;
	double SunLux = 8;  // what the level's sun was set to
	double Clock = 0;   // s, for the rain and the twinkle
	double RainAspect = 0;
	/** Draw the cloud layer? [ShipSim] Clouds in DefaultGame.ini; off for the MacBook Air. */
	bool bClouds = false;
	/** Extra exposure (stops) at the dimmest twilight. */
	double TwilightStops = 3.2;
	double Stops = 0;
	double CloudX = 0, CloudY = 0;  // km the cloud layer has drifted
};
