#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "StrandGameMode.generated.h"

class AStrandBattle;

UCLASS()
class AStrandGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	AStrandGameMode();
	virtual void StartPlay() override;
	UPROPERTY() TObjectPtr<AStrandBattle> Battle;
};

UCLASS()
class AStrandController : public APlayerController
{
	GENERATED_BODY()
public:
	AStrandController();
	virtual void BeginPlay() override;
};

// The menu, the battle display and the pause and result screens, drawn on the canvas so that no interface assets are needed.
UCLASS()
class AStrandHUD : public AHUD
{
	GENERATED_BODY()
public:
	virtual void DrawHUD() override;
private:
	void Menu(AStrandBattle& B); void Display(AStrandBattle& B); void Dialog(AStrandBattle& B);
	bool Button(const FString& Text, float X, float Y, float W, float H, const FLinearColor& Fill, const FLinearColor& Ink, float Size);
	void Text(const FString& S, float X, float Y, const FLinearColor& Colour, float Size, float Align = 0.f);
	void Wrapped(const FString& S, float X, float Y, float W, const FLinearColor& Colour, float Size);
	void Bar(float X, float Y, float W, float H, float Fill, const FLinearColor& Colour, bool bFromRight = false);
	int32 Side = 0, Pick = 0; float U = 1; bool bClicked = false; FVector2D Mouse = FVector2D(-1, -1);
};
