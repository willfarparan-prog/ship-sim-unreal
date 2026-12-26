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
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"

AShipCar::AShipCar()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	UBoxComponent* Hull = CreateDefaultSubobject<UBoxComponent>(TEXT("Hull"));
	Hull->SetupAttachment(RootComponent);
	Hull->SetRelativeLocation(FVector(0, 0, 64));
	Hull->SetBoxExtent(FVector(224, 98, 57));
	Hull->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Hull->SetCollisionResponseToAllChannels(ECR_Ignore);
	Hull->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Hull->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cayo"));
	Body->SetupAttachment(RootComponent);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	for (int32 I = 0; I < 4; I++)
	{
		auto* Tire = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Wheel%d"), I));
		Tire->SetupAttachment(RootComponent);
		Tire->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Tire->SetRelativeLocation(FVector(I < 2 ? 138 : -138, I % 2 ? 83 : -83, 35));
		Wheels.Add(Tire);
	}
	for (int32 I = 0; I < 2; I++)
	{
		auto* Beam = CreateDefaultSubobject<USpotLightComponent>(I ? TEXT("Right") : TEXT("Left"));
		Beam->SetupAttachment(Body);
		Beam->SetRelativeLocationAndRotation(FVector(234, I ? 56 : -56, 56), FRotator(-5, I ? 4 : -4, 0));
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
		if (!Shell || !Rim) return false;
		Body->SetStaticMesh(Shell);
		for (auto& Tire : Wheels) Tire->SetStaticMesh(Rim);
		for (int32 I = 0; I < Body->GetNumMaterials(); ++I)
			if (Body->GetMaterial(I) && Body->GetMaterial(I)->GetName() == TEXT("Stop"))
				BrakeLights = Body->CreateDynamicMaterialInstance(I);
	}
	SeatDriver(nullptr);
	Motion = {};
	CameraIndex = 0;
	Pose();
	Lamps(false, false);
	return true;
}

void AShipCar::Lamps(bool bOn, bool bNight)
{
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
			FVector Contact = Next + Heading.RotateVector(FVector(J < 2 ? 138 : -138, J%2 ? 83 : -83, 0));
			if (!Ground(Contact)) { bSupported = false; break; }
			Z[J] = Contact.Z;
		}
		FHitResult Hit;
		const FVector Lift(0,0,83);
		if (!bSupported || GetWorld()->SweepSingleByChannel(Hit, P+Lift, Next+Lift, Heading.Quaternion(), ECC_Vehicle,
			FCollisionShape::MakeBox(FVector(222, 96, 43)), Query))
		{
			Motion.speed = Motion.lateral = Motion.yawRate = 0;
			break;
		}
		Next.Z = (Z[0]+Z[1]+Z[2]+Z[3]) * .25;
		P = Next;
		R = FRotator(FMath::RadiansToDegrees(FMath::Atan2(Z[0]+Z[1]-Z[2]-Z[3], 552.0)), Yaw,
			FMath::RadiansToDegrees(FMath::Atan2(Z[0]+Z[2]-Z[1]-Z[3], 332.0)));
	}
	SetActorLocationAndRotation(P, R);
	Pose();
}

void AShipCar::Pose()
{
	Body->SetRelativeRotation(FRotator(FMath::RadiansToDegrees(Motion.pitch), 0, FMath::RadiansToDegrees(Motion.roll)));
	for (int32 I = 0; I < 4; I++)
	{
		const double Turn = I < 2 ? FMath::RadiansToDegrees(Motion.steer) : 0;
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
	if (CameraIndex == 1)
	{
		Eye = GetActorTransform().TransformPosition(FVector(79, -33, 122));
		ViewRotation = FRotator(R.Pitch-7, R.Yaw, R.Roll * .55);
	}
	else
	{
		const bool Far = CameraIndex == 2;
		ViewRotation = FRotator((Far ? -19 : -12) + Elevation + R.Pitch*.6, ViewYaw + Orbit, 0);
		const FVector Pivot = GetActorLocation() + FVector(0,0,Far ? 155 : 122);
		Eye = Pivot - ViewRotation.Vector() * ((Far ? 1040 : 695) + FMath::Min(95., V*2));
		FHitResult Hit;
		if (GetWorld()->SweepSingleByChannel(Hit, Pivot, Eye, FQuat::Identity, ECC_Camera,
			FCollisionShape::MakeSphere(18), FCollisionQueryParams(SCENE_QUERY_STAT(CarCamera), false, this))) Eye = Hit.Location;
	}
	Camera->SetActorLocationAndRotation(Eye, ViewRotation);
	Camera->GetCameraComponent()->SetFieldOfView((CameraIndex == 1 ? 86 : 74) + FMath::Min(12., V*.32));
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
	const FTransform Seat(FRotator(0,-90,0), FVector(-19,-38.6,-40), FVector(.92));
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
	Reach(TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l"), FVector(42,-51,27), FVector(0,0,1));
	Reach(TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r"), FVector(42,-26,27), FVector(0,0,1));
	Reach(TEXT("upperarm_l"), TEXT("lowerarm_l"), TEXT("hand_l"), FVector(22,-54,80), FVector(0,-.28,-1));
	Reach(TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hand_r"), FVector(22,-21,80), FVector(0,.28,-1));
	Driver->MarkRefreshTransformDirty();
}
