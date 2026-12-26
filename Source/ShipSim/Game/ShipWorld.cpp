#include "ShipWorld.h"

#include "ShipRocks.h"

#include "ShipLandmarks.h"

#include "Materials/MaterialInstanceDynamic.h"
#include "Roads.h"
#include "ShipData.h"
#include "Surf.h"
#include "World.h"

#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

AShipWorld::AShipWorld()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	PrimaryActorTick.bCanEverTick = true;
}

// Built whenever the actor appears (loaded or spawned), never saved.
void AShipWorld::PostRegisterAllComponents()
{
	Super::PostRegisterAllComponents();
	if (GetWorld() && !IsTemplate() && Parts.IsEmpty()) Build();
}

// land.bin (Tools/export/world.mjs): int32 mesh count, then each mesh as
// float64 originX, originZ; int32 vertices, indices; float32 position[3n];
// uint8 colour[4n]; int32 index[].
void AShipWorld::Build()
{
	for (UProceduralMeshComponent* Part : Parts)
		if (Part) Part->DestroyComponent();
	Parts.Reset();
	Walls.Reset();
	IsBuilding.Reset();

	// The roads first: the city's boxes are kept off them.
	std::vector<ss::RoadStrip> Strips;
	LoadRoads(Strips);
	TMap<int64, TArray<int32>> StripGrid;  // 100 m squares
	constexpr double kStripCell = 100;
	const auto CellKey = [](int64 A, int64 B) { return (A + 100000) * 400000 + B; };
	for (int32 I = 0; I < static_cast<int32>(Strips.size()); I++)
	{
		const ss::RoadStrip& S = Strips[I];
		for (int64 A = FMath::FloorToInt64((FMath::Min(S.ax, S.bx) - S.half) / kStripCell); A <= FMath::FloorToInt64((FMath::Max(S.ax, S.bx) + S.half) / kStripCell); A++)
			for (int64 B = FMath::FloorToInt64((FMath::Min(S.az, S.bz) - S.half) / kStripCell); B <= FMath::FloorToInt64((FMath::Max(S.az, S.bz) + S.half) / kStripCell); B++)
				StripGrid.FindOrAdd(CellKey(A, B)).Add(I);
	}
	// Does a box of half sizes (HX, HZ) round (X, Z) stand on a road?
	const auto OnRoad = [&](double X, double Z, double HX, double HZ) {
		const TArray<int32>* Near = StripGrid.Find(CellKey(FMath::FloorToInt64(X / kStripCell), FMath::FloorToInt64(Z / kStripCell)));
		if (!Near) return false;
		for (int32 I : *Near)
		{
			const ss::RoadStrip& S = Strips[I];
			const double DX = S.bx - S.ax, DZ = S.bz - S.az;
			const double L2 = DX * DX + DZ * DZ;
			const double T = L2 > 0 ? FMath::Clamp(((X - S.ax) * DX + (Z - S.az) * DZ) / L2, 0.0, 1.0) : 0;
			if (FMath::Square(X - S.ax - DX * T) + FMath::Square(Z - S.az - DZ * T) < FMath::Square(S.half + 0.35 * (HX + HZ))) return true;
		}
		return false;
	};
	// Is (X, Z) within R of a road on land?
	const auto NearRoad = [&](double X, double Z, double R) {
		const int64 CA = FMath::FloorToInt64(X / kStripCell), CB = FMath::FloorToInt64(Z / kStripCell);
		const int64 Reach = FMath::CeilToInt64(R / kStripCell);
		for (int64 A = CA - Reach; A <= CA + Reach; A++)
			for (int64 B = CB - Reach; B <= CB + Reach; B++)
				if (const TArray<int32>* Near = StripGrid.Find(CellKey(A, B)))
					for (int32 I : *Near)
					{
						const ss::RoadStrip& S = Strips[I];
						const double DX = S.bx - S.ax, DZ = S.bz - S.az;
						const double L2 = DX * DX + DZ * DZ;
						const double T = L2 > 0 ? FMath::Clamp(((X - S.ax) * DX + (Z - S.az) * DZ) / L2, 0.0, 1.0) : 0;
						if (FMath::Square(X - S.ax - DX * T) + FMath::Square(Z - S.az - DZ * T) < FMath::Square(S.half + R)) return true;
					}
		return false;
	};
	// Seawalls: the town's shores are concrete bulkheads, not sand. (The scans are
	// licensed and may be missing: then the shore stays as it was.)
	UMaterialInterface* WallMaterial = LoadObject<UTexture>(nullptr, TEXT("/Game/Textures/Ground/T_OldConcrete_C.T_OldConcrete_C"))
		? LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Seawall.M_Seawall")) : nullptr;
	int32 Cleared = 0, Landmarked = 0, Walled = 0, ShorePoints = 0;

	TArray<uint8> Bytes;
	if (!ShipData::LoadBytes(TEXT("land.bin"), Bytes)) return;
	UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Land.M_Land"));
	// The islands' tops: their colour with the grain of scanned grass (setup.py "roads").
	UMaterialInterface* Ground = LoadObject<UTexture>(nullptr, TEXT("/Game/Textures/Ground/T_Lawn_C.T_Lawn_C"))
		? LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Ground.M_Ground")) : nullptr;

	int64 At = 0;
	const auto Read = [&](void* Out, int64 Size) {
		if (At + Size > Bytes.Num()) return false;
		FMemory::Memcpy(Out, Bytes.GetData() + At, Size);
		At += Size;
		return true;
	};
	int32 Count = 0;
	Read(&Count, 4);
	FLinearColor Land(0.2f, 0.24f, 0.094f);  // the last island top's colour, for its beach's inland edge
	const ss::World& World = ShipData::World();
	const int32 Islands = static_cast<int32>(World.coast.size());
	for (int32 M = 0; M < Count; M++)
	{
		double Origin[2];
		int32 NumVerts = 0, NumIndices = 0;
		if (!Read(Origin, 16) || !Read(&NumVerts, 4) || !Read(&NumIndices, 4)) break;
		// Each island's top, then its beach (three rows round it): the beach is
		// built here instead (BuildShore), wide and sandy where the shore is a beach.
		const bool bBeach = M < 2 * Islands && M % 2 == 1 && NumVerts == 3 * static_cast<int32>(World.coast[M / 2].pts.size() / 2);
		if (bBeach)
		{
			At += static_cast<int64>(NumVerts) * 16 + static_cast<int64>(NumIndices) * 4;
			// (The beach material, or the land's if it has not been made.)
			UMaterialInterface* Sand = BeachMaterial();
			const ss::CoastPoly& Poly = World.coast[M / 2];
			TArray<uint8> Wall;
			Wall.SetNumZeroed(static_cast<int32>(Poly.pts.size() / 2));
			// An edge of an ordinary shore is a seawall where the survey of the real shore
			// nearest it says so (NOAA's, Tools/rocks/build.py); where it says riprap,
			// rock, mangroves or sand, not. Elsewhere it is walled where most of it runs
			// within 300 m of a road, sampled every 20 m: in town (with its waterfront
			// parks), not along the mangroves and nature parks.
			if (WallMaterial)
				for (int32 I = 0; I < Wall.Num(); I++)
				{
					const int32 J = (I + 1) % Wall.Num();
					const bool bBeachy = (I < static_cast<int32>(Poly.beach.size()) && Poly.beach[I] > 0.05f)
						|| (J < static_cast<int32>(Poly.beach.size()) && Poly.beach[J] > 0.05f);
					if (bBeachy) continue;
					const int32 Surveyed = AShipRocks::EdgeKind(M / 2, I);
					if (Surveyed == 4 || Surveyed == 5)  // a seawall (with a riprap toe)
					{
						Wall[I] = 1;
						Walled++;
						continue;
					}
					if (Surveyed != 0 && Surveyed != 9) continue;  // (9: the Bahamas' ironshore, guessed)
					const double AX = Poly.pts[2 * I], AZ = Poly.pts[2 * I + 1], BX = Poly.pts[2 * J], BZ = Poly.pts[2 * J + 1];
					const int32 Samples = FMath::Clamp(FMath::CeilToInt32(FMath::Sqrt(FMath::Square(BX - AX) + FMath::Square(BZ - AZ)) / 20), 1, 400);
					int32 Near = 0;
					for (int32 K = 0; K <= Samples; K++)
					{
						const double T = static_cast<double>(K) / Samples;
						Near += NearRoad(FMath::Lerp(AX, BX, T), FMath::Lerp(AZ, BZ, T), 300);
					}
					Wall[I] = Near >= 0.6 * (Samples + 1);
					Walled += Wall[I];
				}
			ShorePoints += Wall.Num();
			if (Walls.Num() < Islands) Walls.SetNum(Islands);
			Walls[M / 2] = Wall;
			BuildShore(Poly, Sand ? Sand : Material, Land, Wall, WallMaterial);
			continue;
		}
		TArray<float> Pos;
		TArray<uint8> Col;
		TArray<int32> Index;
		Pos.SetNumUninitialized(NumVerts * 3);
		Col.SetNumUninitialized(NumVerts * 4);
		Index.SetNumUninitialized(NumIndices);
		if (!Read(Pos.GetData(), Pos.Num() * 4) || !Read(Col.GetData(), Col.Num()) || !Read(Index.GetData(), Index.Num() * 4)) break;
		// A district of the city (after every island): leave out the boxes standing on a road.
		if (M >= 2 * Islands && NumVerts > 0 && NumVerts % 24 == 0 && NumIndices == NumVerts / 24 * 36 && !Strips.empty())
		{
			int32 Kept = 0;
			for (int32 Box = 0; Box < NumVerts / 24; Box++)
			{
				double MinX = 1e30, MaxX = -1e30, MinZ = 1e30, MaxZ = -1e30;
				for (int32 V = Box * 24; V < Box * 24 + 24; V++)
				{
					MinX = FMath::Min(MinX, static_cast<double>(Pos[3 * V]));
					MaxX = FMath::Max(MaxX, static_cast<double>(Pos[3 * V]));
					MinZ = FMath::Min(MinZ, static_cast<double>(Pos[3 * V + 2]));
					MaxZ = FMath::Max(MaxZ, static_cast<double>(Pos[3 * V + 2]));
				}
				if (OnRoad(Origin[0] + (MinX + MaxX) / 2, Origin[1] + (MinZ + MaxZ) / 2, (MaxX - MinX) / 2, (MaxZ - MinZ) / 2))
				{
					Cleared++;
					continue;
				}
				// A real building modelled (Tools/landmarks) stands here instead.
				if (ShipLandmarks::Replaces(Origin[0] + (MinX + MaxX) / 2, Origin[1] + (MinZ + MaxZ) / 2))
				{
					Landmarked++;
					continue;
				}
				if (Kept != Box)
				{
					FMemory::Memmove(&Pos[Kept * 72], &Pos[Box * 72], 72 * sizeof(float));
					FMemory::Memmove(&Col[Kept * 96], &Col[Box * 96], 96);
					for (int32 K = 0; K < 36; K++) Index[Kept * 36 + K] = Index[Box * 36 + K] - (Box - Kept) * 24;
				}
				Kept++;
			}
			NumVerts = Kept * 24;
			NumIndices = Kept * 36;
			Pos.SetNum(NumVerts * 3);
			Col.SetNum(NumVerts * 4);
			Index.SetNum(NumIndices);
			if (Kept == 0) continue;
		}

		TArray<FVector> Verts, Normals;
		TArray<FLinearColor> Colors;
		TArray<FVector2D> UVs;
		Verts.SetNum(NumVerts);
		Normals.SetNumZeroed(NumVerts);
		Colors.SetNum(NumVerts);
		for (int32 I = 0; I < NumVerts; I++)
		{
			Verts[I] = ShipData::ToUE(Pos[3 * I], Pos[3 * I + 1], Pos[3 * I + 2]);
			Colors[I] = FLinearColor(Col[4 * I] / 255.f, Col[4 * I + 1] / 255.f, Col[4 * I + 2] / 255.f, 0.f);  // alpha: dry (M_Land)
		}
		if (M % 2 == 0 && NumVerts > 0) Land = Colors[0];  // (an island's top is all one colour)
		for (int32 I = 0; I + 2 < NumIndices; I += 3)
		{
			const int32 A = Index[I], B = Index[I + 1], C = Index[I + 2];
			// Unreal's front-face convention.
			const FVector N = FVector::CrossProduct(Verts[B] - Verts[C], Verts[A] - Verts[C]);
			Normals[A] += N;
			Normals[B] += N;
			Normals[C] += N;
		}
		for (FVector& N : Normals) N = N.GetSafeNormal(1e-8, FVector::UpVector);

		UProceduralMeshComponent* Part = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
		Part->SetupAttachment(RootComponent);
		Part->SetRelativeLocation(ShipData::ToUE(Origin[0], 0, Origin[1]));
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->RegisterComponent();
		Part->CreateMeshSection_LinearColor(0, Verts, Index, Normals, UVs, Colors, TArray<FProcMeshTangent>(), false, false);
		UMaterialInterface* Use = M < 2 * Islands && M % 2 == 0 && Ground ? Ground : Material;
		if (Use) Part->SetMaterial(0, Use);
		Parts.Add(Part);
		// The city's districts come after the land, each a set of unit boxes (24 corners, 36 indices a box).
		IsBuilding.Add(NumVerts > 0 && NumVerts % 24 == 0 && NumIndices == NumVerts / 24 * 36);
	}
	if (Cleared) UE_LOG(LogTemp, Display, TEXT("SHIPSIM roads: %d of the city's boxes stood on a road and are left out"), Cleared);
	if (Landmarked) UE_LOG(LogTemp, Display, TEXT("SHIPSIM landmarks: %d of the city's boxes give way to them"), Landmarked);
	if (Walled) UE_LOG(LogTemp, Display, TEXT("SHIPSIM shore: %d of %d edges of the coastline walled"), Walled, ShorePoints);
	// Only the last run of box meshes is the city: a piece of land can't be mistaken for it.
	bool bCity = true;
	for (int32 I = IsBuilding.Num() - 1; I >= 0; I--)
	{
		bCity = bCity && IsBuilding[I];
		IsBuilding[I] = bCity;
	}
}

