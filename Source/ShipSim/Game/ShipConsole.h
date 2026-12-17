// The bridge console along the bottom of the screen: lays out the pictures
// and words that SimCore's Bridge makes, and takes the mouse.
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"

#include "Bridge.h"

#include "ShipConsole.generated.h"

class AHUD;
class AShipGameMode;
class APlayerController;
class UCanvas;
class UFont;
class UTexture2D;

/** What the radar and chart see round the boat being driven. */
ss::ScopeView ShipScopeView(AShipGameMode& Game);

UCLASS()
class UShipConsole : public UObject
{
	GENERATED_BODY()

public:
	/** Draw it; `Held` is each meeting as first judged. */
	void Draw(AHUD& InHud, UCanvas* InCanvas, AShipGameMode& Game, const TMap<int32, ss::HeldEncounter>& Held);
	/** The mouse on the console; true while it has the button (so the view stays put). */
	bool Mouse(AShipGameMode& Game, APlayerController* PC);
	/** The console's top edge on screen, px. */
	float Top() const { return Origin.Y; }
	/** Testing: click the middle of the area with this name, or `name:x,y` (0..1 across it). */
	bool Click(AShipGameMode& Game, const FString& Name);
	/** Testing: where a point of that area is on screen. */
	bool PointIn(const FString& Name, double U, double V, FVector2D& Out) const;
	/** Testing: the time spent painting the pictures, and how many times. */
	double PaintSum = 0;
	int32 Paints = 0;
	/** Testing: a pointer to use in place of the mouse's, px; (-1, -1) for none. */
	FVector2D Pretend = FVector2D(-1, -1);

private:
	struct FArea
	{
		FBox2D Box;
		FName Name;
		int32 Param = 0;
	};
	enum EPicture : int32 { Telegraph, RpmA, RpmB, RpmC, Steering, Compass, Rot, Scope, Depth, Wind, PictureCount };

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTexture2D>> Textures;
	/** The engine's Roboto, which draws cleanly at small sizes. */
	UPROPERTY(Transient)
	TObjectPtr<UFont> Roboto;
	ss::Picture Pictures[PictureCount];

	TArray<FArea> Areas;
	FName Held;             // the area the button went down on
	FBox2D HeldBox;
	bool bOwnsButton = false, bCursorStays = false;
	double DrawnAt = -1;    // when pictures were last painted
	bool bScopeNext = false;  // the scope and the dials take turns
	int32 DrawnBoat = -1;
	float DrawnScale = 0;
	ss::ScopeRandom Random;

	// While drawing.
	AHUD* Hud = nullptr;
	UCanvas* Canvas = nullptr;
	FVector2D Origin = FVector2D::ZeroVector, MouseAt = FVector2D(-1, -1);
	float K = 1;            // pixels to a console unit

	void Paint(AShipGameMode& Game, bool bScope, bool bDials);
	void Upload(int32 Index);

	void Box(float X, float Y, float W, float H, const FLinearColor& Colour);
	void Edge(float X, float Y, float W, float H, const FLinearColor& Colour);
	/** `Align` -1 starts at X, 0 centred, 1 ends at X; Y is the middle of the letters. */
	void Words(const FString& Text, float X, float Y, float Size, const FLinearColor& Colour, int32 Align = -1, bool bBold = false, float Angle = 0);
	float Width(const FString& Text, float Size, bool bBold) const;
	/** Styled lines, wrapped to W; returns the height used. */
	float Rows(const std::vector<ss::Row>& Lines, float X, float Y, float W, float Size);
	void Show(int32 Index, float X, float Y);
	void Area(const FName& Name, float X, float Y, float W, float H, int32 Param = 0);
	/** A button; returns its width. State: 0 plain, 1 on, 2 warning. */
	float Button(const FString& Label, const FName& Name, float X, float Y, int32 State = 0, int32 Param = 0, float MinWidth = 0, float Padding = 6);

	void Press(AShipGameMode& Game, const FArea& At, const FVector2D& Point);
	void Drag(AShipGameMode& Game, const FVector2D& Point);
	void Release(AShipGameMode& Game);
};
