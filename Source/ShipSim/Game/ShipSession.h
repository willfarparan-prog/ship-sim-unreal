// The running game, without anything drawn: the sea, the five boats, the AI
// traffic and the fixed-tick loop (the browser's main.js loop).
#pragma once

#include "CoreMinimal.h"

#include "ShipCareer.h"
#include "ShipJob.h"
#include "Sky.h"
#include "Traffic.h"
#include "Vessel.h"
#include "BowWave.h"
#include "Ribbon.h"
#include "Spray.h"
#include "WakeSim.h"
#include "WaveSea.h"
#include "Weather.h"

#include <functional>
#include <memory>
#include <vector>

/** What the player is asking of the helm this frame. */
struct FHelm
{
	double Throttle = 0;   // -1..1 held: lever up or down
	int32 OrderStep = 0;   // ships: telegraph steps pressed
	double Wheel = 0;      // -1..1 held: wheel to port or starboard
	bool bStick = false;   // a gamepad stick says where the wheel is
	double Stick = 0;
	double Thruster = 0;   // -1..1
};

struct FSimBoat
{
	std::unique_ptr<ss::Vessel> Vessel;
	ss::Vec3 PrevPos;      // at the tick before, for drawing between ticks
	ss::Quat PrevQ;
	double Shelter = 1;    // how much of the open-sea waves reach it
	double ShelterTarget = 1;
	double Impact = 0;     // m/s, of the last knock
	int32 VhfChannel = 0;  // ss::kVhfChannels
	bool bDualWatch = false;  // listening to 16 as well
	bool bLowPower = false;   // the VHF on 1 W
	bool bLive = true;     // near enough the player to be simulated
};

/** A sound signal or a bump from the traffic, for a few seconds on screen. */
struct FTrafficNote
{
	FString Text;
	double Left = 10;      // seconds still to show
	bool bToYou = false;
};

/** A ship's whistle within earshot (it carries about two miles). */
struct FShipWhistle
{
	double Length = 0;    // of the ship, m: sets the pitch
	double Away = 0;      // m
	bool bToYou = false;  // meant for you: she calls on 13 too
	std::vector<double> Blasts;  // seconds each
};

class FShipSession
{
public:
	ss::WaveSea Sea;
	/** The wake of the boat you are driving: its waves, foam and bubbles. */
	ss::WakeSim Wake;
	/** Drops thrown off the hulls near you. */
	ss::Spray Spray;
	std::vector<FSimBoat> Boats;
	int32 Active = 0;
	/** The water against each hull (null: no data for her), and each boat's foam trail. */
	std::vector<std::unique_ptr<ss::BowWave>> BowWaves;
	/** Her sections (null: none), and where the water meets them this frame, for the foam there (FindHullLines). */
	std::vector<const ss::BowWaveHull*> HullShapes;
	std::vector<ss::HullLine> HullLines;
	std::vector<ss::Ribbon> Trails;
	/** Foam trails behind the four nearest traffic ships under way. */
	struct FShipTrail { int32 Ship = -1; ss::Ribbon Ribbon; };
	FShipTrail ShipTrails[4];
	bool bBowWaves = true;  // the Graphics page
	/** Where the water meets each hull this frame, those within 500 m or so of Eye (the rest wet all along, halfLength 0). */
	void FindHullLines(const ss::Vec3& Eye);
	/** A frame of the water against the hulls and the trails, as drawn from Eye. */
	void FlyWakes(double Dt, const ss::Vec3& Eye);
	int32 SeaPreset = 1;
	/** Testing (-ShipFixedSea, ShipDebug): a wind sea that stands in for every sea state. */
	struct FFixedSea
	{
		bool bOn = false;
		double WindKts = 18, HeightScale = 1, Choppiness = 0.75, From = 230;
	};
	FFixedSea FixedSea;
	/** Called after each fixed tick with the sim time (the telemetry). */
	std::function<void(double)> OnTick;
	ss::Traffic Traffic;
	int32 Density = 2;  // off, light, normal, busy
	TArray<FTrafficNote> Notes;
	TArray<FShipWhistle> Whistles;  // started this frame; ShipSound takes them
	void AddNote(const FString& Text, double Seconds, bool bToYou = false);

