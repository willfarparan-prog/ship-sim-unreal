#include "ShipWalker.h"

#include "ShipBoat.h"
#include "ShipGameMode.h"

#include "Animation/AnimInstance.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"

namespace
{
	// An average man: 1.8 m, shoulders about 45 cm across.
	constexpr float kRadius = 30.f, kHalfHeight = 90.f;
	// Gaits, cm/s. The mannequin's clips are a fast walk (3 m/s) and a run
	// (6 m/s); Tools/unreal/setup.py (step "walker") slows them in the blend
	// space to these, so the feet still keep step with the ground.
	constexpr float kWalk = 180.f, kRun = 450.f;
}

AShipWalker::AShipWalker()
{
	PrimaryActorTick.bCanEverTick = true;
	// The camera follows after the move (Tick calls the game mode back).
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	AutoPossessPlayer = EAutoReceiveInput::Disabled;
	AutoPossessAI = EAutoPossessAI::Disabled;
	AIControllerClass = nullptr;

	GetCapsuleComponent()->InitCapsuleSize(kRadius, kHalfHeight);
	GetCapsuleComponent()->SetCollisionProfileName(TEXT("Pawn"));
	bUseControllerRotationYaw = false;
	bUseControllerRotationPitch = false;
	bUseControllerRotationRoll = false;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	// Nobody possesses this pawn: the game mode reads the keys and steers it.
	Move->bRunPhysicsWithNoController = true;
	Move->bOrientRotationToMovement = true;
	Move->RotationRate = FRotator(0, 540, 0);
	Move->MaxWalkSpeed = kWalk;
	Move->MaxAcceleration = 1100;
	Move->BrakingDecelerationWalking = 1400;
	Move->GroundFriction = 8;
	// A standing jump of about 0.7 m: a little more than most people manage, to
	// get across a gap between boats.
	Move->JumpZVelocity = 380;
	Move->AirControl = 0.25f;
	Move->GravityScale = 1;
	// Decks pitch and roll, and there are door sills and steps.
	Move->SetWalkableFloorAngle(50);
	Move->MaxStepHeight = 40;
	Move->PerchRadiusThreshold = 8;
	// Ride the deck: follow it as it heaves, rolls and turns, and leave it with its speed.
	Move->bIgnoreBaseRotation = false;
	Move->bImpartBaseVelocityX = Move->bImpartBaseVelocityY = Move->bImpartBaseVelocityZ = true;
	Move->bImpartBaseAngularVelocity = true;
	Move->bUseSeparateBrakingFriction = false;
	Move->bCanWalkOffLedges = true;
	Move->NavAgentProps.bCanCrouch = false;

	USkeletalMeshComponent* Body = GetMesh();
	Body->SetRelativeLocationAndRotation(FVector(0, 0, -kHalfHeight), FRotator(0, -90, 0));  // the mannequin faces +Y
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Body->bCastHiddenShadow = true;
}

void AShipWalker::BeginPlay()
{
	Super::BeginPlay();
	USkeletalMeshComponent* Body = GetMesh();
	// Your own character if it has been rigged and brought in, else Manny.
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Jason/SKM_Jason.SKM_Jason"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	bOwnBody = Mesh != nullptr;
	if (!Mesh) Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	UClass* Anim = LoadClass<UAnimInstance>(nullptr, TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed.ABP_Unarmed_C"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (Mesh)
	{
		Body->SetSkeletalMesh(Mesh);
		if (Anim) Body->SetAnimInstanceClass(Anim);
		bHasBody = true;
	}
	else UE_LOG(LogTemp, Warning, TEXT("SHIPSIM walker: no mannequin (run Tools/walker/install.sh)"));
}

void AShipWalker::Follow(AShipGameMode* Game)
{
	GameMode = Game;
	// After the boats are put where the sim says, before anything is drawn.
	GetCharacterMovement()->AddTickPrerequisiteActor(Game);
	AddTickPrerequisiteActor(Game);
}

void AShipWalker::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (AShipGameMode* Game = GameMode.Get()) Game->WalkerMoved(DeltaSeconds);
}

void AShipWalker::Steer(const FVector& Want, bool bRun)
{
	bRunning = bRun;
	GetCharacterMovement()->MaxWalkSpeed = bRun ? kRun : kWalk;
	if (!Want.IsNearlyZero()) AddMovementInput(Want.GetClampedToMaxSize(1.0));
}

void AShipWalker::PlaceAt(const FVector& FeetAt, float Yaw)
{
	SetActorLocationAndRotation(FeetAt + FVector(0, 0, kHalfHeight + 2), FRotator(0, Yaw, 0), false, nullptr, ETeleportType::TeleportPhysics);
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->StopMovementImmediately();
	Move->SetMovementMode(MOVE_Falling);  // finds the floor on the next step
}

AShipBoat* AShipWalker::Boat() const
{
	const UPrimitiveComponent* Base = Cast<UPrimitiveComponent>(GetMovementBaseObject());
	return Base ? Cast<AShipBoat>(Base->GetOwner()) : nullptr;
}

FVector AShipWalker::Feet() const
{
	return GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
}

void AShipWalker::SetFirstPerson(bool bFirst)
{
	GetMesh()->SetHiddenInGame(bFirst);
}
