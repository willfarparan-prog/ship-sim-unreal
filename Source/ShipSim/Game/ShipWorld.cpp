#include "ShipWorld.h"

#include "Materials/MaterialInstanceDynamic.h"
#include "ShipData.h"
#include "Surf.h"
#include "World.h"

#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

AShipWorld::AShipWorld()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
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
	IsBuilding.Reset();

	TArray<uint8> Bytes;
	if (!ShipData::LoadBytes(TEXT("land.bin"), Bytes)) return;
	UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Land.M_Land"));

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
			BuildShore(World.coast[M / 2], Sand ? Sand : Material, Land);
			continue;
		}
		TArray<float> Pos;
		TArray<uint8> Col;
		TArray<int32> Index;
		Pos.SetNumUninitialized(NumVerts * 3);
		Col.SetNumUninitialized(NumVerts * 4);
		Index.SetNumUninitialized(NumIndices);
		if (!Read(Pos.GetData(), Pos.Num() * 4) || !Read(Col.GetData(), Col.Num()) || !Read(Index.GetData(), Index.Num() * 4)) break;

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
		if (Material) Part->SetMaterial(0, Material);
		Parts.Add(Part);
		// The city's districts come after the land, each a set of unit boxes (24 corners, 36 indices a box).
		IsBuilding.Add(NumVerts > 0 && NumVerts % 24 == 0 && NumIndices == NumVerts / 24 * 36);
	}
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
void AShipWorld::BuildShore(const ss::CoastPoly& P, UMaterialInterface* Material, const FLinearColor& Land)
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
	TArray<int32> Index;
	for (int32 I = 0; I < N; I++)
	{
		if (!Edge(I)) continue;
		const int32 J = (I + 1) % N;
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
				Verts.Add(Pos[V * R + K]);
				Norms.Add(Normals[V * R + K]);
				Cols.Add(Colors[V * R + K]);
				UV0.Add(FVector2D(OutX[V], OutZ[V]));
				UV1.Add(FVector2D(Whole, A - 64 * Whole));
				UV2.Add(FVector2D(RowD[V * R + K], Wt[V]));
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
				Index.Append({T[0], T[1], T[2]});
			}
		}
	}

	UProceduralMeshComponent* Part = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
	Part->SetupAttachment(RootComponent);
	Part->SetRelativeLocation(ShipData::ToUE(CX, 0, CZ));
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->RegisterComponent();
	Part->CreateMeshSection_LinearColor(0, Verts, Index, Norms, UV0, UV1, UV2, UV3, Cols, TArray<FProcMeshTangent>(), false, false);
	if (Material) Part->SetMaterial(0, Material);
	Parts.Add(Part);
	IsBuilding.Add(false);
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
}
