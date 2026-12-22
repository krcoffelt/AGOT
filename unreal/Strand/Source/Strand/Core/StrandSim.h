// The First Battle of Tumbleton as plain C++17: every soldier, company, arrow and objective, with no engine types.
// Units are metres and seconds; x runs between the armies, z runs from the downs (-) to the river (+), y is up.
// Side 0 are the blacks, before the town at x below 0; side 1 the greens. What happens when, and the dragons, is in StrandTale.h.
// Unreal draws it (see StrandBattle.cpp) and Tests/sim_test.cpp runs it on its own.
#pragma once
#include "StrandGround.h"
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
// who a company is. Wolves wait inside the town until the postern opens; Heavy and House stand by the standard until they are sent in
enum class EUnit : uint8_t { Rivermen, Wolves, Bowmen, Foot, Heavy, House, Archers };
// the named people who fight on foot, each a man in the ranks. Dustin, Pate, Rivers, Ormund, Bryndon and Vyne can also be played, and then have no man here
enum ELeader : uint8_t { Dustin, Grey, Pate, Rivers, Ormund, Bryndon, Vyne, Roxton, LeaderCount };
// What the renderer, the effects and the sound can hook into. X, Y, Z is always the point of contact and VX, VY, VZ the way the force went.
//   Blow        a weapon arrives. Met says at what, Side is the striker's, Index the man struck (Count is the player), bKilled whether it killed him
//   Fall        a body lands. Index is the man, bKilled is false if he will get up again
//   Loose       an archer shoots. Index is the archer
//   ArrowHit    an arrow in a man. Index is the man, Side the archer's
//   ArrowStuck  an arrow in the ground;   PlayerArrow: the player's own arrow hit someone
//   Charge, Rout, PointTaken: a company runs in, a company breaks (Side), a hold point changes hands (Index, Side)
//   PosternOpens: the Winter Wolves come out, at X, Z;   LeaderDown: a named man falls (Index is the ELeader, Side his)
//   DragonComes: a dragon joins the fight (Index is the dragon, Side whom it fights for);   Betrayal: a dragon changes sides (Index, and Side is the new side)
//   GateOpens: the town is opened to the greens;   CrossingFills: the ford is choked with men. Each of these is sent wherever the camera is
// Blow, Fall, Loose and ArrowHit are only sent within EarR of EarX, EarZ, which the renderer keeps at the camera.
enum class EEvent : uint8_t { Blow, Fall, Loose, ArrowHit, ArrowStuck, PlayerArrow, Charge, Rout, PointTaken, PosternOpens, LeaderDown, DragonComes, Betrayal, GateOpens, CrossingFills, Count };
enum class EMet : uint8_t { Air, Weapon, Shield, Armour, Flesh };
// what a man's body is busy with. Only Ready men choose; the rest are carried through by what was done to them.
enum class EAct : uint8_t { Ready, Swing, Loose, Parry, Dodge, Stagger, Down, Rise };

constexpr float TimeLimit = 840.f, Gravity = 9.8f;
constexpr float TownX = -330.f, GateZ = 0.f, PosternZ = -190.f, WallEndZ = -260.f, StandardX = 300.f, StandardZ = -90.f;      // the town wall and its two ways out, and Lord Ormund's standard

class FRandom
{
public:
	explicit FRandom(uint32_t Seed) : A(Seed) {}
	float Next();      // 0 to 1
private:
	uint32_t A;
};

struct FArmy { const char* Name; int Men; float Dir; float Grit; std::array<float, 3> Mix; };
extern const std::array<FArmy, 2> Armies;      // 0: the blacks, 1: the greens

struct FCompany
{
	int Side = 0, Alive = 150, Foe = -1, Claims = 0, Counted = 0;
	EArm Arm = Blade; EState State = EState::Form; EOrder Order = EOrder::None; bool bRallied = false;
	float GoalX = 0, GoalZ = 0, X = 0, Z = 0, Yaw = 0, Distance = 999, Morale = 1, Delay = 0, Speed = 0, OrderUntil = 0;
	EUnit Unit = EUnit::Foot; float Grit = 1.f; int First = 0, Within = 0;      // First: its first man. Within: how many are still inside the town
};
struct FLeader { const char* Name; int Side, Hero, Man = -1; bool bDown = false, bSpared = false, bPlayed = false; };      // Hero: who plays him, or -1. bSpared: his time has not come
struct FHoldPoint { const char* Name; float X, Z, R; float Y = 0, Hold = 0; int Owner = -1; bool bFlooded = false; };
struct FBattleEvent { EEvent Type; float X, Y, Z, VX, VY, VZ; int Side; bool bKilled; int Index; EMet Met = EMet::Air; float Strength = 0; };
enum class EBlow : uint8_t { Landed, Blocked, Turned };      // Turned: parried at the last moment, which throws the attacker open
struct FHits { int Struck = 0, Killed = 0; };

class FBattle
{
public:
	static constexpr int MaxArrows = 3000;
	explicit FBattle(uint32_t Seed = 7, float Scale = 1.f, int PlayedHero = -1);
	void Step(float Dt);

