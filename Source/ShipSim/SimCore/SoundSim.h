// The game's sound, made on the fly with no recordings (the browser's
// audio/sound.js, audio/radio.js and the horn in ui/bridge.js):
//
//   SoundDirector  what each voice should be doing now, from the boat you drive
//                  (engines, water, wind, wave slams, bumps, grounding)
//   RadioChatter   other stations on the VHF channel you are listening to
//   SoundSynth     turns it all into samples: the same oscillators, noise and
//                  filters the browser builds with Web Audio
//
// Plain C++: Tools/parity/sound.sh checks it against the browser.
#pragma once

#include <cstdint>
#include <functional>
#include <mutex>
#include <string>
#include <vector>

namespace ss
{
enum class FilterType { Lowpass, Highpass, Bandpass };

/** What the boat you are driving is doing, as far as ears care. */
struct SoundInput
{
	std::string boat;  // its id: tug, tanker, container, speedboat, yacht
	double L = 30;
	int engines = 0;  // how many she has
	struct Eng { double rpm = 0; bool starting = false; } eng[2];
	double idleRpm = 700, maxRpm = 2000;
	double load = 0;  // |engine order| actually applied, 0..1
	double speed = 0, vMax = 10, wetFrac = 1, sog = 0;
	double windRel = 0;  // apparent wind, m/s
	double vy = 0;       // vertical speed, m/s
	double impact = 0;
	bool touching = false;  // dragging on the bottom
	double camDist = 20;
	bool inside = false;  // the camera is in the wheelhouse
};

struct EngineTone
{
	double fire = 100, sub = 50, lfo = 10, lp = 1000, mechHz = 1200, mechGain = 0;
	double gain = 0, gainTc = 0.3;
};

/** Where every voice is heading (the audio eases toward these). */
struct SoundTargets
{
	double outsideLp = 18000, engineLp = 18000;
	EngineTone engine[2];
	double humHz = 120, humGain = 0, humTc = 0.3;
	double waterHz = 800, waterGain = 0;
	double windHz = 600, windGain = 0;
	double scrapeHz = 180, scrapeGain = 0;
};

/** A one-off noise: a thud or a splash. */
struct SoundBurst
{
	FilterType type = FilterType::Lowpass;
	double freq = 200, q = 0.7, gain = 0.5, attack = 0.005, decay = 0.4;
	bool outside = true;  // muffled in a closed wheelhouse
};

class SoundDirector
{
public:
	/** Every frame. `time` only drives the wind's gusting. */
	void Update(double dt, double time, const SoundInput& in, SoundTargets& out, std::vector<SoundBurst>& bursts);

private:
	double prevVy = 0, slamT = 0, lastImpact = 0;
};

struct VhfChannel { const char* name; const char* use; };
constexpr int kVhfCount = 10;
extern const VhfChannel kVhfChannels[kVhfCount];

struct RadioMessage
{
	std::string ch, text;  // text is empty on the weather channel
	double seconds = 0;
	bool quiet = false;
};

class RadioChatter
{
public:
	/** `random` returns 0..1. */
	explicit RadioChatter(std::function<double()> random);
	/** Every frame; true when a station comes on. */
	bool Update(double dt, const std::string& ch, bool dual, RadioMessage& out);

private:
	std::function<double()> random;
	double next = 0, wxNext = 0;
};

/** One blast of a whistle: when it starts and how long, seconds. */
struct Blast { double at = 0, len = 1; };
/** A signal's blasts (lengths in seconds), a second apart. */
std::vector<Blast> BlastsFor(const std::vector<double>& lengths);
/** Another ship's whistle: deep for a ship, higher for a small boat... */
double WhistleHz(double shipLength);
/** ...and fainter with distance (it carries about two miles). */
double WhistleVolume(double metres);
/** The weather channel's report in fixed weather (a changing one has a forecast). */
std::string FixedWxReport(double windKts, double windFrom, double seaHeight);

class SoundSynth
{
public:
	SoundSynth();
	/** Call before anything else. */
	void Init(double sampleRate, uint32_t seed = 1);

	// From the game's thread.
	void Set(const SoundTargets& targets);
	void Burst(const SoundBurst& burst);
	/** A VHF transmission: squelch, speech under static, squelch tail. */
	void Radio(double seconds, double loud = 1);
	/** The handset's beep. */
	void Beep(double f = 1800, double len = 0.06);
	/** Your own horn, held. */
	void Horn(bool on, double f, double vol = 0.22);
	/** A signal on your own horn. */
	void Signal(double f, const std::vector<Blast>& blasts, double vol = 0.22);
	/** Another ship's whistle (one at a time, as in the browser). */
	void Whistle(double f, double vol, const std::vector<Blast>& blasts);
	/** 0..1; the browser's default is 0.75. */
	void SetVolume(double v);

	// From the audio thread: mono samples.
	void Render(float* out, int frames);

private:
	struct Biquad
	{
		double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, x1 = 0, x2 = 0, y1 = 0, y2 = 0;
		void Set(FilterType type, double f, double q, double sr);
		double Run(double x);
	};
	struct Eased
	{
		double now = 0, to = 0, k = 1;
		void Aim(double value, double tc, double sr);
		double Step() { now += (to - now) * k; return now; }
	};
	struct Osc
	{
		double phase = 0;
		double Advance(double f, double sr);  // returns the phase before the step
	};
	struct NoiseTap { size_t at = 0; };
	struct EngineVoice
	{
		Eased fire, sub, lfo, lp, mechHz, mechGain, gain;
		Osc fireOsc, subOsc, lfoOsc;
		Biquad tone, mech;
		NoiseTap noise;
	};
	struct OneShot { SoundBurst b; Biquad f; NoiseTap noise; double age = 0; };
	struct Point { double t, v; bool ramp; };
	struct Track
	{
		std::vector<Point> points;
		double t0 = 0, v0 = 0, value = 0;
		void Add(double t, double v, bool ramp) { points.push_back({t, v, ramp}); }
		double At(double t);
	};
	struct HornVoice
	{
		bool on = false;
		double f = 200, level = 0, rate = 0, goal = 0;
		Osc a, b;
		Biquad lp;
		void Start(double freq, double vol, double sr);
		void Stop();
		double Run(double sr);
	};
	struct WhistleStep { double t; bool on; double f, vol; };
	static void Queue(std::vector<WhistleStep>& steps, double now, double f, double vol, const std::vector<Blast>& blasts);
	void Sound(std::vector<WhistleStep>& steps, HornVoice& voice) const;

	void Post(std::function<void()> command);
	double Noise(NoiseTap& tap);
	void Control();  // filter coefficients, a few thousand times a second

	std::mutex lock;
	std::vector<std::function<void()>> pending;

	double sr = 48000, time = 0, volume = 0.75;
	int sinceControl = 0;
	std::vector<float> noise;
	uint32_t rng = 1;
	double Random();

	EngineVoice engines[2];
	Eased outsideLp, engineLp, humHz, humGain, waterHz, waterGain, windHz, windGain, scrapeHz, scrapeGain, master;
	Biquad outside, engineBus, water, wind, scrape, radioOut, hiss, voice;
	Osc humOsc, voiceLfo, beepOsc;
	NoiseTap waterTap, windTap, scrapeTap, hissTap, voiceTap;
	Track hissGain, voiceGain;
	double radioUntil = 0, beepUntil = 0, beepF = 1800;
	std::vector<OneShot> shots;
	HornVoice horn, whistle;
	std::vector<WhistleStep> hornSteps, whistleSteps;
	double envelope = 0, kneeK = 5, makeup = 1;  // the limiter's
};
} // namespace ss
