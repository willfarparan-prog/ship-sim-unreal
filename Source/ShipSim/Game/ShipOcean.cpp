#include "ShipOcean.h"

#include "FoamDetail.h"
#include "RippleDetail.h"
#include "ShipData.h"
#include "ShoreField.h"
#include "Surf.h"

#include "Async/Async.h"

#include "Engine/Texture2D.h"
#include "Engine/Texture2DDynamic.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"
#include "RHI.h"
#include "RHICommandList.h"
#include "RenderingThread.h"

namespace
{
	constexpr int32 kAngles = 256;       // points round the disc
	constexpr double kMaxRadius = 40000; // m
	constexpr int32 kFoamN = 1024;       // foam map texels a side
	constexpr double kFoamSpan = 1024;   // m it covers, round the camera
	constexpr double kHullFoamFade = 2.5; // s: foam left by a hull halves in about 1.7 s
	constexpr int32 kShoreSize = 512;    // shore map, cells a side
	constexpr double kShoreSpan = 12000; // m covered by it
	constexpr int32 kNearSize = 1024;    // the fine shore map round the camera, cells a side
	constexpr double kNearSpan = 2048;   // m covered by it (2 m cells)

	UTexture2D* MakeTexture(int32 W, int32 H, EPixelFormat Format, TextureFilter Filter)
	{
		UTexture2D* T = UTexture2D::CreateTransient(W, H, Format);
		T->SRGB = false;
		T->Filter = Filter;
		T->AddressX = TA_Clamp;
		T->AddressY = TA_Clamp;
		T->NeverStream = true;
		return T;
	}

	/** The z below which a fraction p (< 0.5) of a normal distribution lies. */
	double Probit(double P)
	{
		const double T = FMath::Sqrt(-2 * FMath::Loge(P));
		return -(T - (2.515517 + T * (0.802853 + T * 0.010328)) / (1 + T * (1.432788 + T * (0.189269 + T * 0.001308))));
	}

	void Fill(UTexture2D* T, const void* Data, int64 Size)
	{
		FTexture2DMipMap& Mip = T->GetPlatformData()->Mips[0];
		void* Dest = Mip.BulkData.Lock(LOCK_READ_WRITE);
		FMemory::Memcpy(Dest, Data, Size);
		Mip.BulkData.Unlock();
		T->UpdateResource();
	}
}

namespace
{
	/** Half-float RGBA data for one mip of a dynamic texture. */
	struct FMipSpan
	{
		const uint16* Data;
		int32 W, H;
	};

	/** A texture the CPU fills now and then: half-float RGBA, `Mips` levels, all zero at first. */
	UTexture2DDynamic* MakeDynamic(int32 W, int32 H, int32 Mips, bool bClamp)
	{
		FTexture2DDynamicCreateInfo Info(PF_FloatRGBA, false, false, TF_Bilinear, bClamp ? AM_Clamp : AM_Wrap);
		Info.bSRGB = false;
		UTexture2DDynamic* T = UTexture2DDynamic::Create(W, H, Info);
		if (!T) return nullptr;
		T->NumMips = Mips;
		T->UpdateResource();
		return T;
	}

	/** Copy half-float levels into a dynamic texture on the render thread; `Keep` holds the data until then. */
	void UploadLevels(UTexture2DDynamic* T, TArray<FMipSpan> Levels, std::shared_ptr<const void> Keep)
	{
		FTextureResource* Resource = T ? T->GetResource() : nullptr;
		if (!Resource) return;
		ENQUEUE_RENDER_COMMAND(ShipOceanUpload)([Resource, Levels = MoveTemp(Levels), Keep](FRHICommandListImmediate& RHICmdList) {
			FRHITexture* Texture = Resource->TextureRHI.GetReference();
			if (!Texture) return;
			for (int32 M = 0; M < Levels.Num(); M++)
			{
				const FUpdateTextureRegion2D Region(0, 0, 0, 0, Levels[M].W, Levels[M].H);
				RHICmdList.UpdateTexture2D(Texture, M, Region, Levels[M].W * 8, reinterpret_cast<const uint8*>(Levels[M].Data));
			}
		});
	}

	/** Zeros for every level of a texture, so nothing but a valid number is ever read. */
	void ClearLevels(UTexture2DDynamic* T, int32 W, int32 H, int32 Mips)
	{
		static const std::shared_ptr<std::vector<uint16_t>> Zeros = std::make_shared<std::vector<uint16_t>>(static_cast<size_t>(512) * 512 * 4, 0);
		TArray<FMipSpan> Levels;
		for (int32 M = 0; M < Mips; M++) Levels.Add({Zeros->data(), FMath::Max(W >> M, 1), FMath::Max(H >> M, 1)});
		UploadLevels(T, MoveTemp(Levels), Zeros);
	}
}

