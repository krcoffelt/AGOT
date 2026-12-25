// The scorpions on the castle: great mounted crossbows whose crews shoot at the other side's dragon. Plain C++17, no engine types.
// StrandScorpions.cpp draws them; Tests/scorpion_test.cpp runs them on their own.
//
// How a rider gets past one: the bow follows for a while, holds still for a moment (Aim), stops following 0.35 s before it looses (Lock), and
// the bolt goes to where the dragon would be if it kept on flying as it was. A turn after the lock dodges it at a distance; close in there is less time.
// Above Range, behind a hill, steeply overhead or below the bow's lowest angle they cannot shoot, and about a second of dragonfire burns one down for good.
#pragma once
#include "StrandHeroes.h"

namespace Strand
{
struct FMount { FVec Deck; float Yaw; };      // the middle of the tower's roof, and the way it looks when there is nothing to shoot at
enum class EEngine : uint8_t { Ready, Aim, Loosed, Wind, Wrecked };
enum class EShot : uint8_t { Aim, Lock, Loose, Wound, Hit, Miss, Wreck };      // Wound: the bow is drawn and loaded again. Miss: the bolt ends in earth or water
struct FShotEvent { EShot Type; int Index; FVec At, Way; bool bWing = false; };

// A man of the crew. Clip K of the bank scorpion_crew.sanim (see tools/battle/scorpion_crew.py), blended with its walk by Step.
enum class ECrew : uint8_t { Idle, WindL, WindR, Aim, Carry, Load, Fall };
struct FCrewman { FVec At; float Yaw = 0, K = 0, Step = 0, Stride = 0; ECrew Clip = ECrew::Idle; };

struct FScorpion
{
	std::array<FCrewman, 4> Men;                // the captain at the tiller, two at the wheels, and the one who brings the bolts
	bool bCarried = false; FVec Nock, Along;    // the bolt that is being brought: its tail, and the way it points
	FVec Deck;                                  // where it stands
	float Home = 0, Yaw = 0, Pitch = 0;         // where the bow points, as Heading(Yaw, Pitch)
	float Clock = 0, Life = 0, Drawn = 1, Heat = 0;      // Clock runs through the state it is in, Life never starts again; Drawn 0 to 1; Heat 0 to 1, burnt down at 1
	EEngine State = EEngine::Ready;
	bool bLocked = false, bLoaded = true, bTracking = false;
	FVec Pivot() const { return Deck + FVec{0, 2.1f, 0}; }
	float Steady() const;                       // how far an aimed shot is from being loosed: 0 begins, 1 looses
};
struct FBolt { FVec Pos, Vel; float Age = 0; int From = 0; bool bOn = false, bPassed = false; };
struct FStuckBolt { int On = -1; FVec At, Way; float Age = 0; bool bUsed = false; };      // On: the side of the dragon it stands in, with At and Way in FDragonFrame axes, or -1 for the ground

// a dragon's own axes: along the spine, out along the wing and up through the back, banked as it is drawn
struct FDragonFrame
{
	explicit FDragonFrame(const FDragon& D);
	FVec Ahead, Out, Up;
	FVec To(const FVec& W) const { return {W.Dot(Out), W.Dot(Up), W.Dot(Ahead)}; }
	FVec From(const FVec& L) const { return Out * L.X + Up * L.Y + Ahead * L.Z; }
};

class FScorpions
{
public:
	static constexpr float Range = 260.f, Sight = 340.f, BoltSpeed = 112.f;
	static constexpr float AimTime = 1.9f, LockTime = 0.35f, WindTime = 8.4f, LowestPitch = -0.12f, HighestPitch = 0.74f;
	static constexpr float BodyHarm = 34.f, WingHarm = 20.f;
	static constexpr float WindPitch = 0.42f, Gear = 0.165f, Slack = 1.36f, Taut = -0.78f;      // as in tools/battle/scorpion.py: metres of string to a radian of the wheels, and where the claw is loosed and drawn
	static constexpr int MaxBolts = 16, MaxStuck = 40;
	static const std::vector<FMount>& Mounts();      // the towers. Change them with the castle

	explicit FScorpions(int InHolder = 1, uint32_t Seed = 611);
	void Step(const FBattle& Battle, FDragon& Pale, FDragon& Rust, float Dt);      // once a frame, after the dragons have moved
	void Rest(float Dt);                                                           // instead of Step while there is no battle: the men stand by
	bool Evade(const FDragon& D, float& WantYaw, float& WantPitch) const;          // for a dragon that flies itself: true when it should break off, with the way to go
	float Danger(const FVec& At, int ForSide) const;                               // 0 safe to 1 right in front of one
	int Standing() const;

	int Holder;                                      // the side whose crews man them; they shoot at the other side's dragon
	std::vector<FScorpion> All;
	std::array<FBolt, MaxBolts> Bolts;
	std::array<FStuckBolt, MaxStuck> Stuck;
	std::vector<FShotEvent> Events;                  // what happened in the last Step
	std::function<bool(const FVec& From, const FVec& To)> Hidden;      // cloud or smoke in the way, if there is any

private:
	bool Sees(const FScorpion& S, const FVec& At) const;
	void Solve(const FScorpion& S, const FDragon& D, float& Yaw, float& Pitch) const;
	void Loose(int Index, const FDragon& D);
	void Fly(const FBattle& Battle, FDragon* const D[2], float Dt);
	void Work(FScorpion& S, int Index, float Dt) const;
	void Leave(int On, const FVec& At, const FVec& Way);
	FVec Was[2]; bool bKnown = false;
	float SinceLoose = 9, Mercy = 0, Away = 99;      // Mercy: time left in which a dragon that was just struck is let be. Away: how long it has been out of reach
	int NextBolt = 0, NextStuck = 0;
	FRandom Rand;
};
}
