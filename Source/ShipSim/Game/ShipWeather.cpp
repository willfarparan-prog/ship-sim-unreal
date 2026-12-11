#include "ShipWeather.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"

#include "ShipData.h"
#include "ShipOcean.h"

#include "Camera/CameraActor.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

AShipWeather::AShipWeather()
{
	PrimaryActorTick.bCanEverTick = false;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

void AShipWeather::Find()
{
	bFound = true;
	GConfig->GetBool(TEXT("ShipSim"), TEXT("Clouds"), bClouds, GGameIni);  // Config/DefaultGame.ini
	UWorld* World = GetWorld();
	{
		TActorIterator<ADirectionalLight> It(World);
		if (It) Sun = *It;
	}
	{
		TActorIterator<AExponentialHeightFog> It(World);
		if (It) Haze = *It;
	}
	{
		TActorIterator<APostProcessVolume> It(World);
		if (It) Exposure = *It;
	}
	{
		float Wanted = 0;  // testing: -ShipTwilight=<stops of extra exposure at dusk>
		if (FParse::Value(FCommandLine::Get(), TEXT("ShipTwilight="), Wanted)) TwilightStops = Wanted;
	}
	if (Sun)
	{
		SunLux = Sun->GetComponent()->Intensity;
		Sun->GetComponent()->SetForwardShadingPriority(1);  // the sun, not the moon, shades the water and fog
	}
	// The moon: a second light the sky is lit by (so a moonlit night has a sky,
	// and the sky light something to capture).
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Moon = World->SpawnActor<ADirectionalLight>(FVector(0, 0, 5000), FRotator::ZeroRotator, Params);
	if (Moon)
	{
		UDirectionalLightComponent* Light = Moon->GetComponent();
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetCastShadows(false);
		Light->SetAtmosphereSunLight(true);
		Light->SetAtmosphereSunLightIndex(1);
		Light->SetForwardShadingPriority(0);
		Light->SetLightColor(FLinearColor(0.55f, 0.62f, 0.8f));
		Light->SetIntensity(0);
	}
}

void AShipWeather::Show(const FShipSession& Session, const ss::Vec3& Camera, ACameraActor* View, AShipOcean* Ocean, double Dt)
{
	if (!bFound) Find();
	Clock = FMath::Fmod(Clock + Dt, 3600.0);
	Light(Session, Ocean);
	Air(Session);
	Rain(Session, View);
	Shafts(Session, Camera);
	Stars(Session, Camera);
	Clouds(Session, Camera, Dt);
}

UProceduralMeshComponent* AShipWeather::MakeMesh(const TCHAR* Name)
{
	UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this, Name);
	Mesh->bUseAsyncCooking = false;
	Mesh->bNeverDistanceCull = true;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	Mesh->SetupAttachment(GetRootComponent());
	Mesh->RegisterComponent();
	return Mesh;
}

