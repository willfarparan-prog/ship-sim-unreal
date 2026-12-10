// The chart as the browser draws it (ui/mapdraw.js), for any view: water,
// shallows, land, buildings, buoys, mission marks, the waypoint and the boats.
// The bridge console's chart and the full-screen map (ui/menu.js's Map page,
// BigMap here) both draw with it.
#pragma once

#include "Bridge.h"
#include "Draw2D.h"
#include "Systems.h"
#include "World.h"

#include <string>
#include <vector>

namespace ss
{
/** World point (x, z) shown at (ox, oy); `scale` pixels a metre; `rot` the bearing (radians) up. */
struct MapView
{
	double x = 0, z = 0, scale = 1, rot = 0, ox = 0, oy = 0;
	P2 ToScreen(double wx, double wz) const;
	void ToWorld(double sx, double sy, double& wx, double& wz) const;
};

struct ChartOptions
{
	double radius = 1000;    // m round the view's point worth drawing
	bool footprints = true;
	double arrow = 9;        // your boat's arrow, px
};

/** `view.x`, `view.z` and `view.heading` are your boat; `waypoint` may be null. */
void DrawChart(Picture& p, const MapView& at, const ScopeView& view, const Waypoint* waypoint, const ChartOptions& options);
void DrawDiamond(Picture& p, double x, double y, double r, Colour c);
void DrawArrow(Picture& p, double x, double y, double a, double r, double alpha = 1);
Colour WaypointColour();

/** One of your boats, as the map shows and moves her. */
struct MapBoat { double x = 0, z = 0, heading = 0; std::string name; };

/**
 * The full-screen map: pan by dragging, zoom with the wheel or buttons, click
 * to set a waypoint (on it again to clear it), drag a boat to move her and the
 * handle on your bow to turn her. Pixels are the map's own, top left (0, 0).
 */
class BigMap
{
public:
	BigMap();
	MapView view;
	double w = 0, h = 0;
	bool fitted = false;

	/** What letting go of the mouse asks for. */
	struct Action
	{
		enum Kind { None, SetWaypoint, ClearWaypoint, MoveBoat } kind = None;
		double x = 0, z = 0;
		int boat = -1, heading = 0;
	};

	void Resize(double width, double height);
	/** The whole chart in view. */
	void Fit(const World& world);
	void ZoomBy(double factor);
	/** The wheel: `delta` as a browser's deltaY (100 a notch, + out), about a point. */
	void Wheel(double delta, double sx, double sy);
	void Centre(double x, double z);

	void Hover(double sx, double sy) { hovering = true; hx = sx; hy = sy; }
	void Leave() { hovering = false; }
	void Down(double sx, double sy, const std::vector<MapBoat>& boats, int active);
	void Move(double sx, double sy);
	Action Up(const std::vector<MapBoat>& boats, const Waypoint* waypoint, bool cancel = false);
	bool Dragging() const { return down; }
	/** Grabbed with the mouse: 1 a boat, 2 your boat's turning handle. */
	int GrabAt(double sx, double sy, const std::vector<MapBoat>& boats, int active, int& boat) const;

	/** The map: chart, graticule, place names, scale bar, your bow handle, a boat being dragged. */
	void Draw(Picture& p, const World& world, const ScopeView& seen, const Waypoint* waypoint, const std::vector<MapBoat>& boats, int active) const;
	/** The readout's lines: position under the pointer, range and bearing, the waypoint. */
	std::vector<Row> Info(const World& world, const std::vector<MapBoat>& boats, int active, const Waypoint* waypoint) const;

	bool hovering = false;
	double hx = 0, hy = 0;

private:
	struct Line { std::vector<P2> pts; std::string label; bool lat; };
	std::vector<Line> graticule;  // world metres
	bool down = false, moved = false;
	double downX = 0, downY = 0, viewX = 0, viewZ = 0;
	int grab = 0, grabBoat = -1;
	// The boat being dragged: where to, and her heading.
	bool ghost = false;
	int ghostBoat = -1, ghostHeading = 0;
	double gx = 0, gz = 0;
	P2 Handle(const MapBoat& b, double heading) const;
};

/** "1.25 nm · 093°" from one point to another. */
std::string RangeBearing(double fx, double fz, double tx, double tz);
} // namespace ss
