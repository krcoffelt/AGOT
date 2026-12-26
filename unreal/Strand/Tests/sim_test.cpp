// Runs the battle without Unreal:  c++ -std=c++17 -O2 -I../Source/Strand/Core sim_test.cpp ../Source/Strand/Core/*.cpp -o sim_test && ./sim_test
// Whole battles take about a minute each; name the seeds to run:  ./sim_test 1   ./sim_test 2
#include "StrandHeroes.h"
#include "StrandGround.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <memory>
using namespace Strand;
static int Failures = 0;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); ++Failures; } } while (0)

static bool Sound(const FBattle& B)
{
	int Left[2] = {0, 0};
	for (int I = 0; I < B.Count; ++I)
	{
		if (!std::isfinite(B.X[I]) || !std::isfinite(B.Z[I]) || !std::isfinite(B.Yaw[I]) || std::fabs(B.X[I]) > HalfW || B.Z[I] < FieldZ0 || B.Z[I] > FieldZ1) return false;
		if (B.Dead[I] == 0.f) ++Left[B.Side[I]];
	}
	for (const FCompany& U : B.Companies) if (U.Claims < 0) return false;
	return Left[0] == B.Alive[0] && Left[1] == B.Alive[1];
}
int main(int ArgC, char** ArgV)
{
	std::vector<uint32_t> Seeds; for (int I = 1; I < ArgC; ++I) Seeds.push_back(uint32_t(std::atoi(ArgV[I]))); if (Seeds.empty()) Seeds = {1};
	Town::SelectSiege(false); CHECK(!Ground::Landmarks().empty());
	for (const auto& P : Ground::Landmarks())
	{
		CHECK(std::abs(P.X) > 140 || P.Z < 290 || P.Z > 620);      // none where the armies fight
		float X = P.X, Z = P.Z;
		CHECK(Ground::Clear(X, Z, 0.4f));
		CHECK(std::hypot(X - P.X, Z - P.Z) >= P.Radius + 0.4f);
		CHECK(!Ground::Clear(X, Z, 0.4f));
	}
	{
		FBattle B(1, 0.1f); const int S = 0; int V = -1; for (int I = 0; I < B.Count; ++I) if (B.Side[I] == 1) { V = I; break; }
		B.PlacePlayer(B.X[V] - 1.5f, B.Z[V], S); const FHits H = B.Arc(B.X[B.Player], B.Z[B.Player], 1.5708f, 2.8f, 1.f, 2.f, S, 2.f); CHECK(H.Struck > 0 && H.Killed == H.Struck && B.PlayerKills == H.Killed); CHECK(Sound(B));
		const int Before = B.Alive[1];
		const int Burned = B.Burn(B.X[V], B.Z[V], 6.f, 2.f, S, true);
		CHECK(Burned == Before - B.Alive[1] && B.Alive[1] < Before);
		CHECK(B.GiveOrder(EOrder::Charge, 1, B.Companies.back().X, B.Companies.back().Z) > 0);
	}
	{      // a player arrow flown flat at a man thirty metres away
		FBattle B(2, 0.1f); int V = -1; for (int I = 0; I < B.Count; ++I) if (B.Side[I] == 1 && (V < 0 || B.Z[I] < B.Z[V])) V = I;
		const float Low = HeightAt(B.X[V], B.Z[V] - 30.f); B.Shoot(B.X[V], Low + 1.5f, B.Z[V] - 30.f, 0.f, 1.2f + (B.Y[V] - Low) * 85.f / 30.f, 85.f, 0, 2.f, true); bool bHit = false; for (int I = 0; I < 60; ++I) { B.Step(1.f / 60); for (const FBattleEvent& E : B.Events) bHit |= E.Type == EEvent::PlayerArrow; B.Events.clear(); } CHECK(bHit); CHECK(B.PlayerKills == 1);
	}
	{      // the player can be hurt
		FBattle B(3, 0.1f); float Harm = 0; B.OnPlayerHit = [&](float D, float, float) { Harm += D; return EBlow::Landed; }; for (int I = 0; I < 60 * 60; ++I) { const FCompany& U = B.Companies.back(); (void)U; int E = -1; for (int K = 0; K < B.Count; ++K) if (B.Side[K] == 1 && B.Arm[K] != Bow && B.Dead[K] == 0.f) { E = K; break; } if (E < 0) break; B.PlacePlayer(B.X[E] - 1.f, B.Z[E], 0); B.Step(1.f / 60); B.Events.clear(); } CHECK(Harm > 0);
	}
	{      // nobody walks, shoots or strikes through a wall, and a gate lets people in only when it is open or broken
		const unsigned Shut = 0; float DX = 0, DZ = 0, Enter = 0; Town::FWays Ways;
		CHECK(Town::Blocks(-40.f, 9.f, 610.f, 0.f, 0.f, 60.f, Shut, Enter) && Enter > .2f && Enter < .8f);
		CHECK(Town::Blocks(0.f, 12.f, 615.f, 0.f, 0.f, 40.f, Shut, Enter)); CHECK(Town::Blocks(-290.f, 11.f, 839.f, 50.f, 0.f, 4.6f, Shut, Enter)); CHECK(!Town::Blocks(0.f, 12.f, 615.f, 0.f, 0.f, 20.f, 1u << Town::MainGate, Enter));
		auto Ask = [&](unsigned Open) { Ways.Find(0.f, 600.f, -20.f, 825.f, Open, DX, DZ); for (int I = 0; I < 80; ++I) Ways.Step(); return Ways.Find(0.f, 600.f, -20.f, 825.f, Open, DX, DZ); };      // the first question starts the map
		CHECK(Ask(Shut) == Town::FWays::EAnswer::Closed);
		for (int P : {int(Town::MainGate), int(Town::WestWall), int(Town::EastWall), int(Town::SideGate)}) CHECK(Ask(1u << P) == Town::FWays::EAnswer::Go);
		// A man who walks where he is pointed gets there, whatever stands in between, and never wades out of his depth.
		constexpr unsigned N = 1u << Town::MainGate, W = 1u << Town::SideGate, C = 1u << Town::CastleGate, E = 1u << Town::EastWall;
		struct FWalk { const char* Name; float X, Z, ToX, ToZ; unsigned Open; };
		constexpr FWalk Walks[] = {{"the field to the castle yard", 40, 560, 172, 790, N | C}, {"the second force's hill to the side gate", -652, 640, -300, 839, 0}, {"the hill to the market", -652, 640, -20, 825, W}, {"the broken east wall to the market", 64, 600, -20, 825, N | E},
			{"the market to the south gate", -20, 825, 18, 1002, N}, {"the castle yard to the south gate", 170, 762, 18, 1002, N | C}, {"the camp to the north gate", 110, 265, 0, 615, 0}, {"the market to the camp", -20, 825, 110, 265, N}};
		for (const FWalk& Q : Walks)
		{
			float X = Q.X, Z = Q.Z, Y = HeightAt(X, Z), Seconds = 0; int Stuck = 0;
			for (; Seconds < 600.f && std::hypot(Q.ToX - X, Q.ToZ - Z) > 4.f; Seconds += .05f)
			{
				Ways.Step(); if (Ways.Find(X, Z, Q.ToX, Q.ToZ, Q.Open, DX, DZ) != Town::FWays::EAnswer::Go) { const float A = Q.ToX - X, B = Q.ToZ - Z, L = std::max(.01f, std::hypot(A, B)); DX = A / L; DZ = B / L; }
				float VX = DX * 3.f, VZ = DZ * 3.f; const float WasX = X, WasZ = Z; MoveOnGround(X, Y, Z, VX, VZ, .05f, .35f, HalfW, FieldZ0, FieldZ1, Q.Open); Stuck += std::hypot(X - WasX, Z - WasZ) < .05f;
				CHECK(!Town::Push(X, Z, .33f, Q.Open)); CHECK(Y >= TideLow - WadeMost - .01f);
			}
			std::printf("%s on foot: %.0f s, held up %.0f s\n", Q.Name, Seconds, Stuck * .05f); CHECK(Seconds < 600.f && Stuck < 200);
		}
		FBattle B(5, .02f); CHECK(B.Portal[Town::WestWall] == 1.f); B.Batter(Town::Portal[Town::WestWall].X, Town::Portal[Town::WestWall].Z - 2.f, 1.f, Town::Portal[Town::WestWall].Work * 1.01f); CHECK(B.Portal[Town::WestWall] <= 0.f && (B.Open() >> Town::WestWall & 1u) && B.Portal[Town::EastWall] == 1.f);
	}
	for (const FHero& H : Heroes)
	{      // every playable person can fight: two and a half minutes on the field, walking at the nearest enemy and attacking
		FBattle B(4, 0.6f); FDragon D[2] = {FDragon(0), FDragon(1)}; const float Dt = 1.f / 60; float Lowest = 1e9f;
		int Heard[32] = {}, Met[5] = {}; std::unique_ptr<FFighter> F; if (H.Kind != EHeroKind::Rider) F = std::make_unique<FFighter>(B, H); else B.PlayerKills = 0;
		for (int I = 0; I < 60 * 150; ++I)
		{
			B.EarX = F ? F->Pos.X : 0; B.EarZ = F ? F->Pos.Z : 0; B.Step(Dt); for (const FBattleEvent& E : B.Events) { ++Heard[int(E.Type)]; if (E.Type == EEvent::Blow) ++Met[int(E.Met)]; } B.Events.clear(); for (int S = 0; S < 2; ++S) if (F || S != H.Side) D[S].Pilot(B, Dt, D[1 - S], !F);
			const FVec P = F ? F->Pos : D[H.Side].Pos; int N = -1; float Best = 1e9f; for (int K = 0; K < B.Count; K += 3) if (B.Side[K] != H.Side && B.Dead[K] == 0.f && !B.Out[K]) { const float Q = std::hypot(B.X[K] - P.X, B.Z[K] - P.Z); if (Q < Best) { Best = Q; N = K; } } if (N < 0) break;
			const float To = std::atan2(B.X[N] - P.X, B.Z[N] - P.Z);
			if (F) { FHeroInput In; const bool bShoot = H.Kind == EHeroKind::Bow; In.LookYaw = To - F->LookYaw; In.LookPitch = std::atan2(B.Y[N] - P.Y - 0.6f, Best) - F->LookPitch; In.Forward = Best > (bShoot ? 50.f : 1.6f) ? 1.f : 0.f; In.bAttack = bShoot ? (I % 60) < 45 : true; F->Update(Dt, In, D[1 - H.Side]); CHECK(std::isfinite(F->Pos.X) && std::isfinite(F->Yaw)); Lowest = std::min(Lowest, F->Health); }
			else { FDragon& M = D[H.Side]; M.Aim = (FVec{B.X[N], B.Y[N], B.Z[N]} - M.Mouth()).Unit(); M.Fly(B, Dt, To, Best > 150.f ? std::atan2(45.f - P.Y, 100.f) : 0.f, 0.5f, Best < 90.f, true); CHECK(std::isfinite(M.Pos.Y) && M.Pos.Y > HeightAt(M.Pos.X, M.Pos.Z)); }
		}
		CHECK(B.PlayerKills > 0); CHECK(Sound(B)); std::printf("%s felled %d in two and a half minutes, fell %d times\n", H.Name, B.PlayerKills, F ? F->Falls : 0);
		if (F) { CHECK(Heard[0] > 0 && Heard[1] > 0 && Met[1] > 0 && Met[2] > 0 && Met[3] > 0 && Met[4] > 0); std::printf("  near them: %d blows (%d air, %d weapon, %d shield, %d armour, %d flesh), %d falls, %d shots\n", Heard[0], Met[0], Met[1], Met[2], Met[3], Met[4], Heard[1], Heard[2]); }
	}
	long Acts[8] = {}; int Wins[2] = {0, 0}; double Worst = 0, Sum = 0; long Steps = 0;
	for (uint32_t Seed : Seeds)
	{
		auto B = std::make_unique<FBattle>(Seed); CHECK(B->Count == 21000);
		while (B->Winner < 0 && B->Time < Nightfall + 5.f) { const auto T = std::chrono::steady_clock::now(); B->Step(1.f / 60); const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T).count(); Worst = std::max(Worst, Ms); Sum += Ms; ++Steps; if (Steps % 60 == 0) for (int I = 0; I < B->Count; ++I) if (B->Dead[I] == 0.f && !B->Out[I]) { ++Acts[int(B->Act[I])]; } B->Events.clear(); }
		CHECK(B->Winner >= 0); CHECK(Sound(*B)); CHECK(B->Time > 240.f); ++Wins[B->Winner];
		std::printf("seed %u: %s win at %.0f s, left standing %d and %d\n", Seed, Armies[B->Winner].Name, double(B->Time), B->Alive[0], B->Alive[1]);
	}
	std::printf("21,000 soldiers: %.2f ms a step on average, %.1f ms at worst. Wins %d to %d. %d failures.\n", Sum / Steps, Worst, Wins[0], Wins[1], Failures);
	std::printf("acts seen: ready %ld, swing %ld, loose %ld, parry %ld, dodge %ld, stagger %ld, down %ld, rise %ld\n", Acts[0], Acts[1], Acts[2], Acts[3], Acts[4], Acts[5], Acts[6], Acts[7]); for (int I = 1; I < 8; ++I) CHECK(Acts[I] > 0);
	return Failures ? 1 : 0;
}
