#include "ShipCockpit.h"

#include "ShipConsole.h"
#include "ShipData.h"
#include "ShipGameMode.h"

#include "CanvasItem.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"
#include "Rendering/SlateRenderer.h"

namespace
{
	// The browser's axes to Unreal's: a direction, and back.
	FVector Dir(double X, double Y, double Z) { return FVector(-Z, X, Y); }
	FVector Back(const FVector& V) { return FVector(V.Y, V.Z, -V.X); }

	/** A browser matrix (16 numbers, column by column, metres) as an Unreal transform. */
	FTransform ToTransform(const ss::Json& M)
	{
		const auto At = [&M](int32 Row, int32 Col) { return M.At(Col * 4 + Row).Num(); };
		const auto Apply = [&](const FVector& V) {  // the linear part on a browser vector
			return FVector(At(0, 0) * V.X + At(0, 1) * V.Y + At(0, 2) * V.Z, At(1, 0) * V.X + At(1, 1) * V.Y + At(1, 2) * V.Z,
				At(2, 0) * V.X + At(2, 1) * V.Y + At(2, 2) * V.Z);
		};
		const auto Column = [&](const FVector& UnrealAxis) {
			const FVector B = Apply(Back(UnrealAxis));
			return Dir(B.X, B.Y, B.Z);
		};
		const FVector T = ShipData::ToUE(At(0, 3), At(1, 3), At(2, 3));
		return FTransform(FMatrix(Column(FVector::XAxisVector), Column(FVector::YAxisVector), Column(FVector::ZAxisVector), T));
	}

	FVector AxisOf(const std::string& Name)
	{
		return Name == "x" ? Dir(1, 0, 0) : Name == "y" ? Dir(0, 1, 0) : Dir(0, 0, 1);
	}

	FLinearColor Css(const ss::Colour& C)
	{
		FLinearColor Out = FLinearColor::FromSRGBColor(FColor(FMath::RoundToInt(C.r * 255), FMath::RoundToInt(C.g * 255), FMath::RoundToInt(C.b * 255)));
		Out.A = C.a;
		return Out;
	}

	double SignalOf(const ss::CockpitData& D, const FName& Name)
	{
		static const FName Steer("steer"), Order("order"), Throttle("throttle"), Thruster("thruster"), Az0("az0"), Az1("az1"), Power("power");
		if (Name == Steer) return D.steerFrac;
		if (Name == Order) return D.order - 4;
		if (Name == Throttle) return D.thrCmd;
		if (Name == Thruster) return D.thruster;
		if (Name == Az0) return D.az.empty() ? 0 : D.az[0];
		if (Name == Az1) return D.az.size() < 2 ? 0 : D.az[1];
		if (Name == Power) return FMath::Abs(D.engine);
		return 0;
	}

	/** Letters on a canvas, as the console writes them: Y is the middle of the letters. */
	void Words(UCanvas* Canvas, const UFont* Font, const ss::Label& L, double Scale, const FVector2D& Origin)
	{
		const float Px = static_cast<float>(L.size * Scale);
		if (Px < 2) return;
		const FSlateFontInfo Info(Font, FMath::Max(1.f, Px * 0.75f), L.bold && !L.mono ? FName(TEXT("Bold")) : FName(TEXT("Regular")));
		const FString S = UTF8_TO_TCHAR(L.text.c_str());
		const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
		const FVector2D Extent(Measure->Measure(S, Info));
		const FVector2D Middle(Origin.X + L.x * Scale, Origin.Y + L.y * Scale);
		const FVector2D At(Middle.X - (L.align < 0 ? 0 : L.align == 0 ? Extent.X / 2 : Extent.X), Middle.Y - Extent.Y / 2);
		FCanvasTextItem Item(FVector2D(FMath::RoundToDouble(At.X), FMath::RoundToDouble(At.Y)), FText::FromString(S), Info, Css(L.colour));
		Item.BlendMode = SE_BLEND_Translucent;
		if (L.angle != 0)
		{
			const FVector Pivot(Middle.X, Middle.Y, 0);
			Canvas->Canvas->PushRelativeTransform(FTranslationMatrix(-Pivot) * FRotationMatrix(FRotator(0, FMath::RadiansToDegrees(L.angle), 0)) * FTranslationMatrix(Pivot));
			Canvas->DrawItem(Item);
			Canvas->Canvas->PopTransform();
			return;
		}
		Canvas->DrawItem(Item);
	}
}

