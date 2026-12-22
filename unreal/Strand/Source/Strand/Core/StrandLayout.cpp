#include "StrandLayout.h"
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
	explicit FDice(uint32_t Seed) : S(Seed * 2654435761u | 1u) {}
	float operator()() { S ^= S << 13; S ^= S >> 17; S ^= S << 5; return float(S >> 8) / 16777216.f; }
	float operator()(float A, float B) { return A + (B - A) * (*this)(); }
	int Pick(int N) { return std::min(N - 1, int((*this)() * N)); }
	EPiece One(EPiece First, int Kinds) { return EPiece(int(First) + Pick(Kinds)); }
};
// slow bumps, for drifts and bare places, 0 to 1
float Patchy(float X, float Z, float Size, float Seed) { const float A = X / Size + Seed, B = Z / Size - Seed * 1.7f; return 0.5f + 0.25f * (std::sin(A * 1.7f + 1.9f * std::sin(B * 1.1f)) + std::sin(B * 2.1f + 1.6f * std::sin(A * 0.9f + 2.f))); }

struct FHouseShape { float HalfX, Front, Back, Eaves, Ridge; int Roof; };      // Front and Back: from its middle to the street and to the yard
const FHouseShape& HouseShape(EPiece P)
{
	static const FHouseShape All[7] = {{3.3f, 5.1f, 4.7f, 5.4f, 9.4f, 1}, {3.f, 5.f, 4.2f, 7.6f, 11.4f, 1}, {3.8f, 4.5f, 4.5f, 3.f, 7.4f, 0}, {3.6f, 5.4f, 5.f, 5.4f, 9.6f, 0}, {4.f, 6.3f, 5.5f, 7.6f, 12.6f, 1}, {2.9f, 4.3f, 3.9f, 5.4f, 8.9f, 1}, {3.3f, 5.1f, 4.7f, 5.4f, 9.4f, 1}};
	return All[int(P) - int(EPiece::HouseA)];
}
struct FBox { float X, Z, HalfX, HalfZ, Yaw; };
bool Apart(const FBox& A, const FBox& B)
{
	const float DX = B.X - A.X, DZ = B.Z - A.Z; if (std::hypot(DX, DZ) > std::hypot(A.HalfX, A.HalfZ) + std::hypot(B.HalfX, B.HalfZ)) return true;
	auto Reach = [](const FBox& O, float UX, float UZ) { const float C = std::cos(O.Yaw), S = std::sin(O.Yaw); return O.HalfX * std::fabs(C * UX - S * UZ) + O.HalfZ * std::fabs(S * UX + C * UZ); };
	for (const FBox* O : {&A, &B}) { const float C = std::cos(O->Yaw), S = std::sin(O->Yaw); const float Axes[2][2] = {{C, -S}, {S, C}}; for (const auto& U : Axes) if (std::fabs(DX * U[0] + DZ * U[1]) > Reach(A, U[0], U[1]) + Reach(B, U[0], U[1])) return true; }
	return false;
}

struct FMaker
{
	std::vector<FPlaced> Out; std::vector<FBuilding> Built; std::vector<FFireSpot> Fires; std::vector<FBox> Taken;
	FPlaced& Put(EPiece P, float X, float Z, float Yaw = 0, float Size = 1, float Up = 0, bool bLean = false) { FPlaced N{P, X, Z}; N.Yaw = Yaw; N.Size = Size; N.Up = Up; N.bLean = bLean; Out.push_back(N); return Out.back(); }
	bool Free(const FBox& B) const { for (const FBox& T : Taken) if (!Apart(T, B)) return false; return true; }
	static bool Blocked(float X, float Z, float R = 0.25f) { return std::fabs(X) > HalfW - 5.f || std::fabs(Z) > HalfD - 5.f || PierPush(X, Z, R); }
	void Lay(EPiece P, float X, float Z, float Yaw, float Size, float Up = 0, bool bLean = true) { if (!Blocked(X, Z)) Put(P, X, Z, Yaw, Size, Up, bLean); }

