#include "ShipGameMode.h"

#include "ShipBoat.h"
#include "ShipCar.h"
#include "ShipCockpit.h"
#include "ShipConsole.h"
#include "ShipLights.h"
#include "ShipMap.h"
#include "ShipMenu.h"
#include "ShipNavAids.h"
#include "ShipSaves.h"
#include "ShipData.h"
#include "ShipHUD.h"
#include "ShipLandmarks.h"
#include "ShipMarinas.h"
#include "ShipOcean.h"
#include "ShipPier.h"
#include "ShipPlants.h"
#include "ShipProps.h"
#include "ShipRocks.h"
#include "ShipProfile.h"
#include "ShipSound.h"
#include "ShipWakeField.h"
#include "ShipSpindrift.h"
#include "ShipSpray.h"
#include "ShipTraffic.h"
#include "ShipWeather.h"
#include "ShipUnderwater.h"
#include "ShipWakes.h"
#include "ShipWalker.h"
#include "ShipTrackpad.h"
#include "Framework/Application/SlateApplication.h"
#include "ShipWorld.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "InputKeyEventArgs.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "RHIGlobals.h"
#include "TimerManager.h"
#include "UnrealClient.h"
#if WITH_EDITOR
#include "ShaderCompiler.h"
#endif

namespace
{
	/** Testing (-ShipViews): what the chase camera looks at, how far forward of her middle (1 her stem; 0: as usual) and up (m). */
	FVector2D TestAim(0, 0);
}

AShipGameMode::AShipGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;  // to read the map's keys and mouse
	DefaultPawnClass = nullptr;
	HUDClass = AShipHUD::StaticClass();
}

void AShipGameMode::BeginPlay()
{
	Super::BeginPlay();
	UWorld* World = GetWorld();
	if (FSlateApplication::IsInitialized())
	{
		Trackpad = MakeShared<FShipTrackpad>();
		FSlateApplication::Get().RegisterInputPreProcessor(Trackpad);
	}

	// Start in the yacht, off the Government Cut jetties; a new career starts
	// in the go-fast, the one boat that is yours from the start. Test runs
	// leave the player's progress alone: they sail in free play unless
	// -ShipCareer asks for a fresh career.
	FParse::Value(FCommandLine::Get(), TEXT("ShipShots="), ShotDir);
	Session.Career.bKeep = ShotDir.IsEmpty();
	Session.Career.Load();
	FShipSaves::bTesting = !Session.Career.bKeep;
	if (!Session.Career.bKeep) Session.Career.bFreePlay = !FParse::Param(FCommandLine::Get(), TEXT("ShipCareer"));
	// The menu's Graphics and Weather choices (test runs take the defaults).
	Settings.Load(Session.Career.bKeep);
	WeatherPrefs.Load(Session.Career.bKeep);
	if (Session.Career.bKeep)
	{
		Session.WeatherChoice = WeatherPrefs.bChanging ? WeatherPrefs.Story + 1 : 0;
		Session.StartHour = WeatherPrefs.StartHour;
		Session.WxRate = WeatherPrefs.Clock;
	}
	Session.Active = 4;
	int32 Value = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipBoat="), Value)) Session.Active = Value - 1;
	else if (!Session.Career.BoatUnlocked(TEXT("yacht"))) Session.Active = 3;
	// Testing: -ShipPeak=1 makes the wind sea plain Pierson-Moskowitz again (no JONSWAP peak), to compare.
	double Peak = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipPeak="), Peak)) Session.Sea.peakGamma = Peak;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipSea="), Value))
	{
		// A sea state asked for by number: fixed weather, unless a story is too.
		Session.SeaPreset = Value;
		Session.WeatherChoice = 0;
	}
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipWeather="), Value)) Session.WeatherChoice = Value;  // 0 fixed, 1 trades, 2 front, 3 squalls, 4 fog
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipWeatherSeed="), Value)) Session.WxSeed = Value;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipTrafficSeed="), Value)) Session.TrafficSeed = Value;  // testing: the same ships each run
	double Hours = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipHour="), Hours)) Session.StartHour = Hours;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipClock="), Hours)) Session.WxRate = Hours;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipSkip="), Hours)) Session.SkipHours = Hours;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipStorm="), Hours)) Session.StormAt = Hours;
	if (FParse::Param(FCommandLine::Get(), TEXT("ShipDark"))) Session.bMyLights = false;  // testing: your lights off
	bQuick = FParse::Param(FCommandLine::Get(), TEXT("ShipQuick"));
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipTraffic="), Value)) Session.Density = Value;
	// The sea's snapshots are made on another thread, with everything the
	// water material reads as well as what the boats float on.
	Session.Sea.SetVisuals(true);
	Debug.BeforeStart(Session);
	Session.Start();
	Debug.AfterStart(Session);
	Session.Sea.StartWorker();
	Session.Wake.StartWorker();
	if (Session.Boats.empty()) return;

	for (const FSimBoat& Boat : Session.Boats)
	{
		AShipBoat* Actor = World->SpawnActor<AShipBoat>();
		const ss::Vec3& Cg = Boat.Vessel->cg;
		const FString Id = UTF8_TO_TCHAR(Boat.Vessel->def->id.c_str());
		Actor->SetModel(FString(TEXT("boat_")) + ShipData::ModelOf(Boat.Vessel->def->id), ShipData::ToUE(-Cg.x, -Cg.y, -Cg.z));
		Boat.Vessel->systems.hasUnderwaterLights = Actor->HasUnderwaterLamps();
		Actor->SetWalkable();  // for walking about on her (Tab)
		BoatActors.Add(Actor);
		// Her wheelhouse: consoles, levers and screens, riding with her.
		AShipCockpit* Helm = World->SpawnActor<AShipCockpit>();
		Helm->AttachToActor(Actor, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		Helm->Build(Id, ShipData::ToUE(-Cg.x, -Cg.y, -Cg.z));
		Cockpits.Add(Helm);
	}
	LookPitch = HelmPitch();
	for (const ss::Buoy& Buoy : ShipData::World().buoys)
	{
		AShipBoat* Actor = World->SpawnActor<AShipBoat>();
		Actor->SetModel(FString(TEXT("buoy_")) + UTF8_TO_TCHAR(Buoy.type.c_str()), FVector::ZeroVector);
		BuoyActors.Add(Actor);
		BuoyShelter.push_back(Session.Sea.ShelterAt(Buoy.x, Buoy.z));
	}

	for (TActorIterator<AShipOcean> It(World); It; ++It) Ocean = *It;
	if (!Ocean) Ocean = World->SpawnActor<AShipOcean>();
	if (!TActorIterator<AShipWorld>(World)) World->SpawnActor<AShipWorld>();
	for (TActorIterator<AShipWorld> It(World); It; ++It) Ocean->SetBeach(It->BeachMaterial());
	PlantsActor = World->SpawnActor<AShipPlants>();
	World->SpawnActor<AShipMarinas>();  // static: lays itself out once
	PropsActor = World->SpawnActor<AShipProps>();
	RocksActor = World->SpawnActor<AShipRocks>();
	LandmarksActor = World->SpawnActor<AShipLandmarks>();
	SprayActor = World->SpawnActor<AShipSpray>();
	SpindriftActor = World->SpawnActor<AShipSpindrift>();
	WakeField = World->SpawnActor<AShipWakeField>();
	WakesActor = World->SpawnActor<AShipWakes>();
	UnderwaterActor = World->SpawnActor<AShipUnderwater>();
	WeatherActor = World->SpawnActor<AShipWeather>();
	LightsActor = World->SpawnActor<AShipLights>();
	NavAidsActor = World->SpawnActor<AShipNavAids>();
	SoundActor = World->SpawnActor<AShipSound>();
	FString Tape;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipSoundDump="), Tape)) SoundActor->Record(Tape);
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipVhf="), Value))  // testing: start on this channel (0 is 16)
		Session.CurrentBoat().VhfChannel = FMath::Clamp(Value, 0, ss::kVhfCount - 1);

	TrafficActor = World->SpawnActor<AShipTraffic>();
	PierActor = World->SpawnActor<AShipPier>();
	Camera = World->SpawnActor<ACameraActor>();
	Camera->GetCameraComponent()->bConstrainAspectRatio = false;
	Camera->GetCameraComponent()->SetFieldOfView(85);
	// You on foot, waiting below decks until you leave the helm (Tab).
	FActorSpawnParameters Spawn;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Walker = World->SpawnActor<AShipWalker>(FVector(0, 0, -100000), FRotator::ZeroRotator, Spawn);
	if (Walker)
	{
		Walker->Follow(this);
		SetWalkerActive(false);
	}
	bDriveSoon = FParse::Param(FCommandLine::Get(), TEXT("ShipDrive"));
	bWalkSoon = !bDriveSoon && FParse::Param(FCommandLine::Get(), TEXT("ShipWalk"));

	if (APlayerController* PC = World->GetFirstPlayerController())
	{
		PC->bAutoManageActiveCameraTarget = false;
		PC->SetViewTarget(Camera);
		PC->bShowMouseCursor = true;
		FInputModeGameAndUI Mode;
		Mode.SetHideCursorDuringCapture(true);
		PC->SetInputMode(Mode);
	}

	// Easy on a fanless laptop: 60 frames a second, drawn at 70% and upscaled,
	// with High rather than Epic effects. (Set here: Unreal's own user
	// settings undo the same lines in the config files.)
	// Testing: -ShipMaxFps=<n> (0: uncapped) lets Tools/perf/bench.sh time the
	// GPU flat out; capped, an Apple GPU slows its clock to fit and its times
	// say little about the work.
	int32 MaxFps = 60;
	FParse::Value(FCommandLine::Get(), TEXT("ShipMaxFps="), MaxFps);
	GEngine->Exec(World, *FString::Printf(TEXT("t.MaxFPS %d"), MaxFps));
	// Testing: -ShipBowWaves=0 draws no water against the hulls.
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipBowWaves="), Value)) Settings.bBowWaves = Value != 0;
	// Testing: -ShipFoamMap=0 keeps no foam map (whitecaps from the squeeze history alone, no foam against the hulls).
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipFoamMap="), Value) && Ocean) Ocean->bFoamMap = Value != 0;
	// -ShipUnderwater=0: the hulls don't show through the water.
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipUnderwater="), Value)) Settings.bUnderwater = Value != 0;
	Settings.Apply(*this);

	// Testing: -ShipAt=x,z moves the boat (sim metres from Government Cut); -ShipAt=x,z,h,kt heads her h degrees too, already making kt knots.
	FString At, East, South;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipAt="), At, false) && At.Split(TEXT(","), &East, &South))
	{
		FSimBoat& Boat = Session.CurrentBoat();
		const double X = FCString::Atod(*East), Z = FCString::Atod(*South);
		Boat.Shelter = Boat.ShelterTarget = Session.Sea.ShelterAt(X, Z);
		Session.Sea.shelter = Boat.Shelter;
		FString Rest, Heading;
		const bool bHeads = South.Split(TEXT(","), &Rest, &Heading);
		Boat.Vessel->Place(X, Z, bHeads ? FCString::Atod(*Heading) : Boat.Vessel->def->spawnHeading);
		FString Way;
		if (bHeads && Heading.Split(TEXT(","), &Rest, &Way))
		{
			const double H = FMath::DegreesToRadians(FCString::Atod(*Heading)), Knots = FCString::Atod(*Way) * ss::kKnot;
			Boat.Vessel->vel = ss::Vec3(FMath::Sin(H) * Knots, 0, -FMath::Cos(H) * Knots);
		}
		Boat.PrevPos = Boat.Vessel->pos;
		Boat.PrevQ = Boat.Vessel->q;
	}

	FParse::Value(FCommandLine::Get(), TEXT("ShipShots="), ShotDir);
	FParse::Value(FCommandLine::Get(), TEXT("ShipThrottle="), ShotThrottle);
	// Testing the console: its range (0..6), the chart, and areas to click in
	// the helm view before its picture is taken.
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipRange="), Value)) Bridge.range = FMath::Clamp(Value, 0, ss::kScopeRanges - 1);
	if (FParse::Param(FCommandLine::Get(), TEXT("ShipChart"))) Bridge.chart = true;
	FParse::Value(FCommandLine::Get(), TEXT("ShipClick="), ShotClicks, false);
	// Testing the map: -ShipWaypoint=X,Z (sim metres), -ShipMap (a picture of it), -ShipMapClick=U,V.
	bShotMap = FParse::Param(FCommandLine::Get(), TEXT("ShipMap"));
	bShotMenu = FParse::Param(FCommandLine::Get(), TEXT("ShipMenuPages"));
	FString Pair, A, B;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipWaypoint="), Pair, false) && Pair.Split(TEXT(","), &A, &B))
	{
		Session.bWaypoint = true;
		Session.Waypoint = {FCString::Atod(*A), FCString::Atod(*B)};
	}
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipMapClick="), Pair, false) && Pair.Split(TEXT(","), &A, &B))
		ShotMapClick = FVector2D(FCString::Atod(*A), FCString::Atod(*B));
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipMapMove="), Pair, false) && Pair.Split(TEXT(","), &A, &B))
		ShotMapMove = FVector2D(FCString::Atod(*A), FCString::Atod(*B));
	FParse::Value(FCommandLine::Get(), TEXT("ShipDrag="), ShotDrag);
	FString Keys;
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipKeys="), Keys, false))
	{
		TArray<FString> Each;
		Keys.ParseIntoArray(Each, TEXT(","));
		for (const FString& One : Each)
		{
			FString Name, When;
			if (One.Split(TEXT("@"), &Name, &When)) ShotKeys.Emplace(FCString::Atod(*When), FKey(*Name));
		}
	}
	// Testing the docking job: its briefing ("brief"), the approach from where
	// it starts ("run"), lying at the berth with the lines going out ("dock"),
	// heading straight for the pier ("ram"), or for its walkway, which has no
	// fenders ("walk"). Towing: its briefing ("towbrief"), the start ("tow"),
	// the tug under her bow passing the line ("towline"), or the same with her
	// already in the anchorage ("towdone").
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipJob="), ShotJob))
	{
		FShipJob& Job = Session.Job;
		const bool bTow = ShotJob.StartsWith(TEXT("tow")), bTutorial = ShotJob.StartsWith(TEXT("tut"));
		Job.Open(Session, bTutorial ? FShipJob::EKind::Tutorial : bTow ? FShipJob::EKind::Towing : FShipJob::EKind::Docking);
		NewView();
		if (!ShotJob.EndsWith(TEXT("brief"))) Job.Begin();
		if (ShotJob == TEXT("towline") || ShotJob == TEXT("towdone"))
		{
			const ss::TowMission& Tow = static_cast<const ss::TowMission&>(*Job.Mission);
			ss::Vessel& Casualty = *Job.Mission->Casualty();
			ss::Vessel& Tug = Session.Current();
			if (ShotJob == TEXT("towdone")) Job.Place(Casualty, Tow.anchorageX, Tow.anchorageZ, 90);
			for (ss::Engine& Engine : Casualty.systems.engines) Engine.state = ss::EngineState::Off;
			const ss::Vec3 Bow = Tow.BowWorld(), Ahead = ss::Vec3(0, 0, -1).Rotated(Casualty.q);
			const double Off = 25 + ss::Fitting(Tug, "hook").z;
			Job.Place(Tug, Bow.x + Ahead.x * Off, Bow.z + Ahead.z * Off, Casualty.Heading());
		}
		if (ShotJob == TEXT("dock"))
		{
			const ss::Pier& Pier = *Job.Pier;
			Job.Place(Session.Current(), Pier.berthX + Pier.outX * 0.6, Pier.berthZ + Pier.outZ * 0.6, Job.Docking()->berthHeading);
		}
		if (ShotJob == TEXT("ram"))
		{
			const ss::Pier& Pier = *Job.Pier;
			Job.Place(Session.Current(), Pier.berthX + Pier.outX * 50, Pier.berthZ + Pier.outZ * 50, ss::Bearing(-Pier.outX, -Pier.outZ));
		}
		if (ShotJob == TEXT("walk"))
		{
			double X = 0, Z = 0;
			Job.Pier->OnFace(45, -35, X, Z);
			Job.Place(Session.Current(), X, Z, ss::Bearing(-Job.Pier->alongX, -Job.Pier->alongZ));
		}
	}
	bReady = true;
}

