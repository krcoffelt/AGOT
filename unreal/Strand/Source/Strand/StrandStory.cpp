#include "StrandStory.h"
#include "Camera/CameraComponent.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "StrandPen.h"
#include "UnrealClient.h"

using namespace Strand;

namespace
{
const TCHAR* LineNames[int32(ELine::Count)] = {TEXT(""), TEXT("Place"), TEXT("Host"), TEXT("Town"), TEXT("Dragons"), TEXT("Hero"), TEXT("Horn"), TEXT("Won"), TEXT("Lost"), TEXT("Contact"), TEXT("OursBreak"), TEXT("TheirsBreak"), TEXT("Postern"), TEXT("Ormund"), TEXT("Dustin"), TEXT("Tessarion"), TEXT("Betrayal"), TEXT("Crossing")};
}

void FStrandStory::Open()
{
	TArray<FString> Rows; const FString File = FPaths::ProjectContentDir() / TEXT("StrandData/story.csv"); if (!FFileHelper::LoadFileToStringArray(Rows, *File)) UE_LOG(LogTemp, Warning, TEXT("Tumbleton: no words for the story in %s"), *File);
	for (const FString& Row : Rows) { FString Name, Text; if (Row.Split(TEXT(","), &Name, &Text)) Lines.Add(Name.TrimStartAndEnd(), Text.TrimStartAndEnd().TrimQuotes().Replace(TEXT("\\n"), TEXT("\n"))); }
	bDemoScene = FParse::Param(FCommandLine::Get(), TEXT("StrandStory")); bFilm = bDemoScene; FString End; if (FParse::Value(FCommandLine::Get(), TEXT("StrandEnd="), EndAt)) FParse::Value(FCommandLine::Get(), TEXT("StrandWinner="), EndFor);
}
void FStrandStory::Begin(int32 InHero, bool bDemo)
{
	Reset(); Hero = InHero; Side = Heroes[Hero].Side; Film = 0; if (!bDemo || bDemoScene) Director.Open(!bDemo && LastHero == InHero);      // another try with the same person starts at the horn
	LastHero = InHero;
}
void FStrandStory::Input(APlayerController* PC, bool bDemo)
{
	if (!PC || bDemo || !Director.HasCamera() || Director.bOver) return; const bool bOpening = Director.Scene == EScene::Opening; if (Director.Clock - (bOpening && Director.Clock >= FDirector::HeroAt ? FDirector::HeroAt : 0.f) < 0.6f) return;      // not the click that started the battle
	for (const FKey& K : {EKeys::SpaceBar, EKeys::Enter, EKeys::LeftMouseButton, EKeys::Gamepad_FaceButton_Bottom}) if (PC->WasInputKeyJustPressed(K)) { Director.Skip(); return; }
}
void FStrandStory::Frame(float Real, FBattle& Battle, const FWing& Wing, const FPlayerView& Me)
{
	Side = Me.Side;
	if (EndAt >= 0.f && Battle.Winner < 0 && Battle.Time >= EndAt) { Battle.Winner = EndFor; Battle.WonAt = Battle.Time; }      // for tests: "-StrandEnd=100 -StrandWinner=1"
	Director.Update(Real, Battle, Wing, Me);
	if (Director.bHorn) for (int32 S = 0; S < 2; ++S)      // the sound answers a charge with that army's horn and shouts
	{
		const float D = S ? 1.f : -1.f, X = S == Me.Side ? Me.Pos.X : D * 185.f, Z = Me.Pos.Z; Battle.Events.push_back({EEvent::Charge, X, 0.f, Z, 0.f, 0.f, 0.f, S, false, 0});
	}
	if (bFilm && Director.HasCamera() && !Director.bOver && (Film -= Real) <= 0.f) { Film = 2.f; FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("StrandStory_%d_%d_%02d.png"), Hero, int32(Director.Scene), FMath::RoundToInt(Director.Clock)), true, false); }
}
void FStrandStory::Look(UCameraComponent* Camera, FVector& Eye) const
{
	const FView& V = Director.View; Eye = ToUnreal(V.Eye.X, V.Eye.Y, V.Eye.Z); Camera->SetWorldLocationAndRotation(Eye, FVector(V.Look.X, V.Look.Z, V.Look.Y).Rotation()); Camera->SetFieldOfView(V.Fov);
}
FString FStrandStory::Words(ELine Line, bool bOwn) const
{
	if (Line == ELine::None) return FString(); const FString Name = LineNames[int32(Line)]; const FString* Text = Lines.Find(Name + (Side ? TEXT(".1") : TEXT(".0"))); if (!Text) Text = Lines.Find(Name + (bOwn ? TEXT(".own") : TEXT(".foe"))); if (!Text) Text = Lines.Find(Name); if (!Text) return FString();
	const FHero& H = Heroes[Hero]; return Text->Replace(TEXT("{name}"), ANSI_TO_TCHAR(H.Name)).Replace(TEXT("{role}"), ANSI_TO_TCHAR(H.Role)).Replace(TEXT("{dragon}"), ANSI_TO_TCHAR(Breeds[FMath::Max(0, Director.MomentDragon)].Name));
}
bool FStrandStory::Draw(UCanvas* Canvas, bool bPaused, FStrandPen* Pen) const
{
	const float W = Canvas->ClipX, H = Canvas->ClipY, Band = FMath::Max(0.f, (H - W / 2.39f) * 0.5f) * Director.Bars;
	auto Fill = [&](float Y, float Tall, float Alpha) { FCanvasTileItem T(FVector2D(0, Y), FVector2D(W, Tall), FLinearColor(0, 0, 0, Alpha)); T.BlendMode = SE_BLEND_Translucent; Canvas->DrawItem(T); };
	if (Band > 0.5f) { Fill(0, Band, 1.f); Fill(H - Band, Band, 1.f); } if (Director.Dark > 0.f) Fill(0, H, Director.Dark);
	if (!Director.HasCamera() || Director.bOver) return false; if (bPaused) return true;
	const float U = H / 1080.f; UFont* Font = GEngine->GetLargeFont(); float TW = 0, TH = 1; Canvas->TextSize(Font, TEXT("Ag"), TW, TH);
	auto Write = [&](const FString& S, float Y, float Size, float Alpha) { if (Pen) { Pen->Text(S, Pen->W * 0.5f, Y / Pen->U + Size * 0.6f, Size > 30.f ? EStrandFace::NameBold : EStrandFace::Name, Size, FLinearColor(0.86f, 0.79f, 0.65f, Alpha), 0.5f, 0.8f); return; } const float K = Size * U / FMath::Max(1.f, TH); float SW = 0, SH = 0; Canvas->TextSize(Font, S, SW, SH, K, K); FCanvasTextItem T(FVector2D((W - SW) * 0.5f, Y), FText::FromString(S), Font, FLinearColor(0.86f, 0.79f, 0.65f, Alpha)); T.Scale = FVector2D(K, K); T.BlendMode = SE_BLEND_Translucent; T.EnableShadow(FLinearColor(0, 0, 0, 0.8f * Alpha)); Canvas->DrawItem(T); };
	const float Alpha = FMath::Clamp((Director.LineAge - 0.8f) / 0.8f, 0.f, 1.f) * FMath::Clamp((5.2f - Director.LineAge) / 0.8f, 0.f, 1.f);
	if (Alpha > 0.f) { TArray<FString> Rows; Words(Director.Line).ParseIntoArray(Rows, TEXT("\n")); for (int32 I = 0; I < Rows.Num(); ++I) Write(Rows[I], H - Band - (150.f - I * 52.f) * U, I ? 28.f : 40.f, Alpha); }
	if (Director.Scene == EScene::Opening && Director.Clock > 2.f && Director.Clock < FDirector::HornAt) Write(TEXT("Space to skip"), H - 44.f * U, 20.f, 0.6f);
	return true;
}
