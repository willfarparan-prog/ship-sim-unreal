#include "ShipData.h"

#include "ShipLandmarks.h"

#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"

#include <algorithm>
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
			// The real buildings modelled (Tools/landmarks) stand in for the city's footprints on their lots.
			ShipLandmarks::Adjust(Instance.footprints);
			// The channel marks and lighthouses (Tools/navaids/build.py).
			if (bLoaded && FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Data/navaids.json")))
			{
				const int Dropped = ss::LoadNavAids(LoadJson(TEXT("navaids.json")), Instance, Instance.navaids, Instance.routes);
				UE_LOG(LogShipData, Display, TEXT("SHIPSIM navaids: %d marks, %d channels (%d on land left out)"),
					static_cast<int32>(Instance.navaids.size()), static_cast<int32>(Instance.routes.size()), Dropped);
			}
		}
		return Instance;
	}

	const std::vector<ss::Json>& Extras()
	{
		static std::vector<ss::Json> Instance;
		static bool bLooked = false;
		if (bLooked) return Instance;
		bLooked = true;
		TArray<FString> Files;
		IFileManager::Get().FindFiles(Files, *(FPaths::ProjectContentDir() / TEXT("Data/Extra/*.json")), true, false);
		Files.Sort();
		for (const FString& File : Files)
		{
			ss::Json Extra = LoadJson(*(FString(TEXT("Extra/")) + File));
			const FString Id = UTF8_TO_TCHAR(Extra["model"].Str(Extra["boat"]["id"].Str()).c_str());
			// A model kept out of git may not be here: leave that boat out.
			if (!Id.IsEmpty() && FPackageName::DoesPackageExist(TEXT("/Game/Boats/SM_boat_") + Id)) Instance.push_back(std::move(Extra));
		}
		return Instance;
	}

	FString ModelOf(const std::string& Id)
	{
		for (const ss::Json& Extra : Extras())
			if (Extra["boat"]["id"].Str() == Id) return UTF8_TO_TCHAR(Extra["model"].Str(Id).c_str());
		return UTF8_TO_TCHAR(Id.c_str());
	}

	const std::vector<ss::BoatDef>& Boats()
	{
		static std::vector<ss::BoatDef> Instance;
		if (Instance.empty())
		{
			Instance = ss::LoadBoats(LoadJson(TEXT("boats.json")));
			for (const ss::Json& Extra : Extras()) ss::AddBoat(Instance, Extra);
		}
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
		static std::vector<ss::BowWaveHull> Instance = [] {
			std::vector<ss::BowWaveHull> Hulls = ss::LoadBowWaveHulls(LoadJson(TEXT("bowwave.json")));
			for (const ss::Json& Extra : Extras())
				for (ss::BowWaveHull& Hull : ss::LoadBowWaveHulls(Extra["bowwave"])) Hulls.push_back(std::move(Hull));
			return Hulls;
		}();
		return Instance;
	}

	const ss::Json& Cockpits()
	{
		static ss::Json Instance = [] {
			ss::Json All = LoadJson(TEXT("cockpits.json"));
			// An added boat borrows another's helm, set down elsewhere in her:
			// {"like": "yacht", "shift": [x, y, z]} in model metres.
			for (const ss::Json& Extra : Extras())
			{
				const ss::Json& Want = Extra["cockpit"];
				// Or she has a helm of her own, laid out in her file.
				if (Want["screens"].Size() > 0)
				{
					const std::string Own = Extra["boat"]["id"].Str();
					const size_t At = std::find(All.keys.begin(), All.keys.end(), Own) - All.keys.begin();
					if (At < All.keys.size()) All.items[At] = Want;
					else
					{
						All.keys.push_back(Own);
						All.items.push_back(Want);
					}
					continue;
				}
				const std::string Like = Want["like"].Str();
				ss::Json Layout = All[Like.c_str()];
				if (Layout.type != ss::Json::Type::Obj) continue;
				ss::Json Mesh;
				Mesh.type = ss::Json::Type::Str;
				Mesh.s = Like;
				Layout.keys.push_back("mesh");
				Layout.items.push_back(Mesh);
				Layout.keys.push_back("shift");
				Layout.items.push_back(Want["shift"]);
				All.keys.push_back(Extra["boat"]["id"].Str());
				All.items.push_back(std::move(Layout));
			}
			return All;
		}();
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
