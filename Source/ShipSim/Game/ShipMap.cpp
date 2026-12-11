#include "ShipMap.h"

#include "ShipConsole.h"
#include "ShipData.h"
#include "ShipGameMode.h"
#include "ShipStyle.h"

#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Engine/Texture2D.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "Rendering/SlateRenderer.h"

namespace
{
	[[maybe_unused]] FLinearColor Css(uint32 Hex, float Alpha = 1)
	{
		FLinearColor C = FLinearColor::FromSRGBColor(FColor((Hex >> 16) & 255, (Hex >> 8) & 255, Hex & 255));
		C.A = Alpha;
		return C;
	}
	FLinearColor Css(const ss::Colour& C)
	{
		FLinearColor Out = FLinearColor::FromSRGBColor(FColor(FMath::RoundToInt(C.r * 255), FMath::RoundToInt(C.g * 255), FMath::RoundToInt(C.b * 255)));
		Out.A = C.a;
		return Out;
	}
	FString Text(const std::string& S) { return UTF8_TO_TCHAR(S.c_str()); }

	// The page's layout, in the browser's CSS pixels (ui.css: .menu-top, the map page's margins).
	constexpr float kTopBar = 63, kMarginX = 28, kMarginTop = 16, kMarginBottom = 24;
	// Most pixels painted for the chart: it is drawn on the CPU.
	constexpr double kMostPixels = 2.2e6;
}

// --- Words and boxes --------------------------------------------------------------

// The bridge fonts (ShipStyle), but chart convention keeps water names in italics,
// and only Roboto has them.
static FSlateFontInfo MapFont(const UFont* Roboto, const FString& S, float Px, bool bBold, bool bItalic)
{
	if (bItalic && Roboto) return FSlateFontInfo(Roboto, FMath::Max(1.f, Px * 0.75f), FName(bBold ? TEXT("BoldItalic") : TEXT("Italic")));
	return ShipStyle::Font(ShipStyle::Pick(S, bBold), Px);
}

float UShipMap::Width(const FString& S, float Px, bool bBold) const
{
	return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(S, MapFont(Roboto, S, Px, bBold, false)).X;
}

void UShipMap::Words(const FString& S, float X, float Y, float Px, const FLinearColor& Colour, int32 Align, bool bBold, bool bItalic, bool bOutline)
{
	if (Px < 2 || S.IsEmpty()) return;
	FSlateFontInfo Info = MapFont(Roboto, S, Px, bBold, bItalic);
	if (bOutline)
	{
		Info.OutlineSettings.OutlineSize = FMath::Max(1, FMath::RoundToInt(Px * 0.12f));
		Info.OutlineSettings.OutlineColor = FLinearColor(0, 0, 0, 0.55f);
	}
	const FVector2D Extent(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(S, Info));
	const FVector2D At(X - (Align < 0 ? 0 : Align == 0 ? Extent.X / 2 : Extent.X), Y - Extent.Y / 2);
	FCanvasTextItem Item(FVector2D(FMath::RoundToDouble(At.X), FMath::RoundToDouble(At.Y)), FText::FromString(S), Info, Colour);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
}

void UShipMap::Fill(AHUD& Hud, const FBox2D& Box, const FLinearColor& Colour)
{
	Hud.DrawRect(Colour, Box.Min.X, Box.Min.Y, Box.GetSize().X, Box.GetSize().Y);
}

void UShipMap::Edge(AHUD& Hud, const FBox2D& B, const FLinearColor& Colour)
{
	const FVector2D S = B.GetSize();
	Hud.DrawRect(Colour, B.Min.X, B.Min.Y, S.X, 1);
	Hud.DrawRect(Colour, B.Min.X, B.Max.Y - 1, S.X, 1);
	Hud.DrawRect(Colour, B.Min.X, B.Min.Y, 1, S.Y);
	Hud.DrawRect(Colour, B.Max.X - 1, B.Min.Y, 1, S.Y);
}