	// ---------------------------------------------------------------- the town
	bool House(EPiece P, float X, float Z, float Yaw)
	{
		const FHouseShape& H = HouseShape(P); const float C = std::cos(Yaw), S = std::sin(Yaw), Mid = (H.Front - H.Back) / 2; const FBox B{X + S * Mid, Z + C * Mid, H.HalfX + 0.1f, (H.Front + H.Back) / 2, Yaw};
		if (!Free(B)) return false;
		float Low = 1e6f, High = -1e6f; for (const float U : {-1.f, 1.f}) for (const float V : {-1.f, 1.f}) { const float Y = HeightAt(B.X + C * U * B.HalfX + S * V * B.HalfZ, B.Z - S * U * B.HalfX + C * V * B.HalfZ); Low = std::min(Low, Y); High = std::max(High, Y); }
		if (High - Low > 1.4f) return false;
		Taken.push_back(B); const float Floor = Low + 0.45f * (High - Low); FPlaced& N = Put(P, X, Z, Yaw); N.bLevel = true; N.Up = Floor;
		Built.push_back({int(Out.size()) - 1, B.X, Floor, B.Z, Yaw, B.HalfX, B.HalfZ, H.Eaves, H.Ridge, H.Roof}); return true;
	}
	void Town()
	{
		FDice R(3);
		// the castle on its hill: the great tower inside a ring of eight walls
		{ FPlaced& K = Put(EPiece::Keep, CastleX, CastleZ, 0.35f); K.Up = -0.3f; Built.push_back({int(Out.size()) - 1, CastleX, HeightAt(CastleX, CastleZ), CastleZ, 0.35f, 7.7f, 7.7f, 19.f, 23.f, 2}); }
		for (int I = 0; I < 8; ++I)
		{
			const float A = Turn * I / 8.f + 0.3f, B = A + Turn / 16.f, Ring = 29.5f; const bool bGate = I == 1; Put(bGate ? EPiece::Gate : EPiece::TownWall, CastleX + std::cos(A) * Ring, CastleZ + std::sin(A) * Ring, -A, 1.f, bGate ? -0.6f : -0.3f); if (!bGate) Put(EPiece::WallTowerB, CastleX + std::cos(B) * 31.9f, CastleZ + std::sin(B) * 31.9f, -B, 0.92f, -0.4f);
		}
		Taken.push_back({CastleX, CastleZ, 46.f, 46.f, 0.f});
		// the market square, with the sept at its head
		{ FPlaced& K = Put(EPiece::Sept, -492.f, 34.f, 2.2f); K.Up = -0.1f; Built.push_back({int(Out.size()) - 1, -492.f, HeightAt(-492.f, 34.f), 34.f, 2.2f, 6.2f, 6.2f, 7.2f, 18.2f, 2}); } Taken.push_back({-492.f, 34.f, 9.f, 9.f, 0.f}); Taken.push_back({-452.f, 14.f, 24.f, 25.f, 0.f});
		for (int I = 0; I < 13; ++I) Put(EPiece::Stall, -472.f + 9.5f * (I % 5) + R(-1.f, 1.f), 0.f + 13.f * (I / 5) + R(-1.f, 1.f), R(-0.3f, 0.3f) + (I / 5 == 1 ? 3.14f : 0.f), 1.f, 0.f, true);
		// streets. Houses stand along both sides, end on to the street and close together, and where two would meet the first one keeps its place
		struct FStreet { float X0, Z0, X1, Z1, Half; };
		const FStreet Streets[] = {{-352, 0, -428, 6, 4.2f}, {-476, 4, -628, -14, 3.8f}, {-372, -12, -366, -232, 3.f}, {-374, 14, -380, 288, 3.f}, {-430, -14, -438, -228, 3.2f}, {-438, 42, -444, 282, 3.2f}, {-500, 50, -506, 280, 3.f}, {-566, -16, -572, -128, 3.f}, {-560, 0, -572, 276, 3.f}, {-622, -20, -620, -230, 3.f}, {-622, 0, -628, 268, 3.f}, {-378, -108, -556, -120, 3.f}, {-384, 118, -622, 130, 3.f}, {-386, 214, -622, 208, 3.f}, {-480, -20, -494, -112, 2.8f}, {-352, -192, -430, -188, 3.f}};
		for (const FStreet& S : Streets) { const float L = std::hypot(S.X1 - S.X0, S.Z1 - S.Z0); Taken.push_back({(S.X0 + S.X1) / 2, (S.Z0 + S.Z1) / 2, S.Half - 0.4f, L / 2, std::atan2(S.X1 - S.X0, S.Z1 - S.Z0)}); }
		for (const FStreet& S : Streets)
		{
			const float L = std::hypot(S.X1 - S.X0, S.Z1 - S.Z0), UX = (S.X1 - S.X0) / L, UZ = (S.Z1 - S.Z0) / L; const bool bPoor = std::fabs(S.Z0) > 100.f || S.X0 < -555.f || S.X0 > -400.f;
			for (const float Side : {-1.f, 1.f}) for (float D = 2.f; D < L;)
			{
				const float K = R(); const EPiece P = R() < 0.035f ? EPiece::HouseBurnt : bPoor ? (K < 0.4f ? EPiece::HouseC : K < 0.7f ? EPiece::HouseD : K < 0.85f ? EPiece::HouseF : EPiece::HouseA) : (K < 0.28f ? EPiece::HouseA : K < 0.52f ? EPiece::HouseB : K < 0.74f ? EPiece::HouseE : K < 0.9f ? EPiece::HouseF : EPiece::HouseD); const FHouseShape& H = HouseShape(P);
				const float At = D + H.HalfX, Off = S.Half + H.Front + R(0.f, 0.7f), NX = -UZ * Side, NZ = UX * Side, X = S.X0 + UX * At + NX * Off, Z = S.Z0 + UZ * At + NZ * Off;
				if (X > -346.f || X < -632.f || Z > 286.f || Z < -238.f || !House(P, X, Z, std::atan2(-NX, -NZ) + R(-0.045f, 0.045f))) { D += 2.f; continue; }
				D += 2 * H.HalfX + (R() < 0.65f ? R(0.15f, 0.8f) : R(1.5f, 4.f));
			}
		}
		for (int I = 0; I < 60; ++I) { const float X = R(-625.f, -345.f), Z = R(-230.f, 280.f); if (!Free({X, Z, 2.5f, 2.5f, 0.f})) continue; Taken.push_back({X, Z, 1.5f, 1.5f, 0.f}); const float K = R(); if (K < 0.45f) Put(R.One(EPiece::OakA, 2), X, Z, R() * Turn, R(0.55f, 0.85f), -0.1f); else Put(K < 0.7f ? EPiece::Rick : EPiece::Wagon, X, Z, R() * Turn, K < 0.7f ? 0.7f : 1.f); }      // yards behind the houses
	}

