#include "ShipHUD.h"

#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "ShipProfile.h"

#include "ShipMenu.h"
#include "ShipCar.h"

#include "ShipCareer.h"
#include "ShipData.h"
#include "ShipGameMode.h"
#include "SoundSim.h"

#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "CanvasItem.h"
#include "RenderUtils.h"

namespace
{
	// The bridge palette (ShipStyle): cyan for traffic and settings, amber for
	// cautions, red for alarms.
	using ShipStyle::EFace;
	const FLinearColor& kInk = ShipStyle::Ink;
	const FLinearColor& kDim = ShipStyle::Dim;
	const FLinearColor& kAmber = ShipStyle::Amber;
	const FLinearColor& kRed = ShipStyle::Red;
	const FLinearColor& kTraffic = ShipStyle::Accent;
	const FLinearColor& kGood = ShipStyle::Good;
	const FLinearColor kBerth(1.f, 0.64f, 0.05f);
	// The old HUD sizes were the bitmap font's line height; this turns them into font pixels.
	constexpr float kEm = 0.9f;
	const FLinearColor kWaypoint = FLinearColor::FromSRGBColor(FColor(0xff, 0x4f, 0xa3));

	FString Degrees(double A) { return FString::Printf(TEXT("%03d°"), FMath::RoundToInt(ss::Wrap360(A)) % 360); }

	FString LatLon(double X, double Z)
	{
		double Lat = 0, Lon = 0;
		ss::Unproject(X, Z, Lat, Lon);
		const auto Part = [](double V, const TCHAR* Pos, const TCHAR* Neg) {
			const double A = FMath::Abs(V);
			return FString::Printf(TEXT("%d° %06.3f' %s"), static_cast<int32>(A), (A - static_cast<int32>(A)) * 60, V >= 0 ? Pos : Neg);
		};
		return Part(Lat, TEXT("N"), TEXT("S")) + TEXT("  ") + Part(Lon, TEXT("E"), TEXT("W"));
	}

	/** Clip a segment to a box; false if it is wholly outside. */
	bool Clip(FVector2D& A, FVector2D& B, const FBox2D& Box)
	{
		double T0 = 0, T1 = 1;
		const FVector2D D = B - A;
		const double P[4] = {-D.X, D.X, -D.Y, D.Y};
		const double Q[4] = {A.X - Box.Min.X, Box.Max.X - A.X, A.Y - Box.Min.Y, Box.Max.Y - A.Y};
		for (int32 I = 0; I < 4; I++)
		{
			if (P[I] == 0)
			{
				if (Q[I] < 0) return false;
				continue;
			}
			const double R = Q[I] / P[I];
			if (P[I] < 0) T0 = FMath::Max(T0, R);
			else T1 = FMath::Min(T1, R);
		}
		if (T0 > T1) return false;
		const FVector2D From = A;
		A = From + D * T0;
		B = From + D * T1;
		return true;
	}
}

void AShipHUD::Panel(float X, float Y, float W, float H)
{
	ShipStyle::Panel(Canvas, X, Y, W, H, ShipStyle::Glass(Scale));
}

void AShipHUD::Line(const FString& Text, float X, float Y, float Size, const FLinearColor& Colour, bool bCentre)
{
	Say(Text, X, Y, Size, Colour, ShipStyle::Pick(Text, false), bCentre ? 0 : -1);
}

void AShipHUD::Say(const FString& Text, float X, float Y, float Size, const FLinearColor& Colour, EFace Face, int32 Align)
{
	ShipStyle::Text(Canvas, Text, X, Y, Face, Size * kEm * Scale, Colour, Align);
}

float AShipHUD::WidthAs(const FString& Text, float Size, EFace Face) const
{
	return ShipStyle::Measure(Text, Face, Size * kEm * Scale).X;
}

void AShipHUD::Pill(float X, float Y, float W, float H, const FLinearColor& Colour)
{
	ShipStyle::RoundRect(Canvas, X, Y, W, H, H / 2, FLinearColor(Colour.R * 0.16f, Colour.G * 0.16f, Colour.B * 0.16f, 0.82f));
	ShipStyle::RoundEdge(Canvas, X, Y, W, H, H / 2, FMath::Max(1.f, 1.5f * Scale), FLinearColor(Colour.R, Colour.G, Colour.B, 0.85f));
}

// Break a long message into lines of about `Width` letters, between words.
static TArray<FString> Wrapped(const FString& Text, int32 Width)
{
	TArray<FString> Rows;
	FString Rest = Text;
	while (!Rest.IsEmpty())
	{
		int32 Cut = Rest.Len();
		if (Cut > Width)
		{
			Cut = Width;
			while (Cut > Width / 2 && Rest[Cut] != TEXT(' ')) Cut--;
		}
		Rows.Add(Rest.Left(Cut).TrimStartAndEnd());
		Rest = Rest.Mid(Cut).TrimStart();
	}
	return Rows;
}

void AShipHUD::BeginPlay()
{
	Super::BeginPlay();
	Console = NewObject<UShipConsole>(this);
	Menu = NewObject<UShipMenu>(this);
}

void AShipHUD::DrawHUD()
{
	SHIP_SCOPE(HUD);
	Super::DrawHUD();
	AShipGameMode* Game = GetWorld()->GetAuthGameMode<AShipGameMode>();
	if (!Canvas || !Game || !Game->bReady) return;
	// Testing: -ShipNoHud, pictures of the world alone.
	static const bool bNoHud = FParse::Param(FCommandLine::Get(), TEXT("ShipNoHud"));
	if (bNoHud) return;
	Scale = Canvas->SizeY / 900.f;
	if (Game->bMenuOpen && Menu)
	{
		Menu->Draw(*this, Canvas, *Game);
		return;
	}
	if (Game->Car)
	{
		Help(*Game);
		if (Game->WeatherNoteLeft > 0)
		{
			const float W = WidthAs(Game->WeatherNote, 17, EFace::Bold) + 40*Scale;
			Panel((Canvas->SizeX-W)/2, 32*Scale, W, 40*Scale);
			Say(Game->WeatherNote, Canvas->SizeX/2, 42*Scale, 17, kInk, EFace::Bold, 0);
		}
		return;
	}
	const bool bConsole = Console && Game->ConsoleUp();
	Instruments(*Game);
	Traffic(*Game);
	Game->Debug.Panel(Canvas, Scale, Game->Session);
	if (bConsole) Console->Draw(*this, Canvas, *Game, Held);
	else
	{
		Help(*Game);
		if (Game->Settings.bMinimap) Chart(*Game);
	}
	const FShipJob& Job = Game->Session.Job;
	if (Job.Paused())
	{
		JobCard(*Game);
		return;
	}
	AlarmsTop = 22 * Scale;
	if (Job.Mission) JobPanel(*Game);
	// Last, so that messages sit clear of the console.
	Alarms(*Game);
}