std::vector<ss::MapBoat> UShipMap::Boats(AShipGameMode& Game) const
{
	std::vector<ss::MapBoat> Out;
	for (const FSimBoat& Boat : Game.Session.Boats)
		Out.push_back({Boat.Vessel->pos.x, Boat.Vessel->pos.z, Boat.Vessel->Heading(), Boat.Vessel->def->name});
	return Out;
}

// --- Drawing ----------------------------------------------------------------------

void UShipMap::Draw(AHUD& Hud, UCanvas* InCanvas, AShipGameMode& Game)
{
	Canvas = InCanvas;
	if (!Roboto) Roboto = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
	const float S = Canvas->SizeY / 900.f;  // screen pixels to a CSS pixel, as the HUD's
	const float SW = Canvas->SizeX, SH = Canvas->SizeY;
	FShipSession& Session = Game.Session;
	const ss::World& World = ShipData::World();

	// The pause menu (ShipMenu) has drawn the page and its bar.
	Buttons.Reset();

	// The chart, painted again only when it changes (the game stands still).
	Area = FBox2D(FVector2D(kMarginX * S, (kTopBar + kMarginTop) * S), FVector2D(SW - kMarginX * S, SH - kMarginBottom * S));
	K = S;
	const FVector2D Size = Area.GetSize() / K;
	if (Size.X != Map.w || Size.Y != Map.h)
	{
		Map.Resize(Size.X, Size.Y);
		bDirty = true;
	}
	if (!Map.fitted) Map.Fit(World);
	const std::vector<ss::MapBoat> MyBoats = Boats(Game);
	if (bDirty)
	{
		bDirty = false;
		const double T0 = FPlatformTime::Seconds();
		const double Density = FMath::Min<double>(K, FMath::Sqrt(kMostPixels / (Map.w * Map.h)));
		Picture.Begin(Map.w, Map.h, Density);
		Map.Draw(Picture, World, ShipScopeView(Game), Session.WaypointOrNull(), MyBoats, Session.Active);
		if (!Texture || Texture->GetSizeX() != Picture.pw || Texture->GetSizeY() != Picture.ph)
		{
			Texture = UTexture2D::CreateTransient(Picture.pw, Picture.ph, PF_B8G8R8A8);
			Texture->SRGB = true;
			Texture->Filter = TF_Bilinear;
			Texture->NeverStream = true;
			Texture->UpdateResource();
		}
		const int32 Bytes = Picture.pw * Picture.ph * 4;
		uint8* Copy = static_cast<uint8*>(FMemory::Malloc(Bytes));
		FMemory::Memcpy(Copy, Picture.bgra.data(), Bytes);
		Texture->UpdateTextureRegions(0, 1, new FUpdateTextureRegion2D(0, 0, 0, 0, Picture.pw, Picture.ph), Picture.pw * 4, 4, Copy,
			[](uint8* Done, const FUpdateTextureRegion2D* Region) {
				FMemory::Free(Done);
				delete Region;
			});
		PaintSum += FPlatformTime::Seconds() - T0;
		Paints++;
	}
	if (Texture)
		Hud.DrawTexture(Texture, Area.Min.X, Area.Min.Y, Area.GetSize().X, Area.GetSize().Y, 0, 0, 1, 1, FLinearColor::White, BLEND_Opaque);
	for (const ss::Label& L : Picture.labels)
		Words(Text(L.text), Area.Min.X + L.x * K, Area.Min.Y + L.y * K, L.size * K, Css(L.colour), L.align, L.bold, L.italic, L.outline);
	Edge(Hud, Area, ShipStyle::Hex(0xc4e9ff, 0.18f));

	// Tools, top left.
	float X = Area.Min.X + 12 * S;
	const float Y = Area.Min.Y + 12 * S;
	const TPair<const TCHAR*, const TCHAR*> Tools[] = {
		{TEXT("+"), TEXT("ZoomIn")}, {TEXT("−"), TEXT("ZoomOut")}, {TEXT("Centre on boat"), TEXT("Centre")},
		{TEXT("Whole map"), TEXT("Fit")}, {TEXT("Clear waypoint"), TEXT("Clear")},
	};
	for (const auto& T : Tools)
	{
		const float W = Width(T.Key, 12 * S, true) + 20 * S;
		const FBox2D Box(FVector2D(X, Y), FVector2D(X + W, Y + 27 * S));
		ShipStyle::FPanelLook Look = ShipStyle::Glass(S);
		Look.Radius = 7 * S;
		if (Pressed == T.Value) Look.Rim = Look.RimLow = ShipStyle::Accent;
		ShipStyle::Panel(Canvas, Box.Min.X, Box.Min.Y, W, Box.GetSize().Y, Look);
		Words(T.Key, Box.GetCenter().X, Box.GetCenter().Y, 12.5f * S, Pressed == T.Value ? ShipStyle::Accent : ShipStyle::Ink, 0, true);
		Buttons.Add({Box, T.Value});
		X += W + 6 * S;
	}

	// The readout, top right: monospaced, key words in the bridge cyan.
	const std::vector<ss::Row> Rows = Map.Info(World, MyBoats, Session.Active, Session.WaypointOrNull());
	const float Px = 12 * S, Step = 19.2f * S;
	const auto MonoWidth = [Px](const FString& Part) { return ShipStyle::Measure(Part, ShipStyle::EFace::Mono, Px).X; };
	float Wide = 0;
	for (const ss::Row& Row : Rows)
	{
		FString All;
		for (const ss::Span& Span : Row) All += Text(Span.text);
		Wide = FMath::Max(Wide, MonoWidth(All));
	}
	const FBox2D Info(FVector2D(Area.Max.X - 12 * S - Wide - 28 * S, Area.Min.Y + 12 * S),
		FVector2D(Area.Max.X - 12 * S, Area.Min.Y + 12 * S + Rows.size() * Step + 20 * S));
	ShipStyle::Panel(Canvas, Info.Min.X, Info.Min.Y, Info.GetSize().X, Info.GetSize().Y, ShipStyle::Glass(S));
	float RowY = Info.Min.Y + 10 * S + Step / 2;
	for (const ss::Row& Row : Rows)
	{
		float At = Info.Min.X + 14 * S;
		for (const ss::Span& Span : Row)
		{
			const FString Part = Text(Span.text);
			const bool bKey = Span.ink == ss::Ink::Key;
			ShipStyle::TextMid(Canvas, Part, At, RowY, ShipStyle::EFace::Mono, Px,
				bKey ? ShipStyle::Accent : Span.ink == ss::Ink::Dim ? ShipStyle::Dim : ShipStyle::Ink, -1, false);
			At += MonoWidth(Part);
		}
		RowY += Step;
	}

	Words(TEXT("Drag a boat to move it · drag the handle on your bow to turn it · click to set a waypoint · drag to pan · scroll to zoom"),
		Area.Max.X - 12 * S, Area.Max.Y - 12 * S - 7 * S, 12.5f * S, ShipStyle::Dim, 1, false, false, true);
	Canvas = nullptr;
}

