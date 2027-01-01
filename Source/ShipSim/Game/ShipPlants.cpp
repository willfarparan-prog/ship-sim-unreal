#include "ShipPlants.h"

#include "ShipData.h"
#include "ShipLandmarks.h"
#include "ShipWorld.h"
#include "Roads.h"
#include "SimJson.h"
#include "Surf.h"
#include "World.h"

#include "Misc/Paths.h"

#include <string>

#include "Async/Async.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
constexpr double kTile = 500;     // metres a side
constexpr double kRadius = 3300;  // tiles whose centre is this near the camera are planted
constexpr double kDrop = 3900;    // and cleared beyond this
constexpr int32 kBusy = 6;        // tiles being worked out at once
constexpr int32 kSquares = 4;     // each tile's plants split kSquares x kSquares, for shadows by distance
constexpr double kTrunk = 0.3;    // a plant's foot stays this far (m) off a carriageway or sidewalk

// The models, and how far off each is still drawn (m).
enum EKind : uint8 { Coconut, Date, Tree1, Tree2, Tree3, Bush1, Bush2, Bush3, Bush4, KindCount };
const struct
{
	const TCHAR* Path;
	double Cull;
} Kinds[KindCount] = {
	{TEXT("/Game/Plants/CoconutPalm/SM_CoconutPalm.SM_CoconutPalm"), 3500},
	{TEXT("/Game/Plants/DatePalm/SM_DatePalm.SM_DatePalm"), 3000},
	{TEXT("/Game/Plants/IslandTree01/SM_IslandTree01.SM_IslandTree01"), 2200},
	{TEXT("/Game/Plants/IslandTree02/SM_IslandTree02.SM_IslandTree02"), 2200},
	{TEXT("/Game/Plants/IslandTree03/SM_IslandTree03.SM_IslandTree03"), 2200},
	{TEXT("/Game/Plants/Searsia/SM_Searsia_a.SM_Searsia_a"), 1100},
	{TEXT("/Game/Plants/Searsia/SM_Searsia_b.SM_Searsia_b"), 1100},
	{TEXT("/Game/Plants/Searsia/SM_Searsia_c.SM_Searsia_c"), 1100},
	{TEXT("/Game/Plants/Searsia/SM_Searsia_d.SM_Searsia_d"), 1100},
};

uint32 Hash(int64 A, int64 B, uint32 C)
{
	uint64 H = static_cast<uint64>(A) * 0x9E3779B97F4A7C15ull ^ static_cast<uint64>(B) * 0xC2B2AE3D27D4EB4Full ^ C * 0x165667B19E3779F9ull;
	H ^= H >> 31;
	H *= 0xBF58476D1CE4E5B9ull;
	H ^= H >> 29;
	return static_cast<uint32>(H);
}
/** The next number 0..1 from a running hash. */
double Next(uint32& H)
{
	H = H * 1664525u + 1013904223u;
	return (H >> 8) * (1.0 / 16777216.0);
}
double Noise(double X, double Z, uint32 Seed)
{
	const double FX = FMath::FloorToDouble(X), FZ = FMath::FloorToDouble(Z);
	const int64 IX = static_cast<int64>(FX), IZ = static_cast<int64>(FZ);
	const double TX = X - FX, TZ = Z - FZ;
	const double UX = TX * TX * (3 - 2 * TX), UZ = TZ * TZ * (3 - 2 * TZ);
	const auto V = [&](int64 A, int64 B) { return Hash(A, B, Seed) * (1.0 / 4294967296.0); };
	return FMath::Lerp(FMath::Lerp(V(IX, IZ), V(IX + 1, IZ), UX), FMath::Lerp(V(IX, IZ + 1), V(IX + 1, IZ + 1), UX), UZ);
}
double Smooth(double A, double B, double X)
{
	const double T = FMath::Clamp((X - A) / (B - A), 0.0, 1.0);
	return T * T * (3 - 2 * T);
}
/** The ground's height (m) D metres off the coastline (inland: below 0), as the
 *  shore mesh has it (Game/ShipWorld::BuildShore); inland of it the island's top. */
