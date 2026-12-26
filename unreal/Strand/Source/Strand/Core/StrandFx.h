// What the fighting throws into the air, as plain C++17 with no engine types: dragonfire, burning ground, sparks, blood, mud, spray and wing wind.
// It only reads the battle. Each thing is a card: a picture that is given a start, a speed and a life once, and is then moved by its material, so
// that a card costs the processor nothing after the frame it is born. StrandEffects.cpp draws them and tools/effects/preview.cpp shows them without Unreal.
#pragma once
#include "StrandHeroes.h"
#include "StrandTownFire.h"
#include <array>
#include <vector>

namespace Strand
{
struct FClawNote; struct FShotEvent;
// one drawing order for each sheet: the later ones are drawn over the earlier ones. Pall is smoke and mist that hangs for a long time, behind the
// quick puffs of the fighting.
enum class ESheet : uint8_t { Pall, Smoke, Fire, Drop, Spark, Count };
enum class ELook : uint8_t
{
	Smoke, Dust, Steam,         // on the smoke sheet
	Burst, Flame,               // on the fire sheets: a rolling ball of fire, and fire standing on the ground
	Mud, Water, Blood           // on the drop sheet
};
struct FCard
{
	FVec At, Vel;                               // metres, metres a second
	float Birth = 0, Life = 1, Size0 = 1, Size1 = 1;      // seconds; size is the full width at the start and end
	float Lift = 0, Drag = 0, Floor = -1e3f, Seed = 0;    // upward pull, slowing, the ground beneath, and 0 to 1 to tell cards apart
	float Tint = 0, Strength = 1; ELook Look = ELook::Smoke;      // Tint: 0 pale fire, 1 rust fire
	FVec Where(float Now) const;                // the same sum as in the material
	float Size(float Now) const;
};
struct FScorch { FVec At; float Size = 1, Turn = 0, Birth = 0, Tint = 0; bool bBlood = false; };
struct FGlow { FVec At; float Reach = 0, Power = 0, Tint = 0; };      // a light to place this frame

class FFx
{
public:
	static constexpr std::array<int, size_t(ESheet::Count)> Room{1700, 1700, 1200, 1400, 700};      // the most cards alive on each sheet
	static constexpr int MaxGlows = 8;
	// Transient, non-colliding fragments. One fixed allowance per door.
	struct FTimber
	{
		FVec Origin, Velocity;
		float Birth, Life, Length, Width, Yaw, Spin;
		FVec Position(float Age) const;
	};
	static constexpr int MaxTimber = 28;
	std::vector<FTimber> Timber;
	void Reset();
	void Event(const FBattle& B, const FBattleEvent& E, const FVec& Eye);
	void Step(const FBattle& B, const FDragon* const Dragons[2], const FVec& Eye, const FVec& Look, float Dt);
	void Claw(const FBattle& B, const FClawNote& Note, float Length);      // a dragon lands, treads, leaps or bites
	void Shot(const FBattle& B, const FShotEvent& E);      // a scorpion looses or burns, or its bolt ends somewhere
	void Wake(const FVec& From, const FVec& To);           // the thin wake of a bolt over one frame
	void Smoulder(const FVec& At, float Vigour);           // one puff over something burnt
	void Hoof(const FBattle& B, const FVec& At, const FVec& Ahead, float Speed);      // a horse's hoof comes down
	void Scuff(const FBattle& B, const FVec& At, const FVec& Way, float Far);
	void Torch(const FVec& Tip, float Vigour, float Dt);      // the pitch burning on an arrow that is still on the string, 0 to 1
	void Guard(const FVec& At, const FVec& Facing);      // the player's own guard takes a blow

