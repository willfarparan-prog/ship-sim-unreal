#include "ShipLandmarks.h"

#include "ShipData.h"
#include "SimJson.h"
#include "Roads.h"

#include <cstring>

#include "Components/PointLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"

#include <cmath>
#include <string>

namespace
{
// Each model's frame (Tools/landmarks/kit.py): x along the front, y into the
// lot, z up, metres; its origin the front's south corner at sidewalk level.
// Unreal's glTF import turns (x, y, z) into (x, -y, z) cm (a right-handed model
// into Unreal's left-handed axes).
struct FLandmarkFrame
{
	double OX = 0, OZ = 0;   // origin, sim metres
	double XX = 1, XZ = 0;   // the model's +x in sim x-z
	double YX = 0, YZ = 1;   // its +y
	double Base = 0;         // sim height of its z = 0

	ss::Vec3 Point(double X, double Y, double Z) const { return ss::Vec3(OX + XX * X + YX * Y, Base + Z, OZ + XZ * X + YZ * Y); }
	ss::Vec3 Dir(double X, double Y, double Z) const { return ss::Vec3(XX * X + YX * Y, Z, XZ * X + YZ * Y); }
};

FLandmarkFrame FrameOf(const ss::Json& L)
{
	FLandmarkFrame F;
	F.OX = L["origin"].At(0).Num();
	F.OZ = L["origin"].At(1).Num();
	F.XX = L["x"].At(0).Num(1);
	F.XZ = L["x"].At(1).Num();
	F.YX = L["y"].At(0).Num();
	F.YZ = L["y"].At(1).Num(1);
	// Its z = 0 is the sidewalk's outer edge: the land, a road's lift and a kerb, less the fall.
	F.Base = ss::roads::kLand + ss::roads::kLift + ss::roads::kKerb - ss::roads::kKerbFall;
	return F;
}

// Read once, thread-safely (the plants ask from their worker threads).
const ss::Json& Doc()
{
	static const ss::Json Data = [] {
		ss::Json Data;
		TArray<uint8> Bytes;
		if (FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("Data/landmarks.json")) && ShipData::LoadBytes(TEXT("landmarks.json"), Bytes) &&
			!ss::Json::Parse(std::string(reinterpret_cast<const char*>(Bytes.GetData()), Bytes.Num()), Data))
			UE_LOG(LogTemp, Error, TEXT("SHIPSIM landmarks: could not read landmarks.json"));
		return Data;
	}();
	return Data;
}

/** One of the street props (Content/Data/props.json) by name, or null. */
const ss::Json* PropKind(const std::string& Name)
{
	static ss::Json Props;
	static bool bRead = false;
	if (!bRead)
	{
		bRead = true;
		TArray<uint8> Bytes;
		if (ShipData::LoadBytes(TEXT("props.json"), Bytes))
			ss::Json::Parse(std::string(reinterpret_cast<const char*>(Bytes.GetData()), Bytes.Num()), Props);
	}
	for (const ss::Json& K : Props["kinds"].items)
		if (K["name"].Str() == Name) return &K;
	return nullptr;
}

/** A model-frame rectangle (x0, y0, x1, y1) as a lot in the sim's plane. */
ShipLandmarks::FLot LotOf(const FLandmarkFrame& F, double X0, double Y0, double X1, double Y1)
{
	ShipLandmarks::FLot Lot;
	const ss::Vec3 C = F.Point((X0 + X1) / 2, (Y0 + Y1) / 2, 0);
	Lot.X = C.x;
	Lot.Z = C.z;
	Lot.HW = (X1 - X0) / 2;
	Lot.HD = (Y1 - Y0) / 2;
	const double L = std::hypot(F.XX, F.XZ);
	Lot.C = F.XX / L;
	Lot.S = F.XZ / L;
	return Lot;
}

/** A landmark's rectangles under `Many` ("lots", "footprints", "clears"; a
 *  block of buildings has one a building), or else its single `One`. */
