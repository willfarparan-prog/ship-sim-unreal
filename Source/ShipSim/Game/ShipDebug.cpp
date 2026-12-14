#include "ShipDebug.h"

#include "ShipData.h"
#include "ShipSession.h"
#include "ShipStyle.h"

#include "Telemetry.h"
#include "Weather.h"

#include "CanvasTypes.h"
#include "DrawDebugHelpers.h"
#include "Engine/Canvas.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

#include <algorithm>
#include <cmath>

#if !UE_BUILD_SHIPPING
static TAutoConsoleVariable<int32> CVarShipDebugForces(TEXT("ShipSim.Debug.Forces"), 0,
	TEXT("1: draw the forces on the boat you drive (each column's push, G, B, M, the waterline, the hull, wind, screw and rudder forces) and a panel of the numbers."));
static TAutoConsoleVariable<int32> CVarShipDebugWaves(TEXT("ShipSim.Debug.Waves"), 0,
	TEXT("1: draw the CPU sea's height (white points) and orbital velocity (green arrows) on a grid round the boat you drive."));
#endif

namespace
{
	FVector Ue(const ss::Vec3& P) { return ShipData::ToUE(P); }

	/** The forces drawn as arrows, each in its own colour (their names in the panel too). */
	bool ArrowColour(int32 Part, FColor& Out)
	{
		switch (Part)
		{
		case ss::ForceParts::Resistance: Out = FColor(255, 70, 50); return true;
		case ss::ForceParts::Hull: Out = FColor(255, 160, 30); return true;
		case ss::ForceParts::Waves: Out = FColor(60, 230, 230); return true;
		case ss::ForceParts::Wind: Out = FColor(235, 235, 235); return true;
		case ss::ForceParts::Thrust: Out = FColor(80, 255, 80); return true;
		case ss::ForceParts::Rudder: Out = FColor(190, 120, 255); return true;
		default: return false;
		}
	}

	/** Sample the sea as drawn (the render time) and as felt by your boat (its shelter); put both back after. */
	struct FSeaAsDrawn
	{
		ss::WaveSea& Sea;
		double Time, Shelter;
		explicit FSeaAsDrawn(FShipSession& Session) : Sea(Session.Sea), Time(Session.Sea.time), Shelter(Session.Sea.shelter)
		{
			Sea.time = Session.RenderTime();
			Sea.shelter = Session.CurrentBoat().Shelter;
		}
		~FSeaAsDrawn()
		{
			Sea.time = Time;
			Sea.shelter = Shelter;
		}
	};
}

void FShipDebug::BeforeStart(FShipSession& Session)
{
	// -ShipFixedSea=<Hs>,<Tp>,<dir>: fixed weather and a wind sea of that
	// height and peak period, the wind blowing from where the waves come.
	// The spectrum's peak is the Pierson-Moskowitz one for the wind
	// (wp = 0.855 g / U), its height scales with heightScale; both are set
	// from the built spectrum and checked again. The FFT's phases come from a
	// hash, not dice, so the same flag gives the same waves every run.
	FString Arg;
	if (!FParse::Value(FCommandLine::Get(), TEXT("ShipFixedSea="), Arg, false)) return;
	TArray<FString> Parts;
	Arg.ParseIntoArray(Parts, TEXT(","));
	if (Parts.Num() != 3)
	{
		UE_LOG(LogTemp, Warning, TEXT("SHIPSIM fixed sea: want -ShipFixedSea=<Hs m>,<Tp s>,<from deg>, not %s"), *Arg);
		return;
	}
	const double Hs = FMath::Max(0.05, FCString::Atod(*Parts[0]));
	const double Tp = FMath::Max(1.0, FCString::Atod(*Parts[1]));
	const double From = ss::Wrap360(FCString::Atod(*Parts[2]));
	AskedHs = Hs;
	Session.WeatherChoice = 0;
	FShipSession::FFixedSea& Fixed = Session.FixedSea;
	Fixed.bOn = true;
	Fixed.From = From;
	Fixed.HeightScale = 1;
	Fixed.WindKts = Tp * 0.855 * ss::kGrav / (2 * PI) / ss::kKnot;
	for (int32 Pass = 0; Pass < 3; Pass++)
	{
		Fixed.Choppiness = ss::ChoppinessFor(Fixed.WindKts);
		Session.SetSeaPreset(Session.SeaPreset);
		const double Peak = Session.Sea.Spectrum()->peakPeriod;
		const double Height = Session.Sea.SignificantHeight();
		if (FMath::Abs(Peak - Tp) < 0.01 && FMath::Abs(Height - Hs) < 0.005) break;
		Fixed.WindKts *= Tp / FMath::Max(Peak, 0.1);
		Fixed.HeightScale *= Hs / FMath::Max(Height, 1e-3);
	}
	Fixed.Choppiness = ss::ChoppinessFor(Fixed.WindKts);
}

