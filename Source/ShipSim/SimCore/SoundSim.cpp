#include "SoundSim.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
constexpr double kTwoPi = 6.283185307179586;
double Between(double x, double a, double b) { return std::min(std::max(x, a), b); }

// sound.js ENGINE: cylinders per engine, stroke, noise colour.
struct EngineKind { const char* id; int cyl, stroke; double bright, gain; bool closed; double hum; };
constexpr EngineKind kKinds[] = {
	{"tug", 16, 4, 1.0, 0.9, true, 0},
	{"tanker", 7, 2, 0.5, 1.0, true, 60},
	{"container", 8, 2, 0.5, 1.0, true, 60},
	{"speedboat", 8, 4, 2.4, 0.85, false, 0},
	{"yacht", 16, 4, 0.8, 0.6, true, 0},
};

// The browser's built-in saw and square are band limited tables scaled so their
// overshoot stays within 1: the flat parts sit a little under it.
constexpr double kWaveLevel = 0.85;

// A softened step, to keep the saw and square from fizzing.
double Blep(double p, double dt)
{
	if (p < dt)
	{
		const double x = p / dt;
		return x + x - x * x - 1;
	}
	if (p > 1 - dt)
	{
		const double x = (p - 1) / dt;
		return x * x + x + x + 1;
	}
	return 0;
}
double Saw(double p, double dt)
{
	// Starts at nought and rises, as the browser's does.
	const double q = p + 0.5 >= 1 ? p - 0.5 : p + 0.5;
	return kWaveLevel * (2 * q - 1 - Blep(q, dt));
}
double Square(double p, double dt)
{
	return kWaveLevel * ((p < 0.5 ? 1.0 : -1.0) + Blep(p, dt) - Blep(p + 0.5 >= 1 ? p - 0.5 : p + 0.5, dt));
}
double Triangle(double p) { return p < 0.25 ? 4 * p : p < 0.75 ? 2 - 4 * p : 4 * p - 4; }

// The browser's compressor, set as sound.js sets it: threshold -10 dB, a 30 dB
// soft knee above it, then 6:1, with the gain it adds back (Chrome's kernel).
constexpr double kThreshold = 0.31622776601683794;  // -10 dB
double Knee(double x, double k) { return x < kThreshold ? x : kThreshold + (1 - std::exp(-k * (x - kThreshold))) / k; }
double KneeSharpness()
{
	const double x = 10.0;  // the top of the knee, +20 dB
	double lo = 0.1, hi = 10000, k = 5;
	for (int i = 0; i < 15; i++)
	{
		const double slope = std::log10(Knee(x * 1.001, k) / Knee(x, k)) / std::log10(1.001);
		if (slope < 1.0 / 6) hi = k;
		else lo = k;
		k = std::sqrt(lo * hi);
	}
	return k;
}
} // namespace

// --- What the voices should do ------------------------------------------------------

