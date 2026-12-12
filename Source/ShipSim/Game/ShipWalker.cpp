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

AShipWalker::AShipWalker(const FObjectInitializer& Init)
	: Super(Init.SetDefaultSubobjectClass<UShipWalkerMovement>(ACharacter::CharacterMovementComponentName))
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
	Stunned = FMath::Max(0.0, Stunned - DeltaSeconds);
	ThrowWait = FMath::Max(0.0, ThrowWait - DeltaSeconds);
	FeelTheDeck(DeltaSeconds);
	UShipWalkerMovement* Move = Cast<UShipWalkerMovement>(GetCharacterMovement());
	if (Move && Move->bLanded)
	{
		Move->bLanded = false;
		// A long drop winds you: about 6 m and more.
		if (Move->LandSpeed > 1100)
		{
			Stunned = FMath::Min(3.0, (Move->LandSpeed - 1100) / 400 + 1);
			Shout = Move->LandSpeed > 1700 ? TEXT("Hard landing! That was a long way down") : TEXT("Hard landing");
		}
	}
	if (AShipGameMode* Game = GameMode.Get()) Game->WalkerMoved(DeltaSeconds);
}

void AShipWalker::Steer(const FVector& Want, bool bRun)
{
	bWalking = !Want.IsNearlyZero() && Stunned <= 0;
	if (Stunned > 0) return;
	// Short of an edge with nothing to stop you (no rail, no bulwark): stop a stride
	// back, as you would, rather than step to the lip where the next roll tips you
	// off. Along the edge, or back from it, is fine. Jump to go over anyway.
	FVector Go = Want.GetClampedToMaxSize(1.0);
	if (!Go.IsNearlyZero() && GetCharacterMovement()->IsMovingOnGround())
	{
		const FVector Dir = Go.GetSafeNormal2D();
		if (!FloorAt(Feet() + Dir * kEdge))
		{
			// Keep what runs along the edge: try the two halves of the way you asked.
			const FVector Side(-Dir.Y, Dir.X, 0);
			const double Along = FVector::DotProduct(Go, Side);
			Go = FloorAt(Feet() + Side * FMath::Sign(Along) * kEdge) ? Side * Along : FVector::ZeroVector;
		}
	}
	if (!Go.IsNearlyZero()) AddMovementInput(Go);
	bRunning = bRun;
	GetCharacterMovement()->MaxWalkSpeed = bRun ? kRun : kWalk;
}

void AShipWalker::PlaceAt(const FVector& FeetAt, float Yaw, const AShipBoat* On)
{
	SetActorLocationAndRotation(FeetAt + FVector(0, 0, kHalfHeight + 2), FRotator(0, Yaw, 0), false, nullptr, ETeleportType::TeleportPhysics);
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->StopMovementImmediately();
	Move->SetMovementMode(MOVE_Falling);  // finds the floor on the next step
	// Set after: going into the fall adds the speed of whatever you last stood on.
	Move->Velocity = On ? On->PointVelocity(FeetAt) : FVector::ZeroVector;
	bDeckVel = false;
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

void AShipWalker::FeelTheDeck(float Dt)
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	AShipBoat* Under = Boat();
	if (!Under || !Move->IsMovingOnGround() || Dt <= 0)
	{
		bDeckVel = false;
		DeckAcc = FVector::ZeroVector;
		Lurch = 0;
		return;
	}
	// How the spot you stand on is speeding up, smoothed over about a tenth of a
	// second (the time your legs take to feel it).
	const FVector V = Under->PointVelocity(Feet());
	if (bDeckVel && Under == DeckBoat.Get()) DeckAcc += ((V - DeckVel) / Dt - DeckAcc) * FMath::Min(1.0, Dt / 0.12);
	else DeckAcc = FVector::ZeroVector;
	DeckVel = V;
	DeckBoat = Under;
	bDeckVel = true;

	// What you feel standing there: gravity less the deck's acceleration, split
	// into what presses you into her deck and what slides you across it. A boat
	// banking into a turn (as planing boats do) tilts her deck so the two mostly
	// cancel; a deck rolled over in a beam sea tips you downhill.
	constexpr double G = 981;
	const FVector Up = Under->GetActorQuat().GetUpVector();
	// Past about 4 g it is a crash (a spin-out, a slam): you are thrown either way.
	const FVector Felt = FVector(0, 0, -G) - DeckAcc.GetClampedToMaxSize(4 * G);
	const double Press = -FVector::DotProduct(Felt, Up);  // into the deck, cm/s2
	const FVector Across = Felt + Up * Press;
	// The deck falling away faster than you can fall (a fast boat off a crest): your feet leave it.
	if (Press < 0.05 * G)
	{
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM deck dropped away: pressed %.2f g, deck acceleration %.1f %.1f %.1f g"), Press / G, DeckAcc.X / G, DeckAcc.Y / G, DeckAcc.Z / G);
		Move->SetMovementMode(MOVE_Falling);
		bDeckVel = false;
		Lurch = 0;
		return;
	}
	// Past about 0.3 (sideways against into the deck) you stagger downhill or
	// outward, past 0.8 you are thrown. Standing still you brace and hold on to
	// whatever is near (as people on a fast boat do): 0.55 and 1.3.
	Lurch = Across.Size() / FMath::Max(Press, 0.2 * G);
	const double Sway = bWalking ? 0.3 : 0.55, Throw = bWalking ? 0.8 : 1.3;
	const FVector Push = FVector(Across.X, Across.Y, 0).GetSafeNormal();
	// A jolt is ridden out; a pull held for a quarter of a second throws you.
	Throwing = Lurch > Throw ? Throwing + Dt : 0;
	if (Throwing > 0.25 && ThrowWait <= 0)
	{
		Throwing = 0;
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM deck threw him: %.2f (%s), pressed %.2f g, across %.2f g, deck acceleration %.1f %.1f %.1f g"),
			Lurch, bWalking ? TEXT("walking") : TEXT("braced"), Press / G, Across.Size() / G, DeckAcc.X / G, DeckAcc.Y / G, DeckAcc.Z / G);
		LaunchCharacter(Push * (Lurch - 0.5) * 400 + FVector(0, 0, 150), false, false);
		ThrowWait = 1.5;
		Stunned = 1.2;
		Shout = TEXT("Thrown off your feet! Hold on in hard turns");
	}
	// Staggering towards an edge you grab whatever is there instead.
	else if (Lurch > Sway && FloorAt(Feet() + Push * kEdge)) AddMovementInput(Push, FMath::Clamp((Lurch - Sway) / (Throw - Sway), 0.0, 1.0));
}