float AShipHUD::TextWidth(const FString& Text, float Size) const
{
	return WidthAs(Text, Size, ShipStyle::Pick(Text, false));
}

TArray<FString> AShipHUD::Fitted(const FString& Text, float Wide, float Size) const
{
	TArray<FString> Words, Rows;
	Text.ParseIntoArray(Words, TEXT(" "));
	FString Row;
	for (const FString& Word : Words)
	{
		const FString Longer = Row.IsEmpty() ? Word : Row + TEXT(" ") + Word;
		if (!Row.IsEmpty() && TextWidth(Longer, Size) > Wide)
		{
			Rows.Add(Row);
			Row = Word;
		}
		else Row = Longer;
	}
	if (!Row.IsEmpty()) Rows.Add(Row);
	return Rows;
}

// A tick, a pointer, a cross or a dot (the font has no such marks).
void AShipHUD::ObjectiveMark(float X, float Y, ss::ObjectiveState State)
{
	const auto Stroke = [&](float AX, float AY, float BX, float BY, const FLinearColor& Colour) {
		DrawLine(X + AX * Scale, Y + AY * Scale, X + BX * Scale, Y + BY * Scale, Colour, 2 * Scale);
	};
	if (State == ss::ObjectiveState::Done)
	{
		Stroke(0, 10, 4, 14, kGood);
		Stroke(4, 14, 12, 4, kGood);
	}
	else if (State == ss::ObjectiveState::Active)
	{
		FCanvasTriangleItem Pointer(FVector2D(X + 2 * Scale, Y + 4 * Scale), FVector2D(X + 11 * Scale, Y + 9 * Scale), FVector2D(X + 2 * Scale, Y + 14 * Scale), GWhiteTexture);
		Pointer.SetColor(kAmber);
		Canvas->DrawItem(Pointer);
	}
	else if (State == ss::ObjectiveState::Failed)
	{
		Stroke(1, 4, 11, 14, kRed);
		Stroke(11, 4, 1, 14, kRed);
	}
	else DrawRect(kDim, X + 5 * Scale, Y + 8 * Scale, 3 * Scale, 3 * Scale);
}

void AShipHUD::Star(float X, float Y, float R, bool bFull)
{
	FVector2D Points[10];
	for (int32 I = 0; I < 10; I++)
	{
		const double A = ss::kPi * I / 5 - ss::kPi / 2;
		const double Out = I % 2 ? R * 0.42 : R;
		Points[I] = FVector2D(X + std::cos(A) * Out, Y + std::sin(A) * Out);
	}
	for (int32 I = 0; I < 10; I++)
	{
		const FVector2D A = Points[I], B = Points[(I + 1) % 10];
		if (bFull)
		{
			FCanvasTriangleItem Slice(FVector2D(X, Y), A, B, GWhiteTexture);
			Slice.SetColor(kAmber);
			Canvas->DrawItem(Slice);
		}
		else DrawLine(A.X, A.Y, B.X, B.Y, kDim, 1.5f * Scale);
	}
}

// Top centre: the job, the clock, what to do now and a live reading; below it
// whatever the crew last said.
void AShipHUD::JobPanel(AShipGameMode& Game)
{
	const FShipJob& Job = Game.Session.Job;
	const ss::Mission& M = *Job.Mission;
	const float W = 480 * Scale, X = (Canvas->SizeX - W) * 0.5f, Left = X + 12 * Scale;
	TArray<FString> Parts, Reading;
	FString(UTF8_TO_TCHAR(M.Readout().c_str())).ParseIntoArray(Parts, TEXT("\n"));
	for (const FString& Part : Parts) Reading.Append(Fitted(Part, W - 24 * Scale, 15));
	const float H = (42 + M.objectives.size() * 21 + Reading.Num() * 20 + 8) * Scale;
	float Y = 16 * Scale;
	Panel(X, Y, W, H);
	Y += 9 * Scale;
	Say(UTF8_TO_TCHAR(M.title.c_str()), Left, Y, 17, kInk, EFace::Bold);
	const FString Clock = FString(UTF8_TO_TCHAR(ss::FormatTime(M.time).c_str())) + TEXT(" / ") + UTF8_TO_TCHAR(ss::FormatTime(M.timeLimit).c_str());
	Say(Clock, X + W - 12 * Scale, Y, 17, M.timeLimit - M.time < 120 ? kAmber : kInk, EFace::Mono, 1);
	Y += 29 * Scale;
	for (const ss::Objective& Goal : M.objectives)
	{
		ObjectiveMark(Left, Y, Goal.state);
		const std::string& Says = Goal.state == ss::ObjectiveState::Done ? Goal.done : Goal.text;
		const FLinearColor& Colour = Goal.state == ss::ObjectiveState::Active ? kInk : Goal.state == ss::ObjectiveState::Failed ? kRed : kDim;
		Line(UTF8_TO_TCHAR(Says.c_str()), Left + 20 * Scale, Y, 15, Colour);
		Y += 21 * Scale;
	}
	Y += 4 * Scale;
	for (const FString& Row : Reading)
	{
		Line(Row, Left, Y, 15, kTraffic);
		Y += 20 * Scale;
	}
	AlarmsTop = 16 * Scale + H + 8 * Scale;
	if (Job.MessageLeft > 0 && !Job.Message.IsEmpty())
	{
		const float Wide = FMath::Min(W, WidthAs(Job.Message, 18, EFace::Bold) + 36 * Scale);
		Pill((Canvas->SizeX - Wide) * 0.5f, AlarmsTop, Wide, 32 * Scale, kAmber);
		Say(Job.Message, Canvas->SizeX * 0.5f, AlarmsTop + 6 * Scale, 18, kAmber, EFace::Bold, 0);
		AlarmsTop += 42 * Scale;
	}
}

