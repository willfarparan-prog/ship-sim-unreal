#include "ShipWakes.h"

#include "ShipData.h"
#include "ShipSession.h"

#include "BowWave.h"
#include "Ribbon.h"

#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

AShipWakes::AShipWakes()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

AShipWakes::FPiece AShipWakes::Make(const TCHAR* MaterialPath)
{
	FPiece Piece;
	Piece.Mesh = NewObject<UProceduralMeshComponent>(this);
	Piece.Mesh->SetupAttachment(RootComponent);
	Piece.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Piece.Mesh->SetCastShadow(false);
	Piece.Mesh->bUseAsyncCooking = false;
	Piece.Mesh->bNeverDistanceCull = true;
	Piece.Mesh->RegisterComponent();
	Meshes.Add(Piece.Mesh);
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, MaterialPath))
	{
		Piece.Material = UMaterialInstanceDynamic::Create(Base, this);
		Materials.Add(Piece.Material);
	}
	return Piece;
}

void AShipWakes::Show(const FShipSession& Session, const FVector& SunToward, const FLinearColor& SunColour, UTexture* FoamDetail)
{
	const int32 Count = static_cast<int32>(Session.Boats.size());
	while (Bows.Num() < Count) Bows.Add(Make(TEXT("/Game/Materials/M_BowWave.M_BowWave")));
	while (Trails.Num() < Count + 4) Trails.Add(Make(TEXT("/Game/Materials/M_Ribbon.M_Ribbon")));
	const ss::World& World = ShipData::World();
	for (int32 I = 0; I < Count; I++)
	{
		const ss::BowWave* Bow = Session.BowWaves[I].get();
		if (Bow && Bow->visible)
		{
			if (Bows[I].Material && FoamDetail) Bows[I].Material->SetTextureParameterValue(TEXT("FoamDetail"), FoamDetail);
			// How milky the water is here (the sea bed grid), as the sea round it is drawn.
			double Murk = 0;
			const ss::Vec3& P = Session.Boats[I].Vessel->pos;
			const int32 Col = FMath::FloorToInt32((P.x - World.gridMinX) / World.gridSizeX * World.gridW);
			const int32 Row = FMath::FloorToInt32((P.z - World.gridMinZ) / World.gridSizeZ * World.gridH);
			if (Col >= 0 && Row >= 0 && Col < World.gridW && Row < World.gridH && !World.murk.empty()) Murk = World.murk[Row * World.gridW + Col];
			ShowBow(Bows[I], *Bow, Murk, SunToward, SunColour);
		}
		else if (Bows[I].Mesh) Bows[I].Mesh->SetVisibility(false);
		ShowTrail(Trails[I], Session.Trails[I], SunToward, SunColour);
	}
	for (int32 K = 0; K < 4; K++) ShowTrail(Trails[Count + K], Session.ShipTrails[K].Ribbon, SunToward, SunColour);
}

