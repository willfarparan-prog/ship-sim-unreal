#include "ShipCar.h"
#include "ShipStyle.h"
#include "Engine/Canvas.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Kismet/KismetRenderingLibrary.h"

// Draw into the UV-mapped glass of the instrument binnacle. The same
// display is visible from the street, while looking around and when driving.
void AShipCar::DrawInstruments()
{
	const int32 MPH = SpeedMPH();
	const int32 Gear = Motion.speed < -.1 ? -1 : Motion.gear;
	const int32 Rev = FMath::RoundToInt(Motion.rpm / 50.);
	if (MPH == LastMPH && Gear == LastGear && Rev == LastRev && bLastBrake == Motion.braking) return;

	UCanvas* C = nullptr;
	FVector2D Size;
	FDrawToRenderTargetContext Context;
	UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(this, Display, C, Size, Context);
	if (!C) return;
	LastMPH = MPH;
	LastGear = Gear;
	LastRev = Rev;
	bLastBrake = Motion.braking;
	using ShipStyle::EFace;
	const auto Ink = ShipStyle::Hex(0xf6fbff), Amber = ShipStyle::Hex(0xffa121);
	const auto Rim = ShipStyle::Hex(0x455364), Red = ShipStyle::Hex(0xff3015);
	const auto Label = [&](const FString& S, float X, float Y, float Pixels, FLinearColor Colour) {
		ShipStyle::TextMid(C, S, X, Y, EFace::Bold, Pixels, Colour, 0, false);
	};
	const auto Line = [&](double A, double B, double X, double Y, float W, FLinearColor Colour) {
		C->K2_DrawLine(FVector2D(A,B), FVector2D(X,Y), W, Colour);
	};
	ShipStyle::RoundRect(C, 0, 0, Size.X, Size.Y, 0, ShipStyle::Hex(0x03060b));
	// The top edge of the tachometer follows the peak of the housing.
	for (int32 I = 0; I < 34; ++I)
	{
		const double X = 120 + I * 20;
		const double Y = 34 + FMath::Max(0., FMath::Abs(X-450.)-163.) * .38;
		const FLinearColor Colour = I >= 30 ? Red : Amber;
		Line(X-5, Y+23, X+5, Y, 13, Motion.rpm > I * 250 ? Colour : Rim);
	}
	for (int32 I = 0; I < 2; ++I)
	{
		const double S = I ? 1 : -1;
		Line(450+S*335, 274, 450+S*218, 274, 4, Rim);
		Line(450+S*218, 274, 450+S*167, 211, 4, Amber);
		Line(450+S*167, 211, 450+S*214, 102, 4, Amber);
	}
	Label(FString::FromInt(MPH), 450, 140, 160, Ink);
	Label(TEXT("MPH"), 450, 227, 40, Amber);
	Label(GearText(), 189, 157, 79, Ink);
	Label(Motion.braking ? TEXT("BRAKE") : TEXT("AUTO"), 189, 222, 34, Motion.braking ? Red : Amber);
	Label(FString::FromInt(Rev * 50), 705, 160, 57, Ink);
	Label(TEXT("RPM"), 705, 222, 34, Amber);
	UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(this, Context);
}
