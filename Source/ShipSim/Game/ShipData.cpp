#include "ShipData.h"

#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

#include <string>

DEFINE_LOG_CATEGORY_STATIC(LogShipData, Log, All);

namespace ShipData
{
	bool LoadBytes(const TCHAR* Name, TArray<uint8>& Out)
	{
		const FString Path = FPaths::ProjectContentDir() / TEXT("Data") / Name;
		if (FFileHelper::LoadFileToArray(Out, *Path)) return true;
		UE_LOG(LogShipData, Error, TEXT("Missing %s (run the exporters in Tools/export)"), *Path);
		return false;
	}

	static ss::Json LoadJson(const TCHAR* Name)
	{
		ss::Json Json;
		TArray<uint8> Bytes;
		if (LoadBytes(Name, Bytes))
		{
			const std::string Text(reinterpret_cast<const char*>(Bytes.GetData()), Bytes.Num());
			if (!ss::Json::Parse(Text, Json)) UE_LOG(LogShipData, Error, TEXT("Could not read %s"), Name);
		}
		return Json;
	}

	const ss::World& World()
	{
		static ss::World Instance;
		static bool bLoaded = false;
		if (!bLoaded)
		{
			TArray<uint8> Bin;
			LoadBytes(TEXT("bathy.bin"), Bin);
			Instance.Load(LoadJson(TEXT("world.json")), LoadJson(TEXT("bathy.json")), Bin.GetData(), Bin.Num());
			bLoaded = !Instance.coast.empty();
		}
		return Instance;
	}

	const std::vector<ss::BoatDef>& Boats()
	{
		static std::vector<ss::BoatDef> Instance;
		if (Instance.empty()) Instance = ss::LoadBoats(LoadJson(TEXT("boats.json")));
		return Instance;
	}

	const std::vector<ss::Route>& Routes()
	{
		static std::vector<ss::Route> Instance;
		if (Instance.empty()) Instance = ss::LoadRoutes(LoadJson(TEXT("traffic.json")));
		return Instance;
	}

	const std::vector<ss::BowWaveHull>& BowWaveHulls()
	{
		static std::vector<ss::BowWaveHull> Instance = ss::LoadBowWaveHulls(LoadJson(TEXT("bowwave.json")));
		return Instance;
	}

	const ss::Json& Cockpits()
	{
		static ss::Json Instance = LoadJson(TEXT("cockpits.json"));
		return Instance;
	}

	FQuat ToUE(const ss::Quat& Q)
	{
		const FVector Forward = DirToUE(ss::Vec3(0, 0, -1).Rotated(Q));
		const FVector Right = DirToUE(ss::Vec3(1, 0, 0).Rotated(Q));
		const FVector Up = DirToUE(ss::Vec3(0, 1, 0).Rotated(Q));
		return FQuat(FMatrix(Forward, Right, Up, FVector::ZeroVector));
	}
}
