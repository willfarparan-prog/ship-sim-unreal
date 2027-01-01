#include "ShipConsole.h"

#include "ShipData.h"
#include "ShipGameMode.h"
#include "ShipStyle.h"
#include "SoundSim.h"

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
	// The browser's colours (bridge.css), given as written there.
	FLinearColor Css(uint32 Hex, float Alpha = 1)
	{
		FLinearColor C = FLinearColor::FromSRGBColor(FColor((Hex >> 16) & 255, (Hex >> 8) & 255, Hex & 255));
		C.A = Alpha;
		return C;
	}

	constexpr float kConsoleW = 1210, kConsoleH = 276;

	FString Text(const std::string& S) { return UTF8_TO_TCHAR(S.c_str()); }
	FString Pad3(double Degrees) { return FString::Printf(TEXT("%03d"), FMath::RoundToInt(ss::Wrap360(Degrees)) % 360); }

	// The shared bridge fonts (ShipStyle): readings in the fixed-width face.
	FSlateFontInfo FontFor(const FString& S, float Pixels, bool bBold)
	{
		return ShipStyle::Font(ShipStyle::Pick(S, bBold), Pixels);
	}
}

ss::ScopeView ShipScopeView(AShipGameMode& Game)
{
	FShipSession& Session = Game.Session;
	const ss::Vessel& Own = Session.Current();
	ss::ScopeView Out;
	Out.x = Own.pos.x;
	Out.z = Own.pos.z;
	Out.heading = Own.Heading();
	Out.vx = Own.vel.x;
	Out.vz = Own.vel.z;
	Out.world = &ShipData::World();
	for (int32 I = 0; I < static_cast<int32>(Session.Boats.size()); I++)
	{
		const ss::Vessel& V = *Session.Boats[I].Vessel;
		if (I != Session.Active) Out.ships.push_back({V.pos.x, V.pos.z, V.vel.x, V.vel.z, V.Heading(), V.def->L, V.def->B, false});
	}
	for (const auto& Ship : Session.Traffic.ships)
		Out.ships.push_back({Ship->x, Ship->z, Ship->vx, Ship->vz, Ship->heading, Ship->T->L, Ship->T->B, true});
	if (Session.bWxChanging)
		for (const ss::WxCell& Cell : Session.Wx.cells) Out.rain.push_back({Cell.x, Cell.z, Cell.r, Cell.rain * Cell.I});
	Out.sigHeight = Session.Sea.SignificantHeight();
	Out.anchor = Own.systems.anchor;
	if (Session.Job.Mission)
		for (const ss::Mark& Mark : Session.Job.Mission->marks) Out.marks.push_back({Mark.x, Mark.z, Mark.heading, Mark.length, Mark.r});
	return Out;
}

// --- Painting the pictures ----------------------------------------------------

void UShipConsole::Upload(int32 Index)
{
	const ss::Picture& P = Pictures[Index];
	if (Textures.Num() < PictureCount) Textures.SetNum(PictureCount);
	TObjectPtr<UTexture2D>& Texture = Textures[Index];
	if (!Texture || Texture->GetSizeX() != P.pw || Texture->GetSizeY() != P.ph)
	{
		Texture = UTexture2D::CreateTransient(P.pw, P.ph, PF_B8G8R8A8);
		Texture->SRGB = true;
		Texture->Filter = TF_Bilinear;
		Texture->NeverStream = true;
		Texture->UpdateResource();
	}
	const int32 Bytes = P.pw * P.ph * 4;
	uint8* Data = static_cast<uint8*>(FMemory::Malloc(Bytes));
	FMemory::Memcpy(Data, P.bgra.data(), Bytes);
	Texture->UpdateTextureRegions(0, 1, new FUpdateTextureRegion2D(0, 0, 0, 0, P.pw, P.ph), P.pw * 4, 4, Data,
		[](uint8* Done, const FUpdateTextureRegion2D* Region) {
			FMemory::Free(Done);
			delete Region;
		});
}