// The sun by day, the moon by night: its direction and strength on the boats
// and land, and on the water's glitter.
void AShipWeather::Light(const FShipSession& Session, AShipOcean* Ocean)
{
	const double Hour = Session.Hour();
	const double Clouds = Session.Here.clouds;
	const ss::Vec3 SunDir = ss::SunDirection(Hour);
	const ss::Vec3 MoonDir = ss::MoonDirection(Hour);
	const double Dim = ss::CloudDim(Clouds);
	const double MoonLight = ss::MoonLight(MoonDir.y, Clouds);
	// The moon takes over as the sun goes (the browser's applySun: at -0.03).
	const double ByMoon = 1 - ss::SmoothStep(SunDir.y, -0.1, 0.05);

	const auto Face = [](ADirectionalLight* Light, const ss::Vec3& Toward) {
		Light->SetActorRotation(FRotationMatrix::MakeFromX(-ShipData::DirToUE(Toward)).Rotator());
	};
	if (Sun)
	{
		Face(Sun, SunDir);
		// Still lit below the horizon, so the sky holds its twilight; no light
		// on the water and land once it is far below.
		Sun->GetComponent()->SetIntensity(SunLux * Dim * (1 - ss::SmoothStep(-SunDir.y, 0.2, 0.35)));
	}
	if (Moon)
	{
		Face(Moon, MoonDir);
		Moon->GetComponent()->SetIntensity(SunLux * (0.5 / 6.0) * MoonLight * ByMoon);
	}

	if (Ocean)
	{
		// The browser's sun colour for the water, scaled to this material.
		double Rgb[3];
		ss::SunColour(SunDir.y, Rgb);
		const double K = 0.3 * Dim;
		FLinearColor Day(Rgb[0] * K, Rgb[1] * K, Rgb[2] * K);
		const float Cold = 0.14f * 0.3f * static_cast<float>(MoonLight);
		const FLinearColor Night(0.6f * Cold, 0.65f * Cold, 0.78f * Cold);
		const bool bMoon = SunDir.y <= -0.03;
		Ocean->SetSun(ShipData::DirToUE(bMoon ? MoonDir : SunDir), bMoon ? Night : Day);
	}

	if (Exposure)
	{
		// Eyes get used to the dark.
		Exposure->Settings.bOverride_AutoExposureBias = true;
		// and the sky is far dimmer at dusk and dawn than at noon, which a fixed exposure
		// would draw black: open up through twilight, most as the sun slips under.
		const double Twilight = ss::SmoothStep(SunDir.y, 0.1, -0.03) * (1 - ss::SmoothStep(SunDir.y, -0.1, -0.2));
		Stops = 0.77 * ss::NightDark(SunDir.y) + TwilightStops * Twilight;
		Exposure->Settings.AutoExposureBias = static_cast<float>(Stops);
	}
}

// How far you can see: the fog's thickness from the visibility, and its colour.
void AShipWeather::Air(const FShipSession& Session)
{
	if (!Haze) return;
	UExponentialHeightFogComponent* Fog = Haze->GetComponent();
	const ss::WxLocal& Here = Session.Here;
	const double V = FMath::Clamp(Here.visibility, 50.0, 60000.0);
	// Contrast falls to 5% at the visibility: 3 / V a metre. The engine's
	// density is a thousandth of that a centimetre.
	const double Sigma = 3.0 / V;
	Fog->SetFogDensity(static_cast<float>(Sigma * 10));
	// Fog lies low, rain reaches up to the cloud.
	const double SFog = Here.fogVis < 1e8 ? 3.0 / Here.fogVis : 0;
	const double SAll = FMath::Max(0.0, Sigma - 3.0 / 30000);
	const double SRain = FMath::Max(0.0, SAll - SFog);
	const double Layer = SAll > 0 ? (FMath::Min(SFog, SAll) * 250 + SRain * 1500) / SAll : 300;
	Fog->SetFogHeightFalloff(static_cast<float>(FMath::Clamp(10.0 / (Layer * 0.7), 0.006, 0.12)));
	// Nothing hides the near water, until the air is thick.
	Fog->SetStartDistance(static_cast<float>(30000 * ss::SmoothStep(V, 1500, 10000)));
	Fog->SetFogMaxOpacity(static_cast<float>(1 - 0.15 * ss::SmoothStep(V, 5000, 20000)));

	// Fog is white in daylight, darker under rain cloud, all but black at night
	// (the browser's veil colour). Clear air keeps the sky's own blue haze.
	const double Thick = 1 - ss::SmoothStep(V, 3000, 15000);
	const double Dark = 1 - 0.35 * Here.clouds - 0.25 * FMath::Min(Here.rain / 30, 1.0);
	const double Lit = (Session.Daylight * Dark + 0.012) * (SunLux / 9.0) * Thick;
	Fog->SetFogInscatteringColor(FLinearColor(static_cast<float>(3.0 * Lit), static_cast<float>(3.15 * Lit), static_cast<float>(3.35 * Lit)));
	const float Sky = static_cast<float>(1 - Thick);
	Fog->SkyAtmosphereAmbientContributionColorScale = FLinearColor(Sky, Sky, Sky);
	// In clear air the sky has its own haze, and the fog drawn over it was a
	// dark band along the horizon: stop it beyond the sea's edge (40 km). In
	// thick weather it veils the sky too, from where its colour matches.
	Fog->SetFogCutoffDistance(Thick < 0.12 ? 6.0e6f : 0.f);
}

