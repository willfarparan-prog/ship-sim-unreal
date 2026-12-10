#include "ShipCareer.h"

#include "Misc/ConfigCacheIni.h"

namespace
{
	const TCHAR* kSection = TEXT("ShipSim.Career");

	/** What earns a thing: any one of these jobs done (a later one counts for the earlier), or this many stars. */
	struct FNeed
	{
		const TCHAR* Id;
		TArray<const TCHAR*> Missions;
		int32 Stars = 0;
		const TCHAR* How;
	};
	const TArray<FNeed>& Boats()
	{
		static const TArray<FNeed> List = {
			{TEXT("speedboat"), {}, 0, TEXT("Yours from the start")},
			{TEXT("tug"), {TEXT("tutorial"), TEXT("tow-container"), TEXT("dock-yacht")}, 0, TEXT("Finish the tutorial")},
			{TEXT("yacht"), {TEXT("tow-container"), TEXT("dock-yacht")}, 0, TEXT("Tow the dead ship to the anchorage")},
			{TEXT("tanker"), {TEXT("dock-yacht")}, 0, TEXT("Berth the superyacht at the marina")},
			{TEXT("container"), {}, 5, TEXT("Earn 5 stars in all")},
		};
		return List;
	}
	const TArray<FNeed>& Missions()
	{
		static const TArray<FNeed> List = {
			{TEXT("tutorial"), {}, 0, TEXT("")},
			{TEXT("tow-container"), {TEXT("tutorial"), TEXT("tow-container")}, 0, TEXT("Finish the tutorial first")},
			{TEXT("dock-yacht"), {TEXT("tow-container"), TEXT("dock-yacht")}, 0, TEXT("Complete the tow first")},
		};
		return List;
	}
	const FNeed* Find(const TArray<FNeed>& List, const FString& Id)
	{
		for (const FNeed& Need : List)
			if (Id == Need.Id) return &Need;
		return nullptr;
	}
}

void FShipCareer::Load()
{
	Bests.Reset();
	Seen.Reset();
	bFreePlay = false;
	if (!bKeep) return;
	GConfig->GetBool(kSection, TEXT("FreePlay"), bFreePlay, GGameUserSettingsIni);
	FString List;
	if (GConfig->GetString(kSection, TEXT("Seen"), List, GGameUserSettingsIni))
	{
		TArray<FString> Parts;
		List.ParseIntoArray(Parts, TEXT(","));
		Seen.Append(Parts);
	}
	for (const FNeed& Need : Missions())
	{
		FBest B;
		if (GConfig->GetInt(kSection, *(FString(TEXT("Best.")) + Need.Id), B.Score, GGameUserSettingsIni))
		{
			GConfig->GetInt(kSection, *(FString(TEXT("Stars.")) + Need.Id), B.Stars, GGameUserSettingsIni);
			Bests.Add(Need.Id, B);
		}
	}
	// The bests the jobs kept before there was a career.
	const auto Old = [this](const TCHAR* Key, const TCHAR* Id) {
		int32 Score = -1;
		if (Bests.Contains(Id) || !GConfig->GetInt(TEXT("ShipSim"), Key, Score, GGameUserSettingsIni) || Score < 0) return;
		Bests.Add(Id, {Score, Score >= 90 ? 3 : Score >= 70 ? 2 : 1});
	};
	Old(TEXT("TowBest"), TEXT("tow-container"));
	Old(TEXT("DockBest"), TEXT("dock-yacht"));
}

void FShipCareer::Save() const
{
	if (!bKeep) return;
	GConfig->SetBool(kSection, TEXT("FreePlay"), bFreePlay, GGameUserSettingsIni);
	GConfig->SetString(kSection, TEXT("Seen"), *FString::Join(Seen.Array(), TEXT(",")), GGameUserSettingsIni);
	for (const FNeed& Need : Missions())
	{
		const FBest* B = Bests.Find(Need.Id);
		const FString Score = FString(TEXT("Best.")) + Need.Id, Stars = FString(TEXT("Stars.")) + Need.Id;
		if (B)
		{
			GConfig->SetInt(kSection, *Score, B->Score, GGameUserSettingsIni);
			GConfig->SetInt(kSection, *Stars, B->Stars, GGameUserSettingsIni);
		}
		else
		{
			GConfig->RemoveKey(kSection, *Score, GGameUserSettingsIni);
			GConfig->RemoveKey(kSection, *Stars, GGameUserSettingsIni);
		}
	}
	// Moved in from the keys the jobs kept before there was a career.
	GConfig->RemoveKey(TEXT("ShipSim"), TEXT("TowBest"), GGameUserSettingsIni);
	GConfig->RemoveKey(TEXT("ShipSim"), TEXT("DockBest"), GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

FShipCareer::FBest FShipCareer::Best(const FString& Mission) const
{
	const FBest* B = Bests.Find(Mission);
	return B ? *B : FBest();
}

bool FShipCareer::Record(const FString& Mission, int32 Score, int32 Stars)
{
	const FBest* Prev = Bests.Find(Mission);
	if (Prev && Score <= Prev->Score) return false;
	Bests.Add(Mission, {Score, Stars});
	Save();
	return true;
}

int32 FShipCareer::Stars() const
{
	int32 N = 0;
	for (const auto& Pair : Bests) N += Pair.Value.Stars;
	return N;
}

namespace
{
	bool Met(const FNeed* Need, const TMap<FString, FShipCareer::FBest>& Bests, int32 Stars)
	{
		if (!Need || (Need->Missions.IsEmpty() && Need->Stars == 0)) return true;
		for (const TCHAR* Id : Need->Missions)
			if (Bests.Contains(Id)) return true;
		return Need->Stars > 0 && Stars >= Need->Stars;
	}
}

bool FShipCareer::BoatUnlocked(const FString& Boat) const { return bFreePlay || Met(Find(Boats(), Boat), Bests, Stars()); }
bool FShipCareer::MissionUnlocked(const FString& Mission) const { return bFreePlay || Met(Find(Missions(), Mission), Bests, Stars()); }

FString FShipCareer::BoatHow(const FString& Boat)
{
	const FNeed* Need = Find(Boats(), Boat);
	return Need ? Need->How : TEXT("");
}

FString FShipCareer::MissionHow(const FString& Mission)
{
	const FNeed* Need = Find(Missions(), Mission);
	return Need && *Need->How ? Need->How : TEXT("Locked");
}

void FShipCareer::SetFreePlay(bool bOn)
{
	bFreePlay = bOn;
	Save();
}

TArray<FString> FShipCareer::NewlyUnlocked()
{
	TArray<FString> Out;
	for (const auto& [Kind, List] : {TPair<const TCHAR*, const TArray<FNeed>*>(TEXT("boats"), &Boats()), TPair<const TCHAR*, const TArray<FNeed>*>(TEXT("missions"), &Missions())})
		for (const FNeed& Need : *List)
		{
			const FString Key = FString(Kind) + TEXT(":") + Need.Id;
			if ((Need.Missions.IsEmpty() && Need.Stars == 0) || Seen.Contains(Key) || !Met(&Need, Bests, Stars())) continue;
			Seen.Add(Key);
			Out.Add(Key);
		}
	if (!Out.IsEmpty()) Save();
	return Out;
}

void FShipCareer::ResetProgress()
{
	Bests.Reset();
	Seen.Reset();
	bFreePlay = false;
	Save();
}
