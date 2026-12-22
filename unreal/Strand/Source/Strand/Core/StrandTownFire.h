// How a town burns, as plain C++17 with no engine types: what dragonfire strikes, what catches, how fire creeps from roof to roof downwind, and
// when a roof falls in. It decides only what is alight. StrandFx draws the flames and smoke, and the houses' own materials can read State to char.
#pragma once
#include "StrandHeroes.h"
#include <vector>

namespace Strand
{
enum class EBuilt : uint8_t { Thatch, Timber, Stone, Rampart };      // Thatch: a thatched roof. Timber: wood with shingles. Stone: stone walls under a timbered roof. Rampart: the town wall, which only blackens.
struct FHouse
{
	FVec At;                                          // the middle of its floor, metres
	float HalfX = 4, HalfZ = 3, Yaw = 0;              // half its length and width; at yaw 0 the ridge runs along x
	float Eaves = 2.6f, Ridge = 5.5f;                 // heights above At
	EBuilt Built = EBuilt::Thatch;
	FVec Out(float Along, float Up, float Across) const;      // from the house's own axes to the battle's
	FVec In(const FVec& P) const;                             // and back
};
struct FHouseFire
{
	float Heat = 0;             // 1 and it catches
	float Fire = 0;             // how fiercely it burns, 0 to 1
	float Burnt = 0;            // how much of it is gone, 0 to 1
	float Soot = 0;             // how black it is, 0 to 1
	float From = 0, Reach = 0;  // the fire holds this much of the ridge, either way from where it caught, metres
	bool bAlight = false, bFallen = false;
};
struct FTownEvent { bool bFell = false; int House = 0; FVec At; };      // a house has caught, or its roof has fallen in

class FTownFire
{
public:
	void Build(std::vector<FHouse> InHouses);
	void Reset();
	// how far a breath gets before a house stops it, or Reach if none does. House is -1 then. Face points out of the side that was struck.
	float Stop(const FVec& From, const FVec& Aim, float Reach, int& House, FVec& Face) const;
	void Scorch(const FVec& At, float Radius, float Dt);      // dragonfire is washing over this spot
	void Step(float Dt);

	FVec Wind{1.2f, 0, 0.1f};                                 // metres a second
	std::vector<FHouse> Houses; std::vector<FHouseFire> State;      // one for each house, in the same order
	std::vector<FTownEvent> Events;                           // what happened in the last FFx::Step, which clears them when it begins
	int Alight = 0;
private:
	struct FNear { int To; float Gap; FVec Way; };
	void Warm(int I, float Amount, const FVec& At);
	std::vector<std::vector<FNear>> Near; FRandom Rand{733};
};
}