// Rain falling past the lens: streaks on a quad that rides the camera, slanted
// by the wind across the view, as many as the rain is heavy.
void AShipWeather::Rain(const FShipSession& Session, ACameraActor* View)
{
	const ss::WxLocal& Here = Session.Here;
	const bool bOn = Here.rain > 0.3 && View;
	if (!RainQuad)
	{
		if (!bOn) return;
		RainQuad = MakeMesh(TEXT("Rain"));
		RainQuad->AttachToComponent(View->GetRootComponent(), FAttachmentTransformRules::KeepRelativeTransform);
		RainQuad->TranslucencySortPriority = 100;
		if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Rain.M_Rain")))
		{
			RainMat = UMaterialInstanceDynamic::Create(Base, this);
			RainQuad->SetMaterial(0, RainMat);
		}
	}
	RainQuad->SetVisibility(bOn);
	if (!bOn || !RainMat) return;

	// A quad 30 cm ahead, a little more than fills the view.
	FVector2D Size(1600, 1000);
	if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(Size);
	const double Aspect = Size.Y > 1 ? Size.X / Size.Y : 1.6;
	if (FMath::Abs(Aspect - RainAspect) > 0.01 || RainQuad->GetNumSections() == 0)
	{
		RainAspect = Aspect;
		const double D = 30, HalfW = D * FMath::Tan(FMath::DegreesToRadians(42.5)) * 1.3, HalfH = HalfW / Aspect;
		const TArray<FVector> Verts = {FVector(D, -HalfW, HalfH), FVector(D, HalfW, HalfH), FVector(D, -HalfW, -HalfH), FVector(D, HalfW, -HalfH)};
		const TArray<FVector2D> UVs = {FVector2D(0, 0), FVector2D(1, 0), FVector2D(0, 1), FVector2D(1, 1)};
		const TArray<int32> Index = {0, 1, 2, 2, 1, 3};
		RainQuad->CreateMeshSection(0, Verts, Index, TArray<FVector>(), UVs, TArray<FColor>(), TArray<FProcMeshTangent>(), false);
		if (RainMat) RainQuad->SetMaterial(0, RainMat);
	}

	// The wind blows the rain across the view: the streaks lean downwind.
	const double Th = FMath::DegreesToRadians(Here.windFrom);
	const double Blow = FMath::Min(Here.windSpeed, 25.0) * 0.8;
	const FVector Wind(-FMath::Cos(Th) * Blow, -FMath::Sin(Th) * Blow, 0);
	const double Fall = 6 + FMath::Min(Here.rain, 50.0) / 15;
	const double Slant = FMath::Clamp(-FVector::DotProduct(Wind, View->GetActorRightVector()) / Fall, -1.2, 1.2);
	const double Lit = 0.25 + 1.6 * Session.Daylight;
	const float Grey = static_cast<float>(Lit * (SunLux / 9.0));
	RainMat->SetScalarParameterValue(TEXT("Amount"), static_cast<float>(FMath::Min(1.0, 0.08 + Here.rain / 40)));
	RainMat->SetScalarParameterValue(TEXT("Slant"), static_cast<float>(Slant));
	RainMat->SetScalarParameterValue(TEXT("Clock"), static_cast<float>(Clock));
	RainMat->SetScalarParameterValue(TEXT("Aspect"), static_cast<float>(Aspect));
	RainMat->SetVectorParameterValue(TEXT("Colour"), FLinearColor(0.7f * Grey, 0.72f * Grey, 0.76f * Grey));
}