// --- The mouse ---------------------------------------------------------------------

void UShipMap::Tool(AShipGameMode& Game, const FName& Name)
{
	FShipSession& Session = Game.Session;
	if (Name == TEXT("ZoomIn")) Map.ZoomBy(2);
	else if (Name == TEXT("ZoomOut")) Map.ZoomBy(0.5);
	else if (Name == TEXT("Centre")) Map.Centre(Session.Current().pos.x, Session.Current().pos.z);
	else if (Name == TEXT("Fit")) Map.Fit(ShipData::World());
	else if (Name == TEXT("Clear")) Apply(Game, {ss::BigMap::Action::ClearWaypoint});
	bDirty = true;
}

void UShipMap::Apply(AShipGameMode& Game, const ss::BigMap::Action& Do)
{
	FShipSession& Session = Game.Session;
	if (Do.kind == ss::BigMap::Action::SetWaypoint)
	{
		Session.bWaypoint = true;
		Session.Waypoint = {Do.x, Do.z};
	}
	else if (Do.kind == ss::BigMap::Action::ClearWaypoint) Session.bWaypoint = false;
	else if (Do.kind == ss::BigMap::Action::MoveBoat) Game.MoveBoat(Do.boat, Do.x, Do.z, Do.heading);
	bDirty = true;
}

