// Everything the player sees around the fight: menus, settings, the battle display, orders, pause and result. Drawn on the canvas with StrandPen.
// The words are in Content/StrandData/screens/words.csv and the emblems in tools/screens/make_signs.py.
#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "InputCoreTypes.h"
#include "StrandPen.h"
#include "StrandScreens.generated.h"

class AStrandBattle;
class UTexture2D;
struct FStrandOptions;
enum class EStrandPhase : uint8;

enum class EStrandPage : uint8 { Main, Sides, Fighter };

UCLASS()
class AStrandHUD : public AHUD
{
	GENERATED_BODY()
public:
	virtual void BeginPlay() override;
	virtual void DrawHUD() override;

private:
	// one place that can be chosen with the mouse, the arrow keys or a gamepad
	struct FSpot { float X, Y, W, H; bool bRow; };
	struct FHit { bool bOn = false, bGo = false; int32 Step = 0; };
	FHit Spot(float X, float Y, float Wide, float High, bool bRow = false);      // a row takes left and right for itself
	void ReadKeys(AStrandBattle& B);
	void Steer();
	void Go(EStrandPage To);
	void OpenSettings(int32 InTab);
	void CloseSettings();
	void Fresh();                                      // a new screen: nothing pressed before counts
	bool Pressed(std::initializer_list<FKey> Keys) const;

	void Main(AStrandBattle& B); void Sides(AStrandBattle& B); void Fighter(AStrandBattle& B); void Settings(AStrandBattle& B); void ControlList();
	void Look(AStrandBattle& B);                       // points the menu's camera at whoever is being chosen
	void Display(AStrandBattle& B); void Top(AStrandBattle& B); void Me(AStrandBattle& B); void Centre(AStrandBattle& B); void Orders(AStrandBattle& B); void Map(AStrandBattle& B, float X, float Y, float Wide, float High); void Ask(AStrandBattle& B); void Fallen(AStrandBattle& B);
	void Paused(AStrandBattle& B); void Result(AStrandBattle& B, bool bWon, int32 Winner); void Count(AStrandBattle& B);
	bool Tour(AStrandBattle& B);                       // "-StrandScreens" with "-StrandDemo": shows and photographs every screen in turn. True if it drew one itself

	bool Button(const FString& S, float X, float Y, float Wide, bool bMain = true);
	bool Item(const FString& S, float X, float Y);
	bool BackKey(const FString& S);
	void Emblem(int32 Side, float X, float Y, float Size);
	void Flame(float X, float Y, float Size);
	void Pennant(int32 Of, float X, float Y, float Size);
	void Bar(float X, float Y, float Wide, float High, float Fill, const FLinearColor& Colour, bool bFromRight = false);
	void Row(const TCHAR* Name, const FHit& Hit, float Y);
	int32 Cycle(const TCHAR* Name, const FString& Value, float& Y);
	bool Slider(const TCHAR* Name, float& Value, float Least, float Most, float Step, const FString& Shown, float& Y);
	bool Spotted(const FVector& World, FVector2D& Out) const;

	UPROPERTY() TObjectPtr<UTexture2D> Sheet;
	FStrandPen Pen; FLinearColor Colours[2]; EStrandPage Page = EStrandPage::Main; int32 Side = 0, Pick = 0, Tab = 0, Focus = 0; bool bSettings = false, bChanged = false, bTour = false, bOrders = false;
	TArray<FSpot> Spots, Last; FVector2D Mouse = FVector2D(-1, -1), WasMouse = FVector2D(-1, -1); bool bMoved = false, bClicked = false, bHeld = false, bConfirm = false, bBack = false, bSteered = false, bShot = false; int32 StepX = 0, StepY = 0;
	EStrandPhase WasPhase = EStrandPhase(0); float Age = 0, TourAge = 0, Black = 0, Rate = 0, BlockAge = 9, TurnedAge = 9, OrdersIn = 0, Clock = 0; int32 Blocks = 0, Turned = 0, Seen = -1, SeenPage = -1, TourStep = -1, Standing[2] = {}, Fell[2] = {}, Fled[2] = {};
};
