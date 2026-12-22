#include "StrandScreens.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "StrandBattle.h"
#include "StrandGameMode.h"
#include "StrandOptions.h"
#include "UnrealClient.h"

using namespace Strand;
using namespace StrandInk;

namespace
{
constexpr EStrandFace Title = EStrandFace::Title, Name = EStrandFace::Name, NameBold = EStrandFace::NameBold, Body = EStrandFace::Body, BodyBold = EStrandFace::BodyBold;
constexpr float Earshot = 110.f, ArcherReach = 62.f;      // metres: how far an order carries, and how high an arrow can hurt a dragon. As in StrandSim and StrandHeroes
const TCHAR* Arms[4] = {TEXT("blade"), TEXT("spear"), TEXT("bow"), TEXT("dragon")};
const TCHAR* ArmWords[3] = {TEXT("swords"), TEXT("spears"), TEXT("bows")};

FString Minutes(float Seconds) { const int32 S = FMath::Max(0, int32(Seconds)); return FString::Printf(TEXT("%d:%02d"), S / 60, S % 60); }
FString Comma(int32 N) { return FString::FormatAsNumber(N); }
FString Times(int32 N) { return N == 1 ? FString(TEXT("once")) : N == 2 ? FString(TEXT("twice")) : FString::Printf(TEXT("%d times"), N); }
FString Fixed(float V) { return FString::SanitizeFloat(FMath::RoundToFloat(V * 100.f) / 100.f); }
const FDragon* Ridden(const AStrandBattle& B) { return B.Hero().Kind == EHeroKind::Rider ? B.Dragons[B.Hero().Side].Get() : nullptr; }
FVec Where(const AStrandBattle& B) { if (const FDragon* D = Ridden(B)) return D->Pos; return B.Fighter ? B.Fighter->Pos : FVec(); }
int32 Hearing(const AStrandBattle& B) { const FVec P = Where(B); int32 N = 0; for (const FCompany& C : B.Sim->Companies) N += C.Side == B.Hero().Side && C.State < EState::Rout && FMath::Square(C.X - P.X) + FMath::Square(C.Z - P.Z) < Earshot * Earshot; return N; }
FString Heard(int32 N) { return N == 0 ? FString(TEXT("No company can hear you")) : FString::Printf(TEXT("%d %s can hear you"), N, N == 1 ? TEXT("company") : TEXT("companies")); }
}

// ---------------------------------------------------------------- every frame
void AStrandHUD::BeginPlay()
{
	Super::BeginPlay(); Sheet = Pen.Open(); for (int32 S = 0; S < 2; ++S) Colours[S] = Hex(*Pen.Say(TEXT("Colour"), S)); WasPhase = EStrandPhase::Menu; bTour = FParse::Param(FCommandLine::Get(), TEXT("StrandScreens"));
}
void AStrandHUD::DrawHUD()
{
	Super::DrawHUD(); AStrandGameMode* Mode = GetWorld()->GetAuthGameMode<AStrandGameMode>(); if (!Mode || !Mode->Battle || !Mode->Battle->Sim || !GetOwningPlayerController() || !Canvas) return;
	AStrandBattle& B = *Mode->Battle; Pen.Start(Canvas); const float Dt = FMath::Min(0.1f, GetWorld()->GetDeltaSeconds()); Clock += Dt; Age += Dt; Black = FMath::Max(0.f, Black - Dt * 3.f); BlockAge += Dt; TurnedAge += Dt; if (Dt > 0.f) Rate += (1.f / Dt - Rate) * FMath::Min(1.f, Dt * 2.f);
	if (B.Phase != WasPhase)
	{
		if (B.Phase == EStrandPhase::Over) Count(B); if (B.Phase == EStrandPhase::Playing && WasPhase != EStrandPhase::Paused) { Blocks = Turned = 0; BlockAge = TurnedAge = 9.f; } WasPhase = B.Phase; bSettings = false; Fresh();
	}
	const FStrandOptions& O = FStrandOptions::Get(); B.Sound.Master = O.Loud; B.Sound.SetVolume(EBus::Effects, O.Effects); B.Sound.SetVolume(EBus::Voices, O.Voices); B.Sound.SetVolume(EBus::Music, O.Music);
	ReadKeys(B); const bool bShown = bTour && B.IsDemo() && Tour(B); Look(B); if (bShown) return;
	if (B.Phase == EStrandPhase::Menu)
	{
		if (Black > 0.f) Pen.Rect(0, 0, Pen.W, Pen.H, Fade(Ink, Black));
		if (bSettings) Settings(B); else if (Page == EStrandPage::Main) Main(B); else if (Page == EStrandPage::Sides) Sides(B); else Fighter(B);
	}
	else if (B.Story.Draw(Canvas, B.Phase == EStrandPhase::Paused, &Pen)) { if (B.Phase == EStrandPhase::Paused) { if (bSettings) Settings(B); else Paused(B); } }
	else if (B.Phase == EStrandPhase::Over) Result(B, B.Sim->Winner == B.Hero().Side, B.Sim->Winner);
	else { if (B.Phase == EStrandPhase::Playing) Display(B); else if (bSettings) Settings(B); else Paused(B); }
	if (O.bShowRate) Pen.Text(FString::Printf(TEXT("%d"), FMath::RoundToInt(Rate)), Pen.W - 14.f, 18.f, BodyBold, 22.f, Bone, 1.f);
}
void AStrandHUD::Fresh() { Age = 0.f; Focus = 0; Spots.Reset(); Last.Reset(); bClicked = bConfirm = bBack = false; StepX = StepY = 0; }
bool AStrandHUD::Pressed(std::initializer_list<FKey> Keys) const { const APlayerController* PC = GetOwningPlayerController(); for (const FKey& K : Keys) if (PC->WasInputKeyJustPressed(K)) return true; return false; }
void AStrandHUD::ReadKeys(AStrandBattle& B)
{
	APlayerController* PC = GetOwningPlayerController(); const bool bPlaying = B.Phase == EStrandPhase::Playing, bCursor = !bPlaying;
	if (PC->bShowMouseCursor != bCursor) { PC->SetShowMouseCursor(bCursor); if (bCursor) PC->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false)); else PC->SetInputMode(FInputModeGameOnly()); }
	bClicked = bConfirm = bBack = bMoved = bHeld = bOrders = bSteered = false; StepX = StepY = 0; if (B.IsDemo()) { Last.Reset(); Spots.Reset(); return; }
	if (bPlaying)
	{
		bOrders = B.Fighter && (PC->IsInputKeyDown(EKeys::Tab) || PC->IsInputKeyDown(EKeys::Gamepad_LeftShoulder)); if (Pressed({EKeys::Escape, EKeys::P, EKeys::Gamepad_Special_Right})) B.SetPaused(true);
		if (B.Ask.bOpen) { if (Pressed({EKeys::Q, EKeys::Gamepad_DPad_Left})) B.Ask.Answer = 0; else if (Pressed({EKeys::E, EKeys::Gamepad_DPad_Right})) B.Ask.Answer = 1; } return;
	}
	float X = -1, Y = -1; PC->GetMousePosition(X, Y); Mouse = FVector2D(X, Y) / Pen.U; bMoved = FVector2D::Distance(Mouse, WasMouse) > 1.0; WasMouse = Mouse; bHeld = PC->IsInputKeyDown(EKeys::LeftMouseButton);
	if (Age > (B.Phase == EStrandPhase::Over ? 0.8f : 0.2f))      // whoever was still fighting when this screen came up did not mean to choose anything
	{
		bClicked = Pressed({EKeys::LeftMouseButton}); bConfirm = Pressed({EKeys::Enter, EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom}); bBack = Pressed({EKeys::Escape, EKeys::Gamepad_FaceButton_Right});
		StepX = int32(Pressed({EKeys::Right, EKeys::D, EKeys::Gamepad_DPad_Right})) - int32(Pressed({EKeys::Left, EKeys::A, EKeys::Gamepad_DPad_Left})); StepY = int32(Pressed({EKeys::Down, EKeys::S, EKeys::Gamepad_DPad_Down})) - int32(Pressed({EKeys::Up, EKeys::W, EKeys::Gamepad_DPad_Up}));
	}
	Steer(); if (B.Phase == EStrandPhase::Paused && !bSettings && (bBack || Pressed({EKeys::P, EKeys::Gamepad_Special_Right}))) { bBack = false; B.SetPaused(false); }
}
// moves the choice to the nearest place in the direction of the key
void AStrandHUD::Steer()
{
	Last = Spots; Spots.Reset(); if (!Last.IsValidIndex(Focus)) { Focus = 0; return; } const FSpot& At = Last[Focus]; if (StepY == 0 && (StepX == 0 || At.bRow)) return;
	const float X = At.X + At.W * 0.5f, Y = At.Y + At.H * 0.5f; float Best = 1e9f; int32 To = Focus;
	for (int32 I = 0; I < Last.Num(); ++I)
	{
		if (I == Focus) continue; const FSpot& S = Last[I]; const float DX = S.X + S.W * 0.5f - X, DY = S.Y + S.H * 0.5f - Y, Along = StepY ? DY * StepY : DX * StepX, Aside = StepY ? FMath::Max(0.f, FMath::Abs(DX) - (S.W + At.W) * 0.4f) : FMath::Max(0.f, FMath::Abs(DY) - (S.H + At.H) * 0.4f);
		if (Along < 8.f) continue; if (const float Cost = Along + Aside * 3.f; Cost < Best) { Best = Cost; To = I; }
	}
	StepX = 0; bSteered = Focus != To; Focus = To;
}
AStrandHUD::FHit AStrandHUD::Spot(float X, float Y, float Wide, float High, bool bRow)
{
	const int32 Id = Spots.Add({X, Y, Wide, High, bRow}); const bool bOver = Mouse.X >= X && Mouse.X <= X + Wide && Mouse.Y >= Y && Mouse.Y <= Y + High; if (bOver && (bMoved || bClicked)) Focus = Id;
	FHit Hit; Hit.bOn = Focus == Id; Hit.bGo = (bOver && bClicked) || (Hit.bOn && bConfirm); if (Hit.bOn && bRow) Hit.Step = StepX; return Hit;
}
void AStrandHUD::Go(EStrandPage To) { Page = To; Black = 1.f; Fresh(); }
void AStrandHUD::OpenSettings(int32 InTab) { bSettings = true; Tab = InTab; Fresh(); Focus = InTab; }
void AStrandHUD::CloseSettings() { FStrandOptions::Get().Save(); if (GEngine) if (UGameUserSettings* S = GEngine->GetGameUserSettings()) S->SaveSettings(); bSettings = false; Fresh(); }

