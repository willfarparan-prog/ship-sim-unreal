// The boat's wake: a patch of water that follows the boat you are driving, in
// which the hull makes real waves (the browser's src/water/wakesim.js, here on
// the CPU on a worker thread).
//
// The height obeys a linear deep-water wave equation (the "iWave" scheme):
// h_next = h A - h_prev B - C (K h), where K is a 9 x 9 convolution standing in
// for the vertical-derivative operator, which is what makes deep water
// dispersive, which is what makes a wake the classic V with feathered
// diverging and transverse waves. The hull presses on the water like a moving
// patch of pressure shaped like its waterplane. Two more layers ride along:
// foam (churned up along the hull, by breaking slopes and by the propeller
// wash) and bubbles (a cloud under the surface, and the boil behind the screws).
//
// The boats float on the same field the water material draws: Sample().
#pragma once

#include "SimMath.h"
#include "Vessel.h"

#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>

namespace ss
{
constexpr int kWakeN = 512;          // cells across the patch
constexpr double kWakeStep = 1.0 / 30;
constexpr double kWakeLead = 0.06;   // s: how far ahead of the boat the sim aims (see PoseOf)

/** What the water material and the boats read, after each batch of steps. */
struct WakeFrame
{
	double cx = 0, cz = 0, extent = 0;  // the patch (world metres)
	double ax = 0, az = 0;              // patch centre from the foam pattern's origin, wrapped (m)
	double boilScale = 2;               // size of the boils behind the screws (m)
	/** Half-float RGBA, kWakeN squared: height (surface plus hull pressure at its edge), foam, bubble cloud, boil. */
	std::vector<uint16_t> tex;
	/** The height at half the resolution, m. */
	std::vector<float> field;
	uint32_t number = 0;
};

class WakeSim
{
public:
	WakeSim();
	~WakeSim();
	WakeSim(const WakeSim&) = delete;
	WakeSim& operator=(const WakeSim&) = delete;

	/** Make the steps on another thread (without it, Update does them itself). */
	void StartWorker();
	void StopWorker();

	/** Advance by a frame of dt seconds with `v` as the boat that makes the wake. */
	void Update(double dt, const Vessel& v);
	/** The part of her length in the water (HullLine's aft and fore), where alone she churns foam; all of it unless told. */
	void SetWet(bool wet, double aft, double fore) { wetOn = wet; wetAft = aft; wetFore = fore; }
	/** Stop making a wake (and drop what is there). */
	void Clear();
	/** White water laid on the sea round world (x, z), radius r (m), amount 0..1. */
	void Splash(double x, double z, double r, double amount);

	std::shared_ptr<const WakeFrame> Latest() const;
	/** Height of the simulated waves at a world point (m); zero outside the patch. */
	double Sample(double x, double z) const;
	/** Milliseconds of CPU the last step took. */
	double LastStepMs() const { return lastMs.load(); }

private:
	struct Pose { double x = 0, z = 0, fx = 0, fz = -1, depth = 1; };
	struct Splashed { double x, z, r, amount; };
	struct Hull { double halfL = 10, halfB = 3, propT = -0.9, life = 10, aerLife = 20, cell = 1, extent = 400; };
	struct StepIn
	{
		Pose now, prev;
		double speed = 0, thrust = 0, gain = 0.35;
		double plane = 0;  // 0 displacement .. 1 fully planing (only the after part is wet)
		double draft = 1;  // her draft at rest (m)
		bool wet = true;   // in the water at all, and the part of her that is (shares of half her length)
		double wetAft = -1, wetFore = 1;
		int shiftX = 0, shiftZ = 0;
		int splashes = 0;
		Splashed splash[8];
	};
	struct Job
	{
		bool reset = false;
		bool clear = false;
		Hull hull;
		double cx = 0, cz = 0;
		std::vector<StepIn> steps;
	};

	// --- Game thread side ---
	const Vessel* vessel = nullptr;
	Hull hull;
	double cx = 0, cz = 0;          // patch centre, as of the steps queued so far
	Pose last;
	bool haveLast = false;
	double acc = 0;
	std::vector<Splashed> splashes;
	bool wetOn = true;
	double wetAft = -1, wetFore = 1;
	void Reset(const Vessel& v);
	Pose PoseOf(const Vessel& v) const;
	void Post(Job&& job);

	// --- Worker side ---
	struct State;
	std::unique_ptr<State> state;
	void Apply(const Job& job);
	void StepOnce(const StepIn& in);
	void Publish();
	void Run();

	std::thread worker;
	std::mutex lock;
	std::condition_variable wake;
	std::vector<Job> queue;
	std::atomic<bool> quit{false};
	std::atomic<bool> running{false};
	std::atomic<double> lastMs{0};
	mutable std::mutex frameLock;
	std::shared_ptr<const WakeFrame> frame;
	uint32_t published = 0;
};
} // namespace ss