// The curtain of rain under each squall cell, seen from outside it: you watch it come.
void AShipWeather::Shafts(const FShipSession& Session, const ss::Vec3& Camera)
{
	const ss::WxLocal& Here = Session.Here;
	const double SAll = FMath::Max(0.0, 3.0 / FMath::Max(Here.visibility, 50.0) - 3.0 / 30000);
	const float Grey = static_cast<float>((Session.Daylight + 0.01) * (SunLux / 9.0));
	int32 Used = 0;
	if (Session.bWxChanging)
	{
		for (const ss::WxCell& C : Session.Wx.cells)
		{
			if (C.I < 0.05) continue;
			const double D = std::hypot(C.x - Camera.x, C.z - Camera.z);
			if (D > 30000) continue;
			// Faded out when you are under it, and seen through the air between.
			const double Inside = 1 - ss::SmoothStep(D, C.r * 0.7, C.r * 1.4);
			const double Through = FMath::Exp(-SAll * FMath::Max(D - C.r, 0.0));
			// (a grey curtain at night would glow against the black sky, so it fades with the light)
			const double A = FMath::Min(0.95, 0.55 + C.rain / 60) * C.I * (1 - Inside) * Through * FMath::Min(1.0, 0.04 + Session.Daylight * 3);
			if (A < 0.02) continue;
			if (Used >= ShaftMeshes.Num())
			{
				UProceduralMeshComponent* Mesh = MakeMesh(*FString::Printf(TEXT("Shaft%d"), Used));
				// An open cylinder, 1 m across and 1 m high, scaled to the cell.
				constexpr int32 N = 40;
				TArray<FVector> Verts, Normals;
				TArray<FVector2D> UVs;
				TArray<int32> Index;
				for (int32 I = 0; I <= N; I++)
				{
					const double Angle = 2 * PI * I / N, X = FMath::Cos(Angle), Y = FMath::Sin(Angle);
					Verts.Add(FVector(X * 100, Y * 100, 0));
					Verts.Add(FVector(X * 100, Y * 100, 100));
					Normals.Add(FVector(X, Y, 0));
					Normals.Add(FVector(X, Y, 0));
					UVs.Add(FVector2D(static_cast<double>(I) / N, 0));
					UVs.Add(FVector2D(static_cast<double>(I) / N, 1));
				}
				for (int32 I = 0; I < N; I++)
					for (int32 K : {0, 2, 1, 1, 2, 3}) Index.Add(I * 2 + K);
				Mesh->CreateMeshSection(0, Verts, Index, Normals, UVs, TArray<FColor>(), TArray<FProcMeshTangent>(), false);
				UMaterialInstanceDynamic* Mat = nullptr;
				if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Shaft.M_Shaft")))
				{
					Mat = UMaterialInstanceDynamic::Create(Base, this);
					Mesh->SetMaterial(0, Mat);
				}
				ShaftMeshes.Add(Mesh);
				ShaftMats.Add(Mat);
			}
			UProceduralMeshComponent* Mesh = ShaftMeshes[Used];
			const FVector Foot = ShipData::ToUE(C.x, -2, C.z);
			Mesh->SetVisibility(true);
			Mesh->SetWorldLocationAndRotation(Foot, FQuat::Identity);
			Mesh->SetWorldScale3D(FVector(C.r * 0.9, C.r * 0.9, 1400));
			if (UMaterialInstanceDynamic* Mat = ShaftMats[Used])
			{
				Mat->SetScalarParameterValue(TEXT("Opacity"), static_cast<float>(A));
				Mat->SetScalarParameterValue(TEXT("CentreX"), static_cast<float>(Foot.X));
				Mat->SetScalarParameterValue(TEXT("CentreY"), static_cast<float>(Foot.Y));
				Mat->SetVectorParameterValue(TEXT("Colour"), FLinearColor(0.4f * Grey, 0.44f * Grey, 0.5f * Grey));
			}
			Used++;
		}
	}
	for (int32 I = Used; I < ShaftMeshes.Num(); I++) ShaftMeshes[I]->SetVisibility(false);
}

// Stars on the night sky, added to the atmosphere behind everything.
void AShipWeather::Stars(const FShipSession& Session, const ss::Vec3& Camera)
{
	const double Sy = ss::SunDirection(Session.Hour()).y;
	const double Clear = 1 - ss::SmoothStep(Session.Here.clouds, 0.35, 0.95);
	const double Bright = ss::NightDark(Sy) * Clear;
	if (!StarDome)
	{
		if (Bright < 0.01) return;
		StarDome = MakeDome(TEXT("Stars"), TEXT("/Game/Materials/M_Stars.M_Stars"), StarMat);
	}
	StarDome->SetVisibility(Bright > 0.01);
	if (Bright <= 0.01) return;
	StarDome->SetWorldLocation(ShipData::ToUE(Camera));
	if (StarMat)
	{
		StarMat->SetScalarParameterValue(TEXT("Bright"), static_cast<float>(Bright * 3));
		StarMat->SetScalarParameterValue(TEXT("Clock"), static_cast<float>(Clock));
	}
}

