#include "ShipTraffic.h"

#include "ShipData.h"

#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"

AShipTraffic::AShipTraffic()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

// ships.bin (Tools/export/traffic.mjs): int32 kinds, then each as int32
// vertices (a triangle list), float32 position[3n], normal[3n], colour[3n].
void AShipTraffic::Load()
{
	Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Land.M_Land"));
	TArray<uint8> Bytes;
	if (!ShipData::LoadBytes(TEXT("ships.bin"), Bytes)) return;
	int64 At = 0;
	const auto Read = [&](void* Out, int64 Size) {
		if (Size < 0 || At + Size > Bytes.Num()) return false;
		FMemory::Memcpy(Out, Bytes.GetData() + At, Size);
		At += Size;
		return true;
	};
	int32 Count = 0;
	if (!Read(&Count, 4) || Count != ss::kTrafficTypeCount) return;
	for (int32 K = 0; K < Count; K++)
	{
		int32 Num = 0;
		TArray<float> Data;
		if (!Read(&Num, 4) || Num < 0 || Num > 100000) break;
		Data.SetNumUninitialized(Num * 9);
		if (!Read(Data.GetData(), Data.Num() * 4)) break;
		const float* Pos = Data.GetData();
		const float* Normal = Pos + 3 * Num;
		const float* Colour = Normal + 3 * Num;
		FKind& Kind = Kinds.AddDefaulted_GetRef();
		for (int32 I = 0; I < Num; I++)
		{
			Kind.Verts.Add(ShipData::ToUE(Pos[3 * I], Pos[3 * I + 1], Pos[3 * I + 2]));
			Kind.Normals.Add(ShipData::DirToUE(ss::Vec3(Normal[3 * I], Normal[3 * I + 1], Normal[3 * I + 2])));
			Kind.Colors.Add(FLinearColor(Colour[3 * I], Colour[3 * I + 1], Colour[3 * I + 2], 1.f));
			Kind.Index.Add(I);
		}
	}
}

UProceduralMeshComponent* AShipTraffic::Make(int32 Type)
{
	UProceduralMeshComponent* Part = NewObject<UProceduralMeshComponent>(this, NAME_None, RF_Transient);
	Part->SetupAttachment(RootComponent);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->RegisterComponent();
	const FKind& Kind = Kinds[Type];
	Part->CreateMeshSection_LinearColor(0, Kind.Verts, Kind.Index, Kind.Normals, TArray<FVector2D>(), Kind.Colors, TArray<FProcMeshTangent>(), false, false);
	if (Material) Part->SetMaterial(0, Material);
	Parts.Add(Part);
	return Part;
}

// A big ship averages the waves along her length; a small one pitches and rolls.
void AShipTraffic::Ride(ss::TrafficShip& Ship, ss::WaveSea& Sea, double Distance, float Dt)
{
	if (Distance > 2000)
	{
		Ship.y = Ship.pitch = Ship.roll = 0;
		return;
	}
	const double K = FMath::Min(1.0, Dt * 2.5);
	const double H = Sea.SampleHeight(Ship.x, Ship.z);
	if (Ship.T->L > 80)
	{
		Ship.y += (H * 0.25 - Ship.y) * K * 0.5;
		Ship.pitch = Ship.roll = 0;
		return;
	}
	const double Sin = std::sin(ss::Deg2Rad(Ship.heading)), Cos = std::cos(ss::Deg2Rad(Ship.heading));
	const double Half = Ship.T->L * 0.4;
	const double Bow = Sea.SampleHeight(Ship.x + Sin * Half, Ship.z - Cos * Half);
	const double Side = Sea.SampleHeight(Ship.x + Cos * Ship.T->B, Ship.z + Sin * Ship.T->B);
	Ship.y += (H * 0.8 - Ship.y) * K;
	Ship.pitch += (std::atan2(Bow - H, Half) * 0.7 - Ship.pitch) * K;
	Ship.roll += (std::atan2(Side - H, Ship.T->B) * 0.6 - Ship.roll) * K;
}

void AShipTraffic::Show(ss::Traffic& Traffic, ss::WaveSea& Sea, const ss::Vec3& Eye, double Shelter, float Dt)
{
	if (Kinds.IsEmpty()) Load();
	if (Kinds.Num() != ss::kTrafficTypeCount) return;
	Frame++;
	const double Was = Sea.shelter;
	Sea.shelter = Shelter;
	for (const auto& Each : Traffic.ships)
	{
		ss::TrafficShip& Ship = *Each;
		FDrawn& D = Drawn.FindOrAdd(Ship.id);
		if (!D.Part)
		{
			D.Type = Ship.type;
			D.Part = Spare[Ship.type].IsEmpty() ? Make(Ship.type) : Spare[Ship.type].Pop();
			D.Part->SetVisibility(true);
		}
		D.Frame = Frame;
		const double Distance = std::hypot(Ship.x - Eye.x, Ship.z - Eye.z);
		D.Part->SetVisibility(Distance < DrawDistance);
		Ride(Ship, Sea, Distance, Dt);
		const ss::Quat Q = ss::Quat::AxisAngle(ss::Vec3(0, 1, 0), -ss::Deg2Rad(Ship.heading))
			* ss::Quat::AxisAngle(ss::Vec3(1, 0, 0), Ship.pitch) * ss::Quat::AxisAngle(ss::Vec3(0, 0, 1), Ship.roll);
		D.Part->SetWorldLocationAndRotation(ShipData::ToUE(Ship.x, Ship.y, Ship.z), ShipData::ToUE(Q));
	}
	Sea.shelter = Was;
	// Ships that have gone: keep the mesh for the next of her kind.
	for (auto It = Drawn.CreateIterator(); It; ++It)
	{
		if (It->Value.Frame == Frame) continue;
		It->Value.Part->SetVisibility(false);
		Spare[It->Value.Type].Add(It->Value.Part);
		It.RemoveCurrent();
	}
}