	// what the player and dragons can do to the field
	FHits Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push);
	int Burn(float AtX, float AtZ, float Radius, float Damage, int BySide, bool bByPlayer);
	void Shoot(float FromX, float FromY, float FromZ, float VelX, float VelY, float VelZ, int BySide, float Damage, bool bMine);
	int GiveOrder(EOrder Order, int ForSide, float AtX, float AtZ, float Radius = 110.f, float Seconds = 45.f);
	void PlacePlayer(float AtX, float AtZ, int OnSide);
	void RemovePlayer();
	void OpenPostern();                                  // the Wolves run out, a few abreast, and make for Ormund
	void Send(EUnit Unit, float Hearten);                // releases every company of this kind and tells it to charge
	void Fell(ELeader Who);                              // he dies now, if he still can
	void Cheer(int ForSide, float Amount, float AtX, float AtZ, float Radius);      // lifts or, below 0, shakes the hearts of everyone near
	void Decide(int Won) { if (Winner < 0) { Winner = Won; WonAt = Time; } }
	bool Standing(EUnit Unit) const { for (const FCompany& U : Companies) if (U.Unit == Unit && U.State < EState::Rout) return true; return false; }
	void Drain(int ForSide, float Amount) { Drained[ForSide] += Amount; }
	int NearestFoe(float AtX, float AtZ, int ForSide, float Radius) const;
	template <typename F> void Near(float AtX, float AtZ, float Radius, F&& Fn) const;

	int Count = 0, Player = 0, Winner = -1, PlayerKills = 0; float WonAt = 0;      // soldiers are 0..Count-1; Player is the extra body at Count
	float Time = 0, Tide = TideLow;
	std::vector<float> X, Y, Z, VX, VZ, WantX, WantZ, Yaw, Health, Cooldown, Dead, Phase, Amp, Ready, Seed;
	std::vector<float> ActT, ActRate, Poise, Breath, Fall;      // ActT runs 0 to 1 through the current act; Poise is balance, Breath is wind; Fall is the way he was thrown, measured from his own heading
	std::vector<EAct> Act;
	std::vector<uint8_t> Side, Arm, Out, Named, Move;                  // Named: 0, or 1 + his ELeader. Move: which blow or parry, 0 to 3; 3 is the blow at a man on the ground
	std::vector<int> Company, Slot, Target;
	std::vector<FCompany> Companies;
	std::array<FHoldPoint, 3> Points;
	std::array<FLeader, LeaderCount> Leaders;
	bool bFated = false, bSallied = false;                // bFated: the fight does not decide who wins, StrandTale does
	std::array<int, 2> Initial{}, Alive{}, Fielded{};
	std::array<float, 2> Resolve{100.f, 100.f}, Drained{};
	struct FArrows { std::array<float, MaxArrows> X{}, Y{}, Z{}, VX{}, VY{}, VZ{}, Damage{}; std::array<uint8_t, MaxArrows> On{}, Side{}, Mine{}; int Next = 0; } Arrows;
	float EarX = 0, EarZ = 0, EarR = 90;
	std::vector<FBattleEvent> Events;                     // the renderer reads these after each step, then clears them
	std::function<EBlow(float Damage, float DirX, float DirZ)> OnPlayerHit;      // what the player did about a blow, and the way it came
	bool Busy(int I) const { return Act[I] != EAct::Ready; }

private:
	static constexpr float Cell = 2.5f;
	static constexpr int GX = 960, GZ = 640, Slices = 4;
	void Muster();
	void SlotOf(const FCompany& U, int M, float& OutX, float& OutZ) const;
	void BuildGrid();
	void Census();
	void Command(int Id, float Dt);
	void Think(int I, float Dt);
	void Face(int I, float To, float K);
	void Loose(int I, const FCompany& U);
	void Strike(int I);
	void Swing(int I, int Foe);
	void Begin(int I, EAct What, float Seconds, int Which = 0);
	void Throw(int I, float DirX, float DirZ, float Force, float Balance);      // knocks a man about: he staggers, or goes down when his balance is spent
	int PickFoe(int I, float Radius) const;
	bool Hurt(int I, float Damage, bool bByPlayer = false);
	void MoveArrows(float Dt);
	void ScorePoints(float Dt);
	void Emerge(); void Mourn(ELeader Who);
	void Emit(EEvent Type, float AtX, float AtY, float AtZ, int BySide = 0, int Index = 0);
	bool Heard(int I) const { const float A = X[I] - EarX, B = Z[I] - EarZ; return A * A + B * B < EarR * EarR; }
	void Tell(EEvent Type, int Who, float High, float DirX, float DirZ, int BySide, EMet Met, float Strength, bool bKilled = false);      // an event on a man's body, if anyone is near enough to notice
	int CellOf(float AtX, float AtZ) const;
	std::vector<int> Head, NextIn;
	std::vector<uint8_t> Struck, Pressed, Swinging;      // Pressed: how many have chosen this man; Swinging: how many blows are on their way to him
	int Frame = 0, FirstWolf = 0, WolvesEnd = 0, NextOut = 0; bool bCrossing = false; float SallyAt = 0;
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
