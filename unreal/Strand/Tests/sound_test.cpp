// Runs the soundscape without Unreal:  c++ -std=c++17 -O2 -I../Source/Strand/Core sound_test.cpp ../Source/Strand/Core/*.cpp -o sound_test && ./sound_test
// ./sound_test 90 cues.txt  writes what is heard over 90 seconds, for tools/sound/render_battle.py to play back.
#include "StrandSoundscape.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <tuple>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)

static float Lasts(ESound S) { return (S >= ESound::HornBlacks && S <= ESound::HornDustin) || S == ESound::Bell || (S >= ESound::Gate && S <= ESound::RoarSilverwing) ? 7.f : S <= ESound::Armor ? 1.4f : 0.6f; }

int main(int Args, char** Arg)
{
	const float Seconds = Args > 1 ? float(std::atof(Arg[1])) : 60.f; std::FILE* Out = Args > 2 ? std::fopen(Arg[2], "w") : nullptr; constexpr float Dt = 1.f / 60;
	auto B = std::make_unique<FBattle>(1u); FDragon Pale(0), Rust(1), Silver(0); FSoundscape S; S.Reset(); FFighter F(*B, Heroes[0]); FHeroInput In; In.Forward = 1.f;
	std::array<int, size_t(ESound::Count)> Heard{}; int Total = 0, Worst = 0; double Spent = 0, Slowest = 0; std::array<float, size_t(EBed::Count)> Most{}, Was{}; float Jump = 0; std::vector<std::array<float, 2>> Spans; int Voices = 0;
	for (int Frame = 0; Frame < int(Seconds / Dt); ++Frame)
	{
		In.bRun = Frame % 600 < 200; In.bAttack = F.SinceHit < 4.f || B->NearestFoe(F.Pos.X, F.Pos.Z, 0, 4.f) >= 0; if (B->NearestFoe(F.Pos.X, F.Pos.Z, 0, 3.f) >= 0) In.Forward = 0; else In.Forward = 1.f;
		B->EarX = F.Pos.X; B->EarZ = F.Pos.Z; B->Step(Dt); F.Update(Dt, In, Rust); Pale.Pilot(*B, Dt, Rust, false); Rust.Pilot(*B, Dt, Pale, false); Silver.Pilot(*B, Dt, Rust, false);
		// the great moments, at half their time in the game so that a short run hears them all
		for (const auto& [At, What, Where] : {std::tuple{82.f, EScene::PosternOpens, F.Pos + FVec{-60, 0, 0}}, {100.f, EScene::LeaderDown, FVec{-20, 1, -60}}, {135.f, EScene::Betrayal, FVec{-330, 60, 0}}, {180.f, EScene::GateOpens, FVec{-330, 3, 0}}}) if (Frame == int(At / Dt)) S.Happens(What, Where);
		FEars E; E.Pos = F.Pos + Heading(F.LookYaw, F.LookPitch) * -4.7f + FVec{0, 2.1f, 0}; E.bField = true; E.Fighter = &F;
		const auto T0 = std::chrono::steady_clock::now(); S.Update(Dt, *B, {&Pale, &Rust, &Silver}, E); const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T0).count(); Spent += Ms; Slowest = std::max(Slowest, Ms);
		const float Now = Frame * Dt; Worst = std::max(Worst, int(S.Cues.size()));
		for (const FCue& C : S.Cues) { ++Heard[size_t(C.Sound)]; ++Total; CHECK(C.Loud > 0.f && C.Loud < 2.f && C.Delay >= 0.f && C.Delay < 12.f && std::isfinite(C.At.X + C.At.Y + C.At.Z)); Spans.push_back({Now + C.Delay, Now + C.Delay + Lasts(C.Sound)}); if (Out) std::fprintf(Out, "C %.3f %s %d %.2f %.2f %.2f %.3f %.3f %.3f %d %.1f %.1f\n", Now, SoundInfo[size_t(C.Sound)].File, SoundInfo[size_t(C.Sound)].Variants, C.At.X, C.At.Y, C.At.Z, C.Loud, C.Pitch, C.Delay, C.bMine, SoundInfo[size_t(C.Sound)].Inner, SoundInfo[size_t(C.Sound)].Falloff); }
		Spans.erase(std::remove_if(Spans.begin(), Spans.end(), [Now](const std::array<float, 2>& T) { return T[1] < Now; }), Spans.end()); Voices = std::max(Voices, int(std::count_if(Spans.begin(), Spans.end(), [Now](const std::array<float, 2>& T) { return T[0] <= Now; })));
		for (size_t K = 0; K < S.Beds.size(); ++K) { const float L = S.Beds[K].Loud; CHECK(L >= 0.f && L <= 1.01f); Most[K] = std::max(Most[K], L); Jump = std::max(Jump, std::fabs(L - Was[K])); Was[K] = L; if (Out && Frame % 6 == 0) std::fprintf(Out, "B %.3f %zu %s %.4f %.2f %.2f %.2f %.0f %.0f %d\n", Now, K, BedInfo[K].File, L, S.Beds[K].At.X, S.Beds[K].At.Y, S.Beds[K].At.Z, BedInfo[K].Inner, BedInfo[K].Falloff, BedInfo[K].bPlaced); }
		if (Out && Frame % 6 == 0) std::fprintf(Out, "E %.3f %.2f %.2f %.2f %.4f\n", Now, E.Pos.X, E.Pos.Y, E.Pos.Z, F.LookYaw); B->Events.clear();
	}
	if (Out) std::fclose(Out);
	std::printf("%.0f s: %d sounds (%.1f a second), most in one frame %d, most at once %d; %.3f ms a frame, slowest %.3f\n", Seconds, Total, Total / Seconds, Worst, Voices, Spent / (Seconds / Dt), Slowest);
	for (size_t K = 0; K < Heard.size(); ++K) std::printf("%s %d  ", SoundInfo[K].File, Heard[K]); std::printf("\n"); for (size_t K = 0; K < Most.size(); ++K) std::printf("%s %.2f  ", BedInfo[K].File, Most[K]); std::printf("\nbiggest step in a bed %.3f\n", Jump);
	CHECK(Total > 0); if (Seconds >= 200.f) for (size_t K = 0; K < Heard.size(); ++K) if (K != size_t(ESound::Won) && K != size_t(ESound::Lost)) CHECK(Heard[K] > 0); CHECK(Voices <= 60);      // StrandSound has 48 and lets the faintest go
	 CHECK(Jump < 0.2f); CHECK(Spent / (Seconds / Dt) < 0.3); std::printf(Failures ? "%d FAILED\n" : "all good\n", Failures); return Failures != 0;
}
