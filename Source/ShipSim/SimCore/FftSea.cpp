#include "FftSea.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <map>

namespace ss
{
namespace
{
constexpr double kG = 9.81;
constexpr double kTau = 2 * kPi;
constexpr int N = kFftN;
constexpr int HALF = N / 2;

// Compass "from" bearing (deg, 0 = north) -> angle of travel in the x/z plane
// (north is -z, east is +x). Waves travel downwind.
double TravelAngle(double fromDeg)
{
	const double t = fromDeg * kPi / 180;
	return std::atan2(std::cos(t), -std::sin(t));
}

/** Normalisation of cos^2s(theta/2) over a full circle. */
double SpreadNorm(double s)
{
	return std::exp((2 * s - 1) * std::log(2.0) + 2 * std::lgamma(s + 1) - std::lgamma(2 * s + 1)) / kPi;
}

/** Two independent standard normals, fixed for each (tile, wave vector). */
void Gauss2(int c, int nx, int nz, double out[2])
{
	uint32_t a = (static_cast<uint32_t>(c + 1) * 0x9e3779b1u) ^ (static_cast<uint32_t>(nx + 1000) * 0x85ebca77u) ^ (static_cast<uint32_t>(nz + 3000) * 0xc2b2ae3du);
	const auto next = [&a]() {
		a += 0x6d2b79f5u;
		uint32_t t = (a ^ (a >> 15)) * (1u | a);
		t = (t + (t ^ (t >> 7)) * (61u | t)) ^ t;
		return static_cast<double>(t ^ (t >> 14)) / 4294967296.0;
	};
	next();
	next();
	const double u1 = std::max(next(), 1e-12);
	const double u2 = next();
	const double m = std::sqrt(-2 * std::log(u1));
	out[0] = m * std::cos(kTau * u2);
	out[1] = m * std::sin(kTau * u2);
}

// --- Inverse FFT of a 256 x 256 grid (separate real and imaginary arrays) ----

struct Tables
{
	uint16_t rev[N];
	float cs[HALF], sn[HALF];
	Tables()
	{
		for (int i = 0; i < N; i++)
		{
			int r = 0;
			for (int b = 0; b < 8; b++)
				if (i & (1 << b)) r |= 1 << (7 - b);
			rev[i] = static_cast<uint16_t>(r);
		}
		for (int i = 0; i < HALF; i++)
		{
			cs[i] = static_cast<float>(std::cos(kTau * i / N));
			sn[i] = static_cast<float>(std::sin(kTau * i / N));
		}
	}
};
const Tables& GetTables()
{
	static const Tables t;
	return t;
}

/** Inverse FFT along the row axis of every column in [c0, c1): the butterflies
 *  run across whole rows, so the compiler can do four or more columns at once. */
void FftColumns(float* __restrict re, float* __restrict im, int c0, int c1)
{
	const Tables& t = GetTables();
	for (int r = 0; r < N; r++)
	{
		const int s = t.rev[r];
		if (s > r)
			for (int c = c0; c < c1; c++)
			{
				std::swap(re[r * N + c], re[s * N + c]);
				std::swap(im[r * N + c], im[s * N + c]);
			}
	}
	for (int len = 2; len <= N; len <<= 1)
	{
		const int half = len >> 1, step = N / len;
		for (int start = 0; start < N; start += len)
			for (int k = 0; k < half; k++)
			{
				const float wr = t.cs[k * step], wi = t.sn[k * step];
				float* __restrict ar = re + (start + k) * N;
				float* __restrict ai = im + (start + k) * N;
				float* __restrict br = re + (start + k + half) * N;
				float* __restrict bi = im + (start + k + half) * N;
				for (int c = c0; c < c1; c++)
				{
					const float tr = br[c] * wr - bi[c] * wi;
					const float ti = br[c] * wi + bi[c] * wr;
					br[c] = ar[c] - tr;
					bi[c] = ai[c] - ti;
					ar[c] += tr;
					ai[c] += ti;
				}
			}
	}
}

void Transpose(float* a)
{
	constexpr int B = 16;
	for (int bj = 0; bj < N; bj += B)
		for (int bi = bj; bi < N; bi += B)
			for (int j = bj; j < bj + B; j++)
				for (int i = (bi == bj ? j + 1 : bi); i < bi + B; i++) std::swap(a[j * N + i], a[i * N + j]);
}

/** Inverse 2D FFT (no scaling). Columns beyond `hw` either side of 0 are empty. */
void Inverse2D(float* re, float* im, int hw)
{
	if (2 * hw + 1 >= N) FftColumns(re, im, 0, N);
	else
	{
		FftColumns(re, im, 0, hw + 1);
		FftColumns(re, im, N - hw, N);
	}
	Transpose(re);
	Transpose(im);
	FftColumns(re, im, 0, N);
	Transpose(re);
	Transpose(im);
}

struct Work
{
	std::vector<float> re[4], im[4];
	std::vector<float> tc, ts;
	std::vector<float> base[2];  // x and d at full size, as floats
	std::vector<float> levels;
	Work()
	{
		for (int f = 0; f < 4; f++)
		{
			re[f].assign(N * N, 0.f);
			im[f].assign(N * N, 0.f);
		}
		base[0].assign(N * N * 4, 0.f);
		base[1].assign(N * N * 4, 0.f);
		levels.assign(FftMipTexels() * 4, 0.f);
	}
};

/** Mip chain of a tile (a 2 x 2 average each level) as half floats. */
void PackMips(const float* base, Work& w, std::vector<uint16_t>& out)
{
	out.resize(static_cast<size_t>(FftMipTexels()) * 4);
	float* lv = w.levels.data();
	std::memcpy(lv, base, sizeof(float) * N * N * 4);
	for (int m = 1; m < kFftMips; m++)
	{
		const int n = N >> m, pn = n * 2;
		const float* prev = lv + static_cast<size_t>(FftMipStart(m - 1)) * 4;
		float* cur = lv + static_cast<size_t>(FftMipStart(m)) * 4;
		for (int j = 0; j < n; j++)
			for (int i = 0; i < n; i++)
				for (int k = 0; k < 4; k++)
					cur[(j * n + i) * 4 + k] = 0.25f * (prev[((2 * j) * pn + 2 * i) * 4 + k] + prev[((2 * j) * pn + 2 * i + 1) * 4 + k] + prev[((2 * j + 1) * pn + 2 * i) * 4 + k] +
					                                   prev[((2 * j + 1) * pn + 2 * i + 1) * 4 + k]);
	}
	const size_t total = static_cast<size_t>(FftMipTexels()) * 4;
	for (size_t i = 0; i < total; i++) out[i] = FloatToHalf(lv[i]);
}
} // namespace

double FftSpectrum::ShelterScale(int c, double shelter) const
{
	const double at = Clamp(shelter, 0.0, 1.0) * (kShelterSteps - 1);
	const int i = std::min(static_cast<int>(at), kShelterSteps - 2);
	const double f = at - i;
	return shelterCurve[c][i] * (1 - f) + shelterCurve[c][i + 1] * f;
}

double FftSpectrum::DepthFade(int c, double down) const
{
	const double at = Clamp(down / 10.0, 0.0, 1.0) * (kFadeSteps - 1);
	const int i = std::min(static_cast<int>(at), kFadeSteps - 2);
	const double f = at - i;
	return fadeCurve[c][i] * (1 - f) + fadeCurve[c][i + 1] * f;
}

std::shared_ptr<const FftSpectrum> BuildSpectrum(const FftParams& p, uint32_t generation)
{
	auto sp = std::make_shared<FftSpectrum>();
	sp->generation = generation;
	const double U = std::max(p.windSpeed, 0.3);
	const double wp = (0.855 * kG) / U;  // peak frequency (Pierson-Moskowitz)
	const double lp = (kTau * kG) / (wp * wp);
	const double windAng = TravelAngle(p.windFrom);
	const double ws = kTau / std::max(p.swellPeriod, 2.0);
	const double ls = (kTau * kG) / (ws * ws);
	const double swellAng = TravelAngle(p.swellFrom);
	const double L0 = p.tile > 0 ? p.tile : Clamp(std::max(8 * lp, 6 * ls), 1000, 5000);
	double* L = sp->L;
	L[0] = L0;
	// The smaller tiles keep their size in a big sea (from about 33 knots): scaled
	// with the swell, the storm's chop and the crests that break (tiles 0 and 1's
	// squeeze, 3 m a texel at 50 knots) were smeared away, and its whitecaps came
	// out as blocks. Each still reaches back to twice the last one's edge (1/32 of it).
	L[1] = std::max(L0 / 16, std::min(L0 / 6.13, 300.0));
	L[2] = std::max(L[1] / 16, std::min(L[1] / 6.29, 45.0));
	// Band edges in |k|: the big tile holds waves down to 1/32 of its size, the
	// middle one down to 1/32 of its own, the small one to 1/100.
	const double kEdge[4] = {0, (kTau * 32) / L[0], (kTau * 32) / L[1], (kTau * 100) / L[2]};
	const double hs2 = p.heightScale * p.heightScale;
	// Spreading at the peak (Hasselmann's measurements): the wind sea runs in a
	// fan of directions, so its crests are short and cross one another.
	const double sp0 = 9.8;
	const double sigW = 0.08 * ws;
	const double swellVar = (p.swellHeight / 4) * (p.swellHeight / 4);

	std::vector<double> psiW[kFftCascades], psiS[kFftCascades];
	double swellSum = 0, pmSum = 0, jonswapSum = 0;
	std::map<int, double> normCache;
	const auto norm = [&](double s) {
		const int key = static_cast<int>(std::lround(s * 50));
		const auto it = normCache.find(key);
		if (it != normCache.end()) return it->second;
		return normCache[key] = SpreadNorm(key / 50.0);
	};
	for (int c = 0; c < kFftCascades; c++)
	{
		psiW[c].assign(N * N, 0.0);
		psiS[c].assign(N * N, 0.0);
		const double dk = kTau / L[c];
		const double dk2 = dk * dk;
		for (int j = 0; j < N; j++)
		{
			const int nz = j < HALF ? j : j - N;
			for (int i = 0; i < N; i++)
			{
				const int nx = i < HALF ? i : i - N;
				const double kx = nx * dk, kz = nz * dk;
				const double k = std::hypot(kx, kz);
				if (k < kEdge[c] || k >= kEdge[c + 1] || k == 0) continue;
				const int idx = j * N + i;
				const double w = std::sqrt(kG * k);
				const double th = std::atan2(kz, kx);
				// Wind sea.
				const double S = ((0.0081 * kG * kG) / std::pow(w, 5)) * std::exp(-1.25 * std::pow(wp / w, 4));
				// JONSWAP's peak enhancement (3.3, the North Sea's): the energy gathers round the peak, so
				// the waves come in sets, a few big ones then a lull, rather than
				// an even jostle. Scaled below to the same height as the plain
				// spectrum, so the weather's seas keep their size.
				const double sig = w <= wp ? 0.07 : 0.09;
				const double peak = std::pow(std::max(p.peakGamma, 1.0), std::exp(-((w - wp) * (w - wp)) / (2 * sig * sig * wp * wp)));
				const double Sk = (S * kG) / (2 * w);  // per unit k
				const double r = w / wp;
				const double s = Clamp(sp0 * (r < 1 ? std::pow(r, 5) : std::pow(r, -2.5)), 0.5, 40);
				const double D = norm(s) * std::pow(std::fabs(std::cos((th - windAng) / 2)), 2 * s);
				psiW[c][idx] = ((Sk * D) / k) * hs2 * dk2;
				pmSum += psiW[c][idx];
				psiW[c][idx] *= peak;
				jonswapSum += psiW[c][idx];
				if (c == kFftCascades - 1) psiW[c][idx] *= 1.25;  // a little more short chop than the textbook
				// Swell (shape only; scaled below to its height).
				const double sw = std::exp(-((w - ws) * (w - ws)) / (2 * sigW * sigW)) * std::pow(std::fabs(std::cos((th - swellAng) / 2)), 50);
				if (sw > 1e-6)
				{
					psiS[c][idx] = ((sw * kG) / (2 * w) / k) * dk2;
					swellSum += psiS[c][idx];
				}
			}
		}
	}
	const double swellScale = swellSum > 0 ? swellVar / swellSum : 0;
	const double windScale = jonswapSum > 0 ? pmSum / jonswapSum : 1;

	// The shelter curves (see FftSpectrum::shelterCurve). For each step of
	// shelter, the fetch it stands for, then that fetch's sea: the peak at
	// JONSWAP's frequency (never below the fully grown sea's) and the short-wave
	// level its alpha gives (young seas carry more), each wave's variance scaled
	// from the open sea's by that ratio.
	{
		const double fullFetch = (17100 * U * U) / kG;
		double wpF[kShelterSteps], alphaRatio[kShelterSteps];
		for (int i = 0; i < kShelterSteps; i++)
		{
			const double sh = static_cast<double>(i) / (kShelterSteps - 1);
			const double x = (kG * std::max(sh * sh * fullFetch, 30.0)) / (U * U);
			wpF[i] = std::max(kTau * 3.5 * (kG / U) * std::pow(x, -0.33), wp);
			alphaRatio[i] = Clamp(0.076 * std::pow(x, -0.22), 0.0081, 0.03);
		}
		const int open = kShelterSteps - 1;
		// The waves grouped by frequency first (the ratio depends on nothing else):
		// bins a fortieth of an octave wide.
		constexpr int kBins = 600;
		constexpr double kW0 = 0.02, kPerOctave = 40;
		const double open4 = wpF[open] * wpF[open] * wpF[open] * wpF[open];
		for (int c = 0; c < kFftCascades; c++)
		{
			const double dk = kTau / L[c];
			double windBin[kBins] = {}, swell = 0;
			for (int j = 0; j < N; j++)
			{
				const int nz = j < HALF ? j : j - N;
				for (int i = 0; i < N; i++)
				{
					const int idx = j * N + i;
					const double vw = psiW[c][idx] * windScale;
					swell += psiS[c][idx] * swellScale;
					if (vw <= 0) continue;
					const int nx = i < HALF ? i : i - N;
					const double w = std::sqrt(kG * std::hypot(nx, nz) * dk);
					const int b = std::clamp(static_cast<int>(std::log2(w / kW0) * kPerOctave), 0, kBins - 1);
					windBin[b] += vw;
				}
			}
			double var[kShelterSteps] = {};
			for (int b = 0; b < kBins; b++)
			{
				if (windBin[b] <= 0) continue;
				const double w = kW0 * std::exp2((b + 0.5) / kPerOctave);
				const double w4 = w * w * w * w;
				for (int s = 0; s < kShelterSteps; s++)
				{
					const double p4 = wpF[s] * wpF[s] * wpF[s] * wpF[s];
					var[s] += windBin[b] * (alphaRatio[s] / alphaRatio[open]) * std::exp(std::max(-1.25 * (p4 - open4) / w4, -60.0));
				}
			}
			for (int s = 0; s < kShelterSteps; s++)
			{
				const double sh = static_cast<double>(s) / open;
				var[s] += swell * sh * sh;
			}
			for (int s = 0; s < kShelterSteps; s++)
				sp->shelterCurve[c][s] = static_cast<float>(var[open] > 0 ? std::min(std::sqrt(var[s] / var[open]), 1.35) : static_cast<double>(s) / open);
		}
	}

	// Amplitudes, and the statistics of each band.
	std::vector<double> amp[kFftCascades];
	double varC[3] = {0, 0, 0}, k2C[3] = {0, 0, 0}, kC[3] = {0, 0, 0};
	for (int c = 0; c < kFftCascades; c++)
	{
		amp[c].assign(N * N * 2, 0.0);
		const double dk = kTau / L[c];
		for (int j = 0; j < N; j++)
		{
			const int nz = j < HALF ? j : j - N;
			for (int i = 0; i < N; i++)
			{
				const int idx = j * N + i;
				const double v = psiW[c][idx] * windScale + psiS[c][idx] * swellScale;  // variance in this cell of k
				if (v <= 0) continue;
				const int nx = i < HALF ? i : i - N;
				const double k = std::hypot(nx, nz) * dk;
				double g[2];
				Gauss2(c, nx, nz, g);
				const double a = std::sqrt(v / 2);
				amp[c][idx * 2] = a * g[0];
				amp[c][idx * 2 + 1] = a * g[1];
				varC[c] += v;
				k2C[c] += k * k * v;
				kC[c] += k * v;
			}
		}
	}
	// Choppiness: the crests of the bands so far just start to fold (the
	// Jacobian reaches 0) about 3.2 standard deviations out at choppiness 1.
	double cum = 0;
	for (int c = 0; c < kFftCascades; c++)
	{
		cum += k2C[c];
		sp->chop[c] = Clamp(p.choppiness / (3.2 * std::sqrt(std::max(cum, 1e-10))), 0, 1.5);
		sp->kc[c] = varC[c] > 0 ? kC[c] / varC[c] : (kEdge[c] + kEdge[c + 1]) / 2;
	}
	sp->jPart[0] = sp->chop[0] * sp->chop[0] * k2C[0];
	sp->jPart[1] = sp->chop[1] * sp->chop[1] * k2C[1];
	sp->sigmaJ = std::max(std::sqrt(sp->jPart[0] + sp->jPart[1]), 1e-3);
	sp->sigHeight = 4 * std::sqrt(varC[0] + varC[1] + varC[2]);
	sp->shortest = kTau / kEdge[3];
	sp->peakLength = lp;
	sp->peakPeriod = kTau / wp;
	// About twelve copies cover 0.6 peak periods (the browser's foam memory).
	sp->histEvery = std::max(1, static_cast<int>(std::lround((0.6 * sp->peakPeriod) / 11 / kSnapDt)));

	// The waves that exist: each texel with h0(k) or h0(-k) not zero.
	const double w0 = kTau / kSeaRepeat;
	for (int c = 0; c < kFftCascades; c++)
	{
		const double dk = kTau / L[c];
		const double chop = sp->chop[c];
		for (int j = 0; j < N; j++)
		{
			const int jm = (N - j) & (N - 1);
			const int nz = j < HALF ? j : j - N;
			for (int i = 0; i < N; i++)
			{
				const int im = (N - i) & (N - 1);
				const int idx = j * N + i, mdx = jm * N + im;
				const double ar = amp[c][idx * 2], ai = amp[c][idx * 2 + 1];
				const double mr = amp[c][mdx * 2], mi = -amp[c][mdx * 2 + 1];
				if (ar == 0 && ai == 0 && mr == 0 && mi == 0) continue;
				const int nx = i < HALF ? i : i - N;
				const double kx = nx * dk, kz = nz * dk;
				const double k = std::hypot(kx, kz);
				FftSpectrum::Texel t;
				t.at = static_cast<uint32_t>(idx);
				t.m = static_cast<uint16_t>(std::floor(std::sqrt(kG * k) / w0));
				t.h0r = static_cast<float>(ar);
				t.h0i = static_cast<float>(ai);
				t.hmr = static_cast<float>(mr);
				t.hmi = static_cast<float>(mi);
				t.kx = static_cast<float>(kx);
				t.kz = static_cast<float>(kz);
				t.ux = static_cast<float>(kx / k * chop);
				t.uz = static_cast<float>(kz / k * chop);
				t.axx = static_cast<float>(chop * kx * kx / k);
				t.azz = static_cast<float>(chop * kz * kz / k);
				t.axz = static_cast<float>(chop * kx * kz / k);
				sp->texels[c].push_back(t);
				sp->maxM = std::max<int>(sp->maxM, t.m);
				sp->halfWidth[c] = std::max(sp->halfWidth[c], std::abs(nx));
			}
		}
	}
	for (int c = 0; c < kFftCascades; c++)
	{
		double energy[kFadeSteps] = {};
		for (const FftSpectrum::Texel& t : sp->texels[c])
		{
			const double e = double(t.h0r) * t.h0r + double(t.h0i) * t.h0i + double(t.hmr) * t.hmr + double(t.hmi) * t.hmi;
			const double step = std::exp(-2 * std::hypot(double(t.kx), double(t.kz)) * 10.0 / (kFadeSteps - 1));
			double fade = 1;
			for (int d = 0; d < kFadeSteps; d++, fade *= step) energy[d] += e * fade;
		}
		for (int d = 0; d < kFadeSteps; d++)
			sp->fadeCurve[c][d] = static_cast<float>(energy[0] > 0 ? std::sqrt(energy[d] / energy[0]) : 1.0);
	}
	return sp;
}

void EvolveSnapshot(const FftSpectrum& sp, double t, bool gpu, SeaSnapshot& out)
{
	thread_local Work work;
	Work& w = work;
	out.t = t;
	out.index = static_cast<int64_t>(std::llround(t / kSnapDt));
	out.generation = sp.generation;
	out.hasGpu = gpu;
	out.squeeze.reset();
	if (gpu && out.index % sp.histEvery == 0) out.squeeze = std::make_shared<std::vector<uint16_t>>(static_cast<size_t>(2 * N) * N * 4, 0);

	// e^{-i w t} for each frequency step m: the phase is 2 pi frac(m t / T).
	const double u = std::fmod(std::fmod(t, kSeaRepeat) + kSeaRepeat, kSeaRepeat) / kSeaRepeat;
	w.tc.resize(sp.maxM + 1);
	w.ts.resize(sp.maxM + 1);
	for (int m = 0; m <= sp.maxM; m++)
	{
		const double x = m * u;
		const double ph = kTau * (x - std::floor(x));
		w.tc[m] = static_cast<float>(std::cos(ph));
		w.ts[m] = static_cast<float>(-std::sin(ph));
	}

	const int fields = gpu ? 4 : 2;
	for (int c = 0; c < kFftCascades; c++)
	{
		for (int f = 0; f < fields; f++)
		{
			std::fill(w.re[f].begin(), w.re[f].end(), 0.f);
			std::fill(w.im[f].begin(), w.im[f].end(), 0.f);
		}
		for (const FftSpectrum::Texel& tx : sp.texels[c])
		{
			const float er = w.tc[tx.m], ei = w.ts[tx.m];
			// h = h0 e + conj(h0(-k)) conj(e)
			const float hr = (tx.h0r + tx.hmr) * er + (tx.hmi - tx.h0i) * ei;
			const float hi = (tx.h0r - tx.hmr) * ei + (tx.h0i + tx.hmi) * er;
			// Packed pairs of real fields F + iG (so one transform gives two):
			// (Dx + i Dz), (h + i dh/dx), (dh/dz + i dDx/dx), (dDz/dz + i dDx/dz).
			w.re[0][tx.at] = -hi * tx.ux - hr * tx.uz;
			w.im[0][tx.at] = hr * tx.ux - hi * tx.uz;
			w.re[1][tx.at] = hr * (1 - tx.kx);
			w.im[1][tx.at] = hi * (1 - tx.kx);
			if (gpu)
			{
				w.re[2][tx.at] = hi * (tx.axx - tx.kz);
				w.im[2][tx.at] = hr * (tx.kz - tx.axx);
				w.re[3][tx.at] = -hr * tx.azz + hi * tx.axz;
				w.im[3][tx.at] = -hi * tx.azz - hr * tx.axz;
			}
		}
		for (int f = 0; f < fields; f++) Inverse2D(w.re[f].data(), w.im[f].data(), sp.halfWidth[c]);

		std::vector<float>& cpu = out.cpu[c];
		cpu.resize(static_cast<size_t>(N) * N * 3);
		for (int k = 0; k < N * N; k++)
		{
			cpu[k * 3] = w.re[0][k];      // Dx
			cpu[k * 3 + 1] = w.im[0][k];  // Dz
			cpu[k * 3 + 2] = w.re[1][k];  // h
		}
		if (gpu)
		{
			float* X = w.base[0].data();
			float* D = w.base[1].data();
			for (int k = 0; k < N * N; k++)
			{
				X[k * 4] = w.re[0][k];       // Dx
				X[k * 4 + 1] = w.re[1][k];   // h
				X[k * 4 + 2] = w.im[0][k];   // Dz
				X[k * 4 + 3] = w.im[3][k];   // dDx/dz
				D[k * 4] = w.im[1][k];       // dh/dx
				D[k * 4 + 1] = w.re[2][k];   // dh/dz
				D[k * 4 + 2] = w.im[2][k];   // dDx/dx
				D[k * 4 + 3] = w.re[3][k];   // dDz/dz
			}
			PackMips(X, w, out.x[c]);
			PackMips(D, w, out.d[c]);
			if (c < 2 && out.squeeze)
			{
				uint16_t* sq = out.squeeze->data();
				for (int j = 0; j < N; j++)
					for (int i = 0; i < N; i++)
					{
						uint16_t* o = sq + (static_cast<size_t>(j) * 2 * N + c * N + i) * 4;
						const float* xs = X + (j * N + i) * 4;
						const float* ds = D + (j * N + i) * 4;
						o[0] = FloatToHalf(ds[2]);
						o[1] = FloatToHalf(ds[3]);
						o[2] = FloatToHalf(xs[3]);
						o[3] = 0;
					}
			}
		}
		else
		{
			out.x[c].clear();
			out.d[c].clear();
		}
	}
}

void SampleFft(const FftSpectrum& sp, const SeaPair& pair, double x0, double z0, double s0, double s1, double s2, bool vel, double depth, double out[3])
{
	out[0] = out[1] = out[2] = 0;
	if (!pair.a || !pair.b) return;
	const double f = pair.f;
	// The water's velocity: at a from the snapshots either side of it, at b
	// likewise, blended (without them, from a to b alone).
	const SeaSnapshot* pre = pair.before && pair.before->t < pair.a->t ? pair.before.get() : pair.a.get();
	const SeaSnapshot* post = pair.after && pair.after->t > pair.b->t ? pair.after.get() : pair.b.get();
	const double spanA = pair.b->t - pre->t, spanB = post->t - pair.a->t;
	const double wa = vel && spanA > 0 ? (1 - f) / spanA : 0, wb = vel && spanB > 0 ? f / spanB : 0;
	const bool centred = vel && pair.invDt > 0 && wa + wb > 0;
	for (int c = 0; c < kFftCascades; c++)
	{
		double sc = c == 0 ? s0 : c == 1 ? s1 : s2;
		// The copies hold the sideways motion scaled by the choppiness, which
		// sharpens the drawn crests; the water itself moves round orbits of the
		// wave's own size, so take the choppiness back out of its velocity (the
		// height, and so the vertical velocity, isn't scaled).
		double sh = sc;
		if (vel)
		{
			sc *= (centred ? 1 : pair.invDt) * std::exp(-sp.kc[c] * depth);
			sh = sp.chop[c] > 1e-3 ? sc / sp.chop[c] : 0;
		}
		if (sc == 0) continue;
		double u = x0 / sp.L[c];
		u = (u - std::floor(u)) * N;
		double v = z0 / sp.L[c];
		v = (v - std::floor(v)) * N;
		// (A tiny negative coordinate rounds u - floor(u) up to 1: wrap it.)
		int i0 = static_cast<int>(u), j0 = static_cast<int>(v);
		const double tx = u - i0, tz = v - j0;
		i0 &= N - 1;
		j0 &= N - 1;
		const int i1 = (i0 + 1) & (N - 1), j1 = (j0 + 1) & (N - 1);
		const double w00 = (1 - tx) * (1 - tz), w10 = tx * (1 - tz), w01 = (1 - tx) * tz, w11 = tx * tz;
		const float* A = pair.a->cpu[c].data();
		const float* B = pair.b->cpu[c].data();
		const int p00 = (j0 * N + i0) * 3, p10 = (j0 * N + i1) * 3, p01 = (j1 * N + i0) * 3, p11 = (j1 * N + i1) * 3;
		double a[3], b[3];
		for (int k = 0; k < 3; k++)
		{
			a[k] = A[p00 + k] * w00 + A[p10 + k] * w10 + A[p01 + k] * w01 + A[p11 + k] * w11;
			b[k] = B[p00 + k] * w00 + B[p10 + k] * w10 + B[p01 + k] * w01 + B[p11 + k] * w11;
		}
		if (centred)
		{
			// (b - pre) / spanA at a, (post - a) / spanB at b, so a and b here
			// become the blend of those differences.
			const float* P = pre->cpu[c].data();
			const float* Q = post->cpu[c].data();
			for (int k = 0; k < 3; k++)
			{
				const double p = P[p00 + k] * w00 + P[p10 + k] * w10 + P[p01 + k] * w01 + P[p11 + k] * w11;
				const double q = Q[p00 + k] * w00 + Q[p10 + k] * w10 + Q[p01 + k] * w01 + Q[p11 + k] * w11;
				const double d = (b[k] - p) * wa + (q - a[k]) * wb;
				a[k] = 0;
				b[k] = d;
			}
		}
		// k: 0 = Dx, 1 = Dz, 2 = h
		if (vel)
		{
			out[0] += sh * (b[0] - a[0]);
			out[1] += sc * (b[2] - a[2]);
			out[2] += sh * (b[1] - a[1]);
		}
		else
		{
			out[0] += sc * (a[0] + (b[0] - a[0]) * f);
			out[1] += sc * (a[2] + (b[2] - a[2]) * f);
			out[2] += sc * (a[1] + (b[1] - a[1]) * f);
		}
	}
}
} // namespace ss
