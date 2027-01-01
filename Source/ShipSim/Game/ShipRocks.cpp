#include "ShipRocks.h"

#include "ShipData.h"
#include "ShipWorld.h"
#include "SimJson.h"
#include "Surf.h"
#include "World.h"

#include "Async/Async.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "EngineUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Algo/Unique.h"

#include <string>

namespace
{
constexpr double kTile = 250;  // metres a side
// The shore's rocks (and the breakwaters') from far off; the sea bed's only near,
// where the water lets them be seen.
constexpr double kRadius[2] = {1000, 450};
constexpr double kDrop[2] = {1300, 650};
constexpr int32 kBusy = 4;
constexpr double kWetNear = 700;  // the rocks in the water this near are seen through it
constexpr double kShadowNear = 220;  // and those this near cast shadows (further, a pixel or two)

enum EShore : int32 { None, Riprap, Rock, Rubble, Wall, WallToe, Mangrove, Sand, Flats, RockGuess };

uint32 Hash(int64 A, int64 B, uint32 C)
{
	uint64 H = static_cast<uint64>(A) * 0x9E3779B97F4A7C15ull ^ static_cast<uint64>(B) * 0xC2B2AE3D27D4EB4Full ^ C * 0x165667B19E3779F9ull;
	H ^= H >> 31;
	H *= 0xBF58476D1CE4E5B9ull;
	H ^= H >> 29;
	return static_cast<uint32>(H);
}
double Next(uint32& H)
{
	H = H * 1664525u + 1013904223u;
	return (H >> 8) * (1.0 / 16777216.0);
}
/** The ground's height (m) D metres off the coastline (inland: below 0), as the shore mesh has it. */
double Ground(double D, double W)
{
	const std::vector<ss::surf::ShoreRow>& Rows = ss::surf::ShoreRows();
	double PD = 0, PH = 2.5;
	for (size_t I = 0; I < Rows.size(); I++)
	{
		const ss::surf::ShoreRow& R = Rows[I];
		const double RD = FMath::Lerp(R.plainD, R.beachD, W);
		const double RH = FMath::Lerp(R.plainH, R.beachH, W);
		if (D <= RD) return I == 0 ? RH : FMath::Lerp(PH, RH, FMath::Clamp((D - PD) / FMath::Max(RD - PD, 1e-6), 0.0, 1.0));
		PD = RD;
		PH = RH;
	}
	return PH;
}
/** How far out the water's edge is on a shore of beach weight W. */
double Waterline(double W)
{
	for (double D = 0; D < 60; D += 0.25)
		if (Ground(D, W) <= 0) return D;
	return 8;
}
/** In front of a seawall (Game/ShipWorld stands the shore's top 8 m on end): the wall's
 *  foot about a metre out at -0.3 m, then the bed sloping on as the ordinary shore. */
double WallBed(double D)
{
	if (D >= 10) return Ground(D, 0);
	return FMath::Lerp(-0.3, Ground(10, 0), FMath::Clamp((D - 0.9) / 9.1, 0.0, 1.0));
}

struct FRun { int32 Poly, Edge; float T0, T1; int32 Kind; };
struct FStructure { int32 Kind, Material; TArray<FVector2D> Pts; FBox2D Box; };
struct FPatch { int32 Kind; TArray<TArray<FVector2D>> Rings; FBox2D Box; };

/** rocks.bin (Tools/rocks/build.py), read once. */
struct FRockData
{
	TArray<FRun> Runs;
	TArray<FStructure> Structures;
	TArray<FPatch> Patches;
	TMap<uint64, int32> EdgeKinds;  // (poly, edge): the kind most of it is

