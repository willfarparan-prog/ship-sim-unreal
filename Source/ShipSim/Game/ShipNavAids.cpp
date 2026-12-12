#include "ShipNavAids.h"

#include "ShipData.h"
#include "NavAids.h"
#include "WaveSea.h"
#include "World.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"

#include <algorithm>
#include <cmath>

namespace
{
// Buoys within this of the eye ride the waves (m); the rest stand at rest.
constexpr double kRide = 1500;
// The glows drawn at most (AShipLights draws 512 in all).
constexpr size_t kMaxGlows = 280;
// The user's lateral buoy (Tools/navaids/pk25, not in git) is 2.5 m; the ship channels' are bigger.
constexpr double kPk25Scale = 1.4;

const TCHAR* const kMeshes[] = {
	TEXT("/Game/Navaids/SM_NavBuoy_RedPillar.SM_NavBuoy_RedPillar"),
	TEXT("/Game/Navaids/SM_NavBuoy_GreenPillar.SM_NavBuoy_GreenPillar"),
	TEXT("/Game/Navaids/SM_NavBuoy_Safe.SM_NavBuoy_Safe"),
	TEXT("/Game/Navaids/SM_NavBuoy_Yellow.SM_NavBuoy_Yellow"),
	TEXT("/Game/Navaids/SM_NavDaybeacon_Red.SM_NavDaybeacon_Red"),
	TEXT("/Game/Navaids/SM_NavDaybeacon_Green.SM_NavDaybeacon_Green"),
	TEXT("/Game/Navaids/SM_NavLightBeacon_Red.SM_NavLightBeacon_Red"),
	TEXT("/Game/Navaids/SM_NavLightBeacon_Green.SM_NavLightBeacon_Green"),
	TEXT("/Game/Navaids/SM_NavBeacon_Yellow.SM_NavBeacon_Yellow"),
	TEXT("/Game/Navaids/SM_NavLighthouse.SM_NavLighthouse"),
};
// The lamps' heights above the waterline, m (Tools/navaids/models.py).
const double kLamps[] = {2.87, 2.87, 3.6, 2.41, 0, 0, 6.0, 6.0, 6.0, 30.0};
const TCHAR* const kPk25 = TEXT("/Game/Navaids/PK25/SM_NavBuoy_PK25.SM_NavBuoy_PK25");
const TCHAR* const kPk25Red = TEXT("/Game/Navaids/PK25/MI_NavBuoy_Red.MI_NavBuoy_Red");
const TCHAR* const kPk25Green = TEXT("/Game/Navaids/PK25/MI_NavBuoy_Green.MI_NavBuoy_Green");
constexpr double kPk25Lamp = 1.888;
} // namespace

AShipNavAids::AShipNavAids()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AShipNavAids::Build(const ss::WaveSea& Sea)
{
	bBuilt = true;
	const ss::World& World = ShipData::World();
	if (World.navaids.empty()) return;

	UStaticMesh* Pk25 = LoadObject<UStaticMesh>(nullptr, kPk25);
	Models.SetNum(ModelCount);
	LampHeight.SetNum(ModelCount);
	for (int32 M = 0; M < ModelCount; M++)
	{
		LampHeight[M] = kLamps[M];
		UStaticMesh* Mesh = nullptr;
		UMaterialInterface* Paint = nullptr;
		if (Pk25 && (M == BuoyRed || M == BuoyGreen))
		{
			Mesh = Pk25;
			Paint = LoadObject<UMaterialInterface>(nullptr, M == BuoyRed ? kPk25Red : kPk25Green);
			LampHeight[M] = kPk25Lamp;
		}
		else
			Mesh = LoadObject<UStaticMesh>(nullptr, kMeshes[M]);
		if (!Mesh) continue;
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
		C->SetupAttachment(RootComponent);
		C->SetStaticMesh(Mesh);
		if (Paint) C->SetMaterial(0, Paint);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetMobility(EComponentMobility::Movable);
		// Small marks are lost to sight long before this; the lighthouses never.
		if (M != Lighthouse) C->SetCullDistances(0, 900000);
		C->RegisterComponent();
		Models[M] = C;
	}

	// Which way a channel runs near (x, z), to turn the dayboards to face along it.
	const auto Along = [&World](double X, double Z, double& Yaw) {
		double Best = 400 * 400;
		bool bFound = false;
		for (const ss::NavRoute& R : World.routes)
			for (size_t I = 0; I + 3 < R.pts.size(); I += 2)
			{
				const double AX = R.pts[I], AZ = R.pts[I + 1], DX = R.pts[I + 2] - AX, DZ = R.pts[I + 3] - AZ;
				const double L2 = DX * DX + DZ * DZ;
				if (L2 <= 0) continue;
				const double T = FMath::Clamp(((X - AX) * DX + (Z - AZ) * DZ) / L2, 0.0, 1.0);
				const double EX = AX + DX * T - X, EZ = AZ + DZ * T - Z;
				const double D2 = EX * EX + EZ * EZ;
				if (D2 >= Best) continue;
				Best = D2;
				bFound = true;
				const FVector Dir = ShipData::DirToUE(ss::Vec3(DX, 0, DZ));
				Yaw = FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X));
			}
		return bFound;
	};

	for (int32 I = 0; I < static_cast<int32>(World.navaids.size()); I++)
	{
		const ss::NavAid& N = World.navaids[I];
		using K = ss::NavAid::Kind;
		using C = ss::NavAid::Colour;
		int32 Model;
		if (N.kind == K::Lighthouse) Model = Lighthouse;
		else if (N.kind == K::Buoy)
			Model = N.colour == C::Red ? BuoyRed : N.colour == C::Green ? BuoyGreen : N.colour == C::Safe ? BuoySafe : BuoyYellow;
		else if (N.colour == C::Red) Model = N.lit ? LightRed : DayRed;
		else if (N.colour == C::Green) Model = N.lit ? LightGreen : DayGreen;
		else Model = BeaconYellow;
		if (!Models[Model]) continue;

		FMark Mark;
		Mark.Index = I;
		Mark.Model = Model;
		if (N.kind == K::Buoy) Mark.Shelter = Sea.ShelterAt(N.x, N.z);
		Mark.Scale = (Models[Model]->GetStaticMesh() == Pk25) ? kPk25Scale : 1.0;
		Mark.Lamp = LampHeight[Model] * Mark.Scale;
		double Yaw = FMath::Frac(I * 0.618034) * 360;
		if (N.kind == K::Beacon) Along(N.x, N.z, Yaw);
		Mark.Rest = FTransform(FRotator(0, Yaw, 0), ShipData::ToUE(N.x, 0, N.z), FVector(Mark.Scale));
		Mark.LampAt = Mark.Rest.GetLocation() + FVector(0, 0, Mark.Lamp * 100);
		Mark.Instance = Models[Model]->AddInstance(Mark.Rest, true);
		Marks.Add(Mark);
	}
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM navaids drawn: %d of %d (PK25 buoy %s)"), Marks.Num(),
		static_cast<int32>(World.navaids.size()), Pk25 ? TEXT("in") : TEXT("missing, pillars instead"));
}

