#include "ShipMarinas.h"

#include "ShipData.h"
#include "SimJson.h"
#include "Surf.h"
#include "World.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

#include <string>

namespace
{
/** The ground's height (m) D metres off the coastline (inland: below 0), as the
 *  shore mesh has it (Game/ShipWorld::BuildShore; the same as Game/ShipPlants). */
double Ground(double D, double W)
{
	const std::vector<ss::surf::ShoreRow>& Rows = ss::surf::ShoreRows();
	double PD = 0, PH = 2.5;
	for (size_t I = 0; I < Rows.size(); I++)
	{
		const ss::surf::ShoreRow& R = Rows[I];
		const double RD = FMath::Lerp(R.plainD, R.beachD, W);
		const double RH = FMath::Lerp(R.plainH, R.beachH, W);
		if (D <= RD) return I == 0 ? RH : FMath::Lerp(PH, RH, FMath::Clamp((D - PD) / FMath::Max(RD - PD, 1e-6), 0.0, 1.0));
		PD = RD;
		PH = RH;
	}
	return PH;
}
} // namespace

AShipMarinas::AShipMarinas()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AShipMarinas::BeginPlay()
{
	Super::BeginPlay();
	// Testing: -ShipMarinas=0 draws none.
	int32 On = 1;
	FParse::Value(FCommandLine::Get(), TEXT("ShipMarinas="), On);
	if (!On) return;

	// Laid out by Tools/marinas/layout.py; none yet, no marinas.
	TArray<uint8> Bytes;
	if (!FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Data/marinas.json")) || !ShipData::LoadBytes(TEXT("marinas.json"), Bytes)) return;
	ss::Json Doc;
	if (!ss::Json::Parse(std::string(reinterpret_cast<const char*>(Bytes.GetData()), Bytes.Num()), Doc))
	{
		UE_LOG(LogTemp, Error, TEXT("SHIPSIM marinas: could not read marinas.json"));
		return;
	}
	const ss::World& W = ShipData::World();

	// One instanced mesh a model, with where its pivot sits in it (cm, the model's own axes).
	const ss::Json& Kinds = Doc["models"];
	TArray<FVector> Pivot;
	TArray<int32> Copies;
	int32 Missing = 0;
	for (size_t K = 0; K < Kinds.Size(); K++)
	{
		const ss::Json& M = Kinds.At(K);
		const FString Path = UTF8_TO_TCHAR(M["mesh"].Str().c_str());
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		const ss::Json& P = M["pivot"];
		Pivot.Add(FVector(P.At(0).Num(), P.At(1).Num(), P.At(2).Num()));
		Copies.Add(0);
		if (!Mesh)
		{
			Missing++;
			Models.Add(nullptr);
			continue;
		}
		// Nanite draws its own detail; the rest want the hierarchy's culling.
		UInstancedStaticMeshComponent* C = Mesh->IsNaniteEnabled()
			? NewObject<UInstancedStaticMeshComponent>(this, NAME_None, RF_Transient)
			: NewObject<UHierarchicalInstancedStaticMeshComponent>(this, NAME_None, RF_Transient);
		C->SetStaticMesh(Mesh);
		C->SetupAttachment(RootComponent);
		C->SetMobility(EComponentMobility::Static);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->bAffectDistanceFieldLighting = false;
		C->SetCullDistances(0, static_cast<int32>(M["cull"].Num(2000) * 100));
		C->RegisterComponent();
		Models.Add(C);
	}
	if (Missing == static_cast<int32>(Kinds.Size()))
	{
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM marinas: no models (run Tools/unreal/setup.py's marinas step)"));
		return;
	}

	// Each thing: its model, where its foot goes (sim metres), which way the
	// model's own +X points (radians from sim +x toward +z), and how big.
	int32 Placed = 0, Over = 0;
	const ss::Json& Items = Doc["items"];
	for (size_t I = 0; I < Items.Size(); I++)
	{
		const ss::Json& It = Items.At(I);
		const int32 K = static_cast<int32>(It["m"].Num(-1));
		if (!Models.IsValidIndex(K) || !Models[K]) continue;
		if (Copies[K] >= MaxCopies)
		{
			Over++;
			continue;
		}
		const double X = It["x"].Num(), Z = It["z"].Num(), A = It["a"].Num(), S = It["s"].Num(1);
		double Y = It["y"].Num();
		if (It["ground"].Truthy())
		{
			double D = 300, Wt = 0;
			if (!W.CoastInfo(X, Z, 300, D, Wt)) D = 300;
			Y = Ground(-D, Wt) + It["y"].Num();
		}
		const FVector Dir = ShipData::DirToUE(ss::Vec3(FMath::Cos(A), 0, FMath::Sin(A)));
		const FQuat Q(FVector::UpVector, FMath::Atan2(Dir.Y, Dir.X));
		const FVector Foot = ShipData::ToUE(X, Y, Z) - Q.RotateVector(Pivot[K] * S);
		Models[K]->AddInstance(FTransform(Q, Foot, FVector(S)), true);
		Copies[K]++;
		Placed++;
	}
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM marinas: %d things at %d marinas, %d models missing%s"), Placed,
		static_cast<int32>(Doc["sites"].Size()), Missing,
		Over ? *FString::Printf(TEXT(", %d left out (no model more than %d times)"), Over, MaxCopies) : TEXT(""));
}