void AShipGameMode::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Trackpad.IsValid() && FSlateApplication::IsInitialized()) FSlateApplication::Get().UnregisterInputPreProcessor(Trackpad);
	Trackpad.Reset();
	// The sea's and the wake's worker threads stop with play, not whenever the
	// garbage collector gets round to this game mode (a PIE session or a level
	// change would otherwise leave them running on a world that has gone).
	Session.Wake.StopWorker();
	Session.Sea.StopWorker();
	Debug.End();
	Super::EndPlay(Reason);
}

void AShipGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Trackpad.IsValid())
	{
		Trackpad->bActive = !bMenuOpen;
		Trackpad->Take(PadSwipe, PadPinch);
	}
	if (!bReady) return;
	if (bMenuOpen)
	{
		// Paused: only the menu, and the test pictures' clock.
		if (APlayerController* PC = GetWorld()->GetFirstPlayerController()) ReadMenuInput(PC);
		if (!ShotDir.IsEmpty()) RunScreenshots();
		return;
	}
	{
		SHIP_SCOPE(Input);
		ReadInput(DeltaSeconds);
	}
	Session.Job.Camera = static_cast<int32>(CameraMode);  // the tutorial asks you to change the view
	{
		SHIP_SCOPE(Advance);
		Session.Advance(DeltaSeconds);
	}
	LeaveAsked = FMath::Max(0.0, LeaveAsked - DeltaSeconds);
	Bridge.Update(DeltaSeconds, Session.Current().systems.underKeel);
	{
		SHIP_SCOPE(PlaceActors);
		PlaceActors(DeltaSeconds);
	}
	Debug.Draw(GetWorld(), Session);
	if (bDriveSoon && !Session.Job.Mission)
	{
		bDriveSoon = false;
		GoAshore();
	}
	else if (bWalkSoon)
	{
		bWalkSoon = false;
		LeaveHelm();
	}
	{
		SHIP_SCOPE(PlaceCamera);
		PlaceCamera(DeltaSeconds);
	}
	// Only the boat being driven keeps her screens going.
	if (CockpitAwake != Session.Active && Cockpits.IsValidIndex(CockpitAwake)) Cockpits[CockpitAwake]->Sleep();
	CockpitAwake = Session.Active;
	if (Cockpits.IsValidIndex(CockpitAwake))
	{
		SHIP_SCOPE(Cockpit);
		Cockpits[CockpitAwake]->Update(*this, DeltaSeconds, CameraMode == EShipCamera::Helm && !bOnFoot && !Car, WeatherActor ? WeatherActor->ExposureStops() : 0);
	}
	if (!ShotDir.IsEmpty()) RunScreenshots();
}

void AShipGameMode::ReadInput(float Dt)
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC) return;
	const auto Down = [PC](const FKey& Key) { return PC->IsInputKeyDown(Key); };
	const auto Hit = [PC](const FKey& Key) { return PC->WasInputKeyJustPressed(Key); };
	const auto Stick = [PC](const FKey& Key) {
		const double V = PC->GetInputAnalogKeyState(Key);
		return FMath::Abs(V) < 0.1 ? 0.0 : FMath::Sign(V) * (FMath::Abs(V) - 0.1) / 0.9;
	};

	WeatherNoteLeft = FMath::Max(0.0, WeatherNoteLeft - Dt);
	if (Car)
	{
		StreetInput(PC, Dt);
		return;
	}
	if (ReadJobKeys(PC)) return;
	const bool bJob = Session.Job.Mission != nullptr;
	// A job wants you at the helm.
	if (bOnFoot && bJob) TakeHelm(Session.Active, true);
	// Tab: leave the helm and walk about, or take a helm within reach.
	if (Hit(EKeys::Tab) || Hit(EKeys::Gamepad_RightThumbstick))
	{
		if (bOnFoot)
		{
			double Away = 0;
			const int32 Near = HelmInReach(&Away);
			if (Near >= 0) TakeHelm(Near);
			else if (Away > 0) Say(FString::Printf(TEXT("The helm is %.0f m away: walk to it, then Tab"), Away), 3);
			else Say(TEXT("Get aboard one of your boats and walk to her helm"), 3);
		}
		else if (bJob) Say(TEXT("On a job: stay at the helm (P leaves the job)"));
		else LeaveHelm();
	}

	// Boats and views.
	const FKey Digits[] = {EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five};
	for (int32 Key = 0; Key < 5; Key++)
	{
		if (!Hit(Digits[Key])) continue;
		if (bOnFoot)
		{
			Say(TEXT("On foot: take the helm (Tab) to change boats"));
			break;
		}
		int32 I = Key;
		// 5 again goes between the yachts: the superyacht, then any added after her.
		const int32 Yachts = static_cast<int32>(Session.Boats.size()) - 4;
		if (Key == 4 && Yachts > 1 && !bJob)
		{
			const int32 From = Session.Active >= 4 ? Session.Active - 3 : 0;
			for (int32 K = Yachts - 1; K >= 0; K--)
			{
				const int32 Next = 4 + (From + K) % Yachts;
				if (Session.Career.BoatUnlocked(UTF8_TO_TCHAR(Session.Boats[Next].Vessel->def->id.c_str()))) I = Next;
			}
		}
		if (I != Session.Active)
		{
			const ss::BoatDef& Def = *Session.Boats[I].Vessel->def;
			if (bJob) Say(TEXT("On a job: leave it (P) to change boats"));
			// Career: boats not yet earned stay locked (jobs hand you theirs).
			else if (!Session.Career.BoatUnlocked(UTF8_TO_TCHAR(Def.id.c_str())))
				Say(FString::Printf(TEXT("%s is locked: %s (Esc, Career)"), UTF8_TO_TCHAR(Def.name.c_str()), *FShipCareer::BoatHow(UTF8_TO_TCHAR(Def.id.c_str()))), 4);
			else
			{
				Session.Switch(I);
				NewView();
			}
		}
	}
	if (!bOnFoot && (Hit(EKeys::V) || Hit(EKeys::Gamepad_FaceButton_Top)))
	{
		if (CameraMode == EShipCamera::Top && !bJob)
		{
			GoAshore();
			return;
		}
		CameraMode = static_cast<EShipCamera>((static_cast<int32>(CameraMode) + 1) % 3);
		LookYaw = 0;
		LookPitch = HelmPitch();
		bSnap = true;
	}
	if (Hit(EKeys::H)) bHelp = !bHelp;
	// The bridge console: B shows or hides it in this view; C swaps radar
	// and chart, ; and ' set the range.
	if (Hit(EKeys::B))
	{
		bool& bShow = Bridge.show[static_cast<int32>(CameraMode)];
		bShow = !bShow;
	}
	if (Hit(EKeys::C)) Bridge.chart = !Bridge.chart;
	if (Hit(EKeys::Semicolon)) Bridge.StepRange(-1);
	if (Hit(EKeys::Apostrophe)) Bridge.StepRange(1);
	// Esc the pause menu; M (or the pad's View button) its map; Shift+M the small chart's range.
	const bool bShift = Down(EKeys::LeftShift) || Down(EKeys::RightShift);
	if (Hit(EKeys::M) && bShift) MapZoom = (MapZoom + 1) % 3;
	else if (Hit(EKeys::M) || Hit(EKeys::Gamepad_Special_Left))
	{
		ShowMenu(true, 0);
		return;
	}
	else if (Hit(EKeys::Escape))
	{
		ShowMenu(true);
		return;
	}
	if (Hit(EKeys::N)) Session.SetDensity((Session.Density + 1) % ss::kDensityCount);

	// Weather: Y the story (or fixed weather), U the clock, O the time of day;
	// K and the wind keys hand the sea back to the sea states. A job sets its
	// own weather, so these but the time wait until it is over.
	if (bJob && (Hit(EKeys::Y) || Hit(EKeys::K) || Hit(EKeys::Comma) || Hit(EKeys::Period)))
		Say(TEXT("The job sets the weather: leave it (P) to change it"));
	if (!bJob && Hit(EKeys::Y))
	{
		const int32 Next = (Session.WeatherStory() + 2) % (ss::kStoryCount + 1) - 1;  // fixed, then each story
		Session.SetWeather(Next);
		WeatherNote = Next < 0 ? FString(TEXT("Fixed weather: the sea-state keys (K , .) are in charge"))
			: FString(UTF8_TO_TCHAR(ss::StoryAt(Next).label)) + TEXT(": ") + UTF8_TO_TCHAR(ss::StoryAt(Next).blurb);
		WeatherNoteLeft = 12;
	}
	// L sends the lines ashore during a job (the console still works the lights).
	if (Hit(EKeys::Gamepad_LeftThumbstick) || (bJob && Hit(EKeys::L))) Session.Job.LinesKey();
	if (!bJob && Hit(EKeys::L))
	{
		Session.bMyLights = !Session.bMyLights;
		WeatherNote = Session.bMyLights ? TEXT("Navigation lights on") : TEXT("Navigation lights off");
		WeatherNoteLeft = 5;
	}
	// A reminder, once a night (Rule 20).
	if (Session.Night > 0.5 && !Session.bMyLights && !bLightsTold && !bJob)
	{
		bLightsTold = true;
		WeatherNote = TEXT("Sunset or thick weather: show your navigation lights (L) - Rule 20");
		WeatherNoteLeft = 12;
	}
	if (Session.Night < 0.2) bLightsTold = false;
	if (Hit(EKeys::U)) Session.CycleClock();
	if (Hit(EKeys::O)) Session.NextHour();
	if (!bJob && Hit(EKeys::K))
	{
		Session.FixWeather();
		Session.SetSeaPreset((Session.SeaPreset + 1) % ss::kSeaStates);
	}
	if (!bJob && Hit(EKeys::Period))
	{
		Session.FixWeather();
		Session.NudgeWind(3);
	}
	if (!bJob && Hit(EKeys::Comma))
	{
		Session.FixWeather();
		Session.NudgeWind(-3);
	}

	// On foot the keys walk instead of working the bridge.
	if (bOnFoot)
	{
		ReadWalkInput(PC, Dt);
		ReadSoundKeys(PC);
		return;
	}

	// Look around: drag with the mouse, or the right stick.
	double DX = 0, DY = 0;
	const bool bOnConsole = Console() && Console()->Mouse(*this, PC);
	if ((Down(EKeys::LeftMouseButton) && !bOnConsole) || Down(EKeys::RightMouseButton))
	{
		float MX = 0, MY = 0;
		PC->GetInputMouseDelta(MX, MY);
		DX = MX * 0.035;
		DY = MY * 0.035;
	}
	DX += Stick(EKeys::Gamepad_RightX) * Dt * 1.8;
	DY += Stick(EKeys::Gamepad_RightY) * Dt * 1.2;
	// Two fingers on a trackpad: about 0.2 degrees a point, so one swipe across the pad is a quarter turn.
	DX += PadSwipe.X * 0.0035;
	DY += PadSwipe.Y * 0.0035;
	if (CameraMode == EShipCamera::Helm)
	{
		LookYaw += DX;
		LookPitch = FMath::Clamp(LookPitch + DY, -1.2, 1.2);
	}
	else
	{
		OrbitYaw -= DX;
		OrbitPitch = FMath::Clamp(OrbitPitch - DY, -0.05, 1.4);
	}
	if (Hit(EKeys::MouseScrollDown)) Zoom = FMath::Min(Zoom * 1.15, 8.0);
	if (Hit(EKeys::MouseScrollUp)) Zoom = FMath::Max(Zoom * 0.87, 0.15);
	if (PadPinch != 0) Zoom = FMath::Clamp(Zoom * FMath::Exp(-PadPinch * 1.5), 0.15, 8.0);  // fingers apart: closer

	ReadSoundKeys(PC);

	// Bridge.
	ss::Vessel& V = Session.Current();
	ss::Systems& Sys = V.systems;
	if (Hit(EKeys::Z) || Hit(EKeys::Gamepad_FaceButton_Right))
	{
		if (Sys.cfg->telegraph) Sys.SetOrder(V, ss::kTelegraphStop);
		V.throttleCmd = 0;
	}
	if (Hit(EKeys::X))
	{
		Sys.ap.mode = ss::ApMode::Off;
		V.steerCmd = 0;
	}
	if (bJob && Hit(EKeys::R)) Say(TEXT("Not during a job: leave it (P) first"));
	if (!bJob && Hit(EKeys::R))
	{
		V.Reset();
		Session.CurrentBoat().PrevPos = V.pos;
		Session.CurrentBoat().PrevQ = V.q;
	}
	// Off, heading, then (with a waypoint set) NAV, then off.
	if (Hit(EKeys::T) || Hit(EKeys::Gamepad_FaceButton_Left))
		Sys.SetAutopilot(V, Sys.ap.mode == ss::ApMode::Off ? ss::ApMode::Hdg : Sys.ap.mode == ss::ApMode::Hdg && Session.bWaypoint ? ss::ApMode::Nav : ss::ApMode::Off,
			Session.WaypointOrNull());
	if (Hit(EKeys::LeftBracket) || Hit(EKeys::Gamepad_DPad_Left)) Sys.NudgeCourse(V, -1);
	if (Hit(EKeys::RightBracket) || Hit(EKeys::Gamepad_DPad_Right)) Sys.NudgeCourse(V, 1);
	if (Hit(EKeys::G)) Sys.ToggleAnchor(V);
	if (Hit(EKeys::I)) Sys.ToggleAllEngines();

	// Helm.
	FHelm Helm;
	const bool bUp = Down(EKeys::W) || Down(EKeys::Up);
	const bool bDownKey = Down(EKeys::S) || Down(EKeys::Down);
	Helm.Throttle = (bUp ? 1 : 0) - (bDownKey ? 1 : 0);
	Helm.Throttle += PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis) - PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis);
	if (Down(EKeys::Gamepad_DPad_Up)) Helm.Throttle += 1;
	if (Down(EKeys::Gamepad_DPad_Down)) Helm.Throttle -= 1;
	Helm.Throttle = FMath::Clamp(Helm.Throttle, -1.0, 1.0);
	if (Hit(EKeys::W) || Hit(EKeys::Up) || Hit(EKeys::Gamepad_DPad_Up) || Hit(EKeys::Gamepad_RightTrigger)) Helm.OrderStep = 1;
	if (Hit(EKeys::S) || Hit(EKeys::Down) || Hit(EKeys::Gamepad_DPad_Down) || Hit(EKeys::Gamepad_LeftTrigger)) Helm.OrderStep = -1;
	Helm.Wheel = (Down(EKeys::D) || Down(EKeys::Right) ? 1 : 0) - (Down(EKeys::A) || Down(EKeys::Left) ? 1 : 0);
	const double LeftX = Stick(EKeys::Gamepad_LeftX);
	// The stick takes the wheel while it is held over, and once to centre it.
	static bool bWasStick = false;
	Helm.bStick = LeftX != 0 || bWasStick;
	Helm.Stick = LeftX;
	bWasStick = LeftX != 0;
	if (bConsoleWheel)
	{
		Helm.bStick = true;
		Helm.Stick = ConsoleWheelAt;
	}
	Helm.Thruster = (Down(EKeys::E) || Down(EKeys::Gamepad_RightShoulder) ? 1 : 0) - (Down(EKeys::Q) || Down(EKeys::Gamepad_LeftShoulder) ? 1 : 0);
	Helm.Thruster = FMath::Clamp(Helm.Thruster + ConsoleThruster, -1.0, 1.0);
	Session.ApplyHelm(Dt, Helm);
}