void UShipConsole::Paint(AShipGameMode& Game, bool bScope, bool bDials)
{
	FShipSession& Session = Game.Session;
	const ss::Vessel& V = Session.Current();
	const ss::Systems& Sys = V.systems;
	const ss::SystemsDef& Cfg = *Sys.cfg;
	// Past this many pixels to a unit the pictures are stretched instead:
	// painting them at a Retina screen's full size costs the fanless laptop.
	const double Fine = FMath::Min(K, 1.6f);
	const auto Sheet = [this, Fine](int32 Index, double W, double H) -> ss::Picture& {
		Pictures[Index].Begin(W, H, Fine);
		return Pictures[Index];
	};

	if (bScope)
	{
		const ss::ScopeView Seen = ShipScopeView(Game);
		ss::Picture& Radar = Sheet(Scope, ss::kScopeSize, ss::kScopeSize);
		if (Game.Bridge.chart) ss::DrawChartView(Radar, Seen, Game.Bridge.range, Game.Session.WaypointOrNull());
		else ss::DrawRadar(Radar, Seen, Game.Bridge.range, Game.Bridge.sweep, Random);
		Upload(Scope);
	}
	if (!bDials) return;

	if (Cfg.telegraph)
	{
		ss::DrawTelegraph(Sheet(Telegraph, 118, 118), Sys.order, V.engine);
		Upload(Telegraph);
	}
	const int32 Count = FMath::Min(3, static_cast<int32>(Sys.engines.size()));
	const double Size = Count > 2 ? 50 : Count > 1 || Cfg.telegraph ? 74 : 92;
	for (int32 I = 0; I < Count; I++)
	{
		const std::string Label = Sys.engines.size() > 1 ? Sys.engines[I].name + " RPM" : "RPM";
		const double Sign = Cfg.telegraph && V.engine < 0 ? -1 : 1;
		ss::DrawRpm(Sheet(RpmA + I, Size, Size), Size, Sys.engines[I].rpm * Sign, Cfg.maxRpm, Label, Cfg.telegraph);
		Upload(RpmA + I);
	}
	ss::DrawSteering(Sheet(Steering, 160, 70), Cfg.control, V.steer, V.steerCmd, V.engine, V.def->physics.maxSteer);
	ss::DrawCompass(Sheet(Compass, 140, 140), V.Heading(), V.sog > 0.3, V.cog, Sys.ap.mode != ss::ApMode::Off, Sys.ap.course);
	ss::DrawRot(Sheet(Rot, 140, 30), Sys.rot, V.def->L);
	ss::DrawDepth(Sheet(Depth, 176, 40), Game.Bridge.depthTrace, Sys.underKeel, V.def->L);
	ss::DrawWind(Sheet(Wind, 176, 58), V.windRel.x, V.windRel.z, Session.Sea.windSpeed, Session.Sea.windFrom);
	for (const int32 I : {Steering, Compass, Rot, Depth, Wind}) Upload(I);
}

// --- Laying it out --------------------------------------------------------------

void UShipConsole::Box(float X, float Y, float W, float H, const FLinearColor& Colour)
{
	Hud->DrawRect(Colour, Origin.X + X * K, Origin.Y + Y * K, W * K, H * K);
}

void UShipConsole::Edge(float X, float Y, float W, float H, const FLinearColor& Colour)
{
	Box(X, Y, W, 1, Colour);
	Box(X, Y + H - 1, W, 1, Colour);
	Box(X, Y, 1, H, Colour);
	Box(X + W - 1, Y, 1, H, Colour);
}

float UShipConsole::Width(const FString& S, float Size, bool bBold) const
{
	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	return Measure->Measure(S, FontFor(S, Size * K, bBold)).X / K;
}

void UShipConsole::Words(const FString& S, float X, float Y, float Size, const FLinearColor& Colour, int32 Align, bool bBold, float Angle)
{
	const FSlateFontInfo Font = FontFor(S, Size * K, bBold);
	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	const FVector2D Extent(Measure->Measure(S, Font));
	const FVector2D Middle(Origin.X + X * K, Origin.Y + Y * K);
	const FVector2D At(Middle.X - (Align < 0 ? 0 : Align == 0 ? Extent.X / 2 : Extent.X), Middle.Y - Extent.Y / 2);
	FCanvasTextItem Item(FVector2D(FMath::RoundToDouble(At.X), FMath::RoundToDouble(At.Y)), FText::FromString(S), Font, Colour);
	Item.BlendMode = SE_BLEND_Translucent;
	if (Angle != 0)
	{
		const FVector Pivot(Middle.X, Middle.Y, 0);
		Canvas->Canvas->PushRelativeTransform(FTranslationMatrix(-Pivot) * FRotationMatrix(FRotator(0, FMath::RadiansToDegrees(Angle), 0)) * FTranslationMatrix(Pivot));
		Canvas->DrawItem(Item);
		Canvas->Canvas->PopTransform();
		return;
	}
	Canvas->DrawItem(Item);
}

float UShipConsole::Rows(const std::vector<ss::Row>& Lines, float X, float Y, float W, float Size)
{
	const float Step = Size * 1.35f;
	float At = Y + Step / 2;
	for (const ss::Row& Line : Lines)
	{
		float Along = 0;
		for (const ss::Span& Span : Line)
		{
			const bool bBold = Span.ink == ss::Ink::Key || Span.ink == ss::Ink::Bad;
			const FLinearColor Colour = Css(Span.ink == ss::Ink::Key ? 0x8fd3ff : Span.ink == ss::Ink::Dim ? 0x8aa1b3 : Span.ink == ss::Ink::Bad ? 0xff6b5a : 0xdfeaf2);
			// Word by word, each keeping the space before it.
			const FString All = Text(Span.text);
			int32 From = 0;
			while (From < All.Len())
			{
				int32 To = From + 1;
				while (To < All.Len() && All[To] != ' ') To++;
				FString Word = All.Mid(From, To - From);
				From = To;
				float Wide = Width(Word, Size, bBold);
				if (Along > 0 && Along + Wide > W)
				{
					Along = 0;
					At += Step;
					Word.TrimStartInline();
					Wide = Width(Word, Size, bBold);
				}
				Words(Word, X + Along, At, Size, Colour, -1, bBold);
				Along += Wide;
			}
		}
		At += Step;
	}
	return At - Step / 2 - Y;
}