double Ground(double D, double W, double Inland)
{
	const std::vector<ss::surf::ShoreRow>& Rows = ss::surf::ShoreRows();
	double PD = 0, PH = 2.5;
	for (size_t I = 0; I < Rows.size(); I++)
	{
		const ss::surf::ShoreRow& R = Rows[I];
		const double RD = FMath::Lerp(R.plainD, R.beachD * (R.beachD < 0 ? Inland : 1.0), W);
		const double RH = FMath::Lerp(R.plainH, R.beachH, W);
		if (D <= RD) return I == 0 ? RH : FMath::Lerp(PH, RH, FMath::Clamp((D - PD) / FMath::Max(RD - PD, 1e-6), 0.0, 1.0));
		PD = RD;
		PH = RH;
	}
	return PH;
}
} // namespace

// What planting a tile needs, read-only once made, so tiles can be worked out
// on other threads.
struct AShipPlants::FPlace
{
	const ss::World* World = nullptr;
	TMap<FIntPoint, TArray<int32>> Shore;   // the coastline segments with a point in each tile
	TArray<FBlock> Blocks;
	TMap<FIntPoint, TArray<int32>> BlockAt;  // the buildings round each 50 m cell
	bool Have[KindCount] = {};
	/** A stretch of road on land (not bridges): its half carriageway, and the verge and sidewalk either side (0 left, 1 right). */
	struct FStretch
	{
		double AX, AZ, BX, BZ, Half, Verge[2], Walk[2];
	};
	TArray<FStretch> Stretches;
	TMap<FIntPoint, TArray<int32>> RoadAt;  // the stretches round each 50 m cell

	static FIntPoint Cell(double X, double Z, double Size)
	{
		return FIntPoint(FMath::FloorToInt32(X / Size), FMath::FloorToInt32(Z / Size));
	}
	/** Inside a building, or within Margin of one. */
	bool Built(double X, double Z, double Margin) const
	{
		const TArray<int32>* Near = BlockAt.Find(Cell(X, Z, 50));
		if (!Near) return false;
		for (int32 I : *Near)
		{
			const FBlock& B = Blocks[I];
			const double DX = X - B.X, DZ = Z - B.Z;
			if (FMath::Abs(DX * B.C + DZ * B.S) < B.HW + Margin && FMath::Abs(-DX * B.S + DZ * B.C) < B.HD + Margin) return true;
		}
		return false;
	}
	/** On a road's carriageway or sidewalk, or within Margin of one. The verge between them is not. */
	bool Paved(double X, double Z, double Margin) const
	{
		const TArray<int32>* Near = RoadAt.Find(Cell(X, Z, 50));
		if (!Near) return false;
		for (int32 I : *Near)
		{
			const FStretch& R = Stretches[I];
			const double DX = R.BX - R.AX, DZ = R.BZ - R.AZ, L2 = DX * DX + DZ * DZ;
			const double T = L2 > 0 ? FMath::Clamp(((X - R.AX) * DX + (Z - R.AZ) * DZ) / L2, 0.0, 1.0) : 0;
			const double D = FMath::Sqrt(FMath::Square(X - R.AX - DX * T) + FMath::Square(Z - R.AZ - DZ * T));
			const int32 Side = (Z - R.AZ) * DX - (X - R.AX) * DZ > 0 ? 1 : 0;  // right of the way of travel
			const double Walk = R.Half + R.Verge[Side];
			if (D < R.Half + Margin || (R.Walk[Side] > 0 && D > Walk - Margin && D < Walk + R.Walk[Side] + Margin)) return true;
		}
		return false;
	}
	/** A building within about R (m). */
	bool City(double X, double Z, double R) const
	{
		const int32 N = FMath::CeilToInt32(R / 50);
		const FIntPoint C = Cell(X, Z, 50);
		for (int32 I = -N; I <= N; I++)
			for (int32 J = -N; J <= N; J++)
				if (BlockAt.Contains(FIntPoint(C.X + I, C.Y + J))) return true;
		return false;
	}
	TArray<FPlant> Make(int32 TX, int32 TZ) const;
};