double AShipGameMode::HelmPitch() const
{
	const AShipCockpit* Helm = Cockpits.IsValidIndex(Session.Active) ? Cockpits[Session.Active].Get() : nullptr;
	return Helm && Helm->bBuilt ? Helm->Pitch : -0.08;
}

void AShipGameMode::NewView()
{
	Bridge.NewBoat();
	OrbitYaw = LookYaw = 0;
	LookPitch = HelmPitch();
	Zoom = 1;
	bSnap = true;
}

// The docking job: P offers it or leaves it (asking once more if it is under
// way); Enter takes the helm, or has another go after the result.
bool AShipGameMode::ReadJobKeys(APlayerController* PC)
{
	const auto Hit = [PC](const FKey& Key) { return PC->WasInputKeyJustPressed(Key); };
	FShipJob& Job = Session.Job;
	if (Hit(EKeys::P) || Hit(EKeys::Gamepad_Special_Right))
	{
		if (!Job.Mission)
		{
			Job.Open(Session, NextJob(Job.Kind, 0));
			NewView();
			WeatherNoteLeft = 0;
		}
		else if (Job.Paused() || LeaveAsked > 0)
		{
			Job.Close();
			LeaveAsked = 0;
			NewView();
			Say(TEXT("Free sailing"));
		}
		else
		{
			LeaveAsked = 4;
			Say(TEXT("Press P again to leave the job"), 4);
		}
	}
	if (!Job.Paused()) return false;
	// On the briefing, the arrows look at the other job.
	if (Job.Card == FShipJob::ECard::Briefing &&
		(Hit(EKeys::Left) || Hit(EKeys::Right) || Hit(EKeys::Gamepad_DPad_Left) || Hit(EKeys::Gamepad_DPad_Right)))
	{
		const int32 Step = Hit(EKeys::Left) || Hit(EKeys::Gamepad_DPad_Left) ? -1 : 1;
		const FShipJob::EKind Next = NextJob(Job.Kind, Step);
		if (Next != Job.Kind) Job.Open(Session, Next);
		NewView();
	}
	const bool bPad = Hit(EKeys::Gamepad_FaceButton_Bottom);
	if (bPad || Hit(EKeys::Enter))
	{
		bPadConfirm = bPad;
		if (Job.Card == FShipJob::ECard::Briefing) Job.Begin();
		else
		{
			Job.Retry();
			NewView();
		}
	}
	// Let go of anything held.
	if (bHornHeld && SoundActor) SoundActor->Horn(Session, false);
	bHornHeld = bConsoleHorn = bConsoleWheel = false;
	ConsoleThruster = 0;
	return true;
}

void AShipGameMode::Say(const FString& Text, double Seconds)
{
	WeatherNote = Text;
	WeatherNoteLeft = Seconds;
}

void AShipGameMode::Signal(int32 Which)
{
	if (!SoundActor) return;
	const TCHAR* const Means[] = {TEXT("One short blast: altering course to starboard"), TEXT("Two short blasts: altering course to port"),
		TEXT("Three short blasts: engines going astern"), TEXT("One prolonged blast: under way in fog, or leaving a berth")};
	if (Which == 1) SoundActor->Signal(Session, {1});
	else if (Which == 2) SoundActor->Signal(Session, {1, 1});
	else if (Which == 3) SoundActor->Signal(Session, {1, 1, 1});
	else SoundActor->Signal(Session, {5});
	Say(Means[FMath::Clamp(Which, 1, 4) - 1]);
}

FString AShipGameMode::WeatherReport() const
{
	const std::string Report = Session.bWxChanging ? Session.Wx.Forecast()
		: ss::FixedWxReport(Session.Here.windSpeed / ss::kKnot, Session.Here.windFrom, Session.Sea.SignificantHeight());
	return UTF8_TO_TCHAR(Report.c_str());
}

void AShipGameMode::SetVhf(int32 Index)
{
	FSimBoat& Boat = Session.CurrentBoat();
	if (Boat.VhfChannel == Index) return;
	Boat.VhfChannel = Index;
	const ss::VhfChannel& Channel = ss::kVhfChannels[Index];
	const FString Name = FString(TEXT("VHF ")) + UTF8_TO_TCHAR(Channel.name);
	if (FString(UTF8_TO_TCHAR(Channel.name)).StartsWith(TEXT("WX"))) Say(Name + TEXT("  ") + WeatherReport(), 25);
	else Say(Name + TEXT(": ") + UTF8_TO_TCHAR(Channel.use));
}

void AShipGameMode::ToggleDualWatch()
{
	FSimBoat& Boat = Session.CurrentBoat();
	Boat.bDualWatch = !Boat.bDualWatch;
	Say(Boat.bDualWatch ? TEXT("Dual watch: listening to channel 16 as well") : TEXT("Dual watch off"));
}

FShipJob::EKind AShipGameMode::NextJob(FShipJob::EKind From, int32 Step) const
{
	// The jobs you have earned, in the menu's order, from this one on (or this one, if you have it).
	for (int32 I = Step == 0 ? 0 : 1; I <= FShipJob::kKinds; I++)
	{
		const int32 K = ((static_cast<int32>(From) + (Step < 0 ? -I : I)) % FShipJob::kKinds + FShipJob::kKinds) % FShipJob::kKinds;
		const FShipJob::EKind Kind = static_cast<FShipJob::EKind>(K);
		if (Session.Career.MissionUnlocked(FShipJob::MissionId(Kind))) return Kind;
	}
	return FShipJob::EKind::Tutorial;
}

UShipMenu* AShipGameMode::Menu() const
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const AShipHUD* Hud = PC ? Cast<AShipHUD>(PC->GetHUD()) : nullptr;
	return Hud ? Hud->Menu : nullptr;
}

UShipMap* AShipGameMode::MapScreen() const
{
	UShipMenu* M = Menu();
	return M ? M->MapPage() : nullptr;
}

void AShipGameMode::ShowMenu(bool bOpen, int32 Tab)
{
	UShipMenu* M = Menu();
	if (bOpen && M) M->Opened(Tab < 0 ? M->Tab : static_cast<UShipMenu::ETab>(Tab));
	if (bOpen == bMenuOpen) return;
	bMenuOpen = bOpen;
	if (bOpen)
	{
		// Let go of anything held, as behind a job's card.
		if (bHornHeld && SoundActor) SoundActor->Horn(Session, false);
		bHornHeld = bConsoleHorn = bConsoleWheel = false;
		ConsoleThruster = 0;
	}
	// The world, its sounds included, stands still.
	UGameplayStatics::SetGamePaused(this, bOpen);
	// The menu needs the pointer; on foot the game takes it back afterwards.
	if (bOnFoot || Car) WalkInputMode(!bOpen);
}

void AShipGameMode::ReadMenuInput(APlayerController* PC)
{
	UShipMenu* M = Menu();
	const bool bMapKey = PC->WasInputKeyJustPressed(EKeys::M) || PC->WasInputKeyJustPressed(EKeys::Gamepad_Special_Left);
	if (PC->WasInputKeyJustPressed(EKeys::Escape) || (bMapKey && (!M || M->Tab == UShipMenu::ETab::Map)))
	{
		ShowMenu(false);
		return;
	}
	if (bMapKey) M->Opened(UShipMenu::ETab::Map);
	if (M) M->Mouse(*this, PC);
}

void AShipGameMode::StartJob(FShipJob::EKind Kind)
{
	ShowMenu(false);
	if (Car) LeaveStreet();
	if (Session.Job.Mission) Session.Job.Close();
	Session.Job.Open(Session, Kind);
	LeaveAsked = 0;
	WeatherNoteLeft = 0;
	NewView();
}

void AShipGameMode::LeaveJob()
{
	if (!Session.Job.Mission) return;
	Session.Job.Close();
	LeaveAsked = 0;
	NewView();
	Say(TEXT("Free sailing"));
}

void AShipGameMode::KeepToEarnedBoat()
{
	if (Session.Job.Mission || Session.Career.BoatUnlocked(UTF8_TO_TCHAR(Session.Current().def->id.c_str()))) return;
	Session.Switch(Session.Career.BoatUnlocked(TEXT("yacht")) ? 4 : 3);
	NewView();
}

void AShipGameMode::LoadSlot(int32 Slot)
{
	if (!FShipSaves::Load(Slot, *this))
	{
		Say(TEXT("That saved game can't be read"));
		return;
	}
	ShowMenu(false);
	if (Car) LeaveStreet();
	Say(FString::Printf(TEXT("Slot %d loaded: %s"), Slot, UTF8_TO_TCHAR(Session.Current().def->name.c_str())));
}