void UShipConsole::Show(int32 Index, float X, float Y)
{
	if (!Textures.IsValidIndex(Index) || !Textures[Index]) return;
	const ss::Picture& P = Pictures[Index];
	Hud->DrawTexture(Textures[Index], FMath::RoundToFloat(Origin.X + X * K), FMath::RoundToFloat(Origin.Y + Y * K),
		FMath::RoundToFloat(P.w * K), FMath::RoundToFloat(P.h * K), 0, 0, 1, 1, FLinearColor::White, BLEND_Translucent);
	for (const ss::Label& L : P.labels)
	{
		const FLinearColor Colour = Css(FMath::RoundToInt(L.colour.r * 255) << 16 | FMath::RoundToInt(L.colour.g * 255) << 8 | FMath::RoundToInt(L.colour.b * 255), L.colour.a);
		Words(Text(L.text), X + L.x, Y + L.y, L.size, Colour, L.align, L.bold, L.angle);
	}
}

void UShipConsole::Area(const FName& Name, float X, float Y, float W, float H, int32 Param)
{
	Areas.Add({FBox2D(Origin + FVector2D(X, Y) * K, Origin + FVector2D(X + W, Y + H) * K), Name, Param});
}

float UShipConsole::Button(const FString& Label, const FName& Name, float X, float Y, int32 State, int32 Param, float MinWidth, float Padding)
{
	const float W = FMath::Max(MinWidth, Width(Label, 10.5f, true) + 2 * Padding), H = 18;
	const bool bOver = FBox2D(Origin + FVector2D(X, Y) * K, Origin + FVector2D(X + W, Y + H) * K).IsInside(MouseAt);
	const bool bDown = bOver && Held == Name && bOwnsButton;
	// Rounded keys: green when on, amber when armed, cyan rim under the mouse.
	ShipStyle::RoundRect(Canvas, Origin.X + X * K, Origin.Y + Y * K, W * K, H * K, 5 * K,
		Css(State == 1 ? 0x1c5a3c : State == 2 ? 0x5c4818 : bDown ? 0x24506c : bOver ? 0x1d3a52 : 0x152838, 0.92f));
	ShipStyle::RoundEdge(Canvas, Origin.X + X * K, Origin.Y + Y * K, W * K, H * K, 5 * K, FMath::Max(1.f, K),
		State == 1 ? ShipStyle::Good : State == 2 ? ShipStyle::Amber : bOver ? ShipStyle::Accent : ShipStyle::Hex(0x9fd4f5, 0.22f));
	Words(Label, X + W / 2, Y + H / 2, 10.5f, Css(State == 1 ? 0xeafff1 : 0xdfeaf2), 0, true);
	Area(Name, X, Y, W, H, Param);
	return W;
}

