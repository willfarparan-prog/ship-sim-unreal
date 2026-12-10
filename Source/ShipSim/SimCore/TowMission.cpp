#include "TowMission.h"

#include "Vessel.h"
#include "World.h"

#include <cstdio>

namespace ss
{
static constexpr double kPayOut = 110;   // m of towline out once it is fast
static constexpr double kAground = 350;  // m from the shoreline: she is on the beach
static constexpr double kAnchorKt = 2;   // slow enough to let go the anchor

/** One value into a printf format. */
static std::string Text(const char* format, double value)
{
	char out[128];
	std::snprintf(out, sizeof(out), format, value);
	return out;
}

TowMission::TowMission()
{
	id = "tow-container";
	title = "Dead ship off Bal Harbour";
	boat = "tug";
	where = "Atlantic, two miles off Bal Harbour";
	blurb = "32 m ASD tug \xc2\xb7 get a towline on a drifting container ship and tow her to the anchorage";
	timeLimit = 40 * 60;
	par = 18 * 60;
	briefing = {
		"The container ship Atlantic Meridian (220 m, 66,000 t) has lost her main engine two miles off Bal Harbour. With 22 kt from the east on her side she is drifting toward the shoals: she draws 11 m, and inside the 12 m line she will go aground. You are the nearest tug.",
		"Close her, come up under her bow with the tug's stern toward her, and match her drift. When your towing hook is within 40 m of her bow press L: the deckhands pass the towline and pay out 110 m of it.",
		"Tow her out to the anchorage (the yellow ring on the chart). Inside it, at under 2 kt, she lets go her anchor; ease off while it brings her up, then press L to slip the tow. A dead ship has very little drag at low speed and carries her way a long time, so slow the tow well before you get there.",
		"Mind the towline: take the strain gently, don't let it snatch, and never let it get round abeam while you are going ahead (girting) - it heels the tug hard over and can part the line. You have one spare towline.",
	};
	objectives = {
		{"close", "Close the disabled ship", "Alongside the casualty"},
		{"connect", "Get under her bow and press L to pass the towline", "Towline fast"},
		{"tow", "Tow her out to the anchorage", "In the anchorage"},
		{"anchor", "Slow her to under 2 kt inside the anchorage to let go the anchor", "Anchor let go"},
		{"slip", "Ease off while her anchor brings her up, then press L to slip the tow", "Tow slipped - ship safely anchored"},
	};
	Project(25.9, -80.0755, anchorageX, anchorageZ);  // 30-90 m, over the reef edge
}

void TowMission::Start(MissionWorld& world)
{
	tug = world.Boat("tug");
	ship = world.Boat("container");
	if (!tug || !ship) return;
	world.SetWind(1, 22, 95);  // a moderate sea, 22 kt from the east
	// Drifting in about 22 m, 850 m outside the 12 m line.
	double x = 0, z = 0;
	Project(25.9, -80.087, x, z);
	world.Place(*ship, x, z, 15);
	for (Engine& e : ship->systems.engines) e.state = EngineState::Off;
	ship->throttleCmd = 0;
	ship->systems.order = kTelegraphStop;
	// The tug comes out of Haulover Inlet, 800 m to the south-southeast.
	const double tx = x + 300, tz = z + 750;
	world.Place(*tug, tx, tz, Bearing(x - tx, z - tz));
	world.Drive("tug");
	hook = Fitting(*tug, "hook");
	bow = Fitting(*ship, "bow");
	marks = {{anchorageX, anchorageZ, 0, 0, "Anchorage", anchorageR}};
	step = 0;
	objectives[0].state = ObjectiveState::Active;
	Begin();
	world.Flash(Current()->text);
}

Vec3 TowMission::HookWorld() const { return hook.Rotated(tug->q) + tug->pos; }
Vec3 TowMission::BowWorld() const { return bow.Rotated(ship->q) + ship->pos; }

bool TowMission::StatusOf(const Vessel& v, NavStatus& out) const
{
	if (&v == ship) out = NavStatus::NotUnderCommand;
	else if (&v == tug && towline && !towline->parted) out = NavStatus::Restricted;
	else return false;
	return true;
}

void TowMission::Tick(double dt, MissionWorld& world)
{
	if (!tug || !ship || !Clock(dt)) return;

	const double hit = world.Impact(*tug);
	if (hit > 0.15 && !inContact)
	{
		contacts++;
		worstContact = std::max(worstContact, hit);
		world.Flash(Text("Contact! %.2f m/s", hit));
	}
	inContact = hit > 0.1;
	if (hit > 1.5) return Fail(Text("Heavy contact at %.1f kt - the tug is holed", hit / kKnot));
	double pitch = 0, roll = 0;
	tug->Attitude(pitch, roll);
	roll = std::fabs(roll);
	maxHeel = std::max(maxHeel, roll);
	if (roll > 60) return Fail("The tug was rolled over (girted) by her own towline");
	const double beach = world.DistanceToCoast(ship->pos.x, ship->pos.z, 3000);
	closestToBeach = std::min(closestToBeach, beach);
	if (beach < kAground) return Fail("The ship has gone aground off Bal Harbour");
	leastWater = std::min(leastWater, ship->shallow.ukc - ship->shallow.squat);
	if (ship->shallow.ground.touching) return Fail(Text("The ship has gone aground on the shoals in %.1f m", ship->shallow.depth));

	if (towline)
	{
		peakLoad = std::max(peakLoad, towline->Load());
		if (towline->parted)
		{
			parted++;
			Note(FormatTime(time) + Text("  Towline parted at %.0f t", towline->peak / 9.81e3));
			Slip(world);
			if (spares <= 0) return Fail("The towline parted and there is no spare left");
			spares--;
			world.Flash("Towline parted! Pass the spare (L)");
			GoBack("connect", world);
			return;
		}
	}

	const std::string at = Current() ? Current()->id : "";
	const bool inside = std::hypot(ship->pos.x - anchorageX, ship->pos.z - anchorageZ) < anchorageR;
	if (at == "close")
	{
		if ((tug->pos - ship->pos).Length() < 300) Advance(world);
	}
	else if (at == "tow")
	{
		if (inside) Advance(world);
	}
	else if (at == "anchor")
	{
		hold = inside && ship->sog < kAnchorKt * kKnot ? hold + dt : 0;
		if (hold > 3)
		{
			ship->systems.ToggleAnchor(*ship);
			world.Flash("Let go! The anchor is down");
			Advance(world);
		}
	}
}

void TowMission::LinesKey(MissionWorld& world)
{
	if (!tug || !ship || status != MissionStatus::Running) return;
	if (towline)
	{
		if (!Current() || Current()->id != "slip") return world.Flash("Not yet - get her anchored in the anchorage first");
		if (ship->sog > 0.3 * kKnot) return world.Flash(Text("She is still making %.1f kt - wait for the anchor to bring her up", ship->sog / kKnot));
		final = std::hypot(ship->pos.x - anchorageX, ship->pos.z - anchorageZ);
		Slip(world);
		Advance(world);
		return;
	}
	const double d = (HookWorld() - BowWorld()).Length();
	if (d > 40) return world.Flash(Text("Too far from her bow to pass a line (%.0f m, need 40 m)", d));
	const double rel = std::hypot(tug->vel.x - ship->vel.x, tug->vel.z - ship->vel.z);
	if (rel > 2 * kKnot) return world.Flash(Text("Match her speed first (%.1f kt apart)", rel / kKnot));
	towline = std::make_unique<Line>();
	towline->name = "Towline";
	towline->a.body = tug;
	towline->a.r = hook;
	towline->b.body = ship;
	towline->b.r = bow;
	towline->breakingLoad = 2.0e6;  // a nylon hawser of about 200 t
	towline->stretch = 0.2;
	towline->damping = 0.15;
	towline->Weigh();
	towline->length = towline->Span() + 3;
	towline->Haul(-1.5, 1e30, 1, kPayOut);
	towline->Attach();
	world.AddLine(*towline);
	world.Flash("Towline fast - paying out to 110 m");
	if (Current() && Current()->id == "close") Advance(world);
	if (Current() && Current()->id == "connect") Advance(world);
}

void TowMission::Slip(MissionWorld& world)
{
	if (!towline) return;
	towline->Release();
	world.RemoveLine(*towline);
	towline.reset();
}

std::string TowMission::Readout() const
{
	if (!tug || !ship || status != MissionStatus::Running) return std::string();
	const std::string at = Current() ? Current()->id : "";
	const double toAnchorage = std::max(0.0, std::hypot(ship->pos.x - anchorageX, ship->pos.z - anchorageZ) - anchorageR);
	const std::string shipLine = Text("Ship %.1f kt", ship->sog / kKnot);
	if (at == "close") return Text("Casualty %.0f m \xc2\xb7 ", JsRound((tug->pos - ship->pos).Length())) + shipLine;
	if (at == "connect")
	{
		const double rel = std::hypot(tug->vel.x - ship->vel.x, tug->vel.z - ship->vel.z) / kKnot;
		return Text("Hook to her bow %.0f m \xc2\xb7 ", (HookWorld() - BowWorld()).Length()) + Text("%.1f kt apart \xc2\xb7 ", rel) +
			"spare towlines " + std::to_string(spares);
	}
	std::string load;
	if (towline)
		load = Text("Towline %.0f t ", towline->tension / 9.81e3) + Text("(%.0f%% of break) \xc2\xb7 ", towline->Load() * 100) +
			Text("%.0f m", towline->length);
	if (at == "tow") return load + "\n" + Text("Anchorage %.0f m \xc2\xb7 ", JsRound(toAnchorage)) + shipLine;
	if (at == "anchor")
		return load + "\n" + shipLine + Text(" (under %.0f to anchor) \xc2\xb7 ", kAnchorKt) +
			(toAnchorage <= 0 ? std::string("in the anchorage") : Text("anchorage %.0f m", JsRound(toAnchorage)));
	if (at == "slip")
		return load + "\n" + shipLine + " \xc2\xb7 anchor " + (ship->systems.anchor.dragging ? "dragging" : "holding") + " (slip under 0.3 kt)";
	return std::string();
}

std::vector<ScoreItem> TowMission::ScoreItems() const
{
	const double t = endTime;
	const double contact = std::max(0.0, 15 - contacts * 10 - worstContact * 10);
	const std::string knocks = contacts ? std::to_string(contacts) + Text(" (worst %.2f m/s)", worstContact) : std::string("none");
	std::string rope = Text("peak %.0f%% of breaking load", peakLoad * 100);
	if (parted) rope += " \xc2\xb7 parted " + std::to_string(parted) + "\xc3\x97";
	return {
		{"Time", FormatTime(t) + " (par " + FormatTime(par) + ")", Scale(t, par, timeLimit, 25), 25},
		{"Towline", rope, parted ? 0 : Scale(peakLoad, 0.5, 1, 20), 20},
		{"Contact with the ship", knocks, contact, 15},
		{"Tug heel", Text("%.0f\xc2\xb0 at worst", maxHeel), Scale(maxHeel, 8, 30, 15), 15},
		{"Anchored", Text("%.0f m from the centre", JsRound(final)), Scale(final, 100, anchorageR, 15), 15},
		{"Kept off the shoals", Text("least water under her keel %.1f m", leastWater), Scale(leastWater, 8, 1, 10), 10},
	};
}

void TowMission::Stop(MissionWorld& world)
{
	Slip(world);
}
} // namespace ss
