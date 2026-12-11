#include "ShipBoat.h"

#include "Components/StaticMeshComponent.h"
#include "PhysicsEngine/BodySetup.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

AShipBoat::AShipBoat()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Model"));
	Mesh->SetupAttachment(RootComponent);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetMobility(EComponentMobility::Movable);
}

void AShipBoat::SetModel(const FString& Name, const FVector& Offset)
{
	const FString Path = FString::Printf(TEXT("/Game/Boats/SM_%s.SM_%s"), *Name, *Name);
	if (UStaticMesh* Model = LoadObject<UStaticMesh>(nullptr, *Path)) Mesh->SetStaticMesh(Model);
	Mesh->SetRelativeLocation(Offset);
}

void AShipBoat::SetWalkable()
{
	UStaticMesh* Model = Mesh->GetStaticMesh();
	if (!Model) return;
	// Tools/unreal/setup.py (step "walker") sets the hull models to collide as
	// drawn; without it the collision would be a rough hull round the whole boat.
	const UBodySetup* Setup = Model->GetBodySetup();
	if (!Setup || Setup->CollisionTraceFlag != CTF_UseComplexAsSimple)
		UE_LOG(LogTemp, Warning, TEXT("SHIPSIM %s: decks not walkable (run setup.py with SHIPSIM_STEPS=walker)"), *Model->GetName());
	Mesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	Mesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Mesh->SetGenerateOverlapEvents(false);
	Mesh->SetCanEverAffectNavigation(false);
}

void AShipBoat::Place(const FVector& Location, const FQuat& Rotation, const FVector& Velocity, const FVector& InSpin)
{
	SetActorLocationAndRotation(Location, Rotation);
	Spin = InSpin;
	// Moved by the sim, not by Unreal's physics: tell the character movement how fast.
	RootComponent->ComponentVelocity = Velocity;
	Mesh->ComponentVelocity = Velocity;
}

FVector AShipBoat::PointVelocity(const FVector& At) const
{
	return RootComponent->ComponentVelocity + FVector::CrossProduct(Spin, At - GetActorLocation());
}

void AShipBoat::SetClearGlass(bool bClear)
{
	UStaticMesh* Model = Mesh->GetStaticMesh();
	if (!Model) return;
	UMaterialInterface* Clear = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Materials/M_Clear.M_Clear"));
	for (int32 I = 0; I < Mesh->GetNumMaterials(); I++)
	{
		UMaterialInterface* Own = Model->GetMaterial(I);
		if (!Own || !Clear) continue;
		const EBlendMode Blend = Own->GetBlendMode();
		if (Blend != BLEND_Opaque && Blend != BLEND_Masked) Mesh->SetMaterial(I, bClear ? Clear : Own);
	}
}

void AShipBoat::FindLamps()
{
	if (bLooked) return;
	bLooked = true;
	// The lamp fittings: bright materials the browser burns at strength 3 (boats)
	// or switches itself, so exported at 0 (buoys). The blue ones (#3fd0ff) are
	// the yacht's underwater lights, switched on their own.
	const FName Factor(TEXT("EmissiveFactor"));
	for (int32 I = 0; I < Mesh->GetNumMaterials(); I++)
	{
		UMaterialInterface* Own = Mesh->GetMaterial(I);
		float Strength = 0;
		FLinearColor Colour = FLinearColor::Black;
		if (!Own || !Own->GetScalarParameterValue(FName(TEXT("EmissiveStrength")), Strength) || (Strength > 0.01f && Strength < 2.5f)) continue;
		if (!Own->GetVectorParameterValue(Factor, Colour) || Colour.GetMax() < 0.9f) continue;
		const bool bBlue = Colour.B > 0.9f && Colour.R < 0.5f;
		UMaterialInstanceDynamic* Lamp = UMaterialInstanceDynamic::Create(Own, this);
		Mesh->SetMaterial(I, Lamp);
		(bBlue ? UwMats : LampMats).Add(Lamp);
		(bBlue ? UwColours : LampColours).Add(Colour);
	}
}

bool AShipBoat::HasUnderwaterLamps()
{
	FindLamps();
	return UwMats.Num() > 0;
}

void AShipBoat::SetUnderwaterLamps(bool bOn)
{
	if (UwOn == (bOn ? 1 : 0)) return;
	FindLamps();
	UwOn = bOn ? 1 : 0;
	for (int32 I = 0; I < UwMats.Num(); I++) UwMats[I]->SetVectorParameterValue(FName(TEXT("EmissiveFactor")), bOn ? UwColours[I] : FLinearColor::Black);
}

void AShipBoat::SetLamps(bool bOn)
{
	if (LampsOn == (bOn ? 1 : 0)) return;
	const FName Factor(TEXT("EmissiveFactor"));
	FindLamps();
	LampsOn = bOn ? 1 : 0;
	// By colour: the imported material goes on glowing at a strength of nought.
	for (int32 I = 0; I < LampMats.Num(); I++) LampMats[I]->SetVectorParameterValue(Factor, bOn ? LampColours[I] : FLinearColor::Black);
}