AShipOcean::AShipOcean()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

// Built whenever the actor appears (loaded or spawned), never saved.
void AShipOcean::PostRegisterAllComponents()
{
	Super::PostRegisterAllComponents();
	if (!GetWorld() || IsTemplate() || Surface) return;
	Build();
	// A still picture of a moderate sea for the editor's viewport.
	ss::WaveSea Sea;
	Sea.SetVisuals(true);
	Sea.Build();
	const ss::Vec3 At = ShipData::FromUE(GetActorLocation());
	Show(Sea, At.x, At.z, 0.8);
}

void AShipOcean::Build()
{
	// Rings outward: about 1 m apart near the middle, wider with distance.
	TArray<double> Radii;
	const double Step = 2 * PI / kAngles;
	for (double R = 1; R < kMaxRadius; R += FMath::Max(1.0, R * Step)) Radii.Add(R);
	Radii.Add(kMaxRadius);

	TArray<FVector> Verts, Normals;
	TArray<FVector2D> UV0, UV1, UV2, UV3;
	TArray<int32> Index;
	const auto Add = [&](double X, double Y, double Spacing) {
		Verts.Add(FVector(X * 100, Y * 100, 0));
		Normals.Add(FVector::UpVector);
		UV0.Add(FVector2D(X, Y));  // metres from the middle
		UV1.Add(FVector2D(Spacing, 0));
	};
	Add(0, 0, 1);
	for (int32 I = 0; I < Radii.Num(); I++)
	{
		const double R = Radii[I];
		const double Spacing = FMath::Max(1.0, R * Step);
		for (int32 A = 0; A < kAngles; A++)
		{
			const double Angle = (A + (I % 2) * 0.5) * Step;
			Add(R * FMath::Cos(Angle), R * FMath::Sin(Angle), Spacing);
		}
	}
	// Triangles facing up: Unreal's front is (0, 2, 1) for a left-to-right,
	// then front-to-back walk.
	const auto Tri = [&](int32 A, int32 B, int32 C) {
		const FVector N = FVector::CrossProduct(Verts[B] - Verts[C], Verts[A] - Verts[C]);
		if (N.Z >= 0) Index.Append({A, B, C});
		else Index.Append({A, C, B});
	};
	for (int32 A = 0; A < kAngles; A++) Tri(0, 1 + A, 1 + (A + 1) % kAngles);
	for (int32 I = 0; I + 1 < Radii.Num(); I++)
	{
		const int32 In = 1 + I * kAngles, Out = In + kAngles;
		for (int32 A = 0; A < kAngles; A++)
		{
			const int32 B = (A + 1) % kAngles;
			Tri(In + A, Out + A, In + B);
			Tri(In + B, Out + A, Out + B);
		}
	}
	Surface = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
	Surface->SetupAttachment(RootComponent);
	Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Surface->SetCastShadow(false);
	Surface->SetBoundsScale(1.2f);
	Surface->RegisterComponent();
	Surface->CreateMeshSection_LinearColor(0, Verts, Index, Normals, UV0, UV1, UV2, UV3, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false, false);

	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Ocean.M_Ocean"));
	if (!Base) return;
	Material = UMaterialInstanceDynamic::Create(Base, this);
	Surface->SetMaterial(0, Material);

	// The sea: two snapshots (slots) of three tiles, as heights and slopes.
	SeaX.Reset();
	SeaD.Reset();
	for (int32 Slot = 0; Slot < 2; Slot++)
		for (int32 Tile = 0; Tile < ss::kFftCascades; Tile++)
		{
			const FString Name = FString::Printf(TEXT("%d%d"), Slot, Tile);
			UTexture2DDynamic* X = MakeDynamic(ss::kFftN, ss::kFftN, ss::kFftMips, false);
			UTexture2DDynamic* D = MakeDynamic(ss::kFftN, ss::kFftN, ss::kFftMips, false);
			ClearLevels(X, ss::kFftN, ss::kFftN, ss::kFftMips);
			ClearLevels(D, ss::kFftN, ss::kFftN, ss::kFftMips);
			SeaX.Add(X);
			SeaD.Add(D);
			Material->SetTextureParameterValue(*(TEXT("X") + Name), X);
			Material->SetTextureParameterValue(*(TEXT("D") + Name), D);
		}
	HistoryTex.Reset();
	for (int32 H = 0; H < 3; H++)
	{
		UTexture2DDynamic* T = MakeDynamic(2 * ss::kFftN, ss::kFftN, 1, false);
		ClearLevels(T, 2 * ss::kFftN, ss::kFftN, 1);
		HistoryTex.Add(T);
		Material->SetTextureParameterValue(*FString::Printf(TEXT("Hist%d"), H), T);
	}
	WakeTexture = MakeDynamic(512, 512, 1, true);
	ClearLevels(WakeTexture, 512, 512, 1);
	Material->SetTextureParameterValue(TEXT("Wake"), WakeTexture);

	// The foam's detail texture, made once.
	{
		const auto Levels = std::make_shared<const std::vector<std::vector<uint16_t>>>(ss::MakeFoamDetail(ss::kFoamDetailN));
		const int32 Mips = static_cast<int32>(Levels->size());
		DetailTexture = MakeDynamic(ss::kFoamDetailN, ss::kFoamDetailN, Mips, false);
		TArray<FMipSpan> Spans;
		for (int32 M = 0; M < Mips; M++) Spans.Add({(*Levels)[M].data(), FMath::Max(ss::kFoamDetailN >> M, 1), FMath::Max(ss::kFoamDetailN >> M, 1)});
		UploadLevels(DetailTexture, MoveTemp(Spans), Levels);
		Material->SetTextureParameterValue(TEXT("FoamDetail"), DetailTexture);
	}
	// The small waves, made once.
	{
		const auto Levels = std::make_shared<const std::vector<std::vector<uint16_t>>>(ss::MakeRippleDetail(ss::kRippleN));
		const int32 Mips = static_cast<int32>(Levels->size());
		RippleTexture = MakeDynamic(ss::kRippleN, ss::kRippleN, Mips, false);
		TArray<FMipSpan> Spans;
		for (int32 M = 0; M < Mips; M++) Spans.Add({(*Levels)[M].data(), FMath::Max(ss::kRippleN >> M, 1), FMath::Max(ss::kRippleN >> M, 1)});
		UploadLevels(RippleTexture, MoveTemp(Spans), Levels);
		Material->SetTextureParameterValue(TEXT("Ripple"), RippleTexture);
	}
	// The foam map and the material that steps it.
	if (UMaterialInterface* Accum = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_FoamAccum.M_FoamAccum")))
	{
		FoamMaterial = UMaterialInstanceDynamic::Create(Accum, this);
		for (int32 K = 0; K < 2; K++)
		{
			UTextureRenderTarget2D* T = NewObject<UTextureRenderTarget2D>(this);
			T->RenderTargetFormat = RTF_RGBA16f;
			T->ClearColor = FLinearColor(0, 0, 0, 0);
			T->bAutoGenerateMips = false;
			T->AddressX = TA_Clamp;
			T->AddressY = TA_Clamp;
			T->InitAutoFormat(kFoamN, kFoamN);
			T->UpdateResourceImmediate(true);
			FoamTargets[K] = T;
		}
		for (int32 Slot = 0; Slot < 2; Slot++)
			for (int32 Tile = 0; Tile < 2; Tile++)
			{
				const FString Name = FString::Printf(TEXT("%d%d"), Slot, Tile);
				FoamMaterial->SetTextureParameterValue(*(TEXT("X") + Name), SeaX[Slot * 3 + Tile]);
				FoamMaterial->SetTextureParameterValue(*(TEXT("D") + Name), SeaD[Slot * 3 + Tile]);
			}
	}
	bFoamLive = false;
	HeldIndex[0] = HeldIndex[1] = -1;
	HistoryHeld[0] = HistoryHeld[1] = HistoryHeld[2] = nullptr;

	const ss::World& World = ShipData::World();
	if (!World.depths.empty())
	{
		TArray<float> Data;
		Data.SetNumUninitialized(World.gridW * World.gridH * 4);
		for (int32 K = 0; K < World.gridW * World.gridH; K++)
		{
			Data[4 * K] = World.depths[K];
			Data[4 * K + 1] = World.murk[K];
			Data[4 * K + 2] = 0;
			Data[4 * K + 3] = 1;
		}
		DepthTexture = MakeTexture(World.gridW, World.gridH, PF_A32B32G32R32F, TF_Bilinear);
		Fill(DepthTexture, Data.GetData(), Data.Num() * sizeof(float));
		Material->SetTextureParameterValue(TEXT("Depth"), DepthTexture);
		Material->SetVectorParameterValue(TEXT("DepthBox"), FLinearColor(World.gridMinX, World.gridMinZ, World.gridSizeX, World.gridSizeZ));
	}
	// The shore maps (half-float RGBA, SimCore/ShoreField), made as the camera moves.
	ShoreTexture = MakeDynamic(kShoreSize, kShoreSize, 1, true);
	NearTexture = MakeDynamic(kNearSize, kNearSize, 1, true);
	Material->SetTextureParameterValue(TEXT("Shore"), ShoreTexture);
	Material->SetTextureParameterValue(TEXT("Near"), NearTexture);
	if (FoamMaterial) FoamMaterial->SetTextureParameterValue(TEXT("Shore"), ShoreTexture);
	Material->SetVectorParameterValue(TEXT("NearBox"), FLinearColor(0, 0, kNearSpan, 0));
	ShoreX = ShoreZ = NearX = NearZ = 1e12;
	bShoreMade = bNearMade = false;
}

namespace
{
	/** A shore map centred on sim (X, Z) (runs on a worker thread). */
	FShoreMap MakeShoreMap(double X, double Z, double Span, int32 N, double Reach)
	{
		FShoreMap Map;
		Map.MinX = X - Span / 2;
		Map.MinZ = Z - Span / 2;
		Map.Span = Span;
		Map.N = N;
		Map.Data = std::make_shared<const std::vector<uint16_t>>(ss::MakeShoreField(ShipData::World(), Map.MinX, Map.MinZ, Span, N, Reach));
		return Map;
	}
}

// How far each patch of water is from the coastline, and whether that shore is
// a sandy beach: the drawn waves die away at the shore, the sea bed shelves up
// to the beaches and the surf runs in on them. Both maps are remade on a worker
// thread as the camera moves on (the first of each straight away), and
// swapped in when done.
void AShipOcean::UpdateShoreMaps(double X, double Z)
{
	if (!Material) return;
	const auto Apply = [&](const FShoreMap& Map, UTexture2DDynamic* Texture, bool bNear) {
		if (!Map.Data || !Texture) return;
		TArray<FMipSpan> Level;
		Level.Add({Map.Data->data(), Map.N, Map.N});
		UploadLevels(Texture, MoveTemp(Level), Map.Data);
		if (bNear) Material->SetVectorParameterValue(TEXT("NearBox"), FLinearColor(Map.MinX, Map.MinZ, Map.Span, 1));
		else
		{
			ShoreBoxValue = FLinearColor(Map.MinX, Map.MinZ, Map.Span, Map.Span);
			Material->SetVectorParameterValue(TEXT("ShoreBox"), ShoreBoxValue);
		}
	};
	if (ShoreJob.IsValid() && ShoreJob.IsReady())
	{
		const FShoreMap Map = ShoreJob.Get();
		ShoreJob = TFuture<FShoreMap>();
		Apply(Map, ShoreTexture, false);
	}
	if (NearJob.IsValid() && NearJob.IsReady())
	{
		const FShoreMap Map = NearJob.Get();
		NearJob = TFuture<FShoreMap>();
		Apply(Map, NearTexture, true);
	}
	if (!ShoreJob.IsValid() && (FMath::Abs(X - ShoreX) > kShoreSpan / 6 || FMath::Abs(Z - ShoreZ) > kShoreSpan / 6))
	{
		ShoreX = X;
		ShoreZ = Z;
		if (!bShoreMade) Apply(MakeShoreMap(X, Z, kShoreSpan, kShoreSize, 600), ShoreTexture, false);
		else ShoreJob = Async(EAsyncExecution::ThreadPool, [X, Z] { return MakeShoreMap(X, Z, kShoreSpan, kShoreSize, 600); });
		bShoreMade = true;
	}
	if (!NearJob.IsValid() && (FMath::Abs(X - NearX) > kNearSpan / 4 || FMath::Abs(Z - NearZ) > kNearSpan / 4))
	{
		NearX = X;
		NearZ = Z;
		if (!bNearMade) Apply(MakeShoreMap(X, Z, kNearSpan, kNearSize, 520), NearTexture, true);
		else NearJob = Async(EAsyncExecution::ThreadPool, [X, Z] { return MakeShoreMap(X, Z, kNearSpan, kNearSize, 520); });
		bNearMade = true;
	}
}

void AShipOcean::SetUnder(UTexture* Picture, bool bOn)
{
	if (!Material) return;
	if (Picture) Material->SetTextureParameterValue(TEXT("Under"), Picture);
	// Testing: -ShipUnderDebug paints where the water sees a hull behind it.
	static const bool bDebug = FParse::Param(FCommandLine::Get(), TEXT("ShipUnderDebug"));
	Material->SetScalarParameterValue(TEXT("UnderOn"), bOn && Picture ? (bDebug ? 2.f : 1.f) : 0.f);
}

void AShipOcean::SetBeach(UMaterialInstanceDynamic* M)
{
	Beach = M;
	if (Beach) Beach->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(SunToward.X, SunToward.Y, SunToward.Z, 0));
}

