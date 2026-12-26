#include "StrandScorpion.h"
#include "StrandTown.h"

namespace Strand
{
namespace
{
constexpr float Pi = 3.1415927f;
constexpr float WallTop = 11.f, CornerTop = 15.f;      // the decks of tower_b and castle_tower_deck in tools/battlefield/siege_town.py
float Wrap(float A) { return std::atan2(std::sin(A), std::cos(A)); }

// closest distance between the segments P..P+U and Q..Q+V; T is how far along the first
float Between(const FVec& P, const FVec& U, const FVec& Q, const FVec& V, float& T)
{
	const FVec R = P - Q; const float A = std::max(U.Dot(U), 1e-6f), E = std::max(V.Dot(V), 1e-6f), F = V.Dot(R), C = U.Dot(R), B = U.Dot(V), N = A * E - B * B;
	T = N > 1e-6f ? std::clamp((B * F - C * E) / N, 0.f, 1.f) : 0.f;
	float S = (B * T + F) / E;
	if (S < 0.f) { S = 0.f; T = std::clamp(-C / A, 0.f, 1.f); } else if (S > 1.f) { S = 1.f; T = std::clamp((B - C) / A, 0.f, 1.f); }
	return (P + U * T - Q - V * S).Length();
}
}

namespace
{
// A place on one of the town's buildings, from the building's own metres. Yaw comes in as the building's local direction (X, Z).
FMount On(const Town::FPiece& P, float X, float Y, float Z, float OutX, float OutZ)
{
	const float A = P.Yaw * Pi / 180.f, C = std::cos(A), S = std::sin(A);
	return {{P.X + P.Scale * (X * C - Z * S), P.Y + P.Scale * Y, P.Z + P.Scale * (X * S + Z * C)}, std::atan2(OutX * C - OutZ * S, OutX * S + OutZ * C)};
}
struct FSites { std::vector<FMount> Mounts; Town::FPiece Castle{Town::Keep, 0, 0, 0, 0, 1}; };
// Two open towers of the north wall, one on either side of the gate, and the castle's four corners. The gate's own towers have roofs.
FSites Look()
{
	FSites R; const Town::FPiece* Gate = nullptr; const Town::FPiece* Side[2] = {};
	for (const Town::FPiece& P : Town::Pieces()) { if (P.Kind == Town::Gate && !Gate) Gate = &P; if (P.Kind == Town::Keep) R.Castle = P; }
	for (const Town::FPiece& P : Town::Pieces())
	{
		if (!Gate || P.Kind != Town::Tower || std::abs(P.Z - Gate->Z) > 15.f) continue;
		const Town::FPiece*& Best = Side[P.X > Gate->X]; if (!Best || std::abs(P.X - Gate->X) < std::abs(Best->X - Gate->X)) Best = &P;
	}
	for (const Town::FPiece* P : Side) if (P) { FMount M = On(*P, 0, WallTop, 0, 0, 1); M.Yaw = Pi; R.Mounts.push_back(M); }      // towards the enemy in the north, whichever way the tower is turned
	for (float Front : {1.f, -1.f}) for (float X : {-1.f, 1.f}) R.Mounts.push_back(On(R.Castle, X * 26.f, CornerTop, Front * 20.f, X, Front));
	return R;
}
// The field and the siege each have a layout of their own.
const FSites& Sites() { static FSites Both[2]; FSites& R = Both[Town::IsSiege()]; if (R.Mounts.empty()) R = Look(); return R; }

// The great hall stands between the castle's corners, taller than they are: its block and its watchtower, as tools/battlefield/footly.py builds them.
// Enter is how far along the line it begins. Asked every frame, so it does not go through the whole town as Town::Blocks does.
bool HallBetween(const FVec& From, const FVec& To, float& Enter)
{
	const Town::FPiece& P = Sites().Castle; const float A = P.Yaw * Pi / 180.f, C = std::cos(A), S = std::sin(A), K = 1.f / P.Scale; Enter = 2.f;
	auto Local = [&](const FVec& V) { const float X = V.X - P.X, Z = V.Z - P.Z; return FVec{(X * C + Z * S) * K, (V.Y - P.Y) * K, (Z * C - X * S) * K}; };
	const FVec O = Local(From), D = Local(To) - O;
	constexpr float Blocks[][5] = {{0, 0, 12.6f, 14.1f, 18.3f}, {0, 0, 9.6f, 10.6f, 25.3f}, {12, 10, 4.2f, 4.2f, 23.9f}, {-12, 10, 4.2f, 4.2f, 23.9f}, {-12, -12, 4.8f, 4.8f, 24.4f}, {12, -12, 4.8f, 4.8f, 29.9f}};
	for (const auto& B : Blocks)
	{
		float T0 = 0.f, T1 = 1.f;
		auto Clip = [&](float Start, float Go, float Low, float High) { if (std::abs(Go) < 1e-6f) { if (Start < Low || Start > High) T0 = 2.f; return; } const float U = (Low - Start) / Go, V = (High - Start) / Go; T0 = std::max(T0, std::min(U, V)); T1 = std::min(T1, std::max(U, V)); };
		Clip(O.X, D.X, B[0] - B[2], B[0] + B[2]); Clip(O.Z, D.Z, B[1] - B[3], B[1] + B[3]); Clip(O.Y, D.Y, -5.f, B[4]); if (T0 <= T1) Enter = std::min(Enter, T0);
	}
	return Enter <= 1.f;
}
}

const std::vector<FMount>& FScorpions::Mounts() { return Sites().Mounts; }

float FScorpion::Steady() const { return State == EEngine::Aim ? std::min(1.f, Clock / FScorpions::AimTime) : 0.f; }

FDragonFrame::FDragonFrame(const FDragon& D)
{
	Ahead = Heading(D.Yaw, D.Pitch);
	const FVec Level = Heading(D.Yaw + Pi / 2, 0.f), Over = Heading(D.Yaw, D.Pitch + Pi / 2);
	const float C = std::cos(D.Roll), S = std::sin(D.Roll);
	Out = Level * C + Over * S; Up = Over * C - Level * S;
}

FScorpions::FScorpions(int InHolder, uint32_t Seed) : Holder(InHolder), Rand(Seed)
{
	for (const FMount& M : Mounts()) { FScorpion S; S.Deck = M.Deck; S.Home = S.Yaw = M.Yaw; S.Pitch = 0.38f; All.push_back(S); }
	for (int I = 0; I < int(All.size()); ++I) Work(All[I], I, 0.f);
}
int FScorpions::Standing() const { return int(std::count_if(All.begin(), All.end(), [](const FScorpion& S) { return S.State != EEngine::Wrecked; })); }

bool FScorpions::Sees(const FScorpion& S, const FVec& At) const
{
	const FVec From = S.Pivot(), To = At - From; float Enter; if (HallBetween(From, At, Enter)) return false;
	for (int K = 1; K < 14; ++K) { const FVec P = From + To * (K / 14.f); if (P.Y < HeightAt(P.X, P.Z)) return false; }
	return !Hidden || !Hidden(From, At);
}

// where to point to meet a dragon that keeps on as it is flying now. The bow is still for LockTime before it looses, so it leads by that much more
void FScorpions::Solve(const FScorpion& S, const FDragon& D, float& Yaw, float& Pitch) const
{
	const FVec From = S.Pivot(); FVec To = D.Pos - From; float T = 0;
	for (int K = 0; K < 4; ++K) { T = To.Length() / BoltSpeed; To = D.Pos + D.Vel * (T + LockTime) - From; }
	To.Y += 0.5f * Gravity * T * T;
	Yaw = std::atan2(To.X, To.Z); Pitch = std::atan2(To.Y, std::hypot(To.X, To.Z));
}

void FScorpions::Loose(int Index, const FDragon& D)
{
	FScorpion& S = All[Index]; FBolt& B = Bolts[NextBolt]; NextBolt = (NextBolt + 1) % MaxBolts;
	// The first bolt at a dragon that has just come into reach is a warning: it passes in front.
	float Yaw = S.Yaw + (Rand.Next() - 0.5f) * 0.024f, Pitch = S.Pitch + (Rand.Next() - 0.5f) * 0.018f;
	const FVec Aim = Heading(Yaw, Pitch);
	const FVec To = D.Pos - S.Pivot(); const float Far = std::max(20.f, To.Length());
	if (Away > 0.f)
	{
		// Straight ahead of a dragon that comes head on is still the dragon, so then it goes over its back instead.
		const float Across = D.Vel.Dot(Heading(Yaw + Pi / 2, 0.f));
		if (std::abs(Across) > 12.f) Yaw += (Across > 0.f ? 1.f : -1.f) * 25.f / Far; else Pitch += 17.f / Far;
		Away = 0.f;
	}
	const FVec Way = Heading(Yaw, Pitch);
	B = {}; B.Pos = S.Pivot() + Aim * 2.9f; B.Vel = Way * BoltSpeed; B.From = Index; B.bOn = true;
	S.State = EEngine::Loosed; S.Clock = 0; S.Drawn = 0; S.bLoaded = S.bLocked = false; SinceLoose = 0;
	Events.push_back({EShot::Loose, Index, B.Pos, Way});
}

void FScorpions::Leave(int On, const FVec& At, const FVec& Way)
{
	// A wounded dragon keeps a few of the bolts that hit it; the oldest gives way.
	int Slot = -1, Held = 0; float Oldest = -1.f;
	if (On >= 0) for (int K = 0; K < MaxStuck; ++K) if (Stuck[K].bUsed && Stuck[K].On == On) { ++Held; if (Stuck[K].Age > Oldest) { Oldest = Stuck[K].Age; Slot = K; } }
	if (Held < 5) { Slot = NextStuck; NextStuck = (NextStuck + 1) % MaxStuck; }
	Stuck[Slot] = {On, At, Way, 0.f, true};
}

void FScorpions::Fly(const FBattle& Battle, FDragon* const D[2], float Dt)
{
	const int Foe = 1 - Holder; FDragon& T = *D[Foe]; const FDragonFrame Frame(T);
	const float Size = Foe ? 1.17f : 1.f, Wing = (Foe ? 27.8f : 23.6f) * 0.72f;
	for (FBolt& B : Bolts)
	{
		if (!B.bOn) continue;
		B.Age += Dt; const FVec From = B.Pos; B.Vel.Y -= Gravity * Dt; B.Pos = B.Pos + B.Vel * Dt; const FVec Way = B.Vel.Unit();
		// Both move in a frame, so test the path as the dragon sees it.
		const FVec P = Frame.To(From - Was[Foe]), Q = Frame.To(B.Pos - T.Pos), Step = Q - P;
		float At = 0; bool bHit = false, bWing = false;
		if (T.Down <= 0.f)
		{
			bHit = Between(P, Step, {0, 0, -8.f * Size}, {0, 0, 17.5f * Size}, At) < 2.1f * Size;
			if (!bHit && !T.bGrounded)      // on its feet the wings are folded
			{
				// the inner wing: thin, and too quick at the tip to be worth counting
				const float K = std::abs(Step.Y) > 1e-4f ? std::clamp(-P.Y / Step.Y, 0.f, 1.f) : 0.f; const FVec C = P + Step * K; const float Span = std::abs(C.X) / Wing;
				if (Span < 1.f && std::abs(C.Y) < 1.f + 0.8f * Span && C.Z < 3.4f * Size && C.Z > (-4.2f + 1.6f * Span) * Size) { bHit = bWing = true; At = K; }
			}
		}
		if (bHit)
		{
			const FVec Local = P + Step * At, Spot = T.Pos + Frame.From(Local);
			B.bOn = false;
			if (Mercy <= 1.5f)      // two at the same moment count once
			{
				T.Pierce(bWing ? WingHarm : BodyHarm, Spot, Way, bWing);
				Mercy = 2.5f;
			}
			if (!bWing) Leave(Foe, Local, Frame.To(Way));      // a wing is torn; the bolt goes on through it
			Events.push_back({EShot::Hit, B.From, Spot, Way, bWing});
			continue;
		}
		if (float Enter; HallBetween(From, B.Pos, Enter)) { const FVec Spot = From + (B.Pos - From) * Enter; B.bOn = false; Leave(-1, Spot, Way); Events.push_back({EShot::Miss, B.From, Spot, Way}); continue; }
		const float Ground = HeightAt(B.Pos.X, B.Pos.Z), Floor = std::max(Battle.Tide, Ground);
		if (B.Pos.Y <= Floor)
		{
			const float K = std::clamp((From.Y - Floor) / std::max(0.01f, From.Y - B.Pos.Y), 0.f, 1.f); const FVec Spot = From + (B.Pos - From) * K; B.bOn = false;
			if (Ground >= Battle.Tide) Leave(-1, Spot, Way);
			Events.push_back({EShot::Miss, B.From, Spot, Way});
		}
		else if (B.Age > 8.f) B.bOn = false;
	}
}

void FScorpions::Step(const FBattle& Battle, FDragon& Pale, FDragon& Rust, float Dt)
{
	Events.clear(); if (Dt <= 0.f) return;
	FDragon* const D[2] = {&Pale, &Rust}; FDragon& Foe = *D[1 - Holder];
	if (!bKnown) { bKnown = true; for (int S = 0; S < 2; ++S) Was[S] = D[S]->Pos; }
	SinceLoose += Dt; Mercy = std::max(0.f, Mercy - Dt); for (FStuckBolt& S : Stuck) if (S.bUsed) S.Age += Dt;
	if (Foe.Down > 0.f) for (FStuckBolt& S : Stuck) if (S.On == 1 - Holder) S.bUsed = false;

	Fly(Battle, D, Dt);

	int Aiming = 0; bool bInReach = false;
	for (const FScorpion& S : All) Aiming += S.State == EEngine::Aim;
	for (int I = 0; I < int(All.size()); ++I)
	{
		FScorpion& S = All[I]; S.Clock += Dt; S.Life += Dt; Work(S, I, Dt); if (S.State == EEngine::Wrecked) { S.bTracking = false; continue; }

		// Dragonfire along the whole breath counts, not only where it meets the ground.
		float K = 0;
		if (Foe.bBreathing && Between(S.Deck + FVec{0, 0.8f, 0}, {0, 2.2f, 0}, Foe.Mouth(), Foe.Hit - Foe.Mouth(), K) < 5.5f) S.Heat += Dt / 0.9f;
		else S.Heat = std::max(0.f, S.Heat - Dt * 0.08f);
		if (S.Heat >= 1.f) { S.Heat = 1.f; S.State = EEngine::Wrecked; S.Clock = 0; S.bLocked = S.bTracking = false; Events.push_back({EShot::Wreck, I, S.Pivot(), {0, 1, 0}}); continue; }

		const float Far = (Foe.Pos - S.Pivot()).Length(); const bool bSeen = Foe.Down <= 0.f && Far < Sight && Sees(S, Foe.Pos);
		float WantYaw = S.Home, WantPitch = 0.38f; if (bSeen) Solve(S, Foe, WantYaw, WantPitch);
		const bool bReach = bSeen && Far < Range && WantPitch > LowestPitch && WantPitch < HighestPitch; bInReach |= bReach; S.bTracking = bSeen;
		WantPitch = std::clamp(WantPitch, LowestPitch, HighestPitch);
		// While it is wound, the bow keeps still and is tipped up, which brings the wheels down to the men.
		const bool bWinding = S.State == EEngine::Wind || S.State == EEngine::Loosed; if (bWinding) WantPitch = WindPitch;
		if (!S.bLocked && S.State != EEngine::Loosed)
		{
			const float Quick = bSeen ? 1.f : 0.35f;
			S.Yaw = Wrap(S.Yaw + std::clamp(Wrap(WantYaw - S.Yaw) * 14.f, -0.62f * Quick, 0.62f * Quick) * (bWinding ? 0.f : 1.f) * Dt);
			S.Pitch += std::clamp((WantPitch - S.Pitch) * 14.f, -0.5f * Quick, 0.5f * Quick) * Dt;
		}
		const float Off = std::hypot(Wrap(WantYaw - S.Yaw) * std::cos(WantPitch), WantPitch - S.Pitch);
		switch (S.State)
		{
		case EEngine::Ready:
			if (bReach && Off < 0.09f && Aiming < 2 && Mercy <= 0.f) { S.State = EEngine::Aim; S.Clock = 0; ++Aiming; Events.push_back({EShot::Aim, I, S.Pivot(), Heading(S.Yaw, S.Pitch)}); }
			break;
		case EEngine::Aim:
			if (S.bLocked) { if (S.Clock >= AimTime) Loose(I, Foe); break; }
			if (!bReach || Off > 0.24f || Mercy > 0.f) { S.State = EEngine::Ready; S.Clock = 0; --Aiming; break; }
			if (S.Clock >= AimTime - LockTime)
			{
				// Bolts come one after another, never as a volley that leaves no way out.
				bool bTurn = SinceLoose > 0.8f && Off < 0.09f; for (const FScorpion& O : All) bTurn &= !O.bLocked;
				if (bTurn) { S.bLocked = true; S.Clock = AimTime - LockTime; Events.push_back({EShot::Lock, I, S.Pivot(), Heading(S.Yaw, S.Pitch)}); } else S.Clock = AimTime - LockTime;
			}
			break;
		case EEngine::Loosed: if (S.Clock > 0.9f) { S.State = EEngine::Wind; S.Clock = 0; } break;
		case EEngine::Wind:
			S.Drawn = std::clamp((S.Clock / WindTime - 0.06f) / 0.76f, 0.f, 1.f); S.bLoaded = S.Clock > WindTime * 0.95f;
			if (S.Clock >= WindTime) { S.State = EEngine::Ready; S.Clock = 0; S.Drawn = 1; Events.push_back({EShot::Wound, I, S.Pivot(), Heading(S.Yaw, S.Pitch)}); }
			break;
		default: break;
		}
	}
	// Away stays at zero while a dragon is in reach and has been warned. It takes 12 s out of reach before it is warned again.
	if (bInReach) { if (Away > 0.f && Away < 12.f) Away = 0.f; } else Away += Dt;
	for (int S = 0; S < 2; ++S) Was[S] = D[S]->Pos;
}

void FScorpions::Rest(float Dt) { Events.clear(); for (int I = 0; I < int(All.size()); ++I) { All[I].Life += Dt; Work(All[I], I, Dt); } }

// Moves the men about their work. Dt 0 puts them in place.
void FScorpions::Work(FScorpion& S, int Index, float Dt) const
{
	constexpr float Rake = 2.6f;      // radians of the wheel in one round of both hands, scorpion_crew.py's 2 * (top - low)
	const bool bWind = S.State == EEngine::Wind; const float T = bWind ? S.Clock / WindTime : 0.f;
	if (S.State == EEngine::Wrecked)
	{
		S.bCarried = false; for (int M = 0; M < 4; ++M) { FCrewman& C = S.Men[M]; C.Clip = ECrew::Fall; C.K = std::clamp((S.Clock - 0.16f * M) / 1.05f, 0.f, 1.f); C.Step = 0; }
		return;
	}
	const FVec Ahead = Heading(S.Yaw, 0.f), Left = Heading(S.Yaw + Pi / 2, 0.f);
	for (int M = 0; M < 4; ++M)
	{
		FCrewman& C = S.Men[M]; float X = 0, F = 0, Face = S.Yaw, Top = 1.7f; ECrew Clip = ECrew::Idle; float K = std::fmod(S.Life * 0.25f + 0.31f * M + 0.17f * Index, 1.f);
		if (M == 0) { F = -2.62f * std::cos(S.Pitch) + 0.13f * std::sin(S.Pitch) - 0.42f; Clip = ECrew::Aim; K = std::clamp((S.Pitch - LowestPitch) / (HighestPitch - LowestPitch), 0.f, 1.f); Top = 3.6f; }
		else if (M < 3)
		{
			const float Side = M == 1 ? 1.f : -1.f;
			if (S.State == EEngine::Loosed || (bWind && T < 0.84f)) { X = 0.80f * Side; F = -2.74f; Clip = M == 1 ? ECrew::WindL : ECrew::WindR; K = std::fmod((Slack - Taut) * S.Drawn / Gear / Rake + (M == 2 ? 0.5f : 0.f), 1.f); }
			else { X = 1.45f * Side; F = -2.15f; Face -= 0.12f * Side; }
		}
		else if (bWind && T > 0.12f)
		{
			// takes a bolt from the rack, brings it to the beam and lays it in once the string is back
			const bool bBy = T > 0.40f; X = bBy ? 0.44f : 1.62f; F = bBy ? -0.62f : 0.05f; Face = S.Yaw - Pi / 2; Clip = ECrew::Carry;
			if (T > 0.84f) { Clip = ECrew::Load; K = std::min(1.f, (T - 0.84f) / 0.11f); }
		}
		else { X = 1.75f; F = -1.05f; }
		const FVec Want = S.Deck + Left * X + Ahead * F; float Speed = 0;
		if (Dt <= 0.f) { C.At = Want; C.Yaw = Face; C.Clip = Clip; }
		else
		{
			const FVec To = Want - C.At; const float Gap = To.Length(), Go = std::min(Gap, std::min(Top, Gap * (M ? 6.f : 18.f) + 0.15f) * Dt); Speed = Go / Dt;
			if (Gap > 1e-4f) C.At = C.At + To * (Go / Gap);
			if (M && Speed > 0.8f) Face = std::atan2(To.X, To.Z);
			C.Yaw = Wrap(C.Yaw + std::clamp(Wrap(Face - C.Yaw), -5.f * Dt, 5.f * Dt)); C.Stride = std::fmod(C.Stride + Go / 1.35f, 1.f);
		}
		C.Step += (std::min(M ? 1.f : 0.6f, Speed / 0.9f) - C.Step) * std::min(1.f, Dt * 9.f);
		// Hands change from one job to another under the walk that lies between the two, so that no one jumps from pose to pose.
		if (Clip == C.Clip || C.Step > 0.8f || (Clip == ECrew::Load && C.Clip == ECrew::Carry)) { C.Clip = Clip; C.K = K; }
		if (M == 3) S.bCarried = bWind && T < 0.95f && (C.Clip == ECrew::Carry || C.Clip == ECrew::Load);
		if (M == 3 && S.bCarried)
		{
			// the same sum as grips() in scorpion_crew.py, in the man's own axes
			const float E0 = C.Clip == ECrew::Load ? C.K : 0.f, E = E0 * E0 * (3.f - 2.f * E0), Cp = std::cos(WindPitch), Sp = std::sin(WindPitch), Claw = Taut + 0.03f, Bulge = std::sin(Pi * E);
			const FVec Last{Claw * Cp - 0.215f * Sp + 0.62f, 2.1f + Claw * Sp + 0.215f * Cp, 0.44f}, First{-0.34f, 0.02f, 0.24f}; const FVec N = First * (1.f - E) + Last * E + FVec{0, 0.10f * Bulge, 0.16f * Bulge}, D = (FVec{0.04f, 0.9984f, 0.04f} * (1.f - E) + FVec{Cp, Sp, 0} * E).Unit();
			const FVec A = Heading(C.Yaw, 0.f), L = Heading(C.Yaw + Pi / 2, 0.f); S.Nock = C.At + L * N.X + A * N.Z + FVec{0, N.Y, 0}; S.Along = L * D.X + A * D.Z + FVec{0, D.Y, 0};
		}
	}
}

bool FScorpions::Evade(const FDragon& D, float& WantYaw, float& WantPitch) const
{
	if (D.Side == Holder || D.Down > 0.f) return false;
	float Soonest = 1.7f, Side = 0.f;
	const FVec Level = Heading(D.Yaw + Pi / 2, 0.f);
	for (const FBolt& B : Bolts)
	{
		if (!B.bOn || B.Age < 0.3f) continue;      // it takes a moment to see one coming
		const FVec To = D.Pos - B.Pos, Rel = B.Vel - D.Vel; const float T = To.Dot(Rel) / std::max(1.f, Rel.Dot(Rel)); if (T <= 0.f || T > Soonest) continue;
		const FVec Miss = B.Pos + B.Vel * T - D.Pos - D.Vel * T; if (Miss.Length() > 13.f) continue;
		Soonest = T; const float Lean = Miss.Dot(Level); Side = std::abs(Lean) > 1.f ? (Lean > 0.f ? -1.f : 1.f) : D.YawRate >= 0.f ? 1.f : -1.f;
	}
	if (Side == 0.f) for (const FScorpion& S : All) if (S.bLocked) { Side = D.YawRate >= 0.f ? 1.f : -1.f; break; }
	if (Side == 0.f) return false;
	WantYaw = D.Yaw + Side * 1.2f; WantPitch = D.Pos.Y > 130.f ? -0.3f : 0.4f; return true;
}

float FScorpions::Danger(const FVec& At, int ForSide) const
{
	float Worst = 0; if (ForSide == Holder) return 0.f;
	for (const FScorpion& S : All) if (S.State != EEngine::Wrecked) Worst = std::max(Worst, 1.f - (At - S.Pivot()).Length() / Range);
	return std::clamp(Worst * 1.6f, 0.f, 1.f);
}
}