void UShipConsole::Draw(AHUD& InHud, UCanvas* InCanvas, AShipGameMode& Game, const TMap<int32, ss::HeldEncounter>& Judged)
{
	Hud = &InHud;
	Canvas = InCanvas;
	if (!Roboto) Roboto = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
	K = FMath::Min(Canvas->SizeY / 900.f, Canvas->SizeX / kConsoleW);
	Origin = FVector2D((Canvas->SizeX - kConsoleW * K) / 2, Canvas->SizeY - kConsoleH * K);
	float MX = -1, MY = -1;
	APlayerController* PC = InHud.GetOwningPlayerController();
	MouseAt = PC && PC->GetMousePosition(MX, MY) ? FVector2D(MX, MY) : FVector2D(-1, -1);
	Areas.Reset();

	FShipSession& Session = Game.Session;
	const ss::Vessel& V = Session.Current();
	const ss::Systems& Sys = V.systems;
	const ss::SystemsDef& Cfg = *Sys.cfg;

	// Each picture is repainted about thirty times a second.
	const double Now = FPlatformTime::Seconds();
	if (DrawnAt < 0 || DrawnBoat != Session.Active || DrawnScale != K)
	{
		DrawnAt = Now;
		DrawnBoat = Session.Active;
		DrawnScale = K;
		Paint(Game, true, true);
	}
	else if (Now - DrawnAt >= 1.0 / 66)
	{
		DrawnAt = Now;
		bScopeNext = !bScopeNext;
		const double Start = FPlatformTime::Seconds();
		Paint(Game, bScopeNext, !bScopeNext);
		PaintSum += FPlatformTime::Seconds() - Start;
		Paints++;
	}

	const float Edges = Origin.X / K;
	// A deep glass bar the width of the screen, lighter at its top edge.
	{
		ShipStyle::FPanelLook Bar = ShipStyle::DeepGlass(K);
		Bar.Radius = 0;
		ShipStyle::Panel(Canvas, -2, Origin.Y, Canvas->SizeX + 4, kConsoleH * K + 2, Bar);
		Box(-Edges, 0, Canvas->SizeX / K, 1, ShipStyle::Hex(0x4fd8ff, 0.35f));
	}

	// Each panel's title, and where the next one starts.
	float Left = 8;
	const auto Panel = [this, &Left](const TCHAR* Title, float W) {
		const float X = Left;
		ShipStyle::FPanelLook Look = ShipStyle::Glass(K);
		Look.Radius = 8 * K;
		ShipStyle::Panel(Canvas, Origin.X + X * K, Origin.Y + 6 * K, W * K, (kConsoleH - 12) * K, Look);
		if (Title) ShipStyle::TextMid(Canvas, Title, Origin.X + (X + 9) * K, Origin.Y + 16 * K, ShipStyle::EFace::Label, 10.5f * K, ShipStyle::Accent, -1, false);
		Left += W + 6;
		return X;
	};

	// --- Engines ---
	{
		const float X = Panel(Cfg.telegraph ? TEXT("ENGINE TELEGRAPH") : Sys.engines.size() > 1 ? TEXT("ENGINES") : TEXT("ENGINE"), 214);
		const float Top = 26;
		const int32 Count = FMath::Min(3, static_cast<int32>(Sys.engines.size()));
		const float Size = Count > 2 ? 50 : Count > 1 || Cfg.telegraph ? 74 : 92;
		float Tall = Size * Count, Beside = 0;
		if (Cfg.telegraph)
		{
			Show(Telegraph, X + 20, Top);
			Area(TEXT("Telegraph"), X + 20, Top, 118, 118);
			Beside = X + 20 + 118 + 6;
			Tall = FMath::Max(Tall, 118.f);
		}
		else
		{
			// A lever: up for ahead, down for astern.
			const float Lx = X + 36, Ly = Top + 4, Lh = 138;
			Box(Lx, Ly, 26, Lh / 2, Css(0x1d4a32));
			Box(Lx, Ly + Lh / 2, 26, Lh / 2, Css(0x4a2420));
			Box(Lx, Ly + Lh * 0.3f, 26, Lh * 0.4f, Css(0x18242f));
			Edge(Lx, Ly, 26, Lh, Css(0x3a4a58));
			Box(Lx - 4, Ly + Lh / 2 - 1, 34, 2, Css(0xcfe3f1));
			const float Knob = Ly + (1 - (V.throttleCmd + 1) / 2) * Lh;
			Box(Lx - 5, Knob - 8, 36, 16, Css(0xc9c1ad));
			Box(Lx - 5, Knob - 1, 36, 2, Css(0x5a5547));
			Area(TEXT("Lever"), Lx - 8, Ly, 42, Lh);
			Beside = X + 90;
			Tall = FMath::Max(Tall, 146.f);
		}
		for (int32 I = 0; I < Count; I++) Show(RpmA + I, Beside, Top + I * Size);
		float Y = Top + Tall + 4;
		float Bx = X + 7;
		for (int32 I = 0; I < static_cast<int32>(Sys.engines.size()); I++)
		{
			const ss::Engine& E = Sys.engines[I];
			const TCHAR* State = E.state == ss::EngineState::Running ? TEXT("running") : E.state == ss::EngineState::Starting ? TEXT("starting…") : TEXT("stopped");
			// Three engines: the names alone fit across, the button's colour says the rest.
			Bx += Button(Count > 2 ? Text(E.name) : Text(E.name) + TEXT(" ") + State, *FString::Printf(TEXT("Engine%d"), I + 1), Bx, Y,
				E.state == ss::EngineState::Running ? 1 : E.state == ss::EngineState::Starting ? 2 : 0, I) + 3;
		}
		Rows(ss::EngineRows(V), X + 7, Y + 22, 202, 11);
	}

	// --- Steering ---
	{
		const float X = Panel(Cfg.control == "azimuth" ? TEXT("AZIMUTH THRUSTERS") : Cfg.control == "outboards" ? TEXT("STEERING · OUTBOARDS") : TEXT("STEERING"), 188);
		float Y = 26;
		Show(Steering, X + 14, Y);
		Y += 78;
		// The wheel: drag sideways.
		Box(X + 7, Y, 174, 16, Css(0x18242f));
		Box(X + 7, Y, 60, 16, Css(0xd0483a, 0.35f));
		Box(X + 121, Y, 60, 16, Css(0x3ee07a, 0.3f));
		Edge(X + 7, Y, 174, 16, Css(0x3a4a58));
		Box(X + 93, Y - 3, 2, 22, Css(0xcfe3f1));
		Box(X + 7 + (V.steerCmd + 1) / 2 * 174 - 7, Y - 3, 14, 22, Css(0xc9c1ad));
		Area(TEXT("Wheel"), X + 7, Y - 5, 174, 26);
		Y += 28;
		if (Cfg.control == "rudder")
		{
			float Bx = X + 7;
			const TCHAR* const Names[] = {TEXT("P20"), TEXT("P10"), TEXT("Mid"), TEXT("S10"), TEXT("S20")};
			for (int32 I = 0; I < 5; I++) Bx += Button(Names[I], *FString::Printf(TEXT("Helm%s"), Names[I]), Bx, Y, 0, (I - 2) * 10, 32.4f, 2) + 3;
			Y += 23;
		}
		if (Cfg.hasThruster)
		{
			Button(TEXT("< Bow"), TEXT("BowPort"), X + 7, Y, 0, 0, 56);
			Words(FString::Printf(TEXT("%s %.0f%%"), Sys.thruster > 0.02 ? TEXT("S") : Sys.thruster < -0.02 ? TEXT("P") : TEXT(""), FMath::Abs(Sys.thruster * 100)),
				X + 94, Y + 9, 10.5f, Css(0xffb347), 0, true);
			Button(TEXT("Bow >"), TEXT("BowStbd"), X + 125, Y, 0, 0, 56);
			Y += 23;
		}
		float Bx = X + 7;
		Bx += Button(TEXT("AP off"), TEXT("ApOff"), Bx, Y, Sys.ap.mode == ss::ApMode::Off, 0, 0, 5) + 3;
		Bx += Button(TEXT("HDG"), TEXT("ApHdg"), Bx, Y, Sys.ap.mode == ss::ApMode::Hdg, 0, 0, 5) + 3;
		Bx += Button(TEXT("NAV"), TEXT("ApNav"), Bx, Y, Sys.ap.mode == ss::ApMode::Nav, 0, 0, 5);
		Y += 23;
		Button(TEXT("<"), TEXT("CourseDown"), X + 42, Y, 0, 0, 22);
		Words(Sys.ap.mode == ss::ApMode::Off ? FString(TEXT("CRS ---")) : TEXT("CRS ") + Pad3(Sys.ap.course) + TEXT("°"), X + 94, Y + 9, 10.5f, Css(0xffb347), 0, true);
		Button(TEXT(">"), TEXT("CourseUp"), X + 124, Y, 0, 0, 22);
	}

	// --- Compass ---
	{
		const float X = Panel(TEXT("GYRO COMPASS"), 154);
		Show(Compass, X + 7, 30);
		Show(Rot, X + 7, 176);
	}

	// --- Radar or chart ---
	{
		const float X = Panel(nullptr, 190);
		float Bx = X + 7;
		Bx += Button(TEXT("Radar"), TEXT("Radar"), Bx, 10, !Game.Bridge.chart) + 3;
		Bx += Button(TEXT("Chart"), TEXT("Chart"), Bx, 10, Game.Bridge.chart) + 3;
		Button(TEXT("−"), TEXT("RangeDown"), Bx, 10, 0, 0, 18, 2);
		Words(FString::Printf(TEXT("%g nm"), ss::kScopeRange[Game.Bridge.range]), X + 143, 19, 10.5f, Css(0xffb347), 0, true);
		Button(TEXT("+"), TEXT("RangeUp"), X + 165, 10, 0, 0, 18, 2);
		Show(Scope, X + 7, 32);

		// The target that matters most on the scope.
		const ss::Mover Me{V.pos.x, V.pos.z, V.vel.x, V.vel.z, V.Heading(), ss::NavStatus::Power};
		std::vector<ss::Mover> Others;
		TArray<int32> Ids;
		TArray<FString> Names;
		for (int32 I = 0; I < static_cast<int32>(Session.Boats.size()); I++)
		{
			const ss::Vessel& O = *Session.Boats[I].Vessel;
			if (I == Session.Active) continue;
			Others.push_back({O.pos.x, O.pos.z, O.vel.x, O.vel.z, O.Heading(), ss::NavStatus::Power});
			Ids.Add(-1 - I);
			Names.Add(Text(O.def->name));
		}
		for (const auto& Ship : Session.Traffic.ships)
		{
			Others.push_back({Ship->x, Ship->z, Ship->vx, Ship->vz, Ship->heading, Ship->status});
			Ids.Add(Ship->id);
			Names.Add(Text(Ship->name));
		}
		const int32 Best = ss::ScopeTarget(Me, Others, ss::kScopeRange[Game.Bridge.range]);
		std::vector<ss::Row> Lines{{{"No targets in range", ss::Ink::Dim}}};
		if (Best >= 0)
		{
			const ss::Encounter Seen = ss::EncounterOf(Me, Others[Best]);
			const ss::HeldEncounter* First = Judged.Find(Ids[Best]);
			Lines = ss::TargetRows(TCHAR_TO_UTF8(*Names[Best]), Seen, First ? First->e : Seen, Session.Here.visibility);
		}
		Rows(Lines, X + 7, 211, 178, 10);
	}

	// --- Navigation ---
	{
		const float X = Panel(TEXT("NAVIGATION"), 214);
		Rows(ss::NavRows(V, Session.WaypointOrNull()), X + 7, 26, 204, 11);
		Show(Depth, X + 19, 118);
		Show(Wind, X + 19, 174);
	}

	// --- Deck and radio ---
	{
		const float X = Panel(TEXT("DECK & COMMS"), 204);
		const FSimBoat& Boat = Session.CurrentBoat();
		float Y = 26;
		const float LightsW = Button(Session.bMyLights ? TEXT("Nav lights ON") : TEXT("Nav lights off"), TEXT("Lights"), X + 7, Y, Session.bMyLights);
		// The yacht's blue lights under the hull, beside them.
		if (Sys.hasUnderwaterLights)
			Button(Sys.underwaterLights ? TEXT("Underwater ON") : TEXT("Underwater off"), TEXT("Underwater"), X + 10 + LightsW, Y, Sys.underwaterLights);
		Y += 21;
		const ss::Anchor& A = Sys.anchor;
		const FString Anchor = A.state == ss::AnchorState::Up ? FString(TEXT("Let go anchor"))
			: A.state == ss::AnchorState::Weighing ? FString::Printf(TEXT("Weighing… %.0f m"), FMath::Max(0.0, A.chain))
			: FString::Printf(TEXT("Weigh anchor (%.0f m out)"), A.chain);
		Button(Anchor, TEXT("Anchor"), X + 7, Y, A.state == ss::AnchorState::Weighing || A.dragging ? 2 : A.state == ss::AnchorState::Down ? 1 : 0);
		Y += 23;
		float Bx = X + 7;
		Bx += Button(TEXT("Horn"), TEXT("Horn"), Bx, Y) + 3;
		Bx += Button(TEXT("•"), TEXT("Blast1"), Bx, Y, 0, 1, 24) + 3;
		Bx += Button(TEXT("••"), TEXT("Blast2"), Bx, Y, 0, 2, 28) + 3;
		Bx += Button(TEXT("•••"), TEXT("Blast3"), Bx, Y, 0, 3, 34) + 3;
		Button(TEXT("—"), TEXT("BlastLong"), Bx, Y, 0, 4, 28);
		Y += 24;

		// The VHF set.
		const ss::VhfChannel& Channel = ss::kVhfChannels[Boat.VhfChannel];
		Box(X + 7, Y, 190, 37, Css(0x9fb98a));
		Words(Channel.name, X + 13, Y + 12, 18, Css(0x102010), -1, true);
		Words(FString(Boat.bLowPower ? TEXT("1W") : TEXT("25W")) + (Boat.bDualWatch ? TEXT(" · DW 16") : TEXT("")), X + 191, Y + 11, 10, Css(0x102010), 1, true);
		FString Use = UTF8_TO_TCHAR(Channel.use);
		if (FString(UTF8_TO_TCHAR(Channel.name)).StartsWith(TEXT("WX")))
		{
			// The weather report runs across the little screen.
			const FString Report = Game.WeatherReport() + TEXT("      ");
			const int32 From = static_cast<int32>(FPlatformTime::Seconds() * 7) % FMath::Max(1, Report.Len());
			Use = (Report.Mid(From) + Report).Left(40);
		}
		while (Use.Len() > 1 && Width(Use, 10, true) > 180) Use.LeftChopInline(1);
		Words(Use, X + 13, Y + 28, 10, Css(0x102010), -1, true);
		Y += 41;
		Bx = X + 7;
		Bx += Button(TEXT("CH−"), TEXT("VhfDown"), Bx, Y) + 3;
		Bx += Button(TEXT("16"), TEXT("Vhf16"), Bx, Y) + 3;
		Bx += Button(TEXT("CH+"), TEXT("VhfUp"), Bx, Y) + 3;
		Bx += Button(TEXT("H/L"), TEXT("VhfPower"), Bx, Y) + 3;
		Button(TEXT("DW"), TEXT("VhfDual"), Bx, Y, Boat.bDualWatch);
		Y += 24;

		// Alarms.
		const bool bBlink = FMath::Fmod(FPlatformTime::Seconds(), 1.0) < 0.5;
		const auto Alarm = [this, &Y, X](const FString& S, const FLinearColor& Back, const FLinearColor& Ink) {
			if (Y > kConsoleH - 24) return;
			FString Shown = S;
			while (Shown.Len() > 1 && Width(Shown, 11, true) > 180) Shown.LeftChopInline(1);
			Box(X + 7, Y, Width(Shown, 11, true) + 12, 15, Back);
			Words(Shown, X + 13, Y + 7.5f, 11, Ink, -1, true);
			Y += 17;
		};
		const bool bMessage = Sys.messageT > 0 && !Sys.message.empty();
		if (bMessage) Alarm(Text(Sys.message), Css(0xffb347), Css(0x102010));
		for (const std::string& S : Sys.alarms) Alarm(Text(S), Css(bBlink ? 0x8a2a22 : 0x4a1612), Css(0xffffff));
		if (!bMessage && Sys.alarms.empty()) Words(TEXT("No alarms"), X + 9, Y + 7, 11, Css(0x6fe39b), -1, true);
	}

	const TCHAR* const Hint = TEXT("B  hide    ·    C  radar / chart    ·    ; '  range");
	const float HintW = Width(Hint, 11, false) + 16;
	Box(kConsoleW - HintW - 4, -20, HintW, 20, Css(0x0a1219, 0.75f));
	Words(Hint, kConsoleW - 12, -10, 11, Css(0xdfeaf2), 1);
}

