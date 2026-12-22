#include "StrandLitter.h"
#include "StrandGround.h"
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace Strand
{
namespace
{
constexpr float Turn = 6.2831853f;
struct FDice
{
	uint32_t S = 20011u;
	float operator()() { S ^= S << 13; S ^= S >> 17; S ^= S << 5; return float(S >> 8) / 16777216.f; }
	float operator()(float A, float B) { return A + (B - A) * (*this)(); }
	int Pick(int N) { return std::min(N - 1, int((*this)() * N)); }
};
// slow bumps, for drifts and bare places
float Patchy(float X, float Z, float Size, float Seed) { const float A = X / Size + Seed, B = Z / Size - Seed * 1.7f; return 0.5f + 0.25f * (std::sin(A * 1.7f + 1.9f * std::sin(B * 1.1f)) + std::sin(B * 2.1f + 1.6f * std::sin(A * 0.9f + 2.f))); }
}

const FLitterKind& LitterKind(ELitter Kind)
{
	static const FLitterKind All[int(ELitter::Count)] = {{"pebbles_a", 130.f}, {"pebbles_b", 100.f}, {"pebbles_c", 160.f}, {"wrack_a", 190.f}, {"wrack_b", 190.f}, {"kelp", 120.f}, {"seakale_a", 150.f}, {"seakale_b", 150.f}, {"samphire", 80.f}, {"docks", 150.f}, {"drift_a", 260.f}, {"drift_b", 260.f}, {"arrows_teal", 130.f}, {"arrows_rust", 130.f}, {"planks", 0.f}, {"charred", 0.f}, {"wheel_broken", 260.f}, {"coil", 120.f}, {"cloak_teal", 200.f}, {"cloak_rust", 200.f}, {"cloak_dun", 200.f}, {"clods_a", 90.f}, {"clods_b", 90.f}, {"shot", 260.f}, {"crate", 0.f}, {"boulder_a", 0.f}, {"boulder_b", 0.f}, {"boulder_c", 0.f}, {"scree_a", 0.f}, {"scree_b", 0.f}};
	return All[int(Kind)];
}

std::vector<FLitter> ScatterLitter()
{
	std::vector<FLitter> Out; Out.reserve(48000); FDice R;
	// nothing goes inside a pier, a wreck or a wall
	auto Put = [&](ELitter Kind, float X, float Z, float Yaw, float Size, float Sink = 0.f, bool bLean = true) { float PX = X, PZ = Z; if (std::fabs(X) > HalfW - 5.f || std::fabs(Z) > HalfD - 5.f || PierPush(PX, PZ, 0.25f)) return; Out.push_back({Kind, X, Z, Yaw, Size, Sink, bLean}); };
	auto One = [&](ELitter First, int Kinds) { return ELitter(int(First) + R.Pick(Kinds)); };
	auto Around = [&](ELitter First, int Kinds, const FSolid& S, int Count, float Reach, float Small, float Big, float Sink) { for (int I = 0; I < Count; ++I) { const float A = R() * Turn, D = std::max(S.HalfX, S.HalfZ) * R(0.55f, 1.f) + Reach * R() * R(); Put(One(First, Kinds), S.X + std::cos(A) * D, S.Z + std::sin(A) * D, R() * Turn, R(Small, Big), Sink); } };

	// ---- pebbles and stones: thick on the shingle, thin on the sand in between
	for (int I = 0; I < 90000; ++I)
	{
		const float X = R(-620.f, 620.f), Z = R(-120.f, 440.f), S = GroundMix(X, Z).Shingle, Drift = Patchy(X, Z, 9.f, 3.f); if (R() > std::max(S * (0.35f + 0.65f * Drift), Z > 20.f && Drift > 0.72f ? 0.07f : 0.f)) continue;
		Put(One(ELitter::PebblesA, 3), X, Z, R() * Turn, R(0.75f, 1.35f), R(-0.005f, 0.02f));
	}
	for (int I = 0; I < 2600; ++I)
	{
		const float X = R(-700.f, 700.f), Z = R(10.f, 470.f); if (Patchy(X, Z, 26.f, 7.f) < 0.66f || std::fabs(X) < 9.f) continue;
		const bool bAside = std::fabs(X) > 340.f || Z > 400.f; const float Size = bAside ? 0.5f + 1.7f * R() * R() : R(0.22f, 0.5f);      // nobody walks round these, so where men fight they stay below the knee
		Put(One(ELitter::BoulderA, 3), X, Z, R() * Turn, Size, Size * R(0.05f, 0.35f));
	}
	for (const FSolid& S : Solids())
	{
		if (S.Kind == ESolid::Reef) { Around(ELitter::ScreeA, 2, S, 9, 5.f, 0.6f, 1.2f, 0.05f); Around(ELitter::PebblesA, 3, S, 26, 9.f, 0.8f, 1.4f, 0.f); Around(ELitter::BoulderA, 3, S, 7, 6.f, 0.25f, 0.6f, 0.08f); Around(ELitter::Kelp, 1, S, 6, 6.f, 0.8f, 1.2f, 0.f); }
		else if (S.Kind == ESolid::Rock) { Around(ELitter::ScreeA, 2, S, 2, 2.f, 0.5f, 1.f, 0.05f); Around(ELitter::PebblesA, 3, S, 5, 4.f, 0.7f, 1.2f, 0.f); }
		else if (S.Kind == ESolid::Tower || S.Kind == ESolid::Wall) { Around(ELitter::ScreeA, 2, S, 12, 7.f, 0.6f, 1.2f, 0.05f); Around(ELitter::Docks, 1, S, 14, 9.f, 0.7f, 1.2f, 0.02f); }
		else if (S.Kind == ESolid::WreckLong || S.Kind == ESolid::WreckRibs) { Around(ELitter::Planks, 1, S, 5, 8.f, 0.7f, 1.1f, 0.02f); Around(ELitter::Charred, 1, S, 3, 5.f, 0.7f, 1.1f, 0.02f); Around(ELitter::WrackA, 2, S, 9, 5.f, 0.8f, 1.2f, 0.f); Around(ELitter::Coil, 1, S, 2, 6.f, 0.9f, 1.3f, 0.f); Around(ELitter::Crate, 1, S, 2, 9.f, 0.8f, 1.1f, 0.08f); Around(ELitter::DriftA, 2, S, 4, 9.f, 0.7f, 1.2f, 0.f); }
		else if (S.Kind == ESolid::Wagon) { Around(ELitter::Crate, 1, S, 2, 5.f, 0.8f, 1.1f, 0.04f); Around(ELitter::WheelBroken, 1, S, 1, 4.f, 1.f, 1.f, 0.f); Around(ELitter::Charred, 1, S, 2, 3.f, 0.5f, 0.9f, 0.02f); Around(ELitter::CloakDun, 1, S, 2, 6.f, 0.9f, 1.2f, 0.f); }
		else if (S.Kind == ESolid::Engine) { Around(ELitter::Coil, 1, S, 2, 4.f, 0.9f, 1.3f, 0.f); Around(ELitter::Crate, 1, S, 2, 7.f, 0.8f, 1.2f, 0.f); Around(ELitter::Shot, 1, S, 5, 5.f, 0.8f, 1.1f, 0.02f); }
	}

	// ---- the tide's leavings, in lines along the shore where last night's water and this morning's stopped
	const float Lines[3] = {1.25f, 0.55f, -0.35f};
	for (int L = 0; L < 3; ++L) for (float X = -640.f; X < 640.f; X += 1.9f)
	{
		float Z = 470.f; while (Z > -60.f && HeightAt(X, Z) < Lines[L]) Z -= 1.f; if (Z <= -60.f || Patchy(X, Z, 13.f, 11.f + L) < 0.3f || GroundMix(X, Z).Churn > 0.75f + 0.3f * R()) continue;
		const float GX = HeightAt(X + 2.f, Z) - HeightAt(X - 2.f, Z), GZ = HeightAt(X, Z + 2.f) - HeightAt(X, Z - 2.f), Along = std::atan2(GX, -GZ) + R(-0.25f, 0.25f); Put(One(ELitter::WrackA, 2), X + R(-0.5f, 0.5f), Z + R(-0.6f, 0.6f), Along, R(0.75f, 1.3f));
		if (R() < 0.13f) Put(One(ELitter::DriftA, 2), X, Z + R(-1.5f, 1.f), Along + R(-0.6f, 0.6f), R(0.6f, 1.3f)); if (R() < 0.3f) Put(ELitter::Kelp, X, Z + R(0.f, 6.f), R() * Turn, R(0.7f, 1.2f));
	}
	for (int I = 0; I < 1500; ++I) { const float X = R(-620.f, 620.f), Z = R(60.f, 440.f); if (GroundMix(X, Z).Churn < R()) Put(R() < 0.7f ? ELitter::Kelp : ELitter::WrackB, X, Z, R() * Turn, R(0.6f, 1.2f)); }

	// ---- what grows
	for (int I = 0; I < 60000; ++I)
	{
		const float X = R(-560.f, 560.f), Z = R(-560.f, 190.f); const FGroundMix G = GroundMix(X, Z); if (G.Burnt > 0.2f || R() < G.Churn * 0.8f) continue; const float Over = HeightAt(X, Z) - WaterTable(X, Z), P = Patchy(X, Z, 7.f, 19.f);
		if (Z < -90.f && Over > 0.03f && Over < 0.7f && G.Turf < 0.7f && P > 0.45f) Put(ELitter::Samphire, X, Z, R() * Turn, R(0.7f, 1.4f), 0.f);
		else if (G.Turf > 0.45f && P > 0.72f && R() < 0.4f) Put(ELitter::Docks, X, Z, R() * Turn, R(0.7f, 1.25f), 0.02f);
		else if ((G.Shingle > 0.35f || (Z < -380.f && G.Turf < 0.4f)) && Z < 150.f && P > 0.6f && R() < 0.3f) Put(One(ELitter::SeakaleA, 2), X, Z, R() * Turn, R(0.8f, 1.7f), 0.02f);
	}

	// ---- what the fighting has done to the ground and left on it
	for (int I = 0; I < 42000; ++I) { const float X = R(-370.f, 370.f), Z = R(-390.f, 400.f); const FGroundMix G = GroundMix(X, Z); if (R() < G.Churn * G.Mud * (0.25f + 0.75f * Patchy(X, Z, 6.f, 23.f)) * 0.75f && HeightAt(X, Z) > WaterTable(X, Z) - 0.05f) Put(One(ELitter::ClodsA, 2), X, Z, R() * Turn, R(0.8f, 1.35f), 0.01f); }
	for (int I = 0; I < 9000; ++I)
	{
		const float X = R(-1.f, 1.f) * R(25.f, 270.f), Z = R(-340.f, 350.f), P = Patchy(X, Z, 21.f, 31.f); if (P < R(0.3f, 0.95f) || HeightAt(X, Z) < WaterTable(X, Z) - 0.25f) continue; const float K = R();
		if (K < 0.56f) { const bool bTeal = R() < (X > 0.f ? 0.75f : 0.25f); Put(bTeal ? ELitter::ArrowsTeal : ELitter::ArrowsRust, X, Z, (bTeal ? 0.f : 0.5f * Turn) + R(-0.3f, 0.3f), R(0.95f, 1.05f), 0.f, false); }      // each side's arrows fly towards the other
		else if (K < 0.82f) Put(One(ELitter::CloakTeal, 3), X, Z, R() * Turn, R(0.75f, 1.2f), 0.f); else if (K < 0.9f) Put(ELitter::Planks, X, Z, R() * Turn, R(0.4f, 0.8f), 0.02f); else if (K < 0.95f) Put(ELitter::Shot, X, Z, R() * Turn, R(0.8f, 1.15f), 0.05f); else Put(R() < 0.5f ? ELitter::WheelBroken : ELitter::Coil, X, Z, R() * Turn, 1.f, 0.f);
	}
	// the pits: burnt wood and split stone
	for (int I = 0; I < 40000; ++I) { const float X = R(-340.f, 340.f), Z = R(-340.f, 320.f), B = GroundMix(X, Z).Burnt; if (B > 0.6f && R() < 0.2f) Put(R() < 0.3f ? ELitter::Charred : R() < 0.35f ? ELitter::Shot : One(ELitter::ScreeA, 2), X, Z, R() * Turn, R(0.35f, 0.75f), 0.03f); }
	return Out;
}
}
