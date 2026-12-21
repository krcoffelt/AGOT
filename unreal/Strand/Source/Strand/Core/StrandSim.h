// The Battle of Gullmarch Strand as plain C++17: every soldier, company, arrow and objective, with no engine types.
// Units are metres and seconds; x runs between the armies, z runs from the dunes (-) to the sea (+), y is up.
// Unreal draws it (see StrandBattle.cpp) and Tests/sim_test.cpp runs it on its own.
#pragma once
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
enum class EEvent : uint8_t { Clash, ArrowStuck, PlayerArrow, Charge, Rout, PointTaken };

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

struct FArmy { const char* Name; int Men; float Dir; float Grit; std::array<float, 3> Mix; };
extern const std::array<FArmy, 2> Armies;      // 0: the Merrow Wardens, 1: the Harrow Levy

struct FCompany
{
	int Side = 0, Alive = 150, Foe = -1, Claims = 0, Counted = 0;
	EArm Arm = Blade; EState State = EState::Form; EOrder Order = EOrder::None; bool bRallied = false;
	float GoalX = 0, GoalZ = 0, X = 0, Z = 0, Yaw = 0, Distance = 999, Morale = 1, Delay = 0, Speed = 0, OrderUntil = 0;
};
struct FHoldPoint { const char* Name; float X, Z, R; float Y = 0, Hold = 0; int Owner = -1; bool bFlooded = false; };
struct FBattleEvent { EEvent Type; float X, Y, Z, VX, VY, VZ; int Side; bool bKilled; int Index; };
struct FHits { int Struck = 0, Killed = 0; };

class FBattle
{
public:
	static constexpr int MaxArrows = 3000;
	explicit FBattle(uint32_t Seed = 7, float Scale = 1.f);
	void Step(float Dt);

	// what the player and dragons can do to the field
	FHits Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push);
	int Burn(float AtX, float AtZ, float Radius, float Damage, int BySide, bool bByPlayer);
	void Shoot(float FromX, float FromY, float FromZ, float VelX, float VelY, float VelZ, int BySide, float Damage, bool bMine);
	int GiveOrder(EOrder Order, int ForSide, float AtX, float AtZ, float Radius = 110.f, float Seconds = 45.f);
	void PlacePlayer(float AtX, float AtZ, int OnSide);
	void RemovePlayer();
	void Drain(int ForSide, float Amount) { Drained[ForSide] += Amount; }
	int NearestFoe(float AtX, float AtZ, int ForSide, float Radius) const;
	template <typename F> void Near(float AtX, float AtZ, float Radius, F&& Fn) const;

	int Count = 0, Player = 0, Winner = -1, PlayerKills = 0;      // soldiers are 0..Count-1; Player is the extra body at Count
	float Time = 0, Tide = TideLow;
	std::vector<float> X, Y, Z, VX, VZ, WantX, WantZ, Yaw, Health, Cooldown, Attack, Dead, Phase, Amp, Ready, Seed;
	std::vector<uint8_t> Side, Arm, Out;
	std::vector<int> Company, Slot, Target;
	std::vector<FCompany> Companies;
	std::array<FHoldPoint, 3> Points;
	std::array<int, 2> Initial{}, Alive{}, Fielded{};
	std::array<float, 2> Resolve{100.f, 100.f}, Drained{};
	struct FArrows { std::array<float, MaxArrows> X{}, Y{}, Z{}, VX{}, VY{}, VZ{}, Damage{}; std::array<uint8_t, MaxArrows> On{}, Side{}, Mine{}; int Next = 0; } Arrows;
	std::vector<FBattleEvent> Events;                     // the renderer reads these after each step, then clears them
	std::function<void(float)> OnPlayerHit;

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
	bool Hurt(int I, float Damage, bool bByPlayer = false);
	void MoveArrows(float Dt);
	void ScorePoints(float Dt);
	void Emit(EEvent Type, float AtX, float AtY, float AtZ, int BySide = 0, int Index = 0);
	int CellOf(float AtX, float AtZ) const;
	std::vector<int> Head, NextIn;
	std::vector<uint8_t> Struck;
	int Frame = 0;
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