void AShipWakes::ShowBow(FPiece& Piece, const ss::BowWave& Bow, double Murk, const FVector& SunToward, const FLinearColor& SunColour)
{
	constexpr int32 N = ss::BowWave::kSkin;
	Verts.SetNumUninitialized(N);
	Normals.SetNumUninitialized(N);
	UVs.SetNumUninitialized(N);
	Colours.SetNumUninitialized(N);
	for (int32 V = 0; V < N; V++)
	{
		Verts[V] = ShipData::ToUE(Bow.skinPos[V * 3], Bow.skinPos[V * 3 + 1], Bow.skinPos[V * 3 + 2]);
		Normals[V] = ShipData::DirToUE(ss::Vec3(Bow.skinNormal[V * 3], Bow.skinNormal[V * 3 + 1], Bow.skinNormal[V * 3 + 2]));
		UVs[V] = FVector2D(Bow.skinFlow[V * 2], Bow.skinFlow[V * 2 + 1]);
		Colours[V] = FLinearColor(Bow.skinFoam[V], Bow.skinChurn[V], 0, Bow.skinBody[V]);
	}
	if (Piece.Size == 0)
	{
		const std::vector<uint32_t>& I = ss::BowWave::SkinIndices();
		Index.SetNumUninitialized(static_cast<int32>(I.size()));
		for (int32 K = 0; K < Index.Num(); K++) Index[K] = static_cast<int32>(I[K]);
		Piece.Mesh->CreateMeshSection_LinearColor(0, Verts, Index, Normals, UVs, Colours, TArray<FProcMeshTangent>(), false);
		if (Piece.Material) Piece.Mesh->SetMaterial(0, Piece.Material);
		Piece.Size = N;
	}
	else Piece.Mesh->UpdateMeshSection_LinearColor(0, Verts, Normals, UVs, Colours, TArray<FProcMeshTangent>());
	Piece.Mesh->SetVisibility(true);
	if (UMaterialInstanceDynamic* M = Piece.Material)
	{
		M->SetScalarParameterValue(TEXT("FlowPast"), static_cast<float>(FMath::Fmod(Bow.flowPast, 20000.0)));
		M->SetScalarParameterValue(TEXT("Time"), static_cast<float>(Bow.time));
		M->SetScalarParameterValue(TEXT("Grain"), static_cast<float>(Bow.grain));
		M->SetScalarParameterValue(TEXT("Murk"), static_cast<float>(Murk));
		M->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(SunToward.X, SunToward.Y, SunToward.Z, 0));
		M->SetVectorParameterValue(TEXT("SunColour"), SunColour);
	}
}

void AShipWakes::ShowTrail(FPiece& Piece, const ss::Ribbon& Trail, const FVector& SunToward, const FLinearColor& SunColour)
{
	const int32 Points = Trail.Points();
	if (!Trail.visible || Points < 2)
	{
		if (Piece.Mesh) Piece.Mesh->SetVisibility(false);
		return;
	}
	// A mesh for as many points as the ribbon can hold; those not in use fold onto the last one, unseen.
	const int32 Room = static_cast<int32>(Trail.alpha.size() / 2);
	Verts.SetNumUninitialized(Room * 2);
	UVs.SetNumUninitialized(Room * 2);
	Colours.SetNumUninitialized(Room * 2);
	for (int32 V = 0; V < Room * 2; V++)
	{
		const int32 From = FMath::Min(V, Points * 2 - 1);
		Verts[V] = ShipData::ToUE(Trail.position[From * 3], Trail.position[From * 3 + 1], Trail.position[From * 3 + 2]);
		UVs[V] = FVector2D(V & 1, Trail.along[From]);
		Colours[V] = FLinearColor(1, 1, 1, V < Points * 2 ? Trail.alpha[V] : 0.f);
	}
	if (Piece.Size != Room)
	{
		Index.Reset();
		for (int32 I = 0; I < Room - 1; I++)
		{
			const int32 A = I * 2;
			for (int32 K : {A, A + 1, A + 2, A + 1, A + 3, A + 2}) Index.Add(K);
		}
		Piece.Mesh->CreateMeshSection_LinearColor(0, Verts, Index, TArray<FVector>(), UVs, Colours, TArray<FProcMeshTangent>(), false);
		if (Piece.Material) Piece.Mesh->SetMaterial(0, Piece.Material);
		Piece.Size = Room;
	}
	else Piece.Mesh->UpdateMeshSection_LinearColor(0, Verts, TArray<FVector>(), UVs, Colours, TArray<FProcMeshTangent>());
	Piece.Mesh->SetVisibility(true);
	if (UMaterialInstanceDynamic* M = Piece.Material)
	{
		M->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(SunToward.X, SunToward.Y, SunToward.Z, 0));
		M->SetVectorParameterValue(TEXT("SunColour"), SunColour);
	}
}
