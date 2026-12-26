#include "WakeSim.h"

#include "Half.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>

namespace ss
{
namespace
{
constexpr int N = kWakeN;
constexpr size_t NN = static_cast<size_t>(N) * N;
constexpr int M = N / 2;
constexpr float kDt = static_cast<float>(kWakeStep);

// The wave operator's 9 x 9 kernel, split into four separable terms (its four
// largest eigenvectors): a row filter then a column filter of 9 taps each.
// Laid out per tap (-4..4) over the four terms. (See the browser's wakesim.js.)
const float kRow[36] = {-0.01008f, -0.092214f, 0.032509f, 0.544111f, 0.01125f, 0.088965f, -0.232731f, 0.433868f, -0.128747f, -0.380466f, 0.524389f, 0.092127f,
                        0.136552f, -0.580599f, -0.371707f, -0.077879f, 0.963898f, 0.058861f, 0.251514f, 0.047929f, 0.136552f, -0.580599f, -0.371707f, -0.077879f,
                        -0.128747f, -0.380466f, 0.524389f, 0.092127f, 0.01125f, 0.088965f, -0.232731f, 0.433868f, -0.01008f, -0.092214f, 0.032509f, 0.544111f};
const float kCol[36] = {-0.009361f, 0.021107f, 0.003962f, -0.012637f, 0.010448f, -0.020363f, -0.028366f, -0.010077f, -0.119571f, 0.087084f, 0.063914f, -0.00214f,
                        0.12682f, 0.132891f, -0.045304f, 0.001809f, 0.895199f, -0.013472f, 0.030655f, -0.001113f, 0.12682f, 0.132891f, -0.045304f, 0.001809f,
                        -0.119571f, 0.087084f, 0.063914f, -0.00214f, 0.010448f, -0.020363f, -0.028366f, -0.010077f, -0.009361f, 0.021107f, 0.003962f, -0.012637f};

#ifdef WAKE_PROFILE
double gProf[6];
struct Lap
{
	std::chrono::steady_clock::time_point t = std::chrono::steady_clock::now();
	void Mark(int k)
	{
		const auto n = std::chrono::steady_clock::now();
		gProf[k] += std::chrono::duration<double, std::milli>(n - t).count();
		t = n;
	}
};
#define LAP(lap, k) lap.Mark(k)
#else
struct Lap { void Mark(int) {} };
#define LAP(lap, k) (void)0
#endif

inline float Cl(float v, float lo, float hi) { return std::max(lo, std::min(hi, v)); }
inline float Smooth(float e0, float e1, float x)
{
	const float t = Cl((x - e0) / (e1 - e0), 0.f, 1.f);
	return t * t * (3 - 2 * t);
}
inline float Frac(float v) { return v - std::floor(v); }
inline float Hash(float px, float py)
{
	float a = Frac(px * 0.1031f), b = Frac(py * 0.1031f), c = Frac(px * 0.1031f);
	const float d = a * (b + 33.33f) + b * (c + 33.33f) + c * (a + 33.33f);
	a += d;
	b += d;
	c += d;
	return Frac((a + b) * c);
}
} // namespace

struct WakeSim::State
{
	// Surface (h now, g last step), foam, hull footprint, bubble cloud, fresh churn.
	std::vector<float> h, g, f, a, cl, ch;
	std::vector<float> h2, g2, f2, a2, cl2, ch2;
	std::vector<float> rows[4];
	std::vector<float> conv;
	Hull hull;
	double cx = 0, cz = 0, ax = 0, az = 0;
	float time = 0;
	float gain = 0.35f;
	float lastGain = 0.35f;
	double wrapX = 0, wrapZ = 0;
	bool live = false;
	State()
	{
		for (auto* v : {&h, &g, &f, &a, &cl, &ch, &h2, &g2, &f2, &a2, &cl2, &ch2}) v->assign(NN, 0.f);
		for (auto& r : rows) r.assign(NN, 0.f);
		conv.assign(N, 0.f);
	}
	void Zero()
	{
		for (auto* v : {&h, &g, &f, &a, &cl, &ch, &h2, &g2, &f2, &a2, &cl2, &ch2}) std::fill(v->begin(), v->end(), 0.f);
	}
};

WakeSim::WakeSim() : state(new State) {}

WakeSim::~WakeSim()
{
	StopWorker();
}

void WakeSim::StartWorker()
{
	if (running) return;
	quit = false;
	running = true;
	worker = std::thread([this] { Run(); });
}

void WakeSim::StopWorker()
{
	if (!running) return;
	quit = true;
	wake.notify_all();
	if (worker.joinable()) worker.join();
	running = false;
}

// --- The game thread's side ---------------------------------------------------

WakeSim::Pose WakeSim::PoseOf(const Vessel& v) const
{
	const Vec3 f = Vec3(0, 0, -1).Rotated(v.q);
	const double fl = std::hypot(f.x, f.z);
	const double wet = Clamp(v.wetFrac / std::max(v.wetFrac0, 1e-3), 0.25, 1.3);
	Pose p;
	// The picture is drawn a few frames after this (the worker steps, the game
	// uploads), so aim a little ahead: the churn then starts at the stern you see.
	p.x = v.pos.x + v.vel.x * kWakeLead;
	p.z = v.pos.z + v.vel.z * kWakeLead;
	p.fx = fl > 1e-9 ? f.x / fl : 0;
	p.fz = fl > 1e-9 ? f.z / fl : -1;
	p.depth = v.def->T * wet;
	return p;
}

void WakeSim::Reset(const Vessel& v)
{
	vessel = &v;
	const double L = v.def->L;
	hull.halfL = L / 2;
	hull.halfB = v.def->B / 2;
	// A long wake behind it: room for it in the patch.
	hull.extent = Clamp(L * 7, 360, 1700);
	hull.cell = hull.extent / N;
	hull.life = Clamp(L * 0.2, 8, 30);
	hull.aerLife = Clamp(L * 0.35, 12, 45);
	hull.propT = Clamp(-v.propR.z / (L / 2), -1.1, -0.3);
	cx = std::round(v.pos.x / hull.cell) * hull.cell;
	cz = std::round(v.pos.z / hull.cell) * hull.cell;
	last = PoseOf(v);
	haveLast = true;
	splashes.clear();
	Job job;
	job.reset = true;
	job.hull = hull;
	job.cx = cx;
	job.cz = cz;
	Post(std::move(job));
}

void WakeSim::Clear()
{
	vessel = nullptr;
	haveLast = false;
	splashes.clear();
	Job job;
	job.clear = true;
	Post(std::move(job));
}

void WakeSim::Splash(double x, double z, double r, double amount)
{
	if (amount <= 0.01) return;
	if (splashes.size() < 8)
	{
		splashes.push_back({x, z, r, amount});
		return;
	}
	size_t lo = 0;
	for (size_t i = 1; i < splashes.size(); i++)
		if (splashes[i].amount < splashes[lo].amount) lo = i;
	if (splashes[lo].amount < amount) splashes[lo] = {x, z, r, amount};
}

void WakeSim::Post(Job&& job)
{
	if (!running)
	{
		Apply(job);
		Publish();
		return;
	}
	{
		std::lock_guard<std::mutex> g(lock);
		queue.push_back(std::move(job));
	}
	wake.notify_one();
}

void WakeSim::Update(double dt, const Vessel& v)
{
	// A new boat, or one that jumped (reset, or moved by hand): start afresh.
	if (&v != vessel || (haveLast && std::hypot(v.pos.x - last.x, v.pos.z - last.z) > hull.extent * 0.2)) Reset(v);
	if (running)
	{
		// The worker has fallen behind (a busy machine): drop the backlog.
		size_t pending = 0;
		{
			std::lock_guard<std::mutex> g(lock);
			for (const Job& j : queue) pending += j.steps.size();
		}
		if (pending > 12)
		{
			Reset(v);
			acc = 0;
			return;
		}
	}
	acc += dt;
	const int steps = std::min(static_cast<int>(std::floor(acc / kWakeStep)), 4);
	acc -= steps * kWakeStep;
	if (acc > kWakeStep) acc = 0;  // fell behind: drop time rather than spiral
	if (!steps) return;

	const Pose now = PoseOf(v);
	const Pose from = last;
	const double speed = std::fabs(v.speed);
	// A planing hull rides up on top of the water and pushes far less of it
	// aside than its weight at rest would suggest.
	const double plane = v.def->physics.planing != 0 ? Clamp((speed - 6) / 10, 0, 1) : 0;
	const double smoothPlane = plane * plane * (3 - 2 * plane);
	Job job;
	for (int i = 1; i <= steps; i++)
	{
		const double t = static_cast<double>(i) / steps;
		Pose p;
		p.x = from.x + (now.x - from.x) * t;
		p.z = from.z + (now.z - from.z) * t;
		p.fx = from.fx + (now.fx - from.fx) * t;
		p.fz = from.fz + (now.fz - from.fz) * t;
		p.depth = from.depth + (now.depth - from.depth) * t;
		const double fl = std::hypot(p.fx, p.fz);
		if (fl > 1e-9)
		{
			p.fx /= fl;
			p.fz /= fl;
		}
		StepIn s;
		s.now = p;
		s.prev = last;
		// Keep the boat near the middle, shifting by whole cells.
		const double lim = hull.extent * 0.12;
		if (std::fabs(p.x - cx) > lim || std::fabs(p.z - cz) > lim)
		{
			s.shiftX = static_cast<int>(std::round((p.x - cx) / hull.cell));
			s.shiftZ = static_cast<int>(std::round((p.z - cz) / hull.cell));
			cx += s.shiftX * hull.cell;
			cz += s.shiftZ * hull.cell;
		}
		s.speed = speed;
		s.thrust = v.engine * Clamp(v.propWater + 1, 0, 1);
		// Planing, she rides on her after part: her whole weight on a third of
		// her length, a pressure about 1.5 times her draft at rest on average,
		// deepest at the transom. (Spread over all of her at a quarter of her
		// draft, as before, it made waves of 2 to 3 cm behind a boat at 70 kt.)
		s.gain = 0.35;
		s.plane = smoothPlane;
		s.draft = v.def->T;
		s.wet = wetOn;
		s.wetAft = wetAft;
		s.wetFore = wetFore;
		if (i == 1)
		{
			s.splashes = static_cast<int>(std::min<size_t>(splashes.size(), 8));
			for (int k = 0; k < s.splashes; k++) s.splash[k] = splashes[k];
			splashes.clear();
		}
		job.steps.push_back(s);
		last = p;
	}
	Post(std::move(job));
}

std::shared_ptr<const WakeFrame> WakeSim::Latest() const
{
	std::lock_guard<std::mutex> g(frameLock);
	return frame;
}

double WakeSim::Sample(double x, double z) const
{
	const std::shared_ptr<const WakeFrame> f = Latest();
	if (!f || f->extent <= 0) return 0;
	const double u = (x - f->cx) / f->extent, v = (z - f->cz) / f->extent;
	const double e = std::max(std::fabs(u), std::fabs(v));
	if (e >= 0.5) return 0;
	const double fx = Clamp((u + 0.5) * M - 0.5, 0, M - 1.001), fz = Clamp((v + 0.5) * M - 0.5, 0, M - 1.001);
	const int i = static_cast<int>(fx), j = static_cast<int>(fz);
	const double tx = fx - i, tz = fz - j;
	const float* q = f->field.data();
	const double a = q[j * M + i], b = q[j * M + i + 1], c = q[(j + 1) * M + i], d = q[(j + 1) * M + i + 1];
	const double h = (a + (b - a) * tx) * (1 - tz) + (c + (d - c) * tx) * tz;
	const double t = Clamp((e - 0.4) / 0.1, 0, 1);
	return h * (1 - t * t * (3 - 2 * t));
}

// --- The worker's side --------------------------------------------------------

void WakeSim::Run()
{
	std::vector<Job> mine;
	while (!quit)
	{
		{
			std::unique_lock<std::mutex> g(lock);
			wake.wait_for(g, std::chrono::milliseconds(50), [this] { return quit.load() || !queue.empty(); });
			mine.swap(queue);
		}
		if (mine.empty()) continue;
		for (const Job& j : mine) Apply(j);
		mine.clear();
		Publish();
	}
}

void WakeSim::Apply(const Job& job)
{
	State& s = *state;
	if (job.clear)
	{
		s.Zero();
		s.live = false;
		return;
	}
	if (job.reset)
	{
		s.Zero();
		s.hull = job.hull;
		s.cx = s.ax = job.cx;
		s.cz = s.az = job.cz;
		s.live = true;
	}
	if (!s.live) return;
	const auto t0 = std::chrono::steady_clock::now();
	for (const StepIn& in : job.steps) StepOnce(in);
	if (!job.steps.empty()) lastMs = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count() / job.steps.size();
}

namespace
{
/** new(x, y) = old(x + sx, y + sz), zero where that falls outside. */
void ShiftPlane(std::vector<float>& plane, std::vector<float>& scratch, int sx, int sz)
{
	for (int y = 0; y < N; y++)
	{
		float* out = scratch.data() + static_cast<size_t>(y) * N;
		const int sy = y + sz;
		if (sy < 0 || sy >= N)
		{
			std::fill(out, out + N, 0.f);
			continue;
		}
		const float* in = plane.data() + static_cast<size_t>(sy) * N;
		const int x0 = std::max(0, -sx), x1 = std::min(N, N - sx);
		std::fill(out, out + N, 0.f);
		if (x1 > x0) std::memcpy(out + x0, in + x0 + sx, sizeof(float) * (x1 - x0));
	}
	plane.swap(scratch);
}
} // namespace

void WakeSim::StepOnce(const StepIn& in)
{
	State& s = *state;
	const Hull& hl = s.hull;
	const float cell = static_cast<float>(hl.cell);
	const float halfL = static_cast<float>(hl.halfL), halfB = static_cast<float>(hl.halfB);

	if (in.shiftX || in.shiftZ)
	{
		for (auto* pair : {&s.h, &s.g, &s.f, &s.a, &s.cl, &s.ch}) ShiftPlane(*pair, s.h2, in.shiftX, in.shiftZ);
		s.cx += in.shiftX * hl.cell;
		s.cz += in.shiftZ * hl.cell;
	}
	s.gain = static_cast<float>(in.gain);
	s.lastGain = s.gain;

	// Wave step coefficients: gentle energy loss per second.
	const float alphaDamp = 0.04f;
	const float damp = 1 + alphaDamp * kDt;
	const float cA = (2 - alphaDamp * kDt) / damp, cB = 1 / damp, cC = (9.81f * kDt * kDt) / (cell * damp);
	const float foamDecay = std::exp(-kDt / static_cast<float>(hl.life));
	const float aerDecayCloud = std::exp(-kDt / static_cast<float>(hl.aerLife)), aerDecayChurn = std::exp(-kDt / 2.5f);

	// The hull now, in metres from the patch centre.
	const float px = static_cast<float>(in.now.x - s.cx), pz = static_cast<float>(in.now.z - s.cz);
	const float fx = static_cast<float>(in.now.fx), fz = static_cast<float>(in.now.fz);
	const float depthNow = static_cast<float>(in.now.depth);
	const float speed = static_cast<float>(in.speed), thrust = static_cast<float>(in.thrust);
	// Planing: wet only from the spray root (wetFront, in halves of her length
	// from the middle) back to the transom, deepening toward it.
	const float plane = static_cast<float>(in.plane), wetFront = 1 - 1.3f * plane;
	const float churnAmt = std::fabs(thrust);
	const float washLen = 0.6f + 0.08f * speed;

	const float vlim = std::max(halfB, 1.2f * cell);  // (past this the hull is not there)
	// Where the hull and its wash can matter: a square round the hull, in cells.
	const float reach = halfL * (1.1f + washLen + 0.3f) + 4 * halfB + 3 * cell;
	const int bx0 = std::max(0, static_cast<int>(std::floor((px - reach) / cell + 0.5f * N)));
	const int bx1 = std::min(N - 1, static_cast<int>(std::ceil((px + reach) / cell + 0.5f * N)));
	const int bz0 = std::max(0, static_cast<int>(std::floor((pz - reach) / cell + 0.5f * N)));
	const int bz1 = std::min(N - 1, static_cast<int>(std::ceil((pz + reach) / cell + 0.5f * N)));
	// And the screw race, which reaches further.
	const float jetLen = halfB * (3.f + 5.f * churnAmt) + 1.5f * speed;
	const float jetReach = halfL * 1.3f + 5 * jetLen + 3 * (halfB * 0.4f + jetLen) + 3 * cell;
	const int jx0 = std::max(0, static_cast<int>(std::floor((px - jetReach) / cell + 0.5f * N)));
	const int jx1 = std::min(N - 1, static_cast<int>(std::ceil((px + jetReach) / cell + 0.5f * N)));
	const int jz0 = std::max(0, static_cast<int>(std::floor((pz - jetReach) / cell + 0.5f * N)));
	const int jz1 = std::min(N - 1, static_cast<int>(std::ceil((pz + jetReach) / cell + 0.5f * N)));

	[[maybe_unused]] Lap lap;
	// --- Row pass: the surface (plus the hull's pressure) through the four row filters.
	{
		float tb[N + 8];
		for (int y = 0; y < N; y++)
		{
			const float* hh = s.h.data() + static_cast<size_t>(y) * N;
			const float* aa = s.a.data() + static_cast<size_t>(y) * N;
			for (int i = 0; i < 4; i++) tb[i] = tb[N + 4 + i] = 0.f;
			for (int x = 0; x < N; x++) tb[4 + x] = hh[x] + s.gain * aa[x];
			for (int k = 0; k < 4; k++)
			{
				float* out = s.rows[k].data() + static_cast<size_t>(y) * N;
				float w[9];
				for (int i = 0; i < 9; i++) w[i] = kRow[i * 4 + k];
				for (int x = 0; x < N; x++)
				{
					float sum = 0;
					for (int i = 0; i < 9; i++) sum += w[i] * tb[x + i];
					out[x] = sum;
				}
			}
		}
	}

	LAP(lap, 0);
	// --- Waves, foam and the hull.
	const bool all = in.wet && in.wetAft <= -1 && in.wetFore >= 1;
	const float after = static_cast<float>(in.wetAft), fore = static_cast<float>(in.wetFore), wetSpan = std::max(fore - after, 0.05f);
	const float time = s.time;
	for (int y = 0; y < N; y++)
	{
		// The column pass for this row.
		float* conv = s.conv.data();
		std::fill(conv, conv + N, 0.f);
		for (int j = -4; j <= 4; j++)
		{
			const int yy = y + j;
			if (yy < 0 || yy >= N) continue;
			for (int k = 0; k < 4; k++)
			{
				const float w = kCol[(j + 4) * 4 + k];
				const float* r = s.rows[k].data() + static_cast<size_t>(yy) * N;
				for (int x = 0; x < N; x++) conv[x] += w * r[x];
			}
		}
		const bool rowNear = y >= bz0 && y <= bz1;
		const float cy = (y + 0.5f - 0.5f * N) * cell;
		for (int x = 0; x < N; x++)
		{
			const size_t i = static_cast<size_t>(y) * N + x;
			const float hs = s.h[i], hg = s.g[i], fs = s.f[i], as = s.a[i];
			const float hxm = x > 0 ? s.h[i - 1] : 0.f, hxp = x < N - 1 ? s.h[i + 1] : 0.f;
			const float hzm = y > 0 ? s.h[i - N] : 0.f, hzp = y < N - 1 ? s.h[i + N] : 0.f;
			const float fxm = x > 0 ? s.f[i - 1] : 0.f, fxp = x < N - 1 ? s.f[i + 1] : 0.f;
			const float fzm = y > 0 ? s.f[i - N] : 0.f, fzp = y < N - 1 ? s.f[i + N] : 0.f;

			// Wave step. The last term is a faint pull back to sea level.
			float hn = hs * cA - hg * cB - cC * conv[x] - 2e-4f * hs;
			float hold = hs;

			// Soak up waves near the edges of the patch so nothing bounces back.
			const float ex = std::fabs(x + 0.5f - 0.5f * N) / (0.5f * N), ez = std::fabs(y + 0.5f - 0.5f * N) / (0.5f * N);
			const float em = std::max(ex, ez);
			if (em > 0.8f)
			{
				const float edge = Smooth(0.8f, 1.f, em);
				hn *= 1 - 0.06f * edge;
				hold *= 1 - 0.06f * edge;
			}

			// Foam: drifts a little, decays; steep breaking slopes spill.
			const float spread = 0.25f * (fxm + fxp + fzm + fzp);
			float foam = (fs + (spread - fs) * 0.05f) * foamDecay;
			const float gx = hxp - hxm, gz = hzp - hzm;
			const float slope = std::sqrt(gx * gx + gz * gz) / (2 * cell);
			if (slope > 0.42f) foam += Smooth(0.42f, 0.75f, slope) * Smooth(0.f, 0.3f, hs) * kDt * 2;

			float fN = 0;
			if (rowNear && x >= bx0 && x <= bx1)
			{
				const float cxm = (x + 0.5f - 0.5f * N) * cell;
				const float dx = cxm - px, dz = cy - pz;
				const float t = (dx * fx + dz * fz) / halfL;
				const float v = dx * -fz + dz * fx;
				// The hull: fine entry at the bow, full body, a square transom.
				if (std::fabs(t) < 1.f && std::fabs(v) < vlim)
				{
					float hw = t > 0 ? halfB * std::sqrt(1 - t * t) : halfB * std::pow(1 - std::pow(-t, 8.f), 0.125f);
					hw = std::max(hw, 1.2f * cell);
					const float across = Cl(1 - (v / hw) * (v / hw), 0.f, 1.f);
					const float ends = Smooth(1.f, 0.85f, t) * Smooth(-1.f, -0.97f, t);
					fN = depthNow * Smooth(0.f, 1.f, across) * ends;
					if (plane > 0)
					{
						const float wedge = static_cast<float>(in.draft) * 3.0f * Cl((wetFront - t) / (wetFront + 1), 0.f, 1.f) * Smooth(0.f, 1.f, across) * ends;
						fN += (wedge - fN) * plane;
					}
				}
				const float delta = fN - as;
				const float rel = fN / std::max(depthNow, 1e-3f);
				// Churn where the hull cuts the surface, most of all at the bow.
				// Only the part of her in the water does (SetWet): its fore end is
				// the bow, wherever along her that is.
				float skin = rel > 0 ? 1 - Smooth(0.05f, 0.6f, rel) : 0.f;
				if (!all) skin *= in.wet ? Smooth(after - 0.08f, after, t) * Smooth(fore + 0.08f, fore, t) : 0.f;
				const float bow = Smooth(-0.3f, 0.8f, all ? t : 2 * (t - after) / wetSpan - 1);
				foam += skin * Smooth(0.4f, 4.f, speed) * kDt * (0.3f + 2 * bow);
				// The hull heaving in and out of the water churns it too, but a
				// boat pitching in a seaway is not a blender: cap it.
				foam += std::min(std::fabs(delta) * s.gain * 0.3f, kDt * 1.5f);
				// Propeller wash: a widening, turbulent strip behind the transom.
				const float behind = -1 - t;
				if (behind >= 0 && behind < washLen)
				{
					const float washW = halfB * (0.45f + 0.35f * behind);
					const float wash = (1 - Smooth(0.f, washLen, behind)) * (1 - Smooth(0.6f * washW, washW, std::fabs(v)));
					foam += wash * churnAmt * kDt * 2;
					// Turbulence breaks up passing waves and roughens the surface a little.
					hn *= 1 - 0.02f * wash * churnAmt;
					hn += wash * churnAmt * (Hash(static_cast<float>(x) + Frac(time) * 97, static_cast<float>(y) + Frac(time) * 97) - 0.5f) * 0.015f *
					      Cl(halfB / 6, 0.3f, 1.5f);
				}
			}
			else if (as != 0) foam += std::min(std::fabs(as) * s.gain * 0.3f, kDt * 1.5f);

			s.h2[i] = Cl(hn, -4.f, 4.f);
			s.g2[i] = hold;
			s.f2[i] = foam;
			s.a2[i] = fN;
		}
	}

	LAP(lap, 1);
	// White water thrown down by the bow (and anything else that slams).
	for (int k = 0; k < in.splashes; k++)
	{
		const float sx = static_cast<float>(in.splash[k].x - s.cx), sz = static_cast<float>(in.splash[k].z - s.cz);
		const float r = std::max(static_cast<float>(in.splash[k].r), 0.5f);
		const int x0 = std::max(0, static_cast<int>(std::floor((sx - r) / cell + 0.5f * N))), x1 = std::min(N - 1, static_cast<int>(std::ceil((sx + r) / cell + 0.5f * N)));
		const int y0 = std::max(0, static_cast<int>(std::floor((sz - r) / cell + 0.5f * N))), y1 = std::min(N - 1, static_cast<int>(std::ceil((sz + r) / cell + 0.5f * N)));
		for (int y = y0; y <= y1; y++)
			for (int x = x0; x <= x1; x++)
			{
				const float dx = (x + 0.5f - 0.5f * N) * cell - sx, dz = (y + 0.5f - 0.5f * N) * cell - sz;
				const float d = std::hypot(dx, dz) / r;
				s.f2[static_cast<size_t>(y) * N + x] += static_cast<float>(in.splash[k].amount) * (1 - Smooth(0.3f, 1.f, d)) * (0.6f + 0.4f * Hash(x + sx, y + sz));
			}
	}
	for (size_t i = 0; i < NN; i++) s.f2[i] = Cl(s.f2[i], 0.f, 1.f);

	// --- Bubbles: a slower layer. The screws (and a little the hull) beat air
	// into the water; the cloud under the surface is what turns a ship's track
	// milky turquoise long after the white foam has broken up.
	const float dir = thrust >= 0 ? 1.f : -1.f;
	const float propT = static_cast<float>(hl.propT);
	for (int y = 0; y < N; y++)
	{
		const bool rowJet = y >= jz0 && y <= jz1;
		const float cy = (y + 0.5f - 0.5f * N) * cell;
		for (int x = 0; x < N; x++)
		{
			const size_t i = static_cast<size_t>(y) * N + x;
			const float nbc = 0.25f * ((x > 0 ? s.cl[i - 1] : 0.f) + (x < N - 1 ? s.cl[i + 1] : 0.f) + (y > 0 ? s.cl[i - N] : 0.f) + (y < N - 1 ? s.cl[i + N] : 0.f));
			const float nbh = 0.25f * ((x > 0 ? s.ch[i - 1] : 0.f) + (x < N - 1 ? s.ch[i + 1] : 0.f) + (y > 0 ? s.ch[i - N] : 0.f) + (y < N - 1 ? s.ch[i + N] : 0.f));
			float cloud = (s.cl[i] + (nbc - s.cl[i]) * 0.1f) * aerDecayCloud;  // spreads out sideways as it rises and fades
			float churn = (s.ch[i] + (nbh - s.ch[i]) * 0.15f) * aerDecayChurn;
			if (rowJet && x >= jx0 && x <= jx1)
			{
				const float cxm = (x + 0.5f - 0.5f * N) * cell;
				const float dx = cxm - px, dz = cy - pz;
				const float t = (dx * fx + dz * fz) / halfL;
				const float v = dx * -fz + dz * fx;
				// The screw race: a jet that widens as it leaves the propeller
				// (about 1 in 5), aft when going ahead, forward going astern.
				const float xj = (propT - t) * dir * halfL;
				const float w = halfB * 0.4f + 0.2f * std::max(xj, 0.f);
				const float q = 2 * (v / w) * (v / w);
				if (xj > -0.6f * halfB && xj < 7 * jetLen && q < 14.f)
				{
					const float jet = Smooth(-0.6f * halfB, 0.2f * halfB, xj) * std::exp(-std::max(xj, 0.f) / jetLen - q);
					cloud += jet * churnAmt * kDt * 1.6f;
					churn += jet * churnAmt * (1 - Smooth(0.f, jetLen * 0.6f, xj)) * kDt * 5;
				}
				// Water dragged and broken along the hull leaves a fainter cloud.
				if (std::fabs(t) <= 1.f && speed > 1.f && std::fabs(v) < halfB + 1.5f + 0.3f * halfB + 1.f)
				{
					const float hw = halfB * std::sqrt(std::max(1 - t * t, 0.f));
					const float side = 1 - Smooth(0.f, 1.5f + 0.3f * halfB, std::fabs(std::fabs(v) - hw));
					cloud += side * Smooth(1.f, 6.f, speed) * kDt * 0.25f * (0.3f + Smooth(0.2f, 0.9f, t));
				}
			}
			s.cl2[i] = Cl(cloud, 0.f, 1.f);
			s.ch2[i] = Cl(churn, 0.f, 1.f);
		}
	}

	LAP(lap, 2);
	s.h.swap(s.h2);
	s.g.swap(s.g2);
	s.f.swap(s.f2);
	s.a.swap(s.a2);
	s.cl.swap(s.cl2);
	s.ch.swap(s.ch2);
	s.time += kDt;
}

void WakeSim::Publish()
{
	State& s = *state;
	auto out = std::make_shared<WakeFrame>();
	out->number = ++published;
	if (!s.live)
	{
		std::lock_guard<std::mutex> g(frameLock);
		frame = std::move(out);
		return;
	}
	out->cx = s.cx;
	out->cz = s.cz;
	out->extent = s.hull.extent;
	out->boilScale = Clamp(s.hull.halfB * 2 * 0.22, 0.7, 6);
	const double P = 8192;  // the foam patterns repeat this far apart
	out->ax = std::fmod(std::fmod(s.cx - s.ax, P) + P, P);
	out->az = std::fmod(std::fmod(s.cz - s.az, P) + P, P);
	out->tex.resize(NN * 4);
	out->field.assign(static_cast<size_t>(M) * M, 0.f);
	const float gain = s.gain;
	std::vector<float>& eff = s.conv;  // (one row at a time)
	std::vector<float> rowEff(N);
	for (int y = 0; y < N; y++)
	{
		for (int x = 0; x < N; x++)
		{
			const size_t i = static_cast<size_t>(y) * N + x;
			// The surface plus the hull's pressure at its edge: as it is drawn.
			const float e = s.h[i] + gain * std::min(s.a[i], 0.6f);
			rowEff[x] = e;
			uint16_t* o = out->tex.data() + i * 4;
			o[0] = FloatToHalf(e);
			o[1] = FloatToHalf(s.f[i]);
			o[2] = FloatToHalf(s.cl[i]);
			o[3] = FloatToHalf(s.ch[i]);
		}
		float* fld = out->field.data() + static_cast<size_t>(y / 2) * M;
		for (int x = 0; x < N; x++) fld[x / 2] += 0.25f * rowEff[x];
	}
	(void)eff;
	std::lock_guard<std::mutex> g(frameLock);
	frame = std::move(out);
}
#ifdef WAKE_PROFILE
void WakeProfile(double out[6]) { for (int i = 0; i < 6; i++) out[i] = gProf[i]; }
#endif
} // namespace ss
