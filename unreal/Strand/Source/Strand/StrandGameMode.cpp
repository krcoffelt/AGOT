#include "StrandGameMode.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "InputCoreTypes.h"
#include "StrandBattle.h"

using namespace Strand;

namespace
{
const FLinearColor Bone(0.86f, 0.79f, 0.65f), Dim(0.55f, 0.48f, 0.37f), Ink(0.007f, 0.005f, 0.004f), Teal(0.115f, 0.55f, 0.55f), Rust(0.81f, 0.29f, 0.1f);
FLinearColor Colours(int32 S) { return S ? Rust : Teal; }
FLinearColor Fade(FLinearColor C, float A) { C.A = A; return C; }
const TCHAR* Stories[2] = {TEXT("For two hundred years the Wardens have lit the safe road across the strand and asked nothing for it. This winter they put the lamps out."), TEXT("Blight took the upland harvest. The grain ships lie beyond the strand, the lamps are dark, and the sea will close the road by evening.")};
}

AStrandGameMode::AStrandGameMode() { PlayerControllerClass = AStrandController::StaticClass(); HUDClass = AStrandHUD::StaticClass(); DefaultPawnClass = nullptr; }
void AStrandGameMode::StartPlay()
{
	Super::StartPlay(); Battle = GetWorld()->SpawnActor<AStrandBattle>();
	if (GEngine) if (UGameUserSettings* S = GEngine->GetGameUserSettings()) { S->SetFrameRateLimit(60.f); S->SetDynamicResolutionEnabled(true); S->ApplyNonResolutionSettings(); }
}
AStrandController::AStrandController() { bAutoManageActiveCameraTarget = false; bShowMouseCursor = true; }
void AStrandController::BeginPlay() { Super::BeginPlay(); SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false)); }