// The shore round an island (SimCore/Surf's rows): on a sandy beach a dune,
// tens of metres of dry sand, the beach face down to the water and the sea bed
// shelving off it; elsewhere the narrow edge the browser draws.
//
// For the beach material (Tools/unreal/beach.hlsl) each vertex carries where it
// lies on the shore, as exactly as the mesh's half-float UVs allow: UV0 the way
// out to sea and UV3 the way along the shore (sim x, z), UV1 metres along the
// coast (in whole 64s, then the rest: wrapped at 4000 m, a multiple of every
// pattern's repeat, and each edge has its own vertices so the wrap falls
// between edges), UV2 metres off the coastline and how much a beach it is.
void AShipWorld::BuildShore(const ss::CoastPoly& P, UMaterialInterface* Material, const FLinearColor& Land, const TArray<uint8>& Wall,
	UMaterialInterface* WallMaterial)
{
	const int32 N = static_cast<int32>(P.pts.size() / 2);
	if (N < 3 || P.beach.size() != static_cast<size_t>(N)) return;
	const std::vector<ss::surf::ShoreRow>& Rows = ss::surf::ShoreRows();
	const int32 R = static_cast<int32>(Rows.size());
	const double CX = (P.minX + P.maxX) / 2, CZ = (P.minZ + P.maxZ) / 2;
	// A small island has no room for the whole dune and dry sand inland.
	const double Inland = FMath::Clamp(FMath::Sqrt(FMath::Max(P.area, 0.0)) / 600, 0.2, 1.0);

	// Each point of the coastline: its rows (shared by the edges either side).
	TArray<FVector> Pos, Normals;
	TArray<FLinearColor> Colors;
	TArray<double> RowD;           // metres off the coastline, before the corner's stretch
	TArray<double> OutX, OutZ, Wt; // the way out to sea; how much a beach
	TArray<double> Along;          // metres along the coastline to this point
	TArray<double> MiterAt;        // the corner's stretch
	Pos.Reserve(N * R);
	double Run = 0;
	for (int32 I = 0; I < N; I++)
	{
		const double X = P.pts[2 * I], Z = P.pts[2 * I + 1];
		const int32 Prev = (I + N - 1) % N, Next = (I + 1) % N;
		Along.Add(Run);
		Run += FMath::Sqrt(FMath::Square(P.pts[2 * Next] - X) + FMath::Square(P.pts[2 * Next + 1] - Z));
		// Out to sea along the bisector of the two edges' outward normals, a
		// little further at a corner so the rows stay parallel to the shore.
		const auto Outward = [&](int32 A, int32 B, double& NX, double& NZ) {
			const double DX = P.pts[2 * B] - P.pts[2 * A], DZ = P.pts[2 * B + 1] - P.pts[2 * A + 1];
			const double L = FMath::Max(FMath::Sqrt(DX * DX + DZ * DZ), 1e-6);
			NX = -DZ / L * P.outward;
			NZ = DX / L * P.outward;
		};
		double AX, AZ, BX, BZ;
		Outward(Prev, I, AX, AZ);
		Outward(I, Next, BX, BZ);
		double NX = AX + BX, NZ = AZ + BZ;
		const double NL = FMath::Sqrt(NX * NX + NZ * NZ);
		if (NL < 1e-6)
		{
			NX = BX;
			NZ = BZ;
		}
		else
		{
			NX /= NL;
			NZ /= NL;
		}
		OutX.Add(NX);
		OutZ.Add(NZ);
		const double Miter = 1 / FMath::Max(NX * BX + NZ * BZ, 0.5);
		const double W = FMath::Clamp(static_cast<double>(P.beach[I]), 0.0, 1.0);
		Wt.Add(W);
		MiterAt.Add(Miter);
		for (int32 K = 0; K < R; K++)
		{
			const ss::surf::ShoreRow& Row = Rows[K];
			const double D = FMath::Lerp(Row.plainD, Row.beachD * (Row.beachD < 0 ? Inland : 1.0), W);
			const double H = FMath::Lerp(Row.plainH, Row.beachH, W);
			const double PX = X + NX * D * Miter, PZ = Z + NZ * D * Miter;
			Pos.Add(ShipData::ToUE(PX - CX, H, PZ - CZ));
			RowD.Add(D);
			Normals.Add(FVector::ZeroVector);
			// The first two rows are the land's own colour, so the beach runs into it unseen.
			const float* BC = Row.beachColour;
			const float Back[4] = {Land.R, Land.G, Land.B, BC[3]};
			if (K < 2) BC = Back;
			Colors.Add(FLinearColor(
				FMath::Lerp(Row.plainColour[0], BC[0], static_cast<float>(W)),
				FMath::Lerp(Row.plainColour[1], BC[1], static_cast<float>(W)),
				FMath::Lerp(Row.plainColour[2], BC[2], static_cast<float>(W)),
				FMath::Lerp(Row.plainColour[3], BC[3], static_cast<float>(W))));
		}
	}
	// Smooth normals over the shared points, faces between neighbouring rows
	// along each edge (none where the land runs off the map), turned to face up.
	const auto Up = [&](int32& A, int32& B, int32& C) {
		const FVector Nn = FVector::CrossProduct(Pos[B] - Pos[C], Pos[A] - Pos[C]);
		if (Nn.Z < 0) Swap(B, C);
		return FVector::CrossProduct(Pos[B] - Pos[C], Pos[A] - Pos[C]);
	};
	const auto Edge = [&](int32 I) { return !(I < static_cast<int32>(P.cut.size()) && P.cut[I]); };
	for (int32 I = 0; I < N; I++)
	{
		if (!Edge(I)) continue;
		const int32 J = (I + 1) % N;
		for (int32 K = 0; K + 1 < R; K++)
		{
			int32 Tris[2][3] = {{I * R + K, I * R + K + 1, J * R + K}, {J * R + K, I * R + K + 1, J * R + K + 1}};
			for (auto& T : Tris)
			{
				const FVector Nn = Up(T[0], T[1], T[2]);
				for (int32 V : T) Normals[V] += Nn;
			}
		}
	}
	for (FVector& Nn : Normals) Nn = Nn.GetSafeNormal(1e-8, FVector::UpVector);

	// Then each edge on its own vertices.
	TArray<FVector> Verts, Norms;
	TArray<FLinearColor> Cols;
	TArray<FVector2D> UV0, UV1, UV2, UV3;
	TArray<int32> Index, WallIndex;
	for (int32 I = 0; I < N; I++)
	{
		if (!Edge(I)) continue;
		const int32 J = (I + 1) % N;
		// A seawall: the ordinary shore's 8 m of sand down to the water stood up
		// nearly on end (the land's edge stays where it was), on this edge's own
		// vertices, its normals its own.
		const bool bWalled = WallMaterial && Wall.IsValidIndex(I) && Wall[I] && Wt[I] <= 0.05 && Wt[J] <= 0.05;
		TArray<int32>& Into = bWalled ? WallIndex : Index;
		const double Start = FMath::Fmod(Along[I], 4000.0);
		const double Length = (J == 0 ? Run : Along[J]) - Along[I];
		// Along the shore: the way the edge runs, square to the way out.
		const double EX = P.pts[2 * J] - P.pts[2 * I], EZ = P.pts[2 * J + 1] - P.pts[2 * I + 1];
		const int32 Base = Verts.Num();
		for (int32 End = 0; End < 2; End++)
		{
			const int32 V = End ? J : I;
			const double A = Start + (End ? Length : 0);
			const double Whole = FMath::FloorToDouble(A / 64);
			double TX = OutZ[V], TZ = -OutX[V];
			if (TX * EX + TZ * EZ < 0)
			{
				TX = -TX;
				TZ = -TZ;
			}
			for (int32 K = 0; K < R; K++)
			{
				const double D = RowD[V * R + K];
				const double Back = bWalled && Rows[K].plainD > 0 && Rows[K].plainD <= 8.5 ? 0.9 * D : 0;
				Verts.Add(Pos[V * R + K] - ShipData::ToUE(OutX[V] * Back * MiterAt[V], 0, OutZ[V] * Back * MiterAt[V]));
				Norms.Add(Normals[V * R + K]);
				Cols.Add(Colors[V * R + K]);
				UV0.Add(FVector2D(OutX[V], OutZ[V]));
				UV1.Add(FVector2D(Whole, A - 64 * Whole));
				UV2.Add(FVector2D(D - Back, Wt[V]));
				UV3.Add(FVector2D(TX, TZ));
			}
		}
		for (int32 K = 0; K + 1 < R; K++)
		{
			int32 Tris[2][3] = {{Base + K, Base + K + 1, Base + R + K}, {Base + R + K, Base + K + 1, Base + R + K + 1}};
			for (auto& T : Tris)
			{
				const FVector Nn = FVector::CrossProduct(Verts[T[1]] - Verts[T[2]], Verts[T[0]] - Verts[T[2]]);
				if (Nn.Z < 0) Swap(T[1], T[2]);
				Into.Append({T[0], T[1], T[2]});
			}
		}
		if (bWalled)
		{
			for (int32 V = Base; V < Base + 2 * R; V++) Norms[V] = FVector::ZeroVector;
			for (int32 T = Into.Num() - 6 * (R - 1); T < Into.Num(); T += 3)
			{
				const FVector Nn = FVector::CrossProduct(Verts[Into[T + 1]] - Verts[Into[T + 2]], Verts[Into[T]] - Verts[Into[T + 2]]);
				for (int32 K = 0; K < 3; K++) Norms[Into[T + K]] += Nn;
			}
			for (int32 V = Base; V < Base + 2 * R; V++) Norms[V] = Norms[V].GetSafeNormal(1e-8, FVector::UpVector);
		}
	}

	UProceduralMeshComponent* Part = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
	Part->SetupAttachment(RootComponent);
	Part->SetRelativeLocation(ShipData::ToUE(CX, 0, CZ));
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->RegisterComponent();
	// Each section with only the vertices its triangles use.
	const auto Section = [&](int32 Slot, const TArray<int32>& Tris, UMaterialInterface* Mat) {
		if (Tris.IsEmpty()) return;
		TArray<int32> Remap, SIndex;
		Remap.Init(-1, Verts.Num());
		TArray<FVector> SV, SN;
		TArray<FLinearColor> SC;
		TArray<FVector2D> S0, S1, S2, S3;
		SIndex.Reserve(Tris.Num());
		for (int32 V : Tris)
		{
			if (Remap[V] < 0)
			{
				Remap[V] = SV.Num();
				SV.Add(Verts[V]);
				SN.Add(Norms[V]);
				SC.Add(Cols[V]);
				S0.Add(UV0[V]);
				S1.Add(UV1[V]);
				S2.Add(UV2[V]);
				S3.Add(UV3[V]);
			}
			SIndex.Add(Remap[V]);
		}
		Part->CreateMeshSection_LinearColor(Slot, SV, SIndex, SN, S0, S1, S2, S3, SC, TArray<FProcMeshTangent>(), false, false);
		if (Mat) Part->SetMaterial(Slot, Mat);
	};
	if (WallIndex.IsEmpty())
	{
		Part->CreateMeshSection_LinearColor(0, Verts, Index, Norms, UV0, UV1, UV2, UV3, Cols, TArray<FProcMeshTangent>(), false, false);
		if (Material) Part->SetMaterial(0, Material);
	}
	else
	{
		Section(0, Index, Material);
		Section(1, WallIndex, WallMaterial);
	}
	Parts.Add(Part);
	IsBuilding.Add(false);
}

