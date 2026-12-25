// Joins Core/StrandDirector to the game: which scenes play, the keys that leave them, their words and the camera. AStrandHUD::Scene draws the words.
// Content/StrandData/story.csv holds one line for each: a name, a comma and the text. Behind the name .siege is for the siege alone, and .0 or .1 for one side.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandDirector.h"

class APlayerController;
class UCameraComponent;

class FStrandStory
{
public:
	void Open();
	void Begin(int32 InHero, int32 InSide, bool bDemo, bool bStraightIn);      // a battle starts. bStraightIn: the launcher asked for the fight itself, so there is no opening
	void Reset() { Director.Reset(); bWaiting=false; }
	// Whether the player has no control now: during a scene, and until the key that left it is let go
	bool Holds(const APlayerController* PC, bool bDemo);
	// Real is unscaled time. After the battle is stepped and before its events are cleared
	void Frame(float Real, Strand::FBattle& Battle, const Strand::FDragon& Pale, const Strand::FDragon& Rust, const Strand::FPlayerView& Me);
	void Look(UCameraComponent* Camera, FVector& Eye) const;
	FString Words() const;
	Strand::FDirector Director;

private:
	TMap<FString, FString> Lines;
	int32 Hero=0, Side=0, LastHero=-1, EndFor=0;
	float Film=0.f, EndAt=-1.f;
	bool bFilm=false, bWaiting=false;
};
