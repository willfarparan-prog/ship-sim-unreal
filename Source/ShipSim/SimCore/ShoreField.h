// How far each patch of a square of sea lies from the coastline, for the water
// material: the waves die away at the shore, the sea bed shelves off the
// beaches and the surf runs in square to them (Surf.h). Made on a worker
// thread while the camera moves (Game/ShipOcean).
#pragma once

#include <cstdint>
#include <vector>

namespace ss
{
class World;

/** The open sea's share of the waves dies away over this far from the coastline (m). */
constexpr double kShoreFade = 180;

/** Half-float RGBA, n x n cells over the square from (minX, minZ) `span` metres
 *  a side, row by row from minZ: R how much of the open sea's waves reach the
 *  cell (0 at the coastline, 1 from kShoreFade out), G how much of a sandy beach
 *  the nearest shore is (0..1), B the distance from the coastline (m, minus on
 *  land), A 0. `reach` (m): how far beyond the square a coast still counts. */
std::vector<uint16_t> MakeShoreField(const World& world, double minX, double minZ, double span, int n, double reach);
} // namespace ss