	struct FJet { static constexpr size_t Size = 118; std::array<FCard, Size> Cards; FVec From, Run, Vel, Aim, Bow; float Start = 0, End = 0, Force = 1, Flow = 0, Flight = 0.5f; bool bOn = false, bBlowing = false; };
	std::array<FJet, 2> Jets;                            // each dragon's stream of fire, laid anew every frame. They own the first JetSlots places of the fire sheet.
	static constexpr int JetSlots = int(FJet::Size) * 2;
	int Place(size_t Sheet, const FCard& C);             // the slot to draw a new card in: one whose card is over, or if there is none, the next in turn
	float Thick = 1;                                     // how much haze and mist: 0 none, 1 as made, 2 twice as dense
	FTownFire Town;                                      // the houses across the river and which of them burn
	float Now = 0;                                       // never goes back, even when a new battle starts
	std::array<std::vector<FCard>, size_t(ESheet::Count)> New;      // born this step; whoever draws them clears these
	std::vector<FScorch> Marks;                                     // marks to leave on the ground, likewise
	std::vector<FGlow> Glows;                                       // the lights for this frame, strongest first
	static ESheet SheetOf(ELook L) { return L <= ELook::Steam ? ESheet::Smoke : L <= ELook::Flame ? ESheet::Fire : ESheet::Drop; }

private:
	std::array<std::vector<float>, size_t(ESheet::Count)> Ends; std::array<int, size_t(ESheet::Count)> NextSlot{};      // when each slot is free again. Kept over a reset, because Now goes on.
	struct FBed { FVec At; float Size, Birth, Life, Tint, NextFlame, NextSmoke, NextCreep = 0; int Creeps = 0; };      // Creeps: how often the fire may still spread from here
	using FBlaze = std::array<float, 4>;
	void Blaze(FBlaze& Due, const FVec& At, float HalfX, float HalfZ, float High, float Fierce, float Flames, const FVec& Eye, float Dt,
	           bool Grounded = false, FVec Along = {1,0,0});
	void Breach(int Portal, const FVec& Eye);
	int SeenBreaches = -1; // first frame after a restart establishes the baseline
	void SiegeFires(const FBattle& B, const FVec& Eye, float Dt);
	// Nine ditch lanes, six districts, camp, gate and the two opposite eaves.
	std::array<FBlaze, 19> SiegeDue{}; std::vector<FGlow> Hearth;
	void Stream(const FBattle& B, const FDragon& D, int S, float Dt);
	void Breath(const FBattle& B, const FDragon& D, int S, float Dt);
	void Wind(const FBattle& B, const FDragon& D, int S, float Dt);
	void Feet(const FBattle& B, const FVec& Eye, const FVec& Look);
	void Haze(const FBattle& B, const FVec& Eye, float Dt);
	void Brands(const FBattle& B, const FVec& Eye, float Dt);      // burning arrows in the air
	void Columns(const FBattle& B, float Dt);
	void CampFires(const FVec& Eye, float Dt);
	void Pall(const FBattle& B, const FVec& Eye, float Dt);
	void Mist(const FBattle& B, const FVec& Eye, const FVec& Look, float Dt);
	void Beds(const FBattle& B, const FVec& Eye);
	void TownFires(const FVec& Eye, float Dt);
	void TownGlows(const FVec& Eye);
	void Sparks(const FVec& At, const FVec& Way, int N, float Speed);
	void Blood(const FVec& At, const FVec& Way, bool bKilled, float Far);
	void Chips(const FVec& At, const FVec& Way);
	void Splash(const FBattle& B, const FVec& At, const FVec& Way, float Force);
	void Add(const FCard& C) { New[size_t(SheetOf(C.Look))].push_back(C); }
	float Roll(float A, float B) { return A + (B - A) * Rand.Next(); }
	FVec Ball(float R);
	FRandom Rand{4021};
	struct FColumn { FVec At; float Birth, Life, Power, Owed, NextFlame; };      // something that burns on the field for minutes
	void Kindle(const FBattle& B, const FVec& At, float Life, float Power);
	std::vector<FColumn> Fires; float NextFire = 0, OwedDust = 0, OwedVeil = 0, OwedTorch = 0; FGlow Tongue; FVec WasTip; std::vector<std::array<float, 2>> OwedCamp;
	std::vector<FBed> Burning; std::vector<float> WasPhase; std::vector<uint8_t> WasDead;
	float OwedHaze = 0, OwedMist = 0; bool bFirstMist = true; float OwedPall = 0; std::vector<std::array<float, 3>> OwedTown; std::array<float, 2> OwedSmoke{}, OwedWind{}, Heat{}, WasFlap{}, NextBed{};
};
}
