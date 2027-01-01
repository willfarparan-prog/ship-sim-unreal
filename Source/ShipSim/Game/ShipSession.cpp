#include "ShipSession.h"

#include "ShipData.h"
#include "ShipProfile.h"

#include "Collision.h"

#include <memory>
#include <random>

namespace
{
	constexpr double kLiveRange = 3000;  // m: boats farther off lie still
	constexpr double kSprayRange = 800;  // m: boats farther off throw no spray

	/** Open water, deep enough for the hull, near (X, Z). */
	void Berth(const ss::World& World, const ss::BoatDef& Def, double& X, double& Z)
	{
		World.ClearWater(X, Z, Def.L);
		const double Need = Def.T * 1.25;
		const auto Good = [&](double PX, double PZ) {
			return World.ChartedDepth(PX, PZ) >= Need && World.DistanceToCoast(PX, PZ, Def.L) >= Def.L * 0.6;
		};
		if (Good(X, Z)) return;
		for (double R = 50; R < 5000; R += 50)
			for (int32 A = 0; A < 24; A++)
			{
				const double PX = X + FMath::Cos(A / 24.0 * 2 * PI) * R;
				const double PZ = Z + FMath::Sin(A / 24.0 * 2 * PI) * R;
				if (Good(PX, PZ))
				{
					X = PX;
					Z = PZ;
					return;
				}
			}
	}
}

void FShipSession::Start()
{
	const ss::World& World = ShipData::World();
	Sea.world = &World;
	// The boats float on the waves your boat's wake makes too.
	Sea.wakeHeight = [this](double X, double Z) { return bWakeSim ? Wake.Sample(X, Z) : 0.0; };
	// And on the surf on the beaches. Testing: -ShipSurf=0 none.
	static const bool bSurf = [] { int32 V = 1; FParse::Value(FCommandLine::Get(), TEXT("ShipSurf="), V); return V != 0; }();
	if (bSurf) Sea.shoreHeight = [this](double X, double Z) { return ss::surf::HeightAt(ShipData::World(), X, Z, Sea.time, Sea.surfParams); };
	SetSeaPreset(SeaPreset);
	Boats.clear();
	for (const ss::BoatDef& Def : ShipData::Boats())
	{
		FSimBoat Boat;
		Boat.Vessel = std::make_unique<ss::Vessel>(Def, Sea);
		double X = Def.spawnX, Z = Def.spawnZ;
		Berth(World, Def, X, Z);
		Boat.Shelter = Boat.ShelterTarget = Sea.ShelterAt(X, Z);
		Sea.shelter = Boat.Shelter;
		Boat.Vessel->Place(X, Z, Def.spawnHeading);
		// Testing: -ShipLoad=<0..1> loads every boat (0 in ballast, 1 full: her design load).
		static const double StartLoad = [] { double V = 1; FParse::Value(FCommandLine::Get(), TEXT("ShipLoad="), V); return V; }();
		if (StartLoad < 1) Boat.Vessel->SetLoad(StartLoad);
		Boat.PrevPos = Boat.Vessel->pos;
		Boat.PrevQ = Boat.Vessel->q;
		Boats.push_back(std::move(Boat));
	}
	Active = FMath::Clamp(Active, 0, static_cast<int32>(Boats.size()) - 1);
	BowWaves.clear();
	HullShapes.clear();
	HullLines.assign(Boats.size(), ss::HullLine());
	Trails.clear();
	for (const FSimBoat& Boat : Boats)
	{
		const ss::BowWaveHull* Hull = nullptr;
		for (const ss::BowWaveHull& Each : ShipData::BowWaveHulls())
			if (Each.id == Boat.Vessel->def->id) Hull = &Each;
		BowWaves.push_back(Hull && Hull->st.size() == ss::BowWave::NS + 1 ? std::make_unique<ss::BowWave>(*Hull) : nullptr);
		HullShapes.push_back(Hull);
		ss::Ribbon Trail;
		if (Hull) Trail.Configure(Hull->wakeWidth, Hull->wakeLife, Hull->wakeSpread, Hull->wakeInterval);
		else Trail.Configure(4, 30, 0.25, 0.25);
		Trails.push_back(std::move(Trail));
	}

	Traffic.SetRoutes(ShipData::Routes());
	Traffic.env.isClear = [this, &World](double X, double Z, double R) {
		return !World.IsLand(X, Z) && World.DistanceToCoast(X, Z, R) >= R && !(Job.Pier && Job.Pier->Near(X, Z, R));
	};
	Traffic.env.depth = [this](double X, double Z) { return Sea.DepthAt(X, Z); };
	const auto Dice = std::make_shared<std::mt19937>(TrafficSeed != 0 ? static_cast<uint32>(TrafficSeed) : static_cast<uint32>(FDateTime::Now().GetTicks()));
	Traffic.random = [Dice] { return std::uniform_real_distribution<double>(0.0, 1.0)(*Dice); };
	// Fog and rain slow the traffic and bring out its fog signals.
	Traffic.env.visibility = [this](double X, double Z) {
		if (!bWxChanging) return ss::kInfinity;
		ss::WxLocal There;
		Wx.At(X, Z, There);
		return There.visibility;
	};
	Traffic.Clear();
	Traffic.events.clear();
	Notes.Reset();
	SetDensity(Density);
	bSeaBuilt = bWxDriving = false;
	SetWeather(WeatherChoice - 1, StartHour);
	if (bWxChanging && SkipHours > 0)
	{
		// Let the day go by: the weather here after SkipHours, at once.
		const ss::Vec3 P = Current().pos;
		double X = P.x, Z = P.z;
		for (long Step = 0, Steps = static_cast<long>(SkipHours * 360); Step < Steps; Step++) Wx.Update(10, &X, &Z);
		bSeaBuilt = false;
		StepWeather(0);
	}
	if (bWxChanging && StormAt >= 0)
	{
		// Testing: a strong squall cell where you can see it.
		const ss::Vec3 P = Current().pos;
		ss::WxCell Cell;
		Cell.id = 900;
		Cell.x = P.x + StormAt;
		Cell.z = P.z;
		Cell.r = 2500;
		Cell.rain = 45;
		Cell.gust = 12;
		Cell.life = 5000;
		Cell.age = 1500;
		Cell.I = 1;
		Wx.cells.push_back(Cell);
		StepWeather(0);
	}
}

