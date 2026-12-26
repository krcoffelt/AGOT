// Runs the opening, the moments and the last scene without Unreal, in the open battle and in the siege:
//   c++ -std=c++17 -O2 -I../Source/Strand/Core director_test.cpp ../Source/Strand/Core/*.cpp -o director_test && ./director_test && ./director_test siege
// The layout of the town is chosen once in a run, so each battle needs a run of its own.
#include "StrandDirector.h"
#include "StrandGround.h"
#include <cstdio>
#include <cstring>
#include <memory>
using namespace Strand;
static int Failures = 0;
#define CHECK(C, ...) do { if (!(C)) { std::printf("FAILED line %d: %s  ", __LINE__, #C); std::printf(" " __VA_ARGS__); std::printf("\n"); ++Failures; } } while (0)

struct FStage
{
	FBattle B; FDragon Pale{0}, Rust{1}; std::unique_ptr<FSiege> Siege; const FHero& Hero; std::unique_ptr<FFighter> Fighter; FDirector D; float Real = 0;
	FStage(int Who, float Scale = 1.f) : B(5, Scale), Hero(Town::IsSiege() ? SiegeHero(Who) : Heroes[size_t(Who)])
	{
		if (Town::IsSiege()) Siege = std::make_unique<FSiege>(B, Who, &Pale, &Rust);
		if (Hero.Kind != EHeroKind::Rider) Fighter = std::make_unique<FFighter>(B, Hero);
	}
	~FStage() { Fighter.reset(); }
	FDragon& Mine() { return Hero.Side ? Rust : Pale; }
	FPlayerView Me()
	{
		FPlayerView M; M.bRider = !Fighter; M.Side = Hero.Side; M.Pos = Fighter ? Fighter->Pos : Mine().Pos; M.Yaw = Fighter ? Fighter->Yaw : Mine().Yaw; M.bDown = Fighter && Fighter->IsDown();
		const FVec L = Heading(M.Yaw, -.1f); const float K = Fighter ? 1.f : 8.f; M.Play = {M.Pos + L * (-4.7f * K) + FVec{0.f, 1.8f * K, 0.f}, L, 76.f}; return M;
	}
	void Frame(float Dt = 1.f / 60.f, bool bClear = true)      // as AStrandBattle::Tick does it
	{
		if (D.Holding()) { FDirector::Fly(Pale, !Fighter && !Hero.Side, D.Clock); FDirector::Fly(Rust, !Fighter && Hero.Side, D.Clock); } else B.Step(Dt * D.Slow);
		D.Update(Dt, B, Pale, Rust, Me()); Real += Dt; if (bClear) B.Events.clear();
	}
	bool Sound(const char* When)      // a camera that can be used: finite, above the ground, outside every wall
	{
		const FView& V = D.View; float Hit; bool bGood = std::isfinite(V.Eye.X + V.Eye.Y + V.Eye.Z + V.Look.X + V.Look.Y + V.Look.Z) && std::fabs(V.Look.Length() - 1.f) < .01f && V.Fov > 20.f && V.Fov < 110.f;
		bGood = bGood && V.Eye.Y >= HeightAt(V.Eye.X, V.Eye.Z) + .3f && V.Eye.Y >= B.Tide + .3f;
		if (bGood && Town::Near(V.Eye.X, V.Eye.Z) && Town::Blocks(V.Eye.X, V.Eye.Y, V.Eye.Z, V.Look.X * .6f, V.Look.Y * .6f, V.Look.Z * .6f, B.Open(), Hit) && Hit <= 1.f) bGood = false;
		for (const auto& C : Ground::Camp()) if (V.Eye.Y < HeightAt(C.X, C.Z) + 4.5f && std::hypot(C.X - V.Eye.X, C.Z - V.Eye.Z) < C.Radius + .4f) bGood = false;      // inside a tent
		if (!bGood) std::printf("%s, %.2f s: eye %.1f %.1f %.1f, look %.2f %.2f %.2f, fov %.0f\n", When, D.Clock, V.Eye.X, V.Eye.Y, V.Eye.Z, V.Look.X, V.Look.Y, V.Look.Z, V.Fov);
		return bGood;
	}
};

