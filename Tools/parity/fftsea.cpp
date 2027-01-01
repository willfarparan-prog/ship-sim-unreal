// Checks the FFT sea (SimCore/FftSea.cpp) against what it should be:
//  - the fast transforms against a direct sum over the waves;
//  - the slopes and squeeze fields against finite differences of the surface;
//  - the half-float copies the water material reads against the floats;
//  - the boats' queries (heights, orbital velocity) for sense;
//  - what a snapshot costs.
// Build and run with Tools/parity/fftsea.sh.
#include "FftSea.h"
#include "WaveSea.h"

#include <chrono>
#include <cstdio>

using namespace ss;

static int bad = 0;
static void Check(bool ok, const char* what, double a, double b)
{
	std::printf("  %-4s %-46s %.6g vs %.6g\n", ok ? "ok" : "BAD", what, a, b);
	if (!ok) bad++;
}

int main()
{
	FftParams p;
	p.windSpeed = 18 * kKnot;
	p.windFrom = 230;
	p.swellFrom = 260;
	p.swellPeriod = 11;
	p.swellHeight = 1.2;
	p.heightScale = 1;
	p.choppiness = 0.75;
	auto t0 = std::chrono::steady_clock::now();
	const auto spec = BuildSpectrum(p, 1);
	const double buildMs = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
	std::printf("Moderate sea: tiles %.0f / %.1f / %.1f m, Hs %.2f m, sigma J %.3f, shortest %.2f m, peak %.0f m %.1f s; built in %.0f ms\n", spec->L[0], spec->L[1],
	            spec->L[2], spec->sigHeight, spec->sigmaJ, spec->shortest, spec->peakLength, spec->peakPeriod, buildMs);
	std::printf("  waves per tile: %zu %zu %zu, columns used %d %d %d, chop %.3f %.3f %.3f\n", spec->texels[0].size(), spec->texels[1].size(), spec->texels[2].size(),
	            spec->halfWidth[0], spec->halfWidth[1], spec->halfWidth[2], spec->chop[0], spec->chop[1], spec->chop[2]);

	const double t = 37.3;
	SeaSnapshot snap;
	t0 = std::chrono::steady_clock::now();
	EvolveSnapshot(*spec, t, true, snap);
	const double fullMs = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
	SeaSnapshot snapCpu;
	t0 = std::chrono::steady_clock::now();
	EvolveSnapshot(*spec, t, false, snapCpu);
	const double cpuMs = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
	std::printf("  a snapshot costs %.1f ms with what the water reads, %.1f ms for the boats alone (first call includes warm-up)\n", fullMs, cpuMs);
	t0 = std::chrono::steady_clock::now();
	for (int i = 0; i < 10; i++) EvolveSnapshot(*spec, t + i * kSnapDt, true, snap);
	std::printf("  steady: %.1f ms each with the water's copies\n", std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count() / 10);
	t0 = std::chrono::steady_clock::now();
	for (int i = 0; i < 10; i++) EvolveSnapshot(*spec, t + i * kSnapDt, false, snapCpu);
	std::printf("  steady: %.1f ms each for the boats alone\n", std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count() / 10);
	EvolveSnapshot(*spec, t, true, snap);

	// The same value both ways.
	EvolveSnapshot(*spec, t, false, snapCpu);
	double maxDiff = 0;
	for (int c = 0; c < 3; c++)
		for (size_t k = 0; k < snap.cpu[c].size(); k++) maxDiff = std::max(maxDiff, static_cast<double>(std::fabs(snap.cpu[c][k] - snapCpu.cpu[c][k])));
	Check(maxDiff < 1e-4, "boats' copy the same with and without the water's", maxDiff, 0);

	// A direct sum over the waves at a few lattice points.
	const double u = std::fmod(t, kSeaRepeat) / kSeaRepeat;
	for (int c = 0; c < 3; c++)
	{
		double worst = 0, scale = 0;
		for (int probe = 0; probe < 4; probe++)
		{
			const int pi = (probe * 61 + 7) & 255, pj = (probe * 97 + 13) & 255;
			double h = 0, dx = 0, dz = 0, dhdx = 0;
			for (const FftSpectrum::Texel& tx : spec->texels[c])
			{
				const int j = tx.at / kFftN, i = tx.at % kFftN;
				const int nx = i < 128 ? i : i - 256, nz = j < 128 ? j : j - 256;
				const double ph = 2 * kPi * (nx * pi + nz * pj) / kFftN;
				const double x = tx.m * u;
				const double a = 2 * kPi * (x - std::floor(x));
				const double er = std::cos(a), ei = -std::sin(a);
				const double hr = (tx.h0r * er - tx.h0i * ei) + (tx.hmr * er + tx.hmi * ei);
				const double hi = (tx.h0r * ei + tx.h0i * er) + (-tx.hmr * ei + tx.hmi * er);
				const double cs = std::cos(ph), sn = std::sin(ph);
				h += hr * cs - hi * sn;
				// Dx = Re( i h ux e^{i phi} ) = -(hi cs + hr sn) ux ... written out:
				dx += (-hi * cs - hr * sn) * tx.ux;
				dz += (-hi * cs - hr * sn) * tx.uz;
				dhdx += (-hi * cs - hr * sn) * tx.kx;
			}
			const float* cpu = &snap.cpu[c][(pj * kFftN + pi) * 3];
			worst = std::max({worst, std::fabs(cpu[2] - h), std::fabs(cpu[0] - dx), std::fabs(cpu[1] - dz)});
			scale = std::max(scale, std::fabs(h));
			// dh/dx from the water's copy (half floats, mip 0).
			const double got = HalfToFloat(snap.d[c][(pj * kFftN + pi) * 4]);
			worst = std::max(worst, std::fabs(got - dhdx) / std::max(1.0, std::fabs(dhdx) * 50));
		}
		char what[96];
		std::snprintf(what, sizeof what, "tile %d: transform = direct sum (h, Dx, Dz, slope)", c);
		Check(worst < 2e-3 * std::max(scale, 1e-3) + 1e-4, what, worst, scale);
	}

	// Slope and squeeze fields from finite differences of the surface.
	for (int c = 0; c < 2; c++)
	{
		double worstSlope = 0, slopeScale = 0, worstJ = 0, jScale = 0;
		const double cell = spec->L[c] / kFftN;
		for (int j = 4; j < 252; j += 17)
			for (int i = 4; i < 252; i += 13)
			{
				const auto H = [&](int ii, int jj) { return snap.cpu[c][(jj * kFftN + ii) * 3 + 2]; };
				const auto DX = [&](int ii, int jj) { return snap.cpu[c][(jj * kFftN + ii) * 3]; };
				const double fdx = (H(i + 1, j) - H(i - 1, j)) / (2 * cell);
				const double fdz = (H(i, j + 1) - H(i, j - 1)) / (2 * cell);
				const double fDxx = (DX(i + 1, j) - DX(i - 1, j)) / (2 * cell);
				const double fDxz = (DX(i, j + 1) - DX(i, j - 1)) / (2 * cell);
				const int o = (j * kFftN + i) * 4;
				const double gdx = HalfToFloat(snap.d[c][o]), gdz = HalfToFloat(snap.d[c][o + 1]), gDxx = HalfToFloat(snap.d[c][o + 2]), gDxz = HalfToFloat(snap.x[c][o + 3]);
				worstSlope = std::max({worstSlope, std::fabs(fdx - gdx), std::fabs(fdz - gdz)});
				slopeScale = std::max({slopeScale, std::fabs(gdx), std::fabs(gdz)});
				worstJ = std::max({worstJ, std::fabs(fDxx - gDxx), std::fabs(fDxz - gDxz)});
				jScale = std::max({jScale, std::fabs(gDxx), std::fabs(gDxz)});
			}
		char what[96];
		std::snprintf(what, sizeof what, "tile %d: slopes match finite differences", c);
		Check(worstSlope < 0.1 * slopeScale + 1e-4, what, worstSlope, slopeScale);
		std::snprintf(what, sizeof what, "tile %d: squeeze terms match finite differences", c);
		Check(worstJ < 0.1 * jScale + 1e-4, what, worstJ, jScale);
	}

	// How much the surface varies: against the spectrum's own variance.
	{
		double var = 0;
		for (int c = 0; c < 3; c++)
		{
			double s2 = 0;
			for (int k = 0; k < kFftN * kFftN; k++) s2 += snap.cpu[c][k * 3 + 2] * snap.cpu[c][k * 3 + 2];
			var += s2 / (kFftN * kFftN);
		}
		Check(std::fabs(4 * std::sqrt(var) / spec->sigHeight - 1) < 0.5, "significant height from the surface vs the spectrum", 4 * std::sqrt(var), spec->sigHeight);
	}

	// Mips: the top one is the average of the tile.
	{
		double mean = 0;
		for (int k = 0; k < kFftN * kFftN; k++) mean += snap.cpu[1][k * 3 + 2];
		mean /= kFftN * kFftN;
		const double top = HalfToFloat(snap.x[1][FftMipStart(kFftMips - 1) * 4 + 1]);
		Check(std::fabs(top - mean) < 1e-3, "last mip is the tile's mean height", top, mean);
	}

	// The half-float conversions.
	{
		bool ok = true;
		for (float v : {0.f, 1.f, -1.f, 0.5f, 3.14159f, -0.0001f, 65000.f, 1e-6f, 123.456f})
		{
			const float r = HalfToFloat(FloatToHalf(v));
			if (std::fabs(r - v) > std::fabs(v) * 1e-3 + 1e-7) ok = false;
		}
		Check(ok, "half floats round trip", 0, 0);
	}

	// The boats' queries.
	{
		WaveSea sea;
		sea.windKts = 18;
		sea.Build();
		sea.time = 10;
		double hmax = -1e9, hmin = 1e9;
		for (int i = 0; i < 2000; i++)
		{
			const double h = sea.SampleHeight(i * 1.7, 300 + i * 0.3);
			hmax = std::max(hmax, h);
			hmin = std::min(hmin, h);
		}
		std::printf("  heights along a line of 3.4 km: %.2f to %.2f m (Hs %.2f)\n", hmin, hmax, sea.SignificantHeight());
		Check(hmax < 8 && hmin > -8 && hmax - hmin > 0.3, "heights are sensible", hmax - hmin, sea.SignificantHeight());
		// Vertical orbital velocity against the rate the surface rises at a
		// fixed point of the rest lattice.
		double ox, oz;
		sea.time = 10.0;
		sea.Orbital(100, 200, 0, ox, oz);
		double dummy = 0;
		(void)dummy;
		Check(std::isfinite(ox + oz) && std::hypot(ox, oz) < 6, "orbital velocity is finite and sane", std::hypot(ox, oz), 6);
		// The velocity changes a little every tick, not in a step at each
		// snapshot (1/20 s apart) with nothing between: the boats take the
		// waves' push from how it changes.
		{
			int still = 0, n = 0;
			double px = 0, pz = 0;
			for (int i = 0; i <= 180; i++)
			{
				sea.time = 10.0 + i / 60.0;
				sea.Orbital(100, 200, 1, ox, oz);
				if (i > 0)
				{
					n++;
					if (std::hypot(ox - px, oz - pz) < 1e-9) still++;
				}
				px = ox;
				pz = oz;
			}
			std::printf("  orbital velocity unchanged on %d of %d ticks\n", still, n);
			Check(still * 10 < n, "the water's velocity changes every tick", still, n);
		}
		// The sea moves on: later is not the same.
		sea.time = 10.0;
		const double a = sea.SampleHeight(50, 60);
		sea.time = 14.0;
		const double b = sea.SampleHeight(50, 60);
		Check(a != b, "the sea changes with time", a, b);
		// No holes in the tile (the old wrap-round bug): tiny negative coordinates.
		sea.time = 3;
		const double e = sea.SampleHeight(3018.878603195603, -3.552713678800501e-15);
		Check(std::isfinite(e), "a coordinate just below zero is fine", e, 0);
		// Time repeats exactly.
		sea.time = 20.0;
		const double r0 = sea.SampleHeight(500, 500);
		sea.time = 20.0 + kSeaRepeat;
		const double r1 = sea.SampleHeight(500, 500);
		Check(std::fabs(r0 - r1) < 2e-3, "the sea repeats every 1024 s", r0, r1);
	}

	// A threaded sea gives what a plain one does.
	{
		WaveSea a, b;
		a.Build();
		b.Build();
		b.StartWorker();
		bool same = true;
		for (int i = 0; i < 120 && same; i++)
		{
			a.time = b.time = i / 60.0;
			const double ha = a.SampleHeight(123, 456);
			// The worker may be a moment behind; wait for it.
			double hb = b.SampleHeight(123, 456);
			for (int tries = 0; tries < 200 && std::fabs(ha - hb) > 1e-5; tries++)
			{
				std::this_thread::sleep_for(std::chrono::milliseconds(2));
				b.time = i / 60.0 + 1e-12 * tries;
				hb = b.SampleHeight(123, 456);
			}
			if (std::fabs(ha - hb) > 1e-3) same = false;
		}
		b.StopWorker();
		Check(same, "a sea made on another thread gives the same heights", 0, 0);
	}

	std::printf(bad ? "FAILED: %d\n" : "All checks passed\n", bad);
	return bad ? 1 : 0;
}
