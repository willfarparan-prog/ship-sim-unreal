#include "ShipCar.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"

AShipCar::AShipCar()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	UBoxComponent* Hull = CreateDefaultSubobject<UBoxComponent>(TEXT("Hull"));
	Hull->SetupAttachment(RootComponent);
	Hull->SetRelativeLocation(FVector(0, 0, 61));
	Hull->SetBoxExtent(FVector(224, 98, 55));
	Hull->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Hull->SetCollisionResponseToAllChannels(ECR_Ignore);
	Hull->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Hull->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cayo"));
	Body->SetupAttachment(RootComponent);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SteeringWheel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SteeringWheel"));
	SteeringWheel->SetupAttachment(Body);
	SteeringWheel->SetRelativeLocation(FVector(28.5, -37.4, 62.7));
	SteeringWheel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CabinLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("DashLight"));
	CabinLight->SetupAttachment(Body);
	CabinLight->SetRelativeLocation(FVector(-2, -29, 92));
	CabinLight->SetIntensityUnits(ELightUnits::Candelas);
	CabinLight->SetAttenuationRadius(96);
	CabinLight->SetSourceRadius(12);
	CabinLight->SetCastShadows(false);
	CabinLight->SetVisibility(false);
	for (int32 I = 0; I < 4; I++)
	{
		auto* Tire = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Wheel%d"), I));
		Tire->SetupAttachment(RootComponent);
		Tire->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Tire->SetRelativeLocation(FVector(I < 2 ? ss::Car::Wheelbase * 50 : -ss::Car::Wheelbase * 50, I % 2 ? 83 : -83, 35));
		Wheels.Add(Tire);
	}
	for (int32 I = 0; I < 2; I++)
	{
		auto* Beam = CreateDefaultSubobject<USpotLightComponent>(I ? TEXT("Right") : TEXT("Left"));
		Beam->SetupAttachment(Body);
		Beam->SetRelativeLocationAndRotation(FVector(221, I ? 67 : -67, 54), FRotator(-5, I ? 4 : -4, 0));
		Beam->SetCastShadows(false);
		Beam->SetInnerConeAngle(7);
		Beam->SetOuterConeAngle(24);
		Beam->SetAttenuationRadius(4800);
		Beam->SetIntensityUnits(ELightUnits::Candelas);
		// ShipSim's sun is 9 lux at noon. Scale the lamps to this exposure.
		Beam->SetIntensity(86);
		Beam->SetLightColor(FLinearColor(.82f, .92f, 1));
		Beam->SetVisibility(false);
		Beams.Add(Beam);
	}
	TailSpill = CreateDefaultSubobject<UPointLightComponent>(TEXT("BrakeGlow"));
	TailSpill->SetupAttachment(Body);
	TailSpill->SetRelativeLocation(FVector(-251, 0, 58));
	TailSpill->SetCastShadows(false);
	TailSpill->SetSourceRadius(24);
	TailSpill->SetSourceLength(112);
	TailSpill->SetAttenuationRadius(270);
	TailSpill->SetLightColor(FLinearColor(1,.012f,.006f));
	TailSpill->SetIntensityUnits(ELightUnits::Candelas);
	TailSpill->SetIntensity(1.8f);
	TailSpill->SetVisibility(false);
}

bool AShipCar::Park()
{
	if (!Body->GetStaticMesh())
	{
		auto* Shell = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Cars/Cayo/SM_Cayo/StaticMeshes/SM_Cayo.SM_Cayo"));
		auto* Rim = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Cars/CayoWheel/SM_CayoWheel/StaticMeshes/SM_CayoWheel.SM_CayoWheel"));
		auto* Steering = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Cars/CayoSteering/SM_CayoSteering/StaticMeshes/SM_CayoSteering.SM_CayoSteering"));
		if (!Shell || !Rim || !Steering) return false;
		Body->SetStaticMesh(Shell);
		SteeringWheel->SetStaticMesh(Steering);
		for (auto& Tire : Wheels) Tire->SetStaticMesh(Rim);
		Clear = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Clear.M_Clear"));
		for (int32 I = 0; I < Body->GetNumMaterials(); ++I)
		{
			UMaterialInterface* Mat = Body->GetMaterial(I);
			if (!Mat) continue;
			const FString Name = Mat->GetName();
			if (Name == TEXT("Stop")) BrakeLights = Body->CreateDynamicMaterialInstance(I);
			if (Name == TEXT("SolarGlass")) { Windows = Mat; WindowSlot = I; }
			if (Name == TEXT("DriverDisplay"))
			{
				auto* Screen = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Screen.M_Screen"));
				if (!Screen) continue;
				Display = UKismetRenderingLibrary::CreateRenderTarget2D(this, 900, 360, RTF_RGBA16f, FLinearColor::Black, false);
				if (!Display) continue;
				Instruments = Body->CreateDynamicMaterialInstance(I, Screen);
				Instruments->SetTextureParameterValue(TEXT("Face"), Display);
			}
		}
	}
	SeatDriver(nullptr);
	Motion = {};
	CameraIndex = 0;
	Pose();
	Lamps(false, false);
	return true;
}

