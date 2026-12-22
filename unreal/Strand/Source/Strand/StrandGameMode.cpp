#include "StrandGameMode.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "StrandBattle.h"
#include "StrandOptions.h"
#include "StrandScreens.h"

AStrandGameMode::AStrandGameMode() { PlayerControllerClass = AStrandController::StaticClass(); HUDClass = AStrandHUD::StaticClass(); DefaultPawnClass = nullptr; }
void AStrandGameMode::StartPlay()
{
	int32 Who = 0; if (!FParse::Value(FCommandLine::Get(), TEXT("StrandDemo="), Who)) FStrandOptions::Get().Load();      // unattended tests always run with the same settings
	FStrandOptions::Get().Apply(); Super::StartPlay(); Battle = GetWorld()->SpawnActor<AStrandBattle>();
}
AStrandController::AStrandController() { bAutoManageActiveCameraTarget = false; bShowMouseCursor = true; }
void AStrandController::BeginPlay() { Super::BeginPlay(); SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false)); }
