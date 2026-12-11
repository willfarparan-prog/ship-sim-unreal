// The on-screen instruments, alarms, traffic, key help and a small chart.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"

#include "Colregs.h"
#include "Mission.h"
#include "ShipConsole.h"
#include "ShipStyle.h"

#include "ShipHUD.generated.h"

class AShipGameMode;

UCLASS()
class AShipHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
	virtual void BeginPlay() override;

	/** The bridge console along the bottom. */
	UPROPERTY(Transient)
	TObjectPtr<UShipConsole> Console;
	/** The full-screen map (M). */
	UPROPERTY(Transient)
	TObjectPtr<class UShipMenu> Menu;

private:
	void Panel(float X, float Y, float W, float H);
	/** Text with its top at Y; the face picked for it (numbers in mono). Size is the old HUD size. */
	void Line(const FString& Text, float X, float Y, float Size, const FLinearColor& Colour, bool bCentre = false);
	/** As Line, in a chosen face. Align: -1 left, 0 centre, 1 right. */
	void Say(const FString& Text, float X, float Y, float Size, const FLinearColor& Colour, ShipStyle::EFace Face, int32 Align = -1);
	float WidthAs(const FString& Text, float Size, ShipStyle::EFace Face) const;
	/** A rounded pill behind a message: tinted fill and a rim in its colour. */
	void Pill(float X, float Y, float W, float H, const FLinearColor& Colour);
	void Instruments(AShipGameMode& Game);
	void Alarms(AShipGameMode& Game);
	void Help(AShipGameMode& Game);
	void Chart(AShipGameMode& Game);
	void Traffic(AShipGameMode& Game);

	// The docking job: its objectives while it runs, and the cards.
	void JobPanel(AShipGameMode& Game);
	void JobCard(AShipGameMode& Game);
	void ObjectiveMark(float X, float Y, ss::ObjectiveState State);
	void Star(float X, float Y, float R, bool bFull);
	float TextWidth(const FString& Text, float Size) const;
	/** Break text into rows no wider than `Wide` pixels at this size. */
	TArray<FString> Fitted(const FString& Text, float Wide, float Size) const;

	float Scale = 1;
	float AlarmsTop = 0;  // below the job's panel, when there is one
	// Each meeting as first judged (ss::HoldEncounter), by target.
	TMap<int32, ss::HeldEncounter> Held;
	int32 HeldBoat = -1;
};