void AShipCar::Lamps(bool bOn, bool bNight, double ExposureStops)
{
	const bool bDriverView = bOn && CameraIndex == Cockpit;
	if (bInside != bDriverView)
	{
		bInside = bDriverView;
		if (Driver) Driver->SetHiddenInGame(bInside);
		if (Windows && Clear) Body->SetMaterial(WindowSlot, bInside ? Clear.Get() : Windows.Get());
	}
	CabinLight->SetVisibility(bOn);
	const double Gain = FMath::Pow(2., -ExposureStops);
	if (bOn) CabinLight->SetIntensity((bNight ? .045 : .24) * Gain);
	if (Instruments)
	{
		Instruments->SetScalarParameterValue(TEXT("Brightness"), bOn ? (bNight ? 1.2f : 2.3f) : 0.f);
		Instruments->SetScalarParameterValue(TEXT("Gain"), Gain);
		if (bOn) DrawInstruments();
	}
	for (auto& Beam : Beams) Beam->SetVisibility(bOn && bNight);
	TailSpill->SetVisibility(bOn && Motion.braking);
	if (BrakeLights) BrakeLights->SetScalarParameterValue(TEXT("EmissiveStrength"), bOn && Motion.braking ? 32 : 3);
}

bool AShipCar::Ground(FVector& At) const
{
	FHitResult Hit;
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(CarGround), false, this);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0,0,51), At - FVector(0,0,73), ECC_Vehicle, Query)
		|| Hit.ImpactNormal.Z < .72 || Hit.ImpactPoint.Z < 80) return false;
	At.Z = Hit.ImpactPoint.Z;
	return true;
}

bool AShipCar::NearDoor(const FVector& Feet) const
{
	const FVector P = GetActorTransform().InverseTransformPosition(Feet);
	return FMath::Abs(P.X) < 170 && FMath::Abs(P.Y) < 238 && FMath::Abs(P.Z) < 65;
}

bool AShipCar::ExitPoint(FVector& Out) const
{
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(CarExit), false, this);
	for (double Side : {-162., 162.})
	{
		Out = GetActorTransform().TransformPosition(FVector(0, Side, 0));
		if (Ground(Out) && !GetWorld()->OverlapBlockingTestByChannel(Out + FVector(0,0,94), FQuat::Identity,
			ECC_Pawn, FCollisionShape::MakeCapsule(34, 91), Query)) return true;
	}
	return false;
}

