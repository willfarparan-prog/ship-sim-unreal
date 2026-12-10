#include "ShipSound.h"

#include "ShipSession.h"

#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/ScopeLock.h"
#include "Sound/SoundGenerator.h"

#include <random>

namespace
{
/** Runs on the audio thread, and touches no Unreal objects. */
class FShipSoundGenerator : public ISoundGenerator
{
public:
	FShipSoundGenerator(std::shared_ptr<ss::SoundSynth> InSynth, std::shared_ptr<FShipSoundTape> InTape)
		: Synth(std::move(InSynth)), Tape(std::move(InTape)) {}

	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override
	{
		Synth->Render(OutAudio, NumSamples);
		FScopeLock Hold(&Tape->Lock);
		if (Tape->bOn) Tape->Samples.Append(OutAudio, NumSamples);
		return NumSamples;
	}

private:
	std::shared_ptr<ss::SoundSynth> Synth;
	std::shared_ptr<FShipSoundTape> Tape;
};

void SaveWav(const FString& Path, const TArray<float>& Samples, int32 Rate)
{
	TArray<uint8> Bytes;
	const auto Text = [&Bytes](const ANSICHAR* Four) { Bytes.Append(reinterpret_cast<const uint8*>(Four), 4); };
	const auto Number = [&Bytes](uint32 Value, int32 Size) {
		for (int32 I = 0; I < Size; I++) Bytes.Add((Value >> (8 * I)) & 0xff);
	};
	const uint32 Data = Samples.Num() * 2;
	Text("RIFF");
	Number(36 + Data, 4);
	Text("WAVE");
	Text("fmt ");
	Number(16, 4);
	Number(1, 2);         // PCM
	Number(1, 2);         // mono
	Number(Rate, 4);
	Number(Rate * 2, 4);  // bytes a second
	Number(2, 2);
	Number(16, 2);
	Text("data");
	Number(Data, 4);
	for (const float S : Samples) Number(static_cast<uint16>(static_cast<int16>(FMath::Clamp(S, -1.f, 1.f) * 32767)), 2);
	FFileHelper::SaveArrayToFile(Bytes, *Path);
}
} // namespace

UShipSynth::UShipSynth(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer), Synth(std::make_shared<ss::SoundSynth>()), Tape(std::make_shared<FShipSoundTape>())
{
	NumChannels = 1;
	bIsUISound = true;
	bAllowSpatialization = false;
}

bool UShipSynth::Init(int32& SampleRate)
{
	NumChannels = 1;
	return true;
}

ISoundGeneratorPtr UShipSynth::CreateSoundGenerator(const FSoundGeneratorInitParams& InParams)
{
	Synth->Init(InParams.SampleRate, 20260);
	Tape->Rate = FMath::RoundToInt(InParams.SampleRate);
	return ISoundGeneratorPtr(new FShipSoundGenerator(Synth, Tape));
}

AShipSound::AShipSound()
{
	Speaker = CreateDefaultSubobject<UShipSynth>(TEXT("Speaker"));
	RootComponent = Speaker;
}

void AShipSound::BeginPlay()
{
	Super::BeginPlay();
	int32 Percent = 75;
	GConfig->GetInt(TEXT("ShipSim"), TEXT("Volume"), Percent, GGameUserSettingsIni);
	Volume = FMath::Clamp(Percent / 100.0, 0.0, 1.0);
	Speaker->Synth->SetVolume(Volume);
	Chatter = std::make_unique<ss::RadioChatter>(
		[Rng = std::mt19937(FPlatformTime::Cycles())]() mutable { return Rng() / 4294967296.0; });
	Speaker->Start();
}

void AShipSound::EndPlay(const EEndPlayReason::Type Reason)
{
	SaveTape();
	Super::EndPlay(Reason);
}

void AShipSound::SaveTape()
{
	if (TapePath.IsEmpty()) return;
	FScopeLock Hold(&Speaker->Tape->Lock);
	SaveWav(TapePath, Speaker->Tape->Samples, Speaker->Tape->Rate);
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM sound: %.1f s written"), Speaker->Tape->Samples.Num() / double(Speaker->Tape->Rate));
	TapePath.Reset();
}

