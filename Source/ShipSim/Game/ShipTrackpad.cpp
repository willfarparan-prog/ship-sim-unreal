#include "ShipTrackpad.h"

bool FShipTrackpad::HandleMouseWheelOrGestureEvent(FSlateApplication& SlateApp, const FPointerEvent& WheelEvent, const FPointerEvent* GestureEvent)
{
	if (!GestureEvent || !bActive) return false;  // a mouse wheel, or the map: as before
	switch (GestureEvent->GetGestureType())
	{
	case EGestureEvent::Scroll:
	{
		// macOS gives how the page should scroll; with natural scrolling (the
		// Mac's default) that already follows the fingers. Either way, turn it
		// into which way the fingers went.
		FVector2D D = GestureEvent->GetGestureDelta();
		if (!GestureEvent->IsDirectionInvertedFromDevice()) D = -D;
		Swipe += FVector2D(D.X, -D.Y);
		return true;
	}
	case EGestureEvent::Magnify:
		Pinch += GestureEvent->GetGestureDelta().X;
		return true;
	default:
		return false;
	}
}
