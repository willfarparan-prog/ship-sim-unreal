// Runs the game: reads the keys and gamepad, steps the sim, and puts the
// boats, buoys, traffic, water and camera where the sim says.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"

#include "Bridge.h"
#include "ShipDebug.h"
#include "ShipSession.h"
#include "ShipSettings.h"

#include "ShipGameMode.generated.h"

class ACameraActor;
class APlayerController;
class AShipBoat;
class AShipCockpit;
class AShipLights;
class AShipOcean;
class AShipPier;
class AShipSound;
class AShipSpray;
class AShipSpindrift;
class AShipWakeField;
class AShipTraffic;
class AShipWeather;

enum class EShipCamera : uint8
{
	Chase,
	Helm,
	Top,
};

UCLASS()
class AShipGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AShipGameMode();
	friend struct FShipSettings;
	friend struct FShipSaves;
	friend class UShipMenu;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	FShipSession Session;
	/** Telemetry, the fixed test sea and the force and wave overlays (-ShipTelemetry, -ShipFixedSea, ShipSim.Debug.*). */
	FShipDebug Debug;
	/** What the weather keys just did, for a few seconds on screen. */
	FString WeatherNote;
	double WeatherNoteLeft = 0;
	bool bReady = false;
	bool bHelp = true;
	int32 MapZoom = 1;
	EShipCamera CameraMode = EShipCamera::Chase;

	// The bridge console: up in the helm view unless B says otherwise.
	ss::Bridge Bridge;
	bool ConsoleUp() const { return !bOnFoot && !Car && Bridge.show[static_cast<int32>(CameraMode)]; }

	// On foot (Tab): you leave the helm and walk the decks; the boat sails on
	// as you left her. Tab again near a helm takes it.
	UPROPERTY(Transient)
	TObjectPtr<class AShipCar> Car;  // present only ashore, parked when on foot
	bool bOnFoot = false;
	bool bFirstPerson = false;
	/** What Tab would do now, for the screen ("" when nothing). */
	FString WalkPrompt;
	/** The walker has moved this frame: put the camera on it, watch for falling in. */
	void WalkerMoved(float Dt);
	// What the mouse is holding on it.
	bool bConsoleHorn = false, bConsoleWheel = false;
	double ConsoleWheelAt = 0, ConsoleThruster = 0;

	/** 1, 2 or 3 short blasts, or 4 for one prolonged. */
	void Signal(int32 Which);
	void SetVhf(int32 Channel);
	void ToggleDualWatch();
	/** What the weather channel is saying. */
	FString WeatherReport() const;

	/** The pause menu (Esc; M at its map): the game stands still while it is up. */
	bool bMenuOpen = false;
	/** Tab: 0 map, 1 missions, 2 career, 3 weather, 4 graphics, 5 controls; -1 the last one. */
	void ShowMenu(bool bOpen, int32 Tab = -1);
	void ShowMap(bool bOpen) { ShowMenu(bOpen, 0); }
	/** The Graphics page's choices, and the Weather page's. */
	FShipSettings Settings;
	FShipWeatherPrefs WeatherPrefs;
	/** Open a job's briefing (the Missions page). */
	void StartJob(FShipJob::EKind Kind);
	void LeaveJob();
	/** Career just changed: if the boat you are in is no longer yours, go back to one that is. */
	void KeepToEarnedBoat();
	void LoadSlot(int32 Slot);
	void Say(const FString& Text, double Seconds = 5);
	/** Put one of your boats here (sim metres), stopped, in the nearest clear water. */
	void MoveBoat(int32 Index, double X, double Z, int32 Heading);

