// Battle dialogue and story. No engine dependencies or use of the simulation's RNG.
#pragma once
#include "StrandHeroes.h"

namespace Strand
{
struct FScene { const char* Title; const char* Text; };
struct FSpeech { const char* Text; const char* Clip; };
extern const FScene Scenes[11];   // eight chapters, Black or Green victory, epilogue
extern const char* const Backstories[8];
extern const FSpeech Script[780];

enum class ECall { Charge, Order, Hurt, Kill, Win, Lose, Ground, Tide, Fire, Wounded, Ranks };
struct FUtterance
{
	int Speaker = -1;     // Heroes index, then 8 and 9 for the two armies
	ECall Call = ECall::Charge;
	const FSpeech* Speech = nullptr;
	int Side() const { return Speaker < 8 ? Speaker / 4 : Speaker - 8; }
	const char* Name() const { return Speaker < 8 ? Heroes[Speaker].Name : Speaker == 8 ? "Footly man" : "Hightower man"; }
};

// One shuffle bag per speaker and situation, retained between rematches.
class FScriptDeck
{
public:
	explicit FScriptDeck(uint32_t Seed) : Random(Seed) {}
	FUtterance Draw(int Speaker, ECall Call, int Allowed = 0x7fff);
private:
	struct FBag { int Used = 0, Last = 0; };
	FBag Bags[10][6];
	FRandom Random;
};

class FDialogue
{
public:
	explicit FDialogue(uint32_t Seed) : Deck(Seed), Random(Seed ^ 0xa72b91u) {}
	void Begin(int Player);
	// Called after the fighter and both dragons have moved, before Events is cleared.
	// Returns only new lines. Pass the clip length back through Started.
	FUtterance Update(float Dt, const FBattle& B, const FFighter* Fighter, const FDragon& Pale, const FDragon& Rust, bool Surge, EOrder Order);
	void Started(float Duration);
private:
	struct FRequest { int Speaker = -1; ECall Call = ECall::Charge; int Priority = 0; int Allowed = 0x7fff; float Until = 0; };
	void Offer(int Speaker, ECall Call, int Priority, int Allowed = 0x7fff);
	void Companies(const FBattle& B);
	bool Hears(const FVec& At, float Range) const;
	bool HearsMan(const FBattle& B, int Side) const;
	void Events(const FBattle& B);
	FScriptDeck Deck;
	FRandom Random;
	FRequest Pending;
	FVec Ear;      // where the player is, not the camera
	int Player = 0, Kills = 0, Burnt[2] = {};
	float Clock = 0, FreeAt = 0, Health = 0, DragonHealth[2] = {}, NextCompany = 0, NextTide = 0;
	float Ready[10] = {}, Rest[11] = {};
	bool WasSurging = false, Flame[2] = {}, Finished = false;
};
}
