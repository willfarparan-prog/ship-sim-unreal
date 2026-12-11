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

#include "ShipWalker.generated.h"

class AShipGameMode;

UCLASS()
class AShipWalker : public ACharacter
{
	GENERATED_BODY()

public:
	AShipWalker();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Runs after the game mode has moved the boats (so the floor is where it will be drawn). */
	void Follow(AShipGameMode* Game);

	/** Walk this way (world, length up to 1); bRun for the faster gait. */
	void Steer(const FVector& Want, bool bRun);

	/** Stand here, still, facing Yaw (degrees). */
	void PlaceAt(const FVector& Feet, float Yaw);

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

	/** Hide the body for the first-person view (its shadow stays). */
	void SetFirstPerson(bool bFirst);

private:
	TWeakObjectPtr<AShipGameMode> GameMode;
	bool bRunning = false;
};
