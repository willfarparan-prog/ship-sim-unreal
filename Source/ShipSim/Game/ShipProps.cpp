#include "ShipProps.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"

#include "ShipLandmarks.h"

#include "ShipData.h"
#include "ShipWorld.h"
#include "Roads.h"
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

#include <memory>
#include <string>

namespace
{
constexpr double kTile = 500;     // metres a side
constexpr double kRadius = 1100;  // tiles whose centre is this near the camera are furnished
constexpr double kDrop = 1500;    // and cleared beyond this
constexpr int32 kBusy = 4;        // tiles being worked out at once
constexpr double kAsphalt = ss::roads::kLand + ss::roads::kLift;  // a road's height
constexpr double kWalk = kAsphalt + ss::roads::kKerb - ss::roads::kKerbFall;  // a sidewalk's, up the kerb (its lowest)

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
/** The ground's height (m) D metres off the coastline (inland: below 0), as the
 *  shore mesh has it (the same as Game/ShipPlants). */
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
/** Unreal's yaw for a way across the map (sim x, z). */
double YawOf(double DX, double DZ)
{
	const FVector U = ShipData::DirToUE(ss::Vec3(DX, 0, DZ));
	return FMath::Atan2(U.Y, U.X);
}
/** Where a point of a model (its own x, y; metres) is from its foot across the map
 *  (sim x, z), turned by Yaw. */
FVector2D Turned(double MX, double MY, double Yaw)
{
	const double S = FMath::Sin(Yaw), C = FMath::Cos(Yaw);
	return FVector2D(MX * S + MY * C, -MX * C + MY * S);
}
} // namespace

// What furnishing a tile needs, read-only once made, so tiles can be worked out
// on other threads.
struct AShipProps::FPlace
{
	struct FKind
	{
		FString Role, Name;
		FVector Scale = FVector::OneVector;  // (one per axis for a stretched one)
		FVector Pivot = FVector::ZeroVector;  // cm, the model's own axes, at its own size
		FVector Size = FVector::ZeroVector;   // m, at its real size
		FVector2D Reach = FVector2D::ZeroVector;  // m: from its foot to its middle (a lamp's arm)
		FVector2D Arm = FVector2D::ZeroVector;    // a power pole's top crossarm: the way it runs (its own x, y),
		double ArmFrom = 0, ArmTo = 0, ArmUp = 0, Top = 0;  // where its ends are, how high it is, the pole's top (m)
	};
	struct FBlock
	{
		double X, Z, HW, HD, C, S;
	};
	struct FSite
	{
		double X, Z, Out, Waterline;
		double DockFrom = 0, DockLength = 0, DockWidth = 0, Deck = -100;  // its dock, if any (m)
	};

	const ss::World* World = nullptr;
	std::shared_ptr<const ss::RoadSet> Roads;
	std::shared_ptr<const ss::roads::Fitted> Fit;
	std::shared_ptr<const ss::PavedSet> Paved;
	std::shared_ptr<const ss::roads::Fitted> PavedFit;
	TArray<FKind> Kinds;
	TMap<FString, TArray<int32>> Roles;
	TArray<TArray<double>> Along;                 // each road: metres along it at each point
	TArray<TArray<FVector2D>> Junctions;          // each road: where along it others meet it, and their half width
	TMap<FIntPoint, TArray<FIntPoint>> RoadAt;    // each tile: (road, point) of the stretches crossing it
	TMap<FIntPoint, TArray<FIntPoint>> CrossAt;   // each tile: (road, point) of the junctions in it
	TMap<FIntPoint, TArray<int32>> Shore;         // each tile: the coastline segments crossing it
	TArray<double> ShoreAlong;                    // each segment: metres along its island's coast at its start
	TArray<FBlock> Blocks;
	TMap<FIntPoint, TArray<int32>> BlockAt;       // the buildings round each 50 m cell
	TMap<FIntPoint, TArray<int32>> BlocksIn;      // each tile: the buildings whose middle is in it
	TArray<FSite> Sites;
	TMap<FIntPoint, TArray<int32>> LotsIn;        // each tile: the parking lots whose first corner is in it
	TMap<FIntPoint, TArray<FProp>> StreetIn;      // each tile: the mapped street lights, power poles, wires and
	                                              // bus shelters (x, z across the map, not from the tile)
	TSet<FIntPoint> LampsMapped;                  // the 100 m cells near a mapped street light
	TMap<FIntPoint, TArray<FVector2D>> SignalsAt; // the mapped traffic signals, by 50 m cell
	int32 WireKind = -1;

	/** A mapped traffic signal within R (m) of (x, z). */
	bool SignalNear(double X, double Z, double R) const
	{
		const FIntPoint C = Cell(X, Z, 50);
		for (int32 I = -1; I <= 1; I++)
			for (int32 J = -1; J <= 1; J++)
				if (const TArray<FVector2D>* At = SignalsAt.Find(FIntPoint(C.X + I, C.Y + J)))
					for (const FVector2D& S : *At)
						if (FVector2D::DistSquared(S, FVector2D(X, Z)) < R * R) return true;
		return false;
	}
	/** Where the street lights, power poles and bus stops OpenStreetMap has go (street.bin). */
	void PlaceStreet(const TArray<uint8>& Bytes);

	static FIntPoint Cell(double X, double Z, double Size)
	{
		return FIntPoint(FMath::FloorToInt32(X / Size), FMath::FloorToInt32(Z / Size));
	}
	/** Inside a building (or a marina's shed), or within Margin of one. */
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
	/** How many buildings are about R (m) round (x, z), counted by 50 m cell. */
	int32 Town(double X, double Z, double R) const
	{
		const int32 N = FMath::CeilToInt32(R / 50);
		const FIntPoint C = Cell(X, Z, 50);
		int32 Count = 0;
		for (int32 I = -N; I <= N; I++)
			for (int32 J = -N; J <= N; J++)
				if (BlockAt.Contains(FIntPoint(C.X + I, C.Y + J))) Count++;
		return Count;
	}
	/** One of the models for a role, picked by H (-1: none). */
	int32 Pick(const TCHAR* Role, uint32 H) const
	{
		const TArray<int32>* K = Roles.Find(Role);
		return K && K->Num() ? (*K)[H % K->Num()] : -1;
	}
	/** Whether a point along road R (metres S) is within Margin of where another road meets it. */
	bool NearCross(int32 R, double S, double Margin) const
	{
		for (const FVector2D& J : Junctions[R])
			if (FMath::Abs(S - J.X) < J.Y + Margin) return true;
		return false;
	}
	/** Where road R is S metres along it: the point and the way it runs. */
	bool At(int32 R, double S, double& X, double& Z, double& TX, double& TZ) const
	{
		const ss::RoadSet::Road& Road = Roads->roads[R];
		const TArray<double>& A = Along[R];
		if (S < 0 || S > A.Last()) return false;
		int32 I = 0;
		while (I + 2 < A.Num() && A[I + 1] < S) I++;
		const int32 P = Road.first + I;
		const double L = FMath::Max(A[I + 1] - A[I], 1e-6), T = (S - A[I]) / L;
		TX = (Fit->x[P + 1] - Fit->x[P]) / L;
		TZ = (Fit->z[P + 1] - Fit->z[P]) / L;
		X = Fit->x[P] + (Fit->x[P + 1] - Fit->x[P]) * T;
		Z = Fit->z[P] + (Fit->z[P + 1] - Fit->z[P]) * T;
		return true;
	}
	/** The roads the props go along: on land (no bridges or causeways). */
	bool Furnished(const ss::RoadSet::Road& Road) const
	{
		return !(Road.flags & (ss::RoadSet::Bridge | ss::RoadSet::Causeway));
	}
	bool OnLand(int32 P) const
	{
		return Fit->fit[P] == ss::roads::Fit::Land || Fit->fit[P] == ss::roads::Fit::Shifted;
	}
	TArray<FProp> Make(int32 TileX, int32 TileZ) const;
};

