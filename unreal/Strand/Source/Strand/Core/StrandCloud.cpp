#include "StrandCloud.h"
#include <algorithm>
#include <cmath>

namespace Strand
{
namespace
{
float Clamp01(float V) { return std::clamp(V, 0.f, 1.f); }
float Smooth(float A, float B, float V) { const float T = Clamp01((V - A) / (B - A)); return T * T * (3.f - 2.f * T); }
uint32_t Hash(int X, int Y, int Z, int Wrap, uint32_t Seed) { auto M = [Wrap](int V) { return uint32_t(((V % Wrap) + Wrap) % Wrap); }; uint32_t H = M(X) * 0x9E3779B1u ^ (M(Y) * 0x85EBCA77u + 0x27D4EB2Fu) ^ (M(Z) * 0xC2B2AE3Du + Seed * 977u); H ^= H >> 15; H *= 0x2C1B3C6Du; H ^= H >> 12; H *= 0x297A2D39u; return H ^ (H >> 15); }
float Unit(uint32_t H) { return float(H >> 8) / 16777216.f; }
// both repeat every Cells cells, so that the noise can be laid side by side
float Value(float X, float Y, float Z, int Cells, uint32_t Seed)
{
	X *= Cells; Y *= Cells; Z *= Cells; const int I = int(std::floor(X)), J = int(std::floor(Y)), K = int(std::floor(Z)); auto S = [](float T) { return T * T * (3.f - 2.f * T); }; const float U = S(X - I), V = S(Y - J), W = S(Z - K); float Sum = 0;
	for (int C = 0; C < 8; ++C) Sum += Unit(Hash(I + (C & 1), J + (C >> 1 & 1), K + (C >> 2), Cells, Seed)) * (C & 1 ? U : 1 - U) * (C >> 1 & 1 ? V : 1 - V) * (C >> 2 ? W : 1 - W);
	return Sum;
}
float Billow(float X, float Y, float Z, int Cells, uint32_t Seed)      // 1 at the heart of each round lump, 0 between them
{
	X *= Cells; Y *= Cells; Z *= Cells; const int I = int(std::floor(X)), J = int(std::floor(Y)), K = int(std::floor(Z)); float Best = 4.f;
	for (int C = -1; C <= 1; ++C) for (int B = -1; B <= 1; ++B) for (int A = -1; A <= 1; ++A) { const uint32_t H = Hash(I + A, J + B, K + C, Cells, Seed); const float DX = I + A + float(H & 1023) / 1023.f - X, DY = J + B + float(H >> 10 & 1023) / 1023.f - Y, DZ = K + C + float(H >> 20 & 1023) / 1023.f - Z; Best = std::min(Best, DX * DX + DY * DY + DZ * DZ); }
	return Clamp01(1.f - std::sqrt(Best));
}
// one channel of the noise, smoothed between its cells and repeating, exactly as the graphics card reads it
float Read(int Channel, float X, float Y, float Z)
{
	constexpr int N = CloudNoiseSize; const uint8_t* D = CloudNoise().data(); auto Split = [](float V, int& I0, int& I1) { V = (V - std::floor(V)) * N - 0.5f; const float F = std::floor(V); I0 = (int(F) + N) % N; I1 = (I0 + 1) % N; return V - F; };
	int X0, X1, Y0, Y1, Z0, Z1; const float U = Split(X, X0, X1), V = Split(Y, Y0, Y1), W = Split(Z, Z0, Z1); auto At = [&](int I, int J, int K) { return float(D[((K * N + J) * N + I) * 2 + Channel]); };
	auto Row = [&](int J, int K) { return At(X0, J, K) * (1 - U) + At(X1, J, K) * U; }; return ((Row(Y0, Z0) * (1 - V) + Row(Y1, Z0) * V) * (1 - W) + (Row(Y0, Z1) * (1 - V) + Row(Y1, Z1) * V) * W) / 255.f;
}
}

const std::vector<uint8_t>& CloudNoise()
{
	static const std::vector<uint8_t> All = []
	{
		constexpr int N = CloudNoiseSize; std::vector<uint8_t> D(size_t(N) * N * N * 2); size_t At = 0;
		for (int K = 0; K < N; ++K) for (int J = 0; J < N; ++J) for (int I = 0; I < N; ++I)
		{
			const float X = (I + 0.5f) / N, Y = (J + 0.5f) / N, Z = (K + 0.5f) / N, Soft = Value(X, Y, Z, 4, 1) * 0.6f + Value(X, Y, Z, 8, 2) * 0.4f, Lumps = Billow(X, Y, Z, 4, 3) * 0.62f + Billow(X, Y, Z, 8, 4) * 0.38f, Fine = Billow(X, Y, Z, 6, 5) * 0.6f + Billow(X, Y, Z, 13, 6) * 0.4f;
			D[At++] = uint8_t(Clamp01(Smooth(0.16f, 0.86f, Soft * 0.42f + Lumps * 0.66f)) * 255.f + 0.5f); D[At++] = uint8_t(Clamp01(Fine * 1.25f) * 255.f + 0.5f);
		}
		return D;
	}();
	return All;
}
float CloudAt(const FVec& P, float Time)
{
	const float High = (P.Y - CloudBase) / (CloudTop - CloudBase); if (High <= 0.f || High >= 1.f) return 0.f;
	const float X = P.X - Time * 4.f, Z = P.Z - Time * 1.2f;      // the wind carries it
	const float Cover = std::min(1.f, 0.66f + 0.34f * std::sin(X * 0.0061f + 1.3f * std::sin(Z * 0.0043f)) * std::sin(Z * 0.0071f + 1.1f * std::sin(X * 0.0037f)));
	const float Head = 0.5f + 0.5f * Clamp01(Cover), Shape = Smooth(0.f, 0.14f, High) * (1.f - Smooth(Head * 0.6f, Head, High));
	const float Broad = Read(0, X / 420.f, P.Y / 420.f, Z / 420.f), Body = Clamp01((Broad * Shape - (1.f - Cover) * 0.72f) / 0.34f); if (Body <= 0.f) return 0.f;
	const float Fine = Read(1, X / 95.f, P.Y / 95.f, Z / 95.f); return Clamp01((Body - (1.f - Fine) * 0.5f * (1.f - 0.5f * Body)) * 1.5f) * (1.f - 0.75f * (1.f - Smooth(0.35f, 0.85f, Fine)) * (1.f - Smooth(0.4f, 0.7f, High)));      // firm heads above, and a heart that is thicker here and thinner there
}
float CloudBetween(const FVec& A, const FVec& B, float Time)
{
	const FVec To = B - A; float From = 0.f, Until = 1.f;      // only the part of the way that lies in the layer
	if (std::fabs(To.Y) < 0.01f) { if (A.Y <= CloudBase || A.Y >= CloudTop) return 0.f; }
	else { const float U = (CloudBase - A.Y) / To.Y, V = (CloudTop - A.Y) / To.Y; From = std::max(0.f, std::min(U, V)); Until = std::min(1.f, std::max(U, V)); if (From >= Until) return 0.f; }
	const float Long = To.Length() * (Until - From); const int Steps = std::clamp(int(Long / 8.f), 2, 48); float Sum = 0; for (int I = 0; I < Steps; ++I) Sum += CloudAt(A + To * (From + (Until - From) * (I + 0.5f) / Steps), Time); return Sum / Steps * Long * CloudThick;
}
float CloudAbove(float EyeY) { return Smooth(CloudTop - 60.f, CloudTop + 30.f, EyeY); }
}
