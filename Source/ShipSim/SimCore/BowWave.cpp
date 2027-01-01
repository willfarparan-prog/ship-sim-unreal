#include "BowWave.h"

#include "Sea.h"
#include "Spray.h"
#include "Vessel.h"

#include <algorithm>
#include <cmath>

namespace ss
{
namespace
{
	constexpr double G = 9.81;
	constexpr double S_END = 0.94;  // stop short of the transom
	constexpr double PROF_DY = 0.1; // height step of the measured hull outline (m)

	double Smooth(double e0, double e1, double x)
	{
		const double t = std::min(std::max((x - e0) / (e1 - e0), 0.0), 1.0);
		return t * t * (3 - 2 * t);
	}
	double ClampD(double x, double lo, double hi) { return std::max(lo, std::min(hi, x)); }
	double JsRound(double x) { return std::floor(x + 0.5); }

	double WidthAt(const BowWaveHull::Station& S, double y)
	{
		const std::vector<double>& X = S.secX;
		const std::vector<double>& Y = S.secY;
		if (Y.empty() || y <= Y[0]) return 0;
		for (size_t i = 1; i < Y.size(); i++)
			if (Y[i] >= y)
			{
				const double t = (y - Y[i - 1]) / std::max(Y[i] - Y[i - 1], 1e-6);
				return X[i - 1] + (X[i] - X[i - 1]) * t;
			}
		return X.back();
	}

	/** Outermost reach of the hull or anything on it at height y (model). */
	double Reach(const BowWaveHull::Station& S, double y)
	{
		const double b = JsRound((y - S.profY0) / PROF_DY);
		const double p = b >= 0 && b < static_cast<double>(S.prof.size()) ? S.prof[static_cast<size_t>(b)] : 0;
		return std::max(WidthAt(S, y), p);
	}

