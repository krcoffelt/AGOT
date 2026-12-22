// The day at Tumbleton: when the heavy foot go in, the Wolves come out, the dragons arrive and two of them change sides.
// Plain C++17 on top of the battle's rules. Call Update after FBattle::Step and before the events are cleared.
#pragma once
#include "StrandHeroes.h"

namespace Strand
{
// Yours: the fight decides who lives and who wins, though the betrayal still comes. Written: it goes as the histories tell it.
enum class EMode : uint8_t { Yours, Written };
// Hugh Hammer's choice, which is the player's when they ride Vermithor in their own battle
enum class EChoice : uint8_t { None, Asking, Loyal, Turned };

class FTale
{
public:
	FTale() = default;
	FTale(EMode InMode, int InHero) : Mode(InMode), Hero(InHero) {}
	void Begin(FBattle& B, FWing& Wing);                 // once, before the first step
	void Update(float Dt, FBattle& B, FWing& Wing, int PlayerFalls);
	void Choose(bool bTurn) { if (Choice == EChoice::Asking) Answer = bTurn ? 1 : 0; }

	EMode Mode = EMode::Yours; int Hero = -1;
	EChoice Choice = EChoice::None; float ChoiceLeft = 0;      // seconds left to answer. No answer keeps faith with the blacks
	float TownFire = 0;                                  // how much of the town is burning, 0 to 1

	static constexpr float ChargeAt = 95.f, SallyAt = 80.f, DustinSallyAt = 25.f, OrmundBy = 225.f, TessarionBy = 240.f, HughTessarionBy = 140.f, BetrayalAfter = 45.f, GateAfter = 100.f, ChoiceTime = 15.f;
private:
	void Turn(FBattle& B, FDragon& D);
	int Answer = -1; bool bCharged = false, bDaeron = false, bUlf = false, bGate = false; float Meet = 0, DaeronAt = 0, BetrayedAt = 0;
};
}