void AShipGameMode::MoveBoat(int32 Index, double X, double Z, int32 Heading)
{
	if (Index < 0 || Index >= static_cast<int32>(Session.Boats.size())) return;
	if (Session.Job.Mission)
	{
		Say(TEXT("On a job: leave it (P) to move boats"));
		return;
	}
	FSimBoat& Boat = Session.Boats[Index];
	ss::Vessel& V = *Boat.Vessel;
	ShipData::World().ClearWater(X, Z, V.def->L);
	V.throttleCmd = V.engine = V.steerCmd = V.steer = 0;
	if (V.systems.cfg->telegraph) V.systems.SetOrder(V, 4);  // stop
	V.Place(X, Z, Heading);
	Boat.PrevPos = V.pos;
	Boat.PrevQ = V.q;
	Boat.Impact = 0;
	Boat.Shelter = Boat.ShelterTarget = Session.Sea.ShelterAt(X, Z);
	if (Index == Session.Active) NewView();
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM moved %s to %.0f,%.0f heading %d"), UTF8_TO_TCHAR(V.def->name.c_str()), V.pos.x, V.pos.z, Heading);
}

UShipConsole* AShipGameMode::Console() const
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const AShipHUD* Hud = PC ? PC->GetHUD<AShipHUD>() : nullptr;
	return Hud ? Hud->Console : nullptr;
}

void AShipGameMode::ReadSoundKeys(APlayerController* PC)
{
	if (!SoundActor) return;
	const auto Hit = [PC](const FKey& Key) { return PC->WasInputKeyJustPressed(Key); };

	// The horn while held; 6-9 the manoeuvring signals.
	bPadConfirm = bPadConfirm && PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Bottom);
	// On foot Space and A jump instead.
	const bool bHorn = !bOnFoot && (bConsoleHorn || PC->IsInputKeyDown(EKeys::SpaceBar) || (!bPadConfirm && PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Bottom)));
	if (bHorn != bHornHeld) SoundActor->Horn(Session, bHorn);
	bHornHeld = bHorn;
	if (Hit(EKeys::Six)) Signal(1);
	if (Hit(EKeys::Seven)) Signal(2);
	if (Hit(EKeys::Eight)) Signal(3);
	if (Hit(EKeys::Nine)) Signal(4);

	// The VHF: - and = change channel, 0 goes to 16, F listens to 16 as well.
	const int32 Channel = Session.CurrentBoat().VhfChannel;
	if (Hit(EKeys::Hyphen)) SetVhf((Channel + ss::kVhfCount - 1) % ss::kVhfCount);
	if (Hit(EKeys::Equals)) SetVhf((Channel + 1) % ss::kVhfCount);
	if (Hit(EKeys::Zero)) SetVhf(0);
	if (Hit(EKeys::F)) ToggleDualWatch();

	if (Hit(EKeys::J))
	{
		const int32 Step = (FMath::RoundToInt(SoundActor->GetVolume() * 4) + 1) % 5;
		SoundActor->SetVolume(Step / 4.0);
		Say(Step ? FString::Printf(TEXT("Sound %d %%"), Step * 25) : FString(TEXT("Sound off")));
	}
}

void AShipGameMode::PlaceActors(float Dt)
{
	for (int32 I = 0; I < BoatActors.Num() && I < static_cast<int32>(Session.Boats.size()); I++)
	{
		ss::Vec3 Pos;
		ss::Quat Q;
		Session.Pose(Session.Boats[I], Pos, Q);
		const ss::Vessel& V = *Session.Boats[I].Vessel;
		// Her spin in the world, turned into Unreal's axes: those are a mirror image
		// of the sim's, so a rate of turn (an axial vector) changes sign as well.
		const FVector Spin = -ShipData::DirToUE(V.omega.Rotated(V.q));
		BoatActors[I]->Place(ShipData::ToUE(Pos), ShipData::ToUE(Q), ShipData::DirToUE(V.vel) * 100, Spin);
	}
	// Buoys ride the same waves, leaning with the surface.
	ss::WaveSea& Sea = Session.Sea;
	const double Was = Sea.time;
	Sea.time = Session.RenderTime();
	const std::vector<ss::Buoy>& Buoys = ShipData::World().buoys;
	for (int32 I = 0; I < BuoyActors.Num() && I < static_cast<int32>(Buoys.size()); I++)
	{
		const ss::Buoy& B = Buoys[I];
		Sea.shelter = BuoyShelter[I];
		const double H = Sea.SampleHeight(B.x, B.z);
		const ss::Vec3 Up = ss::Vec3(Sea.SampleHeight(B.x - 1.2, B.z) - Sea.SampleHeight(B.x + 1.2, B.z), 2.4,
			Sea.SampleHeight(B.x, B.z - 1.2) - Sea.SampleHeight(B.x, B.z + 1.2)).Normalized();
		const FQuat Lean = FQuat::FindBetweenNormals(FVector::UpVector, ShipData::DirToUE(Up));
		BuoyActors[I]->SetActorLocationAndRotation(ShipData::ToUE(B.x, H - 0.3, B.z), Lean);
	}
	// The traffic rides the water drawn round your boat.
	SHIP_SCOPE(TrafficDraw);
	if (TrafficActor) TrafficActor->Show(Session.Traffic, Sea, Session.Current().pos, Session.CurrentBoat().Shelter, Dt);
	if (PierActor) PierActor->Show(Session, Sea);
	Sea.time = Was;
}

void AShipGameMode::PlaceCamera(float Dt)
{
	const FSimBoat& Boat = Session.CurrentBoat();
	const ss::Vessel& V = *Boat.Vessel;
	const ss::BoatDef& Def = *V.def;
	ss::Vec3 Pos;
	ss::Quat Q;
	Session.Pose(Boat, Pos, Q);
	ss::WaveSea& Sea = Session.Sea;
	const double Was = Sea.time;
	Sea.time = Session.RenderTime();

	FRotator Rotation;
	FQuat HelmRotation;
	if (Car && !bOnFoot)
	{
		Car->View(Camera, Dt, CarLook, CarTilt, bSnap);
		CameraPos = ShipData::FromUE(Camera->GetActorLocation());
	}
	else if (bOnFoot && Walker) PlaceWalkerCamera();
	else if (CameraMode == EShipCamera::Helm)
	{
		// The eye the wheelhouse was built round, if she has one.
		const AShipCockpit* Helm = Cockpits.IsValidIndex(Session.Active) ? Cockpits[Session.Active].Get() : nullptr;
		CameraPos = Pos + ((Helm && Helm->bBuilt ? Helm->Eye : Def.eye) - V.cg).Rotated(Q);
		HelmRotation = ShipData::ToUE(Q) * FRotator(FMath::RadiansToDegrees(LookPitch), FMath::RadiansToDegrees(LookYaw), 0).Quaternion();
		Camera->SetActorLocationAndRotation(ShipData::ToUE(CameraPos), HelmRotation);
	}
	else if (CameraMode == EShipCamera::Top)
	{
		CameraPos = Pos + ss::Vec3(0, FMath::Max(60.0, Def.chaseDist * 3) * Zoom, 0);
		Camera->SetActorLocationAndRotation(ShipData::ToUE(CameraPos), FRotator(-89.9, 0, 0));
	}
	else
	{
		// Chase: follow the boat's heading, not its roll and pitch.
		ss::Vec3 F = ss::Vec3(0, 0, -1).Rotated(Q);
		F.y = 0;
		F = F.Normalized();
		double Yaw = FMath::Atan2(-F.x, -F.z) + OrbitYaw;
		// Testing: -ShipFrom=dx,dz puts the camera that way from her (sim axes), whatever her heading.
		static FVector2D From = [] {
			FString S, A, B;
			return FParse::Value(FCommandLine::Get(), TEXT("ShipFrom="), S, false) && S.Split(TEXT(","), &A, &B)
				? FVector2D(FCString::Atod(*A), FCString::Atod(*B)) : FVector2D::ZeroVector;
		}();
		if (!From.IsZero()) Yaw = FMath::Atan2(From.X, From.Y);
		// Testing: -ShipLookAt=x,z looks at that spot (sim metres) rather than at her.
		static FVector2D LookAt = [] {
			FString S, A, B;
			return FParse::Value(FCommandLine::Get(), TEXT("ShipLookAt="), S, false) && S.Split(TEXT(","), &A, &B)
				? FVector2D(FCString::Atod(*A), FCString::Atod(*B)) : FVector2D(NAN, NAN);
		}();
		const double Dist = Def.chaseDist * Zoom;
		const double Pitch = FMath::Clamp(OrbitPitch + Def.chaseHeight * 0.3, -0.05, 1.45);
		// -ShipLookUp=<m>: how high that spot is (3 m unless given; a building's middle, say).
		static double LookUp = [] { double Up = 3; FParse::Value(FCommandLine::Get(), TEXT("ShipLookUp="), Up); return Up; }();
		ss::Vec3 Target = FMath::IsNaN(LookAt.X) ? Pos + ss::Vec3(0, Def.chaseTarget, 0) : ss::Vec3(LookAt.X, LookUp, LookAt.Y);
		if (TestAim.X != 0) Target = Pos + F * (Def.L / 2 * TestAim.X) + ss::Vec3(0, TestAim.Y, 0);
		ss::Vec3 Want = Target + ss::Vec3(FMath::Sin(Yaw) * FMath::Cos(Pitch), FMath::Sin(Pitch), FMath::Cos(Yaw) * FMath::Cos(Pitch)) * Dist;
		Sea.shelter = CameraShelter;
		Want.y = FMath::Max(Want.y, Sea.SampleHeight(Want.x, Want.z) + 1.5);
		// Ease the offset from the boat, so a fast boat doesn't run away.
		static ss::Vec3 Offset;
		const ss::Vec3 WantOffset = Want - Target;
		if (bSnap) Offset = WantOffset;
		else Offset += (WantOffset - Offset) * (1 - FMath::Exp(-Dt * 6));
		CameraPos = Target + Offset;
		const FVector Eye = ShipData::ToUE(CameraPos);
		Camera->SetActorLocationAndRotation(Eye, (ShipData::ToUE(Target) - Eye).Rotation());
	}
	bSnap = false;

	const bool bAtHelm = CameraMode == EShipCamera::Helm && !bOnFoot && !Car;
	const int32 Inside = bAtHelm ? Session.Active : -1;
	if (Inside != GlassOff)
	{
		if (BoatActors.IsValidIndex(GlassOff)) BoatActors[GlassOff]->SetClearGlass(false);
		if (BoatActors.IsValidIndex(Inside)) BoatActors[Inside]->SetClearGlass(true);
		GlassOff = Inside;
	}

	ShelterTimer -= Dt;
	if (ShelterTimer <= 0)
	{
		ShelterTimer = 0.5;
		CameraShelter = CameraMode == EShipCamera::Top ? Boat.Shelter : Sea.ShelterAt(CameraPos.x, CameraPos.z);
		if (CameraShelter <= 0) CameraShelter = Boat.Shelter;
	}
	// The hulls, for the foam where they meet the water: thicker the faster
	// they go through it and the harder the sea works on them.
	if (Ocean)
	{
		SHIP_SCOPE(FoamHulls);
		Session.FindHullLines(CameraPos);
		const std::shared_ptr<const ss::FftSpectrum> SeaSpec = Sea.Spectrum();
		const double Hs = SeaSpec ? SeaSpec->sigHeight : 0;
		TArray<FFoamHull> Hulls;
		for (size_t I = 0; I < Session.Boats.size(); I++)
		{
			const auto& Each = Session.Boats[I];
			const ss::Vessel& Hull = *Each.Vessel;
			const double Work = FMath::Clamp(0.12 + 0.25 * FMath::Clamp(Hs * Each.Shelter / 2, 0.0, 1.0) + Hull.speed / 7 + FMath::Abs(Hull.vel.y) / 2, 0.0, 1.0);
			FFoamHull H{Hull.pos.x, Hull.pos.z, Hull.Heading(), Hull.def->L * 0.48, Hull.def->B * 0.5, Work, Hull.def->L};
			// Where the water really meets her: none along a bow lifted clear.
			const ss::HullLine& Line = Session.HullLines[I];
			if (!Line.wet) continue;
			if (Line.halfLength > 0)
			{
				H.X = Line.x;
				H.Z = Line.z;
				H.HalfLength = Line.halfLength;
				for (int32 Side = 0; Side < 2; Side++)
					for (int32 K = 0; K < 8; K++) H.Out[Side][K] = Line.out[Side][K];
			}
			else H.Plan();
			Hulls.Add(H);
		}
		for (const auto& Ship : Session.Traffic.ships)
			if (Ship && Ship->T)
			{
				FFoamHull H{Ship->x, Ship->z, Ship->heading, Ship->T->L * 0.48, Ship->T->B * 0.5,
					FMath::Clamp(0.12 + 0.25 * FMath::Clamp(Hs / 2, 0.0, 1.0) + Ship->speed / 7, 0.0, 1.0), Ship->T->L};
				H.Plan();
				Hulls.Add(H);
			}
		Ocean->SetHulls(MoveTemp(Hulls));
	}
	// The water round the player's boat is what it floats on.
	if (Ocean)
	{
		SHIP_SCOPE(Ocean);
		Ocean->Show(Sea, CameraPos.x, CameraPos.z, Boat.Shelter, Session.bWakeSim ? &Session.Wake : nullptr);
	}
	// Every boat's wake, on the graphics card (Game/ShipWakeField): each hull
	// near the camera pressing on the water as it goes.
	if (WakeField && Ocean)
	{
		SHIP_SCOPE(WakeField);
		// Testing: -ShipWakeField=0..3 over the water quality's choice.
		static const int32 Forced = [] { int32 V = -1; FParse::Value(FCommandLine::Get(), TEXT("ShipWakeField="), V); return V; }();
		WakeField->SetQuality(!Session.bWakeSim ? 0 : Forced >= 0 ? Forced : Ocean->QualityLevel());
		TArray<FWakeHull> WakeHulls;
		for (size_t I = 0; I < Session.Boats.size(); I++)
		{
			const auto& Each = Session.Boats[I];
			if (!Each.bLive) continue;
			const ss::Vessel& Hv = *Each.Vessel;
			FWakeHull H;
			H.X = Hv.pos.x;
			H.Z = Hv.pos.z;
			H.Heading = Hv.Heading();
			H.HalfLength = Hv.def->L / 2;
			H.HalfBeam = Hv.def->B / 2;
			H.Draft = Hv.def->T;
			H.Depth = Hv.def->T * FMath::Clamp(Hv.wetFrac / FMath::Max(Hv.wetFrac0, 1e-3), 0.25, 1.3);
			H.Speed = FMath::Abs(Hv.speed);
			// (as SimCore/WakeSim: planing from 6 m/s, fully by 16)
			H.Plane = Hv.def->physics.planing != 0 ? FMath::SmoothStep(0.0, 1.0, FMath::Clamp((H.Speed - 6) / 10, 0.0, 1.0)) : 0;
			H.Churn = FMath::Abs(Hv.engine) * FMath::Clamp(Hv.propWater + 1, 0.0, 1.0);
			const ss::HullLine& Line = Session.HullLines[I];
			H.WetAft = Line.wet ? Line.aft : 1;
			H.WetFore = Line.wet ? Line.fore : -1;
			if (const ss::BowWave* Bow = Session.BowWaves[I].get(); Bow && Bow->visible)
			{
				H.CrestAt = Bow->breaker.enter + Bow->breaker.start;
				H.CrestWide = Bow->breaker.width;
				H.Crest = Bow->breaker.amount;
			}
			WakeHulls.Add(H);
		}
		for (const auto& Ship : Session.Traffic.ships)
			if (Ship && Ship->T)
			{
				FWakeHull H;
				H.X = Ship->x;
				H.Z = Ship->z;
				H.Heading = Ship->heading;
				H.HalfLength = Ship->T->L / 2;
				H.HalfBeam = Ship->T->B / 2;
				H.Depth = H.Draft = Ship->T->draft;
				H.Speed = FMath::Abs(Ship->speed);
				H.Churn = FMath::Clamp(H.Speed / 4, 0.0, 0.7);
				// The crest at her bow, from her speed alone (as SimCore/BowWave, for a usual bow).
				const double Ls = H.Speed * H.Speed / 9.81;
				H.CrestAt = 0.25 * Ls;
				H.CrestWide = FMath::Max(0.5, 0.3 * Ls);
				H.Crest = 0.8 * FMath::SmoothStep(2.5, 6.0, H.Speed);
				WakeHulls.Add(H);
			}
		// The grids lie round your boat (what you look at), or round the
		// camera when it is far from her.
		const ss::Vec3 BoatAt = Boat.Vessel->pos;
		const bool bNear = FMath::Square(CameraPos.x - BoatAt.x) + FMath::Square(CameraPos.z - BoatAt.z) < 700.0 * 700.0;
		WakeField->Show(Ocean->WaterMaterial(), WakeHulls, bNear ? BoatAt.x : CameraPos.x, bNear ? BoatAt.z : CameraPos.z, Dt, Session.Sea.windSpeed);
	}
	if (PlantsActor)
	{
		SHIP_SCOPE(Plants);
		PlantsActor->Show(CameraPos.x, CameraPos.z);
	}
	if (PropsActor)
	{
		SHIP_SCOPE(Props);
		PropsActor->Show(CameraPos.x, CameraPos.z);
		if (Car) PropsActor->Street(bOnFoot ? Walker->Feet() : Car->GetActorLocation(), Session.Night, true);
	}
	if (RocksActor)
	{
		SHIP_SCOPE(Rocks);
		RocksActor->Show(CameraPos.x, CameraPos.z);
	}
	if (SprayActor)
	{
		SHIP_SCOPE(SprayDraw);
		if (Ocean) SprayActor->Light(Ocean->SunToward, Ocean->SunAt(ShipData::ToUE(CameraPos)), Ocean->FoamDetailTexture());
		SprayActor->Show(Session.Spray, CameraPos);
	}
	if (SpindriftActor) SpindriftActor->Show(Ocean, Session.Sea.windSpeed, Session.bSpray);
	if (WeatherActor)
	{
		SHIP_SCOPE(WeatherDraw);
		WeatherActor->Show(Session, CameraPos, Camera, Ocean, Dt);
	}
	// The water against the hulls and the foam trails, in the light the sea is drawn in.
	{
		SHIP_SCOPE(FlyWakes);
		Session.FlyWakes(Dt, CameraPos);
	}
	SHIP_SCOPE(Overlays);
	if (WakesActor && Ocean) WakesActor->Show(Session, Ocean->SunToward, Ocean->SunAt(ShipData::ToUE(CameraPos)), Ocean->FoamDetailTexture());
	// The hulls under the surface, for the boats within a mile or so.
	if (UnderwaterActor)
	{
		TArray<bool> BoatsNear;
		for (const FSimBoat& Each : Session.Boats)
			BoatsNear.Add(std::hypot(Each.Vessel->pos.x - CameraPos.x, Each.Vessel->pos.z - CameraPos.z) < 1500 + Each.Vessel->def->L);
		static const TArray<UPrimitiveComponent*> NoRocks;
		UnderwaterActor->Show(Settings.bUnderwater, Camera, BoatActors, BoatsNear, Ocean, RocksActor ? RocksActor->InTheWater() : NoRocks);
	}
	if (NavAidsActor) NavAidsActor->Show(Sea, CameraPos, Session.Night, Session.Here.visibility, Dt);
	if (LandmarksActor) LandmarksActor->Show(CameraPos.x, CameraPos.z, Session.Night, Session.Daylight);
	if (LightsActor)
		LightsActor->Show(Session, CameraPos, Camera, BoatActors, BuoyActors, bAtHelm,
			WeatherActor ? WeatherActor->ExposureStops() : 0, Dt, NavAidsActor ? &NavAidsActor->Glows() : nullptr);
	Sea.time = Was;
	if (SoundActor)
	{
		if (Car) SoundActor->Street(Session, bOnFoot ? nullptr : &Car->Motion, Dt);
		else SoundActor->Show(Session, CameraPos, bAtHelm, Dt);
	}
}

