#include "ShipMenu.h"

#include "ShipCareer.h"
#include "ShipData.h"
#include "ShipGameMode.h"
#include "ShipMap.h"
#include "ShipSaves.h"
#include "ShipSound.h"
#include "ShipStyle.h"

#include "Weather.h"

#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "Rendering/SlateRenderer.h"

namespace
{
	FLinearColor Css(uint32 Hex, float Alpha = 1)
	{
		FLinearColor C = FLinearColor::FromSRGBColor(FColor((Hex >> 16) & 255, (Hex >> 8) & 255, Hex & 255));
		C.A = Alpha;
		return C;
	}
	FString Utf(const std::string& Text) { return UTF8_TO_TCHAR(Text.c_str()); }

	// The bridge palette (ShipStyle): cyan where the old menu was pink and orange.
	const FLinearColor kInk = Css(0xeaf4fa);
	const FLinearColor kPink = Css(0x4fd8ff);   // the accent: tab underline, title
	const FLinearColor kGlow = Css(0x4fd8ff);   // the fill of the main buttons
	const FLinearColor kDark = Css(0x04121d);   // words on a cyan button
	constexpr float kTopBar = 63;

	const TCHAR* kTabNames[] = {TEXT("MAP"), TEXT("MISSIONS"), TEXT("CAREER"), TEXT("WEATHER"), TEXT("GRAPHICS"), TEXT("CONTROLS")};

	// Capitals (tabs, headings) in the spaced caption face, readings in mono.
	ShipStyle::EFace FaceFor(const FString& Text, bool bBold)
	{
		const ShipStyle::EFace Face = ShipStyle::Pick(Text, bBold);
		if (Face == ShipStyle::EFace::Mono || !bBold) return Face;
		for (const TCHAR C : Text)
			if (FChar::IsLower(C)) return Face;
		return ShipStyle::EFace::Label;
	}

	FString Capital(const FString& Word) { return Word.IsEmpty() ? Word : Word.Left(1).ToUpper() + Word.Mid(1); }
	const TCHAR* BoatName(const FString& Id)
	{
		return Id == TEXT("tug") ? TEXT("Harbor tug") : Id == TEXT("yacht") ? TEXT("Superyacht") : Id == TEXT("container") ? TEXT("Container ship")
			: Id == TEXT("tanker") ? TEXT("Tanker") : TEXT("Go-fast");
	}
}

UShipMap* UShipMenu::MapPage()
{
	if (!Map) Map = NewObject<UShipMap>(this);
	return Map;
}

void UShipMenu::Opened(ETab Which)
{
	Tab = Which;
	bResetArmed = false;
	if (Which == ETab::Map) MapPage()->Opened();
}

// --- Words and boxes ------------------------------------------------------------

float UShipMenu::Width(const FString& Text, float Px, bool bBold) const
{
	return ShipStyle::Measure(Text, FaceFor(Text, bBold), Px).X;
}

void UShipMenu::Words(const FString& Text, float X, float Y, float Px, const FLinearColor& Colour, int32 Align, bool bBold) const
{
	if (Px < 2 || Text.IsEmpty()) return;
	const FSlateFontInfo Info = ShipStyle::Font(FaceFor(Text, bBold), Px);
	const FVector2D Extent(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Text, Info));
	const FVector2D At(X - (Align < 0 ? 0 : Align == 0 ? Extent.X / 2 : Extent.X), Y - Extent.Y / 2);
	FCanvasTextItem Item(FVector2D(FMath::RoundToDouble(At.X), FMath::RoundToDouble(At.Y)), FText::FromString(Text), Info, Colour);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
}

TArray<FString> UShipMenu::Wrap(const FString& Text, float Px, float MaxWidth, bool bBold) const
{
	TArray<FString> Lines, Words0;
	Text.ParseIntoArray(Words0, TEXT(" "));
	FString Line;
	for (const FString& Word : Words0)
	{
		const FString Try = Line.IsEmpty() ? Word : Line + TEXT(" ") + Word;
		if (!Line.IsEmpty() && Width(Try, Px, bBold) > MaxWidth)
		{
			Lines.Add(Line);
			Line = Word;
		}
		else Line = Try;
	}
	if (!Line.IsEmpty()) Lines.Add(Line);
	return Lines;
}

float UShipMenu::Paragraph(const FString& Text, float X, float Y, float Px, float MaxWidth, const FLinearColor& Colour, bool bBold, float Leading) const
{
	for (const FString& Line : Wrap(Text, Px, MaxWidth, bBold))
	{
		Words(Line, X, Y + Px * Leading / 2, Px, Colour, -1, bBold);
		Y += Px * Leading;
	}
	return Y;
}

// Boxes, cards and buttons all have the bridge's rounded corners.
void UShipMenu::Fill(const FBox2D& Box, const FLinearColor& Colour) const
{
	ShipStyle::RoundRect(Canvas, Box.Min.X, Box.Min.Y, Box.GetSize().X, Box.GetSize().Y, 8 * S, Colour);
}

void UShipMenu::Edge(const FBox2D& B, const FLinearColor& Colour, float Thick) const
{
	ShipStyle::RoundEdge(Canvas, B.Min.X, B.Min.Y, B.GetSize().X, B.GetSize().Y, 8 * S, FMath::Max(1.f, Thick), Colour);
}