// --- The mouse --------------------------------------------------------------------

void UShipConsole::Press(AShipGameMode& Game, const FArea& At, const FVector2D& Point)
{
	Held = At.Name;
	HeldBox = At.Box;
	FShipSession& Session = Game.Session;
	ss::Vessel& V = Session.Current();
	ss::Systems& Sys = V.systems;
	FSimBoat& Boat = Session.CurrentBoat();
	const FString Name = At.Name.ToString();

	if (Name == TEXT("Telegraph"))
	{
		const FVector2D Middle = At.Box.Min + FVector2D(59, 62) * K;
		const double Angle = ss::Rad2Deg(std::atan2(Point.X - Middle.X, Middle.Y - Point.Y));
		Sys.SetOrder(V, FMath::Clamp(FMath::RoundToInt(4 + Angle / 28), 0, ss::kTelegraphSteps - 1));
	}
	else if (Name == TEXT("Lever") || Name == TEXT("Wheel")) Drag(Game, Point);
	else if (Name.StartsWith(TEXT("Engine"))) Sys.ToggleEngine(At.Param);
	else if (Name.StartsWith(TEXT("Helm")))
	{
		V.steerCmd = FMath::Clamp(At.Param / V.def->physics.maxSteer, -1.0, 1.0);
		Sys.ap.mode = ss::ApMode::Off;
	}
	else if (Name == TEXT("BowPort")) Game.ConsoleThruster = -1;
	else if (Name == TEXT("BowStbd")) Game.ConsoleThruster = 1;
	else if (Name == TEXT("ApOff")) Sys.SetAutopilot(V, ss::ApMode::Off, nullptr);
	else if (Name == TEXT("ApHdg")) Sys.SetAutopilot(V, ss::ApMode::Hdg, nullptr);
	else if (Name == TEXT("ApNav"))
	{
		// With no waypoint it holds the heading, as in the browser.
		if (!Session.bWaypoint) Sys.Flash("No waypoint: set one on the map (M)");
		Sys.SetAutopilot(V, ss::ApMode::Nav, Session.WaypointOrNull());
	}
	else if (Name == TEXT("CourseDown") || Name == TEXT("CourseUp"))
	{
		const APlayerController* PC = Game.GetWorld()->GetFirstPlayerController();
		const bool bShift = PC && (PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::RightShift));
		Sys.NudgeCourse(V, (Name == TEXT("CourseUp") ? 1 : -1) * (bShift ? 10 : 1));
	}
	else if (Name == TEXT("Radar")) Game.Bridge.chart = false;
	else if (Name == TEXT("Chart")) Game.Bridge.chart = true;
	else if (Name == TEXT("RangeDown")) Game.Bridge.StepRange(-1);
	else if (Name == TEXT("RangeUp")) Game.Bridge.StepRange(1);
	else if (Name == TEXT("Lights")) Session.bMyLights = !Session.bMyLights;
	else if (Name == TEXT("Underwater")) V.systems.underwaterLights = !V.systems.underwaterLights;
	else if (Name == TEXT("Anchor")) Sys.ToggleAnchor(V);
	else if (Name == TEXT("Horn")) Game.bConsoleHorn = true;
	else if (Name == TEXT("Blast1")) Game.Signal(1);
	else if (Name == TEXT("Blast2")) Game.Signal(2);
	else if (Name == TEXT("Blast3")) Game.Signal(3);
	else if (Name == TEXT("BlastLong")) Game.Signal(4);
	else if (Name == TEXT("VhfDown")) Game.SetVhf((Boat.VhfChannel + ss::kVhfCount - 1) % ss::kVhfCount);
	else if (Name == TEXT("Vhf16")) Game.SetVhf(0);
	else if (Name == TEXT("VhfUp")) Game.SetVhf((Boat.VhfChannel + 1) % ss::kVhfCount);
	else if (Name == TEXT("VhfPower")) Boat.bLowPower = !Boat.bLowPower;
	else if (Name == TEXT("VhfDual")) Game.ToggleDualWatch();
	DrawnAt = -1;  // show it at once
}