void AShipGameMode::VisitShip(bool bBig)
{
	FSimBoat& Boat = Session.CurrentBoat();
	const ss::TrafficShip* Best = nullptr;
	double BestAway = 0;
	for (const auto& Ship : Session.Traffic.ships)
	{
		const double Away = std::hypot(Ship->x - Boat.Vessel->pos.x, Ship->z - Boat.Vessel->pos.z);
		if ((Ship->T->L >= 80) == bBig && (!Best || Away < BestAway))
		{
			Best = Ship.get();
			BestAway = Away;
		}
	}
	if (!Best) return;
	// Off her bow to starboard, heading to pass her, camera looking her way.
	const double H = ss::Deg2Rad(Best->heading);
	const double Ahead = bBig ? Best->T->L * 0.9 : 25, Abeam = bBig ? 260 : 55;
	const double X = Best->x + std::sin(H) * Ahead + std::cos(H) * Abeam;
	const double Z = Best->z - std::cos(H) * Ahead + std::sin(H) * Abeam;
	Boat.Shelter = Boat.ShelterTarget = Session.Sea.ShelterAt(X, Z);
	Session.Sea.shelter = Boat.Shelter;
	const double Course = ss::Wrap360(ss::BearingOf(Best->x - X, Best->z - Z) + 8);
	Boat.Vessel->Place(X, Z, Course);
	Boat.PrevPos = Boat.Vessel->pos;
	Boat.PrevQ = Boat.Vessel->q;
	CameraMode = EShipCamera::Chase;
	OrbitYaw = 0;
	OrbitPitch = 0.12;
	// Testing: -ShipVisitPitch=<rad> looks down on her from higher (to see her trail).
	if (FParse::Value(FCommandLine::Get(), TEXT("ShipVisitPitch="), OrbitPitch)) Zoom = 6;
	bSnap = true;
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM visiting %s (%s), %d ships on the water"), UTF8_TO_TCHAR(Best->name.c_str()),
		UTF8_TO_TCHAR(Best->T->label), static_cast<int32>(Session.Traffic.ships.size()));
}

// -ShipDrag=<area>: with the pictures, hold the button down on that part of
// the console, drag it from one end to the other and let go, through the same
// mouse handling a real drag takes.
void AShipGameMode::DragTest()
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (ShotDrag.IsEmpty() || ShotStep != 4 || ShotTime < 20.3 || !PC || !Console()) return;
	const bool bAcross = ShotDrag != TEXT("Lever");
	FVector2D Point;
	if (DragFrame <= 12 && Console()->PointIn(ShotDrag, bAcross ? 0.2 + 0.05 * DragFrame : 0.5, bAcross ? 0.5 : 0.8 - 0.05 * DragFrame, Point))
		Console()->Pretend = Point;
	const auto Button = [PC](EInputEvent Event) {
		PC->InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), EKeys::LeftMouseButton, Event, FPlatformTime::Cycles64()));
	};
	if (DragFrame == 0) Button(IE_Pressed);
	if (DragFrame == 13) Button(IE_Released);
	if (DragFrame % 3 == 0 || DragFrame >= 13)
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM drag %s frame %d | throttle %.2f helm %.2f horn %d look %.3f"), *ShotDrag, DragFrame,
			Session.Current().throttleCmd, Session.Current().steerCmd, bHornHeld, LookYaw);
	if (++DragFrame > 16)
	{
		Console()->Pretend = FVector2D(-1, -1);
		ShotDrag.Reset();
	}
}

void AShipGameMode::KeyTest()
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC) return;
	const auto Send = [PC](const FKey& Key, EInputEvent Event) {
		PC->InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Key, Event, FPlatformTime::Cycles64()));
	};
	if (KeyLog > 0 && --KeyLog == 0)
	{
		const FShipJob& Job = Session.Job;
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM  -> job %d card %d boat %d changing %d wind %.0f lights %d ropes %d basins %d | %s | %s"),
			Job.Mission != nullptr, static_cast<int32>(Job.Card), Session.Active + 1, Session.bWxChanging, Session.Sea.windKts,
			Session.bMyLights, Job.Ropes.Num(), static_cast<int32>(Session.Sea.basins.size()), *Job.Message,
			WeatherNoteLeft > 0 ? *WeatherNote : TEXT("-"));
	}
	if (ShotHeld.IsValid())
	{
		Send(ShotHeld, IE_Released);
		ShotHeld = FKey();
		return;
	}
	if (ShotKeys.IsEmpty() || ShotTime < ShotKeys[0].Key) return;
	ShotHeld = ShotKeys[0].Value;
	ShotKeys.RemoveAt(0);
	Send(ShotHeld, IE_Pressed);
	KeyLog = 3;
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM key %s at %.1f"), *ShotHeld.ToString(), ShotTime);
}