void SoundDirector::Update(double dt, double time, const SoundInput& in, SoundTargets& out, std::vector<SoundBurst>& bursts)
{
	const EngineKind* e = &kKinds[4];
	for (const EngineKind& k : kKinds)
		if (in.boat == k.id) e = &k;
	const double L = in.L;
	// Distance fade for what you hear outside; the inside view is close.
	const double nearness = in.inside ? 1 : Between(1 / (1 + std::max(0.0, in.camDist - L * 0.6) / 60), 0, 1);
	const bool shut = in.inside && e->closed;
	out.outsideLp = shut ? 900 : 18000;
	out.engineLp = in.inside ? (e->stroke == 2 ? 350 : 1400) : 18000;

	for (int i = 0; i < 2; i++)
	{
		EngineTone& v = out.engine[i];
		if (i >= in.engines || in.eng[i].rpm < 5)
		{
			v.gain = 0;
			v.gainTc = 0.3;
			continue;
		}
		const double rpm = in.eng[i].rpm;
		const double frac = Between((rpm - in.idleRpm) / (in.maxRpm - in.idleRpm), 0, 1);
		const double load = std::fabs(in.load);
		// Firing frequency, lifted to something you can hear on a slow ship.
		double fire = (rpm / 60) * (e->stroke == 2 ? e->cyl : e->cyl / 2.0);
		const double thump = fire;
		while (fire < 38) fire *= 2;
		const double detune = i == 1 ? 1.012 : 1;
		v.fire = fire * detune;
		v.sub = (fire / 2) * detune;
		v.lfo = std::min(thump, 60.0);
		v.lp = fire * (2.5 + 6 * e->bright * (0.3 + load));
		v.mechHz = 600 + 1800 * e->bright * frac;
		v.mechGain = 0.05 + 0.35 * load;
		const double starting = in.eng[i].starting ? 0.6 : 1;
		const double level = e->gain * (0.22 + 0.5 * frac + 0.25 * load) * starting * (in.engines > 1 ? 0.7 : 1);
		v.gain = level * (in.inside ? 1 : nearness) * 0.8;
		v.gainTc = 0.08;
	}
	if (e->hum > 0)
	{
		out.humHz = e->hum * 2;
		out.humGain = in.inside ? 0.06 : 0.025 * nearness;
		out.humTc = 0.5;
	}
	else
	{
		out.humGain = 0;
		out.humTc = 0.3;
	}

	const double rush = Between(std::fabs(in.speed) / std::max(in.vMax, 1.0), 0, 1.2);
	out.waterHz = 300 + 2200 * rush * (L < 40 ? 1.3 : 0.7);
	out.waterGain = 0.45 * rush * rush * nearness * (0.5 + 0.5 * in.wetFrac);
	const double aw = in.windRel;
	const double gust = 0.75 + 0.25 * std::sin(time * 0.7) * std::sin(time * 1.9 + 1);
	out.windHz = 250 + aw * 28;
	out.windGain = Between((aw / 25) * (aw / 25), 0, 1) * 0.35 * gust * (shut ? 0.6 : 1);

	// Pushed upward suddenly: the hull has come down on a wave.
	const double ay = (in.vy - prevVy) / std::max(dt, 1e-3);
	prevVy = in.vy;
	slamT -= dt;
	const double slamAt = L < 40 ? 6 : L < 100 ? 3 : 1.2;  // m/s^2 that makes a bang
	if (ay > slamAt && slamT <= 0)
	{
		const double k = Between((ay - slamAt) / (slamAt * 2), 0, 1);
		bursts.push_back({FilterType::Lowpass, L < 40 ? 260.0 : 120.0, 0.7, (0.4 + 0.6 * k) * std::max(nearness, 0.3), 0.005, L < 40 ? 0.25 : 0.6, true});
		bursts.push_back({FilterType::Highpass, 2500, 0.7, 0.25 * k * nearness, 0.05, 0.8, true});
		slamT = 0.35;
	}

	if (in.impact > 0.25 && in.impact > lastImpact * 1.3)
	{
		bursts.push_back({FilterType::Lowpass, 160, 0.7, Between(in.impact / 1.5, 0.3, 1), 0.005, 0.7, false});
		bursts.push_back({FilterType::Bandpass, 900, 3, Between(in.impact / 2, 0.1, 0.6), 0.005, 0.4, false});
	}
	lastImpact = in.impact;
	const double dragging = in.touching ? Between(in.sog / 2, 0, 1) : 0;
	out.scrapeGain = dragging * 0.6;
	out.scrapeHz = 120 + 200 * dragging;
}

// --- The VHF -----------------------------------------------------------------------

const VhfChannel kVhfChannels[kVhfCount] = {
	{"16", "Distress, safety & calling"},
	{"13", "Bridge to bridge (navigation)"},
	{"09", "Boater calling"},
	{"12", "Port operations"},
	{"14", "Port operations"},
	{"22A", "Coast Guard liaison"},
	{"68", "Non-commercial working"},
	{"69", "Non-commercial working"},
	{"72", "Ship to ship"},
	{"WX1", "NOAA weather"},
};

RadioChatter::RadioChatter(std::function<double()> r) : random(std::move(r)) { next = 8 + random() * 20; }

