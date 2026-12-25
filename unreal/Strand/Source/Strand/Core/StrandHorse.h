// Horses as plain C++17: how one horse moves under its rider, and the mounted squadrons of both armies.
// Units and axes are StrandSim.h's. A horse's place is the ground under its breastbone; Yaw 0 looks along +z.
#pragma once
#include "StrandSim.h"
#include <array>
#include <cstdint>
#include <vector>

namespace Strand
{
// The clips in horse.sanim, in this order (tools/horse/moves.py)
enum class EHorseMove : uint8_t { Idle, Walk, Trot, Canter, Gallop, Back, TurnL, TurnR, Rear, Jump, Stop, Hit, Death, Fall, Count };
struct FHorseClip { const char* Name; float Seconds, Speed; bool bLoop; };
extern const std::array<FHorseClip, size_t(EHorseMove::Count)> HorseClips;

// What the rider asks for. Way is where to go: its length is how hard, 0 to 1.
struct FHorseAsk { float WayX = 0, WayZ = 0; bool bUrge = false, bBrake = false, bJump = false, bRear = false; };

struct FHorse
{
	float X = 0, Y = 0, Z = 0, Yaw = 0;
	float Speed = 0, Spin = 0;        // metres and radians a second; Spin is positive to the horse's left (+x when it looks along +z)
	float Up = 0, Rise = 0;           // height above the ground in a jump, and how fast that grows
	float Wind = 1, Health = 1;       // Wind is spent by galloping and comes back at a walk
	float Lean = 0, Pitch = 0;        // into the turn, and with the slope under it (nose up is positive)
	EHorseMove Move = EHorseMove::Idle, Was = EHorseMove::Idle;
	float At = 0, WasAt = 0, Mix = 1; // how far through the clip, 0 to 1, for this move and the one it is fading from; Mix is how much of this move shows
	bool bBlocked = false;            // something solid stood in the way this step

	void Place(float InX, float InZ, float InYaw);
	void Step(const FHorseAsk& Ask, float Dt, unsigned Open);
	void Start(EHorseMove What);      // breaks into a single move: Rear, Hit, Death, Fall
	bool IsDown() const { return Move == EHorseMove::Death || Move == EHorseMove::Fall; }
	bool Free() const { return Move < EHorseMove::Rear; }      // can be steered
	float VX() const; float VZ() const;
private:
	void Turn(EHorseMove To, float Fade);
	float Fade = .3f;
};

struct FRider
{
	FHorse Horse; float Health = 1, Seed = 0, Strike = 0, Cool = 0, Hooves = 0, Knock = 0, Gone = 0;      // Strike runs 1 to 0 through a blow; Gone counts up once the rider has fallen
	int Squad = 0, Slot = 0, Coat = 0; uint8_t Side = 0; bool bLeft = false, bLeader = false, bAway = false;      // bAway: the player took the horse and left none in its place
	bool Fights() const { return Gone == 0.f && !Horse.IsDown(); }
};

enum class ESquad : uint8_t { Form, Charge, Through, Wheel, Broken };
struct FSquadron { int Side = 0, First = 0, Men = 0, Alive = 0, Foe = -1; ESquad State = ESquad::Form; EOrder Order = EOrder::None; float X = 0, Z = 0, Yaw = 0, GoalX = 0, GoalZ = 0, HomeX = 0, HomeZ = 0, Clock = 0, OrderUntil = 0; };

enum class ERideEvent : uint8_t { Trample, Lance, HorseDown, RiderDown, Rear, Charge };
struct FRideEvent { ERideEvent Type; int Index; float X, Y, Z, VX, VZ; };

class FCavalry
{
public:
	static constexpr int Squad = 20;
	void Muster(int EachSide, uint32_t Seed = 5);
	void Step(FBattle& B, float Dt);
	// The same wedge as FBattle::Arc, against riders and their horses
	FHits Arc(float X, float Z, float Facing, float Range, float HalfAngle, float Damage, int BySide);
	int Burn(float X, float Z, float Radius, float Damage, int BySide);      // dragonfire. Returns how many it kills
	int GiveOrder(EOrder Order, int ForSide, float X, float Z, float Radius, float Until);
	int Nearest(float X, float Z, int NotSide, float Radius) const;
	std::vector<FRider> Riders; std::vector<FSquadron> Squadrons; std::vector<FRideEvent> Events;      // the renderer clears Events
private:
	void Command(FSquadron& S, const FBattle& B, float Dt);
	void Ride(int I, FBattle& B, float Dt);
	void Wound(int I, float Damage, float VX, float VZ);
	void Tell(ERideEvent Type, int I);
	float Time = 0; FRandom Rand{9};
};
}