static void Opening(int Who)
{
	FStage S(Who); S.D.Open(); int Cuts = 0, Horns = 0, Bad = 0; float HornTime = 0; FView Was; bool bWas = false; std::array<int, size_t(EWords::Count)> Seen{};
	const float Began = S.B.Time; FVec Air[2]; bool bAir = false;
	while (S.D.HasCamera() && S.Real < 40.f)
	{
		S.Frame(); Cuts += S.D.bCut; if (S.D.bHorn) { ++Horns; HornTime = S.Real; CHECK(S.B.Time == Began, "the battle moved before the horn"); }
		if (!S.D.HasCamera()) break;
		++Seen[size_t(S.D.Words)]; Bad += !S.Sound(S.Hero.Name);
		if (bWas && !S.D.bCut) { const float Step = (S.D.View.Eye - Was.Eye).Length(), Turn = (S.D.View.Look - Was.Look).Length(); CHECK(Step < (S.Fighter ? 1.f : 3.f) && Turn < .06f, "%s jumps %.2f m and %.3f at %.2f s", S.Hero.Name, Step, Turn, S.D.Clock); }
		if (bAir && S.D.Holding()) for (int K = 0; K < 2; ++K) CHECK((Air[K] - (K ? S.Rust : S.Pale).Pos).Length() < 1.f, "a dragon jumps");
		Air[0] = S.Pale.Pos; Air[1] = S.Rust.Pos; bAir = true; Was = S.D.View; bWas = true;
	}
	CHECK(std::fabs(S.Real - FDirector::OpeningEnds) < .1f && std::fabs(HornTime - FDirector::HornAt) < .1f && Horns == 1);
	CHECK(Cuts == 6 && !Bad, "%s: %d cuts, %d bad views", S.Hero.Name, Cuts, Bad);      // five pictures, then the player's own
	for (EWords W : {EWords::Place, EWords::Attack, EWords::Defence, EWords::Dragon, EWords::Hero}) CHECK(Seen[size_t(W)] > 200);
	CHECK((Was.Eye - S.Me().Play.Eye).Length() < 1.5f, "%s: the last picture is %.1f m from the player's own", S.Hero.Name, (Was.Eye - S.Me().Play.Eye).Length());
	CHECK(S.B.Alive[0] + S.B.Alive[1] > S.B.Count * 99 / 100);
	if (!S.Fighter) CHECK(std::cos(S.Mine().Yaw - (S.Hero.Side ? 3.14159f : 0.f)) > -.2f);

	FStage Again(Who); Again.D.Open(true); while (Again.D.HasCamera() && Again.Real < 40.f) Again.Frame();
	CHECK(std::fabs(Again.Real - (FDirector::OpeningEnds - FDirector::HeroAt)) < .1f);
	FStage Quick(Who); Quick.D.Open(); for (int K = 0; K < 200; ++K) Quick.Frame();
	Quick.D.Skip(); CHECK(!Quick.D.HasCamera() && !Quick.D.Holding() && Quick.D.bHorn); Quick.Frame(); CHECK(Quick.D.bHorn && Quick.D.bCut); Quick.Frame(); CHECK(!Quick.D.bHorn && !Quick.D.bCut && Quick.B.Time > Began);
}
static void Ending(int Who, bool bWon, bool bDown)
{
	FStage S(Who); for (int K = 0; K < 40; ++K) S.Frame(.05f);
	if (bDown && S.Fighter) S.Fighter->Dead = .5f;
	S.B.Winner = bWon ? S.Hero.Side : 1 - S.Hero.Side; S.Real = 0; int Bad = 0; bool bSaid = false; EScene Seen = EScene::None;
	while (!S.D.bOver && S.Real < 30.f) { S.Frame(); Bad += !S.Sound(S.Hero.Name); Seen = S.D.Scene; bSaid |= S.D.Words == (bWon ? EWords::Won : EWords::Lost); }
	const float Want = bDown && S.Fighter ? FDirector::ClosingEnds - 4.f : FDirector::ClosingEnds;
	CHECK(!Bad && bSaid && Seen == (bWon ? EScene::Won : EScene::Lost) && std::fabs(S.Real - Want) < .1f, "%s took %.1f s", S.Hero.Name, S.Real);
	for (int K = 0; K < 120; ++K) S.Frame();
	CHECK(S.D.bOver && S.D.Scene == Seen);      // stays behind the result

	FStage Quick(Who); Quick.Frame(); Quick.B.Winner = Quick.Hero.Side; for (int K = 0; K < 90; ++K) Quick.Frame();
	Quick.D.Skip(); Quick.Frame(); CHECK(!Quick.D.bOver); for (int K = 0; K < 30; ++K) Quick.Frame(); CHECK(Quick.D.bOver);
	FStage Off(Who); Off.D.bOff = true; Off.D.Open(); CHECK(!Off.D.HasCamera()); Off.Frame(); Off.B.Winner = 0; Off.Frame(); CHECK(Off.D.bOver && !Off.D.HasCamera());
}
static void Moments()
{
	std::array<int, size_t(EMoment::Count)> Seen{}; float Slowed = 0; bool bOverlap = false;
	auto Count = [&](FStage& S, float Dt) { if (S.D.bMoment) { ++Seen[size_t(S.D.Moment)]; std::printf("  %s: moment %d at %.0f s\n", S.Hero.Name, int(S.D.Moment), S.B.Time); } const bool bFight = S.D.Scene == EScene::None; CHECK(!bFight || (S.D.Slow >= .44f && S.D.Slow <= 1.f && S.D.Widen <= 9.f && S.D.Jolt <= .3f)); if (S.D.Scene == EScene::None && S.D.Slow < .99f) Slowed += Dt; bOverlap |= S.D.HasCamera() && S.B.Winner < 0; };
	if (Town::IsSiege())
	{
		for (int Who : {0, 4, 3})
		{      // the siege plays itself. The player goes with it, just outside the wall and later in the market
			FStage S(Who); S.B.Champion(Who, S.Hero.Side); S.Siege->Sky[0].Player = false; const float Dt = .05f;
			while (S.B.Winner < 0 && S.Real < 420.f)
			{
				if (S.Fighter) S.Fighter->Pos = S.Siege->Stage < 5 ? FVec{-30.f, 0.f, 590.f} : S.Siege->Stage < 8 ? FVec{4.f, 11.f, 640.f} : FVec{0.f, 0.f, 560.f};
				S.Frame(Dt); Count(S, Dt);
			}
			CHECK(S.B.Winner == S.Hero.Side, "%s: phase %d after %.0f s", S.Hero.Name, S.Siege->Stage, S.B.Time);
			S.Real = 0; while (!S.D.bOver && S.Real < 30.f) { S.Frame(); CHECK(S.Sound("the retreat")); } CHECK(S.D.Scene == EScene::Won);
		}
		CHECK(Seen[size_t(EMoment::Betrayal)] == 3); CHECK(Seen[size_t(EMoment::Trap)] == 2); CHECK(Seen[size_t(EMoment::Breach)] >= 2);
	}
	else
	{
		for (int Who : {0, 4})
		{      // the player stays with the nearest fighting
			FStage S(Who); const float Dt = .05f;
			while (S.B.Winner < 0 && S.B.Time < 1100.f)
			{
				float Best = 1e9f; for (const FCompany& U : S.B.Companies) if (U.Side == S.Hero.Side && U.Alive > 40 && U.State != EState::Gone && U.Distance < Best) { Best = U.Distance; S.Fighter->Pos = {U.X, HeightAt(U.X, U.Z), U.Z}; }
				S.Pale.Pilot(S.B, Dt, S.Rust, false); S.Rust.Pilot(S.B, Dt, S.Pale, false); S.Frame(Dt); Count(S, Dt);
			}
			std::printf("  winner %d after %.0f s\n", S.B.Winner, S.B.Time);
		}
		CHECK(Seen[size_t(EMoment::Contact)] == 2); CHECK(Seen[size_t(EMoment::Break)] >= 1); CHECK(!Seen[size_t(EMoment::Betrayal)] && !Seen[size_t(EMoment::Trap)]);
	}
	CHECK(!bOverlap); CHECK(Slowed > .5f && Slowed < 30.f, "%.1f s in slow motion", Slowed);
}
int main(int ArgC, char** ArgV)
{
	Town::SelectSiege(ArgC > 1 && !std::strcmp(ArgV[1], "siege"));
	for (int Who = 0; Who < 8; ++Who) { Opening(Who); Ending(Who, true, false); Ending(Who, false, Who % 2 == 0); }
	std::printf("scenes: %d failures\n", Failures); Moments();
	std::printf("%s: %d failures\n", Town::IsSiege() ? "siege" : "open battle", Failures); return Failures != 0;
}