// -ShipShots=<folder>: sail a little, save a few pictures and quit.
void AShipGameMode::RunScreenshots()
{
#if WITH_EDITOR
	// A first run compiles shaders as it goes: wait for them.
	if (GShaderCompilingManager && GShaderCompilingManager->IsCompiling()) return;
#endif
	ShotTime += FMath::Min(GetWorld()->GetDeltaSeconds(), 0.1f);
	KeyTest();
	static const bool bDriveTest = FParse::Param(FCommandLine::Get(), TEXT("ShipDriveTest"));
	if (bDriveTest) { DriveTest(); return; }
	static const bool bStress = FParse::Param(FCommandLine::Get(), TEXT("ShipWalkStress"));
	if (bStress)
	{
		WalkStress();
		return;
	}
	// -ShipWalkTest: off the helm, walk, run, jump, look, first person, back to the helm.
	static int32 WalkTest = FParse::Param(FCommandLine::Get(), TEXT("ShipWalkTest")) ? 0 : -1;
	if (WalkTest >= 0)
	{
		ss::Vessel& Own = Session.Current();
		if (Own.systems.cfg->telegraph) { if (Own.systems.order != 8 && ShotThrottle > 0) Own.systems.SetOrder(Own, 8); }
		else Own.throttleCmd = ShotThrottle;
		static double Logged = 0;
		if (Walker && bOnFoot && ShotTime > Logged)
		{
			Logged = ShotTime + 0.5;
			const AShipBoat* Under = Walker->Boat();
			const FVector Rel = Under ? Under->GetActorTransform().InverseTransformPosition(Walker->Feet()) : FVector::ZeroVector;
			const UCharacterMovementComponent* Move = Walker->GetCharacterMovement();
			double Away = 0;
			const int32 Near = HelmInReach(&Away);
			UE_LOG(LogTemp, Display, TEXT("SHIPSIM walk %.1f s on %s at %.2f,%.2f,%.2f m (her frame) own speed %.2f m/s mode %d boat %.2f m/s helm %d %.1f m | %s"),
				ShotTime, Under ? *Under->Mesh->GetStaticMesh()->GetName() : TEXT("-"), Rel.X / 100, Rel.Y / 100, Rel.Z / 100,
				Move->Velocity.Size2D() / 100, static_cast<int32>(Move->MovementMode.GetValue()),
				Own.speed, Near, Away, *WalkPrompt);
		}
		// Before the side picture: one from in front, walking towards you.
		static int32 Toward = 0;
		if (Toward == 0 && WalkTest == 3 && ShotTime > 4.6) { Toward = 1; TestViewYaw = 180; WalkZoom = 0.8; }
		if (Toward == 1 && ShotTime > 5.4) { Toward = 2; FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, TEXT("walk-toward.png")), true, false); }
		const double Times[] = {3, 4, 4.2, 5.8, 6.2, 6.4, 7.4, 7.6, 8.0, 8.2, 8.45, 8.9, 10.5, 11, 11.6, 12, 12.6, 13.6, 16};
		if (WalkTest < UE_ARRAY_COUNT(Times) && ShotTime > Times[WalkTest])
		{
			const auto Shot = [this](const TCHAR* Name) { FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, Name), true, false); };
			switch (WalkTest++)
			{
			case 0: if (!bOnFoot) LeaveHelm(); break;
			case 1: Shot(TEXT("walk-start.png")); break;
			case 2: TestWalk = FVector2D(0, 1); break;
			case 3: TestViewYaw = 100; WalkZoom = 0.7; break;
			case 4: Shot(TEXT("walk-side.png")); break;
			case 5: TestViewYaw = 0; WalkZoom = 1; bTestRun = true; break;
			case 6: Shot(TEXT("walk-run.png")); break;
			case 7: TestViewYaw = 70; break;
			case 8: Shot(TEXT("walk-run-side.png")); break;
			case 9: if (Walker) Walker->Jump(); break;
			case 10: Shot(TEXT("walk-jump.png")); break;
			case 11: if (Walker) Walker->StopJumping(); TestWalk = FVector2D::ZeroVector; bTestRun = false; TestViewYaw = 160; WalkZoom = 0.8; WalkPitch = -8; break;
			case 12: Shot(TEXT("walk-front.png")); break;
			case 13: TestViewYaw = 0; bFirstPerson = true; if (Walker) Walker->SetFirstPerson(true); break;
			case 14: Shot(TEXT("walk-first.png")); break;
			case 15: bFirstPerson = false; if (Walker) Walker->SetFirstPerson(false); break;
			case 16:
			{
				// Back to the helm: from here if near enough, else straight there.
				double Away = 0;
				const int32 Near = HelmInReach(&Away);
				UE_LOG(LogTemp, Display, TEXT("SHIPSIM walk helm in reach %d (%.1f m)"), Near, Away);
				TakeHelm(Session.Active, Near < 0);
				break;
			}
			case 17: Shot(TEXT("walk-helm.png")); break;
			default:
			{
				FTimerHandle Handle;
				GetWorldTimerManager().SetTimer(Handle, [] { FPlatformMisc::RequestExit(false); }, 2.f, false);
				break;
			}
			}
		}
		return;
	}
	// And a look straight down on the ropes before the usual pictures.
	static int32 Above = 0;
	if ((ShotJob == TEXT("dock") || ShotJob == TEXT("towline")) && Above < 3 && ShotTime > 4 + Above * 2)
	{
		if (Above == 0)
		{
			CameraMode = EShipCamera::Top;
			Zoom = ShotJob == TEXT("dock") ? 0.35 : 2.0;
		}
		else if (Above == 1) FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, TEXT("above.png")), true, false);
		else
		{
			CameraMode = EShipCamera::Chase;
			Zoom = 1;
		}
		bSnap = true;
		Above++;
	}
	if ((ShotJob == TEXT("dock") || ShotJob == TEXT("towline") || ShotJob == TEXT("towdone")) && !bShotLines && ShotTime > 1.5)
	{
		bShotLines = true;
		Session.Job.LinesKey();
		// The winch stopped short, so that the pictures show a line under load.
		if (ShotJob == TEXT("towline") && Session.Job.Ropes.Num() > 0) Session.Job.Ropes[0]->winch.on = false;
	}
	if (!ShotJob.IsEmpty() && Session.Job.Mission && ShotTime > 4)
	{
		static double Told = 0;
		if (ShotTime > Told)
		{
			Told = ShotTime + 4;
			const ss::Mission& M = *Session.Job.Mission;
			FString Extra;
			if (const ss::DockingMission* Dock = Session.Job.Docking())
				Extra = FString::Printf(TEXT("gap %.2f along %.2f"), Dock->Where().gap, Dock->Where().along);
			else if (const ss::Vessel* Casualty = M.Casualty())
				Extra = FString::Printf(TEXT("ship %.0f,%.0f %.2f kt anchor %d depth %.1f"), Casualty->pos.x, Casualty->pos.z, Casualty->sog / ss::kKnot,
					static_cast<int32>(Casualty->systems.anchor.state), Casualty->systems.depth);
			UE_LOG(LogTemp, Display, TEXT("SHIPSIM job %.0f s step %d status %d %s ropes %d knock %.2f | %s%s | %s"),
				M.time, M.step, static_cast<int32>(M.status), *Extra, Session.Job.Ropes.Num(), Session.CurrentBoat().Impact,
				*FString(UTF8_TO_TCHAR(M.Readout().c_str())).Replace(TEXT("\n"), TEXT(" / ")), UTF8_TO_TCHAR(M.reason.c_str()), *Session.Job.Message);
		}
	}
	// The map: up at 8 s, clicked, pictured, and away again before the first picture.
	if (bShotMap)
	{
		static int32 MapStep = 0;
		const double MapTimes[] = {8, 8.6, 9.6, 10.4};
		if (MapStep < 4 && ShotTime > MapTimes[MapStep])
		{
			switch (MapStep++)
			{
			case 0: ShowMap(true); break;
			case 1:
				if (ShotMapClick.X >= 0 && MapScreen()) MapScreen()->TestClick(*this, ShotMapClick.X, ShotMapClick.Y);
				if (ShotMapMove.X >= 0 && MapScreen()) MapScreen()->TestMove(*this, ShotMapMove.X, ShotMapMove.Y);
				UE_LOG(LogTemp, Display, TEXT("SHIPSIM waypoint %d at %.0f,%.0f"), Session.bWaypoint, Session.Waypoint.x, Session.Waypoint.z);
				break;
			case 2: FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, TEXT("map.png")), true, false); break;
			default:
				ShowMap(false);
				if (MapScreen() && MapScreen()->Paints > 0)
					UE_LOG(LogTemp, Display, TEXT("SHIPSIM map painting %.1f ms, %d times"), 1000 * MapScreen()->PaintSum / MapScreen()->Paints, MapScreen()->Paints);
				break;
			}
		}
		if (bMenuOpen) return;
	}
	// The menu's pages: a save first (the Career page shows it), a picture of
	// each page, then another boat and the save loaded back.
	if (bShotMenu)
	{
		static int32 MenuStep = 0;
		static ss::Vec3 SavedPos;
		const TCHAR* const Names[] = {TEXT("missions"), TEXT("career"), TEXT("weather"), TEXT("graphics"), TEXT("controls")};
		if (MenuStep <= 11 && ShotTime > 8 + MenuStep * 0.8)
		{
			const int32 Step = MenuStep++;
			if (Step == 0)
			{
				SavedPos = Session.Current().pos;
				UE_LOG(LogTemp, Display, TEXT("SHIPSIM saved %d: %s at %.2f,%.2f,%.2f"), FShipSaves::Write(1, *this), UTF8_TO_TCHAR(Session.Current().def->name.c_str()),
					SavedPos.x, SavedPos.y, SavedPos.z);
				ShowMenu(true, 1);
			}
			else if (Step <= 8 && Step % 2 == 0) ShowMenu(true, Step / 2 + 1);
			else if (Step <= 9) FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, FString::Printf(TEXT("menu-%s.png"), Names[Step / 2])), true, false);
			else if (Step == 10)
			{
				ShowMenu(false);
				Session.Switch(0);
				NewView();
			}
			else
			{
				LoadSlot(1);
				const ss::Vessel& V = Session.Current();
				UE_LOG(LogTemp, Display, TEXT("SHIPSIM loaded: %s at %.2f,%.2f,%.2f (off by %.3f m) | %s"), UTF8_TO_TCHAR(V.def->name.c_str()), V.pos.x, V.pos.y, V.pos.z,
					(V.pos - SavedPos).Length(), *WeatherNote);
			}
		}
		if (bMenuOpen) return;
	}
	DragTest();  // before the throttle is set below
	const auto Shot = [this](const TCHAR* Name) {
		FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, Name), true, false);
	};
	ss::Vessel& V = Session.Current();
	if (V.systems.cfg->telegraph)
	{
		// Ships take orders: half ahead, or slow astern.
		const int Want = ShotThrottle > 0 ? 8 : 2;
		if (V.systems.order != Want) V.systems.SetOrder(V, Want);
	}
	else V.throttleCmd = ShotThrottle;
	// Frame rate, measured between the pictures (saving one stalls a frame).
	// (Marked in CSV profiles, for Tools/perf/summary.py.)
	const bool bMeasure = ShotTime > 4 && ShotTime < 11.5;
	if (bMeasure != bMeasuring)
	{
		bMeasuring = bMeasure;
		if (bMeasure)
		{
			CSV_EVENT(ShipSim, TEXT("MeasureStart"));
		}
		else
		{
			CSV_EVENT(ShipSim, TEXT("MeasureEnd"));
		}
	}
	if (bMeasure)
	{
		FrameSum += GetWorld()->GetDeltaSeconds();
		GpuSum += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		Frames++;
	}
	// Testing the sound: a prolonged blast part way through.
	static bool bBlown = false;
	if (!bBlown && ShotTime > 6 && SoundActor)
	{
		bBlown = true;
		SoundActor->Signal(Session, {5});
	}
	// Testing the console: the clicks go in once it is up in the helm view.
	if (!ShotClicks.IsEmpty() && ShotStep == 4 && ShotTime > 20.8 && Console())
	{
		TArray<FString> Names;
		ShotClicks.ParseIntoArray(Names, TEXT(","));
		for (const FString& Name : Names)
		{
			const bool bHit = Console()->Click(*this, Name);
			const ss::Vessel& Now = Session.Current();
			UE_LOG(LogTemp, Display, TEXT("SHIPSIM click %s %s | order %d throttle %.2f helm %.2f ap %d course %.0f chart %d range %d lights %d vhf %d dw %d low %d anchor %d"),
				*Name, bHit ? TEXT("hit") : TEXT("MISSED"), Now.systems.order, Now.throttleCmd, Now.steerCmd, static_cast<int32>(Now.systems.ap.mode), Now.systems.ap.course,
				Bridge.chart, Bridge.range, Session.bMyLights, Session.CurrentBoat().VhfChannel, Session.CurrentBoat().bDualWatch, Session.CurrentBoat().bLowPower,
				static_cast<int32>(Now.systems.anchor.state));
		}
		ShotClicks.Reset();
	}
	// -ShipSeaFilm=<n>: n pictures of the chase view half a second apart from
	// 12 s (film-0.png and on), to see the sea move, then quit. -ShipFilmAt=<s>
	// starts them later (a boat getting up to full speed).
	static int32 Film = -1;
	static double FilmAt = 12;
	if (Film < 0)
	{
		Film = 0;
		FParse::Value(FCommandLine::Get(), TEXT("ShipSeaFilm="), Film);
		FParse::Value(FCommandLine::Get(), TEXT("ShipFilmAt="), FilmAt);
	}
	if (Film > 0)
	{
		// -ShipLook=<degrees> swings the chase camera round her for the film.
		double Look = 0;
		if (FParse::Value(FCommandLine::Get(), TEXT("ShipLook="), Look)) OrbitYaw = -FMath::DegreesToRadians(Look);
		// -ShipPitch=<degrees> looks down from higher, -ShipZoom=<times> from further off.
		if (FParse::Value(FCommandLine::Get(), TEXT("ShipPitch="), Look)) OrbitPitch = FMath::DegreesToRadians(Look);
		if (FParse::Value(FCommandLine::Get(), TEXT("ShipZoom="), Look)) Zoom = Look;
		static int32 Taken = 0;
		// -ShipViews=<yaw>,<pitch>,<zoom>,<along>,<up>;...: a picture from each of
		// these instead (view-0.png and on, 0.8 s apart), in one run: degrees,
		// degrees, times, and what it looks at: how far forward of amidships
		// (1 her stem, -1 her stern) and metres above her middle.
		static const TArray<FString> Views = [] {
			FString Text;
			TArray<FString> Out;
			if (FParse::Value(FCommandLine::Get(), TEXT("ShipViews="), Text, false)) Text.ParseIntoArray(Out, TEXT(";"));
			return Out;
		}();
		if (Views.Num() > 0)
		{
			static int32 Set = -1;
			static double Held = 0;
			const double Since = ShotTime - FilmAt - Held - Taken * 0.8;
			if (Taken >= Views.Num() || Since < 0) return;
			TArray<FString> N;
			Views[Taken].ParseIntoArray(N, TEXT(","));
			if (N.Num() == 5)
			{
				OrbitYaw = -FMath::DegreesToRadians(FCString::Atod(*N[0]));
				OrbitPitch = FMath::DegreesToRadians(FCString::Atod(*N[1]));
				Zoom = FCString::Atod(*N[2]);
				TestAim = FVector2D(FCString::Atod(*N[3]), FCString::Atod(*N[4]));
			}
			if (Set != Taken) bSnap = true;
			Set = Taken;
			if (Since < 0.6) return;
			// -ShipBurst: not until spray flies (or half a minute has gone by).
			static const bool bBurst = FParse::Param(FCommandLine::Get(), TEXT("ShipBurst"));
			static double Waited = 0;
			if (bBurst && Session.Spray.Full() < 0.4 && Waited < 30)
			{
				const double Dt = FMath::Min(GetWorld()->GetDeltaSeconds(), 0.1f);
				Held += Dt;
				Waited += Dt;
				return;
			}
			Waited = 0;
			UE_LOG(LogTemp, Display, TEXT("ShipViews: picture %d, %d drops in the air"), Taken, static_cast<int32>(Session.Spray.Drops().size()));
			Shot(*FString::Printf(TEXT("view-%d.png"), Taken));
			if (++Taken == Views.Num())
			{
				FTimerHandle Handle;
				GetWorldTimerManager().SetTimer(Handle, [] { FPlatformMisc::RequestExit(false); }, 3.f, false);
			}
			return;
		}
		if (Taken < Film && ShotTime >= FilmAt + Taken * 0.5)
		{
			Shot(*FString::Printf(TEXT("film-%d.png"), Taken));
			if (++Taken == Film)
			{
				FTimerHandle Handle;
				GetWorldTimerManager().SetTimer(Handle, [] { FPlatformMisc::RequestExit(false); }, 3.f, false);
			}
		}
		return;
	}
	// -ShipTrafficWait=<s>: lie off the traffic ship that much longer before her picture (her trail grows).
	static double Wait = -1;
	if (Wait < 0)
	{
		Wait = 0;
		FParse::Value(FCommandLine::Get(), TEXT("ShipTrafficWait="), Wait);
	}
	double Times[] = {12, 14, 17, 20, 22, 23, 29, 30, 33, 34, 36.5};
	for (int32 I = 6; I < 11; I++) Times[I] += Wait;
	if (ShotStep >= 11 || ShotTime < Times[ShotStep]) return;
	switch (ShotStep++)
	{
	case 0: Shot(TEXT("chase.png")); break;
	case 1: OrbitYaw = 2.5; bSnap = true; break;
	case 2: Shot(TEXT("bow.png")); break;
	case 3: CameraMode = EShipCamera::Helm; bSnap = true; break;
	case 4: Shot(TEXT("helm.png")); break;
	case 5: VisitShip(true); break;
	case 6: Shot(TEXT("traffic.png")); break;
	case 7: CameraMode = EShipCamera::Helm; MapZoom = 2; bSnap = true; break;
	case 8: Shot(TEXT("traffic-helm.png")); break;
	case 9: VisitShip(false); break;
	case 10: Shot(TEXT("smallcraft.png")); break;
	default: break;
	}
	if (ShotStep == 11 || (bQuick && ShotStep == 5))
	{
		if (Frames > 0 && FrameSum > 0)
			UE_LOG(LogTemp, Display, TEXT("SHIPSIM %.1f frames a second, GPU %.1f ms a frame"), Frames / FrameSum, GpuSum / Frames);
		if (Console() && Console()->Paints > 0)
			UE_LOG(LogTemp, Display, TEXT("SHIPSIM console painting %.2f ms a frame, %d frames"), 1000 * Console()->PaintSum / Console()->Paints, Console()->Paints);
		for (const AShipCockpit* Helm : Cockpits)
			if (Helm && Helm->Paints > 0)
				UE_LOG(LogTemp, Display, TEXT("SHIPSIM cockpit painting %.2f ms a frame, %d frames"), 1000 * Helm->PaintSum / Helm->Paints, Helm->Paints);
		if (SoundActor) SoundActor->SaveTape();
		FTimerHandle Handle;
		GetWorldTimerManager().SetTimer(Handle, [] { FPlatformMisc::RequestExit(false); }, 3.f, false);
	}
}

