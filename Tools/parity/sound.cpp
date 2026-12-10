// Checks the C++ sound against the browser's: what every voice is asked to do
// as a boat does things, the one-off thuds, what is said on the VHF, the
// weather channel, and the loudness of the samples band by band.
// Build and run with Tools/parity/sound.sh [folder for .wav files].
#include "SimJson.h"
#include "SoundSim.h"

#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>

using namespace ss;

static std::string ReadText(const std::string& path)
{
	std::ifstream in(path, std::ios::binary);
	std::stringstream buf;
	buf << in.rdbuf();
	if (!in)
	{
		std::fprintf(stderr, "could not read %s\n", path.c_str());
		std::exit(2);
	}
	return buf.str();
}

static int failures = 0;

static void Fail(const std::string& what)
{
	if (failures < 25) std::printf("  MISMATCH %s\n", what.c_str());
	failures++;
}

// The browser's value for a setting is [target, time constant], null if never set.
static void Same(double got, const Json& want, const char* what, const std::string& where)
{
	const Json& v = want.At(0);
	if (v.type == Json::Type::Null) return;
	if (std::fabs(got - v.Num()) > 1e-9 * std::max(1.0, std::fabs(got)))
		Fail(where + " " + what + ": C++ " + std::to_string(got) + ", browser " + std::to_string(v.Num()));
}

static SoundInput Input(const Json& j)
{
	SoundInput in;
	in.boat = j["boat"].Str();
	in.L = j["L"].Num();
	in.engines = static_cast<int>(j["eng"].Size());
	for (int i = 0; i < in.engines && i < 2; i++) in.eng[i] = {j["eng"].At(i)["rpm"].Num(), j["eng"].At(i)["starting"].Truthy()};
	in.idleRpm = j["idleRpm"].Num();
	in.maxRpm = j["maxRpm"].Num();
	in.load = std::fabs(j["load"].Num());
	in.speed = j["speed"].Num();
	in.vMax = j["vMax"].Num();
	in.wetFrac = j["wetFrac"].Num();
	in.sog = j["sog"].Num();
	in.windRel = j["windRel"].Num();
	in.vy = j["vy"].Num();
	in.impact = j["impact"].Num();
	in.touching = j["touching"].Truthy();
	in.camDist = j["camDist"].Num();
	in.inside = j["inside"].Truthy();
	return in;
}

static const char* TypeName(FilterType t) { return t == FilterType::Lowpass ? "lowpass" : t == FilterType::Highpass ? "highpass" : "bandpass"; }
static FilterType TypeOf(const std::string& s) { return s == "highpass" ? FilterType::Highpass : s == "bandpass" ? FilterType::Bandpass : FilterType::Lowpass; }

static void Director(const Json& ref)
{
	const int before = failures;
	size_t frames = 0, thuds = 0;
	for (size_t b = 0; b < ref.Size(); b++)
	{
		SoundDirector director;
		SoundTargets t;
		std::vector<SoundBurst> bursts;
		for (size_t n = 0; n < ref.At(b).Size(); n++, frames++)
		{
			const Json& f = ref.At(b).At(n);
			const std::string where = f["input"]["boat"].Str() + " frame " + std::to_string(n);
			bursts.clear();
			director.Update(f["dt"].Num(), f["time"].Num(), Input(f["input"]), t, bursts);
			const Json& o = f["out"];
			Same(t.outsideLp, o["outsideLp"], "outside filter", where);
			Same(t.engineLp, o["engineLp"], "engine filter", where);
			for (int i = 0; i < 2; i++)
			{
				const Json& e = o["engine"].At(i);
				const EngineTone& v = t.engine[i];
				Same(v.fire, e["fire"], "firing note", where);
				Same(v.sub, e["sub"], "octave below", where);
				Same(v.lfo, e["lfo"], "throb", where);
				Same(v.lp, e["lp"], "tone", where);
				Same(v.mechHz, e["mechHz"], "clatter pitch", where);
				if (e["mechGain"].At(0).type != Json::Type::Null) Same(v.mechGain, e["mechGain"], "clatter", where);
				Same(v.gain, e["gain"], "engine level", where);
				if (e["gain"].At(1).type != Json::Type::Null && v.gainTc != e["gain"].At(1).Num()) Fail(where + " engine easing");
			}
			Same(t.humHz, o["humHz"], "hum pitch", where);
			Same(t.humGain, o["humGain"], "hum", where);
			Same(t.waterHz, o["waterHz"], "water pitch", where);
			Same(t.waterGain, o["waterGain"], "water", where);
			Same(t.windHz, o["windHz"], "wind pitch", where);
			Same(t.windGain, o["windGain"], "wind", where);
			Same(t.scrapeHz, o["scrapeHz"], "scrape pitch", where);
			Same(t.scrapeGain, o["scrapeGain"], "scrape", where);

			const Json& want = f["bursts"];
			if (bursts.size() != want.Size()) Fail(where + " number of thuds");
			for (size_t k = 0; k < bursts.size() && k < want.Size(); k++, thuds++)
			{
				const SoundBurst& g = bursts[k];
				const Json& w = want.At(k);
				if (TypeName(g.type) != w["type"].Str() || std::fabs(g.freq - w["freq"].Num()) > 1e-9 || std::fabs(g.q - w["q"].Num()) > 1e-9 ||
					std::fabs(g.gain - w["gain"].Num()) > 1e-9 || std::fabs(g.attack - w["attack"].Num()) > 1e-9 ||
					std::fabs(g.decay - w["decay"].Num()) > 1e-9 || g.outside != w["outside"].Truthy())
					Fail(where + " thud " + std::to_string(k));
			}
		}
	}
	std::printf("== The boat's voices: %zu moments, %zu thuds: %s\n", frames, thuds, failures == before ? "ok" : "FAILED");
}

