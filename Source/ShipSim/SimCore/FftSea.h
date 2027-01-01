// The sea as the browser draws it: an FFT ocean (Tessendorf), ported from
// ship-sim/src/water/fft.js. A wave spectrum (Pierson-Moskowitz wind sea, spread
// round the wind, plus a swell) is turned on by each wave's own frequency and
// summed by inverse FFTs, in three tiles of different sizes, into heights, the
// sideways motion that sharpens crests (choppiness), slopes, and the squeeze of
// the surface where crests break.
//
// The browser does the sums on the GPU and reads copies back for the boats; here
// they are done on a worker thread (the Mac's GPU is busy enough drawing), and
// the same snapshots go to both the boats and the water material, so the boats
// float on exactly the surface that is drawn.
#pragma once

#include "Half.h"
#include "SimMath.h"

#include <cstdint>
#include <memory>
#include <vector>

namespace ss
{
constexpr int kFftN = 256;                 // texels across a tile
constexpr int kFftCascades = 3;            // tiles: swell, waves, chop
constexpr int kFftMips = 9;                // 256 down to 1
constexpr double kSeaRepeat = 1024;        // s: the whole sea repeats exactly this often
constexpr double kSnapDt = 1.0 / 20;       // s between snapshots
constexpr double kSnapLead = 0.2;          // s: made this far ahead of time
constexpr int kShelterSteps = 33;          // shelter 0..1 in the shelter curves
constexpr int kFadeSteps = 21;             // depths 0..10 m in the fade curves

/** Texels in all mips of a tile, times `channels`. */
constexpr int FftMipTexels()
{
	int n = 0;
	for (int m = 0; m < kFftMips; m++) n += (kFftN >> m) * (kFftN >> m);
	return n;
}
/** Where mip `m` starts, in texels. */
constexpr int FftMipStart(int m)
{
	int n = 0;
	for (int i = 0; i < m; i++) n += (kFftN >> i) * (kFftN >> i);
	return n;
}

struct FftParams
{
	double windSpeed = 9;     // m/s
	double windFrom = 230;    // degrees the wind blows from
	double swellFrom = 260;
	double swellPeriod = 11;  // s
	double swellHeight = 1.2; // m (significant)
	double heightScale = 1;
	double choppiness = 0.75;
	double peakGamma = 3.3;   // JONSWAP peak enhancement of the wind sea; 1 is plain Pierson-Moskowitz
	double tile = 0;          // m; 0 chooses from the wind and the swell
};

/** The sea at one moment. */
struct SeaSnapshot
{
	double t = 0;
	int64_t index = 0;        // round(t / kSnapDt)
	uint32_t generation = 0;  // of the spectrum it came from
	/** Per tile, per texel (row j, column i = z, x): Dx, Dz, h. For the boats. */
	std::vector<float> cpu[kFftCascades];
	/** For the water material, half-float RGBA, all mips one after another:
	 *  x = (Dx, h, Dz, dDx/dz), d = (dh/dx, dh/dz, dDx/dx, dDz/dz). */
	std::vector<uint16_t> x[kFftCascades];
	std::vector<uint16_t> d[kFftCascades];
	bool hasGpu = false;
	/** Every so often: how the two big tiles squeeze the surface, kept a few
	 *  seconds for the foam. 512 x 256 half RGBA: (dDx/dx, dDz/dz, dDx/dz, 0),
	 *  tile 0 on the left, tile 1 on the right. */
	std::shared_ptr<std::vector<uint16_t>> squeeze;
};

/** The waves' amplitudes for one set of sea settings. Never changed once built. */
struct FftSpectrum
{
	struct Texel
	{
		uint32_t at;            // row * N + column
		uint16_t m;             // frequency, in steps of 2 pi / kSeaRepeat
		float h0r, h0i;         // h0(k)
		float hmr, hmi;         // conj(h0(-k))
		float ux, uz;           // kx / k * chop, kz / k * chop
		float kx, kz;
		float axx, azz, axz;    // chop * kx^2 / k, kz^2 / k, kx kz / k
	};
	uint32_t generation = 0;
	double L[kFftCascades] = {1000, 163, 26};   // tile sizes (m)
	double chop[kFftCascades] = {1, 1, 1};
	double kc[kFftCascades] = {0.05, 0.3, 2};   // typical wavenumber of each band
	double sigHeight = 0, sigmaJ = 1e-3, shortest = 0.2, peakLength = 100, peakPeriod = 6;
	/** Tiles 0 and 1's shares of sigmaJ squared, so a sheltered spot (each tile scaled) can work out its own. */
	double jPart[2] = {0, 0};
	int maxM = 0;
	int histEvery = 8;                          // keep a squeeze copy every this many snapshots
	int halfWidth[kFftCascades] = {0, 0, 0};    // widest column holding any wave
	std::vector<Texel> texels[kFftCascades];
	/**
	 * How tall each tile's waves are at a spot with shelter i / (kShelterSteps - 1),
	 * against the open sea. Shelter is mostly fetch: the open water the wind has
	 * upwind (WaveSea::ShelterAt: shelter = sqrt(fetch / the fetch a fully grown
	 * sea needs)). A short fetch doesn't make a smaller copy of the ocean: it makes
	 * a younger sea, short steep waves with no long ones (JONSWAP's fetch laws),
	 * so the chop tile can be taller there than in the open sea while the long
	 * tile is gone. The swell, from far off, just shrinks with the shelter.
	 */
	float shelterCurve[kFftCascades][kShelterSteps] = {};
	double ShelterScale(int c, double shelter) const;
	/** How much of tile c's pressure is still felt `down` metres below the
	 *  surface: each wave fades as exp(-k down), short ones quickly. */
	float fadeCurve[kFftCascades][kFadeSteps] = {};
	double DepthFade(int c, double down) const;
};

std::shared_ptr<const FftSpectrum> BuildSpectrum(const FftParams& params, uint32_t generation);

/** The surface at time t into `out`. With `gpu`, also what the material reads
 *  (more transforms: slopes and the squeeze). */
void EvolveSnapshot(const FftSpectrum& spectrum, double t, bool gpu, SeaSnapshot& out);

/** The two snapshots either side of now. */
struct SeaPair
{
	std::shared_ptr<const SeaSnapshot> a, b;
	double f = 0;      // how far from a to b
	double invDt = 0;  // 1 / seconds between them
	// The ones before a and after b, if kept: with them the water's velocity
	// is a centred difference at a and at b, blended between, so it changes
	// smoothly rather than in a step at each snapshot.
	std::shared_ptr<const SeaSnapshot> before, after;
};

/**
 * Displacement of the surface point that rests at (x0, z0), from the two
 * snapshots, with each tile scaled by s0..s2 (shelter from the land). Into out
 * {x, y, z}; with `vel`, the velocity of that water instead, each tile fading
 * with depth as e^-kd.
 */
void SampleFft(const FftSpectrum& spectrum, const SeaPair& pair, double x0, double z0, double s0, double s1, double s2, bool vel, double depth, double out[3]);
} // namespace ss
