#include "ShipHUD.h"

#include "ShipMenu.h"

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
	const FLinearColor kInk(0.92f, 0.95f, 0.97f);
	const FLinearColor kDim(0.58f, 0.68f, 0.74f);
	const FLinearColor kAmber(1.f, 0.72f, 0.18f);
	const FLinearColor kRed(1.f, 0.28f, 0.22f);
	const FLinearColor kTraffic(0.35f, 0.85f, 1.f);
	const FLinearColor kBerth(1.f, 0.64f, 0.05f);
	const FLinearColor kGood(0.2f, 0.9f, 0.4f);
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
	DrawRect(FLinearColor(0.01f, 0.025f, 0.04f, 0.62f), X, Y, W, H);
}

void AShipHUD::Line(const FString& Text, float X, float Y, float Size, const FLinearColor& Colour, bool bCentre)
{
	const UFont* Font = GEngine->GetMediumFont();
	if (!Font) return;
	FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(Text), Font, Colour);
	const float Height = FMath::Max(1.f, Font->GetMaxCharHeight());
	Item.Scale = FVector2D(Size * Scale / Height);
	if (bCentre) Item.bCentreX = true;
	Item.EnableShadow(FLinearColor(0, 0, 0, 0.7f));
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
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
	Super::DrawHUD();
	AShipGameMode* Game = GetWorld()->GetAuthGameMode<AShipGameMode>();
	if (!Canvas || !Game || !Game->bReady) return;
	Scale = Canvas->SizeY / 900.f;
	if (Game->bMenuOpen && Menu)
	{
		Menu->Draw(*this, Canvas, *Game);
		return;
	}
	const bool bConsole = Console && Game->ConsoleUp();
	Instruments(*Game);
	Traffic(*Game);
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
	const UFont* Font = GEngine->GetMediumFont();
	if (!Font) return 0;
	float W = 0, H = 0;
	Canvas->StrLen(Font, Text, W, H);
	return W * Size * Scale / FMath::Max(1.f, Font->GetMaxCharHeight());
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
	Line(UTF8_TO_TCHAR(M.title.c_str()), Left, Y, 17, kInk);
	const FString Clock = FString(UTF8_TO_TCHAR(ss::FormatTime(M.time).c_str())) + TEXT(" / ") + UTF8_TO_TCHAR(ss::FormatTime(M.timeLimit).c_str());
	Line(Clock, X + W - 12 * Scale - TextWidth(Clock, 17), Y, 17, M.timeLimit - M.time < 120 ? kAmber : kInk);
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
		const float Wide = FMath::Min(W, TextWidth(Job.Message, 18) + 28 * Scale);
		Panel((Canvas->SizeX - Wide) * 0.5f, AlarmsTop, Wide, 32 * Scale);
		Line(Job.Message, Canvas->SizeX * 0.5f, AlarmsTop + 6 * Scale, 18, kAmber, true);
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
	};
	TArray<FRow> Rows;
	const auto Add = [&](const FString& Text, float Size, const FLinearColor& Colour, float Gap = 0) {
		for (const FString& Part : Fitted(Text, Inner, Size))
		{
			Rows.Add({Part, FString(), FString(), Size, Gap, Colour});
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
		Add(TEXT("Enter: take the helm   ·   P: back"), 19, kAmber, 14);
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
		Add(TEXT("Enter: try again   ·   P: free sailing"), 19, kAmber, 16);
	}

	float H = 36 * Scale;
	for (const FRow& Row : Rows) H += (Row.Size * 1.32f + Row.Gap) * Scale;
	const float X = (Canvas->SizeX - W) * 0.5f;
	float Y = FMath::Max(8.f, (Canvas->SizeY - H) * 0.5f);
	DrawRect(FLinearColor(0, 0, 0, 0.35f), 0, 0, Canvas->SizeX, Canvas->SizeY);
	DrawRect(FLinearColor(0.008f, 0.02f, 0.032f, 0.94f), X, Y, W, H);
	Y += 18 * Scale;
	const float Left = X + 28 * Scale;
	for (const FRow& Row : Rows)
	{
		Y += Row.Gap * Scale;
		if (Row.Stars >= 0)
			for (int32 I = 0; I < 3; I++) Star(Left + (18 + I * 44) * Scale, Y + 22 * Scale, 18 * Scale, I < Row.Stars);
		else
		{
			Line(Row.Text, Left, Y, Row.Size, Row.Colour);
			if (!Row.Detail.IsEmpty()) Line(Row.Detail, Left + 190 * Scale, Y, Row.Size, kDim);
			if (!Row.Right.IsEmpty()) Line(Row.Right, Left + Inner - TextWidth(Row.Right, Row.Size), Y, Row.Size, kInk);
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

	const float X = 16 * Scale, W = 330 * Scale;
	float Y = 16 * Scale;
	Panel(X, Y, W, (Session.bWaypoint ? 484 : 461) * Scale);
	const float Left = X + 14 * Scale, Right = X + 128 * Scale;
	Y += 10 * Scale;
	Line(UTF8_TO_TCHAR(V.def->name.c_str()), Left, Y, 22, kInk);
	Y += 34 * Scale;

	const auto Row = [&](const TCHAR* Label, const FString& Value, const FLinearColor& Colour = kInk) {
		Line(Label, Left, Y + 2 * Scale, 15, kDim);
		Line(Value, Right, Y, 18, Colour);
		Y += 23 * Scale;
	};

	Row(TEXT("Speed"), FString::Printf(TEXT("%.1f kt"), V.speed / ss::kKnot));
	Row(TEXT("Over ground"), FString::Printf(TEXT("%.1f kt  %s"), V.sog / ss::kKnot, V.sog > 0.15 ? *Degrees(V.cog) : TEXT("---")));
	Row(TEXT("Heading"), Degrees(V.Heading()) + FString::Printf(TEXT("   ROT %.0f°/min"), Sys.rot));
	if (Sys.cfg->telegraph)
		Row(TEXT("Telegraph"), UTF8_TO_TCHAR(ss::kTelegraph[FMath::Clamp(Sys.order, 0, ss::kTelegraphSteps - 1)].name), kAmber);
	else
		Row(TEXT("Throttle"), FString::Printf(TEXT("%+.0f %%"), V.throttleCmd * 100), kAmber);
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
	Row(TEXT("Autopilot"), Autopilot, Sys.ap.mode == ss::ApMode::Off ? kDim : kAmber);
	const TCHAR* Anchor = Sys.anchor.state == ss::AnchorState::Up ? TEXT("up") : Sys.anchor.state == ss::AnchorState::Down ? TEXT("down") : TEXT("weighing");
	Row(TEXT("Anchor"), Anchor, Sys.anchor.state == ss::AnchorState::Up ? kDim : kAmber);

	const bool bShallow = Sys.underKeel < V.def->T * 0.3 + 0.5;
	Row(TEXT("Under keel"), FString::Printf(TEXT("%.1f m   depth %.1f"), Sys.underKeel, Sys.depth), bShallow ? kRed : kInk);
	double CX = 0, CZ = 0;
	World.CurrentAt(V.pos.x, V.pos.z, CX, CZ);
	const double Drift = std::hypot(CX, CZ);
	Row(TEXT("Current"), Drift > 0.05 ? FString::Printf(TEXT("%.1f kt to %s"), Drift / ss::kKnot, *Degrees(ss::Rad2Deg(std::atan2(CX, -CZ)))) : FString(TEXT("none")));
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

	Y += 4 * Scale;
	Line(LatLon(V.pos.x, V.pos.z), Left, Y, 14, kDim);
	Y += 19 * Scale;
	Line(UTF8_TO_TCHAR(World.ZoneAt(V.pos.x, V.pos.z).c_str()), Left, Y, 15, kInk);
	// The waypoint set on the map: how far, which way, and when at this speed.
	if (Session.bWaypoint)
	{
		Y += 23 * Scale;
		const double DX = Session.Waypoint.x - V.pos.x, DZ = Session.Waypoint.z - V.pos.z;
		const double Nm = std::hypot(DX, DZ) / 1852, Kts = V.speed / ss::kKnot;
		FString Eta;
		if (Kts > 1)
		{
			const double H = Nm / Kts;
			Eta = H >= 1 ? FString::Printf(TEXT("  ETA %dh %02dm"), static_cast<int32>(H), FMath::RoundToInt(FMath::Fmod(H, 1.0) * 60))
				: FString::Printf(TEXT("  ETA %d min"), FMath::RoundToInt(H * 60));
		}
		Line(TEXT("Waypoint"), Left, Y + 2 * Scale, 15, kDim);
		Line((Nm < 10 ? FString::Printf(TEXT("%.2f nm  "), Nm) : FString::Printf(TEXT("%.1f nm  "), Nm)) + Degrees(ss::Rad2Deg(std::atan2(DX, -DZ))) + Eta, Right, Y, 18, kWaypoint);
	}
}

void AShipHUD::Alarms(AShipGameMode& Game)
{
	ss::Vessel& V = Game.Session.Current();
	const ss::Systems& Sys = V.systems;
	float Y = AlarmsTop;
	const float Mid = Canvas->SizeX * 0.5f;
	for (const std::string& Alarm : Sys.alarms)
	{
		Line(UTF8_TO_TCHAR(Alarm.c_str()), Mid, Y, 20, kRed, true);
		Y += 26 * Scale;
	}
	if (V.deckWater.Tonnes() > 0.5)
	{
		Line(FString::Printf(TEXT("%.0f t of water on deck"), V.deckWater.Tonnes()), Mid, Y, 18, kAmber, true);
		Y += 24 * Scale;
	}
	// The console shows messages itself.
	const bool bConsole = Console && Game.ConsoleUp();
	if (Sys.messageT > 0 && !bConsole) Line(UTF8_TO_TCHAR(Sys.message.c_str()), Mid, Canvas->SizeY * 0.72f, 22, kInk, true);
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
			Line(Row, X + 14 * Scale, NoteY, 16, kInk);
			NoteY += 22 * Scale;
		}
	}
}

