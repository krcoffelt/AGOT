// From unreal/Strand: g++ -std=c++20 -O2 -ISource/Strand/Core Tests/townfire_test.cpp Source/Strand/Core/*.cpp -o /tmp/townfire && /tmp/townfire
#include "StrandFx.h"
#include <chrono>
#include <cstdio>
using namespace Strand;
static int Bad = 0; static void Check(bool b, const char* What) { std::printf("%s  %s\n", b ? "ok  " : "FAIL", What); Bad += !b; }
int main()
{
	FTownFire T; std::vector<FHouse> Hs; FHouse H; H.Built = EBuilt::Thatch; Hs.push_back(H); H.At = {20, 0, 0}; Hs.push_back(H); H.At = {-20, 0, 0}; Hs.push_back(H); H.At = {200, 0, 0}; Hs.push_back(H); H.At = {0, 0, 30}; H.Built = EBuilt::Rampart; H.HalfX = 30; Hs.push_back(H); H = {}; H.At = {300, 0, 0}; H.Yaw = 1.5708f; Hs.push_back(H);
	T.Build(Hs); int I; FVec F; float R = T.Stop({0, 2, -40}, {0, 0, 1}, 95, I, F); Check(I == 0 && std::fabs(R - 37) < 0.01f && F.Z < -0.99f, "a breath stops at the near wall of the house");
	R = T.Stop({300, 2, -40}, {0, 0, 1}, 95, I, F); Check(I == 5 && std::fabs(R - 36) < 0.05f && F.Z < -0.99f, "a turned house is struck on its end"); R = T.Stop({0, 20, -40}, {0, 0, 1}, 95, I, F); Check(I == -1 && R == 95, "a breath over the roofs goes on"); R = T.Stop({0, 2, -40}, {0, 0, 1}, 20, I, F); Check(I == -1 && R == 20, "a house out of reach is not struck");
	for (int K = 0; K < 60; ++K) T.Scorch({0, 3, 27}, 6, 1 / 60.f); Check(!T.State[4].bAlight && T.State[4].Soot > 0.2f, "the town wall blackens and does not burn");
	T.Reset(); for (int K = 0; K < 40; ++K) T.Scorch({0, 3, -3}, 6, 1 / 60.f); Check(T.State[0].bAlight && !T.State[1].bAlight, "thatch catches under dragonfire, its neighbours not yet");
	float Down = -1, Up = -1, Fell = -1; for (float S = 0; S < 400; S += 1 / 60.f) { T.Step(1 / 60.f); if (Down < 0 && T.State[1].bAlight) Down = S; if (Up < 0 && T.State[2].bAlight) Up = S; if (Fell < 0 && T.State[0].bFallen) Fell = S; }
	std::printf("      downwind neighbour caught at %.0f s, upwind at %.0f s, first roof fell at %.0f s\n", Down, Up, Fell); Check(Down > 0 && (Up < 0 || Up > Down), "fire goes downwind first"); Check(Fell > 20 && Fell < 90, "a thatched roof falls within the battle"); Check(!T.State[3].bAlight && T.State[3].Burnt == 0, "a house far away is left alone"); Check(T.Alight == 0 && T.State[0].Burnt == 1, "it burns out");

	// a town of 300 with every dragon at it, for cost and for card room
	Hs.clear(); FRandom Q{5}; for (int X = 0; X < 15; ++X) for (int Z = 0; Z < 20; ++Z) { FHouse G; G.At = {-600.f + X * 17, 0, -250.f + Z * 25}; G.At.Y = HeightAt(G.At.X, G.At.Z); G.HalfX = 4 + 3 * Q.Next(); G.Built = EBuilt(int(Q.Next() * 2.99f)); Hs.push_back(G); }
	FBattle B(3); FDragon D[3]{FDragon(0), FDragon(1), FDragon(1)}; FBreather W[3]; for (int S = 0; S < 3; ++S) W[S] = {&D[S], DragonFires[S].Fire, DragonFires[S].Girth}; FFx Fx; Fx.Town.Build(Hs); std::vector<FCard> Live[4]; size_t Most[4]{}, Lights = 0; double Sum = 0, Worst = 0; int N = 0, Alight = 0; bool bSane = true;
	for (int K = 0; K < 60 * 240; ++K)
	{
		const float Dt = 1 / 60.f, Time = K * Dt; for (int S = 0; S < 3; ++S) { D[S].Pos = {-600.f + std::fmod(Time * 30 + S * 90, 260.f), 40.f, -240.f + S * 90 + std::fmod(Time * 7, 230.f)}; D[S].Aim = FVec{.6f, -.6f, .3f}.Unit(); D[S].bBreathing = D[S].bScorching = Time < 60 && std::fmod(Time + S, 6.f) < 3; const FVec M = D[S].Mouth(); const float L = (M.Y - HeightAt(M.X, M.Z)) / .667f; D[S].Hit = M + D[S].Aim * L; }
		const FVec Eye{-400, HeightAt(-400, 0) + 2, 0}; const auto T0 = std::chrono::steady_clock::now(); Fx.Step(B, W, 3, Eye, {-1, 0, 0}, Dt); const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T0).count(); Sum += Ms; Worst = std::max(Worst, Ms); ++N; Alight = std::max(Alight, Fx.Town.Alight); Lights = std::max(Lights, Fx.Glows.size()); Fx.Marks.clear();
		for (int S = 0; S < 4; ++S) { std::erase_if(Live[S], [&](const FCard& C) { return Fx.Now > C.Birth + C.Life; }); for (const FCard& C : Fx.New[S]) { const FVec P = C.Where(Fx.Now + .1f); bSane &= C.Life > 0 && P.X == P.X && P.Y == P.Y && std::fabs(P.X) < 2000 && std::fabs(P.Y) < 2000; Live[S].push_back(C); } Most[S] = std::max(Most[S], Live[S].size()); Fx.New[S].clear(); }
	}
	std::printf("      300 houses: %d alight at most; %.3f ms on average, %.3f worst; most cards alive: smoke %zu, fire %zu, drops %zu, sparks %zu; %zu lights\n", Alight, Sum / N, Worst, Most[0], Most[1], Most[2], Most[3], Lights);
	Check(bSane, "every card is in the world"); for (int S = 0; S < 4; ++S) Check(Most[S] <= size_t(FFx::Room[S]), "there is room for the cards"); Check(Lights <= size_t(FFx::MaxGlows), "there are lights enough"); return Bad;
}