// --- On foot ------------------------------------------------------------------

ss::Vec3 AShipGameMode::HelmEye(int32 I) const
{
	const FSimBoat& Boat = Session.Boats[I];
	const ss::Vessel& V = *Boat.Vessel;
	ss::Vec3 Pos;
	ss::Quat Q;
	Session.Pose(Boat, Pos, Q);
	const AShipCockpit* Helm = Cockpits.IsValidIndex(I) ? Cockpits[I].Get() : nullptr;
	return Pos + ((Helm && Helm->bBuilt ? Helm->Eye : V.def->eye) - V.cg).Rotated(Q);
}

int32 AShipGameMode::HelmInReach(double* Away) const
{
	if (Away) *Away = 0;
	if (!Walker) return -1;
	const AShipBoat* Under = Walker->Boat();
	const int32 I = Under ? BoatActors.IndexOfByKey(Under) : INDEX_NONE;
	if (I == INDEX_NONE || I >= static_cast<int32>(Session.Boats.size())) return -1;
	// Measured along her decks: the helm of a big ship is up on the bridge,
	// and the decks round the foot of it are near enough.
	const FVector Up = Under->GetActorQuat().GetUpVector();
	const FVector Off = ShipData::ToUE(HelmEye(I)) - Walker->Feet();
	const double Along = (Off - Up * FVector::DotProduct(Off, Up)).Size() / 100;
	const double Reach = FMath::Max(3.0, Session.Boats[I].Vessel->def->L * 0.05);
	if (Away) *Away = Along;
	return Along <= Reach ? I : -1;
}

bool AShipGameMode::FindDeck(int32 I, FVector& Feet) const
{
	const AShipBoat* Boat = BoatActors.IsValidIndex(I) ? BoatActors[I].Get() : nullptr;
	if (!Boat || !Walker) return false;
	UWorld* World = GetWorld();
	const FVector Eye = ShipData::ToUE(HelmEye(I));
	const FQuat Q = Boat->GetActorQuat();
	const FVector Fwd = Q.GetForwardVector(), Right = Q.GetRightVector();
	const UCapsuleComponent* Capsule = Walker->GetCapsuleComponent();
	const float Radius = Capsule->GetUnscaledCapsuleRadius(), Half = Capsule->GetUnscaledCapsuleHalfHeight();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShipDeck), true, Walker);
	// Rings round the helm, nearest first: a bit of deck in the open (not shut
	// in a deckhouse with no way out), level enough to stand on, on her.
	const double Rings[] = {0, 110, 220, 350, 500, 700, 950, 1250, 1600, 2100};
	for (const double R : Rings)
	{
		const int32 Steps = R == 0 ? 1 : 16;
		for (int32 K = 0; K < Steps; K++)
		{
			const double A = K * UE_TWO_PI / Steps + UE_PI;  // aft of the wheel first
			const FVector At = Eye + (Fwd * FMath::Cos(A) + Right * FMath::Sin(A)) * R;
			FHitResult Hit;
			if (!World->SweepSingleByChannel(Hit, At + FVector(0, 0, 60), At - FVector(0, 0, 6000), FQuat::Identity, ECC_Pawn,
					FCollisionShape::MakeCapsule(Radius, Half), Params))
				continue;
			if (Hit.bStartPenetrating || Hit.GetActor() != Boat || Hit.ImpactNormal.Z < 0.75) continue;
			const FVector Stand = Hit.Location - FVector(0, 0, Half);
			int32 Walls = 0;
			for (const FVector& Dir : {Fwd, -Fwd, Right, -Right})
			{
				FHitResult Wall;
				const FVector From = Stand + FVector(0, 0, 120);
				if (World->LineTraceSingleByChannel(Wall, From, From + Dir * 1500, ECC_Visibility, Params) && Wall.GetActor() == Boat) Walls++;
			}
			if (Walls == 4) continue;
			Feet = Stand;
			return true;
		}
	}
	return false;
}

void AShipGameMode::WalkInputMode(bool bWalk)
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC) return;
	if (bWalk)
	{
		PC->bShowMouseCursor = false;
		PC->SetInputMode(FInputModeGameOnly());
	}
	else
	{
		PC->bShowMouseCursor = true;
		FInputModeGameAndUI Mode;
		Mode.SetHideCursorDuringCapture(true);
		PC->SetInputMode(Mode);
	}
}

void AShipGameMode::LeaveHelm()
{
	const int32 I = Session.Active;
	if (!Walker || !Walker->bHasBody || !BoatActors.IsValidIndex(I))
	{
		Say(TEXT("No one to walk with: run Tools/walker/install.sh"));
		return;
	}
	AShipBoat* Boat = BoatActors[I];
	FVector Feet;
	if (!FindDeck(I, Feet))
	{
		// Nowhere clear near the helm: on top of her, and drop to whatever is there.
		const FBox Box = Boat->GetComponentsBoundingBox();
		Feet = FVector(Box.GetCenter().X, Box.GetCenter().Y, Box.Max.Z + 30);
	}
	// Let go of the controls: the boat carries on with the lever and wheel as they are.
	if (bHornHeld && SoundActor) SoundActor->Horn(Session, false);
	bHornHeld = bConsoleHorn = bConsoleWheel = false;
	ConsoleThruster = 0;
	Session.Current().systems.thrusterCmd = 0;

	const double Yaw = Boat->GetActorRotation().Yaw;
	SetWalkerActive(true);
	Walker->PlaceAt(Feet, Yaw, Boat);
	Walker->SetFirstPerson(bFirstPerson);
	WalkYaw = Yaw;
	WalkPitch = -12;
	WalkZoom = 1;
	WalkBase = nullptr;
	OverboardLeft = 0;
	SafeBoat = Boat;
	SafeSpot = Boat->GetActorTransform().InverseTransformPosition(Feet);
	SafeYaw = 0;
	WalkInputMode(true);
	Say(TEXT("On foot: WASD walk, Shift run, Space jump, V first person, Tab at a helm"), 6);
}

void AShipGameMode::TakeHelm(int32 I, bool bForce)
{
	if (!bForce && I != Session.Active)
	{
		const ss::BoatDef& Def = *Session.Boats[I].Vessel->def;
		const FString Id = UTF8_TO_TCHAR(Def.id.c_str());
		if (Session.Job.Mission)
		{
			Say(TEXT("On a job: leave it (P) to change boats"));
			return;
		}
		if (!Session.Career.BoatUnlocked(Id))
		{
			Say(FString::Printf(TEXT("%s is not yours yet: %s (Esc, Career)"), UTF8_TO_TCHAR(Def.name.c_str()), *FShipCareer::BoatHow(Id)), 4);
			return;
		}
		Session.Switch(I);
		NewView();
	}
	SetWalkerActive(false);
	OverboardLeft = 0;
	WalkPrompt.Reset();
	CameraMode = EShipCamera::Helm;
	LookYaw = 0;
	LookPitch = HelmPitch();
	bSnap = true;
	WalkInputMode(false);
	if (!bForce) Say(FString::Printf(TEXT("At the helm of the %s"), UTF8_TO_TCHAR(Session.Current().def->name.c_str())), 3);
}

void AShipGameMode::ReadWalkInput(APlayerController* PC, float Dt)
{
	if (!Walker) return;
	const auto Down = [PC](const FKey& Key) { return PC->IsInputKeyDown(Key); };
	const auto Hit = [PC](const FKey& Key) { return PC->WasInputKeyJustPressed(Key); };
	const auto Stick = [PC](const FKey& Key) {
		const double V = PC->GetInputAnalogKeyState(Key);
		return FMath::Abs(V) < 0.15 ? 0.0 : FMath::Sign(V) * (FMath::Abs(V) - 0.15) / 0.85;
	};
	// Look: the mouse (held by the game while you walk), or the right stick.
	float MX = 0, MY = 0;
	if (ShotDir.IsEmpty()) PC->GetInputMouseDelta(MX, MY);  // test runs: not whatever the real mouse is doing
	WalkYaw += MX * 1.2 + PadSwipe.X * 0.2 + Stick(EKeys::Gamepad_RightX) * Dt * 120;
	WalkPitch = FMath::Clamp(WalkPitch + MY * 1.2 + PadSwipe.Y * 0.2 + Stick(EKeys::Gamepad_RightY) * Dt * 80, -80.0, 70.0);
	if (PadPinch != 0) WalkZoom = FMath::Clamp(WalkZoom * FMath::Exp(-PadPinch * 1.5), 0.4, 4.0);
	if (Hit(EKeys::MouseScrollDown)) WalkZoom = FMath::Min(WalkZoom * 1.15, 4.0);
	if (Hit(EKeys::MouseScrollUp)) WalkZoom = FMath::Max(WalkZoom * 0.87, 0.4);
	if (Hit(EKeys::V) || Hit(EKeys::Gamepad_FaceButton_Top))
	{
		bFirstPerson = !bFirstPerson;
		Walker->SetFirstPerson(bFirstPerson);
	}
	if (OverboardLeft > 0) return;  // in the water: nothing to do but wait

	// Walk where the camera looks.
	FVector2D In((Down(EKeys::D) || Down(EKeys::Right) ? 1 : 0) - (Down(EKeys::A) || Down(EKeys::Left) ? 1 : 0) + Stick(EKeys::Gamepad_LeftX),
		(Down(EKeys::W) || Down(EKeys::Up) ? 1 : 0) - (Down(EKeys::S) || Down(EKeys::Down) ? 1 : 0) + Stick(EKeys::Gamepad_LeftY));
	In += TestWalk;
	const FRotationMatrix Facing(FRotator(0, WalkYaw, 0));
	const FVector Want = Facing.GetUnitAxis(EAxis::X) * In.Y + Facing.GetUnitAxis(EAxis::Y) * In.X;
	const bool bRun = bTestRun || Down(EKeys::LeftShift) || Down(EKeys::RightShift) || PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis) > 0.5f;
	Walker->Steer(Want, bRun);
	if (Walker->Stunned <= 0 && (Hit(EKeys::SpaceBar) || Hit(EKeys::Gamepad_FaceButton_Bottom))) Walker->Jump();
	if (PC->WasInputKeyJustReleased(EKeys::SpaceBar) || PC->WasInputKeyJustReleased(EKeys::Gamepad_FaceButton_Bottom)) Walker->StopJumping();
}