void AShipWorld::LoadRoads(std::vector<ss::RoadStrip>& Strips)
{
	for (TPair<int64, TObjectPtr<UProceduralMeshComponent>>& Part : RoadParts)
		if (Part.Value) Part.Value->DestroyComponent();
	RoadParts.Reset();
	RoadEmpty.Reset();
	RoadPending.Reset();
	RoadAt = FVector2D(1e12, 1e12);
	Roads.reset();
	RoadFit.reset();
	Paved.reset();
	PavedFit.reset();

	// Testing: -ShipNoRoads leaves them out (to measure what they cost).
	if (FParse::Param(FCommandLine::Get(), TEXT("ShipNoRoads"))) return;
	TArray<uint8> Bytes;
	auto Set = std::make_shared<ss::RoadSet>();
	if (!ShipData::LoadBytes(TEXT("roads.bin"), Bytes) || !Set->Load(Bytes.GetData(), Bytes.Num())) return;
	const double Start = FPlatformTime::Seconds();
	RoadFit = std::make_shared<ss::roads::Fitted>(ss::roads::FitAll(*Set, ShipData::World()));
	Strips = ss::roads::Strips(*Set, *RoadFit);
	Roads = Set;
	auto Ground = std::make_shared<ss::PavedSet>();
	if (ShipData::LoadBytes(TEXT("paved.bin"), Bytes) && Ground->Load(Bytes.GetData(), Bytes.Num()))
	{
		PavedFit = std::make_shared<ss::roads::Fitted>(ss::roads::FitPaved(*Ground, ShipData::World()));
		Paved = Ground;
	}
	// The scans are licensed and not in git (README, Roads): without them M_Road
	// can't compile, so the roads are drawn in M_Land's flat grey instead.
	if (LoadObject<UTexture>(nullptr, TEXT("/Game/Textures/Ground/T_AspMain_C.T_AspMain_C")))
		RoadMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Road.M_Road"));
	if (!RoadMaterial) RoadMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Land.M_Land"));
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM roads: %d roads, %d points, %d paved areas fitted to the coast in %.0f ms"), static_cast<int32>(Set->roads.size()),
		static_cast<int32>(Set->x.size()), Paved ? static_cast<int32>(Paved->areas.size()) : 0, 1000 * (FPlatformTime::Seconds() - Start));
}