void FShipDebug::AfterStart(FShipSession& Session)
{
	if (Session.FixedSea.bOn)
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM fixed sea: Hs %.2f m (asked %.2f), Tp %.1f s, from %.0f, wind %.1f kt"), Session.Sea.SignificantHeight(),
			AskedHs, Session.Sea.Spectrum()->peakPeriod, Session.Sea.windFrom, Session.Sea.windKts);

	// -ShipTelemetry=<file>: a row per fixed tick for the boat you drive.
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipTelemetry="), TelemetryPath, false) && !TelemetryPath.IsEmpty())
	{
		Telemetry = std::fopen(TCHAR_TO_UTF8(*TelemetryPath), "w");
		if (!Telemetry)
		{
			UE_LOG(LogTemp, Warning, TEXT("SHIPSIM telemetry: can't write %s"), *TelemetryPath);
		}
		else
		{
			std::fputs(ss::TelemetryHeader().c_str(), Telemetry);
			UE_LOG(LogTemp, Display, TEXT("SHIPSIM telemetry: %s"), *TelemetryPath);
			FShipSession* Owner = &Session;
			Session.OnTick = [this, Owner](double T) {
				if (Telemetry && !Owner->Boats.empty()) std::fputs(ss::TelemetryRow(Owner->Current(), T).c_str(), Telemetry);
			};
		}
	}

#if !UE_BUILD_SHIPPING
	int32 Value = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipForces="), Value)) CVarShipDebugForces.AsVariable()->Set(Value, ECVF_SetByCommandline);
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipWaveOverlay="), Value)) CVarShipDebugWaves.AsVariable()->Set(Value, ECVF_SetByCommandline);
#endif
}

void FShipDebug::End()
{
	if (!Telemetry) return;
	std::fflush(Telemetry);
	std::fclose(Telemetry);
	Telemetry = nullptr;
}

const ss::StabilityReport& FShipDebug::StabilityOf(const ss::BoatDef& Def)
{
	auto It = Stability.find(&Def);
	if (It == Stability.end()) It = Stability.emplace(&Def, ss::MeasureStability(Def)).first;
	return It->second;
}

void FShipDebug::Draw(UWorld* InWorld, FShipSession& Session)
{
#if !UE_BUILD_SHIPPING
	if (!InWorld || Session.Boats.empty()) return;
	if (CVarShipDebugForces.GetValueOnGameThread() != 0) DrawForces(InWorld, Session);
	if (CVarShipDebugWaves.GetValueOnGameThread() != 0) DrawWaves(InWorld, Session);
#endif
}

