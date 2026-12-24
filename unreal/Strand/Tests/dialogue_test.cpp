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
	const ECall Soldier[] = {ECall::Charge, ECall::Ground, ECall::Tide, ECall::Fire, ECall::Wounded, ECall::Ranks};
	for (int Who = 0; Who < 10; ++Who)
	{
		for (int Group = 0; Group < 6; ++Group)
		{
			const ECall Call = Who < 8 ? ECall(Group) : Soldier[Group];
			const FSpeech* Last = nullptr;
			const int Size = Who < 8 ? 15 : 5;
			for (int I = 0; I < Size; ++I)
			{
				const FUtterance Line = Deck.Draw(Who, Call);
				assert(Line.Speaker == Who && Line.Call == Call && Line.Speech && Line.Speech != Last);
				assert(Line.Side() == (Who < 8 ? Who / 4 : Who - 8));
				assert(Texts.insert(Line.Speech->Text).second && Clips.insert(Line.Speech->Clip).second);
				Last = Line.Speech;
			}
			assert(Deck.Draw(Who, Call).Speech != Last);
		}
	}
	assert(Clips.size() == 780 && Texts.size() == 780);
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
	FDialogue D(471u);
	std::set<std::string> Shouts;
	for (int S = 0; S < 2; ++S)
	{
		const int Hero = 4 * S;
		for (int I = 0; I < 600; ++I)
		{
			B->Time = 0;
			B->EarX = B->EarZ = 0;
			B->Events.clear();
			Pale.bBreathing = Rust.bBreathing = false;
			D.Begin(Hero);
			D.Update(0.016f, *B, &Fighter, Pale, Rust, false, EOrder::None);
			const ECall Call = Soldier[I % 6];
			switch (Call)
			{
			case ECall::Charge:
				B->Events.push_back({EEvent::Charge, 0, 0, 0, 0, 0, 0, S, false, 0});
				B->Companies[0].Arm = Blade;
				break;
			case ECall::Ground: B->Events.push_back({EEvent::PointTaken, 0, 0, 0, 0, 0, 0, 1-S, false, (I/6)%5}); break;
			case ECall::Wounded: B->Events.push_back({EEvent::Blow, 0, 0, 0, 0, 0, 0, 1-S, false, 1, EMet::Flesh}); break;
			case ECall::Ranks: B->Events.push_back({EEvent::Rout, 0, 0, 0, 0, 0, 0, S, false, 0}); break;
			case ECall::Tide: B->Time = 550; B->Tide = TideAt(B->Time); B->EarZ = ShoreZ(B->Tide); break;
			case ECall::Fire:
			{
				auto& Dragon = (I/6)%2 ? Rust : Pale;
				Dragon.Pos = {};
				Dragon.bBreathing = true;
				break;
			}
			default: assert(false);
			}
			auto Line = D.Update(20.f, *B, &Fighter, Pale, Rust, false, EOrder::None);
			assert(Line.Speech);
			if (Line.Speaker < 8) { assert(Call == ECall::Fire); continue; }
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
	assert(Shouts.size() == 60);
	std::puts("780 unique lines, 8 heroes, all six reactions, rematches, both results and 60 soldier shouts OK");
}
