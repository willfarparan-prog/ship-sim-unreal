#include "ShipStyle.h"

#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Fonts/CompositeFont.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GlobalRenderResources.h"
#include "Misc/Paths.h"
#include "Rendering/SlateRenderer.h"
#include "UObject/Package.h"

namespace ShipStyle
{
	FLinearColor Hex(uint32 Rgb, float Alpha)
	{
		FLinearColor C = FLinearColor::FromSRGBColor(FColor((Rgb >> 16) & 255, (Rgb >> 8) & 255, Rgb & 255));
		C.A = Alpha;
		return C;
	}

	const FLinearColor Ink = Hex(0xeaf4fa);
	const FLinearColor Dim = Hex(0x9fb8ca);
	const FLinearColor Faint = Hex(0x5a7184);
	const FLinearColor Accent = Hex(0x4fd8ff);
	const FLinearColor AccentDeep = Hex(0x1b7fb0);
	const FLinearColor Amber = Hex(0xffb547);
	const FLinearColor Red = Hex(0xff5a4e);
	const FLinearColor Good = Hex(0x3fe08a);
	const FLinearColor Rule = Hex(0xbfe6ff, 0.12f);

	namespace
	{
		const TCHAR* const kFiles[] = {
			TEXT("Barlow-Regular.ttf"),
			TEXT("Barlow-SemiBold.ttf"),
			TEXT("BarlowSemiCondensed-Medium.ttf"),
			TEXT("JetBrainsMono-Variable.ttf"),
		};

		// Each file wrapped in a runtime UFont: the canvas only draws text whose font
		// info names a font object (FCanvasSimpleTextItem::HasValidText), so a bare
		// composite font measures but never shows. Rooted for the life of the game.
		struct FFaces
		{
			UFont* Face[4] = {};
			bool bLoaded = false;
		};

		FFaces& Faces()
		{
			static FFaces F;
			if (F.bLoaded) return F;
			F.bLoaded = true;
			for (int32 I = 0; I < 4; I++)
			{
				const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Fonts") / kFiles[I]);
				if (FPaths::FileExists(Path))
				{
					UFont* Font = NewObject<UFont>(GetTransientPackage(), FName(FString(TEXT("ShipStyle_")) + FPaths::GetBaseFilename(kFiles[I])));
					Font->FontCacheType = EFontCacheType::Runtime;
					Font->GetMutableInternalCompositeFont() = FCompositeFont(FName(TEXT("Regular")), Path, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
					Font->AddToRoot();
					F.Face[I] = Font;
				}
				else
				{
					UE_LOG(LogTemp, Warning, TEXT("ShipStyle: %s is missing, using Roboto"), *Path);
					F.Face[I] = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
					if (F.Face[I]) F.Face[I]->AddToRoot();
				}
			}
			return F;
		}

		/** The corners of a rounded rectangle, clockwise from the top of its top-right corner. */
		void Outline(TArray<FVector2D>& Out, float X, float Y, float W, float H, float R, int32 Segs)
		{
			Out.Reset();
			const FVector2D Centres[4] = {{X + W - R, Y + R}, {X + W - R, Y + H - R}, {X + R, Y + H - R}, {X + R, Y + R}};
			for (int32 C = 0; C < 4; C++)
			{
				const double Start = -HALF_PI + C * HALF_PI;
				for (int32 S = 0; S <= Segs; S++)
				{
					const double A = Start + HALF_PI * S / Segs;
					Out.Add(Centres[C] + FVector2D(FMath::Cos(A), FMath::Sin(A)) * R);
				}
			}
		}

		int32 SegmentsFor(float R) { return FMath::Clamp(FMath::CeilToInt(R / 2.5f), 2, 10); }

		FCanvasUVTri Tri(const FVector2D& A, const FLinearColor& CA, const FVector2D& B, const FLinearColor& CB,
		                 const FVector2D& C, const FLinearColor& CC)
		{
			FCanvasUVTri T;
			T.V0_Pos = A;
			T.V1_Pos = B;
			T.V2_Pos = C;
			T.V0_UV = T.V1_UV = T.V2_UV = FVector2D::ZeroVector;
			T.V0_Color = CA;
			T.V1_Color = CB;
			T.V2_Color = CC;
			return T;
		}

		void DrawTris(UCanvas* Canvas, const TArray<FCanvasUVTri>& Tris)
		{
			if (Tris.IsEmpty()) return;
			FCanvasTriangleItem Item(Tris, GWhiteTexture);
			Item.BlendMode = SE_BLEND_Translucent;
			Canvas->DrawItem(Item);
		}

		/** Fill an outline from its middle, shading from Top to Bottom colour down its height. */
		void Fill(UCanvas* Canvas, const TArray<FVector2D>& Ring, float Y, float H, const FLinearColor& Top, const FLinearColor& Bottom)
		{
			FVector2D Mid(0, 0);
			for (const FVector2D& P : Ring) Mid += P;
			Mid /= Ring.Num();
			const auto At = [&](const FVector2D& P) { return FMath::Lerp(Top, Bottom, FMath::Clamp((P.Y - Y) / FMath::Max(1.f, H), 0.0, 1.0)); };
			TArray<FCanvasUVTri> Tris;
			Tris.Reserve(Ring.Num());
			const FLinearColor CMid = At(Mid);
			for (int32 I = 0; I < Ring.Num(); I++)
			{
				const FVector2D& A = Ring[I];
				const FVector2D& B = Ring[(I + 1) % Ring.Num()];
				Tris.Add(Tri(Mid, CMid, A, At(A), B, At(B)));
			}
			DrawTris(Canvas, Tris);
		}

		/** A band between two outlines of the same number of points. */
		void Band(UCanvas* Canvas, const TArray<FVector2D>& Outer, const TArray<FVector2D>& Inner, float Y, float H,
		          const FLinearColor& Top, const FLinearColor& Bottom)
		{
			const auto At = [&](const FVector2D& P) { return FMath::Lerp(Top, Bottom, FMath::Clamp((P.Y - Y) / FMath::Max(1.f, H), 0.0, 1.0)); };
			TArray<FCanvasUVTri> Tris;
			Tris.Reserve(Outer.Num() * 2);
			for (int32 I = 0; I < Outer.Num(); I++)
			{
				const int32 J = (I + 1) % Outer.Num();
				Tris.Add(Tri(Outer[I], At(Outer[I]), Outer[J], At(Outer[J]), Inner[J], At(Inner[J])));
				Tris.Add(Tri(Outer[I], At(Outer[I]), Inner[J], At(Inner[J]), Inner[I], At(Inner[I])));
			}
			DrawTris(Canvas, Tris);
		}
	}