// One tile's things.
TArray<AShipProps::FProp> AShipProps::FPlace::Make(int32 TileX, int32 TileZ) const
{
	TArray<FProp> Out;
	const ss::World& W = *World;
	const FIntPoint Tile(TileX, TileZ);
	const double CX = (TileX + 0.5) * kTile, CZ = (TileZ + 0.5) * kTile;
	const auto Mine = [&](double X, double Z) { return Cell(X, Z, kTile) == Tile; };
	// The small stuff scattered about by rule. A real place modelled (Tools/landmarks) brings
	// its own, so none goes on its lot; its street lights, signals, signs and hydrants stay.
	static const TSet<FString> Clutter = {TEXT("bin_street"), TEXT("bin_beach"), TEXT("newsbox"), TEXT("bikerack"), TEXT("bollard"),
		TEXT("planter"), TEXT("bistro"), TEXT("aframe"), TEXT("cabinet"), TEXT("dumpster"), TEXT("wheelstop"), TEXT("grass"), TEXT("leaves"), TEXT("plant")};
	// A model's foot at (x, y, z), turned by Yaw.
	const auto Add = [&](int32 K, double X, double Y, double Z, double Yaw, double Scale = 1) {
		if (K < 0) return;
		if (Clutter.Contains(Kinds[K].Role) && ShipLandmarks::Covers(X, Z, 1, 1)) return;
		Out.Add({static_cast<uint16>(K), static_cast<float>(X - CX), static_cast<float>(Y), static_cast<float>(Z - CZ),
				 static_cast<float>(Yaw), static_cast<float>(Scale)});
	};
	// Turned so that its arm (the way it reaches from its foot) points along (DX, DZ).
	const auto Facing = [&](int32 K, double DX, double DZ) {
		const FVector2D& R = Kinds[K].Reach;
		const double Own = R.SizeSquared() > 0.01 ? FMath::Atan2(R.Y, R.X) : 0;
		return YawOf(DX, DZ) - Own;
	};
	// Turned so that its longer side runs along (DX, DZ).
	const auto Lengthwise = [&](int32 K, double DX, double DZ) {
		return YawOf(DX, DZ) - (Kinds[K].Size.X >= Kinds[K].Size.Y ? 0 : UE_HALF_PI);
	};
	// The road surfaces in and round this tile, by 25 m cell, so nothing stands in a roadway
	// (a slip road or another road's mouth over the kerb of the one being furnished).
	TMap<FIntPoint, TArray<FIntPoint>> Surface;
	if (Roads && Fit)
		for (int32 NX = -1; NX <= 1; NX++)
			for (int32 NZ = -1; NZ <= 1; NZ++)
				if (const TArray<FIntPoint>* Near = RoadAt.Find(FIntPoint(TileX + NX, TileZ + NZ)))
					for (const FIntPoint& RP : *Near)
					{
						const int32 Q = Roads->roads[RP.X].first + RP.Y;
						const double H = Roads->roads[RP.X].half + 1;
						const double X0 = FMath::Min(Fit->x[Q], Fit->x[Q + 1]) - H, X1 = FMath::Max(Fit->x[Q], Fit->x[Q + 1]) + H;
						const double Z0 = FMath::Min(Fit->z[Q], Fit->z[Q + 1]) - H, Z1 = FMath::Max(Fit->z[Q], Fit->z[Q + 1]) + H;
						if (X1 < TileX * kTile - 30 || X0 > (TileX + 1) * kTile + 30 || Z1 < TileZ * kTile - 30 || Z0 > (TileZ + 1) * kTile + 30) continue;
						const FIntPoint A = Cell(X0, Z0, 25), B = Cell(X1, Z1, 25);
						for (int32 X = A.X; X <= B.X; X++)
							for (int32 Z = A.Y; Z <= B.Y; Z++) Surface.FindOrAdd(FIntPoint(X, Z)).AddUnique(RP);
					}
	const auto OnRoad = [&](double X, double Z, double Margin, int32 Skip = -1) {
		const TArray<FIntPoint>* Near = Surface.Find(Cell(X, Z, 25));
		if (!Near) return false;
		for (const FIntPoint& RP : *Near)
		{
			if (RP.X == Skip) continue;
			const int32 Q = Roads->roads[RP.X].first + RP.Y;
			const FVector2D A(Fit->x[Q], Fit->z[Q]), E = FVector2D(Fit->x[Q + 1], Fit->z[Q + 1]) - A;
			const double T = FMath::Clamp(FVector2D::DotProduct(FVector2D(X, Z) - A, E) / FMath::Max(E.SizeSquared(), 1e-9), 0.0, 1.0);
			if (FVector2D::Distance(A + E * T, FVector2D(X, Z)) < Roads->roads[RP.X].half + Margin) return true;
		}
		return false;
	};
	// Free ground for a thing: on land, out of the buildings and the roadways.
	const auto Free = [&](double X, double Z, double Margin) { return W.IsLand(X, Z) && !Built(X, Z, Margin) && !OnRoad(X, Z, 0.25); };

	// --- What OpenStreetMap has here: street lights, power poles and their wires, bus shelters ---
	if (const TArray<FProp>* Mapped = StreetIn.Find(Tile))
		for (FProp Prop : *Mapped)
		{
			Prop.X -= static_cast<float>(CX);
			Prop.Z -= static_cast<float>(CZ);
			Out.Add(Prop);
		}
	// Turned so that its broad face looks along (DX, DZ) (a sign).
	const auto FaceTo = [&](int32 K, double DX, double DZ) {
		return YawOf(DX, DZ) - (Kinds[K].Size.X <= Kinds[K].Size.Y ? 0 : UE_HALF_PI);
	};

	// --- Along the roads ---
	if (Roads && Fit)
		if (const TArray<FIntPoint>* Stretches = RoadAt.Find(Tile))
			for (const FIntPoint& RP : *Stretches)
			{
				const int32 R = RP.X, I = RP.Y;
				const ss::RoadSet::Road& Road = Roads->roads[R];
				const int32 P = Road.first + I;
				const double S0 = Along[R][I], S1 = Along[R][I + 1], L = S1 - S0;
				if (L < 0.1) continue;
				const double X0 = Fit->x[P], Z0 = Fit->z[P];
				const double DX = (Fit->x[P + 1] - X0) / L, DZ = (Fit->z[P + 1] - Z0) / L;
				const double RX = -DZ, RZ = DX;  // right of the way of travel
				const bool Motorway = Road.kind == ss::RoadSet::Motorway;
				const bool Main = Road.kind <= ss::RoadSet::Tertiary;
				const bool Street = Road.kind == ss::RoadSet::Street;
				const double Half = Road.half;
				// Every Spacing metres along the road (from Phase), in this tile: F(s, x, z, k).
				const auto Each = [&](double Spacing, double Phase, auto&& F) {
					for (int64 K = static_cast<int64>(FMath::CeilToDouble((S0 - Phase) / Spacing));; K++)
					{
						const double S = K * Spacing + Phase;
						if (S >= S1) break;
						if (S < S0) continue;
						const double X = X0 + DX * (S - S0), Z = Z0 + DZ * (S - S0);
						if (Mine(X, Z)) F(S, X, Z, K);
					}
				};
				// The point D metres out from the middle on a side (0 left, 1 right).
				const auto Offset = [&](double X, double Z, int32 Side, double D, double& OX, double& OZ) {
					const double Sign = Side ? 1 : -1;
					OX = X + RX * Sign * D;
					OZ = Z + RZ * Sign * D;
				};
				// Where a lamp or a pole stands: in the verge if there is one, else at the kerb, else on the shoulder.
				const auto Kerbside = [&](int32 Side) {
					if (Road.Side(Side) <= 0) return Half + 1.2;
					return Half + (Road.verge[Side] >= 1.2 ? Road.verge[Side] * 0.5 : 0.45);
				};

				// Manholes in the lanes; cracks and patches here and there on the asphalt.
				Each(70, 11, [&](double S, double X, double Z, int64 K) {
					if (NearCross(R, S, 1)) return;
					double OX, OZ;
					Offset(X, Z, K & 1, Half * 0.45, OX, OZ);
					uint32 H = Hash(R, K, 10);
					if (W.IsLand(OX, OZ)) Add(Pick(TEXT("manhole"), H), OX, kAsphalt + 0.008, OZ, Next(H) * UE_TWO_PI);
				});
				Each(19, 7, [&](double S, double X, double Z, int64 K) {
					uint32 H = Hash(R, K, 11);
					if (Next(H) > 0.35) return;
					double OX, OZ;
					Offset(X, Z, 1, (Next(H) * 2 - 1) * FMath::Max(Half - 0.8, 0.0), OX, OZ);
					const int32 Kind = Pick(TEXT("decal"), H);
					const double Sc = 0.8 + 0.5 * Next(H);
					// (sunk to a centimetre proud of the asphalt: a patch has some thickness)
					if (Kind >= 0 && W.IsLand(OX, OZ)) Add(Kind, OX, kAsphalt + 0.012 - Kinds[Kind].Size.Z * Sc, OZ, Next(H) * UE_TWO_PI, Sc);
				});
				if (Road.kind == ss::RoadSet::Link) continue;  // a slip road: its main road's lights do

				// A dead end at the water: barriers across the end of the road.
				for (const int32 End : {0, 1})
				{
					if ((End == 0 && I != 0) || (End == 1 && I != Road.count - 2)) continue;
					const int32 Q = End ? P + 1 : P;
					double D = 100, Wt = 0;
					if (Roads->junction[Q] > 0 || !Mine(Fit->x[Q], Fit->z[Q]) || !W.CoastInfo(Fit->x[Q], Fit->z[Q], 40, D, Wt) || D > 30) continue;
					// (a street mapped in pieces runs on into the next: not an end)
					const double Past = End ? 3.0 : -3.0;
					if (OnRoad(Fit->x[Q] + DX * Past, Fit->z[Q] + DZ * Past, 0.5, R) || OnRoad(Fit->x[Q], Fit->z[Q], 0.5, R)) continue;
					const int32 Kind = Pick(TEXT("barrier"), Hash(R, End, 4));
					if (Kind < 0) continue;
					const double Long = FMath::Max(Kinds[Kind].Size.X, Kinds[Kind].Size.Y) + 0.3;
					const double Back = End ? -1.0 : 1.0;  // a metre back onto the road
					const double BX = Fit->x[Q] + DX * Back, BZ = Fit->z[Q] + DZ * Back;
					for (double T = -Half + Long / 2; T <= Half - Long / 2 + 0.01; T += Long)
						if (W.IsLand(BX + RX * T, BZ + RZ * T)) Add(Kind, BX + RX * T, kAsphalt, BZ + RZ * T, Lengthwise(Kind, RX, RZ));
				}

				// Street lights where the map has none: main roads both sides, staggered;
				// motorways on the right, far apart; streets one side. (The power poles
				// are only where the map has them, along their lines: PlaceStreet.)
				const auto Lamp = [&](const TCHAR* Role, int32 Side, double S, double X, double Z, int64 K) {
					if (NearCross(R, S, 4)) return;
					double OX, OZ;
					Offset(X, Z, Side, Kerbside(Side), OX, OZ);
					if (LampsMapped.Contains(Cell(OX, OZ, 100)) || !Free(OX, OZ, 0.5)) return;
					const int32 Kind = Pick(Role, Hash(R, Road.kind, 3));  // one kind along a road
					const double Sign = Side ? -1 : 1;  // toward the road
					Add(Kind, OX, kWalk, OZ, Facing(Kind, RX * Sign, RZ * Sign));
				};
				if (Motorway)
					Each(60, 0, [&](double S, double X, double Z, int64 K) { Lamp(TEXT("light_main"), 1, S, X, Z, K); });
				else if (!Street)
				{
					Each(72, 0, [&](double S, double X, double Z, int64 K) { Lamp(TEXT("light_main"), 1, S, X, Z, K); });
					Each(72, 36, [&](double S, double X, double Z, int64 K) { Lamp(TEXT("light_main"), 0, S, X, Z, K); });
				}
				else
				{
					const int32 LampSide = Hash(R, 0, 5) & 1;
					Each(44, 0, [&](double S, double X, double Z, int64 K) { Lamp(TEXT("light_street"), LampSide, S, X, Z, K); });
				}
				if (Motorway) continue;

				// Fire hydrants at the kerb, cabinets at the back of the sidewalk.
				Each(105, 37, [&](double S, double X, double Z, int64 K) {
					if (NearCross(R, S, 2)) return;
					double OX, OZ;
					Offset(X, Z, K & 1, Half + (Road.Side(K & 1) > 0 ? 0.6 : 1.0), OX, OZ);
					uint32 H = Hash(R, K, 7);
					if (Free(OX, OZ, 0.5)) Add(Pick(TEXT("hydrant"), Hash(R, 0, 8)), OX, kWalk, OZ, Next(H) * UE_TWO_PI);
				});
				Each(240, 121, [&](double S, double X, double Z, int64 K) {
					if (NearCross(R, S, 3)) return;
					const int32 Side = (K + 1) & 1;
					double OX, OZ;
					Offset(X, Z, Side, Half + FMath::Max(Road.Side(Side) - 0.5, 1.5), OX, OZ);
					const int32 Kind = Pick(TEXT("cabinet"), Hash(R, K, 9));
					if (Free(OX, OZ, 0.8)) Add(Kind, OX, kWalk, OZ, Lengthwise(Kind, DX, DZ));
				});
				// In town, on the sidewalks: bins, newspaper boxes, bike racks, bollards,
				// planters, and by the shops cafe tables and menu boards.
				for (int32 Side = 0; Side < 2; Side++)
				{
					if (Road.Side(Side) < 1.8) continue;
					Each(16, 5 + Side * 8, [&](double S, double X, double Z, int64 K) {
						if (NearCross(R, S, 3)) return;
						uint32 H = Hash(R * 2 + Side, K, 14);
						if (Next(H) > 0.55) return;
						if (Town(X, Z, 60) < 4) return;
						const double What = Next(H);
						const TCHAR* Role = What < 0.28 ? TEXT("bin_street") : What < 0.38 ? TEXT("newsbox") : What < 0.52 ? TEXT("bikerack")
							: What < 0.66 ? TEXT("bollard") : What < 0.80 ? TEXT("planter") : What < 0.92 ? TEXT("bistro") : TEXT("aframe");
						const bool Back = What >= 0.80;  // by the shop fronts
						double OX, OZ;
						Offset(X, Z, Side, Half + Road.verge[Side] + (Back ? Road.walk[Side] - 0.7 : 0.5), OX, OZ);
						if (!Free(OX, OZ, 0.3)) return;
						const int32 Kind = Pick(Role, H);
						Add(Kind, OX, kWalk, OZ, Back ? Next(H) * UE_TWO_PI : Lengthwise(Kind, DX, DZ));
					});
				}
				// Dumpsters out the back in town; weeds along the kerb; dry leaves.
				Each(150, 61, [&](double S, double X, double Z, int64 K) {
					if (!Street || Town(X, Z, 60) < 3) return;
					double OX, OZ;
					Offset(X, Z, K & 1, Half + Road.Side(K & 1) + 1.6, OX, OZ);
					const int32 Kind = Pick(TEXT("dumpster"), 0);
					if (Free(OX, OZ, 0.4)) Add(Kind, OX, ss::roads::kLand, OZ, Lengthwise(Kind, DX, DZ));
				});
				Each(9, 3, [&](double S, double X, double Z, int64 K) {
					uint32 H = Hash(R, K, 15);
					if (Next(H) > (Town(X, Z, 40) ? 0.15 : 0.45)) return;
					double OX, OZ;
					Offset(X, Z, K & 1, Half + 0.25, OX, OZ);
					if (Free(OX, OZ, 0.3)) Add(Pick(TEXT("grass"), H), OX, kWalk - 0.03, OZ, Next(H) * UE_TWO_PI, 0.6 + 0.6 * Next(H));
				});
				Each(57, 21, [&](double S, double X, double Z, int64 K) {
					uint32 H = Hash(R, K, 16);
					if (Next(H) > 0.4 || Road.Side(K & 1) < 1) return;
					double OX, OZ;
					Offset(X, Z, K & 1, Half + Road.Side(K & 1) * Next(H), OX, OZ);
					if (Free(OX, OZ, 0.3)) Add(Pick(TEXT("leaves"), H), OX, kWalk - 0.02, OZ, Next(H) * UE_TWO_PI, 0.6 + 0.4 * Next(H));
				});
			}

	// --- At the junctions: signals where the map has them, facing the traffic coming
	// up to them; signs at the side streets. ---
	if (Roads && Fit)
		if (const TArray<FIntPoint>* Crosses = CrossAt.Find(Tile))
			for (const FIntPoint& RP : *Crosses)
			{
				const int32 R = RP.X, I = RP.Y;
				const ss::RoadSet::Road& Road = Roads->roads[R];
				const double SJ = Along[R][I], Other = Roads->junction[Road.first + I];
				const bool Main = Road.kind <= ss::RoadSet::Tertiary && Road.kind != ss::RoadSet::Motorway;
				const bool Signals = Road.kind != ss::RoadSet::Motorway && SignalNear(Fit->x[Road.first + I], Fit->z[Road.first + I], 30);
				uint32 H = Hash(R, I, 20);
				// Before it on the right; and after it on the left, for the traffic coming the other way.
				for (int32 Way = 0; Way < 2; Way++)
				{
					if (Way == 1 && (Road.flags & ss::RoadSet::OneWay)) continue;
					// (back from the junction until it is off the other roads: a divided one is two)
					double X = 0, Z = 0, DX = 1, DZ = 0, OX = 0, OZ = 0;
					const double Sign = Way == 0 ? 1 : -1;  // to the kerb
					const double D = Road.half + (Road.Side(Way == 0 ? 1 : 0) > 0 ? 0.6 : 1.2);
					bool Found = false;
					for (int32 Back = 0; Back < 6 && !Found; Back++)
					{
						const double S = Way == 0 ? SJ - Other - 2.5 - Back * 3 : SJ + Other + 2.5 + Back * 3;
						if (!At(R, S, X, Z, DX, DZ)) break;
						OX = X - DZ * Sign * D;
						OZ = Z + DX * Sign * D;
						Found = !OnRoad(OX, OZ, 0.4, R);
					}
					const double RX = -DZ, RZ = DX;
					if (!Found || !Free(OX, OZ, 0.4)) continue;
					if (Signals)
					{
						const int32 Kind = Pick(TEXT("signal"), Hash(R, 0, 21));
						Add(Kind, OX, kWalk, OZ, Facing(Kind, -RX * Sign, -RZ * Sign));
					}
					else if ((Road.flags & ss::RoadSet::OneWay) && Way == 0)
					{
						// A one way street's sign, as they stand in the US: along the street, its face
						// to the cross street, the arrow the way the traffic goes. (Seen from its own +x
						// the arrow points to its +y: so +x to the left of the way, +y along it.)
						const int32 Kind = Pick(TEXT("sign_oneway"), H);
						if (Kind >= 0) Add(Kind, OX, kWalk, OZ, FaceTo(Kind, -RX, -RZ));
					}
					else if (Main && Next(H) < 0.25)
					{
						const int32 Kind = Pick(TEXT("sign_nouturn"), H);
						if (Kind >= 0) Add(Kind, OX, kWalk, OZ, FaceTo(Kind, -DX * Sign, -DZ * Sign));
					}
				}
			}

	// --- In the parking lots: a wheel stop at the head of each space, in rows. ---
	if (Paved && PavedFit)
		if (const TArray<int32>* Lots = LotsIn.Find(Tile))
			for (int32 A : *Lots)
			{
				const ss::PavedSet::Area& Area = Paved->areas[A];
				const double UX = FMath::Cos(Area.axis), UZ = FMath::Sin(Area.axis), VX = -UZ, VZ = UX;
				TArray<FVector2D> Ring;
				for (int32 J = 0; J < Area.ringCount; J++)
				{
					const int32 Q = Area.ringFirst + J;
					if (PavedFit->fit[Q] != ss::roads::Fit::Land && PavedFit->fit[Q] != ss::roads::Fit::Shifted) continue;
					Ring.Add(FVector2D(PavedFit->x[Q], PavedFit->z[Q]));
				}
				if (Ring.Num() < 3) continue;
				double U0 = 1e18, U1 = -1e18, V0 = 1e18, V1 = -1e18;
				for (const FVector2D& P : Ring)
				{
					const double U = P.X * UX + P.Y * UZ, V = P.X * VX + P.Y * VZ;
					U0 = FMath::Min(U0, U), U1 = FMath::Max(U1, U), V0 = FMath::Min(V0, V), V1 = FMath::Max(V1, V);
				}
				if ((U1 - U0) * (V1 - V0) > 250000) continue;  // a huge one is more likely a yard than a lot
				const auto Inside = [&](double X, double Z) {
					bool In = false;
					for (int32 J = 0, K = Ring.Num() - 1; J < Ring.Num(); K = J++)
					{
						const FVector2D& PJ = Ring[J];
						const FVector2D& PK = Ring[K];
						if ((PJ.Y > Z) != (PK.Y > Z) && X < (PK.X - PJ.X) * (Z - PJ.Y) / (PK.Y - PJ.Y) + PJ.X) In = !In;
					}
					return In;
				};
				const auto Clear = [&](double X, double Z, double M) {
					for (int32 J = 0, K = Ring.Num() - 1; J < Ring.Num(); K = J++)
					{
						const FVector2D A2 = Ring[K], B2 = Ring[J], E = B2 - A2;
						const double T = FMath::Clamp(FVector2D::DotProduct(FVector2D(X, Z) - A2, E) / FMath::Max(E.SizeSquared(), 1e-9), 0.0, 1.0);
						if (FVector2D::DistSquared(A2 + E * T, FVector2D(X, Z)) < M * M) return false;
					}
					return true;
				};
				const int32 Kind = Pick(TEXT("wheelstop"), 0);
				const double Y = ss::roads::kLand + (Area.kind == ss::PavedSet::Yard ? 0.04 : 0.06);
				int32 Count = 0;
				// Double rows of 5 m spaces either side of 7 m aisles: a stop 4.6 m into each space.
				for (double V = V0 + 4.6; V < V1 - 2 && Count < 400; V += 8.6)
					for (double U = U0 + 4 + 1.35; U < U1 - 4 && Count < 400; U += 2.7)
					{
						const double X = UX * U + VX * V, Z = UZ * U + VZ * V;
						if (!Inside(X, Z) || !Clear(X, Z, 3) || !Free(X, Z, 1)) continue;
						Add(Kind, X, Y, Z, Lengthwise(Kind, VX, VZ) + UE_HALF_PI);
						Count++;
					}
			}

	// --- On the town beaches ---
	if (const TArray<int32>* Segs = Shore.Find(Tile))
		for (int32 Index : *Segs)
		{
			const ss::Segment& S = W.shore[Index];
			if (S.poly < 0) continue;
			const ss::CoastPoly& P = W.coast[S.poly];
			if (S.vertex >= 0 && S.vertex < static_cast<int32>(P.cut.size()) && P.cut[S.vertex]) continue;
			if (FMath::Max(S.wa, S.wb) < 0.45) continue;
			const double DX = S.bx - S.ax, DZ = S.bz - S.az, L = FMath::Sqrt(DX * DX + DZ * DZ);
			if (L < 0.5) continue;
			const double TX = DX / L, TZ = DZ / L;
			const double NX = -TZ * P.outward, NZ = TX * P.outward;  // out to sea
			const double Inland = FMath::Clamp(FMath::Sqrt(FMath::Max(P.area, 0.0)) / 600, 0.2, 1.0);
			const double Start = ShoreAlong[Index];
			// Every Spacing metres along the coast (from Phase): F(along, x, z, sand weight, k).
			const auto Each = [&](double Spacing, double Phase, auto&& F) {
				for (int64 K = static_cast<int64>(FMath::CeilToDouble((Start - Phase) / Spacing));; K++)
				{
					const double A = K * Spacing + Phase;
					if (A >= Start + L) break;
					if (A < Start) continue;
					const double T = (A - Start) / L;
					const double X = S.ax + DX * T, Z = S.az + DZ * T;
					const double Wt = FMath::Lerp(static_cast<double>(S.wa), static_cast<double>(S.wb), T);
					if (Wt >= 0.45 && Mine(X, Z)) F(A, X, Z, Wt, K);
				}
			};
			// A spot O metres seaward of the coastline (inland: below 0) and Side along it.
			const auto Spot = [&](double X, double Z, double O, double Side, double& OX, double& OZ) {
				const double Oi = O < 0 ? O * Inland : O;
				OX = X + NX * Oi + TX * Side;
				OZ = Z + NZ * Oi + TZ * Side;
			};
			// The ground's height at a spot, from its own distance to the coastline as the
			// shore is drawn (the stretch's straight line is tens of centimetres off on the
			// slopes of the dune and of the beach).
			const auto HeightAt = [&](double OX, double OZ, double Wt) {
				double D = 300, Wd = Wt;
				if (!W.CoastInfo(OX, OZ, 300, D, Wd)) return Ground(300, Wt, Inland);
				return Ground(W.IsLand(OX, OZ) ? -D : D, Wt, Inland);
			};
			const auto Sand = [&](double X, double Z) { return !Built(X, Z, 1); };
			const double Sea = YawOf(NX, NZ);

			// Lifeguard towers every 380 m along a town's beach, mid-beach, looking out
			// to sea, a flag beside each; bins at the back every 70 m.
			Each(380, 90, [&](double A, double X, double Z, double Wt, int64 K) {
				if (Wt < 0.6 || Town(X, Z, 400) < 6) return;
				double OX, OZ;
				Spot(X, Z, -2, 0, OX, OZ);
				if (!Sand(OX, OZ)) return;
				// South Beach has its real towers (landmarks "lifeguard_NN"): no stand-ins there.
				if (ShipLandmarks::NearNamed("lifeguard", OX, OZ, 250)) return;
				Add(Pick(TEXT("lifeguard"), 0), OX, HeightAt(OX, OZ, Wt), OZ, Sea);
				uint32 H = Hash(S.poly, K, 30);
				Spot(X, Z, 3, 7, OX, OZ);
				Add(Pick(TEXT("flag"), H), OX, HeightAt(OX, OZ, Wt), OZ, Next(H) * UE_TWO_PI);
			});
			Each(70, 30, [&](double A, double X, double Z, double Wt, int64 K) {
				if (Town(X, Z, 400) < 6) return;
				double OX, OZ;
				Spot(X, Z, -30, 0, OX, OZ);
				if (Sand(OX, OZ)) Add(Pick(TEXT("bin_beach"), Hash(S.poly, K, 31)), OX, HeightAt(OX, OZ, Wt), OZ, Sea);
			});
			// The beachgoers: an umbrella with a chair or two, towels, a cooler; boards and
			// floats nearer the water. Thick where the town is, in patches along the beach.
			Each(6, 3, [&](double A, double X, double Z, double Wt, int64 K) {
				uint32 H = Hash(S.poly, K, 32);
				const int32 Town400 = Town(X, Z, 400);
				const double Busy = Town400 < 6 ? 0.03 : 0.35 + 0.55 * Noise(A / 120, S.poly, 33);
				if (Next(H) > Busy * Wt) return;
				const double O = -24 + 32 * Next(H), Side = (Next(H) - 0.5) * 6;
				double OX, OZ;
				Spot(X, Z, O, Side, OX, OZ);
				if (!Sand(OX, OZ)) return;
				const double Y = HeightAt(OX, OZ, Wt);
				if (Town400 < 6)
				{
					Add(Pick(TEXT("towel"), H), OX, Y + 0.01, OZ, Next(H) * UE_TWO_PI);
					return;
				}
				const double Turn = (Next(H) - 0.5) * 0.6;
				Add(Pick(TEXT("umbrella"), H), OX, Y, OZ, Next(H) * UE_TWO_PI);
				const int32 Chairs = 1 + (Next(H) < 0.6);
				for (int32 C = 0; C < Chairs; C++)
				{
					double QX, QZ;
					Spot(X, Z, O + 0.9, Side + (C ? 0.8 : -0.8), QX, QZ);
					// (their backs are at their own -y: feet to the sea)
					Add(Pick(TEXT("chair"), H + C), QX, HeightAt(QX, QZ, Wt), QZ, Sea - UE_HALF_PI + Turn);
				}
				if (Next(H) < 0.6)
				{
					double QX, QZ;
					Spot(X, Z, O + 3, Side + (Next(H) - 0.5) * 2, QX, QZ);
					Add(Pick(TEXT("towel"), H), QX, HeightAt(QX, QZ, Wt) + 0.01, QZ, Sea + Turn + UE_HALF_PI);
				}
				if (Next(H) < 0.3)
				{
					double QX, QZ;
					Spot(X, Z, O - 0.4, Side + 1.6, QX, QZ);
					Add(Pick(TEXT("beachstuff"), H), QX, HeightAt(QX, QZ, Wt), QZ, Next(H) * UE_TWO_PI);
				}
				const double Water = Next(H);
				if (Water < 0.08)
				{
					double QX, QZ;
					Spot(X, Z, 12 + 4 * Next(H), Side, QX, QZ);
					Add(Pick(TEXT("float"), H), QX, HeightAt(QX, QZ, Wt) + 0.02, QZ, Next(H) * UE_TWO_PI);
				}
				else if (Water < 0.12)
				{
					double QX, QZ;
					Spot(X, Z, 10, Side, QX, QZ);
					// Stuck upright in the sand, a third of a metre deep.
					Add(Pick(TEXT("surf"), H), QX, HeightAt(QX, QZ, Wt) - 0.3, QZ, Sea + UE_HALF_PI);
				}
				else if (Water < 0.135)
				{
					double QX, QZ;
					Spot(X, Z, 9, Side, QX, QZ);
					const int32 Kind = Pick(TEXT("canoe"), H);
					Add(Kind, QX, HeightAt(QX, QZ, Wt), QZ, Lengthwise(Kind, TX, TZ));
				}
			});
			// Sand fence along the foot of the dune, with a gap for a path every 60 m;
			// grass on the dune; driftwood and wrack at the tide line; plants behind town beaches.
			Each(3.3, 0, [&](double A, double X, double Z, double Wt, int64 K) {
				if (Wt < 0.7 || FMath::Fmod(A, 60.0) < 5) return;
				double OX, OZ;
				Spot(X, Z, -36, 0, OX, OZ);
				const int32 Kind = Pick(TEXT("sandfence"), 0);
				if (Sand(OX, OZ)) Add(Kind, OX, HeightAt(OX, OZ, Wt) - 0.05, OZ, Lengthwise(Kind, TX, TZ));
			});
			Each(4, 1, [&](double A, double X, double Z, double Wt, int64 K) {
				uint32 H = Hash(S.poly, K, 34);
				if (Next(H) > 0.7) return;
				const double O = -48 + 10 * Next(H);
				double OX, OZ;
				Spot(X, Z, O, (Next(H) - 0.5) * 3, OX, OZ);
				if (Sand(OX, OZ)) Add(Pick(TEXT("grass"), H), OX, HeightAt(OX, OZ, Wt) - 0.02, OZ, Next(H) * UE_TWO_PI, 0.8 + 0.8 * Next(H));
			});
			Each(23, 11, [&](double A, double X, double Z, double Wt, int64 K) {
				uint32 H = Hash(S.poly, K, 35);
				if (Next(H) > (Town(X, Z, 400) < 6 ? 0.45 : 0.15)) return;
				const double O = 17 + 5 * Next(H);
				double OX, OZ;
				Spot(X, Z, O, 0, OX, OZ);
				Add(Pick(Next(H) < 0.6 ? TEXT("driftwood") : TEXT("leaves"), H), OX, HeightAt(OX, OZ, Wt), OZ, Next(H) * UE_TWO_PI, 0.6 + 0.6 * Next(H));
			});
			Each(140, 70, [&](double A, double X, double Z, double Wt, int64 K) {
				if (Town(X, Z, 400) < 6) return;
				double OX, OZ;
				Spot(X, Z, -55, 0, OX, OZ);
				if (Free(OX, OZ, 6)) Add(Pick(TEXT("plant"), 0), OX, 2.5, OZ, Hash(S.poly, K, 36) * (UE_TWO_PI / 4294967296.0));
			});
		}

	// --- At the marinas: mooring posts along the water's edge either side of the dock, old
	// tyres down the sides of a pier, a swim ladder off the end of a dock and a life ring
	// on it, buoys marking the way in, lobster traps stacked by the shed, an
	// old anchor set up by the way in, a bin. ---
	for (const FSite& Site : Sites)
	{
		if (!Mine(Site.X, Site.Z)) continue;
		const double UX = FMath::Cos(Site.Out), UZ = FMath::Sin(Site.Out), VX = -UZ, VZ = UX;
		const double Sea = YawOf(UX, UZ);
		// O metres out from the coastline and T along it: where, and the ground's height there.
		const auto Spot = [&](double O, double T, double& X, double& Z, double& Y) {
			X = Site.X + UX * O + VX * T;
			Z = Site.Z + UZ * O + VZ * T;
			double D = 300, Wt = 0;
			if (!W.CoastInfo(X, Z, 300, D, Wt)) D = 300;
			Y = Ground(W.IsLand(X, Z) ? -D : D, Wt, 1);
		};
		const auto Dry = [&](double X, double Z, double Y) { return Y > 0.6 && W.IsLand(X, Z) && !Built(X, Z, 0.3); };
		uint32 H = Hash(FMath::RoundToInt64(Site.X), FMath::RoundToInt64(Site.Z), 40);
		const double Clear = Site.DockWidth > 0 ? Site.DockWidth / 2 + 2.5 : 2.5;
		// The quay's edge, a metre in from the coastline (the top of a seawall or of the bank);
		// a sandy shore has no posts.
		double D0 = 0, Sand = 0;
		W.CoastInfo(Site.X, Site.Z, 60, D0, Sand);
		const double Edge = -1.0;
		double X, Z, Y;
		if (Sand < 0.4)
			for (double T = Clear; T <= 27; T += 5.5)
				for (const double Side : {-1.0, 1.0})
				{
					Spot(Edge, Side * T, X, Z, Y);
					if (Dry(X, Z, Y)) Add(Pick(TEXT("bollard_dock"), 0), X, Y, Z, Sea);
				}
		if (Site.Deck > -50 && Site.DockLength > 0)
		{
			const double End = Site.DockFrom + Site.DockLength - 0.35;
			X = Site.X + UX * End + VX * Site.DockWidth * 0.25;
			Z = Site.Z + UZ * End + VZ * Site.DockWidth * 0.25;
			const int32 Ladder = Pick(TEXT("ladder"), 0);
			if (Ladder >= 0) Add(Ladder, X, Site.Deck - 0.75, Z, Lengthwise(Ladder, VX, VZ));
			const double Mid = Site.DockFrom + Site.DockLength * 0.55, Off = Site.DockWidth / 2 - 0.7;
			Add(Pick(TEXT("lifering"), H), Site.X + UX * Mid - VX * Off, Site.Deck + 0.01, Site.Z + UZ * Mid - VZ * Off, Next(H) * UE_TWO_PI);
		}
		// Old tyres hung along the sides of a pier, against the boats tied up there. (The
		// shore itself slopes down to the water: nothing to hang them on.)
		const int32 Tyre = Pick(TEXT("fender"), 0);
		if (Tyre >= 0 && Site.Deck > 1 && Site.DockLength > 0)
			for (double S = Site.DockFrom + 3; S < Site.DockFrom + Site.DockLength - 1; S += 6)
				for (const double Side : {-1.0, 1.0})
				{
					const double O = Site.DockWidth / 2 + Kinds[Tyre].Size.GetMin() * 0.5 + 0.05;
					Add(Tyre, Site.X + UX * S + VX * Side * O, Site.Deck - 0.2 - Kinds[Tyre].Size.Z, Site.Z + UZ * S + VZ * Side * O,
						FaceTo(Tyre, VX * Side, VZ * Side) + (Next(H) - 0.5) * 0.15);
				}
		// The way in marked from the sea: a pair of buoys, red to starboard coming in
		// (to the left looking out), green to port, and another pair further out.
		{
			const double Off = FMath::Max(Site.Waterline, Site.DockFrom + Site.DockLength) + 22;
			for (int32 Pair = 0; Pair < 2; Pair++)
				for (const double Side : {-1.0, 1.0})
				{
					const double O = Off + Pair * 38, T = Side * (9 + Pair * 3);
					X = Site.X + UX * O + VX * T;
					Z = Site.Z + UZ * O + VZ * T;
					const int32 Buoy = Pick(Side < 0 ? TEXT("buoy_red") : TEXT("buoy_green"), 0);
					if (Buoy >= 0 && !W.IsLand(X, Z)) Add(Buoy, X, -Kinds[Buoy].Size.Z * 0.3, Z, Next(H) * UE_TWO_PI);
				}
		}
		Spot(Edge - 1.5, Clear + 1, X, Z, Y);
		if (Dry(X, Z, Y)) Add(Pick(TEXT("lifering"), H + 1), X, Y + 0.01, Z, Next(H) * UE_TWO_PI);
		const int32 Traps = 3 + H % 4;
		for (int32 I = 0; I < Traps; I++)
		{
			Spot(Edge - 6 - (I % 2) * 0.7, Clear + 12 + ((I / 2) % 2) * 0.7, X, Z, Y);
			if (Dry(X, Z, Y)) Add(Pick(TEXT("trap"), 0), X, Y + (I >= 4 ? 0.6 : 0), Z, Sea + (Next(H) - 0.5) * 0.2);
		}
		Spot(Edge - 10, -Clear - 4, X, Z, Y);
		if (Dry(X, Z, Y)) Add(Pick(TEXT("anchor"), 0), X, Y, Z, Sea + UE_HALF_PI);
		Spot(Edge - 6, -Clear - 1, X, Z, Y);
		if (Dry(X, Z, Y)) Add(Pick(TEXT("bin_beach"), H), X, Y, Z, Sea);
	}

	// --- On the buildings in town: a neon sign over a shop's door, a vine up a wall. ---
	if (const TArray<int32>* In = BlocksIn.Find(Tile))
		for (int32 I : *In)
		{
			const FBlock& B = Blocks[I];
			uint32 H = Hash(FMath::RoundToInt64(B.X * 4), FMath::RoundToInt64(B.Z * 4), 50);
			const double Roll = Next(H);
			if (Roll > 0.09 || B.HW < 3 || B.HD < 3 || Town(B.X, B.Z, 60) < 4) continue;
			// (the city leaves out a building that stands on a road, Game/ShipWorld: nothing to hang on)
			if (OnRoad(B.X, B.Z, 0.35 * (B.HW + B.HD))) continue;
			if (ShipLandmarks::Covers(B.X, B.Z)) continue;  // a real building: dressed as it is
			// A face: the front (+depth) or back, picked.
			const double Sign = Next(H) < 0.5 ? 1 : -1;
			const double NX = -B.S * Sign, NZ = B.C * Sign;  // out of the face
			const double AX = B.C, AZ = B.S;               // along it
			const double Off = (Next(H) - 0.5) * B.HW;
			const double FX = B.X + NX * B.HD + AX * Off, FZ = B.Z + NZ * B.HD + AZ * Off;
			if (!W.IsLand(FX + NX, FZ + NZ)) continue;
			if (Roll < 0.05)
			{
				const int32 Kind = Pick(TEXT("neon"), H);
				// (flat: its lettered face is its thin axis's + side, out from the wall)
				const bool ThinY = Kind >= 0 && Kinds[Kind].Size.Y < Kinds[Kind].Size.X;
				if (Kind >= 0) Add(Kind, FX + NX * 0.06, ss::roads::kLand + 2.7, FZ + NZ * 0.06, YawOf(NX, NZ) - (ThinY ? UE_HALF_PI : 0));
			}
			else
			{
				const int32 Kind = Pick(TEXT("vine"), H);
				if (Kind >= 0)
					Add(Kind, FX + NX * (Kinds[Kind].Size.Y * 0.5 + 0.1), ss::roads::kLand, FZ + NZ * (Kinds[Kind].Size.Y * 0.5 + 0.1),
						YawOf(AX, AZ) - (Kinds[Kind].Size.X >= Kinds[Kind].Size.Y ? 0 : UE_HALF_PI));
			}
		}
	return Out;
}