void AShipWorld::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APlayerController* Controller = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	if (Roads && Controller && Controller->PlayerCameraManager) UpdateRoads(Controller->PlayerCameraManager->GetCameraLocation());
}

void AShipWorld::UpdateRoads(const FVector& Camera)
{
	using namespace ss::roads;
	const ss::Vec3 C = ShipData::FromUE(Camera);
	const auto Centre = [](int64 Key, int32& Tier) {
		Tier = static_cast<int32>(Key % 2);
		const int64 Q = Key / 2;
		return FVector2D((Q / 200003 - 100000 + 0.5) * kSquare, (Q % 200003 - 100000 + 0.5) * kSquare);
	};
	// What is wanted, once the camera has gone 200 m: the nearest squares first,
	// and those far behind let go of (past another 1.5 km, so none come and go).
	if (FVector2D::Distance(RoadAt, FVector2D(C.x, C.z)) > 200)
	{
		RoadAt = FVector2D(C.x, C.z);
		const double Radius[2] = {FMath::Min(RoadDraw, 8000.0), FMath::Min(RoadDraw, 3000.0)};
		const double Keep[2] = {Radius[0] + 1500, Radius[1] + 1500};
		const std::unordered_set<long long> Wanted = Around(C.x, C.z, Radius), Kept = Around(C.x, C.z, Keep);
		for (auto It = RoadParts.CreateIterator(); It; ++It)
			if (!Kept.count(It->Key))
			{
				if (It->Value) It->Value->DestroyComponent();
				It.RemoveCurrent();
			}
		for (auto It = RoadEmpty.CreateIterator(); It; ++It)
			if (!Kept.count(*It)) It.RemoveCurrent();
		RoadPending.Reset();
		for (long long Key : Wanted)
			if (!RoadParts.Contains(Key) && !RoadEmpty.Contains(Key)) RoadPending.Add(Key);
		const FVector2D At = RoadAt;
		RoadPending.Sort([&](int64 A, int64 B) {
			int32 TA, TB;
			return FVector2D::DistSquared(Centre(A, TA), At) > FVector2D::DistSquared(Centre(B, TB), At);
		});
	}
	if (RoadPending.IsEmpty()) return;

	// A few squares a frame, nearest first.
	std::unordered_set<long long> Now;
	for (int32 I = 0; I < 4 && !RoadPending.IsEmpty(); I++) Now.insert(RoadPending.Pop(EAllowShrinking::No));
	const std::vector<ss::RoadMesh> Meshes = ss::roads::Build(*Roads, *RoadFit, &Now, nullptr, Paved.get(), PavedFit.get());
	for (const ss::RoadMesh& Mesh : Meshes)
	{
		RoadParts.Add(Mesh.key, MakeRoadPart(Mesh));
		Now.erase(Mesh.key);
	}
	for (long long Key : Now) RoadEmpty.Add(Key);
}

