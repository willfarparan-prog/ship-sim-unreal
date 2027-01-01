// The game's sea: the browser's FFT ocean (see FftSea.h). The boats read
// heights and water velocities from the same snapshots the water material draws,
// a few times a second ahead of now, interpolated in between (the browser does
// the same with copies read back from the GPU).
//
// Used on its own (the parity tools) it makes each snapshot when it is first
// wanted. In the game, StartWorker() moves that to another thread.
#pragma once

#include "FftSea.h"
#include "Sea.h"
#include "Surf.h"
#include "World.h"

#include <atomic>
#include <condition_variable>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

namespace ss
{
struct SeaState
{
	const char* name;
	double windKts, heightScale, choppiness, swellHeight, swellPeriod;
};
constexpr int kSeaStates = 4;
extern const SeaState kSeaPresets[kSeaStates];

class WaveSea : public Sea
{
public:
	const World* world = nullptr;
	/** Marinas dredged for a job, on top of the charted channels. */
	std::vector<Basin> basins;
	double windKts = 18, heightScale = 1, choppiness = 0.75, swellHeight = 1.2, swellPeriod = 11, swellFrom = 260;
	double peakGamma = 3.3;  // FftParams::peakGamma
	/** The size of the biggest FFT tile (m); 0 chooses it from the wind and the swell. */
	double tile = 0;
	/** How much of the open-sea waves reach the spot being sampled (0..1). */
	double shelter = 1;
	/** Waves the boats make, m at a world point (the wake simulation); optional. */
	std::function<double(double, double)> wakeHeight;
	/** The surf on the beaches, m at a world point (Surf.h); optional. */
	std::function<double(double, double)> shoreHeight;
	/** The surf's height and period for this sea (set by the game as the sea changes). */
	surf::Params surfParams;

	WaveSea();
	~WaveSea() override;
	WaveSea(const WaveSea&) = delete;
	WaveSea& operator=(const WaveSea&) = delete;

	/** Rebuild the spectrum after changing the wind or the swell. */
	void Build();
	/** Shelter from the land at (x, z): fetch upwind, and the beach. */
	double ShelterAt(double x, double z) const;
	/** Significant wave height of the open sea (m). */
	double SignificantHeight() const;

	/** Also make what the water material reads (slopes, the squeeze, mips). */
	void SetVisuals(bool on) { visuals = on; }
	/** Make the snapshots on another thread. */
	void StartWorker();
	void StopWorker();
	/** The snapshots round `t` and how far between them, for drawing. */
	bool Frame(double t, SeaPair& out);
	std::shared_ptr<const FftSpectrum> Spectrum() const;
	/** The squeeze copy nearest each look-back time (seconds before t), and how
	 *  long ago it was taken; null where there is none. For the foam. */
	void History(double t, const double lags[3], std::shared_ptr<const std::vector<uint16_t>> copies[3], double ages[3]);
	/** Milliseconds of CPU the last snapshot took (for the readout). */
	double LastSnapshotMs() const { return lastMs.load(); }

	double SampleHeight(double x, double z) override;
	double SampleHeights(double x, double z, double down, double& pushing) override;
	void Orbital(double x, double z, double down, double& ox, double& oz) override;
	void Current(double x, double z, double& ox, double& oz) override;
	double DepthAt(double x, double z) override;
	/** The wind sea and the swell, each as tall as the shelter at (x, z) lets it be. */
	void Trains(double x, double z, std::vector<WaveTrain>& out) override;

private:
	std::shared_ptr<const FftSpectrum> spec;
	mutable std::mutex lock;
	std::vector<std::shared_ptr<const SeaSnapshot>> snaps;  // oldest first
	struct Past { double t; std::shared_ptr<const std::vector<uint16_t>> squeeze; };
	std::vector<Past> past;                                  // oldest first
	std::atomic<uint32_t> version{0};
	uint32_t generation = 0;
	std::atomic<bool> visuals{false};
	// For the boats' queries: the pair at the last time asked.
	SeaPair picked;
	std::shared_ptr<const FftSpectrum> pickedSpec;
	double pickedTime = -1e30;
	uint32_t pickedVersion = ~0u;
	// The worker.
	std::thread worker;
	std::condition_variable wake;
	std::mutex wakeLock;
	std::atomic<bool> quit{false};
	std::atomic<bool> running{false};
	std::atomic<double> wanted{-1e30};
	std::atomic<int64_t> nextIdx{0};
	std::atomic<double> lastMs{0};

	void Want(double t);
	bool Pick(double t, SeaPair& out);
	bool NeedsWork();
	void MakeNext();
	void Push(std::shared_ptr<const SeaSnapshot> snap);
	void Displace(double x0, double z0, bool vel, double depth, double out[3]);
	void Run();
};
} // namespace ss