	// ---------------------------------------------------------------- what men walk round
	void Things()
	{
		FDice R(11); int Carts = 0;
		for (const FSolid& S : Solids()) switch (S.Kind)
		{
		case ESolid::Windmill: Put(EPiece::Windmill, S.X, S.Z, S.Yaw, 1.f, -0.15f); break;
		case ESolid::TownWall: Put(EPiece::TownWall, S.X, S.Z, S.Yaw, 1.f, -0.2f); break;
		case ESolid::WallTower: Put(S.Size < 0.6f ? EPiece::WallTowerA : EPiece::WallTowerB, S.X, S.Z, S.Yaw, 1.f, -0.4f); break;
		case ESolid::Gate: Put(EPiece::Gate, S.X, S.Z, S.Yaw, 1.f, -0.1f); break;
		case ESolid::Postern: Put(EPiece::Postern, S.X, S.Z, S.Yaw, 1.f, -0.2f); break;
		case ESolid::Farm: Put(int(S.Size) & 1 ? EPiece::FarmBurntB : EPiece::FarmBurntA, S.X, S.Z, S.Yaw, 1.f, -0.15f); Fires.push_back({S.X, S.Z, 0.6f, 2.6f, 34.f, true}); break;
		case ESolid::Barn: { const bool bBurnt = int(S.Size) != 3; Put(bBurnt ? EPiece::BarnBurnt : EPiece::Barn, S.X, S.Z, S.Yaw, 1.f, -0.15f); if (bBurnt) Fires.push_back({S.X, S.Z, 0.4f, int(S.Size) == 0 ? 3.4f : 0.f, 24.f, true}); break; }
		case ESolid::Hedge: Put(R.One(EPiece::HedgeA, 2), S.X, S.Z, S.Yaw, 1.f, -0.05f); break;
		case ESolid::Rick: Put(EPiece::Rick, S.X, S.Z, S.Yaw, R(0.88f, 1.08f), -0.05f); break;
		case ESolid::Tree: Put(R.One(EPiece::OakA, 2), S.X, S.Z, S.Yaw, S.Size * 1.15f, -0.1f); break;
		case ESolid::Rock: Put(R.One(EPiece::RockA, 4), S.X, S.Z, S.Yaw, S.Size * 1.15f, -S.Size * 0.12f); break;
		case ESolid::Engine: Put(EPiece::Engine, S.X, S.Z, S.Yaw); break;
		case ESolid::Wagon: Put(EPiece::Wagon, S.X, S.Z, S.Yaw, 1.f, -0.05f, true); if (std::fabs(S.X) < 300.f && ++Carts % 2) Fires.push_back({S.X, S.Z, 0.7f, 2.2f, 16.f, false}); break;
		case ESolid::Stakes: Put(EPiece::Stakes, S.X, S.Z, Turn / 2, 1.f, -0.1f); break;
		case ESolid::Tent: Put(EPiece(int(EPiece::TentA) + std::clamp(int(S.Size), 0, 2)), S.X, S.Z, S.Yaw, 1.f, 0.f, true); break;
		case ESolid::Standard: Put(EPiece::StandardHightower, S.X, S.Z, S.Yaw, 1.15f); break;
		}
		// the broken bridge: a pier every 24 m. The middle spans went down this morning
		constexpr float Drop = BridgeDeck - 11.f; const int K0 = int(std::lround(BridgeZ0 / BridgeStep)), K1 = int(std::lround(BridgeZ1 / BridgeStep));      // the models were made for a deck at 11 m, so they stand deep
		for (int K = K0; K <= K1; ++K)
		{
			const float Z = K * BridgeStep; const bool bNext = K == K0 || K == K1 - 1, bLast = K - 1 == K0 || K == K1; auto Level = [&](EPiece P, float At, float Yaw) { FPlaced& N = Put(P, 0.f, At, Yaw); N.bLevel = true; N.Up = Drop; };
			Level(bNext || bLast ? EPiece::Pier : EPiece::PierBroken, Z, R() < 0.5f ? Turn / 2 : 0.f); if (K == K1) break;
			if (bNext) Level(EPiece::Span, Z + 12.f, 0.f); else { Level(EPiece::SpanBroken, Z + 12.f, K == K0 + 1 ? 0.f : Turn / 2); for (int Q = 0; Q < 2; ++Q) Put(EPiece(int(EPiece::RubbleA) + Q), R(-3.f, 3.f), Z + 7.5f + Q * 8.5f, R() * Turn, R(0.85f, 1.2f), 0.4f); }
		}
	}