// The same random numbers as Tools/export/sound.mjs.
static std::function<double()> Mulberry(uint32_t a)
{
	return [a]() mutable {
		a += 0x6d2b79f5u;
		uint32_t t = (a ^ (a >> 15)) * (1u | a);
		t = (t + (t ^ (t >> 7)) * (61u | t)) ^ t;
		return (t ^ (t >> 14)) / 4294967296.0;
	};
}

static void Radio(const Json& ref, const Json& channels, const Json& reports)
{
	int before = failures;
	size_t heard = 0;
	for (size_t c = 0; c < ref.Size(); c++)
	{
		const Json& r = ref.At(c);
		RadioChatter chatter(Mulberry(static_cast<uint32_t>(r["seed"].Num())));
		const std::string ch = r["ch"].Str();
		const std::string where = "channel " + ch + (r["dual"].Truthy() ? " + 16" : "");
		size_t next = 0;
		for (int k = 0; k < static_cast<int>(r["steps"].Num()); k++)
		{
			RadioMessage m;
			if (!chatter.Update(1, ch, r["dual"].Truthy(), m)) continue;
			const Json& w = r["messages"].At(next++);
			heard++;
			if (w["step"].Num() != k || w["ch"].Str() != m.ch || w["text"].Str() != m.text || std::fabs(w["seconds"].Num() - m.seconds) > 1e-9 ||
				w["quiet"].Truthy() != m.quiet)
				Fail(where + " at " + std::to_string(k) + " s: \"" + m.text + "\" for \"" + w["text"].Str() + "\"");
		}
		if (next != r["messages"].Size()) Fail(where + " number of calls");
	}
	std::printf("== The VHF: %zu calls: %s\n", heard, failures == before ? "ok" : "FAILED");

	before = failures;
	if (channels.Size() != kVhfCount) Fail("number of channels");
	for (size_t i = 0; i < channels.Size() && i < kVhfCount; i++)
		if (channels.At(i).At(0).Str() != kVhfChannels[i].name || channels.At(i).At(1).Str() != kVhfChannels[i].use)
			Fail(std::string("channel list at ") + kVhfChannels[i].name);
	for (size_t i = 0; i < reports.Size(); i++)
	{
		const Json& w = reports.At(i);
		const std::string got = FixedWxReport(w["kts"].Num(), w["from"].Num(), w["hs"].Num());
		if (got != w["text"].Str()) Fail("weather report: " + got + " / " + w["text"].Str());
	}
	std::printf("== Channel list and weather reports: %s\n", failures == before ? "ok" : "FAILED");
}

// --- Loudness ----------------------------------------------------------------------

static double Db(double power) { return power > 1e-12 ? 10 * std::log10(power) : -120; }

static std::vector<double> BandPass(const std::vector<double>& x, double f, double rate)
{
	const double w = 6.283185307179586 * f / rate, al = std::sin(w) / (2 * 1.414);
	const double a0 = 1 + al, b0 = al / a0, a1 = -2 * std::cos(w) / a0, a2 = (1 - al) / a0;
	std::vector<double> y(x.size());
	double x1 = 0, x2 = 0, y1 = 0, y2 = 0;
	for (size_t i = 0; i < x.size(); i++)
	{
		const double v = b0 * x[i] - b0 * x2 - a1 * y1 - a2 * y2;
		x2 = x1;
		x1 = x[i];
		y2 = y1;
		y1 = v;
		y[i] = v;
	}
	return y;
}