void AShipOcean::SetSun(const FVector& Toward, const FLinearColor& Colour)
{
	SunToward = Toward;
	SunColour = FLinearColor(Colour.R, Colour.G, Colour.B, 0);
	if (Beach) Beach->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(Toward.X, Toward.Y, Toward.Z, 0));
	if (!Material) return;
	Material->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(Toward.X, Toward.Y, Toward.Z, 0));
	Material->SetVectorParameterValue(TEXT("SunColour"), FLinearColor(Colour.R, Colour.G, Colour.B, 0));
}

void AShipOcean::Show(ss::WaveSea& Sea, double X, double Z, double Shelter, const ss::WakeSim* Wake)
{
	// Move in whole metres so the mesh points don't crawl over the waves.
	const double OX = FMath::RoundToDouble(X), OZ = FMath::RoundToDouble(Z);
	SetActorLocation(ShipData::ToUE(OX, 0, OZ));
	if (!Material) return;
	UpdateShoreMaps(OX, OZ);
	// The surf on the beaches (SimCore/Surf), as the boats feel it. Testing: -ShipSurf=0 none.
	static const bool bSurf = [] { int32 V = 1; FParse::Value(FCommandLine::Get(), TEXT("ShipSurf="), V); return V != 0; }();
	Material->SetVectorParameterValue(TEXT("SurfP"), FLinearColor(bSurf ? Sea.surfParams.height : 0, Sea.surfParams.period, 0, 0));
	if (Beach)
	{
		Beach->SetVectorParameterValue(TEXT("SurfP"), FLinearColor(bSurf ? Sea.surfParams.height : 0, Sea.surfParams.period, 0, 0));
		Beach->SetScalarParameterValue(TEXT("SimTime"), static_cast<float>(FMath::Fmod(Sea.time, 3600.0)));
	}

	// The two snapshots round now.
	ss::SeaPair Pair;
	const std::shared_ptr<const ss::FftSpectrum> Spec = Sea.Spectrum();
	if (!Spec || !Sea.Frame(Sea.time, Pair) || !Pair.a || !Pair.b) return;
	constexpr int32 N = ss::kFftN;
	const auto Ensure = [&](const std::shared_ptr<const ss::SeaSnapshot>& S) {
		const int32 Slot = static_cast<int32>(S->index & 1);
		if (!S->hasGpu || (HeldIndex[Slot] == S->index && HeldGeneration[Slot] == S->generation)) return;
		for (int32 Tile = 0; Tile < ss::kFftCascades; Tile++)
		{
			TArray<FMipSpan> LevelsX, LevelsD;
			for (int32 M = 0; M < ss::kFftMips; M++)
			{
				LevelsX.Add({S->x[Tile].data() + 4 * ss::FftMipStart(M), N >> M, N >> M});
				LevelsD.Add({S->d[Tile].data() + 4 * ss::FftMipStart(M), N >> M, N >> M});
			}
			UploadLevels(SeaX[Slot * 3 + Tile], MoveTemp(LevelsX), S);
			UploadLevels(SeaD[Slot * 3 + Tile], MoveTemp(LevelsD), S);
		}
		HeldIndex[Slot] = S->index;
		HeldGeneration[Slot] = S->generation;
	};
	Ensure(Pair.a);
	Ensure(Pair.b);
	double Blend[2] = {0, 0};
	Blend[Pair.a->index & 1] += 1 - Pair.f;
	Blend[Pair.b->index & 1] += Pair.f;
	const FLinearColor SeaBlend(Blend[0], Blend[1], 0, 0);
	Material->SetVectorParameterValue(TEXT("SeaBlend"), SeaBlend);

	// Each tile and where the mesh's middle sits within it (wrapped, in doubles).
	const auto Wrap = [](double V, double Period) { return V - FMath::FloorToDouble(V / Period) * Period; };
	Material->SetVectorParameterValue(TEXT("TileSize"), FLinearColor(Spec->L[0], Spec->L[1], Spec->L[2], 0));
	Material->SetVectorParameterValue(TEXT("TileOff01"), FLinearColor(Wrap(OX, Spec->L[0]), Wrap(OZ, Spec->L[0]), Wrap(OX, Spec->L[1]), Wrap(OZ, Spec->L[1])));
	Material->SetVectorParameterValue(TEXT("TileOff2"), FLinearColor(Wrap(OX, Spec->L[2]), Wrap(OZ, Spec->L[2]), 0, 0));
	if (!CurveTexture || CurveGeneration != Spec->generation)
	{
		TArray<FLinearColor> Curve;
		for (int32 I = 0; I < ss::kShelterSteps; I++)
			Curve.Add(FLinearColor(Spec->shelterCurve[0][I], Spec->shelterCurve[1][I], Spec->shelterCurve[2][I], 1));
		CurveTexture = MakeTexture(ss::kShelterSteps, 1, PF_A32B32G32R32F, TF_Bilinear);
		Fill(CurveTexture, Curve.GetData(), Curve.Num() * sizeof(FLinearColor));
		Material->SetTextureParameterValue(TEXT("ShelterCurve"), CurveTexture);
		CurveGeneration = Spec->generation;
	}

	// The squeeze a few seconds ago, for the foam left by breaking crests.
	const double Tp = Spec->peakPeriod;
	const double Lags[3] = {Tp * 0.15, Tp * 0.35, Tp * 0.6};
	std::shared_ptr<const std::vector<uint16_t>> Copies[3];
	double Ages[3];
	Sea.History(Sea.time, Lags, Copies, Ages);
	for (int32 H = 0; H < 3; H++)
		if (Copies[H] && Copies[H].get() != HistoryHeld[H])
		{
			TArray<FMipSpan> Level;
			Level.Add({Copies[H]->data(), 2 * N, N});
			UploadLevels(HistoryTex[H], MoveTemp(Level), Copies[H]);
			HistoryHeld[H] = Copies[H].get();
		}
	Material->SetVectorParameterValue(TEXT("FoamTau"), FLinearColor(Ages[0], Ages[1], Ages[2], 0));

	Material->SetVectorParameterValue(TEXT("Origin"), FLinearColor(OX, OZ, Wrap(OX, 1024), Wrap(OZ, 1024)));
	Material->SetScalarParameterValue(TEXT("Shelter"), static_cast<float>(Shelter));
	Material->SetScalarParameterValue(TEXT("SimTime"), static_cast<float>(FMath::Fmod(Sea.time, 3600.0)));
	Material->SetScalarParameterValue(TEXT("Wind"), static_cast<float>(Sea.windKts));
	Material->SetScalarParameterValue(TEXT("SigHeight"), static_cast<float>(Spec->sigHeight));
	// Testing: -ShipRipples=<gain> (0 none, 1 as made).
	static const float RippleGain = [] { float V = 1.3f; FParse::Value(FCommandLine::Get(), TEXT("ShipRipples="), V); return V; }();
	Material->SetScalarParameterValue(TEXT("RippleGain"), RippleGain);
	static const int32 WaterDebug = [] { int32 V = 0; FParse::Value(FCommandLine::Get(), TEXT("ShipWaterDebug="), V); return V; }();
	Material->SetScalarParameterValue(TEXT("WaterDebug"), static_cast<float>(WaterDebug));
	// Testing: -ShipWaterTune=blur,lift,colour,reflection tries other water (M_Ocean's WaterTune).
	static const TArray<float> Tune = [] {
		TArray<float> Out;
		FString Text;
		if (FParse::Value(FCommandLine::Get(), TEXT("ShipWaterTune="), Text, false))
		{
			TArray<FString> Parts;
			Text.ParseIntoArray(Parts, TEXT(","));
			for (const FString& Part : Parts) Out.Add(FCString::Atof(*Part));
		}
		return Out;
	}();
	if (Tune.Num() == 4) Material->SetVectorParameterValue(TEXT("WaterTune"), FLinearColor(Tune[0], Tune[1], Tune[2], Tune[3]));
	Material->SetVectorParameterValue(TEXT("JParts"), FLinearColor(Spec->jPart[0], Spec->jPart[1], Spec->sigmaJ, 0));
	// Whitecaps cover about 3.84e-6 U^3.41 of the sea (Monahan and O'Muircheartaigh); a
	// crest breaks where the surface is squeezed that far into the tail (J low).
	const double U = FMath::Max(Sea.windSpeed, 0.3);
	const double Breaking = FMath::Clamp((U - 3) / 20, 0.0, 1.0);
	const double Cover = FMath::Min(3.84e-6 * FMath::Pow(U, 3.41), 0.3);
	const double Fresh = FMath::Min(Cover * 0.44, 0.09);
	const double Threshold = U < 3 || Fresh < 1e-5 ? -1 : 1 + Spec->sigmaJ * Probit(Fresh);
	Material->SetVectorParameterValue(TEXT("FoamP"), FLinearColor(Threshold, Spec->sigmaJ * 0.45, FMath::Clamp(Tp * 0.45, 2.5, 9.0), Breaking));

	// The way the wind blows to, Unreal axes.
	const double Toward = FMath::DegreesToRadians(Sea.windFrom + 180);
	Material->SetVectorParameterValue(TEXT("WindDir"), FLinearColor(FMath::Cos(Toward), FMath::Sin(Toward), 0, 0));

	// The foam map, a frame on (sea time, so it stops when the game pauses).
	const double FoamDt = Sea.time - FoamTime;
	FoamTime = Sea.time;
	if (bFoamMap && FoamMaterial && FoamTargets[0] && FoamTargets[1])
		StepFoam(Sea, *Spec, SeaBlend, X, Z, FoamDt);
	else Material->SetVectorParameterValue(TEXT("FoamBox"), FLinearColor(0, 0, kFoamSpan, 0));

	// The waves, foam and bubbles of your boat's wake.
	const std::shared_ptr<const ss::WakeFrame> Frame = Wake ? Wake->Latest() : nullptr;
	if (Frame && Frame->extent > 0 && Frame->tex.size() == static_cast<size_t>(ss::kWakeN) * ss::kWakeN * 4)
	{
		if (Frame->number != WakeHeld)
		{
			TArray<FMipSpan> Level;
			Level.Add({Frame->tex.data(), ss::kWakeN, ss::kWakeN});
			UploadLevels(WakeTexture, MoveTemp(Level), Frame);
			WakeHeld = Frame->number;
		}
		Material->SetVectorParameterValue(TEXT("WakeBox"), FLinearColor(Frame->cx, Frame->cz, Frame->extent, 1.0 / ss::kWakeN));
		Material->SetVectorParameterValue(TEXT("WakeAnchor"), FLinearColor(Frame->ax, Frame->az, 0, 0));
		Material->SetScalarParameterValue(TEXT("BoilScale"), static_cast<float>(Frame->boilScale));
	}
	else Material->SetVectorParameterValue(TEXT("WakeBox"), FLinearColor(0, 0, 0, 1.0 / ss::kWakeN));
}

