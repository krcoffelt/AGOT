// The Battle of Gullmarch Strand as plain C++17: every soldier, company, arrow and objective, with no engine types.
// Units are metres and seconds; x runs between the armies, z runs from the dunes (-) to the sea (+), y is up.
// Unreal draws it (see StrandBattle.cpp) and Tests/sim_test.cpp runs it on its own.
#pragma once
#include "StrandCaptain.h"
#include "StrandDeeds.h"
#include "StrandHost.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>

namespace Strand
{
enum EArm : uint8_t { Blade = 0, Spear = 1, Bow = 2 };
enum class EState : uint8_t { Form, Melee, Rout, Gone };
enum class EOrder : uint8_t { None, Follow, Charge, Hold };
// What the renderer, the effects and the sound can hook into. X, Y, Z is always the point of contact and VX, VY, VZ the way the force went.
//   Blow        a weapon arrives. Met says at what, Side is the striker's, Index the man struck (Count is the player), bKilled whether it killed him
//   Fall        a body lands. Index is the man, bKilled is false if he will get up again
//   Loose       an archer shoots. Index is the archer
//   ArrowHit    an arrow in a man. Index is the man, Side the archer's
//   ArrowStuck  an arrow in the ground;   PlayerArrow: the player's own arrow hit someone
//   Charge, Rout, PointTaken: a company runs in (Index is the company), a company breaks (Side), a hold point changes hands (Index, Side)
// Blow, Fall, Loose and ArrowHit are only sent within EarR of EarX, EarZ, which the renderer keeps at the camera.
enum class EEvent : uint8_t { Blow, Fall, Loose, ArrowHit, ArrowStuck, PlayerArrow, Charge, Rout, PointTaken };
enum class EMet : uint8_t { Air, Weapon, Shield, Armour, Flesh };
// what a man's body is busy with. Only Ready men choose; the rest are carried through by what was done to them.
enum class EAct : uint8_t { Ready, Swing, Loose, Parry, Dodge, Stagger, Down, Rise };

constexpr float FieldW = 2400.f, FieldD = 1600.f, HalfW = 1200.f, HalfD = 800.f;
constexpr float BridgeZ0 = -456.f, BridgeZ1 = 624.f, BridgeStep = 24.f, BridgeDeck = 11.f;
constexpr float TideLow = -1.5f, TideHigh = 1.35f, TideStart = 60.f, TideFull = 780.f, Gravity = 9.8f;

class FRandom
{
public:
	explicit FRandom(uint32_t Seed) : A(Seed) {}
	float Next();      // 0 to 1
private:
	uint32_t A;
};

float RawHeight(float X, float Z);
float HeightAt(float X, float Z);      // sampled from a 4 m grid
float TideAt(float Time);
float ShoreZ(float Tide);              // the furthest seaward line on which men can stand and fight
bool PierExists(int K);
bool PierPush(float& X, float& Z, float Radius);      // true when the point was inside a pier and has been moved out
void MoveOnGround(float& X, float& Y, float& Z, float& VX, float& VZ, float Dt, float Radius,
                  float MaxX, float MinZ, float MaxZ);
void AdvanceGait(float& Phase, float& Amp, float Distance, float Dt, float Response, float ShortStep=0.f);
float SlopeSpeed(float Rise);

struct FArmy { const char* Name; int Men; float Dir; float Grit; std::array<float, 3> Mix; };
extern const std::array<FArmy, 2> Armies;      // 0: the Merrow Wardens, 1: the Harrow Levy

struct FCompany
{
	int Side = 0, Alive = 150, Foe = -1, Claims = 0, Counted = 0;
	EArm Arm = Blade; EState State = EState::Form; EOrder Order = EOrder::None; bool bRallied = false;
	float GoalX = 0, GoalZ = 0, X = 0, Z = 0, Yaw = 0, Distance = 999, Morale = 1, Delay = 0, Speed = 0, OrderUntil = 0;
	int First = 0, Men = 150, NearId = -1;               // First: its first man. Men: how many it mustered. NearId: the enemy company nearest to it
	float Drill = 0.3f, HalfWide = 10, Open = 1, SinYaw = 0, CosYaw = 1, VX = 0, VZ = 0, NearFoe = 999;      // Open: how far apart the men stand now, 1 as mustered
	float Grit = 1, Volley = 1; EPlan Plan = EPlan::Wait; FMind Mind;      // Grit: the army's, and whatever a hero nearby adds. Volley: how much faster its bowmen shoot
};
struct FHoldPoint { const char* Name; float X, Z, R; float Y = 0, Hold = 0; int Owner = -1; bool bFlooded = false; };
struct FBattleEvent { EEvent Type; float X, Y, Z, VX, VY, VZ; int Side; bool bKilled; int Index; EMet Met = EMet::Air; float Strength = 0; };
enum class EBlow : uint8_t { Landed, Blocked, Turned, Evaded };      // Turned: parried at the last moment, which throws the attacker open
struct FHits { int Struck = 0, Killed = 0; bool Caught = false; };

class FBattle
{
public:
	static constexpr int MaxArrows = 3000;
	explicit FBattle(uint32_t Seed = 7, float Scale = 1.f);
	void Step(float Dt);

