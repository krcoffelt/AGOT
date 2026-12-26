// Flies both battles' dragons over the town as they fly themselves, and looks at what their wings pass through. From the repository root:
//   g++ -std=c++20 -O2 -Iunreal/Strand/Source/Strand/Core unreal/Strand/Tests/dragon_paths_test.cpp unreal/Strand/Source/Strand/Core/*.cpp -o /tmp/paths && /tmp/paths && /tmp/paths siege
#include "StrandSiege.h"
#include "StrandGround.h"
#include <cstdio>
#include <cstring>
#include <memory>
using namespace Strand;
static int Failed = 0;
static void Check(bool bGood, const char* What) { if (!bGood) { std::printf("  WRONG: %s\n", What); ++Failed; } }

// How far the keel and the wings are above whatever stands under them. The tips are taken level with the body, turned by its roll.
struct FRoom { float Least = 1e9f, Wing = 1e9f; FVec At, WingAt; };
static void Measure(const FDragon& D, FRoom& R)
{
	const float Half = D.Side ? 27.8f : 23.6f, C = std::cos(D.Yaw), S = std::sin(D.Yaw);
	for (int I = -4; I <= 4; ++I)
	{
		const float W = Half * float(I) / 4.f, X = D.Pos.X + C * W * std::cos(D.Roll), Z = D.Pos.Z - S * W * std::cos(D.Roll), Y = D.Pos.Y + W * std::sin(D.Roll);
		const float Over = Y - std::max(HeightAt(X, Z), Town::RoofAt(X, Z) - 3.f); if (I == 0 && Over < R.Least) { R.Least = Over; R.At = D.Pos; } if (Over < R.Wing) { R.Wing = Over; R.WingAt = {X, Y, Z}; }
	}
}
static void Open()
{
	int Over[2] = {}, Steps = 0; float Fires[2] = {}, Low[2] = {1e9f, 1e9f}, High[2] = {}; FRoom Room[2];
	for (const unsigned Seed : {3u, 11u, 29u})
	{
		FBattle B(Seed, 0.25f); FDragon A(0), R(1); A.Reset(); R.Reset(); FDragon* D[2] = {&A, &R}; const float Dt = 1 / 30.f;
		for (int F = 0; F < 30 * 300; ++F)
		{
			B.Step(Dt); B.Events.clear(); ++Steps;
			for (int S = 0; S < 2; ++S)
			{
				D[S]->Pilot(B, Dt, *D[1 - S], false); Measure(*D[S], Room[S]); Fires[S] += D[S]->bScorching ? Dt : 0.f; Low[S] = std::min(Low[S], D[S]->Pos.Z); High[S] = std::max(High[S], D[S]->Pos.Z);
				if (B.Time < 40.f) { const bool bHome = S == Holder; Over[S] += std::hypot(D[S]->Pos.X - (bHome ? -15.f : 100.f), D[S]->Pos.Z - (bHome ? 800.f : 300.f)) < 290.f; }
			}
		}
		std::printf("  seed %u: %d and %d burnt\n", Seed, A.FireKills, R.FireKills);
	}
	for (int S = 0; S < 2; ++S)
	{
		std::printf("  dragon %d: body %.1f m clear at least (%.0f %.0f %.0f), wings %.1f m (%.0f %.0f %.0f), fire on men %.0f s, between z %.0f and %.0f\n", S, Room[S].Least, Room[S].At.X, Room[S].At.Y, Room[S].At.Z, Room[S].Wing, Room[S].WingAt.X, Room[S].WingAt.Y, Room[S].WingAt.Z, Fires[S], Low[S], High[S]);
		Check(Room[S].Least > 4.f, "a body came too near a roof"); Check(Room[S].Wing > 0.f, "a wing went through a roof or the ground"); Check(Fires[S] > 10.f, "it hardly burns anyone"); Check(Low[S] > FieldZ0 - 60.f && High[S] < 1500.f, "it leaves the field"); Check(Over[S] > 3 * 30 * 30, "it does not wait over its own men");
	}
}
static void Siege()
{
	FBattle B(948u); FDragon A(0), R(1); FSiege S(B, 4, &A, &R); FRoom Room[2]; const float Dt = 1 / 30.f; float Flames[10] = {}, Turn = 0; bool bFlew[2] = {}; FVec Was[2]; float Yaw[2] = {}; int Stage = -1; Check(Town::RoofAt(S.Sky[2].At.X, S.Sky[2].At.Z) < 0.f, "the resting dragon lies in a house");
	for (float Out = 0; Out < 19.f; Out += 1.f) for (int I = 0; I < 24; ++I) if (Town::RoofAt(S.Sky[2].At.X + Out * std::sin(I * .2618f), S.Sky[2].At.Z + Out * std::cos(I * .2618f)) > 0.f) { Check(false, "the resting dragon's wing is in a house"); Out = 99.f; break; }
	// The courses only. Each phase is set by hand and lasts as long as its courses do.
	for (const int Phase : {0, 5, 7, 8})
	{
		S.Stage = Phase; S.Age = 0; const float Last = Phase == 8 ? 59.9f : Phase == 7 ? 11.9f : Phase == 5 ? 26.f : 50.f;
		for (int F = 0; float(F) * Dt < Last; ++F)
		{
			B.Time += Dt; S.Age += Dt; S.Flight(Dt); if (S.Stage != Phase) { Check(Phase == 5 && S.Broken, "a phase ended before its course"); break; } B.Events.clear();
			for (int D = 0; D < 2; ++D) if (S.Sky[size_t(D)].Flying)
			{
				const FDragon& Q = D ? R : A; Measure(Q, Room[D]); if (bFlew[D] && Stage == Phase) { const float Far = (Q.Pos - Was[D]).Length(); if (Far < 12.f) { const float Now = std::fabs(std::atan2(std::sin(Q.Yaw - Yaw[D]), std::cos(Q.Yaw - Yaw[D]))) / Dt; if (Now > 1.f && Now > Turn) std::printf("    turns %.1f a second in phase %d at %.1f s\n", Now, Phase, S.Age); Turn = std::max(Turn, Now); } if (Far > 4.f && Far < 12.f) Check(false, "a dragon jumps"); }
				bFlew[D] = true; Was[D] = Q.Pos; Yaw[D] = Q.Yaw;
				if (Q.bBreathing) { Flames[Phase] += Dt; if (F % 15 == 0) std::printf("    phase %d at %4.1f s: from %.0f %.0f %.0f, fire on %.0f %.0f %.0f\n", Phase, S.Age, Q.Pos.X, Q.Pos.Y, Q.Pos.Z, Q.Hit.X, Q.Hit.Y, Q.Hit.Z); }
			}
			Stage = Phase;
		}
	}
	for (int D = 0; D < 2; ++D) { std::printf("  dragon %d: body %.1f m clear at least (%.0f %.0f %.0f), wings %.1f m (%.0f %.0f %.0f)\n", D, Room[D].Least, Room[D].At.X, Room[D].At.Y, Room[D].At.Z, Room[D].Wing, Room[D].WingAt.X, Room[D].WingAt.Y, Room[D].WingAt.Z); Check(Room[D].Least > 6.f, "a body came too near a roof"); Check(Room[D].Wing > 1.f, "a wing went through a roof or the ground"); }
	std::printf("  fastest turn %.2f a second, fire %.1f s on the wall, %.1f s on the camp, %.1f s in the town\n", Turn, Flames[5], Flames[7], Flames[8]); Check(Turn < 1.f, "a dragon snaps round"); Check(Flames[7] > 4.f && Flames[8] > 15.f, "a pass has no fire");
}
int main(int Count, char** Words)
{
	std::setvbuf(stdout, nullptr, _IOLBF, 0); const bool bSiege = Count > 1 && !std::strcmp(Words[1], "siege"); Town::SelectSiege(bSiege); std::printf(bSiege ? "siege\n" : "open battle\n"); if (bSiege) Siege(); else Open();
	std::printf(Failed ? "%d checks failed\n" : "all good\n", Failed); return Failed ? 1 : 0;
}