UProceduralMeshComponent* AShipWorld::MakeRoadPart(const ss::RoadMesh& Mesh)
{
	const int32 N = Mesh.Vertices();
	TArray<FVector> Verts, Normals;
	TArray<FVector2D> UV0, UV1, UV2, UV3;
	Verts.SetNumUninitialized(N);
	Normals.SetNumUninitialized(N);
	UV0.SetNumUninitialized(N);
	UV1.SetNumUninitialized(N);
	UV2.SetNumUninitialized(N);
	UV3.SetNumUninitialized(N);
	for (int32 I = 0; I < N; I++)
	{
		Verts[I] = ShipData::ToUE(Mesh.pos[3 * I], Mesh.pos[3 * I + 1], Mesh.pos[3 * I + 2]);
		Normals[I] = ShipData::DirToUE(ss::Vec3(Mesh.normal[3 * I], Mesh.normal[3 * I + 1], Mesh.normal[3 * I + 2]));
		UV0[I] = FVector2D(Mesh.uv0[2 * I], Mesh.uv0[2 * I + 1]);
		UV1[I] = FVector2D(Mesh.uv1[2 * I], Mesh.uv1[2 * I + 1]);
		UV2[I] = FVector2D(Mesh.uv2[2 * I], Mesh.uv2[2 * I + 1]);
		UV3[I] = FVector2D(Mesh.uv3[2 * I], Mesh.uv3[2 * I + 1]);
	}
	// Sim to Unreal axes turns the triangles over: each faces the way its normals do.
	TArray<int32> Index(Mesh.index.data(), static_cast<int32>(Mesh.index.size()));
	for (int32 I = 0; I + 2 < Index.Num(); I += 3)
	{
		const FVector Face = FVector::CrossProduct(Verts[Index[I + 1]] - Verts[Index[I + 2]], Verts[Index[I]] - Verts[Index[I + 2]]);
		if (FVector::DotProduct(Face, Normals[Index[I]] + Normals[Index[I + 1]] + Normals[Index[I + 2]]) < 0) Swap(Index[I + 1], Index[I + 2]);
	}
	UProceduralMeshComponent* Part = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
	Part->SetupAttachment(RootComponent);
	Part->SetRelativeLocation(ShipData::ToUE(Mesh.ox, 0, Mesh.oz));
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// Flat streets have no shadow worth drawing; bridges and causeways do.
	Part->SetCastShadow(Mesh.tier == 0);
	// Streets are lost to the eye from the water within a few kilometres.
	Part->SetCullDistance(static_cast<float>(100 * (Mesh.tier == 0 ? RoadDraw : FMath::Min(RoadDraw, 4000.0))));
	Part->RegisterComponent();
	// Without the scans (M_Land in M_Road's place) each surface in a flat colour.
	TArray<FLinearColor> Colors;
	if (RoadMaterial && RoadMaterial->GetFName() == FName(TEXT("M_Land")))
	{
		static const FLinearColor Plain[5] = {{0.05f, 0.05f, 0.05f}, {0.08f, 0.08f, 0.08f}, {0.2f, 0.19f, 0.17f}, {0.35f, 0.34f, 0.32f}, {0.3f, 0.3f, 0.27f}};
		Colors.SetNumUninitialized(N);
		for (int32 I = 0; I < N; I++)
		{
			Colors[I] = Plain[FMath::Clamp(FMath::RoundToInt(Mesh.uv2[2 * I + 1]), 0, 4)];
			Colors[I].A = 0;  // dry (M_Land)
		}
	}
	Part->CreateMeshSection_LinearColor(0, Verts, Index, Normals, UV0, UV1, UV2, UV3, Colors, TArray<FProcMeshTangent>(), false, false);
	if (RoadMaterial) Part->SetMaterial(0, RoadMaterial);
	return Part;
}

