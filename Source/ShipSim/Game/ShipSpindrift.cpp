#include "ShipSpindrift.h"

#include "ShipOcean.h"
#include "Sky.h"  // ss::SmoothStep

#include "Materials/MaterialInstanceDynamic.h"

AShipSpindrift::AShipSpindrift()
{
	Mesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Puffs"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	Mesh->bUseAsyncCooking = false;
	Mesh->bNeverDistanceCull = true;
	Mesh->SetVisibility(false);
}

void AShipSpindrift::Build(int32 Cells, double CellM)
{
	// One quad a cell, all at the actor's own place: the material moves them.
	// A last, empty triangle spans the area they can reach, so the mesh is not
	// culled as a point.
	const int32 Quads = Cells * Cells;
	TArray<FVector> Verts;
	TArray<FVector2D> Corner, Id;
	TArray<int32> Index;
	Verts.Init(FVector::ZeroVector, Quads * 4);
	Corner.SetNumUninitialized(Quads * 4);
	Id.SetNumUninitialized(Quads * 4);
	Index.Reserve(Quads * 6 + 3);
	for (int32 Q = 0; Q < Quads; Q++)
	{
		const int32 B = Q * 4;
		const FVector2D Cell2(Q % Cells, Q / Cells);
		Corner[B] = FVector2D(0, 0);
		Corner[B + 1] = FVector2D(1, 0);
		Corner[B + 2] = FVector2D(0, 1);
		Corner[B + 3] = FVector2D(1, 1);
		for (int32 K = 0; K < 4; K++) Id[B + K] = Cell2;
		for (int32 K : {0, 1, 2, 2, 1, 3}) Index.Add(B + K);
	}
	const double Reach = Cells * CellM * 100;
	for (const FVector& Far : {FVector(-Reach, -Reach, -3000), FVector(Reach, Reach, 6000), FVector(Reach, -Reach, 0)})
	{
		Index.Add(Verts.Num());
		Verts.Add(Far);
		Corner.Add(FVector2D(0.5, 0.5));
		Id.Add(FVector2D(-1e4, -1e4));
	}
	const TArray<FVector2D> None;
	Mesh->ClearAllMeshSections();
	Mesh->CreateMeshSection_LinearColor(0, Verts, Index, TArray<FVector>(), Corner, Id, None, None, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false);
	if (!Material)
		if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Spindrift.M_Spindrift")))
			Material = UMaterialInstanceDynamic::Create(Base, this);
	if (Material) Mesh->SetMaterial(0, Material);
	Built = Cells;
	Cell = CellM;
}

void AShipSpindrift::Show(AShipOcean* Ocean, double WindMs, bool bOn)
{
	// Testing: -ShipSpindrift=0 turns it off.
	static const bool bWanted = [] { int32 V = 1; FParse::Value(FCommandLine::Get(), TEXT("ShipSpindrift="), V); return V != 0; }();
	// From force 7 (28 kt) the odd wisp; by a storm (50 kt) the crests smoke.
	const double Spume = bOn && bWanted ? ss::SmoothStep(WindMs / 0.5144, 28, 52) : 0;
	UMaterialInstanceDynamic* Water = Ocean ? Ocean->WaterMaterial() : nullptr;
	// Fewer and coarser on the lower settings; none on low. (The foam map it reads covers 1 km.)
	static const int32 kCells[] = {0, 64, 128, 192};
	static const double kCellM[] = {8, 8, 6, 5};
	const int32 Level = Ocean ? FMath::Clamp(Ocean->QualityLevel(), 0, 3) : 0;
	if (Spume <= 0.005 || !Water || kCells[Level] == 0)
	{
		Mesh->SetVisibility(false);
		return;
	}
	if (Built != kCells[Level]) Build(kCells[Level], kCellM[Level]);
	if (!Material) return;
	SetActorLocation(Ocean->GetActorLocation());
	Material->CopyParameterOverrides(Water);
	Material->SetVectorParameterValue(TEXT("Grid"), FLinearColor(Built, Cell, 0, 0));
	Material->SetScalarParameterValue(TEXT("Spume"), static_cast<float>(Spume));
	Mesh->SetVisibility(true);
}
