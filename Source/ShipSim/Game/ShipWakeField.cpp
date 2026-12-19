#include "ShipWakeField.h"

#include "Engine/TextureRenderTarget2D.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace
{
constexpr double kStep = 1.0 / 30;    // s, as SimCore/WakeSim
constexpr double kDamp = 0.04;        // the waves' own damping (1/s), as SimCore/WakeSim
constexpr double kFoamLife = 30;      // s for the hulls' foam to fade (thinning as it goes)
constexpr int32 kMaxBoats = 16;

UMaterialInstanceDynamic* Make(UObject* Outer, const TCHAR* Path)
{
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, Path);
	return Base ? UMaterialInstanceDynamic::Create(Base, Outer) : nullptr;
}
} // namespace

AShipWakeField::AShipWakeField()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

UTextureRenderTarget2D* AShipWakeField::Target(int32 N, bool bFull)
{
	UTextureRenderTarget2D* T = NewObject<UTextureRenderTarget2D>(this);
	// The simulation needs 32-bit floats; the water's copy, filtering.
	T->RenderTargetFormat = bFull ? RTF_RGBA32f : RTF_RGBA16f;
	T->ClearColor = FLinearColor(0, 0, 0, 0);
	T->bAutoGenerateMips = false;
	T->AddressX = TA_Clamp;
	T->AddressY = TA_Clamp;
	T->Filter = bFull ? TF_Nearest : TF_Bilinear;
	T->InitAutoFormat(N, N);
	T->UpdateResourceImmediate(true);
	Targets.Add(T);
	return T;
}

void AShipWakeField::Build(FGrid& G, int32 N, double Cell)
{
	G = FGrid();
	if (N <= 0) return;
	G.N = N;
	G.Cell = Cell;
	G.State[0] = Target(N, true);
	G.State[1] = Target(N, true);
	G.Src = Target(N, true);
	G.Draw = Target(N, false);
}

void AShipWakeField::SetQuality(int32 InLevel)
{
	InLevel = FMath::Clamp(InLevel, 0, 3);
	if (InLevel == Level) return;
	Level = InLevel;
	Targets.Reset();
	// Cells across: fine (0.7 m), coarse (2.8 m). The fine grid is about the
	// size of your boat's own simulation for a small boat; the coarse one
	// holds a ship's wake for a kilometre or more behind her.
	static const int32 kFine[] = {0, 0, 768, 1024};
	static const int32 kCoarse[] = {0, 512, 768, 1024};
	Build(Grids[0], kFine[Level], 0.7);
	Build(Grids[1], kCoarse[Level], 2.8);
	if (Level > 0 && !SrcMat)
	{
		SrcMat = Make(this, TEXT("/Game/Materials/M_WakeSrc.M_WakeSrc"));
		StepMat = Make(this, TEXT("/Game/Materials/M_WakeStep.M_WakeStep"));
		DrawMat = Make(this, TEXT("/Game/Materials/M_WakeDraw.M_WakeDraw"));
	}
	Acc = 0;
}