void AShipSound::Record(const FString& Path)
{
	TapePath = Path;
	FScopeLock Hold(&Speaker->Tape->Lock);
	Speaker->Tape->bOn = true;
}

void AShipSound::SetVolume(double InVolume)
{
	Volume = FMath::Clamp(InVolume, 0.0, 1.0);
	Speaker->Synth->SetVolume(Volume);
	GConfig->SetInt(TEXT("ShipSim"), TEXT("Volume"), FMath::RoundToInt(Volume * 100), GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

void AShipSound::Horn(FShipSession& Session, bool bOn)
{
	Speaker->Synth->Horn(bOn, Session.Current().systems.cfg->hornF);
}

void AShipSound::Signal(FShipSession& Session, std::initializer_list<double> Blasts)
{
	Speaker->Synth->Signal(Session.Current().systems.cfg->hornF, ss::BlastsFor(std::vector<double>(Blasts)));
}

void AShipSound::Show(FShipSession& Session, const ss::Vec3& Eye, bool bInside, float Dt)
{
	if (Session.Boats.empty()) return;
	ss::SoundSynth& Synth = *Speaker->Synth;
	FSimBoat& Boat = Session.CurrentBoat();
	const ss::Vessel& V = *Boat.Vessel;
	const ss::SystemsDef& Cfg = *V.systems.cfg;
	Dt = FMath::Min(Dt, 0.1f);
	Time += Dt;

	ss::SoundInput In;
	In.boat = V.def->id;
	In.L = V.def->L;
	In.engines = static_cast<int>(V.systems.engines.size());
	for (int32 I = 0; I < 2 && I < In.engines; I++)
	{
		const ss::Engine& E = V.systems.engines[I];
		In.eng[I] = {E.rpm, E.state == ss::EngineState::Starting};
	}
	In.idleRpm = Cfg.idleRpm;
	In.maxRpm = Cfg.maxRpm;
	In.load = FMath::Abs(V.engine);
	In.speed = V.speed;
	In.vMax = V.vMax;
	In.wetFrac = V.wetFrac;
	In.sog = V.sog;
	In.windRel = std::sqrt(V.windRel.x * V.windRel.x + V.windRel.y * V.windRel.y + V.windRel.z * V.windRel.z);
	In.vy = V.vel.y;
	In.impact = Boat.Impact;
	In.touching = V.shallow.ground.touching;
	ss::Vec3 Pos;
	ss::Quat Q;
	Session.Pose(Boat, Pos, Q);
	In.camDist = std::sqrt(FMath::Square(Eye.x - Pos.x) + FMath::Square(Eye.y - Pos.y) + FMath::Square(Eye.z - Pos.z));
	In.inside = bInside;

	Bursts.clear();
	Director.Update(Dt, Time, In, Targets, Bursts);
	Synth.Set(Targets);
	for (const ss::SoundBurst& Burst : Bursts) Synth.Burst(Burst);

	// The VHF: a beep for a new channel, then whoever is talking on it.
	if (Boat.VhfChannel != TunedTo)
	{
		if (TunedTo >= 0) Synth.Beep();
		TunedTo = Boat.VhfChannel;
	}
	const char* Channel = ss::kVhfChannels[Boat.VhfChannel].name;
	ss::RadioMessage Message;
	if (Chatter->Update(Dt, Channel, Boat.bDualWatch, Message))
	{
		Synth.Radio(Message.seconds, Message.quiet ? 0.5 : 1);
		if (!Message.text.empty())
			Session.AddNote(FString(TEXT("VHF ")) + UTF8_TO_TCHAR(Message.ch.c_str()) + TEXT("  ") + UTF8_TO_TCHAR(Message.text.c_str()), 14);
	}

	// Other ships' whistles. One meant for you comes with a call on 13.
	for (const FShipWhistle& Whistle : Session.Whistles)
	{
		Synth.Whistle(ss::WhistleHz(Whistle.Length), ss::WhistleVolume(Whistle.Away), ss::BlastsFor(Whistle.Blasts));
		if (Whistle.bToYou && FCStringAnsi::Strcmp(Channel, "13") == 0) Synth.Radio(2.5);
	}
	Session.Whistles.Reset();
}