void AShipProps::FPlace::PlaceStreet(const TArray<uint8>& Bytes)
{
	enum : uint8 { Lamp = 1, Pole = 2, Signals = 3, Bus = 4 };
	int32 NP = 0, NS = 0;
	if (Bytes.Num() < 12 || FMemory::Memcmp(Bytes.GetData(), "STR1", 4) != 0) return;
	FMemory::Memcpy(&NP, Bytes.GetData() + 4, 4);
	FMemory::Memcpy(&NS, Bytes.GetData() + 8, 4);
	if (NP < 0 || NS < 0 || Bytes.Num() < 12 + NP * 12 + NS * 8) return;
	struct FPoint
	{
		uint8 Kind, Shelter;
		double X, Z;
	};
	TArray<FPoint> Pts;
	Pts.SetNum(NP);
	for (int32 I = 0; I < NP; I++)
	{
		const uint8* At = Bytes.GetData() + 12 + I * 12;
		float X, Z;
		FMemory::Memcpy(&X, At + 4, 4);
		FMemory::Memcpy(&Z, At + 8, 4);
		Pts[I] = {At[0], At[1], X, Z};
	}
	TArray<TArray<int32>> Linked;  // each pole: the poles wired to it
	Linked.SetNum(NP);
	TArray<FIntPoint> Spans;
	for (int32 I = 0; I < NS; I++)
	{
		int32 A, B;
		FMemory::Memcpy(&A, Bytes.GetData() + 12 + NP * 12 + I * 8, 4);
		FMemory::Memcpy(&B, Bytes.GetData() + 12 + NP * 12 + I * 8 + 4, 4);
		if (A < 0 || B < 0 || A >= NP || B >= NP) continue;
		Spans.Add(FIntPoint(A, B));
		Linked[A].Add(B);
		Linked[B].Add(A);
	}
	const ss::World& W = *World;

	// The road stretches near them, by 25 m cell (wide enough to reach past the sidewalks).
	TSet<FIntPoint> Wanted;
	for (const FPoint& P : Pts) Wanted.Add(Cell(P.X, P.Z, 25));
	TMap<FIntPoint, TArray<FIntPoint>> Near;
	if (Roads && Fit)
		for (int32 R = 0; R < static_cast<int32>(Roads->roads.size()); R++)
		{
			const ss::RoadSet::Road& Road = Roads->roads[R];
			if (!Furnished(Road)) continue;
			const double H = Road.Outer() + 8;
			for (int32 I = 0; I + 1 < Road.count; I++)
			{
				const int32 Q = Road.first + I;
				if (!OnLand(Q) || !OnLand(Q + 1)) continue;
				const FIntPoint A = Cell(FMath::Min(Fit->x[Q], Fit->x[Q + 1]) - H, FMath::Min(Fit->z[Q], Fit->z[Q + 1]) - H, 25);
				const FIntPoint B = Cell(FMath::Max(Fit->x[Q], Fit->x[Q + 1]) + H, FMath::Max(Fit->z[Q], Fit->z[Q + 1]) + H, 25);
				if ((B.X - A.X + 1) * (B.Y - A.Y + 1) > 400) continue;  // (a long straight: the points along it are its own)
				for (int32 X = A.X; X <= B.X; X++)
					for (int32 Z = A.Y; Z <= B.Y; Z++)
						if (Wanted.Contains(FIntPoint(X, Z))) Near.FindOrAdd(FIntPoint(X, Z)).Add(FIntPoint(R, I));
			}
		}
	// The nearest road to a point: which, how far from its middle line, on which side
	// (0 left, 1 right of its way), the point on that line and the way it runs.
	struct FNear
	{
		int32 R = -1, Side = 0;
		double D = 1e9, X = 0, Z = 0, DX = 1, DZ = 0;
	};
	const auto Nearest = [&](double X, double Z) {
		FNear N;
		if (const TArray<FIntPoint>* L = Near.Find(Cell(X, Z, 25)))
			for (const FIntPoint& RP : *L)
			{
				const int32 Q = Roads->roads[RP.X].first + RP.Y;
				const FVector2D A(Fit->x[Q], Fit->z[Q]), E = FVector2D(Fit->x[Q + 1], Fit->z[Q + 1]) - A;
				const double T = FMath::Clamp(FVector2D::DotProduct(FVector2D(X, Z) - A, E) / FMath::Max(E.SizeSquared(), 1e-9), 0.0, 1.0);
				const FVector2D F = A + E * T;
				// (the edge of the carriageway counts, so a narrow street beside a wide road wins near it)
				const double D = FVector2D::Distance(F, FVector2D(X, Z)), Edge = D - Roads->roads[RP.X].half;
				if (N.R >= 0 && Edge >= N.D - Roads->roads[N.R].half) continue;
				const FVector2D U = E.GetSafeNormal();
				N.R = RP.X;
				N.D = D;
				N.X = F.X;
				N.Z = F.Y;
				N.DX = U.X;
				N.DZ = U.Y;
				N.Side = (X - F.X) * -U.Y + (Z - F.Y) * U.X > 0 ? 1 : 0;  // right of the way is (-dz, dx)
			}
		return N;
	};
	// Out from a road's middle line on a side.
	const auto Out = [](const FNear& N, double D) {
		const double Sign = N.Side ? 1 : -1;
		return FVector2D(N.X - N.DZ * Sign * D, N.Z + N.DX * Sign * D);
	};
	// Where a lamp or a pole stands by a road: in the verge if there is one, else at the kerb, else on the shoulder.
	const auto Kerbside = [&](const FNear& N) {
		const ss::RoadSet::Road& Road = Roads->roads[N.R];
		if (Road.Side(N.Side) <= 0) return Road.half + 1.2;
		return Road.half + (Road.verge[N.Side] >= 1.2 ? Road.verge[N.Side] * 0.5 : 0.45);
	};
	// The ground's height there: up the kerb on a road's verge or sidewalk.
	const auto Height = [&](const FNear& N, double D) {
		if (N.R < 0) return ss::roads::kLand;
		const ss::RoadSet::Road& Road = Roads->roads[N.R];
		return Road.Side(N.Side) > 0 && D <= Road.half + Road.Side(N.Side) + 0.05 ? kWalk : ss::roads::kLand;
	};
	const auto Put = [&](int32 K, double X, double Y, double Z, double Yaw) {
		if (K >= 0) StreetIn.FindOrAdd(Cell(X, Z, kTile)).Add({static_cast<uint16>(K), static_cast<float>(X), static_cast<float>(Y), static_cast<float>(Z), static_cast<float>(Yaw), 1.f});
	};
	const auto PickRole = [&](const TCHAR* Role, uint32 H) {
		const TArray<int32>* K = Roles.Find(Role);
		return K && K->Num() ? (*K)[H % K->Num()] : -1;
	};
	// The yaw that turns a model's own (MX, MY) to point along (DX, DZ) across the map.
	const auto Toward = [](double MX, double MY, double DX, double DZ) { return YawOf(DX, DZ) - FMath::Atan2(MY, MX); };

	// The poles first, where the wires can find them.
	TArray<int32> PoleKind;
	TArray<FVector> PoleAt;  // sim x, y, z
	TArray<double> PoleYaw;
	PoleKind.Init(-1, NP);
	PoleAt.SetNum(NP);
	PoleYaw.SetNum(NP);
	int32 Lamps = 0, Poles = 0, Shelters = 0, Wires = 0, Signal = 0;
	for (int32 I = 0; I < NP; I++)
	{
		const FPoint& P = Pts[I];
		const FNear N = Nearest(P.X, P.Z);
		const ss::RoadSet::Road* Road = N.R >= 0 ? &Roads->roads[N.R] : nullptr;
		uint32 H = Hash(I, P.Kind, 30);
		if (P.Kind == Signals)
		{
			SignalsAt.FindOrAdd(Cell(P.X, P.Z, 50)).Add(FVector2D(P.X, P.Z));
			Signal++;
		}
		else if (P.Kind == Lamp)
		{
			// By a road: at its kerbside, the arm out over it; else (a park, a parking lot) where it is.
			FVector2D At(P.X, P.Z);
			double Y = ss::roads::kLand, Yaw = Next(H) * UE_TWO_PI;
			int32 K;
			if (Road && N.D < Road->Outer() + 6)
			{
				At = Out(N, Kerbside(N));
				Y = Height(N, Kerbside(N));
				const bool Big = Road->kind <= ss::RoadSet::Tertiary || Road->kind == ss::RoadSet::Link;
				K = PickRole(Big ? TEXT("light_main") : TEXT("light_street"), Hash(N.R, Road->kind, 3));  // one kind along a road
				const double Sign = N.Side ? -1 : 1;  // back towards the road
				if (K >= 0 && Kinds[K].Reach.SizeSquared() > 0.01) Yaw = Toward(Kinds[K].Reach.X, Kinds[K].Reach.Y, -N.DZ * Sign, N.DX * Sign);
			}
			else
				K = PickRole(TEXT("light_street"), H);
			if (K < 0 || !W.IsLand(At.X, At.Y) || Built(At.X, At.Y, 0.3)) continue;
			Put(K, At.X, Y, At.Y, Yaw);
			for (int32 DX = -1; DX <= 1; DX++)
				for (int32 DZ = -1; DZ <= 1; DZ++) LampsMapped.Add(Cell(At.X, At.Y, 100) + FIntPoint(DX, DZ));
			Lamps++;
		}
		else if (P.Kind == Pole)
		{
			// Where it is, unless the map has it in a roadway: then at the kerbside.
			FVector2D At(P.X, P.Z);
			double D = N.D;
			if (Road && N.D < Road->half + 0.6)
			{
				D = Kerbside(N);
				At = Out(N, D);
			}
			if (!W.IsLand(At.X, At.Y)) continue;
			const int32 K = PickRole(TEXT("pole"), H);
			if (K < 0) continue;
			// Its crossarm square to the line: the way from the pole before it to the one after.
			const TArray<int32>& L = Linked[I];
			FVector2D Line = L.Num() >= 2 ? FVector2D(Pts[L[1]].X - Pts[L[0]].X, Pts[L[1]].Z - Pts[L[0]].Z)
				: L.Num() == 1 ? FVector2D(Pts[L[0]].X - P.X, Pts[L[0]].Z - P.Z) : Road ? FVector2D(N.DX, N.DZ) : FVector2D(1, 0);
			Line = Line.GetSafeNormal();
			const FPlace::FKind& Kind = Kinds[K];
			const double Yaw = Kind.Arm.SizeSquared() > 0.01 ? Toward(Kind.Arm.X, Kind.Arm.Y, -Line.Y, Line.X) : YawOf(Line.X, Line.Y);
			PoleKind[I] = K;
			PoleAt[I] = FVector(At.X, Height(N, D), At.Y);
			PoleYaw[I] = Yaw + (Next(H) - 0.5) * 0.06;
			Put(K, At.X, PoleAt[I].Y, At.Y, PoleYaw[I]);
			Poles++;
		}
		else if (P.Kind == Bus && Road && N.D < Road->Outer() + 10)
		{
			// A shelter where the map says there is one; where it doesn't say, on the bigger
			// roads with room on the sidewalk. Its open side to the road.
			const double Side = Road->Side(N.Side);
			const bool Want = P.Shelter == 1 || (P.Shelter == 0 && Road->kind <= ss::RoadSet::Tertiary && Side >= 2.0);
			if (!Want) continue;
			const int32 K = PickRole(TEXT("shelter"), H);
			if (K < 0) continue;
			const FVector Size = Kinds[K].Size;
			const double Deep = FMath::Min(Size.X, Size.Y);
			const double D = Side >= 2.5 ? Road->half + Side - Deep * 0.5 - 0.2 : Road->half + FMath::Max(Side, 0.0) + Deep * 0.5 + 0.3;
			const FVector2D At = Out(N, D);
			const FNear Other = Nearest(At.X, At.Y);
			if (!W.IsLand(At.X, At.Y) || Built(At.X, At.Y, 0.2) || (Other.R >= 0 && Other.R != N.R && Other.D < Roads->roads[Other.R].half + Deep)) continue;
			const double Sign = N.Side ? -1 : 1;  // towards the road
			const bool AlongX = Size.X < Size.Y;   // its open side: its shallow axis, + way
			Put(K, At.X, Height(N, D), At.Y, Toward(AlongX ? 1 : 0, AlongX ? 0 : 1, -N.DZ * Sign, N.DX * Sign));
			Shelters++;
		}
	}

	// The wires, pole to pole: one from each end of the crossarms, one from the tops, and
	// a cable lower down; each sagging between, in a few straight stretches.
	if (WireKind >= 0)
		for (const FIntPoint& S : Spans)
		{
			const int32 A = S.X, B = S.Y;
			if (PoleKind[A] < 0 || PoleKind[B] < 0) continue;
			const auto Points = [&](int32 I, FVector (&On)[4]) {
				const FPlace::FKind& K = Kinds[PoleKind[I]];
				const FVector& P = PoleAt[I];
				const double Yaw = PoleYaw[I];
				const FVector2D E0 = Turned(K.Arm.X * K.ArmFrom, K.Arm.Y * K.ArmFrom, Yaw), E1 = Turned(K.Arm.X * K.ArmTo, K.Arm.Y * K.ArmTo, Yaw);
				const FVector2D Off = Turned(-K.Arm.Y * 0.16, K.Arm.X * 0.16, Yaw);
				const double Arm = K.ArmUp > 0 ? K.ArmUp + 0.15 : K.Size.Z * 0.95, Top = K.Top > 0 ? K.Top : K.Size.Z;
				On[0] = FVector(P.X + E0.X, P.Y + Arm, P.Z + E0.Y);
				On[1] = FVector(P.X + E1.X, P.Y + Arm, P.Z + E1.Y);
				On[2] = FVector(P.X, P.Y + Top - 0.05, P.Z);
				On[3] = FVector(P.X + Off.X, P.Y + Top * 0.6, P.Z + Off.Y);
			};
			FVector PA[4], PB[4];
			Points(A, PA);
			Points(B, PB);
			// (the ends that face each other paired, so the wires don't cross)
			if (FVector::Dist(PA[0], PB[0]) + FVector::Dist(PA[1], PB[1]) > FVector::Dist(PA[0], PB[1]) + FVector::Dist(PA[1], PB[0])) Swap(PB[0], PB[1]);
			const double Span = FVector2D::Distance(FVector2D(PA[2].X, PA[2].Z), FVector2D(PB[2].X, PB[2].Z));
			if (Span < 3 || Span > 150) continue;
			for (int32 C = 0; C < 4; C++)
			{
				const double Sag = Span * (C == 3 ? 0.02 : 0.012), Thick = C == 3 ? 0.04 : 0.022;
				constexpr int32 Pieces = 6;
				FVector Prev = PA[C];
				for (int32 J = 1; J <= Pieces; J++)
				{
					const double T = static_cast<double>(J) / Pieces;
					FVector To = FMath::Lerp(PA[C], PB[C], T);
					To.Y -= Sag * 4 * T * (1 - T);
					const FVector D = To - Prev;
					FProp Wire{static_cast<uint16>(WireKind), static_cast<float>(Prev.X), static_cast<float>(Prev.Y), static_cast<float>(Prev.Z), 0.f,
						static_cast<float>(Thick), static_cast<float>(D.X), static_cast<float>(D.Y), static_cast<float>(D.Z)};
					StreetIn.FindOrAdd(Cell(Prev.X, Prev.Z, kTile)).Add(Wire);
					Prev = To;
				}
				Wires++;
			}
		}
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM props: mapped %d street lights, %d power poles with %d wires, %d bus shelters, %d traffic signals"),
		Lamps, Poles, Wires, Shelters, Signal);
}