void AShipNavAids::Show(ss::WaveSea& Sea, const ss::Vec3& Eye, double Night, double Vis, double Dt)
{
	if (!bBuilt) Build(Sea);
	Clock += Dt;
	if (Marks.IsEmpty()) return;
	const ss::World& World = ShipData::World();

	// The buoys near you ride the waves, leaning with the surface; those you leave go back to rest.
	const double SaveShelter = Sea.shelter;
	for (int32 J = 0; J < Marks.Num(); J++)
	{
		FMark& M = Marks[J];
		const ss::NavAid& N = World.navaids[M.Index];
		if (N.kind != ss::NavAid::Kind::Buoy) continue;
		const bool bNear = std::fabs(N.x - Eye.x) < kRide && std::fabs(N.z - Eye.z) < kRide;
		if (!bNear && !M.bRiding) continue;
		FTransform T = M.Rest;
		if (bNear)
		{
			Sea.shelter = M.Shelter;
			const double H = Sea.SampleHeight(N.x, N.z);
			const ss::Vec3 Up = ss::Vec3(Sea.SampleHeight(N.x - 1.2, N.z) - Sea.SampleHeight(N.x + 1.2, N.z), 2.4,
				Sea.SampleHeight(N.x, N.z - 1.2) - Sea.SampleHeight(N.x, N.z + 1.2)).Normalized();
			const FQuat Lean = FQuat::FindBetweenNormals(FVector::UpVector, ShipData::DirToUE(Up));
			T.SetRotation(Lean * M.Rest.GetRotation());
			T.SetLocation(ShipData::ToUE(N.x, H - 0.15 * M.Scale, N.z));
		}
		M.bRiding = bNear;
		M.LampAt = T.TransformPosition(FVector(0, 0, M.Lamp * 100 / M.Scale));
		Models[M.Model]->UpdateInstanceTransform(M.Instance, T, true, true, true);
	}
	Sea.shelter = SaveShelter;

	// The lights: a photocell lights them at dusk and in thick weather, each on its own beat.
	Lights.clear();
	if (ss::BuoyNight(Night, Vis) <= 0.05) return;
	Order.clear();
	for (int32 J = 0; J < Marks.Num(); J++)
	{
		const ss::NavAid& N = World.navaids[Marks[J].Index];
		if (!N.lit || !ss::NavFlashing(N, Marks[J].Index, Clock)) continue;
		const double D = std::hypot(N.x - Eye.x, N.z - Eye.z);
		if (D > ss::NavRange(N) * 1.5) continue;
		Order.emplace_back(D, J);
	}
	std::sort(Order.begin(), Order.end());
	for (const auto& [D, J] : Order)
	{
		if (Lights.size() >= kMaxGlows) break;
		const ss::NavAid& N = World.navaids[Marks[J].Index];
		ss::NavGlow(N, ShipData::FromUE(Marks[J].LampAt), Eye, Night, Vis, Lights);
	}
}
