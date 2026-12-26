// The scorpions without Unreal:  c++ -std=c++20 -O2 -I../Source/Strand/Core scorpion_test.cpp ../Source/Strand/Core/*.cpp -o scorpion_test && ./scorpion_test
#include "StrandScorpion.h"
#include "StrandTown.h"
#include <cstdio>
#include <cstdlib>
using namespace Strand;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED line %d: %s\n", __LINE__, #C); std::exit(1); } } while (0)
constexpr float Pi = 3.1415927f;

struct FRun { int Loosed = 0, Body = 0, Wing = 0, Locks = 0, Wrecks = 0; float Closest = 1e9f, Gap = 1e9f, Lead = 1e9f; };
// How the rider flies. Way gives the heading and climb wanted at each moment.
template <typename F> FRun Fly(FBattle& B, int Side, FVec From, float Yaw, float Seconds, float Rate, uint32_t Seed, F&& Way, float Throttle = 0.9f, bool bFire = false)
{
	FScorpions S(1 - Side, Seed); FDragon D[2] = {FDragon(0), FDragon(1)}; FDragon& Me = D[Side]; D[1 - Side].Pos = {-900, 300, -600};
	Me.Pos = From; Me.Yaw = Yaw; Me.Speed = 45; B.Tide = TideLow; FRun R; float Last = -9, Locked = -9;
	for (int N = 0; N < int(Seconds * Rate); ++N)
	{
		const float T = N / Rate; float WY = Me.Yaw, WP = 0; Way(T, Me, S, WY, WP); Me.Aim = Heading(Me.Yaw, Me.Pitch); if (bFire) { float Best = 1e9f; for (auto& Q : S.All) { const FVec To = Q.Pivot() - Me.Mouth(); if (Q.State != EEngine::Wrecked && To.Length() < Best) { Best = To.Length(); Me.Aim = To.Unit(); } } }
		Me.Fly(B, 1.f / Rate, WY, WP, Throttle, bFire, true); Me.Health = std::max(Me.Health, 60.f); S.Step(B, D[0], D[1], 1.f / Rate);
		for (const auto& E : S.Events)
		{
			if (E.Type == EShot::Lock) { ++R.Locks; Locked = T; }
			if (E.Type == EShot::Loose) { ++R.Loosed; R.Gap = std::min(R.Gap, T - Last); R.Lead = std::min(R.Lead, T - Locked); Last = T; }
			if (E.Type == EShot::Hit) ++(E.bWing ? R.Wing : R.Body); if (E.Type == EShot::Wreck) ++R.Wrecks;
		}
		for (const auto& Q : S.Bolts) if (Q.bOn) { R.Closest = std::min(R.Closest, (Q.Pos - Me.Pos).Length()); CHECK(std::isfinite(Q.Pos.Length())); }
	}
	return R;
}
static void Say(const char* What, const FRun& R) { std::printf("%-34s %3d loosed, %2d in the body, %2d in a wing, %d wrecked\n", What, R.Loosed, R.Body, R.Wing, R.Wrecks); }
static FRun Sum(const FRun& A, const FRun& B) { FRun R = A; R.Loosed += B.Loosed; R.Body += B.Body; R.Wing += B.Wing; R.Locks += B.Locks; R.Wrecks += B.Wrecks; R.Gap = std::min(A.Gap, B.Gap); R.Lead = std::min(A.Lead, B.Lead); return R; }

// What the bows can cover from where they stand: every way round, at 80 to 240 m and at three heights over the deck.
static void Cover()
{
	const Town::FPiece* Castle = nullptr; for (const auto& P : Town::Pieces()) if (P.Kind == Town::Keep) Castle = &P;
	CHECK(Castle && FScorpions::Mounts().size() == 6); FBattle B(1, 0.05f); int Any = 0, All = 0;
	for (int N = 0; N < 6; ++N)
	{
		// One dragon at a time, held still, and one step of a fresh set of crews: bTracking says whether each can see it.
		const FMount& M = FScorpions::Mounts()[N]; int Seen = 0, Out = 0, Front = 0, Total = 0;
		for (int A = 0; A < 72; ++A) for (float Far : {80.f, 160.f, 240.f}) for (float High : {20.f, 45.f, 90.f})
		{
			const float Turn = A * Pi / 36; FScorpions S(1); FDragon D[2] = {FDragon(0), FDragon(1)}; D[1].Pos = {-900, 300, -600}; D[0].Pos = M.Deck + Heading(Turn, 0) * Far + FVec{0, High, 0}; D[0].Vel = {};
			S.Step(B, D[0], D[1], 1.f / 60); const bool Sees = S.All[N].bTracking, Forward = std::cos(Turn - M.Yaw) > 0; ++Total; Seen += Sees; Out += Forward; Front += Forward && Sees; bool Some = false; for (const auto& Q : S.All) Some |= Q.bTracking && (Q.Pivot() - D[0].Pos).Length() < FScorpions::Range; Any += Some; ++All;
		}
		std::printf("  %d at %.1f %.1f %.1f, faces %4.0f: sees %3d%% all round, %3d%% of its front half\n", N, M.Deck.X, M.Deck.Y, M.Deck.Z, M.Yaw * 57.3f, Seen * 100 / Total, Front * 100 / Out); CHECK(Front * 100 >= Out * 90 && Seen * 100 >= Total * 65);
	}
	std::printf("  together: %d%% within reach of somebody\n", Any * 100 / All); CHECK(Any * 100 >= All * 97);
	{      // a bolt does not go through the great hall
		FScorpions S(1); FDragon D[2] = {FDragon(0), FDragon(1)}; const FMount& M = FScorpions::Mounts()[2]; const FVec Hall{Castle->X, M.Deck.Y + 2, Castle->Z}, Way = (Hall - M.Deck).Unit(); D[0].Pos = D[1].Pos = {-900, 300, -600};
		S.Step(B, D[0], D[1], 1.f / 60); FBolt& Q = S.Bolts[0]; Q.bOn = true; Q.Pos = M.Deck + FVec{0, 2, 0}; Q.Vel = Way * FScorpions::BoltSpeed; bool bStopped = false; for (int I = 0; I < 60 && Q.bOn; ++I) { S.Step(B, D[0], D[1], 1.f / 60); for (const auto& E : S.Events) if (E.Type == EShot::Miss) { bStopped = true; CHECK((E.At - Hall).Length() < 24.f * Castle->Scale); } } CHECK(bStopped);
	}
}

