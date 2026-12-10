#include "Mission.h"

#include "SimMath.h"

#include <cstdio>

namespace ss
{
std::string FormatTime(double seconds)
{
	char text[24];
	std::snprintf(text, sizeof(text), "%d:%02d", static_cast<int>(std::floor(seconds / 60)), static_cast<int>(std::floor(std::fmod(seconds, 60))));
	return text;
}

double Scale(double value, double good, double bad, double points)
{
	return points * Clamp((value - bad) / (good - bad), 0, 1);
}

double Bearing(double x, double z) { return Wrap360(Rad2Deg(std::atan2(x, -z))); }

double AngleDiff(double a, double b) { return std::fabs(std::fmod(std::fmod(a - b, 360.0) + 540, 360.0) - 180); }

const Objective* Mission::Current() const
{
	return step >= 0 && step < static_cast<int>(objectives.size()) ? &objectives[step] : nullptr;
}

void Mission::Begin()
{
	status = MissionStatus::Running;
	time = 0;
}

bool Mission::Clock(double dt)
{
	if (status != MissionStatus::Running) return false;
	time += dt;
	if (timeLimit > 0 && time > timeLimit)
	{
		char why[48];
		std::snprintf(why, sizeof(why), "Out of time (%d min)", static_cast<int>(JsRound(timeLimit / 60)));
		Fail(why);
		return false;
	}
	return true;
}

void Mission::Advance(MissionWorld& world)
{
	if (!Current()) return;
	Objective& o = objectives[step];
	o.state = ObjectiveState::Done;
	Note(FormatTime(time) + "  " + (o.done.empty() ? o.text : o.done));
	step++;
	if (Current())
	{
		objectives[step].state = ObjectiveState::Active;
		world.Flash(objectives[step].text);
	}
	else
	{
		status = MissionStatus::Complete;
		endTime = time;
	}
}

void Mission::GoBack(const char* objective, MissionWorld& world)
{
	for (size_t i = 0; i < objectives.size(); i++)
	{
		if (objectives[i].id != objective) continue;
		for (size_t k = i; k < objectives.size(); k++) objectives[k].state = ObjectiveState::Pending;
		step = static_cast<int>(i);
		objectives[i].state = ObjectiveState::Active;
		world.Flash(objectives[i].text);
		return;
	}
}

void Mission::Fail(const std::string& why)
{
	if (status != MissionStatus::Running) return;
	if (Current()) objectives[step].state = ObjectiveState::Failed;
	reason = why;
	Note(FormatTime(time) + "  " + why);
	status = MissionStatus::Failed;
	endTime = time;
}

Debrief Mission::GetDebrief() const
{
	Debrief d;
	d.complete = status == MissionStatus::Complete;
	d.reason = reason;
	d.time = status == MissionStatus::Running ? time : endTime;
	d.log = log;
	if (d.complete) d.items = ScoreItems();
	double sum = 0;
	for (const ScoreItem& i : d.items) sum += i.points;
	d.score = static_cast<int>(JsRound(sum));
	d.grade = !d.complete ? "Failed" : d.score >= 90 ? "Excellent" : d.score >= 75 ? "Good" : d.score >= 55 ? "Fair" : "Poor";
	d.stars = !d.complete ? 0 : d.score >= 90 ? 3 : d.score >= 70 ? 2 : 1;
	return d;
}
} // namespace ss
