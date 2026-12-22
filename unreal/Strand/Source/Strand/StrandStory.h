// Shows what Core/StrandDirector decides: the camera of the scenes, the dark bands, the words and the lights of the last view.
// The words are in Content/StrandData/story.csv: a name, a comma, the line. A name may end in .0 or .1 for one army, or in .own or .foe.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandDirector.h"

class AActor;
class APlayerController;
class UCameraComponent;
class UCanvas;
class UInstancedStaticMeshComponent;

class FStrandStory
{
public:
	void Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep);
	void Reset() { Director.Reset(); Show(-1.f); }
	void Begin(int32 InHero, bool bDemo);                 // a battle starts
	void Input(APlayerController* PC, bool bDemo);        // a key that leaves the scene
	// after the battle is stepped and before its events are cleared. Real is unscaled time
	void Frame(float Real, Strand::FBattle& Battle, const Strand::FDragon& Pale, const Strand::FDragon& Rust, const Strand::FPlayerView& Me);
	void Look(UCameraComponent* Camera, FVector& Eye) const;      // only while Director.HasCamera()
	bool Draw(UCanvas* Canvas, bool bPaused, class FStrandPen* Pen = nullptr) const;        // the bands and the words. True while the battle's own display should stay away
	FString Words(Strand::ELine Line, bool bOwn = true) const;
	Strand::FDirector Director;

private:
	void Show(float Share);
	UInstancedStaticMeshComponent* Lamps = nullptr; TMap<FString, FString> Lines; int32 Hero = 0, LastHero = -1; float Shown = -1.f, Film = 0; bool bFilm = false, bDemoScene = false; float EndAt = -1.f; int32 EndFor = 0;
};
