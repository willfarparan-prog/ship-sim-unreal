// One CSV row per tick of how a boat is doing and what each force does to her:
// written by the game (-ShipTelemetry=<file>) and by Tools/parity/handling.sh
// (--telemetry), the same columns either way. Plot with
// Tools/perf/plot_telemetry.py.
#pragma once

#include <string>

namespace ss
{
class Vessel;

/** The column names, comma separated, ending in a newline. */
std::string TelemetryHeader();
/** One row for the boat at time t (s), ending in a newline. */
std::string TelemetryRow(const Vessel& v, double t);
} // namespace ss
