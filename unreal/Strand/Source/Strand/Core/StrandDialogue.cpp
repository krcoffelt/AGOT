#include "StrandDialogue.h"
#include <cstring>

namespace Strand
{
#include "StrandScript.inl"

namespace
{
constexpr float Shout = 40.f;       // metres a man's voice carries over a battle
constexpr float Command = 65.f;     // an order called to a whole company, measured from its middle
constexpr float Saddle = 90.f;      // from one dragon rider to another

float Apart(const FVec& A, const FVec& B) { return (A - B).Length(); }
// Recorded for the first field, with its ford and its bridge. Nobody says these any more: the armies now meet on dry land north of the town.
bool Elsewhere(const char* Line)
{
	for (const char* Place : {" ford", " bridge", " crossing", "cross the river", "far bank", "riverbank", "shallows", "the water!"}) if (std::strstr(Line, Place)) return true;
	return false;
}
}

FUtterance FScriptDeck::Draw(int Speaker, ECall Call, int Allowed)
{
	const bool Soldier = Speaker >= 8;
	const int Group = Soldier && Call != ECall::Charge ? int(Call) - int(ECall::Ground) + 1 : int(Call);
	if (Speaker < 0 || Speaker >= 10 || (Soldier && Call > ECall::Charge && Call < ECall::Ground) || Group < 0 || Group >= (Soldier ? 5 : 6)) return {};
	const int Size = Soldier ? 5 : 15;
	const int Base = Soldier ? 720 + (Speaker - 8) * 25 : Speaker * 90;
	FBag& Bag = Bags[Speaker][Group];
	Allowed &= (1 << Size) - 1;
	for (int I = 0; I < Size; ++I) if (Elsewhere(Script[Base + Group * Size + I].Text)) Allowed &= ~(1 << I);
	if (!Allowed) return {};
	if (!(Allowed & ~Bag.Used)) Bag.Used &= ~Allowed;
	int Options = Allowed & ~Bag.Used;
	if (Options & ~Bag.Last) Options &= ~Bag.Last;
	int Pick = 0, Count = 0;
	for (int I = 0; I < Size; ++I)
	{
		if (!(Options & (1 << I))) continue;
		++Count;
		if (Random.Next() * Count < 1.f) Pick = I;
	}
	Bag.Last = 1 << Pick;
	Bag.Used |= Bag.Last;
	return {Speaker, Call, &Script[Base + Group * Size + Pick]};
}

void FDialogue::Begin(int InPlayer)
{
	Player = InPlayer;
	Clock = FreeAt = 0;
	NextCompany = 6.f;
	Kills = 0;
	Health = Heroes[Player].Health;
	WasSurging = Finished = false;
	for (int S = 0; S < 2; ++S)
	{
		DragonHealth[S] = Heroes[4 * S + 3].Health;
		Burnt[S] = 0;
		Flame[S] = false;
	}
	for (float& T : Ready) T = 0;
	for (float& T : Rest) T = 0;
	Pending = {};
	Offer(Player, ECall::Charge, 10);
}

void FDialogue::Offer(int Speaker, ECall Call, int Priority, int Allowed)
{
	// Only keep a short-lived reaction. A burst of kills must never build a backlog.
	if (Priority <= Pending.Priority || FreeAt > Clock + 2.f) return;
	if (Clock < Rest[int(Call)] && Speaker != Player) return;
	if (Clock < Ready[Speaker] && Priority < 9) return;
	Pending = {Speaker, Call, Priority, Allowed, Clock + 2.f};
}

void FDialogue::Started(float Duration)
{
	FreeAt = Clock + std::max(2.3f, Duration + 0.3f);
}

bool FDialogue::Hears(const FVec& At, float Range) const { return Apart(At, Ear) < Range; }

// Whether any man of this side stands close enough for the player to hear him. The height counts, so nobody shouts up to a dragon.
bool FDialogue::HearsMan(const FBattle& B, int Side) const
{
	bool Found = false;
	B.Near(Ear.X, Ear.Z, Shout, [&](int I, float) { Found |= I != B.Player && B.Side[I] == Side && Hears({B.X[I], B.Y[I], B.Z[I]}, Shout); });
	return Found;
}

void FDialogue::Companies(const FBattle& B)
{
	// Off-player foot heroes call for a matching active formation. Prefer companies
	// close to the listener, and never treat a ranker's hit as the player's kill.
	int Leader = -1, Side = -1;
	float Best = 1e9f, Nearest = 1e9f;
	for (const FCompany& U : B.Companies)
	{
		if (U.State >= EState::Rout || !U.Alive || B.Time < U.Delay) continue;
		const float D = Apart({U.X, HeightAt(U.X, U.Z), U.Z}, Ear);
		if (D < Nearest) { Nearest = D; Side = U.Side; }
		const int Voice = U.Side * 4 + int(U.Arm);
		if (Voice == Player || Ready[Voice] > Clock) continue;
		const float Score = D + Random.Next() * 40.f;
		if (D < Command && Score < Best) { Best = Score; Leader = Voice; }
	}
	if (Side < 0) return;
	if (Leader >= 0 && Random.Next() < 0.64f)
		Offer(Leader, ECall::Order, 2);
	else if (HearsMan(B, Side))
		Offer(8 + Side, B.Time < 65.f ? ECall::Charge : ECall::Ranks, 1);
}

void FDialogue::Events(const FBattle& B)
{
	for (const FBattleEvent& E : B.Events)
	{
		if (E.Type == EEvent::PointTaken)
		{
			// Northern Camp, North Field, Gate Road, Market Square, The Castle. Each mask addresses variants 1..5. The Greens have no recorded words for the first three.
			static constexpr int AtPoint[2][5] = {{0b10001, 0b10001, 0b10000, 0b10000, 0b10000}, {0, 0, 0, 0b00001, 0b01000}};
			if (E.Index >= 0 && E.Index < 5 && E.Side >= 0 && E.Side < 2 && AtPoint[1 - E.Side][E.Index] && HearsMan(B, 1 - E.Side))
				Offer(8 + (1 - E.Side), ECall::Ground, 5, AtPoint[1 - E.Side][E.Index]);
		}
		else if (E.Type == EEvent::Charge && Hears({E.X, E.Y, E.Z}, Command))
		{
			if (E.Index < 0 || E.Index >= int(B.Companies.size())) continue;
			const int Leader = 4 * E.Side + int(B.Companies[E.Index].Arm);
			if (Leader != Player && Random.Next() < 0.5f) Offer(Leader, ECall::Charge, 3);
			else Offer(8 + E.Side, ECall::Charge, 3);
		}
		else if (E.Type == EEvent::Blow && E.Met == EMet::Flesh && !E.bKilled && E.Index != B.Player && Hears({E.X, E.Y, E.Z}, Shout))
			Offer(8 + (1 - E.Side), ECall::Wounded, 2);
		else if (E.Type == EEvent::Rout && Hears({E.X, E.Y, E.Z}, Command))
			Offer(8 + E.Side, ECall::Ranks, 2);
	}
}

FUtterance FDialogue::Update(float Dt, const FBattle& B, const FFighter* Fighter, const FDragon& Pale, const FDragon& Rust, bool Surge, EOrder Order)
{
	if (Finished) return {};
	Clock += Dt;
	if (B.Winner >= 0)
	{
		Finished = true;
		Pending = {};
		return Deck.Draw(Player, B.Winner == Heroes[Player].Side ? ECall::Win : ECall::Lose);
	}
	if (Clock > Pending.Until) Pending = {};
	const FDragon* Dragons[] = {&Pale, &Rust};
	Ear = Fighter ? Fighter->Pos : Dragons[Heroes[Player].Side]->Pos;
	const bool Down = Fighter ? Fighter->IsDown() : Dragons[Heroes[Player].Side]->Down > 0.f;
	if (!Down)
	{
		if (Order != EOrder::None) Offer(Player, Order == EOrder::Charge ? ECall::Charge : ECall::Order, 9);
		if (B.PlayerKills > Kills) Offer(Player, ECall::Kill, 7);
		if (Surge && !WasSurging && Clock >= Rest[int(ECall::Charge)]) Offer(Player, ECall::Charge, 6);
		if (Fighter && Fighter->Health < Health) Offer(Player, ECall::Hurt, 8);
	}
	else if (Pending.Speaker == Player) Pending = {};
	if (Fighter) Health = Fighter->Health;
	Kills = B.PlayerKills;
	WasSurging = Surge;
	for (int S = 0; S < 2; ++S)
	{
		const FDragon& D = *Dragons[S];
		const int Rider = 4 * S + 3;
		const bool Near = Rider == Player || Hears(D.Pos, Fighter ? Shout : Saddle);
		if (D.Down <= 0 && Near)
		{
			if (D.Health < DragonHealth[S]) Offer(Rider, ECall::Hurt, Rider == Player ? 8 : 4);
			if (Rider != Player && D.FireKills > Burnt[S]) Offer(Rider, ECall::Kill, 4);
			if (D.bBreathing && !Flame[S])
			{
				if (Rider == Player) Offer(Rider, ECall::Order, 6);
				else if (Random.Next() < 0.45f)
					Offer(Rider, D.Pitch < -0.22f ? ECall::Charge : ECall::Order, 3);
			}
		}
		// The men warn each other of a dragon that is still some way off. The third warning on either side identifies a friendly one.
		if (D.Down <= 0 && D.bBreathing && !Flame[S] && Hears(D.Pos, 180.f))
		{
			const bool Friendly = Random.Next() < 0.2f;
			const int Crier = Friendly ? S : 1 - S;
			if (HearsMan(B, Crier)) Offer(8 + Crier, ECall::Fire, 3, Friendly ? 0b00100 : 0b11011);
		}
		DragonHealth[S] = D.Health;
		Flame[S] = D.bBreathing;
		Burnt[S] = D.FireKills;
	}
	if (Clock >= NextCompany)
	{
		NextCompany = Clock + 7.f + 6.f * Random.Next();
		Companies(B);
	}
	if (FreeAt <= Clock + 2.f) Events(B);
	if (Pending.Speaker < 0 || Clock < FreeAt) return {};
	const FRequest Selected = Pending;
	Pending = {};
	Ready[Selected.Speaker] = Clock + (Selected.Speaker == Player ? 4.5f : 8.f) + Random.Next() * 3.f;
	Rest[int(Selected.Call)] = Clock + 11.f + 6.f * Random.Next();
	return Deck.Draw(Selected.Speaker, Selected.Call, Selected.Allowed);
}
}