AShipCockpit::AShipCockpit()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Base = CreateDefaultSubobject<USceneComponent>(TEXT("Model"));
	Base->SetupAttachment(RootComponent);
}

bool AShipCockpit::Build(const FString& Id, const FVector& Offset)
{
	const ss::Json& Layout = ShipData::Cockpits()[TCHAR_TO_UTF8(*Id)];
	if (Layout.type != ss::Json::Type::Obj) return false;
	// A helm borrowed from another boat sits somewhere else in this one.
	const ss::Json& Shift = Layout["shift"];
	const ss::Vec3 Moved(Shift.At(0).Num(), Shift.At(1).Num(), Shift.At(2).Num());
	Base->SetRelativeLocation(Offset + ShipData::ToUE(Moved));
	Roboto = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
	Mono = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/DroidSansMono.DroidSansMono"));

	const ss::Json& EyeAt = Layout["eye"];
	Eye = ss::Vec3(EyeAt.At(0).Num(), EyeAt.At(1).Num(), EyeAt.At(2).Num()) + Moved;
	Pitch = Layout["pitch"].Num(-0.05);
	bNeedsScope = Layout["scope"].Truthy();
	bNeedsChart = Layout["chart"].Truthy();

	const auto MeshComponent = [this](const FString& Name, USceneComponent* Parent) -> UStaticMeshComponent* {
		const FString Path = FString::Printf(TEXT("/Game/Boats/SM_%s.SM_%s"), *Name, *Name);
		UStaticMesh* Model = LoadObject<UStaticMesh>(nullptr, *Path);
		if (!Model) return nullptr;
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(Model);
		C->SetMobility(EComponentMobility::Movable);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetupAttachment(Parent);
		C->RegisterComponent();
		return C;
	};
	// (none of its own when the consoles are part of the boat's model)
	const std::string Consoles = Layout["mesh"].Str(TCHAR_TO_UTF8(*Id));
	if (!Consoles.empty()) Static = MeshComponent(FString(TEXT("cockpit_")) + UTF8_TO_TCHAR(Consoles.c_str()), Base);

	// The moving parts, each hung from its parent part or the model.
	const ss::Json& PartList = Layout["parts"];
	for (size_t I = 0; I < PartList.Size(); I++)
	{
		const ss::Json& P = PartList.At(I);
		const int32 Parent = static_cast<int32>(P["parent"].Num(-1));
		USceneComponent* Hang = PartMeshes.IsValidIndex(Parent) && PartMeshes[Parent] ? PartMeshes[Parent].Get() : Base.Get();
		UStaticMeshComponent* C = MeshComponent(UTF8_TO_TCHAR(P["mesh"].Str().c_str()), Hang);
		if (!C)
		{
			// Keep the numbering; a missing part leaves a pivot for its children.
			C = NewObject<UStaticMeshComponent>(this);
			C->SetupAttachment(Hang);
			C->RegisterComponent();
		}
		const FTransform Rest = ToTransform(P["m"]);
		C->SetRelativeTransform(Rest);
		PartMeshes.Add(C);
		Parts.Add({Rest.GetRotation(), AxisOf(P["axis"].Str()), FName(UTF8_TO_TCHAR(P["signal"].Str().c_str())), P["gain"].Num()});
	}

	// The screens: a quad each, showing a picture drawn for it.
	UMaterialInterface* Material = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Screen.M_Screen"));
	const ss::Json& ScreenList = Layout["screens"];
	for (size_t I = 0; I < ScreenList.Size(); I++)
	{
		const ss::Json& S = ScreenList.At(I);
		FScreen Screen;
		const ss::Json& F = S["face"];
		Screen.Spec.name = F.At(0).Str();
		for (size_t K = 1; K < F.Size(); K++)
		{
			const ss::Json& A = F.At(K);
			if (A.type == ss::Json::Type::Str) Screen.Spec.s.push_back(A.s);
			else if (A.type == ss::Json::Type::Num) Screen.Spec.n.push_back(A.n);
			else
				for (const ss::Json& X : A.items) Screen.Spec.n.push_back(X.Num());
		}
		const double W = S["w"].Num(), H = S["h"].Num();
		// Pixels as the browser's, but no wider than this: they are painted on the CPU.
		Screen.W = FMath::Min(720, static_cast<int32>(S["px"].Num(512)));
		Screen.H = FMath::Max(8, FMath::RoundToInt(Screen.W * H / W));
		Screen.Hz = S["hz"].Num(10);
		Screen.T = FMath::FRand() / Screen.Hz;
		Screen.bLit = S["lit"].Truthy();
		Screen.Glow = S["glow"].Num(1);
		Screen.bRound = S["round"].Truthy();
		Screens.Add(Screen);

		// The plane faces +z in its frame; its top left shows the picture's first pixel.
		const ss::Json& M = S["m"];
		const auto Corner = [&M](double X, double Y) {
			const auto At = [&M](int32 Row, int32 Col) { return M.At(Col * 4 + Row).Num(); };
			return ShipData::ToUE(At(0, 0) * X + At(0, 1) * Y + At(0, 3), At(1, 0) * X + At(1, 1) * Y + At(1, 3), At(2, 0) * X + At(2, 1) * Y + At(2, 3));
		};
		TArray<FVector> Verts = {Corner(-W / 2, H / 2), Corner(W / 2, H / 2), Corner(W / 2, -H / 2), Corner(-W / 2, -H / 2)};
		const FVector Normal = FVector::CrossProduct(Verts[1] - Verts[0], Verts[3] - Verts[0]).GetSafeNormal();
		TArray<FVector2D> UVs = {FVector2D(0, 0), FVector2D(1, 0), FVector2D(1, 1), FVector2D(0, 1)};
		TArray<int32> Faces = {0, 2, 1, 0, 3, 2};
		if (Screen.bRound)
		{
			constexpr int32 Sides = 48;
			Verts = {Corner(0, 0)};
			UVs = {FVector2D(0.5, 0.5)};
			Faces.Reset();
			for (int32 K = 0; K < Sides; K++)
			{
				const double A = 2 * PI * K / Sides, X = FMath::Cos(A) / 2, Y = FMath::Sin(A) / 2;
				Verts.Add(Corner(X * W, Y * H));
				UVs.Add(FVector2D(0.5 + X, 0.5 - Y));
				Faces.Append({0, 1 + K, 1 + (K + 1) % Sides});
			}
		}
		TArray<FVector> Normals;
		Normals.Init(Normal, Verts.Num());
		UProceduralMeshComponent* Quad = NewObject<UProceduralMeshComponent>(this);
		Quad->SetupAttachment(Base);
		Quad->RegisterComponent();
		Quad->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Quad->SetCastShadow(false);
		Quad->CreateMeshSection_LinearColor(0, Verts, Faces, Normals, UVs, {}, {}, false);
		if (Screen.bRound) Quad->SetVisibility(false);
		UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Material, this);
		Mat->SetScalarParameterValue(TEXT("Brightness"), 0);
		Quad->SetMaterial(0, Mat);
		ScreenMeshes.Add(Quad);
		ScreenMats.Add(Mat);
	}
	bBuilt = true;
	return true;
}

