#include "StrandGround.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace Strand
{
namespace
{
constexpr float GridCell = 2.f, TableDrop = 0.95f;
constexpr int HX = int(FieldW / GridCell) + 1, HZ = int(FieldD / GridCell) + 1;

float Smooth(float A, float B, float V) { const float T = std::clamp((V - A) / (B - A), 0.f, 1.f); return T * T * (3.f - 2.f * T); }
float Mix(float A, float B, float T) { return A + (B - A) * T; }
float Hash(int I, int J)
{
	uint32_t H = uint32_t(I) * 0x9E3779B1u ^ (uint32_t(J) * 0x85EBCA77u + 0x27D4EB2Fu);
	H ^= H >> 15; H *= 0x2C1B3C6Du; H ^= H >> 12; H *= 0x297A2D39u; H ^= H >> 15; return float(H >> 8) / 16777216.f;
}
float Noise(float X, float Z)
{
	const float FX = std::floor(X), FZ = std::floor(Z); const int I = int(FX), J = int(FZ);
	const float U = X - FX, V = Z - FZ, A = U * U * U * (U * (U * 6.f - 15.f) + 10.f), B = V * V * V * (V * (V * 6.f - 15.f) + 10.f);
	return (Hash(I, J) * (1 - A) + Hash(I + 1, J) * A) * (1 - B) + (Hash(I, J + 1) * (1 - A) + Hash(I + 1, J + 1) * A) * B;
}
// turned a little at each octave, so that the grid behind the noise does not show. Runs from 0 to about 1
float Fbm(float X, float Z, int Octaves)
{
	float S = 0, A = 0.5f, Sum = 0;
	for (int K = 0; K < Octaves; ++K) { S += A * Noise(X, Z); Sum += A; const float T = X; X = X * 1.62f + Z * 1.18f + 17.1f; Z = Z * 1.62f - T * 1.18f + 9.7f; A *= 0.5f; }
	return std::clamp(0.5f + (S / Sum - 0.5f) * 1.5f, 0.f, 1.f);
}
float Ridge(float X, float Z, int Octaves) { return 1.f - std::fabs(Fbm(X, Z, Octaves) * 2.f - 1.f); }

// ---- the Mander: it comes out from under the town, and runs along the far side of the meadows
float RiverMid(float X) { const float Calm = 1.f - Smooth(330.f, 620.f, std::fabs(X)) ; return 331.f + (1.f - 0.7f * Calm) * (std::sin(X * 0.0061f + 0.6f) * 26.f + std::sin(X * 0.0143f + 2.f) * 9.f); }
float RiverHalf(float X) { return 30.f + 3.5f * std::sin(X * 0.019f + 1.f) - 3.f * (1.f - Smooth(10.f, 40.f, std::fabs(X - FordX))); }
// how far out from the water's edge, in metres; below 0 in the river
float FromRiver(float X, float Z) { return std::fabs(Z - RiverMid(X)) - RiverHalf(X) + (Noise(X * 0.09f, Z * 0.09f) - 0.5f) * 3.f; }
// the meadows before the river has cut them: they fall gently to it from the downs, and rise again beyond
float Plain(float Z) { return Z < 331.f ? 3.4f - Z * 0.0058f : 1.5f + (Z - 331.f) * 0.006f; }

// ---- creeks: two becks that cross the meadows to the river, with the ditches that feed them, drawn as bends to pass through and worn into meanders
struct FBend { float X, Z, Half, Depth; };      // Half: half the width of the bed
using FCreek = std::vector<FBend>;
struct FReach { FBend A, B; };
const std::vector<FReach>& Reaches()
{
	static const std::vector<FReach> All = []
	{
		const FCreek Drawn[] = {
			{{-318, -470, 1.2f, .3f}, {-262, -372, 2, .8f}, {-276, -262, 2.6f, 1.05f}, {-196, -160, 3, 1.15f}, {-232, -58, 3.2f, 1.2f}, {-150, 30, 3.4f, 1.25f}, {-92, 118, 3.6f, 1.25f}, {-150, 214, 4, 1.35f}, {-112, 318, 5, 1.8f}},      // Gull Beck
			{{-20, -118, 1, .3f}, {-52, -62, 1.8f, .8f}, {-98, -28, 2.2f, 1.f}, {-150, 20, 2.6f, 1.15f}},
			{{505, -400, 1.5f, .3f}, {420, -286, 2.4f, .9f}, {318, -236, 2.8f, 1.05f}, {214, -148, 3, 1.15f}, {252, -30, 3.2f, 1.15f}, {168, 58, 3.4f, 1.2f}, {212, 164, 3.8f, 1.25f}, {160, 318, 5, 1.8f}},      // Mill Beck
			{{74, -196, 1, .3f}, {128, -138, 1.8f, .8f}, {206, -122, 2.4f, 1.05f}},
			{{500, 90, 1.2f, .3f}, {390, 112, 2.2f, .9f}, {300, 118, 2.6f, 1.1f}, {208, 158, 3, 1.2f}},
			{{760, -480, 2, .4f}, {676, -250, 3.5f, 1.2f}, {742, 20, 4.5f, 1.3f}, {690, 190, 5, 1.4f}, {720, 330, 7, 2.f}}};
		std::vector<FReach> R;
		for (const FCreek& C : Drawn)
		{
			auto Mid4 = [](float P0, float P1, float P2, float P3, float T) { return 0.5f * (2 * P1 + (P2 - P0) * T + (2 * P0 - 5 * P1 + 4 * P2 - P3) * T * T + (3 * P1 - P0 - 3 * P2 + P3) * T * T * T); };
			FBend Last = C[0];
			for (int I = 0; I + 1 < int(C.size()); ++I) for (int K = 1; K <= 10; ++K)
			{
				const FBend &A = C[size_t(std::max(0, I - 1))], &B = C[size_t(I)], &D = C[size_t(I) + 1], &E = C[std::min(C.size() - 1, size_t(I) + 2)]; const float T = K / 10.f;
				const FBend N{Mid4(A.X, B.X, D.X, E.X, T), Mid4(A.Z, B.Z, D.Z, E.Z, T), Mix(B.Half, D.Half, T), Mix(B.Depth, D.Depth, T)}; R.push_back({Last, N}); Last = N;
			}
		}
		return R;
	}();
	return All;
}
float CreekCut(float X, float Z)
{
	// the bends are pushed about by noise, so that no two are alike and the banks slump
	const float WX = X + (Fbm(X * 0.013f, Z * 0.013f + 50.f, 3) - 0.5f) * 26.f, WZ = Z + (Fbm(X * 0.013f + 90.f, Z * 0.013f, 3) - 0.5f) * 26.f, Rough = (Noise(X * 0.14f, Z * 0.14f) - 0.5f) * 2.2f; float Cut = 0;
	for (const FReach& R : Reaches())
	{
		const float Far = std::max(R.A.Half, R.B.Half) + 10.f; if (WX < std::min(R.A.X, R.B.X) - Far || WX > std::max(R.A.X, R.B.X) + Far || WZ < std::min(R.A.Z, R.B.Z) - Far || WZ > std::max(R.A.Z, R.B.Z) + Far) continue;
		const float UX = R.B.X - R.A.X, UZ = R.B.Z - R.A.Z, T = std::clamp(((WX - R.A.X) * UX + (WZ - R.A.Z) * UZ) / std::max(0.01f, UX * UX + UZ * UZ), 0.f, 1.f);
		const float D = std::hypot(WX - R.A.X - UX * T, WZ - R.A.Z - UZ * T) + Rough, Half = Mix(R.A.Half, R.B.Half, T);
		Cut = std::max(Cut, (1.f - Smooth(Half - 0.8f, Half + 3.2f, D)) * Mix(R.A.Depth, R.B.Depth, T));      // a flat bed, a steep bank and a rounded lip
	}
	return Cut;
}

// ---- the cart road from the town's gate to the camp, with a branch to the broken bridge and one to the ford
float RoadZ(float X) { return std::sin(X * 0.0075f) * 13.f + std::sin(X * 0.021f + 0.4f) * 3.f * Smooth(0.f, 60.f, std::fabs(X)); }
float RoadAway(float X, float Z)
{
	float D = X > -345.f && X < 640.f ? std::fabs(Z - RoadZ(X)) : 1e3f;
	if (Z > -5.f && Z < 300.f) D = std::min(D, std::fabs(X - (Z > 90.f ? 0.f : 14.f * (1.f - Z / 90.f)) - 3.f * std::sin(Z * 0.05f)));
	if (Z > 130.f && Z < 420.f) D = std::min(D, std::fabs(X - FordX * Smooth(130.f, 235.f, Z)));
	return D;
}
// 1 on the road's bed, 0 beside it
float Road(float X, float Z) { return 1.f - Smooth(2.3f, 4.6f, RoadAway(X, Z) + (Noise(X * 0.25f, Z * 0.25f) - 0.5f) * 1.6f); }

// ---- strips of old ploughland, whose ridges still show under the grass. Which: 0 pasture, 1 stubble with hay still lying, 2 bare plough
struct FStrip { int Which; float Across, Edge; };
FStrip StripAt(float X, float Z)
{
	const float WX = X + (Fbm(X * 0.006f, Z * 0.006f, 2) - 0.5f) * 40.f, WZ = Z + (Fbm(X * 0.006f + 30.f, Z * 0.006f, 2) - 0.5f) * 40.f; const float A = (WX + 1200.f) / 118.f, B = (WZ + 800.f) / 86.f; const int I = int(std::floor(A)), J = int(std::floor(B));
	const float H = Hash(I, J + 90), U = A - I, V = B - J; const bool bLong = Hash(I, J + 190) < 0.5f;
	return {H < 0.5f ? 0 : H < 0.86f ? 1 : 2, bLong ? WZ : WX, std::min(std::min(U, 1.f - U) * 118.f, std::min(V, 1.f - V) * 86.f)};
}
// ---- where stones from the engines and dragon fire have struck
struct FCrater { float X, Z, R; };
const std::vector<FCrater>& Craters()
{
	static const std::vector<FCrater> All = []
	{
		std::vector<FCrater> C;
		for (int I = 0; I < 90 && C.size() < 40; ++I)
		{
			const FCrater N{(Hash(I, 11) + Hash(I, 12) - 1.f) * 330.f, -330.f + 640.f * Hash(I, 13), 2.4f + 4.2f * Hash(I, 14) * Hash(I, 15)};
			if (std::fabs(N.X) < 12.f || std::hypot(N.X - MoundX, N.Z - MoundZ) < 22.f || std::fabs(N.Z - RoadZ(N.X)) < 7.f || N.Z > 270.f || N.X < -300.f || N.X * 0.9f < -260.f) continue;
			bool bClear = true; for (const FCrater& O : C) bClear &= std::hypot(O.X - N.X, O.Z - N.Z) > (O.R + N.R) * 1.3f; if (bClear) C.push_back(N);
		}
		return C;
	}();
	return All;
}
float CraterShape(float X, float Z, float& Burnt)
{
	float H = 0;
	for (const FCrater& C : Craters())
	{
		const float DX = X - C.X, DZ = Z - C.Z, Reach = C.R * 2.6f; if (std::fabs(DX) > Reach || std::fabs(DZ) > Reach) continue;
		const float D = std::hypot(DX, DZ) / C.R * (0.86f + 0.28f * Noise(X * 0.5f, Z * 0.5f)); if (D > 2.6f) continue;
		H += -C.R * 0.21f * (1.f - Smooth(0.25f, 1.05f, D)) + C.R * 0.075f * Smooth(0.7f, 1.1f, D) * (1.f - Smooth(1.15f, 2.1f, D)); Burnt = std::max(Burnt, 1.f - Smooth(0.8f, 2.4f, D));
	}
	return H;
}

// ---- the ditch and bank before the greens' camp, open at the road
float Works(float X, float Z)
{
	if (X < 330.f || X > 390.f || Z < -330.f || Z > 262.f) return 0.f;
	const float D = X - WorksX(Z); if (std::fabs(D) > 14.f) return 0.f;
	const float Gap = std::fabs(std::fmod(Z + 1000.f, 74.f) - 37.f), Whole = Smooth(9.f, 14.f, Gap) * Smooth(9.f, 16.f, std::fabs(Z - RoadZ(X))) * Smooth(-330.f, -305.f, Z) * Smooth(262.f, 240.f, Z);
	return Whole * (1.15f * (1.f - Smooth(1.f, 5.5f, std::fabs(D - 4.5f))) - 0.95f * (1.f - Smooth(1.2f, 5.f, std::fabs(D + 4.5f))));
}
// ---- Windmill Rise, the swell where Lord Ormund's standard stands, and the castle's hill inside the town
float Rise(float X, float Z, float CX, float CZ, float Flat, float Foot, float High)
{
	const float DX = X - CX, DZ = Z - CZ, D0 = std::hypot(DX, DZ); if (D0 > Foot * 1.4f) return 0.f;
	return High * (1.f - Smooth(Flat, Foot, D0 * (0.92f + 0.22f * Fbm(DX * 0.022f + 5.f, DZ * 0.022f, 3))));
}
float Mound(float X, float Z) { return Rise(X, Z, MoundX, MoundZ, 12.f, 96.f, 9.2f); }
}
// where the camp's bank runs
float WorksX(float Z) { return 356.f + std::sin(Z * 0.013f + 1.f) * 12.f; }
namespace
{
const std::vector<float>& HeightGrid()
{
	static const std::vector<float> Grid = [] { std::vector<float> G(size_t(HX) * HZ); for (int J = 0; J < HZ; ++J) for (int I = 0; I < HX; ++I) G[size_t(J) * HX + I] = RawHeight(I * GridCell - HalfW, J * GridCell - HalfD); return G; }();
	return Grid;
}
}

// ---------------------------------------------------------------- the ground
float RawHeight(float X, float Z)
{
	float Burnt = 0; const float River = FromRiver(X, Z), InTown = Smooth(-326.f, -338.f, X) * Smooth(-650.f, -625.f, X) * Smooth(-278.f, -254.f, Z) * (Z < 331.f ? 1.f : 0.f);
	float H = Plain(Z) + ((Fbm(X * 0.011f, Z * 0.011f, 4) - 0.5f) * 2.2f + (Fbm(X * 0.05f, Z * 0.05f, 3) - 0.5f) * 0.5f) * (1.f - 0.7f * InTown) * Smooth(-2.f, 30.f, River);
	// ridge and furrow
	const FStrip S = StripAt(X, Z); const float Flat = std::max({InTown, Road(X, Z), Smooth(30.f, 6.f, River)}); H += std::sin(S.Across * 0.86f) * (S.Which ? 0.15f : 0.1f) * Smooth(1.5f, 7.f, S.Edge) * (1.f - Flat) * Smooth(-460.f, -380.f, Z);
	const float R = Road(X, Z), Beck = CreekCut(X, Z) * (1.f - InTown) * Smooth(0.f, 14.f, River); H -= Beck * (1.f - 0.62f * R);      // carts have worn each crossing down to a splash
	H -= 0.16f * R * (1.f - InTown); H += Works(X, Z) + Mound(X, Z) + Rise(X, Z, 300.f, -90.f, 14.f, 62.f, 3.2f) + Rise(X, Z, CastleX, CastleZ, 40.f, 96.f, 13.f) + CraterShape(X, Z, Burnt);
	// the downs: long, smooth backs behind the fight, and all round the edges of the field
	const float Edge = std::max(Smooth(-350.f, -700.f, Z + (Noise(X * 0.006f, 4.f) - 0.5f) * 90.f), Smooth(660.f, 1150.f, std::fabs(X)) * 0.8f * Smooth(60.f, 190.f, River)); if (Edge > 0.f) H += Edge * (9.f + 34.f * Fbm(X * 0.0034f, Z * 0.0046f + 4.f, 3));
	// the river: a shelving bed under steep, undercut banks, and one place where stones have made a ford
	if (River < 16.f)
	{
		const float Ford = 1.f - Smooth(10.f, 19.f, std::fabs(X - FordX) + (Noise(X * 0.1f, Z * 0.1f) - 0.5f) * 5.f), Deep = Mix(0.55f + 2.5f * Smooth(0.f, 17.f, -River), 0.2f + 0.3f * Smooth(0.f, 10.f, -River), Ford), Bank = Mix(Smooth(-1.5f, 3.2f, River), Smooth(-3.f, 16.f, River), Ford);
		H = Mix(RiverY - Deep + (Fbm(X * 0.08f, Z * 0.08f, 3) - 0.5f) * 0.35f * (1.f - 0.6f * Ford), H, Bank);
	}
	// the ramp that led up to the bridge, on both banks
	for (const float End : {BridgeZ0, BridgeZ1}) { const float Out = End == BridgeZ0 ? BridgeZ0 - Z : Z - BridgeZ1; if (Out > -3.f && Out < 66.f && std::fabs(X) < 22.f) { const float Up = std::max(0.f, (BridgeDeck - 0.35f) - Plain(Z)) * (1.f - Smooth(3.f, 62.f, Out)) * Smooth(-3.f, 0.f, Out); H = std::max(H, Plain(Z) - 0.2f + Up * (1.f - Smooth(3.8f, 14.f, std::fabs(X) + (Noise(X * 0.2f, Z * 0.2f) - 0.5f) * 1.5f))); } }
	return H;
}
float HeightAt(float X, float Z)
{
	const float U = std::clamp((X + HalfW) / GridCell, 0.f, HX - 1.001f), V = std::clamp((Z + HalfD) / GridCell, 0.f, HZ - 1.001f);
	const int I = int(U), J = int(V); const float A = U - I, B = V - J; const float* D = HeightGrid().data() + size_t(J) * HX + I;
	return (D[0] * (1 - A) + D[1] * A) * (1 - B) + (D[HX] * (1 - A) + D[HX + 1] * A) * B;
}
float DrawnHeight(float X, float Z)
{
	const FGroundMix G = GroundMix(X, Z);
	const float Clods = (Fbm(X * 0.9f, Z * 0.9f, 3) - 0.5f) * 0.17f * G.Churn, Tufts = (Fbm(X * 1.3f + 8.f, Z * 1.3f, 2) - 0.5f) * 0.14f * G.Turf, Swell = (Fbm(X * 0.35f, Z * 0.35f, 2) - 0.5f) * 0.09f;
	return HeightAt(X, Z) + std::clamp(Clods + Tufts + Swell, -0.12f, 0.12f);
}
FGroundMix GroundMix(float X, float Z)
{
	const float H = HeightAt(X, Z), E = 2.f, GX = (HeightAt(X + E, Z) - HeightAt(X - E, Z)) / (2 * E), GZ = (HeightAt(X, Z + E) - HeightAt(X, Z - E)) / (2 * E), Steep = std::hypot(GX, GZ), N = Fbm(X * 0.045f, Z * 0.045f, 3), F = Fbm(X * 0.3f, Z * 0.3f, 2), River = FromRiver(X, Z), R = Road(X, Z), Over = H - WaterTable(X, Z);
	FGroundMix G{}; CraterShape(X, Z, G.Burnt); const FStrip S = StripAt(X, Z); const bool bTown = X < -331.f && X > -640.f && Z > WallZ0 && Z < 320.f && River > 0.f; const float Farm = Smooth(2.f, 8.f, S.Edge) * Smooth(-430.f, -380.f, Z) * Smooth(18.f, 30.f, River) * (bTown ? 0.f : 1.f) * (1.f - Smooth(3.f, 6.f, Mound(X, Z)));
	// two armies have crossed the middle of the field all morning
	G.Churn = std::max({Smooth(300.f, 120.f, std::fabs(X)) * Smooth(-370.f, -270.f, Z) * Smooth(4.f, 26.f, River) * (Z < 331.f ? 1.f : 0.f) * Smooth(0.42f, 0.62f, N), G.Burnt, R * 0.8f, Smooth(-296.f, -326.f, X) * Smooth(46.f, 14.f, std::fabs(Z)) * (X > -345.f ? 1.f : 0.f)});
	G.Shingle = std::max({Smooth(0.35f, -0.1f, H - RiverY) * Smooth(12.f, 4.f, River), R * Smooth(0.45f, 0.62f, F * 0.6f + N * 0.4f) * 0.75f, bTown ? 0.85f * (1.f - Smooth(1.5f, 4.f, Rise(X, Z, CastleX, CastleZ, 40.f, 96.f, 13.f))) : 0.f, Smooth(26.f, 14.f, std::fabs(X - FordX)) * Smooth(14.f, 5.f, River)});
	G.Mud = std::max({G.Churn * Smooth(0.2f, 0.75f, G.Churn), R * 0.85f, Smooth(0.35f, 0.05f, Over) * 0.9f, Smooth(0.55f, 0.85f, Steep) * Smooth(-360.f, -330.f, Z), S.Which == 2 ? Farm : 0.f}) * (1.f - G.Shingle);
	G.Stubble = (S.Which == 1 ? Farm : 0.f) * (1.f - G.Mud) * (1.f - G.Shingle) * (1.f - 0.5f * G.Churn);
	G.Turf = (1.f - G.Mud) * (1.f - G.Shingle) * (1.f - G.Stubble) * (1.f - 0.55f * G.Churn) * Smooth(0.18f, 0.32f, F * 0.5f + N * 0.5f + 0.12f * Smooth(-300.f, -420.f, Z)); return G;
}

// ---------------------------------------------------------------- the water
float TideAt(float) { return RiverY; }
float ShoreZ(float) { return 294.f; }
float GroundWet(float X, float Z, float Tide)
{
	const float Over = HeightAt(X, Z) - WaterAt(X, Z, Tide); if (Over <= 0.f) return 1.f;
	return std::max(1.f - Smooth(0.f, 1.3f, Over + (Fbm(X * 0.06f, Z * 0.06f, 2) - 0.5f) * 0.7f), 0.35f);      // it has rained all night
}
float WaterTable(float X, float Z) { const float Land = Plain(Z) - TableDrop + (Noise(X * 0.006f, Z * 0.006f) - 0.5f) * 0.25f; return RiverY + std::max(0.f, Land - RiverY) * Smooth(2.f, 60.f, FromRiver(X, Z)) - 40.f * Smooth(-400.f, -470.f, Z); }      // no springs up on the downs
float WaterAt(float X, float Z, float Tide) { return FromRiver(X, Z) < 4.f ? Tide : WaterTable(X, Z); }

// ---------------------------------------------------------------- what stands in the way
bool PierExists(int K) { const float Z = K * BridgeStep; return Z >= BridgeZ0 && Z <= BridgeZ1; }
bool PierPush(float& X, float& Z, float Radius)
{
	const bool bSolid = Clear(X, Z, Radius); if (X > 7.f || X < -7.f) return bSolid;
	const int K = int(std::lround(Z / BridgeStep)); if (!PierExists(K)) return bSolid;
	const float DZ = Z - K * BridgeStep, OX = 5.4f + Radius - std::fabs(X), OZ = 3.2f + Radius - std::fabs(DZ);
	if (OX <= 0 || OZ <= 0) return bSolid;
	if (OX < OZ) X += X < 0 ? -OX : OX; else Z += DZ < 0 ? -OZ : OZ;
	return true;
}
const std::vector<FSolid>& Solids()
{
	static const std::vector<FSolid> All = []
	{
		std::vector<FSolid> S; using K = ESolid;
		S.push_back({K::Windmill, MoundX, MoundZ, 3.6f, 3.6f, 0.5f, 1.f});
		// the town wall, from its corner to the river: 24 m lengths between towers, the great gate and the postern
		for (int I = 0; I < 23; ++I) { const float Z = WallZ0 + 12.f + I * 24.f; const bool bGate = std::fabs(Z - GateZ) < 12.f, bPostern = std::fabs(Z - PosternZ) < 12.f; S.push_back({bGate ? K::Gate : bPostern ? K::Postern : K::TownWall, WallX, Z, bGate ? 4.6f : 1.5f, 12.05f, 0.f, 1.f}); }
		for (int I = 0; I <= 23; I += 1) { const float Z = WallZ0 + I * 24.f; if (I % 3 == 0 || I == 23) S.push_back({K::WallTower, WallX + 1.f, Z, 3.7f, 3.7f, 0.f, Hash(I, 61)}); }
		for (int I = 0; I < 12; ++I) S.push_back({K::TownWall, WallX - 12.f - I * 24.f, WallZ0, 1.5f, 12.05f, 1.5708f, 1.f});
		// farmsteads, burnt this morning
		const float Farms[5][3] = {{112, -188, 0.3f}, {-142, 92, 1.9f}, {146, 196, 2.7f}, {-236, -118, 0.9f}, {262, 40, 1.2f}};
		for (int I = 0; I < 5; ++I) { const float C = std::cos(Farms[I][2]), D = std::sin(Farms[I][2]); S.push_back({K::Farm, Farms[I][0], Farms[I][1], 3.3f, 5.7f, Farms[I][2], float(I)}); S.push_back({K::Barn, Farms[I][0] + C * 14.f + D * 3.f, Farms[I][1] - D * 14.f + C * 3.f, 3.3f, 6.6f, Farms[I][2] + 1.45f, float(I)}); }
		// hedges between the strips. They run mostly the way the armies march, so that men pass along them
		const float Hedges[14][3] = {{-96, -86, 1.62f}, {-52, -92, 1.5f}, {64, -96, 1.66f}, {108, -90, 1.5f}, {88, 52, 1.5f}, {132, 58, 1.68f}, {-88, 62, 1.62f}, {-190, 150, 1.5f}, {-60, 168, 1.6f}, {96, 142, 1.52f}, {-196, -262, 1.5f}, {186, -262, 1.62f}, {60, -318, 1.55f}, {-150, -330, 1.6f}};
		for (const auto& H : Hedges) S.push_back({K::Hedge, H[0], H[1], 0.8f, 9.f, H[2], 1.f});
		for (int I = 0; I < 14; ++I) { const float X = (Hash(I, 51) - 0.5f) * 560.f, Z = -320.f + 560.f * Hash(I, 52); if (std::fabs(X) < 26.f || std::fabs(Z - RoadZ(X)) < 9.f || std::hypot(X - MoundX, Z - MoundZ) < 20.f) continue; S.push_back({K::Rick, X, Z, 1.9f, 1.9f, Hash(I, 53) * 6.28f, 1.f}); }
		// a few great trees left standing in the pasture
		for (int I = 0; I < 16; ++I) { const float X = (Hash(I, 71) - 0.5f) * 600.f, Z = -335.f + 600.f * Hash(I, 72); if (std::fabs(X) < 34.f || std::fabs(Z - RoadZ(X)) < 8.f || std::hypot(X - MoundX, Z - MoundZ) < 34.f || X < -300.f) continue; S.push_back({K::Tree, X, Z, 0.75f, 0.75f, Hash(I, 73) * 6.28f, 0.85f + 0.35f * Hash(I, 74)}); }
		for (int I = 0; I < 7; ++I) { const float CX = (Hash(I, 21) - 0.5f) * 520.f, CZ = -300.f + 540.f * Hash(I, 22), R = 0.8f + 0.9f * Hash(I, 26); if (std::fabs(CX) > 22.f && std::fabs(CZ - RoadZ(CX)) > 8.f) S.push_back({K::Rock, CX, CZ, R, R * 0.8f, Hash(I, 27) * 6.28f, R}); }
		// the greens' camp: engines and stakes along the bank, wagons and tents behind it
		for (int I = 0; I < 4; ++I) S.push_back({K::Engine, 382.f + 8.f * Hash(I, 32), -235.f + I * 138.f, 2.2f, 3.6f, -1.5708f + (Hash(I, 34) - 0.5f) * 0.3f, 1.f});
		for (int I = 0; I < 17; ++I) { const float Z = -340.f + I * 37.f, Gap = std::fabs(std::fmod(Z + 1000.f, 74.f) - 37.f); if (Gap > 16.f && Z > -320.f && Z < 250.f && std::fabs(Z) > 14.f) S.push_back({K::Stakes, WorksX(Z) + 2.f, Z, 0.9f, 8.f, 0.f, 1.f}); }
		for (int Row = 0; Row < 6; ++Row) for (int I = 0; I < 15; ++I) { const float X = 424.f + Row * 27.f + 7.f * Hash(I, 81 + Row), Z = -300.f + I * 38.f + 9.f * Hash(I, 91 + Row); if (std::fabs(Z - RoadZ(X)) < 13.f || Z > 262.f || CreekCut(X, Z) > 0.05f) continue; const bool bCart = Hash(I, 101 + Row) < 0.16f; S.push_back({bCart ? K::Wagon : K::Tent, X, Z, bCart ? 1.1f : 2.6f, bCart ? 2.1f : 2.6f, Hash(I, 111 + Row) * 6.28f, float(int(Hash(I, 121 + Row) * 3.f))}); }
		S.push_back({K::Standard, 300.f, -90.f, 0.6f, 0.6f, -1.5708f, 1.f});
		for (int I = 0; I < 10; ++I) { const float X = (Hash(I, 41) - 0.5f) * 460.f, Z = RoadZ(X) + (Hash(I, 42) < 0.5f ? -1.f : 1.f) * (5.f + 14.f * Hash(I, 44)); if (std::fabs(X) > 24.f) S.push_back({K::Wagon, X, Z, 1.1f, 2.1f, Hash(I, 43) * 6.28f, 1.f}); }
		// nothing may stand in a beck
		S.erase(std::remove_if(S.begin(), S.end(), [](const FSolid& O) { return (O.Kind == K::Rick || O.Kind == K::Tree || O.Kind == K::Hedge || O.Kind == K::Wagon) && CreekCut(O.X, O.Z) > 0.1f; }), S.end());
		return S;
	}();
	return All;
}
bool Clear(float& X, float& Z, float Radius)
{
	constexpr float Cell = 12.f; constexpr int NX = int(FieldW / Cell), NZ = int(FieldD / Cell);
	static const std::vector<std::vector<int>> Cells = []
	{
		std::vector<std::vector<int>> C(size_t(NX) * NZ); const std::vector<FSolid>& S = Solids();
		for (int N = 0; N < int(S.size()); ++N) { const float R = std::hypot(S[N].HalfX, S[N].HalfZ) + 1.5f; for (int J = std::max(0, int((S[N].Z - R + HalfD) / Cell)); J <= std::min(NZ - 1, int((S[N].Z + R + HalfD) / Cell)); ++J) for (int I = std::max(0, int((S[N].X - R + HalfW) / Cell)); I <= std::min(NX - 1, int((S[N].X + R + HalfW) / Cell)); ++I) C[size_t(J) * NX + I].push_back(N); }
		return C;
	}();
	const int I = int((X + HalfW) / Cell), J = int((Z + HalfD) / Cell); if (I < 0 || J < 0 || I >= NX || J >= NZ) return false;
	bool bMoved = false;
	for (const int N : Cells[size_t(J) * NX + I])
	{
		const FSolid& S = Solids()[N]; const float C = std::cos(S.Yaw), D = std::sin(S.Yaw), DX = X - S.X, DZ = Z - S.Z; float U = DX * C - DZ * D, V = DX * D + DZ * C;      // into the box's own frame
		const float OU = S.HalfX + Radius - std::fabs(U), OV = S.HalfZ + Radius - std::fabs(V); if (OU <= 0 || OV <= 0) continue;
		if (OU < OV) U += U < 0 ? -OU : OU; else V += V < 0 ? -OV : OV;
		X = S.X + U * C + V * D; Z = S.Z - U * D + V * C; bMoved = true;
	}
	return bMoved;
}
}