static std::vector<float> Play(const Json& c, double rate, uint32_t seed)
{
	SoundSynth synth;
	synth.Init(rate, seed);
	std::vector<float> out(static_cast<size_t>(c["seconds"].Num() * rate));
	const std::string kind = c["kind"].Str();
	if (kind == "boat")
	{
		SoundDirector director;
		SoundTargets t;
		std::vector<SoundBurst> bursts;
		director.Update(1.0 / 60, 0, Input(c["input"]), t, bursts);
		synth.Set(t);
	}
	else if (kind == "horn") synth.Horn(true, c["f"].Num());
	else if (kind == "radio") synth.Radio(c["length"].Num());
	// A knock starts a second in, as it had to in the browser.
	const size_t knock = kind == "burst" ? static_cast<size_t>(c["from"].Num() * rate) : out.size();
	for (size_t at = 0; at < out.size(); at += 480)
	{
		if (at == knock)
		{
			const Json& b = c["burst"];
			synth.Burst({TypeOf(b["type"].Str()), b["freq"].Num(), b["q"].Num(), b["gain"].Num(), b["attack"].Num(), b["decay"].Num(), true});
		}
		synth.Render(out.data() + at, static_cast<int>(std::min<size_t>(480, out.size() - at)));
	}
	return out;
}

static void Loudness(const Json& ref)
{
	const int before = failures;
	const double rate = ref["rate"].Num();
	const Json& centres = ref["bandCentres"];
	std::printf("== Loudness against the browser (dB apart; overall, then the worst band that matters)\n");
	for (size_t n = 0; n < ref["cases"].Size(); n++)
	{
		const Json& c = ref["cases"].At(n);
		const size_t a = static_cast<size_t>(c["from"].Num() * rate), b = static_cast<size_t>(c["to"].Num() * rate);
		double total = 0;
		std::vector<double> bands(centres.Size(), 0.0);
		constexpr int kGoes = 4;  // averaged, as the browser's were: the noise is random
		for (int go = 0; go < kGoes; go++)
		{
			const std::vector<float> s = Play(c, rate, 11 + go * 97);
			const std::vector<double> x(s.begin(), s.end());
			const auto Power = [a, b](const std::vector<double>& d) {
				double sum = 0;
				for (size_t i = a; i < b; i++) sum += d[i] * d[i];
				return sum / double(b - a);
			};
			total += Power(x) / kGoes;
			for (size_t j = 0; j < centres.Size(); j++)
				bands[j] += Power(BandPass(BandPass(x, centres.At(j).Num(), rate), centres.At(j).Num(), rate)) / kGoes;
		}
		double loudest = -120;
		for (size_t j = 0; j < centres.Size(); j++) loudest = std::max(loudest, c["bands"].At(j).Num());
		const double apart = Db(total) - c["rms"].Num();
		double worst = 0, at = 0;
		for (size_t j = 0; j < centres.Size(); j++)
		{
			// Bands 20 dB under the loudest are hardly heard.
			if (c["bands"].At(j).Num() < loudest - 20) continue;
			const double d = Db(bands[j]) - c["bands"].At(j).Num();
			if (std::fabs(d) > std::fabs(worst))
			{
				worst = d;
				at = centres.At(j).Num();
			}
		}
		const bool bad = std::fabs(apart) > 2.5 || std::fabs(worst) > 4;
		std::printf("  %-28s %+5.1f   %+5.1f at %g Hz%s\n", c["name"].Str().c_str(), apart, worst, at, bad ? "   <-- too far" : "");
		if (bad) Fail("loudness of " + c["name"].Str());
	}
	std::printf("== Loudness: %s\n", failures == before ? "ok" : "FAILED");
}

// --- Something to listen to ---------------------------------------------------------

static void SaveWav(const std::string& path, const std::vector<float>& s, int rate)
{
	std::ofstream out(path, std::ios::binary);
	const auto Number = [&out](uint32_t v, int size) {
		for (int i = 0; i < size; i++) out.put(static_cast<char>((v >> (8 * i)) & 0xff));
	};
	const uint32_t data = static_cast<uint32_t>(s.size() * 2);
	out << "RIFF";
	Number(36 + data, 4);
	out << "WAVEfmt ";
	Number(16, 4);
	Number(1, 2);
	Number(1, 2);
	Number(rate, 4);
	Number(rate * 2, 4);
	Number(2, 2);
	Number(16, 2);
	out << "data";
	Number(data, 4);
	for (const float v : s) Number(static_cast<uint16_t>(static_cast<int16_t>(std::max(-1.f, std::min(1.f, v)) * 32767)), 2);
	std::printf("  wrote %s (%.0f s)\n", path.c_str(), s.size() / double(rate));
}