void AShipCockpit::Upload(const ss::Picture& P, TObjectPtr<UTexture2D>& Texture)
{
	if (!Texture || Texture->GetSizeX() != P.pw || Texture->GetSizeY() != P.ph)
	{
		Texture = UTexture2D::CreateTransient(P.pw, P.ph, PF_B8G8R8A8);
		Texture->SRGB = true;
		Texture->Filter = TF_Bilinear;
		Texture->NeverStream = true;
		Texture->UpdateResource();
	}
	const int32 Bytes = P.pw * P.ph * 4;
	uint8* Copy = static_cast<uint8*>(FMemory::Malloc(Bytes));
	FMemory::Memcpy(Copy, P.bgra.data(), Bytes);
	Texture->UpdateTextureRegions(0, 1, new FUpdateTextureRegion2D(0, 0, 0, 0, P.pw, P.ph), P.pw * 4, 4, Copy,
		[](uint8* Done, const FUpdateTextureRegion2D* Region) {
			FMemory::Free(Done);
			delete Region;
		});
}

void AShipCockpit::SetBrightness(double Day)
{
	for (int32 I = 0; I < Screens.Num(); I++)
	{
		const FScreen& S = Screens[I];
		ScreenMats[I]->SetScalarParameterValue(TEXT("Brightness"), static_cast<float>((S.bLit ? 0.4 + 0.38 * Day : 0.42 + 0.5 * Day) * S.Glow));
	}
}