void AShipWakeField::StepGrid(FGrid& G, const TArray<const FWakeHull*>& Near, double CamX, double CamZ)
{
	const double Span = G.N * G.Cell;
	// The grid follows the camera in whole cells, recentring once the camera
	// has gone a tenth of the way to its edge; a jump starts it afresh.
	int32 SX = 0, SZ = 0;
	if (!G.bLive || FMath::Abs(CamX - G.CX) > Span * 0.4 || FMath::Abs(CamZ - G.CZ) > Span * 0.4)
	{
		for (UTextureRenderTarget2D* T : {G.State[0], G.State[1]}) UKismetRenderingLibrary::ClearRenderTarget2D(this, T, FLinearColor(0, 0, 0, 0));
		G.CX = FMath::RoundToDouble(CamX / G.Cell) * G.Cell;
		G.CZ = FMath::RoundToDouble(CamZ / G.Cell) * G.Cell;
		G.bLive = true;
	}
	else if (FMath::Abs(CamX - G.CX) > Span * 0.1 || FMath::Abs(CamZ - G.CZ) > Span * 0.1)
	{
		SX = FMath::RoundToInt((CamX - G.CX) / G.Cell);
		SZ = FMath::RoundToInt((CamZ - G.CZ) / G.Cell);
	}

	// The boats, from the grid's middle as it was (the step moves it after).
	const FLinearColor Grid(G.N, G.Cell, 0, 0);
	SrcMat->SetVectorParameterValue(TEXT("Grid"), Grid);
	for (int32 K = 0; K < kMaxBoats; K++)
	{
		FLinearColor P(0, 0, 0, -1), D(1, 1, 0, 0), E(0, 0, 1, 0);
		if (K < Near.Num())
		{
			const FWakeHull& H = *Near[K];
			const double A = FMath::DegreesToRadians(H.Heading);
			// (A boat near the grid's edge presses on it gently, so one sailing
			// in or out of it, or the grid moving past her, starts no ring.)
			const double Edge = FMath::Max(FMath::Abs(H.X - G.CX), FMath::Abs(H.Z - G.CZ)) / (Span * 0.5);
			const double In = 1 - FMath::SmoothStep(0.55, 0.75, Edge);
			if (In > 0)
			{
				P = FLinearColor(H.X - G.CX, H.Z - G.CZ, FMath::Sin(A), -FMath::Cos(A));
				D = FLinearColor(H.HalfLength, H.HalfBeam, H.Depth * In, H.Plane);
				E = FLinearColor(H.Speed, H.Churn * In, H.Draft * In, 1);
			}
		}
		SrcMat->SetVectorParameterValue(*FString::Printf(TEXT("BoatP%d"), K), P);
		SrcMat->SetVectorParameterValue(*FString::Printf(TEXT("BoatD%d"), K), D);
		SrcMat->SetVectorParameterValue(*FString::Printf(TEXT("BoatE%d"), K), E);
	}
	UTextureRenderTarget2D* From = G.State[G.Front];
	UTextureRenderTarget2D* To = G.State[1 - G.Front];
	SrcMat->SetTextureParameterValue(TEXT("State"), From);
	UKismetRenderingLibrary::DrawMaterialToRenderTarget(this, G.Src, SrcMat);

	// The step, as SimCore/WakeSim's.
	const double Damp = 1 + kDamp * kStep;
	StepMat->SetVectorParameterValue(TEXT("Grid"), FLinearColor(G.N, G.Cell, SX, SZ));
	StepMat->SetVectorParameterValue(TEXT("Step"), FLinearColor((2 - kDamp * kStep) / Damp, 1 / Damp, 9.81 * kStep * kStep / (G.Cell * Damp), kStep));
	StepMat->SetScalarParameterValue(TEXT("FoamFade"), FMath::Exp(-kStep / kFoamLife));
	StepMat->SetTextureParameterValue(TEXT("State"), From);
	StepMat->SetTextureParameterValue(TEXT("Src"), G.Src);
	UKismetRenderingLibrary::DrawMaterialToRenderTarget(this, To, StepMat);
	G.Front = 1 - G.Front;
	G.CX += SX * G.Cell;
	G.CZ += SZ * G.Cell;
}