// One tile's plants.
//  - Coconut palms in groves along the back of the sandy beaches, leaning out
//    to sea, and now and then on an ordinary shore.
//  - Behind a beach in town, a row of date palms every 14 m.
//  - On the land, trees and bushes in patches, thickest near the coast (a
//    green fringe along sheltered shores), thin among the buildings.
// None stands on a carriageway or a sidewalk (a road's verge it may).
TArray<AShipPlants::FPlant> AShipPlants::FPlace::Make(int32 TX, int32 TZ) const
{
	TArray<FPlant> Out;
	const ss::World& W = *World;
	const double CX = (TX + 0.5) * kTile, CZ = (TZ + 0.5) * kTile;
	const auto Add = [&](EKind Kind, double X, double Y, double Z, uint32& H, double Scale, double LX, double LZ) {
		if (!Have[Kind]) return;
		Out.Add({static_cast<uint8>(Kind), static_cast<float>(X - CX), static_cast<float>(Y), static_cast<float>(Z - CZ),
				 static_cast<float>(Next(H) * UE_TWO_PI), static_cast<float>(Scale), static_cast<float>(LX), static_cast<float>(LZ)});
	};
	// Inland of the coast, and nearer it than any other shore.
	const auto Clear = [&](double X, double Z, double D) {
		double Near, Wt;
		// (A real building modelled, Tools/landmarks, brings its own trees: its lot and the sidewalk in front stay clear.)
		return W.IsLand(X, Z) && !W.CoastInfo(X, Z, D * 0.7, Near, Wt) && !Built(X, Z, 4) && !Paved(X, Z, kTrunk) && !ShipLandmarks::Covers(X, Z, 1, 1);
	};

	if (const TArray<int32>* Segs = Shore.Find(FIntPoint(TX, TZ)))
		for (int32 Index : *Segs)
		{
			const ss::Segment& S = W.shore[Index];
			if (S.poly < 0) continue;
			const ss::CoastPoly& P = W.coast[S.poly];
			if (S.vertex >= 0 && S.vertex < static_cast<int32>(P.cut.size()) && P.cut[S.vertex]) continue;
			const double DX = S.bx - S.ax, DZ = S.bz - S.az, L = FMath::Sqrt(DX * DX + DZ * DZ);
			if (L < 0.5) continue;
			const double NX = -DZ / L * P.outward, NZ = DX / L * P.outward;  // out to sea
			const double Inland = FMath::Clamp(FMath::Sqrt(FMath::Max(P.area, 0.0)) / 600, 0.2, 1.0);
			const int32 Steps = FMath::Max(1, FMath::FloorToInt32(L / 2));
			for (int32 K = 0; K < Steps; K++)
			{
				const double T = (K + 0.5) / Steps;
				const double PX = S.ax + DX * T, PZ = S.az + DZ * T;
				if (FPlace::Cell(PX, PZ, kTile) != FIntPoint(TX, TZ)) continue;
				const double Wt = FMath::Lerp(static_cast<double>(S.wa), static_cast<double>(S.wb), T);
				uint32 H = Hash(FMath::RoundToInt64(PX * 0.5), FMath::RoundToInt64(PZ * 0.5), 1);
				const double Pick = Next(H);
				if (Wt > 0.3)
				{
					const double Grove = Noise(PX / 90, PZ / 90, 3) * 0.75 + Noise(PX / 23, PZ / 23, 4) * 0.25;
					if (Pick < Wt * Smooth(0.42, 0.68, Grove) * 0.3)
					{
						const double D = Inland * (28 + 22 * Next(H));
						const double X = PX - NX * D, Z = PZ - NZ * D;
						if (Clear(X, Z, D))
						{
							// Leaning out toward the sea, a little either way.
							const double Turn = (Next(H) - 0.5) * 1.2, Lean = 0.06 + 0.22 * Next(H);
							const double LX = NX * FMath::Cos(Turn) - NZ * FMath::Sin(Turn), LZ = NX * FMath::Sin(Turn) + NZ * FMath::Cos(Turn);
							Add(Coconut, X, Ground(-D, Wt, Inland) - 0.25, Z, H, 1.5 + 0.9 * Next(H), LX * Lean, LZ * Lean);
						}
					}
					// The row behind a town's beach.
					if (K % 7 == 3 && City(PX, PZ, 250))
					{
						const double D = Inland * 52 + 7;
						const double X = PX - NX * D, Z = PZ - NZ * D;
						if (Clear(X, Z, D)) Add(Date, X, 2.4, Z, H, 1.0 + 0.2 * Next(H), 0, 0);
					}
				}
				else if (Pick < 0.012)
				{
					const double D = 6 + 14 * Next(H);
					const double X = PX - NX * D, Z = PZ - NZ * D;
					const double Lean = 0.04 + 0.12 * Next(H);
					if (Clear(X, Z, D)) Add(Coconut, X, 2.3, Z, H, 1.4 + 0.8 * Next(H), NX * Lean, NZ * Lean);
				}
			}
		}

	// The land: a jittered 9 m grid.
	constexpr double G = 9;
	const int32 N = FMath::RoundToInt32(kTile / G);
	for (int32 I = 0; I < N; I++)
		for (int32 J = 0; J < N; J++)
		{
			uint32 H = Hash(static_cast<int64>(TX) * N + I, static_cast<int64>(TZ) * N + J, 7);
			const double X = TX * kTile + (I + Next(H)) * G, Z = TZ * kTile + (J + Next(H)) * G;
			const double Forest = Noise(X / 140, Z / 140, 11) * 0.7 + Noise(X / 37, Z / 37, 12) * 0.3;
			double Dense = 0.15 + 0.85 * Smooth(0.35, 0.75, Forest);
			const double Pick = Next(H);
			if (Pick > 0.55) continue;  // the most there can be
			if (!W.IsLand(X, Z)) continue;
			double D, Wt;
			if (!W.CoastInfo(X, Z, 300, D, Wt))
			{
				D = 300;
				Wt = 0;
			}
			const double From = FMath::Lerp(4.0, 48.0, FMath::Clamp(Wt * 1.5, 0.0, 1.0));  // behind the beach's dune
			if (D < From) continue;
			if (D < From + 40 && Wt < 0.3) Dense = FMath::Max(Dense, 0.8);
			if (D >= 300) Dense *= 0.5;
			if (Built(X, Z, 5)) continue;
			if (Paved(X, Z, kTrunk)) continue;
			if (ShipLandmarks::Covers(X, Z, 1, 1)) continue;  // a real place modelled (Tools/landmarks) brings its own
			if (City(X, Z, 40)) Dense *= 0.3;
			if (Pick > Dense * 0.55) continue;
			const double What = Next(H);
			const double Tilt = 0.05 * Next(H), Way = Next(H) * UE_TWO_PI;
			if (Wt > 0.3 && D < 120 && What < 0.12)
				Add(Coconut, X, 2.3, Z, H, 1.5 + 0.8 * Next(H), FMath::Cos(Way) * Tilt * 2, FMath::Sin(Way) * Tilt * 2);
			else if (What < (D < From + 30 ? 0.65 : 0.3))
				Add(static_cast<EKind>(Bush1 + Hash(I, J, 9) % 4), X, 2.4, Z, H, 1.0 + 0.7 * Next(H), FMath::Cos(Way) * Tilt, FMath::Sin(Way) * Tilt);
			else
				Add(static_cast<EKind>(Tree1 + Hash(I, J, 10) % 3), X, 2.4, Z, H, 1.4 + 0.8 * Next(H), FMath::Cos(Way) * Tilt, FMath::Sin(Way) * Tilt);
		}
	return Out;
}

