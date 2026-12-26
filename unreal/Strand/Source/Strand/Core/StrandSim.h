// The battle for Tumbleton as plain C++17: every soldier, company, arrow, gate and objective, with no engine types.
// Units are metres and seconds; z runs from the attackers' camp (-) across the river to the town and its castle (+), x runs along the river, y is up.
// Unreal draws it (see StrandBattle.cpp) and Tests/sim_test.cpp runs it on its own.
#pragma once
#include "StrandArchery.h"
#include "StrandCaptain.h"
#include "StrandDeeds.h"
#include "StrandHost.h"
#include "StrandStorm.h"
#include "StrandTown.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>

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
enum EArm : uint8_t { Blade = 0, Spear = 1, Bow = 2 };
enum class EState : uint8_t { Form, Melee, Rout, Gone };
enum class EOrder : uint8_t { None, Follow, Charge, Hold };
// What the renderer, the effects and the sound can hook into. X, Y, Z is always the point of contact and VX, VY, VZ the way the force went.
//   Blow        a weapon arrives. Met says at what, Side is the striker's, Index the man struck (Count is the player), bKilled whether it killed him
//   Fall        a body lands. Index is the man, bKilled is false if he will get up again
//   Loose       an archer shoots. Index is the archer
//   ArrowHit    an arrow in a man. Index is the man, Side the archer's
//   ArrowStuck  an arrow in the ground;   PlayerArrow: the player's own arrow hit someone. Strength is 1 if it struck his head
//   Kindled     a burning arrow has set something alight. Strength is for how many seconds, Index the man or -1, Side the archer's
//   Charge, Rout, PointTaken: a company runs in (Index is the company), a company breaks (Side), a hold point changes hands (Index, Side)
//   GateShut, GateStruck, GateFalls: Index is the portal (StrandTown.h).   LineFalls: the defenders give up a line; Index is the one they hold now
// Blow, Fall, Loose and ArrowHit are only sent within EarR of EarX, EarZ, which the renderer keeps at the camera.
enum class EEvent : uint8_t { Blow, Fall, Loose, ArrowHit, ArrowStuck, PlayerArrow, Charge, Rout, PointTaken, GateShut, GateStruck, GateFalls, LineFalls, Kindled };
enum class EMet : uint8_t { Air, Weapon, Shield, Armour, Flesh };
// what a man's body is busy with. Only Ready men choose; the rest are carried through by what was done to them.
enum class EAct : uint8_t { Ready, Swing, Loose, Parry, Dodge, Stagger, Down, Rise };

constexpr float FieldW = 2400.f, FieldD = 1600.f, HalfW = 1200.f, HalfD = 800.f, FieldZ0 = 25.f, FieldZ1 = FieldZ0 + FieldD;      // the plan of Tumbleton, moved by StrandPlace.h
constexpr float TideLow = 5.f, WadeMost = 1.f, Gravity = 9.8f;      // the river's level, and how deep a man will go into it
constexpr float Nightfall = 1320.f;      // the defenders win if the castle is still theirs
// The army that holds Tumbleton. Everything about attack and defence follows from this one number.
constexpr int Holder = 1, Attacker = 1 - Holder;
// The lines of the defence, in the order in which they are given up
enum ELine { InField, AtDitch, AtWalls, InMarket, InCastle };

class FRandom
{
public:
	explicit FRandom(uint32_t Seed) : A(Seed) {}
	float Next();      // 0 to 1
private:
	uint32_t A;
};

float RawHeight(float X, float Z);
float EarthAt(float X, float Z);       // the bare ground, on the very triangles that are drawn as terrain
float HeightAt(float X, float Z);      // where feet stand: the ground, or paving above it
void MoveOnGround(float& X, float& Y, float& Z, float& VX, float& VZ, float Dt, float Radius,
                  float MaxX, float MinZ, float MaxZ, unsigned Open = 0);      // Open: FBattle::Open()
void AdvanceGait(float& Phase, float& Amp, float Distance, float Dt, float Response, float ShortStep=0.f, float Legs=1.f);
float SlopeSpeed(float Rise);
namespace Ground { bool Clear(float& X, float& Z, float Radius); }      // true when the point was inside a tent or a tree and has been moved out

