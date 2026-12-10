#include "ShipWorld.h"

#include "ShipData.h"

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
	for (int32 M = 0; M < Count; M++)
	{
		double Origin[2];
		int32 NumVerts = 0, NumIndices = 0;
		if (!Read(Origin, 16) || !Read(&NumVerts, 4) || !Read(&NumIndices, 4)) break;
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
			Colors[I] = FLinearColor(Col[4 * I] / 255.f, Col[4 * I + 1] / 255.f, Col[4 * I + 2] / 255.f, 1.f);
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

void AShipWorld::SetLook(double DrawMetres, bool bBuildings)
{
	for (int32 I = 0; I < Parts.Num(); I++)
	{
		if (!Parts[I]) continue;
		Parts[I]->SetCullDistance(static_cast<float>(DrawMetres * 100));
		Parts[I]->SetVisibility(!IsBuilding[I] || bBuildings);
	}
}