	// The weather: a story that unfolds (the wind builds and veers, squalls
	// come through, fog closes in) or fixed weather under the sea states,
	// and the hour of the day either way.
	ss::Weather Wx;
	bool bWxChanging = true;
	int32 WeatherChoice = 1;     // at the start: 0 fixed, 1.. the stories
	double StartHour = 15;
	double WxRate = 1;           // weather seconds a second; 0 stops the clock
	int32 WxSeed = 0;            // 0: from the clock
	int32 TrafficSeed = 0;       // testing: the traffic's dice (0: from the clock)
	double SkipHours = 0;        // testing: let the weather run this long before the start
	double StormAt = -1;         // testing: a heavy squall this many metres east of the start (0: right over it)
	ss::WxLocal Here;            // the weather where you are
	double Daylight = 1;         // 0 night .. 1 full day, after cloud
	bool bMyLights = true;      // your boat's navigation lights (L)
	bool bWakeSim = true;       // the wave simulation round your boat (Graphics page)
	bool bSpray = true;         // spray off the hulls (Graphics page)
	/** The waypoint set on the map (M), which the NAV autopilot steers for. */
	bool bWaypoint = false;
	ss::Waypoint Waypoint;
	const ss::Waypoint* WaypointOrNull() const { return bWaypoint ? &Waypoint : nullptr; }
	double Night = 0;            // for the lights: 0 day .. 1 night or thick weather

	/** The job (tutorial, towing, docking), when one is on. */
	FShipJob Job;
	/** The boats and jobs earned, and the jobs' bests. */
	FShipCareer Career;
	/** Fixed weather for a job: a sea state and a wind; and the weather back after. */
	void HoldWeather(int32 Preset, double Knots, double FromDeg);
	void ReleaseWeather(bool bWasChanging);

	void Start();
	void Switch(int32 Index);
	void ApplyHelm(double Dt, const FHelm& Helm);
	/** Run the fixed ticks for a frame of Dt seconds. */
	void Advance(double Dt);
	void SetSeaPreset(int32 Index);
	void NudgeWind(double Knots);
	void SetDensity(int32 Index);
	/** A story (0..) or -1 for fixed weather, starting at this hour (or the clock's). */
	void SetWeather(int32 Story, double Hour = -1);
	/** Load your boat (0 in ballast .. 1 full, ss::Vessel::SetLoad): she is put back afloat, stopped, where she lies. Not during a job. */
	bool SetLoad(double Load);
	/** Hand the sea back to the sea-state keys. */
	void FixWeather() { SetWeather(-1); }
	/** The weather's clock: stopped, real time, 10 times, 60 times. */
	void CycleClock();
	/** The next of the start times: dawn, morning, afternoon, dusk, night. */
	void NextHour();
	double Hour() const { return Wx.Hour(); }
	FString WeatherName() const;
	/** The story playing (0..), or -1 for fixed weather. */
	int32 WeatherStory() const { return bWxChanging ? Wx.story : -1; }
	/** Back to the true state after drawing, and the time the picture shows. */
	double RenderTime() const { return Time - ss::kTick + Accumulator; }
	/** A boat's pose part way between the last two ticks. */
	void Pose(const FSimBoat& Boat, ss::Vec3& Pos, ss::Quat& Q) const;
	ss::Vessel& Current() { return *Boats[Active].Vessel; }
	FSimBoat& CurrentBoat() { return Boats[Active]; }

private:
	double Time = 0, Accumulator = 0, ShelterTimer = 0;
	std::vector<const ss::Segment*> Near;
	std::vector<ss::TrafficTarget> Yours;  // your boats, as the traffic sees them

	// The sea the waves were last built for, and the weather's clock.
	ss::WxSea SeaBuilt;
	bool bSeaBuilt = false, bWxDriving = false;
	double SeaBuiltAt = -1e9, WxClock = 0;

	void Tick();
	void StepWeather(double Dt);
	void FlySpray(double Dt);
	/** Spray torn off the wave tops round you by a strong wind. */
	void Spindrift(double Dt);
	double SpindriftDue = 0;
	void UpdateShelter();
	void RunTraffic(double Dt);
};