private:
	void ReadInput(float Dt);
	void SetWalkerActive(bool Active);
	void GoAshore();
	void LeaveStreet();
	void StreetInput(APlayerController* PC, float Dt);
	void DriveTest();
	UPROPERTY(Transient)
	TObjectPtr<class AShipWorld> StreetWorld;
	double CarLook = 0, CarTilt = 0;
	bool bDriveSoon = false;
	/** The keys, stick and mouse on foot. */
	void ReadWalkInput(APlayerController* PC, float Dt);
	/** Leave the helm of the boat you are in and stand on her deck nearby. */
	void LeaveHelm();
	/** Take the helm of boat I (from on foot). bForce: wherever you are (a job wants you there). */
	void TakeHelm(int32 I, bool bForce = false);
	/** Boat I's helm, the eye it was built round, in sim coordinates. */
	ss::Vec3 HelmEye(int32 I) const;
	/** The helm (boat index) close enough to take from where the walker stands, or -1. */
	int32 HelmInReach(double* Away = nullptr) const;
	/** A clear bit of deck near boat I's helm for the walker's feet (cm). */
	bool FindDeck(int32 I, FVector& Feet) const;
	/** The third- or first-person view of the walker. */
	void PlaceWalkerCamera();
	/** The mouse held by the game (on foot) or free for the console and menus. */
	void WalkInputMode(bool bWalk);
	UPROPERTY(Transient)
	TObjectPtr<class AShipWalker> Walker;
	double WalkYaw = 0, WalkPitch = -12, WalkZoom = 1;  // the camera, degrees
	TWeakObjectPtr<AShipBoat> WalkBase;  // the boat underfoot last frame, to turn the view with her
	double WalkBaseYaw = 0;
	double OverboardLeft = 0;  // in the water: seconds until hauled back aboard
	TWeakObjectPtr<AShipBoat> SafeBoat;  // where the walker last stood on a deck, in her frame
	FVector SafeSpot = FVector::ZeroVector;
	double SafeYaw = 0;
	FVector2D TestWalk = FVector2D::ZeroVector;  // testing: the keys held on foot
	bool bTestRun = false;
	TSharedPtr<class FShipTrackpad> Trackpad;  // two-finger look and pinch zoom on a Mac trackpad
	FVector2D PadSwipe = FVector2D::ZeroVector;  // this frame's, points
	double PadPinch = 0;
	FVector WalkRel = FVector::ZeroVector;  // where the walker stands on the boat under him, cm (her frame), after he moved
	double TestViewYaw = 0;  // testing: the camera swung round the walker without turning him
	bool bWalkSoon = false;  // -ShipWalk: on foot once the boats are in place
	/** P, and Enter behind a card. True while a card is up: nothing else is read. */
	bool ReadJobKeys(APlayerController* PC);
	/** The boat you are in has changed or been moved: look at her afresh. */
	void NewView();
	/** The horn, sound signals, the VHF and the volume. */
	void ReadSoundKeys(APlayerController* PC);
	void PlaceActors(float Dt);
	void PlaceCamera(float Dt);
	void RunScreenshots();
	void WalkStress();  // -ShipWalkStress: the walker on a boat at full speed, turning hard
	void DragTest();
	/** Testing: press keys at set times (-ShipKeys="P@2,Enter@4"). */
	void KeyTest();
	/** Testing: lie off the nearest big ship (or small boat), looking at her. */
	void VisitShip(bool bBig);
	class UShipConsole* Console() const;
	class UShipMap* MapScreen() const;
	class UShipMenu* Menu() const;
	/** The next job you have earned, Step (+1, -1) on from From; Step 0 for From itself if earned. */
	FShipJob::EKind NextJob(FShipJob::EKind From, int32 Step) const;
	/** The keys and mouse while the menu is up. */
	void ReadMenuInput(APlayerController* PC);
	FVector2D ShotMapClick = FVector2D(-1, -1);  // testing: click the map here (0..1) when it opens
	FVector2D ShotMapMove = FVector2D(-1, -1);   // testing: drag your boat here (0..1)
	bool bShotMap = false;                       // testing: open the map for a picture
	bool bShotMenu = false;                      // testing: picture the menu's pages, save and load

	UPROPERTY(Transient)
	TArray<TObjectPtr<AShipBoat>> BoatActors;
	UPROPERTY(Transient)
	TArray<TObjectPtr<AShipCockpit>> Cockpits;  // one a boat, beside BoatActors
	int32 CockpitAwake = -1;  // the one painting its screens
	/** How far down the helmsman looks, radians. */
	double HelmPitch() const;
	UPROPERTY(Transient)
	TArray<TObjectPtr<AShipBoat>> BuoyActors;
	UPROPERTY(Transient)
	TObjectPtr<AShipOcean> Ocean;
	UPROPERTY(Transient)
	TObjectPtr<class AShipPlants> PlantsActor;
	UPROPERTY(Transient)
	TObjectPtr<class AShipProps> PropsActor;
	UPROPERTY(Transient)
	TObjectPtr<class AShipRocks> RocksActor;

	UPROPERTY(Transient)
	TObjectPtr<AShipSpray> SprayActor;
	UPROPERTY(Transient)
	TObjectPtr<AShipSpindrift> SpindriftActor;
	UPROPERTY(Transient)
	TObjectPtr<AShipWakeField> WakeField;
	UPROPERTY(Transient)
	TObjectPtr<class AShipWakes> WakesActor;
	UPROPERTY(Transient)
	TObjectPtr<class AShipUnderwater> UnderwaterActor;
	UPROPERTY(Transient)
	TObjectPtr<AShipWeather> WeatherActor;
	UPROPERTY(Transient)
	TObjectPtr<AShipLights> LightsActor;
	UPROPERTY(Transient)
	TObjectPtr<AShipSound> SoundActor;
	bool bHornHeld = false;
	UPROPERTY(Transient)
	TObjectPtr<AShipPier> PierActor;
	UPROPERTY(Transient)
	TObjectPtr<class AShipNavAids> NavAidsActor;  // the channel marks and lighthouses
	UPROPERTY(Transient)
	TObjectPtr<class AShipLandmarks> LandmarksActor;  // the real buildings modelled (Tools/landmarks)
	double LeaveAsked = 0;     // P pressed once during a job: how long a second press counts
	bool bPadConfirm = false;  // the pad's A took the helm: no horn until it is let go
	FString ShotJob;           // testing: "brief", "run" or "dock"
	bool bShotLines = false;
	TArray<TPair<double, FKey>> ShotKeys;
	FKey ShotHeld;     // pressed last frame, let go this one
	int32 KeyLog = 0;  // frames until the effect is written to the log
	UPROPERTY(Transient)
	TObjectPtr<ACameraActor> Camera;
	UPROPERTY(Transient)
	TObjectPtr<AShipTraffic> TrafficActor;

	std::vector<double> BuoyShelter;
	double OrbitYaw = 0, OrbitPitch = 0.2, Zoom = 1, LookYaw = 0, LookPitch = -0.08;
	double CameraShelter = 1, ShelterTimer = 0;
	ss::Vec3 CameraPos;  // sim coordinates
	bool bSnap = true;
	bool bLightsTold = false;
	int32 GlassOff = -1;  // the boat whose windows are taken out
	double FrameSum = 0, GpuSum = 0;
	bool bMeasuring = false;  // inside the picture run's frame-rate window
	int32 Frames = 0;
	FString ShotDir;
	FString ShotClicks;   // testing: console areas to click, comma separated
	FString ShotDrag;     // testing: the console area to drag
	int32 DragFrame = 0;
	bool bQuick = false;  // testing: stop after the first helm picture
	double ShotThrottle = 0.7;
	double ShotTime = 0;
	int32 ShotStep = 0;
};