// Play a scene: `step` is called 60 times a second to set things going.
static std::vector<float> Scene(double seconds, const std::function<void(SoundSynth&, SoundDirector&, int, double)>& step)
{
	constexpr int rate = 48000, block = rate / 60;
	SoundSynth synth;
	synth.Init(rate, 5);
	SoundDirector director;
	std::vector<float> out(static_cast<size_t>(seconds * rate));
	for (size_t at = 0, k = 0; at + block <= out.size(); at += block, k++)
	{
		step(synth, director, static_cast<int>(k), k / 60.0);
		synth.Render(out.data() + at, block);
	}
	return out;
}

static void Drive(SoundSynth& synth, SoundDirector& director, SoundTargets& t, const SoundInput& in, double time)
{
	std::vector<SoundBurst> bursts;
	director.Update(1.0 / 60, time, in, t, bursts);
	synth.Set(t);
	for (const SoundBurst& b : bursts) synth.Burst(b);
}

static void Demos(const std::string& folder)
{
	std::printf("== Sounds to listen to\n");
	SoundTargets targets;
	// The yacht pulling away to full speed, then the same from her wheelhouse.
	SaveWav(folder + "/1-yacht-engines.wav", Scene(16, [&](SoundSynth& s, SoundDirector& d, int, double t) {
		const double up = std::min(1.0, std::max(0.0, (t - 2) / 8));
		SoundInput in;
		in.boat = "yacht";
		in.L = 34;
		in.engines = 2;
		in.idleRpm = 600;
		in.maxRpm = 2300;
		in.eng[0].rpm = in.eng[1].rpm = 600 + 1700 * up;
		in.load = up;
		in.speed = 13 * up;
		in.vMax = 14;
		in.windRel = 3 + 10 * up;
		in.inside = t > 12;
		Drive(s, d, targets, in, t);
	}), 48000);
	targets = SoundTargets();
	SaveWav(folder + "/2-ship-on-the-bridge.wav", Scene(8, [&](SoundSynth& s, SoundDirector& d, int, double t) {
		SoundInput in;
		in.boat = "tanker";
		in.L = 183;
		in.engines = 1;
		in.idleRpm = 28;
		in.maxRpm = 105;
		in.eng[0].rpm = 80;
		in.load = 0.6;
		in.speed = 6;
		in.vMax = 8;
		in.windRel = 9;
		in.inside = true;
		Drive(s, d, targets, in, t);
	}), 48000);
	SaveWav(folder + "/3-horns-and-signals.wav", Scene(17, [](SoundSynth& s, SoundDirector&, int k, double) {
		if (k == 0) s.Signal(180, BlastsFor({1, 1}));           // the tug: two short
		if (k == 270) s.Signal(75, BlastsFor({5}));             // a tanker: one prolonged
		if (k == 660) s.Whistle(110, WhistleVolume(900), BlastsFor({1, 1, 1, 1, 1}));  // a ship half a mile off
	}), 48000);
	SaveWav(folder + "/4-vhf-radio.wav", Scene(8, [](SoundSynth& s, SoundDirector&, int k, double) {
		if (k == 10) s.Beep();
		if (k == 60) s.Radio(5);
	}), 48000);
	targets = SoundTargets();
	SaveWav(folder + "/5-slam-bump-and-grounding.wav", Scene(9, [&](SoundSynth& s, SoundDirector& d, int k, double t) {
		SoundInput in;
		in.boat = "speedboat";
		in.L = 9;
		in.windRel = 12;
		in.vy = k >= 60 && k < 64 ? (k - 59) * 0.5 : 0;  // a hard landing
		in.impact = k >= 180 && k < 190 ? 1.4 : 0;       // into a pier
		in.touching = t > 5 && t < 8;                    // dragging over the bottom
		in.sog = 2;
		Drive(s, d, targets, in, t);
	}), 48000);
}

int main(int argc, char** argv)
{
	const std::string root = argc > 1 ? argv[1] : ".";
	Json ref, levels;
	if (!Json::Parse(ReadText(root + "/Tools/parity/reference-sound.json"), ref)) return 2;
	if (!Json::Parse(ReadText(root + "/Tools/parity/reference-sound-levels.json"), levels)) return 2;
	Director(ref["director"]);
	Radio(ref["radio"], ref["channels"], ref["reports"]);
	Loudness(levels);
	if (argc > 2) Demos(argv[2]);
	std::printf(failures ? "FAILED: %d mismatches\n" : "ALL SOUND CHECKS PASSED\n", failures);
	return failures ? 1 : 0;
}
