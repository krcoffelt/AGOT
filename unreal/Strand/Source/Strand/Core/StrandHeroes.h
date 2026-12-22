// The people you can play and the three dragons, as plain C++17 rules on top of StrandSim. No engine types.
#pragma once
#include "StrandSim.h"
#include <cmath>

namespace Strand
{
struct FVec
{
	float X = 0, Y = 0, Z = 0;
	FVec operator+(const FVec& B) const { return {X + B.X, Y + B.Y, Z + B.Z}; }
	FVec operator-(const FVec& B) const { return {X - B.X, Y - B.Y, Z - B.Z}; }
	FVec operator*(float S) const { return {X * S, Y * S, Z * S}; }
	float Dot(const FVec& B) const { return X * B.X + Y * B.Y + Z * B.Z; }
	float Length() const { return std::sqrt(Dot(*this)); }
	FVec Unit() const { const float L = Length(); return L > 1e-6f ? *this * (1.f / L) : FVec{0, 0, 1}; }
};
FVec Heading(float Yaw, float Pitch);

enum class EHeroKind : uint8_t { Blade, Spear, Bow, Rider };
struct FHero
{
	const char* Name; const char* Role; const char* Text; int Side; EHeroKind Kind;
	float Health, Damage, Speed, Range, ArcHalf, Swing;      // on foot
	int Dragon = -1; EUnit Unit = EUnit::Foot;               // riders: which dragon. The rest: whom he leads out
};
extern const std::array<FHero, 8> Heroes;

// The three dragons. Every array of dragons is in this order, whichever side they are on.
enum EDragon : uint8_t { Tessarion, Vermithor, Silverwing, DragonCount };
struct FBreed
{
	const char* Name; const char* Rider; int Side;      // Side: whom it starts with
	float Length, Health, Speed, Turn, Breath, Fire;    // metres from nose to tail; Breath: how long it can burn; Fire: metres burned at once
	float HomeX, HomeZ;                                 // where it circles until it joins the fight
};
extern const std::array<FBreed, DragonCount> Breeds;

// what the player is asking for this frame
struct FHeroInput { float Forward = 0, Right = 0, LookYaw = 0, LookPitch = 0; bool bAttack = false, bGuard = false, bRun = false, bDodge = false, bSlow = false; };

class FDragon
{
public:
	explicit FDragon(int InId) : Id(InId), Side(Breeds[size_t(InId)].Side), Rand(91u + uint32_t(InId)) { Reset(); }
	void Reset();
	void Fly(FBattle& Battle, float Dt, float WantYaw, float WantPitch, float Throttle, bool bBreathe, bool bByPlayer);
	void Pilot(FBattle& Battle, float Dt, std::array<FDragon, DragonCount>& Wing, int Ridden = -1);      // flies itself. Ridden: the dragon the player is on
	bool Scald(std::array<FDragon, DragonCount>& Wing, float Dt) const;      // burns any enemy dragon in the breath; true if there was one
	const FBreed& Breed() const { return Breeds[size_t(Id)]; }
	void Join() { bJoined = true; }                      // leaves its circle and fights
	void BurnTown(int Passes) { Join(); TownLeft = Passes; }      // sets the town alight before it does anything else
	void Harm(float Amount);
	void Salute(const FVec& At) { Friend = At; bSalute = true; }      // its first flight crosses low over this spot, without fire, before it goes hunting
	FVec Mouth() const;
	int Id, Side; bool bJoined = false; FVec Pos, Vel, Aim, Hit; float Yaw = 0, Pitch = 0, Roll = 0, YawRate = 0, Speed = 30, Health = 100, MaxHealth = 100, Fuel = 1, Down = 0, Flap = 0, FlapAmount = 0.5f, Glow = 0; bool bBreathing = false, bScorching = false;
private:
	enum class EMode : uint8_t { Wait, Climb, Dive, Duel, Pass, Town } Mode = EMode::Wait;
	FVec Goal, Friend; bool bSalute = false; int Prey = -1, TownLeft = 0; float Clock = 0, FireTick = 0; FRandom Rand;
};
using FWing = std::array<FDragon, DragonCount>;
inline FWing Hatch() { return {FDragon(Tessarion), FDragon(Vermithor), FDragon(Silverwing)}; }

class FFighter
{
public:
	FFighter(FBattle& InBattle, const FHero& InHero);
	~FFighter() { Battle.OnPlayerHit = nullptr; Battle.RemovePlayer(); }
	FFighter(const FFighter&) = delete; FFighter& operator=(const FFighter&) = delete;
	void Update(float Dt, const FHeroInput& In, FWing& Wing);
	int Command(EOrder Order) { return Battle.GiveOrder(Order, Hero.Side, Pos.X, Pos.Z); }
	bool IsDown() const { return Dead > 0.f; }
	float Dodging() const { return Dodge > 0.f ? Dodge * 2.f : 0.f; }      // 1 at the start of a dodge, 0 at its end
	const FHero& Hero; FVec Pos; float Yaw = 0, LookYaw = 0, LookPitch = -0.2f, Health = 100, Stamina = 1, Attack = 0, Draw = 0, Guard = 0, Dead = 0, Phase = 0, Amp = 0, Hurt = 0, Shake = 0, SinceHit = 9, Wait = 0, HitFrom = 0; int Falls = 0, Combo = 0, Blocks = 0, Turned = 0;      // Blocks and Turned count the blows that were stopped and those thrown back
	bool bLanded = false, bBlocked = false, bLoosed = false;      // things that happened this update, for sound and effects
	FHits LastHits;
private:
	void Spawn(); EBlow Struck(float Damage); void Sync();
	FBattle& Battle; float VX = 0, VZ = 0, Dodge = 0, DodgeX = 0, DodgeZ = 0, Rest = 0, GuardFor = 0; bool bRang = false;      // bRang: a blow met the guard since the last update
};
}
