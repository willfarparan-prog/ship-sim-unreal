// One look for everything drawn over the game: the HUD, the pause menu, the
// full-screen map and the bridge console. A modern ship's bridge: dark navy
// glass panels with rounded corners, cyan for what you can act on, amber for
// cautions, red for alarms, and every number in a fixed-width font so readings
// do not jiggle as they change.
//
// The fonts are plain .ttf files in Content/Fonts (Barlow and JetBrains Mono,
// both under the SIL Open Font License, which is beside them), loaded straight
// from disk so they need no editor import. Without them it falls back to the
// engine's Roboto.
#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"

class UCanvas;

namespace ShipStyle
{
	enum class EFace : uint8
	{
		Body,   // Barlow Regular: sentences, help, messages
		Bold,   // Barlow SemiBold: names, headings, values in words
		Label,  // Barlow Semi Condensed Medium, spaced out: small captions, titles in capitals
		Mono,   // JetBrains Mono: every number
	};

	/** A font at a size in screen pixels (Slate wants points: 3/4 of a pixel). */
	FSlateFontInfo Font(EFace Face, float Pixels);

	/** Mono for a reading (starts with a number and is not mostly letters, like "12.4 kn" or "-3°"), else Bold or Body. */
	EFace Pick(const FString& Text, bool bBold);

	/** How wide and tall a string is in pixels. */
	FVector2D Measure(const FString& Text, EFace Face, float Pixels);

	/**
	 * Draw text with its top at Y. Align: -1 from X rightwards, 0 centred on X,
	 * 1 ending at X. A soft shadow keeps it readable over bright water.
	 */
	void Text(UCanvas* Canvas, const FString& Text, float X, float Y, EFace Face, float Pixels,
	          const FLinearColor& Colour, int32 Align = -1, bool bShadow = true);

	/** As Text, but with Y the middle of the line rather than its top. */
	void TextMid(UCanvas* Canvas, const FString& Text, float X, float Y, EFace Face, float Pixels,
	             const FLinearColor& Colour, int32 Align = -1, bool bShadow = true);

	struct FPanelLook
	{
		FLinearColor Top;      // fill at the top edge...
		FLinearColor Bottom;   // ...and at the bottom: a little lighter up top, like glass
		FLinearColor Rim;      // the thin edge at the top
		FLinearColor RimLow;   // and at the bottom, fainter
		float Radius = 10;     // corner radius, pixels
		float RimWidth = 1;    // pixels
	};

	/** The usual HUD panel at this screen scale (1 at 900 px tall). */
	FPanelLook Glass(float Scale);
	/** A deeper one for cards and menus that sit over everything. */
	FPanelLook DeepGlass(float Scale);

	/** A rounded rectangle, filled and rimmed. */
	void Panel(UCanvas* Canvas, float X, float Y, float W, float H, const FPanelLook& Look);
	/** A plain rounded rectangle in one colour (buttons, bars, highlights). */
	void RoundRect(UCanvas* Canvas, float X, float Y, float W, float H, float Radius, const FLinearColor& Colour);
	/** Just the outline of one, Width pixels thick. */
	void RoundEdge(UCanvas* Canvas, float X, float Y, float W, float H, float Radius, float Width, const FLinearColor& Colour);

	// The palette, as sRGB hex turned into linear colour once.
	FLinearColor Hex(uint32 Rgb, float Alpha = 1);

	extern const FLinearColor Ink;      // values and main text
	extern const FLinearColor Dim;      // labels and units
	extern const FLinearColor Faint;    // hints, inactive things
	extern const FLinearColor Accent;   // cyan: selected, interactive, own ship
	extern const FLinearColor AccentDeep;
	extern const FLinearColor Amber;    // cautions
	extern const FLinearColor Red;      // alarms
	extern const FLinearColor Good;     // done, safe
	extern const FLinearColor Rule;     // thin dividing lines inside panels
}
