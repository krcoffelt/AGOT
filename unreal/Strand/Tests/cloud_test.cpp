// Checks the cloud's rules without Unreal:
//   c++ -std=c++17 -O2 -I../Source/Strand/Core cloud_test.cpp ../Source/Strand/Core/StrandCloud.cpp -o cloud_test && ./cloud_test
#include "StrandCloud.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <random>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)

int main()
{
	std::mt19937 R(7); auto In = [&R](float A, float B) { return std::uniform_real_distribution<float>(A, B)(R); }; auto Place = [&](float Low, float High) { return FVec{In(-900, 900), In(Low, High), In(-600, 700)}; };
	for (int I = 0; I < 2000; ++I)
	{	// nothing outside the layer, the same seen from either end, and never more than its thickest
		const float T = In(0, 900); CHECK(CloudAt(Place(0, CloudBase), T) == 0.f && CloudAt(Place(CloudTop, SkyCeiling), T) == 0.f); CHECK(CloudBetween(Place(0, CloudBase), Place(0, CloudBase), T) == 0.f && CloudBetween(Place(CloudTop, SkyCeiling), Place(CloudTop, SkyCeiling), T) == 0.f);
		const FVec A = Place(200, 500), B = A + FVec{In(-90, 90), In(-60, 60), In(-90, 90)}; const float D = CloudAt(A, T), There = CloudBetween(A, B, T), Back = CloudBetween(B, A, T); CHECK(D >= 0.f && D <= 1.f && std::isfinite(There) && std::fabs(There - Back) < 0.01f + There * 0.01f && There <= (B - A).Length() * CloudThick * 1.001f);
		CHECK(std::fabs(CloudAt(A + FVec{0.5f, 0.3f, 0.4f}, T + 0.016f) - D) < 0.25f);      // no hard edges: a dragon does not blink out
	}
	CHECK(CloudAbove(CloudBase) == 0.f && CloudAbove(SkyCeiling) == 1.f);
	float Deep = 0, Open = 0; std::vector<float> Sight; const int Many = 1500;
	for (int I = 0; I < Many; ++I)
	{	// over the battlefield, how much is cloud, and how far off a dragon is lost to sight in it
		const FVec A = Place(270, 370); const float T = In(0, 900), D = CloudAt(A, T); if (D > 0.3f) ++Deep; if (D <= 0.f) ++Open; if (D < 0.3f) continue;
		const float Turn = In(0, 6.283f); const FVec To{std::cos(Turn), 0, std::sin(Turn)}; float Far = 10; while (Far < 600 && std::exp(-CloudBetween(A, A + To * Far, T)) > 0.12f) Far += 5; Sight.push_back(Far);
	}
	std::sort(Sight.begin(), Sight.end()); const float Tenth = Sight[Sight.size() / 10], Half = Sight[Sight.size() / 2], Most = Sight[Sight.size() * 9 / 10];
	std::printf("heart of the layer: %.0f%% cloud, %.0f%% clear gaps. Lost to sight at %.0f m (from %.0f to %.0f)\n", Deep / Many * 100, Open / Many * 100, Half, Tenth, Most); CHECK(Deep > Many * 0.35f && Open > Many * 0.1f); CHECK(Half > 60 && Half < 170 && Tenth > 45);
	float Climb = 0, Hid = 0; for (int I = 0; I < 400; ++I) { const FVec A = Place(200, 200); const float T = In(0, 900); for (int K = 0; K < 100; ++K) { const FVec P = A + FVec{K * 3.f, K * 3.f, 0}; if (P.Y > CloudBase && P.Y < CloudTop) { ++Climb; Hid += CloudAt(P, T) > 0.1f; } } } std::printf("climbing through at 45 degrees: in cloud %.0f%% of the way\n", Hid / Climb * 100); CHECK(Hid > Climb * 0.3f);
	const auto Began = std::chrono::steady_clock::now(); float Keep = 0; for (int I = 0; I < 5000; ++I) Keep += CloudBetween({-60, 300, 0}, {In(20, 80), 320, 30}, I * 0.1f); const double Took = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - Began).count() / 5000; std::printf("one look through 120 m of cloud: %.1f microseconds\n", Took); CHECK(Keep > 0 && Took < 40);
	std::printf("%d failures\n", Failures); return Failures != 0;
}