AShipPlants::AShipPlants()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AShipPlants::BeginPlay()
{
	Super::BeginPlay();
	// Testing: -ShipPlants=0 none.
	int32 On = 1;
	FParse::Value(FCommandLine::Get(), TEXT("ShipPlants="), On);
	bOn = On != 0;
	// Testing: -ShipPlantDetail=<m> overrides the graphics setting (0: everywhere).
	FParse::Value(FCommandLine::Get(), TEXT("ShipPlantDetail="), DetailOverride);
	Place = MakeShared<FPlace, ESPMode::ThreadSafe>();
	FPlace& P = *Place;
	P.World = &ShipData::World();
	bool bAny = false;
	for (int32 K = 0; K < KindCount; K++)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, Kinds[K].Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		Meshes.Add(Mesh);
		P.Have[K] = Mesh != nullptr;
		bAny |= P.Have[K];
	}
	if (!bAny)
	{
		UE_LOG(LogTemp, Display, TEXT("ShipPlants: no plants (run Tools/unreal/setup.py's plants step)"));
		bOn = false;
		return;
	}
	const ss::World& W = *P.World;
	for (int32 I = 0; I < static_cast<int32>(W.shore.size()); I++)
	{
		const ss::Segment& S = W.shore[I];
		const FIntPoint A = FPlace::Cell(FMath::Min(S.ax, S.bx), FMath::Min(S.az, S.bz), kTile);
		const FIntPoint B = FPlace::Cell(FMath::Max(S.ax, S.bx), FMath::Max(S.az, S.bz), kTile);
		for (int32 X = A.X; X <= B.X; X++)
			for (int32 Z = A.Y; Z <= B.Y; Z++) P.Shore.FindOrAdd(FIntPoint(X, Z)).Add(I);
	}
	// The roads, as the coast's actor fitted them (as ShipProps takes them).
	std::shared_ptr<const ss::RoadSet> Roads;
	std::shared_ptr<const ss::roads::Fitted> Fit;
	for (TActorIterator<AShipWorld> It(GetWorld()); It; ++It)
	{
		Roads = It->GetRoads();
		Fit = It->GetRoadFit();
	}
	if (Roads && Fit)
		for (const ss::RoadSet::Road& Road : Roads->roads)
		{
			if (Road.flags & ss::RoadSet::Bridge) continue;
			for (int32 I = Road.first; I + 1 < Road.first + Road.count; I++)
			{
				const auto Drawn = [&](int32 Q) { return Fit->fit[Q] != ss::roads::Fit::Dropped && Fit->fit[Q] != ss::roads::Fit::Far; };
				if (!Drawn(I) || !Drawn(I + 1)) continue;
				const FPlace::FStretch S = {Fit->x[I], Fit->z[I], Fit->x[I + 1], Fit->z[I + 1], Road.half,
											{Road.verge[0], Road.verge[1]}, {Road.walk[0], Road.walk[1]}};
				const int32 Index = P.Stretches.Add(S);
				const double R = Road.Outer() + kTrunk;
				const FIntPoint A = FPlace::Cell(FMath::Min(S.AX, S.BX) - R, FMath::Min(S.AZ, S.BZ) - R, 50);
				const FIntPoint B = FPlace::Cell(FMath::Max(S.AX, S.BX) + R, FMath::Max(S.AZ, S.BZ) + R, 50);
				for (int32 X = A.X; X <= B.X; X++)
					for (int32 Z = A.Y; Z <= B.Y; Z++) P.RoadAt.FindOrAdd(FIntPoint(X, Z)).Add(Index);
			}
		}
	// The buildings, and the marinas' sheds and houses (Content/Data/marinas.json "keepout": x, z, hw, hd, angle).
	std::vector<ss::Footprint> Keep = W.footprints;
	TArray<uint8> Bytes;
	ss::Json Marinas;
	if (FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Data/marinas.json")) && ShipData::LoadBytes(TEXT("marinas.json"), Bytes) &&
		ss::Json::Parse(std::string(reinterpret_cast<const char*>(Bytes.GetData()), Bytes.Num()), Marinas))
		for (const ss::Json& F : Marinas["keepout"].items)
			Keep.push_back({F.At(0).Num(), F.At(1).Num(), F.At(2).Num(), F.At(3).Num(), F.At(4).Num()});
	for (const ss::Footprint& F : Keep)
	{
		const int32 Index = P.Blocks.Add({F.x, F.z, F.hw, F.hd, FMath::Cos(F.angle), FMath::Sin(F.angle)});
		const double R = FMath::Sqrt(F.hw * F.hw + F.hd * F.hd) + 6;
		const FIntPoint A = FPlace::Cell(F.x - R, F.z - R, 50), B = FPlace::Cell(F.x + R, F.z + R, 50);
		for (int32 X = A.X; X <= B.X; X++)
			for (int32 Z = A.Y; Z <= B.Y; Z++) P.BlockAt.FindOrAdd(FIntPoint(X, Z)).Add(Index);
	}
}