	// what the player and dragons can do to the field
	void Telegraph(float Facing, float Range, float HalfAngle, int Combo, float UntilImpact);
	FHits Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push);
	int Burn(float AtX, float AtZ, float Radius, float Damage, int BySide, bool bByPlayer);
	void Shoot(float FromX, float FromY, float FromZ, float VelX, float VelY, float VelZ, int BySide, float Damage, bool bMine);
	int GiveOrder(EOrder Order, int ForSide, float AtX, float AtZ, float Radius = 110.f, float Seconds = 45.f);
	void PlacePlayer(float AtX, float AtZ, int OnSide);
	void RemovePlayer();
	void Warn(int Which, const FDanger& What) { Dangers[size_t(Which)] = What; DangerUntil[size_t(Which)] = Time + 0.3f; }      // something companies should fear: 0 to 2 are the dragons, 3 the player, and the rest squadrons of horse
	void Champion(int Hero, int OnSide) { if (Deeds.Hero != Hero) { Deeds = FDeeds(Hero, OnSide); KillsSeen = PlayerKills; } }      // who the player is, -1 for nobody
	void Presence(float AtX, float AtZ, float Wounds, bool bStanding) { HeroX = AtX; HeroZ = AtZ; HeroWounds = Wounds; bHeroUp = bStanding; }      // where he is, on foot or in the air
	bool UsePower(float AtX, float AtZ);                 // calls on what he can do for his side, at the place he is looking at
	void Drain(int ForSide, float Amount) { Drained[ForSide] += Amount; }
	int NearestFoe(float AtX, float AtZ, int ForSide, float Radius) const;
	template <typename F> void Near(float AtX, float AtZ, float Radius, F&& Fn) const;

