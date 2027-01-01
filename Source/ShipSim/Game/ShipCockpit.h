// A boat's wheelhouse, as the browser's src/cockpit builds it: the consoles
// and housings (exported from the browser as one model), the parts that move
// (wheel, levers, azimuth heads) and the instrument screens, which are drawn
// by SimCore's CockpitFaces and lettered by Unreal's fonts.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "Bridge.h"
#include "CockpitFaces.h"

#include "ShipCockpit.generated.h"

class AShipGameMode;
class UFont;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class UStaticMeshComponent;
class UTexture2D;
class UTextureRenderTarget2D;

UCLASS()
class AShipCockpit : public AActor
{
	GENERATED_BODY()

public:
	AShipCockpit();

	/** Build boat `Id`'s helm (none if it has none); `Offset` is where her model sits on her actor, cm. */
	bool Build(const FString& Id, const FVector& Offset);
	bool bBuilt = false;
	/** Where the helmsman's eyes are, in the model's sim axes (m), and how far down they look. */
	ss::Vec3 Eye;
	double Pitch = -0.05;

	/** The boat being driven: move the levers and paint the screens due. */
	void Update(AShipGameMode& Game, float Dt, bool bInside, double ExposureStops);
	/** No longer driven: screens dark, and their pictures let go. */
	void Sleep();

	/** Testing: time spent painting the screens, and how many were painted. */
	double PaintSum = 0;
	int32 Paints = 0;

private:
	struct FPart
	{
		FQuat Rest;
		FVector Axis;  // Unreal axes, in the part's own frame
		FName Signal;
		double Gain = 0;
	};
	struct FScreen
	{
		ss::FaceSpec Spec;
		int32 W = 0, H = 0;
		double Hz = 10, T = 0, Glow = 1;
		bool bLit = false;
		bool bRound = false;  // a dial's face, over one printed on the model: put away when the screens sleep
	};

	UPROPERTY(Transient)
	TObjectPtr<USceneComponent> Base;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> Static;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> PartMeshes;
	TArray<FPart> Parts;

	TArray<FScreen> Screens;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> ScreenMeshes;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> ScreenMats;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextureRenderTarget2D>> Targets;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTexture2D>> FaceTextures;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> ScopeTexture;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> ChartTexture;
	UPROPERTY(Transient)
	TObjectPtr<UFont> Roboto;
	UPROPERTY(Transient)
	TObjectPtr<UFont> Mono;

	ss::CockpitData Data;
	ss::FaceOut Face;
	ss::Picture ScopePic, ChartPic;
	ss::ScopeRandom Random;
	bool bNeedsScope = false, bNeedsChart = false, bAwake = false;
	double ScopeT = 0, ChartT = 0, Sweep = 0, Daylight = -1, Gain = -1;

	void Paint(int32 Index);
	void Upload(const ss::Picture& P, TObjectPtr<UTexture2D>& Texture);
	void SetBrightness(double Day);
};
