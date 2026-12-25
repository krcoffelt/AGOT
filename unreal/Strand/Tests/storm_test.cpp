// The storm of the wall in the open battle: ladders and ram come up with their bearers, men climb over, and the player can do the same.
#include "StrandHeroes.h"
#include "StrandSiege.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
using namespace Strand;
#define CHECK(x) do {if(!(x)) {std::printf("FAIL line %d %s\n",__LINE__,#x);return 1;}} while(0)
int main(int Argc,char** Argv)
{
	FBattle B(Argc > 1 ? std::atoi(Argv[1]) : 3, .5f); const FStorm& S = B.Storm; FDragon Foe(1);
	for (int K = 0; K <= FStorm::Many; ++K) CHECK(S.Bearer[size_t(K)] >= 0 && B.Companies[size_t(S.Bearer[size_t(K)])].Side == Attacker);
	for (int K = 0; K < FStorm::Many; ++K) { float X, Y, Z; S.Place(K, 1.f, X, Y, Z); CHECK(std::fabs(Y - HeightAt(X, Z)) < .02f && Town::Within(X, Z)); CHECK(S.Rise[size_t(K)] > 6.f && S.Rise[size_t(K)] < 11.f); }
	constexpr float Dt = 1.f / 20; int MostOver = 0, MostUp = 0; bool bRam = false, bPlayed = false; float RamWas = S.RamZ, LadderX[4], LadderZ[4]; for (int K = 0; K < 4; ++K) { LadderX[K] = S.Ladders[size_t(K)].X; LadderZ[K] = S.Ladders[size_t(K)].Z; }
	while (B.Winner < 0 && B.Time < 1300.f && B.Front < InMarket)
	{
		B.Step(Dt); B.Events.clear(); CHECK(std::fabs(S.RamZ - RamWas) < .6f); RamWas = S.RamZ;
		for (int K = 0; K < 4; ++K) { const FLadder& L = S.Ladders[size_t(K)]; CHECK(std::hypot(L.X - LadderX[K], L.Z - LadderZ[K]) < .5f); LadderX[K] = L.X; LadderZ[K] = L.Z; }
		MostOver = std::max(MostOver, S.Over); MostUp = std::max(MostUp, int(S.Climbs.size())); bRam |= S.RamCrew >= 6;
		for (const FStorm::FClimb& C : S.Climbs) { float X, Y, Z; S.Place(C.File, C.Rung, X, Y, Z); FRungs R; CHECK(C.Rung < .02f || B.Dead[C.Man] > 0.f || (B.OnRungs(C.Man, R) && std::fabs(B.Y[C.Man] - Y) < .01f)); }
		if (!bPlayed && S.Ladders[0].Raise >= 1.f)
		{
			bPlayed = true; FFighter F(B, Heroes[0]); F.Pos = {S.Ladders[0].X, 0, S.FootZ[0] - .5f}; F.LookYaw = F.Yaw = 0.f; FHeroInput In; In.Forward = 1.f; float High = 0; bool bRungs = false; int Steps = 0;
			for (; Steps < 900 && !Town::Within(F.Pos.X, F.Pos.Z - 1.f) && S.Ladders[0].Raise >= 1.f; ++Steps) { F.Update(Dt, In, Foe); F.Health = F.Hero.Health; bRungs |= B.Climbing(B.Player); High = std::max(High, F.Pos.Y); if (Steps % 2) B.Step(Dt); B.Events.clear(); }
			std::printf("player: %d steps, on the rungs %d, highest %.1f, at %.1f %.1f %.1f\n", Steps, int(bRungs), High, F.Pos.X, F.Pos.Y, F.Pos.Z); CHECK(bRungs && High > 9.f);
			for (int K = 0; K < 4; ++K) { LadderX[K] = S.Ladders[size_t(K)].X; LadderZ[K] = S.Ladders[size_t(K)].Z; } RamWas = S.RamZ;
		}
	}
	std::printf("line %d at %.0f s, most on the rungs %d, most over the wall %d, ladders thrown down %d, ram at the gate %d\n", B.Front, B.Time, MostUp, MostOver, S.Drops, int(bRam));
	CHECK(B.Front >= InMarket && bRam && bPlayed && MostOver > 15 && MostUp > 5); return 0;
}