	FRockData()
	{
		TArray<uint8> Bytes;
		if (!ShipData::LoadBytes(TEXT("rocks.bin"), Bytes) || Bytes.Num() < 16 || FMemory::Memcmp(Bytes.GetData(), "RCK3", 4) != 0)
		{
			UE_LOG(LogTemp, Warning, TEXT("SHIPSIM rocks: no rocks.bin of this version: run Tools/rocks/build.py"));
			return;
		}
		int64 At = 4;
		const auto Read = [&](void* Out, int64 Size) {
			if (At + Size > Bytes.Num()) return false;
			FMemory::Memcpy(Out, Bytes.GetData() + At, Size);
			At += Size;
			return true;
		};
		const auto Points = [&](int32 N, TArray<FVector2D>& Out, FBox2D& Box) {
			if (N < 0 || At + 8ll * N > Bytes.Num()) return false;
			Out.SetNumUninitialized(N);
			for (int32 I = 0; I < N; I++)
			{
				float XZ[2];
				Read(XZ, 8);
				Out[I] = FVector2D(XZ[0], XZ[1]);
				Box += Out[I];
			}
			return true;
		};
		int32 Counts[3];
		if (!Read(Counts, 12)) return;
		// The coast the runs were made on, polygon by polygon: those the game's coast has
		// changed since are dropped (their edges are other edges now).
		const std::vector<ss::CoastPoly>& Coast = ShipData::World().coast;
		int32 Polys = 0;
		if (!Read(&Polys, 4) || Polys < 0) return;
		TBitArray<> Stale(false, FMath::Max(Polys, static_cast<int32>(Coast.size())));
		int32 NumStale = 0;
		for (int32 I = 0; I < Polys; I++)
		{
			int32 N = 0;
			double Sum[2];
			if (!Read(&N, 4) || !Read(Sum, 16)) return;
			bool bSame = I < static_cast<int32>(Coast.size()) && static_cast<int32>(Coast[I].pts.size() / 2) == N;
			if (bSame)
			{
				double SX = 0, SZ = 0;
				for (int32 K = 0; K < N; K++) { SX += Coast[I].pts[2 * K]; SZ += Coast[I].pts[2 * K + 1]; }
				bSame = FMath::Abs(SX - Sum[0]) < 0.5 && FMath::Abs(SZ - Sum[1]) < 0.5;
			}
			if (!bSame) { Stale[I] = true; NumStale++; }
		}
		if (NumStale)
			UE_LOG(LogTemp, Warning, TEXT("SHIPSIM rocks: the coast of %d of %d islands has changed since rocks.bin was made: no shore rock there (run Tools/rocks/build.py)"), NumStale, Polys);
		TMap<uint64, TMap<int32, float>> Share;
		for (int32 I = 0; I < Counts[0]; I++)
		{
			FRun R;
			if (!Read(&R, sizeof(FRun))) return;
			if (R.Poly < 0 || R.Poly >= Polys || Stale[R.Poly]) continue;
			Runs.Add(R);
			Share.FindOrAdd((static_cast<uint64>(R.Poly) << 32) | static_cast<uint32>(R.Edge)).FindOrAdd(R.Kind) += R.T1 - R.T0;
		}
		for (const auto& E : Share)
		{
			int32 Best = 0;
			float Most = 0.5f;  // (most of the edge, or none)
			for (const auto& K : E.Value)
				if (K.Value > Most)
				{
					Most = K.Value;
					Best = K.Key;
				}
			if (Best) EdgeKinds.Add(E.Key, Best);
		}
		for (int32 I = 0; I < Counts[1]; I++)
		{
			FStructure S;
			int32 H[3];
			if (!Read(H, 12)) return;
			S.Kind = H[0];
			S.Material = H[1];
			S.Box = FBox2D(ForceInit);
			if (!Points(H[2], S.Pts, S.Box)) return;
			Structures.Add(MoveTemp(S));
		}
		for (int32 I = 0; I < Counts[2]; I++)
		{
			FPatch P;
			int32 H[2];
			if (!Read(H, 8)) return;
			P.Kind = H[0];
			P.Box = FBox2D(ForceInit);
			for (int32 R = 0; R < H[1]; R++)
			{
				int32 N = 0;
				if (!Read(&N, 4) || !Points(N, P.Rings.AddDefaulted_GetRef(), P.Box)) return;
			}
			Patches.Add(MoveTemp(P));
		}
	}
};
const FRockData& Data()
{
	static const FRockData Loaded;
	return Loaded;
}

/** Whether a point is inside a ring (even-odd). */
bool Inside(const TArray<FVector2D>& R, double X, double Z)
{
	bool In = false;
	for (int32 I = 0, J = R.Num() - 1; I < R.Num(); J = I++)
		if ((R[I].Y > Z) != (R[J].Y > Z) && X < (R[J].X - R[I].X) * (Z - R[I].Y) / (R[J].Y - R[I].Y) + R[I].X) In = !In;
	return In;
}
double DistanceToLine(const TArray<FVector2D>& Pts, bool bClosed, double X, double Z)
{
	double Best = 1e30;
	const int32 N = Pts.Num();
	for (int32 I = 0; I + (bClosed ? 0 : 1) < N; I++)
	{
		const FVector2D A = Pts[I], B = Pts[(I + 1) % N];
		const FVector2D D = B - A;
		const double L2 = D.SizeSquared();
		const double T = L2 > 0 ? FMath::Clamp(((X - A.X) * D.X + (Z - A.Y) * D.Y) / L2, 0.0, 1.0) : 0;
		Best = FMath::Min(Best, FMath::Square(A.X + D.X * T - X) + FMath::Square(A.Y + D.Y * T - Z));
	}
	return FMath::Sqrt(Best);
}
}  // namespace

struct AShipRocks::FPlace
{
	struct FKind
	{
		FString Role;
		FVector Scale, Pivot, Size;  // (pivot in the mesh's centimetres; size in metres, Unreal's axes)
	};
	TArray<FKind> Kinds;
	TMap<FString, TArray<int32>> Roles;
	const ss::World* World = nullptr;
	TArray<TArray<uint8>> Walls;  // Game/ShipWorld's seawalls, by polygon and edge
	// Which runs, structures and patches reach into each tile.
	TMap<FIntPoint, TArray<int32>> RunCells, StructureCells, PatchCells;

	static FIntPoint Cell(double X, double Z) { return FIntPoint(FMath::FloorToInt32(X / kTile), FMath::FloorToInt32(Z / kTile)); }
	void Index(TMap<FIntPoint, TArray<int32>>& Cells, const FBox2D& Box, double Margin, int32 Id)
	{
		const FIntPoint A = Cell(Box.Min.X - Margin, Box.Min.Y - Margin), B = Cell(Box.Max.X + Margin, Box.Max.Y + Margin);
		for (int32 X = A.X; X <= B.X; X++)
			for (int32 Z = A.Y; Z <= B.Y; Z++) Cells.FindOrAdd(FIntPoint(X, Z)).Add(Id);
	}
	bool Walled(int32 Poly, int32 Edge) const
	{
		return Walls.IsValidIndex(Poly) && Walls[Poly].IsValidIndex(Edge) && Walls[Poly][Edge];
	}
	/** One of the models of the roles given (several: picked by weight). */
	int32 Pick(uint32& H, std::initializer_list<TPair<const TCHAR*, double>> Of) const
	{
		double Sum = 0;
		for (const auto& O : Of)
			if (Roles.Contains(O.Key)) Sum += O.Value;
		if (Sum <= 0) return -1;
		double R = Next(H) * Sum;
		for (const auto& O : Of)
		{
			const TArray<int32>* List = Roles.Find(O.Key);
			if (!List) continue;
			if ((R -= O.Value) <= 0 || &O == Of.end() - 1) return (*List)[FMath::Min(static_cast<int32>(Next(H) * List->Num()), List->Num() - 1)];
		}
		return -1;
	}