void UShipConsole::Drag(AShipGameMode& Game, const FVector2D& Point)
{
	ss::Vessel& V = Game.Session.Current();
	if (Held == TEXT("Lever"))
	{
		double T = 1 - 2 * (Point.Y - HeldBox.Min.Y) / (HeldBox.Max.Y - HeldBox.Min.Y);
		T = FMath::Clamp(T, -1.0, 1.0);
		V.throttleCmd = FMath::Abs(T) < 0.06 ? 0 : T;
	}
	else if (Held == TEXT("Wheel"))
	{
		double T = FMath::Clamp(2 * (Point.X - HeldBox.Min.X) / (HeldBox.Max.X - HeldBox.Min.X) - 1, -1.0, 1.0);
		if (FMath::Abs(T) < 0.04) T = 0;
		Game.bConsoleWheel = true;
		Game.ConsoleWheelAt = T;
		V.steerCmd = T;
		if (V.systems.ap.mode != ss::ApMode::Off)
		{
			V.systems.ap.mode = ss::ApMode::Off;
			V.systems.Flash("Autopilot off - hand steering");
		}
	}
}

void UShipConsole::Release(AShipGameMode& Game)
{
	Game.bConsoleHorn = false;
	Game.bConsoleWheel = false;
	Game.ConsoleThruster = 0;
	Held = NAME_None;
}