// The briefing before the job, and the pilot's verdict after it.
void AShipHUD::JobCard(AShipGameMode& Game)
{
	const FShipJob& Job = Game.Session.Job;
	const ss::Mission& M = *Job.Mission;
	const float W = 760 * Scale, Inner = W - 56 * Scale;
	struct FRow
	{
		FString Text, Detail, Right;
		float Size = 16, Gap = 0;
		FLinearColor Colour;
		int32 Stars = -1;
		EFace Face = EFace::Body;
	};
	TArray<FRow> Rows;
	const auto Add = [&](const FString& Text, float Size, const FLinearColor& Colour, float Gap = 0) {
		// Big lines are headings; the small dim line on top is a caption in capitals.
		const EFace Face = Size >= 19 ? EFace::Bold : Rows.IsEmpty() ? EFace::Label : EFace::Body;
		for (const FString& Part : Fitted(Face == EFace::Label ? Text.ToUpper() : Text, Inner, Size))
		{
			Rows.Add({Part, FString(), FString(), Size, Gap, Colour, -1, Face});
			Gap = 0;
		}
	};
	const auto Utf = [](const std::string& S) { return FString(UTF8_TO_TCHAR(S.c_str())); };
	if (Job.Card == FShipJob::ECard::Briefing)
	{
		Add(FString(TEXT("Mission briefing · ")) + Utf(Game.Session.Current().def->name), 14, kDim);
		Add(Utf(M.title), 28, kInk, 2);
		Add(Utf(M.where), 15, kDim);
		for (const std::string& Paragraph : M.briefing) Add(Utf(Paragraph), 16, kInk, 9);
		float Gap = 12;
		for (const ss::Objective& Goal : M.objectives)
		{
			Add(FString(TEXT("-  ")) + Utf(Goal.text), 15, kTraffic, Gap);
			Gap = 0;
		}
		const TCHAR* Keys = Job.Kind == FShipJob::EKind::Towing ? TEXT("L towline") : Job.Kind == FShipJob::EKind::Docking ? TEXT("L lines · Q / E bow thruster") : TEXT("V view");
		FString Note = FString::Printf(TEXT("Time limit %.0f min · par %s · %s"), M.timeLimit / 60, *Utf(ss::FormatTime(M.par)), Keys);
		if (Job.Best >= 0) Note += FString::Printf(TEXT(" · best so far %d"), Job.Best);
		Add(Note, 14, kDim, 12);
		// The other jobs you have earned; the rest say how to earn them.
		TArray<FString> Others, Locked;
		for (int32 K = 0; K < FShipJob::kKinds; K++)
		{
			const FShipJob::EKind Kind = static_cast<FShipJob::EKind>(K);
			if (Kind == Job.Kind) continue;
			const FString Title = Utf(FShipJob::Make(Kind)->title);
			if (Game.Session.Career.MissionUnlocked(FShipJob::MissionId(Kind))) Others.Add(Title);
			else Locked.Add(Title + TEXT(": ") + FShipCareer::MissionHow(FShipJob::MissionId(Kind)).ToLower());
		}
		if (!Others.IsEmpty()) Add(TEXT("Left / Right arrow: ") + FString::Join(Others, TEXT(" · ")), 14, kDim, 4);
		if (!Locked.IsEmpty()) Add(TEXT("Locked: ") + FString::Join(Locked, TEXT(" · ")), 14, kDim, Others.IsEmpty() ? 4 : 0);
		Add(TEXT("Enter: take the helm   ·   P: back"), 19, kTraffic, 14);
	}
	else
	{
		const ss::Debrief& D = Job.Result;
		Add(FString(D.complete ? TEXT("Mission complete · ") : TEXT("Mission failed · ")) + Utf(ss::FormatTime(D.time)), 14, kDim);
		Add(Utf(M.title), 22, kInk, 2);
		Rows.Add({FString(), FString(), FString(), 36, 6, kInk, D.stars});
		Add(Utf(D.grade), 28, D.complete ? kGood : kRed, 4);
		Add(FString::Printf(TEXT("%d / 100%s"), D.score, Job.bNewBest ? TEXT("   new best") : TEXT("")), 18, kInk);
		if (!Job.Unlocked.IsEmpty()) Add(TEXT("Unlocked: ") + FString::Join(Job.Unlocked, TEXT(" · ")), 17, kGood, 4);
		if (!D.complete) Add(Utf(D.reason), 16, kAmber, 8);
		float Gap = 12;
		for (const ss::ScoreItem& Item : D.items)
		{
			Rows.Add({Utf(Item.label), Utf(Item.detail), FString::Printf(TEXT("%.0f / %d"), Item.points, Item.of), 15, Gap, kInk});
			Gap = 0;
		}
		Gap = 10;
		for (int32 I = FMath::Max(0, static_cast<int32>(D.log.size()) - 4); I < static_cast<int32>(D.log.size()); I++)
		{
			Add(Utf(D.log[I]), 14, kDim, Gap);
			Gap = 0;
		}
		Add(TEXT("Enter: try again   ·   P: free sailing"), 19, kTraffic, 16);
	}

	float H = 36 * Scale;
	for (const FRow& Row : Rows) H += (Row.Size * 1.32f + Row.Gap) * Scale;
	const float X = (Canvas->SizeX - W) * 0.5f;
	float Y = FMath::Max(8.f, (Canvas->SizeY - H) * 0.5f);
	DrawRect(ShipStyle::Hex(0x02060c, 0.45f), 0, 0, Canvas->SizeX, Canvas->SizeY);
	ShipStyle::Panel(Canvas, X, Y, W, H, ShipStyle::DeepGlass(Scale));
	// A cyan line across the top, like a bridge display's title bar.
	ShipStyle::RoundRect(Canvas, X + 28 * Scale, Y + 1, W - 56 * Scale, 2 * Scale, Scale, ShipStyle::Hex(0x4fd8ff, 0.7f));
	Y += 18 * Scale;
	const float Left = X + 28 * Scale;
	for (const FRow& Row : Rows)
	{
		Y += Row.Gap * Scale;
		if (Row.Stars >= 0)
			for (int32 I = 0; I < 3; I++) Star(Left + (18 + I * 44) * Scale, Y + 22 * Scale, 18 * Scale, I < Row.Stars);
		else
		{
			Say(Row.Text, Left, Y, Row.Size, Row.Colour, Row.Face);
			if (!Row.Detail.IsEmpty()) Say(Row.Detail, Left + 190 * Scale, Y, Row.Size, kDim, EFace::Body);
			if (!Row.Right.IsEmpty()) Say(Row.Right, Left + Inner, Y, Row.Size, kInk, EFace::Mono, 1);
		}
		Y += Row.Size * 1.32f * Scale;
	}
}

