// The scorpions in the game: draws what Core/StrandScorpion works out, the machines, their crews and every bolt, and turns what happens
// into sound, dust, fire and words. The models come from tools/battle/scorpion.py and scorpion_crew.py. If one is missing there are no scorpions at all.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandScorpion.h"
#include "StrandBattle.h"

class FStrandScorpions
{
public:
	void Open(AStrandBattle& Game);                          // once, after the armies are built
	void Muster(AStrandBattle& Game);                        // for each new battle
	void Step(AStrandBattle& Game, float Dt, bool bField);   // after the dragons have moved. bField: false in the menu
	void Draw(AStrandBattle& Game);

private:
	enum EPiece { Base, Yoke, Stock, Pieces };
	enum { Suits = 4, Folk = 8 };                            // three archers' suits and the captain's, and the faces the crews share
	// The Greens' crews in the soldiers' own parts, as whole as they are close by and in the lighter copies farther off.
	struct FDressed { FStrandPool Cloth[2], Kit, Armour[Suits], Head[Folk]; };
	bool Dress(AStrandBattle& Game, FDressed& To, bool bMiddle);
	void Man(const FVector& Eye, const FVector& Spot, int32 Who, const float* Clip);
	void Bolt(const FVector& Eye, const Strand::FVec& Nock, const Strand::FVec& Way, bool bFlies);
	void Happened(AStrandBattle& Game, const Strand::FShotEvent& E);
	bool bReady = false, bWarned = false;
	TUniquePtr<Strand::FScorpions> Rules;
	FStrandRig Works, Drill;                                 // the bow's own joints, and the crew's
	FStrandPool Whole[Pieces], Burnt[Pieces], Bolts, Crew[2];
	FDressed Near, Middle;
	FStrandPool Distant[Suits], Shade[Suits];                // the crowd's meshes, and the same ones casting a shadow for whoever is drawn in parts
	bool bDressed = false;
	TArray<float> WasDrawn, NextSmoke;
};