AShipProps::AShipProps()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AShipProps::BeginPlay()
{
	Super::BeginPlay();
	// Testing: -ShipProps=0 none.
	int32 On = 1;
	FParse::Value(FCommandLine::Get(), TEXT("ShipProps="), On);
	bOn = On != 0;
	if (!bOn) return;

	TArray<uint8> Bytes;
	ss::Json Doc;
	if (!FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Data/props.json")) || !ShipData::LoadBytes(TEXT("props.json"), Bytes) ||
		!ss::Json::Parse(std::string(reinterpret_cast<const char*>(Bytes.GetData()), Bytes.Num()), Doc))
	{
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM props: no props (run Tools/unreal/setup.py's props step)"));
		bOn = false;
		return;
	}
	Place = MakeShared<FPlace, ESPMode::ThreadSafe>();
	FPlace& P = *Place;
	P.World = &ShipData::World();
	const ss::World& W = *P.World;

	// The models, by role.
	int32 Missing = 0;
	const ss::Json& Kinds = Doc["kinds"];
	for (size_t I = 0; I < Kinds.Size(); I++)
	{
		const ss::Json& K = Kinds.At(I);
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, UTF8_TO_TCHAR(K["mesh"].Str().c_str()), nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Mesh)
		{
			Missing++;
			continue;
		}
		FPlace::FKind Kind;
		Kind.Role = UTF8_TO_TCHAR(K["role"].Str().c_str());
		Kind.Name = UTF8_TO_TCHAR(K["name"].Str().c_str());
		const ss::Json& Sc = K["scale"];
		Kind.Scale = Sc.Size() == 3 ? FVector(Sc.At(0).Num(1), Sc.At(1).Num(1), Sc.At(2).Num(1)) : FVector(Sc.Num(1));
		const ss::Json& Pv = K["pivot"];
		Kind.Pivot = FVector(Pv.At(0).Num(), Pv.At(1).Num(), Pv.At(2).Num());
		const ss::Json& Sz = K["size"];
		Kind.Size = FVector(Sz.At(0).Num(), Sz.At(1).Num(), Sz.At(2).Num());
		const ss::Json& Rc = K["reach"];
		Kind.Reach = FVector2D(Rc.At(0).Num(), Rc.At(1).Num());
		const ss::Json& Arm = K["arm"];
		if (Arm.Size() == 6)
		{
			Kind.Arm = FVector2D(Arm.At(0).Num(), Arm.At(1).Num());
			Kind.ArmFrom = Arm.At(2).Num();
			Kind.ArmTo = Arm.At(3).Num();
			Kind.ArmUp = Arm.At(4).Num();
			Kind.Top = Arm.At(5).Num();
		}
		const int32 Index = P.Kinds.Add(Kind);
		P.Roles.FindOrAdd(Kind.Role).Add(Index);
		Meshes.Add(Mesh);
		Culls.Add(K["cull"].Num(250));
	}
	if (P.Kinds.IsEmpty())
	{
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM props: no models (run Tools/unreal/setup.py's props step)"));
		bOn = false;
		return;
	}
	// The power lines' wires: the engine's cylinder, stretched, in a dark grey.
	if (UStaticMesh* Cylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		FPlace::FKind Kind;
		Kind.Role = Kind.Name = TEXT("wire");
		P.WireKind = P.Kinds.Add(Kind);
		P.Roles.FindOrAdd(Kind.Role).Add(P.WireKind);
		Meshes.Add(Cylinder);
		Culls.Add(600);
		WireMaterial = UMaterialInstanceDynamic::Create(Cylinder->GetMaterial(0), this);
		WireMaterial->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.012f, 0.012f, 0.012f));
	}

	// The roads and parking lots, as the coast's actor fitted them.
	for (TActorIterator<AShipWorld> It(GetWorld()); It; ++It)
	{
		P.Roads = It->GetRoads();
		P.Fit = It->GetRoadFit();
		P.Paved = It->GetPaved();
		P.PavedFit = It->GetPavedFit();
	}
	if (P.Roads && P.Fit)
	{
		const ss::RoadSet& Set = *P.Roads;
		const ss::roads::Fitted& F = *P.Fit;
		P.Along.SetNum(Set.roads.size());
		P.Junctions.SetNum(Set.roads.size());
		for (int32 R = 0; R < static_cast<int32>(Set.roads.size()); R++)
		{
			const ss::RoadSet::Road& Road = Set.roads[R];
			TArray<double>& A = P.Along[R];
			A.Add(0);
			for (int32 I = 0; I + 1 < Road.count; I++)
			{
				const int32 Q = Road.first + I;
				A.Add(A.Last() + FMath::Sqrt(FMath::Square(F.x[Q + 1] - F.x[Q]) + FMath::Square(F.z[Q + 1] - F.z[Q])));
			}
			if (!P.Furnished(Road)) continue;
			for (int32 I = 0; I < Road.count; I++)
			{
				const int32 Q = Road.first + I;
				if (Set.junction[Q] > 0)
				{
					P.Junctions[R].Add(FVector2D(A[I], Set.junction[Q]));
					if (P.OnLand(Q)) P.CrossAt.FindOrAdd(FPlace::Cell(F.x[Q], F.z[Q], kTile)).Add(FIntPoint(R, I));
				}
				if (I + 1 >= Road.count || !P.OnLand(Q) || !P.OnLand(Q + 1)) continue;
				const FIntPoint C0 = FPlace::Cell(FMath::Min(F.x[Q], F.x[Q + 1]), FMath::Min(F.z[Q], F.z[Q + 1]), kTile);
				const FIntPoint C1 = FPlace::Cell(FMath::Max(F.x[Q], F.x[Q + 1]), FMath::Max(F.z[Q], F.z[Q + 1]), kTile);
				for (int32 X = C0.X; X <= C1.X; X++)
					for (int32 Z = C0.Y; Z <= C1.Y; Z++) P.RoadAt.FindOrAdd(FIntPoint(X, Z)).Add(FIntPoint(R, I));
			}
		}
	}
	if (P.Paved && P.PavedFit)
		for (int32 A = 0; A < static_cast<int32>(P.Paved->areas.size()); A++)
		{
			const ss::PavedSet::Area& Area = P.Paved->areas[A];
			if ((Area.kind != ss::PavedSet::Lot && Area.kind != ss::PavedSet::ConcreteLot) || Area.ringCount < 3) continue;
			const int32 Q = Area.ringFirst;
			P.LotsIn.FindOrAdd(FPlace::Cell(P.PavedFit->x[Q], P.PavedFit->z[Q], kTile)).Add(A);
		}

	// The coast, a tile at a time, with how far along its island's coast each piece starts.
	TMap<int32, double> Round;
	P.ShoreAlong.SetNum(W.shore.size());
	for (int32 I = 0; I < static_cast<int32>(W.shore.size()); I++)
	{
		const ss::Segment& S = W.shore[I];
		double& At = Round.FindOrAdd(S.poly);
		P.ShoreAlong[I] = At;
		At += FMath::Sqrt(FMath::Square(S.bx - S.ax) + FMath::Square(S.bz - S.az));
		const FIntPoint A = FPlace::Cell(FMath::Min(S.ax, S.bx), FMath::Min(S.az, S.bz), kTile);
		const FIntPoint B = FPlace::Cell(FMath::Max(S.ax, S.bx), FMath::Max(S.az, S.bz), kTile);
		for (int32 X = A.X; X <= B.X; X++)
			for (int32 Z = A.Y; Z <= B.Y; Z++) P.Shore.FindOrAdd(FIntPoint(X, Z)).Add(I);
	}

	// The buildings, and the marinas' sheds and houses, and the marinas themselves.
	std::vector<ss::Footprint> Keep = W.footprints;
	const int32 Town = static_cast<int32>(Keep.size());
	TArray<uint8> MarinaBytes;
	ss::Json Marinas;
	if (FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Data/marinas.json")) && ShipData::LoadBytes(TEXT("marinas.json"), MarinaBytes) &&
		ss::Json::Parse(std::string(reinterpret_cast<const char*>(MarinaBytes.GetData()), MarinaBytes.Num()), Marinas))
	{
		for (const ss::Json& F : Marinas["keepout"].items)
			Keep.push_back({F.At(0).Num(), F.At(1).Num(), F.At(2).Num(), F.At(3).Num(), F.At(4).Num()});
		for (const ss::Json& S : Marinas["sites"].items)
		{
			FPlace::FSite& Site = P.Sites.Add_GetRef({S["x"].Num(), S["z"].Num(), S["out"].Num(), S["waterline"].Num(6.5)});
			const ss::Json& Dock = S["dock"];
			if (Dock.Size() == 3)
			{
				Site.DockFrom = Dock.At(0).Num();
				Site.DockLength = Dock.At(1).Num();
				Site.DockWidth = Dock.At(2).Num();
				Site.Deck = S["deck"].Num(-100);
			}
		}
	}
	for (int32 I = 0; I < static_cast<int32>(Keep.size()); I++)
	{
		const ss::Footprint& F = Keep[I];
		const int32 Index = P.Blocks.Add({F.x, F.z, F.hw, F.hd, FMath::Cos(F.angle), FMath::Sin(F.angle)});
		const double R = FMath::Sqrt(F.hw * F.hw + F.hd * F.hd) + 6;
		const FIntPoint A = FPlace::Cell(F.x - R, F.z - R, 50), B = FPlace::Cell(F.x + R, F.z + R, 50);
		for (int32 X = A.X; X <= B.X; X++)
			for (int32 Z = A.Y; Z <= B.Y; Z++) P.BlockAt.FindOrAdd(FIntPoint(X, Z)).Add(Index);
		if (I < Town) P.BlocksIn.FindOrAdd(FPlace::Cell(F.x, F.z, kTile)).Add(Index);
	}
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM props: %d models in %d roles (%d missing), %d roads, %d marinas"), P.Kinds.Num(), P.Roles.Num(), Missing,
		P.Roads ? static_cast<int32>(P.Roads->roads.size()) : 0, P.Sites.Num());

	// Where OpenStreetMap has the street lights, power poles, signals and bus stops.
	TArray<uint8> StreetBytes;
	if (FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Data/street.bin")) && ShipData::LoadBytes(TEXT("street.bin"), StreetBytes))
		P.PlaceStreet(StreetBytes);
	else
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM props: no street.bin (run Tools/props/street.py): no power lines, and signals nowhere"));

	// Testing: -ShipPropsSurvey=x0,z0,x1,z1 works out the tiles over that area (sim metres)
	// and logs how many of each role there are, and where a few of them went.
	FString Survey;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipPropsSurvey="), Survey, false))
	{
		TArray<FString> V;
		Survey.ParseIntoArray(V, TEXT(","));
		if (V.Num() == 4)
		{
			const FIntPoint A = FPlace::Cell(FCString::Atod(*V[0]), FCString::Atod(*V[1]), kTile);
			const FIntPoint B = FPlace::Cell(FCString::Atod(*V[2]), FCString::Atod(*V[3]), kTile);
			TMap<FString, TArray<FVector>> Found;
			for (int32 X = A.X; X <= B.X; X++)
				for (int32 Z = A.Y; Z <= B.Y; Z++)
					for (const FProp& Prop : P.Make(X, Z))
						Found.FindOrAdd(P.Kinds[Prop.Kind].Role).Add(FVector(Prop.X + (X + 0.5) * kTile, Prop.Z + (Z + 0.5) * kTile, Prop.Yaw));
			for (TPair<FString, TArray<FVector>>& R : Found)
			{
				// (where, and which way its own x axis points: sim x, z)
				FString Where;
				for (int32 I = 0; I < R.Value.Num(); I += FMath::Max(1, R.Value.Num() / 4))
					Where += FString::Printf(TEXT(" (%.1f,%.1f x %.2f,%.2f)"), R.Value[I].X, R.Value[I].Y, FMath::Sin(R.Value[I].Z), -FMath::Cos(R.Value[I].Z));
				UE_LOG(LogTemp, Display, TEXT("SHIPSIM props survey %s: %d at%s"), *R.Key, R.Value.Num(), *Where);
			}
		}
	}
}