void AShipHUD::Instruments(AShipGameMode& Game)
{
	FShipSession& Session = Game.Session;
	ss::Vessel& V = Session.Current();
	const ss::Systems& Sys = V.systems;
	const ss::World& World = ShipData::World();

	const float X = 16 * Scale, W = 350 * Scale;
	const float Left = X + 16 * Scale, Right = X + 124 * Scale, Inner = W - 32 * Scale;

	// Laid out twice: once to measure the panel, then to draw on it.
	float Y = 0;
	bool bDraw = false;
	const auto Rule = [&]() {
		Y += 4 * Scale;
		if (bDraw) DrawRect(ShipStyle::Rule, Left, Y, Inner, FMath::Max(1.f, Scale));
		Y += 6 * Scale;
	};
	const auto Row = [&](const TCHAR* Label, const FString& Value, const FLinearColor& Colour = kInk) {
		if (bDraw)
		{
			Say(FString(Label).ToUpper(), Left, Y + 2 * Scale, 13.5f, kDim, EFace::Label);
			Line(Value, Right, Y, 16.5f, Colour);
		}
		Y += 20 * Scale;
	};
	// A big reading with its caption above and its unit after.
	const auto Hero = [&](float At, float Wide, const TCHAR* Caption, const FString& Value, const FString& Unit, const FString& Under) {
		if (!bDraw) return;
		ShipStyle::RoundRect(Canvas, At, Y, Wide, 66 * Scale, 8 * Scale, ShipStyle::Hex(0x02080f, 0.38f));
		Say(Caption, At + 10 * Scale, Y + 6 * Scale, 12.5f, kDim, EFace::Label);
		Say(Value, At + 10 * Scale, Y + 20 * Scale, 34, kInk, EFace::Mono);
		Say(Unit, At + 14 * Scale + WidthAs(Value, 34, EFace::Mono), Y + 33 * Scale, 15, kDim, EFace::Body);
		if (!Under.IsEmpty()) Say(Under, At + Wide - 10 * Scale, Y + 7 * Scale, 12.5f, kDim, EFace::Mono, 1);
	};

	const auto Body = [&]() {
		Y = 16 * Scale + 12 * Scale;
		if (bDraw) Say(UTF8_TO_TCHAR(V.def->name.c_str()), Left, Y, 22, kInk, EFace::Bold);
		Y += 32 * Scale;

		const float Half = (Inner - 8 * Scale) / 2;
		Hero(Left, Half, TEXT("SPEED"), FString::Printf(TEXT("%.1f"), V.speed / ss::kKnot), TEXT("kt"), FString());
		Hero(Left + Half + 8 * Scale, Half, TEXT("HEADING"), Degrees(V.Heading()), FString(),
			FString::Printf(TEXT("ROT %+.0f"), Sys.rot));
		Y += 74 * Scale;

		Row(TEXT("Over ground"), FString::Printf(TEXT("%.1f kt  %s"), V.sog / ss::kKnot, V.sog > 0.15 ? *Degrees(V.cog) : TEXT("---")));
		if (Sys.cfg->telegraph)
			Row(TEXT("Telegraph"), UTF8_TO_TCHAR(ss::kTelegraph[FMath::Clamp(Sys.order, 0, ss::kTelegraphSteps - 1)].name), kTraffic);
		else
			Row(TEXT("Throttle"), FString::Printf(TEXT("%+.0f %%"), V.throttleCmd * 100), kTraffic);
		const double Rudder = ss::Rad2Deg(V.steer);
		Row(TEXT("Rudder"), FString::Printf(TEXT("%.0f° %s"), FMath::Abs(Rudder), Rudder > 0.5 ? TEXT("stbd") : Rudder < -0.5 ? TEXT("port") : TEXT("")));

		FString Engines;
		for (const ss::Engine& E : Sys.engines)
			Engines += E.state == ss::EngineState::Running ? FString::Printf(TEXT("%.0f "), E.rpm)
				: FString(E.state == ss::EngineState::Starting ? TEXT("start ") : TEXT("off "));
		Row(TEXT("Engines"), Engines + TEXT("rpm"));
		Row(TEXT("Fuel"), FString::Printf(TEXT("%.0f %%"), 100 * Sys.fuel / Sys.cfg->fuelLitres));

		const FString Autopilot = Sys.ap.mode == ss::ApMode::Off ? FString(TEXT("off"))
			: Sys.ap.mode == ss::ApMode::Nav ? TEXT("NAV, steering ") + Degrees(Sys.ap.course) : TEXT("holding ") + Degrees(Sys.ap.course);
		Row(TEXT("Autopilot"), Autopilot, Sys.ap.mode == ss::ApMode::Off ? kDim : kTraffic);
		const TCHAR* Anchor = Sys.anchor.state == ss::AnchorState::Up ? TEXT("up") : Sys.anchor.state == ss::AnchorState::Down ? TEXT("down") : TEXT("weighing");
		Row(TEXT("Anchor"), Anchor, Sys.anchor.state == ss::AnchorState::Up ? kDim : kAmber);
		Rule();

		const bool bShallow = Sys.underKeel < V.draft * 0.3 + 0.5;
		Row(TEXT("Under keel"), FString::Printf(TEXT("%.1f m   depth %.1f"), Sys.underKeel, Sys.depth), bShallow ? kRed : kInk);
		Row(TEXT("Draught"), FString::Printf(TEXT("%.1f m   %s"), V.draft, V.load >= 1 ? TEXT("full load") : V.load <= 0 ? TEXT("in ballast") : TEXT("part laden")));
		const ss::Flooding& Flood = V.flooding;
		if (Flood.sunk) Row(TEXT("Flooding"), TEXT("SUNK   R to raise her"), kRed);
		else if (Flood.Holed() || Flood.volume > 1)
		{
			// Tonnes in, and how fast it is coming in less what the pumps take (per minute).
			const double Net = (Flood.inflow - Flood.pumping) * 60 * ss::kRho / 1000;
			Row(TEXT("Flooding"), FString::Printf(TEXT("%.0f t  %+.0f t/min%s"), Flood.Tonnes(), Net, Flood.engines < 0.5 ? TEXT("  ENGINE ROOM") : TEXT("")),
				Net > 0 || Flood.engines < 0.5 ? kRed : kAmber);
		}
		double CX = 0, CZ = 0;
		World.CurrentAt(V.pos.x, V.pos.z, CX, CZ);
		const double Drift = std::hypot(CX, CZ);
		Row(TEXT("Current"), Drift > 0.05 ? FString::Printf(TEXT("%.1f kt to %s"), Drift / ss::kKnot, *Degrees(ss::Rad2Deg(std::atan2(CX, -CZ)))) : FString(TEXT("none")));
		Rule();

		const ss::WxLocal& Here = Session.Here;
		const int32 Hours = static_cast<int32>(Session.Hour()), Minutes = static_cast<int32>((Session.Hour() - Hours) * 60);
		Row(TEXT("Time"), FString::Printf(TEXT("%02d:%02d   %s%s"), Hours, Minutes, *Session.WeatherName(),
			Session.WxRate == 1 ? TEXT("") : Session.WxRate == 0 ? TEXT("  (stopped)") : *FString::Printf(TEXT("  x%.0f"), Session.WxRate)));
		Row(TEXT("Wind"), FString::Printf(TEXT("%.0f kt from %s"), Here.windSpeed / ss::kKnot, *Degrees(Here.windFrom)), Here.squall > 0.3 ? kAmber : kInk);
		Row(TEXT("Visibility"), FString(UTF8_TO_TCHAR(ss::WxVisibilityText(Here.visibility).c_str())) + TEXT("   ") + UTF8_TO_TCHAR(ss::WxConditions(Here).c_str()),
			Here.visibility < 3704 ? kAmber : kInk);
		Row(TEXT("Sea"), FString::Printf(TEXT("%.1f m here%s"), Session.Sea.SignificantHeight() * Session.CurrentBoat().Shelter,
			Session.bWxChanging ? TEXT("") : *(FString(TEXT(", ")) + UTF8_TO_TCHAR(ss::kSeaPresets[Session.SeaPreset].name))));

		const FSimBoat& Boat = Session.CurrentBoat();
		Row(TEXT("VHF"), FString(TEXT("ch ")) + UTF8_TO_TCHAR(ss::kVhfChannels[Boat.VhfChannel].name) + (Boat.bDualWatch ? TEXT("   + 16") : TEXT("")));
		Rule();

		if (bDraw)
		{
			Say(LatLon(V.pos.x, V.pos.z), Left, Y, 13.5f, kDim, EFace::Mono);
			Say(UTF8_TO_TCHAR(World.ZoneAt(V.pos.x, V.pos.z).c_str()), Left, Y + 19 * Scale, 15, kInk, EFace::Bold);
		}
		Y += 38 * Scale;
		// The waypoint set on the map: how far, which way, and when at this speed.
		if (Session.bWaypoint)
		{
			const double DX = Session.Waypoint.x - V.pos.x, DZ = Session.Waypoint.z - V.pos.z;
			const double Nm = std::hypot(DX, DZ) / 1852, Kts = V.speed / ss::kKnot;
			FString Eta;
			if (Kts > 1)
			{
				const double H = Nm / Kts;
				Eta = H >= 1 ? FString::Printf(TEXT(" %dh%02d"), static_cast<int32>(H), FMath::RoundToInt(FMath::Fmod(H, 1.0) * 60))
					: FString::Printf(TEXT(" %dmin"), FMath::RoundToInt(H * 60));
			}
			Row(TEXT("Waypoint"), (Nm < 10 ? FString::Printf(TEXT("%.2f nm "), Nm) : FString::Printf(TEXT("%.1f nm "), Nm)) + Degrees(ss::Rad2Deg(std::atan2(DX, -DZ))) + Eta, kWaypoint);
		}
		Y += 4 * Scale;
	};

	Body();
	Panel(X, 16 * Scale, W, Y - 16 * Scale);
	bDraw = true;
	Body();
}

