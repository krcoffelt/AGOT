#include "StrandGround.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace Strand
{
namespace
{
constexpr float Slope = 0.0075f, Mid = 2.2f, GridCell = 2.f, TableDrop = 0.95f;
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
float Plain(float Z) { return Mid - Z * Slope; }

// ---- creeks: two rivers of the flats with the streams that feed them, drawn as bends to pass through and worn into meanders
struct FBend { float X, Z, Half, Depth; };      // Half: half the width of the bed
using FCreek = std::vector<FBend>;
struct FReach { FBend A, B; };
const std::vector<FReach>& Reaches()
{
	static const std::vector<FReach> All = []
	{
		const FCreek Drawn[] = {
			{{-560, -345, 2, .3f}, {-430, -262, 4, 1}, {-300, -232, 5, 1.2f}, {-196, -160, 6, 1.3f}, {-232, -58, 6.5f, 1.35f}, {-150, 20, 7, 1.4f}, {-92, 118, 8, 1.4f}, {-168, 214, 10, 1.6f}, {-120, 330, 15, 2}, {-180, 470, 24, 2.6f}, {-150, 640, 36, 3}},      // the Gull
			{{-420, -70, 1.5f, .3f}, {-352, -20, 3, .9f}, {-262, -8, 3.5f, 1.1f}, {-205, -20, 4, 1.3f}},
			{{-505, 60, 2, .3f}, {-400, 128, 4, 1.f}, {-318, 226, 5, 1.2f}, {-228, 262, 6, 1.5f}, {-150, 290, 7, 1.7f}},
			{{-20, -128, 1.2f, .3f}, {-52, -62, 2.5f, .85f}, {-98, -28, 3, 1.1f}, {-140, 8, 3.5f, 1.3f}},
			{{505, -330, 2, .3f}, {420, -236, 4, 1}, {286, -206, 5, 1.2f}, {214, -128, 5.5f, 1.3f}, {252, -30, 6, 1.3f}, {168, 58, 7, 1.4f}, {212, 164, 8, 1.4f}, {146, 262, 10, 1.7f}, {228, 372, 16, 2.1f}, {190, 500, 26, 2.7f}, {240, 640, 36, 3}},      // the Merrow
			{{74, -196, 1.2f, .3f}, {128, -138, 2.5f, .85f}, {196, -112, 3.5f, 1.2f}},
			{{470, 20, 1.5f, .3f}, {390, 82, 3.5f, 1}, {300, 108, 4, 1.2f}, {214, 148, 5, 1.4f}},
			{{44, 60, 1.2f, .3f}, {66, 132, 2.5f, .8f}, {40, 180, 3, 1.f}, {92, 236, 4, 1.2f}, {150, 268, 5, 1.6f}},
			{{-760, -300, 3, .4f}, {-690, -120, 6, 1.2f}, {-748, 60, 8, 1.4f}, {-640, 240, 12, 1.7f}, {-700, 460, 20, 2.4f}, {-660, 640, 30, 3}}, {{770, -310, 3, .4f}, {676, -150, 5, 1.2f}, {742, 20, 7, 1.4f}, {630, 190, 10, 1.7f}, {684, 420, 18, 2.3f}, {650, 640, 30, 3}}};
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
	const float WX = X + (Fbm(X * 0.013f, Z * 0.013f + 50.f, 3) - 0.5f) * 44.f, WZ = Z + (Fbm(X * 0.013f + 90.f, Z * 0.013f, 3) - 0.5f) * 44.f, Rough = (Noise(X * 0.14f, Z * 0.14f) - 0.5f) * 3.4f; float Cut = 0;
	for (const FReach& R : Reaches())
	{
		const float Far = std::max(R.A.Half, R.B.Half) + 10.f; if (WX < std::min(R.A.X, R.B.X) - Far || WX > std::max(R.A.X, R.B.X) + Far || WZ < std::min(R.A.Z, R.B.Z) - Far || WZ > std::max(R.A.Z, R.B.Z) + Far) continue;
		const float UX = R.B.X - R.A.X, UZ = R.B.Z - R.A.Z, T = std::clamp(((WX - R.A.X) * UX + (WZ - R.A.Z) * UZ) / std::max(0.01f, UX * UX + UZ * UZ), 0.f, 1.f);
		const float D = std::hypot(WX - R.A.X - UX * T, WZ - R.A.Z - UZ * T) + Rough, Half = Mix(R.A.Half, R.B.Half, T);
		Cut = std::max(Cut, (1.f - Smooth(Half - 1.f, Half + 5.f, D)) * Mix(R.A.Depth, R.B.Depth, T));      // a flat bed, a steep bank and a rounded lip
	}
	return Cut;
}
// little runnels that drain the marsh and the flats into the creeks
float Runnel(float X, float Z) { const float WX = X + (Fbm(X * 0.02f, Z * 0.02f, 2) - 0.5f) * 60.f, WZ = Z + (Fbm(X * 0.02f + 40.f, Z * 0.02f, 2) - 0.5f) * 60.f; return Smooth(0.9f, 0.985f, Ridge(WX * 0.011f + 5.f, WZ * 0.008f, 2)); }

// ---- the causeway: an old raised road along the strand, broken where the sea has been through it
float CausewayZ(float X) { return 96.f + std::sin(X * 0.006f + 0.7f) * 14.f; }
float Causeway(float X, float Z)
{
	const float D = std::fabs(Z - CausewayZ(X)); if (D > 14.f) return 0.f;
	const float Whole = Smooth(0.36f, 0.5f, Noise(X * 0.021f + 3.f, 7.5f)) * Smooth(640.f, 520.f, std::fabs(X));
	return (1.f - Smooth(3.2f, 9.5f, D + (Noise(X * 0.3f, Z * 0.3f) - 0.5f) * 2.f)) * Whole * (1.15f + 0.35f * Noise(X * 0.06f, 1.f));
}

// ---- where stones from the engines and dragon fire have struck
struct FCrater { float X, Z, R; };
const std::vector<FCrater>& Craters()
{
	static const std::vector<FCrater> All = []
	{
		std::vector<FCrater> C;
		for (int I = 0; I < 90 && C.size() < 58; ++I)
		{
			const FCrater N{(Hash(I, 11) + Hash(I, 12) - 1.f) * 330.f, -330.f + 640.f * Hash(I, 13), 2.4f + 4.2f * Hash(I, 14) * Hash(I, 15)};
			if (std::fabs(N.X) < 12.f || std::hypot(N.X - MoundX, N.Z - MoundZ) < 22.f || std::fabs(N.Z - CausewayZ(N.X)) < 9.f) continue;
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

// ---- each army's ditch and bank, behind its first lines
float Works(float X, float Z)
{
	const float Side = std::fabs(X), Line = 356.f + std::sin(Z * 0.013f + (X > 0 ? 1.f : 4.f)) * 16.f, D = Side - Line; if (std::fabs(D) > 14.f || Z < -360.f || Z > 300.f) return 0.f;
	const float Gap = std::fabs(std::fmod(Z + 1000.f, 74.f) - 37.f), Whole = Smooth(9.f, 14.f, Gap) * Smooth(-360.f, -335.f, Z) * Smooth(300.f, 275.f, Z);
	return Whole * (1.15f * (1.f - Smooth(1.f, 5.5f, std::fabs(D - 4.5f))) - 0.95f * (1.f - Smooth(1.2f, 5.f, std::fabs(D + 4.5f))));
}

// ---- Bell Mound: a flat top, a ring ditch cut by two ways up, and a side the sea has eaten
float Mound(float X, float Z)
{
	const float DX = X - MoundX, DZ = Z - MoundZ, D0 = std::hypot(DX, DZ); if (D0 > 130.f) return 0.f;
	const float A = std::atan2(DZ, DX), D = D0 * (0.93f + 0.2f * Fbm(DX * 0.022f + 5.f, DZ * 0.022f, 3)) * (1.f + 0.13f * std::max(0.f, std::sin(A)));
	const float Way = Smooth(0.16f, 0.3f, std::fabs(std::sin(A + 0.12f)));      // level ground due east and due west
	float H = 9.2f * (1.f - Smooth(13.f, 92.f, D)) + 0.9f * (1.f - Smooth(17.f, 30.f, D));
	H += Way * (0.75f * (1.f - Smooth(1.f, 5.5f, std::fabs(D - 50.f))) - 1.05f * (1.f - Smooth(1.f, 5.5f, std::fabs(D - 59.f))));
	return H;
}
float Marsh(float X, float Z)
{
	const float Away = Smooth(70.f, 125.f, std::hypot(X - MoundX, Z - MoundZ)), Belt = Smooth(-95.f, -215.f, Z + (Fbm(X * 0.008f, 2.f, 2) - 0.5f) * 130.f);
	return Belt * Away * Smooth(14.f, 34.f, std::fabs(X)) * Smooth(-475.f, -405.f, Z);
}
const std::vector<float>& HeightGrid()
{
	static const std::vector<float> Grid = [] { std::vector<float> G(size_t(HX) * HZ); for (int J = 0; J < HZ; ++J) for (int I = 0; I < HX; ++I) G[size_t(J) * HX + I] = RawHeight(I * GridCell - HalfW, J * GridCell - HalfD); return G; }();
	return Grid;
}
}

// ---------------------------------------------------------------- the ground
float RawHeight(float X, float Z)
{
	const float Out = std::fabs(X); float Burnt = 0;
	float H = Plain(Z) + (Fbm(X * 0.012f, Z * 0.012f, 4) - 0.5f) * 1.7f + (Fbm(X * 0.06f, Z * 0.06f, 3) - 0.5f) * 0.55f;
	// sand bars lie along the shore, with rips between them
	const float Bars = Smooth(20.f, 150.f, Z) * Smooth(560.f, 430.f, Z), Wave = std::sin(Z * 0.092f + (Fbm(X * 0.007f, Z * 0.004f, 2) - 0.5f) * 13.f); H += Bars * (Wave > 0 ? std::pow(Wave, 0.7f) : Wave * 0.75f) * 0.5f * Smooth(0.3f, 0.62f, Fbm(X * 0.011f + 9.f, Z * 0.02f, 2));
	// marsh: flat-topped turf islands with small cliffs between them
	const float M = Marsh(X, Z); if (M > 0.f) H += M * (0.95f * Smooth(0.44f, 0.56f, Fbm(X * 0.021f + 31.f, Z * 0.026f, 4)) - 0.25f);
	H -= Runnel(X, Z) * 0.5f * Smooth(-420.f, -330.f, Z) * Smooth(420.f, 200.f, Z);
	H += Causeway(X, Z); H -= CreekCut(X, Z) * (1.f - 0.4f * Smooth(0.4f, 1.f, Causeway(X, Z)));
	H += Works(X, Z) + Mound(X, Z) + CraterShape(X, Z, Burnt);
	// dunes: long backs with sharp crests, higher inland
	const float Dune = Smooth(-375.f, -560.f, Z + (Noise(X * 0.01f, 4.f) - 0.5f) * 70.f); if (Dune > 0.f) H += Dune * (3.f + 15.f * std::pow(Ridge(X * 0.0085f + Z * 0.002f, Z * 0.0145f, 3), 2.f) + 17.f * Smooth(-520.f, -780.f, Z) * Fbm(X * 0.005f, Z * 0.006f + 4.f, 3));
	// the headlands: rock that stands in broken steps above the strand
	const float Land = Out + (Fbm(X * 0.0045f, Z * 0.0045f + 40.f, 4) - 0.5f) * 260.f + (Fbm(X * 0.03f, Z * 0.03f, 3) - 0.5f) * 46.f, Low = Smooth(560.f, 260.f, Z + (Noise(X * 0.01f, Z * 0.01f) - 0.5f) * 90.f);
	if (Land > 880.f) { const float V = Fbm(X * 0.007f + 20.f, Z * 0.007f, 3); H += Low * (Smooth(900.f, 926.f + 40.f * V, Land) * Mix(9.f, 24.f, V) + Smooth(960.f + 60.f * V, 990.f + 60.f * V, Land) * Mix(20.f, 8.f, V) + Smooth(1040.f, 1160.f, Land) * 26.f * (0.5f + V) + (Fbm(X * 0.02f, Z * 0.02f, 4) - 0.5f) * 9.f * Smooth(890.f, 960.f, Land)); }
	return H - Smooth(540.f, 780.f, Z) * 9.f;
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
	const float H = HeightAt(X, Z), E = 2.f, GX = (HeightAt(X + E, Z) - HeightAt(X - E, Z)) / (2 * E), GZ = (HeightAt(X, Z + E) - HeightAt(X, Z - E)) / (2 * E), Steep = std::hypot(GX, GZ), Rise = H - Plain(Z), N = Fbm(X * 0.045f, Z * 0.045f, 3), F = Fbm(X * 0.3f, Z * 0.3f, 2);
	FGroundMix G{}; float Burnt = 0; CraterShape(X, Z, Burnt);
	G.Rock = Smooth(0.75f, 1.15f, Steep + (F - 0.5f) * 0.4f) * Smooth(780.f, 860.f, std::fabs(X));
	const float High = std::max(Smooth(-430.f, -500.f, Z + (N - 0.5f) * 90.f), Smooth(900.f, 960.f, std::fabs(X)) * Smooth(420.f, 320.f, Z)), Top = std::max(Marsh(X, Z) * Smooth(0.1f, 0.45f, Rise + (F - 0.5f) * 0.4f), Smooth(3.f, 5.5f, Mound(X, Z) + (N - 0.5f) * 3.f));
	G.Turf = std::max(High * Smooth(0.3f, 0.5f, N * 0.6f + F * 0.4f), Top) * (1.f - Smooth(0.5f, 0.85f, Steep)) * (1.f - Burnt);
	// two armies have crossed the middle of the field all morning
	G.Churn = std::max(Smooth(340.f, 150.f, std::fabs(X)) * Smooth(-400.f, -300.f, Z) * Smooth(430.f, 330.f, Z) * Smooth(0.3f, 0.52f, N), Burnt); G.Burnt = Burnt; G.Turf *= 1.f - 0.65f * G.Churn;
	G.Mud = std::max({G.Churn, Smooth(-0.15f, -0.7f, Rise) * Smooth(450.f, 250.f, Z), Smooth(0.25f, 0.45f, Steep) * Smooth(-420.f, -380.f, Z) * Smooth(300.f, 200.f, Z)}) * (1.f - G.Rock);
	G.Shingle = std::max(Smooth(0.45f, 1.1f, Causeway(X, Z)), Smooth(0.56f, 0.68f, Fbm(X * 0.02f + 70.f, Z * 0.035f, 3)) * Smooth(60.f, 160.f, Z)) * (1.f - G.Turf) * (1.f - G.Rock) * (1.f - 0.6f * G.Churn);
	return G;
}

// ---------------------------------------------------------------- the water
float TideAt(float Time) { return TideLow + (TideHigh - TideLow) * Smooth(TideStart, TideFull, Time); }
float ShoreZ(float Tide) { return (Mid - Tide + 0.45f) / Slope; }
float GroundWet(float X, float Z, float Tide)
{
	const float Over = HeightAt(X, Z) - WaterAt(X, Z, Tide); if (Over <= 0.f) return 1.f;
	return 1.f - Smooth(0.f, 1.5f, Over + (Fbm(X * 0.06f, Z * 0.06f, 2) - 0.5f) * 0.7f);
}
float WaterTable(float X, float Z) { return Plain(Z) - TableDrop + (Noise(X * 0.006f, Z * 0.006f) - 0.5f) * 0.25f - Smooth(500.f, 640.f, Z) * 3.f; }
float WaterAt(float X, float Z, float Tide) { return std::max(Tide, WaterTable(X, Z)); }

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
		S.push_back({K::Tower, MoundX, MoundZ, 4.6f, 4.6f, 0.35f, 1.f});
		S.push_back({K::Wall, MoundX - 15.f, MoundZ + 9.f, 5.5f, 0.8f, 1.1f, 1.f}); S.push_back({K::Wall, MoundX + 5.f, MoundZ - 17.f, 6.f, 0.8f, 0.2f, 1.f});
		const float Wrecks[7][3] = {{52, 218, 0.5f}, {-48, 262, 2.2f}, {118, 300, 1.2f}, {-150, 330, 0.1f}, {330, 240, 2.6f}, {-420, 290, 1.f}, {560, 330, 0.7f}};
		for (int I = 0; I < 7; ++I) S.push_back({I % 2 ? K::WreckRibs : K::WreckLong, Wrecks[I][0], Wrecks[I][1], 2.6f, I % 2 ? 5.f : 9.f, Wrecks[I][2], 1.f});
		// rocks in knots along the lower strand, where the bars break round them
		for (int I = 0; I < 9; ++I)
		{
			const float CX = (Hash(I, 21) - 0.5f) * 1100.f, CZ = 150.f + 330.f * Hash(I, 22); if (std::fabs(CX) < 22.f) continue;
			for (int J = 0; J < 5; ++J) { const float A = Hash(I * 7 + J, 23) * 6.28f, D = J ? 4.f + 9.f * Hash(I * 7 + J, 24) : 0.f, R = J ? 0.8f + 1.4f * Hash(I * 7 + J, 25) : 2.4f + 1.6f * Hash(I, 26); S.push_back({K::Rock, CX + std::cos(A) * D, CZ + std::sin(A) * D * 0.7f, R, R * 0.8f, Hash(I * 7 + J, 27) * 6.28f, R}); }
		}
		for (int Side = -1; Side <= 1; Side += 2)
		{
			for (int I = 0; I < 4; ++I) S.push_back({K::Engine, Side * (392.f + 12.f * Hash(I, 31 + Side)), -255.f + I * 148.f, 2.2f, 3.6f, Side * -1.5708f + (Hash(I, 33 + Side) - 0.5f) * 0.3f, 1.f});
			// stakes along the bank's crest, open wherever the bank is
			for (int I = 0; I < 17; ++I) { const float Z = -340.f + I * 37.f, Gap = std::fabs(std::fmod(Z + 1000.f, 74.f) - 37.f), Line = 356.f + std::sin(Z * 0.013f + (Side > 0 ? 1.f : 4.f)) * 16.f; if (Gap > 16.f && Z < 280.f) S.push_back({K::Stakes, Side * (Line + 2.f), Z, 0.9f, 8.f, 0.f, 1.f}); }
		}
		for (int I = 0; I < 9; ++I) { const float X = (Hash(I, 41) - 0.5f) * 520.f, Z = -300.f + 560.f * Hash(I, 42); if (std::fabs(X) > 20.f && std::hypot(X - MoundX, Z - MoundZ) > 30.f) S.push_back({K::Wagon, X, Z, 1.1f, 2.1f, Hash(I, 43) * 6.28f, 1.f}); }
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
