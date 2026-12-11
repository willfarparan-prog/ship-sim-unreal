#include "ShipWorld.h"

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
			BuildShore(World.coast[M / 2], Material);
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
void AShipWorld::BuildShore(const ss::CoastPoly& P, UMaterialInterface* Material)
{
	const int32 N = static_cast<int32>(P.pts.size() / 2);
	if (N < 3 || P.beach.size() != static_cast<size_t>(N)) return;
	const std::vector<ss::surf::ShoreRow>& Rows = ss::surf::ShoreRows();
	const int32 R = static_cast<int32>(Rows.size());
	const double CX = (P.minX + P.maxX) / 2, CZ = (P.minZ + P.maxZ) / 2;
	// A small island has no room for the whole dune and dry sand inland.
	const double Inland = FMath::Clamp(FMath::Sqrt(FMath::Max(P.area, 0.0)) / 600, 0.2, 1.0);

	TArray<FVector> Verts, Normals;
	TArray<FLinearColor> Colors;
	TArray<FVector2D> UVs;
	TArray<int32> Index;
	Verts.Reserve(N * R);
	for (int32 I = 0; I < N; I++)
	{
		const double X = P.pts[2 * I], Z = P.pts[2 * I + 1];
		const int32 Prev = (I + N - 1) % N, Next = (I + 1) % N;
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
		const double Miter = 1 / FMath::Max(NX * BX + NZ * BZ, 0.5);
		const double W = FMath::Clamp(static_cast<double>(P.beach[I]), 0.0, 1.0);
		for (const ss::surf::ShoreRow& Row : Rows)
		{
			double D = FMath::Lerp(Row.plainD, Row.beachD * (Row.beachD < 0 ? Inland : 1.0), W);
			const double H = FMath::Lerp(Row.plainH, Row.beachH, W);
			D *= Miter;
			const double PX = X + NX * D, PZ = Z + NZ * D;
			Verts.Add(ShipData::ToUE(PX - CX, H, PZ - CZ));
			Normals.Add(FVector::ZeroVector);
			Colors.Add(FLinearColor(
				FMath::Lerp(Row.plainColour[0], Row.beachColour[0], static_cast<float>(W)),
				FMath::Lerp(Row.plainColour[1], Row.beachColour[1], static_cast<float>(W)),
				FMath::Lerp(Row.plainColour[2], Row.beachColour[2], static_cast<float>(W)),
				FMath::Lerp(Row.plainColour[3], Row.beachColour[3], static_cast<float>(W))));
			// Metres on the ground, for a sand texture later (wrapped, for precision).
			UVs.Add(FVector2D(FMath::Fmod(PX, 4096.0), FMath::Fmod(PZ, 4096.0)));
		}
	}
	// Faces between neighbouring rows along each edge (none where the land runs off the map).
	const auto Tri = [&](int32 A, int32 B, int32 C) {
		const FVector Nn = FVector::CrossProduct(Verts[B] - Verts[C], Verts[A] - Verts[C]);
		if (Nn.Z >= 0) Index.Append({A, B, C});
		else Index.Append({A, C, B});
	};
	for (int32 I = 0; I < N; I++)
	{
		if (I < static_cast<int32>(P.cut.size()) && P.cut[I]) continue;
		const int32 J = (I + 1) % N;
		for (int32 K = 0; K + 1 < R; K++)
		{
			const int32 A = I * R + K, B = I * R + K + 1, C = J * R + K, D = J * R + K + 1;
			Tri(A, B, C);
			Tri(C, B, D);
		}
	}
	for (int32 I = 0; I + 2 < Index.Num(); I += 3)
	{
		const int32 A = Index[I], B = Index[I + 1], C = Index[I + 2];
		const FVector Nn = FVector::CrossProduct(Verts[B] - Verts[C], Verts[A] - Verts[C]);
		Normals[A] += Nn;
		Normals[B] += Nn;
		Normals[C] += Nn;
	}
	for (FVector& Nn : Normals) Nn = Nn.GetSafeNormal(1e-8, FVector::UpVector);

	UProceduralMeshComponent* Part = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
	Part->SetupAttachment(RootComponent);
	Part->SetRelativeLocation(ShipData::ToUE(CX, 0, CZ));
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->RegisterComponent();
	Part->CreateMeshSection_LinearColor(0, Verts, Index, Normals, UVs, Colors, TArray<FProcMeshTangent>(), false, false);
	if (Material) Part->SetMaterial(0, Material);
	Parts.Add(Part);
	IsBuilding.Add(false);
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