// ---------------------------------------------------------------- drawing helpers. U is one 1080th of the screen height.
void AStrandHUD::Text(const FString& S, float X, float Y, const FLinearColor& Colour, float Size, float Align)
{
	UFont* F = GEngine->GetLargeFont(); float W = 0, H = 0; GetTextSize(S, W, H, F, 1.f); if (H <= 0.f) return; const float K = Size * U / H; DrawText(S, Fade(Ink, 0.7f * Colour.A), X - W * K * Align + 1.5f, Y + 1.5f, F, K); DrawText(S, Colour, X - W * K * Align, Y, F, K);
}
void AStrandHUD::Wrapped(const FString& S, float X, float Y, float W, const FLinearColor& Colour, float Size)
{
	TArray<FString> Words; S.ParseIntoArray(Words, TEXT(" ")); FString Line; UFont* F = GEngine->GetLargeFont(); float A = 0, H = 1; GetTextSize(TEXT("Ag"), A, H, F, 1.f); const float K = Size * U / FMath::Max(1.f, H);
	for (const FString& Word : Words) { const FString Next = Line.IsEmpty() ? Word : Line + TEXT(" ") + Word; float NW = 0, NH = 0; GetTextSize(Next, NW, NH, F, K); if (NW > W && !Line.IsEmpty()) { Text(Line, X, Y, Colour, Size); Y += Size * 1.3f * U; Line = Word; } else Line = Next; } Text(Line, X, Y, Colour, Size);
}
void AStrandHUD::Bar(float X, float Y, float W, float H, float Fill, const FLinearColor& Colour, bool bFromRight) { DrawRect(Fade(Ink, 0.6f), X, Y, W, H); const float N = W * FMath::Clamp(Fill, 0.f, 1.f); DrawRect(Colour, bFromRight ? X + W - N : X, Y, N, H); }
bool AStrandHUD::Button(const FString& S, float X, float Y, float W, float H, const FLinearColor& Fill, const FLinearColor& TextColour, float Size)
{
	const bool bOver = Mouse.X >= X && Mouse.X <= X + W && Mouse.Y >= Y && Mouse.Y <= Y + H; DrawRect(bOver ? FMath::Lerp(Fill, FLinearColor(1, 1, 1, Fill.A), 0.12f) : Fill, X, Y, W, H); if (!S.IsEmpty()) Text(S, X + W / 2, Y + H / 2 - Size * U * 0.5f, TextColour, Size, 0.5f); return bOver && bClicked;
}
void AStrandHUD::DrawHUD()
{
	Super::DrawHUD(); AStrandGameMode* Mode = GetWorld()->GetAuthGameMode<AStrandGameMode>(); APlayerController* PC = GetOwningPlayerController(); if (!Mode || !Mode->Battle || !Mode->Battle->Sim || !PC || !Canvas) return; AStrandBattle& B = *Mode->Battle; U = Canvas->ClipY / 1080.f;
	if (!B.IsDemo() && (PC->WasInputKeyJustPressed(EKeys::Escape) || PC->WasInputKeyJustPressed(EKeys::P))) B.SetPaused(B.Phase == EStrandPhase::Playing);
	const bool bCursor = B.Phase != EStrandPhase::Playing; if (PC->bShowMouseCursor != bCursor) { PC->SetShowMouseCursor(bCursor); if (bCursor) PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false)); else PC->SetInputMode(FInputModeGameOnly()); }
	float MX = -1, MY = -1; if (bCursor) PC->GetMousePosition(MX, MY); Mouse = FVector2D(MX, MY); bClicked = bCursor && !B.IsDemo() && PC->WasInputKeyJustPressed(EKeys::LeftMouseButton);
	if (B.Phase == EStrandPhase::Menu) Menu(B); else if (B.Story.Draw(Canvas, B.Phase == EStrandPhase::Paused)) { if (B.Phase == EStrandPhase::Paused) Dialog(B); } else { Display(B); if (B.Phase != EStrandPhase::Playing) Dialog(B); }
}
void AStrandHUD::Menu(AStrandBattle& B)
{
	const float W = Canvas->ClipX, H = Canvas->ClipY, X = 90 * U, Col = FMath::Min(1500 * U, W - 2 * X), Gap = 18 * U; for (int32 I = 0; I < 24; ++I) { const float Y0 = FMath::RoundToFloat(H * (0.25f + 0.75f * I / 24.f)), Y1 = FMath::RoundToFloat(H * (0.25f + 0.75f * (I + 1) / 24.f)); DrawRect(Fade(Ink, 0.9f * I / 24.f), 0, Y0, W, Y1 - Y0); }
	Text(TEXT("The Battle of Gullmarch Strand"), X, H - 700 * U, Bone, 78); Wrapped(Stories[Side], X, H - 600 * U, 900 * U, Bone, 26);
	for (int32 S = 0; S < 2; ++S)
	{
		const float BW = (Col - Gap) / 2, BX = X + S * (BW + Gap), BY = H - 510 * U; if (Button(FString(), BX, BY, BW, 84 * U, S == Side ? Fade(Colours(S) * 0.28f, 0.92f) : Fade(Ink, 0.7f), Bone, 1)) { Side = S; Pick = S * 4 + Pick % 4; }
		Text(ANSI_TO_TCHAR(Armies[S].Name), BX + 20 * U, BY + 12 * U, Colours(S) * 1.3f, 32); Text(S ? TEXT("More of them, hungry, and out of time.") : TEXT("Fewer, steadier, and fighting for home."), BX + 20 * U, BY + 50 * U, Bone, 20); Text(FString::FormatAsNumber(Armies[S].Men) + TEXT(" soldiers"), BX + BW - 20 * U, BY + 18 * U, Bone, 22, 1.f);
	}
	for (int32 I = 0; I < 4; ++I)
	{
		const FHero& Q = Heroes[Side * 4 + I]; const float BW = (Col - 3 * Gap) / 4, BX = X + I * (BW + Gap), BY = H - 408 * U; if (Button(FString(), BX, BY, BW, 190 * U, Side * 4 + I == Pick ? Fade(Colours(Side) * 0.28f, 0.92f) : Fade(Ink, 0.66f), Bone, 1)) Pick = Side * 4 + I;
		Text(ANSI_TO_TCHAR(Q.Name), BX + 18 * U, BY + 14 * U, Bone, 30); Text(ANSI_TO_TCHAR(Q.Role), BX + 18 * U, BY + 52 * U, Colours(Side) * 1.3f, 21); Wrapped(ANSI_TO_TCHAR(Q.Text), BX + 18 * U, BY + 86 * U, BW - 36 * U, Bone, 20);
	}
	if (Button(TEXT("Join the battle"), X, H - 180 * U, 280 * U, 68 * U, Bone, Ink, 28)) B.Begin(Pick);
}
void AStrandHUD::Display(AStrandBattle& B)
{
	const float W = Canvas->ClipX, H = Canvas->ClipY, Mid = W / 2, BW = 480 * U; const FBattle& S = *B.Sim;
	for (int32 I = 0; I < 2; ++I) { const float X = I ? Mid + 70 * U : Mid - 70 * U - BW; Text(I ? TEXT("Levy") : TEXT("Wardens"), I ? X + BW : X, 24 * U, Bone, 24, I ? 1.f : 0.f); Text(FString::FormatAsNumber(S.Fielded[I]), I ? X : X + BW, 24 * U, Bone, 24, I ? 0.f : 1.f); Bar(X, 56 * U, BW, 10 * U, S.Resolve[I] / 100.f, Colours(I), I == 0); }
	Text(FString::Printf(TEXT("%d:%02d"), int32(S.Time) / 60, int32(S.Time) % 60), Mid, 20 * U, Bone, 34, 0.5f); Text(S.Tide > 0.9f ? TEXT("High water") : S.Tide > -1.2f ? TEXT("Tide rising") : TEXT("Low water"), Mid, 56 * U, Bone, 19, 0.5f);
	for (int32 I = 0; I < 3; ++I) { const FHoldPoint& P = S.Points[I]; const float X = Mid + (I - 1) * 220 * U; DrawRect(P.Owner < 0 ? Dim : Colours(P.Owner), X - 90 * U, 96 * U, 12 * U, 12 * U); Text(FString(ANSI_TO_TCHAR(P.Name)) + (P.bFlooded ? TEXT(" (flooded)") : TEXT("")), X - 70 * U, 91 * U, Bone, 20); }
	const FHero& Q = B.Hero(); const FDragon& D = *B.Dragons[Q.Side]; const bool bRider = Q.Kind == EHeroKind::Rider; Text(ANSI_TO_TCHAR(Q.Name), 40 * U, H - 136 * U, Bone, 30); Text(FString::Printf(TEXT("%d felled"), S.PlayerKills), 40 * U, H - 98 * U, Bone, 21); Bar(40 * U, H - 66 * U, 400 * U, 16 * U, bRider ? D.Health / D.MaxHealth : B.Fighter ? B.Fighter->Health / Q.Health : 0.f, FLinearColor(0.58f, 0.07f, 0.035f)); Bar(40 * U, H - 42 * U, 400 * U, 7 * U, bRider ? D.Fuel : B.Fighter ? B.Fighter->Stamina : 0.f, FLinearColor(0.68f, 0.55f, 0.26f));
	const TCHAR* Foot[] = {TEXT("Left mouse: strike, or hold to draw a bow"), TEXT("Right mouse: block or aim"), TEXT("Shift: run    Space: dodge"), TEXT("Q: charge    F: form on me    E: hold"), TEXT("Esc: pause")}; const TCHAR* Air[] = {TEXT("Mouse: steer"), TEXT("Left mouse: dragonfire"), TEXT("W: faster    S: slower"), TEXT("Shift: surge"), TEXT("Esc: pause")}; if (S.Time < 40.f) for (int32 I = 0; I < 5; ++I) Text(bRider ? Air[I] : Foot[I], W - 40 * U, (24 + I * 28) * U, Bone, 19, 1.f);
	if (B.MarkLeft > 0.f) { const FLinearColor C = B.MarkKind ? FLinearColor(1.f, 0.2f, 0.08f) : FLinearColor::White; const float R = 13 * U; for (int32 I = 0; I < 4; ++I) { const float A = I & 1 ? 1.f : -1.f, G = I & 2 ? 1.f : -1.f; DrawLine(Mid + A * R * 0.5f, H / 2 + G * R * 0.5f, Mid + A * R, H / 2 + G * R, C, 3 * U); } } DrawRect(FLinearColor::White, Mid - 2 * U, H / 2 - 2 * U, 4 * U, 4 * U);
	if (B.MessageLeft > 0.f) Text(B.Message, Mid, H * 0.24f, Fade(Bone, FMath::Min(1.f, B.MessageLeft * 2.f)), 36, 0.5f);
	const float MW = 330 * U, MH = 220 * U, MX = W - MW - 36 * U, MY = H - MH - 36 * U; auto Dot = [&](float X, float Z, float R, const FLinearColor& C) { const float PX = MX + (X / 1150.f + 0.5f) * MW, PY = MY + (Z / 770.f + 0.5f) * MH; if (PX > MX && PX < MX + MW && PY > MY && PY < MY + MH) DrawRect(C, PX - R * U, PY - R * U, 2 * R * U, 2 * R * U); };
	DrawRect(FLinearColor(0.09f, 0.065f, 0.035f, 0.8f), MX, MY, MW, MH); const float Sea = FMath::Clamp(((ShoreZ(S.Tide) - 60.f) / 770.f + 0.5f), 0.f, 1.f); DrawRect(FLinearColor(0.02f, 0.075f, 0.085f, 0.95f), MX, MY + Sea * MH, MW, (1.f - Sea) * MH); DrawRect(Dim, MX + MW / 2 - U, MY, 2 * U, MH);
	for (const FCompany& C : S.Companies) if (C.State != EState::Gone) Dot(C.X, C.Z, 2.6f, Fade(Colours(C.Side), C.State == EState::Rout ? 0.35f : 1.f)); for (int32 I = 0; I < 2; ++I) Dot(B.Dragons[I]->Pos.X, B.Dragons[I]->Pos.Z, 4.5f, Colours(I) * 1.8f); const FVec Me = bRider ? D.Pos : B.Fighter ? B.Fighter->Pos : FVec(); Dot(Me.X, Me.Z, 4.5f, FLinearColor::White);
}
void AStrandHUD::Dialog(AStrandBattle& B)
{
	const float W = Canvas->ClipX, H = Canvas->ClipY, Mid = W / 2; const FBattle& S = *B.Sim; const bool bOver = B.Phase == EStrandPhase::Over; DrawRect(Fade(Ink, 0.66f), 0, 0, W, H); const FHero& Q = B.Hero();
	Text(!bOver ? TEXT("Paused") : S.Winner == Q.Side ? TEXT("The strand is yours") : TEXT("The strand is lost"), Mid, H * 0.36f, Bone, 74, 0.5f);
	if (bOver) { Text(FString::Printf(TEXT("%s hold Gullmarch. The Wardens lost %s and the Levy %s."), ANSI_TO_TCHAR(Armies[S.Winner].Name), *FString::FormatAsNumber(S.Initial[0] - S.Alive[0]), *FString::FormatAsNumber(S.Initial[1] - S.Alive[1])), Mid, H * 0.36f + 100 * U, Bone, 27, 0.5f); Text(FString::Printf(TEXT("%s felled %d and fell %d times."), ANSI_TO_TCHAR(Q.Name), S.PlayerKills, B.Falls()), Mid, H * 0.36f + 138 * U, Bone, 27, 0.5f); }
	const float Y = H * 0.36f + 210 * U; if (Button(bOver ? TEXT("Fight again") : TEXT("Return to the battle"), Mid - 330 * U, Y, 320 * U, 68 * U, Bone, Ink, 26)) { if (bOver) B.Begin(B.HeroIndex); else B.SetPaused(false); } else if (Button(bOver ? TEXT("Choose another fighter") : TEXT("Leave the field"), Mid + 10 * U, Y, 320 * U, 68 * U, Fade(Dim * 0.4f, 0.95f), Bone, 26)) B.ToMenu();
}