// ---------------------------------------------------------------- shared pieces
void AStrandHUD::Emblem(int32 S, float X, float Y, float Size) { Pen.Sign(FString::Printf(TEXT("emblem_%d"), S), X, Y, Size, Colours[S]); Pen.Sign(FString::Printf(TEXT("emblem_%d_light"), S), X, Y, Size, Lamp); }
void AStrandHUD::Flame(float X, float Y, float Size) { const float S = Size * (1.f + 0.03f * FMath::Sin(Clock * 9.f) + 0.03f * FMath::Sin(Clock * 14.3f)); Pen.Sign(TEXT("flame"), X, Y, S, Lamp); Pen.Sign(TEXT("flame_core"), X, Y, S, FLinearColor(1.f, 0.9f, 0.67f)); }
void AStrandHUD::Pennant(int32 Of, float X, float Y, float Size) { Pen.Sign(TEXT("pole"), X, Y, Size, Bone); if (Of < 0) Pen.Sign(TEXT("pennant_empty"), X, Y, Size, Bone); else Pen.Sign(TEXT("pennant"), X, Y, Size, Colours[Of]); }
void AStrandHUD::Bar(float X, float Y, float Wide, float High, float Fill, const FLinearColor& C, bool bFromRight) { Pen.Rect(X - 1, Y - 1, Wide + 2, High + 2, Fade(Bone, 0.3f)); Pen.Rect(X, Y, Wide, High, Fade(Ink, 0.75f)); const float N = Wide * FMath::Clamp(Fill, 0.f, 1.f); Pen.Rect(bFromRight ? X + Wide - N : X, Y, N, High, C); }
bool AStrandHUD::Button(const FString& S, float X, float Y, float Wide, bool bMain)
{
	const FHit Hit = Spot(X, Y, Wide, 76); if (bMain) Pen.Frame(TEXT("panel"), X, Y, Wide, 76, Hit.bOn ? FLinearColor(0.96f, 0.91f, 0.8f) : Bone); else { Pen.Frame(TEXT("panel"), X, Y, Wide, 76, Fade(Ink, Hit.bOn ? 0.85f : 0.62f)); Pen.Frame(TEXT("panel_edge"), X, Y, Wide, 76, Fade(Bone, 0.55f)); }
	if (Hit.bOn) Pen.Frame(TEXT("panel_focus"), X - 7, Y - 7, Wide + 14, 90, Lamp); Pen.Text(S, X + Wide * 0.5f, Y + 38, NameBold, 32, bMain ? Ink : Bone, 0.5f, 0.f); return Hit.bGo;
}
bool AStrandHUD::Item(const FString& S, float X, float Y) { const FHit Hit = Spot(X, Y, 480, 68); if (Hit.bOn) Flame(X + 15, Y + 32, 34); Pen.Text(S, X + 48, Y + 34, Hit.bOn ? NameBold : Name, Hit.bOn ? 46 : 40, Hit.bOn ? Bone : Soft); return Hit.bGo; }
bool AStrandHUD::BackKey(const FString& S) { const float K = Pen.Key(TEXT("Esc"), 60, 68, 64), T = Pen.Text(S, 74 + K, 68, Name, 30, Bone); return bBack || (bClicked && Mouse.X >= 60 && Mouse.X <= 74 + K + T && Mouse.Y >= 40 && Mouse.Y <= 96); }

