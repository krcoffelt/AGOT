#include "StrandGameMode.h"
#include "StrandScreens.h"
#include "StrandSettings.h"
#include "StrandBattle.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"

AStrandGameMode::AStrandGameMode() { PlayerControllerClass = AStrandController::StaticClass(); HUDClass = AStrandHUD::StaticClass(); DefaultPawnClass = nullptr; }
void AStrandGameMode::StartPlay()
{
	// The game runs from the editor, which writes its own notes ("Preparing SoundWaves") over the picture.
	if (GEngine) GEngine->Exec(GetWorld(),TEXT("DisableAllScreenMessages"));
	Super::StartPlay(); Battle = GetWorld()->SpawnActor<AStrandBattle>();
	if (GEngine) if (UGameUserSettings* S = GEngine->GetGameUserSettings()) { S->SetFrameRateLimit(60.f); S->SetDynamicResolutionEnabled(true); S->ApplyNonResolutionSettings(); }
	if (Battle && !Battle->IsDemo()) FStrandSettings::Get().Load(GetWorld());
}
AStrandController::AStrandController() { bAutoManageActiveCameraTarget = false; bShowMouseCursor = true; }
void AStrandController::BeginPlay() { Super::BeginPlay(); SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false)); }
