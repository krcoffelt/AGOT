// What a named fighter does to the battle around him: friends take heart and enemies lose it, more so the better he does, and each of the eight does it in his own way.
// Plain C++17 that depends on nothing else. Metres and seconds. The numbers are ours, not from the book.
#pragma once
#include <array>
#include <cstdint>

namespace Strand
{
struct FGift
{
	const char* Name; const char* Text;                  // his own power, and what it does, for the screens
	float Radius;                                        // how far he is felt
	float Heart, Dread;                                  // morale a second to friends and from enemies within it, at full renown
	float Skill, Haste, Volley;                          // at full renown: added to friends' grit, and to their pace and rate of shooting as a share
	float Price, Lasts, Reach;                           // his power: seconds until it is ready again if he does nothing, how long it works, and how far
};
extern const std::array<FGift, 8> Gifts;                 // in the order of Heroes: Dustin, Pate, Rivers, Hugh, Ormund, Bryndon, Vyne, Daeron

// what he does to one company
struct FTouch
{
	float Heart = 0, Skill = 0, Haste = 1, Volley = 1, Floor = 0;      // Floor: its morale does not fall below this
	int Quarry = -1;                                     // bowmen shoot at this company
	bool bCharge = false, bBrace = false, bReturn = false;      // go in, stand fast, and come back if it has broken
};
struct FTouched { float X = 0, Z = 0; int Side = 0; bool bBow = false, bOwn = false, bBroken = false; };      // bOwn: his own people, as the Winter Wolves are Lord Dustin's

class FDeeds
{
public:
	FDeeds() = default;
	FDeeds(int InHero, int InSide) : Hero(InHero), Side(InSide) {}
	void Kill(int Men, bool bLeader = false);            // he has killed this many, or a named man
	void Fell();                                         // he is down
	void Update(float Dt, float InX, float InZ, float Wounds, bool bStanding);      // Wounds: 0 unhurt to 1 nearly dead
	bool CanUse() const { return Hero >= 0 && Ready >= 1.f && bUp; }
	bool Use(float AtX, float AtZ, int Quarry = -1);     // his power, at the place he is looking at; false if it is not ready
	bool Working() const { return Left > 0.f; }
	FTouch Touch(const FTouched& Who) const;
	float Pressure() const;                              // what the enemy's resolve loses a second while he is on top of the fight

	int Hero = -1, Side = 0; float Renown = 0;           // Renown: 0 to 1, how much the field is talking about him now
	float Ready = 0.35f, Left = 0, X = 0, Z = 0, SpotX = 0, SpotZ = 0; int Quarry = -1; bool bUp = true;
private:
	float Hurt = 0;
};
}