// ---------------------------------------------------------------- the menu
void AStrandHUD::Main(AStrandBattle& B)
{
	const FStrandStop Dark[] = {{0.f, 0.82f}, {0.34f, 0.52f}, {0.62f, 0.f}}; Pen.Shade(0, 0, Pen.W, Pen.H, MakeArrayView(Dark, 3), true); const float Y = Pen.Wrapped(Pen.Say(TEXT("Title")), 118, 110, 1500, Title, 160, Bone, 0.86f);
	Pen.Text(Pen.Say(TEXT("Subtitle")), 124, Y + 48, Name, 36, Bone); const float X = 78, First = Pen.H - 460;
	const bool bFight = Item(Pen.Say(TEXT("Fight")), X, First), bSet = Item(Pen.Say(TEXT("Settings")), X, First + 68), bKeys = Item(Pen.Say(TEXT("Controls")), X, First + 136), bLeave = Item(Pen.Say(TEXT("Leave")), X, First + 204);
	Pen.Wrapped(Pen.Say(TEXT("Fan")), 126, Pen.H - 112, 760, Body, 23, Bone, 1.3f);
	if (bFight) Go(EStrandPage::Sides); else if (bSet) OpenSettings(0); else if (bKeys) OpenSettings(2); else if (bLeave) UKismetSystemLibrary::QuitGame(this, GetOwningPlayerController(), EQuitMode::Quit, false);
}
void AStrandHUD::Sides(AStrandBattle& B)
{
	const float Half = Pen.W * 0.5f; const FStrandStop Dark[] = {{0.f, 0.6f}, {0.2f, 0.f}, {0.36f, 0.05f}, {0.72f, 0.86f}, {1.f, 0.95f}}; Pen.Shade(0, 0, Pen.W, Pen.H, MakeArrayView(Dark, 5), false); int32 Chosen = -1;
	for (int32 S = 0; S < 2; ++S)
	{
		const float X = S * Half, L = X + 100, T = Pen.H - 474; const bool bThis = S == Side; if (!bThis) Pen.Rect(X, 0, Half, Pen.H, Fade(Ink, 0.42f)); if (Mouse.X >= X && Mouse.X < X + Half && bMoved) Focus = S;
		Emblem(S, L + 34, T + 34, 68); Pen.Text(Pen.Say(TEXT("Army"), S), L + 92, T + 32, Title, 84, Bone); Pen.Text(Comma(Armies[S].Men) + TEXT(" soldiers"), L, T + 106, NameBold, 32, Colours[S]); Pen.Text(Pen.Say(TEXT("Trait"), S), L, T + 150, NameBold, 32, Colours[S]);
		Pen.Wrapped(Pen.Say(TEXT("Story"), S), L, T + 184, Half - 200, Body, 27, Bone); if (Button(Pen.Say(TEXT("Choose"), S), L, Pen.H - 152, 380)) Chosen = S;
	}
	if (Focus < 2 && Focus != Side) { Side = Focus; Black = 0.8f; }
	Pen.Rect(Half - 1, 0, 2, Pen.H, Ink); Pen.Text(Pen.Say(TEXT("Whose")), Half, 70, NameBold, 44, Bone, 0.5f); const bool bLeave = BackKey(Pen.Say(TEXT("Back")));
	if (Chosen >= 0) { Side = Chosen; Pick = Side * 4; Go(EStrandPage::Fighter); } else if (bLeave) Go(EStrandPage::Main);
}
void AStrandHUD::Fighter(AStrandBattle& B)
{
	const FStrandStop Across[] = {{0.38f, 0.f}, {0.62f, 0.72f}, {1.f, 0.88f}}, Down[] = {{0.72f, 0.f}, {1.f, 0.76f}}; Pen.Shade(0, 0, Pen.W, Pen.H, MakeArrayView(Across, 3), true); Pen.Shade(0, 0, Pen.W, Pen.H, MakeArrayView(Down, 2), false);
	FStrandOptions& O = FStrandOptions::Get(); const FHero& Q = Heroes[Pick]; const bool bRider = Q.Kind == EHeroKind::Rider, bBow = Q.Kind == EHeroKind::Bow; const float X = Pen.W - 870;
	Emblem(Side, X + 20, 110, 40); Pen.Text(Pen.Say(TEXT("Army"), Side), X + 56, 110, NameBold, 30, Colours[Side]); float Big = 112; if (const float Need = Pen.Long(ANSI_TO_TCHAR(Q.Name), Title, Big); Need > 780) Big *= 780 / Need;
	Pen.Text(ANSI_TO_TCHAR(Q.Name), X, 194, Title, Big, Bone); Pen.Text(ANSI_TO_TCHAR(Q.Role), X, 274, Name, 36, Bone); float Y = Pen.Wrapped(ANSI_TO_TCHAR(Q.Text), X, 308, 700, Body, 30, Bone) + 30;
	auto Stat = [&](const TCHAR* What, const FString& Shown, float Fill) { Pen.Text(What, X, Y, Body, 26, Soft); Pen.Rect(X + 140, Y - 4, 370, 8, Fade(Bone, 0.22f)); Pen.Rect(X + 140, Y - 4, 370 * FMath::Clamp(Fill, 0.f, 1.f), 8, Bone); Pen.Text(Shown, X + 640, Y, NameBold, 28, Bone, 1.f); Y += 44; };
	Stat(TEXT("Health"), FString::Printf(TEXT("%d"), FMath::RoundToInt(Q.Health)), Q.Health / 140.f);
	if (bRider) { Stat(TEXT("Turning"), Fixed(Q.Turn), Q.Turn / 1.4f); Stat(TEXT("Fire"), Fixed(Q.Breath), Q.Breath / 1.6f); Stat(TEXT("Speed"), Fixed(Q.Speed), Q.Speed / 1.3f); }
	else { Stat(TEXT("Blow"), Fixed(Q.Damage), Q.Damage / 1.3f); Stat(TEXT("Reach"), bBow ? FString(TEXT("200 m")) : Fixed(Q.Range) + TEXT(" m"), bBow ? 1.f : Q.Range / 4.6f); Stat(TEXT("Speed"), Fixed(Q.Speed) + TEXT(" m/s"), Q.Speed / 7.f); }
	Y += 4; const bool bJoin = Button(Pen.Say(TEXT("Join")), X, Y, 380); Y += 100; int32 Way = -1;
	for (int32 I = 0; I < 2; ++I)
	{
		const float WX = X + I * 316; const bool bThis = int32(O.bWritten) == I; const FHit Hit = Spot(WX, Y, 300, 60); Pen.Frame(TEXT("panel"), WX, Y, 300, 60, bThis ? Fade(Bone, 0.18f) : Fade(Ink, 0.55f)); Pen.Frame(Hit.bOn ? TEXT("panel_focus") : TEXT("panel_thin"), WX, Y, 300, 60, Hit.bOn ? Lamp : Fade(Bone, bThis ? 0.9f : 0.35f));
		if (bThis) Flame(WX + 26, Y + 29, 24); Pen.Text(Pen.Say(TEXT("Way"), I), WX + 158, Y + 30, NameBold, 27, bThis ? Bone : Soft, 0.5f); if (Hit.bGo) Way = I;
	}
	Pen.Text(Pen.Say(TEXT("WayNote"), int32(O.bWritten)), X, Y + 84, Body, 25, Bone); if (Way >= 0 && O.bWritten != (Way == 1)) { O.bWritten = Way == 1; O.Save(); }
	const float Wide = (Pen.W - 180) / 4; int32 Next = Pick;
	for (int32 I = 0; I < 4; ++I)
	{
		const FHero& P = Heroes[Side * 4 + I]; const float TX = 60 + I * (Wide + 20), TY = Pen.H - 178; const bool bThis = Side * 4 + I == Pick; const FHit Hit = Spot(TX, TY, Wide, 126); Pen.Frame(TEXT("panel"), TX, TY, Wide, 126, bThis ? Fade(Bone, 0.16f) : Fade(Ink, 0.62f)); Pen.Frame(bThis || Hit.bOn ? TEXT("panel_focus") : TEXT("panel_thin"), TX, TY, Wide, 126, bThis ? Lamp : Fade(Bone, Hit.bOn ? 0.9f : 0.35f));
		Pen.Sign(Arms[int32(P.Kind)], TX + 48, TY + 63, 52, bThis ? Lamp : Bone); float Size = 31; if (const float Need = Pen.Long(ANSI_TO_TCHAR(P.Name), NameBold, Size); Need > Wide - 110) Size *= (Wide - 110) / Need; Pen.Text(ANSI_TO_TCHAR(P.Name), TX + 92, TY + 47, NameBold, Size, Bone); Pen.Text(ANSI_TO_TCHAR(P.Role), TX + 92, TY + 81, Body, 23, Soft); if (Hit.bGo || (Hit.bOn && bSteered)) Next = Side * 4 + I;
	}
	const bool bLeave = BackKey(Pen.Say(TEXT("ChangeSide"))); if (bJoin) { B.Begin(Pick); Black = 0.f; } else if (bLeave) { Go(EStrandPage::Sides); Focus = Side; } else if (Next != Pick) { Pick = Next; Black = 0.8f; }
}
// The menu looks at the armies themselves: along the field on the first screen, then at the front rank of whoever is being chosen.
void AStrandHUD::Look(AStrandBattle& B)
{
	const int32 Shown = B.Phase != EStrandPhase::Menu || Page == EStrandPage::Main ? -1 : Page == EStrandPage::Sides ? 100 + Side : Pick; B.bMenuView = false; if (Shown < 0) { if (SeenPage >= 0) B.Cut(); SeenPage = -1; Seen = -1; return; }
	const FBattle& S = *B.Sim; const float D = Armies[Side].Dir; const bool bArmy = Page == EStrandPage::Sides;
	if (!bArmy && Heroes[Pick].Kind == EHeroKind::Rider)
	{
		const FDragon& G = *B.Dragons[Side]; const FVec Ahead = Heading(G.Yaw, 0.f), Beside{Ahead.Z, 0, -Ahead.X}; const FVec Eye = G.Pos + Ahead * 30.f + Beside * 17.f + FVec{0, 3.f, 0}; const float Turn = 0.23f; const FVec To = (G.Pos - Eye).Unit();
		B.MenuView.Eye = Eye; B.MenuView.Look = FVec{To.X * FMath::Cos(Turn) - To.Z * FMath::Sin(Turn), To.Y, To.X * FMath::Sin(Turn) + To.Z * FMath::Cos(Turn)}.Unit(); B.MenuView.Fov = 58.f; B.bMenuView = true; if (SeenPage != Shown) B.Cut(); SeenPage = Shown; Seen = -1; return;
	}
	if (SeenPage != Shown || Seen < 0 || Seen >= S.Count || S.Out[Seen] || S.Dead[Seen] > 0.f)      // the foremost man with these arms near the middle of the line
	{
		const int32 Arm = bArmy ? int32(Blade) : int32(Heroes[Pick].Kind); float Best = -1e9f; Seen = -1; for (int32 I = 0; I < S.Count; ++I) { if (S.Side[I] != Side || S.Arm[I] != Arm || S.Out[I] || S.Dead[I] > 0.f) continue; const float Score = S.X[I] * D - FMath::Abs(S.Z[I]) * 0.12f; if (Score > Best) { Best = Score; Seen = I; } }
		B.Cut(); SeenPage = Shown;
	}
	if (Seen < 0) return; const FVec Man{S.X[Seen], S.Y[Seen], S.Z[Seen]}; const float Sway = FMath::Sin(Clock * 0.25f) * 0.12f, Away = bArmy ? 9.f : 3.1f;
	// the player's people stand to the left of the words, so the view is turned a little past them
	const FVec Eye = Man + FVec{D * Away, bArmy ? 2.3f : 1.62f, -D * (bArmy ? 1.f : 0.9f) + Sway}; const FVec To = Man + FVec{0, bArmy ? 0.9f : 1.22f, 0} - Eye; const float Flat = FMath::Sqrt(To.X * To.X + To.Z * To.Z), Turn = FMath::Atan2(To.X, To.Z) + (bArmy ? 0.f : -0.2f);
	B.MenuView.Eye = Eye; B.MenuView.Look = Heading(Turn, FMath::Atan2(To.Y, Flat)); B.MenuView.Fov = bArmy ? 56.f : 48.f; B.bMenuView = true;
}