struct FArmy { const char* Name; int Men; float Dir; /* the way along z that is forward */ float Grit; std::array<float, 3> Mix; };
extern const std::array<FArmy, 2> Armies;      // 0: the Blacks, 1: the Greens

struct FCompany
{
	int Side = 0, Alive = 150, Foe = -1, Claims = 0, Counted = 0;
	EArm Arm = Blade; EState State = EState::Form; EOrder Order = EOrder::None; bool bRallied = false;
	float GoalX = 0, GoalZ = 0, X = 0, Z = 0, Yaw = 0, Distance = 999, Morale = 1, Delay = 0, Speed = 0, OrderUntil = 0;
	int First = 0, Men = 150, NearId = -1;               // First: its first man. Men: how many it mustered. NearId: the enemy company nearest to it
	float Drill = 0.3f, HalfWide = 10, Front = 7, Open = 1, SinYaw = 0, CosYaw = 1, VX = 0, VZ = 0, NearFoe = 999, Weight = 0;      // Front: from its middle to its foremost man. Open: how far apart the men stand now, 1 as mustered. Weight: metres a second the press bears them forward, or back
	float Grit = 1, Volley = 1; EPlan Plan = EPlan::Wait; FMind Mind; FTouch Hand;      // Grit: the army's, and whatever a hero nearby adds. Volley: how much faster its bowmen shoot. Hand: all that hero does to it
	int Zone = 0;                                        // 0 in the field, 1 in the town, 2 in the castle yard
	// The defenders' place: which line, where on it, and how far they will go from it to meet an enemy. Attackers use Line for the breach they were sent to.
	bool bTold = false; float Stride = 2.2f;             // bTold: the siege tells every man of it what to do, so it has no captain. Stride: the pace at which it goes to its post
	int Line = InField; float DestX = 0, DestZ = 0; /* where the company is bound; the goal moves toward it */ float PostX = 0, PostZ = 0, PostYaw = 0, Leash = 60; bool bFalling = false; bool bPost = false, bWest = false, bRound = false;      // bRound: has gone round by its lane. bWest: of the second force, which comes over the west ford. bPost: these must stand exactly on their post (archers on the wall, the castle gate)

};
struct FHoldPoint { const char* Name; float X, Z, R; float Y = 0, Hold = 0; int Owner = -1; bool bFlooded = false; };
struct FBattleEvent { EEvent Type; float X, Y, Z, VX, VY, VZ; int Side; bool bKilled; int Index; EMet Met = EMet::Air; float Strength = 0; };
enum class EBlow : uint8_t { Landed, Blocked, Turned, Evaded };      // Turned: parried at the last moment, which throws the attacker open
// The last blow a man took. DirX, Up and DirZ are the way the weapon was going, High is where it met him in metres above his feet,
// and Force is 1 for an ordinary cut and 3 or more for a charge or a dragon. By is who did it, or -1 when it was no soldier.
struct FTaken { float Time = -99, DirX = 0, Up = 0, DirZ = 0, High = 1.3f, Force = 0; int By = -1; EMet Met = EMet::Air; };
struct FHits { int Struck = 0, Killed = 0; bool Caught = false; };

struct FSiege;
class FBattle
{
    friend struct FSiege;
	friend struct FStorm;
public:
    FSiege* Story=nullptr;
	static constexpr float PlayScale = .35f; // retain northern carriers and the western companies in both battles
	static constexpr int MaxArrows = 3000;
	explicit FBattle(uint32_t Seed = 7, float Scale = 1.f);
	void Step(float Dt);