void AShipHUD::Help(AShipGameMode& Game)
{
	const float X = 16 * Scale;
	// On foot: walking keys, and what Tab would do in the middle near the bottom.
	if (Game.bOnFoot)
	{
		if (!Game.WalkPrompt.IsEmpty())
		{
			const float W = TextWidth(Game.WalkPrompt, 17) + 36 * Scale;
			Panel((Canvas->SizeX - W) / 2, Canvas->SizeY - 92 * Scale, W, 34 * Scale);
			Line(Game.WalkPrompt, Canvas->SizeX / 2, Canvas->SizeY - 85 * Scale, 17, kInk, true);
		}
		if (!Game.bHelp)
		{
			Line(TEXT("H  help"), X + 4 * Scale, Canvas->SizeY - 30 * Scale, 15, kDim);
			return;
		}
		const TCHAR* Walk[] = {
			TEXT("W A S D  walk     Shift  run"),
			TEXT("Space  jump       mouse  look"),
			TEXT("V  first / third person   wheel  zoom"),
			TEXT("Tab  take the helm (when near it)"),
			TEXT("M  map   Esc  menu   H  help"),
		};
		const int32 N = UE_ARRAY_COUNT(Walk);
		float WY = Canvas->SizeY - (N * 19 + 28) * Scale;
		Panel(X, WY, 330 * Scale, (N * 19 + 14) * Scale);
		WY += 7 * Scale;
		for (const TCHAR* Key : Walk)
		{
			Line(Key, X + 14 * Scale, WY, 14, kInk);
			WY += 19 * Scale;
		}
		return;
	}
	if (!Game.bHelp)
	{
		Line(TEXT("H  help"), X + 4 * Scale, Canvas->SizeY - 30 * Scale, 15, kDim);
		return;
	}
	const TCHAR* Keys[] = {
		TEXT("Tab  leave the helm and walk about"),
		TEXT("W / S    throttle (ships: telegraph)"),
		TEXT("A / D    wheel          X  centre it"),
		TEXT("Q / E    bow thruster   Z  stop"),
		TEXT("T  autopilot   [ ]  course"),
		TEXT("G  anchor   I  engines   R  right the boat"),
		TEXT("1-5  boats   V  view   M  map   H  help"),
		TEXT("B  bridge console   C radar/chart   ; ' range"),
		TEXT(", .  wind     K  sea state     N  traffic"),
		TEXT("Y  weather   U  weather clock   O  time of day"),
		TEXT("L  lights (on a job: lines)   J  sound volume"),
		TEXT("P  jobs: docking and towing"),
		TEXT("Space  horn   6 7 8 9  sound signals"),
		TEXT("- =  VHF channel   0  ch 16   F  dual watch"),
		TEXT("Drag to look, wheel to zoom"),
	};
	const int32 Count = UE_ARRAY_COUNT(Keys);
	float Y = Canvas->SizeY - (Count * 19 + 28) * Scale;
	Panel(X, Y, 330 * Scale, (Count * 19 + 14) * Scale);
	Y += 7 * Scale;
	for (const TCHAR* Key : Keys)
	{
		Line(Key, X + 14 * Scale, Y, 14, kInk);
		Y += 19 * Scale;
	}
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
	DrawRect(FLinearColor(0.02f, 0.09f, 0.14f, 0.82f), Min.X, Min.Y, Size, Size);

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
		const FLinearColor Colour = Buoy.type == "red" ? kRed : Buoy.type == "green" ? FLinearColor(0.2f, 0.95f, 0.4f) : kInk;
		DrawRect(Colour, P.X - 2 * Scale, P.Y - 2 * Scale, 4 * Scale, 4 * Scale);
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
				if (bMarkNames && Box.IsInside(P)) Line(FString(UTF8_TO_TCHAR(Mark.label.c_str())).ToUpper(), P.X + 8 * Scale, P.Y - 18 * Scale, 12, kBerth);
				continue;
			}
			const double H = ss::Deg2Rad(Mark.heading);
			const FVector2D Along = FVector2D(std::sin(H), -std::cos(H)) * FMath::Max(5.0 * Scale, Mark.length * 0.5 * PerMetre);
			Draw(P - Along, P + Along, kBerth, 4 * Scale);
			if (bMarkNames && Box.IsInside(P)) Line(FString(UTF8_TO_TCHAR(Mark.label.c_str())).ToUpper(), P.X + 8 * Scale, P.Y - 18 * Scale, 12, kBerth);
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
	Line(FString::Printf(TEXT("N up · %.1f nm across · Shift M"), 2 * Range / 1852), Min.X + 8 * Scale, Min.Y + 6 * Scale, 13, kDim);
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
	Panel(X, Y, W, (bRisky ? 104 : 82) * Scale);
	Y += 8 * Scale;
	Line(FString::Printf(TEXT("Traffic %s · %d ships · N"), UTF8_TO_TCHAR(ss::kDensityNames[Session.Density]),
		static_cast<int32>(Session.Traffic.ships.size())), Left, Y, 14, kDim);
	Y += 21 * Scale;
	if (!bAny) Line(TEXT("Nothing within 6 miles"), Left, Y, 16, kDim);
	else
	{
		Line(Name, Left, Y, 17, kInk);
		Y += 23 * Scale;
		const FString Closest = Best.tcpa > 0 ? FString::Printf(TEXT("CPA %.2f nm in %.0f min"), Best.cpa / kMile, Best.tcpa / 60) : FString(TEXT("opening"));
		const bool bDanger = Best.cpa < 0.25 * kMile && Best.tcpa > 0 && Best.tcpa < 1200;
		Line(FString::Printf(TEXT("%s   %.2f nm   %s"), *Degrees(Best.bearing), Best.range / kMile, *Closest), Left, Y, 15, bDanger ? kRed : kInk);
		if (bRisky)
		{
			Y += 22 * Scale;
			const ss::HeldEncounter* Kept = Held.Find(BestId);
			const ss::Encounter& First = Kept ? Kept->e : Best;
			const bool bAct = Unseen(Best) || First.role == ss::EncounterRole::GiveWay || First.role == ss::EncounterRole::Both;
			const std::string Says = Unseen(Best) ? ss::DescribeRestricted(Best) : ss::DescribeEncounter(First);
			Line(UTF8_TO_TCHAR(Says.c_str()), Left, Y, 15, bAct ? kAmber : kDim);
		}
	}

	// Her whistle signals, newest last.
	float NoteY = (bRisky ? 130 : 108) * Scale;
	const float RightEdge = Canvas->SizeX - 16 * Scale;
	for (const FTrafficNote& Note : Session.Notes)
	{
		const UFont* Font = GEngine->GetMediumFont();
		if (!Font) break;
		// Long ones (radio calls) run to more lines.
		const TArray<FString> Rows = Wrapped(Note.Text, 72);
		const float Px = 14 * Scale / FMath::Max(1.f, Font->GetMaxCharHeight());
		float Wide = 0;
		for (const FString& Row : Rows)
		{
			float TW = 0, TH = 0;
			Canvas->StrLen(Font, Row, TW, TH);
			Wide = FMath::Max(Wide, TW * Px + 20 * Scale);
		}
		Panel(RightEdge - Wide, NoteY, Wide, (Rows.Num() * 19 + 5) * Scale);
		for (const FString& Row : Rows)
		{
			Line(Row, RightEdge - Wide + 10 * Scale, NoteY + 4 * Scale, 14, Note.bToYou ? kAmber : kInk);
			NoteY += 19 * Scale;
		}
		NoteY += 9 * Scale;
	}
}
