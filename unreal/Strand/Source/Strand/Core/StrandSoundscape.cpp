#include "StrandSoundscape.h"

namespace Strand
{
namespace
{
constexpr float SoundSpeed = 343.f, Near = 45.f;      // beyond Near, single soldiers are part of the crowd's own sound
constexpr float Pi = 3.1415927f;
float Dist(const FVec& A, const FVec& B) { return (A - B).Length(); }
}

const std::array<FSoundInfo, size_t(ESound::Count)> SoundInfo{{
	{"clash", 8, 0.75f, 3, 90, EBus::Effects, 3, 9}, {"clash_heavy", 5, 0.85f, 4, 120, EBus::Effects, 2, 3}, {"shield", 7, 0.8f, 3, 80, EBus::Effects, 3, 8}, {"armor", 7, 0.7f, 3, 70, EBus::Effects, 3, 6}, {"flesh", 6, 0.7f, 2, 35, EBus::Effects, 2, 4},
	{"swing", 6, 0.35f, 2, 25, EBus::Effects, 2, 4}, {"swing_heavy", 4, 0.45f, 2, 30, EBus::Effects, 2, 3}, {"fall", 6, 0.6f, 3, 50, EBus::Effects, 3, 5}, {"mail", 6, 0.22f, 2, 18, EBus::Effects, 2, 6},
	{"bow", 5, 0.45f, 3, 70, EBus::Effects, 6, 18}, {"arrow_by", 6, 0.6f, 2, 20, EBus::Effects, 3, 8}, {"arrow_sand", 5, 0.5f, 2, 40, EBus::Effects, 4, 14}, {"arrow_wood", 5, 0.6f, 2, 50, EBus::Effects, 4, 12},
	{"step_sand", 8, 0.3f, 2, 28, EBus::Effects, 3, 12}, {"step_mud", 8, 0.32f, 2, 28, EBus::Effects, 3, 12}, {"step_water", 8, 0.35f, 2, 35, EBus::Effects, 3, 12}, {"shout", 16, 0.5f, 4, 110, EBus::Voices, 4, 5},
	{"horn_wardens", 0, 0.8f, 25, 900, EBus::Voices, 1, 0.5f}, {"horn_levy", 0, 0.9f, 25, 900, EBus::Voices, 1, 0.5f}, {"roar_pale", 3, 1.f, 30, 1100, EBus::Effects, 1, 0.5f}, {"roar_rust", 3, 1.f, 35, 1300, EBus::Effects, 1, 0.5f},
	{"flap_pale", 4, 0.8f, 12, 220, EBus::Effects, 1, 3}, {"flap_rust", 4, 0.95f, 15, 300, EBus::Effects, 1, 3}, {"firestart_pale", 0, 0.9f, 20, 450, EBus::Effects, 1, 1}, {"firestart_rust", 0, 1.f, 25, 550, EBus::Effects, 1, 1},
	{"music_won", 0, 0.9f, 1, 1, EBus::Music, 1, 1}, {"music_lost", 0, 0.9f, 1, 1, EBus::Music, 1, 1},
}};
const std::array<FBedInfo, size_t(EBed::Count)> BedInfo{{
	{"wind", 0, 0, EBus::Effects, false}, {"surf", 40, 500, EBus::Effects, true}, {"lapping", 0, 0, EBus::Effects, false}, {"crowd_far", 120, 1500, EBus::Voices, true}, {"fight_near_1", 12, 170, EBus::Voices, true}, {"fight_near_2", 12, 170, EBus::Voices, true}, {"fight_near_3", 12, 170, EBus::Voices, true},
	{"march", 12, 120, EBus::Effects, true}, {"breath_pale", 20, 420, EBus::Effects, true}, {"breath_rust", 25, 500, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true}, {"burning", 6, 90, EBus::Effects, true},
	{"music_calm", 0, 0, EBus::Music, false}, {"music_battle", 0, 0, EBus::Music, false}, {"music_peak", 0, 0, EBus::Music, false},
}};

void FSoundscape::Reset()
{
	Cues.clear(); Beds = {}; Heat = Clock = Duck = 0; LastCount = -1; Tokens.fill(0.f); Knot = {{-1, -1, -1}}; Marching = -1; HornRest = {{0, 0}}; RoarRest = {{6, 11}}; WasFlap = {}; WasBreathing = WasDown = {}; Fires = {}; PlayerPhase = PlayerAttack = 0; bWasOver = false;
}
void FSoundscape::Add(ESound S, const FVec& At, float Loud, float Delay, bool bMine)
{
	const float D = bMine ? 0.f : Dist(At, Ears.Pos); if (D > SoundInfo[size_t(S)].Inner + SoundInfo[size_t(S)].Falloff) return;
	Cues.push_back({S, At, Loud * SoundInfo[size_t(S)].Gain, 0.93f + 0.14f * Rand.Next(), Delay + D / SoundSpeed, bMine});
}
void FSoundscape::Ease(EBed B, float To, float Rate, float Dt) { float& L = Bed(B).Loud; L += (To - L) * (1.f - std::exp(-Rate * Dt)); if (L < 0.0005f && To <= 0.f) L = 0; }
ESound FSoundscape::StepOn(const FBattle& B, float X, float Y, float Z) const
{
	const float Over = Y - B.Tide; return Over < -0.03f ? ESound::StepWater : Over < 1.6f + std::sin(X * 0.11f + Z * 0.07f) * 0.6f ? ESound::StepMud : ESound::StepSand;
}

void FSoundscape::Update(float Dt, const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FEars& InEars)
{
	Ears = InEars; Clock += Dt; Cues.clear();
	if (LastCount != B.Count)
	{
		const size_t N = size_t(B.Count); WasPhase = B.Phase; WasAttack = B.Attack; WasDead.assign(N, 0); for (size_t I = 0; I < N; ++I) WasDead[I] = B.Dead[I] > 0.f;
		ArrowOn.assign(B.Arrows.On.begin(), B.Arrows.On.end()); ArrowGap.assign(FBattle::MaxArrows, 1e9f); NextArrow = B.Arrows.Next; LastCount = B.Count;
	}
	const FDragon* const D[2] = {&Pale, &Rust};
	if (Ears.bField) { Soldiers(B); Arrows(B, Dt); Events(B); Player(B); }
	Dragons(B, D, Dt); Crowds(B, Dt); Shore(B, D, Dt); Music(B, Dt);

	// the closest first, then no more of any one kind than the ear could follow
	std::stable_sort(Cues.begin(), Cues.end(), [&](const FCue& P, const FCue& Q) { return P.bMine != Q.bMine ? P.bMine : P.Delay < Q.Delay; });
	std::array<int, size_t(ESound::Count)> Used{}; for (size_t S = 0; S < Tokens.size(); ++S) Tokens[S] = std::min(float(SoundInfo[S].Most), Tokens[S] + SoundInfo[S].PerSecond * Dt);
	Cues.erase(std::remove_if(Cues.begin(), Cues.end(), [&](const FCue& C) { if (C.bMine) return false; const size_t S = size_t(C.Sound); if (Tokens[S] < 1.f || Used[S] >= SoundInfo[S].Most) return true; Tokens[S] -= 1.f; ++Used[S]; return false; }), Cues.end());
}

void FSoundscape::Soldiers(const FBattle& B)
{
	const float EX = Ears.Pos.X, EZ = Ears.Pos.Z;
	for (int I = 0; I < B.Count; ++I)
	{
		const float A = B.X[I] - EX, C = B.Z[I] - EZ, D2 = A * A + C * C; const bool bDead = B.Dead[I] > 0.f, bFell = bDead && !WasDead[I]; const float Phase = B.Phase[I], Attack = B.Attack[I], OldPhase = WasPhase[I], OldAttack = WasAttack[I];
		WasDead[I] = bDead; WasPhase[I] = Phase; WasAttack[I] = Attack; if (B.Out[I] || D2 > Near * Near) continue;
		const FVec At{B.X[I], B.Y[I] + 1.2f, B.Z[I]};
		if (bFell) { Add(ESound::Flesh, At); if (Rand.Next() < 0.45f) Add(ESound::Shout, At, 0.7f); Add(ESound::Fall, {At.X, B.Y[I], At.Z}, 1.f, 0.4f); continue; }
		if (bDead) continue;
		// two footfalls to a stride: where the phase passes half a turn and a whole one
		if (D2 < 900.f && B.Amp[I] > 0.12f && (Phase < OldPhase || (OldPhase < Pi && Phase >= Pi))) { Add(StepOn(B, B.X[I], B.Y[I], B.Z[I]), {At.X, B.Y[I], At.Z}, 0.5f + 0.5f * B.Amp[I]); if (D2 < 200.f && Rand.Next() < 0.3f) Add(ESound::Mail, At); }
		if (B.Arm[I] != Bow && OldAttack > 0.f && OldAttack <= 0.5f && Attack > 0.5f)      // the moment a blow lands
		{
			const int T = B.Target[I]; if (T < 0 || T == B.Player) { Add(ESound::Swing, At); continue; }
			const float Q = Rand.Next(); Add(Q < 0.34f ? ESound::Shield : Q < 0.66f ? ESound::Clash : Q < 0.74f ? ESound::ClashHeavy : Q < 0.92f ? ESound::Armor : ESound::Swing, {(At.X + B.X[T]) / 2, At.Y, (At.Z + B.Z[T]) / 2}, 0.6f + 0.4f * Rand.Next()); if (Rand.Next() < 0.1f) Add(ESound::Shout, At, 0.6f);
		}
	}
}
void FSoundscape::Arrows(const FBattle& B, float Dt)
{
	const FBattle::FArrows& A = B.Arrows; for (int K = NextArrow; K != A.Next; K = (K + 1) % FBattle::MaxArrows) { ArrowGap[K] = 1e9f; ArrowOn[K] = 1; if (!A.Mine[K]) Add(ESound::Bow, {A.X[K], A.Y[K], A.Z[K]}); } NextArrow = A.Next;
	for (int K = 0; K < FBattle::MaxArrows; ++K)
	{
		if (!A.On[K])
		{
			if (!ArrowOn[K]) continue; ArrowOn[K] = 0; const FVec At{A.X[K], A.Y[K], A.Z[K]}; if (Dist(At, Ears.Pos) < 60.f) Add(At.Y - HeightAt(At.X, At.Z) > 0.15f ? ESound::ArrowWood : ESound::ArrowSand, At); continue;
		}
		if (A.Mine[K]) continue; const FVec To = FVec{A.X[K], A.Y[K], A.Z[K]} - Ears.Pos; const float D = To.Length(); if (D > 60.f) { ArrowGap[K] = D; continue; }
		// heard as it passes, not after: the sound's own rise takes a third of a second, so it is started that much early
		const FVec V{A.VX[K], A.VY[K], A.VZ[K]}; const float V2 = std::max(1.f, V.Dot(V)), T = -To.Dot(V) / V2; if (ArrowGap[K] >= 0.f && T < 0.35f && T > 0.35f - 3.f * Dt) { if ((To + V * T).Length() < 7.f) Add(ESound::ArrowBy, Ears.Pos + To + V * T); ArrowGap[K] = -1.f; }
	}
}
void FSoundscape::Events(const FBattle& B)
{
	for (const FBattleEvent& E : B.Events)
	{
		const FVec At{E.X, HeightAt(E.X, E.Z) + 1.8f, E.Z};
		if (E.Type == EEvent::Clash) Add(ESound::ClashHeavy, {E.X, E.Y, E.Z});
		else if (E.Type == EEvent::Charge) { if (HornRest[E.Side] <= Clock) { HornRest[E.Side] = Clock + 14.f + 8.f * Rand.Next(); Add(E.Side ? ESound::HornLevy : ESound::HornWardens, At); } for (int I = 0; I < 7; ++I) Add(ESound::Shout, At + FVec{Rand.Next() * 24.f - 12.f, 0, Rand.Next() * 24.f - 12.f}, 0.8f, Rand.Next() * 1.8f); }
		else if (E.Type == EEvent::PointTaken) Add(E.Side ? ESound::HornLevy : ESound::HornWardens, At);
		else if (E.Type == EEvent::Rout) for (int I = 0; I < 4; ++I) Add(ESound::Shout, At + FVec{Rand.Next() * 20.f - 10.f, 0, Rand.Next() * 20.f - 10.f}, 0.7f, Rand.Next());
	}
}
void FSoundscape::Player(const FBattle& B)
{
	if (!Ears.Fighter) return; const FFighter& F = *Ears.Fighter; const FVec At = F.Pos; if (F.Dead > 0.f) { if (PlayerPhase >= 0.f) { Add(ESound::Fall, At, 1.f, 0.35f, true); Add(ESound::Shout, At, 0.6f, 0, true); } PlayerPhase = -1.f; PlayerAttack = 0; return; }
	if (F.Amp > 0.12f && PlayerPhase >= 0.f && (F.Phase < PlayerPhase || (PlayerPhase < Pi && F.Phase >= Pi))) { Add(StepOn(B, At.X, At.Y, At.Z), At, 0.7f + 0.5f * F.Amp, 0, true); Add(ESound::Mail, At, 0.8f, 0, true); } PlayerPhase = F.Phase;
	const bool bHeavy = F.Combo == 2; if (F.Attack > 0.f && (PlayerAttack == 0.f || F.Attack < PlayerAttack)) Add(bHeavy ? ESound::SwingHeavy : ESound::Swing, At, 1.f, 0.05f, true); PlayerAttack = F.Attack;
	if (F.bLanded) { Add(F.LastHits.Killed > 0 ? ESound::Flesh : Rand.Next() < 0.5f ? ESound::Shield : ESound::Armor, At, 1.1f, 0, true); if (bHeavy || Rand.Next() < 0.4f) Add(bHeavy ? ESound::ClashHeavy : ESound::Clash, At, 0.8f, 0, true); }
	if (F.bBlocked) Add(F.Hero.Kind == EHeroKind::Blade ? ESound::Shield : ESound::Clash, At, 1.f, 0, true); else if (F.SinceHit <= 0.f) Add(ESound::Armor, At, 1.f, 0, true); if (F.bLoosed) Add(ESound::Bow, At, 1.6f, 0, true);
}
void FSoundscape::Dragons(const FBattle& B, const FDragon* const Both[2], float Dt)
{
	for (FFire& F : Fires) F.Left -= Dt;
	for (int S = 0; S < 2; ++S)
	{
		const FDragon& D = *Both[S]; const EBed Breath = S ? EBed::BreathRust : EBed::BreathPale; const bool bRidden = Ears.Riding == S; const FVec Head = D.Mouth();
		if (D.Flap < WasFlap[S] && D.FlapAmount > 0.4f) Add(S ? ESound::FlapRust : ESound::FlapPale, D.Pos, std::min(1.f, D.FlapAmount + 0.2f) * (bRidden ? 0.6f : 1.f)); WasFlap[S] = D.Flap;
		if (D.bBreathing && !WasBreathing[S]) { Add(S ? ESound::FireStartRust : ESound::FireStartPale, Head); if (RoarRest[S] <= Clock) { RoarRest[S] = Clock + 9.f + 9.f * Rand.Next(); Add(S ? ESound::RoarRust : ESound::RoarPale, Head, 0.8f); } } WasBreathing[S] = D.bBreathing;
		if (D.Down > 0.f && !WasDown[S]) { RoarRest[S] = Clock + 9.f; Add(S ? ESound::RoarRust : ESound::RoarPale, Head, 1.f); } WasDown[S] = D.Down > 0.f;
		if (Ears.bField && RoarRest[S] <= Clock) { RoarRest[S] = Clock + 24.f + 26.f * Rand.Next(); Add(S ? ESound::RoarRust : ESound::RoarPale, Head, 0.9f); }
		Bed(Breath).At = Head; Ease(Breath, D.bBreathing ? 0.95f : 0.f, D.bBreathing ? 9.f : 5.f, Dt);
		if (D.bScorching)      // keep the three newest patches alight, moving a patch along while the breath walks
		{
			FFire* Best = nullptr; for (FFire& F : Fires) if (F.Left > 0.f && Dist(F.At, D.Hit) < 16.f) Best = &F; if (!Best) { Best = &Fires[0]; for (FFire& F : Fires) if (F.Left < Best->Left) Best = &F; Best->At = D.Hit; } Best->Left = 14.f;
		}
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
void FSoundscape::Shore(const FBattle& B, const FDragon* const Both[2], float Dt)
{
	const float Up = std::max(0.f, Ears.Pos.Y - std::max(B.Tide, HeightAt(Ears.Pos.X, Ears.Pos.Z))); float Rush = 0; if (Ears.Riding >= 0) Rush = std::clamp((Both[Ears.Riding]->Speed - 15.f) / 40.f, 0.f, 1.f);
	Ease(EBed::Wind, std::min(1.f, 0.16f + Up / 260.f + 0.6f * Rush) * (1.f - 0.3f * Heat), 1.5f, Dt); const float Line = std::max(Ears.Pos.Z, ShoreZ(B.Tide)); Bed(EBed::Surf).At = {Ears.Pos.X, B.Tide, Line + 15.f}; Ease(EBed::Surf, 0.6f * (1.f - 0.5f * Heat), 1.f, Dt);
	const float Deep = B.Tide - HeightAt(Ears.Pos.X, Ears.Pos.Z); Ease(EBed::Lapping, Up < 6.f && Deep > 0.02f ? std::min(0.6f, 0.25f + Deep * 0.4f) : 0.f, 2.f, Dt);
}
void FSoundscape::Music(const FBattle& B, float Dt)
{
	const bool bOver = Ears.bField && B.Winner >= 0; if (bOver && !bWasOver) Add(B.Winner == Ears.Mine ? ESound::Won : ESound::Lost, Ears.Pos, 1.f, 0.4f, true); bWasOver = bOver;
	const float Last = std::min(B.Resolve[0], B.Resolve[1]) < 22.f ? 0.35f : 0.f, Danger = Ears.Fighter && Ears.Fighter->Health < Ears.Fighter->Hero.Health * 0.35f ? 0.2f : 0.f, Want = std::clamp(Heat + Last + Danger + 0.35f * Duck + (Ears.Riding >= 0 && B.Time > 45.f ? 0.45f : 0.f), 0.f, 1.f), Give = 1.f - 0.35f * Duck;
	Ease(EBed::Calm, bOver ? 0.f : !Ears.bField ? 0.6f : 0.42f - 0.2f * Want, bOver ? 2.f : 0.4f, Dt); Ease(EBed::Battle, bOver || !Ears.bField ? 0.f : 0.5f * std::clamp((Want - 0.12f) * 2.5f, 0.f, 1.f) * Give, bOver ? 2.f : 0.45f, Dt); Ease(EBed::Peak, bOver || !Ears.bField ? 0.f : 0.5f * std::clamp((Want - 0.6f) * 3.f, 0.f, 1.f) * Give, bOver ? 2.f : 0.35f, Dt);
}
}
