// c++ -std=c++17 -O2 -I../Source/Strand/Core dialogue_test.cpp ../Source/Strand/Core/*.cpp -o dialogue_test
#include "StrandDialogue.h"
#include <cassert>
#include <cstdio>
#include <memory>
#include <set>

using namespace Strand;

int main()
{
	FScriptDeck Deck(456u);
	std::set<std::string> Texts, Clips;
	const ECall Soldier[] = {ECall::Charge, ECall::Ground, ECall::Fire, ECall::Wounded, ECall::Ranks};
	for (int Who = 0; Who < 10; ++Who)
	{
		for (int Group = 0; Group < (Who < 8 ? 6 : 5); ++Group)
		{
			const ECall Call = Who < 8 ? ECall(Group) : Soldier[Group];
			const FSpeech* Last = nullptr;
			// Every line is said once before one is said again, and none of them names the old ford or bridge.
			while (true)
			{
				const FUtterance Line = Deck.Draw(Who, Call);
				assert(Line.Speaker == Who && Line.Call == Call && Line.Speech && Line.Speech != Last);
				assert(Line.Side() == (Who < 8 ? Who / 4 : Who - 8));
				for (const char* Gone : {" ford", " bridge", " crossing", "riverbank", "Across the river"}) assert(std::string(Line.Speech->Text).find(Gone) == std::string::npos);
				Last = Line.Speech;
				if (!Texts.insert(Line.Speech->Text).second) break;
				assert(Clips.insert(Line.Speech->Clip).second);
			}
		}
	}
	assert(Clips.size() == 701 && Texts.size() == 701);
	for (auto& Scene : Scenes) assert(Scene.Title && Scene.Text && *Scene.Text);
	for (auto Bio : Backstories) assert(Bio && *Bio);
	for (int Who = 0; Who < 8; ++Who)
	{
		auto B = std::make_unique<FBattle>(1u);
		FDragon Dragons[] = {FDragon(0), FDragon(1)};
		FDragon& Mount = Dragons[Heroes[Who].Side];
		std::unique_ptr<FFighter> F;
		if (Heroes[Who].Kind != EHeroKind::Rider) F = std::make_unique<FFighter>(*B, Heroes[Who]);
		FDialogue Director(567u);
		auto Frame = [&](float Dt, EOrder Order = EOrder::None) {
			return Director.Update(Dt, *B, F.get(), Dragons[0], Dragons[1], false, Order);
		};
		for (int Win = 0; Win < 2; ++Win)
		{
			B->Winner = -1;
			B->PlayerKills = 0;
			Mount.bBreathing = false;
			Director.Begin(Who);
			auto Start = Frame(0.02f);
			assert(Start.Speaker == Who && Start.Call == ECall::Charge);
			Director.Started(3.f);
			assert(!Frame(0.1f).Speech);
			Mount.bBreathing = true;
			auto Order = Frame(8.f, F ? EOrder::Hold : EOrder::None);
			assert(Order.Speaker == Who && Order.Call == ECall::Order);
			if (F) F->Health -= 10; else Mount.Harm(10);
			auto Hurt = Frame(8.f);
			assert(Hurt.Speaker == Who && Hurt.Call == ECall::Hurt);
			B->PlayerKills += 6;
			auto Kill = Frame(8.f);
			assert(Kill.Speaker == Who && Kill.Call == ECall::Kill);
			Director.Started(3.f);
			assert(!Frame(0.05f).Speech);
			B->Winner = Win ? Heroes[Who].Side : 1 - Heroes[Who].Side;
			auto End = Frame(0.05f);
			assert(End.Speaker == Who && End.Call == (Win ? ECall::Win : ECall::Lose));
			assert(!Frame(10.f).Speech);
		}
	}
	// Each soldier pool must be reachable through the event routing, including
	// friendly dragon warnings and the objective-specific subsets.
	auto B = std::make_unique<FBattle>(3u);
	FDragon Pale(0), Rust(1);
	FFighter Fighter(*B, Heroes[0]);
	// A man of each side, brought to the same field, for the listener to stand beside.
	int Man[2] = {-1, -1};
	for (int I = 0; I < B->Count; ++I) if (I != B->Player && B->Dead[I] <= 0.f && !B->Out[I]) Man[B->Side[I]] = I;
	assert(Man[0] >= 0 && Man[1] >= 0);
	for (int S = 0; S < 2; ++S)
	{
		B->X[Man[S]] = S * 12.f;
		B->Z[Man[S]] = 450.f;
		B->Y[Man[S]] = HeightAt(B->X[Man[S]], B->Z[Man[S]]);
	}
	B->Step(0.02f);
	const FVec Spot[] = {{B->X[Man[0]], B->Y[Man[0]], B->Z[Man[0]]}, {B->X[Man[1]], B->Y[Man[1]], B->Z[Man[1]]}};
	const float Start = B->Time;
	FDialogue D(471u);
	std::set<std::string> Shouts;
	for (int S = 0; S < 2; ++S)
	{
		const int Hero = 4 * S;
		for (int I = 0; I < 600; ++I)
		{
			B->Time = Start;
			const FVec At = Fighter.Pos = Spot[S];
			B->Events.clear();
			Pale.bBreathing = Rust.bBreathing = false;
			D.Begin(Hero);
			D.Update(0.016f, *B, &Fighter, Pale, Rust, false, EOrder::None);
			constexpr ECall Told[] = {ECall::Charge, ECall::Ground, ECall::Fire, ECall::Wounded, ECall::Ranks};
			const ECall Call = Told[I % 5];
			switch (Call)
			{
			case ECall::Charge:
				B->Events.push_back({EEvent::Charge, At.X, At.Y, At.Z, 0, 0, 0, S, false, 0});
				B->Companies[0].Arm = Blade;
				break;
			case ECall::Ground: B->Events.push_back({EEvent::PointTaken, 0, 0, 0, 0, 0, 0, 1-S, false, S ? 3 + (I/5)%2 : (I/5)%5}); break;
			case ECall::Wounded: B->Events.push_back({EEvent::Blow, At.X, At.Y, At.Z, 0, 0, 0, 1-S, false, 1, EMet::Flesh}); break;
			case ECall::Ranks: B->Events.push_back({EEvent::Rout, At.X, At.Y, At.Z, 0, 0, 0, S, false, 0}); break;
			case ECall::Fire:
			{
				auto& Dragon = (I/5)%2 ? Rust : Pale;
				Dragon.Pos = Fighter.Pos + FVec{0, 60, 0};
				Dragon.bBreathing = true;
				break;
			}
			default: assert(false);
			}
			auto Line = D.Update(20.f, *B, &Fighter, Pale, Rust, false, EOrder::None);
			assert(Line.Speech && Line.Speaker >= 8);
			assert(Line.Call == Call);
			if (Call == ECall::Fire)
			{
				bool Friendly = Line.Side() == int(Rust.bBreathing);
				assert(Friendly == (std::string(Line.Speech->Clip).find("_03") != std::string::npos));
			}
			else assert(Line.Side() == S);
			Shouts.insert(Line.Speech->Clip);
		}
	}
	assert(Shouts.size() == 42);
	// Nobody on the ground is heard from the air, and nobody far off is heard at all.
	for (int High = 0; High < 2; ++High) for (int Seed = 0; Seed < 20; ++Seed)
	{
		FDialogue Alone(Seed + 1u);
		B->Time = Start;
		Fighter.Pos = High ? Spot[0] + FVec{0, 80, 0} : Spot[0] + FVec{0, 0, -2000};
		Alone.Begin(0);
		Alone.Update(0.016f, *B, &Fighter, Pale, Rust, false, EOrder::None);
		for (int I = 0; I < 60; ++I)
		{
			B->Events.clear();
			Pale.Pos = Rust.Pos = Fighter.Pos + FVec{0, 70, 0};
			Pale.bBreathing = Rust.bBreathing = I % 2 == 0;
			Rust.Health -= 1;
			for (const EEvent Type : {EEvent::Charge, EEvent::PointTaken, EEvent::Rout, EEvent::Blow})
				B->Events.push_back({Type, Spot[0].X, Spot[0].Y, Spot[0].Z, 0, 0, 0, I % 2, false, 1, EMet::Flesh});
			assert(!Alone.Update(7.f, *B, &Fighter, Pale, Rust, false, EOrder::None).Speech);
		}
	}
	// One rider hears another in the air beside them, and not across the valley.
	for (const float Gap : {50.f, 150.f})
	{
		FDialogue Riders(9u);
		FDragon Mine(0), Theirs(1);
		B->Events.clear();
		Mine.Pos = Spot[0] + FVec{0, 200, 0};
		Theirs.Pos = Mine.Pos + FVec{Gap, 0, 0};
		Riders.Begin(3);
		Riders.Update(0.016f, *B, nullptr, Mine, Theirs, false, EOrder::None);
		Theirs.Health -= 10;
		const auto Line = Riders.Update(8.f, *B, nullptr, Mine, Theirs, false, EOrder::None);
		assert(Gap < 100.f ? Line.Speaker == 7 && Line.Call == ECall::Hurt : !Line.Speech);
	}
	std::puts("701 lines that fit the new field, 8 heroes, all six reactions, rematches, both results, 42 soldier shouts, and who is within hearing OK");
}
