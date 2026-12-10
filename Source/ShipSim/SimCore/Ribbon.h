// A foam trail behind a boat (the browser's vessels/wake.js): a ribbon of
// points dropped at the stern that spread out and fade with age. Each edge is
// seated on the waves every frame so the foam rides the swell. The boat you
// drive has the wave simulation round her (WakeSim); this is for the trail
// beyond it, for your other boats and for the traffic.
#pragma once

#include <cstdint>
#include <deque>
#include <vector>

namespace ss
{
class Sea;

class Ribbon
{
public:
	double width = 4;       // starting width (m)
	double life = 30;       // seconds
	double spread = 0.25;   // widening, m/s per m/s of boat speed
	double interval = 0.25; // s between points
	// The square patch (world m) where the wave simulation draws this boat's
	// foam: the ribbon fades out inside it. half <= 0: none.
	double simX = 0, simZ = 0, simHalf = 0;

	void Configure(double inWidth, double inLife, double inSpread, double inInterval);
	void Clear();
	/** A frame: the stern now, the way she heads (unit x, z), her speed, whether the screws are in the water. */
	void Update(double dt, Sea& sea, double sternX, double sternZ, double fwdX, double fwdZ, double speed, bool propWet, bool near);

	// What to draw: two corners a point, left then right.
	std::vector<float> position;  // x, y, z (world)
	std::vector<float> alpha;
	std::vector<float> along;     // the texture's v: metres travelled / (width x 4)
	int Points() const { return drawn; }
	bool visible = false;

private:
	struct Point
	{
		double x, z, dx, dz, age, speed, strength, dist;
		bool start, end;
		double hl = 0, hr = 0;
		bool sampled = false;
	};
	std::deque<Point> points;
	size_t max = 122;
	double timer = 0, travelled = 0, lastX = 0, lastZ = 0;
	bool haveLast = false;
	uint32_t frame = 0;
	int drawn = 0;
};
}  // namespace ss
