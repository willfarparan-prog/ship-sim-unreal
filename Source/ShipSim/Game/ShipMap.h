// The full-screen map (M): the browser's pause menu Map page. The
// game stands still while it is up. Click to set a waypoint for the NAV
// autopilot (click it again to clear it), drag to pan, wheel or +/- to zoom,
// drag a boat to move her and the handle on your bow to turn her. SimCore's
// BigMap draws it and keeps the view; this lays it out and takes the mouse.
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"

#include "ChartMap.h"

#include "ShipMap.generated.h"

class AHUD;
class AShipGameMode;
class APlayerController;
class UCanvas;
class UFont;
class UTexture2D;

UCLASS()
class UShipMap : public UObject
{
	GENERATED_BODY()

public:
	void Draw(AHUD& Hud, UCanvas* Canvas, AShipGameMode& Game);
	/** The mouse, while the map is up. */
	void Mouse(AShipGameMode& Game, APlayerController* PC);
	/** Opened: start from the whole chart the first time, and paint afresh. */
	void Opened() { bDirty = true; }
	/** Testing: a click at (U, V), 0..1 across the chart. */
	void TestClick(AShipGameMode& Game, double U, double V);
	/** Testing: drag your boat to (U, V). */
	void TestMove(AShipGameMode& Game, double U, double V);
	/** Testing: how long painting took, and how often. */
	double PaintSum = 0;
	int32 Paints = 0;

private:
	ss::BigMap Map;
	ss::Picture Picture;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Texture;
	UPROPERTY(Transient)
	TObjectPtr<UFont> Roboto;
	bool bDirty = true;
	bool bOwnsButton = false;   // the button went down on the chart
	FName Pressed;               // ... or on this tool button
	struct FButton { FBox2D Box; FName Name; };
	TArray<FButton> Buttons;
	FBox2D Area = FBox2D(ForceInit);  // the chart, screen pixels
	float K = 1;                 // screen pixels to a map unit

	// While drawing.
	UCanvas* Canvas = nullptr;

	void Apply(AShipGameMode& Game, const ss::BigMap::Action& Do);
	void Tool(AShipGameMode& Game, const FName& Name);
	void Words(const FString& Text, float X, float Y, float Px, const FLinearColor& Colour, int32 Align, bool bBold, bool bItalic = false, bool bOutline = false);
	float Width(const FString& Text, float Px, bool bBold) const;
	void Fill(AHUD& Hud, const FBox2D& Box, const FLinearColor& Colour);
	void Edge(AHUD& Hud, const FBox2D& Box, const FLinearColor& Colour);
	std::vector<ss::MapBoat> Boats(AShipGameMode& Game) const;
	FVector2D ToMap(const FVector2D& Screen) const { return (Screen - Area.Min) / K; }
};