	// ---------------------------------------------------------------- the country beyond the fight: woods, hedged fields, willows along the water
	void Country()
	{
		FDice R(29); auto Tree = [&](EPiece P, float X, float Z, float Size) { if (Blocked(X, Z, 3.f) || !Free({X, Z, 2.f, 2.f, 0.f})) return; Put(P, X, Z, R() * Turn, Size, -0.12f); };
		for (int I = 0; I < 230; ++I) { const float X = R(-1180.f, 1180.f); const bool bFar = R() < 0.55f; float Z = bFar ? 350.f : 312.f; for (int K = 0; K < 60 && HeightAt(X, Z) < 0.9f; ++K) Z += bFar ? 1.5f : -1.5f; if (!bFar && (std::fabs(X) < 330.f || (X < -325.f && X > -650.f)) && R() < 0.85f) continue; if (std::fabs(X - FordX) < 24.f || std::fabs(X) < 16.f) continue; Tree(R() < 0.72f ? EPiece::Willow : R.One(EPiece::OakA, 2), X, Z + (bFar ? 1.f : -1.f) * R(0.5f, 6.f), R(0.75f, 1.25f)); }
		for (int I = 0; I < 9000; ++I)      // woods on the downs, a few trees in every field beyond the battle
		{
			const float X = R(-1190.f, 1190.f), Z = R(-790.f, 790.f); const bool bNear = std::fabs(X) < 420.f && Z > -400.f && Z < 420.f; if (bNear) continue;
			const float Wood = Patchy(X, Z, 150.f, 5.f) * 0.7f + Patchy(X, Z, 47.f, 9.f) * 0.3f, Chance = Wood > 0.62f && (Z < -430.f || Z > 470.f || std::fabs(X) > 780.f) ? 0.5f : 0.02f; if (R() > Chance || HeightAt(X, Z) < 1.f) continue; Tree(R.One(EPiece::OakA, 2), X, Z, R(0.7f, 1.35f));
		}
		for (int I = 0; I < 900; ++I)      // hedges round the fields, in runs
		{
			const float X = R(-1100.f, 1100.f), Z = R(-460.f, 780.f), Yaw = R() < 0.5f ? 0.f : Turn / 4; if ((std::fabs(X) < 440.f && Z > -390.f && Z < 400.f) || HeightAt(X, Z) < 1.f || GroundMix(X, Z).Shingle > 0.2f) continue;
			for (int K = 0; K < 5; ++K) { const float A = X + std::sin(Yaw) * 17.6f * K, B = Z + std::cos(Yaw) * 17.6f * K; if ((std::fabs(A) < 420.f && B > -390.f && B < 390.f) || Blocked(A, B, 5.f) || HeightAt(A, B) < 1.f || !Free({A, B, 1.f, 9.f, Yaw})) break; Put(R.One(EPiece::HedgeA, 2), A, B, Yaw + R(-0.04f, 0.04f), R(0.95f, 1.1f), -0.1f); if (R() < 0.18f) Tree(R.One(EPiece::OakA, 2), A + 2.f, B, R(0.7f, 1.1f)); }
		}
		for (int I = 0; I < 26; ++I) { const float X = R(-1050.f, 1050.f), Z = R() < 0.5f ? R(430.f, 740.f) : R(-420.f, 250.f); if (std::fabs(X) < 700.f && Z < 420.f) continue; const float Yaw = R() * Turn; if (House(EPiece::HouseC, X, Z, Yaw)) { Built.pop_back(); Put(EPiece::Barn, X + std::cos(Yaw) * 15.f, Z - std::sin(Yaw) * 15.f, Yaw + 1.5f, 1.f, -0.15f); Put(EPiece::Rick, X - std::cos(Yaw) * 11.f, Z + std::sin(Yaw) * 11.f, 0.f); } }
		for (int F = 0; F < 5; ++F) for (int I = 0; I < 5; ++I) { const FSolid* Farm = nullptr; int N = 0; for (const FSolid& S : Solids()) if (S.Kind == ESolid::Farm && N++ == F) Farm = &S; if (Farm && I != 2) Lay(EPiece::Fence, Farm->X - std::sin(Farm->Yaw) * 13.f + std::cos(Farm->Yaw) * (I - 2) * 7.4f, Farm->Z - std::cos(Farm->Yaw) * 13.f - std::sin(Farm->Yaw) * (I - 2) * 7.4f, Farm->Yaw + Turn / 4, 1.f, -0.05f); }
	}

