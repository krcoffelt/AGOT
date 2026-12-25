// Checks how a host is put together:  c++ -std=c++17 -O2 -I../Source/Strand/Core host_test.cpp ../Source/Strand/Core/StrandHost.cpp -o host_test && ./host_test
#include "StrandHost.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)

struct FLook { float Least = 1e9f, Mean = 0, Uneven = 0; };      // Uneven: how much the distance to the nearest man differs from man to man. A drawn-up grid gives 0
static FLook Measure(const std::vector<FPlace>& P)
{
	FLook L; std::vector<float> D; for (size_t I = 0; I < P.size(); ++I) { float Best = 1e9f; for (size_t J = 0; J < P.size(); ++J) if (I != J) Best = std::min(Best, std::hypot(P[I].Right - P[J].Right, P[I].Ahead - P[J].Ahead)); D.push_back(Best); L.Mean += Best / P.size(); L.Least = std::min(L.Least, Best); }
	float V = 0; for (float Q : D) V += (Q - L.Mean) * (Q - L.Mean) / D.size(); L.Uneven = std::sqrt(V) / L.Mean; return L;
}
int main()
{
	for (uint32_t Seed = 1; Seed <= 200; ++Seed)
	{
		FDice Dice(Seed); const int Men = 9000 + int(Seed) * 7, Bands = 60; const std::vector<int> N = ShareOut(Dice, Men, Bands); int Sum = 0; for (int K : N) { Sum += K; CHECK(K >= 70 && K <= 250); } CHECK(Sum == Men && int(N.size()) == Bands);
		CHECK(*std::max_element(N.begin(), N.end()) > 2 * *std::min_element(N.begin(), N.end()));
	}
	{ FDice Dice(5); CHECK(ShareOut(Dice, 10, 3).size() == 3); CHECK(ShareOut(Dice, 0, 0).empty()); CHECK(StandIn({1, 0.f, false, 3}).size() == 1); }
	float Rough = 0, Neat = 0; int Tried = 0;
	for (uint32_t Seed = 1; Seed <= 60; ++Seed) for (const int Men : {70, 150, 250})
	{
		const auto A = StandIn({Men, 0.15f, false, Seed}), B = StandIn({Men, 0.8f, false, Seed}), C = StandIn({Men, 0.15f, true, Seed + 1000}); const FLook LA = Measure(A), LB = Measure(B), LC = Measure(C);
		CHECK(int(A.size()) == Men && int(B.size()) == Men); CHECK(LA.Least > 0.8f && LB.Least > 0.8f && LC.Least > 0.8f); Rough += LA.Uneven; Neat += LB.Uneven; ++Tried; CHECK(std::fabs(A[0].Right) < 4.f); CHECK(HalfWidth(A) > 4.f && HalfWidth(A) < 40.f);
		for (const FPlace& P : A) CHECK(std::isfinite(P.Right) && std::fabs(P.Right) < 60.f && std::fabs(P.Ahead) < 45.f);
	}
	Rough /= Tried; Neat /= Tried; std::printf("unevenness: loose company %.2f, household %.2f, the old grid 0.00\n", Rough, Neat); CHECK(Rough > 0.2f && Neat > 0.08f && Neat < Rough);
	{ const auto A = StandIn({150, 0.2f, false, 1}), B = StandIn({150, 0.2f, false, 1}), C = StandIn({150, 0.2f, false, 2}); float Same = 0, Other = 0; for (size_t I = 0; I < 150; ++I) { Same += std::fabs(A[I].Right - B[I].Right); Other += std::fabs(A[I].Right - C[I].Right); } CHECK(Same == 0.f && Other > 50.f); }
	for (uint32_t Seed = 1; Seed <= 40; ++Seed)
	{
		std::vector<FStation> S; for (int R = 0; R < 2; ++R) for (int K = 0; K < 24; ++K) S.push_back({-190.f - R * 48.f, (float(K) - 11.5f) * 26.f, 1.5708f, 11.f, 8.f, R, false}); S.push_back({-300.f, 0.f, 1.5708f, 11.f, 8.f, 0, true}); const auto Was = S; FDice Dice(Seed); Loosen(S, Dice, 1.f);
		float Moved = 0; int Over = 0; for (size_t I = 0; I < S.size(); ++I) { Moved += std::hypot(S[I].X - Was[I].X, S[I].Z - Was[I].Z) / S.size(); CHECK(std::fabs(S[I].X - Was[I].X) < 90.f && std::fabs(S[I].Z - Was[I].Z) < 90.f); for (size_t J = I + 1; J < S.size(); ++J) Over += std::hypot(S[I].X - S[J].X, S[I].Z - S[J].Z) < 10.f; }
		CHECK(S.back().X == -300.f && S.back().Z == 0.f); CHECK(Moved > 6.f); CHECK(Over == 0);
	}
	const auto T = std::chrono::steady_clock::now(); size_t All = 0; for (uint32_t K = 0; K < 140; ++K) All += StandIn({150, 0.3f, false, K}).size(); std::printf("%zu men placed in %.1f ms. %d failures.\n", All, std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T).count(), Failures);
	return Failures ? 1 : 0;
}
