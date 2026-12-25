// The space round the player in a press, what men killed by fire do before they fall, the habits of men at rest, and the poses that
// tell the renderer how each soldier moved. Build with every Core/*.cpp.
#undef NDEBUG
#include "StrandSim.h"
#include "StrandHeroes.h"
#include "StrandTrail.h"
#include "StrandFigure.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <set>
using namespace Strand;

static void Trail()
{
	// A joint turned and shifted somehow, on a man of odd height who has walked and turned since.
	const float Then[12] = {.8f, 0, .6f, .2f, 0, 1, 0, 1.1f, -.6f, 0, .8f, .3f}, Tall = .97f, Yaw = 1.1f, Was = .8f;
	const FVec Now{10.f, 2.f, -4.f}, Old{9.9f, 2.02f, -4.06f}, P{.3f, 1.2f, .1f};
	float Out[12]; TrailPose(Then, Out, 1, Old.X - Now.X, Old.Y - Now.Y, Old.Z - Now.Z, Yaw, Was - Yaw, Tall);
	auto Place = [&](const float* M, float Heading, FVec At)
	{
		const float X = (M[0] * P.X + M[1] * P.Y + M[2] * P.Z + M[3]) * Tall, Y = (M[4] * P.X + M[5] * P.Y + M[6] * P.Z + M[7]) * Tall, Z = (M[8] * P.X + M[9] * P.Y + M[10] * P.Z + M[11]) * Tall;
		const float S = std::sin(Heading), C = std::cos(Heading); return At + FVec{X * C + Z * S, Y, -X * S + Z * C};
	};
	assert((Place(Out, Yaw, Now) - Place(Then, Was, Old)).Length() < 1.e-5f);
}
static void Habits()
{
	int Kinds[3] = {}, Same = 0; std::set<int> Phases;
	for (int I = 0; I < 400; ++I)
	{
		float At, Next; const int H = HabitOf(I, 100.f, 9.f, At); ++Kinds[H]; assert(At >= 0.f && At < 1.f); Phases.insert(int(At * 40.f));
		Same += H == HabitOf(I + 1, 100.f, 9.f, Next) && std::fabs(At - Next) < .05f;
	}
	std::printf("habits %d %d %d, neighbours alike %d of 400\n", Kinds[0], Kinds[1], Kinds[2], Same);
	assert(Kinds[0] > 60 && Kinds[1] > 60 && Kinds[2] > 60 && Phases.size() > 35 && Same < 40);
}
static void Fire()
{
	FBattle B(3, .2f); int V = -1; for (int I = 0; I < B.Count; ++I) if (B.Side[I] == 1) { V = I; break; }
	std::vector<float> X(B.X), Z(B.Z); const int Kills = B.Burn(B.X[V], B.Z[V], 6.f, 2.f, 0, false); int Upright = 0; assert(Kills > 12);
	std::set<int> Ends; float Far = 0; int Early = 0;
	for (int F = 0; F < 60 * 5; ++F)
	{
		B.Step(1.f / 60); int Down = 0, Lost = 0; for (int I = 0; I < B.Count; ++I) if (B.Dead[I] > 0.f) { ++Lost; Down += B.Falling(I); }
		if (F == 0) Upright = Lost - Down;
		if (F == 40) Early = Down;
	}
	for (int I = 0; I < B.Count; ++I) if (B.Dead[I] > 0.f) { assert(B.Falling(I) && std::isfinite(B.X[I])); Far = std::max(Far, std::hypot(B.X[I] - X[I], B.Z[I] - Z[I])); Ends.insert(int((B.Fall[I] + 3.15f) * 2.f)); }
	std::printf("fire: %d lost, %d still upright at first, %d down after .7 s, the furthest ran %.1f m, %d directions\n", Kills, Upright, Early, Far, int(Ends.size()));
	assert(Upright * 2 > Kills && Early < Kills && Far > 2.f && Far < 14.f && Ends.size() > 6);
}
static void Space()
{
	FBattle B(5, .2f); const int S = 0; int C = -1; for (int U = 0; U < int(B.Companies.size()); ++U) if (B.Companies[U].Side == S && B.Companies[U].Arm != Bow && B.Companies[U].Men > 20) { C = U; break; }
	assert(C >= 0); const int Man = B.Companies[C].First + B.Companies[C].Men / 2; int Ahead = 0, Samples = 0; float Nearest = 9.f;
	const float X = B.X[Man], Z = B.Z[Man], Yaw = B.Yaw[Man]; B.PlacePlayer(X, Z, S);
	for (int F = 0; F < 60 * 6; ++F)
	{
		B.PlacePlayer(X, Z, S); B.Yaw[B.Player] = Yaw; B.Step(1.f / 60); B.Events.clear(); if (F < 180) continue; ++Samples;
		for (int I = 0; I < B.Count; ++I) if (B.Side[I] == S && B.Dead[I] <= 0.f && !B.Out[I])
		{
			const float A = B.X[I] - X, D = B.Z[I] - Z, L = std::hypot(A, D); if (L > 4.f || (A * std::sin(Yaw) + D * std::cos(Yaw)) < .8f * L) continue;
			Nearest = std::min(Nearest, L); Ahead += L < 1.4f;
		}
	}
	std::printf("friends ahead of the player: nearest %.2f m, closer than 1.4 m on %d of %d frames\n", Nearest, Ahead, Samples); assert(Ahead == 0);
}
// Enemies who stand idle see what is before them and hear someone who runs, but not a quiet man behind them.
static void Awareness()
{
	FBattle B(5, .2f); int C = -1; for (int U = 0; U < int(B.Companies.size()); ++U) if (B.Companies[U].Side == Holder && B.Companies[U].Arm != Bow && B.Companies[U].Line == InMarket) C = U;
	assert(C >= 0); const FCompany& U = B.Companies[C]; for (int F = 0; F < 60; ++F) B.Step(1.f / 30);
	// the last man of the company, seen from outside it
	auto Stand = [&](float Ahead) { int Edge = -1; float Best = -1e9f; const float SX = std::sin(U.Yaw), SZ = std::cos(U.Yaw), Way = Ahead > 0 ? 1.f : -1.f; for (int I = U.First; I < U.First + U.Men; ++I) { const float D = (B.X[I] * SX + B.Z[I] * SZ) * Way; if (D > Best) { Best = D; Edge = I; } } B.PlacePlayer(B.X[Edge] + SX * Ahead, B.Z[Edge] + SZ * Ahead, Attacker); B.VX[B.Player] = B.VZ[B.Player] = 0; return Edge; };
	auto Watch = [&](float Seconds) { const float X = B.X[B.Player], Z = B.Z[B.Player]; int On = 0; for (int F = 0; F < int(Seconds * 30); ++F) { B.PlacePlayer(X, Z, Attacker); B.Step(1.f / 30); B.Events.clear(); } for (int I = U.First; I < U.First + U.Men; ++I) { const float A = X - B.X[I], D = Z - B.Z[I], L = std::hypot(A, D); On += L < 12.f && std::sin(B.Yaw[I]) * A + std::cos(B.Yaw[I]) * D > .8f * L; } return On; };
	Stand(-3.f); const int Behind = Watch(1.5f); int Hunters = 0; for (int I = 0; I < B.Count; ++I) Hunters += B.Target[I] == B.Player;
	Stand(6.f); const int Before = Watch(1.5f);
	std::printf("facing the player: %d when he stands behind them, %d when he stands before them; %d went for his back\n", Behind, Before, Hunters); assert(Before > 5 && Behind < Before / 2 && Hunters == 0);
}
// The player walks and runs straight through the ranks of his own side. They must part for him.
static void Ranks()
{
	int Knight = -1; for (int I = 0; I < 7; ++I) if (Heroes[I].Kind == EHeroKind::Blade && Heroes[I].Side == 0) { Knight = I; break; }
	assert(Knight >= 0);
	for (const bool bRun : {false, true})
	{
		float Along = 0, Free = 0, Closest = 9, Touched = 0; int Frames = 0, Walks = 0, Met = 0;
		// Each way twice, the first time with nobody there.
		for (int Try = 0; Try < 6; ++Try) for (const bool bAlone : {true, false})
		{
			FBattle B(20 + Try, .1f); FFighter F(B, Heroes[Knight]); FDragon Foe(1); Foe.Pos = {0, 900, -2000};
			// The densest place of his own side.
			float X = 0, Z = 0; int Most = 0;
			for (int I = 0; I < B.Count; I += 7) if (B.Side[I] == 0 && !B.Out[I] && I != B.Player) { int N = 0; B.Near(B.X[I], B.Z[I], 4.f, [&](int K, float) { N += B.Side[K] == 0; }); if (N > Most) { Most = N; X = B.X[I]; Z = B.Z[I]; } }
			const float Way = Try * 1.0472f, S = std::sin(Way), C = std::cos(Way);
			F.Pos = {X - S * 9.f, HeightAt(X - S * 9.f, Z - C * 9.f), Z - C * 9.f}; F.LookYaw = F.Yaw = Way;
			FHeroInput In; In.Forward = 1; In.bRun = bRun;
			if (bAlone) for (int I = 0; I < B.Count; ++I) if (I != B.Player) B.Out[I] = 1;
			const FVec From = F.Pos; Walks += !bAlone;
			for (int I = 0; I < int((bRun ? 3.f : 5.f) * 60); ++I)
			{
				F.Update(1 / 60.f, In, Foe); B.Step(1 / 60.f); B.Events.clear(); if (bAlone) continue; ++Frames;
				float Next = 9; B.Near(F.Pos.X, F.Pos.Z, 2.f, [&](int K, float D) { if (K != B.Player && B.Side[K] == 0) Next = std::min(Next, std::sqrt(D)); });
				Closest = std::min(Closest, Next); Touched += Next < .82f; Met += Next < 1.9f;
			}
			(bAlone ? Free : Along) += (F.Pos.X - From.X) * S + (F.Pos.Z - From.Z) * C;
		}
		std::printf("%s through his own ranks: %.1f of %.1f m, touching somebody %.0f%% of the time with men beside him %.0f%%, closest %.2f m\n", bRun ? "running" : "walking", Along / Walks, Free / Walks, 100 * Touched / Frames, 100.f * Met / Frames, Closest);
		if (!std::getenv("LOOK")) { assert(Met > Frames / 8); assert(Along > .85f * Free); assert(Touched < .2f * Frames); }
	}
}
int main() {
	Ranks(); Trail(); Habits(); Fire(); Space(); Awareness(); std::puts("press OK"); }