UMaterialInstanceDynamic* AShipWorld::BeachMaterial()
{
	if (!Beach)
	{
		UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Beach.M_Beach"));
		if (Base) Beach = UMaterialInstanceDynamic::Create(Base, this);
		// Testing: -ShipBeachTune=relief,contrast,wetband,debug[,seaweed,scrub] (M_Beach's
		// BeachTune and BeachMore; debug 1 paints wet red, the film green, the swash blue;
		// 2 the shore's coordinates; 3 seaweed red, scrub green, how overgrown blue).
		FString Text;
		if (Beach && FParse::Value(FCommandLine::Get(), TEXT("ShipBeachTune="), Text, false))
		{
			TArray<FString> Values;
			Text.ParseIntoArray(Values, TEXT(","));
			if (Values.Num() >= 4)
				Beach->SetVectorParameterValue(TEXT("BeachTune"), FLinearColor(FCString::Atof(*Values[0]), FCString::Atof(*Values[1]),
					FCString::Atof(*Values[2]), FCString::Atof(*Values[3])));
			if (Values.Num() >= 6)
				Beach->SetVectorParameterValue(TEXT("BeachMore"), FLinearColor(FCString::Atof(*Values[4]), FCString::Atof(*Values[5]), 0, 0));
		}
	}
	return Beach;
}