	/** How many times its model's size a rock of Kind about Across metres is: a ledge (a
	 *  slab) by its breadth, anything else by its bulk (the scans of heaped stones are
	 *  broad and low, the single stones nearer a cube). */
	double ScaleFor(int32 Kind, double Across) const
	{
		const FKind& K = Kinds[Kind];
		if (K.Role == TEXT("ledge")) return Across / FMath::Max3(K.Size.X, K.Size.Y, 0.01);
		return Across / FMath::Max(FMath::Pow(FMath::Max(K.Size.X, 0.05) * FMath::Max(K.Size.Y, 0.05) * FMath::Max(K.Size.Z, 0.05), 1.0 / 3), 0.01);
	}
	/** A rock of Kind about Across metres (ScaleFor), Up times its height (flattened below 1),
	 *  its base Sink of its height into the ground at Y, at X, Z; in the tile's list if
	 *  its foot is in the tile. */
	void Add(TArray<FRock>& Out, int32 Kind, const FIntPoint& Tile, double X, double Y, double Z, double Across, double Up, double Sink, double Tilt, uint32& H, uint8 Tint = 0) const
	{
		if (Kind < 0 || Cell(X, Z) != Tile) return;
		const FKind& K = Kinds[Kind];
		const double S = ScaleFor(Kind, Across);
		const double Height = K.Size.Z * S * Up;
		FRock R;
		R.Kind = static_cast<uint16>(Kind);
		R.X = static_cast<float>(X - (Tile.X + 0.5) * kTile);
		R.Z = static_cast<float>(Z - (Tile.Y + 0.5) * kTile);
		R.Y = static_cast<float>(Y - Sink * Height);
		R.Yaw = static_cast<float>(Next(H) * UE_TWO_PI);
		R.TiltA = static_cast<float>((Next(H) * 2 - 1) * Tilt);
		R.TiltB = static_cast<float>((Next(H) * 2 - 1) * Tilt);
		R.Across = static_cast<float>(S);
		R.Up = static_cast<float>(S * Up);
		R.Tint = Tint;
		const double Top = R.Y + Height;
		R.bUnder = R.Y < -0.1;
		// (Top: kept in the sign of Up's: under the water altogether, no shadow to draw.)
		if (Top < -0.25) R.Up = -R.Up;
		Out.Add(R);
	}

	TArray<FRock> Make(int32 TX, int32 TZ, int32 Layer) const
	{
		TArray<FRock> Out;
		const FIntPoint Tile(TX, TZ);
		const FRockData& D = Data();
		const ss::World& W = *World;
		const double MinX = TX * kTile, MinZ = TZ * kTile;
		if (Layer == 1)
		{
			MakeBottom(Out, Tile, D, W, MinX, MinZ);
			return Out;
		}
		if (const TArray<int32>* Runs = RunCells.Find(Tile))
			for (int32 Id : *Runs) MakeShore(Out, Tile, D.Runs[Id], W);
		if (const TArray<int32>* Structures = StructureCells.Find(Tile))
			for (int32 Id : *Structures) MakeStructure(Out, Tile, D.Structures[Id], W, MinX, MinZ, Id);
		return Out;
	}