void AShipHUD::Alarms(AShipGameMode& Game)
{
	ss::Vessel& V = Game.Session.Current();
	const ss::Systems& Sys = V.systems;
	float Y = AlarmsTop;
	const float Mid = Canvas->SizeX * 0.5f;
	// Each alarm a red pill, a caution an amber one, stacked down the middle.
	const auto Alert = [&](const FString& Text, float Size, const FLinearColor& Colour) {
		const float W = WidthAs(Text, Size, EFace::Bold) + 40 * Scale, H = (Size + 12) * Scale;
		Pill(Mid - W / 2, Y, W, H, Colour);
		Say(Text, Mid, Y + 5 * Scale, Size, Colour, EFace::Bold, 0);
		Y += H + 6 * Scale;
	};
	for (const std::string& Alarm : Sys.alarms) Alert(UTF8_TO_TCHAR(Alarm.c_str()), 19, kRed);
	if (V.deckWater.Tonnes() > 0.5) Alert(FString::Printf(TEXT("%.0f t of water on deck"), V.deckWater.Tonnes()), 17, kAmber);
	// The console shows messages itself.
	const bool bConsole = Console && Game.ConsoleUp();
	if (Sys.messageT > 0 && !bConsole)
	{
		const FString Message = UTF8_TO_TCHAR(Sys.message.c_str());
		const float W = WidthAs(Message, 21, EFace::Bold) + 44 * Scale, H = 36 * Scale, MY = Canvas->SizeY * 0.72f;
		ShipStyle::FPanelLook Look = ShipStyle::Glass(Scale);
		Look.Radius = H / 2;
		ShipStyle::Panel(Canvas, Mid - W / 2, MY - 6 * Scale, W, H, Look);
		Say(Message, Mid, MY, 21, kInk, EFace::Bold, 0);
	}
	// What a weather key just did, wrapped in a panel.
	if (Game.WeatherNoteLeft > 0 && !Game.WeatherNote.IsEmpty())
	{
		const TArray<FString> Rows = Wrapped(Game.WeatherNote, 78);
		const float W = 620 * Scale, H = (Rows.Num() * 22 + 14) * Scale;
		const float X = Mid - W * 0.5f;
		float NoteY = bConsole ? Console->Top() - H - 26 * Scale : Canvas->SizeY * 0.62f;
		Panel(X, NoteY, W, H);
		NoteY += 7 * Scale;
		for (const FString& Row : Rows)
		{
			Say(Row, X + 16 * Scale, NoteY, 16, kInk, EFace::Body);
			NoteY += 22 * Scale;
		}
	}
}