// ---------------------------------------------------------------- settings
void AStrandHUD::Row(const TCHAR* What, const FHit& Hit, float Y) { if (Hit.bOn) Pen.Frame(TEXT("panel"), 470, Y, 900, 72, Fade(Bone, 0.13f)); Pen.Text(What, 494, Y + 36, Hit.bOn ? BodyBold : Body, 28, Bone); }
int32 AStrandHUD::Cycle(const TCHAR* What, const FString& Value, float& Y)
{
	const FHit Hit = Spot(470, Y, 900, 72, true); Row(What, Hit, Y); Pen.Sign(TEXT("less"), 886, Y + 36, 24, Bone); Pen.Sign(TEXT("more"), 1334, Y + 36, 24, Bone); Pen.Text(Value, 1110, Y + 36, NameBold, 30, Bone, 0.5f); Y += 72; const int32 Step = Hit.Step ? Hit.Step : !Hit.bGo ? 0 : bClicked && Mouse.X > 874 && Mouse.X < 1110 ? -1 : 1; bChanged |= Step != 0; return Step;
}
bool AStrandHUD::Slider(const TCHAR* What, float& Value, float Least, float Most, float Step, const FString& Shown, float& Y)
{
	const FHit Hit = Spot(470, Y, 900, 72, true); Row(What, Hit, Y); const float X = 874, Wide = 338, Was = Value; if (Hit.Step) Value = FMath::Clamp(Value + Hit.Step * Step, Least, Most);
	if (Hit.bOn && bHeld && Age > 0.2f && Mouse.X > X - 20 && Mouse.X < X + Wide + 20 && Mouse.Y >= Y && Mouse.Y <= Y + 72) Value = FMath::Clamp(Least + FMath::RoundToFloat(FMath::Clamp(float(Mouse.X - X) / Wide, 0.f, 1.f) * (Most - Least) / Step) * Step, Least, Most);
	const float Part = (Value - Least) / (Most - Least); Pen.Rect(X, Y + 33, Wide, 6, Fade(Bone, 0.28f)); Pen.Rect(X, Y + 33, Wide * Part, 6, Bone); Pen.Sign(TEXT("disc"), X + Wide * Part, Y + 36, 22, Lamp); Pen.Text(Shown, 1346, Y + 36, NameBold, 30, Bone, 1.f); Y += 72; const bool bNew = Value != Was; bChanged |= bNew; return bNew;
}
void AStrandHUD::Settings(AStrandBattle& B)
{
	Pen.Rect(0, 0, Pen.W, Pen.H, Fade(Ink, 0.84f)); Pen.Text(Pen.Say(TEXT("Settings")), 120, 132, Title, 96, Bone); FStrandOptions& O = FStrandOptions::Get(); bChanged = false; const TCHAR* Tabs[4] = {TEXT("Picture"), TEXT("Sound"), TEXT("Controls"), TEXT("Comfort")};
	for (int32 I = 0; I < 4; ++I)
	{
		const float Y = 250 + I * 70; const FHit Hit = Spot(78, Y, 340, 64); if (Hit.bGo || (Hit.bOn && bSteered)) Tab = I; const bool bThis = Tab == I; if (bThis) Flame(92, Y + 31, 28); if (Hit.bOn) Pen.Rect(122, Y + 56, 120, 3, Lamp); Pen.Text(Tabs[I], 122, Y + 32, bThis ? NameBold : Name, bThis ? 38 : 34, bThis || Hit.bOn ? Bone : Soft);
	}
	float Y = 236; const TCHAR *Head = TEXT(""), *Help = TEXT(""); auto Percent = [](float V) { return FString::Printf(TEXT("%d%%"), FMath::RoundToInt(V)); }; auto About = [&](const TCHAR* H, const TCHAR* T) { if (Focus == Spots.Num() - 1) { Head = H; Help = T; } };
	if (Tab == 0)
	{
		const TCHAR* Levels[4] = {TEXT("Low"), TEXT("Medium"), TEXT("High"), TEXT("Highest")}; O.Quality = FMath::Clamp(O.Quality + Cycle(TEXT("Quality"), Levels[O.Quality], Y), 0, 3); About(TEXT("Quality"), TEXT("Shadows, light, distance and effects together. Lower it first if the game cannot hold its frame rate."));
		const int32 Rates[5] = {60, 90, 120, 144, 0}; int32 At = 0; for (int32 I = 0; I < 5; ++I) if (Rates[I] == O.FrameRate) At = I; O.FrameRate = Rates[FMath::Clamp(At + Cycle(TEXT("Hold the frame rate at"), O.FrameRate ? FString::Printf(TEXT("%d"), O.FrameRate) : FString(TEXT("No limit")), Y), 0, 4)];
		About(TEXT("Hold the frame rate"), TEXT("The game lowers the sharpness for a moment in the heaviest fighting so that movement stays smooth.")); Slider(TEXT("Lowest sharpness allowed"), O.Sharpness, 50, 100, 5, Percent(O.Sharpness), Y); About(TEXT("Lowest sharpness"), TEXT("Raise this if the picture looks soft. The frame rate may then drop in the heaviest fighting."));
		if (UGameUserSettings* S = GEngine ? GEngine->GetGameUserSettings() : nullptr)
		{
			const EWindowMode::Type Modes[3] = {EWindowMode::Fullscreen, EWindowMode::WindowedFullscreen, EWindowMode::Windowed}; const TCHAR* Names[3] = {TEXT("Full screen"), TEXT("Borderless"), TEXT("Window")}; int32 M = 1; for (int32 I = 0; I < 3; ++I) if (Modes[I] == S->GetFullscreenMode()) M = I; const int32 To = FMath::Clamp(M + Cycle(TEXT("Window"), Names[M], Y), 0, 2);
			if (To != M) { S->SetFullscreenMode(Modes[To]); S->SetScreenResolution(To == 2 ? FIntPoint(1600, 900) : S->GetDesktopResolution()); S->ApplyResolutionSettings(false); S->ConfirmVideoMode(); }
		}
		Slider(TEXT("Brightness"), O.Brightness, 0, 100, 5, FString::Printf(TEXT("%d"), FMath::RoundToInt(O.Brightness)), Y); if (Cycle(TEXT("Show frame rate"), O.bShowRate ? TEXT("On") : TEXT("Off"), Y)) O.bShowRate = !O.bShowRate;
	}
	else if (Tab == 1)
	{
		auto Loudness = [&](const TCHAR* What, float& V) { float P = V * 100.f; if (Slider(What, P, 0, 100, 5, FString::Printf(TEXT("%d"), FMath::RoundToInt(P)), Y)) V = P / 100.f; }; Loudness(TEXT("Everything"), O.Loud); Loudness(TEXT("Fighting and fire"), O.Effects); Loudness(TEXT("Voices"), O.Voices); Loudness(TEXT("Music"), O.Music);
	}
	else if (Tab == 2) ControlList();
	else
	{
		Slider(TEXT("Mouse speed"), O.Mouse, 0.2f, 3.f, 0.1f, FString::Printf(TEXT("%.1f"), O.Mouse), Y); if (Cycle(TEXT("Push forward to look down"), O.bInvert ? TEXT("On") : TEXT("Off"), Y)) O.bInvert = !O.bInvert;
		Slider(TEXT("Field of view"), O.View, 66, 100, 2, FString::Printf(TEXT("%d\u00B0"), FMath::RoundToInt(O.View)), Y); About(TEXT("Field of view"), TEXT("Wider shows more of the fight at each side. If the game makes you feel unwell, try a wider view and less shaking.")); float P = O.Shake * 100.f; if (Slider(TEXT("Camera shaking"), P, 0, 100, 10, Percent(P), Y)) O.Shake = P / 100.f;
		P = O.Words * 100.f; if (Slider(TEXT("Size of words in battle"), P, 100, 140, 10, Percent(P), Y)) O.Words = P / 100.f;
	}
	if (*Head) { Pen.Text(Head, 1450, 272, NameBold, 34, Bone); Pen.Wrapped(Help, 1450, 304, 370, Body, 26, Bone, 1.42f); }
	const float Low = Pen.H - 82; float X = 120; X += Pen.Key(TEXT("Esc"), X, Low, 64) + 14; X += Pen.Text(TEXT("Save and go back"), X, Low, Body, 26, Bone); const bool bLeave = bBack || (bClicked && Mouse.X > 120 && Mouse.X < X && FMath::Abs(Mouse.Y - Low) < 30); bool bReset = false;
	if (Tab != 2) { X += 44; const float From = X; X += Pen.Key(TEXT("R"), X, Low) + 14; X += Pen.Text(TEXT("Reset this page"), X, Low, Body, 26, Bone); bReset = !B.IsDemo() && (Pressed({EKeys::R, EKeys::Gamepad_FaceButton_Top}) || (bClicked && Mouse.X > From && Mouse.X < X && FMath::Abs(Mouse.Y - Low) < 30)); }
	if (bReset) { const FStrandOptions N; if (Tab == 0) { O.Quality = N.Quality; O.FrameRate = N.FrameRate; O.Sharpness = N.Sharpness; O.Brightness = N.Brightness; O.bShowRate = N.bShowRate; } else if (Tab == 1) { O.Loud = N.Loud; O.Effects = N.Effects; O.Voices = N.Voices; O.Music = N.Music; } else { O.Mouse = N.Mouse; O.bInvert = N.bInvert; O.View = N.View; O.Shake = N.Shake; O.Words = N.Words; } }
	if (Tab == 0 && (bChanged || bReset)) O.Apply(); if (bLeave) CloseSettings();
}
void AStrandHUD::ControlList()
{
	struct FLine { const TCHAR* What; TArray<const TCHAR*> Keys; };
	const TArray<FLine> Foot = {{TEXT("Move"), {TEXT("W"), TEXT("A"), TEXT("S"), TEXT("D")}}, {TEXT("Strike, or draw the bow"), {TEXT("Left mouse")}}, {TEXT("Guard, or aim"), {TEXT("Right mouse")}}, {TEXT("Run"), {TEXT("Shift")}}, {TEXT("Dodge"), {TEXT("Space")}}, {TEXT("Charge"), {TEXT("Q")}}, {TEXT("Follow me"), {TEXT("F")}}, {TEXT("Hold here"), {TEXT("E")}}, {TEXT("See your companies"), {TEXT("Hold Tab")}}};
	const TArray<FLine> Air = {{TEXT("Steer"), {TEXT("Mouse")}}, {TEXT("Dragonfire"), {TEXT("Left mouse")}}, {TEXT("Faster"), {TEXT("W")}}, {TEXT("Slower"), {TEXT("S")}}, {TEXT("Surge"), {TEXT("Shift")}}, {TEXT("Pause"), {TEXT("Esc")}}};
	auto Column = [&](const TCHAR* Head, const TArray<FLine>& Lines, float X) { Pen.Text(Head, X, 258, NameBold, 36, Bone); float Y = 318; for (const FLine& L : Lines) { Pen.Text(L.What, X, Y, Body, 27, Bone); float K = X + 592; for (int32 I = L.Keys.Num() - 1; I >= 0; --I) { K -= Pen.KeyWide(L.Keys[I]); Pen.Key(L.Keys[I], K, Y); K -= 8; } Y += 62; } };
	Column(TEXT("On foot"), Foot, 494); Column(TEXT("On a dragon"), Air, 1194);
}