void FShipSession::SetWeather(int32 Story, double Hour)
{
	if (Hour < 0) Hour = Wx.Hour();
	bSeaBuilt = false;
	if (Story < 0)
	{
		bWxChanging = false;
		Wx.SetHour(Hour);
	}
	else
	{
		bWxChanging = true;
		Wx.Reset(Story, Hour, WxSeed != 0 ? WxSeed : static_cast<int32>(FDateTime::UtcNow().ToUnixTimestamp() & 0x7fffffff));
	}
	StepWeather(0);
}

void FShipSession::CycleClock()
{
	static const double Rates[] = {1, 10, 60, 0};
	int32 At = 0;
	for (int32 I = 0; I < 4; I++)
		if (Rates[I] == WxRate) At = I;
	WxRate = Rates[(At + 1) % 4];
}

void FShipSession::NextHour()
{
	static const double Starts[] = {6, 9.5, 15, 18.25, 22};
	const double Now = Wx.Hour();
	double Pick = Starts[0];
	for (const double H : Starts)
		if (H > Now + 0.01)
		{
			Pick = H;
			break;
		}
	Wx.SetHour(Pick);
}

FString FShipSession::WeatherName() const
{
	return bWxChanging ? FString(UTF8_TO_TCHAR(ss::StoryAt(Wx.story).label)) : FString(TEXT("Fixed weather"));
}