void AShipHUD::Help(AShipGameMode& Game)
{
	const float X = 16 * Scale;
	// "H help" in the corner, the H in a little key cap.
	const auto Hint = [&]() {
		const float Y = Canvas->SizeY - 34 * Scale, Cap = 20 * Scale;
		ShipStyle::RoundRect(Canvas, X + 4 * Scale, Y, Cap, Cap, 4 * Scale, ShipStyle::Hex(0x07131f, 0.6f));
		ShipStyle::RoundEdge(Canvas, X + 4 * Scale, Y, Cap, Cap, 4 * Scale, FMath::Max(1.f, Scale), ShipStyle::Hex(0xc4e9ff, 0.4f));
		Say(TEXT("H"), X + 4 * Scale + Cap / 2, Y + 1 * Scale, 15, kInk, EFace::Bold, 0);
		Say(TEXT("help"), X + 4 * Scale + Cap + 8 * Scale, Y + 1 * Scale, 15, kDim, EFace::Body);
	};
	// The keys, in the fixed-width face so their columns line up, in a panel that fits them.
	const auto KeyPanel = [&](const TCHAR* const* Rows, int32 Count, const TCHAR* Title) {
		const float Step = 18 * Scale, Size = 13.5f;
		float Wide = WidthAs(Title, 12.5f, EFace::Label);
		for (int32 I = 0; I < Count; I++) Wide = FMath::Max(Wide, WidthAs(Rows[I], Size, EFace::Mono));
		const float W = Wide + 32 * Scale, H = Count * Step + 44 * Scale;
		float Y = Canvas->SizeY - H - 16 * Scale;
		Panel(X, Y, W, H);
		Say(Title, X + 16 * Scale, Y + 10 * Scale, 12.5f, kTraffic, EFace::Label);
		Y += 32 * Scale;
		for (int32 I = 0; I < Count; I++)
		{
			Say(Rows[I], X + 16 * Scale, Y, Size, kInk, EFace::Mono);
			Y += Step;
		}
	};
	if (Game.Car && !Game.bOnFoot)
	{
		const ss::Car& Drive = Game.Car->Motion;
		const float Left = Canvas->SizeX - 234*Scale, Top = Canvas->SizeY - 122*Scale;
		Panel(Left, Top, 214*Scale, 102*Scale);
		const int32 Speed = FMath::RoundToInt(std::hypot(Drive.speed, Drive.lateral) * 2.23694);
		const FString Gear = Drive.speed < -.1 ? TEXT("R") : FString::Printf(TEXT("D%d"), Drive.gear);
		Say(TEXT("CAYO   /   GT"), Left+16*Scale, Top+11*Scale, 13, kTraffic, EFace::Label);
		Say(Gear, Left+196*Scale, Top+11*Scale, 15, kInk, EFace::Bold, 1);
		Say(FString::FromInt(Speed), Left+14*Scale, Top+29*Scale, 45, kInk, EFace::Bold);
		Say(TEXT("MPH"), Left+196*Scale, Top+53*Scale, 15, kDim, EFace::Label, 1);
		for (int32 I = 0; I < 24; I++)
			ShipStyle::RoundRect(Canvas, Left+(16+I*7.65f)*Scale, Top+84*Scale, 6*Scale, 5*Scale, Scale,
				I*300 < Drive.rpm ? (I >= 20 ? kRed : kTraffic) : ShipStyle::Hex(0xffffff,.16f));
		if (!Game.bHelp) { Hint(); return; }
		const TCHAR* Driving[] = {
			TEXT("W  accelerate     S  brake / reverse"),
			TEXT("A D  steer        Space  handbrake"),
			TEXT("V  camera         mouse  orbit"),
			TEXT("F  get out        R  reset"),
			TEXT("Tab  boat         H  hide help"),
		};
		KeyPanel(Driving, UE_ARRAY_COUNT(Driving), TEXT("DRIVING"));
		return;
	}
	// On foot: walking keys, and what Tab would do in the middle near the bottom.
	if (Game.bOnFoot)
	{
		if (!Game.WalkPrompt.IsEmpty())
		{
			const float W = WidthAs(Game.WalkPrompt, 17, EFace::Bold) + 44 * Scale, H = 36 * Scale;
			ShipStyle::FPanelLook Look = ShipStyle::Glass(Scale);
			Look.Radius = H / 2;
			Look.Rim = ShipStyle::Hex(0x4fd8ff, 0.7f);
			Look.RimLow = ShipStyle::Hex(0x4fd8ff, 0.3f);
			ShipStyle::Panel(Canvas, (Canvas->SizeX - W) / 2, Canvas->SizeY - 94 * Scale, W, H, Look);
			Say(Game.WalkPrompt, Canvas->SizeX / 2, Canvas->SizeY - 87 * Scale, 17, kInk, EFace::Bold, 0);
		}
		if (!Game.bHelp)
		{
			Hint();
			return;
		}
		if (Game.Car)
		{
			const TCHAR* Street[] = {
				TEXT("W A S D  walk     Shift  run"),
				TEXT("F  drive          Space  jump"),
				TEXT("V  camera         mouse  look"),
				TEXT("Tab  boat         R  reset"),
				TEXT("Esc  menu         H  hide help"),
			};
			KeyPanel(Street, UE_ARRAY_COUNT(Street), TEXT("OCEAN DRIVE"));
			return;
		}
		const TCHAR* Walk[] = {
			TEXT("W A S D  walk     Shift  run"),
			TEXT("Space  jump       mouse  look"),
			TEXT("V  first / third person   wheel  zoom"),
			TEXT("Tab  take the helm (when near it)"),
			TEXT("M  map   Esc  menu   H  help"),
		};
		KeyPanel(Walk, UE_ARRAY_COUNT(Walk), TEXT("ON FOOT"));
		return;
	}
	if (!Game.bHelp)
	{
		Hint();
		return;
	}
	const TCHAR* Keys[] = {
		TEXT("Tab  leave the helm and walk about"),
		TEXT("W / S    throttle (ships: telegraph)"),
		TEXT("A / D    wheel          X  centre it"),
		TEXT("Q / E    bow thruster   Z  stop"),
		TEXT("T  autopilot   [ ]  course"),
		TEXT("G  anchor   I  engines   R  right the boat"),
		TEXT("1-5  boats   M  map   H  help"),
		TEXT("V  chase / helm / top / Ocean Drive"),
		TEXT("B  bridge console   C radar/chart   ; ' range"),
		TEXT(", .  wind     K  sea state     N  traffic"),
		TEXT("Y  weather   U  weather clock   O  time of day"),
		TEXT("L  lights (on a job: lines)   J  sound volume"),
		TEXT("P  jobs: docking and towing"),
		TEXT("Space  horn   6 7 8 9  sound signals"),
		TEXT("- =  VHF channel   0  ch 16   F  dual watch"),
		TEXT("Drag to look, wheel to zoom"),
	};
	KeyPanel(Keys, UE_ARRAY_COUNT(Keys), TEXT("KEYS"));
}

