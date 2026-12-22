#include "StrandSoundscape.h"

namespace Strand
{
namespace
{
constexpr float SoundSpeed = 343.f, Near = 45.f;      // beyond Near, single soldiers are part of the crowd's own sound
constexpr float Pi = 3.1415927f, Level = 0.4f, OwnLevel = 0.42f;      // single sounds are recorded at full scale; this leaves room for dozens at once
constexpr float WallX = -330.f, RiverZ = 330.f, FordX = 30.f;      // the town's wall, the middle of the Mander and its ford, as TEAM.md has them
const FVec Belfry{-450.f, 24.f, -70.f}, GateAt{WallX, 3.f, 0.f};
ESound Voice(ESound First, int Which) { return ESound(int(First) + Which); }
float Dist(const FVec& A, const FVec& B) { return (A - B).Length(); }
}

const std::array<FSoundInfo, size_t(ESound::Count)> SoundInfo{{
	{"clash", 8, 0.75f, 3, 90, EBus::Effects, 2, 4}, {"clash_heavy", 6, 0.85f, 4, 120, EBus::Effects, 1, 1.5f}, {"shield", 8, 0.8f, 3, 80, EBus::Effects, 2, 3.5f}, {"armor", 8, 0.7f, 3, 70, EBus::Effects, 2, 3}, {"flesh", 6, 0.7f, 2, 35, EBus::Effects, 2, 1.5f},
	{"swing", 6, 0.35f, 2, 25, EBus::Effects, 1, 1.5f}, {"swing_heavy", 4, 0.45f, 2, 30, EBus::Effects, 1, 1}, {"fall", 6, 0.6f, 3, 50, EBus::Effects, 2, 1.5f}, {"mail", 8, 0.22f, 2, 18, EBus::Effects, 1, 2},
	{"bow", 6, 0.45f, 5, 85, EBus::Effects, 4, 6}, {"arrow_by", 6, 0.6f, 2, 20, EBus::Effects, 2, 2}, {"arrow_ground", 5, 0.5f, 2, 40, EBus::Effects, 3, 3}, {"arrow_wood", 6, 0.6f, 2, 50, EBus::Effects, 3, 2.5f},
	{"step_grass", 10, 0.3f, 2, 28, EBus::Effects, 2, 5}, {"step_mud", 8, 0.32f, 2, 28, EBus::Effects, 2, 5}, {"step_water", 8, 0.35f, 2, 35, EBus::Effects, 2, 5}, {"shout", 16, 0.5f, 4, 110, EBus::Voices, 4, 1.8f}, {"cry", 8, 0.5f, 4, 90, EBus::Voices, 1, 0.7f}, {"grunt", 14, 0.4f, 3, 45, EBus::Voices, 2, 1.8f},
	{"horn_blacks", 0, 0.8f, 25, 900, EBus::Voices, 1, 0.5f}, {"horn_greens", 0, 0.9f, 25, 900, EBus::Voices, 1, 0.5f}, {"horn_dustin", 0, 1.f, 35, 1100, EBus::Voices, 1, 0.5f},
	{"bell", 3, 0.9f, 60, 1300, EBus::Effects, 1, 1}, {"postern", 0, 0.9f, 12, 260, EBus::Effects, 1, 1}, {"gate", 0, 1.f, 30, 600, EBus::Effects, 1, 1}, {"collapse", 5, 1.f, 40, 800, EBus::Effects, 1, 0.5f},
	{"roar_tessarion", 3, 0.85f, 25, 900, EBus::Effects, 1, 0.5f}, {"roar_vermithor", 3, 1.f, 45, 1500, EBus::Effects, 1, 0.5f}, {"roar_silverwing", 3, 1.f, 38, 1300, EBus::Effects, 1, 0.5f},
	{"flap_tessarion", 4, 0.65f, 8, 160, EBus::Effects, 1, 4}, {"flap_vermithor", 4, 1.f, 18, 360, EBus::Effects, 1, 3}, {"flap_silverwing", 4, 0.9f, 15, 300, EBus::Effects, 1, 3},
	{"firestart_tessarion", 0, 0.8f, 18, 400, EBus::Effects, 1, 1}, {"firestart_vermithor", 0, 1.f, 30, 600, EBus::Effects, 1, 1}, {"firestart_silverwing", 0, 0.95f, 25, 550, EBus::Effects, 1, 1},
	{"music_won", 0, 0.9f, 1, 1, EBus::Music, 1, 1}, {"music_lost", 0, 0.9f, 1, 1, EBus::Music, 1, 1},
}};
const std::array<FBedInfo, size_t(EBed::Count)> BedInfo{{
	{"wind", 0, 0, EBus::Effects, false}, {"meadow", 0, 0, EBus::Effects, false}, {"river", 40, 520, EBus::Effects, true}, {"ford", 22, 280, EBus::Effects, true}, {"wading", 0, 0, EBus::Effects, false}, {"town_fire", 90, 1100, EBus::Effects, true}, {"bells", 60, 1300, EBus::Effects, true},
	{"crowd_far", 120, 1500, EBus::Voices, true}, {"fight_near_1", 20, 200, EBus::Voices, true}, {"fight_near_2", 20, 200, EBus::Voices, true}, {"fight_near_3", 20, 200, EBus::Voices, true},
	{"march", 12, 120, EBus::Effects, true}, {"breath_tessarion", 16, 360, EBus::Effects, true}, {"breath_vermithor", 30, 580, EBus::Effects, true}, {"breath_silverwing", 25, 500, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true},
	{"music_calm", 0, 0, EBus::Music, false}, {"music_battle", 0, 0, EBus::Music, false}, {"music_peak", 0, 0, EBus::Music, false},
}};

void FSoundscape::Reset()
{
	Cues.clear(); Beds = {}; Heat = Clock = Duck = 0; LastCount = -1; Tokens.fill(0.f); Knot = {{-1, -1, -1}}; Marching = -1; HornRest = {{0, 0}}; RoarRest = {{8, 14, 21}}; WasFlap = {}; WasBreathing = WasDown = {}; Fires = {}; PlayerPhase = PlayerAttack = 0; bWasOver = false; Scenes.clear(); Alight = Toll = 0; bBetrayed = bOpened = false; Blaze = {WallX - 70.f, 6.f, 0.f};
}
void FSoundscape::Add(ESound S, const FVec& At, float Loud, float Delay, bool bMine)
{
	const float D = bMine ? 0.f : Dist(At, Ears.Pos); if (D > SoundInfo[size_t(S)].Inner + SoundInfo[size_t(S)].Falloff) return;
	const bool bMusic = SoundInfo[size_t(S)].Bus == EBus::Music; Cues.push_back({S, At, Loud * SoundInfo[size_t(S)].Gain * (bMusic ? 1.f : bMine ? OwnLevel : Level), 0.93f + 0.14f * Rand.Next(), Delay + D / SoundSpeed, bMine});
}
void FSoundscape::Ease(EBed B, float To, float Rate, float Dt) { float& L = Bed(B).Loud; L += (To - L) * (1.f - std::exp(-Rate * Dt)); if (L < 0.0005f && To <= 0.f) L = 0; }
ESound FSoundscape::StepOn(const FBattle& B, float X, float Y, float Z) const
{
	if (Y < WaterAt(X, Z, B.Tide) - 0.03f) return ESound::StepWater; const FGroundMix On = GroundMix(X, Z); return On.Mud + 0.7f * On.Churn > 0.5f ? ESound::StepMud : ESound::StepGrass;
}

void FSoundscape::Update(float Dt, const FBattle& B, const FDragons& Dragons, const FEars& InEars)
{
	Ears = InEars; Clock += Dt; Cues.clear();
	if (LastCount != B.Count)
	{
		WasPhase = B.Phase; WasAct = B.ActT; Passed.assign(FBattle::MaxArrows, 1); NextArrow = B.Arrows.Next; LastCount = B.Count;
	}
	if (Ears.bField) { Soldiers(B); Arrows(B, Dt); Events(B); Player(B); }
	for (const FHappening& H : Scenes) Scene(H.What, H.At); Scenes.clear();
	Beasts(Dragons, Dt); Crowds(B, Dt); Land(B, Dragons, Dt); Town(B, Dt); Music(B, Dt);

	// the closest first, then no more of any one kind than the ear could follow
	std::stable_sort(Cues.begin(), Cues.end(), [&](const FCue& P, const FCue& Q) { return P.bMine != Q.bMine ? P.bMine : P.Delay < Q.Delay; });
	std::array<int, size_t(ESound::Count)> Used{}; for (size_t S = 0; S < Tokens.size(); ++S) Tokens[S] = std::min(float(SoundInfo[S].Most), Tokens[S] + SoundInfo[S].PerSecond * Dt);
	Cues.erase(std::remove_if(Cues.begin(), Cues.end(), [&](const FCue& C) { if (C.bMine) return false; const size_t S = size_t(C.Sound); if (Tokens[S] < 1.f || Used[S] >= SoundInfo[S].Most) return true; Tokens[S] -= 1.f; ++Used[S]; return false; }), Cues.end());
}

// footsteps, harness and the shouts men give as they strike. Blows, falls and arrows come as events.
void FSoundscape::Soldiers(const FBattle& B)
{
	const float EX = Ears.Pos.X, EZ = Ears.Pos.Z;
	for (int I = 0; I < B.Count; ++I)
	{
		const float Phase = B.Phase[I], OldPhase = WasPhase[I], ActT = B.ActT[I], OldAct = WasAct[I]; WasPhase[I] = Phase; WasAct[I] = ActT;
		const float A = B.X[I] - EX, C = B.Z[I] - EZ, D2 = A * A + C * C; if (D2 > Near * Near || B.Out[I] || B.Dead[I] > 0.f) continue;
		const FVec Foot{B.X[I], B.Y[I], B.Z[I]}, Chest = Foot + FVec{0, 1.4f, 0};
		// two footfalls to a stride: where the phase passes half a turn and a whole one
		if (D2 < 900.f && B.Amp[I] > 0.12f && (Phase < OldPhase || (OldPhase < Pi && Phase >= Pi))) { Add(StepOn(B, Foot.X, Foot.Y, Foot.Z), Foot, 0.5f + 0.5f * B.Amp[I]); if (D2 < 200.f && Rand.Next() < 0.3f) Add(ESound::Mail, Chest); }
		if (B.Act[I] == EAct::Swing && (ActT < OldAct || OldAct == 0.f) && ActT > 0.f && Rand.Next() < 0.25f) Add(Rand.Next() < 0.2f ? ESound::Shout : ESound::Grunt, Chest, 0.6f + 0.4f * Rand.Next(), 0.1f);
	}
}
// arrows going past the listener
void FSoundscape::Arrows(const FBattle& B, float Dt)
{
	const FBattle::FArrows& A = B.Arrows; for (int K = NextArrow; K != A.Next; K = (K + 1) % FBattle::MaxArrows) Passed[K] = A.Mine[K]; NextArrow = A.Next;
	for (int K = 0; K < FBattle::MaxArrows; ++K)
	{
		if (!A.On[K] || Passed[K]) continue; const FVec To = FVec{A.X[K], A.Y[K], A.Z[K]} - Ears.Pos; if (To.Dot(To) > 3600.f) continue;
		// the sound's own rise takes a third of a second, so it is started that long before the arrow is closest
		const FVec V{A.VX[K], A.VY[K], A.VZ[K]}; const float T = -To.Dot(V) / std::max(1.f, V.Dot(V)); if (T > 0.35f + Dt) continue; Passed[K] = 1; const FVec Closest = To + V * T; if (T > 0.2f && Closest.Length() < 7.f) Add(ESound::ArrowBy, Ears.Pos + Closest);
	}
}
void FSoundscape::Events(const FBattle& B)
{
	int Own = 0;
	for (const FBattleEvent& E : B.Events)
	{
		const FVec At{E.X, E.Y, E.Z}, Over{E.X, HeightAt(E.X, E.Z) + 1.8f, E.Z};
		switch (E.Type)
		{
		case EEvent::Blow:
		{
			// the player's own blows, given or taken, always sound, a few at most in one sweep
			const FFighter* F = Ears.Fighter; const bool bTaken = E.Index == B.Player && E.Met != EMet::Air, bGiven = F && F->bLanded && E.Side == F->Hero.Side && std::hypot(E.X - F->Pos.X, E.Z - F->Pos.Z) < F->Hero.Range * 1.2f, bMine = (bTaken || bGiven) && ++Own <= 3;
			const float Loud = (0.55f + 0.5f * E.Strength) * (bMine ? 1.15f : 1.f), Q = Rand.Next();
			if (E.Met == EMet::Air) { Add(E.Strength > 0.7f ? ESound::SwingHeavy : ESound::Swing, At, Loud); break; }
			Add(E.Met == EMet::Weapon ? (E.Strength > 0.75f ? ESound::ClashHeavy : ESound::Clash) : E.Met == EMet::Shield ? ESound::Shield : E.Met == EMet::Armour ? ESound::Armor : ESound::Flesh, At, Loud, 0, bMine);
			if (E.Met == EMet::Shield && Q < 0.3f) Add(ESound::Clash, At, Loud * 0.5f, 0.01f, bMine); if (E.Met == EMet::Flesh) { if (Q < 0.5f) Add(ESound::Armor, At, Loud * 0.6f, 0, bMine); if (E.bKilled ? Q < 0.6f : Q < 0.4f) Add(E.bKilled && !bTaken ? ESound::Cry : ESound::Grunt, At, 0.9f, 0.05f); }
			break;
		}
		case EEvent::Fall: Add(ESound::Fall, At, 0.5f + 0.5f * E.Strength); break;
		case EEvent::Loose: Add(ESound::Bow, At); break;
		case EEvent::ArrowHit: Add(E.Met == EMet::Flesh ? ESound::Flesh : ESound::ArrowWood, At, 0.8f); if (E.bKilled && Rand.Next() < 0.6f) Add(ESound::Cry, At, 0.8f); break;
		case EEvent::ArrowStuck: Add(ESound::ArrowGround, At); break;
		case EEvent::PlayerArrow: break;
		case EEvent::Charge: if (HornRest[E.Side] <= Clock) { HornRest[E.Side] = Clock + 14.f + 8.f * Rand.Next(); Add(E.Side ? ESound::HornGreens : ESound::HornBlacks, Over); } for (int I = 0; I < 7; ++I) Add(ESound::Shout, Over + FVec{Rand.Next() * 24.f - 12.f, 0, Rand.Next() * 24.f - 12.f}, 0.8f, Rand.Next() * 1.8f); break;
		case EEvent::PosternOpens: Scene(EHappening::PosternOpens, Over); break;
		case EEvent::LeaderDown: Scene(EHappening::LeaderDown, Over); break;
		case EEvent::Betrayal: Scene(EHappening::Betrayal, Over); break;
		case EEvent::GateOpens: Scene(EHappening::GateOpens, Over); break;
		case EEvent::PointTaken: Add(E.Side ? ESound::HornGreens : ESound::HornBlacks, Over); break;
		case EEvent::Rout: for (int I = 0; I < 4; ++I) Add(ESound::Shout, Over + FVec{Rand.Next() * 20.f - 10.f, 0, Rand.Next() * 20.f - 10.f}, 0.7f, Rand.Next()); break;
		}
	}
}
void FSoundscape::Player(const FBattle& B)
{
	if (!Ears.Fighter) return; const FFighter& F = *Ears.Fighter; const FVec At = F.Pos; if (F.Dead > 0.f) { if (PlayerPhase >= 0.f) { Add(ESound::Fall, At, 1.f, 0.35f, true); Add(ESound::Cry, At, 0.8f, 0, true); } PlayerPhase = -1.f; PlayerAttack = 0; return; }
	if (F.Amp > 0.12f && PlayerPhase >= 0.f && (F.Phase < PlayerPhase || (PlayerPhase < Pi && F.Phase >= Pi))) { Add(StepOn(B, At.X, At.Y, At.Z), At, 0.7f + 0.5f * F.Amp, 0, true); Add(ESound::Mail, At, 0.8f, 0, true); } PlayerPhase = F.Phase;
	const bool bHeavy = F.Combo == 2; if (F.Attack > 0.f && (PlayerAttack == 0.f || F.Attack < PlayerAttack)) { Add(bHeavy ? ESound::SwingHeavy : ESound::Swing, At, 1.f, 0.05f, true); if (bHeavy) Add(ESound::Grunt, At, 0.7f, 0.02f, true); } PlayerAttack = F.Attack;
	if (F.bBlocked && F.SinceHit > 0.f) Add(ESound::ClashHeavy, At, 0.7f, 0, true);      // a guard raised at the last moment rings
	if (F.bLoosed) Add(ESound::Bow, At, 1.6f, 0, true);
}
void FSoundscape::Scene(EHappening What, const FVec& At)
{
	auto Voices = [&](ESound Kind, int Many, float Wide, float Loud, float From, float Over) { for (int I = 0; I < Many; ++I) Add(Kind, At + FVec{(Rand.Next() - 0.5f) * Wide, 1.6f, (Rand.Next() - 0.5f) * Wide}, Loud, From + Rand.Next() * Over); };
	switch (What)
	{
	case EHappening::PosternOpens: Add(ESound::Postern, At); Add(ESound::HornDustin, At + FVec{8.f, 2.f, 0}, 1.f, 1.6f); Voices(ESound::Shout, 4, 24.f, 1.f, 4.f, 1.5f); HornRest[0] = Clock + 14.f; break;      // the sally: Lord Dustin's horn has the field to itself
	case EHappening::LeaderDown: Voices(ESound::Cry, 1, 4.f, 1.f, 0.2f, 0.2f); Voices(ESound::Shout, 4, 30.f, 0.8f, 0.8f, 1.5f); break;
	case EHappening::Betrayal: bBetrayed = true; RoarRest[1] = Clock; RoarRest[2] = Clock + 2.5f; break;      // Vermithor roars and Silverwing answers
	case EHappening::GateOpens: bOpened = true; Add(ESound::Gate, At); HornRest[1] = Clock + 14.f; Add(ESound::HornGreens, At + FVec{60.f, 2.f, 0}, 1.f, 5.5f); Voices(ESound::Shout, 4, 40.f, 0.9f, 5.f, 2.f); break;
	}
}
void FSoundscape::Beasts(const FDragons& All, float Dt)
{
	for (FFire& F : Fires) F.Left -= Dt; float Loud = 0;
	for (int S = 0; S < 3; ++S)
	{
		const EBed Breath = EBed(int(EBed::BreathTessarion) + S); if (!All[S]) { Ease(Breath, 0.f, 5.f, Dt); continue; }
		const FDragon& D = *All[S]; const bool bRidden = Ears.Riding == S; const FVec Head = D.Mouth(); const ESound Roar = Voice(ESound::RoarTessarion, S);
		if (D.Flap < WasFlap[S] && D.FlapAmount > 0.4f) Add(Voice(ESound::FlapTessarion, S), D.Pos, std::min(1.f, D.FlapAmount + 0.2f) * (bRidden ? 0.6f : 1.f)); WasFlap[S] = D.Flap;
		if (D.bBreathing && !WasBreathing[S]) { Add(Voice(ESound::FireStartTessarion, S), Head); if (RoarRest[S] <= Clock) { RoarRest[S] = Clock + 9.f + 9.f * Rand.Next(); Add(Roar, Head, 0.8f); } } WasBreathing[S] = D.bBreathing;
		if (D.Down > 0.f && !WasDown[S]) { RoarRest[S] = Clock + 9.f; Add(Roar, Head, 1.f); } WasDown[S] = D.Down > 0.f;
		if (Ears.bField && RoarRest[S] <= Clock) { RoarRest[S] = Clock + 28.f + 30.f * Rand.Next(); Add(Roar, Head, 0.9f); }
		Bed(Breath).At = Head; Ease(Breath, D.bBreathing ? 0.95f : 0.f, D.bBreathing ? 9.f : 5.f, Dt); if (D.bBreathing) Loud = std::max(Loud, std::clamp(1.4f - Dist(D.Pos, Ears.Pos) / 160.f, 0.f, 1.f));
		if (!D.bScorching) continue;
		if (D.Hit.X < WallX + 5.f) { Alight = std::min(1.f, Alight + Dt / 12.f); Blaze = Blaze + (D.Hit - Blaze) * std::min(1.f, Dt * 0.5f); }      // the town has caught
		// keep the three newest patches alight, moving a patch along while the breath walks
		FFire* Best = nullptr; for (FFire& F : Fires) if (F.Left > 0.f && Dist(F.At, D.Hit) < 16.f) Best = &F; if (!Best) { Best = &Fires[0]; for (FFire& F : Fires) if (F.Left < Best->Left) Best = &F; Best->At = D.Hit; } Best->Left = 14.f;
	}
	for (int I = 0; I < 3; ++I) { const EBed Which = EBed(int(EBed::Burn1) + I); if (Fires[I].Left > 0.f) Bed(Which).At = Fires[I].At; Ease(Which, Fires[I].Left > 0.f ? 0.7f * std::min(1.f, Fires[I].Left / 7.f) : 0.f, 2.f, Dt); }
	Duck += (Loud - Duck) * std::min(1.f, Dt * 5.f);      // everything else gives way to dragonfire
}
void FSoundscape::Crowds(const FBattle& B, float Dt)
{
	const float Give = 1.f - 0.4f * Duck; float Men = 0, SX = 0, SZ = 0, Weight = 0, Close = 0;
	auto Pull = [&](const FCompany& U) { const float D2 = (U.X - Ears.Pos.X) * (U.X - Ears.Pos.X) + (U.Z - Ears.Pos.Z) * (U.Z - Ears.Pos.Z); return float(U.Alive) / (900.f + D2); };
	for (const FCompany& U : B.Companies) if (Ears.bField && U.State == EState::Melee) { const float W = Pull(U); Men += U.Alive; SX += U.X * W; SZ += U.Z * W; Weight += W; Close += U.Alive / 150.f * std::max(0.f, 1.f - std::hypot(U.X - Ears.Pos.X, U.Z - Ears.Pos.Z) / 110.f); }
	Heat += (std::min(1.f, Close / 4.f) - Heat) * std::min(1.f, Dt * 0.6f);
	if (Weight > 0.f) { FVec& At = Bed(EBed::CrowdFar).At; const FVec To{SX / Weight, 4.f, SZ / Weight}; At = Bed(EBed::CrowdFar).Loud < 0.01f ? To : At + (To - At) * std::min(1.f, Dt * 0.5f); } Ease(EBed::CrowdFar, Ears.bField ? (0.1f + 0.8f * std::sqrt(std::min(1.f, Men / 7000.f))) * Give : 0.f, 0.8f, Dt);
	// three knots of fighting near the listener, kept until they end or are far outdone, so that the sound does not jump about
	for (int K = 0; K < 3; ++K)
	{
		const EBed Which = EBed(int(EBed::Fight1) + K); auto Taken = [&](const FCompany& U) { for (int J = 0; J < 3; ++J) if (J != K && Knot[J] >= 0 && std::hypot(B.Companies[Knot[J]].X - U.X, B.Companies[Knot[J]].Z - U.Z) < 28.f) return true; return false; };
		int Best = -1; float Score = 0; if (Ears.bField) for (int I = 0; I < int(B.Companies.size()); ++I) { const FCompany& U = B.Companies[I]; if (U.State != EState::Melee || Taken(U)) continue; const float W = Pull(U); if (W > Score) { Score = W; Best = I; } }
		int& Now = Knot[K]; const bool bGood = Now >= 0 && B.Companies[Now].State == EState::Melee && Pull(B.Companies[Now]) * 1.8f > Score && Best >= 0; if (!bGood) { if (Bed(Which).Loud < 0.03f) { Now = Best; if (Now >= 0) Bed(Which).At = {B.Companies[Now].X, HeightAt(B.Companies[Now].X, B.Companies[Now].Z) + 1.5f, B.Companies[Now].Z}; } else { Ease(Which, 0.f, 3.f, Dt); continue; } }
		if (Now < 0) { Ease(Which, 0.f, 2.f, Dt); continue; } const FCompany& U = B.Companies[Now]; FVec& At = Bed(Which).At; At = At + (FVec{U.X, HeightAt(U.X, U.Z) + 1.5f, U.Z} - At) * std::min(1.f, Dt * 2.f); Ease(Which, (0.35f + 0.55f * std::min(1.f, U.Alive / 130.f)) * Give, 1.5f, Dt);
	}
	int Best = -1; float Score = 0; if (Ears.bField) for (int I = 0; I < int(B.Companies.size()); ++I) { const FCompany& U = B.Companies[I]; if ((U.State == EState::Form && U.Speed > 0.f && B.Time > U.Delay) || U.State == EState::Rout) { const float W = Pull(U) * (I == Marching ? 1.6f : 1.f); if (W > Score) { Score = W; Best = I; } } }
	if (Best != Marching && Bed(EBed::March).Loud < 0.03f) { Marching = Best; if (Best >= 0) Bed(EBed::March).At = {B.Companies[Best].X, HeightAt(B.Companies[Best].X, B.Companies[Best].Z), B.Companies[Best].Z}; }
	if (Marching >= 0) { const FCompany& U = B.Companies[Marching]; Bed(EBed::March).At = {U.X, HeightAt(U.X, U.Z), U.Z}; } Ease(EBed::March, Best >= 0 && Best == Marching ? 0.6f * Give : 0.f, 2.f, Dt);
}
// wind, the morning, the river and its ford
void FSoundscape::Land(const FBattle& B, const FDragons& All, float Dt)
{
	const float EX = Ears.Pos.X, EZ = Ears.Pos.Z, Ground = HeightAt(EX, EZ), Water = WaterAt(EX, EZ, B.Tide), Up = std::max(0.f, Ears.Pos.Y - std::max(Water, Ground)); float Rush = 0; if (Ears.Riding >= 0 && All[Ears.Riding]) Rush = std::clamp((All[Ears.Riding]->Speed - 15.f) / 40.f, 0.f, 1.f);
	Ease(EBed::Wind, std::min(1.f, 0.14f + Up / 260.f + 0.6f * Rush) * (1.f - 0.3f * Heat), 1.5f, Dt);
	const float Quiet = Ears.bField ? std::clamp(1.f - 1.6f * Heat - 2.f * Bed(EBed::CrowdFar).Loud - 2.f * Alight, 0.f, 1.f) : 1.f; Ease(EBed::Meadow, 0.45f * Quiet * std::clamp(1.f - Up / 60.f, 0.f, 1.f), 0.5f, Dt);      // the birds stop when the armies meet
	Bed(EBed::River).At = {EX, WaterAt(EX, RiverZ, B.Tide), RiverZ}; Ease(EBed::River, 0.6f * (1.f - 0.4f * Heat), 1.f, Dt); Bed(EBed::Ford).At = {FordX, WaterAt(FordX, RiverZ, B.Tide), RiverZ}; Ease(EBed::Ford, 0.65f * (1.f - 0.3f * Heat), 1.f, Dt);
	const float Deep = Water - Ground; Ease(EBed::Wading, Up < 6.f && Deep > 0.02f ? std::min(0.6f, 0.25f + Deep * 0.4f) : 0.f, 2.f, Dt);
}
// behind the wall: the bell that calls the garrison out, the alarm once the dragons turn, and the fire
void FSoundscape::Town(const FBattle& B, float Dt)
{
	if (!Ears.bField) { Ease(EBed::TownFire, 0.f, 1.f, Dt); Ease(EBed::Bells, 0.f, 1.f, Dt); return; }
	if (B.Time < 42.f && !bBetrayed && Clock >= Toll) { Toll = Clock + 3.4f; Add(ESound::Bell, Belfry); }
	if (bBetrayed) Alight = std::min(1.f, Alight + Dt / 45.f);
	const bool bAlarm = (bBetrayed || Alight > 0.05f) && !bOpened; Bed(EBed::Bells).At = Belfry; Ease(EBed::Bells, bAlarm ? 0.75f : 0.f, bAlarm ? 2.f : 0.7f, Dt);
	Bed(EBed::TownFire).At = Blaze; Ease(EBed::TownFire, Alight > 0.f ? 0.15f + 0.8f * Alight : 0.f, 0.6f, Dt);
	if (Alight > 0.3f && Rand.Next() < 0.11f * Alight * Dt) Add(ESound::Collapse, {WallX - 25.f - 180.f * Rand.Next(), 5.f, -240.f + 460.f * Rand.Next()});
}
void FSoundscape::Music(const FBattle& B, float Dt)
{
	const bool bOver = Ears.bField && B.Winner >= 0; if (bOver && !bWasOver) Add(B.Winner == Ears.Mine ? ESound::Won : ESound::Lost, Ears.Pos, 1.f, 0.4f, true); bWasOver = bOver;
	const float Last = std::min(B.Resolve[0], B.Resolve[1]) < 22.f ? 0.35f : 0.f, Danger = Ears.Fighter && Ears.Fighter->Health < Ears.Fighter->Hero.Health * 0.35f ? 0.2f : 0.f, Want = std::clamp(Heat + Last + Danger + 0.35f * Duck + (Ears.Riding >= 0 && B.Time > 45.f ? 0.45f : 0.f), 0.f, 1.f), Give = 1.f - 0.35f * Duck;
	Ease(EBed::Calm, bOver ? 0.f : !Ears.bField ? 0.6f : 0.42f - 0.2f * Want, bOver ? 2.f : 0.4f, Dt); Ease(EBed::Battle, bOver || !Ears.bField ? 0.f : 0.5f * std::clamp((Want - 0.12f) * 2.5f, 0.f, 1.f) * Give, bOver ? 2.f : 0.45f, Dt); Ease(EBed::Peak, bOver || !Ears.bField ? 0.f : 0.5f * std::clamp((Want - 0.6f) * 3.f, 0.f, 1.f) * Give, bOver ? 2.f : 0.35f, Dt);
}
}