std::vector<ShipLandmarks::FLot> RectsOf(const ss::Json& L, const char* Many, const char* One)
{
	std::vector<ShipLandmarks::FLot> Out;
	const FLandmarkFrame F = FrameOf(L);
	const auto Add = [&](const ss::Json& R) {
		if (R.Size() >= 4) Out.push_back(LotOf(F, R.At(0).Num(), R.At(1).Num(), R.At(2).Num(), R.At(3).Num()));
	};
	for (const ss::Json& R : L[Many].items) Add(R);
	if (Out.empty() && One) Add(L[One]);
	return Out;
}
} // namespace

bool ShipLandmarks::FLot::Covers(double PX, double PZ, double HX, double HZ) const
{
	const double DX = PX - X, DZ = PZ - Z;
	const double U = DX * C + DZ * S, V = -DX * S + DZ * C;
	const double Pad = 0.35 * (HX + HZ);
	return std::abs(U) < HW + Pad && std::abs(V) < HD + Pad;
}

const std::vector<ShipLandmarks::FLot>& ShipLandmarks::Lots()
{
	static const std::vector<FLot> Out = [] {
		std::vector<FLot> Lots;
		for (const ss::Json& L : Doc()["landmarks"].items)
			for (const FLot& Lot : RectsOf(L, "lots", "lot")) Lots.push_back(Lot);
		return Lots;
	}();
	return Out;
}

bool ShipLandmarks::Covers(double X, double Z, double HX, double HZ)
{
	for (const FLot& L : Lots())
		if (L.Covers(X, Z, HX, HZ)) return true;
	return false;
}

bool ShipLandmarks::NearNamed(const char* Prefix, double X, double Z, double Range)
{
	const size_t N = std::strlen(Prefix);
	for (const ss::Json& L : Doc()["landmarks"].items)
	{
		const std::string Name = L["name"].Str();
		if (Name.compare(0, N, Prefix) != 0) continue;
		const ss::Json& O = L["origin"];
		if (O.Size() >= 2 && std::hypot(O.At(0).Num() - X, O.At(1).Num() - Z) < Range) return true;
	}
	return false;
}

bool ShipLandmarks::Replaces(double X, double Z)
{
	static const std::vector<FLot> Clears = [] {
		std::vector<FLot> Out;
		for (const ss::Json& L : Doc()["landmarks"].items)
			for (const FLot& C : RectsOf(L, "clears", nullptr)) Out.push_back(C);
		return Out;
	}();
	for (const FLot& C : Clears)
		if (C.Covers(X, Z)) return true;
	return Covers(X, Z);
}

const std::vector<ShipLandmarks::FLot>& ShipLandmarks::Buildings()
{
	static const std::vector<FLot> All = [] {
		std::vector<FLot> Out;
		for (const ss::Json& L : Doc()["landmarks"].items)
			for (const FLot& Lot : RectsOf(L, "footprints", "footprint")) Out.push_back(Lot);
		return Out;
	}();
	return All;
}

void ShipLandmarks::Adjust(std::vector<ss::Footprint>& Footprints)
{
	if (Lots().empty()) return;
	const size_t Was = Footprints.size();
	std::erase_if(Footprints, [](const ss::Footprint& F) { return Replaces(F.x, F.z); });
	const size_t Cleared = Was - Footprints.size();
	// Each landmark's own footprint: the building and its front terrace.
	for (const FLot& Lot : Buildings())
		Footprints.push_back({Lot.X, Lot.Z, Lot.HW, Lot.HD, std::atan2(Lot.S, Lot.C)});
	UE_LOG(LogTemp, Display, TEXT("SHIPSIM landmarks: %d of the city's footprints cleared for %d landmarks"),
		static_cast<int32>(Cleared), static_cast<int32>(Doc()["landmarks"].items.size()));
}