bool RadioChatter::Update(double dt, const std::string& ch, bool dual, RadioMessage& out)
{
	// The weather channel talks all the time, a block every few seconds.
	if (ch.compare(0, 2, "WX") == 0)
	{
		wxNext -= dt;
		if (wxNext > 0) return false;
		wxNext = 6;
		out = {ch, "", 5.5, true};
		return true;
	}
	next -= dt;
	if (next > 0) return false;
	// Busier on 16 and 13 than on the working channels.
	const bool both = dual && ch != "16";
	const double which = random();
	const std::string on = both && which >= 0.5 ? std::string("16") : ch;
	next = (on == "16" || on == "13" ? 35 : 60) + random() * 60;

	static const char* const kNames[] = {"Sea Breeze", "Reel Therapy", "Island Time", "Blue Horizon", "Knot Working", "Salty Dog", "Aqua Vita", "Second Wind"};
	static const char* const kShips[] = {"MSC Aurora", "Maersk Kendal", "Carnival Horizon", "Seaboard Pride", "Crowley Liberty", "Overseas Tampa", "Tropic Lissette"};
	static const char* const kTugs[] = {"Biscayne", "Bayside", "Fowey", "Cutler"};
	// Each random number is drawn on its own line, so the order is the browser's.
	const auto Index = [this](int n) { return std::min(n - 1, static_cast<int>(std::floor(random() * n))); };
	const auto Name = [&] { return std::string(kNames[Index(8)]); };
	const auto Ship = [&] { return std::string(kShips[Index(7)]); };
	const auto Count = [&](int from, int n) { return std::to_string(from + Index(n)); };

	int lines = 0;
	if (on == "16") lines = 6;
	else if (on == "13") lines = 4;
	else if (on == "12") lines = 3;
	else if (on == "14" || on == "09" || on == "22A") lines = 2;
	else if (on == "68" || on == "69" || on == "72") lines = 1;
	if (!lines) return false;
	const int line = Index(lines);
	std::string text, a, b;
	if (on == "16")
	{
		if (line == 0)
		{
			a = Count(3, 6);
			text = "Securit\xc3\xa9, securit\xc3\xa9, securit\xc3\xa9. Coast Guard Sector Miami: a hazard to navigation, a partially submerged container, reported " + a + " miles east of Government Cut. Mariners keep a sharp lookout.";
		}
		else if (line == 1)
		{
			a = Name();
			b = Name();
			const std::string c = Name();
			text = a + ", " + b + ", " + c + " on one-six. Switch six-eight.";
		}
		else if (line == 2) text = "Coast Guard Sector Miami, this is " + Name() + ", radio check.";
		else if (line == 3) text = Name() + ", Coast Guard Sector Miami: loud and clear. Please shift to channel two-two alpha for radio checks.";
		else if (line == 4)
		{
			a = Name();
			b = Count(2, 5);
			text = "Pan-pan, pan-pan, pan-pan. Sport-fisher " + a + " has lost power " + b + " miles off Haulover, four people on board, requesting a tow.";
		}
		else text = "Hello all stations, Coast Guard Sector Miami: the marine weather forecast will be broadcast on channel two-two alpha.";
	}
	else if (on == "13")
	{
		if (line == 0)
		{
			a = Ship();
			b = Ship();
			text = a + " inbound at the sea buoy, " + b + " outbound: one whistle, port to port.";
		}
		else if (line == 1) text = "Roger, port to port. " + Ship() + " back to one-three.";
		else if (line == 2)
		{
			a = Ship();
			b = Index(2) ? "outbound" : "inbound";
			text = "Security call: " + a + ", " + b + " Government Cut with pilot on board. Concerned traffic please call.";
		}
		else text = "Small boat off my starboard bow at the jetties, this is " + Ship() + ": I am restricted to the channel, please keep clear.";
	}
	else if (on == "12")
	{
		if (line == 0) text = "Miami Pilots, " + Ship() + ": twenty minutes to the sea buoy.";
		else if (line == 1) text = Ship() + ", Miami Pilots: pilot boat will meet you a mile east of the sea buoy, make a lee on your starboard side.";
		else
		{
			a = Ship();
			b = Count(1, 9);
			text = "Port Miami Harbor control: " + a + " cleared to the turning basin, berth " + b + ".";
		}
	}
	else if (on == "14")
	{
		if (line == 0)
		{
			a = Ship();
			b = Count(1, 9);
			text = a + " all fast, berth " + b + ". Thanks for the tugs.";
		}
		else text = std::string("Tug ") + kTugs[Index(4)] + ", make fast on the port quarter.";
	}
	else if (on == "09")
	{
		if (line == 0)
		{
			a = Name();
			b = Name();
			text = a + ", " + b + ", pick up nine.";
		}
		else text = "Bayside Marina, this is " + Name() + ", requesting a transient slip for tonight, forty-two feet.";
	}
	else if (on == "22A")
	{
		if (line == 0) text = Name() + ", Coast Guard: say your position and the number of people on board.";
		else text = "Radio check, " + Name() + ": loud and clear.";
	}
	else if (on == "68") text = Name() + ", you up? Fish are on the weed line at two hundred feet.";
	else if (on == "69") text = "Heading in at four, meet you at the sandbar.";
	else
	{
		a = Ship();
		b = Ship();
		text = a + ", " + b + ": we'll take your stern, thanks captain.";
	}
	// Spoken length goes by letters, not bytes (the accents).
	int letters = 0;
	for (const char c : text)
		if ((c & 0xC0) != 0x80) letters++;
	out = {on, text, std::min(9.0, 1.5 + letters / 16.0), false};
	return true;
}

