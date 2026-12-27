// clang++ -std=c++20 -ISource/ShipSim/SimCore Tools/car/test_drive.cpp -o Saved/Car/check-drive
#include "Car.h"
#include <cassert>
#include <cstdio>

int main()
{
	for (int hz : {90, 120, 240})
	{
		ss::Car car;
		const double dt = 1. / hz;
		auto run = [&](double seconds, double pedal, double steer, bool handbrake = false) {
			for (int i = 0; i < std::round(seconds * hz); ++i)
				car.Step(dt, pedal, steer, handbrake);
		};
		double t100 = 0, t200 = 0;
		for (int i = 1; i <= 120 * hz; ++i)
		{
			car.Step(dt, 1, 0, false);
			if (!t100 && car.speed * 3.6 >= 100) t100 = i * dt;
			if (!t200 && car.speed * 3.6 >= 200) t200 = i * dt;
			assert(car.rpm <= ss::Car::Redline);
		}
		const double top = car.speed * 3.6;
		assert(car.gear == 7);
		car = {};
		car.speed = 100 / 3.6;
		double stop = 0;
		for (int i = 0; i < 4 * hz && car.speed > 0; ++i)
		{
			car.Step(dt, -1, 0, false);
			stop += car.speed * dt;
		}
		assert(car.speed == 0 && car.braking);
		car = {};
		run(1, 0, 1);
		assert(car.speed == 0 && car.yawRate == 0 && car.rearSteer < 0);
		run(4, 1, 0);
		run(1, 0, 1);
		const double g = car.speed * car.yawRate / 9.80665;
		assert(car.rearSteer > 0 && car.steer > car.rearSteer);
		const double grip = std::abs(car.lateral);
		run(.6, 0, 1, true);
		assert(std::abs(car.lateral) > 3 * grip && car.braking);
		run(1, 0, 0);
		assert(std::abs(car.lateral) < .1 && std::abs(car.yawRate) < .02);
		run(4, 0, 0, true);
		assert(car.speed == 0);
		run(4, -1, 0);
		run(.5, -1, -1);
		assert(car.speed == -12 && car.yawRate > 0);
		run(.5, 1, 0);
		assert(car.speed < 0 && car.braking);
		std::printf("%d Hz  0-100 %.3fs  0-200 %.3fs  %.2f km/h  100-0 %.2fm  %.3fg\n", hz, t100, t200, top, stop, g);
		assert(std::abs(t100 - 2.9) < .04 && std::abs(t200 - 9) < .05);
		assert(top > 325 && top < 330 && std::abs(stop - 31.9) < .15);
		assert(std::abs(g - 1.10) < .01);
	}
}