	int Count = 0, Player = 0, Winner = -1, PlayerKills = 0;      // soldiers are 0..Count-1; Player is the extra body at Count
	float Time = 0, Tide = TideLow;
	std::vector<float> X, Y, Z, VX, VZ, WantX, WantZ, Yaw, Health, Cooldown, Dead, Phase, Amp, Ready, Seed;
	std::vector<float> ActT, ActRate, Poise, Breath, Fall;      // ActT runs 0 to 1 through the current act; Poise is balance, Breath is wind; Fall is the way he was thrown, measured from his own heading
	std::vector<EAct> Act;
	std::vector<float> PlaceRight, PlaceAhead;           // each man's place in his company
	FDeeds Deeds;
	std::vector<uint8_t> Side, Arm, Out, Move;                  // Move stores the attack (0..6), parry or stagger variant, or target company for a bow draw
	std::vector<int> Company, Slot, Target;
	std::vector<FCompany> Companies;
	std::array<FHoldPoint, 3> Points;
	std::array<int, 2> Initial{}, Alive{}, Fielded{};
	std::array<float, 2> Resolve{100.f, 100.f}, Drained{};
	struct FArrows { std::array<float, MaxArrows> X{}, Y{}, Z{}, VX{}, VY{}, VZ{}, Damage{}; std::array<uint8_t, MaxArrows> On{}, Side{}, Mine{}; int Next = 0; } Arrows;
	float EarX = 0, EarZ = 0, EarR = 90;
	std::vector<FBattleEvent> Events;                     // the renderer reads these after each step, then clears them
	std::function<EBlow(float Damage, float DirX, float DirZ)> OnPlayerHit;      // what the player did about a blow, and the way it came
	bool WasChecked(int I) const { return Struck[I]==2; }
	bool Busy(int I) const { return Act[I] != EAct::Ready; }

private:
	static constexpr float Cell = 2.5f;
	static constexpr int GX = 960, GZ = 640, Slices = 4;
	void Muster(uint32_t InSeed);
	void Look();                                         // what the captains can see, four times a second
	void SlotOf(const FCompany& U, int M, float& OutX, float& OutZ) const;
	void BuildGrid();
	void Census();
	void Command(int Id, float Dt);
	void Think(int I, float Dt);
	void Face(int I, float To, float K);
	void Loose(int I, const FCompany& U);
	void ReleaseArrow(int I);
	void Strike(int I);
	float Obstruction(int I, int Foe, float L, float DX, float DZ) const;
	void Swing(int I, int Foe);
	void Begin(int I, EAct What, float Seconds, int Which = 0);
	void Throw(int I, float DirX, float DirZ, float Force, float Balance);      // knocks a man about: he staggers, or goes down when his balance is spent
	int PickFoe(int I, float Radius) const;
	bool Hurt(int I, float Damage, bool bByPlayer = false);
	void MoveArrows(float Dt);
	void ScorePoints(float Dt);
	void Emit(EEvent Type, float AtX, float AtY, float AtZ, int BySide = 0, int Index = 0);
	bool Heard(int I) const { const float A = X[I] - EarX, B = Z[I] - EarZ; return A * A + B * B < EarR * EarR; }
	void Tell(EEvent Type, int Who, float High, float DirX, float DirZ, int BySide, EMet Met, float Strength, bool bKilled = false);      // an event on a man's body, if anyone is near enough to notice
	int CellOf(float AtX, float AtZ) const;
	std::vector<int> Head, NextIn;
	std::vector<float> TurnRate;
	std::vector<uint8_t> LastSwing;
	std::vector<uint8_t> Struck, Pressed, Swinging;      // Pressed: how many have chosen this man; Swinging: how many blows are on their way to him
	int Frame = 0, KillsSeen = 0;
	std::vector<FSighting> Seen; std::vector<FDanger> Known; std::array<FDanger, 16> Dangers{}; std::array<float, 16> DangerUntil{}; float HeroX = 0, HeroZ = 0, HeroWounds = 0; bool bHeroUp = false;
	mutable FRandom Rand;
};

template <typename F> void FBattle::Near(float AtX, float AtZ, float Radius, F&& Fn) const
{
	const int I0 = std::max(0, int((AtX - Radius + HalfW) / Cell)), I1 = std::min(GX - 1, int((AtX + Radius + HalfW) / Cell));
	const int J0 = std::max(0, int((AtZ - Radius + HalfD) / Cell)), J1 = std::min(GZ - 1, int((AtZ + Radius + HalfD) / Cell));
	for (int J = J0; J <= J1; ++J) for (int I = I0; I <= I1; ++I) for (int K = Head[J * GX + I]; K >= 0; K = NextIn[K])
	{
		if (Dead[K] > 0.f || Out[K]) continue;
		const float A = X[K] - AtX, B = Z[K] - AtZ, D = A * A + B * B;
		if (D <= Radius * Radius) Fn(K, D);
	}
}
}
