// Which houses of the town are on fire, as plain C++17 with no engine types. The town stands unharmed at first. Each line the defenders lose
// sets more of it alight, nearest first, and a dragon that breathes on the roofs lights them at once. StrandFx draws the flames and the smoke. A house keeps burning until the battle ends.
#pragma once
#include "StrandHeroes.h"
#include <algorithm>
#include <cmath>
#include <vector>

namespace Strand
{
struct FHouse
{
	FVec At;                                      // the middle of its floor, metres
	float HalfX = 5.5f, HalfZ = 4, Yaw = 0;       // half its length and width; at yaw 0 the ridge runs along x
	float Eaves = 5, Ridge = 9;                   // heights above At
	FVec Out(float Along, float Up, float Across) const { const float S = std::sin(Yaw), C = std::cos(Yaw); return At + FVec{Along * C + Across * S, Up, Across * C - Along * S}; }
};
class FTownFire
{
public:
	static constexpr int Later = 28, Most = 40;      // the most that catch from the battle alone, and with dragonfire
	std::vector<FHouse> Houses; std::vector<float> Fire;         // for each house: 0 not alight, up to 1 fully ablaze
	int Alight = 0;

	void Build(std::vector<FHouse> In) { Houses = std::move(In); Reset(); }
	void Reset() { Fire.assign(Houses.size(), 0.f); Alight = Goal = 0; Clock = 0; Rand = FRandom{733}; }
	// the fighting has reached this spot: roofs near it catch one after another until this many burn in all. A smaller number than before changes nothing.
	void Reach(const FVec& At, int Roofs) { if (Roofs <= Goal) return; Goal = std::min(Roofs, Later); Front = At; Clock = 0; }
	// dragonfire is washing over this spot
	void Scorch(const FVec& At, float Radius) { for (size_t I = 0; I < Houses.size(); ++I) if (std::hypot(Houses[I].At.X - At.X, Houses[I].At.Z - At.Z) < Radius + Houses[I].HalfZ && At.Y < Houses[I].At.Y + Houses[I].Ridge + Radius) Light(int(I)); }
	void Step(float Dt)
	{
		Clock -= Dt; if (Alight < Goal && Clock <= 0.f) { Clock = 2.f + 5.f * Rand.Next(); if (const int H = Next(); H >= 0) Light(H); }
		for (float& F : Fire) if (F > 0.f) F = std::min(1.f, F + Dt / 14.f);
	}
private:
	void Light(int I) { if (Fire[size_t(I)] > 0.f || Alight >= Most) return; Fire[size_t(I)] = 0.05f; ++Alight; }
	// the next to catch: near the fighting, but not strictly in order, so that the fires stand in loose groups
	int Next()
	{
		int Best = -1; float Least = 1e9f;
		for (size_t I = 0; I < Houses.size(); ++I) { const float Far = std::hypot(Houses[I].At.X - Front.X, Houses[I].At.Z - Front.Z) + 45.f * Rand.Next(); if (Fire[I] <= 0.f && Far < Least) { Least = Far; Best = int(I); } }
		return Best;
	}
	int Goal = 0; FVec Front; float Clock = 0; FRandom Rand{733};
};
}
