// A Mac trackpad: two fingers swiped look round, a pinch zooms.
//
// Unreal hands a trackpad's two-finger scroll to the game only as mouse-wheel
// ticks (up or down, dozens a second, nothing sideways), so a light brush of
// two fingers zoomed all the way in or out. This catches the gestures first,
// sums them for the game mode to read once a frame, and keeps them from also
// being taken as a wheel. A real mouse wheel is left alone.
#pragma once

#include "CoreMinimal.h"
#include "Framework/Application/IInputProcessor.h"

class FShipTrackpad : public IInputProcessor
{
public:
	/** Two fingers' travel since the last Take, points: x to the right, y up the pad. */
	FVector2D Swipe = FVector2D::ZeroVector;
	/** How much the fingers spread since the last Take (+ apart, - together). */
	double Pinch = 0;
	/** Off while the map or a menu is up: they take two fingers as the wheel, as before. */
	bool bActive = true;

	/** Read the gestures since last time and start again. */
	void Take(FVector2D& OutSwipe, double& OutPinch)
	{
		OutSwipe = Swipe;
		OutPinch = Pinch;
		Swipe = FVector2D::ZeroVector;
		Pinch = 0;
	}

	virtual void Tick(const float DeltaTime, FSlateApplication& SlateApp, TSharedRef<ICursor> Cursor) override {}
	virtual bool HandleMouseWheelOrGestureEvent(FSlateApplication& SlateApp, const FPointerEvent& WheelEvent, const FPointerEvent* GestureEvent) override;
	virtual const TCHAR* GetDebugName() const override { return TEXT("ShipTrackpad"); }
};
