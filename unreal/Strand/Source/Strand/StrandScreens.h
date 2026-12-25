#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "StrandScreens.generated.h"

class AStrandBattle;

// The menu, the battle display and the pause and result screens, drawn directly on the game canvas.
UCLASS()
class AStrandHUD : public AHUD
{
	GENERATED_BODY()
public:
	virtual void DrawHUD() override;
private:
	friend class FStrandSettings;
	void LoadArt();
	UPROPERTY(Transient) TObjectPtr<class UTexture2D> Portraits[2];
	TSharedPtr<const struct FCompositeFont> DisplayFace;
	bool bArtLoaded=false;
	int32 LastPick=-1;
	double SelectedAt=0;
	void Portrait(int Index,float X,float Y,float W,float H,float Alpha=1.f,bool bFeather=false);
	void Gradient(float X,float Y,float W,float H,FLinearColor Start,FLinearColor End,bool bVertical=false);
	void Frame(float X,float Y,float W,float H,FLinearColor Tint,bool bAccented=false);
	void Rule(float X,float Y,float W);
	bool Over(float X,float Y,float W,float H) const;
	bool Prompt(const FString& Key,const FString& Action,float X,float Y,float W);
	void Entry(const AStrandBattle& B);
	void Opening(const AStrandBattle& B);       // what has begun and what to do, for the first seconds of a battle and of each phase of the siege
	void SiegePage(const AStrandBattle& B);     // phase, goal, calls and the task at hand
	void Loading(bool bSiege,float Alpha);
	void Scene(const AStrandBattle& B);         // the dark bands and the words of the opening and of the last scene
	void Bands(const AStrandBattle& B);
	void Results(AStrandBattle& B,int Winner);
	void Diamond(float X,float Y,float Radius,const FLinearColor& Colour,float Thickness=1.6f);
	void Insignia(int RoleIndex,float X,float Y,const FLinearColor& Tint);
	void TacticalMap(const AStrandBattle& B);
	void Scorpions(const AStrandBattle& B);      // what a rider needs to know of the bows that can reach them
	void CaptureInterface(AStrandBattle& B);
	int32 InterfaceFrame=0;
	bool bChoosing=false, bUsingPad=false;
	int32 PauseFocus=0;
	bool bLeaving=false;      // "Leave the game?" is on the screen, over the menu or the pause page
	int32 LeaveFocus=0;
	void AskToLeave();
	void Cross();      // to the other battle
	void Leave(bool bQuit);
	void LeaveQuestion(bool bInBattle);
	void Menu(AStrandBattle& B);
	void Display(AStrandBattle& B);
	void PauseMenu(AStrandBattle& B);
	void Remember(const AStrandBattle& B);
	static constexpr int32 Places=5;
	int32 PlaceSeen[Places]={}, LastPlace=-1, SeenHero=-1;
	float PlaceNews[Places]={}, KeysLeft=0, SeenTime=0;      // seconds left to show a changed place's name, and the list of keys
	float OpeningLeft=0, DetailLeft=0, TaskLeft=0;      // the opening words, the siege's details, the brighter task prompt
	int32 SeenStage=0, SeenTask=0, LeaveIn=-1;      // LeaveIn: frames the loading screen still has before the level is loaded again
	float Curtain=0;      // the same screen, lifting from the new field
	bool bBegun=false, bAsking=false, bSeenWalking=false, bSeenPad=false;      // bAsking: the player holds the button for names and keys
	void Chronicle();
	void Subtitle(const AStrandBattle& B, float Y);
	void PauseAction(AStrandBattle& B,int Index);
	int32 StoryPage = -1;
	bool Button(const FString& Text, float X, float Y, float W, float H, const FLinearColor& Fill, const FLinearColor& Ink, float Size);
	void Text(const FString& S, float X, float Y, const FLinearColor& Colour, float Size, float Align = 0.f);
	void Wrapped(const FString& S, float X, float Y, float W, const FLinearColor& Colour, float Size);
	void Bar(float X, float Y, float W, float H, float Fill, const FLinearColor& Colour, bool bFromRight = false);
	int32 Side = 0, Pick = 0; float U = 1; bool bClicked = false; FVector2D Mouse = FVector2D(-1, -1);
};
