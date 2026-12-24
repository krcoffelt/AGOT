// The one actor that runs the battle: steps the simulation, draws both armies, the dragons, the tide and the field, and moves the camera.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandBlur.h"
#include "Core/StrandTale.h"
#include "GameFramework/Actor.h"
#include "StrandAssets.h"
#include "StrandField.h"
#include "StrandEffects.h"
#include "StrandOptions.h"
#include "StrandSound.h"
#include "StrandStory.h"
#include "StrandTroupe.h"
#include "StrandBattle.generated.h"

class UCameraComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;

UENUM()
enum class EStrandPhase : uint8 { Menu, Playing, Paused, Over };

// a pool of instances drawn with one mesh. Spare instances are parked at zero size, so nothing is added or removed mid-battle.
struct FStrandPool
{
	UInstancedStaticMeshComponent* Mesh = nullptr; TArray<FTransform> Where; TArray<float> Data; int32 Used = 0, LastUsed = 0, Floats = 6;
	bool Add(const FVector& At, const float* Values, const FQuat& Turn = FQuat::Identity, const FVector& Size = FVector::OneVector);
	void Flush();
};
// one kind of soldier as the distant crowd draws them, at four levels of detail
struct FStrandCrowd { FStrandRig Rig; FStrandPool Pools[4]; };

UCLASS()
class AStrandBattle : public AActor
{
	GENERATED_BODY()
public:
	AStrandBattle();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float Dt) override;

	void Begin(int32 HeroIndex);
	void ToMenu();
	void SetPaused(bool bPause);
	void Say(const FString& Text, float Seconds = 2.6f) { Message = Text; MessageLeft = Seconds; }

	EStrandPhase Phase = EStrandPhase::Menu;
	int32 HeroIndex = 0, MarkKind = 0; float MarkLeft = 0, MessageLeft = 0; FString Message;
	TUniquePtr<Strand::FBattle> Sim; TUniquePtr<Strand::FFighter> Fighter; Strand::FWing Dragons = Strand::Hatch();      // in the order of Strand::EDragon, whichever side they are on
	Strand::EMode Mode = Strand::EMode::Yours; Strand::FTale Tale;      // Begin takes Mode from the options. Tale.Choice is Asking while Hugh has to choose; the screens answer through Ask
	const Strand::FHero& Hero() const { return Strand::Heroes[HeroIndex]; }
	bool IsRider() const { return Hero().Kind == Strand::EHeroKind::Rider; }
	Strand::FDragon& Mount() { return Dragons[FMath::Max(0, Hero().Dragon)]; }      // only for a rider
	int32 MySide() const { return IsRider() ? Dragons[Hero().Dragon].Side : Hero().Side; }      // Hugh can change sides, so ask here and not the hero
	FStrandSound Sound;
	FStrandStory Story;      // the opening, the big moments and the last scene
	bool bMenuView = false; Strand::FView MenuView; void Cut() { bSnap = true; }      // the screens choose what the menu looks at
	FStrandAsk Ask;          // the choice put to the player in the middle of the fight
	bool IsDemo() const { return bDemo; }
	int32 Falls() const { return Fighter ? Fighter->Falls : DragonFalls; }

private:
	void Muster();
	FStrandField Field;
	void BuildArmies();
	UInstancedStaticMeshComponent* MakePool(FStrandPool& Pool, UStaticMesh* Mesh, UMaterialInterface* Material, int32 Count, bool bShadow, int32 Floats = 6);
	UStaticMeshComponent* Place(UStaticMesh* Mesh, const FTransform& At);
	UMaterialInstanceDynamic* Skinned(const FString& Set, const FStrandRig& Rig, bool bTwoSided);
	Strand::FHeroInput ReadInput(float Dt);
	void DriveDemo(Strand::FHeroInput& In, float Dt);
	void PlayRider(float Dt, const Strand::FHeroInput& In);
	void ReadEvents();
	void DrawArmies(float Dt);
	void DrawDragons(float Dt);
	void MoveCamera(float Dt);
	void TellStory(float Real);
	bool AddCrowd(const FString& Files, UMaterialInstanceDynamic* Material, const FStrandRig& Rig, float Share);
	void ShowSoldier(int32 Crowd, int32 Lod, const FVector& At, float Yaw, float RowA, float RowB, float Blend, float Seed, float Hurt);

	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TArray<TObjectPtr<UObject>> Keep;      // everything built at start-up, held against garbage collection
	TArray<FStrandCrowd> Crowds; TArray<int32> KindCrowds[6], KindLooks[6]; FStrandTroupe Troupe; TArray<FStrandNear> Near; TArray<uint8> CrowdOf; TArray<int8> LookOf;
	FStrandRig DragonRigs[3]; FStrandPool DragonPools[3][2], FlagPool;
	Strand::FBlur Blur; void BlurFrame(float Dt);
	FStrandEffects Effects;      // fire, sparks, blood, arrows, mud and dust
	float Clock = 0, Yaw = 0, Pitch = 0, Shake = 0, DragonHurt = 0, DragonClip[3] = {}, DragonBlend[3] = {}, DragonSize[3] = {1, 1, 1}; int32 DragonFalls = 0; bool bSnap = true, bWasDown = false, bPadRun = false;
	FVector Eye = FVector::ZeroVector; Strand::FView PlayView;
	void Demo(float Dt); bool bDemo = false; int32 DemoHero = -1; float DemoClock = 0, DemoShot = 0; TArray<float> DemoFrames; double DemoCost[8] = {}; bool bDemoProfiled = false;      // unattended runs, see Demo()
};