// Once a frame: the clock, the weather where you are, and the sea it makes.
// The boats feel the wind at once; the waves follow a wind averaged over a
// quarter of an hour, and the FFT sea is rebuilt in small steps (at most
// every 20 s) as that changes. Its tile size stays put, so waves grow
// rather than jump. As the browser's weatherTick.
void FShipSession::StepWeather(double Dt)
{
	if (Boats.empty()) return;
	WxClock += Dt;
	const double Wdt = Dt * WxRate;
	if (bWxChanging)
	{
		const ss::Vec3 P = Current().pos;
		double X = P.x, Z = P.z;
		Wx.Update(Wdt, &X, &Z);
		Here = Wx.local;
		const ss::WxSea& S = Wx.sea;
		const bool bMoved = !bSeaBuilt || !bWxDriving || std::fabs(S.windSpeed - SeaBuilt.windSpeed) > 0.75 ||
			std::fabs(ss::Wrap180(S.windFrom - SeaBuilt.windFrom)) > 8 || std::fabs(S.swellHeight - SeaBuilt.swellHeight) > 0.15 ||
			std::fabs(ss::Wrap180(S.swellFrom - SeaBuilt.swellFrom)) > 10;
		if (bMoved && (!bSeaBuilt || !bWxDriving || WxClock - SeaBuiltAt > 20))
		{
			const double Knots = S.windSpeed / ss::kKnot;
			Sea.windKts = Knots;
			Sea.windFrom = S.windFrom;
			Sea.heightScale = ss::HeightScaleFor(Knots);
			Sea.choppiness = ss::ChoppinessFor(Knots);
			Sea.swellHeight = S.swellHeight;
			Sea.swellPeriod = S.swellPeriod;
			Sea.swellFrom = S.swellFrom;
			Sea.tile = Wx.tile;
			Sea.Build();
			SeaBuilt = S;
			bSeaBuilt = true;
			SeaBuiltAt = WxClock;
			UpdateShelter();
		}
		// The wind the boats and the foam feel is the wind here.
		Sea.windSpeed = Here.windSpeed;
		Sea.windFrom = Here.windFrom;
	}
	else
	{
		// Fixed weather: only the time of day moves on.
		Wx.startHour = std::fmod(Wx.startHour + Wdt / 3600, 24.0);
		if (bWxDriving)
		{
			Sea.tile = 0;
			SetSeaPreset(SeaPreset);
		}
		Here = ss::WxLocal();
		Here.windSpeed = Sea.windSpeed;
		Here.windFrom = Sea.windFrom;
		// Testing: -ShipClouds=<0..1>, the cloud cover of fixed weather (to set the sea beside photographs).
		static const double FixedClouds = [] { double V = 0.25; FParse::Value(FCommandLine::Get(), TEXT("ShipClouds="), V); return FMath::Clamp(V, 0.0, 1.0); }();
		Here.clouds = FixedClouds;
	}
	bWxDriving = bWxChanging;
	Daylight = ss::DaylightFor(ss::SunDirection(Wx.Hour()).y, Here.clouds);
	Night = ss::NightForLights(Daylight, Here.visibility);
}

void FShipSession::SetDensity(int32 Index)
{
	Density = FMath::Clamp(Index, 0, ss::kDensityCount - 1);
	Traffic.SetCount(ss::kDensityShips[Density]);
}

