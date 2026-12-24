// Puts a captain in front of one situation at a time and checks what he does:
//   c++ -std=c++17 -O2 -I../Source/Strand/Core captain_test.cpp ../Source/Strand/Core/StrandCaptain.cpp -o captain_test && ./captain_test
#include "StrandCaptain.h"
#include <cstdio>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)
constexpr float East = 1.5708f, West = -1.5708f;
static FSighting At(int Side, float X, float Z) { FSighting S; S.Side = Side; S.X = X; S.Z = Z; S.Yaw = Side ? West : East; return S; }
static FMind Mind(float Bold, float Wary, float Sly) { FMind M; M.Temper = {Bold, Wary, Sly, 1.f}; return M; }
int main()
{
	const std::vector<FDanger> None;
	{ FMind M = Mind(.5f, .5f, .5f); const std::vector<FSighting> A{At(0, 0, 0)}; CHECK(Decide(0, A, None, M, 1).Plan == EPlan::Wait); }
	{ FMind M = Mind(.5f, .5f, .5f); const std::vector<FSighting> A{At(0, 0, 0), At(1, 200, 0), At(1, 260, 90)}; const FWill W = Decide(0, A, None, M, 1); CHECK(W.Plan == EPlan::Advance && W.Foe == 1 && W.Pace > 1.f && W.Pace < 3.f); }
	{      // a friend is already fighting the enemy ahead: a sly captain goes round, and once beside them he turns in
		FMind M = Mind(.5f, .2f, .9f); std::vector<FSighting> A{At(0, 0, 20), At(0, 60, 0), At(1, 75, 0)}; A[1].bFighting = A[2].bFighting = true; A[1].Foe = 2; A[2].Foe = 1; FWill W = Decide(0, A, None, M, 1); CHECK(W.Plan == EPlan::Flank && std::fabs(W.Z) > 15.f && W.Z > 0.f);
		A[0].X = 75; A[0].Z = 22; W = Decide(0, A, None, M, 2); CHECK(W.Plan == EPlan::Flank && W.X == 75.f && W.Z == 0.f);
	}
	{ FMind M = Mind(.5f, .6f, .3f); std::vector<FSighting> A{At(0, 0, 30), At(0, 50, 0), At(1, 65, 0)}; A[1].bFighting = A[2].bFighting = true; A[1].Foe = 2; A[2].Foe = 1; A[1].Morale = 0.3f; CHECK(Decide(0, A, None, M, 1).Plan == EPlan::Support); }
	{ FMind M = Mind(.5f, .3f, .3f); std::vector<FSighting> A{At(0, 0, 0), At(1, 40, 0)}; A[0].bSpear = true; A[1].VX = -3.7f; const FWill W = Decide(0, A, None, M, 1); CHECK(W.Plan == EPlan::Brace && W.Pace == 0.f && W.Open < 1.f); }
	{      // worn down, he steps back facing the enemy, then rallies, and does not run back and forth for ever
		FMind M = Mind(.3f, .7f, .3f); std::vector<FSighting> A{At(0, 0, 0), At(1, 15, 0)}; A[0].bFighting = A[1].bFighting = true; A[0].Morale = 0.3f; FWill W = Decide(0, A, None, M, 50); CHECK(W.Plan == EPlan::GiveGround && W.X < 0.f && std::cos(W.Yaw - East) > 0.9f);
		A[0].bFighting = false; A[0].X = -20; W = Decide(0, A, None, M, 59); CHECK(W.Plan == EPlan::Rally && W.Heart > 0.f); A[0].bFighting = true; A[0].X = 0; W = Decide(0, A, None, M, 72); CHECK(W.Plan == EPlan::Fight);
		FMind B = Mind(.9f, .7f, .3f); CHECK(Decide(0, A, None, B, 50).Plan == EPlan::Fight);
	}
	{ FMind M = Mind(.5f, .3f, .3f); std::vector<FSighting> A{At(0, 0, 0), At(1, 0, 18)}; A[0].bFighting = A[1].bFighting = true; const FWill W = Decide(0, A, None, M, 1); CHECK(W.Plan == EPlan::Fight && std::cos(W.Yaw) > 0.9f); }      // struck in the flank, he turns
	{      // a dragon coming straight on: out of its way, and not twice at once. One going the other way, or a friend's, is let be
		FMind M = Mind(.5f, .5f, .5f); const std::vector<FSighting> A{At(0, 0, 0), At(1, 200, 0)}; std::vector<FDanger> D{{90, 4, -40, 0, 1, 1, true}}; FWill W = Decide(0, A, D, M, 1); CHECK(W.Plan == EPlan::Scatter && W.Open > 1.5f && std::fabs(W.Z) > 20.f && std::fabs(W.X) < 5.f && W.Z < 0.f);
		CHECK(Decide(0, A, None, M, 7).Plan == EPlan::Rally); CHECK(Decide(0, A, D, M, 7.5f).Plan != EPlan::Scatter); FMind O = Mind(.5f, .5f, .5f); D[0].VX = 40; CHECK(Decide(0, A, D, O, 1).Plan != EPlan::Scatter); D[0].VX = -40; D[0].Side = 0; CHECK(Decide(0, A, D, O, 1).Plan != EPlan::Scatter);
	}
	{ FMind M = Mind(.8f, .3f, .3f), T = Mind(.1f, .3f, .3f); const std::vector<FSighting> A{At(1, 0, 0), At(0, -150, 0)}; const std::vector<FDanger> P{{-20, 25, 0, 0, 0.9f, 0, false}}; const FWill W = Decide(0, A, P, M, 1); CHECK(W.Plan == EPlan::Hunt && W.X == -20.f && W.Z == 25.f); CHECK(Decide(0, A, P, T, 1).Plan != EPlan::Hunt); CHECK(Decide(0, A, P, M, 12).Plan != EPlan::Hunt); }
	{      // horse riding at them: spears turn to face it and stand. Horse riding past is let be
		FMind M = Mind(.5f, .1f, .5f), O = M; std::vector<FSighting> A{At(0, 0, 0), At(1, 300, 0)}; A[0].bSpear = true; std::vector<FDanger> D{{0, 60, 0, -9, 1, 1, false, true}}; const FWill W = Decide(0, A, D, M, 1); CHECK(W.Plan == EPlan::Brace && W.Pace == 0.f && std::cos(W.Yaw) > 0.99f);
		D[0].VZ = 0; D[0].VX = 9; CHECK(Decide(0, A, D, O, 1).Plan == EPlan::Advance); CHECK(Decide(0, A, D, M, 6).Plan == EPlan::Advance);
	}
	{ FMind M = Mind(.5f, .5f, .5f); std::vector<FSighting> A{At(0, 0, 0), At(1, 110, 0), At(1, 120, 10), At(1, 20, 0)}; A[0].bBow = true; A[1].bFighting = true; A[3].bGone = true; CHECK(Decide(0, A, None, M, 1).Foe == 2); A[3].bGone = false; const FWill W = Decide(0, A, None, M, 2); CHECK(W.Plan == EPlan::GiveGround && W.X < 0.f); }
	std::printf("%d failures.\n", Failures); return Failures ? 1 : 0;
}
