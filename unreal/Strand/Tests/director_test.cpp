// Runs the opening, the moments and both endings without Unreal:
//   c++ -std=c++17 -O2 -I../Source/Strand/Core director_test.cpp ../Source/Strand/Core/Strand{Sim,Heroes,Ground,Director}.cpp -o director_test && ./director_test
#include "StrandDirector.h"
#include <cstdio>
#include <memory>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)

static FPlayerView Seen(const FFighter* F, const FDragon* D, int Side)
{
	FPlayerView P; P.Side = Side; P.bRider = !F; P.Pos = F ? F->Pos : D[Side].Pos; P.Yaw = F ? F->LookYaw : D[Side].Yaw; const FVec L = Heading(P.Yaw, -0.06f);
	P.Play = {P.Pos + L * (F ? -4.7f : -34.f) + FVec{0, F ? 2.15f : 8.5f, 0}, L, 66.f}; return P;
}
static void Sane(const FDirector& Q, const FBattle& B, FView& Last, bool& bHad, float Dt)
{
	const FVec& E = Q.View.Eye; CHECK(std::isfinite(E.X) && std::isfinite(E.Y) && std::isfinite(E.Z) && std::fabs(Q.View.Look.Length() - 1.f) < 0.01f && Q.View.Fov > 20.f && Q.View.Fov < 100.f);
	CHECK(E.Y > HeightAt(E.X, E.Z) + 0.2f && E.Y > B.Tide + 0.2f); float X = E.X, Z = E.Z; CHECK(E.Y > BridgeDeck || !PierPush(X, Z, 0.2f));
	if (bHad && !Q.bCut) { const float Step = (E - Last.Eye).Length(), Turn = std::acos(std::clamp(Q.View.Look.Dot(Last.Look), -1.f, 1.f)); if (Step > 60.f * Dt || Turn > 3.f * Dt) { std::printf("jump of %.2f m and %.2f rad, %.2f s into scene %d\n", Step, Turn, Q.Clock, int(Q.Scene)); ++Failures; } }
	Last = Q.View; bHad = true;
}
int main()
{
	const float Dt = 1.f / 60;
	for (const FHero& H : Heroes)
	{
		FBattle B(3, 0.25f); FDragon D[2] = {FDragon(0), FDragon(1)}; std::unique_ptr<FFighter> F; if (H.Kind != EHeroKind::Rider) F = std::make_unique<FFighter>(B, H);
		FDirector Q; Q.Open(); FView Last; bool bHad = false; int Cuts = 0, Horns = 0; float Held = 0;
		for (int I = 0; I < 60 * 40 && Q.Scene == EScene::Opening; ++I) { if (!Q.Holding()) B.Step(Dt); else Held += Dt; for (int S = 0; S < 2; ++S) if (F || S != H.Side) D[S].Pilot(B, Dt, D[1 - S], false); else D[S].Fly(B, Dt, D[S].Yaw, 0.f, 0.5f, false, true); Q.Update(Dt, B, D[1], Seen(F.get(), D, H.Side)); B.Events.clear(); Cuts += Q.bCut; Horns += Q.bHorn; Sane(Q, B, Last, bHad, Dt); }
		CHECK(Q.Scene == EScene::None && Cuts == 5 && Horns == 1 && std::fabs(Held - FDirector::HornAt) < 0.1f && B.Time > 3.f);
	}
	{ FDirector Q; Q.Open(); FBattle B(1, 0.1f); FDragon D[2] = {FDragon(0), FDragon(1)}; for (int I = 0; I < 90; ++I) Q.Update(Dt, B, D[1], Seen(nullptr, D, 0)); Q.Skip(); CHECK(Q.bHorn && !Q.Holding() && !Q.HasCamera()); Q.Update(Dt, B, D[1], Seen(nullptr, D, 0)); CHECK(Q.bHorn); Q.Update(Dt, B, D[1], Seen(nullptr, D, 0)); CHECK(!Q.bHorn); }
	for (int Case = 0; Case < 8; ++Case)
	{      // each ending, for either side, on foot, in the air and with the player down
		const int Side = Case & 1; const bool bWon = Case & 2, bDown = Case >= 4; FBattle B(2, 0.15f); FDragon D[2] = {FDragon(0), FDragon(1)}; FFighter F(B, Heroes[size_t(Side) * 4]); FDirector Q; for (int I = 0; I < 60 * 60; ++I) { B.Step(Dt); B.Events.clear(); }
		B.Winner = bWon ? Side : 1 - Side; B.WonAt = B.Time; FView Last; bool bHad = false; float For = 0; while (!Q.bOver && For < 40.f) { B.Step(Dt * Q.Slow); FPlayerView Me = Seen(bDown || (Case & 3) != 3 ? &F : nullptr, D, Side); Me.bDown = bDown; Q.Update(Dt, B, D[1], Me); B.Events.clear(); Sane(Q, B, Last, bHad, Dt); For += Dt; }
		CHECK(Q.bOver && Q.Scene == (bWon ? EScene::Won : EScene::Lost) && For > (bDown ? 11.9f : 15.9f) && For < 16.2f);
	}
	for (int Side = 0; Side < 2; ++Side)
	{
		FBattle B(5, 0.3f); FDragon D[2] = {FDragon(0), FDragon(1)}; FFighter F(B, Heroes[size_t(Side) * 4]); FDirector Q; int Count[size_t(EMoment::Count)] = {}; const float Told[] = {100.f, 130.f, 131.f, 170.f, 171.f, 200.f}; size_t Next = 0; float Quiet = 0; FView Last; bool bHad = false; float Longest = 0, SlowFor = 0;
		while (!Q.bOver && B.Time < 900.f)
		{
			const bool bScene = Q.HasCamera(); const float T = Dt * Q.Slow; if (!Q.Holding()) B.Step(T); for (int S = 0; S < 2; ++S) D[S].Pilot(B, T, D[1 - S], false);
			if (!bScene) { FHeroInput In; const int N = B.NearestFoe(F.Pos.X, F.Pos.Z, Side, 60.f); if (N >= 0) { const float A = B.X[N] - F.Pos.X, C = B.Z[N] - F.Pos.Z; In.LookYaw = std::atan2(A, C) - F.LookYaw; In.Forward = std::hypot(A, C) > 1.8f; In.bAttack = true; } else In.Forward = B.Time > 40.f && std::fabs(F.Pos.X) > 12.f ? 1.f : 0.f; F.Health = F.Hero.Health; F.Update(T, In, D[1 - Side]); }
			constexpr EMoment What[] = {EMoment::Postern, EMoment::Leader, EMoment::Leader, EMoment::Betrayal, EMoment::Gate, EMoment::Crossing};      // what the rules will report. The second fallen commander is not told again
			if (Next < std::size(Told) && B.Time >= Told[Next] && !Q.HasCamera()) { Q.Happen(What[Next], {-300.f, 0.f, 0.f}, 1); ++Next; }
			Q.Update(Dt, B, D[1], Seen(&F, D, Side)); B.Events.clear(); Quiet += Q.Hush * Dt; if (Q.bMoment) { ++Count[int(Q.Moment)]; std::printf("  side %d, %5.1f s: %s\n", Side, double(B.Time), std::array<const char*, 8>{"contact", "a line breaks", "the postern", "a commander falls", "Tessarion", "the betrayal", "the gate", "the ford"}[size_t(Q.Moment)]); }
			if (Q.HasCamera()) { Sane(Q, B, Last, bHad, Dt); Longest += Dt; } else if (Q.Slow < 1.f) SlowFor += Dt;
		}
		CHECK(Q.bOver && B.Winner >= 0 && (Q.Scene == EScene::Won) == (B.Winner == Side)); CHECK(std::fabs(Longest - FDirector::ClosingEnds) < 0.2f); CHECK(Count[0] == 1 && Count[1] >= 1 && Count[4] <= 1); for (int M : {2, 3, 5, 6, 7}) CHECK(Count[M] == 1); CHECK(SlowFor > 1.6f && SlowFor < 3.6f); CHECK(Quiet > 1.f && Quiet < 2.2f);
		std::printf("side %d saw the battle %s at %.0f s\n", Side, Q.Scene == EScene::Won ? "won" : "lost", double(B.WonAt));
	}
	std::printf("%d failures\n", Failures); return Failures ? 1 : 0;
}