	// ---------------------------------------------------------------- what grows and what the reapers left
	void Growth()
	{
		FDice R(37);
		auto Sow = [&](int Count, float X0, float X1, float Z0, float Z1, float Thin)
		{
			for (int I = 0; I < Count; ++I)
			{
				const float X = R(X0, X1), Z = R(Z0, Z1); if (Thin > 0 && std::fabs(X) < 335.f && Z > -365.f && Z < 305.f) continue; const FGroundMix G = GroundMix(X, Z); const float Y = HeightAt(X, Z), Over = Y - std::max(RiverY, WaterTable(X, Z)), P = Patchy(X, Z, 11.f, 3.f), Q = Patchy(X, Z, 31.f, 13.f);
				if (Over > -0.35f && Over < 0.55f && P > 0.45f && G.Churn < 0.6f && G.Shingle < 0.6f && (Y < 0.7f || Over < 0.3f)) { if (R() < 0.7f) Lay(EPiece::Reeds, X, Z, R() * Turn, R(0.7f, 1.25f), -0.05f, false); continue; }
				if (Over < 0.02f || G.Burnt > 0.25f) continue;
				if (R() < G.Stubble * 0.95f) { if (G.Churn < 0.35f + 0.5f * R()) Lay(EPiece::Stubble, X, Z, R(-0.12f, 0.12f), R(0.9f, 1.15f)); continue; }
				if (G.Turf < 0.2f + 0.55f * R() || R() < G.Churn * 1.25f) continue;
				const float K = R(); const bool bTall = Q > 0.62f || Z < -350.f; const EPiece P2 = K < 0.05f && Q > 0.4f ? R.One(EPiece::FlowersA, 2) : bTall ? (K < 0.6f ? EPiece::MeadowC : EPiece::MeadowA) : P > 0.55f ? (K < 0.6f ? EPiece::MeadowA : EPiece::MeadowB) : K < 0.65f ? EPiece::Pasture : EPiece::MeadowB; Lay(P2, X, Z, R() * Turn, R(0.85f, 1.3f));
				if (K > 0.985f) Lay(EPiece::Docks, X + 0.4f, Z, R() * Turn, R(0.7f, 1.2f), -0.02f);
			}
		};
		Sow(330000, -330.f, 330.f, -360.f, 300.f, 0.f); Sow(90000, -520.f, 640.f, -520.f, 440.f, 1.f);
		for (int I = 0; I < 1500; ++I)      // hay still lying in rows
		{
			const float X = R(-420.f, 460.f), Z = R(-360.f, 270.f); if (GroundMix(X, Z).Stubble < 0.6f) continue; const float Yaw = R(-0.1f, 0.1f); for (int K = 0; K < 9; ++K) { const float A = X + std::cos(Yaw) * 2.35f * K, B = Z - std::sin(Yaw) * 2.35f * K; const FGroundMix G = GroundMix(A, B); if (G.Stubble < 0.5f || G.Churn > 0.5f) break; Lay(EPiece::Hay, A, B, Yaw + R(-0.1f, 0.1f), R(0.8f, 1.15f)); }
		}
	}

