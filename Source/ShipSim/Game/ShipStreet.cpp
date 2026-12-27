#include "ShipGameMode.h"
#include "ShipCar.h"
#include "ShipData.h"
#include "ShipSound.h"
#include "ShipProps.h"
#include "ShipWalker.h"
#include "ShipWorld.h"
#include "ShipWeather.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "InputCoreTypes.h"
#include "UnrealClient.h"

void AShipGameMode::SetWalkerActive(bool Active)
{
	bOnFoot = Active;
	if (!Walker) return;
	if (!Active)
	{
		Walker->StopJumping();
		Walker->GetCharacterMovement()->StopMovementImmediately();
		Walker->SetBase(static_cast<FMovementBaseInterfaceData*>(nullptr));
	}
	Walker->SetActorHiddenInGame(!Active);
	Walker->SetActorEnableCollision(Active);
	Walker->SetActorTickEnabled(Active);
	Walker->GetCharacterMovement()->SetComponentTickEnabled(Active);
	// The first-person walker still casts a shadow. Once seated, only
	// the driver in the cabin should cast one.
	Walker->GetMesh()->SetCastShadow(Active);
	Walker->GetMesh()->SetComponentTickEnabled(Active);
}

void AShipGameMode::GoAshore()
{
	CameraMode = EShipCamera::Chase;
	bSnap = true;
	if (!Walker || !Walker->bHasBody)
	{
		Say(TEXT("Street mode needs the walking character from Tools/walker/install.sh"));
		return;
	}
	TActorIterator<AShipWorld> It(GetWorld());
	if (It) StreetWorld = *It;
	if (!StreetWorld || !StreetWorld->GetRoads())
	{
		Say(TEXT("Ocean Drive needs the Miami road data"));
		return;
	}
	// Ocean Drive, on the southbound carriageway between 11th and 10th.
	FVector P = ShipData::ToUE(-1333.46, 2.7, -1970);
	const FRotator South(0, -167.96, 0);
	StreetWorld->StreetCollision(P);
	if (!Car) Car = GetWorld()->SpawnActor<AShipCar>();
	FVector Feet = P + South.RotateVector(FVector(305, -415, 0));
	if (!Car || !Car->Park() || !Car->Ground(P) || !Car->Ground(Feet))
	{
		LeaveStreet();
		Say(TEXT("Couldn't place the Cayo GT on Ocean Drive"));
		UE_LOG(LogTemp, Warning, TEXT("SHIPSIM street placement failed"));
		return;
	}
	Car->SetActorLocationAndRotation(P, South);
	if (bHornHeld && SoundActor) SoundActor->Horn(Session, false);
	bHornHeld = bConsoleHorn = bConsoleWheel = false;
	ConsoleThruster = 0;
	Session.Current().systems.thrusterCmd = 0;
	WalkYaw = (P - Feet).Rotation().Yaw;
	WalkPitch = -10;
	WalkZoom = 1;
	WalkBase = nullptr;
	OverboardLeft = WeatherNoteLeft = 0;
	bFirstPerson = false;
	Camera->GetCameraComponent()->SetFieldOfView(85);
	SetWalkerActive(true);
	Walker->PlaceAt(Feet, WalkYaw);
	Walker->SetFirstPerson(false);
	WalkInputMode(true);
}

void AShipGameMode::LeaveStreet()
{
	SetWalkerActive(false);
	if (PropsActor) PropsActor->Street(FVector::ZeroVector, 0, false);
	if (Car) Car->Destroy();
	Car = nullptr;
	if (StreetWorld) StreetWorld->ClearStreetCollision();
	StreetWorld = nullptr;
	WalkPrompt.Reset();
	WeatherNoteLeft = 0;
	WalkInputMode(false);
	Camera->GetCameraComponent()->SetFieldOfView(85);
	bSnap = true;
}

