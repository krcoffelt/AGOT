// The people you can play and the two dragons, as plain C++17 rules on top of StrandSim. No engine types.
#pragma once
#include "StrandSim.h"
#include "StrandWeapon.h"
#include <cmath>

namespace Strand
{
FVec Heading(float Yaw, float Pitch);

enum class EHeroKind : uint8_t { Blade, Spear, Bow, Rider };
struct FHero
{
	const char* Name; const char* Role; const char* Text; int Side; EHeroKind Kind;
	float Health, Damage, Speed, Range, ArcHalf, Swing;      // on foot
	float Turn, Breath;                                      // riders
};
extern const std::array<FHero, 8> Heroes;
extern const std::array<const char*, 2> DragonNames;

// what the player is asking for this frame
struct FHeroInput { float Forward = 0, Right = 0, LookYaw = 0, LookPitch = 0; bool bAttack = false, bGuard = false, bRun = false, bDodge = false, bSlow = false, bFlame = false;      // bFlame: light the next arrow, or put it out
	float Sway = 1;      // how much a long draw may tire his arms, 0 to 1. A setting
	FVec Eye, View; bool bEye = false; };      // where the player looks from, and at. Without it he looks out of the fighter's own eyes

class FDragon
{
public:
	explicit FDragon(int InSide) : Side(InSide), Rand(91u + uint32_t(InSide)) { Reset(); }
	void Reset();
	void Fly(FBattle& Battle, float Dt, float WantYaw, float WantPitch, float Throttle, bool bBreathe, bool bByPlayer);
	void Pilot(FBattle& Battle, float Dt, FDragon& Foe, bool bFoeIsPlayer);
	void Breathe(FBattle& Battle, float Dt, bool bBreathe, bool bByPlayer);      // the fire alone. Fly calls it; a dragon on the ground calls it by itself
	void Pierce(float Amount, const FVec& At, const FVec& Way, bool bWing);      // a bolt goes in. The body flinches in its next step
	bool Fighting() const { return Mode == EMode::Duel || Mode == EMode::Hide; }
	bool Scald(FDragon& Foe, float Dt) const;
	void Harm(float Amount);
	int FireKills = 0;    // confirmed casualties from this dragon, including AI passes
	FVec Mouth() const;
	int Side; FVec Pos, Vel, Aim, Hit; float Yaw = 0, Pitch = 0, Roll = 0, YawRate = 0, Speed = 30, Health = 100, MaxHealth = 100, Fuel = 1, Down = 0, Flap = 0, FlapAmount = 0.5f, Glow = 0; bool bBreathing = false, bScorching = false;
	// Its body is worked out in StrandClaws and StrandBeast, which leave the jaws' place here and take the blows from here.
	bool bGrounded = false, bPosed = false; FVec Jaws, Blow; float BlowSpin = 0, Stoop = 0; int Stung = 0;      // Jaws: from Pos to the mouth, if bPosed. Blow: a push not yet felt, metres a second. Stung: how many bolts have gone in. Stoop: 1 while it reaches down for a man, wings held high, and may fly lower than is safe
private:
	enum class EMode : uint8_t { Wait, Climb, Dive, Duel, Hide } Mode = EMode::Wait;
	FVec Goal; int Prey = -1, Work = -1; FVec SeenAt, Mark; float MarkClock = 0; float Clock = 0, FireTick = 0, Lost = 0; FRandom Rand;
};

class FFighter
{
public:
	FFighter(FBattle& InBattle, const FHero& InHero);
	~FFighter() { Battle.OnPlayerHit = nullptr; Battle.RemovePlayer(); Battle.Champion(-1, 0); }
	FFighter(const FFighter&) = delete; FFighter& operator=(const FFighter&) = delete;
	void Update(float Dt, const FHeroInput& In, FDragon& EnemyDragon);
	int Command(EOrder Order) { return Battle.GiveOrder(Order, Hero.Side, Pos.X, Pos.Z); }
	bool IsDown() const { return Dead > 0.f; }
	float RiposteTime() const { return Riposte; }
	float Dodging() const { return Dodge > 0.f ? Dodge * 2.f : 0.f; }      // 1 at the start of a dodge, 0 at its end
	const FHero& Hero; FVec Pos; float StrikeBrake=0, GuardRecoil=0; float Yaw = 0, LookYaw = 0, LookPitch = -0.2f, Health = 100, Stamina = 1, Attack = 0, Draw = 0, Guard = 0, Dead = 0, Phase = 0, Amp = 0, Hurt = 0, Shake = 0, SinceHit = 9, Wait = 0, HitFrom = 0; int Falls = 0, Combo = 0;
	bool bLanded = false, bBlocked = false, bLoosed = false;      // things that happened this update, for sound and effects
	FVec Velocity() const { return {VX,0,VZ}; }
	FHits LastHits;
	float GuardBreak=0.f;
	// The bow, on foot and in the saddle alike
	void HoldBow(const FHeroInput& In, float Dt, bool bCan = true);
	void LooseBow(const FVec& From, const FVec& Way, const FVec& Look, float Pull, FDragon& EnemyDragon);
private:
	bool PendingGuard=false;
	FWeaponSweep Sweep;
	void Spawn(); EBlow Struck(float Damage, float Facing=-1.f); void Sync();
	float Riposte=0.f, ParryRest=0.f, BufferedCut=0.f, BufferedDodge=0.f;
	bool FreshGuard=false, Counter=false, HeldAttack=false;
	FBattle& Battle; float VX = 0, VZ = 0, Dodge = 0, DodgeX = 0, DodgeZ = 0, Rest = 0, GuardFor = 0;
};
}
