// The faces of the helm's instruments (the browser's cockpit/draw.js): dials,
// repeaters, LCD panels and the bridge displays, each drawn by the name the
// browser's FACES table gives it, from the one snapshot of the boat the
// cockpit takes each frame (the browser's Cockpit.sample). Drawing units are
// the screen's pixels, as on the browser's canvases, so each face is ported
// line for line. Words go in the picture's labels (Unreal draws them with its
// own fonts) and the radar and chart pictures in `images`, for whoever shows
// the face to lay in.
#pragma once

#include "Draw2D.h"
#include "Systems.h"

#include <string>
#include <vector>

namespace ss
{
class Vessel;

/** What the instruments show (the browser's `d`). */
struct CockpitData
{
	double t = 0;                       // s since the cockpit was built
	double hdg = 0, cog = 0;            // degrees true
	double sog = 0, stw = 0;            // knots
	double rot = 0;                     // degrees a minute
	double rudder = 0, rudderCmd = 0;   // degrees, + starboard
	double maxRudder = 35, steerFrac = 0;
	double engine = 0, thrCmd = 0;      // -1..1
	std::vector<double> rpm;            // per engine; - astern on ships
	double maxRpm = 1;
	bool twoWay = false, telegraph = false;
	std::vector<std::string> engNames;
	std::vector<EngineState> engState;
	int order = kTelegraphStop;
	double depth = 0, ukc = 0;          // m
	double aws = 0, awa = 0;            // knots; degrees off the bow, + starboard
	double tws = 0, twd = 0;            // knots; degrees from
	double hs = 0;                      // significant wave height, m
	ApMode apMode = ApMode::Off;
	double apCourse = 0;
	double fuel = 1, burn = 0;          // 0..1; litres an hour
	double thruster = 0;
	int ch = 0;                         // kVhfChannels
	bool lights = true, underwaterLights = false;
	double lat = 0, lon = 0, hours = 12;
	std::string clock;
	std::vector<std::string> alarms;
	std::vector<double> az;             // thrust direction per unit, degrees off the bow
	bool night = false;
	double oilPsi = 0, waterF = 0, volts = 12.6;
	std::string radarRange, radarRings;
	std::vector<double> depthTrace;     // the bridge's, under the keel, newest last
};

/** What the cockpit samples besides the boat. */
struct CockpitEnv
{
	double windSpeed = 0, windFrom = 0;  // m/s; degrees from
	double sigHeight = 0;
	double hours = 12;
	double daylight = 1;                 // 0 night .. 1 day
	int vhf = 0;
	bool lights = true, underwaterLights = false;
	double rangeNm = 3, ringsNm = 0.5;
	const std::vector<double>* depthTrace = nullptr;
};

/** Fill `d` from the boat, once a frame (the browser's Cockpit.sample). */
void SampleCockpit(CockpitData& d, const Vessel& v, double dt, const CockpitEnv& env);

/** A face as a layout names it: the browser's [name, ...args], strings and numbers apart in order. */
struct FaceSpec
{
	std::string name;
	std::vector<std::string> s;
	std::vector<double> n;
};

/** One of the shared pictures laid into a face: 0 the radar, 1 the chart. */
struct FaceImage { int source = 0; double x = 0, y = 0, w = 0, h = 0; };

struct FaceOut
{
	Picture pic;
	std::vector<FaceImage> images;
};

/** Draw a face W x H pixels. False if there is no face by that name. */
bool DrawFace(FaceOut& out, const FaceSpec& face, double W, double H, const CockpitData& d);

/** As the browser's formatLatLon. */
std::string FormatLatLon(double lat, double lon, int digits);
} // namespace ss