	FSlateFontInfo Font(EFace Face, float Pixels)
	{
		const float Points = FMath::Max(1.f, Pixels * 0.75f);
		FFaces& F = Faces();
		const int32 I = static_cast<int32>(Face);
		// Our fonts have one typeface, "Regular"; Roboto (the fallback) has Bold too.
		const bool bRoboto = F.Face[I] && F.Face[I]->GetOuter() != GetTransientPackage();
		FSlateFontInfo Info(F.Face[I], Points, bRoboto && Face == EFace::Bold ? FName(TEXT("Bold")) : FName(TEXT("Regular")));
		// Small capitals read better a little spaced out.
		if (Face == EFace::Label) Info.LetterSpacing = 70;
		return Info;
	}

	EFace Pick(const FString& S, bool bBold)
	{
		int32 I = 0;
		while (I < S.Len() && S[I] == TEXT(' ')) I++;
		if (I < S.Len() && (S[I] == TEXT('-') || S[I] == TEXT('+') || S[I] == TEXT('−'))) I++;
		// A reading starts with a number and is not mostly words ("17 kt from 109°"
		// is a reading; "32 m ASD tug, get a towline on her" is a sentence).
		if (I < S.Len() && FChar::IsDigit(S[I]))
		{
			int32 Letters = 0, Marks = 0;
			for (const TCHAR C : S)
			{
				if (C == TEXT(' ')) continue;
				Marks++;
				if (FChar::IsAlpha(C)) Letters++;
			}
			if (Letters * 2 <= Marks) return EFace::Mono;
		}
		return bBold ? EFace::Bold : EFace::Body;
	}

	FVector2D Measure(const FString& Text, EFace Face, float Pixels)
	{
		if (Text.IsEmpty() || !FSlateApplication::IsInitialized()) return FVector2D(0, Pixels);
		return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Text, Font(Face, Pixels));
	}

