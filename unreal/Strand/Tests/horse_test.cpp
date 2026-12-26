// Rides the horses without Unreal:  c++ -std=c++17 -O2 -I../Source/Strand/Core horse_test.cpp ../Source/Strand/Core/*.cpp -o horse_test && ./horse_test
// With no argument it checks one horse; with a seed it runs a mounted battle:  ./horse_test 1
#include "StrandSaddle.h"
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

// a player who finds a horse, rides at the enemy, fights, gets down, and loses the horse
static void Saddle(int Hero)
{
	auto P = std::make_unique<FBattle>(3u, 1.f); FBattle& B = *P; auto Foe = std::make_unique<FDragon>(1 - Heroes[Hero].Side); FFighter F(B, Heroes[Hero]); FCavalry C; C.Muster(60, 3); FSaddle S; S.Muster(F, 5); F.Pos.X = -60; F.Pos.Z = Heroes[Hero].Side == Attacker ? 235.f : 432.f; S.Horse.Place(F.Pos.X + 4, F.Pos.Z, 0);
	FHeroInput In; FSaddleAsk Ask; const auto Run = [&](float Seconds, const auto& Each) { for (int I = 0; I < int(Seconds * 60); ++I) { S.Step(B, F, C, *Foe, In, Ask, Dt); Ask.bMount = Ask.bWhistle = false; In.bDodge = false; CHECK(std::isfinite(F.Pos.X + F.Pos.Z + F.LookYaw + S.Horse.Yaw)); Each(); } }; const auto None = [] {};
	// A waiting horse cannot swallow the first-person camera when walking into its flank.
	S.Horse.Place(F.Pos.X + 1.2f, F.Pos.Z, 0);
	F.LookYaw = F.Yaw = 1.5707963f; In.Forward = 1.f;
	Run(.45f, [&] { CHECK(S.Horse.X - F.Pos.X > .90f); });
	In.Forward = 0.f;
	Ask.bWhistle = true; Run(2.f, None); CHECK(S.Offer == 0); if (S.Offer < 0) std::printf("  horse at %.1f %.1f, player %.1f %.1f\n", S.Horse.X, S.Horse.Z, F.Pos.X, F.Pos.Z);
	Ask.bMount = true; FVec Was = F.Pos; float Leap = 0; Run(2.f, [&] { Leap = std::max(Leap, std::hypot(F.Pos.X - Was.X, F.Pos.Z - Was.Z)); Was = F.Pos; }); CHECK(S.InSaddle()); CHECK(Leap < .75f);
	In.Forward = 1; Run(4.f, None); CHECK(S.Horse.Move == EHorseMove::Trot); In.bRun = true; Run(4.f, None); CHECK(S.Horse.Move == EHorseMove::Gallop && S.Horse.Speed > 9.f); std::printf("hero %d: gallops at %.1f m/s, ", Hero, S.Horse.Speed);
	In.bRun = false; In.bDodge = true; float Top = 0; Run(1.2f, [&] { Top = std::max(Top, S.Horse.Up); }); CHECK(Top > .5f); In.Right = 1; const float Yaw = S.Horse.Yaw; Run(1.f, None); CHECK(std::sin(S.Horse.Yaw - Yaw) < -.2f); In.Right = 0;      // to the right is clockwise
	In.Forward = -1; Run(4.f, None); CHECK(S.Horse.Speed < 0.f); In.Forward = 0; Run(1.f, None); CHECK(std::fabs(S.Horse.Speed) < .3f); Ask.bBrake = true; Run(.1f, None); CHECK(S.Horse.Move == EHorseMove::Rear); Ask.bBrake = false; Run(3.f, None);
	// put an enemy at each side and strike
	int Hits = 0; for (int Left = 0; Left < 2; ++Left) { int K = -1; for (int I = 0; I < B.Count && K < 0; ++I) if (B.Side[I] != F.Hero.Side && !B.Out[I] && B.Dead[I] == 0.f && B.Company[I] >= 0) K = I; const float To = S.Horse.Yaw + (Left ? 1.2f : -1.2f); B.X[K] = S.Horse.X + std::sin(To) * 1.9f; B.Z[K] = S.Horse.Z + std::cos(To) * 1.9f; B.Y[K] = HeightAt(B.X[K], B.Z[K]); B.Step(1e-4f); F.LookYaw = To; In.bAttack = true; bool bSide = false; Run(.7f, [&] { Hits += F.bLanded || F.bLoosed; bSide |= S.Strike > 0 && S.bLeft == bool(Left); }); In.bAttack = false; Run(.5f, [&] { Hits += F.bLoosed; }); if (F.Hero.Kind != EHeroKind::Bow) CHECK(bSide); }
	std::printf("%d blows landed, ", Hits); CHECK(Hits >= 1);
	Ask.bMount = true; Run(2.5f, None); CHECK(!S.Mounted()); CHECK(std::hypot(F.Pos.X - S.Horse.X, F.Pos.Z - S.Horse.Z) < 1.2f); In.Forward = 1; Was = F.Pos; Run(1.f, None); CHECK(std::hypot(F.Pos.X - Was.X, F.Pos.Z - Was.Z) > .8f); In.Forward = 0;
	Ask.bWhistle = true; Run(3.f, None); Ask.bMount = true; Run(2.f, None); CHECK(S.InSaddle()); In.Forward = 1; In.bRun = true; Run(3.f, None); int Blows = 0; while (S.InSaddle() && F.Dead == 0.f && Blows < 60) { B.OnPlayerHit(.4f, 0.f, 1.f); F.Health = Heroes[Hero].Health; ++Blows; Run(.05f, None); } CHECK(S.State == EMount::Thrown && S.Horse.IsDown()); std::printf("horse down after %d blows, ", Blows); In = {}; Run(2.f, None); CHECK(!S.Mounted() && F.Dead == 0.f);
	Ask.bWhistle = true; Run(9.f, None); CHECK(S.Offer == 0); Ask.bMount = true; Run(2.f, None); CHECK(S.InSaddle()); const int Falls = F.Falls; for (int I = 0; I < 80 && S.Mounted(); ++I) { S.Horse.Health = 1; B.OnPlayerHit(.5f, 1.f, 0.f); Run(.02f, None); } CHECK(!S.Mounted() && F.Falls == Falls + 1); Run(7.f, None); CHECK(F.Dead == 0.f && !S.Horse.IsDown()); std::puts("killed and back");
	S.Leave(B);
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
	if (ArgC < 2) { OneHorse(); for (int H = 0; H < 8; ++H) if (Heroes[H].Kind != EHeroKind::Rider) Saddle(H); } for (int I = 1; I < ArgC; ++I) Battle(uint32_t(std::atoi(ArgV[I])));
	std::puts(Failures ? "FAILED" : "all good"); return Failures != 0;
}
