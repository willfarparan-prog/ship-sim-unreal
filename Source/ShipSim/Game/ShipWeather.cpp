#include "ShipWeather.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"

#include "CloudField.h"
#include "ShipData.h"
#include "ShipOcean.h"

#include "Camera/CameraActor.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/World.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

namespace
{
	// The engine's fog fades as 2 to the minus (density x distance), not e to
	// the minus: a density meant as an extinction (3 / visibility) is divided
	// by ln 2.
	constexpr double kLn2 = 0.69314718055994531;
	// Fog lies in a layer this deep (its scale height, m), rain reaches up to the cloud.
	constexpr double kFogLayer = 250;
}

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
		TActorIterator<ASkyAtmosphere> It(World);
		if (It) SkyAir = *It;
		// Testing: -ShipAerosol=<optical depth>[,<Angstrom exponent>,<asymmetry>] fixes the
		// sky's haze (otherwise it follows the visibility; see Air).
		FString Text;
		if (FParse::Value(FCommandLine::Get(), TEXT("ShipAerosol="), Text, false))
		{
			TArray<FString> Parts;
			Text.ParseIntoArray(Parts, TEXT(","));
			for (int32 I = 0; I < FMath::Min(Parts.Num(), 3); I++) AerosolForced[I] = FCString::Atof(*Parts[I]);
		}
	}
	{
		float Wanted = 0;  // testing: -ShipTwilight=<stops of extra exposure at dusk>
		if (FParse::Value(FCommandLine::Get(), TEXT("ShipTwilight="), Wanted)) TwilightStops = Wanted;
		// testing: -ShipOvercast=<stops of extra exposure under a full overcast>
		if (FParse::Value(FCommandLine::Get(), TEXT("ShipOvercast="), Wanted)) OvercastStops = Wanted;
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
	Clouds(Session, Camera, Ocean, Dt);  // first: what the layer hides, the sun's light need not be dimmed for
	Light(Session, Ocean);
	Air(Session);
	Rain(Session, View);
	Shafts(Session, Camera);
	Stars(Session, Camera);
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
	// Cloud that is drawn casts its own shadows (the light function and the
	// water's own), so the light above it is the clear sky's. What is not
	// drawn dims it evenly.
	const double Dim = FMath::Lerp(ss::CloudDim(Clouds), 1.0, CloudShow);
	const double MoonLight = ss::MoonLight(MoonDir.y, Clouds);  // (the moon's has no light function)
	const double MoonOnWater = FMath::Lerp(MoonLight, ss::MoonLight(MoonDir.y, 0), CloudShow);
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
		// A fog bank dims the beam on its way down (Beer-Lambert): the fog's
		// extinction times its depth, along the slant (the Earth's curve
		// bounds it at the horizon). Sea fog 4 km thick lets through about
		// 0.6 of the beam with the sun 25 degrees up, 2 km 0.4. What it takes
		// lights the fog, which the water mirrors and is lit by through the sky
		// light. (Only the water's: the engine's sun also lights the sky and
		// the clouds above the fog.)
		const double FogUp = Session.Here.fogVis < 1e8 ? 3.0 / Session.Here.fogVis * kFogLayer : 0;
		const auto Beam = [FogUp](double Up) { return FMath::Exp(-FogUp / FMath::Sqrt(Up * Up + 2 * kFogLayer / 6.371e6)); };
		const double K = 0.3 * Dim * Beam(SunDir.y);
		FLinearColor Day(Rgb[0] * K, Rgb[1] * K, Rgb[2] * K);
		const float Cold = 0.14f * 0.3f * static_cast<float>(MoonOnWater * Beam(MoonDir.y));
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
		// Under cloud by day, as a camera or the eye would: the sun is off the
		// sea, and with the exposure fixed an overcast sea came out about half
		// as bright as photographs of one (Docs/sea-look.md). Less under the
		// heavy sky of a storm, which is dark and should stay so: half as much
		// by full cover, as the gale photograph is.
		const double Day = ss::SmoothStep(SunDir.y, 0.05, 0.2);
		const double Overcast = ss::SmoothStep(Clouds, 0.3, 0.7) * (1 - 0.57 * ss::SmoothStep(Clouds, 0.7, 0.95));
		Stops = 0.77 * ss::NightDark(SunDir.y) + TwilightStops * Twilight + OvercastStops * Day * Overcast;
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
	// The haze is the sky's own: aerosol in its air (SkyAtmosphere's Mie
	// scattering, 1.2 km deep), which lights the sky as well as veiling what is
	// far off. Its optical depth from the haze's visibility, less what clean air
	// scatters (Rayleigh, 0.0136 a km in green): 0.10 at 30 km, about Miami's in
	// winter (sun photometers; 0.05 to 0.15 over the sea). The engine's default air
	// held almost none (0.005): its sky darkened two to four times faster above the
	// horizon than the CIE clear sky, and the far sea mirrored that dark blue. Sea
	// air's aerosol scatters blue more than red (Angstrom exponent about 0.8) and
	// less sharply forward than the engine's (asymmetry 0.7, not 0.8, whose glare
	// round the sun was twice the CIE sky's). The fog keeps only the fog and rain.
	const double HazeV = FMath::Clamp(Here.hazeVis, 1000.0, 200000.0);
	const double HazeKm = FMath::Max(3000.0 / HazeV - 0.0136, 0.0);  // aerosol extinction, a km
	const float Aerosol = AerosolForced.X >= 0 ? AerosolForced.X : static_cast<float>(FMath::Clamp(HazeKm * 1.2, 0.03, 0.6));
	if (SkyAir && FMath::Abs(Aerosol - AerosolSet) > 0.002f)
	{
		AerosolSet = Aerosol;
		USkyAtmosphereComponent* Air = SkyAir->GetComponent();
		// Red, green and blue as about 680, 550 and 440 nm, scaled to green.
		const float Alpha = AerosolForced.Y;
		const FLinearColor Tint(FMath::Pow(550.f / 680.f, Alpha), 1.f, FMath::Pow(550.f / 440.f, Alpha));
		Air->SetMieScattering(Tint / Tint.B);
		Air->SetMieScatteringScale(Aerosol / 1.2f * 0.97f * Tint.B);
		Air->SetMieAbsorptionScale(Aerosol / 1.2f * 0.03f);
		Air->SetMieAnisotropy(AerosolForced.Z);
	}
	// (The air's own share of the visibility is drawn by the sky; the fog draws the rest.)
	// Without the ln 2 the fog left 12.5% of the contrast at the visibility,
	// not 5%: 1.44 times thinner than the weather's.
	const double FogSigma = FMath::Max(Sigma - 3.0 / HazeV, 0.0);
	Fog->SetFogDensity(static_cast<float>(FogSigma / kLn2 * 10));
	const double SFog = Here.fogVis < 1e8 ? 3.0 / Here.fogVis : 0;
	const double SAll = FMath::Max(0.0, Sigma - 3.0 / 30000);
	const double SRain = FMath::Max(0.0, SAll - SFog);
	const double Layer = SAll > 0 ? (FMath::Min(SFog, SAll) * kFogLayer + SRain * 1500) / SAll : 300;
	Fog->SetFogHeightFalloff(static_cast<float>(FMath::Clamp(10.0 / (Layer * 0.7), 0.006, 0.12)));
	// Nothing hides the near water, until the air is thick.
	Fog->SetStartDistance(static_cast<float>(30000 * ss::SmoothStep(V, 1500, 10000)));
	Fog->SetFogMaxOpacity(static_cast<float>(1 - 0.15 * ss::SmoothStep(V, 5000, 20000)));

	// In a gale the wind tears spray off the crests and carries it along the
	// sea: a white layer some metres deep that thickens into a storm's murk
	// (Beaufort: "spray affects visibility" from force 9).
	const double SprayKt = Session.Sea.windSpeed / 0.5144;
	const double Spume = ss::SmoothStep(SprayKt, 34, 62);
	Fog->SetSecondFogDensity(static_cast<float>(Spume * 3.0 / FMath::Lerp(25000.0, 5000.0, Spume) / kLn2 * 10));
	Fog->SetSecondFogHeightFalloff(static_cast<float>(10.0 / (FMath::Lerp(8.0, 25.0, Spume) * 0.7)));
	Fog->SetSecondFogHeightOffset(0.f);

	// Fog is white in daylight, darker under rain cloud, all but black at night
	// (the browser's veil colour). Clear air keeps the sky's own blue haze.
	const double Thick = 1 - ss::SmoothStep(V, 3000, 15000);
	const double Dark = 1 - 0.35 * Here.clouds - 0.25 * FMath::Min(Here.rain / 30, 1.0);
	const double Lit = (Session.Daylight * Dark + 0.012) * (SunLux / 9.0) * Thick;
	// Under a cloud layer clear air's haze is lit by the grey ceiling, not by blue sky.
	// (The clouds in three dimensions are veiled by it out to the horizon: it must
	// match the pale sky there under any cover, or they speckle against it.)
	const bool bFar = CloudVolume && CloudVolume->FindComponentByClass<UVolumetricCloudComponent>()->IsVisible();
	const double Grey = CloudShow * FMath::Lerp(bFar ? 0.65 : 0.0, 1.0, ss::SmoothStep(Here.clouds, 0.2, 0.95)) * (1 - Thick);
	// It warms and dims as the sun goes down.
	const double High = ss::SmoothStep(ss::SunDirection(Session.Hour()).y, 0.05, 0.4), Veil = 1.3 * Grey * Session.Daylight * (SunLux / 9.0) * FMath::Lerp(0.45, 1.0, High);
	Fog->SetFogInscatteringColor(FLinearColor(static_cast<float>(3.0 * Lit + Veil), static_cast<float>(3.15 * Lit + Veil * FMath::Lerp(0.86, 1.04, High)),
		static_cast<float>(3.35 * Lit + Veil * FMath::Lerp(0.78, 1.1, High))));
	const float Sky = static_cast<float>((1 - Thick) * (1 - 0.8 * Grey));
	Fog->SkyAtmosphereAmbientContributionColorScale = FLinearColor(Sky, Sky, Sky);
	// In clear air the sky has its own haze, and the fog drawn over it was a
	// dark band along the horizon: stop it beyond the sea's edge (40 km). In
	// thick weather it veils the sky too, from where its colour matches.
	// (The clouds in three dimensions run on past 60 km, and are veiled as far as they go.)
	Fog->SetFogCutoffDistance(Thick < 0.12 ? (bFar ? 4.0e7f : 6.0e6f) : 0.f);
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

// The cloud layer (Tools/unreal/clouds.hlsl): drifts with the wind and covers as
// much of the sky as the weather says. The same map is drawn on the sky, mirrored
// in the water, and shades the sun on the sea, the land and the boats.
void AShipWeather::Clouds(const FShipSession& Session, const ss::Vec3& Camera, AShipOcean* Ocean, double Dt)
{
	const ss::WxLocal& Here = Session.Here;
	UTexture* Map = Ocean ? Ocean->CloudFieldTexture() : nullptr;
	// Thick fog hides it; the last wisps fade out as the sky clears.
	CloudShow = bClouds && Map ? ss::SmoothStep(Here.visibility, 3000, 15000) * ss::SmoothStep(Here.clouds, 0.02, 0.06) : 0;
	const bool bOn = CloudShow > 0.01;
	if (!bOn) CloudShow = 0;
	if (bOn && !CloudDome)
	{
		CloudDome = MakeDome(TEXT("Clouds"), TEXT("/Game/Materials/M_Clouds.M_Clouds"), CloudMat);
		CloudDome->SetWorldScale3D(FVector(1e6));  // 500 km: behind the stars
		if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_CloudShadow.M_CloudShadow")))
			CloudShadowMat = UMaterialInstanceDynamic::Create(Base, this);
	}
	// Testing: -ShipCloudVolume=0/1, the flat layer or the volumetric clouds whatever the water quality.
	static const int32 Forced = [] { int32 V = -1; FParse::Value(FCommandLine::Get(), TEXT("ShipCloudVolume="), V); return V; }();
	const bool bVolume = bOn && (Forced >= 0 ? Forced > 0 : Ocean->QualityLevel() >= 2);
	if (bVolume && !CloudVolume)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		CloudVolume = GetWorld()->SpawnActor<AVolumetricCloud>(FVector::ZeroVector, FRotator::ZeroRotator, Params);
		UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_CloudVolume.M_CloudVolume"));
		if (CloudVolume && Base)
		{
			CloudVolumeMat = UMaterialInstanceDynamic::Create(Base, this);
			UVolumetricCloudComponent* Layer = CloudVolume->FindComponentByClass<UVolumetricCloudComponent>();
			Layer->SetLayerBottomAltitude(1.2f);
			Layer->SetLayerHeight(2.4f);
			Layer->SetTracingMaxDistance(15.f);  // from where the eye enters the layer
			Layer->SetViewSampleCountScale(2.f);
			Layer->SetTracingStartMaxDistance(350.f);
			Layer->SetMaterial(CloudVolumeMat);
		}
	}
	if (CloudVolume) CloudVolume->FindComponentByClass<UVolumetricCloudComponent>()->SetVisibility(bVolume);
	if (CloudDome) CloudDome->SetVisibility(bOn && !bVolume);
	if (Sun)
	{
		ULightComponent* Light = Sun->GetLightComponent();
		UMaterialInterface* Wanted = bOn ? CloudShadowMat : nullptr;
		if (Light->LightFunctionMaterial != Wanted)
		{
			Light->SetLightFunctionFadeDistance(1e8f);
			Light->SetLightFunctionDisabledBrightness(1.f);
			Light->SetLightFunctionMaterial(Wanted);
		}
	}

	// Drifting downwind, in squares of the map.
	const double Th = FMath::DegreesToRadians(Here.windFrom);
	const double Step = Here.windSpeed * 0.001 * Dt / ss::kCloudTileKm;
	CloudX = FMath::Fmod(CloudX + FMath::Cos(Th) * Step, 1.0);
	CloudY = FMath::Fmod(CloudY + FMath::Sin(Th) * Step, 1.0);
	const FLinearColor P(CloudX, CloudY, Here.clouds, CloudShow);

	const ss::Vec3 SunDir = ss::SunDirection(Session.Hour());
	double Rgb[3];
	ss::SunColour(SunDir.y, Rgb);
	const double Peak = FMath::Max(FMath::Max(Rgb[0], Rgb[1]), FMath::Max(Rgb[2], 1e-3));
	const double Wet = 1 - 0.35 * FMath::Min(Here.rain / 30, 1.0);
	// Testing: -ShipCloudLight=<strength>, how bright the clouds are beside the blue sky.
	static const double Strength = [] { double V = 1.5; FParse::Value(FCommandLine::Get(), TEXT("ShipCloudLight="), V); return V; }();
	const double Bright = Strength * (SunLux / 9.0) * (ss::DaylightFor(SunDir.y, 0) * Wet + 0.012) / Peak;
	// Cloud scatters the sky's blue as well as the sun: by day nearly white, warm only toward sunset.
	const double White = 0.75 * ss::SmoothStep(SunDir.y, 0.1, 0.4);
	const FLinearColor L(FMath::Lerp(Rgb[0], Peak, White) * Bright, FMath::Lerp(Rgb[1], Peak, White) * Bright, FMath::Lerp(Rgb[2], Peak, White) * Bright, 0);
	if (Ocean) Ocean->SetClouds(P, L);
	if (!bOn) return;

	CloudDome->SetWorldLocation(ShipData::ToUE(Camera));
	const FVector Eye = ShipData::ToUE(Camera), ToSun = ShipData::DirToUE(SunDir);
	for (UMaterialInstanceDynamic* M : {CloudMat.Get(), CloudShadowMat.Get(), CloudVolumeMat.Get()})
	{
		if (!M) continue;
		M->SetTextureParameterValue(TEXT("Clouds"), Map);
		M->SetVectorParameterValue(TEXT("CloudP"), P);
		M->SetVectorParameterValue(TEXT("CloudL"), L);
		M->SetVectorParameterValue(TEXT("CloudSun"), FLinearColor(ToSun.X, ToSun.Y, ToSun.Z, 0));
		M->SetVectorParameterValue(TEXT("Eye"), FLinearColor(Eye.X, Eye.Y, Eye.Z, 0));
	}
}