void AShipGameMode::StreetInput(APlayerController* PC, float Dt)
{
	const auto Hit = [PC](FKey K) { return PC->WasInputKeyJustPressed(K); };
	const auto Down = [PC](FKey K) { return PC->IsInputKeyDown(K); };
	const auto Axis = [PC](FKey K) {
		const double A = PC->GetInputAnalogKeyState(K);
		return FMath::Abs(A) < .12 ? 0. : A;
	};
	CarLook = CarTilt = 0;
	if (Hit(EKeys::Escape)) { ShowMenu(true); return; }
	if (Hit(EKeys::Tab) || Hit(EKeys::Gamepad_RightThumbstick)) { LeaveStreet(); return; }
	if (Hit(EKeys::R)) { GoAshore(); return; }
	if (Hit(EKeys::H)) bHelp = !bHelp;
	if (Hit(EKeys::O)) Session.NextHour();
	StreetWorld->StreetCollision(bOnFoot ? Walker->Feet() : Car->GetActorLocation());
	if (Hit(EKeys::F) || Hit(EKeys::Gamepad_FaceButton_Left))
	{
		if (bOnFoot)
		{
			if (!Car->NearDoor(Walker->Feet()) || !Walker->GetCharacterMovement()->IsMovingOnGround())
			{
				Say(TEXT("Stand beside either door to get in"), 2);
				return;
			}
			Car->SeatDriver(Walker->GetMesh()->GetSkeletalMeshAsset());
			SetWalkerActive(false);
			WalkPrompt.Reset();
			WeatherNoteLeft = 0;
			bSnap = true;
			Car->CameraIndex = 0;
		}
		else
		{
			FVector Exit;
			if (std::hypot(Car->Motion.speed, Car->Motion.lateral) > 1)
				Say(TEXT("Stop the car before getting out"), 2);
			else if (!Car->ExitPoint(Exit)) Say(TEXT("Both doors are blocked"), 2);
			else
			{
				Car->SeatDriver(nullptr);
				Car->CameraIndex = 0;
				Car->Motion = {};
				Car->Drive(.01, 0, 0, false);
				Car->Lamps(false, false);
				WalkYaw = (Car->GetActorLocation() - Exit).Rotation().Yaw;
				WalkPitch = -14;
				bFirstPerson = false;
				Camera->GetCameraComponent()->SetFieldOfView(85);
				SetWalkerActive(true);
				Walker->PlaceAt(Exit, WalkYaw);
				Walker->SetFirstPerson(false);
				WeatherNoteLeft = 0;
			}
		}
	}
	if (bOnFoot)
	{
		ReadWalkInput(PC, Dt);
		return;
	}
	if (Hit(EKeys::V) || Hit(EKeys::Gamepad_FaceButton_Top))
	{
		Car->CameraIndex = (Car->CameraIndex+1) % AShipCar::ViewCount;
		bSnap = true;
	}
	float MX = 0, MY = 0;
	if (ShotDir.IsEmpty()) PC->GetInputMouseDelta(MX, MY);
	CarLook = MX * .85 + PadSwipe.X * .2 + Axis(EKeys::Gamepad_RightX)*Dt*130;
	CarTilt = MY * .65 + PadSwipe.Y * .15 + Axis(EKeys::Gamepad_RightY)*Dt*70;
	const double Pedal = (Down(EKeys::W) || Down(EKeys::Up)) - (Down(EKeys::S) || Down(EKeys::Down))
		+ Axis(EKeys::Gamepad_RightTriggerAxis) - Axis(EKeys::Gamepad_LeftTriggerAxis);
	const double Wheel = (Down(EKeys::D) || Down(EKeys::Right)) - (Down(EKeys::A) || Down(EKeys::Left)) + Axis(EKeys::Gamepad_LeftX);
	Car->Drive(Dt, FMath::Clamp(Pedal, -1., 1.), FMath::Clamp(Wheel, -1., 1.), Down(EKeys::SpaceBar) || Down(EKeys::Gamepad_FaceButton_Bottom));
	Car->Lamps(true, Session.Night > .12, WeatherActor ? WeatherActor->ExposureStops() : 0);
}

// -ShipDriveTest -ShipShots=...  Exercise the actual input path, including
// the transition from the boat, held keys and the return to the boat.
void AShipGameMode::DriveTest()
{
	struct FStep { double Time; FKey Key; const TCHAR* Photo = nullptr; bool Hold = false; bool Release = false; };
	static const FStep Steps[] = {
		{.7,EKeys::V}, {1.1,EKeys::V}, {1.5,EKeys::V},
		{2.4,EKeys::V}, {3.1,EKeys::V,TEXT("first.png")},
		{4,EKeys::W,TEXT("street.png"),true}, {6.2,EKeys::W,nullptr,false,true},
		{6.6,EKeys::F,TEXT("door.png")}, {6.85,EKeys::Invalid}, {7.23,EKeys::Invalid,TEXT("driver.png")},
		{7.6,EKeys::W,TEXT("chase.png"),true},
		{8.3,EKeys::V,TEXT("moving.png")}, {8.8,EKeys::Invalid,TEXT("cockpit.png")},
		{9.6,EKeys::V,TEXT("speed.png")}, {10.1,EKeys::V,TEXT("hood.png")},
		{10.6,EKeys::W,TEXT("wide.png"),false,true}, {10.8,EKeys::SpaceBar,nullptr,true},
		{11,EKeys::V}, {11.5,EKeys::V}, {14.25,EKeys::D,nullptr,true},
		{14.75,EKeys::D,TEXT("steer.png"),false,true}, {15,EKeys::SpaceBar,nullptr,false,true}, {15.3,EKeys::F},
		{16.2,EKeys::Tab,TEXT("exit.png")}, {17.4,EKeys::Invalid,TEXT("boat.png")}
	};
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	// With -ShipDrive the launcher has already put us on the street.
	if (ShotStep == 0 && Car) ShotStep = 3;
	if (ShotStep >= UE_ARRAY_COUNT(Steps))
	{
		if (ShotTime > 19) FPlatformMisc::RequestExit(false);
		return;
	}
	const FStep& S = Steps[ShotStep];
	if (ShotTime < S.Time) return;
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM drive test %.2f car %d foot %d view %d speed %.2f position %s feet %s | %s"),
		ShotTime, Car != nullptr, bOnFoot, Car ? Car->CameraIndex : -1, Car ? Car->Motion.speed : 0.,
		Car ? *Car->GetActorLocation().ToString() : TEXT("-"), *Walker->Feet().ToString(), *WalkPrompt);
	if (Car && S.Time == 6.85) Car->View(Camera, 0, 126, 7, true);
	if (S.Time == 7.23) bSnap = true;
	if (S.Photo) FScreenshotRequest::RequestScreenshot(FPaths::Combine(ShotDir, S.Photo), true, false);
	if (S.Key.IsValid())
	{
		PC->InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), S.Key, S.Release ? IE_Released : IE_Pressed, FPlatformTime::Cycles64()));
		if (!S.Hold && !S.Release) ShotHeld = S.Key;
	}
	ShotStep++;
}