void AShipGameMode::PlaceWalkerCamera()
{
	const FVector Feet = Walker->Feet();
	const FRotator View(WalkPitch, WalkYaw + TestViewYaw, 0);
	FVector Eye;
	if (bFirstPerson) Eye = Feet + FVector(0, 0, AShipWalker::kEye) + FRotator(0, WalkYaw, 0).Vector() * 12;
	else
	{
		// Over the shoulder, pulled in short of anything in the way.
		const FVector Pivot = Feet + FVector(0, 0, 150);
		Eye = Pivot - View.Vector() * 330 * WalkZoom + FRotationMatrix(View).GetUnitAxis(EAxis::Y) * (Car ? 97 : 35);
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(WalkCamera), false, Walker);
		if (GetWorld()->SweepSingleByChannel(Hit, Pivot, Eye, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(15), Params)) Eye = Hit.Location;
		// And never under the water.
		const ss::Vec3 At = ShipData::FromUE(Eye);
		Session.Sea.shelter = CameraShelter;
		Eye.Z = FMath::Max(Eye.Z, (Session.Sea.SampleHeight(At.x, At.z) + 0.4) * 100);
	}
	Camera->SetActorLocationAndRotation(Eye, View);
	CameraPos = ShipData::FromUE(Eye);
}

void AShipGameMode::WalkerMoved(float Dt)
{
	if (!bOnFoot || !Walker || bMenuOpen || !Camera) return;
	if (Car)
	{
		if (Walker->Feet().Z < 0)
		{
			GoAshore();
			return;
		}
		const double Away = FVector::Dist2D(Walker->Feet(), Car->GetActorLocation()) / 100;
		WalkPrompt = Car->NearDoor(Walker->Feet()) ? TEXT("F    Drive Cayo GT")
			: FString::Printf(TEXT("Cayo GT    %.0f m    Walk to either door"), Away);
		PlaceWalkerCamera();
		return;
	}
	// Turn the view with the boat underfoot, as your head would.
	AShipBoat* Under = Walker->Boat();
	if (Under && Under == WalkBase.Get()) WalkYaw += FRotator::NormalizeAxis(Under->GetActorRotation().Yaw - WalkBaseYaw);
	WalkBase = Under;
	if (Under) WalkBaseYaw = Under->GetActorRotation().Yaw;

	ss::WaveSea& Sea = Session.Sea;
	const double Was = Sea.time;
	Sea.time = Session.RenderTime();
	Sea.shelter = CameraShelter;
	const FVector Feet = Walker->Feet();
	const ss::Vec3 F = ShipData::FromUE(Feet);
	const double SeaY = Sea.SampleHeight(F.x, F.z);
	if (UShipWalkerMovement* WalkMove = Cast<UShipWalkerMovement>(Walker->GetCharacterMovement())) WalkMove->WaterZ = SeaY * 100;
	UCharacterMovementComponent* Move = Walker->GetCharacterMovement();
	static double SafeTimer = 0;
	if (OverboardLeft > 0)
	{
		// Treading water, head and shoulders out, until hauled back aboard.
		OverboardLeft -= Dt;
		Walker->SetActorLocation(FVector(Feet.X, Feet.Y, (SeaY - 1.35) * 100 + Walker->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
		if (OverboardLeft <= 0)
		{
			FVector Back;
			double Yaw = 0;
			AShipBoat* Safe = SafeBoat.Get();
			if (Safe)
			{
				Back = Safe->GetActorTransform().TransformPosition(SafeSpot) + FVector(0, 0, 15);
				Yaw = Safe->GetActorRotation().Yaw + SafeYaw;
			}
			else if (!FindDeck(Session.Active, Back)) Back = ShipData::ToUE(HelmEye(Session.Active));
			Move->MaxFlySpeed = 600;
			Walker->PlaceAt(Back, Yaw, Safe ? Safe : (BoatActors.IsValidIndex(Session.Active) ? BoatActors[Session.Active].Get() : nullptr));
			Say(TEXT("Back aboard"), 2);
		}
	}
	else if (!Under && F.y < SeaY - 0.3)
	{
		OverboardLeft = 3;
		Move->SetMovementMode(MOVE_Flying);
		Move->StopMovementImmediately();
		Move->MaxFlySpeed = 90;  // a slow swim
		Say(TEXT("Man overboard! Hauling you back aboard..."), 3);
	}
	else if (Under && Move->IsMovingOnGround() && (SafeTimer -= Dt) <= 0 && Walker->ClearOfEdges())
	{
		// Where to put you back if you go over the side (a second old, so not the very edge).
		SafeTimer = 1;
		SafeBoat = Under;
		SafeSpot = Under->GetActorTransform().InverseTransformPosition(Feet);
		SafeYaw = Walker->GetActorRotation().Yaw - Under->GetActorRotation().Yaw;
	}
	if (Under) WalkRel = Under->GetActorTransform().InverseTransformPosition(Walker->Feet());
	if (!Walker->Shout.IsEmpty())
	{
		Say(Walker->Shout, 3);
		Walker->Shout.Reset();
	}
	PlaceWalkerCamera();
	Sea.time = Was;

	// What Tab would do.
	double Away = 0;
	const int32 Near = HelmInReach(&Away);
	if (OverboardLeft > 0) WalkPrompt = TEXT("In the water");
	else if (Near >= 0) WalkPrompt = FString::Printf(TEXT("Tab  take the helm of the %s"), UTF8_TO_TCHAR(Session.Boats[Near].Vessel->def->name.c_str()));
	else if (Away > 0) WalkPrompt = FString::Printf(TEXT("The helm: %.0f m"), Away);
	else WalkPrompt.Reset();
}


// -ShipWalkStress (with -ShipShots): full ahead, the wheel hard over one way then
// the other, the walker standing still for 20 s and then walking, running and
// jumping in circles for 20 s. Logs how far he slid, how long he was off his feet,
// whether he went overboard or through a deck, then quits.
void AShipGameMode::WalkStress()
{
	ss::Vessel& Own = Session.Current();
	if (Own.systems.cfg->telegraph) { if (Own.systems.order != 8) Own.systems.SetOrder(Own, 8); }
	else Own.throttleCmd = 1;
	static double Wheel = 1;  // -ShipStressSteer=<0..1>: how far over the wheel goes
	static const bool bWheel = FParse::Value(FCommandLine::Get(), TEXT("ShipStressSteer="), Wheel);
	Own.steerCmd = ShotTime < 8 ? 0 : (FMath::Sin(ShotTime * UE_TWO_PI / 16) > 0 ? Wheel : -Wheel);

	struct FStats
	{
		bool bLeft = false, bRef = false;
		FVector Ref = FVector::ZeroVector, Last = FVector::ZeroVector;
		double Slide = 0, Step = 0, Sink = 0, OffFeet = 0, Air = 0, LongestAir = 0, Unbased = 0, WalkOff = 0, Moved = 0, MaxRoll = 0;
		int32 Overboard = 0, Shots = 0, Knocks = 0, JumpedOver = 0;
		double LastJump = -10;
		bool bWasGround = false, bLeftByJump = false, bEdgeSet = false, bWasOverEdge = false;
		int32 EdgeOver = 0;
		bool bWasOver = false, bWasStunned = false;
		double MaxLurch = 0;
		double Logged = 0;
	};
	static FStats S;
	const double T = ShotTime, Dt = FMath::Min(GetWorld()->GetDeltaSeconds(), 0.1f);
	if (!S.bLeft && T > 3)
	{
		S.bLeft = true;
		if (!bOnFoot) LeaveHelm();
	}
	if (!Walker || !bOnFoot) return;
	const AShipBoat* Under = Walker->Boat();
	const AShipBoat* Own_ = BoatActors.IsValidIndex(Session.Active) ? BoatActors[Session.Active].Get() : nullptr;
	const FVector Rel = WalkRel;  // measured after he moved, against her as she was drawn
	const UCharacterMovementComponent* Move = Walker->GetCharacterMovement();
	const bool bOver = OverboardLeft > 0;
	S.MaxLurch = FMath::Max(S.MaxLurch, Walker->Lurch);
	if (Walker->Stunned > 0 && !S.bWasStunned) S.Knocks++;
	S.bWasStunned = Walker->Stunned > 0;
	// How he last left the deck: a jump of his own, or walked off, thrown, the deck dropped away.
	if (S.bWasGround && !Move->IsMovingOnGround() && !bOver) S.bLeftByJump = T - S.LastJump < 0.3;
	S.bWasGround = Move->IsMovingOnGround();
	if (bOver && !S.bWasOver) (S.bLeftByJump ? S.JumpedOver : S.Overboard)++;
	S.bWasOver = bOver;
	if (Own_) S.MaxRoll = FMath::Max(S.MaxRoll, FMath::Abs(Own_->GetActorRotation().Roll));

	const bool bStand = T > 5 && T < 25, bWalk = T >= 25 && T < 45, bEdge = T >= 45 && T < 57;
	if (bStand)
	{
		TestWalk = FVector2D::ZeroVector;
		if (!S.bRef && Move->IsMovingOnGround()) { S.bRef = true; S.Ref = S.Last = Rel; }
		if (S.bRef)
		{
			S.Slide = FMath::Max(S.Slide, FVector::Dist2D(Rel, S.Ref));
			S.Step = FMath::Max(S.Step, FVector::Dist(Rel, S.Last));
			S.Sink = FMath::Max(S.Sink, S.Ref.Z - Rel.Z);
			S.Last = Rel;
		}
		if (!Move->IsMovingOnGround()) S.OffFeet += Dt;
		if (!Under) S.Unbased += Dt;
	}
	else if (bWalk)
	{
		const double A = (T - 25) * 0.8;
		TestWalk = FVector2D(FMath::Sin(A), FMath::Cos(A));
		TestViewYaw = 0;
		bTestRun = FMath::Fmod(T, 10.0) > 5;
		const double Phase = FMath::Fmod(T - 25, 2.5);
		if (Phase < Dt) { Walker->Jump(); S.LastJump = T; }
		else if (Phase > 0.4 && Phase < 0.4 + Dt) Walker->StopJumping();
		if (Move->IsMovingOnGround()) S.Moved += Move->Velocity.Size2D() * Dt / 100;
		if (Move->IsFalling()) { S.Air += Dt; S.LongestAir = FMath::Max(S.LongestAir, S.Air); }
		else S.Air = 0;
		if (!Under && !bOver && !Move->IsFalling()) S.WalkOff += Dt;
	}
	// Check the point velocity against how a spot 50 m forward and 30 m out really moves.
	static FTransform Prev;
	static bool bPrev = false;
	static double SpinErr = 0, SpinRef = 0;
	if (Own_ && Dt > 0)
	{
		const FVector Spot(5000, 3000, 500);
		const FTransform Now = Own_->GetActorTransform();
		if (bPrev && T > 8)
		{
			const FVector Seen = (Now.TransformPosition(Spot) - Prev.TransformPosition(Spot)) / GetWorld()->GetDeltaSeconds();
			const FVector Said = Own_->PointVelocity(Now.TransformPosition(Spot));
			const FVector Plain = Own_->GetRootComponent()->ComponentVelocity;
			SpinErr += (Seen - Said).Size() * Dt;
			SpinRef += (Seen - Plain).Size() * Dt;
		}
		Prev = Now;
		bPrev = true;
	}
	if (bEdge)
	{
		// No jumping: run at her side, then the other side. He should stop at the edge.
		if (!S.bEdgeSet && Own_) { S.bEdgeSet = true; S.bWasOverEdge = bOver; WalkYaw = Own_->GetActorRotation().Yaw; Walker->StopJumping(); }
		TestWalk = FVector2D(T < 51 ? 1 : -1, 0.15);
		bTestRun = true;
		if (bOver && !S.bWasOverEdge) S.EdgeOver++;
		S.bWasOverEdge = bOver;
	}
	if (T > S.Logged)
	{
		S.Logged = T + 1;
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM stress spin check: with spin off by %.1f cm/s on average, without %.1f, lurch %.2f g"), SpinErr / FMath::Max(T - 8, 0.1), SpinRef / FMath::Max(T - 8, 0.1), Walker->Lurch);
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM stress %.0f s rel %.2f,%.2f,%.2f m mode %d on %s speed %.1f m/s yaw rate %.1f deg/s roll %.1f"),
			T, Rel.X / 100, Rel.Y / 100, Rel.Z / 100, static_cast<int32>(Move->MovementMode.GetValue()), Under ? TEXT("her") : TEXT("-"),
			Own.speed, FMath::RadiansToDegrees(Own.omega.y), Own_ ? Own_->GetActorRotation().Roll : 0.0);
	}
	const auto Shot = [this](const TCHAR* Name) { FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, Name), true, false); };
	if (S.Shots == 0 && T > 15) { S.Shots++; TestViewYaw = 90; Shot(TEXT("stress-stand.png")); }
	if (S.Shots == 1 && T > 16) { S.Shots++; TestViewYaw = 0; }
	if (S.Shots == 2 && T > 35) { S.Shots++; Shot(TEXT("stress-walk.png")); }
	if (S.Shots == 3 && T > 58)
	{
		S.Shots++;
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM stress result %s: standing slid %.1f cm (worst frame %.1f cm, sank %.1f cm), off his feet %.2f s, unbased %.2f s; walking %.0f m, longest in the air %.2f s, off her %.2f s; overboard %d (and %d jumping over the side); deck pull up to %.2f g, knocked down %d; running at her sides %d over; roll up to %.1f deg"),
			UTF8_TO_TCHAR(Own.def->name.c_str()),
			S.Slide, S.Step, S.Sink, S.OffFeet, S.Unbased, S.Moved, S.LongestAir, S.WalkOff, S.Overboard, S.JumpedOver, S.MaxLurch, S.Knocks, S.EdgeOver, S.MaxRoll);
		FTimerHandle Handle;
		GetWorldTimerManager().SetTimer(Handle, [] { FPlatformMisc::RequestExit(false); }, 1.f, false);
	}
}