// --- Whistles and the weather channel ------------------------------------------------

std::vector<Blast> BlastsFor(const std::vector<double>& lengths)
{
	std::vector<Blast> out;
	double t = 0;
	for (const double len : lengths)
	{
		out.push_back({t, len});
		t += len + 1;
	}
	return out;
}

double WhistleHz(double L) { return L > 150 ? 70 : L > 60 ? 110 : 330; }

double WhistleVolume(double metres) { return 0.2 * std::max(0.1, 1 - metres / 3700); }

std::string FixedWxReport(double kts, double windFrom, double seaHeight)
{
	static const char* const kFrom[] = {"north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"};
	const int from = static_cast<int>(std::floor(windFrom / 45 + 0.5)) % 8;
	const char* advice = kts >= 34 ? "Gale warning in effect. " : kts >= 22 ? "Small craft advisory in effect. " : kts >= 18 ? "Small craft should exercise caution. " : "";
	const int wind = static_cast<int>(std::floor(kts / 5 + 0.5)) * 5;
	const int feet = static_cast<int>(std::max(1.0, std::floor(seaHeight * 3.28 + 0.5)));
	return std::string(advice) + "Coastal waters from Jupiter Inlet to Ocean Reef, and the Straits of Florida: " + kFrom[(from + 8) % 8] +
		" winds " + std::to_string(wind) + " knots. Seas " + std::to_string(feet) + " feet. Gulf Stream: north 3 to 4 knots in the core.";
}

// --- Samples -------------------------------------------------------------------------

void SoundSynth::Biquad::Set(FilterType type, double f, double q, double rate)
{
	// Web Audio's formulas: Q of the low and high pass is in decibels.
	const double w = kTwoPi * Between(f, 10, rate * 0.49) / rate;
	const double c = std::cos(w), s = std::sin(w);
	double n0, n1, n2, alpha;
	if (type == FilterType::Bandpass)
	{
		alpha = s / (2 * q);
		n0 = alpha;
		n1 = 0;
		n2 = -alpha;
	}
	else
	{
		alpha = s / (2 * std::pow(10.0, q / 20));
		const double m = type == FilterType::Lowpass ? 1 - c : 1 + c;
		n0 = n2 = m / 2;
		n1 = type == FilterType::Lowpass ? m : -m;
	}
	const double a0 = 1 + alpha;
	b0 = n0 / a0;
	b1 = n1 / a0;
	b2 = n2 / a0;
	a1 = -2 * c / a0;
	a2 = (1 - alpha) / a0;
}

double SoundSynth::Biquad::Run(double x)
{
	double y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
	if (std::fabs(y) < 1e-20) y = 0;
	x2 = x1;
	x1 = x;
	y2 = y1;
	y1 = y;
	return y;
}

void SoundSynth::Eased::Aim(double value, double tc, double rate)
{
	to = value;
	k = 1 - std::exp(-1 / (tc * rate));
}

double SoundSynth::Osc::Advance(double f, double rate)
{
	const double p = phase;
	phase += f / rate;
	phase -= std::floor(phase);
	return p;
}

double SoundSynth::Track::At(double t)
{
	while (!points.empty() && points.front().t <= t)
	{
		t0 = points.front().t;
		v0 = points.front().v;
		points.erase(points.begin());
	}
	value = v0;
	if (!points.empty() && points.front().ramp && points.front().t > t0)
		value = v0 + (points.front().v - v0) * Between((t - t0) / (points.front().t - t0), 0, 1);
	return value;
}

