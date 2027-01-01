// The sound: engines, water, wind, bumps, horns and the VHF, synthesised by
// SimCore/SoundSim and played through one Unreal synth component; and under it
// the sea itself, two looping recordings (calm and rough) from the user's
// sound pack, when Tools/seasounds has brought them in.
#pragma once

#include "CoreMinimal.h"
#include "Components/SynthComponent.h"
#include "GameFramework/Actor.h"

#include "SimMath.h"
#include "SoundSim.h"

#include <initializer_list>
#include <memory>

#include "ShipSound.generated.h"

class FShipSession;
namespace ss { struct Car; }

/** Testing (-ShipSoundDump=file.wav): everything that was played. */
struct FShipSoundTape
{
	FCriticalSection Lock;
	TArray<float> Samples;
	int32 Rate = 48000;
	bool bOn = false;
};

UCLASS()
class UShipSynth : public USynthComponent
{
	GENERATED_BODY()

public:
	UShipSynth(const FObjectInitializer& ObjectInitializer);

	// Shared with the audio thread, which outlives neither.
	std::shared_ptr<ss::SoundSynth> Synth;
	std::shared_ptr<FShipSoundTape> Tape;

protected:
	virtual bool Init(int32& SampleRate) override;
	virtual ISoundGeneratorPtr CreateSoundGenerator(const FSoundGeneratorInitParams& InParams) override;
};

UCLASS()
class AShipSound : public AActor
{
	GENERATED_BODY()

public:
	AShipSound();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Every frame, after the sim and the camera. Radio calls go on screen. */
	void Show(FShipSession& Session, const ss::Vec3& Eye, bool bInside, float Dt);
	void Street(FShipSession& Session, const ss::Car* Motion, float Dt);
	/** Your horn, held down or let go. */
	void Horn(FShipSession& Session, bool bOn);
	/** A manoeuvring signal: blast lengths in seconds, a second apart. */
	void Signal(FShipSession& Session, std::initializer_list<double> Blasts);
	/** 0 off .. 1; remembered for next time. */
	void SetVolume(double InVolume);
	double GetVolume() const { return Volume; }
	/** Testing: start keeping what is played, and write it out. */
	void Record(const FString& Path);
	void SaveTape();

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UShipSynth> Speaker;
	/** The sea's recordings: calm, rough. Null without the sound pack. */
	UPROPERTY()
	TObjectPtr<class UAudioComponent> SeaCalm;
	UPROPERTY()
	TObjectPtr<class UAudioComponent> SeaRough;
	double SeaGain[2] = {0, 0};
	double SeaLogged = 0;
	FString MixPath;

	void Sea(FShipSession& Session, const ss::Vec3& Eye, bool bInside, float Dt);

	ss::SoundDirector Director;
	ss::SoundTargets Targets;  // kept: a voice that stops holds its note while fading
	std::unique_ptr<ss::RadioChatter> Chatter;
	std::vector<ss::SoundBurst> Bursts;
	double Time = 0;
	double Volume = 0.75;
	int32 TunedTo = -1;
	FString TapePath;
};
