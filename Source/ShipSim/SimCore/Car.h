#pragma once
#include <algorithm>
#include <cmath>

namespace ss
{
// Body-frame velocities (m/s), radians, seconds. Short steps keep steering and
// tyre recovery consistent when a frame takes longer to draw.
struct Car
{
	double speed = 0, lateral = 0, steer = 0, yawRate = 0, pitch = 0, roll = 0;
	double rpm = 850, load = 0, spin = 0;
	int gear = 1;
	bool braking = false;

	void Step(double dt, double pedal, double wheel, bool handbrake)
	{
		const auto ease = [dt](double& value, double target, double rate) {
			value += (target - value) * (1 - std::exp(-rate * dt));
		};
		const double old = speed, v = std::abs(speed);
		braking = speed * pedal < 0 || handbrake;
		const double drive = braking ? 12.5 : pedal > 0 ? 8.4 / (1 + .00069*v*v) : 4.8;
		speed += pedal * drive * dt;
		const double loss = dt * (.48 + .00085*v*v + (handbrake ? 7.6 : 0));
		speed -= std::clamp(speed, -loss, loss);
		if (braking && old * speed < 0) speed = 0;
		speed = std::clamp(speed, -12.0, 64.0);

		// Bicycle steering with a speed-dependent lock and a lateral grip limit.
		ease(steer, wheel * (.55 / (1 + .005*v*v)), wheel == 0 ? 11 : 6);
		const double limit = std::min(1.32, 12.7 / std::max(v, 1.0));
		double turn = std::clamp(speed * std::tan(steer) / 2.76, -limit, limit);
		if (handbrake) turn *= 1.72;
		ease(yawRate, turn, 9);
		// A rotating frame turns forward momentum into side slip. Locking the
		// rear wheels releases most of the restoring force until they roll again.
		lateral -= speed * yawRate * dt;
		ease(lateral, 0, handbrake ? 1.35 : 10);
		ease(pitch, (speed - old) / dt * .0032, 7);
		ease(roll, std::clamp(-speed * yawRate * .004, -.085, .085), 7);
		spin = std::remainder(spin + speed * dt / .35, 6.283185307);
		constexpr double ratio[] = {445, 297, 219, 166, 132, 104};
		if (gear < 6 && v * ratio[gear-1] > 6350) ++gear;
		if (gear > 1 && v * ratio[gear-1] < 3150) --gear;
		ease(load, braking ? 0 : std::abs(pedal), 10);
		ease(rpm, std::clamp(v * ratio[gear-1] + 900 * load, 850.0, 7100.0), 12);
	}
};
}
