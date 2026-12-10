#include "Pier.h"

namespace ss
{
static Segment Capsule2D(double ax, double az, double bx, double bz, double r)
{
	return {ax, az, bx, bz, r, std::min(ax, bx) - r, std::max(ax, bx) + r, std::min(az, bz) - r, std::max(az, bz) + r};
}

void Pier::OnFace(double s, double o, double& x, double& z) const
{
	x = shoreX + alongX * s + outX * (faceOff + o);
	z = shoreZ + alongZ * s + outZ * (faceOff + o);
}

bool Pier::Near(double x, double z, double r) const
{
	for (const Segment& ob : obstacles)
	{
		if (x < ob.minX - r || x > ob.maxX + r || z < ob.minZ - r || z > ob.maxZ + r) continue;
		const double dx = ob.bx - ob.ax, dz = ob.bz - ob.az;
		const double l2 = dx * dx + dz * dz;
		const double t = l2 > 0 ? Clamp(((x - ob.ax) * dx + (z - ob.az) * dz) / l2, 0, 1) : 0;
		if (std::hypot(ob.ax + dx * t - x, ob.az + dz * t - z) < ob.r + r) return true;
	}
	return false;
}

Pier THeadPier(double shoreX, double shoreZ, double alongX, double alongZ, double outX, double outZ, double reach, double headLength)
{
	constexpr double headWidth = 8, trestleWidth = 6, bollardPitch = 10;
	Pier p;
	p.shoreX = shoreX;
	p.shoreZ = shoreZ;
	p.alongX = alongX;
	p.alongZ = alongZ;
	p.outX = outX;
	p.outZ = outZ;
	const auto at = [&](double s, double o, double& x, double& z) {
		x = shoreX + alongX * s + outX * o;
		z = shoreZ + alongZ * s + outZ * o;
	};
	const double half = headLength / 2, hw = headWidth / 2;
	at(0, reach, p.centreX, p.centreZ);
	p.faceOff = reach + hw;  // the face, from the shore
	at(-half + 1, p.faceOff, p.runAX, p.runAZ);
	at(half - 1, p.faceOff, p.runBX, p.runBZ);
	double t0x, t0z, t1x, t1z, h0x, h0z, h1x, h1z;
	at(0, -15, t0x, t0z);
	at(0, reach - hw, t1x, t1z);
	at(-half + hw, reach, h0x, h0z);
	at(half - hw, reach, h1x, h1z);
	for (double s = -half + 4; s <= half - 4 + 1e-6; s += bollardPitch)
	{
		Bollard b;
		at(s, p.faceOff - 1.0, b.x, b.z);
		b.y = p.deck + 0.6;
		p.bollards.push_back(b);
	}
	p.faceX = (p.runAX + p.runBX) / 2;
	p.faceZ = (p.runAZ + p.runBZ) / 2;
	p.faceLength = headLength;
	p.obstacles = {Capsule2D(t0x, t0z, t1x, t1z, trestleWidth / 2), Capsule2D(h0x, h0z, h1x, h1z, hw)};
	p.fenders = {MakeFenderLine(p.runAX, p.runAZ, p.runBX, p.runBZ, 0.9, 0.5, 50e3)};
	DeckBox trestle, head;
	at(0, (reach - hw - 15) / 2, trestle.x, trestle.z);
	trestle.lenAlong = trestleWidth;
	trestle.lenOut = reach - hw + 15;
	head = {p.centreX, p.centreZ, headLength, headWidth};
	p.boxes = {trestle, head};
	return p;
}
} // namespace ss
