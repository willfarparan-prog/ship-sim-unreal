#include "ShipUnderwater.h"

#include "ShipBoat.h"
#include "ShipOcean.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/GameViewportClient.h"
#include "Engine/TextureRenderTarget2D.h"

AShipUnderwater::AShipUnderwater()
{
	Capture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Capture"));
	RootComponent = Capture;
	// Colour in RGB and the depth (cm along the view) in A, before any tone mapping.
	Capture->CaptureSource = ESceneCaptureSource::SCS_SceneColorSceneDepth;
	Capture->PrimitiveRenderMode = ESceneCapturePrimitiveRenderMode::PRM_UseShowOnlyList;
	Capture->bCaptureEveryFrame = false;
	Capture->bCaptureOnMovement = false;
	Capture->bAlwaysPersistRenderingState = true;
	// Only the hulls in the sun and the sky's light: no sky, fog or shadows to draw.
	FEngineShowFlags& Show = Capture->ShowFlags;
	Show.SetAtmosphere(false);
	Show.SetFog(false);
	Show.SetVolumetricFog(false);
	Show.SetCloud(false);
	Show.SetDynamicShadows(false);
	Show.SetBloom(false);
	Show.SetMotionBlur(false);
	Show.SetScreenSpaceReflections(false);
	Show.SetAmbientOcclusion(false);
	Show.SetTranslucency(false);
	Show.SetParticles(false);
}

void AShipUnderwater::Show(bool bOn, ACameraActor* Camera, const TArray<TObjectPtr<AShipBoat>>& Boats, const TArray<bool>& Near, AShipOcean* Ocean,
	const TArray<UPrimitiveComponent*>& Rocks)
{
	bool bAny = !Rocks.IsEmpty();
	for (bool B : Near) bAny |= B;
	bOn = bOn && bAny && Camera && Ocean && GEngine && GEngine->GameViewport;
	if (!bOn)
	{
		if (WasOn != 0 && Ocean) Ocean->SetUnder(nullptr, false);
		WasOn = 0;
		return;
	}

	// Half the screen's size, so it lines up with the water drawn over it.
	FVector2D Screen;
	GEngine->GameViewport->GetViewportSize(Screen);
	const FIntPoint Want(FMath::Max(1, FMath::RoundToInt32(Screen.X / 2)), FMath::Max(1, FMath::RoundToInt32(Screen.Y / 2)));
	if (!Target || Want != Size)
	{
		Size = Want;
		if (!Target)
		{
			Target = NewObject<UTextureRenderTarget2D>(this);
			Target->RenderTargetFormat = ETextureRenderTargetFormat::RTF_RGBA32f;
			Target->ClearColor = FLinearColor(0, 0, 0, 1e9f);
			Target->bAutoGenerateMips = false;
		}
		Target->InitAutoFormat(Size.X, Size.Y);
		Target->UpdateResourceImmediate(true);
		Capture->TextureTarget = Target;
		WasOn = -1;
	}

	Capture->ShowOnlyActors.Reset();
	for (int32 I = 0; I < Boats.Num(); I++)
		if (Boats[I] && Near.IsValidIndex(I) && Near[I]) Capture->ShowOnlyActors.Add(Boats[I]);
	// And the rocks of the shore and the sea bed that are in the water (Game/ShipRocks).
	Capture->ShowOnlyComponents.Reset();
	for (UPrimitiveComponent* Rock : Rocks) Capture->ShowOnlyComponent(Rock);
	const UCameraComponent* Lens = Camera->GetCameraComponent();
	Capture->SetWorldLocationAndRotation(Lens->GetComponentLocation(), Lens->GetComponentRotation());
	Capture->FOVAngle = Lens->FieldOfView;
	Capture->CaptureSceneDeferred();
	if (WasOn != 1) Ocean->SetUnder(Target, true);
	WasOn = 1;

}
