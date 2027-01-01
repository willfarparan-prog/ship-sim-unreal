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
// The long wake (wake_scar.hlsl).
constexpr double kScarStep = 0.25;      // s
constexpr double kBigBubbles = 60;      // s for the large bubbles to rise out
constexpr double kFineBubbles = 600;    // s for the fine ones (Trevorrow et al.: 5 to 15 minutes)
constexpr double kSpread = 0.15;        // m2/s, the old wake's turbulence mixing it sideways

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
	// The long wake: 3.8, 5.1 or 7.7 km across, in 5 m cells.
	static const int32 kScar[] = {0, 768, 1024, 1536};
	Scar = FGrid();
	// Testing: -ShipWakeScar=0 leaves the long wake out.
	static const bool bScar = [] { int32 V = 1; FParse::Value(FCommandLine::Get(), TEXT("ShipWakeScar="), V); return V != 0; }();
	if (kScar[Level] > 0 && bScar)
	{
		Scar.N = kScar[Level];
		Scar.Cell = 5.0;
		Scar.State[0] = Target(Scar.N, true);
		Scar.State[1] = Target(Scar.N, true);
		Scar.Draw = Target(Scar.N, false);
	}
	ScarAcc = 0;
	if (Level > 0 && !SrcMat)
	{
		SrcMat = Make(this, TEXT("/Game/Materials/M_WakeSrc.M_WakeSrc"));
		StepMat = Make(this, TEXT("/Game/Materials/M_WakeStep.M_WakeStep"));
		DrawMat = Make(this, TEXT("/Game/Materials/M_WakeDraw.M_WakeDraw"));
		ScarMat = Make(this, TEXT("/Game/Materials/M_WakeScar.M_WakeScar"));
		ScarDrawMat = Make(this, TEXT("/Game/Materials/M_WakeScarDraw.M_WakeScarDraw"));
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
		FLinearColor P(0, 0, 0, -1), D(1, 1, 0, 0), E(0, 0, 1, 0), F(-1, 1, 0, 0);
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
				// (the crest's width in tenths of a metre and how much in one number: see wake_src.hlsl)
				F = FLinearColor(H.WetAft, H.WetFore, H.CrestAt, FMath::Clamp(FMath::RoundToDouble(H.CrestWide * 10), 1.0, 200.0) + FMath::Clamp(H.Crest * In, 0.0, 0.99));
			}
		}
		SrcMat->SetVectorParameterValue(*FString::Printf(TEXT("BoatP%d"), K), P);
		SrcMat->SetVectorParameterValue(*FString::Printf(TEXT("BoatD%d"), K), D);
		SrcMat->SetVectorParameterValue(*FString::Printf(TEXT("BoatE%d"), K), E);
		SrcMat->SetVectorParameterValue(*FString::Printf(TEXT("BoatF%d"), K), F);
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

