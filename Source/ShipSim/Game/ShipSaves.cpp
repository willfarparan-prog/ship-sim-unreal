#include "ShipSaves.h"

#include "ShipData.h"
#include "ShipGameMode.h"

#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace
{
	constexpr int32 kVersion = 1;

	FString PathOf(int32 Slot)
	{
		return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"), FString::Printf(TEXT("%s-%d.json"), FShipSaves::bTesting ? TEXT("ShipSimTest") : TEXT("ShipSim"), Slot));
	}

	TArray<TSharedPtr<FJsonValue>> Numbers(std::initializer_list<double> Values)
	{
		TArray<TSharedPtr<FJsonValue>> Out;
		for (double V : Values) Out.Add(MakeShared<FJsonValueNumber>(V));
		return Out;
	}
	double At(const TArray<TSharedPtr<FJsonValue>>& List, int32 I) { return List.IsValidIndex(I) ? List[I]->AsNumber() : 0; }

	TSharedPtr<FJsonObject> Read(int32 Slot)
	{
		FString Text;
		if (!FFileHelper::LoadFileToString(Text, *PathOf(Slot))) return nullptr;
		TSharedPtr<FJsonObject> Root;
		if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root) return nullptr;
		return Root->GetIntegerField(TEXT("version")) == kVersion ? Root : nullptr;
	}
}

bool FShipSaves::bTesting = false;

FShipSaves::FInfo FShipSaves::Peek(int32 Slot)
{
	FInfo Info;
	const TSharedPtr<FJsonObject> Root = Read(Slot);
	if (!Root) return Info;
	Info.bUsed = true;
	const TSharedPtr<FJsonObject>* Meta = nullptr;
	if (Root->TryGetObjectField(TEXT("meta"), Meta))
	{
		Info.Boat = (*Meta)->GetStringField(TEXT("boat"));
		Info.Where = (*Meta)->GetStringField(TEXT("where"));
	}
	Info.SavedAt = FDateTime::FromUnixTimestamp(static_cast<int64>(Root->GetNumberField(TEXT("savedAt")) / 1000));
	return Info;
}

