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
	float JawRadius = 0.035f, ReachFor = 0.75f;                                      // how far round their middle the jaws close (its own lengths), and how long they reach
	float NeckFirst = 0.12f;                                                         // how much farther off a neck may be than the rest and still be chosen, in lengths of the prey
	float MenReach = 0.60f, MenRadius = 0.075f, MenDamage = 2.5f;                    // men: how far from its middle a dragon on the ground can bite (lengths), how wide the jaws take them, harm (1 kills most)
	float SwoopFrom = 48.f, SwoopRange = 75.f, SwoopFor = 3.2f;                      // men from the air: greatest height and distance at which it goes down for them, and how long it tries
	float RakeHarm = 9.f, RakeRest = 1.6f, RakeReach = 0.035f;                       // the talons on another dragon in flight: harm for each foot, times how much larger it is, the wait after, and how near they must come (lengths)
	float WingRoom = 1.25f;                                                          // how far from every roof and tree it comes down, in its own lengths: half its span
	float RakeSeek = 22.f, RakeFor = 1.25f;                                          // the burst of speed toward it, and how long the feet reach
	float SwipeHarm = 14.f, SwipeMen = 2.2f, SwipeRadius = 0.075f, SwipePush = 9.f;  // a swipe on the ground: harm to a dragon, to men, how wide it takes them (lengths), and how hard they are thrown
	float SnatchRadius = 2.1f, CarryMost = 25.f;                                     // men taken off the ground: how near a foot must pass, metres, and how long it holds on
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
	std::function<float(float X, float Z)> Roof;                         // the top of the house or wall that stands there, or a very low number
	std::function<bool(float X, float Z, float Wing)> Low;               // may it come down as low as a man there, with wings this long
	std::function<bool(const FVec& Near, float Radius, int Side, FVec& At)> Man;      // the enemy soldier of this side nearest to a place, if there is one
	std::function<int(const FVec& At, float Radius, int Side)> Snatch;   // takes an enemy soldier of this side off the ground: who, or -1
	std::function<bool(int Who, const FVec& At, const FVec& Vel, float Yaw, float Dt)> Carry;      // where he hangs now. False: he is gone
	std::function<void(int Who, const FVec& Vel, bool bByPlayer)> Drop;
};
FBeastWorld FieldOf(FBattle& Battle);                                    // the battle as a dragon meets it. Keep the battle for as long as this

enum class EStance : uint8_t { Air, Landing, Ground, Leap, Holding, Held };
enum class EClawEvent : uint8_t { Touchdown, Step, Leap, Snap, Bite, LetGo, Pierced, NoRoom, Rake, Swipe, Seize, Drop, Count };      // Snap: the jaws closed on nothing. Rake: talons tore a dragon or men; Swipe: they met nothing; Seize and Drop: a man taken up and let go
struct FClawNote { EClawEvent What; FVec At; float Force = 0; int Kills = 0; };             // for sound, dust, camera shake and words
struct FClawInput { float WantYaw = 0, WantPitch = 0, Throttle = 0.5f, Forward = 0, Right = 0; bool bRun = false, bFire = false, bBite = false, bClaw = false, bLand = false, bPlayer = false, bOwn = false, bAt = false; FVec At; };      // bBite, bClaw and bLand: pressed this frame. bClaw lets go of whoever is in the claws, if someone is. WantYaw is also the way the camera looks. bOwn: steered here, so fly it with these numbers and not with FDragon::Pilot. At, if bAt: the place that the player's eye rests on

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
	bool bLed = false, bOut = false;                                       // bLed: a story moves it, so jaws cannot hold it. bOut: it is not there, or a friend: nothing to bite
	bool Aiming() const { return bAimed; } const FVec& Bitten() const { return BiteAt; }      // the place the jaws are going for
	const FClaws* Rival() const { return ClawFoe; }                       // the dragon the claws are going for
	bool Clawing() const { return ClawClock >= 0.f; } bool Carrying() const { for (const int K : Caught) if (K >= 0) return true; return false; } int Carried(int Leg) const { return Caught[size_t(Leg)]; }
	int Gripped() const { return GripJoint; }                              // the joint of the prey the jaws are on
	float Mass() const { return Length * Length; }
	void Thrown(const FVec& Push, float Spin) { Knock = Knock + Push; RollSpin += Spin; Body.Jolt(Push); }
private:
	void Land(float Dt, const FClawInput& In, const FBeastWorld& World, const std::function<void(bool)>& Breathe); void Tread(float Dt, const FClawInput& In, const FBeastWorld& World, const std::vector<FClaws*>& Everyone, const std::function<void(bool)>& Breathe); void Leap(float Dt, const FBeastWorld& World); void Tumble(float Dt, const FBeastWorld& World);
	void StartBite(const std::vector<FClaws*>& Everyone, const FBeastWorld& World); bool Choose(FClaws* Q) const; void Follow(const FBeastWorld& World); void Bite(float Dt, const FClawInput& In, const FBeastWorld& World, bool bAir); void LetGo(bool bTorn); FVec Nearest(const FVec& To, float& Far, int* Which, bool bAny = false) const; void Note(EClawEvent What, const FVec& At, float Force, int Kills = 0) { Notes.push_back({What, At, Force, Kills}); }
	void KeepOut(const FBeastWorld& World); bool FindPrey(const FBeastWorld& World, FVec& Out);
	void StartClaw(const std::vector<FClaws*>& Everyone, const FBeastWorld& World); void ClawAir(float Dt, const FBeastWorld& World); void ClawGround(float Dt, const FBeastWorld& World); void Unhand(const FBeastWorld& World); void ShowClaws(FBeastWish& W, const FBeastWorld& World) const; bool Swoops() const { return ClawClock >= 0.f && bClawMen && !bClawed; }
	bool Fits(const FBeastWorld& World, float X, float Z) const; void Rest(const FBeastWorld& World, float Dt, float Pace);
	float Arm() const { return 0.80f * Body.Rig->Mouth.Z * Body.Size; }      // how far ahead of its middle the jaws come when they reach for the ground
	std::vector<FClaws*> Others; FClawInput Seen; int GripJoint = 0; FVec Spot; float SnapAt = 0, Hold = 0, RollSpin = 0, Whirl = 0, LeapUp = 0, Crouch = 0, Bump = 0, Idea = 6, Stay = 0, Stagger = 0; FVec BiteAt; bool bAimed = false, bStoop = false, bWantUp = false; bool bSnapped = false, bGoing = false, bByPlayer = false; FVec Quarry; FRandom Rand{17};
	bool bChase = false; float ClawClock = -1, ClawWait = 0, ClawEnd = 0, CarryFor = 0; FVec ClawAt; FClaws* ClawFoe = nullptr; bool bClawMen = false, bClawed = false, bHunt = false; unsigned Torn = 0; int SwipeLeg = -1, Swept = 0; float LastSide = 1; std::array<int, 4> Caught{{-1, -1, -1, -1}};
};
}