void UShipMenu::Button(const FBox2D& Box, const FString& Label, int32 Style, float Px, TFunction<void()> Do, bool bEnabled)
{
	const bool bOver = bEnabled && Box.IsInside(Pointer);
	if (Style == 1) Fill(Box, bEnabled ? kGlow * FLinearColor(1, 1, 1, bOver ? 1.f : 0.92f) : Css(0xbfe3f7, 0.06f));
	else if (Style == 2) Fill(Box, kGlow);
	else
	{
		Fill(Box, Css(0x9fd4f5, bOver ? 0.16f : 0.08f));
		Edge(Box, bOver ? Css(0x4fd8ff, 0.7f) : Css(0xc4e9ff, 0.2f));
	}
	const FLinearColor Ink = !bEnabled ? Css(0xeef4f8, 0.35f) : Style == 0 ? kInk : kDark;
	Words(Label, Box.GetCenter().X, Box.GetCenter().Y, Px, Ink, 0, Style != 0);
	if (bEnabled) Buttons.Add({Box, MoveTemp(Do)});
}

float UShipMenu::Segments(float Right, float Y, const TArray<FString>& Labels, int32 Chosen, TFunction<void(int32)> Pick)
{
	const float Px = 13 * S, Pad = 14 * S, H = 30 * S;
	TArray<float> Widths;
	float Total = 6 * S;
	for (const FString& L : Labels)
	{
		Widths.Add(FMath::Max(52 * S, Width(L, Px, true) + 2 * Pad));
		Total += Widths.Last() + 2 * S;
	}
	const float Left = Right - Total;
	Fill(FBox2D(FVector2D(Left, Y - H / 2 - 3 * S), FVector2D(Right, Y + H / 2 + 3 * S)), Css(0xbfe3f7, 0.06f));
	float X = Left + 3 * S;
	for (int32 I = 0; I < Labels.Num(); I++)
	{
		const FBox2D Box(FVector2D(X, Y - H / 2), FVector2D(X + Widths[I], Y + H / 2));
		if (I == Chosen) Button(Box, Labels[I], 2, Px, [Pick, I] { Pick(I); });
		else
		{
			const bool bOver = Box.IsInside(Pointer);
			if (bOver) Fill(Box, Css(0xbfe3f7, 0.08f));
			Words(Labels[I], Box.GetCenter().X, Box.GetCenter().Y, Px, Css(0xeef4f8, bOver ? 0.9f : 0.65f), 0, true);
			Buttons.Add({Box, [Pick, I] { Pick(I); }});
		}
		X += Widths[I] + 2 * S;
	}
	return Left;
}

float UShipMenu::Row(float X, float Y, float W, const FString& Name, const FString& Note, const TArray<FString>& Labels, int32 Chosen, TFunction<void(int32)> Pick)
{
	const float H = ((Note.IsEmpty() ? 54 : 62) - RowTrim) * S;
	const float Mid = Y + H / 2;
	const float Left = Segments(X + W, Mid, Labels, Chosen, MoveTemp(Pick));
	if (Note.IsEmpty()) Words(Name, X, Mid, 15 * S, kInk, -1, true);
	else
	{
		Words(Name, X, Mid - 9 * S, 15 * S, kInk, -1, true);
		const TArray<FString> Lines = Wrap(Note, 12 * S, Left - X - 16 * S);
		Words(Lines.IsEmpty() ? FString() : Lines[0], X, Mid + 10 * S, 12 * S, Css(0xeef4f8, 0.55f));
	}
	Hud->DrawRect(Css(0xbfe3f7, 0.06f), X, Y + H, W, 1);
	return Y + H + 1;
}

// --- The menu ------------------------------------------------------------------------

void UShipMenu::Draw(AHUD& InHud, UCanvas* InCanvas, AShipGameMode& Game)
{
	Hud = &InHud;
	Canvas = InCanvas;
	if (!Roboto) Roboto = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
	S = Canvas->SizeY / 900.f;
	const float SW = Canvas->SizeX, SH = Canvas->SizeY;
	Buttons.Reset();

	// The page: the game darkened behind (more behind the pages of words), the bar along the top.
	{
		ShipStyle::FPanelLook Page;
		Page.Top = Css(0x0c1d2e, Tab == ETab::Map ? 0.74f : 0.88f);
		Page.Bottom = Css(0x03080e, Tab == ETab::Map ? 0.8f : 0.92f);
		Page.Rim = Page.RimLow = FLinearColor::Transparent;
		Page.Radius = 0;
		ShipStyle::Panel(Canvas, 0, 0, SW, SH, Page);
	}
	Hud->DrawRect(Css(0xc4e9ff, 0.12f), 0, kTopBar * S, SW, 1);
	Words(TEXT("PAUSED"), 28 * S, kTopBar / 2 * S, 24 * S, kPink, -1, true);
	float TabX = 28 * S + Width(TEXT("PAUSED"), 24 * S, true) + 28 * S;
	for (int32 I = 0; I < UE_ARRAY_COUNT(kTabNames); I++)
	{
		const float TabW = Width(kTabNames[I], 14 * S, true) + 32 * S;
		const FBox2D Box(FVector2D(TabX, 15 * S), FVector2D(TabX + TabW, 48 * S));
		const bool bOn = static_cast<int32>(Tab) == I, bOver = Box.IsInside(Pointer);
		if (bOn)
		{
			Fill(Box, Css(0xbfe3f7, 0.1f));
			ShipStyle::RoundRect(Canvas, TabX + 10 * S, 45 * S, TabW - 20 * S, 3 * S, 1.5f * S, kPink);
		}
		Words(kTabNames[I], Box.GetCenter().X, Box.GetCenter().Y, 14 * S, Css(0xeef4f8, bOn ? 1.f : bOver ? 0.9f : 0.6f), 0, true);
		Buttons.Add({Box, [this, I] { Opened(static_cast<ETab>(I)); }});
		TabX += TabW + 4 * S;
	}
	{
		const FString Resume = TEXT("Resume   Esc");
		const float W = Width(Resume, 14 * S, false) + 28 * S;
		Button(FBox2D(FVector2D(SW - 28 * S - W, 14 * S), FVector2D(SW - 28 * S, 49 * S)), Resume, 0, 14 * S, [&Game] { Game.ShowMenu(false); });
	}

	const float X = 28 * S, Y = (kTopBar + 20) * S, W = FMath::Min(SW - 56 * S, 1100 * S);
	switch (Tab)
	{
	case ETab::Map: MapPage()->Draw(InHud, Canvas, Game); break;
	case ETab::Missions: DrawMissions(Game, X, Y, W); break;
	case ETab::Career: DrawCareer(Game, X, Y, W); break;
	case ETab::Weather: DrawWeather(Game, X, Y, FMath::Min(W, 760 * S)); break;
	case ETab::Graphics: DrawGraphics(Game, X, Y, FMath::Min(W, 760 * S)); break;
	case ETab::Controls: DrawControls(Game, X, Y, W); break;
	}
	Hud = nullptr;
	Canvas = nullptr;
}

