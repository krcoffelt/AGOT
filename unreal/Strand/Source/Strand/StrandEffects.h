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
namespace Strand { struct FCombatant; }

class FStrandEffects
{
public:
	void Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep);      // Keep holds what is made here against garbage collection
	void Reset();
	void Event(const Strand::FBattle& Battle, const Strand::FBattleEvent& E);
	void Guard(const Strand::FFighter& Fighter);
	// the attack has reached this spot of the town: roofs near it catch one by one until this many burn in all
	void TownBurns(const Strand::FVec& At, int32 Roofs) { Fx.Town.Reach(At, Roofs); }
	void Claw(const Strand::FBattle& Battle, const Strand::FClawNote& Note, float Length) { Fx.Claw(Battle, Note, Length); }
	Strand::FFx& Cardmaker() { return Fx; }      // for whoever has an effect of its own to ask for
	void Touches(Strand::FCombatant* Actors, int32 Count);
	bool bBowView = false;
	void Frame(const Strand::FBattle& Battle, const Strand::FDragon& Pale, const Strand::FDragon& Rust, const FVector& InEye, const FVector& Look, float Dt);

private:
	static constexpr int32 Sheets = int32(Strand::ESheet::Count), Floats = 18, MaxStuck = 1800, MaxMarks = 72, MaxBlood = 48;
	struct FMark { UDecalComponent* Decal = nullptr; UMaterialInstanceDynamic* Skin = nullptr; float Until = 0; };
	UInstancedStaticMeshComponent* Pool(UStaticMesh* Mesh, UMaterialInterface* Material, int32 Count, int32 NumFloats);
	void Arrows(const Strand::FBattle& Battle, const FVector& Look);
	void Leave(const Strand::FScorch& Mark);
	void GroundDetail(const Strand::FVec& Camera);
	void DrawTimber();
	UInstancedStaticMeshComponent* Splinters = nullptr;
	TArray<FTransform> TimberPoses;
	Strand::FRandom Scatter{51731};
	float WindTime = 0.f;
	TArray<Strand::FBattleEvent, TInlineAllocator<16>> Impacts;
	bool bGuarded = false;
	Strand::FVec GuardSpot;

	AActor* Owner = nullptr; Strand::FFx Fx; FVector Eye = FVector::ZeroVector;
	UInstancedStaticMeshComponent *Cards[Sheets] = {}, *Flying = nullptr, *Streaks = nullptr, *Stuck = nullptr; UMaterialInstanceDynamic* Skins[Sheets] = {}; int32 NextStuck = 0, WereFlying = 0, WereStrokes = 0, NextMark[2] = {}; bool bStuckMoved = false, bJetDrawn[2] = {};
	TArray<UPointLightComponent*> Lights; TArray<FMark> Marks[2];      // 0 scorched, 1 blood
	TArray<FTransform> Shafts, Strokes;      // near arrows at their true size, and far ones as thin strokes
};