void AShipCockpit::Sleep()
{
	if (!bAwake) return;
	bAwake = false;
	for (UMaterialInstanceDynamic* Mat : ScreenMats) Mat->SetScalarParameterValue(TEXT("Brightness"), 0);
	for (int32 I = 0; I < Screens.Num(); I++)
		if (Screens[I].bRound) ScreenMeshes[I]->SetVisibility(false);
	Targets.Reset();
	FaceTextures.Reset();
	ScopeTexture = ChartTexture = nullptr;
	Daylight = Gain = -1;
}

void AShipCockpit::Paint(int32 Index)
{
	const FScreen& S = Screens[Index];
	if (!ss::DrawFace(Face, S.Spec, S.W, S.H, Data)) return;
	if (Targets.Num() < Screens.Num())
	{
		Targets.SetNum(Screens.Num());
		FaceTextures.SetNum(Screens.Num());
	}
	Upload(Face.pic, FaceTextures[Index]);
	TObjectPtr<UTextureRenderTarget2D>& Target = Targets[Index];
	if (!Target)
	{
		Target = UKismetRenderingLibrary::CreateRenderTarget2D(this, S.W, S.H, RTF_RGBA16f, FLinearColor::Black, false);
		ScreenMats[Index]->SetTextureParameterValue(TEXT("Face"), Target);
		ScreenMeshes[Index]->SetVisibility(true);
	}
	UCanvas* Canvas = nullptr;
	FVector2D Size;
	FDrawToRenderTargetContext Context;
	UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(this, Target, Canvas, Size, Context);
	if (!Canvas) return;
	Canvas->K2_DrawTexture(FaceTextures[Index], FVector2D::ZeroVector, Size, FVector2D::ZeroVector, FVector2D::UnitVector, FLinearColor::White, BLEND_Opaque);
	// The radar's and chart's pictures laid in, with their words.
	for (const ss::FaceImage& Image : Face.images)
	{
		UTexture2D* Picture = Image.source == 0 ? ScopeTexture.Get() : ChartTexture.Get();
		const ss::Picture& Drawn = Image.source == 0 ? ScopePic : ChartPic;
		if (!Picture || Drawn.w <= 0) continue;
		Canvas->K2_DrawTexture(Picture, FVector2D(Image.x, Image.y), FVector2D(Image.w, Image.h), FVector2D::ZeroVector, FVector2D::UnitVector, FLinearColor::White, BLEND_Translucent);
		const double Scale = FMath::Min(Image.w / Drawn.w, Image.h / Drawn.h);
		for (const ss::Label& L : Drawn.labels) Words(Canvas, Roboto, L, Scale, FVector2D(Image.x, Image.y));
	}
	for (const ss::Label& L : Face.pic.labels) Words(Canvas, L.mono && Mono ? Mono.Get() : Roboto.Get(), L, 1, FVector2D::ZeroVector);
	UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(this, Context);
}

