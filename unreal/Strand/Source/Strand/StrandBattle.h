// The one actor that runs the battle: steps the simulation, draws both armies, the dragons, the tide and the field, and moves the camera.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandHeroes.h"
#include "GameFramework/Actor.h"
#include "StrandAssets.h"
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
struct FStrandPuff { FVector At, Vel; FLinearColor Colour; float Age = 0, Life = 1, Size0 = 1, Size1 = 1, Glow = 0, Rise = 0, Drag = 1; };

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
	TUniquePtr<Strand::FBattle> Sim; TUniquePtr<Strand::FFighter> Fighter; TUniquePtr<Strand::FDragon> Dragons[2];
	const Strand::FHero& Hero() const { return Strand::Heroes[HeroIndex]; }
	bool IsDemo() const { return bDemo; }
	int32 Falls() const { return Fighter ? Fighter->Falls : DragonFalls; }

private:
	void Muster();
	void BuildField();
	void BuildArmies();
	UInstancedStaticMeshComponent* MakePool(FStrandPool& Pool, UStaticMesh* Mesh, UMaterialInterface* Material, int32 Count, bool bShadow, int32 Floats = 6);
	UStaticMeshComponent* Place(UStaticMesh* Mesh, const FTransform& At);
	UMaterialInstanceDynamic* Skinned(const FString& Set, const FStrandRig& Rig, bool bTwoSided);
	Strand::FHeroInput ReadInput(float Dt);
	void PlayRider(float Dt, const Strand::FHeroInput& In);
	void ReadEvents();
	void DrawArmies(float Dt);
	void DrawDragons(float Dt);
	void DrawEffects(float Dt);
	void MoveCamera(float Dt);
	void Puff(const FVector& At, const FVector& Vel, float Life, float Size0, float Size1, const FLinearColor& Colour, float Glow, float Rise = 0, float Drag = 1);
	bool AddCrowd(const FString& Files, UMaterialInstanceDynamic* Material, const FStrandRig& Rig, float Share);
	void ShowSoldier(int32 Crowd, int32 Lod, const FVector& At, float Yaw, float RowA, float RowB, float Blend, float Seed, float Hurt);

	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Water;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Sand;
	UPROPERTY() TArray<TObjectPtr<UObject>> Keep;      // everything built at start-up, held against garbage collection
	TArray<FStrandCrowd> Crowds; TArray<int32> KindCrowds[6], KindLooks[6]; FStrandTroupe Troupe; TArray<FStrandNear> Near; TArray<uint8> CrowdOf; TArray<int8> LookOf;
	FStrandRig DragonRigs[2]; FStrandPool DragonPools[2][2], ArrowPool, PuffPool, FlagPool;
	TArray<FStrandPuff> Puffs; TArray<FTransform> Stuck; int32 NextStuck = 0;
	float Clock = 0, Yaw = 0, Pitch = 0, Shake = 0, DragonHurt = 0, DragonClip[2] = {0, 0}, DragonBlend[2] = {0, 0}, SparePuff = 0; int32 DragonFalls = 0; bool bSnap = true, bWasDown = false;
	FVector Eye = FVector::ZeroVector;
	void Demo(float Dt); bool bDemo = false; int32 DemoHero = -1; float DemoClock = 0, DemoShot = 0; TArray<float> DemoFrames; double DemoCost[7] = {}; bool bDemoProfiled = false;      // unattended runs, see Demo()
};