void AShipCar::Drive(double Dt, double Pedal, double Wheel, bool Handbrake)
{
	Dt = FMath::Min(Dt, .15);
	const int32 Steps = FMath::Max(1, FMath::CeilToInt(Dt * 90));
	const double H = Dt / Steps;
	if (H <= 0) return;
	FVector P = GetActorLocation();
	FRotator R = GetActorRotation();
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(CarSweep), false, this);
	for (int32 I = 0; I < Steps; I++)
	{
		Motion.Step(H, Pedal, Wheel, Handbrake);
		const double Yaw = R.Yaw + FMath::RadiansToDegrees(Motion.yawRate * H);
		const FRotator Heading(0, Yaw, 0);
		FVector Next = P + Heading.RotateVector(FVector(Motion.speed, Motion.lateral, 0)) * (H * 100);
		// Fit the chassis to the four tyre contacts, including ramps and kerbs.
		double Z[4];
		bool bSupported = true;
		for (int32 J = 0; J < 4; ++J)
		{
			FVector Contact = Next + Heading.RotateVector(FVector(J < 2 ? ss::Car::Wheelbase * 50 : -ss::Car::Wheelbase * 50, J%2 ? 83 : -83, 0));
			if (!Ground(Contact)) { bSupported = false; break; }
			Z[J] = Contact.Z;
		}
		FHitResult Hit;
		const FVector Lift(0,0,77);
		if (!bSupported || GetWorld()->SweepSingleByChannel(Hit, P+Lift, Next+Lift, Heading.Quaternion(), ECC_Vehicle,
			FCollisionShape::MakeBox(FVector(222, 96, 39)), Query))
		{
			Motion.speed = Motion.lateral = Motion.yawRate = 0;
			break;
		}
		Next.Z = (Z[0]+Z[1]+Z[2]+Z[3]) * .25;
		P = Next;
		R = FRotator(FMath::RadiansToDegrees(FMath::Atan2(Z[0]+Z[1]-Z[2]-Z[3], 200 * ss::Car::Wheelbase)), Yaw,
			FMath::RadiansToDegrees(FMath::Atan2(Z[0]+Z[2]-Z[1]-Z[3], 332.0)));
	}
	SetActorLocationAndRotation(P, R);
	Pose();
}

void AShipCar::Pose()
{
	// Rotate around the tilted steering column. Limit animation travel for the flat-bottom rim.
	const double Angle = 34. * std::tanh(Motion.steer * 15.);
	SteeringWheel->SetRelativeRotation(FRotator(-14, 0, Angle));
	Body->SetRelativeRotation(FRotator(FMath::RadiansToDegrees(Motion.pitch), 0, FMath::RadiansToDegrees(Motion.roll)));
	for (int32 I = 0; I < 4; I++)
	{
		const double Turn = FMath::RadiansToDegrees(I < 2 ? Motion.steer : Motion.rearSteer);
		Wheels[I]->SetRelativeRotation(FRotator(FMath::RadiansToDegrees(Motion.spin) * (I%2 ? 1 : -1), Turn + (I%2 ? 180 : 0), 0));
	}
}

void AShipCar::View(ACameraActor* Camera, double Dt, double Look, double Tilt, bool Snap)
{
	const FRotator R = GetActorRotation();
	const double V = FMath::Abs(Motion.speed);
	if (Snap) { ViewYaw = R.Yaw; Orbit = Elevation = Recenter = 0; }
	ViewYaw += FRotator::NormalizeAxis(R.Yaw - ViewYaw) * (1 - FMath::Exp(-8*Dt));
	if (FMath::Abs(Look) + FMath::Abs(Tilt) > .01) Recenter = 1.2;
	Orbit = FRotator::NormalizeAxis(Orbit + Look);
	Elevation = FMath::Clamp(Elevation + Tilt, -42., 11.);
	if ((Recenter -= Dt) <= 0 && V > 1)
	{
		Orbit *= FMath::Exp(-4*Dt);
		Elevation *= FMath::Exp(-4*Dt);
	}
	FVector Eye;
	FRotator ViewRotation;
	if (CameraIndex == Cockpit)
	{
		Orbit = FMath::Clamp(Orbit, -82., 82.);
		Elevation = FMath::Clamp(Elevation, -24., 19.);
		const FTransform& Cabin = Body->GetComponentTransform();
		Eye = Cabin.TransformPosition(FVector(-24.4, -37.4, 96.1));
		ViewRotation = Cabin.TransformRotation(FRotator(-13.5 + Elevation, Orbit, 0).Quaternion()).Rotator();
	}
	else if (CameraIndex == Hood)
	{
		Eye = GetActorTransform().TransformPosition(FVector(88, -33, 107));
		ViewRotation = FRotator(R.Pitch-7, R.Yaw, R.Roll * .55);
	}
	else
	{
		const bool Far = CameraIndex == HighChase;
		ViewRotation = FRotator((Far ? -19 : -12) + Elevation + R.Pitch*.6, ViewYaw + Orbit, 0);
		const FVector Pivot = GetActorLocation() + FVector(0,0,Far ? 147 : 107);
		Eye = Pivot - ViewRotation.Vector() * ((Far ? 1040 : 695) + FMath::Min(95., V*2));
		FHitResult Hit;
		if (GetWorld()->SweepSingleByChannel(Hit, Pivot, Eye, FQuat::Identity, ECC_Camera,
			FCollisionShape::MakeSphere(18), FCollisionQueryParams(SCENE_QUERY_STAT(CarCamera), false, this))) Eye = Hit.Location;
	}
	Camera->SetActorLocationAndRotation(Eye, ViewRotation);
	Camera->GetCameraComponent()->SetFieldOfView(CameraIndex == Cockpit ? 93 : (CameraIndex == Hood ? 86 : 74) + FMath::Min(12., V*.32));
}

