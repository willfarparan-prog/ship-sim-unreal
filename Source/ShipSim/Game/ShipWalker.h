// You on foot: walk the decks, jump between boats, take the helm again.
//
// An Unreal character standing on the boats' own meshes (complex collision),
// so it rides whatever it stands on: the character movement follows a moving
// floor, and keeps the boat's speed when it jumps off. The motion is Epic's
// motion-captured mannequin clips (Tools/walker/install.sh copies them out of
// the engine), driven by the mannequin's own animation blueprint; a rigged
// character of your own on the same skeleton replaces the mannequin's mesh
// (Tools/walker/rig.py).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

#include "ShipWalker.generated.h"

class AShipGameMode;

/** Unreal's character movement, told how a boat's deck really moves: leaving it
 *  you keep the speed of the very spot you left (her turning included), and
 *  landing on one your speed is taken relative to it, not slid along her deck. */
UCLASS()
class UShipWalkerMovement : public UCharacterMovementComponent
{
	GENERATED_BODY()

public:
	virtual FVector GetImpartedMovementBaseVelocity() const override;
	virtual void SetPostLandedPhysics(const FHitResult& Hit) override;
	/** Step down a little (a sill, a step, a low deckhouse) but don't stroll off a
	 *  drop of more than kDrop: over the side, or off the bridge wing. Jump to go anyway. */
	virtual bool CanWalkOffLedges() const override;
	static constexpr float kDrop = 160.f;
	/** The sea's surface under you, cm (the game mode sets it): a hull below it is no floor. */
	double WaterZ = -1e9;
	/** How fast you came down on the last landing, against what you landed on, cm/s. */
	double LandSpeed = 0;
	bool bLanded = false;
};

UCLASS()
class AShipWalker : public ACharacter
{
	GENERATED_BODY()

public:
	AShipWalker(const FObjectInitializer& Init);
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Runs after the game mode has moved the boats (so the floor is where it will be drawn). */
	void Follow(AShipGameMode* Game);

	/** Walk this way (world, length up to 1); bRun for the faster gait. */
	void Steer(const FVector& Want, bool bRun);

	/** Stand here, still, facing Yaw (degrees); on a boat, moving with her deck (else at 35 m/s she leaves you behind). */
	void PlaceAt(const FVector& Feet, float Yaw, const class AShipBoat* On = nullptr);

	/** The boat underfoot, or null (in the air, or on anything else). */
	class AShipBoat* Boat() const;

	/** Where the feet are (the bottom of the capsule), cm. */
	FVector Feet() const;
	/** Eye height above the feet, cm. */
	static constexpr float kEye = 165.f;

	/** True once the mannequin (or your own character) is loaded. */
	bool bHasBody = false;
	/** Your own character (Content/Characters/Jason) rather than the mannequin. */
	bool bOwnBody = false;

	/** Somewhere to stand here (feet, cm): within kDrop below, flat enough, clear of the water. */
	bool FloorAt(const FVector& At) const;
	/** Deck all round, a stride out: a safe place to come back to from the water. */
	bool ClearOfEdges() const;
	/** How far short of an unrailed edge you stop, cm. */
	static constexpr float kEdge = 70.f;

	/** Hide the body for the first-person view (its shadow stays). */
	void SetFirstPerson(bool bFirst);

	/** Knocked down or winded: the keys do nothing until this runs out, s. */
	double Stunned = 0;
	/** What the deck's motion does to you now (sideways, in g), for the tests. */
	double Lurch = 0;
	/** Something to tell you ("Thrown off your feet"), taken by the game mode. */
	FString Shout;

private:
	/** The deck's pull on you: shoves in a hard turn, lifts you off a falling deck. */
	void FeelTheDeck(float Dt);

	TWeakObjectPtr<AShipGameMode> GameMode;
	TWeakObjectPtr<class AShipBoat> DeckBoat;
	FVector DeckVel = FVector::ZeroVector, DeckAcc = FVector::ZeroVector;
	bool bDeckVel = false;
	double ThrowWait = 0;
	double Throwing = 0;  // how long the deck has pulled hard enough to throw you, s
	bool bRunning = false;
	bool bWalking = false;  // you are moving him (else he braces, holding on to what's near)
};