void UShipMenu::Mouse(AShipGameMode& Game, APlayerController* PC)
{
	float MX = -1, MY = -1;
	Pointer = PC->GetMousePosition(MX, MY) ? FVector2D(MX, MY) : FVector2D(-1, -1);
	if (PC->WasInputKeyJustPressed(EKeys::LeftMouseButton))
	{
		bPressed = false;
		for (const FButton& B : Buttons)
			if (B.Box.IsInside(Pointer))
			{
				bPressed = true;
				Pressed = B.Box;
			}
		// A press on the menu's own buttons is not the map's.
		if (bPressed) return;
	}
	else if (!PC->IsInputKeyDown(EKeys::LeftMouseButton) && bPressed)
	{
		bPressed = false;
		if (!Pressed.IsInside(Pointer)) return;
		// The page may change under the click: take a copy first.
		for (const FButton& B : Buttons)
			if (B.Box == Pressed)
			{
				const TFunction<void()> Do = B.Do;
				if (Do) Do();
				return;
			}
		return;
	}
	if (Tab == ETab::Map && !bPressed) MapPage()->Mouse(Game, PC);
}

// --- Missions -------------------------------------------------------------------------

void UShipMenu::DrawMissions(AShipGameMode& Game, float X, float Y, float W)
{
	FShipSession& Session = Game.Session;
	FShipJob& Job = Session.Job;
	if (Job.Mission && Job.Mission->status == ss::MissionStatus::Running)
	{
		const FBox2D Box(FVector2D(X, Y), FVector2D(X + W, Y + 50 * S));
		Fill(Box, Css(0x4fd8ff, 0.1f));
		Edge(Box, Css(0x4fd8ff, 0.35f));
		Words(FString::Printf(TEXT("On a mission: %s · %s"), *Utf(Job.Mission->title), *Utf(ss::FormatTime(Job.Mission->time))), X + 16 * S, Box.GetCenter().Y, 14 * S, kInk, -1, true);
		const float BW = Width(TEXT("Abandon mission"), 13 * S, false) + 28 * S;
		Button(FBox2D(FVector2D(Box.Max.X - 12 * S - BW, Box.Min.Y + 9 * S), FVector2D(Box.Max.X - 12 * S, Box.Max.Y - 9 * S)), TEXT("Abandon mission"), 0, 13 * S,
			[&Game] { Game.LeaveJob(); });
		Y += 70 * S;
	}
	const int32 Columns = FMath::Clamp(static_cast<int32>((W + 16 * S) / (316 * S)), 1, FShipJob::kKinds);
	const float Gap = 16 * S, CW = (W - Gap * (Columns - 1)) / Columns, CH = 210 * S;
	for (int32 K = 0; K < FShipJob::kKinds; K++)
	{
		const FShipJob::EKind Kind = static_cast<FShipJob::EKind>(K);
		const FString Id = FShipJob::MissionId(Kind);
		const std::unique_ptr<ss::Mission> M = FShipJob::Make(Kind);
		const float CX = X + (K % Columns) * (CW + Gap), CY = Y + (K / Columns) * (CH + Gap);
		const FBox2D Card(FVector2D(CX, CY), FVector2D(CX + CW, CY + CH));
		const bool bLocked = !Session.Career.MissionUnlocked(Id);
		Fill(Card, Css(0xbfe3f7, 0.05f));
		Edge(Card, Css(0xbfe3f7, 0.09f));
		const float L = CX + 18 * S, In = CW - 36 * S;
		const float A = bLocked ? 0.5f : 1.f;
		float At = CY + 24 * S;
		Words(FString(BoatName(Utf(M->boat))).ToUpper(), L, At, 11 * S, Css(0x4fd8ff, A), -1, true);
		At += 24 * S;
		Words(Utf(M->title), L, At, 19 * S, Css(0xeef4f8, A), -1, true);
		At += 22 * S;
		Words(Utf(M->where), L, At, 12 * S, Css(0x8fa9bc, A));
		At = Paragraph(Utf(M->blurb), L, At + 12 * S, 13 * S, In, Css(0xeef4f8, 0.75f * A));
		const FShipCareer::FBest Best = Session.Career.Best(Id);
		const float Foot = Card.Max.Y - 26 * S;
		FString BestText = TEXT("Not flown yet");
		if (Best.Score >= 0)
		{
			BestText = FString::Printf(TEXT("Best %d/100 · "), Best.Score);
			for (int32 I = 0; I < 3; I++) BestText += I < Best.Stars ? TEXT("★") : TEXT("☆");
		}
		Words(BestText, L, Foot, 12 * S, Css(0xeef4f8, 0.6f));
		if (bLocked) Words(FString(TEXT("Locked: ")) + FShipCareer::MissionHow(Id), CX + CW - 18 * S, Foot, 12 * S, Css(0xeef4f8, 0.6f), 1);
		else
		{
			const float BW = Width(TEXT("Briefing  →"), 13 * S, true) + 28 * S;
			Button(FBox2D(FVector2D(CX + CW - 18 * S - BW, Foot - 16 * S), FVector2D(CX + CW - 18 * S, Foot + 16 * S)), TEXT("Briefing  →"), 1, 13 * S,
				[&Game, Kind] { Game.StartJob(Kind); });
		}
	}
	const float End = Y + ((FShipJob::kKinds + Columns - 1) / Columns) * (CH + Gap);
	Paragraph(TEXT("Missions use the sim's own physics: ropes stretch and part, fenders squeeze, a dead ship carries her way. The weather is set for each one."),
		X, End + 4 * S, 13 * S, FMath::Min(W, 760 * S), Css(0xeef4f8, 0.6f));
}