void AShipWakeField::Show(UMaterialInstanceDynamic* Water, const TArray<FWakeHull>& Hulls, double CamX, double CamZ, double Dt)
{
	if (!Water) return;
	const bool bOn = Level > 0 && SrcMat && StepMat && DrawMat;
	if (!bOn)
	{
		Water->SetVectorParameterValue(TEXT("WakeBoxF"), FLinearColor(0, 0, 700, 0));
		Water->SetVectorParameterValue(TEXT("WakeBoxC"), FLinearColor(0, 0, 2800, 0));
		return;
	}
	// A jump in time (a pause, a new place): start afresh.
	if (Dt < 0 || Dt > 1)
	{
		for (FGrid& G : Grids) G.bLive = false;
		Dt = 0;
	}

	// The boats nearest the camera, within the coarse grid.
	const double Reach = FMath::Max(Grids[0].N * Grids[0].Cell, Grids[1].N * Grids[1].Cell) * 0.5;
	TArray<const FWakeHull*> Near;
	for (const FWakeHull& H : Hulls)
		if (FMath::Abs(H.X - CamX) < Reach + H.HalfLength && FMath::Abs(H.Z - CamZ) < Reach + H.HalfLength) Near.Add(&H);
	Near.Sort([&](const FWakeHull& A, const FWakeHull& B) {
		return FMath::Square(A.X - CamX) + FMath::Square(A.Z - CamZ) < FMath::Square(B.X - CamX) + FMath::Square(B.Z - CamZ);
	});
	if (Near.Num() > kMaxBoats) Near.SetNum(kMaxBoats);

	Acc += Dt;
	const int32 Steps = FMath::Min(FMath::FloorToInt(Acc / kStep), 2);
	Acc -= Steps * kStep;
	if (Acc > kStep) Acc = 0;  // fell behind: drop time rather than spiral
	for (int32 S = 0; S < Steps; S++)
		for (FGrid& G : Grids)
			if (G.N > 0) StepGrid(G, Near, CamX, CamZ);

	const TCHAR* const Tex[2] = {TEXT("WakeF"), TEXT("WakeC")};
	const TCHAR* const Box[2] = {TEXT("WakeBoxF"), TEXT("WakeBoxC")};
	for (int32 K = 0; K < 2; K++)
	{
		FGrid& G = Grids[K];
		if (G.N <= 0 || !G.bLive)
		{
			Water->SetVectorParameterValue(Box[K], FLinearColor(0, 0, K ? 2800 : 700, 0));
			continue;
		}
		if (Steps > 0)
		{
			DrawMat->SetVectorParameterValue(TEXT("Grid"), FLinearColor(G.N, G.Cell, 0, 0));
			DrawMat->SetTextureParameterValue(TEXT("State"), G.State[G.Front]);
			UKismetRenderingLibrary::DrawMaterialToRenderTarget(this, G.Draw, DrawMat);
		}
		// Testing (-ShipWakeFieldLog): what is in the grid, every 5 s.
		static const bool bLog = FParse::Param(FCommandLine::Get(), TEXT("ShipWakeFieldLog"));
		static double LogClock[2] = {0, 0};
		LogClock[K] += Dt;
		if (bLog && LogClock[K] > 5)
		{
			LogClock[K] = 0;
			TArray<FLinearColor> Px;
			G.State[G.Front]->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(Px);
			float Lo = 0, Hi = 0, FoamHi = 0;
			for (const FLinearColor& C : Px) { Lo = FMath::Min(Lo, C.R); Hi = FMath::Max(Hi, C.R); FoamHi = FMath::Max(FoamHi, C.B); }
			TArray<FFloat16Color> Dx;
			G.Draw->GameThread_GetRenderTargetResource()->ReadFloat16Pixels(Dx);
			float DLo = 0, DHi = 0;
			for (const FFloat16Color& C : Dx) { DLo = FMath::Min(DLo, C.R.GetFloat()); DHi = FMath::Max(DHi, C.R.GetFloat()); }
			UE_LOG(LogTemp, Display, TEXT("WakeField %d: N %d cell %.1f centre %.0f,%.0f boats %d steps %d  state h %.3f..%.3f foam %.2f  draw h %.3f..%.3f  (%d px)"),
				K, G.N, G.Cell, G.CX, G.CZ, Near.Num(), Steps, Lo, Hi, FoamHi, DLo, DHi, Px.Num());
			if (Near.Num()) UE_LOG(LogTemp, Display, TEXT("WakeField boat 0: %.0f,%.0f hdg %.0f L/2 %.1f B/2 %.1f depth %.2f speed %.1f"),
				Near[0]->X, Near[0]->Z, Near[0]->Heading, Near[0]->HalfLength, Near[0]->HalfBeam, Near[0]->Depth, Near[0]->Speed);
		}
		Water->SetTextureParameterValue(Tex[K], G.Draw);
		Water->SetVectorParameterValue(Box[K], FLinearColor(G.CX, G.CZ, G.N * G.Cell, G.N));
	}
}
