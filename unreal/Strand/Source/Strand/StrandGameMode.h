#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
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
