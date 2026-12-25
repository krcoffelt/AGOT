// Rides the horses without Unreal:  c++ -std=c++17 -O2 -I../Source/Strand/Core horse_test.cpp ../Source/Strand/Core/*.cpp -o horse_test && ./horse_test
// With no argument it checks one horse; with a seed it runs a mounted battle:  ./horse_test 1
#include "StrandHorse.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <memory>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)
static constexpr float Dt = 1.f / 60;

static void OneHorse()
{
	FHorse H; FHorseAsk Go; Go.WayZ = 1; H.Place(-150, -160, 0); float T = 0;
	while (H.Speed < 6.3f && T < 9) { H.Step(Go, Dt, 0); T += Dt; } CHECK(T > 1.2f && T < 4.f); CHECK(H.Move == EHorseMove::Canter);
	Go.bUrge = true; for (int I = 0; I < 240; ++I) H.Step(Go, Dt, 0); CHECK(H.Move == EHorseMove::Gallop && H.Speed > 10.5f && H.Wind < 1.f); std::printf("canter after %.1f s, gallop %.1f m/s\n", T, H.Speed);
	{      // a gallop turns wide, a walk turns tight
		FHorse A = H; FHorseAsk Side; Side.WayX = 1; Side.bUrge = true; for (int I = 0; I < 30; ++I) A.Step(Side, Dt, 0); CHECK(A.Spin > .2f && A.Spin < .75f && A.Lean > .1f);
	}
	{      // jumps clear the ground and comes down again running
		FHorse A = H; FHorseAsk J = Go; J.bJump = true; float Top = 0; A.Step(J, Dt, 0); CHECK(A.Move == EHorseMove::Jump); for (int I = 0; I < 90; ++I) { A.Step(Go, Dt, 0); Top = std::max(Top, A.Up); } CHECK(Top > .5f && A.Up == 0.f && A.Move != EHorseMove::Jump && A.Speed > 6.f);
	}
	{      // a hard stop from the gallop takes room, then the horse stands; it can back and rear
		FHorse A = H; FHorseAsk B; B.bBrake = true; const float From = A.Z; A.Step(B, Dt, 0); CHECK(A.Move == EHorseMove::Stop); for (int I = 0; I < 200; ++I) A.Step(B, Dt, 0); CHECK(A.Speed == 0.f && A.Z - From > 5.f && A.Z - From < 16.f); std::printf("stops in %.1f m\n", A.Z - From);
		CHECK(A.Move == EHorseMove::Idle); B.WayZ = -1; const float Z = A.Z; for (int I = 0; I < 180; ++I) A.Step(B, Dt, 0); CHECK(A.Move == EHorseMove::Back && A.Z < Z - 1.f);
		FHorse R; R.Place(0, 100, 0); FHorseAsk Up; Up.bRear = true; R.Step(Up, Dt, 0); CHECK(R.Move == EHorseMove::Rear); Up.bRear = false; for (int I = 0; I < 200; ++I) R.Step(Up, Dt, 0); CHECK(R.Move == EHorseMove::Idle);
	}
	{      // turns about on the spot, to the side it was asked
		FHorse A; A.Place(0, 100, 0); FHorseAsk L; L.WayX = 1; A.Step(L, Dt, 0); for (int I = 0; I < 20; ++I) A.Step(L, Dt, 0); CHECK(A.Spin > 0 && A.Move == EHorseMove::TurnL); for (int I = 0; I < 200; ++I) A.Step(L, Dt, 0); CHECK(std::fabs(A.Yaw - 1.5708f) < .1f);
	}
	{      // no horse goes through the town wall, and the open gate lets it by
		for (int Shut = 0; Shut < 2; ++Shut)
		{
			FHorse A; A.Place(0, 600, 0); FHorseAsk N; N.WayZ = 1; const unsigned Open = Shut ? 0u : 1u << Town::MainGate; bool bStuck = false; float Far = 0; for (int I = 0; I < 60 * 9; ++I) { A.Step(N, Dt, Open); Far = std::max(Far, A.Z); bStuck |= A.bBlocked; }
			std::printf("gate %s: reached z %.1f\n", Shut ? "shut" : "open", Far); if (Shut) CHECK(bStuck && Far < 634.f); else CHECK(Far > 640.f);
		}
		for (float A0 = -3.f; A0 < 3.f; A0 += .37f) { FHorse A; A.Place(-60, 600, A0); FHorseAsk N; N.WayX = std::sin(A0); N.WayZ = std::cos(A0); N.bUrge = true; for (int I = 0; I < 900; ++I) { A.Step(N, Dt, 0); const float PX = A.X, PZ = A.Z; float QX = PX, QZ = PZ; CHECK(std::isfinite(A.X + A.Z + A.Y + A.Yaw + A.Lean)); if (Town::Push(QX, QZ, .1f, 0)) { CHECK(std::hypot(QX - PX, QZ - PZ) < .5f); } } }
	}
	{      // the clip never jumps: a loop goes round, a change of gait fades
		FHorse A; A.Place(0, 100, 0); FHorseAsk N; float Last = 0; EHorseMove Was = A.Move; for (int I = 0; I < 3000; ++I) { N.WayZ = .5f + .5f * std::sin(I * .004f); N.WayX = std::sin(I * .0013f); A.Step(N, Dt, 0); if (A.Move == Was) { float D = A.At - Last; D -= std::round(D); CHECK(std::fabs(D) < .06f); } else CHECK(A.Mix < .2f); Last = A.At; Was = A.Move; }
	}
}

