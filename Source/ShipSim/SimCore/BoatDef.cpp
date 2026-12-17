#include "BoatDef.h"

namespace ss
{
BoatDef BoatDef::FromJson(const Json& j)
{
	BoatDef d;
	d.id = j["id"].Str();
	d.name = j["name"].Str();
	d.blurb = j["blurb"].Str();
	d.L = j["L"].Num();
	d.B = j["B"].Num();
	d.T = j["T"].Num();
	d.deckBow = j["deckBow"].Num();

	const Json& p = j["physics"];
	PhysicsDef& f = d.physics;
	f.classicKG = p["KG"].Num();
	f.KG = p["tuned"]["KG"].Num(f.classicKG);
	f.kRoll = p["kRoll"].Num();
	f.kPitch = p["kPitch"].Num();
	f.kYaw = p["kYaw"].Num();
	f.topSpeedKts = p["topSpeedKts"].Num();
	f.bollardPull = p["bollardPull"].Num();
	f.vectorSteering = p["steering"].Str() == "vector";
	f.maxSteer = p["maxSteer"].Num();
	f.steerRate = p["steerRate"].Num();
	f.engineLag = p["engineLag"].Num(2);
	f.rudderArea = p["rudderArea"].Num(0);
	f.trimAft = p["trimAft"].Num(0);
	f.windSide = p["windage"]["side"].Num(1);
	f.windFront = p["windage"]["front"].Num(1);
	f.windCEz = p["windage"]["ceZ"].Num(0);
	f.swayDrag = p["swayDrag"].Num(1);
	f.hullLift = p["hullLift"].Num(1);
	f.yawDamping = p["yawDamping"].Num(1);
	f.heaveDamping = p["heaveDamping"].Num(0.35);
	f.pitchDamping = p["pitchDamping"].Num(0.15);
	f.rollDamping = p["rollDamping"].Num(0.15);
	f.clrY = p["clrY"].Num(d.T * 0.5);
	f.planing = p["planing"].Num(0);
	f.autoCenter = p["autoCenter"].Truthy();
	const auto vec = [](const Json& a) { return Vec3(a.At(0).Num(), a.At(1).Num(), a.At(2).Num()); };
	f.prop = vec(p["prop"]);
	f.rudder = p["rudder"].IsNull() ? f.prop : vec(p["rudder"]);
	const Json& bk = p["bilgeKeels"];
	f.hasBilge = !bk.IsNull();
	f.bilgeArea = bk["area"].Num();
	f.bilgeR = bk["r"].Num();
	f.bilgeCd = bk["cd"].Num(5);
	const Json& fn = p["fins"];
	f.hasFins = !fn.IsNull();
	f.finArea = fn["area"].Num();
	f.finArm = fn["arm"].Num();
	f.finMaxAngle = fn["maxAngle"].Num(25);
	f.finRate = fn["rate"].Num(40);
	f.finZero = fn["zeroSpeed"].Num(0);
	f.finDamping = fn["damping"].Num(0.3);
	f.finHold = fn["hold"].Num(0);
	// The game's own figures: under physics.tuned (Tools/export/tuned.json) for
	// the browser's boats, or in physics for the extra ones.
	const Json& tl = p["tuned"]["load"].IsNull() ? p["load"] : p["tuned"]["load"];
	LoadDef& ld = f.load;
	ld.deadweight = Clamp(tl["deadweight"].Num(ld.deadweight), 0.0, 0.95);
	ld.cargoKG = tl["cargoKG"].Num(f.KG);
	ld.cargoFloor = tl["cargoFloor"].Num(0);
	ld.cargoLCG = tl["cargoLCG"].Num(0);
	ld.ballast = tl["ballast"].Num(0);
	ld.ballastKG = tl["ballastKG"].Num(1);
	ld.ballastLCG = tl["ballastLCG"].Num(ld.cargoLCG);
	ld.slackFSM = tl["slackFSM"].Num(0);
	ld.permeability = tl["permeability"].Num(0.85);
	ld.permeabilityLoaded = tl["permeabilityLoaded"].Num(ld.permeability);
	ld.pumps = tl["pumps"].Num(0);
	const Json& tw = p["tuned"]["wind"].IsNull() ? p["wind"] : p["tuned"]["wind"];
	f.windCdt = tw["cdt"].Num(0.9);
	f.windCdl = tw["cdl"].Num(0.7);
	f.windDelta = tw["delta"].Num(0.6);

	d.profileTop = j["profile"]["top"].Num();
	d.profileMinZ = j["profile"]["minZ"].Num();
	d.profileMaxZ = j["profile"]["maxZ"].Num();

	for (const Json& fl : j["flare"].items)
	{
		FlareDef fd{fl["z"].Num(), fl["dz"].Num(), {}};
		for (const Json& pt : fl["pts"].items) fd.pts.emplace_back(pt.At(0).Num(), pt.At(1).Num());
		if (fd.pts.size() >= 2) d.flare.push_back(fd);
	}
	for (const Json& pl : j["pillars"].items)
		d.pillars.push_back({pl["x"].Num(), pl["y"].Num(), pl["z"].Num(), pl["area"].Num(), pl["top"].Num(), pl["house"].Truthy(), pl["capped"].Truthy()});
	for (const Json& pt : j["waterline"].items)
		d.waterline.emplace_back(pt["x"].Num(), pt["y"].Num(), pt["z"].Num());
	for (const Json& pt : j["fenderPoints"].items)
		d.fenderPoints.emplace_back(pt["x"].Num(), pt["y"].Num(), pt["z"].Num());
	d.fenderStep = j["fenderStep"].Num(1);
	for (const Json& fit : j["fittings"].items)
		d.fittings.push_back({fit.At(0).Str(), Vec3(fit.At(1).Num(), fit.At(2).Num(), fit.At(3).Num())});

	const Json& deck = j["deck"];
	d.deckCapacity = deck["capacity"].Num();
	for (const Json& c : deck["cells"].items)
		d.cells.push_back({c.At(0).Num(), c.At(1).Num(), c.At(2).Num(), c.At(3).Num(), c.At(4).Num()});
	for (const Json& e : deck["edges"].items)
		d.edges.push_back({e.At(0).Num(), e.At(1).Num(), e.At(2).Num(), e.At(3).Num(), e.At(4).Num(), e.At(5).Num()});

	const Json& s = j["systems"];
	SystemsDef& sy = d.systems;
	for (const Json& e : s["engines"].items) sy.engines.push_back(e.Str());
	sy.engineSep = s["engineSep"].Num();
	sy.maxRpm = s["maxRpm"].Num();
	sy.idleRpm = s["idleRpm"].Num();
	sy.startTime = s["startTime"].Num();
	sy.fuelLitres = s["fuel"]["litres"].Num();
	sy.burnFull = s["fuel"]["burnFull"].Num();
	sy.telegraph = s["telegraph"].Truthy();
	sy.control = s["control"].Str();
	sy.hasThruster = !s["bowThruster"].IsNull();
	sy.thrusterForce = s["bowThruster"]["force"].Num();
	sy.thrusterAt = s["bowThruster"]["at"].Num();
	sy.hornF = s["horn"]["f"].Num(200);
	sy.anchorMaxDepth = s["anchor"]["maxDepth"].Num();
	sy.anchorChain = s["anchor"]["chain"].Num();

	d.eye = vec(j["eye"]);
	d.chaseDist = j["chase"]["dist"].Num(50);
	d.chaseHeight = j["chase"]["height"].Num(0.3);
	d.chaseTarget = j["chase"]["target"].Num(5);
	d.spawnX = j["spawn"]["x"].Num();
	d.spawnZ = j["spawn"]["z"].Num();
	d.spawnHeading = j["spawn"]["heading"].Num();
	return d;
}

void AddBoat(std::vector<BoatDef>& fleet, const Json& extra)
{
	BoatDef def = BoatDef::FromJson(extra["boat"]);
	const std::string old = extra["replaces"].Str();
	for (BoatDef& d : fleet)
		if (!old.empty() && d.id == old)
		{
			d = std::move(def);
			return;
		}
	fleet.push_back(std::move(def));
}

std::vector<BoatDef> LoadBoats(const Json& root)
{
	std::vector<BoatDef> out;
	for (const Json& b : root["boats"].items) out.push_back(BoatDef::FromJson(b));
	return out;
}
} // namespace ss