// --- Career and saved games ---------------------------------------------------------

void UShipMenu::DrawCareer(AShipGameMode& Game, float X, float Y, float W)
{
	FShipSession& Session = Game.Session;
	FShipCareer& Career = Session.Career;
	Words(FString::Printf(TEXT("★  %d stars from missions"), Career.Stars()), X, Y + 18 * S, 15 * S, kInk, -1, true);
	Segments(X + W, Y + 18 * S, {TEXT("Career"), TEXT("Free play (all boats)")}, Career.bFreePlay ? 1 : 0, [&Game](int32 I) {
		Game.Session.Career.SetFreePlay(I == 1);
		Game.KeepToEarnedBoat();
	});
	Y += 52 * S;

	// The fleet: yours, or what earns each boat.
	const int32 Count = static_cast<int32>(Session.Boats.size());
	const float Gap = 12 * S, CW = (W - Gap * (Count - 1)) / FMath::Max(1, Count), CH = 92 * S;
	for (int32 I = 0; I < Count; I++)
	{
		const ss::BoatDef& Def = *Session.Boats[I].Vessel->def;
		const FString Id = Utf(Def.id);
		const bool bOwn = Career.BoatUnlocked(Id);
		const float CX = X + I * (CW + Gap);
		const FBox2D Card(FVector2D(CX, Y), FVector2D(CX + CW, Y + CH));
		Fill(Card, Css(0xbfe3f7, bOwn ? 0.07f : 0.03f));
		Edge(Card, Css(0xbfe3f7, bOwn ? 0.14f : 0.06f));
		Words((bOwn ? FString() : FString(TEXT("Locked · "))) + Utf(Def.name), CX + 14 * S, Y + 20 * S, 14 * S, Css(0xeef4f8, bOwn ? 1.f : 0.6f), -1, true);
		Paragraph(bOwn ? Utf(Def.blurb) : FShipCareer::BoatHow(Id), CX + 14 * S, Y + 34 * S, 12 * S, CW - 28 * S, Css(0xeef4f8, bOwn ? 0.7f : 0.5f), false, 1.35f);
	}
	Y += CH + 14 * S;
	Y = Paragraph(TEXT("Start with the go-fast; each job you finish earns the next boat. Missions are on the Missions page."), X, Y, 13 * S, FMath::Min(W, 760 * S), Css(0xeef4f8, 0.6f));

	// Saved games.
	Y += 14 * S;
	Words(TEXT("SAVED GAMES"), X, Y + 8 * S, 12 * S, Css(0x4fd8ff), -1, true);
	Y += 24 * S;
	const bool bCanSave = !Session.Job.Mission;
	for (int32 Slot = 1; Slot <= FShipSaves::kSlots; Slot++)
	{
		const FShipSaves::FInfo Info = FShipSaves::Peek(Slot);
		const FBox2D Box(FVector2D(X, Y), FVector2D(X + FMath::Min(W, 760 * S), Y + 54 * S));
		Fill(Box, Css(0xbfe3f7, 0.05f));
		Edge(Box, Css(0xbfe3f7, 0.09f));
		Words(FString::Printf(TEXT("Slot %d"), Slot), X + 16 * S, Box.GetCenter().Y, 14 * S, kInk, -1, true);
		if (Info.bUsed)
		{
			Words(Info.Boat + TEXT(" · ") + Info.Where, X + 90 * S, Box.GetCenter().Y - 9 * S, 13 * S, kInk, -1, true);
			static const TCHAR* const Months[] = {TEXT("Jan"), TEXT("Feb"), TEXT("Mar"), TEXT("Apr"), TEXT("May"), TEXT("Jun"), TEXT("Jul"), TEXT("Aug"),
				TEXT("Sep"), TEXT("Oct"), TEXT("Nov"), TEXT("Dec")};
			const FDateTime Local = Info.SavedAt + (FDateTime::Now() - FDateTime::UtcNow());
			Words(FString::Printf(TEXT("%s %d, %02d:%02d"), Months[Local.GetMonth() - 1], Local.GetDay(), Local.GetHour(), Local.GetMinute()), X + 90 * S, Box.GetCenter().Y + 10 * S, 12 * S, Css(0xeef4f8, 0.55f));
		}
		else Words(TEXT("Empty"), X + 90 * S, Box.GetCenter().Y, 13 * S, Css(0xeef4f8, 0.55f));
		float BX = Box.Max.X - 14 * S;
		const auto Small = [&](const FString& Label, TFunction<void()> Do, bool bEnabled) {
			const float BW = Width(Label, 12 * S, false) + 20 * S;
			Button(FBox2D(FVector2D(BX - BW, Box.GetCenter().Y - 14 * S), FVector2D(BX, Box.GetCenter().Y + 14 * S)), Label, 0, 12 * S, MoveTemp(Do), bEnabled);
			BX -= BW + 8 * S;
		};
		if (Info.bUsed)
		{
			Small(TEXT("Delete"), [Slot] { FShipSaves::Delete(Slot); }, true);
			Small(TEXT("Load"), [&Game, Slot] { Game.LoadSlot(Slot); }, true);
		}
		Small(TEXT("Save here"), [&Game, Slot] { FShipSaves::Write(Slot, Game); }, bCanSave);
		Y += 62 * S;
	}
	Y = Paragraph(bCanSave ? TEXT("A save keeps every boat where she is, her engines, fuel, anchor and autopilot, the view and the waypoint. The weather isn't kept: it changes on its own.")
		: TEXT("You can't save in the middle of a mission."), X, Y + 4 * S, 13 * S, FMath::Min(W, 760 * S), Css(0xeef4f8, 0.6f));
	const FString Reset = bResetArmed ? TEXT("Click again to reset") : TEXT("Reset career");
	const float RW = Width(Reset, 12 * S, false) + 20 * S;
	Button(FBox2D(FVector2D(X, Y + 10 * S), FVector2D(X + RW, Y + 38 * S)), Reset, 0, 12 * S, [this, &Game] {
		if (!bResetArmed)
		{
			bResetArmed = true;
			return;
		}
		bResetArmed = false;
		Game.Session.Career.ResetProgress();
		Game.KeepToEarnedBoat();
	});
	Words(TEXT("clears mission scores and unlocks (saved games stay)."), X + RW + 10 * S, Y + 24 * S, 13 * S, Css(0xeef4f8, 0.6f));
}