void AShipPlants::EndPlay(const EEndPlayReason::Type Reason)
{
	for (TPair<FIntPoint, TFuture<TArray<FPlant>>>& Job : Pending) Job.Value.Wait();
	Pending.Reset();
	Super::EndPlay(Reason);
}

bool AShipPlants::WantShadow(const FPart& Part, double X, double Z) const
{
	if (DetailDistance <= 0) return true;
	// The nearest point of the square to the camera.
	const double DX = FMath::Max(FMath::Max(Part.X0 - X, X - Part.X1), 0.0);
	const double DZ = FMath::Max(FMath::Max(Part.Z0 - Z, Z - Part.Z1), 0.0);
	return DX * DX + DZ * DZ <= DetailDistance * DetailDistance;
}

void AShipPlants::SetDetailDistance(double Metres)
{
	if (DetailOverride >= 0) Metres = DetailOverride;
	if (Metres == DetailDistance) return;
	DetailDistance = Metres;
	const int32 Sway = DetailDistance > 0 ? static_cast<int32>(DetailDistance * 100) : 0;
	for (UInstancedStaticMeshComponent* Part : Parts) Part->SetWorldPositionOffsetDisableDistance(Sway);
	// Shadows follow at the next Show.
}

void AShipPlants::Show(double CameraX, double CameraZ)
{
	if (!bOn || !Place) return;
	const FIntPoint Here = FPlace::Cell(CameraX, CameraZ, kTile);
	const int32 Reach = FMath::CeilToInt32(kRadius / kTile) + 1;
	const auto Far = [&](const FIntPoint& T) {
		return FMath::Sqrt(FMath::Square((T.X + 0.5) * kTile - CameraX) + FMath::Square((T.Y + 0.5) * kTile - CameraZ));
	};

	// Tiles worked out: planted, if still wanted.
	for (auto It = Pending.CreateIterator(); It; ++It)
	{
		if (!It.Value().IsReady()) continue;
		const FIntPoint Tile = It.Key();
		TArray<FPlant> Plants = It.Value().Get();
		It.RemoveCurrent();
		if (Far(Tile) > kDrop) continue;
		// By model and by square of the tile, so shadows can stop square by square.
		TArray<TArray<FTransform>> ByKind;
		ByKind.SetNum(KindCount * kSquares * kSquares);
		const double Square = kTile / kSquares;
		for (const FPlant& P : Plants)
		{
			const int32 SX = FMath::Clamp(FMath::FloorToInt32((P.X + kTile / 2) / Square), 0, kSquares - 1);
			const int32 SZ = FMath::Clamp(FMath::FloorToInt32((P.Z + kTile / 2) / Square), 0, kSquares - 1);
			const double Lean = FMath::Sqrt(P.LeanX * P.LeanX + P.LeanZ * P.LeanZ);
			FQuat Q(FVector::UpVector, P.Yaw);
			if (Lean > 1e-4)
			{
				const FVector Toward = ShipData::ToUE(P.LeanX / Lean, 0, P.LeanZ / Lean).GetSafeNormal();
				Q = FQuat(FVector::CrossProduct(FVector::UpVector, Toward).GetSafeNormal(), Lean) * Q;
			}
			ByKind[(P.Kind * kSquares + SZ) * kSquares + SX].Add(FTransform(Q, ShipData::ToUE(P.X, P.Y, P.Z), FVector(P.Scale)));
		}
		TArray<FPart>& Made = Tiles.FindOrAdd(Tile);
		for (int32 Index = 0; Index < ByKind.Num(); Index++)
		{
			const int32 K = Index / (kSquares * kSquares), SZ = Index / kSquares % kSquares, SX = Index % kSquares;
			if (ByKind[Index].IsEmpty() || !Meshes[K]) continue;
			FPart Piece;
			Piece.X0 = Tile.X * kTile + SX * Square;
			Piece.Z0 = Tile.Y * kTile + SZ * Square;
			Piece.X1 = Piece.X0 + Square;
			Piece.Z1 = Piece.Z0 + Square;
			Piece.bShadow = WantShadow(Piece, CameraX, CameraZ);
			// Nanite draws its own detail; the palms want the hierarchy's culling.
			UInstancedStaticMeshComponent* Part = Meshes[K]->IsNaniteEnabled()
				? NewObject<UInstancedStaticMeshComponent>(this, NAME_None, RF_Transient)
				: NewObject<UHierarchicalInstancedStaticMeshComponent>(this, NAME_None, RF_Transient);
			Part->SetStaticMesh(Meshes[K]);
			Part->SetupAttachment(RootComponent);
			Part->SetRelativeLocation(ShipData::ToUE((Tile.X + 0.5) * kTile, 0, (Tile.Y + 0.5) * kTile));
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCanEverAffectNavigation(false);
			Part->bAffectDistanceFieldLighting = false;
			Part->SetCullDistances(0, static_cast<int32>(Kinds[K].Cull * 100));
			Part->SetCastShadow(Piece.bShadow);
			Part->SetWorldPositionOffsetDisableDistance(DetailDistance > 0 ? static_cast<int32>(DetailDistance * 100) : 0);
			Part->RegisterComponent();
			Part->AddInstances(ByKind[Index], false, false, false);
			Piece.Mesh = Part;
			Made.Add(Piece);
			Parts.Add(Part);
		}
	}

	// Shadows on for the squares near the camera, off for the rest. (Changing it
	// rebuilds a part's render state, so it is only done when a square crosses.)
	for (TPair<FIntPoint, TArray<FPart>>& Tile : Tiles)
		for (FPart& Part : Tile.Value)
		{
			const bool bWant = WantShadow(Part, CameraX, CameraZ);
			if (bWant == Part.bShadow) continue;
			Part.bShadow = bWant;
			Part.Mesh->SetCastShadow(bWant);
		}

	// Tiles gone far behind: cleared.
	for (auto It = Tiles.CreateIterator(); It; ++It)
	{
		if (Far(It.Key()) <= kDrop) continue;
		for (const FPart& Part : It.Value())
		{
			Parts.RemoveSingleSwap(Part.Mesh);
			Part.Mesh->DestroyComponent();
		}
		It.RemoveCurrent();
	}

	// Tiles coming near: worked out on other threads, nearest first.
	TArray<TPair<double, FIntPoint>> Want;
	for (int32 X = Here.X - Reach; X <= Here.X + Reach; X++)
		for (int32 Z = Here.Y - Reach; Z <= Here.Y + Reach; Z++)
		{
			const FIntPoint T(X, Z);
			const double D = Far(T);
			if (D <= kRadius && !Tiles.Contains(T) && !Pending.Contains(T)) Want.Add({D, T});
		}
	Want.Sort([](const TPair<double, FIntPoint>& A, const TPair<double, FIntPoint>& B) { return A.Key < B.Key; });
	for (const TPair<double, FIntPoint>& T : Want)
	{
		if (Pending.Num() >= kBusy) break;
		TSharedPtr<FPlace, ESPMode::ThreadSafe> Shared = Place;
		const FIntPoint Tile = T.Value;
		Tiles.Add(Tile);  // (planted when it is ready; empty till then)
		Pending.Add(Tile, Async(EAsyncExecution::ThreadPool, [Shared, Tile] { return Shared->Make(Tile.X, Tile.Y); }));
	}
}
