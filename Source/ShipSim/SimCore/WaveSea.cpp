#include "WaveSea.h"

#include <chrono>

namespace ss
{
const SeaState kSeaPresets[kSeaStates] = {
	{"Calm", 4, 1, 0.4, 0.6, 12},
	{"Moderate", 18, 1, 0.75, 1.2, 11},
	{"Rough", 30, 0.85, 0.85, 2.5, 12},
	{"Storm", 50, 0.7, 0.95, 3, 14},
};

namespace
{
constexpr size_t kSnaps = 8;  // kept, oldest dropped
}

WaveSea::WaveSea()
{
	windFrom = 230;
	Build();
}

WaveSea::~WaveSea()
{
	StopWorker();
}

void WaveSea::Build()
{
	FftParams p;
	windSpeed = windKts * kKnot;
	p.windSpeed = windSpeed;
	p.windFrom = windFrom;
	p.swellFrom = swellFrom;
	p.swellPeriod = swellPeriod;
	p.swellHeight = swellHeight;
	p.heightScale = heightScale;
	p.choppiness = choppiness;
	p.peakGamma = peakGamma;
	p.tile = tile;
	std::shared_ptr<const FftSpectrum> fresh = BuildSpectrum(p, ++generation);
	{
		std::lock_guard<std::mutex> g(lock);
		spec = fresh;
		snaps.clear();
		past.clear();
		version++;
	}
	// Snapshots for now and just after, so the first query finds the sea.
	const int64_t idx = static_cast<int64_t>(std::floor(time / kSnapDt));
	for (int64_t i = idx; i < idx + 2; i++)
	{
		auto s = std::make_shared<SeaSnapshot>();
		EvolveSnapshot(*fresh, i * kSnapDt, visuals, *s);
		Push(s);
	}
	nextIdx = idx + 2;
}

std::shared_ptr<const FftSpectrum> WaveSea::Spectrum() const
{
	std::lock_guard<std::mutex> g(lock);
	return spec;
}

double WaveSea::SignificantHeight() const
{
	std::lock_guard<std::mutex> g(lock);
	return spec ? spec->sigHeight : 0;
}

void WaveSea::Push(std::shared_ptr<const SeaSnapshot> snap)
{
	std::lock_guard<std::mutex> g(lock);
	if (!spec || snap->generation != spec->generation) return;  // from an old spectrum
	size_t at = snaps.size();
	while (at > 0 && snaps[at - 1]->t > snap->t) at--;
	if (snap->squeeze)
	{
		size_t k = past.size();
		while (k > 0 && past[k - 1].t > snap->t) k--;
		past.insert(past.begin() + k, Past{snap->t, snap->squeeze});
		while (past.size() > 14) past.erase(past.begin());
	}
	snaps.insert(snaps.begin() + at, std::move(snap));
	while (snaps.size() > kSnaps) snaps.erase(snaps.begin());
	version++;
}

void WaveSea::History(double t, const double lags[3], std::shared_ptr<const std::vector<uint16_t>> copies[3], double ages[3])
{
	std::lock_guard<std::mutex> g(lock);
	for (int n = 0; n < 3; n++)
	{
		double best = 1e30;
		copies[n].reset();
		ages[n] = lags[n];
		for (const Past& p : past)
		{
			if (p.t > t) continue;  // not yet
			const double err = std::fabs(t - p.t - lags[n]);
			if (err < best)
			{
				best = err;
				copies[n] = p.squeeze;
				ages[n] = t - p.t;
			}
		}
	}
}

// --- Making snapshots -------------------------------------------------------

void WaveSea::StartWorker()
{
	if (running) return;
	quit = false;
	running = true;
	worker = std::thread([this] { Run(); });
}

void WaveSea::StopWorker()
{
	if (!running) return;
	quit = true;
	wake.notify_all();
	if (worker.joinable()) worker.join();
	running = false;
}

bool WaveSea::NeedsWork()
{
	const double want = wanted.load();
	if (want < -1e29) return false;
	const double t = want - kSnapLead;
	const int64_t idx = nextIdx.load();
	// Time jumped (a reset, or the game was asleep): start afresh.
	if (idx * kSnapDt < t - 1 || idx * kSnapDt > t + 5) nextIdx = static_cast<int64_t>(std::ceil(t / kSnapDt));
	return nextIdx.load() * kSnapDt <= want;
}

void WaveSea::MakeNext()
{
	std::shared_ptr<const FftSpectrum> sp;
	{
		std::lock_guard<std::mutex> g(lock);
		sp = spec;
	}
	if (!sp) return;
	const int64_t idx = nextIdx.fetch_add(1);
	auto s = std::make_shared<SeaSnapshot>();
	const auto t0 = std::chrono::steady_clock::now();
	EvolveSnapshot(*sp, idx * kSnapDt, visuals.load(), *s);
	lastMs = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
	Push(std::move(s));
}

void WaveSea::Run()
{
	std::unique_lock<std::mutex> g(wakeLock);
	while (!quit)
	{
		wake.wait_for(g, std::chrono::milliseconds(20), [this] { return quit.load() || NeedsWork(); });
		if (quit) break;
		g.unlock();
		while (!quit && NeedsWork()) MakeNext();
		g.lock();
	}
}

void WaveSea::Want(double t)
{
	const double w = t + kSnapLead;
	if (running)
	{
		if (w > wanted.load())
		{
			wanted = w;
			wake.notify_one();
		}
		return;
	}
	// On our own: make what is missing now.
	wanted = w;
	while (NeedsWork()) MakeNext();
}

/** The two snapshots either side of t, like the browser's pick(). */
bool WaveSea::Pick(double t, SeaPair& out)
{
	std::lock_guard<std::mutex> g(lock);
	if (snaps.empty())
	{
		out = SeaPair();
		return false;
	}
	int i = static_cast<int>(snaps.size()) - 1;
	while (i > 0 && snaps[i]->t > t) i--;
	const auto& A = snaps[i];
	const auto& B = snaps[std::min<size_t>(i + 1, snaps.size() - 1)];
	out.a = A;
	out.b = B;
	out.before = i > 0 ? snaps[i - 1] : nullptr;
	out.after = static_cast<size_t>(i) + 2 < snaps.size() ? snaps[i + 2] : nullptr;
	const double span = B->t - A->t;
	out.f = span > 0 ? Clamp((t - A->t) / span, 0, 1) : 0;
	out.invDt = span > 0 ? 1 / span : 0;
	return true;
}

bool WaveSea::Frame(double t, SeaPair& out)
{
	Want(t);
	return Pick(t, out);
}

// --- Queries ------------------------------------------------------------------

void WaveSea::Displace(double x0, double z0, bool vel, double depth, double out[3])
{
	if (time != pickedTime || version.load() != pickedVersion)
	{
		Want(time);
		pickedVersion = version.load();
		pickedTime = time;
		Pick(time, picked);
		pickedSpec = Spectrum();
	}
	if (!picked.a || !pickedSpec)
	{
		out[0] = out[1] = out[2] = 0;
		return;
	}
	const FftSpectrum& sp = *pickedSpec;
	SampleFft(sp, picked, x0, z0, sp.ShelterScale(0, shelter), sp.ShelterScale(1, shelter), sp.ShelterScale(2, shelter), vel, depth, out);
}

double WaveSea::SampleHeight(double x, double z)
{
	// The crests are sharpened by moving water sideways: find which patch of
	// water has moved to (x, z).
	double x0 = x, z0 = z, d[3];
	for (int it = 0; it < 4; it++)
	{
		Displace(x0, z0, false, 0, d);
		x0 = x - d[0];
		z0 = z - d[2];
	}
	// The drawn surface adds the wake at the point before the sideways motion.
	const double extra = (wakeHeight ? wakeHeight(x0, z0) : 0) + (shoreHeight ? shoreHeight(x, z) : 0);
	Displace(x0, z0, false, 0, d);
	return d[1] + extra;
}

double WaveSea::SampleHeights(double x, double z, double down, double& pushing)
{
	double x0 = x, z0 = z, d[3];
	for (int it = 0; it < 4; it++)
	{
		Displace(x0, z0, false, 0, d);
		x0 = x - d[0];
		z0 = z - d[2];
	}
	// (The surf is a long wave in shallow water: felt all the way down.)
	const double extra = (wakeHeight ? wakeHeight(x0, z0) : 0) + (shoreHeight ? shoreHeight(x, z) : 0);
	Displace(x0, z0, false, 0, d);
	const double surface = d[1] + extra;
	pushing = surface;
	if (picked.a && pickedSpec)
	{
		const FftSpectrum& sp = *pickedSpec;
		double under[3];
		SampleFft(sp, picked, x0, z0, sp.ShelterScale(0, shelter) * sp.DepthFade(0, down), sp.ShelterScale(1, shelter) * sp.DepthFade(1, down),
			sp.ShelterScale(2, shelter) * sp.DepthFade(2, down), false, 0, under);
		pushing = under[1] + extra;
	}
	return surface;
}

void WaveSea::Orbital(double x, double z, double down, double& ox, double& oz)
{
	double d[3];
	Displace(x, z, true, down, d);
	ox = d[0];
	oz = d[2];
}

void WaveSea::Current(double x, double z, double& ox, double& oz)
{
	if (world) world->CurrentAt(x, z, ox, oz);
	else ox = oz = 0;
}

double WaveSea::DepthAt(double x, double z)
{
	return world ? world->ChartedDepth(x, z, &basins) : 1000;
}

void WaveSea::Trains(double x, double z, std::vector<WaveTrain>& out)
{
	(void)x;
	(void)z;
	out.clear();
	const std::shared_ptr<const FftSpectrum> sp = Spectrum();
	if (!sp) return;
	// The spectrum's height is the wind sea and the swell together. A
	// sheltered spot has a younger wind sea (shorter, from the fetch laws: the
	// peak period goes as fetch^0.33, and shelter is sqrt(fetch)) and less swell.
	const double swell = swellHeight * sp->ShelterScale(0, shelter);
	const double wind = std::sqrt(std::max(sp->sigHeight * sp->sigHeight - swellHeight * swellHeight, 0.0)) * sp->ShelterScale(1, shelter);
	const double period = sp->peakPeriod * Clamp(std::pow(Clamp(shelter, 0.0, 1.0), 0.66), 0.3, 1.0);
	if (wind > 0.01) out.push_back({wind * wind / 8, period, Wrap360(windFrom + 180)});
	if (swell > 0.01) out.push_back({swell * swell / 8, swellPeriod, Wrap360(swellFrom + 180)});
}

double WaveSea::ShelterAt(double x, double z) const
{
	if (!world) return 1;
	if (world->IsLand(x, z)) return 0;
	constexpr double kFetch = 60000, kStep = 400;
	const double U = std::max(windSpeed, 1.0);
	const double fullFetch = (17100 * U * U) / kGrav;
	const auto reach = [&](double from, double spread) {
		const double a = (from * kPi) / 180 + spread;
		const double ux = std::sin(a), uz = -std::cos(a);
		for (double t = kStep; t <= kFetch; t += kStep)
			if (world->IsLand(x + ux * t, z + uz * t)) return t;
		return -1.0;  // open sea
	};
	double swell = 0, wind = 0;
	for (double spread : {-12 * kPi / 180, 0.0, 12 * kPi / 180})
	{
		double f = reach(swellFrom, spread);
		swell += f < 0 ? 1 : 0.6 * std::pow(f / kFetch, 2);
		f = reach(windFrom, spread);
		wind += f < 0 ? 1 : std::min(1.0, std::sqrt(f / fullFetch));
	}
	const double exposure = std::max(swell / 3, 0.9 * (wind / 3));
	const double t = Clamp(world->DistanceToCoast(x, z, 150) / 150, 0, 1);
	return Clamp(exposure * t * t * (3 - 2 * t), 0, 1);
}
} // namespace ss