// --- Weather --------------------------------------------------------------------------

void UShipMenu::DrawWeather(AShipGameMode& Game, float X, float Y, float W)
{
	FShipSession& Session = Game.Session;
	FShipWeatherPrefs& P = Game.WeatherPrefs;
	const ss::WxLocal& Here = Session.Here;

	// The weather where you are, and the forecast.
	const int32 Hours = static_cast<int32>(Session.Hour()), Minutes = static_cast<int32>((Session.Hour() - Hours) * 60);
	const FString Now = FString::Printf(TEXT("%02d:%02d · %s · Wind %.0f kt from %03d° · Visibility %s · %s"), Hours, Minutes, *Session.WeatherName(),
		Here.windSpeed / ss::kKnot, FMath::RoundToInt(Here.windFrom) % 360, *Utf(ss::WxVisibilityText(Here.visibility)), *Utf(ss::WxConditions(Here)));
	const FString Forecast = FString(TEXT("Forecast  ")) + (Session.bWxChanging ? Utf(Session.Wx.Forecast()) : FString(TEXT("Fixed weather: none.")));
	const TArray<FString> NowLines = Wrap(Now, 13 * S, W - 32 * S), FcLines = Wrap(Forecast, 13 * S, W - 32 * S);
	const float BoxH = (NowLines.Num() + FcLines.Num()) * 19 * S + 30 * S;
	const FBox2D Box(FVector2D(X, Y), FVector2D(X + W, Y + BoxH));
	Fill(Box, FLinearColor(0.19f, 0.52f, 1.f, 0.08f));
	Edge(Box, FLinearColor(0.19f, 0.52f, 1.f, 0.25f));
	float LY = Paragraph(Now, X + 16 * S, Y + 12 * S, 13 * S, W - 32 * S, kInk, false, 1.45f);
	Paragraph(Forecast, X + 16 * S, LY + 6 * S, 13 * S, W - 32 * S, Css(0xeef4f8, 0.75f), false, 1.45f);
	Y += BoxH + 10 * S;

	const auto Apply = [&Game] {
		const FShipWeatherPrefs& Q = Game.WeatherPrefs;
		Game.WeatherPrefs.Save();
		Game.Session.WxRate = Q.Clock;
		if (Game.Session.Job.Mission) return;  // a job holds its weather; this one comes after
		Game.Session.SetWeather(Q.bChanging ? Q.Story : -1, Q.bChanging ? Q.StartHour : -1);
	};
	Y = Row(X, Y, W, TEXT("Weather"), TEXT("Fixed: set it yourself with the sea-state keys (K , .)"), {TEXT("Changing"), TEXT("Fixed")}, P.bChanging ? 0 : 1,
		[&Game, Apply](int32 I) {
			Game.WeatherPrefs.bChanging = I == 0;
			Apply();
		});
	static const double Clocks[] = {0, 1, 10, 60};
	int32 Clock = 1;
	for (int32 I = 0; I < 4; I++)
		if (Clocks[I] == Session.WxRate) Clock = I;
	Y = Row(X, Y, W, TEXT("Clock"), TEXT("Day and night, and the weather, move on with it"), {TEXT("Stopped"), TEXT("Real time"), TEXT("10×"), TEXT("60×")}, Clock,
		[&Game](int32 I) {
			Game.WeatherPrefs.Clock = Clocks[I];
			Game.WeatherPrefs.Save();
			Game.Session.WxRate = Clocks[I];
		});
	static const double Starts[] = {6, 9.5, 15, 18.25, 22};
	int32 Start = -1;
	for (int32 I = 0; I < 5; I++)
		if (FMath::IsNearlyEqual(Starts[I], P.StartHour)) Start = I;
	Y = Row(X, Y, W, TEXT("Start at"), FString(), {TEXT("Dawn"), TEXT("Morning"), TEXT("Afternoon"), TEXT("Dusk"), TEXT("Night")}, Start,
		[&Game](int32 I) {
			Game.WeatherPrefs.StartHour = Starts[I];
			Game.WeatherPrefs.Save();
		});
	// How your boat is loaded: cargo, fuel and stores (ballast water with none).
	// Her draught, G, windage and how she rolls follow.
	const ss::Vessel& Own = Session.Current();
	static const double Loads[] = {1, 0.5, 0};
	int32 Loaded = -1;
	for (int32 I = 0; I < 3; I++)
		if (FMath::IsNearlyEqual(Loads[I], Own.load)) Loaded = I;
	Y = Row(X, Y, W, TEXT("Loading"), FString::Printf(TEXT("Draught %.1f m, %.0f t. She is loaded where she lies, and stops"), Own.draft, Own.mass / 1000),
		{TEXT("Full"), TEXT("Half"), TEXT("Ballast")}, Loaded,
		[&Game](int32 I) {
			if (!Game.Session.SetLoad(Loads[I])) Game.Say(TEXT("Not during a job"));
		});

	// The stories.
	Y += 16 * S;
	const int32 Columns = FMath::Max(1, static_cast<int32>((W + 12 * S) / (300 * S)));
	const float Gap = 12 * S, CW = (W - Gap * (Columns - 1)) / Columns;
	float CH = 0;
	for (int32 I = 0; I < ss::kStoryCount; I++)
		CH = FMath::Max(CH, 46 * S + Wrap(Utf(ss::StoryAt(I).blurb), 12 * S, CW - 28 * S).Num() * 12 * S * 1.35f);
	for (int32 I = 0; I < ss::kStoryCount; I++)
	{
		const ss::Story& Story = ss::StoryAt(I);
		const float CX = X + (I % Columns) * (CW + Gap), CY = Y + (I / Columns) * (CH + Gap);
		const FBox2D Card(FVector2D(CX, CY), FVector2D(CX + CW, CY + CH));
		const bool bOn = I == P.Story, bOver = Card.IsInside(Pointer);
		const float A = P.bChanging ? 1.f : 0.4f;
		Fill(Card, bOn ? Css(0x4fd8ff, 0.1f * A) : Css(0xbfe3f7, (bOver ? 0.08f : 0.05f) * A));
		Edge(Card, bOn ? Css(0x4fd8ff, A) : Css(0xbfe3f7, 0.09f * A), bOn ? 2 * S : 1);
		Words(Utf(Story.label), CX + 14 * S, CY + 20 * S, 15 * S, Css(0xeef4f8, A), -1, true);
		Paragraph(Utf(Story.blurb), CX + 14 * S, CY + 32 * S, 12 * S, CW - 28 * S, Css(0xeef4f8, 0.75f * A), false, 1.35f);
		if (P.bChanging)
			Buttons.Add({Card, [&Game, I] {
				Game.WeatherPrefs.Story = I;
				Game.WeatherPrefs.Save();
			}});
	}
	Y += ((ss::kStoryCount + Columns - 1) / Columns) * (CH + Gap) + 6 * S;
	const float BW = Width(TEXT("Start this weather"), 14 * S, true) + 40 * S;
	Button(FBox2D(FVector2D(X, Y), FVector2D(X + BW, Y + 36 * S)), TEXT("Start this weather"), 1, 14 * S, [&Game, Apply] {
		Game.WeatherPrefs.bChanging = true;
		Apply();
		if (Game.Session.Job.Mission) Game.Say(TEXT("The job sets the weather: this one starts after it"));
	});
	Y += 50 * S;
	Paragraph(TEXT("Fog and heavy rain bring the visibility down to a few hundred metres: the radar shows ships and squalls you cannot see, and the traffic slows down and sounds fog signals (Rules 6, 19, 35). Sound your own with Space: one prolonged blast every two minutes."),
		X, Y, 13 * S, W, Css(0xeef4f8, 0.6f));
}

