// What a dragon does with its body beyond flying: land, walk, run, leap back into the air, lunge and bite, and seize another dragon in flight.
// Plain C++17. It steers an FDragon through its public numbers and knows the field only through FBeastWorld, so walls, castles and any ground will do.
// FBeastBody (StrandBeast.h) then shows it. Tests/beast_test.cpp runs all of it without Unreal.
#pragma once
#include "StrandBeast.h"

namespace Strand
{
// every number to tune in play, in one place. Damage is against a dragon's health of about 100
struct FClawTuning
{
	float BiteAir = 22.f, BiteGround = 22.f, SizeLeast = 0.6f, SizeMost = 1.5f;      // a bite, times how much larger the biter is than the bitten
	float HoldDamage = 12.f, HoldFor = 1.2f, BiteRest = 2.5f;                        // damage a second while the jaws hold, for how long, and the wait between bites
	float SeekRange = 2.6f, SeekAngle = 0.9f, SeekSpeed = 16.f;                      // how far a bite in the air reaches for its prey (its own lengths), how far off the nose, and the burst of speed
	float SnapRadius = 0.13f, ReachFor = 0.75f;                                      // how close the jaws must come (lengths of the prey), and how long they reach
	float MenArc = 0.9f, MenRange = 0.20f, MenDamage = 2.5f;                         // men in front of a bite on the ground: half angle, range in lengths, harm (1 kills most)
	float TreadRadius = 0.055f, TreadDamage = 1.6f;                                  // men under a foot: radius in lengths, harm
	float PressRadius = 0.42f, PressHarm = 0.06f, PressMost = 4.f;                   // men round a dragon on the ground hurt it: radius in lengths, harm a second each, and at most
	float WalkSpeed = 0.20f, RunSpeed = 0.50f, TurnRate = 1.25f;                     // lengths a second, and radians a second for a dragon of 20 m
	float LandFrom = 90.f, SteepMost = 0.55f, WadeMost = 0.07f;                      // height from which it can choose to land, steepest ground (rise over run), deepest water in lengths
};
extern FClawTuning ClawTuning;

// what the dragon needs from the field. Any of these can be left empty
struct FBeastWorld
{
	std::function<float(float X, float Z)> Ground;                       // the height it can stand on
	std::function<float(float X, float Z)> Water;                        // the height of the water there
	std::function<bool(float& X, float& Z, float Radius)> Block;         // true, and the point moved out, if something solid is there
	std::function<int(float X, float Z, float Yaw, float Range, float HalfAngle, float Damage, float Push, bool bByPlayer, int Side)> Strike;      // hurts men, returns how many it killed
	std::function<int(float X, float Z, float Radius, int Side)> Press;  // how many enemies of this side stand there
};

enum class EStance : uint8_t { Air, Landing, Ground, Leap, Holding, Held };
enum class EClawEvent : uint8_t { Touchdown, Step, Leap, Snap, Bite, LetGo, Pierced, NoRoom };      // Snap: the jaws closed on nothing
struct FClawNote { EClawEvent What; FVec At; float Force = 0; int Kills = 0; };             // for sound, dust, camera shake and words
struct FClawInput { float WantYaw = 0, WantPitch = 0, Throttle = 0.5f, Forward = 0, Right = 0; bool bRun = false, bFire = false, bBite = false, bLand = false, bPlayer = false, bOwn = false; };      // bBite and bLand: pressed this frame. WantYaw is also the way the camera looks. bOwn: steered here, so fly it with these numbers and not with FDragon::Pilot

class FClaws
{
public:
	void Bind(FDragon* InDragon, const FBeastRig* Rig, float Length);      // also starts it over
	bool Flies() const { return Stance == EStance::Air; }                  // false: this class moves it, so FDragon::Fly and Pilot must not
	// One frame. Fly is called when it flies as usual. Everyone lists the claws of all dragons, itself too
	void Step(float Dt, const FClawInput& In, const FBeastWorld& World, const std::vector<FClaws*>& Everyone, const std::function<void(const FClawInput&)>& Fly, const std::function<void(bool bFire)>& Breathe);
	// For a dragon that flies itself, after its own piloting: may start a bite, a landing or a walk among men. MenAt gives the nearest crowd worth landing by, or false
	FClawInput Think(float Dt, const FBeastWorld& World, const std::vector<FClaws*>& Everyone, const std::function<bool(FVec&)>& MenAt, bool bBusy);
	void Show(float Dt, const FBeastWorld& World);                         // works out the body, after every dragon has moved
	bool CanLand(const FBeastWorld& World, FVec& Spot) const;              // looks for room ahead and below
	FDragon* Dragon = nullptr; FBeastBody Body; float Length = 20.f; EStance Stance = EStance::Air; std::vector<FClawNote> Notes;      // Notes: what happened this frame
	float Clock = 0, Fold = 0, GroundAmount = 0, BiteClock = -1, BiteWait = 0, GroundSpeed = 0; FClaws *Prey = nullptr, *Holder = nullptr; FVec Knock;      // Knock: speed given by blows, dying away
	bool bRidden = false;                                                  // the player looks out from its back
	int Gripped() const { return GripJoint; }                              // the joint of the prey the jaws are on
	float Mass() const { return Length * Length; }
	void Thrown(const FVec& Push, float Spin) { Knock = Knock + Push; RollSpin += Spin; Body.Jolt(Push); }
private:
	void Land(float Dt, const FClawInput& In, const FBeastWorld& World, const std::function<void(bool)>& Breathe); void Tread(float Dt, const FClawInput& In, const FBeastWorld& World, const std::vector<FClaws*>& Everyone, const std::function<void(bool)>& Breathe); void Leap(float Dt, const FBeastWorld& World); void Tumble(float Dt, const FBeastWorld& World);
	void StartBite(const std::vector<FClaws*>& Everyone); void Bite(float Dt, const FClawInput& In, const FBeastWorld& World, bool bAir); void LetGo(bool bTorn); FVec Nearest(const FVec& To, float& Far, int* Which) const; void Note(EClawEvent What, const FVec& At, float Force, int Kills = 0) { Notes.push_back({What, At, Force, Kills}); }
	bool Fits(const FBeastWorld& World, float X, float Z) const; void Rest(const FBeastWorld& World, float Dt, float Pace);
	std::vector<FClaws*> Others; FClawInput Seen; int GripJoint = 0; FVec Spot; float SnapAt = 0, Hold = 0, RollSpin = 0, Whirl = 0, LeapUp = 0, Crouch = 0, Bump = 0, Idea = 6, Stay = 0, Stagger = 0; bool bSnapped = false, bGoing = false, bByPlayer = false; FVec Quarry; FRandom Rand{17};
};
}
