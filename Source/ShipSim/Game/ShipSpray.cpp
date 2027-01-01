#include "ShipSpray.h"

#include "ShipData.h"

#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

AShipSpray::AShipSpray()
{
	Mesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Drops"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	Mesh->bUseAsyncCooking = false;
	Mesh->bNeverDistanceCull = true;
	Mesh->TranslucencySortPriority = 1;  // over the bow wave it flies off
}

void AShipSpray::Build()
{
	// A fixed pool of quads: the section is refilled, never resized.
	Verts.SetNumZeroed(kMaxDraw * 4);
	Normals.Init(FVector::UpVector, kMaxDraw * 4);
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
	Mesh->CreateMeshSection_LinearColor(0, Verts, Index, Normals, UVs, Colours, TArray<FProcMeshTangent>(), false);
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Spray.M_Spray")))
	{
		Material = UMaterialInstanceDynamic::Create(Base, this);
		Mesh->SetMaterial(0, Material);
	}
	bBuilt = true;
}

void AShipSpray::Light(const FVector& SunToward, const FLinearColor& SunColour, UTexture* FoamDetail)
{
	if (!Material) return;
	Material->SetVectorParameterValue(TEXT("SunDirection"), FLinearColor(SunToward.X, SunToward.Y, SunToward.Z, 0));
	Material->SetVectorParameterValue(TEXT("SunColour"), SunColour);
	if (FoamDetail) Material->SetTextureParameterValue(TEXT("FoamDetail"), FoamDetail);
}

void AShipSpray::Show(const ss::Spray& Spray, const ss::Vec3& Camera)
{
	const std::vector<ss::Drop>& Drops = Spray.Drops();
	const int32 Num = FMath::Min(static_cast<int32>(Drops.size()), kMaxDraw);
	if (Num == 0 && Drawn == 0) return;
	if (!bBuilt) Build();

	const FVector Eye = ShipData::ToUE(Camera);
	constexpr double kExposure = 1.0 / 45;  // s of motion smeared into one frame
	// The smear is its motion past the camera, which mostly travels with the boat.
	const double Dt = GetWorld()->GetDeltaSeconds();
	const FVector Went = Dt > 1e-4 ? (Eye - LastEye) / (100 * Dt) : EyeVel;
	LastEye = Eye;
	EyeVel = Went.Size() < 80 ? FMath::Lerp(EyeVel, Went, 0.3) : FVector::ZeroVector;  // (a jump is a new view)
	for (int32 I = 0; I < Num; I++)
	{
		const ss::Drop& D = Drops[I];
		const FVector P = ShipData::ToUE(D.x, D.y, D.z);
		const FVector View = (P - Eye).GetSafeNormal();
		FVector Vel = FVector(-D.vz, D.vx, D.vy) - EyeVel;  // m/s, in Unreal's axes
		Vel -= View * FVector::DotProduct(Vel, View);
		const double Speed = Vel.Size();
		const FVector Dir = Speed > 1e-3 ? Vel / Speed : FVector::CrossProduct(View, FVector::UpVector).GetSafeNormal();
		const FVector Side = FVector::CrossProduct(View, Dir).GetSafeNormal();
		const double T = D.age / D.life;
		double Alpha, Size;
		if (D.kind == 2)
		{
			// Torn water: thick at first, opening out as it flies (the material tears it).
			Alpha = FMath::Min(1.0, D.age * 14.0) * (1 - T * T);
			Size = D.size * (0.55 + 1.1 * FMath::Sqrt(T));
		}
		else if (D.kind == 1)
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
		const double Len = Size + Speed * kExposure * (D.kind == 2 ? 2.0 : 1.0);
		// A streak spreads the same water over a longer mark: fainter.
		Alpha *= FMath::Sqrt(Size / Len);
		const FVector Along = Dir * (Len * 50), Across = Side * (Size * 50);  // half lengths, cm
		const int32 B = I * 4;
		Verts[B] = P - Along - Across;
		Verts[B + 1] = P - Along + Across;
		Verts[B + 2] = P + Along - Across;
		Verts[B + 3] = P + Along + Across;
		const FLinearColor Colour(static_cast<float>(T), D.seed, D.kind * 0.5f, static_cast<float>(Alpha));
		for (int32 K = 0; K < 4; K++) Colours[B + K] = Colour;
		// It bulges toward you, to be lit as a ball is.
		Normals[B] = (-Dir - Side - View).GetSafeNormal();
		Normals[B + 1] = (-Dir + Side - View).GetSafeNormal();
		Normals[B + 2] = (Dir - Side - View).GetSafeNormal();
		Normals[B + 3] = (Dir + Side - View).GetSafeNormal();
	}
	// Quads left over from last frame fold up.
	for (int32 I = Num; I < Drawn; I++)
		for (int32 K = 0; K < 4; K++)
		{
			Verts[I * 4 + K] = Eye;
			Colours[I * 4 + K].A = 0;
		}
	Drawn = Num;
	Mesh->UpdateMeshSection_LinearColor(0, Verts, Normals, UVs, Colours, TArray<FProcMeshTangent>());
}
