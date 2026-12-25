// How a medieval host is put together: companies of unequal size, men who stand in knots around friends and a banner, and a battle line with gaps in it.
// Plain C++17 that depends on nothing else. Metres; a man's place is measured from the middle of his company, to its right and toward the enemy.
// The same seed always gives the same host, and another seed gives another one.
#pragma once
#include <cmath>
#include <cstdint>
#include <vector>

namespace Strand
{
class FDice
{
public:
	explicit FDice(uint32_t Seed) : A(Seed * 2654435761u + 0x9e3779b9u) {}
	float Next();                                        // 0 to 1
	float Around(float Spread) { return (Next() + Next() - 1.f) * Spread; }      // mostly small, never beyond Spread
private:
	uint32_t A;
};

constexpr float ManGap = 0.95f;                          // no two men are placed closer than this

struct FPlace { float Right = 0, Ahead = 0; };
struct FBand { int Men = 150; float Drill = 0.3f; bool bBow = false; uint32_t Seed = 1; };      // Drill: 0 is a crowd of farmhands, 1 is a lord's household

// Shares Men out among Bands companies of unequal size, each from Least to Most. The sum is always Men when the limits allow it.
std::vector<int> ShareOut(FDice& Dice, int Men, int Bands, int Least = 70, int Most = 250);

// Where each man of a company stands. Place 0 is the banner, just behind the middle of the front; the rest run from the front to the stragglers.
std::vector<FPlace> StandIn(const FBand& Band);
float HalfWidth(const std::vector<FPlace>& Places);      // from the middle to the end of the line, without the stragglers

// Where a company was meant to stand. Row is its line, 0 in front. Loosen moves the stations of ONE side; each company keeps its index.
struct FStation { float X = 0, Z = 0, Yaw = 0, HalfWide = 10, HalfDeep = 7; int Row = 0; bool bFixed = false; };
// Breaks a drawn-up line into three or four battles with ground between them, some forward and some back, each company a little out of true.
// Amount: 0 leaves the line as it was, 1 is a loose feudal host. Fixed stations are not moved. Companies are kept off each other.
void Loosen(std::vector<FStation>& Stations, FDice& Dice, float Amount);

// A sine by another name, near enough for men shifting their feet and much cheaper. A is in radians and not below -400.
inline float Sway(float A) { float T = A * 0.15915494f + 64.f; T = T - float(int(T)); T = T > 0.5f ? T - 1.f : T; return 8.f * T * (1.f - 2.f * std::fabs(T)); }
// How far a man has drifted from his place as the company moves: some lag, some press ahead, and the line bends as it goes.
inline FPlace Drift(float Seed, float Right, float Pace, float Time, float Drill)
{
	const float Loose = 1.f - 0.7f * Drill, Own = Seed * 6.2831853f, Move = std::fmin(1.f, Pace * 0.4f);
	return {Sway(Time * 0.23f + Own * 7.f) * 0.3f * Loose, (Sway(Right * 0.16f + Time * 0.21f) * 1.3f + (0.35f - Seed * Seed) * 2.6f) * Loose * Move + Sway(Time * 0.17f + Own * 3.f) * 0.25f * Loose};
}
}