// Once a frame, after the ticks: the traffic sails, and says its piece.
void FShipSession::RunTraffic(double Dt)
{
	Yours.clear();
	for (int32 I = 0; I < static_cast<int32>(Boats.size()); I++)
	{
		const ss::Vessel& V = *Boats[I].Vessel;
		ss::NavStatus Status = V.systems.anchor.state != ss::AnchorState::Up ? ss::NavStatus::Anchored : ss::NavStatus::Power;
		// A job's dead ship is not under command, and a tug towing can't get out of your way.
		if (Job.Mission) Job.Mission->StatusOf(V, Status);
		Yours.push_back({-1 - I, {V.pos.x, V.pos.z, V.vel.x, V.vel.z, V.Heading(), Status}, V.def->L, V.def->B, V.def->name});
	}
	const ss::Vec3 Player = Current().pos;
	const ss::Pt Focus{Player.x, Player.z};
	Traffic.Update(Dt, &Focus, Yours);

	for (FTrafficNote& Note : Notes) Note.Left -= Dt;
	Notes.RemoveAll([](const FTrafficNote& Note) { return Note.Left <= 0; });
	const int32 You = -1 - Active;
	Whistles.Reset();
	for (const ss::TrafficEvent& Event : Traffic.events)
	{
		const double Away = std::hypot(Event.x - Player.x, Event.z - Player.z);
		const bool bToYou = Event.targetId == You;
		const FString Ship = UTF8_TO_TCHAR(Event.ship.c_str());
		if (Event.kind == ss::TrafficEvent::Kind::Contact)
		{
			if (bToYou || Away < 1500)
				Notes.Add({FString::Printf(TEXT("Contact with %s (%s)"), *Ship, UTF8_TO_TCHAR(Event.label.c_str())), 10, bToYou});
			continue;
		}
		if (Away <= 3700) Whistles.Add({Event.L, Away, bToYou && Event.kind == ss::TrafficEvent::Kind::Signal, Event.blasts});
		if (Event.kind == ss::TrafficEvent::Kind::Fog)
		{
			// Rule 35: a ship's fog signal, heard (and placed by ear) if she is not seen.
			if (Away < 3000 && Away > Here.visibility)
				Notes.Add({FString::Printf(TEXT("Fog signal about %03d°: %s"),
					FMath::RoundToInt(ss::BearingOf(Event.x - Player.x, Event.z - Player.z)) % 360, UTF8_TO_TCHAR(Event.text.c_str())), 10, false});
			continue;
		}
		// A ship's whistle carries about two miles.
		if (Event.kind != ss::TrafficEvent::Kind::Signal || Away > 3700 || (!bToYou && Away >= 1800)) continue;
		FString Text = Ship + TEXT(": ") + UTF8_TO_TCHAR(Event.text.c_str());
		if (!bToYou) Text += FString(TEXT("  (to ")) + UTF8_TO_TCHAR(Event.targetName.c_str()) + TEXT(")");
		Notes.Add({Text, 10, bToYou});
	}
	Traffic.events.clear();
	while (Notes.Num() > 4) Notes.RemoveAt(0);
}

void FShipSession::AddNote(const FString& Text, double Seconds, bool bToYou)
{
	Notes.Add({Text, Seconds, bToYou});
	while (Notes.Num() > 4) Notes.RemoveAt(0);
}

void FShipSession::HoldWeather(int32 Preset, double Knots, double FromDeg)
{
	bWxChanging = false;
	StepWeather(0);  // the sea back in the sea states' hands
	SetSeaPreset(Preset);
	Sea.windKts = Knots;
	Sea.windFrom = FromDeg;
	Sea.Build();
	Here.windSpeed = Sea.windSpeed;
	Here.windFrom = FromDeg;
	UpdateShelter();
}

void FShipSession::ReleaseWeather(bool bWasChanging)
{
	if (!bWasChanging) return;
	bWxChanging = true;  // the story picks up where it was
	bSeaBuilt = false;
	StepWeather(0);
}

void FShipSession::Switch(int32 Index)
{
	if (Index >= 0 && Index < static_cast<int32>(Boats.size())) Active = Index;
}

bool FShipSession::SetLoad(double Load)
{
	if (Job.Mission) return false;
	FSimBoat& Boat = CurrentBoat();
	Sea.shelter = Boat.Shelter;
	Boat.Vessel->SetLoad(Load);
	Boat.PrevPos = Boat.Vessel->pos;
	Boat.PrevQ = Boat.Vessel->q;
	return true;
}

void FShipSession::SetSeaPreset(int32 Index)
{
	SeaPreset = FMath::Clamp(Index, 0, ss::kSeaStates - 1);
	const ss::SeaState& State = ss::kSeaPresets[SeaPreset];
	Sea.windKts = State.windKts;
	Sea.heightScale = State.heightScale;
	Sea.choppiness = State.choppiness;
	Sea.swellHeight = State.swellHeight;
	Sea.swellPeriod = State.swellPeriod;
	if (FixedSea.bOn)
	{
		Sea.windKts = FixedSea.WindKts;
		Sea.windFrom = FixedSea.From;
		Sea.heightScale = FixedSea.HeightScale;
		Sea.choppiness = FixedSea.Choppiness;
		Sea.swellHeight = 0;
		Sea.swellPeriod = 11;
	}
	Sea.Build();
	UpdateShelter();
}

void FShipSession::NudgeWind(double Knots)
{
	Sea.windKts = FMath::Clamp(Sea.windKts + Knots, 0.0, 60.0);
	Sea.Build();
	UpdateShelter();
}