// The on-foot skin uses Manny's bone names. Pose a separate copy inside
// the car so exiting never leaves the walking animation in a seated pose.
void AShipCar::SeatDriver(USkeletalMesh* Mesh)
{
	if (!Mesh)
	{
		if (Driver) Driver->SetVisibility(false);
		return;
	}
	if (Driver) { Driver->SetVisibility(true); return; }
	Driver = NewObject<UPoseableMeshComponent>(this, NAME_None, RF_Transient);
	Driver->SetupAttachment(Body);
	Driver->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Driver->SetSkinnedAssetAndUpdate(Mesh);
	const FTransform Seat(FRotator(0,-90,0), FVector(-19,-38.6,-56), FVector(.92));
	Driver->SetRelativeTransform(Seat);
	Driver->RegisterComponent();

	const FReferenceSkeleton& Rig = Mesh->GetRefSkeleton();
	const auto& Local = Rig.GetRefBonePose();
	if (Local.Num() != Driver->BoneSpaceTransforms.Num()) { Driver->SetVisibility(false); return; }
	TArray<FTransform> Pose = Local;
	for (int32 I = 1; I < Pose.Num(); ++I)
		Pose[I] = Local[I] * Pose[Rig.GetParentIndex(I)];

	// Two-bone reach. Bend the knees up towards the dash and elbows down
	// beside the ribs. Keep the original upper and lower segment lengths.
	const auto Reach = [&](FName First, FName Joint, FName Tip, FVector Goal, FVector Bend) {
		const int32 A = Rig.FindBoneIndex(First), B = Rig.FindBoneIndex(Joint), C = Rig.FindBoneIndex(Tip);
		if (A < 0 || B < 0 || C < 0) return;
		const FVector Start = Pose[A].GetLocation();
		const FVector Delta = Seat.InverseTransformPosition(Goal) - Start;
		const FVector Along = Delta.GetSafeNormal();
		const FVector Up = FVector::VectorPlaneProject(Seat.InverseTransformVectorNoScale(Bend), Along).GetSafeNormal();
		const double L1 = Local[B].GetLocation().Size(), L2 = Local[C].GetLocation().Size();
		const double D = FMath::Clamp(Delta.Size(), FMath::Abs(L1-L2)+.01, L1+L2-.01);
		const double X = (L1*L1 - L2*L2 + D*D) / (2*D);
		const FVector Mid = Along*X + Up*FMath::Sqrt(FMath::Max(0., L1*L1-X*X));
		const auto Aim = [&](int32 Bone, int32 Child, FVector Direction) {
			const FVector Old = Pose[Child].GetLocation() - Pose[Bone].GetLocation();
			const FQuat Desired = FQuat::FindBetweenVectors(Old, Direction) * Pose[Bone].GetRotation();
			Driver->BoneSpaceTransforms[Bone].SetRotation(Pose[Rig.GetParentIndex(Bone)].GetRotation().Inverse() * Desired);
			Pose[Bone].SetRotation(Desired);
		};
		Aim(A, B, Mid);
		Aim(B, C, Along*D - Mid);
	};
	Reach(TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l"), FVector(42,-51,22), FVector(0,0,1));
	Reach(TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r"), FVector(42,-26,22), FVector(0,0,1));
	Reach(TEXT("upperarm_l"), TEXT("lowerarm_l"), TEXT("hand_l"), FVector(22,-54,63), FVector(0,-.28,-1));
	Reach(TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hand_r"), FVector(22,-21,63), FVector(0,.28,-1));
	Driver->MarkRefreshTransformDirty();
}