bool AShipWalker::FloorAt(const FVector& At) const
{
	const UShipWalkerMovement* Move = Cast<UShipWalkerMovement>(GetCharacterMovement());
	if (!Move) return true;
	const FVector From = At + FVector(0, 0, 120);  // above a step or sill (a wall there: no way on)
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ShipFloor), false, this);
	// Something to stand on, clear of the water: not her hull on the way down to the sea
	// (a deep-V bottom is flat enough to walk on, and all but awash).
	return GetWorld()->SweepSingleByChannel(Hit, From, From - FVector(0, 0, 120 + UShipWalkerMovement::kDrop), FQuat::Identity,
			GetCapsuleComponent()->GetCollisionObjectType(), FCollisionShape::MakeSphere(GetCapsuleComponent()->GetScaledCapsuleRadius() * 0.6f), Params)
		&& !Hit.bStartPenetrating && Move->IsWalkable(Hit) && Hit.ImpactPoint.Z > Move->WaterZ + 40;
}

bool AShipWalker::ClearOfEdges() const
{
	const FVector At = Feet();
	for (int32 K = 0; K < 8; K++)
	{
		const double A = K * UE_TWO_PI / 8;
		if (!FloorAt(At + FVector(FMath::Cos(A), FMath::Sin(A), 0) * (kEdge + 30))) return false;
	}
	return true;
}

FVector UShipWalkerMovement::GetImpartedMovementBaseVelocity() const
{
	const UPrimitiveComponent* Base = Cast<UPrimitiveComponent>(GetMovementBaseObject());
	const AShipBoat* Boat = Base ? Cast<AShipBoat>(Base->GetOwner()) : nullptr;
	if (!Boat || !CharacterOwner) return Super::GetImpartedMovementBaseVelocity();
	return Boat->PointVelocity(CharacterOwner->GetActorLocation() - FVector(0, 0, CharacterOwner->GetSimpleCollisionHalfHeight()));
}

bool UShipWalkerMovement::CanWalkOffLedges() const
{
	if (!Super::CanWalkOffLedges() || !CharacterOwner) return false;
	const AShipWalker* Me = Cast<AShipWalker>(CharacterOwner);
	const FVector Ahead = Velocity.GetSafeNormal2D().IsNearlyZero() ? Acceleration.GetSafeNormal2D() : Velocity.GetSafeNormal2D();
	if (!Me || Ahead.IsNearlyZero()) return false;
	return Me->FloorAt(Me->Feet() + Ahead * (CharacterOwner->GetSimpleCollisionRadius() + 25));
}

void UShipWalkerMovement::SetPostLandedPhysics(const FHitResult& Hit)
{
	const AShipBoat* Boat = Hit.GetActor() ? Cast<AShipBoat>(Hit.GetActor()) : nullptr;
	// In the air your speed is over the ground; on her deck it is across her deck.
	if (Boat) Velocity -= Boat->PointVelocity(Hit.ImpactPoint);
	LandSpeed = -Velocity.Z;
	bLanded = true;
	Super::SetPostLandedPhysics(Hit);
}

