#include "StrandTale.h"

namespace Strand
{
void FTale::Begin(FBattle& B, FWing& Wing)
{
	B.bFated = Mode == EMode::Written;
	if (B.bFated) for (FLeader& L : B.Leaders) L.bSpared = true;
	if (Hero >= 0 && Heroes[size_t(Hero)].Dragon >= 0) Wing[size_t(Heroes[size_t(Hero)].Dragon)].Join();
}
void FTale::Turn(FBattle& B, FDragon& D)
{
	D.Side = 1; if (D.Down <= 0.f) D.Health = D.MaxHealth; D.BurnTown(Mode == EMode::Written ? 4 : 5); BetrayedAt = B.Time;
	B.Events.push_back({EEvent::Betrayal, D.Pos.X, D.Pos.Y, D.Pos.Z, 0, 0, 0, 1, false, D.Id}); B.Cheer(0, -0.08f, 0.f, 0.f, 2000.f);
}
void FTale::Update(float Dt, FBattle& B, FWing& Wing, int PlayerFalls)
{
	const float T = B.Time; const bool bWritten = Mode == EMode::Written;
	auto Down = [&](ELeader L) { return B.Leaders[L].bDown; };
	for (FLeader& L : B.Leaders) if (L.bPlayed && !L.bDown && PlayerFalls > 0 && !bWritten) B.Fell(ELeader(&L - B.Leaders.data()));
	for (const FDragon& D : Wing) if (D.bBreathing && D.Side == 1 && D.Hit.X < WallX && D.Hit.X > WallX - 320.f) TownFire = std::min(1.f, TownFire + Dt * 0.035f);
	if (B.Winner >= 0) { if (B.Winner == 1 && !bGate) { bGate = true; B.Events.push_back({EEvent::GateOpens, WallX, HeightAt(WallX, GateZ), GateZ, 0, 0, 0, 1, false, 0}); } Choice = Choice == EChoice::Asking ? EChoice::Loyal : Choice; return; }

	if (!B.bSallied && T > (Hero == 0 ? DustinSallyAt : SallyAt)) B.OpenPostern();
	if (!bCharged && T > ChargeAt) { bCharged = true; B.Send(EUnit::Heavy, 0.3f); B.Send(EUnit::House, 0.3f); }

	// the Wolves reach Lord Ormund. As it was written, Dustin kills Ser Bryndon and then Ormund, and does not outlive them long
	if (bWritten)
	{
		if (Meet == 0.f)
		{
			float Gap = 1e9f; for (const FCompany& W : B.Companies) if (W.Unit == EUnit::Wolves && W.Counted) for (const FCompany& H : B.Companies) if (H.Unit == EUnit::House) Gap = std::min(Gap, std::hypot(W.X - H.X, W.Z - H.Z));
			if (Gap < 16.f || T > OrmundBy) Meet = T;
		}
		if (Meet > 0.f) { if (T > Meet + 8.f) B.Fell(Bryndon); if (T > Meet + 18.f) B.Fell(Ormund); if (T > Meet + 28.f) B.Fell(Dustin); }
		if (bDaeron && T > DaeronAt + 25.f) B.Fell(Pate); if (bDaeron && T > DaeronAt + 32.f) B.Fell(Grey);
	}
	if (!bDaeron && (T > (Hero == 3 ? HughTessarionBy : TessarionBy) || (T > 150.f && Down(Ormund)))) { bDaeron = true; DaeronAt = T; FDragon& D = Wing[Tessarion]; D.Join(); B.Events.push_back({EEvent::DragonComes, D.Pos.X, D.Pos.Y, D.Pos.Z, 0, 0, 0, D.Side, false, D.Id}); B.Cheer(1, 0.1f, 0.f, 0.f, 2000.f); }
	if (bDaeron && !bUlf && T > DaeronAt + BetrayalAfter)
	{
		bUlf = true; Turn(B, Wing[Silverwing]);
		if (Hero == 3 && !bWritten) { Choice = EChoice::Asking; ChoiceLeft = ChoiceTime; } else { Choice = EChoice::Turned; Turn(B, Wing[Vermithor]); }
	}
	if (Choice == EChoice::Asking)
	{
		ChoiceLeft -= Dt; if (Answer < 0 && ChoiceLeft <= 0.f) Answer = 0;
		if (Answer == 1) { Choice = EChoice::Turned; Turn(B, Wing[Vermithor]); } else if (Answer == 0) { Choice = EChoice::Loyal; B.Cheer(0, 0.15f, 0.f, 0.f, 2000.f); }
	}
	if (bWritten && BetrayedAt > 0.f && T > BetrayedAt + GateAfter) { B.Decide(1); }
}
}
