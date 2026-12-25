#include "StrandStory.h"
#include "Camera/CameraComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "StrandAssets.h"
#include "UnrealClient.h"

using namespace Strand;

namespace
{
const TCHAR* const WordNames[]={TEXT(""),TEXT("Place"),TEXT("Attack"),TEXT("Defence"),TEXT("Dragon"),TEXT("Hero"),TEXT("Won"),TEXT("Lost")};
static_assert(UE_ARRAY_COUNT(WordNames)==size_t(EWords::Count),"One name in story.csv for each of EWords");
}

void FStrandStory::Open()
{
	const TCHAR* Args=FCommandLine::Get();
	const FString File=FPaths::ProjectContentDir()/TEXT("StrandData/story.csv");
	TArray<FString> Rows;
	if (!FFileHelper::LoadFileToStringArray(Rows,*File)) UE_LOG(LogTemp,Warning,TEXT("The scenes have no words: %s is missing."),*File);
	for (const FString& Row : Rows)
	{
		FString Name, Text;
		if (Row.Split(TEXT(","),&Name,&Text)) Lines.Add(Name.TrimStartAndEnd(),Text.TrimStartAndEnd().Replace(TEXT("\\n"),TEXT("\n")));
	}
	bFilm=FParse::Param(Args,TEXT("StrandStory"));
	// For looking at the last scene: "-StrandEnd=40 -StrandWinner=1" ends the battle after 40 seconds in favour of the Greens.
	if (FParse::Value(Args,TEXT("StrandEnd="),EndAt)) FParse::Value(Args,TEXT("StrandWinner="),EndFor);
}
void FStrandStory::Begin(int32 InHero, int32 InSide, bool bDemo, bool bStraightIn)
{
	Reset();
	Hero=InHero;
	Side=InSide;
	Film=0.f;
	Director.bOff=bDemo && !bFilm;      // runs that measure see only the battle
	if (!bStraightIn || bFilm) Director.Open(!bFilm && LastHero==InHero);      // another try with the same person starts at the player
	LastHero=InHero;
}
bool FStrandStory::Holds(const APlayerController* PC, bool bDemo)
{
	const bool bScene=Director.HasCamera();
	if (!PC || bDemo) return bScene;
	bool bDown=false, bPressed=false;
	for (const FKey& Key : {EKeys::SpaceBar,EKeys::Enter,EKeys::LeftMouseButton,EKeys::Gamepad_FaceButton_Bottom})
	{
		bDown|=PC->IsInputKeyDown(Key);
		bPressed|=PC->WasInputKeyJustPressed(Key);
	}
	if (bScene)
	{
		if (bPressed && !Director.bOver && Director.Into()>.6f) Director.Skip();      // not with the key that started the battle
		bWaiting=true;
	}
	else if (bWaiting) bWaiting=bDown;      // so that leaving a scene is not also a blow, a dodge or the signal to attack
	return bScene || bWaiting;
}
void FStrandStory::Frame(float Real, FBattle& Battle, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me)
{
	if (EndAt>=0.f && Battle.Winner<0 && Battle.Time>=EndAt) Battle.Winner=EndFor;
	Director.Update(Real,Battle,Pale,Rust,Me);
	// The sound answers a charge with that army's horn and shouts. The siege blows its own when the muster is over.
	if (Director.bHorn && !Battle.Story)
		for (int32 S=0; S<2; ++S)
			Battle.Events.push_back({EEvent::Charge,Me.Pos.X,0.f,S==Me.Side ? Me.Pos.Z : Me.Pos.Z+Armies[Me.Side].Dir*200.f,0.f,0.f,0.f,S,false,-1});
	if (Director.bMoment) UE_LOG(LogTemp,Display,TEXT("STORY moment=%d at %.1fs"),int32(Director.Moment),Battle.Time);
	if (bFilm && Director.HasCamera() && !Director.bOver && (Film-=Real)<=0.f)
	{
		Film=2.f;
		FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Story%s_%d_%d_%02d.png"),Town::IsSiege() ? TEXT("Siege") : TEXT("Field"),
			Hero,int32(Director.Scene),FMath::RoundToInt(Director.Clock)),true,false);
	}
}
void FStrandStory::Look(UCameraComponent* Camera, FVector& Eye) const
{
	const auto& V=Director.View;
	Eye=ToUnreal(V.Eye.X,V.Eye.Y,V.Eye.Z);
	Camera->SetWorldLocationAndRotation(Eye,FVector(V.Look.X,V.Look.Z,V.Look.Y).Rotation());
	Camera->SetFieldOfView(V.Fov);
}
FString FStrandStory::Words() const
{
	const FString Name=WordNames[int32(Director.Words)], Mine=FString::Printf(TEXT(".%d"),Side), Siege=TEXT(".siege");
	const FString* Text=nullptr;
	if (Town::IsSiege()) { Text=Lines.Find(Name+Siege+Mine); if (!Text) Text=Lines.Find(Name+Siege); }
	if (!Text) Text=Lines.Find(Name+Mine);
	if (!Text) Text=Lines.Find(Name);
	if (!Text) return FString();
	const FHero& H=Town::IsSiege() ? SiegeHero(Hero) : Heroes[Hero];
	return Text->Replace(TEXT("{name}"),ANSI_TO_TCHAR(H.Name)).Replace(TEXT("{role}"),ANSI_TO_TCHAR(H.Role));
}