// --- Graphics -------------------------------------------------------------------------

void UShipMenu::DrawGraphics(AShipGameMode& Game, float X, float Y, float W)
{
	FShipSettings& G = Game.Settings;
	const auto Changed = [&Game] {
		Game.Settings.Preset = Game.Settings.Match();
		Game.Settings.Apply(Game);
		Game.Settings.Save();
	};
	// Two rows more than the page holds at full height: each a little shorter.
	TGuardValue<float> Short(RowTrim, 9.f);
	TArray<FString> Labels;
	for (const FString& P : FShipSettings::Presets()) Labels.Add(Capital(P));
	Y = Row(X, Y, W, TEXT("Quality"), FString(), Labels, FShipSettings::Presets().IndexOfByKey(G.Preset), [&Game](int32 I) {
		Game.Settings.SetPreset(FShipSettings::Presets()[I]);
		Game.Settings.Apply(Game);
		Game.Settings.Save();
	});
	Y = Row(X, Y, W, TEXT("Lighting"), TEXT("Realistic adds bounced light: slower"), {TEXT("Standard"), TEXT("Sharp shadows"), TEXT("Realistic")},
		FShipSettings::LightingLevels().IndexOfByKey(G.Lighting), [&Game, Changed](int32 I) {
			Game.Settings.Lighting = FShipSettings::LightingLevels()[I];
			Changed();
		});
	Labels.Reset();
	for (const FString& Wl : FShipSettings::WaterLevels()) Labels.Add(Capital(Wl));
	Y = Row(X, Y, W, TEXT("Water"), TEXT("High and Ultra are for a strong graphics card"), Labels, FShipSettings::WaterLevels().IndexOfByKey(G.Water), [&Game, Changed](int32 I) {
		Game.Settings.Water = FShipSettings::WaterLevels()[I];
		Changed();
	});
	Labels.Reset();
	for (const int32 Km : FShipSettings::DrawKms()) Labels.Add(FString::Printf(TEXT("%d km"), Km));
	Y = Row(X, Y, W, TEXT("Draw distance"), FString(), Labels, FShipSettings::DrawKms().IndexOfByKey(G.DrawKm), [&Game, Changed](int32 I) {
		Game.Settings.DrawKm = FShipSettings::DrawKms()[I];
		Changed();
	});
	Labels.Reset();
	for (const FString& R : FShipSettings::Resolutions()) Labels.Add(R == TEXT("auto") ? FString(TEXT("Auto")) : R + TEXT("%"));
	Y = Row(X, Y, W, TEXT("Resolution"), FString(), Labels, FShipSettings::Resolutions().IndexOfByKey(G.Resolution), [&Game, Changed](int32 I) {
		Game.Settings.Resolution = FShipSettings::Resolutions()[I];
		Changed();
	});
	Labels.Reset();
	for (const FString& Sh : FShipSettings::ShadowLevels()) Labels.Add(Capital(Sh));
	Y = Row(X, Y, W, TEXT("Shadows"), FString(), Labels, FShipSettings::ShadowLevels().IndexOfByKey(G.Shadows), [&Game, Changed](int32 I) {
		Game.Settings.Shadows = FShipSettings::ShadowLevels()[I];
		Changed();
	});
	Labels.Reset();
	for (const FString& T : FShipSettings::TreeLevels()) Labels.Add(T == TEXT("near") ? FString(TEXT("Near (300 m)")) : T == TEXT("far") ? FString(TEXT("Far (1.5 km)")) : FString(TEXT("All")));
	Y = Row(X, Y, W, TEXT("Tree shadows and sway"), TEXT("How far off trees cast shadows and move in the wind"), Labels, FShipSettings::TreeLevels().IndexOfByKey(G.Trees), [&Game, Changed](int32 I) {
		Game.Settings.Trees = FShipSettings::TreeLevels()[I];
		Changed();
	});
	Labels.Reset();
	for (int32 I = 0; I < ss::kDensityCount; I++) Labels.Add(Capital(UTF8_TO_TCHAR(ss::kDensityNames[I])));
	Y = Row(X, Y, W, TEXT("AI traffic"), TEXT("Ships and boats keeping the Rules of the Road"), Labels, Game.Session.Density,
		[&Game](int32 I) { Game.Session.SetDensity(I); });
	const int32 Volume = Game.SoundActor ? FMath::RoundToInt(Game.SoundActor->GetVolume() * 4) : 3;
	Y = Row(X, Y, W, TEXT("Sound"), TEXT("Engines, water, wind and the VHF"), {TEXT("Off"), TEXT("25%"), TEXT("50%"), TEXT("75%"), TEXT("100%")}, Volume,
		[&Game](int32 I) {
			if (Game.SoundActor) Game.SoundActor->SetVolume(I / 4.0);
		});
	struct FToggle { const TCHAR* Name; const TCHAR* Note; bool FShipSettings::* Field; };
	const FToggle Toggles[] = {
		{TEXT("Boat wake simulation"), TEXT("Waves your boat makes, simulated round it"), &FShipSettings::bWakeSim},
		{TEXT("Bow waves"), TEXT("Water piling up along the hull"), &FShipSettings::bBowWaves},
		{TEXT("Spray"), TEXT("Spray thrown off the bow and wake"), &FShipSettings::bSpray},
		{TEXT("See-through water"), TEXT("Hulls seen under the surface in clear water"), &FShipSettings::bUnderwater},
		{TEXT("Buildings"), TEXT(""), &FShipSettings::bBuildings},
		{TEXT("Minimap"), TEXT(""), &FShipSettings::bMinimap},
	};
	for (const FToggle& T : Toggles)
	{
		bool FShipSettings::* Field = T.Field;
		Y = Row(X, Y, W, T.Name, T.Note, {TEXT("On"), TEXT("Off")}, G.*Field ? 0 : 1, [&Game, Field, Changed](int32 I) {
			Game.Settings.*Field = I == 0;
			Changed();
		});
	}
	Paragraph(TEXT("Draw distance and resolution make the biggest difference on a laptop. Auto resolution draws 70% of the pixels and upscales."),
		X, Y + 14 * S, 13 * S, W, Css(0xeef4f8, 0.6f));
}