	/** Along a stretch of the game's coast, the rock of the kind of shore it is. */
	void MakeShore(TArray<FRock>& Out, const FIntPoint& Tile, const FRun& Run, const ss::World& W) const
	{
		const ss::CoastPoly& P = W.coast[Run.Poly];
		const int32 N = static_cast<int32>(P.pts.size() / 2), J = (Run.Edge + 1) % N;
		const double AX = P.pts[2 * Run.Edge], AZ = P.pts[2 * Run.Edge + 1], BX = P.pts[2 * J], BZ = P.pts[2 * J + 1];
		const double L = FMath::Sqrt(FMath::Square(BX - AX) + FMath::Square(BZ - AZ));
		if (L < 1) return;
		const double TX = (BX - AX) / L, TZ = (BZ - AZ) / L;
		const double NX = -TZ * P.outward, NZ = TX * P.outward;
		const auto Beach = [&](int32 I) { return I < static_cast<int32>(P.beach.size()) ? static_cast<double>(P.beach[I]) : 0.0; };
		const double Wt = FMath::Max(Beach(Run.Edge), Beach(J));
		const bool bWall = Walled(Run.Poly, Run.Edge);
		int32 Kind = Run.Kind;
		if (bWall && Kind != WallToe) return;  // (a plain seawall; or a wall the town's heuristic put up)
		if (!bWall && Kind == WallToe) Kind = Riprap;
		const bool bBeach = Wt >= 0.45;
		if (bBeach && Kind != Rock && Kind != Rubble) return;  // (no guessing rock onto the game's sand)
		const double Water = Waterline(Wt);
		// The rows across (metres out from the coastline), the step along, how much is kept.
		double From = 0, To = 0, Step = 1, Keep = 1;
		switch (Kind)
		{
		case Riprap: From = FMath::Max(0.3, Water - 7); To = Water + 4; Step = 0.95; Keep = 0.97; break;
		case WallToe: From = 1.0; To = 5.5; Step = 0.95; Keep = 0.97; break;
		case Rock:
		case RockGuess:
			if (bBeach) { From = Water - 2.5; To = Water + 5; Step = 1.3; Keep = 0.8; }
			else { From = FMath::Max(0.8, Water - 5); To = Water + 6; Step = 1.4; Keep = 0.75; }
			break;
		case Rubble: From = Water - 4; To = Water + 5; Step = 1.0; Keep = 0.55; break;
		default: return;
		}
		const double S0 = Run.T0 * L, S1 = Run.T1 * L;
		// Ground height where a spot is, as the shore is drawn.
		const auto HeightAt = [&](double X, double Z, double Fallback) {
			double Dist = 0, Wd = Wt;
			if (!W.CoastInfo(X, Z, 60, Dist, Wd)) return Fallback;
			const double Signed = W.IsLand(X, Z) ? -Dist : Dist;
			return bWall ? (Signed < 0.9 ? 2.5 : WallBed(Signed)) : Ground(Signed, Wd);
		};
		const int64 Key = static_cast<int64>(Run.Poly) * 100000 + Run.Edge;
		// Limestone comes in outcrops along a shore, not scattered evenly: some 24 m
		// stretches have one (on a beach, fewer and shorter), set where along it by chance.
		const bool bOutcrops = Kind == Rock || Kind == RockGuess;
		const double Chance = bBeach ? 0.45 : 0.8, Half0 = bBeach ? 4 : 8, Half1 = bBeach ? 10 : 15;
		const auto InOutcrop = [&](double S) {
			const int64 Seg = FMath::FloorToInt64(S / 24);
			for (int64 G = Seg - 1; G <= Seg + 1; G++)
			{
				uint32 HG = Hash(Key, G, 73);
				if (Next(HG) > Chance) continue;
				const double Mid = (G + Next(HG)) * 24, Half = FMath::Lerp(Half0, Half1, Next(HG));
				if (FMath::Abs(S - Mid) < Half) return true;
			}
			return false;
		};
		for (int64 I = FMath::FloorToInt64(S0 / Step); I * Step < S1; I++)
		{
			const double S = I * Step;
			if (S < S0) continue;
			if (bOutcrops && !InOutcrop(S)) continue;
			for (int32 Row = 0; From + Row * Step <= To; Row++)
			{
				uint32 H = Hash(Key, I * 64 + Row, 71);
				if (Next(H) > Keep) continue;
				const double Out0 = From + (Row + Next(H) * 0.8 - 0.4) * Step;
				const double Along = S + (Next(H) - 0.5) * Step * 0.8;
				const double X = AX + TX * Along + NX * Out0, Z = AZ + TZ * Along + NZ * Out0;
				const double Y = HeightAt(X, Z, bWall ? WallBed(Out0) : Ground(Out0, Wt));
				switch (Kind)
				{
				case Riprap:
				{
					// Quarried stone tipped down the bank, with the city's broken concrete in it.
					const int32 M = Pick(H, {{TEXT("riprap"), 0.6}, {TEXT("boulder"), 0.25}, {TEXT("concrete"), 0.08}, {TEXT("concrete_rubble"), 0.07}});
					Add(Out, M, Tile, X, Y, Z, 1.0 + 0.8 * Next(H), 0.8 + 0.4 * Next(H), 0.25, 0.35, H);
					break;
				}
				case WallToe:
				{
					// Heaped against the wall's foot, highest there.
					const double Heap = FMath::Lerp(0.9, 0.0, FMath::Clamp((Out0 - 1.0) / 4.5, 0.0, 1.0));
					const int32 M = Pick(H, {{TEXT("riprap"), 0.65}, {TEXT("boulder"), 0.2}, {TEXT("concrete"), 0.15}});
					Add(Out, M, Tile, X, Y + Heap, Z, 0.9 + 0.7 * Next(H), 0.7 + 0.4 * Next(H), 0.45, 0.4, H);
					break;
				}
				case Rock:
				case RockGuess:
				{
					// Ironshore: low, jagged limestone shelves at the water's edge, where the sea
					// wets them (on dry sand a slab sinks in to dark slivers), broken boulders
					// above and below them.
					const bool bLedge = Y > -0.8 && Y < 0.3 && Next(H) < 0.4;
					if (bLedge)
					{
						const int32 M = Pick(H, {{TEXT("ledge"), 1.0}});
						Add(Out, M, Tile, X, Y, Z, 2.0 + 2.5 * Next(H), 0.6 + 0.3 * Next(H), 0.15, 0.06, H, 1);
					}
					else
					{
						const int32 M = Pick(H, {{TEXT("boulder"), 0.75}, {TEXT("riprap"), 0.25}});
						Add(Out, M, Tile, X, Y, Z, 0.6 + 1.2 * Next(H) * Next(H), 0.6 + 0.5 * Next(H), 0.3, 0.5, H, 1);
					}
					break;
				}
				case Rubble:
				{
					// Broken coral and shell gravel's larger pieces about the water's edge.
					const int32 M = Pick(H, {{TEXT("boulder"), 0.6}, {TEXT("riprap"), 0.4}});
					Add(Out, M, Tile, X, Y, Z, 0.2 + 0.4 * Next(H), 0.5 + 0.4 * Next(H), 0.35, 0.6, H, 1);
					break;
				}
				default: break;
				}
			}
		}
	}

