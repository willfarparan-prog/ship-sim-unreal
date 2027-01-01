// The pause menu (Esc; M opens it at the map), the browser's ui/menu.js. The
// game stands still while it is up. Tabs:
//   Map       the whole chart, waypoints, moving boats (ShipMap)
//   Missions  the tutorial, towing and docking jobs, with your bests
//   Career    the boats earned, free play, three saved games
//   Weather   fixed or changing, the day's story, the start, the clock
//   Graphics  quality, draw distance, resolution, shadows, traffic, sound, effects
//   Controls  the keys and the gamepad
// Drawn on the HUD's canvas like the console: boxes and Roboto words.
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"

#include "ShipMenu.generated.h"

class AHUD;
class AShipGameMode;
class APlayerController;
class UCanvas;
class UFont;
class UShipMap;

UCLASS()
class UShipMenu : public UObject
{
	GENERATED_BODY()

public:
	enum class ETab : uint8 { Map, Missions, Career, Weather, Graphics, Controls };
	ETab Tab = ETab::Map;

	void Draw(AHUD& Hud, UCanvas* Canvas, AShipGameMode& Game);
	/** The mouse, while the menu is up. */
	void Mouse(AShipGameMode& Game, APlayerController* PC);
	void Opened(ETab Which);
	UShipMap* MapPage();

	UPROPERTY(Transient)
	TObjectPtr<UShipMap> Map;

private:
	UPROPERTY(Transient)
	TObjectPtr<UFont> Roboto;
	struct FButton { FBox2D Box; TFunction<void()> Do; };
	TArray<FButton> Buttons;
	FBox2D Pressed = FBox2D(ForceInit);
	bool bPressed = false;
	bool bResetArmed = false;
	FVector2D Pointer = FVector2D(-1, -1);

	// While drawing.
	AHUD* Hud = nullptr;
	UCanvas* Canvas = nullptr;
	float S = 1;
	float RowTrim = 0;  // taken off each Row, for a page with many of them

	void DrawMissions(AShipGameMode& Game, float X, float Y, float W);
	void DrawCareer(AShipGameMode& Game, float X, float Y, float W);
	void DrawWeather(AShipGameMode& Game, float X, float Y, float W);
	void DrawGraphics(AShipGameMode& Game, float X, float Y, float W);
	void DrawControls(AShipGameMode& Game, float X, float Y, float W);

	// Words and boxes, sizes in screen pixels; Y is the middle of the line.
	float Width(const FString& Text, float Px, bool bBold) const;
	void Words(const FString& Text, float X, float Y, float Px, const FLinearColor& Colour, int32 Align = -1, bool bBold = false) const;
	TArray<FString> Wrap(const FString& Text, float Px, float MaxWidth, bool bBold = false) const;
	/** Wrapped words from Y down; returns where they end. */
	float Paragraph(const FString& Text, float X, float Y, float Px, float MaxWidth, const FLinearColor& Colour, bool bBold = false, float Leading = 1.45f) const;
	void Fill(const FBox2D& Box, const FLinearColor& Colour) const;
	void Edge(const FBox2D& Box, const FLinearColor& Colour, float Thick = 1) const;
	/** A clickable box. Styles: 0 plain, 1 bright (the main one), 2 chosen in a row. */
	void Button(const FBox2D& Box, const FString& Label, int32 Style, float Px, TFunction<void()> Do, bool bEnabled = true);
	/** A row of choices, right-aligned at Right; the chosen one lit. Returns its left edge. */
	float Segments(float Right, float Y, const TArray<FString>& Labels, int32 Chosen, TFunction<void(int32)> Pick);
	/** A settings row: its name and note at the left, choices at the right. Returns the next row's top. */
	float Row(float X, float Y, float W, const FString& Name, const FString& Note, const TArray<FString>& Labels, int32 Chosen, TFunction<void(int32)> Pick);
};