// A sphere round the camera, far behind everything, wearing a sky-layer material.
UStaticMeshComponent* AShipWeather::MakeDome(const TCHAR* Name, const TCHAR* Material, TObjectPtr<UMaterialInstanceDynamic>& Mat)
{
	UStaticMeshComponent* Dome = NewObject<UStaticMeshComponent>(this, Name);
	Dome->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
	Dome->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Dome->SetCastShadow(false);
	Dome->bNeverDistanceCull = true;
	Dome->SetupAttachment(GetRootComponent());
	Dome->SetWorldScale3D(FVector(8e5));  // 400 km
	Dome->RegisterComponent();
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, Material))
	{
		Mat = UMaterialInstanceDynamic::Create(Base, this);
		Dome->SetMaterial(0, Mat);
	}
	return Dome;
}

// Cloud: a layer of cumulus that drifts with the wind, thicker as the cover grows,
// lit from the sun's side, dark where it is thick and grey under rain.
void AShipWeather::Clouds(const FShipSession& Session, const ss::Vec3& Camera, double Dt)
{
	if (!bClouds) return;  // off: no dome is made, so it costs nothing
	const ss::WxLocal& Here = Session.Here;
	const double Fade = 1 - ss::SmoothStep(Here.visibility, 3000, 15000);  // none left in thick fog
	const bool bOn = Here.clouds > 0.03 && Fade < 0.99;
	if (!CloudDome)
	{
		if (!bOn) return;
		CloudDome = MakeDome(TEXT("Clouds"), TEXT("/Game/Materials/M_Clouds.M_Clouds"), CloudMat);
	}
	CloudDome->SetVisibility(bOn);
	if (!bOn || !CloudMat) return;
	CloudDome->SetWorldLocation(ShipData::ToUE(Camera));

	// Drifting downwind (the air's own speed, a thousand times smaller in km).
	const double Th = FMath::DegreesToRadians(Here.windFrom);
	CloudX += -FMath::Cos(Th) * Here.windSpeed * 0.001 * Dt;
	CloudY += -FMath::Sin(Th) * Here.windSpeed * 0.001 * Dt;

	const ss::Vec3 SunDir = ss::SunDirection(Session.Hour());
	const FVector ToSun = ShipData::DirToUE(SunDir);
	double Rgb[3];
	ss::SunColour(SunDir.y, Rgb);
	const double Peak = FMath::Max(FMath::Max(Rgb[0], Rgb[1]), FMath::Max(Rgb[2], 1e-3));
	const double Wet = 1 - 0.35 * FMath::Min(Here.rain / 30, 1.0);
	CloudMat->SetScalarParameterValue(TEXT("Cover"), static_cast<float>(Here.clouds));
	CloudMat->SetScalarParameterValue(TEXT("OffsetX"), static_cast<float>(FMath::Fmod(CloudX, 400.0)));
	CloudMat->SetScalarParameterValue(TEXT("OffsetY"), static_cast<float>(FMath::Fmod(CloudY, 400.0)));
	CloudMat->SetScalarParameterValue(TEXT("SunX"), static_cast<float>(ToSun.X));
	CloudMat->SetScalarParameterValue(TEXT("SunY"), static_cast<float>(ToSun.Y));
	CloudMat->SetScalarParameterValue(TEXT("Light"), static_cast<float>(2.6 * (SunLux / 9.0) * (Session.Daylight * Wet + 0.02)));
	CloudMat->SetScalarParameterValue(TEXT("Fade"), static_cast<float>(1 - Fade));
	CloudMat->SetVectorParameterValue(TEXT("Tint"), FLinearColor(static_cast<float>(Rgb[0] / Peak), static_cast<float>(Rgb[1] / Peak), static_cast<float>(Rgb[2] / Peak)));
}