void FShipDebug::DrawForces(UWorld* InWorld, FShipSession& Session)
{
#if !UE_BUILD_SHIPPING
	const ss::Vessel& V = Session.Current();
	const ss::BoatDef& Def = *V.def;
	ss::Vec3 Pos;
	ss::Quat Q;
	Session.Pose(Session.CurrentBoat(), Pos, Q);
	const auto At = [&](const ss::Vec3& Body) { return Pos + Body.Rotated(Q); };
	constexpr uint8 kFront = SDPG_Foreground;
	const double L = FMath::Max(Def.L, 3.0);
	const float Thick = static_cast<float>(FMath::Clamp(0.5 * L, 4.0, 80.0));  // cm

	// Each column's upward push, the biggest half the beam long.
	double Most = 0;
	for (const ss::Vessel::Pillar& P : V.pillars) Most = FMath::Max(Most, P.fy);
	if (Most > 0)
	{
		const double PerNewton = Def.B * 0.5 / Most;
		const FColor Blue(70, 150, 255);
		for (const ss::Vessel::Pillar& P : V.pillars)
		{
			const ss::Vec3 Foot = At(P.r);
			if (P.fy <= 0)
			{
				DrawDebugPoint(InWorld, Ue(Foot), 4, FColor(40, 60, 110), false, -1, kFront);
				continue;
			}
			DrawDebugLine(InWorld, Ue(Foot), Ue(Foot + ss::Vec3(0, P.fy * PerNewton, 0)), Blue, false, -1, kFront, Thick * 0.5f);
		}
	}

	// G, B and M (GM up the hull's own vertical), and the line from B to M.
	const ss::StabilityReport& Report = StabilityOf(Def);
	const float Ball = static_cast<float>(FMath::Max(0.025 * L, 0.15) * 100);
	const ss::Vec3 Up = ss::Vec3(0, 1, 0).Rotated(Q);
	const ss::Vec3 B = At(V.buoyCentre), M = Pos + Up * Report.GM;
	DrawDebugLine(InWorld, Ue(B), Ue(M), FColor(255, 80, 255), false, -1, kFront, Thick * 0.4f);
	DrawDebugSphere(InWorld, Ue(Pos), Ball, 12, FColor::Yellow, false, -1, kFront, Thick * 0.4f);
	DrawDebugSphere(InWorld, Ue(B), Ball, 12, FColor::Cyan, false, -1, kFront, Thick * 0.4f);
	DrawDebugSphere(InWorld, Ue(M), Ball, 12, FColor(255, 80, 255), false, -1, kFront, Thick * 0.4f);

	// The forces, as arrows from where they act: a log scale so that a breath
	// of wind and the screw's full thrust both show (0.1% of her weight
	// is L/33 long, her whole weight 0.3 L).
	const double F0 = 0.001 * V.mass * ss::kGrav, K = 0.1 * L;
	struct FArrow { ss::ForceParts::Part Part; ss::Vec3 From; };
	const FArrow Arrows[] = {
		{ss::ForceParts::Resistance, ss::Vec3()},
		{ss::ForceParts::Hull, V.clr},
		{ss::ForceParts::Waves, V.buoyCentre},
		{ss::ForceParts::Wind, V.windCE},
		{ss::ForceParts::Thrust, V.propR},
		{ss::ForceParts::Rudder, V.rudderR},
	};
	for (const FArrow& A : Arrows)
	{
		FColor Colour = FColor::White;
		ArrowColour(A.Part, Colour);
		const ss::Vec3 F = V.forces.force[A.Part].Rotated(Q);
		const double Size = F.Length();
		if (Size < 1e-3 * F0) continue;
		const double Len = K * std::log10(1 + Size / F0);
		const ss::Vec3 From = At(A.From);
		const FVector Start = Ue(From), Tip = Ue(From + F * (Len / Size));
		DrawDebugDirectionalArrow(InWorld, Start, Tip, static_cast<float>(FMath::Max(Len * 100 * 0.3, 20.0)), Colour, false, -1, kFront, Thick);
	}

	// The waterline: the design one on the hull (grey), and where the sea
	// stands round her now (white), so you see how far up her the water is.
	const int32 N = static_cast<int32>(Def.waterline.size());
	if (N >= 2)
	{
		// The points come in no particular order: go round her, by the angle
		// about the middle of the waterplane (lengths and breadths evened out).
		TArray<ss::Vec3> Round;
		double Mid = 0;
		for (const ss::Vec3& P : Def.waterline)
		{
			Round.Add(P);
			Mid += P.z / N;
		}
		const double Beam = FMath::Max(Def.B, 0.5);
		Round.Sort([&](const ss::Vec3& A, const ss::Vec3& C) {
			return std::atan2(A.x / Beam, (A.z - Mid) / L) < std::atan2(C.x / Beam, (C.z - Mid) / L);
		});
		FSeaAsDrawn Sample(Session);
		TArray<FVector> Hull, Water;
		for (const ss::Vec3& P : Round)
		{
			const ss::Vec3 W = At(P - V.cg);
			Hull.Add(Ue(W));
			Water.Add(Ue(ss::Vec3(W.x, Session.Sea.SampleHeight(W.x, W.z), W.z)));
		}
		for (int32 I = 0; I < N; I++)
		{
			const int32 J = (I + 1) % N;
			DrawDebugLine(InWorld, Hull[I], Hull[J], FColor(110, 110, 110), false, -1, kFront, Thick * 0.3f);
			DrawDebugLine(InWorld, Water[I], Water[J], FColor::White, false, -1, kFront, Thick * 0.5f);
		}
	}
#endif
}

void FShipDebug::DrawWaves(UWorld* InWorld, FShipSession& Session)
{
#if !UE_BUILD_SHIPPING
	const ss::Vessel& V = Session.Current();
	ss::Vec3 Pos;
	ss::Quat Q;
	Session.Pose(Session.CurrentBoat(), Pos, Q);
	// A grid fixed in the world (it doesn't slide with her), 15 by 15 round her.
	const double Step = FMath::Max(V.def->L / 8, 2.0);
	constexpr int32 Half = 7;
	const double X0 = FMath::RoundToDouble(Pos.x / Step) * Step, Z0 = FMath::RoundToDouble(Pos.z / Step) * Step;
	const float Thick = static_cast<float>(FMath::Clamp(Step * 2, 2.0, 40.0));
	FSeaAsDrawn Sample(Session);
	for (int32 J = -Half; J <= Half; J++)
		for (int32 I = -Half; I <= Half; I++)
		{
			const double X = X0 + I * Step, Z = Z0 + J * Step;
			const double H = Session.Sea.SampleHeight(X, Z);
			double OX = 0, OZ = 0;
			Session.Sea.Orbital(X, Z, 0, OX, OZ);
			const FVector Point = Ue(ss::Vec3(X, H, Z));
			DrawDebugPoint(InWorld, Point, 7, FColor::White, false, -1, SDPG_Foreground);
			// Half a grid step for each metre a second.
			const ss::Vec3 Arrow(OX * Step * 0.5, 0, OZ * Step * 0.5);
			if (Arrow.Length() < 0.02) continue;
			DrawDebugDirectionalArrow(InWorld, Point, Ue(ss::Vec3(X, H, Z) + Arrow), static_cast<float>(Step * 100 * 0.15), FColor(60, 255, 90), false, -1,
				SDPG_Foreground, Thick);
		}
#endif
}