// ---------------------------------------------------------------- the battle
bool AStrandHUD::Spotted(const FVector& World, FVector2D& Out) const { FVector2D P; if (!GetOwningPlayerController()->ProjectWorldLocationToScreen(World, P)) return false; Out = P / Pen.U; return Out.X > 0 && Out.X < Pen.W && Out.Y > 0 && Out.Y < Pen.H; }
void AStrandHUD::Display(AStrandBattle& B)
{
	OrdersIn = FMath::Clamp(OrdersIn + (bOrders ? 1.f : -1.f) * GetWorld()->GetDeltaSeconds() * 8.f, 0.f, 1.f); if (B.Fighter && B.Fighter->IsDown()) { Fallen(B); return; }
	if (B.Fighter) { if (B.Fighter->Blocks > Blocks) BlockAge = 0.f; if (B.Fighter->Turned > Turned) TurnedAge = 0.f; Blocks = B.Fighter->Blocks; Turned = B.Fighter->Turned; }
	if (OrdersIn < 1.f) { Pen.Alpha = 1.f - OrdersIn; Top(B); Me(B); Pen.Alpha = 1.f; } if (OrdersIn > 0.f) { Pen.Alpha = OrdersIn; Orders(B); Pen.Alpha = 1.f; }
	Centre(B); if (B.Ask.bOpen) Ask(B);
}
void AStrandHUD::Top(AStrandBattle& B)
{
	const FBattle& S = *B.Sim; const float Mid = Pen.W * 0.5f, Wide = 430, K = FStrandOptions::Get().Words; const FStrandStop High[] = {{0.f, 0.68f}, {0.5f, 0.36f}, {1.f, 0.f}}, Low[] = {{0.f, 0.f}, {1.f, 0.7f}}; Pen.Shade(0, 0, Pen.W, 250, MakeArrayView(High, 3), false); Pen.Shade(0, Pen.H - 270, Pen.W, 270, MakeArrayView(Low, 2), false);
	for (int32 I = 0; I < 2; ++I)
	{
		const float X = I ? Mid + 62 : Mid - 62 - Wide; Emblem(I, I ? X + Wide - 15 : X + 15, 44, 32); Pen.Text(Pen.Say(TEXT("Short"), I), I ? X + Wide - 40 : X + 40, 44, BodyBold, 25 * K, Bone, I ? 1.f : 0.f); Pen.Text(Comma(S.Fielded[I]), I ? X : X + Wide, 44, NameBold, 30 * K, Bone, I ? 0.f : 1.f); Bar(X, 66, Wide, 10, S.Resolve[I] / 100.f, Colours[I], I == 0);
	}
	Pen.Text(Minutes(S.Time), Mid, 54, NameBold, 36 * K, Bone, 0.5f);
	int32 Which = 0, Seat[2] = {0, 0}; for (const TUniquePtr<FDragon>& P : B.Dragons)      // each dragon under the army it fights for now
	{
		const int32 Id = Which++; if (!P) continue; const FDragon& D = *P; const int32 I = D.Side; const float Each = 205, X = I ? Mid + 62 + Wide - Each - Seat[I] * (Each + 20) : Mid - 62 - Wide + Seat[I] * (Each + 20); ++Seat[I]; const bool bGone = D.Down > 0.f; Pen.Sign(TEXT("dragon"), X + 14, 104, 28, bGone ? Soft : Bone); Pen.Text(ANSI_TO_TCHAR(DragonNames[Id]), X + 34, 98, Body, 22 * K, bGone ? Soft : Bone); Bar(X + 34, 113, Each - 34, 5, D.Health / D.MaxHealth, bGone ? Soft : Colours[I]);
	}
	float Long = 0; for (const FHoldPoint& P : S.Points) Long += Pen.Long(ANSI_TO_TCHAR(P.Name), Body, 23 * K) + 32; float X = Mid - (Long + 68) * 0.5f; for (const FHoldPoint& P : S.Points) { Pennant(P.Owner, X + 12, 148, 24); X += 32 + Pen.Text(ANSI_TO_TCHAR(P.Name), X + 32, 148, Body, 23 * K, Bone) + 34; }
}
void AStrandHUD::Me(AStrandBattle& B)
{
	const FHero& Q = B.Hero(); const FDragon* D = Ridden(B); const float K = FStrandOptions::Get().Words, X = 60, R = Pen.W - 60; float Y = Pen.H - 54;
	if (D) { Pen.Text(TEXT("Fire"), X, Y - 10, BodyBold, 23 * K, Lamp); Y -= 34; } Bar(X, Y - 8, 440, 8, D ? D->Fuel : B.Fighter ? B.Fighter->Stamina : 0.f, Lamp); Bar(X, Y - 34, 440, 16, D ? D->Health / D->MaxHealth : B.Fighter ? B.Fighter->Health / Q.Health : 0.f, Bone); Pen.Text(ANSI_TO_TCHAR(Q.Name), X, Y - 60, NameBold, 34 * K, Bone); Pen.Text(FString::Printf(TEXT("%s felled"), *Comma(B.Sim->PlayerKills)), X + 440, Y - 60, Body, 25 * K, Bone, 1.f);
	float HintsAt = Pen.H - 270;
	if (D)
	{
		const float High = D->Pos.Y - HeightAt(D->Pos.X, D->Pos.Z); const bool bLow = High < ArcherReach; Pen.Text(FString::Printf(TEXT("%d m"), FMath::RoundToInt(FMath::Max(0.f, High))), R, Pen.H - 148, NameBold, 52, Bone, 1.f); Pen.Text(TEXT("above the ground"), R, Pen.H - 108, Body, 25 * K, Bone, 1.f); Pen.Text(FString::Printf(TEXT("Archers can reach you below %d m"), int32(ArcherReach)), R, Pen.H - 68, bLow ? BodyBold : Body, 25 * K, bLow ? Lamp : Soft, 1.f); HintsAt = Pen.H - 220;
	}
	else
	{
		const int32 N = Hearing(B); const FLinearColor C = N ? Bone : Soft; float KX = R; const TPair<const TCHAR*, const TCHAR*> Keys[3] = {{TEXT("E"), TEXT("Hold")}, {TEXT("F"), TEXT("Follow me")}, {TEXT("Q"), TEXT("Charge")}};
		for (const auto& P : Keys) { KX -= Pen.Long(P.Value, Body, 26 * K); Pen.Text(P.Value, KX, Pen.H - 76, Body, 26 * K, C); KX -= 54; Pen.Key(P.Key, KX, Pen.H - 76); KX -= 26; } Pen.Text(Heard(N), R, Pen.H - 124, BodyBold, 26 * K, C, 1.f);
		const float T = Pen.Text(TEXT("See your companies"), R, Pen.H - 176, Body, 25 * K, Bone, 1.f); Pen.Key(TEXT("Tab"), R - T - 76, Pen.H - 176, 64);
	}
	if (B.Sim->Time < 40.f)      // the first moments: how to fight
	{
		Pen.Alpha *= FMath::Clamp((40.f - B.Sim->Time) * 0.5f, 0.f, 1.f); const TPair<const TCHAR*, const TCHAR*> Foot[4] = {{TEXT("Space"), TEXT("Dodge")}, {TEXT("Shift"), TEXT("Run")}, {TEXT("Right mouse"), Q.Kind == EHeroKind::Bow ? TEXT("Aim") : TEXT("Guard. Raise it late to turn the blow")}, {TEXT("Left mouse"), Q.Kind == EHeroKind::Bow ? TEXT("Hold to draw, let go to loose") : TEXT("Strike")}}, Air[4] = {{TEXT("Shift"), TEXT("Surge")}, {TEXT("S"), TEXT("Slower")}, {TEXT("W"), TEXT("Faster")}, {TEXT("Left mouse"), TEXT("Dragonfire")}};
		for (const auto& P : D ? Air : Foot) { const float T = Pen.Text(P.Value, R, HintsAt, Body, 24 * K, Bone, 1.f); Pen.Key(P.Key, R - T - 12 - Pen.KeyWide(P.Key), HintsAt); HintsAt -= 54; }
	}
}
void AStrandHUD::Centre(AStrandBattle& B)
{
	const float X = Pen.W * 0.5f, Y = Pen.H * 0.5f, K = FStrandOptions::Get().Words;
	if (B.MessageLeft > 0.f && !B.Ask.bOpen) { const float A = FMath::Min(1.f, B.MessageLeft * 2.f), Wide = Pen.Long(B.Message, NameBold, 42 * K); Pen.SignPart(TEXT("cloud"), X - Wide * 0.75f, 226, Wide * 1.5f, 116, 0.f, Fade(Ink, 0.5f * A)); Pen.Text(B.Message, X, 284, NameBold, 42 * K, Fade(Bone, A), 0.5f, 0.8f); }
	if (const FDragon* Mine = Ridden(B))
	{
		Pen.Sign(TEXT("sight"), X, Y, 80, Fade(Bone, 0.9f)); Pen.Sign(TEXT("disc"), X, Y, 8, Bone); int32 Which = 0;
		for (const TUniquePtr<FDragon>& P : B.Dragons)
		{
			const int32 Id = Which++; FVector2D At; if (!P || P.Get() == Mine || P->Down > 0.f || !Spotted(ToUnreal(P->Pos.X, P->Pos.Y, P->Pos.Z), At)) continue; const bool bFoe = P->Side != Mine->Side; const float Far = (P->Pos - Mine->Pos).Length(), BW = FMath::Clamp(17000.f / FMath::Max(1.f, Far), 60.f, 420.f), BH = BW * 0.6f, L = At.X - BW * 0.5f, T = At.Y - BH * 0.5f, Leg = FMath::Min(30.f, BW * 0.25f); const FLinearColor C = Fade(Colours[P->Side], bFoe ? 1.f : 0.6f);
			for (int32 I = 0; I < 4; ++I) { const float CX = I & 1 ? L + BW : L, CY = I & 2 ? T + BH : T; Pen.Rect(I & 1 ? CX - Leg : CX, CY - 2, Leg, 4, C); Pen.Rect(CX - 2, I & 2 ? CY - Leg : CY, 4, Leg, C); }
			Pen.Text(FString::Printf(TEXT("%s  %d m"), ANSI_TO_TCHAR(DragonNames[Id]), FMath::RoundToInt(Far)), At.X, T + BH + 24, BodyBold, 25 * K, Bone, 0.5f); if (bFoe) Bar(At.X - 100, T + BH + 44, 200, 8, P->Health / P->MaxHealth, C);
		}
	}
	else Pen.Sign(TEXT("disc"), X, Y, 8, Bone);
	if (B.MarkLeft > 0.f) { const float A = FMath::Min(1.f, B.MarkLeft * 12.f); if (B.MarkKind) Pen.Sign(TEXT("kill"), X, Y, 80, Fade(Blood, A)); else Pen.Sign(TEXT("hit"), X, Y, 72, Fade(Bone, A)); }
	if (TurnedAge < 0.7f) Pen.Sign(TEXT("turned"), X, Y, 240 * (1.f + 0.12f * FMath::Exp(-TurnedAge * 14.f)), Fade(Lamp, FMath::Min(1.f, (0.7f - TurnedAge) * 4.f))); else if (BlockAge < 0.35f) Pen.Sign(TEXT("block"), X, Y, 132, Fade(Soft, FMath::Min(1.f, (0.35f - BlockAge) * 5.f)));
	if (const FFighter* F = B.Fighter.Get(); F && F->SinceHit < 1.2f)
	{      // an arc on the side that the blow came from
		const float Off = F->LookYaw - F->HitFrom, Right = FMath::Sin(Off), Ahead = FMath::Cos(Off); Pen.Sign(TEXT("struck"), X + Right * 370, Y - Ahead * 370, 260, Fade(Blood, 0.92f * FMath::Min(1.f, (1.2f - F->SinceHit) * 1.6f)), FMath::RadiansToDegrees(FMath::Atan2(Ahead, -Right)));
	}
}
void AStrandHUD::Orders(AStrandBattle& B)
{
	const FBattle& S = *B.Sim; const int32 Mine = B.Hero().Side; const FVec P = Where(B); const FStrandStop Dark[] = {{0.f, 0.3f}, {0.5f, 0.14f}, {0.74f, 0.78f}, {1.f, 0.92f}}; Pen.Shade(0, 0, Pen.W, Pen.H, MakeArrayView(Dark, 4), false); Pen.Text(Heard(Hearing(B)), 60, 72, NameBold, 40, Bone);
	struct FTag { float X, Y, W, H; }; TArray<FTag> Taken; auto Free = [&](const FTag& T) { if (T.X < 10 || T.X + T.W > Pen.W - 10) return false; for (const FTag& Q : Taken) if (T.X < Q.X + Q.W + 6 && Q.X < T.X + T.W + 6 && T.Y < Q.Y + Q.H + 6 && Q.Y < T.Y + T.H + 6) return false; return true; };
	TArray<TPair<float, const FCompany*>> Near; for (const FCompany& C : S.Companies) if (C.State < EState::Rout) { const float Far = FMath::Sqrt(FMath::Square(C.X - P.X) + FMath::Square(C.Z - P.Z)); if (Far < 280.f) Near.Add({Far + (C.Side == Mine ? 0.f : 1000.f), &C}); } Near.Sort([](const auto& A, const auto& C) { return A.Key < C.Key; }); int32 Shown[2] = {0, 0};      // own companies first, the nearest of them on top
	for (const auto& N : Near)
	{
		const FCompany& C = *N.Value; const bool bOurs = C.Side == Mine; int32& Many = Shown[bOurs ? 0 : 1]; FVector2D At; if (Many >= (bOurs ? 9 : 6) || !Spotted(ToUnreal(C.X, HeightAt(C.X, C.Z) + 4.6f, C.Z), At)) continue; At.Y = FMath::Max(150.0, At.Y); if (At.Y > Pen.H * 0.66f) continue;
		if (!bOurs) { const FString T = FString::Printf(TEXT("%d strong, %d m"), C.Counted, FMath::RoundToInt(N.Key - 1000.f)); const float Wide = Pen.Long(T, BodyBold, 24) + 40; const FTag Tag{float(At.X) - Wide * 0.5f, float(At.Y) - 16, Wide, 32}; if (!Free(Tag)) continue; Taken.Add(Tag); ++Many; Pennant(C.Side, Tag.X + 15, float(At.Y), 30); Pen.Text(T, Tag.X + 40, float(At.Y), BodyBold, 24, Bone); continue; }
		const bool bHears = N.Key < Earshot, bOrder = C.Order != EOrder::None && C.OrderUntil > S.Time; const FString Doing = C.State == EState::Melee ? FString(TEXT("Fighting")) : !bOrder ? FString(TEXT("Waiting")) : C.Order == EOrder::Follow ? FString(TEXT("Following you")) : C.Order == EOrder::Charge ? FString(TEXT("Charging")) : FString::Printf(TEXT("Holding for %s"), *Minutes(C.OrderUntil - S.Time)), Who = FString::Printf(TEXT("%d %s"), C.Counted, ArmWords[C.Arm]);
		const float Wide = 84 + FMath::Max(Pen.Long(Who, NameBold, 29), Pen.Long(Doing, Body, 23)); const FTag Tag{float(At.X) - Wide * 0.5f, float(At.Y) - 74, Wide, 74}; if (!Free(Tag)) continue; Taken.Add(Tag); ++Many;
		Pen.Frame(TEXT("panel"), Tag.X, Tag.Y, Wide, 74, Fade(Ink, 0.74f)); Pen.Frame(bHears ? TEXT("panel_focus") : TEXT("panel_thin"), Tag.X, Tag.Y, Wide, 74, bHears ? Lamp : Fade(Bone, 0.4f)); Pen.Sign(Arms[C.Arm], Tag.X + 34, Tag.Y + 37, 40, Bone); Pen.Text(Who, Tag.X + 64, Tag.Y + 25, NameBold, 29, Bone, 0.f, 0.f); Pen.Text(Doing, Tag.X + 64, Tag.Y + 53, Body, 23, Soft, 0.f, 0.f);
	}
	for (const FHoldPoint& H : S.Points)
	{
		FVector2D At; if (!Spotted(ToUnreal(H.X, HeightAt(H.X, H.Z) + 7.f, H.Z), At)) continue; const FString T = FString::Printf(TEXT("%s, %d m"), ANSI_TO_TCHAR(H.Name), FMath::RoundToInt(FMath::Sqrt(FMath::Square(H.X - P.X) + FMath::Square(H.Z - P.Z)))); const float Wide = Pen.Long(T, BodyBold, 24) + 40; const FTag Tag{float(At.X) - Wide * 0.5f, FMath::Max(130.f, float(At.Y)) - 16, Wide, 32}; if (Tag.Y > Pen.H * 0.66f || !Free(Tag)) continue; Taken.Add(Tag); Pennant(H.Owner, Tag.X + 15, Tag.Y + 16, 30); Pen.Text(T, Tag.X + 40, Tag.Y + 16, BodyBold, 24, Bone);
	}
	Map(B, 60, Pen.H - 384, 470, 330); struct FOrder { const TCHAR *Key, *Head, *Text; }; const FOrder All[3] = {{TEXT("Q"), TEXT("Charge"), TEXT("Run at the nearest enemy.")}, {TEXT("F"), TEXT("Follow me"), TEXT("Form up on you and keep pace.")}, {TEXT("E"), TEXT("Hold here"), TEXT("Stand on this ground and let them come.")}};
	const float Each = (Pen.W - 660) / 3; for (int32 I = 0; I < 3; ++I) { const float X = 600 + I * Each; const float Wide = Pen.Key(All[I].Key, X, Pen.H - 190, 50); Pen.Text(All[I].Head, X + Wide + 14, Pen.H - 190, NameBold, 38, Bone); Pen.Wrapped(All[I].Text, X, Pen.H - 156, 290, Body, 25, Bone, 1.3f); }
	float R = Pen.W - 60; R -= Pen.Text(TEXT("to return"), R, 68, Body, 26, Bone, 1.f) + 12 + Pen.KeyWide(TEXT("Tab"), 64); Pen.Key(TEXT("Tab"), R, 68, 64); Pen.Text(TEXT("Let go of"), R - 12, 68, Body, 26, Bone, 1.f);
}
void AStrandHUD::Map(AStrandBattle& B, float X, float Y, float Wide, float High)
{
	const FBattle& S = *B.Sim; const float K = Wide / 1150.f, Mid = X + Wide * 0.5f, Level = Y + High * 0.5f; auto PX = [&](float V) { return Mid + V * K; }; auto PY = [&](float V) { return Level + V * K; }; auto On = [&](float A, float C) { return A > X + 6 && A < X + Wide - 6 && C > Y + 6 && C < Y + High - 6; };
	Pen.Frame(TEXT("panel"), X, Y, Wide, High, FLinearColor(0.02f, 0.014f, 0.008f, 0.94f)); const float Bank = PY(300.f), Far = FMath::Min(PY(360.f), Y + High - 3); Pen.Rect(X + 3, Bank, Wide - 6, Far - Bank, Deep); Pen.Rect(PX(16.f), Bank, 28 * K, Far - Bank, Fade(Water, 0.8f));      // the river and its ford
	for (float A = -330.f; A < 330.f; A += 26.f) Pen.Rect(PX(A), PY(0.f) - 1.5f, 15 * K, 3, Fade(Soft, 0.7f)); for (int32 I = 0; I < 3; ++I) { const float From[4] = {-260.f, -186.f, 5.f, 300.f}, To[3] = {-194.f, -5.f, 300.f}; Pen.Rect(PX(-330.f) - 2, PY(From[I]), 5, (To[I] - From[I]) * K, Soft); }      // the road, and the town wall with its gate and postern
	for (const FCompany& C : S.Companies) { if (C.State == EState::Gone) continue; const float A = PX(C.X), D = PY(C.Z); if (!On(A, D)) continue; const FLinearColor Ink2 = Fade(Colours[C.Side], C.State == EState::Rout ? 0.35f : 1.f); if (C.Side) Pen.Sign(TEXT("diamond"), A, D, 13, Ink2); else Pen.Rect(A - 5, D - 3, 10, 6, Ink2); }
	for (const FHoldPoint& P : S.Points) { Pen.Sign(TEXT("disc"), PX(P.X), PY(P.Z), 20, P.Owner < 0 ? Ink : Colours[P.Owner]); Pen.Sign(TEXT("ring"), PX(P.X), PY(P.Z), 28, Bone); }
	const FVec Here = Where(B); if (const float A = PX(Here.X), D = PY(Here.Z); On(A, D)) { Pen.Sign(TEXT("earshot"), A, D, Earshot * 2.f * K * 1.03f, Lamp); Pen.Sign(TEXT("arrow"), A, D, 24, Lamp, 180.f - FMath::RadiansToDegrees(B.Fighter ? B.Fighter->LookYaw : 0.f)); }
}
void AStrandHUD::Ask(AStrandBattle& B)
{
	const float Mid = Pen.W * 0.5f, Y = Pen.H * 0.6f, X = Mid - 520; Pen.Frame(TEXT("panel"), X, Y, 1040, 244, Fade(Ink, 0.86f)); Pen.Frame(TEXT("panel_edge"), X, Y, 1040, 244, Fade(Bone, 0.5f)); Pen.Text(Pen.Say(TEXT("Ask")), Mid, Y + 46, NameBold, 38, Bone, 0.5f);
	const TCHAR *Keys[2] = {TEXT("Q"), TEXT("E")}, *Heads[2] = {TEXT("AskTurn"), TEXT("AskStay")}, *Notes[2] = {TEXT("AskTurnNote"), TEXT("AskStayNote")}; for (int32 I = 0; I < 2; ++I) { const float L = X + 60 + I * 500; Pen.Key(Keys[I], L, Y + 116, 50); Pen.Text(Pen.Say(Heads[I]), L + 66, Y + 116, NameBold, 36, Colours[1 - I]); Pen.Text(Pen.Say(Notes[I]), L + 66, Y + 156, Body, 25, Bone); }
	Pen.Text(FString::Printf(TEXT("%d"), FMath::CeilToInt(FMath::Max(0.f, B.Ask.Left))), Mid, Y + 210, NameBold, 34, Lamp, 0.5f);
}
void AStrandHUD::Fallen(AStrandBattle& B)
{
	const float Mid = Pen.W * 0.5f, Y = Pen.H * 0.4f, Wait = B.Fighter ? B.Fighter->Wait : 4.f; Pen.Alpha = FMath::Clamp((5.f - Wait) * 1.6f, 0.f, 1.f); Pen.SignPart(TEXT("edge"), 0, 0, Pen.W, Pen.H, 0.f, Ink); Pen.Text(Pen.Say(TEXT("Fallen")), Mid, Y, Title, 140, Bone, 0.5f);
	Pen.Text(Pen.Say(TEXT("FallenNext")).Replace(TEXT("{n}"), *FString::Printf(TEXT("%d"), FMath::Max(1, FMath::CeilToInt(Wait)))), Mid, Y + 114, Name, 40, Bone, 0.5f); Pen.Text(Pen.Say(TEXT("FallenNote")), Mid, Y + 184, Body, 28, Bone, 0.5f); Pen.Alpha = 1.f;
}

