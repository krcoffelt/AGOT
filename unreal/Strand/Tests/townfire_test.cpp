// From unreal/Strand: g++ -std=c++20 -O2 -ISource/Strand/Core Tests/townfire_test.cpp Source/Strand/Core/*.cpp -o /tmp/townfire && /tmp/townfire
#include "StrandFx.h"
#include <chrono>
#include <cstdio>
using namespace Strand;
static int Bad = 0; static void Check(bool b, const char* What, double V) { std::printf("%s  %-62s %.3f\n", b ? "ok  " : "FAIL", What, V); Bad += !b; }
int main()
{
	std::vector<FHouse> Hs; for (int I = 0; I < 130; ++I) Hs.push_back({{float(I % 13) * 22.f - 140.f, 11, 648.f + float(I / 13) * 16.f}});
	FTownFire T; T.Step(1.f); Check(T.Alight == 0, "no town: nothing burns", T.Alight); T.Build(Hs); for (int I = 0; I < 600 * 60; ++I) T.Step(1 / 60.f); Check(T.Alight == 0, "a quiet town stands unharmed, even after ten minutes", T.Alight);
	const auto Run = [&](float Seconds) { for (int I = 0; I < int(Seconds * 60); ++I) T.Step(1 / 60.f); }; const FVec Gate{0, 11, 640}; T.Reach(Gate, 5); Run(60); Check(T.Alight == 5, "the walls are attacked: a few roofs", T.Alight); float Far = 0; for (size_t I = 0; I < Hs.size(); ++I) if (T.Fire[I] > 0.f) Far = std::max(Far, (Hs[I].At - Gate).Length()); Check(Far < 90.f, "and they stand near the gate, farthest in metres", Far); T.Reach(Gate, 3); Run(30); Check(T.Alight == 5, "a smaller number changes nothing", T.Alight); T.Reach(Gate, 99);
	for (int I = 0; I < 240 * 60; ++I) T.Step(1 / 60.f); Check(T.Alight == FTownFire::Later, "more after four minutes, and no more than meant", T.Alight);
	size_t Cold = 0; while (T.Fire[Cold] > 0.f) ++Cold; T.Scorch(Hs[Cold].At, 5.f); Check(T.Fire[Cold] > 0.f, "a roof that a dragon breathes on catches", T.Fire[Cold]); T.Scorch(Hs[0].At, 900.f); Check(T.Alight == FTownFire::Most, "never more than the most", T.Alight);
	T.Reset(); Check(T.Alight == 0, "a new battle starts again", T.Alight);

	// a dragon in the hardest turn, breathing at the ground: one stream from the jaws to where it lands
	{
		FBattle B(7, 0.06f); FDragon D[2]{FDragon(0), FDragon(1)}; const FDragon* P[2] = {&D[0], &D[1]}; FFx F; D[1].Pos = {60, HeightAt(60, -90) + 37.f, -90}; D[1].Speed = 52; float Gap = 0, Start = 0, Land = 0, Tip = 0;
		for (int I = 0; I < 240; ++I)
		{
			D[1].Aim = Heading(D[1].Yaw, -0.4f); D[1].Fly(B, 1 / 60.f, D[1].Yaw + 1.2f, 0, 1.f, I > 20, false); F.Step(B, P, {0, 60, 0}, {0, 0, 1}, 1 / 60.f); for (auto& New : F.New) New.clear(); if (I < 100 || !D[1].bBreathing) continue;
			const FVec M = D[1].Mouth(), Way = D[1].Hit - M; const float Reach = Way.Length(); std::vector<std::pair<float, float>> On; Tip = 0; for (int K = 0; K < int(FFx::FJet::Size); ++K) { const FCard& C = F.Jets[1].Cards[size_t(K)]; const float Along = (C.Where(F.Now) - M).Dot(Way.Unit()), Half = C.Size(F.Now) * 0.35f; if (C.Birth > 0) Tip = std::max(Tip, Along), On.push_back({Along - Half, Along + Half}); }
			std::sort(On.begin(), On.end()); Start = std::max(Start, On.empty() ? 99.f : On[0].first); float Upto = On.empty() ? 0.f : On[0].second; for (const auto& [Lo, Hi] : On) { Gap = std::max(Gap, Lo - Upto); Upto = std::max(Upto, Hi); } Land = std::max(Land, std::fabs(Reach - Tip));
		}
		Check(Gap <= 0.f, "the stream has no gap in the hardest turn, metres", Gap); Check(Start < 1.5f, "it starts at the jaws, metres", Start); Check(Land < 12.f, "and ends where it lands, metres", Land);
	}

	// the whole battle with the town: does every card get to live out its life before its place is needed again?
	FBattle B(3); FDragon D[2]{FDragon(0), FDragon(1)}; const FDragon* P[2] = {&D[0], &D[1]}; FFx F; F.Town.Build(Hs); F.Town.Reach({0, 11, 640}, FTownFire::Later); std::array<std::vector<float>, size_t(ESheet::Count)> Ends; std::array<size_t, size_t(ESheet::Count)> Cut{}, Total{}; double Sum = 0, Worst = 0; int N = 0; size_t Lights = 0;
	for (int I = 0; I < 30 * 200; ++I)
	{
		B.EarX = -20; B.EarZ = 0; B.Step(1 / 30.f); for (int S = 0; S < 2; ++S) D[S].Pilot(B, 1 / 30.f, D[1 - S], false); const FVec Eye{-20, HeightAt(-20, 0) + 2, 0};
		const auto T0 = std::chrono::steady_clock::now(); for (const FBattleEvent& E : B.Events) F.Event(B, E, Eye); F.Step(B, P, Eye, {0, 0, 1}, 1 / 30.f); const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T0).count(); B.Events.clear(); F.Marks.clear(); Sum += Ms; Worst = std::max(Worst, Ms); ++N; Lights = std::max(Lights, F.Glows.size());
		for (size_t S = 0; S < F.New.size(); ++S) { std::vector<float>& E = Ends[S]; E.resize(size_t(FFx::Room[S])); for (const FCard& C : F.New[S]) { float& Slot = E[size_t(F.Place(S, C))]; Cut[S] += Slot > F.Now; Slot = C.Birth + C.Life; ++Total[S]; } F.New[S].clear(); }
	}
	{ size_t Alive = 0; for (float E : Ends[0]) Alive += E > F.Now; std::printf("standing smoke at the end: %zu of %d\n", Alive, FFx::Room[0]); }
	const char* Names[] = {"cards of standing smoke cut short, percent", "smoke", "fire", "drops", "sparks"}; for (size_t S = 0; S < Cut.size(); ++S) Check(Cut[S] * 100 <= Total[S] * 2, Names[S], 100. * double(Cut[S]) / double(std::max<size_t>(1, Total[S])));
	Check(Lights <= size_t(FFx::MaxGlows), "lights", double(Lights)); std::printf("%.3f ms a frame on average, %.3f at worst\n", Sum / N, Worst); return Bad;
}