bool FShipSaves::Write(int32 Slot, AShipGameMode& Game)
{
	FShipSession& Session = Game.Session;
	if (Session.Job.Mission) return false;
	const ss::Vessel& Active = Session.Current();
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("version"), kVersion);
	Root->SetNumberField(TEXT("savedAt"), static_cast<double>(FDateTime::UtcNow().ToUnixTimestamp()) * 1000);
	TSharedRef<FJsonObject> Meta = MakeShared<FJsonObject>();
	Meta->SetStringField(TEXT("boat"), UTF8_TO_TCHAR(Active.def->name.c_str()));
	Meta->SetStringField(TEXT("where"), UTF8_TO_TCHAR(ShipData::World().ZoneAt(Active.pos.x, Active.pos.z).c_str()));
	Root->SetObjectField(TEXT("meta"), Meta);
	Root->SetStringField(TEXT("active"), UTF8_TO_TCHAR(Active.def->id.c_str()));
	Root->SetNumberField(TEXT("camera"), static_cast<int32>(Game.CameraMode));
	Root->SetBoolField(TEXT("lights"), Session.bMyLights);
	if (Session.bWaypoint)
	{
		TSharedRef<FJsonObject> Wp = MakeShared<FJsonObject>();
		Wp->SetNumberField(TEXT("x"), Session.Waypoint.x);
		Wp->SetNumberField(TEXT("z"), Session.Waypoint.z);
		Root->SetObjectField(TEXT("waypoint"), Wp);
	}
	TArray<TSharedPtr<FJsonValue>> Boats;
	for (const FSimBoat& Boat : Session.Boats)
	{
		const ss::Vessel& V = *Boat.Vessel;
		const ss::Systems& S = V.systems;
		TSharedRef<FJsonObject> B = MakeShared<FJsonObject>();
		B->SetStringField(TEXT("id"), UTF8_TO_TCHAR(V.def->id.c_str()));
		B->SetArrayField(TEXT("pos"), Numbers({V.pos.x, V.pos.y, V.pos.z}));
		B->SetArrayField(TEXT("q"), Numbers({V.q.x, V.q.y, V.q.z, V.q.w}));
		B->SetArrayField(TEXT("vel"), Numbers({V.vel.x, V.vel.y, V.vel.z}));
		B->SetArrayField(TEXT("omega"), Numbers({V.omega.x, V.omega.y, V.omega.z}));
		B->SetArrayField(TEXT("helm"), Numbers({V.throttleCmd, V.engine, V.steerCmd, V.steer}));
		TSharedRef<FJsonObject> Sys = MakeShared<FJsonObject>();
		Sys->SetNumberField(TEXT("order"), S.order);
		Sys->SetNumberField(TEXT("fuel"), S.fuel);
		TArray<TSharedPtr<FJsonValue>> Engines;
		for (const ss::Engine& E : S.engines) Engines.Add(MakeShared<FJsonValueArray>(Numbers({static_cast<double>(E.state), E.rpm, E.t})));
		Sys->SetArrayField(TEXT("engines"), Engines);
		Sys->SetArrayField(TEXT("anchor"), Numbers({static_cast<double>(S.anchor.state), S.anchor.x, S.anchor.z, S.anchor.chain, S.anchor.depth}));
		Sys->SetArrayField(TEXT("ap"), Numbers({static_cast<double>(S.ap.mode), S.ap.course}));
		Sys->SetBoolField(TEXT("underwaterLights"), S.underwaterLights);
		Sys->SetArrayField(TEXT("radio"), Numbers({static_cast<double>(Boat.VhfChannel), Boat.bDualWatch ? 1.0 : 0.0}));
		B->SetObjectField(TEXT("sys"), Sys);
		Boats.Add(MakeShared<FJsonValueObject>(B));
	}
	Root->SetArrayField(TEXT("vessels"), Boats);

	FString Text;
	FJsonSerializer::Serialize(Root, TJsonWriterFactory<>::Create(&Text));
	IFileManager::Get().MakeDirectory(*FPaths::GetPath(PathOf(Slot)), true);
	return FFileHelper::SaveStringToFile(Text, *PathOf(Slot), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

bool FShipSaves::Load(int32 Slot, AShipGameMode& Game)
{
	const TSharedPtr<FJsonObject> Root = Read(Slot);
	if (!Root) return false;
	FShipSession& Session = Game.Session;
	if (Session.Job.Mission) Session.Job.Close();
	const TArray<TSharedPtr<FJsonValue>>* Boats = nullptr;
	if (!Root->TryGetArrayField(TEXT("vessels"), Boats)) return false;
	for (const TSharedPtr<FJsonValue>& Value : *Boats)
	{
		const TSharedPtr<FJsonObject> B = Value->AsObject();
		FSimBoat* Slot0 = nullptr;
		for (FSimBoat& Each : Session.Boats)
			if (B->GetStringField(TEXT("id")) == UTF8_TO_TCHAR(Each.Vessel->def->id.c_str())) Slot0 = &Each;
		if (!Slot0) continue;
		ss::Vessel& V = *Slot0->Vessel;
		const auto& Pos = B->GetArrayField(TEXT("pos"));
		const auto& Q = B->GetArrayField(TEXT("q"));
		const auto& Vel = B->GetArrayField(TEXT("vel"));
		const auto& Omega = B->GetArrayField(TEXT("omega"));
		const auto& Helm = B->GetArrayField(TEXT("helm"));
		// Set her down cleanly (her internals reset), then the saved motion goes on.
		V.systems.Reset();
		V.Place(At(Pos, 0), At(Pos, 2), 0);
		V.pos = ss::Vec3(At(Pos, 0), At(Pos, 1), At(Pos, 2));
		V.q = ss::Quat(At(Q, 0), At(Q, 1), At(Q, 2), At(Q, 3));
		V.vel = ss::Vec3(At(Vel, 0), At(Vel, 1), At(Vel, 2));
		V.omega = ss::Vec3(At(Omega, 0), At(Omega, 1), At(Omega, 2));
		V.throttleCmd = At(Helm, 0);
		V.engine = At(Helm, 1);
		V.steerCmd = At(Helm, 2);
		V.steer = At(Helm, 3);
		const TSharedPtr<FJsonObject> Sys = B->GetObjectField(TEXT("sys"));
		ss::Systems& S = V.systems;
		S.order = static_cast<int>(Sys->GetNumberField(TEXT("order")));
		S.fuel = Sys->GetNumberField(TEXT("fuel"));
		const auto& Engines = Sys->GetArrayField(TEXT("engines"));
		for (int32 I = 0; I < Engines.Num() && I < static_cast<int32>(S.engines.size()); I++)
		{
			const auto& E = Engines[I]->AsArray();
			S.engines[I].state = static_cast<ss::EngineState>(static_cast<int32>(At(E, 0)));
			S.engines[I].rpm = At(E, 1);
			S.engines[I].t = At(E, 2);
		}
		const auto& Anchor = Sys->GetArrayField(TEXT("anchor"));
		S.anchor.state = static_cast<ss::AnchorState>(static_cast<int32>(At(Anchor, 0)));
		S.anchor.x = At(Anchor, 1);
		S.anchor.z = At(Anchor, 2);
		S.anchor.chain = At(Anchor, 3);
		S.anchor.depth = At(Anchor, 4);
		const auto& Ap = Sys->GetArrayField(TEXT("ap"));
		S.ap.mode = static_cast<ss::ApMode>(static_cast<int32>(At(Ap, 0)));
		S.ap.course = At(Ap, 1);
		Sys->TryGetBoolField(TEXT("underwaterLights"), S.underwaterLights);
		const auto& Radio = Sys->GetArrayField(TEXT("radio"));
		Slot0->VhfChannel = static_cast<int32>(At(Radio, 0));
		Slot0->bDualWatch = At(Radio, 1) > 0;
		Slot0->Shelter = Slot0->ShelterTarget = Session.Sea.ShelterAt(V.pos.x, V.pos.z);
		Slot0->PrevPos = V.pos;
		Slot0->PrevQ = V.q;
		Slot0->Impact = 0;
	}
	const FString ActiveId = Root->GetStringField(TEXT("active"));
	for (int32 I = 0; I < static_cast<int32>(Session.Boats.size()); I++)
		if (ActiveId == UTF8_TO_TCHAR(Session.Boats[I].Vessel->def->id.c_str())) Session.Switch(I);
	Root->TryGetBoolField(TEXT("lights"), Session.bMyLights);
	const TSharedPtr<FJsonObject>* Wp = nullptr;
	Session.bWaypoint = Root->TryGetObjectField(TEXT("waypoint"), Wp);
	if (Session.bWaypoint) Session.Waypoint = {(*Wp)->GetNumberField(TEXT("x")), (*Wp)->GetNumberField(TEXT("z"))};
	Game.CameraMode = static_cast<EShipCamera>(FMath::Clamp(static_cast<int32>(Root->GetNumberField(TEXT("camera"))), 0, 2));
	Game.NewView();
	return true;
}

void FShipSaves::Delete(int32 Slot)
{
	IFileManager::Get().Delete(*PathOf(Slot));
}
