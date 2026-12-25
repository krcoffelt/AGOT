// Checks what each playable character does to the men around him:
//   c++ -std=c++17 -O2 -I../Source/Strand/Core deeds_test.cpp ../Source/Strand/Core/StrandDeeds.cpp -o deeds_test && ./deeds_test
#include "StrandDeeds.h"
#include <cmath>
#include <cstdio>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)
static bool Same(const FTouch& A, const FTouch& B) { return std::fabs(A.Heart - B.Heart) < 1e-5f && std::fabs(A.Skill - B.Skill) < 1e-4f && std::fabs(A.Haste - B.Haste) < 1e-4f && std::fabs(A.Volley - B.Volley) < 1e-4f && A.Floor == B.Floor && A.Quarry == B.Quarry && A.bCharge == B.bCharge && A.bBrace == B.bBrace && A.bReturn == B.bReturn; }
int main()
{
	const FTouched Friend{10, 0, 0, false, true, false}, Bows{10, 0, 0, true, false, false}, Enemy{10, 0, 1, false, false, false}, Broken{10, 0, 0, false, false, true}, Far{900, 0, 0, false, true, false};
	{ const FDeeds None; CHECK(Same(None.Touch(Friend), FTouch()) && None.Pressure() == 0.f); }
	FTouch Calls[8][4];
	for (int H = 0; H < 8; ++H)
	{
		FDeeds D(H, 0); D.Update(0.1f, 0, 0, 0, true); const FTouch Quiet = D.Touch(Friend); CHECK(Quiet.Heart > 0.f && D.Touch(Enemy).Heart < 0.f && Same(D.Touch(Far), FTouch()) && !D.Use(0, 0));
		D.Kill(H == 3 || H == 7 ? 400 : 30); CHECK(D.Renown > 0.7f && D.Touch(Friend).Heart > Quiet.Heart * 1.5f && D.Pressure() > 0.f);      // doing well is felt
		for (int I = 0; I < 900; ++I) D.Update(0.1f, 0, 0, 0, true); CHECK(D.CanUse() && D.Renown < 0.1f && D.Pressure() == 0.f); CHECK(D.Use(50, 0, 7) && D.Working() && !D.Use(50, 0));
		Calls[H][0] = D.Touch(Friend); Calls[H][1] = D.Touch(Bows); Calls[H][2] = D.Touch(Enemy); Calls[H][3] = D.Touch(Broken);
		D.Update(0.1f, 0, 0, 1, false); CHECK(!D.Working() && Same(D.Touch(Friend), FTouch()));      // when he falls it stops
	}
	for (int A = 0; A < 8; ++A) for (int B = A + 1; B < 8; ++B) { bool bAlike = true; for (int K = 0; K < 4; ++K) bAlike = bAlike && Same(Calls[A][K], Calls[B][K]); CHECK(!bAlike); }      // no two of them are the same
	CHECK(Calls[0][0].bCharge && Calls[0][0].Floor > 0.f && Calls[1][0].bBrace && Calls[2][1].Quarry == 7 && Calls[2][0].Quarry == -1 && Calls[3][2].Heart < -0.04f && Calls[4][3].bReturn && Calls[5][0].bCharge && Calls[6][1].Volley > 2.f && Calls[7][0].bCharge);
	std::printf("%d failures.\n", Failures); return Failures ? 1 : 0;
}
