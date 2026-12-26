#include "StrandSoundscape.h"
#include "StrandPlace.h"
#include "StrandPlanGround.h"
#include "StrandGround.h"
#include "StrandSiege.h"

namespace Strand
{
namespace
{
constexpr float SoundSpeed = 343.f, Near = 45.f;      // beyond Near, single soldiers are part of the crowd's own sound
constexpr float Pi = 3.1415927f, Level = 0.4f, OwnLevel = 0.42f;      // single sounds are recorded at full scale; this leaves room for dozens at once
const FVec Belfry{Place::X(-42.f), 30.f, Place::Z(46.f)};      // the sept, north-west of the market
// The Mander runs past the west of the town. The nearest of it to a listener, and the nearest of its two fords.
FVec Riverside(const FVec& Ear, float Tide)
{
	FVec Best{0.f, Tide, 0.f}; float Least = 1e9f;
	for (int K = -20; K <= 20; ++K)
	{
		const float Z = Ear.Z + K * 25.f, X = Place::X(Plan::RiverX(Place::PlanZ(Z))), D = std::hypot(X - Ear.X, Z - Ear.Z);
		if (D < Least) { Least = D; Best.X = X; Best.Z = Z; }
	}
	return Best;
}
constexpr float Fords[2][2]{{Place::X(-205.f), Place::Z(520.f)}, {Place::X(-560.f), Place::Z(-25.f)}};
float Dist(const FVec& A, const FVec& B) { return (A - B).Length(); }
}

const std::array<FSoundInfo, size_t(ESound::Count)> SoundInfo{{
	{"clash", 8, 0.75f, 3, 90, EBus::Effects, 2, 4}, {"clash_heavy", 6, 0.85f, 4, 120, EBus::Effects, 1, 1.5f}, {"shield", 8, 0.8f, 3, 80, EBus::Effects, 2, 3.5f}, {"armor", 8, 0.7f, 3, 70, EBus::Effects, 2, 3}, {"flesh", 6, 0.7f, 2, 35, EBus::Effects, 2, 1.5f},
	{"swing", 6, 0.35f, 2, 25, EBus::Effects, 1, 1.5f}, {"swing_heavy", 4, 0.45f, 2, 30, EBus::Effects, 1, 1}, {"fall", 6, 0.6f, 3, 50, EBus::Effects, 2, 1.5f}, {"mail", 8, 0.22f, 2, 18, EBus::Effects, 1, 2},
	{"bow", 6, 0.45f, 5, 85, EBus::Effects, 4, 6}, {"arrow_by", 6, 0.6f, 2, 20, EBus::Effects, 2, 2}, {"arrow_ground", 5, 0.5f, 2, 40, EBus::Effects, 3, 3}, {"arrow_wood", 6, 0.6f, 2, 50, EBus::Effects, 3, 2.5f},
	{"step_grass", 10, 0.3f, 2, 28, EBus::Effects, 2, 5}, {"step_stone", 8, 0.32f, 2, 32, EBus::Effects, 2, 5}, {"step_mud", 8, 0.32f, 2, 28, EBus::Effects, 2, 5}, {"step_water", 8, 0.35f, 2, 35, EBus::Effects, 2, 5}, {"shout", 16, 0.5f, 4, 110, EBus::Voices, 4, 2.5f},
	{"cry", 8, 0.5f, 4, 90, EBus::Voices, 1, 0.7f}, {"grunt", 14, 0.4f, 3, 45, EBus::Voices, 2, 1.8f},
	{"horn_blacks", 0, 0.8f, 25, 900, EBus::Voices, 1, 0.5f}, {"horn_greens", 0, 0.9f, 25, 900, EBus::Voices, 1, 0.5f}, {"horn_wolves", 0, 1.f, 35, 1100, EBus::Voices, 1, 0.5f}, {"roar_ashwing", 3, 0.85f, 25, 900, EBus::Effects, 1, 0.5f}, {"roar_cindermaw", 3, 1.f, 45, 1500, EBus::Effects, 1, 0.5f},
	{"flap_ashwing", 4, 0.65f, 8, 160, EBus::Effects, 1, 4}, {"flap_cindermaw", 4, 1.f, 18, 360, EBus::Effects, 1, 3}, {"firestart_ashwing", 0, 0.8f, 18, 400, EBus::Effects, 1, 1}, {"firestart_cindermaw", 0, 1.f, 30, 600, EBus::Effects, 1, 1},
	{"music_won", 0, 0.9f, 1, 1, EBus::Music, 1, 1}, {"music_lost", 0, 0.9f, 1, 1, EBus::Music, 1, 1},
	{"scorpion_pawl", 6, 0.4f, 3, 70, EBus::Effects, 2, 9}, {"scorpion_aim", 3, 0.6f, 25, 330, EBus::Effects, 2, 1}, {"scorpion_lock", 2, 1.4f, 70, 420, EBus::Effects, 1, 2}, {"scorpion_loose", 4, 1.4f, 35, 700, EBus::Effects, 2, 2},
	{"bolt_past", 4, 1.7f, 8, 70, EBus::Effects, 2, 3}, {"bolt_strike", 3, 1.6f, 15, 300, EBus::Effects, 1, 2}, {"bolt_earth", 4, 1.f, 8, 160, EBus::Effects, 2, 2}, {"scorpion_ruin", 2, 1.4f, 30, 650, EBus::Effects, 1, 1},
	{"hoof", 10, 0.75f, 3, 75, EBus::Effects, 5, 26}, {"horse_snort", 5, 0.6f, 3, 45, EBus::Effects, 1, 0.8f}, {"horse_neigh", 5, 0.8f, 8, 170, EBus::Effects, 2, 1}, {"saddle", 6, 0.35f, 1.5f, 14, EBus::Effects, 1, 3}, {"whistle", 2, 0.8f, 4, 80, EBus::Effects, 1, 1},
	{"bell", 3, 0.9f, 60, 1300, EBus::Effects, 1, 1}, {"gate", 0, 1.f, 20, 420, EBus::Effects, 1, 1}, {"collapse", 5, 1.f, 40, 800, EBus::Effects, 1, 0.5f}, {"ram", 5, 1.f, 30, 750, EBus::Effects, 1, 1.5f}, {"hew", 6, 0.7f, 6, 130, EBus::Effects, 2, 3},
	{"ladder_up", 3, 0.8f, 10, 170, EBus::Effects, 1, 1}, {"ladder_down", 3, 0.95f, 14, 240, EBus::Effects, 1, 1}, {"rung", 6, 0.4f, 2, 32, EBus::Effects, 2, 4}, {"stones", 4, 0.9f, 8, 150, EBus::Effects, 1, 1.5f}, {"quench", 0, 0.7f, 4, 70, EBus::Effects, 1, 1}, {"drum", 3, 1.f, 30, 500, EBus::Effects, 1, 3},
	{"dragon_land", 3, 1.5f, 18, 420, EBus::Effects, 2, 1}, {"dragon_step", 5, 1.1f, 9, 170, EBus::Effects, 2, 5}, {"dragon_snap", 3, 1.f, 9, 170, EBus::Effects, 1, 2}, {"dragon_bite", 4, 1.4f, 12, 260, EBus::Effects, 1, 2},
}};
const std::array<FBedInfo, size_t(EBed::Count)> BedInfo{{
	{"wind", 0, 0, EBus::Effects, false}, {"meadow", 0, 0, EBus::Effects, false}, {"river", 40, 520, EBus::Effects, true}, {"ford", 22, 280, EBus::Effects, true}, {"wading", 0, 0, EBus::Effects, false}, {"town_fire", 60, 900, EBus::Effects, true}, {"bells", 60, 1300, EBus::Effects, true},
	 {"crowd_far", 120, 1500, EBus::Voices, true}, {"fight_near_1", 20, 200, EBus::Voices, true}, {"fight_near_2", 20, 200, EBus::Voices, true}, {"fight_near_3", 20, 200, EBus::Voices, true},
	{"march", 12, 120, EBus::Effects, true}, {"breath_ashwing", 16, 360, EBus::Effects, true}, {"breath_cindermaw", 30, 580, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true},
	{"music_calm", 0, 0, EBus::Music, false}, {"music_battle", 0, 0, EBus::Music, false}, {"music_peak", 0, 0, EBus::Music, false},
}};

void FSoundscape::Reset()
{
	Cues.clear(); Beds = {}; Heat = Clock = Duck = 0; LastCount = -1; Tokens.fill(0.f); Knot = {{-1, -1, -1}}; Marching = -1; HornRest = {{0, 0}}; RoarRest = {{6, 11}}; WasFlap = {}; WasBreathing = WasDown = {}; Fires = {}; PlayerPhase = PlayerAttack = 0; bWasOver = false; Alight = Toll = AlarmUntil = RamClock = WasSiegeRam = 0; WasRaise = {}; WasDrops = {}; WasStage = -1;
}
void FSoundscape::Add(ESound S, const FVec& At, float Loud, float Delay, bool bMine)
{
	const float D = bMine ? 0.f : Dist(At, Ears.Pos); if (D > SoundInfo[size_t(S)].Inner + SoundInfo[size_t(S)].Falloff) return;
	const bool bMusic = SoundInfo[size_t(S)].Bus == EBus::Music; Cues.push_back({S, At, Loud * SoundInfo[size_t(S)].Gain * (bMusic ? 1.f : bMine ? OwnLevel : Level), 0.93f + 0.14f * Rand.Next(), Delay + D / SoundSpeed, bMine});
}
void FSoundscape::Ease(EBed B, float To, float Rate, float Dt) { float& L = Bed(B).Loud; L += (To - L) * (1.f - std::exp(-Rate * Dt)); if (L < 0.0005f && To <= 0.f) L = 0; }
ESound FSoundscape::StepOn(const FBattle& B, float X, float Y, float Z) const
{
	if (Y < B.Tide - 0.03f) return ESound::StepWater; if (Town::OnWalk(X, Z) || Y > EarthAt(X, Z) + 0.12f || Ground::Paved(X, Z)) return ESound::StepStone; return Ground::Trodden(X, Z) > 0.5f ? ESound::StepMud : ESound::StepGrass;
}

void FSoundscape::Update(float Dt, const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FEars& InEars)
{
	Ears = InEars; Clock += Dt; Cues.clear();
	if (LastCount != B.Count)
	{
		WasPhase = B.Phase; WasAct = B.ActT; Passed.assign(FBattle::MaxArrows, 1); NextArrow = B.Arrows.Next; LastCount = B.Count;
	}
	for (const FCue& C : Asked) Add(C.Sound, C.At, C.Loud, C.Delay, C.bMine); Asked.clear();
	const FDragon* const D[2] = {&Pale, &Rust};
	if (Ears.bField) { Soldiers(B); Arrows(B, Dt); Events(B); Player(B); if (B.Story) Siege(B, Dt); else Storm(B); }
	Dragons(B, D, Dt); Crowds(B, Dt); Land(B, D, Dt); Town(B, Dt); Music(B, Dt);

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
		if (B.Aloft(I)) continue;
		if (B.Climbing(I)) { if (D2 < 900.f && Rand.Next() < 0.02f) Add(ESound::Rung, Foot, 0.8f); continue; }
		if (D2 < 900.f && B.Amp[I] > 0.12f && (Phase < OldPhase || (OldPhase < Pi && Phase >= Pi))) { Add(StepOn(B, Foot.X, Foot.Y, Foot.Z), Foot, 0.5f + 0.5f * B.Amp[I]); if (D2 < 200.f && Rand.Next() < 0.3f) Add(ESound::Mail, Chest); }
		if (B.Act[I] == EAct::Swing && (ActT < OldAct || OldAct == 0.f) && ActT > 0.f && Rand.Next() < 0.2f) Add(Rand.Next() < 0.2f ? ESound::Shout : ESound::Grunt, Chest, 0.5f + 0.35f * Rand.Next(), 0.1f);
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
			if (E.Met == EMet::Shield && Q < 0.3f) Add(ESound::Clash, At, Loud * 0.5f, 0.01f, bMine); if (E.Met == EMet::Flesh) { if (Q < 0.5f) Add(ESound::Armor, At, Loud * 0.6f, 0, bMine); if (E.bKilled ? Q < 0.6f : Q < 0.35f) Add(E.bKilled && !bTaken ? ESound::Cry : ESound::Grunt, At, 0.85f, 0.05f); }
			break;
		}
		case EEvent::Fall: Add(ESound::Fall, At, 0.5f + 0.5f * E.Strength); break;
		case EEvent::Loose: Add(ESound::Bow, At); break;
		case EEvent::ArrowHit: Add(E.Met == EMet::Flesh ? ESound::Flesh : ESound::ArrowWood, At, 0.8f); if (E.bKilled && Rand.Next() < 0.6f) Add(ESound::Cry, At, 0.8f); break;
		case EEvent::ArrowStuck: Add(ESound::ArrowGround, At); break;
		case EEvent::PlayerArrow: break;
		case EEvent::Kindled: Kindle(At, E.Index < 0 ? E.Strength : 1.5f); break;
		case EEvent::Charge: if (!(B.Story && B.Story->Stage > 7) && HornRest[E.Side] <= Clock) { HornRest[E.Side] = Clock + 14.f + 8.f * Rand.Next(); Add(E.Side ? ESound::HornGreens : ESound::HornBlacks, Over); } Crowd(ESound::Shout, Over, 7, 24.f, 0.8f, 0, 1.8f); break;
		case EEvent::PointTaken: Add(E.Side ? ESound::HornGreens : ESound::HornBlacks, Over); break;
		case EEvent::Rout: Crowd(ESound::Shout, Over, 4, 20.f, 0.7f, 0, 1.f); break;
		case EEvent::GateShut: Add(ESound::Gate, At); break;
		case EEvent::GateStruck: if (E.Side == Holder) Add(ESound::LadderDown, At); else Add(E.Index == Town::MainGate && B.Storm.RamCrew >= 6 ? ESound::Ram : ESound::Hew, At, 0.8f + 0.3f * Rand.Next()); break;
		case EEvent::GateFalls: Add(ESound::Ram, At, 1.1f); Add(ESound::Collapse, At, 1.1f, 0.15f); Crowd(ESound::Shout, At, 4, 24.f, 1.f, 1.2f, 1.5f); AlarmUntil = Clock + 50.f; break;
		case EEvent::LineFalls: { const FVec Line{Ears.Pos.X, 14.f, std::min(560.f, 480.f + 60.f * E.Index)}; Add(ESound::HornBlacks, Line, 1.f, 0.6f); HornRest[Attacker] = Clock + 12.f; if (E.Index >= AtWalls) AlarmUntil = Clock + 50.f; } break;
		}
	}
}
void FSoundscape::Player(const FBattle& B)
{
	if (!Ears.Fighter) return; const FFighter& F = *Ears.Fighter; const FVec At = F.Pos; if (F.Dead > 0.f) { if (PlayerPhase >= 0.f) { Add(ESound::Fall, At, 1.f, 0.35f, true); Add(ESound::Cry, At, 0.7f, 0, true); } PlayerPhase = -1.f; PlayerAttack = 0; return; }
	const bool bClimbs = B.Climbing(B.Player); if (F.Amp > 0.12f && PlayerPhase >= 0.f && (F.Phase < PlayerPhase || (PlayerPhase < Pi && F.Phase >= Pi))) { Add(bClimbs ? ESound::Rung : StepOn(B, At.X, At.Y, At.Z), At, 0.7f + 0.5f * F.Amp, 0, true); Add(ESound::Mail, At, 0.8f, 0, true); } PlayerPhase = F.Phase;
	const bool bHeavy = F.Combo == 2; if (F.Attack > 0.f && (PlayerAttack == 0.f || F.Attack < PlayerAttack)) { Add(bHeavy ? ESound::SwingHeavy : ESound::Swing, At, 1.f, 0.05f, true); if (bHeavy) Add(ESound::Grunt, At, 0.7f, 0.02f, true); } PlayerAttack = F.Attack;
	if (F.bBlocked && F.SinceHit > 0.f) Add(ESound::ClashHeavy, At, 0.7f, 0, true);      // a guard raised at the last moment rings
	if (B.Archery.Burning()) Kindle(At, 0.8f);      // it crackles at his ear
	if (F.bLoosed) Add(ESound::Bow, At, 1.6f, 0, true);
}
// a few of one kind of sound, spread over a place and a while
void FSoundscape::Crowd(ESound Kind, const FVec& At, int Many, float Wide, float Loud, float From, float Over)
{
	for (int I = 0; I < Many; ++I) Add(Kind, At + FVec{(Rand.Next() - 0.5f) * Wide, 0, (Rand.Next() - 0.5f) * Wide}, Loud, From + Rand.Next() * Over);
}
// keeps the three newest patches of fire alight, moving a patch along while the breath walks
void FSoundscape::Kindle(const FVec& At, float Seconds)
{
	FFire* Best = nullptr; for (FFire& F : Fires) if (F.Left > 0.f && Dist(F.At, At) < 16.f) Best = &F;
	if (!Best) { Best = &Fires[0]; for (FFire& F : Fires) if (F.Left < Best->Left) Best = &F; Best->At = At; } Best->Left = Seconds;
}
// the open battle's ladders. The blows of its ram, and ladders thrown down, come as events
void FSoundscape::Storm(const FBattle& B)
{
	for (int K = 0; K < FStorm::Many; ++K) { const float Now = B.Storm.Ladders[size_t(K)].Raise; float& Was = WasRaise[size_t(K)]; if (Now >= 1.f && Was < 1.f) Add(ESound::LadderRaised, B.Storm.Base(K) + FVec{0, 6.f, 0}); Was = Now; }
}
// the nine phases keep their own state, so what has changed since the last update is heard here
void FSoundscape::Siege(const FBattle& B, float Dt)
{
	const FSiege& S = *B.Story; const bool bFirst = WasStage < 0;
	if (!bFirst)
	{
		if (S.Stage != WasStage)
		{
			const FVec Line{Ears.Pos.X, 14.f, 480.f};
			if (S.Stage == 2) { Add(ESound::HornWolves, Line); HornRest[Attacker] = Clock + 14.f; }      // the Wolves go first
			else if (S.Stage == 6 || S.Stage == 9) Add(ESound::HornBlacks, Line);
			if (S.Stage == 4 || S.Stage == 8) AlarmUntil = Clock + 60.f;
		}
		if (S.Drum > WasDrum && S.Stage == 1) Add(ESound::Drum, {-12.f, HeightAt(-12.f, 470.f) + 1.2f, 470.f}, int(S.Drum) % 4 ? 0.7f : 1.f);
		for (size_t K = 0; K < S.Ladders.size(); ++K) { const FVec Top = S.Foot(S.Ladders[K]) + FVec{0, 5.f, 0}; if (S.Ladders[K].Raise >= 1.f && WasRaise[K] < 1.f) Add(ESound::LadderRaised, Top); if (S.Ladders[K].Drops > WasDrops[K]) Add(ESound::LadderDown, Top); }
		// the ram at the side gate has no blows of its own: one is heard every two seconds while the work goes on
		RamClock -= Dt; if (S.RamWork > WasSiegeRam && RamClock <= 0.f && S.RamWork < 1.f) { RamClock = 2.1f; Add(ESound::Ram, RamDoor + FVec{0, 1.4f, 0}, 0.85f + 0.25f * Rand.Next()); }
		if (S.RamWork >= 1.f && WasSiegeRam < 1.f) Add(ESound::Collapse, RamDoor, 0.9f);
		if (S.Gap && !bWasGap) Add(ESound::Gate, {0, 12.f, 633.f});
		if (S.Rubble && !bWasRubble) Add(ESound::Collapse, {-7.f, 14.f, 686.f}, 1.2f);
		if (S.Stones < WasStones) Add(ESound::Stones, {Ears.Pos.X, HeightAt(Ears.Pos.X, 628.f), 628.f}, 1.f, 1.1f);
		if (S.Oil < WasOil) { const FVec Foot{Ears.Pos.X, HeightAt(Ears.Pos.X, 628.f), 628.f}; Add(ESound::Quench, Foot, 1.f, 0.9f); Crowd(ESound::Cry, Foot, 1, 6.f, 0.9f, 1.2f, 0.4f); }
		for (size_t K = 0; K < S.Trench.size(); ++K) { if (S.Trench[K].Safe && !WasSafe[K] && Ears.Fighter) Add(ESound::Quench, {-56.f + 14.f * K, HeightAt(-56.f + 14.f * K, Ditch), Ditch}); }
	}
	// the burning ditch: the lane nearest the listener, and one either side
	const int Lane = S.Lane(Ears.Pos.X); for (int K = Lane - 2; K <= Lane + 2; K += 2) if (K >= 0 && K < int(S.Trench.size()) && S.Trench[size_t(K)].Heat > 0.4f) Kindle({-56.f + 14.f * K, HeightAt(-56.f + 14.f * K, Ditch), Ditch}, 3.f);
	WasStage = S.Stage; WasDrum = S.Drum; WasSiegeRam = S.RamWork; bWasGap = S.Gap; bWasRubble = S.Rubble; WasStones = S.Stones; WasOil = S.Oil; for (size_t K = 0; K < S.Ladders.size(); ++K) { WasRaise[K] = S.Ladders[K].Raise; WasDrops[K] = S.Ladders[K].Drops; } for (size_t K = 0; K < WasSafe.size(); ++K) WasSafe[K] = S.Trench[K].Safe;
}
void FSoundscape::Dragons(const FBattle& B, const FDragon* const Both[2], float Dt)
{
	for (FFire& F : Fires) F.Left -= Dt;
	for (int S = 0; S < 2; ++S)
	{
		const FDragon& D = *Both[S]; const EBed Breath = S ? EBed::BreathRust : EBed::BreathPale; const bool bRidden = Ears.Riding == S; const FVec Head = D.Mouth();
		if ((D.Flap < WasFlap[S] || std::floor(D.Flap / (2.f * Pi)) > std::floor(WasFlap[S] / (2.f * Pi))) && D.FlapAmount > 0.4f) Add(S ? ESound::FlapRust : ESound::FlapPale, D.Pos, std::min(1.f, D.FlapAmount + 0.2f) * (bRidden ? 0.6f : 1.f)); WasFlap[S] = D.Flap;
		if (D.bBreathing && !WasBreathing[S]) { Add(S ? ESound::FireStartRust : ESound::FireStartPale, Head); if (RoarRest[S] <= Clock) { RoarRest[S] = Clock + 9.f + 9.f * Rand.Next(); Add(S ? ESound::RoarRust : ESound::RoarPale, Head, 0.8f); } } WasBreathing[S] = D.bBreathing;
		if (D.Down > 0.f && !WasDown[S]) { RoarRest[S] = Clock + 9.f; Add(S ? ESound::RoarRust : ESound::RoarPale, Head, 1.f); } WasDown[S] = D.Down > 0.f;
		if (Ears.bField && RoarRest[S] <= Clock && !(B.Story && !B.Story->Sky[size_t(S)].Flying)) { RoarRest[S] = Clock + 24.f + 26.f * Rand.Next(); Add(S ? ESound::RoarRust : ESound::RoarPale, Head, 0.9f); }
		Bed(Breath).At = Head; Ease(Breath, D.bBreathing ? 0.95f : 0.f, D.bBreathing ? 9.f : 5.f, Dt);
		if (D.bScorching) Kindle(D.Hit, 14.f);
	}
	for (int I = 0; I < 3; ++I) { const EBed Which = EBed(int(EBed::Burn1) + I); if (Fires[I].Left > 0.f) Bed(Which).At = Fires[I].At; Ease(Which, Fires[I].Left > 0.f ? 0.7f * std::min(1.f, Fires[I].Left / 7.f) : 0.f, 2.f, Dt); }
	float Loud = 0; for (int S = 0; S < 2; ++S) if (Both[S]->bBreathing) Loud = std::max(Loud, std::clamp(1.4f - Dist(Both[S]->Pos, Ears.Pos) / 160.f, 0.f, 1.f)); Duck += (Loud - Duck) * std::min(1.f, Dt * 5.f);      // everything else gives way to dragonfire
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
// wind, the morning, the Mander and its fords
void FSoundscape::Land(const FBattle& B, const FDragon* const Both[2], float Dt)
{
	const float EX = Ears.Pos.X, EZ = Ears.Pos.Z, Earth = HeightAt(EX, EZ), Up = std::max(0.f, Ears.Pos.Y - std::max(B.Tide, Earth)); float Rush = 0; if (Ears.Riding >= 0) Rush = std::clamp((Both[Ears.Riding]->Speed - 15.f) / 40.f, 0.f, 1.f);
	Ease(EBed::Wind, std::min(1.f, 0.14f + Up / 260.f + 0.6f * Rush) * (1.f - 0.3f * Heat), 1.5f, Dt);
	const float Quiet = Ears.bField ? std::clamp(1.f - 1.6f * Heat - 1.6f * Bed(EBed::CrowdFar).Loud - 2.f * Alight, 0.f, 1.f) : 1.f; Ease(EBed::Meadow, 0.45f * Quiet * std::clamp(1.f - Up / 60.f, 0.f, 1.f) * (Town::Within(EX, EZ) ? 0.3f : 1.f), 0.5f, Dt);      // the birds stop when the armies meet
	// The river runs past the west of the town. It is heard from its nearest bend, and one of its two fords from the shallows.
	const FVec To = Riverside(Ears.Pos, B.Tide); FVec& River = Bed(EBed::River).At; River = Bed(EBed::River).Loud < 0.01f ? To : River + (To - River) * std::min(1.f, Dt * 0.8f); Ease(EBed::River, 0.45f * (1.f - 0.4f * Heat), 1.f, Dt);
	const float* const Ford = std::hypot(EX - Fords[0][0], EZ - Fords[0][1]) < std::hypot(EX - Fords[1][0], EZ - Fords[1][1]) ? Fords[0] : Fords[1];
	Bed(EBed::Ford).At = {Ford[0], B.Tide, Ford[1]}; Ease(EBed::Ford, 0.4f * (1.f - 0.3f * Heat), 1.f, Dt);
	const float Deep = B.Tide - Earth; Ease(EBed::Wading, Up < 6.f && Deep > 0.02f ? std::min(0.6f, 0.25f + Deep * 0.4f) : 0.f, 2.f, Dt);
}
// behind the wall: the bell that calls the garrison out, the alarm, and the fire
void FSoundscape::Town(const FBattle& B, float Dt)
{
	if (!Ears.bField) { Alight = 0; Ease(EBed::TownFire, 0.f, 1.f, Dt); Ease(EBed::Bells, 0.f, 1.f, Dt); return; }
	float Fire = Ears.TownFire; FVec Blaze{-12.f, 18.f, 725.f};
	if (B.Story) { float Sum = 0; FVec At; for (size_t K = 0; K < B.Story->District.size(); ++K) { const float H = B.Story->District[K]; Sum += H; At = At + Hearths[K] * H; } if (Sum > 0.05f) { Fire = std::max(Fire, std::min(1.f, Sum / 3.f)); Blaze = At * (1.f / Sum); } }
	if (Alight < 0.05f && Fire >= 0.05f) AlarmUntil = std::max(AlarmUntil, Clock + 50.f); Alight = Fire;
	if (B.Time < 42.f && Clock >= Toll && Clock > AlarmUntil) { Toll = Clock + 3.4f; Add(ESound::Bell, Belfry); }
	const bool bAlarm = Clock < AlarmUntil && B.Winner < 0; Bed(EBed::Bells).At = Belfry; Ease(EBed::Bells, bAlarm ? 0.4f : 0.f, bAlarm ? 2.f : 0.6f, Dt);
	FVec& At = Bed(EBed::TownFire).At; At = Bed(EBed::TownFire).Loud < 0.01f ? Blaze : At + (Blaze - At) * std::min(1.f, Dt * 0.5f); Ease(EBed::TownFire, Alight > 0.f ? 0.15f + 0.75f * Alight : 0.f, 0.6f, Dt);
	if (Alight > 0.3f && Rand.Next() < 0.08f * Alight * Dt) Add(ESound::Collapse, Blaze + FVec{(Rand.Next() - 0.5f) * 120.f, 0, (Rand.Next() - 0.5f) * 60.f});
}
void FSoundscape::Music(const FBattle& B, float Dt)
{
	const bool bOver = Ears.bField && B.Winner >= 0; if (bOver && !bWasOver) Add(B.Winner == Ears.Mine ? ESound::Won : ESound::Lost, Ears.Pos, 1.f, 0.4f, true); bWasOver = bOver;
	constexpr float Tension[10] = {0, 0, 0.3f, 0.35f, 0.5f, 0.55f, 0.15f, 0.5f, 0.85f, 0.45f};      // the nine phases: from the muster to the inferno and the retreat
	const float Tale = B.Story && Ears.bField ? Tension[std::clamp(B.Story->Stage, 0, 9)] : 0.f, Last = std::min(B.Resolve[0], B.Resolve[1]) < 22.f ? 0.35f : 0.f, Danger = Ears.Fighter && Ears.Fighter->Health < Ears.Fighter->Hero.Health * 0.35f ? 0.2f : 0.f, Want = std::clamp(std::max(Heat, Tale) + 0.3f * std::min(Heat, Tale) + Last + Danger + 0.35f * Duck + (Ears.Riding >= 0 && B.Time > 45.f ? 0.45f : 0.f), 0.f, 1.f), Give = 1.f - 0.35f * Duck;
	Ease(EBed::Calm, bOver ? 0.f : !Ears.bField ? 0.6f : 0.42f - 0.2f * Want, bOver ? 2.f : 0.4f, Dt); Ease(EBed::Battle, bOver || !Ears.bField ? 0.f : 0.5f * std::clamp((Want - 0.12f) * 2.5f, 0.f, 1.f) * Give, bOver ? 2.f : 0.45f, Dt); Ease(EBed::Peak, bOver || !Ears.bField ? 0.f : 0.5f * std::clamp((Want - 0.6f) * 3.f, 0.f, 1.f) * Give, bOver ? 2.f : 0.35f, Dt);
}
}
