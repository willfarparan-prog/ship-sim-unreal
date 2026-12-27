#pragma once
#include <algorithm>
#include <cmath>

namespace ss
{
// Body-frame velocities (m/s), radians, seconds. Short steps keep steering and
// tyre recovery consistent when a frame takes longer to draw.
struct Car
{
	static constexpr double Wheelbase = 2.62, Redline = 8500;
	double speed = 0, lateral = 0, steer = 0, rearSteer = 0, yawRate = 0, pitch = 0, roll = 0;
	double rack = 0, rpm = 850, load = 0, spin = 0;
	int gear = 1;
	bool braking = false;

	void Step(double dt, double pedal, double wheel, bool handbrake)
	{
		if (dt <= 0) return;
		const auto ease = [dt](double& value, double target, double rate) {
			value += (target - value) * (1 - std::exp(-rate * dt));
		};
		const double old = speed, v = std::abs(speed);
		const bool footBrake = speed * pedal < 0;
		braking = footBrake || handbrake;

		// Approximate AWD launch and available wheel power per unit mass.
		// At terminal speed the power just balances rolling and aero losses.
		constexpr double power = 228.4, terminal = 91, rolling = .33;
		constexpr double drag = (power / terminal - rolling) / (terminal * terminal);
		const double resistance = rolling + drag*v*v;
		const double drive = pedal > 0 ? std::min(10.22, power / std::max(v, 1.0)) : 4.8;
		// Share tyre grip between cornering and longitudinal force.
		constexpr double grip = 1.10 * 9.80665;
		const double corner = std::min(1., std::abs(speed*yawRate) / grip);
		const double traction = std::sqrt(1 - .91*corner*corner);
		const double brake = std::max(footBrake ? 11.62*std::abs(pedal)*traction : 0., handbrake ? 9.3 : 0.);
		if (!braking) speed += dt * pedal * drive * traction;
		const double loss = dt * (resistance + brake);
		speed -= std::clamp(speed, -loss, loss);
		speed = std::max(speed, -12.0);

		// Rear steer opposes the front at parking speeds and turns in phase
		// at speed. Limit curvature before calculating either wheel angle.
		ease(rack, wheel, wheel == 0 ? 14 : 8);
		const double rearRatio = std::clamp(.009*v - .10, -.10, .14);
		const double lock = std::tan(.456) * (1 - rearRatio) / Wheelbase;
		const double curvature = rack * std::min(lock, grip / std::max(1., speed*speed));
		const double front = curvature * Wheelbase / (1 - rearRatio);
		steer = std::atan(front);
		rearSteer = std::atan(front * rearRatio);
		ease(yawRate, speed * curvature * (handbrake ? 1.66 : 1.), 13);
		// Release rear grip on the handbrake, then let the tyres hook up.
		lateral -= speed * yawRate * dt;
		ease(lateral, 0, handbrake && v > 2 ? 1.6 : 15);
		ease(pitch, (speed - old) / dt * .00165, 9);
		ease(roll, std::clamp(-speed * yawRate * .0025, -.055, .055), 9);
		spin = std::remainder(spin + speed * dt / .35, 6.283185307);

		// Seven close ratios (rpm per m/s), with hysteresis on downshifts.
		constexpr double ratio[] = {367, 265, 200, 156, 127, 105, 90};
		if (gear < 7 && v * ratio[gear-1] > 8370) ++gear;
		if (gear > 1 && v * ratio[gear-1] < 5300) --gear;
		ease(load, braking ? 0 : std::abs(pedal), 10);
		const double launch = 850 + 3400 * load;
		ease(rpm, std::clamp(v * ratio[gear-1], launch, Redline), 18);
	}
};
}