static void Battle(uint32_t Seed)
{
	auto P = std::make_unique<FBattle>(Seed, 1.f); FBattle& B = *P; FCavalry C; C.Muster(60, Seed); int Did[6] = {}; double Spent = 0, Worst = 0, Foot = 0; int Frames = 0, Stuck = 0;
	const int Was[2] = {B.Alive[0], B.Alive[1]};
	for (int I = 0; I < 30 * 240; ++I)
	{
		const auto T0 = std::chrono::steady_clock::now(); B.Step(1.f / 30); const auto T = std::chrono::steady_clock::now(); C.Step(B, 1.f / 30); const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T).count(); Foot += std::chrono::duration<double, std::milli>(T - T0).count(); Spent += Ms; Worst = std::max(Worst, Ms); ++Frames;
		for (const FRideEvent& E : C.Events) ++Did[int(E.Type)];
		C.Events.clear(); B.Events.clear();
		for (const FRider& R : C.Riders) { CHECK(std::isfinite(R.Horse.X + R.Horse.Z + R.Horse.Yaw)); if (R.Horse.bBlocked && R.Fights()) ++Stuck; if (Failures > 20) return; }
		if (I % 900 == 899) { int L[2] = {}; for (const FRider& R : C.Riders) L[R.Side] += R.Fights(); std::printf("  %3d s  foot %d %d  riders %d %d  states", I / 30 + 1, B.Alive[0], B.Alive[1], L[0], L[1]); for (const FSquadron& U : C.Squadrons) std::printf(" %d@%.0f,%.0f", int(U.State), U.X, U.Z); std::puts(""); }
	}
	std::printf("seed %u: trampled %d lance %d horses down %d riders down %d reared %d charges %d; %.3f ms a step (worst %.2f; foot %.2f), blocked %.1f%%\n", Seed, Did[0], Did[1], Did[2], Did[3], Did[4], Did[5], Spent / Frames, Worst, Foot / Frames, 100. * Stuck / (Frames * double(C.Riders.size())));
	CHECK(Did[5] >= 2); CHECK(Did[0] + Did[1] > 20); CHECK(Spent / Frames < 1.); CHECK(B.Alive[0] <= Was[0] && B.Alive[1] <= Was[1]);
}

int main(int ArgC, char** ArgV)
{
	if (ArgC < 2) OneHorse(); for (int I = 1; I < ArgC; ++I) Battle(uint32_t(std::atoi(ArgV[I])));
	std::puts(Failures ? "FAILED" : "all good"); return Failures != 0;
}