void AShipCockpit::Update(AShipGameMode& Game, float Dt, bool bInside, double ExposureStops)
{
	if (!bBuilt) return;
	bAwake = true;
	FShipSession& Session = Game.Session;
	const ss::Vessel& V = Session.Current();
	ss::CockpitEnv Env;
	Env.windSpeed = Session.Sea.windSpeed;
	Env.windFrom = Session.Sea.windFrom;
	Env.sigHeight = Session.Sea.SignificantHeight();
	Env.hours = Session.Hour();
	Env.daylight = Session.Daylight;
	Env.vhf = Session.CurrentBoat().VhfChannel;
	Env.lights = Session.bMyLights;
	Env.underwaterLights = Session.Current().systems.underwaterLights;
	const int32 Range = FMath::Clamp(Game.Bridge.range, 0, ss::kScopeRanges - 1);
	Env.rangeNm = ss::kScopeRange[Range];
	Env.ringsNm = ss::kScopeRing[Range];
	Env.depthTrace = &Game.Bridge.depthTrace;
	ss::SampleCockpit(Data, V, Dt, Env);

	for (int32 I = 0; I < Parts.Num(); I++)
	{
		const FPart& P = Parts[I];
		PartMeshes[I]->SetRelativeRotation(P.Rest * FQuat(P.Axis, -P.Gain * SignalOf(Data, P.Signal)));
	}

	const double Day = FMath::RoundToDouble(Session.Daylight * 20) / 20;
	if (Day != Daylight)
	{
		Daylight = Day;
		SetBrightness(Day);
	}
	const double WantGain = FMath::Pow(2.0, -ExposureStops);
	if (FMath::Abs(WantGain - Gain) > Gain * 0.01)
	{
		Gain = WantGain;
		for (UMaterialInstanceDynamic* Mat : ScreenMats) Mat->SetScalarParameterValue(TEXT("Gain"), static_cast<float>(Gain));
	}

	// Radar and chart pictures first; the screens that show them copy them in.
	const double T0 = FPlatformTime::Seconds();
	const double Slow = bInside ? 1 : 0.15;
	Sweep = FMath::Fmod(Sweep + Dt * 2 * PI / 2.5, 2 * PI);
	ScopeT -= Dt;
	ChartT -= Dt;
	bool bPainted = false;
	if ((bNeedsScope && ScopeT <= 0) || (bNeedsChart && ChartT <= 0))
	{
		const ss::ScopeView Seen = ShipScopeView(Game);
		if (bNeedsScope && ScopeT <= 0)
		{
			ScopeT = 1 / (12 * Slow);
			ScopePic.Begin(ss::kScopeSize, ss::kScopeSize, 2);
			ss::DrawRadar(ScopePic, Seen, Range, Sweep, Random);
			Upload(ScopePic, ScopeTexture);
			bPainted = true;
		}
		if (bNeedsChart && ChartT <= 0)
		{
			ChartT = 1 / (3 * Slow);
			ChartPic.Begin(300, 220, 1.6);
			ss::DrawChartView(ChartPic, Seen, Range, Session.WaypointOrNull());
			Upload(ChartPic, ChartTexture);
			bPainted = true;
		}
	}
	int32 Budget = bInside ? 10 : 2;
	for (int32 I = 0; I < Screens.Num(); I++)
	{
		FScreen& S = Screens[I];
		S.T -= Dt;
		if (S.T > 0 || Budget <= 0) continue;
		S.T = FMath::Max(0.0, S.T + 1 / (S.Hz * Slow));
		Paint(I);
		Budget--;
		bPainted = true;
	}
	if (bPainted)
	{
		PaintSum += FPlatformTime::Seconds() - T0;
		Paints++;
	}
}
