// The exported data (Content/Data) and the step from sim axes to Unreal's.
// Sim: metres, x east, y up, z south. Unreal: centimetres, X north, Y east,
// Z up. Only Game/ code uses Unreal's axes.
#pragma once

#include "CoreMinimal.h"

#include "BoatDef.h"
#include "BowWave.h"
#include "Traffic.h"
#include "World.h"

#include <vector>

namespace ShipData
{
	inline FVector ToUE(double X, double Y, double Z) { return FVector(-Z * 100, X * 100, Y * 100); }
	inline FVector ToUE(const ss::Vec3& V) { return ToUE(V.x, V.y, V.z); }
	/** A direction (not a length) in Unreal's axes. */
	inline FVector DirToUE(const ss::Vec3& V) { return FVector(-V.z, V.x, V.y); }
	/** A boat's attitude as an actor rotation (+X bow, +Y starboard, +Z up). */
	FQuat ToUE(const ss::Quat& Q);
	inline ss::Vec3 FromUE(const FVector& V) { return ss::Vec3(V.Y / 100, V.Z / 100, -V.X / 100); }

	const ss::World& World();
	/** The browser's fleet (boats.json), with any boats of our own in place of it or beside it (Extras). */
	const std::vector<ss::BoatDef>& Boats();
	/**
	 * Boats of our own, one file each in Content/Data/Extra (Tools/frickie), whose model is installed.
	 * One with "replaces" takes that browser boat's place, id and all (Tools/apache for the speedboat).
	 */
	const std::vector<ss::Json>& Extras();
	/** The model a boat is drawn with, /Game/Boats/SM_boat_<this>: her id, unless her file names another. */
	FString ModelOf(const std::string& Id);
	/** The shipping lanes the AI traffic sails. */
	const std::vector<ss::Route>& Routes();
	/** Each boat's wheelhouse, by boat id (Tools/export/cockpit-page.js). */
	const ss::Json& Cockpits();
	/** Each boat's hull sections for the water against it, and her foam trail (Tools/export/bowwave.mjs). */
	const std::vector<ss::BowWaveHull>& BowWaveHulls();
	bool LoadBytes(const TCHAR* Name, TArray<uint8>& Out);
}
