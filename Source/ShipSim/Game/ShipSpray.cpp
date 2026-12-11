#include "ShipSpray.h"

#include "ShipData.h"

#include "Materials/MaterialInterface.h"

AShipSpray::AShipSpray()
{
	Mesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Drops"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	Mesh->bUseAsyncCooking = false;
	Mesh->bNeverDistanceCull = true;
}

void AShipSpray::Build()
{
	// A fixed pool of quads: the section is refilled, never resized.
	Verts.SetNumZeroed(kMaxDraw * 4);
	UVs.SetNumUninitialized(kMaxDraw * 4);
	Colours.Init(FLinearColor(1, 1, 1, 0), kMaxDraw * 4);
	TArray<int32> Index;
	Index.Reserve(kMaxDraw * 6);
	for (int32 I = 0; I < kMaxDraw; I++)
	{
		const int32 B = I * 4;
		UVs[B] = FVector2D(0, 0);
		UVs[B + 1] = FVector2D(1, 0);
		UVs[B + 2] = FVector2D(0, 1);
		UVs[B + 3] = FVector2D(1, 1);
		for (int32 K : {0, 1, 2, 2, 1, 3}) Index.Add(B + K);
	}
	Mesh->CreateMeshSection_LinearColor(0, Verts, Index, TArray<FVector>(), UVs, Colours, TArray<FProcMeshTangent>(), false);
	if (UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Spray.M_Spray"))) Mesh->SetMaterial(0, Material);
	bBuilt = true;
}

void AShipSpray::Show(const ss::Spray& Spray, const ss::Vec3& Camera)
{
	const std::vector<ss::Drop>& Drops = Spray.Drops();
	const int32 Num = FMath::Min(static_cast<int32>(Drops.size()), kMaxDraw);
	if (Num == 0 && Drawn == 0) return;
	if (!bBuilt) Build();

	const FVector Eye = ShipData::ToUE(Camera);
	constexpr double kExposure = 1.0 / 45;  // s of motion smeared into one frame
	for (int32 I = 0; I < Num; I++)
	{
		const ss::Drop& D = Drops[I];
		const FVector P = ShipData::ToUE(D.x, D.y, D.z);
		const FVector View = (P - Eye).GetSafeNormal();
		FVector Vel(-D.vz, D.vx, D.vy);  // m/s, in Unreal's axes
		Vel -= View * FVector::DotProduct(Vel, View);
		const double Speed = Vel.Size();
		const FVector Dir = Speed > 1e-3 ? Vel / Speed : FVector::CrossProduct(View, FVector::UpVector).GetSafeNormal();
		const FVector Side = FVector::CrossProduct(View, Dir).GetSafeNormal();
		const double T = D.age / D.life;
		double Alpha, Size;
		if (D.mist)
		{
			Alpha = FMath::Min(1.0, D.age * 6.0) * (1 - T) * 0.08;
			Size = D.size * (1 + 1.5 * T);
		}
		else
		{
			Alpha = FMath::Min(1.0, D.age * 20.0) * (1 - T * T) * 0.75;
			Size = D.size * (1 + 0.3 * T);
		}
		Alpha = FMath::Min(1.0, Alpha * D.strength);
		const double Len = Size + Speed * kExposure;
		// A streak spreads the same water over a longer mark: fainter.
		Alpha *= FMath::Sqrt(Size / Len);
		const FVector Along = Dir * (Len * 50), Across = Side * (Size * 50);  // half lengths, cm
		const int32 B = I * 4;
		Verts[B] = P - Along - Across;
		Verts[B + 1] = P - Along + Across;
		Verts[B + 2] = P + Along - Across;
		Verts[B + 3] = P + Along + Across;
		const FLinearColor Colour(1, 1, 1, static_cast<float>(Alpha));
		for (int32 K = 0; K < 4; K++) Colours[B + K] = Colour;
	}
	// Quads left over from last frame fold up.
	for (int32 I = Num; I < Drawn; I++)
		for (int32 K = 0; K < 4; K++)
		{
			Verts[I * 4 + K] = Eye;
			Colours[I * 4 + K].A = 0;
		}
	Drawn = Num;
	Mesh->UpdateMeshSection_LinearColor(0, Verts, TArray<FVector>(), UVs, Colours, TArray<FProcMeshTangent>());
}
