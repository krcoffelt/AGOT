#include "StrandGameMode.h"
#include "StrandScreens.h"
#include "StrandSettings.h"
#include "StrandBattle.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "Widgets/SViewport.h"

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
void AStrandController::BeginPlay() { Super::BeginPlay(); UseMouse(true); }
void AStrandController::UseMouse(bool bMenu)
{
	SetShowMouseCursor(bMenu);
	if (!bMenu) { SetInputMode(FInputModeGameOnly()); return; }
	// Without a widget this mode leaves the focus wherever it is. Then no key or button arrives until a click.
	FInputModeGameAndUI Mode;
	Mode.SetHideCursorDuringCapture(false);
	if (auto* Client=GetWorld()->GetGameViewport()) if (const TSharedPtr<SViewport> Widget=Client->GetGameViewportWidget()) Mode.SetWidgetToFocus(Widget);
	SetInputMode(Mode);
}