void FShipSession::UpdateShelter()
{
	for (FSimBoat& Boat : Boats) Boat.ShelterTarget = Sea.ShelterAt(Boat.Vessel->pos.x, Boat.Vessel->pos.z);
}

void FShipSession::ApplyHelm(double Dt, const FHelm& Helm)
{
	ss::Vessel& V = Current();
	const ss::PhysicsDef& P = V.def->physics;
	ss::Systems& Sys = V.systems;

	// Ships take engine orders on the telegraph; others have a free throttle.
	if (Sys.cfg->telegraph)
	{
		if (Helm.OrderStep != 0) Sys.StepOrder(V, Helm.OrderStep);
	}
	else
	{
		const double Rate = P.autoCenter ? 0.8 : 0.4;
		V.throttleCmd = FMath::Clamp(V.throttleCmd + Helm.Throttle * Rate * Dt, -1.0, 1.0);
		if (Helm.Throttle == 0 && FMath::Abs(V.throttleCmd) < 0.03) V.throttleCmd = 0;
	}

	const bool bSteering = Helm.Wheel != 0 || (Helm.bStick && FMath::Abs(Helm.Stick) > 0.01);
	if (bSteering && Sys.ap.mode != ss::ApMode::Off)
	{
		Sys.ap.mode = ss::ApMode::Off;
		Sys.Flash("Autopilot off - hand steering");
	}
	const double SteerRate = P.autoCenter ? 2.5 : 0.8;
	V.steerCmd = FMath::Clamp(V.steerCmd + Helm.Wheel * SteerRate * Dt, -1.0, 1.0);
	if (P.autoCenter && !bSteering && Sys.ap.mode == ss::ApMode::Off) V.steerCmd *= FMath::Exp(-Dt * 6);
	if (Helm.bStick && Sys.ap.mode == ss::ApMode::Off) V.steerCmd = Helm.Stick;

	Sys.thrusterCmd = Helm.Thruster;
}

void FShipSession::Advance(double Dt)
{
	if (Job.Paused()) return;  // the briefing or the result is up
	Job.MessageLeft = FMath::Max(0.0, Job.MessageLeft - Dt);
	{
		SHIP_SCOPE(Weather);
		StepWeather(FMath::Min(Dt, 0.1));
	}
	// The surf follows the sea (SimCore/Surf).
	Sea.surfParams = ss::surf::ParamsFor(Sea.SignificantHeight(), Sea.swellPeriod);
	Accumulator += FMath::Min(Dt, 0.1);
	{
		SHIP_SCOPE(SimTicks);
		while (Accumulator >= ss::kTick && !Job.Paused())
		{
			Accumulator -= ss::kTick;
			Time += ss::kTick;
			Tick();
		}
	}
	{
		SHIP_SCOPE(Traffic);
		RunTraffic(FMath::Min(Dt, 0.1));
	}
	if (!Boats.empty() && bWakeSim)
	{
		SHIP_SCOPE(WakeSim);
		Wake.Update(FMath::Min(Dt, 0.1), Current());
	}
	{
		SHIP_SCOPE(Spray);
		FlySpray(FMath::Min(Dt, 0.1));
	}
	ShelterTimer += Dt;
	if (ShelterTimer > 1)
	{
		ShelterTimer = 0;
		UpdateShelter();
	}
}

void FShipSession::FindHullLines(const ss::Vec3& Eye)
{
	// The sea as it is drawn this frame, and the boats where they are drawn on it.
	const double Was = Sea.time, WasShelter = Sea.shelter;
	Sea.time = RenderTime();
	for (int32 I = 0; I < static_cast<int32>(Boats.size()); I++)
	{
		const ss::Vessel& V = *Boats[I].Vessel;
		ss::HullLine Line;
		Line.wet = true;
		if (HullShapes[I] && std::hypot(V.pos.x - Eye.x, V.pos.z - Eye.z) < 500 + V.def->L)
		{
			ss::Vec3 Pos;
			ss::Quat Q;
			Pose(Boats[I], Pos, Q);
			Sea.shelter = Boats[I].Shelter;
			Line = ss::FindHullLine(*HullShapes[I], V, Sea, Pos, Q);
		}
		if (I == Active) Wake.SetWet(Line.wet, Line.aft, Line.fore);
		HullLines[I] = Line;
	}
	Sea.time = Was;
	Sea.shelter = WasShelter;
}