int main()
{
	for (bool bSiege : {true, false}) { Town::SelectSiege(bSiege); std::printf("%s\n", bSiege ? "siege" : "open battle"); Cover(); }
	FBattle B(1, 0.05f); CHECK(FScorpions::Mounts().size() == 6);
	for (const FMount& M : FScorpions::Mounts()) { std::printf("mount %.1f %.1f %.1f, faces %.0f, %.1f m above the ground\n", M.Deck.X, M.Deck.Y, M.Deck.Z, M.Yaw * 57.3f, M.Deck.Y - HeightAt(M.Deck.X, M.Deck.Z)); CHECK(M.Deck.Y > HeightAt(M.Deck.X, M.Deck.Z) + 8.f); }

	{      // the wing axes agree with the way Fly banks: a left turn drops the left wing
		FDragon D(0); D.Yaw = 0.7f; D.Pitch = 0.2f; D.Roll = 0.4f; const FDragonFrame F(D); CHECK(std::abs(F.Out.Dot(F.Up)) < 1e-5f && std::abs(F.Ahead.Dot(F.Up)) < 1e-5f && std::abs(F.Up.Length() - 1) < 1e-4f && F.Up.Y > 0);
		const FVec V{3, -2, 5}; CHECK((F.From(F.To(V)) - V).Length() < 1e-4f);
	}
	for (int Side = 0; Side < 2; ++Side)
	{
		FRun Straight, Weave, Flee, Ai, High, Attack, Slow;
		for (uint32_t Seed = 1; Seed <= 24; ++Seed)
		{
			const float X = -180.f + Seed * 15.f, H = 70.f + Seed * 4.f; const bool Left = Seed & 1; const FVec Side0{Left ? -300.f : 300.f, H, 480.f}; const float Along = Left ? Pi / 2 : -Pi / 2;
			Straight = Sum(Straight, Fly(B, Side, Side0, Along, 14, 60, Seed, [&](float, FDragon&, FScorpions&, float& Y, float& P) { Y = Along; P = 0; }));
			Slow = Sum(Slow, Fly(B, Side, Side0, Along, 14, 60, Seed, [&](float, FDragon&, FScorpions&, float& Y, float& P) { Y = Along; P = 0; }, 0.1f));
			Weave = Sum(Weave, Fly(B, Side, Side0, Along, 14, 60, Seed, [&](float T, FDragon& D, FScorpions& S, float& Y, float& P) {
				// a rider who watches: turns 0.4 s after a bow locks on and flies straight again once the bolt is past
				static float Until = -1, When = -1, Lean = 1; if (T < 0.02f) Until = When = -1;
				for (const FShotEvent& E : S.Events) if (E.Type == EShot::Lock) { When = T + 0.4f; Lean = E.Index & 1 ? 1.f : -1.f; } if (When > 0 && T >= When) { Until = T + 1.7f; When = -1; }
				Y = Along; P = 0; if (T < Until) { Y = D.Yaw + 1.2f * Lean; P = 0.3f; } }));
			Ai = Sum(Ai, Fly(B, Side, Side0, Along, 14, 60, Seed, [&](float, FDragon& D, FScorpions& S, float& Y, float& P) { Y = Along; P = 0; S.Evade(D, Y, P); }));
			High = Sum(High, Fly(B, Side, {X, 326, 330}, 0, 12, 60, Seed, [&](float, FDragon&, FScorpions&, float& Y, float& P) { Y = 0; P = 0.1f; }));
			Attack = Sum(Attack, Fly(B, Side, {FScorpions::Mounts()[Seed % 2].Deck.X, 75, 420}, 0, 7, 60, Seed, [&](float, FDragon& D, FScorpions& S, float& Y, float& P) { const FVec To = S.All[Seed % 2].Pivot() + FVec{0, 14, 0} - D.Pos; if (To.Z > 5) { Y = std::atan2(To.X, To.Z); P = std::atan2(To.Y, std::hypot(To.X, To.Z)); } }, 0.6f, true));
		}
		std::printf("--- %s\n", DragonNames[Side]); Say("straight past, fast", Straight); Say("straight past, slow", Slow); Say("turning when one locks on", Weave); Say("flying itself, Evade", Ai); Say("at 326 m", High); Say("burning a gate tower", Attack);
		const int Hits = Straight.Body + Straight.Wing, Dodged = Weave.Body + Weave.Wing, AiHits = Ai.Body + Ai.Wing;
		CHECK(Straight.Loosed > 40 && Hits * 4 > Straight.Loosed);                     // flying on without looking is punished
		CHECK(Dodged * 3 < Hits); CHECK(AiHits * 2 < Hits);                            // and turning works
		CHECK(Straight.Gap > 0.79f && Straight.Lead > 0.3f && Attack.Wrecks >= 12);
		{      // same result at other frame rates, within reason
			FRun Low, Fast; for (uint32_t Seed = 1; Seed <= 12; ++Seed) for (int K = 0; K < 2; ++K) { FRun& R = K ? Fast : Low; R = Sum(R, Fly(B, Side, {-300, 100, 480}, Pi / 2, 14, K ? 144.f : 24.f, Seed, [](float, FDragon&, FScorpions&, float& Y, float& P) { Y = Pi / 2; P = 0; })); }
			Say("straight, 24 Hz", Low); Say("straight, 144 Hz", Fast); CHECK(std::abs(Low.Body + Low.Wing - Fast.Body - Fast.Wing) <= std::max(4, (Low.Loosed + Fast.Loosed) / 6));
		}
	}
	{      // the crew: every man keeps to the deck and never jumps, and the bolt they lay in ends where the loaded one lies
		FScorpions S(1); FDragon Pale(0), Rust(1); Rust.Pos = {-900, 90, -600}; Pale.Speed = 45; Pale.Pos = {-250, 100, 480}; int Laid = 0; float Lag = 0; std::vector<FScorpion> Old = S.All;
		for (int I = 0; I < 60 * 60; ++I)
		{
			const float A = I / 60.f * 0.25f; Pale.Pos = {200 * std::sin(A), 100, 520 + 80 * std::cos(A)}; Pale.Vel = {}; Pale.Down = 0; Pale.Health = 100; S.Step(B, Pale, Rust, 1.f / 60);
			for (size_t Q = 0; Q < S.All.size(); ++Q)
			{
				const FScorpion &N = S.All[Q], &O = Old[Q]; for (int M = 0; M < 4; ++M) { CHECK((N.Men[M].At - N.Deck).Length() < 3.6f); CHECK((N.Men[M].At - O.Men[M].At).Length() < 0.06f); CHECK(N.Men[M].K >= 0 && N.Men[M].K <= 1); }
				CHECK(N.Men[0].Clip == ECrew::Aim); Lag = std::max(Lag, N.Steady() > 0.6f ? std::hypot(N.Men[0].At.X - N.Deck.X + std::sin(N.Yaw) * (2.62f * std::cos(N.Pitch) - 0.13f * std::sin(N.Pitch) + 0.42f), N.Men[0].At.Z - N.Deck.Z + std::cos(N.Yaw) * (2.62f * std::cos(N.Pitch) - 0.13f * std::sin(N.Pitch) + 0.42f)) : 0.f);
				if (N.State == EEngine::Wind && N.Drawn > 0.05f && N.Drawn < 1.f) CHECK(N.Men[1].Clip == ECrew::WindL && N.Men[2].Clip == ECrew::WindR && N.Men[1].Step < 0.2f);
				if (O.bCarried && N.bLoaded) { ++Laid; const FVec Up = Heading(N.Yaw, N.Pitch + Pi / 2), Nock = N.Pivot() + Heading(N.Yaw, N.Pitch) * (FScorpions::Taut + 0.03f) + Up * 0.215f; CHECK((O.Nock - Nock).Length() < 0.12f); CHECK(O.Along.Dot(Heading(N.Yaw, N.Pitch)) > 0.995f); }
			}
			Old = S.All;
		}
		std::printf("crews laid in %d bolts in a minute, the captain at most %.2f m from the tiller\n", Laid, Lag); CHECK(Laid >= 6);
	}
	{      // the holder's own dragon is never shot at
		FScorpions S(1); FDragon Pale(0), Rust(1); Rust.Pos = {0, 90, 500}; Pale.Pos = {-900, 90, -600}; for (int I = 0; I < 1200; ++I) { S.Step(B, Pale, Rust, 1.f / 60); CHECK(S.Events.empty()); } CHECK(S.Danger(Rust.Pos, 1) == 0.f && S.Danger(Rust.Pos, 0) > 0.3f);
	}
	std::puts("scorpions: all good"); return 0;
}