void SoundSynth::HornVoice::Start(double freq, double vol, double rate_)
{
	if (on) return;
	on = true;
	f = freq;
	goal = vol;
	rate = vol / (0.08 * rate_);
	lp.Set(FilterType::Lowpass, f * 7, 2, rate_);
}

void SoundSynth::HornVoice::Stop()
{
	if (!on) return;
	on = false;
	goal = 0;
	rate = -1;  // worked out on the next sample, from the level she had reached
}

double SoundSynth::HornVoice::Run(double rate_)
{
	if (!on && level <= 0) return 0;
	if (rate < 0) rate = std::max(level, 1e-6) / (0.15 * rate_);
	level = goal > level ? std::min(goal, level + rate) : std::max(goal, level - rate);
	// Two pipes a third apart, like a real chime whistle.
	const double dta = f / rate_, dtb = f * 1.26 / rate_;
	const double pipes = Saw(a.Advance(f, rate_), dta) + Saw(b.Advance(f * 1.26, rate_), dtb);
	return lp.Run(pipes) * level;
}

SoundSynth::SoundSynth() { Init(48000); }

double SoundSynth::Random()
{
	rng ^= rng << 13;
	rng ^= rng >> 17;
	rng ^= rng << 5;
	return rng / 4294967296.0;
}

void SoundSynth::Init(double sampleRate, uint32_t seed)
{
	std::lock_guard<std::mutex> hold(lock);
	sr = sampleRate;
	rng = seed ? seed : 1;
	// Pink-ish: white noise through a one-pole filter, mixed with white.
	noise.resize(static_cast<size_t>(sr * 4));
	double b = 0;
	for (float& d : noise)
	{
		const double w = Random() * 2 - 1;
		b = 0.97 * b + 0.03 * w;
		d = static_cast<float>(b * 3 + w * 0.25);
	}
	NoiseTap* taps[] = {&engines[0].noise, &engines[1].noise, &waterTap, &windTap, &scrapeTap, &hissTap, &voiceTap};
	for (NoiseTap* tap : taps) tap->at = static_cast<size_t>(Random() * 3 * sr);

	const auto Rest = [](Eased& e, double v) { e.now = e.to = v; e.k = 1; };
	for (EngineVoice& e : engines)
	{
		Rest(e.fire, 440);
		Rest(e.sub, 440);
		Rest(e.lfo, 440);
		Rest(e.lp, 350);
		Rest(e.mechHz, 1200);
		Rest(e.mechGain, 0);
		Rest(e.gain, 0);
	}
	Rest(outsideLp, 18000);
	Rest(engineLp, 18000);
	Rest(humHz, 440);
	Rest(humGain, 0);
	Rest(waterHz, 800);
	Rest(waterGain, 0);
	Rest(windHz, 600);
	Rest(windGain, 0);
	Rest(scrapeHz, 180);
	Rest(scrapeGain, 0);
	Rest(master, volume);
	kneeK = KneeSharpness();
	makeup = std::pow(1 / Knee(1, kneeK), 0.6);
	radioOut.Set(FilterType::Bandpass, 1100, 0.7, sr);
	hiss.Set(FilterType::Highpass, 1500, 0.5, sr);
	sinceControl = 0;
}

double SoundSynth::Noise(NoiseTap& tap)
{
	if (tap.at >= noise.size()) tap.at = 0;
	return noise[tap.at++];
}

void SoundSynth::Post(std::function<void()> command)
{
	std::lock_guard<std::mutex> hold(lock);
	// Nobody playing it (no audio device): don't pile up for ever.
	if (pending.size() < 512) pending.push_back(std::move(command));
}

void SoundSynth::Set(const SoundTargets& t)
{
	Post([this, t] {
		for (int i = 0; i < 2; i++)
		{
			EngineVoice& v = engines[i];
			const EngineTone& e = t.engine[i];
			v.gain.Aim(e.gain, e.gainTc, sr);
			v.fire.Aim(e.fire, 0.05, sr);
			v.sub.Aim(e.sub, 0.05, sr);
			v.lfo.Aim(e.lfo, 0.05, sr);
			v.lp.Aim(e.lp, 0.05, sr);
			v.mechHz.Aim(e.mechHz, 0.1, sr);
			v.mechGain.Aim(e.mechGain, 0.1, sr);
		}
		outsideLp.Aim(t.outsideLp, 0.2, sr);
		engineLp.Aim(t.engineLp, 0.2, sr);
		humHz.Aim(t.humHz, 0.5, sr);
		humGain.Aim(t.humGain, t.humTc, sr);
		waterHz.Aim(t.waterHz, 0.2, sr);
		waterGain.Aim(t.waterGain, 0.2, sr);
		windHz.Aim(t.windHz, 0.4, sr);
		windGain.Aim(t.windGain, 0.3, sr);
		scrapeHz.Aim(t.scrapeHz, 0.2, sr);
		scrapeGain.Aim(t.scrapeGain, 0.15, sr);
	});
}