void FShipSession::FlyWakes(double Dt, const ss::Vec3& Eye)
{
	if (Boats.empty() || Dt <= 0) return;
	// The sea as it is drawn this frame, which the boats are drawn on too.
	const double Was = Sea.time, WasShelter = Sea.shelter;
	Sea.time = RenderTime();
	const std::shared_ptr<const ss::WakeFrame> Frame = bWakeSim ? Wake.Latest() : nullptr;
	for (int32 I = 0; I < static_cast<int32>(Boats.size()); I++)
	{
		FSimBoat& Boat = Boats[I];
		const ss::Vessel& V = *Boat.Vessel;
		ss::Vec3 Pos;
		ss::Quat Q;
		Pose(Boat, Pos, Q);
		Sea.shelter = Boat.Shelter;
		const double Away = std::hypot(Pos.x - Eye.x, Pos.z - Eye.z);
		// Her trail, handing over to the simulated wake close to the boat you drive.
		ss::Ribbon& Trail = Trails[I];
		Trail.simHalf = 0;
		if (I == Active && Frame)
		{
			Trail.simX = Frame->cx;
			Trail.simZ = Frame->cz;
			Trail.simHalf = Frame->extent / 2;
		}
		const ss::Vec3 Stern = V.propR.Rotated(Q) + Pos, Ahead = ss::Vec3(0, 0, -1).Rotated(Q);
		Trail.Update(Dt, Sea, Stern.x, Stern.z, Ahead.x, Ahead.z, V.speed, V.propWater > -0.3, Away < 6000);
		// The water against her hull, only from fairly close.
		if (ss::BowWave* Bow = BowWaves[I].get())
		{
			if (bBowWaves && Boat.bLive && Away < 900 + V.def->L * 3)
			{
				Bow->spray = bSpray ? &Spray : nullptr;
				if (I == Active && bWakeSim) Bow->splash = [this](double X, double Z, double R, double Amount) { Wake.Splash(X, Z, R, Amount); };
				else Bow->splash = nullptr;
				Bow->Update(V, Dt, Sea, Pos, Q);
			}
			else Bow->Hide();
		}
	}

	// The four nearest ships under way within 1.5 km get a foam trail.
	Sea.shelter = CurrentBoat().Shelter;
	TArray<TPair<double, const ss::TrafficShip*>> Nearest;
	for (const auto& Ship : Traffic.ships)
	{
		const double Away = std::hypot(Ship->x - Eye.x, Ship->z - Eye.z);
		if (Away < 1500 && Ship->speed > 1) Nearest.Emplace(Away, Ship.get());
	}
	Nearest.Sort([](const auto& A, const auto& B) { return A.Key < B.Key; });
	if (Nearest.Num() > 4) Nearest.SetNum(4);
	const auto Find = [&Nearest](int32 Id) { return Nearest.ContainsByPredicate([Id](const auto& N) { return N.Value->id == Id; }); };
	for (FShipTrail& T : ShipTrails)
		if (T.Ship >= 0 && !Find(T.Ship)) T.Ship = -1;
	for (const auto& N : Nearest)
	{
		const ss::TrafficShip& Ship = *N.Value;
		bool bHas = false;
		for (const FShipTrail& T : ShipTrails) bHas |= T.Ship == Ship.id;
		if (bHas) continue;
		for (FShipTrail& T : ShipTrails)
			if (T.Ship < 0)
			{
				T.Ship = Ship.id;
				T.Ribbon.Configure(Ship.T->B * 0.8, 40, Ship.T->L > 80 ? 0.2 : 0.35, 0.4);
				break;
			}
	}
	for (FShipTrail& T : ShipTrails)
	{
		const ss::TrafficShip* Ship = nullptr;
		for (const auto& N : Nearest)
			if (N.Value->id == T.Ship) Ship = N.Value;
		if (!Ship)
		{
			T.Ribbon.visible = false;
			continue;
		}
		const double S = std::sin(ss::Deg2Rad(Ship->heading)), C = std::cos(ss::Deg2Rad(Ship->heading));
		T.Ribbon.Update(Dt, Sea, Ship->x - S * Ship->T->L * 0.5, Ship->z + C * Ship->T->L * 0.5, S, -C, Ship->speed, true, true);
	}
	Sea.time = Was;
	Sea.shelter = WasShelter;
}