	/** A breakwater, jetty or groyne: a rubble mound, its crest above the water and its
	 *  sides at 1 in 1.5 down to the sea bed, covered in armour. */
	void MakeStructure(TArray<FRock>& Out, const FIntPoint& Tile, const FStructure& St, const ss::World& W, double MinX, double MinZ, int32 Id) const
	{
		const bool bGroyne = St.Kind == 2, bArea = St.Kind == 3;
		const double Crest = bGroyne ? 0.6 : 1.4, CrestHalf = bGroyne ? 1.0 : 2.0;
		const double Size = bGroyne ? 1.3 : 1.9;
		const double Step = 0.85 * Size;
		const double Reach = CrestHalf + (Crest + 3.5) * 1.5;  // (down to 3.5 m: deeper is hardly seen)
		const double X0 = FMath::Max(MinX, St.Box.Min.X - Reach), X1 = FMath::Min(MinX + kTile, St.Box.Max.X + Reach);
		const double Z0 = FMath::Max(MinZ, St.Box.Min.Y - Reach), Z1 = FMath::Min(MinZ + kTile, St.Box.Max.Y + Reach);
		for (int64 IZ = FMath::FloorToInt64(Z0 / Step); IZ * Step < Z1; IZ++)
			for (int64 IX = FMath::FloorToInt64(X0 / Step); IX * Step < X1; IX++)
			{
				uint32 H = Hash(IX, IZ, 300 + Id);
				const double X = (IX + 0.15 + 0.7 * Next(H)) * Step, Z = (IZ + 0.15 + 0.7 * Next(H)) * Step;
				// How far in from the mound's foot at the water's level (1.5 m across a metre up).
				double In;
				if (bArea)
				{
					const double Edge = DistanceToLine(St.Pts, true, X, Z);
					In = Inside(St.Pts, X, Z) ? Edge : -Edge;
				}
				else
					In = CrestHalf + Crest * 1.5 - DistanceToLine(St.Pts, false, X, Z);
				const double Surface = FMath::Min(Crest, In / 1.5);
				if (Surface < -3.5) continue;
				// The bed under it: the sea's, or on land the ground's (where a jetty runs up the beach).
				double Bed;
				if (W.IsLand(X, Z))
				{
					double Dist = 0, Wd = 0;
					if (!W.CoastInfo(X, Z, 40, Dist, Wd)) continue;
					Bed = Ground(-Dist, Wd);
				}
				else
				{
					double Dist = 0, Wd = 0;
					Bed = W.CoastInfo(X, Z, 40, Dist, Wd) ? Ground(Dist, Wd) : -W.ChartedDepth(X, Z);
				}
				if (Surface < Bed + 0.2) continue;
				int32 M;
				if (St.Material == 2) M = Next(H) < 0.65 ? Pick(H, {{TEXT("armour"), 1.0}}) : Pick(H, {{TEXT("concrete"), 1.0}});
				else if (St.Material == 1) M = Next(H) < 0.3 ? Pick(H, {{TEXT("armour"), 1.0}}) : Pick(H, {{TEXT("concrete"), 0.7}, {TEXT("concrete_rubble"), 0.3}});
				else M = Pick(H, {{TEXT("riprap"), 0.6}, {TEXT("boulder"), 0.4}});
				const bool bArmour = M >= 0 && Kinds[M].Role == TEXT("armour");
				const double Across = bArmour ? Size * (0.9 + 0.2 * Next(H)) : Size * (0.7 + 0.6 * Next(H));
				Add(Out, M, Tile, X, Surface, Z, Across, bArmour ? 1.0 : 0.65 + 0.35 * Next(H), bArmour ? 0.35 : 0.5, bArmour ? UE_PI : 0.45, H);
			}
	}

	/** The mapped hard bottom down to 20 ft. */
	void MakeBottom(TArray<FRock>& Out, const FIntPoint& Tile, const FRockData& D, const ss::World& W, double MinX, double MinZ) const
	{
		const TArray<int32>* List = PatchCells.Find(Tile);
		if (!List) return;
		for (int32 Id : *List)
		{
			const FPatch& P = D.Patches[Id];
			// Spacing, kept, and the rock: 1 pavement (flat ledges, a few boulders), 2 patch reef
			// (heaped boulders), 3 aggregate reef, 4 rubble, 5 scattered coral and rock, 6 ridge.
			static const double Spacing[7] = {0, 8, 2.6, 3.2, 2.0, 11, 6};
			static const double Keeps[7] = {0, 0.6, 0.8, 0.7, 0.6, 0.5, 0.7};
			const double Step = Spacing[FMath::Clamp(P.Kind, 1, 6)], Keep = Keeps[FMath::Clamp(P.Kind, 1, 6)];
			const double X0 = FMath::Max(MinX, P.Box.Min.X), X1 = FMath::Min(MinX + kTile, P.Box.Max.X);
			const double Z0 = FMath::Max(MinZ, P.Box.Min.Y), Z1 = FMath::Min(MinZ + kTile, P.Box.Max.Y);
			for (int64 IZ = FMath::FloorToInt64(Z0 / Step); IZ * Step < Z1; IZ++)
			{
				// The patch's edges across this row, for the inside test along it.
				const double RowZ = (IZ + 0.5) * Step;
				TArray<double, TInlineAllocator<64>> Cross;
				for (const TArray<FVector2D>& R : P.Rings)
					for (int32 I = 0, J = R.Num() - 1; I < R.Num(); J = I++)
						if ((R[I].Y > RowZ) != (R[J].Y > RowZ)) Cross.Add((R[J].X - R[I].X) * (RowZ - R[I].Y) / (R[J].Y - R[I].Y) + R[I].X);
				if (Cross.IsEmpty()) continue;
				Cross.Sort();
				for (int64 IX = FMath::FloorToInt64(X0 / Step); IX * Step < X1; IX++)
				{
					const double CX = (IX + 0.5) * Step;
					int32 Left = 0;
					while (Left < Cross.Num() && Cross[Left] < CX) Left++;
					if (Left % 2 == 0) continue;
					uint32 H = Hash(IX, IZ, 500 + P.Kind);
					if (Next(H) > Keep) continue;
					const double X = CX + (Next(H) - 0.5) * 0.8 * Step, Z = RowZ + (Next(H) - 0.5) * 0.8 * Step;
					if (Cell(X, Z) != Tile) continue;
					// The bed: the shore as drawn within 40 m of the coastline, else the chart's.
					double Dist = 0, Wd = 0, Bed;
					if (W.IsLand(X, Z)) continue;
					Bed = W.CoastInfo(X, Z, 40, Dist, Wd) ? Ground(Dist, Wd) : -W.ChartedDepth(X, Z);
					if (Bed > -0.4 || Bed < -6.1) continue;
					// Nothing standing out of the water: the tops a little under it at least.
					const double Room = -0.3 - Bed;
					int32 M;
					double Across, Up, Sink = 0.3, Tilt = 0.4;
					switch (P.Kind)
					{
					case 1:
					case 6:
						if (Next(H) < 0.7)
						{
							M = Pick(H, {{TEXT("ledge"), 1.0}});
							Across = (P.Kind == 6 ? 2.5 : 3.0) + 4.0 * Next(H);
							Up = 0.12 + 0.18 * Next(H);
							Sink = 0.55;
							Tilt = 0.06;
						}
						else
						{
							M = Pick(H, {{TEXT("boulder"), 1.0}});
							Across = 0.5 + 0.8 * Next(H);
							Up = 0.5 + 0.4 * Next(H);
						}
						break;
					case 2:
					case 3:
						M = Pick(H, {{TEXT("boulder"), 0.7}, {TEXT("riprap"), 0.3}});
						Across = (P.Kind == 2 ? 0.8 : 0.9) + 1.3 * Next(H) * Next(H);
						Up = 0.6 + 0.6 * Next(H);
						break;
					case 4:
						M = Pick(H, {{TEXT("boulder"), 0.5}, {TEXT("riprap"), 0.5}});
						Across = 0.25 + 0.45 * Next(H);
						Up = 0.5 + 0.4 * Next(H);
						Tilt = 0.7;
						break;
					default:
						M = Pick(H, {{TEXT("boulder"), 0.8}, {TEXT("ledge"), 0.2}});
						Across = 0.6 + 1.2 * Next(H);
						Up = 0.5 + 0.5 * Next(H);
						break;
					}
					if (M < 0) continue;
					// Lowered to stay under (if there's less than 15 cm of it left, none).
					const FKind& K = Kinds[M];
					const double Height = K.Size.Z * ScaleFor(M, Across) * Up;
					const double Shown = Height * (1 - Sink);
					if (Shown > Room)
					{
						if (Room < 0.15) continue;
						Up *= Room / Shown;
					}
					Add(Out, M, Tile, X, Bed, Z, Across, Up, Sink, Tilt, H);
				}
			}
		}
	}
};