void SoundSynth::Burst(const SoundBurst& burst)
{
	Post([this, burst] {
		if (shots.size() >= 24 || burst.gain <= 0.001) return;
		OneShot s;
		s.b = burst;
		s.f.Set(burst.type, burst.freq, burst.q, sr);
		s.noise.at = static_cast<size_t>(Random() * 3 * sr);
		shots.push_back(s);
	});
}

void SoundSynth::Radio(double seconds, double loud)
{
	Post([this, seconds, loud] {
		const double t = std::max(time, radioUntil);
		const double end = t + 0.15 + seconds;
		radioUntil = end + 0.6;
		// Squelch opens: a crack of static, then speech with static under it.
		hissGain.Add(t, 0, false);
		hissGain.Add(t + 0.02, 0.5 * loud, true);
		hissGain.Add(t + 0.15, 0.08 * loud, true);
		voiceGain.Add(t + 0.12, 0, false);
		voiceGain.Add(t + 0.2, 0.9 * loud, true);
		// Pauses between words.
		for (double k = t + 0.6; k < end - 0.3; k += 0.5 + Random() * 0.9)
		{
			voiceGain.Add(k, 0.9 * loud, false);
			voiceGain.Add(k + 0.08, 0.1 * loud, true);
			voiceGain.Add(k + 0.2, 0.9 * loud, true);
		}
		voiceGain.Add(end, 0.9 * loud, false);
		voiceGain.Add(end + 0.05, 0, true);
		hissGain.Add(end, 0.08 * loud, false);
		hissGain.Add(end + 0.04, 0.45 * loud, true);
		hissGain.Add(end + 0.3, 0, true);
	});
}

void SoundSynth::Beep(double f, double len)
{
	Post([this, f, len] {
		beepF = f;
		beepUntil = time + len;
		beepOsc.phase = 0;
	});
}

void SoundSynth::Horn(bool on, double f, double vol)
{
	Post([this, on, f, vol] {
		if (on) horn.Start(f, vol, sr);
		else horn.Stop();
	});
}

void SoundSynth::Queue(std::vector<WhistleStep>& steps, double now, double f, double vol, const std::vector<Blast>& blasts)
{
	if (steps.size() > 64) return;
	for (const Blast& b : blasts)
	{
		steps.push_back({now + b.at, true, f, vol});
		steps.push_back({now + b.at + b.len, false, f, vol});
	}
	std::stable_sort(steps.begin(), steps.end(), [](const WhistleStep& x, const WhistleStep& y) { return x.t < y.t; });
}

void SoundSynth::Sound(std::vector<WhistleStep>& steps, HornVoice& pipes) const
{
	while (!steps.empty() && steps.front().t <= time)
	{
		const WhistleStep step = steps.front();
		steps.erase(steps.begin());
		if (step.on) pipes.Start(step.f, step.vol, sr);
		else pipes.Stop();
	}
}

void SoundSynth::Whistle(double f, double vol, const std::vector<Blast>& blasts)
{
	Post([this, f, vol, blasts] { Queue(whistleSteps, time, f, vol, blasts); });
}

void SoundSynth::Signal(double f, const std::vector<Blast>& blasts, double vol)
{
	Post([this, f, vol, blasts] { Queue(hornSteps, time, f, vol, blasts); });
}

void SoundSynth::SetVolume(double v)
{
	Post([this, v] {
		volume = Between(v, 0, 1);
		master.Aim(volume, 0.05, sr);
	});
}

