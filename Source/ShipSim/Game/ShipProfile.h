// Named timing scopes for the game's own work, seen in Unreal Insights
// (-trace=cpu) and in CSV profiles (-csvCaptureFrames, csvprofile start) under
// the ShipSim category. Tools/perf/bench.sh reads them. They cost a few tens of
// nanoseconds each and change nothing. (SimCore stays engine-free: scopes go
// round its calls, here in Game.)
#pragma once

#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "ProfilingDebugging/CsvProfiler.h"

CSV_DECLARE_CATEGORY_EXTERN(ShipSim);

#define SHIP_SCOPE(Name)                         \
	TRACE_CPUPROFILER_EVENT_SCOPE(ShipSim_##Name); \
	CSV_SCOPED_TIMING_STAT(ShipSim, Name)