void UShipMap::Mouse(AShipGameMode& Game, APlayerController* PC)
{
	float MX = -1, MY = -1;
	if (!PC->GetMousePosition(MX, MY)) return;
	const FVector2D Point(MX, MY);
	const FVector2D At = ToMap(Point);
	const bool bOver = Area.IsInside(Point);
	const std::vector<ss::MapBoat> MyBoats = Boats(Game);
	FShipSession& Session = Game.Session;

	if (PC->WasInputKeyJustPressed(EKeys::LeftMouseButton))
	{
		Pressed = NAME_None;
		for (const FButton& B : Buttons)
			if (B.Box.IsInside(Point)) Pressed = B.Name;
		bOwnsButton = Pressed.IsNone() && bOver;
		if (bOwnsButton) Map.Down(At.X, At.Y, MyBoats, Session.Active);
	}
	else if (PC->IsInputKeyDown(EKeys::LeftMouseButton))
	{
		if (bOwnsButton && (At.X != Map.hx || At.Y != Map.hy))
		{
			Map.Move(At.X, At.Y);
			bDirty = true;
		}
	}
	else
	{
		if (bOwnsButton) Apply(Game, Map.Up(MyBoats, Session.WaypointOrNull()));
		else if (!Pressed.IsNone())
		{
			for (const FButton& B : Buttons)
				if (B.Name == Pressed && B.Box.IsInside(Point)) Tool(Game, Pressed);
		}
		bOwnsButton = false;
		Pressed = NAME_None;
		if (bOver) Map.Hover(At.X, At.Y);
		else Map.Leave();
	}
	// The wheel zooms about the pointer.
	for (const double Notch : {-100.0, 100.0})
		if (bOver && PC->WasInputKeyJustPressed(Notch < 0 ? EKeys::MouseScrollUp : EKeys::MouseScrollDown))
		{
			Map.Wheel(Notch, At.X, At.Y);
			bDirty = true;
		}
	// The keyboard's + and - zoom too.
	if (PC->WasInputKeyJustPressed(EKeys::Equals) || PC->WasInputKeyJustPressed(EKeys::Add)) Tool(Game, TEXT("ZoomIn"));
	if (PC->WasInputKeyJustPressed(EKeys::Hyphen) || PC->WasInputKeyJustPressed(EKeys::Subtract)) Tool(Game, TEXT("ZoomOut"));
}

void UShipMap::TestMove(AShipGameMode& Game, double U, double V)
{
	const std::vector<ss::MapBoat> MyBoats = Boats(Game);
	const ss::MapBoat& Me = MyBoats[Game.Session.Active];
	const ss::P2 From = Map.view.ToScreen(Me.x, Me.z);
	Map.Down(From.x, From.y, MyBoats, Game.Session.Active);
	Map.Move(U * Map.w, V * Map.h);
	Apply(Game, Map.Up(MyBoats, Game.Session.WaypointOrNull()));
}

void UShipMap::TestClick(AShipGameMode& Game, double U, double V)
{
	const std::vector<ss::MapBoat> MyBoats = Boats(Game);
	Map.Down(U * Map.w, V * Map.h, MyBoats, Game.Session.Active);
	Apply(Game, Map.Up(MyBoats, Game.Session.WaypointOrNull()));
	Map.Hover(U * Map.w, V * Map.h);
}
