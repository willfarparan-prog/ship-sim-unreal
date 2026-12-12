#include "ShipLights.h"

#include "ShipBoat.h"
#include "ShipData.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Materials/MaterialInstanceDynamic.h"

#include <string>

AShipLights::AShipLights()
{
	Mesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Lamps"));
	RootComponent = Mesh;
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	Mesh->bUseAsyncCooking = false;
	Mesh->bNeverDistanceCull = true;
}

void AShipLights::Build()
{
	// A fixed pool of squares: the section is refilled, never resized.
	Verts.SetNumZeroed(kMaxDraw * 4);
	UVs.SetNumUninitialized(kMaxDraw * 4);
	Colours.Init(FLinearColor(0, 0, 0, 1), kMaxDraw * 4);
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
	Mesh->CreateMeshSection_LinearColor(0, Verts, Index, TArray<FVector>(), UVs, Colours, TArray<FProcMeshTangent>(), false, false);
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Glow.M_Glow")))
	{
		Material = UMaterialInstanceDynamic::Create(Base, this);
		Mesh->SetMaterial(0, Material);
	}
	bBuilt = true;
}

void AShipLights::Show(FShipSession& Session, const ss::Vec3& Eye, ACameraActor* Camera, const TArray<TObjectPtr<AShipBoat>>& Boats,
	const TArray<TObjectPtr<AShipBoat>>& Buoys, bool bFromHelm, double Stops, double Dt, const std::vector<ss::Glow>* NavGlows)
{
	Clock += Dt;
	if (!bData)
	{
		bData = true;
		TArray<uint8> Bytes;
		if (ShipData::LoadBytes(TEXT("lights.json"), Bytes))
			Data.Load(std::string(reinterpret_cast<const char*>(Bytes.GetData()), Bytes.Num()));
		for (const ss::Json& Extra : ShipData::Extras()) Data.AddBoat(Extra["boat"]["id"].Str(), Extra["lights"]);
	}

	const double Night = Session.Night, Vis = Session.Here.visibility;
	Glows.clear();

	// Your boats: yours as you have switched her, the others' crews light up at dusk.
	for (int32 I = 0; I < static_cast<int32>(Session.Boats.size()); I++)
	{
		const FSimBoat& Boat = Session.Boats[I];
		const ss::Vessel& V = *Boat.Vessel;
		const bool bMine = I == Session.Active;
		const bool bLit = bMine ? Session.bMyLights : Night > 0.3;
		if (Boats.IsValidIndex(I))
		{
			Boats[I]->SetLamps(bLit);
			Boats[I]->SetUnderwaterLamps(V.systems.underwaterLights);
		}
		if (!bLit || (bMine && bFromHelm)) continue;
		const auto Found = Data.boats.find(V.def->id);
		if (Found == Data.boats.end()) continue;
		ss::Vec3 Pos;
		ss::Quat Q;
		Session.Pose(Boat, Pos, Q);
		ss::FleetGlows(Found->second, Pos, Q, V.def->L, V.systems.anchor.state == ss::AnchorState::Down, Eye, Night, Vis, Glows);
	}

	for (const auto& Ship : Session.Traffic.ships)
		ss::TrafficGlows(Data.traffic[Ship->type], Ship->x, Ship->y, Ship->z, Ship->heading, Eye, Night, Vis, Glows);

	// Buoys: a photocell lights them, and each flashes on its own beat.
	const std::vector<ss::Buoy>& Marks = ShipData::World().buoys;
	const bool bBuoyNight = ss::BuoyNight(Night, Vis) > 0.05;
	for (int32 I = 0; I < Buoys.Num() && I < static_cast<int32>(Marks.size()); I++)
	{
		const bool bLit = bBuoyNight && ss::BuoyFlashing(Marks[I].type, I, Clock);
		Buoys[I]->SetLamps(bLit);
		if (!bLit) continue;
		const FVector Lamp = Buoys[I]->GetActorTransform().TransformPosition(FVector(0, 0, ss::BuoyLampHeight(Marks[I].type) * 100));
		ss::BuoyGlow(Marks[I].type, ss::Vec3(Lamp.Y / 100, Lamp.Z / 100, -Lamp.X / 100), Eye, Night, Vis, Glows);
	}

	// A job's yellow marks, each on its own beat.
	for (int32 I = 0; bBuoyNight && I < Session.Job.Buoys.Num(); I++)
		if (ss::BuoyFlashing("yellow", I, Clock)) ss::BuoyGlow("yellow", Session.Job.Buoys[I].Lamp, Eye, Night, Vis, Glows);

	// The channel marks and lighthouses (AShipNavAids), nearest first, after the rest.
	if (NavGlows) Glows.insert(Glows.end(), NavGlows->begin(), NavGlows->end());

	const int32 Num = FMath::Min(static_cast<int32>(Glows.size()), kMaxDraw);
	if (Num == 0 && Drawn == 0) return;
	if (!bBuilt) Build();

	// A glow `px` pixels across on a screen 1000 high.
	FVector2D Screen(1600, 1000);
	if (GEngine && GEngine->GameViewport) GEngine->GameViewport->GetViewportSize(Screen);
	const double Fov = Camera ? Camera->GetCameraComponent()->FieldOfView : 85;
	const double TanUp = FMath::Tan(FMath::DegreesToRadians(Fov) / 2) * Screen.Y / FMath::Max(Screen.X, 1.0);
	const FVector From = ShipData::ToUE(Eye);
	const FVector Right = Camera ? Camera->GetActorRightVector() : FVector::RightVector;
	const FVector Up = Camera ? Camera->GetActorUpVector() : FVector::UpVector;
	for (int32 I = 0; I < Num; I++)
	{
		const ss::Glow& G = Glows[I];
		FVector At = ShipData::ToUE(G.pos);
		const double Dist = FVector::Dist(At, From);
		// Brought a little toward the eye, so the lamp's own fitting doesn't cut it in half.
		const double Pull = FMath::Min(60 + Dist * 0.001, Dist * 0.5);
		At += (From - At).GetSafeNormal() * Pull;
		const double Half = (Dist - Pull) * TanUp * G.px / 1000;
		const int32 B = I * 4;
		Verts[B] = At - Right * Half + Up * Half;
		Verts[B + 1] = At + Right * Half + Up * Half;
		Verts[B + 2] = At - Right * Half - Up * Half;
		Verts[B + 3] = At + Right * Half - Up * Half;
		// Vertex colours stop at 1 and lamps burn to 3: stored as a third.
		const FLinearColor C(static_cast<float>(G.r / 3), static_cast<float>(G.g / 3), static_cast<float>(G.b / 3), 1);
		for (int32 K = 0; K < 4; K++) Colours[B + K] = C;
	}
	for (int32 I = Num * 4; I < Drawn * 4; I++)
	{
		Verts[I] = FVector::ZeroVector;
		Colours[I] = FLinearColor(0, 0, 0, 1);
	}
	Drawn = Num;
	Mesh->UpdateMeshSection_LinearColor(0, Verts, TArray<FVector>(), UVs, Colours, TArray<FProcMeshTangent>(), false);
	if (Material) Material->SetScalarParameterValue(TEXT("Gain"), static_cast<float>(FMath::Pow(2.0, -Stops)));
}