// North up, the player's boat in the middle.
void AShipHUD::Chart(AShipGameMode& Game)
{
	const double Ranges[] = {600, 2500, 12000};
	const double Range = Ranges[FMath::Clamp(Game.MapZoom, 0, 2)];
	const float Size = 260 * Scale;
	const FVector2D Min(Canvas->SizeX - Size - 16 * Scale, Canvas->SizeY - Size - 16 * Scale);
	const FBox2D Box(Min, Min + FVector2D(Size, Size));
	const FVector2D Centre = Box.GetCenter();
	const double PerMetre = Size / (2 * Range);
	// Deep chart water under glass.
	{
		ShipStyle::FPanelLook Look = ShipStyle::Glass(Scale);
		Look.Top = ShipStyle::Hex(0x0b2b40, 0.84f);
		Look.Bottom = ShipStyle::Hex(0x05192a, 0.88f);
		ShipStyle::Panel(Canvas, Min.X, Min.Y, Size, Size, Look);
	}

	FShipSession& Session = Game.Session;
	const ss::Vessel& Own = Session.Current();
	const auto At = [&](double X, double Z) { return Centre + FVector2D(X - Own.pos.x, Z - Own.pos.z) * PerMetre; };
	const auto Draw = [&](FVector2D A, FVector2D B, const FLinearColor& Colour, float Thick) {
		if (Clip(A, B, Box)) DrawLine(A.X, A.Y, B.X, B.Y, Colour, Thick);
	};

	const FLinearColor Land(0.62f, 0.55f, 0.36f);
	for (const ss::CoastPoly& Poly : ShipData::World().coast)
	{
		if (Poly.maxX < Own.pos.x - Range || Poly.minX > Own.pos.x + Range || Poly.maxZ < Own.pos.z - Range || Poly.minZ > Own.pos.z + Range) continue;
		const size_t N = Poly.pts.size() / 2;
		if (N < 3) continue;
		FVector2D Last = At(Poly.pts[0], Poly.pts[1]);
		for (size_t I = 1; I <= N; I++)
		{
			const FVector2D Next = At(Poly.pts[(I % N) * 2], Poly.pts[(I % N) * 2 + 1]);
			if (I < N && FVector2D::DistSquared(Last, Next) < 4) continue;
			Draw(Last, Next, Land, 1.5f);
			Last = Next;
		}
	}
	for (const ss::Buoy& Buoy : ShipData::World().buoys)
	{
		const FVector2D P = At(Buoy.x, Buoy.z);
		if (!Box.IsInside(P)) continue;
		const FLinearColor Colour = Buoy.type == "red" ? kRed : Buoy.type == "green" ? kGood : kInk;
		DrawRect(Colour, P.X - 2 * Scale, P.Y - 2 * Scale, 4 * Scale, 4 * Scale);
	}
	// The channel marks and lighthouses.
	for (const ss::NavAid& Mark : ShipData::World().navaids)
	{
		const FVector2D P = At(Mark.x, Mark.z);
		if (!Box.IsInside(P)) continue;
		using C = ss::NavAid::Colour;
		const FLinearColor Colour = Mark.colour == C::Red ? kRed : Mark.colour == C::Green ? kGood
			: Mark.colour == C::Yellow ? FLinearColor(1.f, 0.82f, 0.25f) : kInk;
		const float Side = (Mark.kind == ss::NavAid::Kind::Lighthouse ? 5.f : 3.f) * Scale;
		DrawRect(Colour, P.X - Side / 2, P.Y - Side / 2, Side, Side);
	}
	// A hull to scale, but never too small to see.
	const auto Hull = [&](double X, double Z, double Heading, double Length, const FLinearColor& Colour) {
		const FVector2D P = At(X, Z);
		if (!Box.IsInside(P)) return;
		const double H = ss::Deg2Rad(Heading);
		const FVector2D F(std::sin(H), -std::cos(H)), R(-F.Y, F.X);
		const double Half = FMath::Max(7.0 * Scale, Length * 0.5 * PerMetre);
		const double Wide = Half * 0.36;
		const FVector2D Bow = P + F * Half, Port = P - F * Half - R * Wide, Starboard = P - F * Half + R * Wide;
		Draw(Bow, Port, Colour, 1.5f);
		Draw(Port, Starboard, Colour, 1.5f);
		Draw(Starboard, Bow, Colour, 1.5f);
	};
	// The traffic, each with where she will be in six minutes.
	for (const auto& Ship : Session.Traffic.ships)
	{
		Hull(Ship->x, Ship->z, Ship->heading, Ship->T->L, kTraffic);
		const FVector2D P = At(Ship->x, Ship->z);
		if (Ship->speed > 0.5 && Box.IsInside(P)) Draw(P, At(Ship->x + Ship->vx * 360, Ship->z + Ship->vz * 360), kTraffic * 0.7f, 1.f);
	}
	for (int32 I = 0; I < static_cast<int32>(Session.Boats.size()); I++)
	{
		const ss::Vessel& V = *Session.Boats[I].Vessel;
		Hull(V.pos.x, V.pos.z, V.Heading(), V.def->L, I == Session.Active ? kAmber : kDim);
	}
	// The job's berth (a bar along the pier face) or anchorage (a dashed ring).
	// Their names beside them, up and to the right, when zoomed in enough to read (as mapdraw.js).
	const bool bMarkNames = PerMetre / Scale > 0.05;
	if (Session.Job.Mission)
		for (const ss::Mark& Mark : Session.Job.Mission->marks)
		{
			const FVector2D P = At(Mark.x, Mark.z);
			if (Mark.r > 0)
			{
				const double Round = FMath::Max(6.0 * Scale, Mark.r * PerMetre);
				const auto Ring = [&](int32 I) {
					const double A = 2 * ss::kPi * I / 32;
					return P + FVector2D(std::cos(A), std::sin(A)) * Round;
				};
				for (int32 I = 0; I < 32; I += 2) Draw(Ring(I), Ring(I + 1), kBerth, 2 * Scale);
				if (bMarkNames && Box.IsInside(P)) Say(FString(UTF8_TO_TCHAR(Mark.label.c_str())).ToUpper(), P.X + 8 * Scale, P.Y - 18 * Scale, 12, kBerth, EFace::Label);
				continue;
			}
			const double H = ss::Deg2Rad(Mark.heading);
			const FVector2D Along = FVector2D(std::sin(H), -std::cos(H)) * FMath::Max(5.0 * Scale, Mark.length * 0.5 * PerMetre);
			Draw(P - Along, P + Along, kBerth, 4 * Scale);
			if (bMarkNames && Box.IsInside(P)) Say(FString(UTF8_TO_TCHAR(Mark.label.c_str())).ToUpper(), P.X + 8 * Scale, P.Y - 18 * Scale, 12, kBerth, EFace::Label);
		}
	// The waypoint: a dashed line to it, and its diamond (on the rim when off the chart).
	if (Session.bWaypoint)
	{
		const FVector2D Me = At(Own.pos.x, Own.pos.z);
		FVector2D Wp = At(Session.Waypoint.x, Session.Waypoint.z);
		const FVector2D Way = Wp - Me;
		const double Len = Way.Size();
		for (double D = 0; D < Len; D += 11 * Scale) Draw(Me + Way * (D / Len), Me + Way * (FMath::Min(Len, D + 6 * Scale) / Len), kWaypoint, 2 * Scale);
		const FBox2D Inside(Min + FVector2D(9, 9) * Scale, Box.Max - FVector2D(9, 9) * Scale);
		if (!Inside.IsInside(Wp) && Len > 0)
		{
			double T = 1;
			const FVector2D D = Way / Len;
			if (D.X > 1e-6) T = FMath::Min(T, (Inside.Max.X - Me.X) / Way.X);
			if (D.X < -1e-6) T = FMath::Min(T, (Inside.Min.X - Me.X) / Way.X);
			if (D.Y > 1e-6) T = FMath::Min(T, (Inside.Max.Y - Me.Y) / Way.Y);
			if (D.Y < -1e-6) T = FMath::Min(T, (Inside.Min.Y - Me.Y) / Way.Y);
			Wp = Me + Way * T;
		}
		const float R = 7 * Scale;
		const FVector2D Tip[] = {Wp + FVector2D(0, -R), Wp + FVector2D(R, 0), Wp + FVector2D(0, R), Wp + FVector2D(-R, 0)};
		FCanvasTriangleItem Top(Tip[0], Tip[1], Tip[3], GWhiteTexture), Bottom(Tip[1], Tip[2], Tip[3], GWhiteTexture);
		Top.SetColor(kWaypoint);
		Bottom.SetColor(kWaypoint);
		Canvas->DrawItem(Top);
		Canvas->DrawItem(Bottom);
	}
	Say(FString::Printf(TEXT("N UP  ·  %.1f NM ACROSS  ·  SHIFT M"), 2 * Range / 1852), Min.X + 12 * Scale, Min.Y + 9 * Scale, 11.5f, kDim, EFace::Label);
}

