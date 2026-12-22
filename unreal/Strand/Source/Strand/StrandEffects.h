// Draws what Core/StrandFx works out: cards for fire, smoke, liquid and sparks, lights for the fires, marks on the ground, and every arrow.
// A card is written to the graphics card once, when it is born. Its material (Content/Python/strand_effects.py) moves it from then on.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandFx.h"

class AActor;
class UDecalComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;

class FStrandEffects
{
public:
	void Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep);      // Keep holds what is made here against garbage collection
	void Reset();
	void Event(const Strand::FBattle& Battle, const Strand::FBattleEvent& E);
	void Guard(const Strand::FFighter& Fighter);
	void Frame(const Strand::FBattle& Battle, TConstArrayView<Strand::FBreather> Dragons, const FVector& InEye, const FVector& Look, float Dt);      // up to three dragons, always in the same order
	void Frame(const Strand::FBattle& Battle, const Strand::FDragon& Pale, const Strand::FDragon& Rust, const FVector& InEye, const FVector& Look, float Dt);
	void SetTown(std::vector<Strand::FHouse> Houses) { Fx.Town.Build(MoveTemp(Houses)); }      // call after Open, and again only if the town itself changes
	Strand::FTownFire& Town() { return Fx.Town; }      // State says how black and how burnt each house is; Events says what caught or fell. Clear Events after reading.

private:
	static constexpr int32 Sheets = int32(Strand::ESheet::Count), Floats = 18, MaxStuck = 1800, MaxMarks = 72, MaxBlood = 48;
	struct FMark { UDecalComponent* Decal = nullptr; UMaterialInstanceDynamic* Skin = nullptr; float Until = 0; };
	UInstancedStaticMeshComponent* Pool(UStaticMesh* Mesh, UMaterialInterface* Material, int32 Count, int32 NumFloats);
	void Arrows(const Strand::FBattle& Battle, const FVector& Look);
	void Leave(const Strand::FScorch& Mark);

	AActor* Owner = nullptr; Strand::FFx Fx; FVector Eye = FVector::ZeroVector;
	UInstancedStaticMeshComponent *Cards[Sheets] = {}, *Flying = nullptr, *Stuck = nullptr; UMaterialInstanceDynamic* Skins[Sheets] = {}; int32 NextCard[Sheets] = {}, NextStuck = 0, WereFlying = 0, NextMark[2] = {}; bool bStuckMoved = false;
	TArray<UPointLightComponent*> Lights; TArray<FMark> Marks[2];      // 0 scorched, 1 blood
	TArray<FTransform> Shafts;
};