void AShipProps::EndPlay(const EEndPlayReason::Type Reason)
{
	for (TPair<FIntPoint, TFuture<TArray<FProp>>>& Job : Pending) Job.Value.Wait();
	Pending.Reset();
	Super::EndPlay(Reason);
}

void AShipProps::Show(double CameraX, double CameraZ)
{
	if (!bOn || !Place) return;
	const FPlace& P = *Place;
	const FIntPoint Here = FPlace::Cell(CameraX, CameraZ, kTile);
	const int32 Reach = FMath::CeilToInt32(kRadius / kTile) + 1;
	const auto Far = [&](const FIntPoint& T) {
		return FMath::Sqrt(FMath::Square((T.X + 0.5) * kTile - CameraX) + FMath::Square((T.Y + 0.5) * kTile - CameraZ));
	};

	// Tiles worked out: furnished, if still wanted.
	for (auto It = Pending.CreateIterator(); It; ++It)
	{
		if (!It.Value().IsReady()) continue;
		const FIntPoint Tile = It.Key();
		TArray<FProp> Props = It.Value().Get();
		It.RemoveCurrent();
		if (Far(Tile) > kDrop) continue;
		auto& Objects = Roadside.FindOrAdd(Tile);
		bStreetDirty = true;
		const FVector Centre = ShipData::ToUE((Tile.X + .5)*kTile, 0, (Tile.Y + .5)*kTile);
		TArray<TArray<FTransform>> ByKind;
		ByKind.SetNum(P.Kinds.Num());
		for (const FProp& Prop : Props)
		{
			if (Prop.Kind == P.WireKind)
			{
				// A stretch of wire: the cylinder (a metre long and across, on its middle) along it.
				const FVector A = ShipData::ToUE(Prop.X, Prop.Y, Prop.Z), B = ShipData::ToUE(Prop.X + Prop.EX, Prop.Y + Prop.EY, Prop.Z + Prop.EZ);
				const FVector D = B - A;
				const double Length = D.Size();
				if (Length < 1) continue;
				ByKind[Prop.Kind].Add(FTransform(FRotationMatrix::MakeFromZ(D / Length).ToQuat(), (A + B) / 2, FVector(Prop.Scale, Prop.Scale, Length / 100)));
				continue;
			}
			const FPlace::FKind& K = P.Kinds[Prop.Kind];
			const FQuat Q(FVector::UpVector, Prop.Yaw);
			const FVector S = K.Scale * Prop.Scale;
			const FVector Foot = ShipData::ToUE(Prop.X, Prop.Y, Prop.Z) - Q.RotateVector(K.Pivot * S);
			ByKind[Prop.Kind].Add(FTransform(Q, Foot, S));
			const bool Lamp = K.Role.StartsWith(TEXT("light_"));
			const bool Post = Lamp || K.Role == TEXT("signal") || K.Role == TEXT("pole") || K.Role.StartsWith(TEXT("sign_"));
			if (Post || K.Role == TEXT("hydrant") || K.Role == TEXT("cabinet") || K.Role == TEXT("barrier") || K.Role == TEXT("bin_street"))
			{
				const FVector Base = Centre + ShipData::ToUE(Prop.X, Prop.Y, Prop.Z);
				const FVector Half = Post ? FVector(11, 11, 190) : K.Size * (45 * Prop.Scale);
				const FVector Bulb = Base + Q.RotateVector(FVector(K.Reach.X*170, K.Reach.Y*170, K.Size.Z*93) * Prop.Scale);
				Objects.Add({Base, Half, Lamp ? Bulb : FVector::ZeroVector, Q});
			}
		}
		TArray<UInstancedStaticMeshComponent*>& Made = Tiles.FindOrAdd(Tile);
		for (int32 K = 0; K < ByKind.Num(); K++)
		{
			if (ByKind[K].IsEmpty()) continue;
			// Nanite draws its own detail; the rest want the hierarchy's culling.
			UInstancedStaticMeshComponent* Part = Meshes[K]->IsNaniteEnabled()
				? NewObject<UInstancedStaticMeshComponent>(this, NAME_None, RF_Transient)
				: NewObject<UHierarchicalInstancedStaticMeshComponent>(this, NAME_None, RF_Transient);
			Part->SetStaticMesh(Meshes[K]);
			Part->SetupAttachment(RootComponent);
			Part->SetRelativeLocation(ShipData::ToUE((Tile.X + 0.5) * kTile, 0, (Tile.Y + 0.5) * kTile));
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCanEverAffectNavigation(false);
			Part->bAffectDistanceFieldLighting = false;
			Part->SetCullDistances(0, static_cast<int32>(Culls[K] * 100));
			// Flat things cast no shadow worth drawing, nor wires (too thin for the shadow map).
			const FString& Role = P.Kinds[K].Role;
			Part->SetCastShadow(!(Role == TEXT("decal") || Role == TEXT("manhole") || Role == TEXT("towel") || Role == TEXT("leaves") || K == P.WireKind));
			if (K == P.WireKind && WireMaterial) Part->SetMaterial(0, WireMaterial);
			Part->RegisterComponent();
			Part->AddInstances(ByKind[K], false, false, false);
			Made.Add(Part);
			Parts.Add(Part);
		}
	}

	// Tiles gone far behind: cleared.
	for (auto It = Tiles.CreateIterator(); It; ++It)
	{
		if (Far(It.Key()) <= kDrop) continue;
		Roadside.Remove(It.Key());
		for (UInstancedStaticMeshComponent* Part : It.Value())
		{
			Parts.RemoveSingleSwap(Part);
			Part->DestroyComponent();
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
		Tiles.Add(Tile);  // (furnished when it is ready; empty till then)
		Pending.Add(Tile, Async(EAsyncExecution::ThreadPool, [Shared, Tile] { return Shared->Make(Tile.X, Tile.Y); }));
	}
}

void AShipProps::Street(const FVector& At, double Night, bool Active)
{
	// Keep the instance meshes cheap. Only the nearby posts need bodies.
	if (!Active)
	{
		for (auto& Box : Obstacles) Box->DestroyComponent();
		for (auto& Light : Lights) Light->DestroyComponent();
		Obstacles.Reset();
		Lights.Reset();
		bStreetDirty = true;
		return;
	}
	if (bStreetDirty || FVector::DistSquared2D(At, LastStreet) > FMath::Square(1800.0))
	{
		bStreetDirty = false;
		LastStreet = At;
		int32 Count = 0;
		TArray<FVector> Lamps;
		const ss::Vec3 Sim = ShipData::FromUE(At);
		const FIntPoint T = FPlace::Cell(Sim.x, Sim.z, kTile);
		for (int32 X = T.X-1; X <= T.X+1; X++)
			for (int32 Z = T.Y-1; Z <= T.Y+1; Z++)
			{
				const auto* Items = Roadside.Find(FIntPoint(X,Z));
				if (!Items) continue;
				for (const FRoadside& Item : *Items)
				{
					if (FVector::DistSquared2D(At, Item.Foot) > FMath::Square(7200.0)) continue;
					if (!Item.Lamp.IsZero()) Lamps.Add(Item.Lamp);
					if (Count == Obstacles.Num())
					{
						UBoxComponent* Box = NewObject<UBoxComponent>(this, NAME_None, RF_Transient);
						Box->SetGenerateOverlapEvents(false);
						Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
						Box->SetCollisionResponseToAllChannels(ECR_Ignore);
						Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
						Box->SetCollisionResponseToChannel(ECC_Vehicle, ECR_Block);
						Box->SetCanEverAffectNavigation(false);
						Box->RegisterComponent();
						Obstacles.Add(Box);
					}
					auto& Box = Obstacles[Count++];
					Box->SetBoxExtent(Item.Half, false);
					Box->SetWorldLocationAndRotation(Item.Foot + FVector(0,0,Item.Half.Z), Item.Facing);
					Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
				}
			}
		while (Count < Obstacles.Num()) Obstacles[Count++]->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Lamps.Sort([&](const FVector& A, const FVector& B) { return FVector::DistSquared(A,At) < FVector::DistSquared(B,At); });
		const int32 N = FMath::Min(10, Lamps.Num());
		while (Lights.Num() > N) Lights.Pop()->DestroyComponent();
		for (int32 I = 0; I < N; I++)
		{
			if (I == Lights.Num())
			{
				auto* Light = NewObject<UPointLightComponent>(this, NAME_None, RF_Transient);
				Light->SetCastShadows(false);
				Light->SetAttenuationRadius(2400);
				Light->SetSourceRadius(32);
				Light->SetLightColor(FLinearColor(1, .79f, .61f));
				Light->SetIntensityUnits(ELightUnits::Candelas);
				Light->RegisterComponent();
				Lights.Add(Light);
			}
			Lights[I]->SetWorldLocation(Lamps[I]);
		}
	}
	for (auto& Light : Lights) Light->SetIntensity(Night * 145);
}
