#include "ShipJob.h"

#include "ShipData.h"
#include "ShipSession.h"


const TCHAR* FShipJob::MissionId(EKind Kind)
{
	return Kind == EKind::Tutorial ? TEXT("tutorial") : Kind == EKind::Towing ? TEXT("tow-container") : TEXT("dock-yacht");
}

std::unique_ptr<ss::Mission> FShipJob::Make(EKind Kind)
{
	if (Kind == EKind::Tutorial) return std::make_unique<ss::TutorialMission>();
	if (Kind == EKind::Towing) return std::make_unique<ss::TowMission>();
	return std::make_unique<ss::DockingMission>();
}

void FShipJob::Open(FShipSession& InSession, EKind Which)
{
	Close();
	Session = &InSession;
	Kind = Which;
	bWeatherWasChanging = Session->bWxChanging;
	Best = Session->Career.Best(MissionId(Kind)).Score;
	bNewBest = false;
	Unlocked.Reset();
	Mission = Make(Kind);
	Mission->Start(*this);
	// Yellow special marks round an anchorage (the tow's; the tutorial's sea buoy ring is only on the chart).
	for (const ss::Mark& Area : Mission->marks)
		for (int32 I = 0; Kind == EKind::Towing && Area.r > 0 && I < 6; I++)
		{
			FMarkBuoy Buoy;
			Buoy.X = Area.x + std::cos(I / 6.0 * 2 * ss::kPi) * Area.r;
			Buoy.Z = Area.z + std::sin(I / 6.0 * 2 * ss::kPi) * Area.r;
			Buoy.Shelter = Session->Sea.ShelterAt(Buoy.X, Buoy.Z);
			Buoys.Add(Buoy);
		}
	Changes++;
	Card = ECard::Briefing;
}

void FShipJob::Close()
{
	if (!Mission || !Session) return;
	Mission->Stop(*this);
	if (ss::Vessel* Casualty = Mission->Casualty()) Casualty->systems.Reset();  // she gets her engine back
	Pier = nullptr;
	Ropes.Reset();
	Buoys.Reset();
	Changes++;
	Session->Sea.basins.clear();
	Mission.reset();
	Card = ECard::None;
	MessageLeft = 0;
	Session->ReleaseWeather(bWeatherWasChanging);
}

void FShipJob::Retry()
{
	if (Session) Open(*Session, Kind);
}

void FShipJob::LinesKey()
{
	if (Mission && Card == ECard::None) Mission->LinesKey(*this);
}

void FShipJob::AfterTick()
{
	if (!Mission || Card != ECard::None) return;
	if (Mission->status != ss::MissionStatus::Complete && Mission->status != ss::MissionStatus::Failed) return;
	Result = Mission->GetDebrief();
	Card = ECard::Result;
	bNewBest = Result.complete && Session->Career.Record(MissionId(Kind), Result.score, Result.stars);
	if (bNewBest) Best = Result.score;
	// Career: anything this job has earned, by name.
	Unlocked.Reset();
	for (const FString& Key : Session->Career.NewlyUnlocked())
	{
		FString What, Id;
		Key.Split(TEXT(":"), &What, &Id);
		if (What == TEXT("boats"))
		{
			for (const FSimBoat& Each : Session->Boats)
				if (Id == UTF8_TO_TCHAR(Each.Vessel->def->id.c_str())) Unlocked.Add(UTF8_TO_TCHAR(Each.Vessel->def->name.c_str()));
		}
		else
			for (int32 K = 0; K < kKinds; K++)
				if (Id == MissionId(static_cast<EKind>(K))) Unlocked.Add(UTF8_TO_TCHAR(Make(static_cast<EKind>(K))->title.c_str()));
	}
}

FSimBoat* FShipJob::Of(const ss::Vessel& V)
{
	for (FSimBoat& Each : Session->Boats)
		if (Each.Vessel.get() == &V) return &Each;
	return nullptr;
}

ss::Vessel* FShipJob::Boat(const char* Id)
{
	for (FSimBoat& Each : Session->Boats)
		if (Each.Vessel->def->id == Id) return Each.Vessel.get();
	return nullptr;
}

void FShipJob::Drive(const char* Id)
{
	for (int32 I = 0; I < static_cast<int32>(Session->Boats.size()); I++)
		if (Session->Boats[I].Vessel->def->id == Id) Session->Switch(I);
}

void FShipJob::Place(ss::Vessel& V, double X, double Z, double HeadingDeg)
{
	FSimBoat* Slot = Of(V);
	if (!Slot) return;
	V.throttleCmd = V.engine = V.steerCmd = V.steer = 0;
	V.systems.Reset();
	Slot->Shelter = Slot->ShelterTarget = Session->Sea.ShelterAt(X, Z);
	Session->Sea.shelter = Slot->Shelter;
	V.Place(X, Z, HeadingDeg);
	// The speed shown is only worked out on a tick, and a card holds those back.
	V.speed = 0;
	V.sog = std::hypot(V.vel.x, V.vel.z);
	Slot->Impact = 0;
	Slot->PrevPos = V.pos;
	Slot->PrevQ = V.q;
}

void FShipJob::SetWind(int Preset, double Knots, double FromDeg)
{
	Session->HoldWeather(Preset, Knots, FromDeg);
}

void FShipJob::AddPier(const ss::Pier& NewPier)
{
	Pier = &NewPier;
	Changes++;
	if (NewPier.hasBasin) Session->Sea.basins.push_back(NewPier.basin);
}

void FShipJob::AddLine(ss::Line& Rope)
{
	Ropes.Add(&Rope);
	Changes++;
}

void FShipJob::RemoveLine(ss::Line& Rope)
{
	Ropes.Remove(&Rope);
	Changes++;
}

void FShipJob::Flash(const std::string& Text)
{
	Message = UTF8_TO_TCHAR(Text.c_str());
	MessageLeft = 4;
}

double FShipJob::Impact(const ss::Vessel& V)
{
	const FSimBoat* Slot = Of(V);
	return Slot ? Slot->Impact : 0;
}

double FShipJob::DistanceToCoast(double X, double Z, double R)
{
	return ShipData::World().DistanceToCoast(X, Z, R);
}
