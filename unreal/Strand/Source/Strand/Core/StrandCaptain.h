// What each company's captain decides: whom to go for, and when to flank, brace, help a neighbour, give ground, rally, go after the player or scatter from a dragon.
// Plain C++17 that depends on nothing else. Metres and seconds; heading is (sin yaw, cos yaw). A captain is asked about four times a second and keeps to what he chose for a while.
#pragma once
#include <cmath>
#include <cstdint>
#include <vector>

namespace Strand
{
enum class EPlan : uint8_t { Wait, Advance, Shoot, Fight, Flank, Support, Brace, GiveGround, Rally, Hunt, Scatter, Count };

// what a captain can see of a company, his own or another
struct FSighting
{
	float X = 0, Z = 0, Yaw = 0, VX = 0, VZ = 0, Morale = 1, HalfWide = 10; int Side = 0, Men = 150, Foe = -1, Claims = 0;      // Foe: whom it goes for. Claims: how many go for it
	bool bBow = false, bSpear = false, bFighting = false, bBroken = false, bGone = false;
	bool bHemmed = false;                                // in the streets or at the ford, where there is no way round
};
struct FDanger { float X = 0, Z = 0, VX = 0, VZ = 0, Weight = 1; int Side = 0; bool bDragon = false, bHorse = false; };      // a dragon low over the field, a squadron of horse, or someone who is cutting men down

struct FTemper { float Bold = 0.5f, Wary = 0.5f, Sly = 0.5f, Slow = 1.f; };      // each 0 to 1. Slow: seconds before he acts on what he sees
FTemper TemperOf(uint32_t Seed, float Drill);

struct FMind { EPlan Plan = EPlan::Wait; FTemper Temper; int Foe = -1, Friend = -1; float Until = 0, Since = 0, ScatterAfter = 0, BackAfter = 0, HuntAfter = 0, Way = 1, X = 0, Z = 0; bool bTurned = false, bHorse = false; };
struct FWill
{
	EPlan Plan = EPlan::Wait; int Foe = -1; float X = 0, Z = 0;      // where to go
	float Pace = 0;                                      // metres a second, 0 to stand
	float Open = 1;                                      // how far apart the men stand: under 1 is shoulder to shoulder, 2 is scattered
	float Yaw = 0;                                       // which way to face
	float Heart = 0;                                     // what the choice does to morale, a second
};
FWill Decide(int Me, const std::vector<FSighting>& All, const std::vector<FDanger>& Dangers, FMind& Mind, float Time);
}