int32 AShipRocks::EdgeKind(int32 Poly, int32 Edge)
{
	const int32* Kind = Data().EdgeKinds.Find((static_cast<uint64>(Poly) << 32) | static_cast<uint32>(Edge));
	return Kind ? *Kind : 0;
}

AShipRocks::AShipRocks()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AShipRocks::BeginPlay()
{
	Super::BeginPlay();
	// Testing: -ShipRocks=0 none.
	int32 On = 1;
	FParse::Value(FCommandLine::Get(), TEXT("ShipRocks="), On);
	bOn = On != 0;
	if (!bOn) return;

	TArray<uint8> Bytes;
	ss::Json Doc;
	if (!FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Data/rocks.json")) || !ShipData::LoadBytes(TEXT("rocks.json"), Bytes) ||
		!ss::Json::Parse(std::string(reinterpret_cast<const char*>(Bytes.GetData()), Bytes.Num()), Doc))
	{
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM rocks: no rocks (run Tools/unreal/setup.py's rocks step)"));
		bOn = false;
		return;
	}
	const FRockData& D = Data();
	if (D.Runs.IsEmpty() && D.Structures.IsEmpty() && D.Patches.IsEmpty())
	{
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM rocks: no Content/Data/rocks.bin (run Tools/rocks/build.py)"));
		bOn = false;
		return;
	}
	Place = MakeShared<FPlace, ESPMode::ThreadSafe>();
	FPlace& P = *Place;
	P.World = &ShipData::World();
	const ss::Json& Kinds = Doc["kinds"];
	for (size_t I = 0; I < Kinds.Size(); I++)
	{
		const ss::Json& K = Kinds.At(I);
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, UTF8_TO_TCHAR(K["mesh"].Str().c_str()), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Mesh) continue;
		FPlace::FKind Kind;
		Kind.Role = UTF8_TO_TCHAR(K["role"].Str().c_str());
		const ss::Json& Sc = K["scale"];
		Kind.Scale = Sc.Size() == 3 ? FVector(Sc.At(0).Num(1), Sc.At(1).Num(1), Sc.At(2).Num(1)) : FVector(Sc.Num(1));
		const ss::Json& Pv = K["pivot"];
		Kind.Pivot = FVector(Pv.At(0).Num(), Pv.At(1).Num(), Pv.At(2).Num());
		const ss::Json& Sz = K["size"];
		Kind.Size = FVector(Sz.At(0).Num(), Sz.At(1).Num(), Sz.At(2).Num());
		P.Roles.FindOrAdd(Kind.Role).Add(P.Kinds.Add(Kind));
		Meshes.Add(Mesh);
	}
	if (P.Kinds.IsEmpty())
	{
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM rocks: no models (run Tools/unreal/setup.py's rocks step)"));
		bOn = false;
		return;
	}
	for (TActorIterator<AShipWorld> It(GetWorld()); It; ++It) P.Walls = It->GetWalls();

	// Which tiles each reaches into.
	const ss::World& W = *P.World;
	double GuessRock = 0, GuessBeach = 0;
	const bool bLogRuns = FParse::Param(FCommandLine::Get(), TEXT("ShipRocksLog"));
	for (int32 I = 0; I < D.Runs.Num(); I++)
	{
		const FRun& R = D.Runs[I];
		if (!W.coast.size() || R.Poly >= static_cast<int32>(W.coast.size())) continue;
		const ss::CoastPoly& C = W.coast[R.Poly];
		const int32 N = static_cast<int32>(C.pts.size() / 2);
		if (R.Edge >= N) continue;
		const int32 J = (R.Edge + 1) % N;
		const FVector2D A(C.pts[2 * R.Edge], C.pts[2 * R.Edge + 1]), B(C.pts[2 * J], C.pts[2 * J + 1]);
		const double L = FVector2D::Distance(A, B);
		if (R.Kind == 9)  // (how much of the guessed rock the game draws as a beach: none laid there)
		{
			const auto Wt = [&](int32 K) { return K < static_cast<int32>(C.beach.size()) ? C.beach[K] : 0.f; };
			const double Len = (R.T1 - R.T0) * L;
			(FMath::Max(Wt(R.Edge), Wt(J)) >= 0.45f ? GuessBeach : GuessRock) += Len;
			if (bLogRuns && FMath::Max(Wt(R.Edge), Wt(J)) < 0.45f && Len > 3000)
				UE_LOG(LogTemp, Display, TEXT("SHIPSIM rocks: guessed rock shore %.0f m at %.0f,%.0f"), Len, FMath::Lerp(A.X, B.X, 0.5 * (R.T0 + R.T1)), FMath::Lerp(A.Y, B.Y, 0.5 * (R.T0 + R.T1)));
		}
		const int32 Steps = FMath::Max(1, FMath::CeilToInt32((R.T1 - R.T0) * L / 50));
		for (int32 K = 0; K <= Steps; K++)
		{
			const FVector2D Q = FMath::Lerp(A, B, FMath::Lerp(static_cast<double>(R.T0), static_cast<double>(R.T1), static_cast<double>(K) / Steps));
			P.Index(P.RunCells, FBox2D(Q, Q), 20, I);
		}
	}
	for (TPair<FIntPoint, TArray<int32>>& C : P.RunCells)
	{
		C.Value.Sort();
		C.Value.SetNum(Algo::Unique(C.Value));
	}
	for (int32 I = 0; I < D.Structures.Num(); I++) P.Index(P.StructureCells, D.Structures[I].Box, 20, I);
	for (int32 I = 0; I < D.Patches.Num(); I++) P.Index(P.PatchCells, D.Patches[I].Box, 0, I);
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM rocks: %d models; %d stretches of shore, %d breakwaters and groynes, %d patches of hard bottom; guessed rock %.0f km (%.0f km more on the game's beaches, left bare)"),
		P.Kinds.Num(), D.Runs.Num(), D.Structures.Num(), D.Patches.Num(), GuessRock / 1000, GuessBeach / 1000);
}

void AShipRocks::EndPlay(const EEndPlayReason::Type Reason)
{
	for (TPair<FIntVector, TFuture<TArray<FRock>>>& Job : Pending) Job.Value.Wait();
	Pending.Reset();
	Super::EndPlay(Reason);
}

void AShipRocks::Show(double CameraX, double CameraZ)
{
	Wet.Reset();
	if (!bOn || !Place) return;
	const FPlace& P = *Place;
	const auto Far = [&](const FIntVector& T) {
		return FMath::Sqrt(FMath::Square((T.X + 0.5) * kTile - CameraX) + FMath::Square((T.Y + 0.5) * kTile - CameraZ));
	};

	for (auto It = Pending.CreateIterator(); It; ++It)
	{
		if (!It.Value().IsReady()) continue;
		const FIntVector Tile = It.Key();
		TArray<FRock> Rocks = It.Value().Get();
		It.RemoveCurrent();
		// Testing: -ShipRocksLog lists each tile laid.
		static const bool bLog = FParse::Param(FCommandLine::Get(), TEXT("ShipRocksLog"));
		if (bLog) UE_LOG(LogTemp, Display, TEXT("SHIPSIM rocks: tile %d,%d layer %d: %d rocks"), Tile.X, Tile.Y, Tile.Z, Rocks.Num());
		if (Far(Tile) > kDrop[Tile.Z]) continue;
		// By model, and by whether in the water (seen through it) and all under it (no shadow).
		TMap<int32, TArray<FTransform>> ByKind;
		for (const FRock& R : Rocks)
		{
			const FPlace::FKind& K = P.Kinds[R.Kind];
			const FQuat Q = FQuat(FVector::UpVector, R.Yaw) * FQuat(FVector::ForwardVector, R.TiltA) * FQuat(FVector::RightVector, R.TiltB);
			const FVector S = K.Scale * FVector(R.Across, R.Across, FMath::Abs(R.Up));
			const FVector Foot = ShipData::ToUE(R.X, R.Y, R.Z) - Q.RotateVector(K.Pivot * S);
			// 0 dry, 1 in the water standing out of it, 2 all under it, 3 in it and barely out
			// (its shadow would fall on the water, which is drawn opaque: none).
			const double Top = R.Y + K.Size.Z * FMath::Abs(R.Up);
			const int32 State = R.Up < 0 ? 2 : !R.bUnder ? 0 : Top > 0.4 ? 1 : 3;
			ByKind.FindOrAdd((R.Kind * 4 + State) * 2 + (State != 2 ? R.Tint : 0)).Add(FTransform(Q, Foot, S));
		}
		TArray<UInstancedStaticMeshComponent*>& Made = Tiles.FindOrAdd(Tile);
		for (TPair<int32, TArray<FTransform>>& Group : ByKind)
		{
			const int32 K = Group.Key / 8, State = Group.Key / 2 % 4, Tint = Group.Key % 2;
			UInstancedStaticMeshComponent* Part = Meshes[K]->IsNaniteEnabled()
				? NewObject<UInstancedStaticMeshComponent>(this, NAME_None, RF_Transient)
				: NewObject<UHierarchicalInstancedStaticMeshComponent>(this, NAME_None, RF_Transient);
			Part->SetStaticMesh(Meshes[K]);
			Part->SetupAttachment(RootComponent);
			Part->SetRelativeLocation(ShipData::ToUE((Tile.X + 0.5) * kTile, 0, (Tile.Y + 0.5) * kTile));
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCanEverAffectNavigation(false);
			Part->bAffectDistanceFieldLighting = false;
			Part->SetCullDistances(0, static_cast<int32>(kDrop[Tile.Z] * 100));
			// (Shadows: set by distance below.) All under the water: only in the picture of
			// what's under it (Game/ShipUnderwater); the opaque sea hides it from the view.
			Part->SetCastShadow(false);
			Part->ComponentTags.Add(State ? FName(TEXT("Wet")) : NAME_None);
			if (State == 2) Part->bVisibleInSceneCaptureOnly = true;
			if (State >= 2) Part->ComponentTags.Add(TEXT("NoShadow"));
			// (Tint: Tools/unreal/setup.py's M_RockScan.) All under the water: grown over with
			// algae and coral, olive-brown, as the
			// Keys' reefs are (bare, the pale scans read as sand through the water). Out of
			// it on a limestone shore: the pale grey-cream of the Keys' and Bahamas' rock
			// (the scans are darker stones).
			if (State == 2 || Tint)
			{
				const int32 Slots = Meshes[K]->GetStaticMaterials().Num();
				const int32 Look = K * 2 + (State == 2 ? 0 : 1);
				if (!UnderFirst.Contains(Look))
				{
					UnderFirst.Add(Look, UnderMaterials.Num());
					for (int32 Slot = 0; Slot < Slots; Slot++)
					{
						UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Meshes[K]->GetMaterial(Slot), this);
						Mat->SetVectorParameterValue(TEXT("Tint"), State == 2 ? FLinearColor(0.72f, 0.7f, 0.5f, 1.f) : FLinearColor(1.1f, 1.08f, 1.0f, 1.f));
						UnderMaterials.Add(Mat);
					}
				}
				for (int32 Slot = 0; Slot < Slots; Slot++) Part->SetMaterial(Slot, UnderMaterials[UnderFirst[Look] + Slot]);
			}
			Part->RegisterComponent();
			Part->AddInstances(Group.Value, false, false, false);
			Made.Add(Part);
			Parts.Add(Part);
		}
	}

	for (auto It = Tiles.CreateIterator(); It; ++It)
	{
		if (Far(It.Key()) <= kDrop[It.Key().Z])
		{
			// Shadows near only (with a little slack so they don't flicker at the edge).
			const double D = Far(It.Key());
			for (UInstancedStaticMeshComponent* Part : It.Value())
			{
				const bool bWas = Part->CastShadow;
				const bool bWant = !Part->ComponentHasTag(TEXT("NoShadow")) && D < (bWas ? kShadowNear + 60 : kShadowNear);
				if (bWant != bWas) Part->SetCastShadow(bWant);
			}
			// The ones in the water near enough to be seen through it (testing: -ShipRocksUnder=0 none).
			static const bool bUnder = [] { int32 U = 1; FParse::Value(FCommandLine::Get(), TEXT("ShipRocksUnder="), U); return U != 0; }();
			if (bUnder && Far(It.Key()) < kWetNear)
				for (UInstancedStaticMeshComponent* Part : It.Value())
					if (Part->ComponentHasTag(TEXT("Wet"))) Wet.Add(Part);
			continue;
		}
		for (UInstancedStaticMeshComponent* Part : It.Value())
		{
			Parts.RemoveSingleSwap(Part);
			Part->DestroyComponent();
		}
		It.RemoveCurrent();
	}

	TArray<TPair<double, FIntVector>> Want;
	for (int32 Layer = 0; Layer < 2; Layer++)
	{
		const FIntPoint Here = FPlace::Cell(CameraX, CameraZ);
		const int32 Reach = FMath::CeilToInt32(kRadius[Layer] / kTile) + 1;
		for (int32 X = Here.X - Reach; X <= Here.X + Reach; X++)
			for (int32 Z = Here.Y - Reach; Z <= Here.Y + Reach; Z++)
			{
				const FIntVector T(X, Z, Layer);
				const double D = Far(T);
				// (Tiles with nothing to lay are skipped outright.)
				const FIntPoint C(X, Z);
				if (Layer == 0 ? !P.RunCells.Contains(C) && !P.StructureCells.Contains(C) : !P.PatchCells.Contains(C)) continue;
				if (D <= kRadius[Layer] && !Tiles.Contains(T) && !Pending.Contains(T)) Want.Add({D, T});
			}
	}
	Want.Sort([](const TPair<double, FIntVector>& A, const TPair<double, FIntVector>& B) { return A.Key < B.Key; });
	for (const TPair<double, FIntVector>& T : Want)
	{
		if (Pending.Num() >= kBusy) break;
		TSharedPtr<FPlace, ESPMode::ThreadSafe> Shared = Place;
		const FIntVector Tile = T.Value;
		Tiles.Add(Tile);
		Pending.Add(Tile, Async(EAsyncExecution::ThreadPool, [Shared, Tile] { return Shared->Make(Tile.X, Tile.Y, Tile.Z); }));
	}
}