	// ---------------------------------------------------------------- stones
	void Stones()
	{
		FDice R(43);
		for (int I = 0; I < 70000; ++I) { const float X = R(-640.f, 640.f), Z = R(-340.f, 390.f), S = GroundMix(X, Z).Shingle; if (R() < S * (0.2f + 0.5f * Patchy(X, Z, 9.f, 3.f)) && X > -328.f) Lay(R.One(EPiece::PebblesA, 3), X, Z, R() * Turn, R(0.7f, 1.2f), R(-0.02f, 0.005f)); }
		// at the ford, under the river's banks and along the road they lie in drifts: one or two big ones, a skirt of smaller, and bare ground between
		for (int D = 0; D < 26000; ++D)
		{
			const float CX = D < 3000 ? FordX + R(-26.f, 26.f) : R(-420.f, 520.f), CZ = D < 3000 ? R(285.f, 380.f) : R() < 0.5f ? R(280.f, 385.f) : R(-340.f, 280.f); const FGroundMix M = GroundMix(CX, CZ); const float Soil = std::max(M.Shingle, 0.035f); if (R() > Soil || CX < -328.f) continue;
			const float Big = 0.1f + 0.36f * R() * R(), Long = R(0.8f, 4.f), A0 = R(-0.5f, 0.5f), F = R(); const int Count = 2 + int(24.f * F * F);
			for (int I = 0; I < Count; ++I)
			{
				const float A = R() * Turn, Far = I ? std::sqrt(-std::log(1.f - 0.97f * R())) : 0.f, U = std::cos(A) * Far * Long, V = std::sin(A) * Far * (0.5f + Long * 0.25f), X = CX + U * std::cos(A0) - V * std::sin(A0), Z = CZ + U * std::sin(A0) + V * std::cos(A0), S = I ? std::max(0.05f, Big * R(0.25f, 0.95f) / (1.f + Far * 0.35f)) : Big;
				if (Blocked(X, Z)) continue;
				FPlaced& N = Put(R.One(EPiece::CobbleA, 6), X, Z, R() * Turn, S, -S * R(-0.05f, 0.4f), true); N.Tip = R(-0.4f, 0.4f); N.Roll = R(-0.4f, 0.4f);
			}
		}
		for (int I = 0; I < 260; ++I) { const float X = R(-1100.f, 1100.f), Z = R(-780.f, -380.f), S = 0.5f + 2.6f * R() * R() * R(); if (Patchy(X, Z, 60.f, 21.f) > 0.6f) Lay(R.One(EPiece::RockA, 4), X, Z, R() * Turn, S, -S * 0.25f, false); }      // sarsens on the downs
		for (int I = 0; I < 46000; ++I) { const float X = R(-360.f, 400.f), Z = R(-380.f, 300.f); const FGroundMix G = GroundMix(X, Z); if (R() < std::max(G.Churn * G.Mud * 0.8f, G.Burnt) * (0.25f + 0.75f * Patchy(X, Z, 6.f, 23.f)) && HeightAt(X, Z) > WaterTable(X, Z) - 0.05f) Lay(R.One(EPiece::ClodsA, 2), X, Z, R() * Turn, R(0.75f, 1.3f), -0.01f); }
	}

