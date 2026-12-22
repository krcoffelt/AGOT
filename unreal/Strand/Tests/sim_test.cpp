// Runs the battle without Unreal:  c++ -std=c++17 -O2 -I../Source/Strand/Core sim_test.cpp ../Source/Strand/Core/*.cpp -o sim_test && ./sim_test
// Whole battles take about a minute each; name the seeds to run:  ./sim_test 1   ./sim_test 2
#include "StrandTale.h"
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
		if (!std::isfinite(B.X[I]) || !std::isfinite(B.Z[I]) || !std::isfinite(B.Yaw[I]) || std::fabs(B.X[I]) > HalfW || std::fabs(B.Z[I]) > HalfD) return false;
		if (B.Dead[I] == 0.f) ++Left[B.Side[I]];
	}
	for (const FCompany& U : B.Companies) if (U.Claims < 0) return false;
	return Left[0] == B.Alive[0] && Left[1] == B.Alive[1];
}
int main(int ArgC, char** ArgV)
{
	std::setvbuf(stdout, nullptr, _IOLBF, 0); std::vector<uint32_t> Seeds; for (int I = 1; I < ArgC; ++I) Seeds.push_back(uint32_t(std::atoi(ArgV[I]))); if (Seeds.empty()) Seeds = {1};
	{ float X = 0, Z = 0; CHECK(PierPush(X, Z, 0.35f)); CHECK(!PierPush(X, Z, 0.34f)); CHECK(TideAt(0) == TideLow && TideAt(9999) == TideLow); }
	{
		FBattle B(1, 0.1f); const int S = 0; int V = -1; for (int I = 0; I < B.Count; ++I) if (B.Side[I] == 1) { V = I; break; }
		B.PlacePlayer(B.X[V] - 1.5f, B.Z[V], S); const FHits H = B.Arc(B.X[B.Player], B.Z[B.Player], 1.5708f, 2.8f, 1.f, 2.f, S, 2.f); CHECK(H.Struck > 0 && H.Killed == H.Struck && B.PlayerKills == H.Killed); CHECK(Sound(B));
		const int Before = B.Alive[1]; CHECK(B.Burn(B.X[V], B.Z[V], 6.f, 2.f, S, true) == Before - B.Alive[1] && B.Alive[1] < Before);
		CHECK(B.GiveOrder(EOrder::Charge, 1, B.Companies.back().X, B.Companies.back().Z) > 0);
	}
	{      // a player arrow flown flat at a man thirty metres away
		FBattle B(2, 0.1f); int V = -1; for (int I = 0; I < B.Count; ++I) if (B.Side[I] == 1 && (V < 0 || B.X[I] < B.X[V])) V = I;
		B.Shoot(B.X[V] - 30.f, B.Y[V] + 1.5f, B.Z[V], 85.f, 1.2f, 0.f, 0, 2.f, true); bool bHit = false; for (int I = 0; I < 60; ++I) { B.Step(1.f / 60); for (const FBattleEvent& E : B.Events) bHit |= E.Type == EEvent::PlayerArrow; B.Events.clear(); } CHECK(bHit); CHECK(B.PlayerKills == 1);
	}
	{      // the player can be hurt
		FBattle B(3, 0.1f); float Harm = 0; B.OnPlayerHit = [&](float D, float, float) { Harm += D; return EBlow::Landed; }; for (int I = 0; I < 60 * 60; ++I) { const FCompany& U = B.Companies.back(); (void)U; int E = -1; for (int K = 0; K < B.Count; ++K) if (B.Side[K] == 1 && B.Arm[K] != Bow && B.Dead[K] == 0.f) { E = K; break; } if (E < 0) break; B.PlacePlayer(B.X[E] - 1.f, B.Z[E], 0); B.Step(1.f / 60); B.Events.clear(); } CHECK(Harm > 0);
	}
	for (const FHero& H : Heroes)
	{      // every playable person can fight: two minutes on the field, walking at the nearest enemy and attacking
		const int Who = int(&H - Heroes.data()); FBattle B(4, 0.2f, Who); FWing D = Hatch(); FTale Q(EMode::Yours, Who); Q.Begin(B, D); const float Dt = 1.f / 60; float Lowest = 1e9f;
		int Heard[size_t(EEvent::Count)] = {}, Met[5] = {}; std::unique_ptr<FFighter> F; if (H.Kind != EHeroKind::Rider) F = std::make_unique<FFighter>(B, H); else B.PlayerKills = 0;
		for (int I = 0; I < 60 * 120; ++I)
		{
			B.EarX = F ? F->Pos.X : 0; B.EarZ = F ? F->Pos.Z : 0; B.Step(Dt); for (const FBattleEvent& E : B.Events) { ++Heard[int(E.Type)]; if (E.Type == EEvent::Blow) ++Met[int(E.Met)]; } Q.Update(Dt, B, D, F ? F->Falls : 0); B.Events.clear(); for (FDragon& M : D) if (M.Id != H.Dragon) M.Pilot(B, Dt, D, H.Dragon);
			const FVec P = F ? F->Pos : D[size_t(H.Dragon)].Pos; int N = -1; float Best = 1e9f; for (int K = 0; K < B.Count; K += 3) if (B.Side[K] != H.Side && B.Dead[K] == 0.f && !B.Out[K]) { const float Q = std::hypot(B.X[K] - P.X, B.Z[K] - P.Z); if (Q < Best) { Best = Q; N = K; } } if (N < 0) break;
			const float To = std::atan2(B.X[N] - P.X, B.Z[N] - P.Z);
			if (F) { FHeroInput In; const bool bShoot = H.Kind == EHeroKind::Bow; In.LookYaw = To - F->LookYaw; In.LookPitch = std::atan2(B.Y[N] - P.Y - 0.6f, Best) - F->LookPitch; In.Forward = Best > (bShoot ? 50.f : 1.6f) ? 1.f : 0.f; In.bAttack = bShoot ? (I % 60) < 45 : true; F->Update(Dt, In, D); CHECK(std::isfinite(F->Pos.X) && std::isfinite(F->Yaw)); Lowest = std::min(Lowest, F->Health); }
			else { FDragon& M = D[size_t(H.Dragon)]; M.Aim = (FVec{B.X[N], B.Y[N], B.Z[N]} - M.Mouth()).Unit(); M.Fly(B, Dt, To, Best > 150.f ? std::atan2(45.f - P.Y, 100.f) : 0.f, 0.5f, Best < 90.f, true); CHECK(std::isfinite(M.Pos.Y) && M.Pos.Y > HeightAt(M.Pos.X, M.Pos.Z)); }
		}
		CHECK(B.PlayerKills > 0); CHECK(Sound(B)); std::printf("%s felled %d in two minutes, fell %d times\n", H.Name, B.PlayerKills, F ? F->Falls : 0);
		if (F) { CHECK(Heard[0] > 0 && Heard[1] > 0 && Met[1] > 0 && Met[2] > 0 && Met[3] > 0 && Met[4] > 0); std::printf("  near them: %d blows (%d air, %d weapon, %d shield, %d armour, %d flesh), %d falls, %d shots\n", Heard[0], Met[0], Met[1], Met[2], Met[3], Met[4], Heard[1], Heard[2]); }
	}
	for (const EMode Mode : {EMode::Yours, EMode::Written}) for (const int Hero : {-1, 3, 7}) for (const bool bTurn : {false, true})
	{      // the day unfolds: every great moment comes once and in order, and Hugh can be true or false
		if (bTurn && Hero != 3) continue; FBattle B(6, 0.25f, Hero); FWing D = Hatch(); FTale Q(Mode, Hero); Q.Begin(B, D); std::array<float, size_t(EEvent::Count)> When{}; int Fell = 0, Turned = 0; const float Dt = 1.f / 60;
		while (B.Winner < 0 && B.Time < 900.f) { B.Step(Dt); for (FDragon& M : D) if (M.Id != (Hero < 0 ? -1 : Heroes[size_t(Hero)].Dragon)) M.Pilot(B, Dt, D); else M.Fly(B, Dt, M.Yaw + 0.3f, 0.f, 0.5f, false, true); if (Q.Choice == EChoice::Asking) Q.Choose(bTurn); Q.Update(Dt, B, D, 0); for (const FBattleEvent& E : B.Events) { if (When[size_t(E.Type)] == 0.f) When[size_t(E.Type)] = B.Time; Fell += E.Type == EEvent::LeaderDown; Turned += E.Type == EEvent::Betrayal; } B.Events.clear(); }
		Q.Update(Dt, B, D, 0); for (const FBattleEvent& E : B.Events) When[size_t(E.Type)] = B.Time; auto At = [&](EEvent E) { return When[size_t(E)]; }; const bool bGate = At(EEvent::GateOpens) > 0.f; std::printf("%s, hero %d: %s win at %.0f s, %d leaders fell, dragon %.0f, betrayal %.0f\n", Mode == EMode::Written ? "written" : "yours", Hero, Armies[size_t(B.Winner)].Name, double(B.Time), Fell, double(At(EEvent::DragonComes)), double(At(EEvent::Betrayal)));
		CHECK(Sound(B)); CHECK(At(EEvent::PosternOpens) > 0.f); CHECK(bGate == (B.Winner == 1)); if (At(EEvent::Betrayal) > 0.f) { CHECK(At(EEvent::DragonComes) > At(EEvent::PosternOpens) && At(EEvent::Betrayal) > At(EEvent::DragonComes)); CHECK(Turned == (Hero == 3 && Mode == EMode::Yours && !bTurn ? 1 : 2)); }
		if (Mode == EMode::Written) { CHECK(B.Winner == 1 && Turned == 2); for (const ELeader L : {Dustin, Grey, Pate, Ormund, Bryndon}) CHECK(B.Leaders[L].bDown); CHECK(!B.Leaders[Rivers].bDown && !B.Leaders[Vyne].bDown); }
	}
	long Acts[8] = {}; int Wins[2] = {0, 0}; double Worst = 0, Sum = 0; long Steps = 0;
	for (uint32_t Seed : Seeds)
	{
		auto B = std::make_unique<FBattle>(Seed); FWing D = Hatch(); FTale Q; Q.Begin(*B, D); CHECK(B->Count == 21000);
		while (B->Winner < 0 && B->Time < 900.f) { const auto T = std::chrono::steady_clock::now(); B->Step(1.f / 60); const double Ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T).count(); Worst = std::max(Worst, Ms); Sum += Ms; ++Steps; if (Steps % 60 == 0) for (int I = 0; I < B->Count; ++I) if (B->Dead[I] == 0.f && !B->Out[I]) { ++Acts[int(B->Act[I])]; } for (FDragon& M : D) M.Pilot(*B, 1.f / 60, D); Q.Update(1.f / 60, *B, D, 0); B->Events.clear(); }
		CHECK(B->Winner >= 0); CHECK(Sound(*B)); CHECK(B->Time > 240.f); ++Wins[B->Winner];
		std::printf("seed %u: %s win at %.0f s, left standing %d and %d\n", Seed, Armies[B->Winner].Name, double(B->Time), B->Alive[0], B->Alive[1]);
		const int Won = B->Winner; for (int I = 0; I < 60 * 7; ++I) { B->Step(1.f / 60); B->Events.clear(); }      // the beaten side has broken seven seconds later
		CHECK(B->Winner == Won); for (const FCompany& U : B->Companies) if (U.Side != Won) CHECK(U.State >= EState::Rout);
	}
	std::printf("21,000 soldiers: %.2f ms a step on average, %.1f ms at worst. Wins %d to %d. %d failures.\n", Sum / Steps, Worst, Wins[0], Wins[1], Failures);
	std::printf("acts seen: ready %ld, swing %ld, loose %ld, parry %ld, dodge %ld, stagger %ld, down %ld, rise %ld\n", Acts[0], Acts[1], Acts[2], Acts[3], Acts[4], Acts[5], Acts[6], Acts[7]); for (int I = 1; I < 8; ++I) CHECK(Acts[I] > 0);
	return Failures ? 1 : 0;
}
