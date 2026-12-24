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
// one drawing order for each sheet: the later ones are drawn over the earlier ones
enum class ESheet : uint8_t { Smoke, Fire, Drop, Spark, Count };
enum class ELook : uint8_t
{
	Smoke, Dust, Steam,         // on the smoke sheet
	Burst, Flame,               // on the fire sheets: a rolling ball of fire, and fire standing on the ground
	Mud, Water, Blood           // on the drop sheet
};
// the fires, by the number that a card, mark or light carries as its Tint. Content/Python/strand_effects.py holds the same colours: change both together.
// The books name one colour outright, Tessarion's cobalt blue. For the other two a fan wiki offers only "possibly": blue for Silverwing, red or gold for Vermithor.
enum class EFire : uint8_t { Cobalt, Wood, Silver, RedGold, Count };
struct FFireColour { FVec Low, Mid, High, Light; };      // cool edge, body, hottest core, and the light it throws
constexpr FFireColour FireColours[size_t(EFire::Count)] = {
	{{0.02f, 0.11f, 1.f}, {0.08f, 0.36f, 1.f}, {0.42f, 0.70f, 1.f}, {0.14f, 0.38f, 1.f}},        // Tessarion
	{{1.f, 0.20f, 0.025f}, {1.f, 0.50f, 0.08f}, {1.f, 0.72f, 0.28f}, {1.f, 0.42f, 0.12f}},       // burning wood, straw, cloth and grass
	{{0.10f, 0.29f, 0.86f}, {0.36f, 0.64f, 1.f}, {0.85f, 0.94f, 1.f}, {0.50f, 0.72f, 1.f}},      // Silverwing
	{{1.f, 0.09f, 0.012f}, {1.f, 0.40f, 0.04f}, {1.f, 0.80f, 0.24f}, {1.f, 0.34f, 0.07f}}};      // Vermithor
struct FBreather { const FDragon* Dragon = nullptr; EFire Fire = EFire::Wood; float Girth = 1; };      // Girth: how wide its fire opens, 1 for a dragon of middling size
// the three at Tumbleton, by dragon id: Tessarion, Vermithor, Silverwing. The first is a third of the others' size.
constexpr struct { EFire Fire; float Girth; } DragonFires[3] = {{EFire::Cobalt, 0.75f}, {EFire::RedGold, 1.6f}, {EFire::Silver, 1.45f}};
struct FCard
{
	FVec At, Vel;                               // metres, metres a second
	float Birth = 0, Life = 1, Size0 = 1, Size1 = 1;      // seconds; size is the full width at the start and end
	float Lift = 0, Drag = 0, Floor = -1e3f, Seed = 0;    // upward pull, slowing, the ground beneath, and 0 to 1 to tell cards apart
	float Tint = 0, Strength = 1; ELook Look = ELook::Smoke;      // Tint: an EFire
	FVec Where(float Now) const;                // the same sum as in the material
	float Size(float Now) const;
};
struct FScorch { FVec At; float Size = 1, Turn = 0, Birth = 0, Tint = 0; bool bBlood = false; };
struct FGlow { FVec At; float Reach = 0, Power = 0, Tint = 0; };      // a light to place this frame

class FFx
{
public:
	static constexpr std::array<int, size_t(ESheet::Count)> Room{2000, 1900, 1400, 1200};      // the most cards alive on each sheet
	static constexpr int MaxGlows = 10, MaxDragons = 3;
	void Reset();
	void Event(const FBattle& B, const FBattleEvent& E, const FVec& Eye);
	void Step(const FBattle& B, const FBreather* Dragons, int Count, const FVec& Eye, const FVec& Look, float Dt);
	void Guard(const FVec& At, const FVec& Facing);      // the player's own guard takes a blow

	float Thick = 1;                                     // how much haze and mist: 0 none, 1 as made, 2 twice as dense
	FTownFire Town;                                      // empty until it is given houses
	float Now = 0;                                       // never goes back, even when a new battle starts
	std::array<std::vector<FCard>, size_t(ESheet::Count)> New;      // born this step; whoever draws them clears these
	std::vector<FScorch> Marks;                                     // marks to leave on the ground, likewise
	std::vector<FGlow> Glows;                                       // the lights for this frame, strongest first
	static ESheet SheetOf(ELook L) { return L <= ELook::Steam ? ESheet::Smoke : L <= ELook::Flame ? ESheet::Fire : ESheet::Drop; }

private:
	struct FBed { FVec At; float Size, Birth, Life, Tint, NextFlame, NextSmoke; };
	void Breath(const FBattle& B, const FBreather& Who, int S, float Dt);
	void TownFires(const FVec& Eye, float Dt);
	void Wind(const FBattle& B, const FBreather& Who, int S, float Dt);
	void Feet(const FBattle& B, const FVec& Eye, const FVec& Look);
	void Haze(const FBattle& B, const FVec& Eye, float Dt);
	void Mist(const FBattle& B, const FVec& Eye, const FVec& Look, float Dt);
	void Beds(const FBattle& B, const FVec& Eye);
	void Sparks(const FVec& At, const FVec& Way, int N, float Speed);
	void Blood(const FVec& At, const FVec& Way, bool bKilled, float Far);
	void Chips(const FVec& At, const FVec& Way);
	void Splash(const FBattle& B, const FVec& At, const FVec& Way, float Force);
	void Add(const FCard& C) { New[size_t(SheetOf(C.Look))].push_back(C); }
	float Roll(float A, float B) { return A + (B - A) * Rand.Next(); }
	FVec Ball(float R);
	FRandom Rand{4021};
	std::vector<FBed> Burning; std::vector<float> WasPhase; std::vector<uint8_t> WasDead;
	std::vector<std::array<float, 3>> OwedTown;      // flames, smoke and embers still to come from each house
	float OwedHaze = 0, OwedMist = 0; bool bFirstMist = true; std::array<float, MaxDragons> Owed{}, OwedSmoke{}, OwedWind{}, Heat{}, WasFlap{}, NextBed{}; std::array<FVec, MaxDragons> WasMouth{}, WasAim{}, Sweep{};
};
}