bool UShipConsole::Mouse(AShipGameMode& Game, APlayerController* PC)
{
	float MX = -1, MY = -1;
	const bool bUp = Game.ConsoleUp() && Areas.Num() > 0;
	bool bHas = PC->GetMousePosition(MX, MY);
	if (Pretend.X >= 0)
	{
		MX = Pretend.X;
		MY = Pretend.Y;
		bHas = true;
	}
	const bool bOver = bUp && bHas && MY >= Origin.Y;
	const bool bDown = PC->IsInputKeyDown(EKeys::LeftMouseButton);
	const bool bPressed = PC->WasInputKeyJustPressed(EKeys::LeftMouseButton);

	// Over the console the pointer stays while the button is held, so that
	// the wheel and lever can be dragged; elsewhere it hides to look round.
	if (!bDown && bOver != bCursorStays)
	{
		bCursorStays = bOver;
		FInputModeGameAndUI Mode;
		Mode.SetHideCursorDuringCapture(!bOver);
		PC->SetInputMode(Mode);
	}
	if (!bUp)
	{
		if (!Held.IsNone()) Release(Game);
		bOwnsButton = false;
		return false;
	}
	const FVector2D Point(MX, MY);
	if (bPressed)
	{
		bOwnsButton = bOver;
		if (bOver)
			for (const FArea& A : Areas)
				if (A.Box.IsInside(Point))
				{
					Press(Game, A, Point);
					break;
				}
	}
	else if (bDown && bOwnsButton && bOver) Drag(Game, Point);
	else if (bDown && bOwnsButton && Held == TEXT("Wheel") && MX >= 0) Drag(Game, Point);
	if (!bDown)
	{
		if (!Held.IsNone()) Release(Game);
		const bool bHad = bOwnsButton;
		bOwnsButton = false;
		return bHad;
	}
	return bOwnsButton;
}

bool UShipConsole::PointIn(const FString& Name, double U, double V, FVector2D& Out) const
{
	for (const FArea& A : Areas)
		if (A.Name.ToString() == Name)
		{
			Out = A.Box.Min + (A.Box.Max - A.Box.Min) * FVector2D(U, V);
			return true;
		}
	return false;
}

bool UShipConsole::Click(AShipGameMode& Game, const FString& Wanted)
{
	FString Name = Wanted, At, Across, Down;
	if (!Wanted.Split(TEXT(":"), &Name, &At)) Name = Wanted;
	double U = 0.5, V = 0.5;
	if (At.Split(TEXT("/"), &Across, &Down))
	{
		U = FCString::Atod(*Across);
		V = FCString::Atod(*Down);
	}
	FVector2D Point;
	if (!PointIn(Name, U, V, Point)) return false;
	// The same search a real click makes.
	for (const FArea& Hit : Areas)
		if (Hit.Box.IsInside(Point))
		{
			Press(Game, Hit, Point);
			Release(Game);
			return Hit.Name.ToString() == Name;
		}
	return false;
}
