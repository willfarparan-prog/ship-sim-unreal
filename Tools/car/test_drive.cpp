// clang++ -std=c++20 -ISource/ShipSim/SimCore Tools/car/test_drive.cpp -o Saved/Car/check-drive
#include "Car.h"
#include <cassert>
#include <cstdio>

int main()
{
	for (int hz : {90, 120, 240})
	{
		ss::Car car;
		auto run = [&](double seconds, double pedal, double steer, bool handbrake = false) {
			for (int i = 0; i < std::round(seconds * hz); ++i)
				car.Step(1. / hz, pedal, steer, handbrake);
		};
		run(1, 0, 1);
		assert(car.speed == 0 && car.yawRate == 0);
		run(4, 1, 0);
		assert(car.speed > 22 && car.speed < 27 && car.gear >= 2);
		const double fast = car.speed;
		run(.6, 0, 1);
		assert(car.yawRate > 0 && car.speed * car.yawRate < 13);
		const double grip = std::abs(car.lateral);
		run(.6, 0, 1, true);
		assert(std::abs(car.lateral) > 3 * grip && car.braking);
		run(1, 0, 0);
		assert(std::abs(car.lateral) < .1 && std::abs(car.yawRate) < .02);
		run(4, 0, 0, true);
		assert(car.speed == 0);
		run(4, -1, -1);
		assert(car.speed == -12 && car.yawRate > 0);
		run(.5, 1, 0);
		assert(car.speed < 0 && car.braking);
		run(90, 1, 0);
		assert(car.speed > 45 && car.speed <= 64 && car.gear == 6);
		std::printf("%d Hz, after 4 s %.2f m/s, top %.2f m/s\n", hz, fast, car.speed);
	}
}