// ---------------------------------------------------------------- pause and result
void AStrandHUD::Paused(AStrandBattle& B)
{
	const float Mid = Pen.W * 0.5f, Y = Pen.H * 0.5f - 176; Pen.Rect(0, 0, Pen.W, Pen.H, Fade(Ink, 0.68f)); Pen.Text(Pen.Say(TEXT("Paused")), Mid, Y, Title, 132, Bone, 0.5f); Pen.Text(Pen.Say(TEXT("PausedNote")), Mid, Y + 104, Name, 34, Bone, 0.5f);
	const bool bReturn = Button(TEXT("Return to the battle"), Mid - 210, Y + 164, 420), bSet = Button(Pen.Say(TEXT("Settings")), Mid - 210, Y + 258, 420, false), bLeave = Button(TEXT("Leave the field"), Mid - 210, Y + 352, 420, false); if (bReturn) B.SetPaused(false); else if (bSet) OpenSettings(0); else if (bLeave) { Page = EStrandPage::Main; Black = 1.f; B.ToMenu(); }
}
void AStrandHUD::Count(AStrandBattle& B)
{
	const FBattle& S = *B.Sim; for (int32 I = 0; I < 2; ++I) Standing[I] = Fell[I] = Fled[I] = 0; for (int32 I = 0; I < S.Count; ++I) { const int32 A = S.Side[I]; if (S.Dead[I] > 0.f) ++Fell[A]; else if (S.Out[I] || S.Companies[S.Company[I]].State >= EState::Rout) ++Fled[A]; else ++Standing[A]; }
}
void AStrandHUD::Result(AStrandBattle& B, bool bWon, int32 Winner)
{
	Winner = FMath::Clamp(Winner, 0, 1); const FHero& Q = B.Hero(); const FBattle& S = *B.Sim; const FStrandStop Dark[] = {{0.38f, 0.f}, {0.62f, 0.78f}, {1.f, 0.9f}}, Mirror[] = {{0.f, 0.9f}, {0.38f, 0.78f}, {0.62f, 0.f}}; Pen.Alpha = FMath::Clamp(Age * 1.6f, 0.f, 1.f); Pen.Shade(0, 0, Pen.W, Pen.H, bWon ? MakeArrayView(Dark, 3) : MakeArrayView(Mirror, 3), true);
	const float X = bWon ? Pen.W - 840 : 120; float Y = Pen.Wrapped(Pen.Say(bWon ? TEXT("Won") : TEXT("Lost")), X, Pen.H * 0.5f - 460, 760, Title, 142, Bone, 0.86f) + 20; Y = Pen.Wrapped(Pen.Say(TEXT("Result"), Winner), X, Y, 720, Name, 34, Bone, 1.3f) + 36;
	const float CA = X + 550, CB = X + 720; for (int32 I = 0; I < 2; ++I) { const float R = I ? CB : CA, T = Pen.Text(Pen.Say(TEXT("Short"), I), R, Y, BodyBold, 25, Bone, 1.f); Emblem(I, R - T - 24, Y, 30); } Y += 46;
	const TCHAR* Heads[3] = {TEXT("Still standing"), TEXT("Fallen"), TEXT("Fled")}; const int32* Rows[3] = {Standing, Fell, Fled}; for (int32 I = 0; I < 3; ++I) { Pen.Text(Heads[I], X, Y, Body, 27, Bone); Pen.Text(Comma(Rows[I][0]), CA, Y, NameBold, 36, Bone, 1.f); Pen.Text(Comma(Rows[I][1]), CB, Y, NameBold, 36, Bone, 1.f); Y += 50; }
	Y += 20; Pen.Text(ANSI_TO_TCHAR(Q.Name), X, Y, NameBold, 34, Bone); Y += 42; const int32 Downs = B.Falls(); FString Deeds = FString::Printf(TEXT("Felled %s and %s."), *Comma(S.PlayerKills), Downs ? *(FString(TEXT("fell ")) + Times(Downs)) : TEXT("never fell")); if (B.Fighter && B.Fighter->Turned) Deeds += FString::Printf(TEXT(" Turned %d %s."), B.Fighter->Turned, B.Fighter->Turned == 1 ? TEXT("blow") : TEXT("blows"));
	Pen.Text(Deeds, X, Y, Body, 29, Bone); Y += 42; Pen.Text(Pen.Say(TEXT("Lasted")).Replace(TEXT("{time}"), *Minutes(S.Winner >= 0 ? S.WonAt : S.Time)), X, Y, Body, 29, Bone); Y += 50;
	const bool bAgain = Button(TEXT("Fight again"), X, Y, 300), bOther = Button(TEXT("Choose another fighter"), X + 320, Y, 400, false), bMenu = Item(TEXT("Main menu"), X - 48, Y + 96); Pen.Alpha = 1.f;
	if (bAgain) B.Begin(B.HeroIndex); else if (bOther || bMenu) { Page = bOther ? EStrandPage::Fighter : EStrandPage::Main; Side = Q.Side; Pick = B.HeroIndex; Black = 1.f; B.ToMenu(); }
}