	// ---------------------------------------------------------------- what the morning's fighting has left
	void Around(EPiece First, int Kinds, const FSolid& S, int Count, float Reach, float Small, float Big, float Up, FDice& R) { for (int I = 0; I < Count; ++I) { const float A = R() * Turn, D = std::max(S.HalfX, S.HalfZ) * R(0.7f, 1.05f) + Reach * R() * R(); Lay(R.One(First, Kinds), S.X + std::cos(A) * D, S.Z + std::sin(A) * D, R() * Turn, R(Small, Big), Up); } }
	void War()
	{
		FDice R(23);
		for (const FSolid& S : Solids())
		{
			if (S.Kind == ESolid::Farm || S.Kind == ESolid::Barn) { Around(EPiece::Charred, 1, S, 5, 6.f, 0.6f, 1.1f, -0.02f, R); Around(EPiece::Planks, 1, S, 3, 7.f, 0.6f, 1.f, -0.02f, R); Around(EPiece::ScreeA, 2, S, 4, 4.f, 0.4f, 0.8f, -0.08f, R); Around(EPiece::Crate, 1, S, 2, 7.f, 0.8f, 1.1f, 0.f, R); Around(EPiece::Barrel, 1, S, 2, 6.f, 0.9f, 1.f, 0.f, R); Around(EPiece::Docks, 1, S, 9, 6.f, 0.7f, 1.3f, -0.02f, R); }
			else if (S.Kind == ESolid::Wagon) { Around(EPiece::Crate, 1, S, 2, 4.f, 0.8f, 1.1f, 0.f, R); Around(EPiece::WheelBroken, 1, S, 1, 4.f, 1.f, 1.f, 0.f, R); Around(EPiece::Barrel, 1, S, 1, 4.f, 1.f, 1.f, 0.f, R); Around(EPiece::CloakDun, 1, S, 1, 5.f, 0.9f, 1.2f, 0.f, R); }
			else if (S.Kind == ESolid::Engine) { Around(EPiece::Coil, 1, S, 2, 4.f, 0.9f, 1.3f, 0.f, R); Around(EPiece::Shot, 1, S, 4, 5.f, 0.8f, 1.1f, -0.02f, R); Around(EPiece::Crate, 1, S, 2, 6.f, 0.8f, 1.2f, 0.f, R); }
			else if (S.Kind == ESolid::Rock || S.Kind == ESolid::Windmill) Around(EPiece::PebblesA, 3, S, 5, 4.f, 0.7f, 1.2f, -0.01f, R);
			else if (S.Kind == ESolid::Tree) { Around(EPiece::MeadowC, 1, S, 9, 1.6f, 0.6f, 1.f, 0.f, R); Around(EPiece::Docks, 1, S, 4, 2.f, 0.7f, 1.2f, 0.f, R); }
			else if (S.Kind == ESolid::Hedge) for (int I = 0; I < 26; ++I) { const float U = R(-1.8f, 1.8f), V = R(-9.5f, 9.5f), C = std::cos(S.Yaw), D = std::sin(S.Yaw); Lay(R() < 0.75f ? EPiece::MeadowC : R() < 0.5f ? EPiece::FlowersB : EPiece::Docks, S.X + U * C + V * D, S.Z - U * D + V * C, R() * Turn, R(0.7f, 1.15f)); }
			else if (S.Kind == ESolid::TownWall || S.Kind == ESolid::WallTower) for (int I = 0; I < 16; ++I) { const float U = S.HalfX + R(0.1f, 2.6f), V = R(-1.f, 1.f) * S.HalfZ, C = std::cos(S.Yaw), D = std::sin(S.Yaw); Lay(R() < 0.7f ? EPiece::MeadowC : R() < 0.6f ? EPiece::Docks : EPiece::PebblesA, S.X + U * C + V * D, S.Z - U * D + V * C, R() * Turn, R(0.7f, 1.2f)); }
		}
		// it lies in drifts, thickest where the lines met
		for (int I = 0; I < 13000; ++I)
		{
			const float X = R(-1.f, 1.f) * R(20.f, 260.f), Z = R(-335.f, 288.f), P = Patchy(X, Z, 21.f, 31.f); if (P < R(0.3f, 0.95f) || HeightAt(X, Z) < WaterTable(X, Z) - 0.25f || Blocked(X, Z)) continue; const float K = R(); const bool bBlack = R() < (X > 0.f ? 0.7f : 0.3f);
			if (K < 0.3f) Put(bBlack ? EPiece::ArrowsBlack : EPiece::ArrowsGreen, X, Z, (bBlack ? 0.f : 0.5f * Turn) + R(-0.3f, 0.3f), R(0.95f, 1.05f));      // each side's arrows fly towards the other
			else if (K < 0.46f) { FPlaced& N = Put(R() < 0.25f ? EPiece::ShieldSplit : R() < 0.5f ? EPiece::ShieldBlack : EPiece::ShieldGreen, X, Z, R() * Turn, 1.f, -0.015f, true); N.Tip = R(-0.4f, 0.4f); N.Roll = N.Tip * 0.6f; }
			else if (K < 0.62f) { FPlaced& N = Put(EPiece::Spear, X, Z, R() * Turn, 1.f, 0.f, true); if (R() < 0.35f) N.Tip = R(-1.3f, -0.9f); }      // some are driven into the ground
			else if (K < 0.72f) Put(EPiece::Helmet, X, Z, R() * Turn, 1.f, -0.015f, true);
			else if (K < 0.8f) { FPlaced& N = Put(EPiece::Sword, X, Z, R() * Turn, 1.f, 0.f, true); if (R() < 0.35f) { N.Tip = R(-0.35f, 0.35f); N.Roll = R(-0.35f, 0.35f); } else { N.Tip = Turn / 4; N.Up = 0.03f; } }
			else if (K < 0.94f) Put(R.One(EPiece::CloakBlack, 3), X, Z, R() * Turn, R(0.75f, 1.2f), 0.f, true); else if (K < 0.97f) Put(EPiece::Shot, X, Z, R() * Turn, R(0.8f, 1.15f), -0.05f, true); else Put(R() < 0.5f ? EPiece::Planks : EPiece::WheelBroken, X, Z, R() * Turn, R(0.5f, 1.f), 0.f, true);
		}
		for (int I = 0; I < 30; ++I) { const bool bBlack = I & 1; const float X = (bBlack ? -1.f : 1.f) * R(-70.f, 250.f), Z = R(-310.f, 270.f); if (Blocked(X, Z, 1.f)) continue; FPlaced& N = Put(bBlack ? EPiece::StandardBlack : EPiece::StandardGreen, X, Z, R() * Turn); N.Tip = R(-0.4f, 0.4f); N.Roll = R(-0.4f, 0.4f); }
	}
};
const FMaker& Made() { static const FMaker M = [] { FMaker N; N.Out.reserve(400000); N.Town(); N.Things(); N.Country(); N.Growth(); N.Stones(); N.War(); return N; }(); return M; }
}