AShipLandmarks::AShipLandmarks()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AShipLandmarks::BeginPlay()
{
	Super::BeginPlay();
	// Testing: -ShipLandmarks=0 draws none (the city's boxes still give way).
	int32 On = 1;
	FParse::Value(FCommandLine::Get(), TEXT("ShipLandmarks="), On);
	if (!On) return;
	for (const ss::Json& L : Doc()["landmarks"].items)
	{
		const FString Path = UTF8_TO_TCHAR(L["mesh"].Str().c_str());
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
		if (!Mesh)
		{
			UE_LOG(LogTemp, Warning, TEXT("SHIPSIM landmarks: no %s (run setup.py's landmarks step)"), *Path);
			continue;
		}
		const FLandmarkFrame F = FrameOf(L);
		const FVector Origin = ShipData::ToUE(F.Point(0, 0, 0));
		const FVector AX = ShipData::DirToUE(F.Dir(1, 0, 0)).GetSafeNormal();
		const FVector AY = ShipData::DirToUE(F.Dir(0, 1, 0)).GetSafeNormal();
		// The mesh's +X goes along the front, its +Y (the model's -y) out to the street.
		const FMatrix M(AX, -AY, FVector::UpVector, FVector::ZeroVector);
		FPlaced& P = Placed.AddDefaulted_GetRef();
		const ss::Vec3 Mid = F.Point(6, 18, 0);
		P.X = Mid.x;
		P.Z = Mid.z;
		P.Mesh = NewObject<UStaticMeshComponent>(this);
		P.Mesh->SetupAttachment(RootComponent);
		P.Mesh->SetStaticMesh(Mesh);
		P.Mesh->SetWorldLocationAndRotation(Origin, M.Rotator());
		P.Mesh->SetRelativeScale3D(FVector(L["scale_x"].Num(1), 1, 1));
		P.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		P.Mesh->RegisterComponent();
		Keep.Add(P.Mesh);
		// The glowing materials get their own instance, to be lit at night.
		for (int32 I = 0; I < P.Mesh->GetNumMaterials(); I++)
		{
			const FString Slot = P.Mesh->GetMaterialSlotNames().IsValidIndex(I) ? P.Mesh->GetMaterialSlotNames()[I].ToString() : FString();
			UMaterialInterface* Base = P.Mesh->GetMaterial(I);
			if (!Base) continue;
			const FString Name = Base->GetName();
			if (Name.Contains(TEXT("Neon")) || Name.Contains(TEXT("Glass")) || Name.Contains(TEXT("Fabric")))
			{
				UMaterialInstanceDynamic* MID = P.Mesh->CreateDynamicMaterialInstance(I, Base);
				if (Name.Contains(TEXT("Neon"))) MID->SetScalarParameterValue(TEXT("Brightness"), static_cast<float>(L["neon_brightness"].Num(9)));
				P.Glowing.Add(MID);
				Keep.Add(MID);
			}
		}
		// Its lights (Tools/landmarks: kind, at, aim, colour sRGB, lumens, reach m).
		for (const ss::Json& J : L["lights"].items)
		{
			const std::string Kind = J["kind"].Str();
			const ss::Json& At = J["at"];
			const FVector Where = ShipData::ToUE(F.Point(At.At(0).Num(), At.At(1).Num(), At.At(2).Num()));
			const FColor Colour(static_cast<uint8>(J["colour"].At(0).Num(255)), static_cast<uint8>(J["colour"].At(1).Num(255)),
				static_cast<uint8>(J["colour"].At(2).Num(255)));
			ULocalLightComponent* Light = nullptr;
			if (Kind == "rect")
			{
				URectLightComponent* Rect = NewObject<URectLightComponent>(this);
				const ss::Json& Aim = J["aim"];
				const FVector Dir = ShipData::DirToUE(F.Dir(Aim.At(0).Num(), Aim.At(1).Num(), Aim.At(2).Num())).GetSafeNormal();
				Rect->SetWorldLocationAndRotation(Where, FRotationMatrix::MakeFromXZ(Dir, FVector::UpVector).Rotator());
				Rect->SetSourceWidth(J["width"].Num(1) * 100);
				Rect->SetSourceHeight(J["height"].Num(1) * 100);
				if (J["barn"].Num() > 0)
				{
					Rect->SetBarnDoorAngle(60);
					Rect->SetBarnDoorLength(J["barn"].Num() * 100);
				}
				Light = Rect;
			}
			else
			{
				UPointLightComponent* Point = NewObject<UPointLightComponent>(this);
				Point->SetWorldLocation(Where);
				Point->SetSourceRadius(8);
				Light = Point;
			}
			Light->SetupAttachment(RootComponent);
			Light->SetIntensityUnits(ELightUnits::Lumens);
			Light->SetIntensity(0);
			Light->SetLightColor(FLinearColor(Colour));
			Light->SetAttenuationRadius(J["reach"].Num(8) * 100);
			Light->SetCastShadows(false);
			Light->SetVisibility(false);
			Light->RegisterComponent();
			Keep.Add(Light);
			P.Lights.Add({Light, static_cast<float>(J["lumens"].Num(1000))});
		}
		// The game's own props set out on it (a cafe's tables): Content/Data/props.json's
		// kinds by name, placed as the street's are (the model's foot at its spot).
		int32 Furnished = 0;
		for (const ss::Json& J : L["props"].items)
		{
			// Either a street prop by name, or a mesh of its own (a palm: its foot at its origin).
			const ss::Json* Kind = J["kind"].Str().empty() ? nullptr : PropKind(J["kind"].Str());
			const std::string MeshPath = Kind ? (*Kind)["mesh"].Str() : J["mesh"].Str();
			UStaticMesh* PropMesh = MeshPath.empty() ? nullptr : LoadObject<UStaticMesh>(nullptr, UTF8_TO_TCHAR(MeshPath.c_str()), nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (!PropMesh) continue;
			const ss::Json& At = J["at"];
			FVector Scale(J["scale"].Num(1)), Pivot = FVector::ZeroVector;
			if (Kind)
			{
				const ss::Json& Sc = (*Kind)["scale"];
				Scale *= Sc.Size() == 3 ? FVector(Sc.At(0).Num(1), Sc.At(1).Num(1), Sc.At(2).Num(1)) : FVector(Sc.Num(1));
				const ss::Json& Pv = (*Kind)["pivot"];
				Pivot = FVector(Pv.At(0).Num(), Pv.At(1).Num(), Pv.At(2).Num());
			}
			const double A = FMath::DegreesToRadians(J["yaw"].Num());
			const FVector Facing = ShipData::DirToUE(F.Dir(std::cos(A), std::sin(A), 0));
			const FQuat Q(FVector::UpVector, std::atan2(Facing.Y, Facing.X));
			UStaticMeshComponent* Prop = NewObject<UStaticMeshComponent>(this);
			Prop->SetupAttachment(RootComponent);
			Prop->SetStaticMesh(PropMesh);
			Prop->SetWorldTransform(FTransform(Q, ShipData::ToUE(F.Point(At.At(0).Num(), At.At(1).Num(), At.At(2).Num())) - Q.RotateVector(Pivot * Scale), Scale));
			Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Prop->SetCachedMaxDrawDistance((Kind ? (*Kind)["cull"].Num(250) : J["cull"].Num(3000)) * 100);
			Prop->RegisterComponent();
			Keep.Add(Prop);
			Furnished++;
		}
		UE_LOG(LogTemp, Display, TEXT("SHIPSIM landmark %s: %d glowing materials, %d lights, %d props"), *Path, P.Glowing.Num(), P.Lights.Num(), Furnished);
	}
}

void AShipLandmarks::Show(double CameraX, double CameraZ, double Night, double Daylight)
{
	// The glow follows the dark; lights near the camera only (they wash walls a
	// few metres off: past a kilometre the neon itself is what shows).
	const bool bChanged = std::abs(Night - LastNight) > 0.002 || std::abs(Daylight - LastDay) > 0.002;
	if (bChanged)
	{
		LastNight = Night;
		LastDay = Daylight;
	}
	for (FPlaced& P : Placed)
	{
		if (bChanged)
			for (UMaterialInstanceDynamic* MID : P.Glowing)
				if (MID)
				{
					MID->SetScalarParameterValue(TEXT("Glow"), static_cast<float>(Night));
					MID->SetScalarParameterValue(TEXT("Day"), static_cast<float>(Daylight));  // the canvas's sun through it
				}
		const bool bLit = Night > 0.02 && std::hypot(CameraX - P.X, CameraZ - P.Z) < 1200;
		if (bLit != P.bLit || (bLit && bChanged))
		{
			for (FLight& L : P.Lights)
			{
				if (!L.Light) continue;
				L.Light->SetVisibility(bLit);
				L.Light->SetIntensity(L.Full * static_cast<float>(Night));
			}
			P.bLit = bLit;
		}
	}
}