void SoundSynth::Control()
{
	for (EngineVoice& e : engines)
	{
		e.tone.Set(FilterType::Lowpass, e.lp.now, 1.5, sr);
		e.mech.Set(FilterType::Bandpass, e.mechHz.now, 0.8, sr);
	}
	outside.Set(FilterType::Lowpass, outsideLp.now, 1, sr);
	engineBus.Set(FilterType::Lowpass, engineLp.now, 1, sr);
	water.Set(FilterType::Lowpass, waterHz.now, 0.6, sr);
	wind.Set(FilterType::Bandpass, windHz.now, 0.7, sr);
	scrape.Set(FilterType::Bandpass, scrapeHz.now, 2.5, sr);
	// The voice's pitch wanders at 4.5 syllables a second.
	voice.Set(FilterType::Bandpass, 700 + 600 * std::sin(kTwoPi * voiceLfo.phase), 4, sr);
}

void SoundSynth::Render(float* out, int frames)
{
	{
		std::vector<std::function<void()>> commands;
		{
			std::lock_guard<std::mutex> hold(lock);
			commands.swap(pending);
		}
		for (const auto& command : commands) command();
	}

	const double attack = 1 - std::exp(-1 / (0.003 * sr)), release = 1 - std::exp(-1 / (0.25 * sr));
	for (int n = 0; n < frames; n++)
	{
		for (EngineVoice& e : engines)
		{
			e.fire.Step();
			e.sub.Step();
			e.lfo.Step();
			e.lp.Step();
			e.mechHz.Step();
			e.mechGain.Step();
			e.gain.Step();
		}
		Eased* eased[] = {&outsideLp, &engineLp, &humHz, &humGain, &waterHz, &waterGain, &windHz, &windGain, &scrapeHz, &scrapeGain, &master};
		for (Eased* e : eased) e->Step();
		voiceLfo.Advance(4.5, sr);
		if (sinceControl-- <= 0)
		{
			Control();
			sinceControl = 31;
		}

		double inside = 0;  // the engines' bus
		for (EngineVoice& e : engines)
		{
			const double dtf = e.fire.now / sr, dts = e.sub.now / sr;
			const double tone = e.tone.Run(Saw(e.fireOsc.Advance(e.fire.now, sr), dtf) + 0.35 * Square(e.subOsc.Advance(e.sub.now, sr), dts));
			// Throb: the firing pulses raising and lowering the level.
			const double throb = 0.75 + 0.25 * std::sin(kTwoPi * e.lfoOsc.Advance(e.lfo.now, sr));
			const double mech = e.mech.Run(Noise(e.noise)) * e.mechGain.now;
			inside += (tone * throb + mech) * e.gain.now;
		}
		inside += Triangle(humOsc.Advance(humHz.now, sr)) * humGain.now;

		double open = water.Run(Noise(waterTap)) * waterGain.now + wind.Run(Noise(windTap)) * windGain.now;
		double direct = scrape.Run(Noise(scrapeTap)) * scrapeGain.now;

		for (OneShot& s : shots)
		{
			double g = 0;
			if (s.age < s.b.attack) g = s.b.gain * s.age / s.b.attack;
			else if (s.age < s.b.attack + s.b.decay) g = s.b.gain * std::pow(0.0001 / s.b.gain, (s.age - s.b.attack) / s.b.decay);
			(s.b.outside ? open : direct) += s.f.Run(Noise(s.noise)) * g;
			s.age += 1 / sr;
		}

		const double speech = voice.Run(Noise(voiceTap)) * voiceGain.At(time);
		const double crackle = hiss.Run(Noise(hissTap)) * hissGain.At(time);
		direct += radioOut.Run(speech + crackle);
		if (time < beepUntil) direct += 0.05 * Square(beepOsc.Advance(beepF, sr), beepF / sr);

		double mix = (engineBus.Run(inside) + outside.Run(open) + direct) * master.now;

		// A gentle limiter so a slam on top of the engine never clips.
		const double mag = std::fabs(mix);
		envelope += (mag - envelope) * (mag > envelope ? attack : release);
		mix *= makeup * (envelope > kThreshold ? Knee(envelope, kneeK) / envelope : 1);

		// The horns go round the limiter, as in the browser, but obey the volume.
		Sound(hornSteps, horn);
		Sound(whistleSteps, whistle);
		mix += (horn.Run(sr) + whistle.Run(sr)) * (master.now / 0.75);

		out[n] = static_cast<float>(Between(mix, -1, 1));
		time += 1 / sr;
	}
	shots.erase(std::remove_if(shots.begin(), shots.end(), [](const OneShot& s) { return s.age > s.b.attack + s.b.decay; }), shots.end());
}
} // namespace ss