// --- Controls -------------------------------------------------------------------------

void UShipMenu::DrawControls(AShipGameMode& Game, float X, float Y, float W)
{
	(void)Game;
	struct FKeyRow { const TCHAR* Keys; const TCHAR* Does; const TCHAR* Pad; };
	static const FKeyRow Rows[] = {
		{TEXT("W / S"), TEXT("Throttle up / down (ships: one telegraph order)"), TEXT("triggers, d-pad up / down")},
		{TEXT("A / D"), TEXT("Steer port / starboard (takes over from the autopilot)"), TEXT("left stick")},
		{TEXT("X"), TEXT("Centre the wheel"), TEXT("")},
		{TEXT("Z"), TEXT("All stop"), TEXT("B")},
		{TEXT("Q / E"), TEXT("Bow thruster port / starboard (hold)"), TEXT("LB / RB")},
		{TEXT("T"), TEXT("Autopilot: off → heading → waypoint"), TEXT("X")},
		{TEXT("[ / ]"), TEXT("Autopilot course −1° / +1°"), TEXT("d-pad left / right")},
		{TEXT("G · I · R"), TEXT("Let go / weigh anchor · engines · right the boat"), TEXT("")},
		{TEXT("L"), TEXT("Your navigation lights; on a job, the lines ashore or the towline"), TEXT("left-stick click (lines)")},
		{TEXT("B · C · ; '"), TEXT("Bridge console · radar or chart · range"), TEXT("")},
		{TEXT("1 – 5"), TEXT("Tug · tanker · container ship · go-fast · superyacht (those you have earned); 5 again: your other yacht"), TEXT("")},
		{TEXT("V"), TEXT("Chase / helm / top / Ocean Drive. F enters the car, Tab returns"), TEXT("Y")},
		{TEXT("Tab"), TEXT("Leave the helm and walk the decks; near a helm, take her"), TEXT("right-stick click")},
		{TEXT("On foot"), TEXT("W A S D walk · Shift run · Space jump · mouse look"), TEXT("left stick · RT · A · right stick")},
		{TEXT("P"), TEXT("Jobs: a briefing (arrows for the others); again to leave one"), TEXT("Start")},
		{TEXT("Enter"), TEXT("Briefing or result: take the helm, or try again"), TEXT("A")},
		{TEXT("Space · 6 7 8 9"), TEXT("Horn (hold) · one, two, three short blasts, one prolonged"), TEXT("A")},
		{TEXT("- = 0 F · J"), TEXT("VHF channel down / up, channel 16, dual watch · sound volume"), TEXT("")},
		{TEXT("Y · U · O"), TEXT("Weather story · weather clock · time of day"), TEXT("")},
		{TEXT(", . · K · N"), TEXT("Wind down / up · sea state · traffic"), TEXT("")},
		{TEXT("M · Shift M · H"), TEXT("Map · the small chart's range · key help"), TEXT("Back (View)")},
		{TEXT("Esc"), TEXT("Pause menu"), TEXT("")},
		{TEXT("Drag · scroll"), TEXT("Look round · zoom"), TEXT("right stick")},
	};
	const float Step = 28 * S, KeyW = 170 * S, PadW = 230 * S;
	Words(TEXT("KEY"), X, Y + 10 * S, 11 * S, Css(0x4fd8ff), -1, true);
	Words(TEXT("GAMEPAD"), X + W - PadW, Y + 10 * S, 11 * S, Css(0x4fd8ff), -1, true);
	Y += 24 * S;
	for (const FKeyRow& R : Rows)
	{
		const float Mid = Y + Step / 2;
		const float KW = Width(R.Keys, 12 * S, true) + 14 * S;
		Fill(FBox2D(FVector2D(X, Mid - 11 * S), FVector2D(X + KW, Mid + 11 * S)), Css(0xbfe3f7, 0.1f));
		Words(R.Keys, X + 7 * S, Mid, 12 * S, kInk, -1, true);
		Words(R.Does, X + KeyW, Mid, 13 * S, kInk);
		Words(R.Pad, X + W - PadW, Mid, 13 * S, Css(0xeef4f8, 0.6f));
		Hud->DrawRect(Css(0xbfe3f7, 0.07f), X, Y + Step, W, 1);
		Y += Step;
	}
	Paragraph(TEXT("Gamepads use the standard layout: the left stick steers, the triggers are the throttle, A the horn, B all stop, X the autopilot, Y the camera, the bumpers the thruster, the d-pad the course and throttle, Start the jobs, Back the map."),
		X, Y + 14 * S, 13 * S, FMath::Min(W, 860 * S), Css(0xeef4f8, 0.6f));
}
