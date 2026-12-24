// Which houses of the town are on fire, as plain C++17 with no engine types. A few burn from the start, stray fire takes more as the battle goes on,
// and a dragon that breathes on the roofs lights them at once. StrandFx draws the flames and the smoke. A house keeps burning until the battle ends.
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
	static constexpr int First = 12, Later = 28, Most = 40;      // alight at the start, after three minutes, and at the very most
	std::vector<FHouse> Houses; std::vector<float> Fire;         // for each house: 0 not alight, up to 1 fully ablaze
	int Alight = 0;

	void Build(std::vector<FHouse> In) { Houses = std::move(In); Reset(); }
	void Reset() { Fire.assign(Houses.size(), 0.f); Alight = 0; Clock = 0; Rand = FRandom{733}; for (int I = 0; I < First; ++I) if (const int H = Next(); H >= 0) { Light(H); Fire[size_t(H)] = 0.6f + 0.4f * Rand.Next(); } }
	// dragonfire is washing over this spot
	void Scorch(const FVec& At, float Radius) { for (size_t I = 0; I < Houses.size(); ++I) if (std::hypot(Houses[I].At.X - At.X, Houses[I].At.Z - At.Z) < Radius + Houses[I].HalfZ && At.Y < Houses[I].At.Y + Houses[I].Ridge + Radius) Light(int(I)); }
	void Step(float Dt)
	{
		Clock += Dt; if (Alight < Later && Clock > float(Alight - First + 1) * (180.f / float(Later - First))) if (const int H = Next(); H >= 0) Light(H);
		for (float& F : Fire) if (F > 0.f) F = std::min(1.f, F + Dt / 14.f);
	}
private:
	void Light(int I) { if (Fire[size_t(I)] > 0.f || Alight >= Most) return; Fire[size_t(I)] = 0.05f; ++Alight; }
	// the next to catch: half the time a neighbour of one that burns, otherwise a roof anywhere, so that the fires stand in groups
	int Next()
	{
		if (Houses.empty()) return -1; const int N = int(Houses.size()), Try = std::min(N - 1, int(Rand.Next() * float(N))); if (Alight == 0 || Rand.Next() < 0.5f) return Fire[size_t(Try)] > 0.f ? -1 : Try;
		int From = Try; while (Fire[size_t(From)] <= 0.f) From = (From + 1) % N;
		int Best = -1; float Near = 35.f; for (int I = 0; I < N; ++I) if (Fire[size_t(I)] <= 0.f) if (const float D = (Houses[size_t(I)].At - Houses[size_t(From)].At).Length(); D < Near) { Near = D; Best = I; } return Best;
	}
	float Clock = 0; FRandom Rand{733};
};
}