void AShipWorld::SetLook(double DrawMetres, bool bBuildings)
{
	for (int32 I = 0; I < Parts.Num(); I++)
	{
		if (!Parts[I]) continue;
		Parts[I]->SetCullDistance(static_cast<float>(DrawMetres * 100));
		Parts[I]->SetVisibility(!IsBuilding[I] || bBuildings);
	}
	// The roads' squares are made again for the new distance.
	if (RoadDraw != DrawMetres)
	{
		RoadDraw = DrawMetres;
		for (TPair<int64, TObjectPtr<UProceduralMeshComponent>>& Part : RoadParts)
			if (Part.Value) Part.Value->SetCullDistance(static_cast<float>(100 * (Part.Key % 2 == 0 ? RoadDraw : FMath::Min(RoadDraw, 4000.0))));
		RoadAt = FVector2D(1e12, 1e12);
	}
}

void AShipWorld::ClearStreetCollision()
{
	if (StreetFloor) StreetFloor->DestroyComponent();
	StreetFloor = nullptr;
}

void AShipWorld::StreetCollision(const FVector& At)
{
	// Only cook the walking/driving neighbourhood. Large land triangles can
	// span an entire island, so keep intersections even with no vertex inside.
	if (StreetFloor && FVector::DistSquared2D(At, StreetFloor->GetComponentLocation()) < FMath::Square(8000.0)) return;
	if (Roads) UpdateRoads(At);
	constexpr double Range = 16000;
	const FVector Origin(At.X, At.Y, 0);
	TArray<FVector> Verts;
	TArray<int32> Indices;
	const auto Copy = [&](UProceduralMeshComponent* Part) {
		if (!Part) return;
		const FVector D = Part->Bounds.Origin - Origin;
		const FVector Extent = Part->Bounds.BoxExtent;
		if (FMath::Abs(D.X) > Range + Extent.X || FMath::Abs(D.Y) > Range + Extent.Y) return;
		const FVector Off = Part->GetComponentLocation() - Origin;
		for (int32 S = 0; S < Part->GetNumSections(); ++S)
		{
			const FProcMeshSection* Section = Part->GetProcMeshSection(S);
			if (!Section) continue;
			const auto& Idx = Section->ProcIndexBuffer;
			const auto& V = Section->ProcVertexBuffer;
			for (int32 I = 0; I + 2 < Idx.Num(); I += 3)
			{
				const FVector A = Off + V[Idx[I]].Position;
				const FVector B = Off + V[Idx[I + 1]].Position;
				const FVector C = Off + V[Idx[I + 2]].Position;
				if (FMath::Min3(A.X, B.X, C.X) > Range || FMath::Max3(A.X, B.X, C.X) < -Range ||
					FMath::Min3(A.Y, B.Y, C.Y) > Range || FMath::Max3(A.Y, B.Y, C.Y) < -Range) continue;
				Indices.Add(Verts.Add(A));
				Indices.Add(Verts.Add(B));
				Indices.Add(Verts.Add(C));
			}
		}
	};
	for (const auto& Part : Parts) Copy(Part);
	for (const auto& Pair : RoadParts) Copy(Pair.Value);
	// Modelled hotels replace the ordinary box meshes. Use the same footprints
	// as the chart so open roads do not get blocked by oversized model bounds.
	for (const auto& B : ShipLandmarks::Buildings())
	{
		const FVector P = ShipData::ToUE(B.X, 2, B.Z) - Origin;
		if (P.Size2D() > Range * 1.42 + (B.HW + B.HD) * 100) continue;
		const FVector X = FVector(-B.S, B.C, 0) * (B.HW * 100);
		const FVector Y = FVector(-B.C, -B.S, 0) * (B.HD * 100);
		const FVector Base[] = {P-X-Y, P+X-Y, P+X+Y, P-X+Y};
		for (int32 I = 0; I < 4; ++I)
		{
			const int32 N = Verts.Num();
			const FVector H(0, 0, 2200);
			Verts.Append({Base[I], Base[(I+1)%4], Base[I]+H, Base[(I+1)%4]+H});
			Indices.Append({N, N+2, N+1, N+1, N+2, N+3});
		}
	}
	ClearStreetCollision();
	StreetFloor = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
	StreetFloor->SetupAttachment(RootComponent);
	StreetFloor->SetRelativeLocation(Origin);
	StreetFloor->SetHiddenInGame(true);
	StreetFloor->SetCastShadow(false);
	StreetFloor->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	StreetFloor->SetCollisionResponseToAllChannels(ECR_Ignore);
	for (ECollisionChannel Channel : {ECC_Pawn, ECC_Camera, ECC_Vehicle})
		StreetFloor->SetCollisionResponseToChannel(Channel, ECR_Block);
	StreetFloor->RegisterComponent();
	StreetFloor->CreateMeshSection(0, Verts, Indices, {}, {}, {}, {}, true);
}