void AShipOcean::StepFoam(const ss::WaveSea& Sea, const ss::FftSpectrum& Spec, const FLinearColor& Blend, double X, double Z, double Dt)
{
	// The box moves in whole texels, so what it remembers stays put on the sea.
	const double Texel = kFoamSpan / kFoamN;
	const double CX = FMath::RoundToDouble(X / Texel) * Texel, CZ = FMath::RoundToDouble(Z / Texel) * Texel;
	// A jump (a new boat, a new place, time skipped): start afresh.
	if (!bFoamLive || Dt < 0 || Dt > 1 || FMath::Abs(CX - FoamX) > kFoamSpan * 0.5 || FMath::Abs(CZ - FoamZ) > kFoamSpan * 0.5)
	{
		for (UTextureRenderTarget2D* T : FoamTargets) UKismetRenderingLibrary::ClearRenderTarget2D(this, T, FLinearColor(0, 0, 0, 0));
		FoamX = CX;
		FoamZ = CZ;
		bFoamLive = true;
		Dt = 0;
	}
	Dt = FMath::Min(Dt, 0.1);
	const auto Wrap = [](double V, double Period) { return V - FMath::FloorToDouble(V / Period) * Period; };
	UMaterialInstanceDynamic* M = FoamMaterial;

	// Foam drifts down the wind at about 3% of its speed; each frame it is
	// smeared half a texel either way along the wind (more for a longer frame).
	const double From = FMath::DegreesToRadians(Sea.windFrom);
	const double WX = -FMath::Sin(From), WZ = FMath::Cos(From);  // the way it blows to, sim x and z
	const double Drift = 0.03 * Sea.windSpeed * Dt;
	const double Tap = Dt > 0 ? 0.35 * FMath::Sqrt(Dt * 60) * Texel / kFoamSpan * FMath::Clamp(Sea.windSpeed / 10, 0.3, 1.5) : 0;
	M->SetVectorParameterValue(TEXT("Streak"), FLinearColor(WX, WZ, Tap, kHullFoamFade));
	M->SetVectorParameterValue(TEXT("Box"), FLinearColor(CX, CZ, kFoamSpan, Dt));
	M->SetVectorParameterValue(TEXT("BoxWrap"), FLinearColor(Wrap(CX, 1024), Wrap(CZ, 1024),
		(CX - FoamX - WX * Drift) / kFoamSpan, (CZ - FoamZ - WZ * Drift) / kFoamSpan));
	M->SetVectorParameterValue(TEXT("BoxOff"), FLinearColor(Wrap(CX, Spec.L[0]), Wrap(CZ, Spec.L[0]), Wrap(CX, Spec.L[1]), Wrap(CZ, Spec.L[1])));
	M->SetVectorParameterValue(TEXT("TileSize"), FLinearColor(Spec.L[0], Spec.L[1], Spec.L[2], 0));
	M->SetVectorParameterValue(TEXT("SeaBlend"), Blend);
	M->SetVectorParameterValue(TEXT("ShoreBox"), ShoreBoxValue);
	FLinearColor FoamP;
	Material->GetVectorParameterValue(FHashedMaterialParameterInfo(TEXT("FoamP")), FoamP);
	M->SetVectorParameterValue(TEXT("FoamP"), FoamP);
	M->SetVectorParameterValue(TEXT("JParts"), FLinearColor(Spec.jPart[0], Spec.jPart[1], Spec.sigmaJ, 0));
	float ShelterNow = 1;
	Material->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("Shelter")), ShelterNow);
	M->SetScalarParameterValue(TEXT("Shelter"), ShelterNow);
	if (CurveTexture) M->SetTextureParameterValue(TEXT("ShelterCurve"), CurveTexture);

	// The eight hulls nearest the middle of the box, within it.
	TArray<const FFoamHull*> Near;
	for (const FFoamHull& H : Hulls)
		if (H.Strength > 0 && FMath::Abs(H.X - CX) < kFoamSpan * 0.5 + H.HalfLength && FMath::Abs(H.Z - CZ) < kFoamSpan * 0.5 + H.HalfLength) Near.Add(&H);
	Near.Sort([&](const FFoamHull& A, const FFoamHull& B) { return FMath::Square(A.X - CX) + FMath::Square(A.Z - CZ) < FMath::Square(B.X - CX) + FMath::Square(B.Z - CZ); });
	for (int32 K = 0; K < 8; K++)
	{
		FLinearColor Pose(0, 0, 1, 0), Dims(1, 1, 0, 1);
		if (K < Near.Num())
		{
			const FFoamHull& H = *Near[K];
			const double A = FMath::DegreesToRadians(H.Heading);
			Pose = FLinearColor(H.X - CX, H.Z - CZ, FMath::Cos(A), FMath::Sin(A));
			// The band of foam: wider for a big ship.
			Dims = FLinearColor(H.HalfLength, H.HalfBeam, H.Strength, 0.35 + 0.012 * H.HalfLength * 2);
		}
		M->SetVectorParameterValue(*FString::Printf(TEXT("Hull%d"), K), Pose);
		M->SetVectorParameterValue(*FString::Printf(TEXT("HullDim%d"), K), Dims);
	}

	UTextureRenderTarget2D* Source = FoamTargets[FoamFront];
	UTextureRenderTarget2D* To = FoamTargets[1 - FoamFront];
	M->SetTextureParameterValue(TEXT("Prev"), Source);
	UKismetRenderingLibrary::DrawMaterialToRenderTarget(this, To, M);
	FoamFront = 1 - FoamFront;
	FoamX = CX;
	FoamZ = CZ;
	Material->SetTextureParameterValue(TEXT("FoamMap"), To);
	static const bool bDebug = FParse::Param(FCommandLine::Get(), TEXT("ShipFoamDebug"));
	Material->SetVectorParameterValue(TEXT("FoamBox"), FLinearColor(CX, CZ, kFoamSpan, bDebug ? 2 : 1));
}

UTexture* AShipOcean::FoamDetailTexture() const
{
	return DetailTexture;
}

