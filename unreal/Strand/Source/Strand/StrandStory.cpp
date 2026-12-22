#include "StrandStory.h"
#include "Camera/CameraComponent.h"
#include "CanvasItem.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "StrandAssets.h"
#include "StrandPen.h"
#include "UnrealClient.h"

using namespace Strand;

namespace
{
const TCHAR* LineNames[int32(ELine::Count)] = {TEXT(""), TEXT("Place"), TEXT("Hero"), TEXT("Horn"), TEXT("Won"), TEXT("Lost"), TEXT("Dragons"), TEXT("Contact"), TEXT("OursBreak"), TEXT("TheirsBreak"), TEXT("Tide")};
}

void FStrandStory::Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep)
{
	TArray<FString> Rows; const FString File = FPaths::ProjectContentDir() / TEXT("StrandData/story.csv"); if (!FFileHelper::LoadFileToStringArray(Rows, *File)) UE_LOG(LogTemp, Warning, TEXT("Gullmarch Strand: no words for the story in %s"), *File);
	for (const FString& Row : Rows) { FString Name, Text; if (Row.Split(TEXT(","), &Name, &Text)) Lines.Add(Name.TrimStartAndEnd(), Text.TrimStartAndEnd().TrimQuotes().Replace(TEXT("\\n"), TEXT("\n"))); }
	bDemoScene = FParse::Param(FCommandLine::Get(), TEXT("StrandStory")); bFilm = bDemoScene; FString End; if (FParse::Value(FCommandLine::Get(), TEXT("StrandEnd="), EndAt)) FParse::Value(FCommandLine::Get(), TEXT("StrandWinner="), EndFor);
	UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")); if (!Ball) return;
	Lamps = NewObject<UInstancedStaticMeshComponent>(InOwner); Keep.Add(Lamps); Lamps->SetMobility(EComponentMobility::Movable); Lamps->SetupAttachment(InOwner->GetRootComponent()); Lamps->SetStaticMesh(Ball); Lamps->SetMaterial(0, StrandAssets::Material(TEXT("M_StoryLight")));
	Lamps->SetCollisionEnabled(ECollisionEnabled::NoCollision); Lamps->SetCastShadow(false); Lamps->SetAffectDynamicIndirectLighting(false); Lamps->SetCanEverAffectNavigation(false); Lamps->SetVisibility(false); Lamps->RegisterComponent();
	TArray<FTransform> Where; Where.Init(FTransform(FQuat::Identity, FVector(0, 0, -1e5), FVector::ZeroVector), FDirector::LampCount); Lamps->AddInstances(Where, false, true);
}
void FStrandStory::Begin(int32 InHero, bool bDemo)
{
	Reset(); Hero = InHero; Film = 0; if (!bDemo || bDemoScene) Director.Open(!bDemo && LastHero == InHero);      // another try with the same person starts at the horn
	LastHero = InHero;
}
void FStrandStory::Input(APlayerController* PC, bool bDemo)
{
	if (!PC || bDemo || !Director.HasCamera() || Director.bOver) return; const bool bOpening = Director.Scene == EScene::Opening; if (Director.Clock - (bOpening && Director.Clock >= 20.f ? 20.f : 0.f) < 0.6f) return;      // not the click that started the battle
	for (const FKey& K : {EKeys::SpaceBar, EKeys::Enter, EKeys::LeftMouseButton, EKeys::Gamepad_FaceButton_Bottom}) if (PC->WasInputKeyJustPressed(K)) { Director.Skip(); return; }
}
void FStrandStory::Frame(float Real, FBattle& Battle, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me)
{
	if (EndAt >= 0.f && Battle.Winner < 0 && Battle.Time >= EndAt) { Battle.Winner = EndFor; Battle.WonAt = Battle.Time; }      // for tests: "-StrandEnd=100 -StrandWinner=1"
	Director.Update(Real, Battle, Pale, Rust, Me);
	if (Director.bHorn) for (int32 S = 0; S < 2; ++S)      // the sound answers a charge with that army's horn and shouts
	{
		const float D = S ? 1.f : -1.f, X = S == Me.Side ? Me.Pos.X : D * 185.f, Z = Me.Pos.Z; Battle.Events.push_back({EEvent::Charge, X, 0.f, Z, 0.f, 0.f, 0.f, S, false, 0});
	}
	Show(Director.Dusk > 0.f ? Director.Lights : -1.f);
	if (bFilm && Director.HasCamera() && !Director.bOver && (Film -= Real) <= 0.f) { Film = 2.f; FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("StrandStory_%d_%d_%02d.png"), Hero, int32(Director.Scene), FMath::RoundToInt(Director.Clock)), true, false); }
}
void FStrandStory::Show(float Share)
{
	if (!Lamps || Share == Shown) return; Shown = Share; Lamps->SetVisibility(Share >= 0.f); if (Share < 0.f) return;
	for (int32 I = 0; I < FDirector::LampCount; ++I)
	{
		const FVec P = FDirector::Light(Director.LightsOf, I); const float Lit = FMath::Clamp(Share * (FDirector::LampCount + 4.f) - I, 0.f, 1.f), Far = (P - Director.View.Eye).Length(), Size = FMath::Max(0.35f, Far * 0.0024f) * Lit;      // never smaller than a few pixels
		Lamps->UpdateInstanceTransform(I, FTransform(FQuat::Identity, ToUnreal(P.X, P.Y, P.Z), FVector(Size)), true, I == FDirector::LampCount - 1, true);
	}
}
void FStrandStory::Look(UCameraComponent* Camera, FVector& Eye) const
{
	const FView& V = Director.View; Eye = ToUnreal(V.Eye.X, V.Eye.Y, V.Eye.Z); Camera->SetWorldLocationAndRotation(Eye, FVector(V.Look.X, V.Look.Z, V.Look.Y).Rotation()); Camera->SetFieldOfView(V.Fov);
	FPostProcessSettings& P = Camera->PostProcessSettings; P.bOverride_SceneColorTint = true; P.SceneColorTint = FMath::Lerp(FLinearColor::White, FLinearColor(0.42f, 0.5f, 0.78f), Director.Dusk);
}
FString FStrandStory::Words(ELine Line, bool bOwn) const
{
	if (Line == ELine::None) return FString(); const int32 Side = Hero / 4; const FString Name = LineNames[int32(Line)]; const FString* Text = Lines.Find(Name + (Side ? TEXT(".1") : TEXT(".0"))); if (!Text) Text = Lines.Find(Name + (bOwn ? TEXT(".own") : TEXT(".foe"))); if (!Text) Text = Lines.Find(Name); if (!Text) return FString();
	const FHero& H = Heroes[Hero]; return Text->Replace(TEXT("{name}"), ANSI_TO_TCHAR(H.Name)).Replace(TEXT("{role}"), ANSI_TO_TCHAR(H.Role)).Replace(TEXT("{dragon}"), ANSI_TO_TCHAR(DragonNames[bOwn ? Side : 1 - Side]));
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