	// what the player and dragons can do to the field
	void Telegraph(float Facing, float Range, float HalfAngle, int Combo, float UntilImpact);
	FHits Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push, struct FWeaponSweep* Sweep=nullptr);
	// A dragon landing, a tail or a falling wall: everyone but BySide within Radius is thrown away from the point, less the further off he
	// stands. Speed is in metres a second at the centre. Way, if it is not zero, sweeps them along instead of outwards.
	FHits Fling(float AtX, float AtZ, float Radius, float Speed, float Damage, int BySide, bool bByPlayer, float WayX = 0.f, float WayZ = 0.f);
	// A rider leaves the saddle, dead or alive: he is put where he is now, keeps the speed he had, and falls from there.
	void Unseat(int I, float AtX, float AtZ, float Facing, float SpeedX, float SpeedZ, float Damage = 0.f);
	int Burn(float AtX, float AtZ, float Radius, float Damage, int BySide, bool bByPlayer, float ImpactY = -1000.f);
	int Maul(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push, bool bByPlayer);      // a dragon's jaws, feet or body: strikes everyone it reaches
	// A man in a dragon's claws. Snatch takes the nearest enemy of BySide off the ground and returns who he is, or -1. Whoever holds him says
	// every frame where he is; if that stops, or he is let go, he falls, and strikes whoever stands where he comes down.
	int Snatch(const FVec& At, float Radius, int BySide);
	bool Carry(int I, const FVec& At, const FVec& Speed, float Facing, float Dt);      // false if he is no longer there to be carried
	void Drop(int I, const FVec& Speed, bool bByPlayer);
	bool Aloft(int I) const { return Lifted[size_t(I)] != 0; }
	bool Posed(int I) const { return Climbing(I) || Aloft(I); }      // his whole body is posed by PoseClimber, and he is drawn square to the field
	float Sweep(FVec From, FVec Way, int BySide, float Thick, int& Hit) const;
	float Sight(FVec From, FVec Way, float Far, int BySide) const;      // how far one sees along Way before something stands there
	static FVec Lob(FVec From, FVec To, float Speed);      // the velocity that brings an arrow from one to the other, on the flatter way
	bool MakeRoom(int I, float& DX, float& DZ) const;      // adds the step that takes him out of the player's way
	bool Bare(int I) const;      // he fights without a shield, both hands on a spear or a longsword
	EMet Guards(int I) const { return Arm[I] == Blade && !Bare(I) ? EMet::Shield : EMet::Weapon; }      // what a blow meets that he parries
	float Aiming(int I) const;      // how high an archer holds his bow, in radians
	// Keen is the level of the player's streak: from 1 the arrow goes through a shield, at 2 also through the first man it kills.
	int Shoot(float FromX, float FromY, float FromZ, float VelX, float VelY, float VelZ, int BySide, float Damage, bool bMine, int Keen = 0, bool bFlame = false);      // which of Arrows it is
	int GiveOrder(EOrder Order, int ForSide, float AtX, float AtZ, float Radius = 110.f, float Seconds = 45.f);
	void PlacePlayer(float AtX, float AtZ, int OnSide);
	void RemovePlayer();
	void Warn(int Which, const FDanger& What) { Dangers[size_t(Which)] = What; DangerUntil[size_t(Which)] = Time + 0.3f; }      // something companies should fear: 0 to 2 are the dragons, 3 the player, and the rest squadrons of horse
	void Champion(int Hero, int OnSide) { if (Deeds.Hero != Hero) { Deeds = FDeeds(Hero, OnSide); KillsSeen = PlayerKills; } }      // who the player is, -1 for nobody
	void Presence(float AtX, float AtZ, float Wounds, bool bStanding) { HeroX = AtX; HeroZ = AtZ; HeroWounds = Wounds; bHeroUp = bStanding; }      // where he is, on foot or in the air
	bool UsePower(float AtX, float AtZ);                 // calls on what he can do for his side, at the place he is looking at
	// Gates and weak walls. A bit in Open lets people through; Portal is what is left of each, 1 to 0.
	unsigned Open() const { return OpenNow; }
	void Batter(float AtX, float AtZ, float Radius, float Work);      // Work in man-seconds of hewing
	bool Reachable(float FromX, float FromZ, float ToX, float ToZ) const;
	std::array<float, Town::Portals> Portal{1.f, 1.f, 1.f, 1.f, 1.f};
	int Front = InField;      // the line now being fought for
	bool bGateShut = false;
	void Drain(int ForSide, float Amount) { Drained[ForSide] += Amount; }
	int NearestFoe(float AtX, float AtZ, int ForSide, float Radius) const;
	template <typename F> void Near(float AtX, float AtZ, float Radius, F&& Fn) const;
	// Dead and on the way down, or lying there. A man on fire is already lost but still on his feet.
	bool Falling(int I) const { return Dead[I] > 0.f && !(size_t(I) < Alight.size() && Alight[I] > 0.f); }

	int Count = 0, Player = 0, Winner = -1, PlayerKills = 0;      // soldiers are 0..Count-1; Player is the extra body at Count
	float Time = 0, Tide = TideLow;
	std::vector<float> X, Y, Z, VX, VZ, WantX, WantZ, Yaw, Health, Cooldown, Dead, Phase, Amp, Ready, Seed, Legs, Stamp;      // Legs is the length of his step against other men's. Stamp is his height, build and shade in one number for the graphics card
	std::vector<float> ActT, ActRate, Poise, Breath, Fall;      // ActT runs 0 to 1 through the current act; Poise is balance, Breath is wind; Fall is the way he was thrown, measured from his own heading
	std::vector<EAct> Act;
	std::vector<float> PlaceRight, PlaceAhead;           // each man's place in his company
	FDeeds Deeds;
	std::vector<FTaken> Taken;
	std::vector<uint8_t> Side, Arm, Out, Move;                  // Move stores the attack (0..9), parry (0..3) or stagger variant, or target company for a bow draw
	std::vector<int> Company, Slot, Target;
	std::vector<FCompany> Companies;
	std::array<FHoldPoint, 5> Points;
	std::array<int, 2> Initial{}, Alive{}, Fielded{};
	std::array<float, 2> Resolve{100.f, 100.f}, Drained{};
	struct FArrows { std::array<float, MaxArrows> X{}, Y{}, Z{}, VX{}, VY{}, VZ{}, Damage{}; std::array<uint8_t, MaxArrows> On{}, Side{}, Mine{}, Keen{}, Flame{}, Told{}; int Next = 0; } Arrows;      // Told: it has already counted for the streak
	FArchery Archery;                                     // the player's bow: his streak, his burning arrows and his arms
	struct FEmber { FVec At; float Until = 0, Bite = 0; int Side = 0; bool bMine = false; }; std::vector<FEmber> Embers;      // where burning arrows stick and still burn
	float EarX = 0, EarZ = 0, EarR = 90;
	std::vector<FBattleEvent> Events;                     // the renderer reads these after each step, then clears them
	class FScorpions* Engines = nullptr;                  // the scorpions on the castle, if there are any; see StrandScorpion.h
	std::function<EBlow(float Damage, float DirX, float DirZ)> OnPlayerHit;      // what the player did about a blow, and the way it came
	FStorm Storm;                                         // the ladders and the ram of the open battle
	bool Climbing(int I) const;                           // on a ladder, in either battle
	bool OnRungs(int I, FRungs& Out) const;               // which, and how far up
	bool Holding(int I) const;                            // has a ladder in his hands, in either battle
	FVec Stands(int I) const;                             // where he is drawn, also on a rung
	bool PoseClimber(int I, float* M, float Tall) const;  // both write a soldier's matrices; false if he isn't one
	bool PoseBearer(int I, float* M, float Tall) const;
	bool WasChecked(int I) const { return Struck[I]==2; }
	bool Busy(int I) const { return Act[I] != EAct::Ready; }