// Spindrift: from a fresh breeze up, the wind tears spray off the sharp tops of
// the waves and carries it downwind. Spots round you are tried each step; where
// one is a high, sharp crest on the sea the boats float on, a puff goes up.
void FShipSession::Spindrift(double Dt)
{
	const double U = Sea.windSpeed, Blow = FMath::Clamp((U - 11) / 12, 0.0, 1.0);
	if (Blow <= 0) return;
	const ss::Vec3 Player = Current().pos;
	Sea.shelter = CurrentBoat().Shelter;
	const double Hs = Sea.SignificantHeight() * Sea.shelter;
	if (Hs < 0.5) return;
	const double Toward = FMath::DegreesToRadians(Sea.windFrom + 180);
	const double Dx = FMath::Sin(Toward), Dz = -FMath::Cos(Toward);
	const double Step = 0.5 + Hs * 0.4;
	SpindriftDue += Dt * 800 * Blow;
	for (; SpindriftDue >= 1; SpindriftDue -= 1)
	{
		const double R = 15 + 130 * FMath::Sqrt(FMath::FRand()), A = FMath::FRand() * 2 * PI;
		const double X = Player.x + R * FMath::Cos(A), Z = Player.z + R * FMath::Sin(A);
		const double Y = Sea.SampleHeight(X, Z);
		if (Y < Hs * 0.34) continue;
		const double Fall = 2 * Y - Sea.SampleHeight(X + Dx * Step, Z + Dz * Step) - Sea.SampleHeight(X - Dx * Step, Z - Dz * Step);
		if (Fall < 0.07 * Step) continue;
		// A wisp torn off a length of the crest and drawn out downwind: mostly
		// mist, a few drops. (Bunched and thick, they made a white ball.)
		for (int32 I = 0; I < 12; I++)
		{
			const bool bMist = I % 4 != 3;
			const double Along = FMath::FRandRange(-3.5, 3.5), Out = FMath::FRandRange(0.0, 4.0), Fast = U * FMath::FRandRange(0.25, 0.5);
			Spray.Spawn(X - Dz * Along + Dx * Out, Y + 0.1, Z + Dx * Along + Dz * Out,
				Dx * Fast + FMath::FRandRange(-0.4, 0.4), FMath::FRandRange(0.5, 1.8), Dz * Fast + FMath::FRandRange(-0.4, 0.4),
				FMath::FRandRange(0.6, 1.4), bMist ? FMath::FRandRange(0.5, 1.1) : FMath::FRandRange(0.14, 0.3),
				Y - Hs * 0.5, bMist, bMist ? 2.2 : 1.0);
		}
	}
}

void FShipSession::FlySpray(double Dt)
{
	// Spray off the hulls near you, thrown and flown on the sim's own clock
	// (the water they ride is sampled as the boats sample it).
	if (Boats.empty() || Dt <= 0) return;
	const double Was = Sea.time, WasShelter = Sea.shelter;
	Sea.time = Time;
	const ss::Vec3 Player = Current().pos;
	for (FSimBoat& Boat : Boats)
	{
		ss::Vessel& V = *Boat.Vessel;
		if (!bSpray || !Boat.bLive || std::hypot(V.pos.x - Player.x, V.pos.z - Player.z) > kSprayRange) continue;
		Sea.shelter = Boat.Shelter;
		// (The water against her bow throws its own: FlyWakes.)
		Spray.Emit(V, Dt, bBowWaves && BowWaves[&Boat - Boats.data()] != nullptr);
		// A hard slam leaves white water on the sea behind it.
		const ss::Spray::Slam Slam = Spray.LastSlam();
		if (&V == &Current() && Slam.amount > 0) Wake.Splash(Slam.x, Slam.z, Slam.r, Slam.amount);
	}
	if (bSpray) Spindrift(Dt);
	// (the wind a few metres up, less than at the mast)
	const double Blows = FMath::DegreesToRadians(Sea.windFrom + 180), Wind = Sea.windSpeed * 0.6;
	Spray.Update(Dt, FMath::Sin(Blows) * Wind, -FMath::Cos(Blows) * Wind);
	Sea.time = Was;
	Sea.shelter = WasShelter;
}