	void Text(UCanvas* Canvas, const FString& S, float X, float Y, EFace Face, float Pixels, const FLinearColor& Colour, int32 Align, bool bShadow)
	{
		if (!Canvas || S.IsEmpty()) return;
		const FSlateFontInfo Info = Font(Face, Pixels);
		float Left = X;
		if (Align >= 0)
		{
			const float W = Measure(S, Face, Pixels).X;
			Left = Align == 0 ? X - W / 2 : X - W;
		}
		FCanvasTextItem Item(FVector2D(FMath::RoundToDouble(Left), FMath::RoundToDouble(Y)), FText::FromString(S), Info, Colour);
		Item.BlendMode = SE_BLEND_Translucent;
		if (bShadow)
		{
			const float Off = FMath::Max(1.f, FMath::RoundToFloat(Pixels / 14));
			Item.EnableShadow(FLinearColor(0, 0.01f, 0.03f, 0.75f * Colour.A), FVector2D(Off, Off));
		}
		Canvas->DrawItem(Item);
	}

	void TextMid(UCanvas* Canvas, const FString& S, float X, float Y, EFace Face, float Pixels, const FLinearColor& Colour, int32 Align, bool bShadow)
	{
		Text(Canvas, S, X, Y - Measure(S, Face, Pixels).Y / 2, Face, Pixels, Colour, Align, bShadow);
	}

	FPanelLook Glass(float Scale)
	{
		FPanelLook L;
		L.Top = Hex(0x112a42, 0.74f);
		L.Bottom = Hex(0x050f1a, 0.82f);
		L.Rim = Hex(0xc4e9ff, 0.30f);
		L.RimLow = Hex(0xc4e9ff, 0.07f);
		L.Radius = 10 * Scale;
		L.RimWidth = FMath::Max(1.f, Scale);
		return L;
	}

	FPanelLook DeepGlass(float Scale)
	{
		FPanelLook L;
		L.Top = Hex(0x14304a, 0.90f);
		L.Bottom = Hex(0x050e18, 0.94f);
		L.Rim = Hex(0xc4e9ff, 0.32f);
		L.RimLow = Hex(0xc4e9ff, 0.08f);
		L.Radius = 14 * Scale;
		L.RimWidth = FMath::Max(1.f, Scale);
		return L;
	}

	void Panel(UCanvas* Canvas, float X, float Y, float W, float H, const FPanelLook& Look)
	{
		if (!Canvas || W <= 0 || H <= 0) return;
		const float R = FMath::Min3(Look.Radius, W / 2, H / 2);
		const int32 Segs = SegmentsFor(R);
		TArray<FVector2D> Outer, Inner;
		Outline(Outer, X, Y, W, H, R, Segs);
		const float T = FMath::Min(Look.RimWidth, FMath::Min(W, H) / 4);
		Outline(Inner, X + T, Y + T, W - 2 * T, H - 2 * T, FMath::Max(0.f, R - T), Segs);
		Fill(Canvas, Inner, Y, H, Look.Top, Look.Bottom);
		Band(Canvas, Outer, Inner, Y, H, Look.Rim, Look.RimLow);
	}

	void RoundRect(UCanvas* Canvas, float X, float Y, float W, float H, float Radius, const FLinearColor& Colour)
	{
		if (!Canvas || W <= 0 || H <= 0) return;
		const float R = FMath::Min3(Radius, W / 2, H / 2);
		TArray<FVector2D> Ring;
		Outline(Ring, X, Y, W, H, R, SegmentsFor(R));
		Fill(Canvas, Ring, Y, H, Colour, Colour);
	}

	void RoundEdge(UCanvas* Canvas, float X, float Y, float W, float H, float Radius, float Width, const FLinearColor& Colour)
	{
		if (!Canvas || W <= 0 || H <= 0) return;
		const float R = FMath::Min3(Radius, W / 2, H / 2);
		const int32 Segs = SegmentsFor(R);
		const float T = FMath::Min(Width, FMath::Min(W, H) / 2);
		TArray<FVector2D> Outer, Inner;
		Outline(Outer, X, Y, W, H, R, Segs);
		Outline(Inner, X + T, Y + T, W - 2 * T, H - 2 * T, FMath::Max(0.f, R - T), Segs);
		Band(Canvas, Outer, Inner, Y, H, Colour, Colour);
	}
}