private:
	struct FCarried { int Man, By; FVec At, Vel; float Facing, Turned = 0, Kept = 0; bool bHeld = true, bMine = false; };
	std::vector<FCarried> Airborne; std::vector<uint8_t> Lifted;
	void Plunge(float Dt);
	static constexpr float Cell = 2.5f;
	static constexpr int GX = 960, GZ = 640, Slices = 4;
	void Muster(uint32_t InSeed);
	void Look();                                         // what the captains can see, four times a second
	void Post(FCompany& U, int Line);
	void Siege(float Dt);
	void Guard(int Id, float Dt);
	void Stand(int Id, float Dt, bool bShutOut);         // hold the post, and meet whatever comes near it
	void Assault(int Id, float Dt);
	void March(FCompany& U, float TX, float TZ, float Speed, float Dt, float Slack = 13.f);
	void Shape(FCompany& U, int Foe, bool bAway);
	int Consult(int Id, float Dt, FWill& Will);
	bool CanCome(int From, int To) const;                // from one zone to another, with the gates as they are
	bool Path(float X, float Z, float ToX, float ToZ, float& DX, float& DZ) const;      // a unit step toward a place, round walls and over the ford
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
	void Mark(int I, float DirX, float Up, float DirZ, float High, float Force, int By, EMet Met);
	void Shock(int I, int O, float DirX, float DirZ, float Into);      // I runs into O, who is an enemy
	void Begin(int I, EAct What, float Seconds, int Which = 0);
	void Throw(int I, float DirX, float DirZ, float Force, float Balance);      // knocks a man about: he staggers, or goes down when his balance is spent
	int PickFoe(int I, float Radius) const;
	bool Notices(int I, float& Far) const;               // whether an enemy who is not fighting is aware of the player, and how far off he is
	bool Hurt(int I, float Damage, bool bByPlayer = false);
	void Inflame(int I, float Way);                      // he has been killed by fire: he drops, or runs from it first
	void Ignite(const FVec& At, int BySide, int Man, bool bMine);      // a burning arrow has struck here
	void Smoulder();
	void MoveArrows(float Dt);
	void ScorePoints(float Dt);
	void Emit(EEvent Type, float AtX, float AtY, float AtZ, int BySide = 0, int Index = 0);
	bool Heard(int I) const { const float A = X[I] - EarX, B = Z[I] - EarZ; return A * A + B * B < EarR * EarR; }
	void Tell(EEvent Type, int Who, float High, float DirX, float DirZ, int BySide, EMet Met, float Strength, bool bKilled = false);      // an event on a man's body, if anyone is near enough to notice
	int CellOf(float AtX, float AtZ) const;
	std::vector<int> Head, NextIn;
	std::vector<float> TurnRate;
	std::vector<uint8_t> LastSwing;
	std::vector<float> Alight;      // seconds a man killed by fire still runs before he goes down
	std::vector<uint8_t> Struck, Pressed, Swinging;      // Pressed: how many have chosen this man; Swinging: how many blows are on their way to him
	int Frame = 0, KillsSeen = 0, HeroZone = 0;
	std::vector<FSighting> Seen, View; std::vector<FDanger> Known, KnownFar; std::array<FDanger, 16> Dangers{}; std::array<float, 16> DangerUntil{}; float HeroX = 0, HeroZ = 0, HeroWounds = 0; bool bHeroUp = false;
	unsigned OpenNow = 1u << Town::MainGate | 1u << Town::CastleGate; std::array<int, 5> Posted{}; std::array<int, Town::Portals> Sent{}; std::array<int, 5> Mustered{}; int GateGuard = 0; float Struck0 = 0;
	mutable Town::FWays Ways;
	mutable FRandom Rand;
};

template <typename F> void FBattle::Near(float AtX, float AtZ, float Radius, F&& Fn) const
{
	const int I0 = std::max(0, int((AtX - Radius + HalfW) / Cell)), I1 = std::min(GX - 1, int((AtX + Radius + HalfW) / Cell));
	const int J0 = std::max(0, int((AtZ - Radius - FieldZ0) / Cell)), J1 = std::min(GZ - 1, int((AtZ + Radius - FieldZ0) / Cell));
	for (int J = J0; J <= J1; ++J) for (int I = I0; I <= I1; ++I) for (int K = Head[J * GX + I]; K >= 0; K = NextIn[K])
	{
		if (Dead[K] > 0.f || Out[K]) continue;
		const float A = X[K] - AtX, B = Z[K] - AtZ, D = A * A + B * B;
		if (D <= Radius * Radius) Fn(K, D);
	}
}
}