// ---------------------------------------------------------------- pictures for the unattended test
bool AStrandHUD::Tour(AStrandBattle& B)
{
	const bool bMenu = B.Phase == EStrandPhase::Menu; int32 Who = 0; FParse::Value(FCommandLine::Get(), TEXT("StrandDemo="), Who); if (bMenu ? Who >= 0 : B.Phase != EStrandPhase::Playing || B.Sim->Time < 45.f) return false;
	const int32 Most = bMenu ? 15 : 6; if (TourStep >= Most) return false; TourAge += GetWorld()->GetDeltaSeconds(); if (TourStep < 0 || TourAge > 4.f) { ++TourStep; TourAge = 0.f; bShot = false; if (TourStep >= Most) { Page = EStrandPage::Main; bSettings = false; return false; } }
	if (!bShot && TourAge > 3.f) { bShot = true; FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("StrandScreen_%s_%02d.png"), bMenu ? TEXT("menu") : *FString::Printf(TEXT("battle%d"), Who), TourStep), true, false); }
	if (bMenu)
	{
		bSettings = TourStep >= 11; Page = TourStep == 0 || bSettings ? EStrandPage::Main : TourStep < 3 ? EStrandPage::Sides : EStrandPage::Fighter; if (TourStep == 1 || TourStep == 2) Focus = Side = TourStep - 1; else Focus = 0;
		if (Page == EStrandPage::Fighter) { Pick = TourStep - 3; Side = Pick / 4; } if (bSettings) { Tab = TourStep - 11; Focus = Tab == 0 ? 5 : Tab; } return false;
	}
	Age = TourAge; if (TourStep == 0) Orders(B); else if (TourStep == 1) Fallen(B); else if (TourStep == 2) { Display(B); Ask(B); } else if (TourStep == 3) Paused(B); else { if (TourAge < 0.1f) Count(B); Result(B, TourStep == 4, TourStep == 4 ? B.Hero().Side : 1 - B.Hero().Side); } return true;
}