void FShipDebug::Panel(UCanvas* Canvas, float Scale, FShipSession& Session)
{
#if !UE_BUILD_SHIPPING
	if (!Canvas || Session.Boats.empty() || CVarShipDebugForces.GetValueOnGameThread() == 0) return;
	const ss::Vessel& V = Session.Current();
	const ss::StabilityReport& Report = StabilityOf(*V.def);
	double Pitch = 0, Roll = 0;
	V.Attitude(Pitch, Roll);
	const double Froude = V.speed / std::sqrt(ss::kGrav * FMath::Max(V.def->L, 1.0));

	using ShipStyle::EFace;
	const float Px = 12.5f * Scale, Step = 15.5f * Scale;
	const int32 Rows = 6 + ss::ForceParts::Count;
	const float W = 372 * Scale, H = Rows * Step + 26 * Scale;
	const float X = Canvas->SizeX - W - 16 * Scale;
	// On the right, clear of the traffic panel above and the chart below.
	const float Y0 = FMath::Max(150 * Scale, Canvas->SizeY - 292 * Scale - H);
	ShipStyle::Panel(Canvas, X, Y0, W, H, ShipStyle::Glass(Scale));
	const float Left = X + 14 * Scale;
	float Y = Y0 + 10 * Scale;
	const auto Text = [&](const FString& S, float At, const FLinearColor& Colour, int32 Align = -1) {
		ShipStyle::Text(Canvas, S, At, Y, EFace::Mono, Px, Colour, Align);
	};
	ShipStyle::Text(Canvas, TEXT("FORCES  ·  SHIPSIM.DEBUG.FORCES"), Left, Y, EFace::Label, 12 * Scale, ShipStyle::Accent);
	Y += Step + 2 * Scale;
	Text(FString::Printf(TEXT("heel %+6.2f°  trim %+5.2f°  speed %5.2f kn"), Roll, Pitch, V.speed / ss::kKnot), Left, ShipStyle::Ink);
	Y += Step;
	Text(FString::Printf(TEXT("GZ %+6.3f m  GM %5.2f m  Fn %4.2f"), Report.GZAt(Roll), Report.GM, Froude), Left, ShipStyle::Ink);
	Y += Step;
	Text(FString::Printf(TEXT("wet %3.0f%%  slam %7.1f kN  deck %4.1f t"), V.wetFrac * 100, V.slam / 1000, V.deckWater.Tonnes()), Left, ShipStyle::Ink);
	Y += Step + 4 * Scale;
	// The table: each source's horizontal and vertical force, and its roll moment.
	const float C1 = X + 200 * Scale, C2 = X + 276 * Scale, C3 = X + W - 14 * Scale;
	Text(TEXT("body, kN"), Left, ShipStyle::Dim);
	Text(TEXT("F horiz"), C1, ShipStyle::Dim, 1);
	Text(TEXT("F up"), C2, ShipStyle::Dim, 1);
	Text(TEXT("M roll"), C3, ShipStyle::Dim, 1);
	Y += Step;
	const auto Number = [](double Kilo) {
		return FMath::Abs(Kilo) >= 1000 ? FString::Printf(TEXT("%.0f"), Kilo) : FString::Printf(TEXT("%.1f"), Kilo);
	};
	for (int32 I = 0; I < ss::ForceParts::Count; I++)
	{
		const ss::Vec3& F = V.forces.force[I];
		const ss::Vec3& M = V.forces.moment[I];
		const bool bQuiet = F.Length() < 1 && M.Length() < 1;
		const FLinearColor& Colour = bQuiet ? ShipStyle::Dim : ShipStyle::Ink;
		FColor Arrow = FColor::White;
		Text(UTF8_TO_TCHAR(ss::ForceParts::Name(I)), Left, !bQuiet && ArrowColour(I, Arrow) ? FLinearColor(Arrow) : Colour);
		Text(Number(std::hypot(F.x, F.z) / 1000), C1, Colour, 1);
		Text(Number(F.y / 1000), C2, Colour, 1);
		Text(Number(M.z / 1000), C3, Colour, 1);
		Y += Step;
	}
#endif
}