const FPieceKind& PieceKind(EPiece Piece)
{
	static const FPieceKind All[int(EPiece::Count)] = {
		{"townwall", 0, 0, true}, {"walltower_a", 0, 0, true}, {"walltower_b", 0, 0, true}, {"gate", 0, 0, true}, {"postern", 0, 0, true}, {"keep", 0, 0, true}, {"sept", 0, 0, true}, {"windmill", 0, 0, true},
		{"house_a", 0, 0, true}, {"house_b", 0, 0, true}, {"house_c", 0, 0, true}, {"house_d", 0, 0, true}, {"house_e", 0, 0, true}, {"house_f", 0, 0, true}, {"house_burnt", 0, 0, true}, {"farm_burnt_a", 0, 0, true}, {"farm_burnt_b", 0, 0, true}, {"barn_burnt", 0, 0, true}, {"barn", 0, 0, true}, {"stall", 0, 0, true},
		{"tent_a", 0, 0, true}, {"tent_b", 0, 0, true}, {"tent_c", 0, 0, true}, {"standard_hightower", 0, 160, true}, {"oak_a", 0, 0, true}, {"oak_b", 0, 0, true}, {"willow", 0, 0, true}, {"hedge_a", 0, 0, true}, {"hedge_b", 0, 0, true}, {"rick", 0, 0, true}, {"fence", 0, 0, true},
		{"pier", 0, 0, true}, {"pier_broken", 0, 0, true}, {"span", 0, 0, true}, {"span_broken", 0, 0, true}, {"rubble_a", 0, 0, true}, {"rubble_b", 0, 0, true}, {"rock_a", 0, 0, true}, {"rock_b", 0, 0, true}, {"rock_c", 0, 0, true}, {"rock_d", 0, 0, true}, {"engine", 0, 0, true}, {"wagon", 0, 0, true}, {"stakes", 0, 0, true},
		{"meadow_a", 150, 30, true}, {"meadow_b", 130, 30, false}, {"meadow_c", 200, 35, true}, {"pasture", 80, 15, false}, {"flowers_a", 120, 25, false}, {"flowers_b", 120, 25, false}, {"stubble", 100, 0, false}, {"hay", 260, 0, true}, {"reeds", 210, 35, true}, {"docks", 150, 25, true},
		{"pebbles_a", 130, 0, true}, {"pebbles_b", 100, 0, true}, {"pebbles_c", 160, 0, true}, {"cobble_a", 200, 0, true}, {"cobble_b", 200, 0, true}, {"cobble_c", 200, 0, true}, {"cobble_d", 200, 0, true}, {"cobble_e", 200, 0, true}, {"cobble_f", 200, 0, true}, {"scree_a", 0, 0, true}, {"scree_b", 0, 0, true}, {"clods_a", 90, 0, true}, {"clods_b", 90, 0, true},
		{"arrows_black", 130, 0, true}, {"arrows_green", 130, 0, true}, {"shield_black", 160, 0, true}, {"shield_green", 160, 0, true}, {"shield_split", 160, 0, true}, {"spear", 160, 0, true}, {"helmet", 160, 0, true}, {"sword", 160, 0, true}, {"standard_black", 0, 120, true}, {"standard_green", 0, 120, true}, {"cloak_black", 200, 0, true}, {"cloak_green", 200, 0, true}, {"cloak_dun", 200, 0, true},
		{"planks", 0, 0, true}, {"charred", 0, 0, true}, {"wheel_broken", 260, 0, true}, {"coil", 120, 0, true}, {"shot", 260, 0, true}, {"crate", 0, 0, true}, {"barrel", 0, 0, true}};
	return All[int(Piece)];
}
const std::vector<FPlaced>& Layout() { return Made().Out; }
const std::vector<FBuilding>& Buildings() { return Made().Built; }
const std::vector<FFireSpot>& FireSpots() { return Made().Fires; }
}
