// Runs the soundscape without Unreal:  c++ -std=c++17 -O2 -I../Source/Strand/Core sound_test.cpp ../Source/Strand/Core/*.cpp -o sound_test && ./sound_test
// ./sound_test 90 cues.txt  writes what is heard over 90 seconds, for tools/sound/render_battle.py to play back.
#include "StrandSoundscape.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <memory>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)

int main(int Args, char** Arg)
{
	const float Seconds = Args > 1 ? float(std::atof(Arg[1])) : 90.f; std::FILE* Out = Args > 2 ? std::fopen(Arg[2], "w") : nullptr; constexpr float Dt = 1.f / 60;
	auto B = std::make_unique<FBattle>(1u); FDragon Pale(0), Rust(1); FSoundscape S; S.Reset(); FFighter F(*B, Heroes[0]); FHeroInput In; In.Forward = 1.f;
	std::array<int, size_t(ESound::Count)> Heard{}; int Total = 0, Worst = 0; double Spent = 0, Slowest = 0; std::array<float, size_t(EBed::Count)> Most{}, Was{}; float Jump = 0; std::vector<float> Ends; size_t Voices = 0;
	for (int Frame = 0; Frame < int(Seconds / Dt); ++Frame)
	{
		In.bRun = Frame % 600 < 200; In.bAttack = F.SinceHit < 4.f || B->NearestFoe(F.Pos.X, F.Pos.Z, 0, 4.f) >= 0; if (B->NearestFoe(F.Pos.X, F.Pos.Z, 0, 3.f) >= 0) In.Forward = 0; else In.Forward = 1.f;
		B->Step(Dt); F.Update(Dt, In, Rust); Pale.Pilot(*B, Dt, Rust, false); Rust.Pilot(*B, Dt, Pale, false);
		FEars E; E.Pos = F.Pos + Heading(F.LookYaw, F.LookPitch) * -4.7f + FVec{0, 2.1f, 0}; E.bField = true; E.Fighter = &F;
		const auto T0 = std::chrono::steady_clock::now(); S.Update(Dt, *B, Pale, Rust, E); const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T0).count(); Spent += Ms; Slowest = std::max(Slowest, Ms);
		const float Now = Frame * Dt; Worst = std::max(Worst, int(S.Cues.size()));
		for (const FCue& C : S.Cues) { ++Heard[size_t(C.Sound)]; ++Total; CHECK(C.Loud > 0.f && C.Loud < 2.f && C.Delay >= 0.f && C.Delay < 6.f && std::isfinite(C.At.X + C.At.Y + C.At.Z)); Ends.push_back(Now + C.Delay + 0.8f); if (Out) std::fprintf(Out, "C %.3f %s %d %.2f %.2f %.2f %.3f %.3f %.3f %d %.1f %.1f\n", Now, SoundInfo[size_t(C.Sound)].File, SoundInfo[size_t(C.Sound)].Variants, C.At.X, C.At.Y, C.At.Z, C.Loud, C.Pitch, C.Delay, C.bMine, SoundInfo[size_t(C.Sound)].Inner, SoundInfo[size_t(C.Sound)].Falloff); }
		Ends.erase(std::remove_if(Ends.begin(), Ends.end(), [Now](float T) { return T < Now; }), Ends.end()); Voices = std::max(Voices, Ends.size());
		for (size_t K = 0; K < S.Beds.size(); ++K) { const float L = S.Beds[K].Loud; CHECK(L >= 0.f && L <= 1.01f); Most[K] = std::max(Most[K], L); Jump = std::max(Jump, std::fabs(L - Was[K])); Was[K] = L; if (Out && Frame % 6 == 0) std::fprintf(Out, "B %.3f %zu %s %.4f %.2f %.2f %.2f %.0f %.0f %d\n", Now, K, BedInfo[K].File, L, S.Beds[K].At.X, S.Beds[K].At.Y, S.Beds[K].At.Z, BedInfo[K].Inner, BedInfo[K].Falloff, BedInfo[K].bPlaced); }
		if (Out && Frame % 6 == 0) std::fprintf(Out, "E %.3f %.2f %.2f %.2f %.4f\n", Now, E.Pos.X, E.Pos.Y, E.Pos.Z, F.LookYaw); B->Events.clear();
	}
	if (Out) std::fclose(Out);
	std::printf("%.0f s: %d sounds (%.1f a second), most in one frame %d, most at once %zu; %.3f ms a frame, slowest %.3f\n", Seconds, Total, Total / Seconds, Worst, Voices, Spent / (Seconds / Dt), Slowest);
	for (size_t K = 0; K < Heard.size(); ++K) std::printf("%s %d  ", SoundInfo[K].File, Heard[K]); std::printf("\n"); for (size_t K = 0; K < Most.size(); ++K) std::printf("%s %.2f  ", BedInfo[K].File, Most[K]); std::printf("\nbiggest step in a bed %.3f\n", Jump);
	CHECK(Total > 0); CHECK(Voices <= 48); CHECK(Jump < 0.2f); CHECK(Spent / (Seconds / Dt) < 0.3); std::printf(Failures ? "%d FAILED\n" : "all good\n", Failures); return Failures != 0;
}