void AShipWakeField::StepScar(const TArray<FWakeHull>& Hulls, double CamX, double CamZ, double WindMs)
{
	FGrid& G = Scar;
	const double Span = G.N * G.Cell;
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
	// (The step reads the old grid shifted, so the boats go from the new middle.)
	G.CX += SX * G.Cell;
	G.CZ += SZ * G.Cell;

	// The boats nearest the camera within it.
	TArray<const FWakeHull*> Near;
	for (const FWakeHull& H : Hulls)
		if (FMath::Abs(H.X - G.CX) < Span * 0.45 && FMath::Abs(H.Z - G.CZ) < Span * 0.45 && H.Speed > 0.2) Near.Add(&H);
	Near.Sort([&](const FWakeHull& A, const FWakeHull& B) {
		return FMath::Square(A.X - CamX) + FMath::Square(A.Z - CamZ) < FMath::Square(B.X - CamX) + FMath::Square(B.Z - CamZ);
	});
	for (int32 K = 0; K < kMaxBoats; K++)
	{
		FLinearColor A(0, 0, 0, 0), B(1, 0, 0, -1);
		if (K < Near.Num())
		{
			const FWakeHull& H = *Near[K];
			const double Hd = FMath::DegreesToRadians(H.Heading);
			const double FX = FMath::Sin(Hd), FZ = -FMath::Cos(Hd);
			// The strip her stern has crossed since the last step.
			const double SX1 = H.X - FX * H.HalfLength - G.CX, SZ1 = H.Z - FZ * H.HalfLength - G.CZ;
			const double Back = H.Speed * kScarStep;
			A = FLinearColor(SX1 - FX * Back, SZ1 - FZ * Back, SX1, SZ1);
			// What she leaves: as much as her screws (or a planing hull's
			// spray) churn. Large bubbles most, fine ones a third as many; the
			// slick wherever she has stirred the water at all.
			const double Ch = FMath::Clamp(H.Churn, 0.0, 1.0);
			B = FLinearColor(H.HalfBeam, Ch, 0.35 * Ch, FMath::Min(1.0, 2 * Ch));
		}
		ScarMat->SetVectorParameterValue(*FString::Printf(TEXT("ScarA%d"), K), A);
		ScarMat->SetVectorParameterValue(*FString::Printf(TEXT("ScarB%d"), K), B);
	}
	// The slick lasts tens of minutes in a light wind; the wind's own ripples and
	// breaking crests wipe it out sooner as it rises.
	const double SlickLife = 1800 / (1 + FMath::Square(WindMs / 6));
	ScarMat->SetVectorParameterValue(TEXT("Grid"), FLinearColor(G.N, G.Cell, SX, SZ));
	ScarMat->SetVectorParameterValue(TEXT("Fade"), FLinearColor(FMath::Exp(-kScarStep / kBigBubbles), FMath::Exp(-kScarStep / kFineBubbles),
		FMath::Exp(-kScarStep / SlickLife), 4 * kSpread * kScarStep / (G.Cell * G.Cell)));
	ScarMat->SetTextureParameterValue(TEXT("State"), G.State[G.Front]);
	UKismetRenderingLibrary::DrawMaterialToRenderTarget(this, G.State[1 - G.Front], ScarMat);
	G.Front = 1 - G.Front;
}

void AShipWakeField::Show(UMaterialInstanceDynamic* Water, const TArray<FWakeHull>& Hulls, double CamX, double CamZ, double Dt, double WindMs)
{
	if (!Water) return;
	const bool bOn = Level > 0 && SrcMat && StepMat && DrawMat;
	if (!bOn)
	{
		Water->SetVectorParameterValue(TEXT("ScarBox"), FLinearColor(0, 0, 5000, 0));
		Water->SetVectorParameterValue(TEXT("WakeBoxF"), FLinearColor(0, 0, 700, 0));
		Water->SetVectorParameterValue(TEXT("WakeBoxC"), FLinearColor(0, 0, 2800, 0));
		return;
	}
	// A jump in time (a pause, a new place): start the waves afresh. The long
	// wake only skips it (a pause stops its clock; a new place clears it, as the
	// grid then jumps).
	if (Dt < 0 || Dt > 1)
	{
		for (FGrid& G : Grids) G.bLive = false;
		Dt = 0;
	}

	// The long wake, four times a second.
	if (Scar.N > 0 && ScarMat && ScarDrawMat)
	{
		ScarAcc += Dt;
		bool bStepped = false;
		for (int32 S = 0; S < 2 && ScarAcc >= kScarStep; S++)
		{
			ScarAcc -= kScarStep;
			StepScar(Hulls, CamX, CamZ, WindMs);
			bStepped = true;
		}
		if (ScarAcc > kScarStep) ScarAcc = 0;
		if (bStepped)
		{
			ScarDrawMat->SetVectorParameterValue(TEXT("Grid"), FLinearColor(Scar.N, Scar.Cell, 0, 0));
			ScarDrawMat->SetTextureParameterValue(TEXT("State"), Scar.State[Scar.Front]);
			UKismetRenderingLibrary::DrawMaterialToRenderTarget(this, Scar.Draw, ScarDrawMat);
		}
		Water->SetTextureParameterValue(TEXT("Scar"), Scar.Draw);
		Water->SetVectorParameterValue(TEXT("ScarBox"), FLinearColor(Scar.CX, Scar.CZ, Scar.N * Scar.Cell, Scar.bLive ? Scar.N : 0));
	}
	else
		Water->SetVectorParameterValue(TEXT("ScarBox"), FLinearColor(0, 0, 5000, 0));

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