void FShipSession::Tick()
{
	const ss::World& World = ShipData::World();
	const ss::Vec3 Player = Current().pos;
	for (FSimBoat& Boat : Boats)
		Boat.bLive = std::hypot(Boat.Vessel->pos.x - Player.x, Boat.Vessel->pos.z - Player.z) < kLiveRange ||
			(Job.Mission && Job.Mission->Casualty() == Boat.Vessel.get());  // a dead ship drifts however far off you are

	Sea.time = Time;
	for (FSimBoat& Boat : Boats)
	{
		ss::Vessel& V = *Boat.Vessel;
		Boat.PrevPos = V.pos;
		Boat.PrevQ = V.q;
		if (!Boat.bLive) continue;
		Boat.Shelter += (Boat.ShelterTarget - Boat.Shelter) * FMath::Min(1.0, ss::kTick * 0.7);
		Sea.shelter = Boat.Shelter;
		// The other hulls close enough to pull on this one.
		V.neighbours.clear();
		for (const FSimBoat& Other : Boats)
			if (&Other != &Boat && Other.bLive) V.neighbours.push_back(Other.Vessel->AsNeighbour());
		V.Tick(ss::kTick, WaypointOrNull());
		World.ShoreNear(V.pos.x, V.pos.z, V.radius + 10, Near);
		if (Job.Pier)
			for (const ss::Segment& Solid : Job.Pier->obstacles) Near.push_back(&Solid);
		Boat.Impact = FMath::Max(Boat.Impact * FMath::Exp(-ss::kTick * 1.5), ss::CollideShore(V, Near));
		const int32 Index = static_cast<int32>(&Boat - Boats.data());
		Boat.Impact = FMath::Max(Boat.Impact, ss::CollideTraffic(V, Traffic, -1 - Index, V.def->name));
	}
	for (size_t I = 0; I < Boats.size(); I++)
		for (size_t J = I + 1; J < Boats.size(); J++)
		{
			if (!Boats[I].bLive || !Boats[J].bLive) continue;
			const double Hit = ss::CollidePair(*Boats[I].Vessel, *Boats[J].Vessel);
			if (Hit > 0)
			{
				Boats[I].Impact = FMath::Max(Boats[I].Impact, Hit);
				Boats[J].Impact = FMath::Max(Boats[J].Impact, Hit);
			}
		}
	if (Job.Mission)
	{
		Job.Mission->Tick(ss::kTick, Job);
		Job.AfterTick();
	}
	if (OnTick) OnTick(Time);
}

void FShipSession::Pose(const FSimBoat& Boat, ss::Vec3& Pos, ss::Quat& Q) const
{
	const double A = FMath::Clamp(Accumulator / ss::kTick, 0.0, 1.0);
	const ss::Vessel& V = *Boat.Vessel;
	Pos = Boat.PrevPos + (V.pos - Boat.PrevPos) * A;
	// Ticks are close together: a normalised blend is as good as a slerp.
	const double Dot = Boat.PrevQ.x * V.q.x + Boat.PrevQ.y * V.q.y + Boat.PrevQ.z * V.q.z + Boat.PrevQ.w * V.q.w;
	const double S = Dot < 0 ? -1 : 1;
	Q = ss::Quat(Boat.PrevQ.x + (V.q.x * S - Boat.PrevQ.x) * A, Boat.PrevQ.y + (V.q.y * S - Boat.PrevQ.y) * A,
		Boat.PrevQ.z + (V.q.z * S - Boat.PrevQ.z) * A, Boat.PrevQ.w + (V.q.w * S - Boat.PrevQ.w) * A);
	Q.Normalize();
}
