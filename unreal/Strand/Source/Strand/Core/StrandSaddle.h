// The player and their horse: finding it, mounting, riding, fighting from the saddle and coming off again. Plain C++17.
#pragma once
#include "StrandHeroes.h"
#include "StrandSeat.h"
#include <functional>

namespace Strand
{
enum class EMount : uint8_t { Foot, Reach, Up, Riding, Off, Thrown };      // Reach: the last step to the stirrup. Off: getting down. Thrown: on the ground after the horse went down

struct FSaddleAsk      // what FHeroInput does not hold
{
	bool bMount = false, bWhistle = false;      // pressed this frame
	bool bBrake = false;
	bool bAhead = true;                         // steer by the horse's own heading, as from the saddle. Otherwise by where the camera looks
};

class FSaddle
{
public:
	static constexpr float Reach = 2.7f;        // metres from which a horse can be mounted
	void Muster(const FFighter& F, uint32_t Seed);
	// The player's whole frame, on foot as well. Runs FFighter::Update by itself while the player walks.
	void Step(FBattle& B, FFighter& F, FCavalry& C, FDragon& Foe, const FHeroInput& In, const FSaddleAsk& Ask, float Dt);
	void Leave(FBattle& B);                     // before the fighter or the battle goes away

	EMount State = EMount::Foot; float T = 0;   // how far through Reach, Up, Off or Thrown, 0 to 1
	FHorse Horse; int Coat = 0; bool bHorse = false;
	int Offer = -1;                             // what can be mounted here: -1 nothing, 0 the player's own horse, 1 a loose one
	float Strike = 0, Aiming = 0; bool bLeft = false, bCouched = false;      // Strike runs 0 to 1 through a blow
	bool bWhistled = false, bHurtHorse = false, bThrown = false, bKilled = false;      // happened this step
	bool Mounted() const { return State != EMount::Foot; }
	bool InSaddle() const { return State == EMount::Riding; }
	FSeat Seat(const FFighter& F) const;
	FVec Stirrup() const;                       // where to stand to mount

private:
	EBlow Struck(FFighter& F, float Damage, float DirX, float DirZ);
	void Ride(FBattle& B, FFighter& F, FCavalry& C, FDragon& Foe, const FHeroInput& In, const FSaddleAsk& Ask, float Dt);
	void Fight(FBattle& B, FFighter& F, FCavalry& C, FDragon& Foe, const FHeroInput& In, float Dt);
	void ToFoot(FBattle& B, FFighter& F, bool bDead);
	std::function<EBlow(float, float, float)> OnFoot; bool bTaken = false;
	float Urge = 0, Held = 0, Back = 0, Call = 0, Rest = 0, Hooves = 0, FromX = 0, FromZ = 0, WasAttack = 0, WasDead = 0, Fly = 0; bool bRan = false, bBraked = false, bGuarded = false, bLeave = false; int Loose = -1;
	FRandom Rand{17};
};
}