// Top right: the ship that matters most (the soonest close approach, else
// the nearest within six miles), what the Rules ask of you, and her signals.
void AShipHUD::Traffic(AShipGameMode& Game)
{
	FShipSession& Session = Game.Session;
	const ss::Vessel& Own = Session.Current();
	// As the traffic sees your boats: at anchor, or what a job makes them (a
	// dead ship not under command, a tug towing restricted).
	const ss::Mission* Mission = Session.Job.Mission.get();
	const auto StatusOf = [Mission](const ss::Vessel& V) {
		ss::NavStatus Status = V.systems.anchor.state != ss::AnchorState::Up ? ss::NavStatus::Anchored : ss::NavStatus::Power;
		if (Mission) Mission->StatusOf(V, Status);
		return Status;
	};
	const ss::Mover Me{Own.pos.x, Own.pos.z, Own.vel.x, Own.vel.z, Own.Heading(), StatusOf(Own)};
	constexpr double kMile = 1852;

	if (HeldBoat != Session.Active)
	{
		HeldBoat = Session.Active;
		Held.Reset();
	}
	FString Name;
	ss::Encounter Best;
	bool bAny = false, bRisky = false;
	int32 BestId = 0;
	const double Seeing = Session.Here.visibility;
	const auto Unseen = [Seeing](const ss::Encounter& E) { return Seeing < 3704 && E.range > Seeing; };
	const auto Consider = [&](int32 Id, const ss::Mover& Other, const FString& Called) {
		const ss::Encounter E = ss::EncounterOf(Me, Other);
		const ss::HeldEncounter* Old = Held.Find(Id);
		ss::HeldEncounter Kept = Old ? *Old : ss::HeldEncounter();
		// Who gives way is judged once you can see her.
		if (!Unseen(E) && ss::HoldEncounter(Kept, Old != nullptr, Me, Other, E)) Held.Add(Id, Kept);
		else Held.Remove(Id);
		if (E.range > 6 * kMile) return;
		const bool bRisk = E.cpa < 0.5 * kMile && E.tcpa > 0 && E.tcpa < 1200;
		const bool bBetter = !bAny || (bRisk && !bRisky) || (bRisk == bRisky && (bRisk ? E.tcpa < Best.tcpa : E.range < Best.range));
		if (!bBetter) return;
		bAny = true;
		bRisky = bRisk;
		Best = E;
		BestId = Id;
		Name = Called;
	};
	for (int32 I = 0; I < static_cast<int32>(Session.Boats.size()); I++)
	{
		const ss::Vessel& V = *Session.Boats[I].Vessel;
		// The job's dead ship is the work in hand, not traffic to keep clear of.
		if (I == Session.Active || (Mission && &V == Mission->Casualty())) continue;
		Consider(-1 - I, {V.pos.x, V.pos.z, V.vel.x, V.vel.z, V.Heading(), StatusOf(V)}, UTF8_TO_TCHAR(V.def->name.c_str()));
	}
	for (const auto& Ship : Session.Traffic.ships)
		Consider(Ship->id, {Ship->x, Ship->z, Ship->vx, Ship->vz, Ship->heading, Ship->status},
			FString::Printf(TEXT("%s (%s)"), UTF8_TO_TCHAR(Ship->name.c_str()), UTF8_TO_TCHAR(Ship->T->label)));

	const float W = 440 * Scale, X = Canvas->SizeX - W - 16 * Scale;
	const float Left = X + 14 * Scale;
	float Y = 16 * Scale;
	const float H = (bRisky ? 108 : 86) * Scale;
	Panel(X, Y, W, H);
	const bool bDanger = bAny && Best.cpa < 0.25 * kMile && Best.tcpa > 0 && Best.tcpa < 1200;
	// A strip down the left edge when a ship needs watching: amber, red when close.
	if (bRisky) ShipStyle::RoundRect(Canvas, X + 5 * Scale, Y + 10 * Scale, 3 * Scale, H - 20 * Scale, 1.5f * Scale, bDanger ? kRed : kAmber);
	Y += 10 * Scale;
	Say(FString::Printf(TEXT("TRAFFIC  ·  %s  ·  %d SHIPS  ·  N"), *FString(UTF8_TO_TCHAR(ss::kDensityNames[Session.Density])).ToUpper(),
		static_cast<int32>(Session.Traffic.ships.size())), Left, Y, 12.5f, kDim, EFace::Label);
	Y += 21 * Scale;
	if (!bAny) Say(TEXT("Nothing within 6 miles"), Left, Y, 16, kDim, EFace::Body);
	else
	{
		Say(Name, Left, Y, 17, kInk, EFace::Bold);
		Y += 23 * Scale;
		const FString Closest = Best.tcpa > 0 ? FString::Printf(TEXT("CPA %.2f nm in %.0f min"), Best.cpa / kMile, Best.tcpa / 60) : FString(TEXT("opening"));
		Say(FString::Printf(TEXT("%s   %.2f nm   %s"), *Degrees(Best.bearing), Best.range / kMile, *Closest), Left, Y, 15, bDanger ? kRed : kTraffic, EFace::Mono);
		if (bRisky)
		{
			Y += 22 * Scale;
			const ss::HeldEncounter* Kept = Held.Find(BestId);
			const ss::Encounter& First = Kept ? Kept->e : Best;
			const bool bAct = Unseen(Best) || First.role == ss::EncounterRole::GiveWay || First.role == ss::EncounterRole::Both;
			const std::string Says = Unseen(Best) ? ss::DescribeRestricted(Best) : ss::DescribeEncounter(First);
			Say(UTF8_TO_TCHAR(Says.c_str()), Left, Y, 15, bAct ? kAmber : kDim, EFace::Body);
		}
	}

	// Her whistle signals, newest last.
	float NoteY = (bRisky ? 134 : 112) * Scale;
	const float RightEdge = Canvas->SizeX - 16 * Scale;
	for (const FTrafficNote& Note : Session.Notes)
	{
		// Long ones (radio calls) run to more lines.
		const TArray<FString> Rows = Wrapped(Note.Text, 72);
		float Wide = 0;
		for (const FString& Row : Rows) Wide = FMath::Max(Wide, WidthAs(Row, 14, EFace::Body) + 28 * Scale);
		ShipStyle::FPanelLook Look = ShipStyle::Glass(Scale);
		Look.Radius = 8 * Scale;
		if (Note.bToYou) Look.Rim = ShipStyle::Hex(0xffb547, 0.6f);
		ShipStyle::Panel(Canvas, RightEdge - Wide, NoteY, Wide, (Rows.Num() * 19 + 9) * Scale, Look);
		for (const FString& Row : Rows)
		{
			Say(Row, RightEdge - Wide + 14 * Scale, NoteY + 5 * Scale, 14, Note.bToYou ? kAmber : kInk, EFace::Body);
			NoteY += 19 * Scale;
		}
		NoteY += 13 * Scale;
	}
}