	/** Model point (x, y, z) to world. */
	Vec3 ToWorld(const Vec3& cg, const Vec3& pos, const Quat& q, double x, double y, double z)
	{
		return (Vec3(x, y, z) - cg).Rotated(q) + pos;
	}
}

std::vector<BowWaveHull> LoadBowWaveHulls(const Json& root)
{
	std::vector<BowWaveHull> out;
	const Json& boats = root["boats"];
	for (size_t b = 0; b < boats.Size(); b++)
	{
		const Json& B = boats.At(b);
		BowWaveHull h;
		h.id = B["id"].Str();
		h.entrance = B["entrance"].Num();
		const Json& wake = B["wake"];
		h.wakeWidth = wake["width"].Num(4);
		h.wakeLife = wake["life"].Num(30);
		h.wakeSpread = wake["spread"].Num(0.25);
		h.wakeInterval = wake["interval"].Num(0.25);
		const Json& st = B["stations"];
		for (size_t i = 0; i < st.Size(); i++)
		{
			const Json& J = st.At(i);
			BowWaveHull::Station S;
			S.s = J["s"].Num();
			S.z = J["z"].Num();
			S.w = J["w"].Num();
			S.keel = J["keel"].Num();
			S.deck = J["deck"].Num();
			S.dhw = J["dhw"].Num();
			S.profY0 = J["profY0"].Num();
			const Json& sec = J["sec"];
			for (size_t k = 0; k + 1 < sec.Size(); k += 2)
			{
				S.secX.push_back(sec.At(k).Num());
				S.secY.push_back(sec.At(k + 1).Num());
			}
			const Json& prof = J["prof"];
			for (size_t k = 0; k < prof.Size(); k++) S.prof.push_back(static_cast<float>(prof.At(k).Num()));
			h.st.push_back(std::move(S));
		}
		out.push_back(std::move(h));
	}
	return out;
}

HullLine FindHullLine(const BowWaveHull& hull, const Vessel& v, Sea& sea, const Vec3& pos, const Quat& q)
{
	HullLine out;
	const int n = static_cast<int>(hull.st.size());
	if (n < 2) return out;
	const double upY = std::max(Vec3(0, 1, 0).Rotated(q).y, 0.3);
	const Vec3 ahead = Vec3(0, 0, -1).Rotated(q);
	const double flat = std::max(std::hypot(ahead.x, ahead.z), 1e-6);
	const double fx = ahead.x / flat, fz = ahead.z / flat;

	// Every other section from the stem aft: how deep her keel is there (m, less
	// than nothing: clear of the water), and where the water's edge lies.
	struct Cut { double z, deep, along, out[2]; };
	std::vector<Cut> cuts;
	const auto add = [&](const BowWaveHull::Station& S, double z)
	{
		Cut c{z, -1e9, 0, {0, 0}};
		for (int side = 0; side < 2; side++)
		{
			const double sg = side == 0 ? 1 : -1;
			double y = v.def->T;
			Vec3 p;
			for (int iter = 0; iter < 3; iter++)
			{
				p = ToWorld(v.cg, pos, q, sg * WidthAt(S, y), y, z);
				y = ClampD(y + (sea.SampleHeight(p.x, p.z) - p.y) / upY, S.keel - 0.5, S.deck);
			}
			c.deep = std::max(c.deep, y - S.keel);
			p = ToWorld(v.cg, pos, q, sg * WidthAt(S, y), y, z) - pos;
			c.along += 0.5 * (p.x * fx + p.z * fz);
			c.out[side] = sg * (p.z * fx - p.x * fz);  // (starboard is (-fz, fx))
		}
		cuts.push_back(c);
	};
	for (int i = 0; i < n; i += 2) add(hull.st[i], hull.st[i].z);
	// (the sections stop short of the transom: the last one runs on to it)
	add(hull.st[n - 1], v.def->L / 2);

	// The wet length: to where the keel comes out of the water, between a wet
	// section and the dry one next to it.
	const auto edge = [&](const Cut& a, const Cut& b)
	{
		const double t = a.deep / std::max(a.deep - b.deep, 1e-6);
		Cut c;
		c.z = a.z + (b.z - a.z) * t;
		c.along = a.along + (b.along - a.along) * t;
		c.deep = 0;
		for (int side = 0; side < 2; side++) c.out[side] = a.out[side] + (b.out[side] - a.out[side]) * t;
		return c;
	};
	constexpr double kWet = 0.02;
	const int m = static_cast<int>(cuts.size());
	int first = 0, last = m - 1;
	while (first < m && cuts[first].deep <= kWet) first++;
	if (first == m) return out;
	while (cuts[last].deep <= kWet) last--;
	std::vector<Cut> line;
	if (first > 0) line.push_back(edge(cuts[first], cuts[first - 1]));
	for (int i = first; i <= last; i++) line.push_back(cuts[i]);
	if (last < m - 1) line.push_back(edge(cuts[last], cuts[last + 1]));

	const Cut &bow = line.front(), &stern = line.back();
	out.wet = true;
	out.halfLength = std::max((bow.along - stern.along) / 2, 0.05);
	const double middle = (bow.along + stern.along) / 2;
	out.x = pos.x + fx * middle;
	out.z = pos.z + fz * middle;
	out.fore = ClampD(-bow.z / (v.def->L / 2), -1, 1);
	out.aft = ClampD(-stern.z / (v.def->L / 2), -1, 1);
	size_t at = line.size() - 1;
	for (int k = 0; k < HullLine::N; k++)
	{
		const double want = stern.along + (bow.along - stern.along) * k / (HullLine::N - 1);
		while (at > 1 && line[at - 1].along < want) at--;
		if (at == 0) at = 1;
		const Cut &a = line[at], &b = line[at - 1];
		const double t = ClampD((want - a.along) / std::max(b.along - a.along, 1e-6), 0, 1);
		for (int side = 0; side < 2; side++) out.out[side][k] = a.out[side] + (b.out[side] - a.out[side]) * t;
	}
	return out;
}

const std::vector<uint32_t>& BowWave::Indices()
{
	static const std::vector<uint32_t> idx = [] {
		std::vector<uint32_t> I;
		for (int side = 0; side < 2; side++)
		{
			const int base = side * (NS + 1) * NR;
			for (int i = 0; i < NS; i++)
				for (int r = 0; r < NR - 1; r++)
				{
					const uint32_t a = base + i * NR + r, b = a + NR;
					I.insert(I.end(), {a, b, a + 1, a + 1, b, b + 1});
				}
		}
		return I;
	}();
	return idx;
}

const std::vector<uint32_t>& BowWave::SkinIndices()
{
	static const std::vector<uint32_t> idx = [] {
		std::vector<uint32_t> I;
		for (int side = 0; side < 2; side++)
		{
			const int base = side * (MS + 1) * MR;
			for (int i = 0; i < MS; i++)
				for (int r = 0; r < MR - 1; r++)
				{
					const uint32_t a = base + i * MR + r, b = a + MR;
					I.insert(I.end(), {a, b, a + 1, a + 1, b, b + 1});
				}
		}
		return I;
	}();
	return idx;
}

BowWave::BowWave(const BowWaveHull& InHull) : hull(InHull)
{
	skinPos.assign(kSkin * 3, 0);
	skinNormal.assign(kSkin * 3, 0);
	skinFlow.assign(kSkin * 2, 0);
	for (std::vector<float>* a : {&skinFoam, &skinChurn, &skinBody}) a->assign(kSkin, 0);
	rows.assign(2 * (NS + 1), Row());
	// The forebody's half angle: how fast the waterline opens over the first
	// twelfth of her length (the stem's own nose is far blunter, but short).
	if (hull.st.size() > 2)
	{
		const BowWaveHull::Station& a = hull.st.front();
		const BowWaveHull::Station* b = &hull.st[1];
		for (const BowWaveHull::Station& S : hull.st)
			if (S.s < 0.085) b = &S;
		opening = std::atan2(b->w - a.w, std::max(b->z - a.z, 0.1));
	}
	position.assign(kVerts * 3, 0);
	normal.assign(kVerts * 3, 0);
	foam.assign(kVerts, 0);
	alpha.assign(kVerts, 0);
	flow.assign(kVerts * 2, 0);
	const size_t n = 2 * (NS + 1);
	for (std::vector<double>* a : {&hgt, &dImm, &dImmS, &slam, &wl, &crest, &sprayAcc}) a->assign(n, 0);
}

double BowWave::Random()
{
	seed = seed * 1664525u + 1013904223u;
	return (seed >> 8) / 16777216.0;
}

void BowWave::Hide()
{
	visible = false;
	fresh = true;
}

void BowWave::Update(const Vessel& v, double dt, Sea& sea, double originX, double originZ)
{
	Update(v, dt, sea, v.pos, v.q, originX, originZ);
}

void BowWave::Update(const Vessel& v, double dt, Sea& sea, const Vec3& pos, const Quat& q, double originX, double originZ)
{
	// The browser keeps these in Float32Arrays: round the same way.
	const auto F32 = [](double x) { return static_cast<double>(static_cast<float>(x)); };
	const double L = v.def->L, T = v.def->T;
	const double U = std::abs(v.speed);
	const double upY = std::max(Vec3(0, 1, 0).Rotated(q).y, 0.3);
	flowPast += U * dt;
	time = std::fmod(time + dt, 1000.0);
	const double plane = v.def->physics.planing != 0 ? Smooth(6, 16, U) : 0;
	const double kUp = 1 - std::exp(-dt * 8);
	const double kDown = 1 - std::exp(-dt * 2.5);

	// Speed through the water ahead, and sideways (drift or a skid in a
	// turn): through the water, not over the ground, so a current or the
	// orbits of the waves under the hull count.
	const Vec3 f = Vec3(0, 0, -1).Rotated(q), s = Vec3(1, 0, 0).Rotated(q);
	const double rvx = v.vel.x - v.waterVel.x, rvz = v.vel.z - v.waterVel.z;
	const double kf = fresh ? 1 : 1 - std::exp(-dt / 0.3);
	fwd += (std::max(rvx * f.x + rvz * f.z, 0.0) - fwd) * kf;
	lat += (rvx * s.x + rvz * s.z - lat) * kf;
	const double kSlam = std::exp(-dt / 1.2);
	int slamAt = -1;  // the hardest slam this frame, for the white water it leaves
	double slamW = 0;
	const bool classic = Vessel::classicHydro;  // the browser's strip, to compare
	double Ls = std::max(fwd * fwd / G, 1e-3);  // the bow wave's length scale, U^2/g
	grain = ClampD(std::sqrt(L) / 9, 0.45, 1.6);
	// (On the plane she rides over the water: what little she throws up is set by
	// the short wet part of her, not by her speed.)
	if (!classic && plane > 0) Ls += (std::min(Ls, 0.25 * L) - Ls) * plane;
	Breaker now;
	const double Fd = fwd / std::sqrt(G * T);           // draft Froude number
	scale += (ClampD(Ls / 4, 0.8, 4) - scale) * (1 - std::exp(-dt));
	bool any = false;

	for (int side = 0; side < 2; side++)
	{
		const double sg = side == 0 ? 1 : -1;
		// The bow wave, after Noblesse et al. (J. Ship Research 2006): its crest stands
		//   Zb = 2.2 / (1 + F) * tan(a) / cos(a) * U^2 / g
		// above the sea, a parabola rising from the stem to the crest, then
		// falling away as a wave of length 2 pi U^2 / g. A steady wave cannot
		// stand higher than U^2 / 2g: a bow that would push it higher breaks it.
		const double drift = std::atan2(sg * lat, std::max(fwd, 0.5));
		const double a = ClampD((classic ? hull.entrance : opening) + drift, 0.02, 1.3);
		double zb = (2.2 / (1 + Fd)) * (std::tan(a) / std::cos(a));
		const double breaking = (classic ? Smooth(0.3, 0.55, zb) : Smooth(0.35, 0.95, zb)) * Smooth(1, 3, fwd);
		// (Ships' own bow waves stand at about half the height a steady one could,
		// less again where they break and spend it.)
		zb = classic ? std::min(zb, 0.42) : std::min(zb, 0.25) * (1 - 0.3 * breaking);
		const double zs = 0.55 * zb;                          // rise of water right at the stem
		const double tb = std::max(2 * (zb - zs), 0.12);      // crest, in units of U^2/g aft of the stem
		const double skim = 1 - (classic ? 0.85 : 0.5) * plane;  // a planing hull skims rather than pushes
		const double Zb = zb * Ls * skim;
		const double Xb = tb * Ls;
		const double unsteady = 0.04 + 0.14 * breaking;       // breaking water heaves about
		tumble[side] = std::max(breaking, 0.9 * plane);  // (on the plane it is all torn to spray)
		double enters = -1, wasDeep = -1, wasX = 0, highest = 0;  // where the bow enters the water, this frame

		for (int i = 0; i <= NS; i++)
		{
			const BowWaveHull::Station& S = hull.st[i];
			const int k = side * (NS + 1) + i;

			// Where does the water meet this section? Walk the waterline height
			// until the hull point sits at the local water level.
			double y = fresh ? T : wl[k];
			double water = 0;
			Vec3 p;
			for (int iter = 0; iter < 2; iter++)
			{
				p = ToWorld(v.cg, pos, q, sg * WidthAt(S, y), y, S.z);
				water = sea.SampleHeight(p.x, p.z);
				y = std::min(std::max(y + (water - p.y) / upY, S.keel - 0.5), S.deck);
			}
			// How fast the water is climbing the hull side, m/s, smoothed over ~0.08 s.
			const double raw = fresh || dt <= 0 ? 0 : (y - wl[k]) * upY / dt;
			dImm[k] = F32(dImm[k] + (raw - dImm[k]) * (1 - std::exp(-std::max(dt, 0.0) / 0.08)));
			wl[k] = F32(y);
			const bool dry = y <= S.keel + 0.03 || S.w < 0.005;
			const double hw = dry ? 0 : WidthAt(S, y);
			p = ToWorld(v.cg, pos, q, sg * (hw + 0.03), y, S.z);
			// Horizontal outward normal of the hull side here, leaning no further forward than ~35 degrees.
			Vec3 n = Vec3(sg, 0, -std::min(S.dhw, 0.7)).Normalized().Rotated(q);
			n.y = 0;
			n = n.Normalized();

			// A slam: the water meeting the hull fast heaps up against it.
			const double wUp = dry ? 0 : std::max(dImmS[k], 0.0);
			const double bowness = Smooth(0.45, 0.04, S.s);  // 1 at the stem, 0 from amidships
			const double Cr = 1 + 2 * bowness;
			const double slap = wUp > 0.25 ? Cr * (wUp * wUp) / (2 * G) + 0.12 * (wUp - 0.25) : 0;
			slam[k] = F32(std::max(slam[k] * kSlam, Smooth(0.6, 2.5, wUp) * (0.4 + 0.6 * bowness)));
			if (wUp * (0.3 + bowness) > slamW)
			{
				slamW = wUp * (0.3 + bowness);
				slamAt = k;
			}

			// The bow wave profile at this distance aft of the stem (of where she
			// enters the water: a bow lifted clear pushes none up).
			if (!classic && enters < 0)
			{
				const double deep = dry ? std::min(y - S.keel - 0.03, 0.0) : std::max(y - S.keel - 0.03, 1e-3);
				if (!dry) enters = wasDeep < 0 && i > 0 ? S.s * L + (wasX - S.s * L) * deep / (deep - wasDeep) : S.s * L;
				wasDeep = deep;
				wasX = S.s * L;
				if (enters >= 0) entry[side] += (enters - entry[side]) * (fresh ? 1 : 1 - std::exp(-dt / 0.12));
			}
			const double X = classic ? S.s * L : std::max(S.s * L - entry[side], 0.0);
			const double t = X / Ls;
			double contact = 0, crestNow = 0;
			if (!dry && fwd > 0.3)
			{
				if (t <= tb)
				{
					const double u = t / tb;
					contact = (zs + (zb - zs) * u * (2 - u)) * Ls * skim;
				}
				else
				{
					const double ph = t - tb;
					contact = ph < kPi / 2 ? Zb * std::cos(ph) : 0;
					// Aft of its crest the wave leaves the hull: it runs off at about 20 degrees and fades.
					crestNow = Zb * std::exp(-ph / 1.4);
				}
				const double wob = 1 + unsteady * (std::sin(time * 2.3 + i * 0.9 + side * 2) * 0.7 + std::sin(time * 5.1 + i * 2.3) * 0.3);
				contact *= wob;
				crestNow *= wob;
			}
			double target = 0;
			if (!dry)
			{
				const double wash = std::min(0.025 * U, 0.25) * (1 - 0.6 * plane);
				target = contact + slap + wash;
				target = std::min({target, 0.6 * (S.deck - y) + 0.3, 0.15 * L, 6.0});
			}
			const double cur = hgt[k];
			hgt[k] = F32(cur + (target - cur) * (target > cur ? kUp : kDown));
			const double ccur = crest[k];
			crest[k] = F32(ccur + (crestNow - ccur) * (crestNow > ccur ? kUp : kDown));
			const double h = hgt[k];
			const double crestH = crest[k];
			if (h > 0.03 || crestH > 0.05) any = true;

			// Across the strip: the water climbing the hull, falling away
			// outward, and (aft of the crest) the crest running off the hull.
			const double off0 = std::max(X - Xb, 0.0) * 0.36;  // tan 20 degrees
			const double cw = std::max(0.5, 1.6 * crestH);
			const double Wc = 0.6 + 1.8 * h + std::min(0.02 * U, 0.3);
			const double Wt = std::max(Wc, crestH > 0.05 ? off0 + 2.2 * cw : 0.0);
			const Vec3 rOut = p + n * Wt;
			const double waterOut = sea.SampleHeight(rOut.x, rOut.z);
			const double endFade = Smooth(S_END, S_END - 0.2, S.s);
			const double peak = std::max(h, crestH);
			const bool front = t <= tb;  // ahead of the crest: the smooth, glassy rise
			if (!classic)
			{
				highest = std::max(highest, dry ? 0 : peak);
				Row& row = rows[k];
				row.p = p;
				row.n = n;
				row.wet = dry ? 0 : 1;
				row.X = S.s * L;
				row.h = h;
				row.crest = crestH;
				row.off = off0;
				row.cw = cw;
				row.Wc = Wc;
				row.Wt = Wt;
				row.slam = slam[k];
				row.ph = std::max(t - tb, 0.0);
				row.rise = std::min(t / tb, 1.0);
				row.end = endFade;
				row.top = 1.4 * peak + 0.1;
				row.water[0] = water;
				row.water[Row::A - 1] = waterOut;
				for (int c = 1; c < Row::A - 1; c++)
				{
					const Vec3 m = p + n * (Wt * c / (Row::A - 1));
					row.water[c] = sea.SampleHeight(m.x, m.z);
				}
				for (int c = 0; c < Row::K; c++)
					row.climb[c] = dry ? 0 : std::max(Reach(S, std::min(y + row.top * c / (Row::K - 1) / upY, S.deck)) - hw, 0.0);
				if (spray && !dry) Throw(v, dt, row, k, (hull.st[std::min(i + 1, NS)].s - hull.st[std::max(i - 1, 0)].s) * 0.5 * L, breaking, wUp, bowness,
						// On the plane: the sheets that fly out from where her bottom meets the water.
						plane * std::max(fwd - 7, 0.0) * 3.0 * std::exp(-std::max(row.X - entry[side], 0.0) / (0.12 * L)));
				continue;
			}
			for (int r = 0; r < NR; r++)
			{
				const double tr = static_cast<double>(r) / (NR - 1);
				const int vi = k * NR + r;
				const double yo = Wt * tr;  // metres out from the hull
				const double uc = std::min(yo / Wc, 1.0);
				double lc = h * (1 - uc) * (1 - uc) * (1 + 2 * uc);
				// Water heaped up by a slam is a tumbling mass (gently: the strip is coarse).
				const double sl = slam[k];
				if (sl > 0.05) lc *= 1 + sl * 0.12 * (std::sin(time * 5 + i * 0.55 + r * 0.45) * 0.65 + std::sin(time * 8.3 + i * 0.9 - r * 0.7) * 0.35);
				// A fine bow's crest is a sheet that plunges: its outer face is steeper than its back.
				const double dc = yo - off0;
				const double wsd = dc > 0 ? cw * (0.55 + 0.45 * breaking) : cw;
				const double lw = crestH > 0.05 ? crestH * std::exp(-(dc / wsd) * (dc / wsd)) : 0;
				const double lift = std::max(lc, lw);
				// Keep each row outside whatever is drawn at its height (flare, belt fenders).
				const double climb = dry ? 0 : Reach(S, std::min(y + lift / upY, S.deck)) - hw;
				const double off = std::max(climb, 0.0) + 0.03 + yo;
				const double x = p.x + n.x * off;
				const double z = p.z + n.z * off;
				const double base = water + (waterOut - water) * tr;
				position[vi * 3] = static_cast<float>(x - originX);
				position[vi * 3 + 1] = static_cast<float>(base + lift + 0.02);
				position[vi * 3 + 2] = static_cast<float>(z - originZ);
				// White water: the crest as it tumbles, the churn along the hull
				// behind it, and all of it once the bow is breaking. The front
				// face of a steady bow wave stays glassy until its crest.
				const double fCrest = lw > 0 ? std::pow(lw / crestH, 2) * (0.55 + 0.45 * breaking) : 0;
				const double fHull = (1 - uc) * (front ? 0.15 + 0.85 * breaking * (0.4 + 0.6 * t / tb) : 0.8);
				const double fWash = (1 - Smooth(0.3, 0.95, uc)) * std::min(1.0, 0.35 + 0.02 * U);
				const double fSlam = slam[k] * 1.4 * (1 - 0.6 * uc);
				foam[vi] = static_cast<float>(std::max(std::min(1.0, std::max({fCrest, fHull, fWash}) * (0.6 + 0.4 * std::min(peak * 2, 1.0))), fSlam));
				// Only lifted water shows: where the strip lies flat it is the sea itself.
				alpha[vi] = static_cast<float>(dry ? 0 : (1 - Smooth(0.7, 1, tr)) * endFade * Smooth(0.02, 0.3, lift));
				flow[vi * 2] = static_cast<float>(X);
				flow[vi * 2 + 1] = static_cast<float>(yo);
			}

			// Spray off the crest where it tumbles, and off the stem when the bow is breaking.
			if (spray && !dry && fwd > 2)
			{
				const double lip = front ? h * breaking * (i < 3 ? 1 : 0.3) : crestH * (0.3 + 0.7 * breaking);
				sprayAcc[k] = F32(sprayAcc[k] + lip * fwd * 1.6 * dt);
				while (sprayAcc[k] >= 1)
				{
					sprayAcc[k] = F32(sprayAcc[k] - 1);
					const double out = off0 + (Random() - 0.3) * cw;
					const double hy = water + (front ? h : crestH) * (0.7 + 0.3 * Random());
					const double kick = 0.8 + 0.25 * std::sqrt(fwd) + Random();
					const double sx = p.x + n.x * out + (Random() - 0.5) * 0.5;
					const double sz = p.z + n.z * out + (Random() - 0.5) * 0.5;
					const double vx = v.vel.x * 0.9 + n.x * kick * (0.6 + Random());
					const double vy = kick * (0.4 + Random() * 0.8);
					const double vz = v.vel.z * 0.9 + n.z * kick * (0.6 + Random());
					const double life = 0.6 + Random() * 0.9;
					const double size = 0.02 + Random() * Random() * 0.08;
					spray->Spawn(sx, hy, sz, vx, vy, vz, life, size, water);
				}
			}
		}
		if (!classic)
		{
			// The foam this side leaves on the sea: most where it breaks, more when it slams.
			double hit = 0;
			for (int i = 0; i <= NS; i++) hit = std::max(hit, slam[side * (NS + 1) + i]);
			const double amount = enters < 0 ? 0 : std::max(breaking * Smooth(0.08, 0.5, highest), 0.8 * hit) * (1 - 0.6 * plane);
			if (amount >= now.amount) now = {entry[side], Xb, std::max(0.5, 1.3 * highest) + 0.6 * hit, amount};
		}
	}
	breaker = now;
	// Smooth the climb rates along each side for next frame (two passes of a 1-2-1 filter).
	for (int side = 0; side < 2; side++)
	{
		const int b = side * (NS + 1);
		for (int i = 0; i <= NS; i++) dImmS[b + i] = dImm[b + i];
		for (int pass = 0; pass < 2; pass++)
		{
			double prev = dImmS[b];
			for (int i = 0; i <= NS; i++)
			{
				const double cur = dImmS[b + i];
				const double next = i < NS ? dImmS[b + i + 1] : cur;
				dImmS[b + i] = F32(0.25 * prev + 0.5 * cur + 0.25 * next);
				prev = cur;
			}
		}
	}
	// The white water a slam throws down stays on the sea as the boat moves on.
	if (splash && slamAt >= 0 && slamW > 0.8)
	{
		const BowWaveHull::Station& S = hull.st[slamAt % (NS + 1)];
		const double sg = slamAt < NS + 1 ? 1 : -1;
		const Vec3 p = ToWorld(v.cg, pos, q, sg * (S.w + 0.8 + 0.3 * slamW), T, S.z);
		const double r = ClampD(0.06 * L + 0.5 * slamW, 1.2, 6);
		splash(p.x, p.z, r, Smooth(0.8, 3, slamW) * std::min(dt * 8, 0.5));
	}
	fresh = false;
	visible = any;
	if (any && classic) Normals();
	if (any && !classic) Skin(U, plane);
}

namespace
{
	double Hash(int x, int y)
	{
		uint32_t h = static_cast<uint32_t>(x) * 374761393u + static_cast<uint32_t>(y) * 668265263u;
		h = (h ^ (h >> 13)) * 1274126177u;
		return ((h ^ (h >> 16)) & 0xffff) / 65535.0;
	}
	/** Smooth noise, 0..1, about a unit across. */
	double Noise(double x, double y)
	{
		const double fx = std::floor(x), fy = std::floor(y);
		const int ix = static_cast<int>(fx), iy = static_cast<int>(fy);
		double u = x - fx, w = y - fy;
		u = u * u * (3 - 2 * u);
		w = w * w * (3 - 2 * w);
		const double a = Hash(ix, iy), b = Hash(ix + 1, iy), c = Hash(ix, iy + 1), d = Hash(ix + 1, iy + 1);
		return a + (b - a) * u + (c - a) * w + (a - b - c + d) * u * w;
	}
}

void BowWave::Skin(double U, double plane)
{
	constexpr int kPer = MS / NS;
	const auto mix = [](double a, double b, double t) { return a + (b - a) * t; };
	// The lumps run aft with the water (the breaker holds some of it back).
	const double drift = std::fmod(flowPast * 0.75, 4096.0 * grain);
	for (int side = 0; side < 2; side++)
	{
		const double b = tumble[side];
		for (int j = 0; j <= MS; j++)
		{
			const int i = std::min(j / kPer, NS - 1);
			const double f = static_cast<double>(j - i * kPer) / kPer;
			const Row &A = rows[side * (NS + 1) + i], &B = rows[side * (NS + 1) + i + 1];
			// (Where one of the two is dry the water stops between them.)
			const double wet = Smooth(0, 1, mix(A.wet, B.wet, f));
			const Vec3 p = A.p + (B.p - A.p) * f;
			Vec3 n = A.n + (B.n - A.n) * f;
			n = n.Normalized();
			const double h = mix(A.h, B.h, f) * wet, crestH = mix(A.crest, B.crest, f) * wet, off = mix(A.off, B.off, f), cw = mix(A.cw, B.cw, f);
			const double Wc = mix(A.Wc, B.Wc, f), Wt = mix(A.Wt, B.Wt, f), hit = mix(A.slam, B.slam, f), ph = mix(A.ph, B.ph, f), rise = mix(A.rise, B.rise, f);
			const double end = mix(A.end, B.end, f), top = mix(A.top, B.top, f), X = mix(A.X, B.X, f);
			const double ahead = 1 - Smooth(0, 0.8, ph);  // 1 up to the crest, 0 once it has left the hull
			const double wild = std::max(b, hit);
			const double wash = std::min(1.0, 0.3 + 0.02 * U) * (1 - 0.4 * plane) * std::min(U / 2, 1.0);
			for (int r = 0; r < MR; r++)
			{
				const double tr = static_cast<double>(r) / (MR - 1);
				const double yo = Wt * tr;  // metres out from the hull
				const double uc = std::min(yo / Wc, 1.0);
				// Against the hull: a skirt of water, or, where it breaks, a bank with a steep face.
				const double skirt = (1 - uc) * (1 - uc) * (1 + 2 * uc), bank = 1 - Smooth(0.4, 1, uc);
				const double lc = h * mix(skirt, bank, std::max(0.6 * wild * ahead, 0.5 * hit));
				// The crest once it has left her: steep on its outer face, where it tumbles.
				const double dc = yo - off;
				const double wsd = dc > 0 ? cw * mix(0.8, 0.5, b) : cw * 1.2;
				const double lw = crestH > 0.03 ? crestH * std::exp(-(dc / wsd) * (dc / wsd)) : 0;
				// (the higher of the two, without a crease where they meet)
				const double blend = 0.25 * std::max(h, crestH) + 1e-6, gap = std::max(blend - std::abs(lc - lw), 0.0) / blend;
				double lift = std::max(lc, lw) + gap * gap * blend * 0.25 * std::min(lc, lw) / (std::max(lc, lw) + 1e-6);

				// How white: the outer face and top of the bank and the crest as they
				// tumble, the torn water behind the crest, the churn along her side.
				const double lip = lift / std::max(std::max(h, crestH), 0.05);
				const double onBank = ahead * Smooth(0.05, 0.5, uc) * Smooth(0.02, 0.35, lc / std::max(h, 0.05)) * mix(0.12, 1, wild) * mix(0.55, 1, rise);
				const double sheet = ahead * mix(0.1, 0.62, wild) * (1 - uc);
				const double onCrest = crestH > 0.03 ? std::pow(lw / crestH, dc > 0 ? 0.7 : 1.4) * mix(0.3, 1, b) * Smooth(0.03, 0.25, crestH) : 0;
				const double behind = dc < 0 ? 0.52 * b * (1 - ahead) * std::exp(-ph / 2.2) * Smooth(0.03, 0.3, crestH) : 0;
				const double along = (1 - Smooth(0.15, 0.8, uc)) * wash;
				const double slapped = hit * 1.3 * (1 - 0.45 * uc);
				double white = std::max({onBank, sheet, onCrest, behind, along, slapped});
				white += 0.12 * wild * lip * lip;
				// (it opens out from where she enters the water, as a wedge, not all at once)
				const double wedge = 1 - Smooth(0.55, 1, yo / (0.12 * grain + 0.8 * std::max(X - entry[side], 0.0)));
				const double edge = (1 - Smooth(0.72, 1, tr)) * wedge;
				lift *= wedge;
				white *= edge * end * wet;

				// Lumps, finer on a small boat, more the harder it tumbles.
				const double lx = (X - drift) / grain, ly = yo / (0.75 * grain);
				const double lumps = white < 0.02 ? 0.5 : Noise(lx + 31 * side, ly - time * 0.7) * 0.62 + Noise(lx * 2.3 + 7, ly * 2.1 + time * 1.3) * 0.38;
				const double rough = std::min(white, 1.0) * mix(0.16, 0.5, wild);
				lift *= 1 + rough * (2 * lumps - 1);
				lift += rough * 0.3 * grain * (lumps - 0.35) * edge;

				// The crest leans out over its face.
				const double lean = (0.12 + 0.42 * wild) * lift * Smooth(0.1, 0.5, uc) * mix(0.75, 1.25, lumps);
				const double up = ClampD(lift / top, 0, 1) * (Row::K - 1);
				const int c = std::min(static_cast<int>(up), Row::K - 2);
				const double climb = mix(mix(A.climb[c], A.climb[c + 1], up - c), mix(B.climb[c], B.climb[c + 1], up - c), f);
				const double at = climb - 0.04 + yo + lean;
				const double wa = tr * (Row::A - 1);
				const int w = std::min(static_cast<int>(wa), Row::A - 2);
				const double base = mix(mix(A.water[w], A.water[w + 1], wa - w), mix(B.water[w], B.water[w + 1], wa - w), f);
				const int vi = (side * (MS + 1) + j) * MR + r;
				skinPos[vi * 3] = static_cast<float>(p.x + n.x * at);
				skinPos[vi * 3 + 1] = static_cast<float>(base + lift + 0.02);
				skinPos[vi * 3 + 2] = static_cast<float>(p.z + n.z * at);
				skinFlow[vi * 2] = static_cast<float>(X);
				skinFlow[vi * 2 + 1] = static_cast<float>(yo);
				skinFoam[vi] = static_cast<float>(ClampD(white, 0, 1));
				skinChurn[vi] = static_cast<float>(ClampD(std::max(white * 0.9, 0.6 * wild * std::exp(-ph / 3) * edge * end * wet), 0, 1));
				skinBody[vi] = static_cast<float>(wet * end * edge * Smooth(0.03, 0.2, lift));
			}
		}
	}
	// The normals, from the grid's own two directions.
	const auto P = [this](int vi) { return Vec3(skinPos[vi * 3], skinPos[vi * 3 + 1], skinPos[vi * 3 + 2]); };
	for (int side = 0; side < 2; side++)
		for (int j = 0; j <= MS; j++)
			for (int r = 0; r < MR; r++)
			{
				const int at = side * (MS + 1) * MR;
				const Vec3 aft = P(at + std::min(j + 1, MS) * MR + r) - P(at + std::max(j - 1, 0) * MR + r);
				const Vec3 out = P(at + j * MR + std::min(r + 1, MR - 1)) - P(at + j * MR + std::max(r - 1, 0));
				Vec3 n = side == 0 ? aft.Cross(out) : out.Cross(aft);
				n = n.Length() > 1e-9 ? n.Normalized() : Vec3(0, 1, 0);
				const int vi = at + j * MR + r;
				skinNormal[vi * 3] = static_cast<float>(n.x);
				skinNormal[vi * 3 + 1] = static_cast<float>(n.y);
				skinNormal[vi * 3 + 2] = static_cast<float>(n.z);
			}
}

void BowWave::Throw(const Vessel& v, double dt, const Row& r, int k, double ds, double tumbling, double wUp, double bowness, double whisk)
{
	const double size = std::max(r.h, r.crest);
	// Off the tumbling crest: small lumps of white water tossed out and falling
	// back at its foot, all the time.
	const double lip = tumbling * Smooth(0.15, 1.2, size) * std::exp(-r.ph / 0.9) * std::min(fwd, 14.0) * 2.2;
	// Off a bow driving into a wave: the water it displaces has nowhere to go but
	// out along the hull, faster than the bow comes down on it (a wedge's jet),
	// and flies as a sheet that tears into drops.
	const double hard = std::max(wUp - 0.9, 0.0);
	const double sheet = std::pow(hard, 1.4) * (0.15 + 0.85 * bowness) * 7.0;
	double rate = (lip + sheet + whisk) * ds;
	if (rate <= 0) return;
	rate *= 1 - Smooth(0.6, 0.97, spray->Full());
	sprayAcc[k] = std::min(sprayAcc[k] + rate * dt, 8.0);
	while (sprayAcc[k] >= 1)
	{
		sprayAcc[k] -= 1;
		const double pick = Random() * (lip + sheet + whisk);
		const bool thrown = pick < sheet, whisker = !thrown && pick < sheet + whisk;
		const double along = (Random() - 0.5) * ds;
		const double out = thrown ? 0.3 + 0.5 * r.h : r.off + (0.1 + 0.6 * Random()) * r.cw;
		const Vec3 f(r.n.z, 0, -r.n.x);  // along her side
		const double x = r.p.x + r.n.x * out + f.x * along, z = r.p.z + r.n.z * out + f.z * along;
		const double y = r.water[0] + size * (thrown ? 0.5 + 0.5 * Random() : 0.6 + 0.35 * Random());
		const double jet = whisker ? fwd * (0.12 + 0.16 * Random()) : thrown ? std::min(wUp * (1.1 + 1.2 * Random()), 13.0) : std::sqrt(G * size) * (0.35 + 0.75 * Random() * Random());
		const double lean = whisker ? 0.2 + 0.45 * Random() : thrown ? 0.55 + 0.5 * Random() : 0.75 + 0.6 * Random();  // from the horizontal, radians
		const double side = jet * std::cos(lean) + (whisker ? 0 : thrown ? 0.12 * fwd : 0.1 * fwd), rise = jet * std::sin(lean);
		const double keep = whisker ? 0.6 : thrown ? 0.75 : 0.45;  // of her own way
		const auto toss = [&](double spread, double life, double wide, int kind, double strength)
		{
			spray->Spawn(x + (Random() - 0.5) * spread, y + (Random() - 0.5) * 0.3 * spread, z + (Random() - 0.5) * spread,
				v.vel.x * keep + r.n.x * side + (Random() - 0.5) * 0.35 * jet, rise * (0.8 + 0.4 * Random()), v.vel.z * keep + r.n.z * side + (Random() - 0.5) * 0.35 * jet,
				life, wide, r.water[0], kind, strength);
		};
		const double big = whisker ? 0.3 + 0.5 * Random() : thrown ? ClampD(0.24 * jet, 0.45, 2.2) : ClampD(0.55 * size, 0.2, 1.1);
		toss(0.3 * big, thrown ? 0.9 + 0.9 * Random() : 0.45 + 0.4 * Random(), big * (0.7 + 0.6 * Random()), 2, 1);
		// (a sheet tears into several lumps, each with its own way)
		if (thrown) toss(big, 0.7 + 0.9 * Random(), 0.6 * big, 2, 1);
		const int drops = thrown || whisker ? 4 : 2;
		for (int d = 0; d < drops; d++) toss(big, 0.7 + 1.1 * Random(), 0.03 + 0.1 * Random() * Random() + 0.03 * big, 0, 1.3);
		if (thrown && jet > 3.5 && Random() < 0.25) toss(big, 1.4 + 1.2 * Random(), 1.4 * big, 1, 1.4);
	}
}

void BowWave::Normals()
{
	// Area-weighted face normals summed at each corner, as three.js does.
	std::fill(normal.begin(), normal.end(), 0.f);
	const std::vector<uint32_t>& I = Indices();
	const auto P = [this](uint32_t i) { return Vec3(position[i * 3], position[i * 3 + 1], position[i * 3 + 2]); };
	for (size_t t = 0; t + 2 < I.size(); t += 3)
	{
		const Vec3 a = P(I[t]), b = P(I[t + 1]), c = P(I[t + 2]);
		const Vec3 cb = c - b, ab = a - b;
		const Vec3 fn(cb.y * ab.z - cb.z * ab.y, cb.z * ab.x - cb.x * ab.z, cb.x * ab.y - cb.y * ab.x);
		for (int k = 0; k < 3; k++)
		{
			normal[I[t + k] * 3] += static_cast<float>(fn.x);
			normal[I[t + k] * 3 + 1] += static_cast<float>(fn.y);
			normal[I[t + k] * 3 + 2] += static_cast<float>(fn.z);
		}
	}
	for (int i = 0; i < kVerts; i++)
	{
		const Vec3 n = Vec3(normal[i * 3], normal[i * 3 + 1], normal[i * 3 + 2]).Normalized();
		normal[i * 3] = static_cast<float>(n.x);
		normal[i * 3 + 1] = static_cast<float>(n.y);
		normal[i * 3 + 2] = static_cast<float>(n.z);
	}
}
}  // namespace ss
