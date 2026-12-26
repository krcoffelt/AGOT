#include "StrandHorse.h"
#include <cmath>

namespace Strand
{
namespace
{
constexpr float Pi = 3.14159265f;
float Wrap(float A) { while (A > Pi) A -= 2 * Pi; while (A < -Pi) A += 2 * Pi; return A; }
float Near0(float V, float To, float Step) { return V < To ? std::min(To, V + Step) : std::max(To, V - Step); }
const FHorseClip& Clip(EHorseMove M) { return HorseClips[size_t(M)]; }
constexpr float Half = .62f, Girth = .42f;      // the two circles that stand for a horse's body lie this far before and behind its middle
bool Wet(float X, float Z, float Tide) { return HeightAt(X, Z) < Tide - 1.1f; }      // deeper than a horse's belly
}

const std::array<FHorseClip, size_t(EHorseMove::Count)> HorseClips{{
	{"Idle", 6.f, 0.f, true}, {"Walk", 1.10f, 1.55f, true}, {"Trot", .70f, 3.8f, true}, {"Canter", .60f, 6.4f, true}, {"Gallop", .45f, 12.f, true}, {"Back", 1.15f, -.75f, true},
	{"TurnL", 1.2f, 0.f, true}, {"TurnR", 1.2f, 0.f, true}, {"Rear", 2.5f, 0.f, false}, {"Jump", 1.f, 0.f, false}, {"Stop", 1.1f, 0.f, false}, {"Hit", .7f, 0.f, false}, {"Death", 2.2f, 0.f, false}, {"Fall", 2.3f, 0.f, false}}};

float FHorse::VX() const { return std::sin(Yaw) * Speed; }
float FHorse::VZ() const { return std::cos(Yaw) * Speed; }

void FHorse::Place(float InX, float InZ, float InYaw) { *this = FHorse{}; X = InX; Z = InZ; Yaw = InYaw; Y = HeightAt(X, Z); }

void FHorse::Turn(EHorseMove To, float InFade)
{
	if (To == Move) return;
	const bool bGaits = Move >= EHorseMove::Walk && Move <= EHorseMove::Gallop && To >= EHorseMove::Walk && To <= EHorseMove::Gallop;
	Was = Move; WasAt = At; Move = To; Mix = 0; Fade = InFade; if (!bGaits) At = 0;      // from one gait to the next the legs keep their place in the stride
}
void FHorse::Start(EHorseMove What) { if (!IsDown()) Turn(What, What == EHorseMove::Hit ? .10f : .16f); }

void FHorse::Step(const FHorseAsk& Ask, float Dt, unsigned Open)
{
	if (Dt <= 0.f) return;
	const float Hard = std::min(1.f, std::hypot(Ask.WayX, Ask.WayZ)); const bool bWants = Hard > .12f && Free();
	const float Off = bWants ? Wrap(std::atan2(Ask.WayX, Ask.WayZ) - Yaw) : 0.f;
	// how fast the rider wants to go: the stick picks walk, trot or canter; urging brings the gallop while there is wind for it
	float Want = !bWants ? 0.f : Hard < .45f ? Clip(EHorseMove::Walk).Speed * (.7f + .8f * Hard) : Hard < .85f ? Clip(EHorseMove::Trot).Speed : Clip(EHorseMove::Canter).Speed;
	if (bWants && Ask.bUrge) Want = Clip(EHorseMove::Gallop).Speed * (.72f + .28f * std::min(1.f, Wind * 3.f));
	if (bWants && std::fabs(Off) > 1.1f) Want = std::min(Want, Speed > 2.f ? std::max(2.2f, Want * .42f) : 0.f);      // about face: slow first, or turn on the spot
	const bool bBack = Ask.bBrake && Speed < .4f && bWants && std::fabs(Off) > 2.2f;
	if (Ask.bBrake) Want = bBack ? Clip(EHorseMove::Back).Speed : 0.f;
	const float Front = HeightAt(X + std::sin(Yaw) * .8f, Z + std::cos(Yaw) * .8f), Rear = HeightAt(X - std::sin(Yaw) * .8f, Z - std::cos(Yaw) * .8f), Slope = std::clamp((Front - Rear) / 1.6f, -.8f, .8f);
	if (Want > 0.f) Want *= std::clamp(1.f - .55f * std::max(0.f, Slope) - .25f * std::max(0.f, -Slope - .15f), .35f, 1.f);

	if (Free())
	{
		if (Ask.bRear && Speed < 1.2f && Up <= 0.f) Start(EHorseMove::Rear);
		else if (Ask.bBrake && Speed > 7.f) Start(EHorseMove::Stop);
		else if (Ask.bJump && Speed > 2.2f && Up <= 0.f) { Start(EHorseMove::Jump); }
	}
	// weight: a horse gathers speed in strides, not at once
	const float Rate = Move == EHorseMove::Stop ? 8.5f : IsDown() ? 7.f : Move == EHorseMove::Rear ? 6.f : Move == EHorseMove::Jump ? 0.f : Want > Speed ? (Speed < 3.5f ? 2.8f : 4.2f) : Ask.bBrake ? 6.f : 3.2f;
	Speed = Near0(Speed, Free() ? Want : Move == EHorseMove::Hit ? Speed * .8f : 0.f, Rate * Dt);
	Wind = std::clamp(Wind + Dt * (Speed > 8.5f ? -.045f : Speed > 5.f ? .02f : .07f), 0.f, 1.f);
	// turning: on the spot at a stand, and no tighter than the ground will hold at speed
	const float Most = Move == EHorseMove::Jump || IsDown() || Move == EHorseMove::Rear ? 0.f : std::min(1.65f, 6.2f / std::max(.1f, std::fabs(Speed)));
	const float WantSpin = bBack ? 0.f : std::clamp(Off * 2.6f, -Most, Most); Spin = Near0(Spin, WantSpin, (std::fabs(Speed) < 1.f ? 5.f : 3.2f) * Dt); Yaw = Wrap(Yaw + Spin * Dt);
	Lean = Near0(Lean, std::clamp(std::atan(Speed * Spin / Gravity), -.42f, .42f), 1.6f * Dt); Pitch = Near0(Pitch, Up > 0.f ? 0.f : std::atan(Slope), 1.8f * Dt);

	// the way ahead: chest and quarters are pushed out of walls and stone separately, which also swings the horse along them
	float NX = X, NY = Y, NZ = Z, WX = VX(), WZ = VZ(); const float Hx = std::sin(Yaw) * Half, Hz = std::cos(Yaw) * Half;
	float CX = X + Hx, CZ = Z + Hz, QX = X - Hx, QZ = Z - Hz, Dummy = 0, AX = WX, AZ = WZ, BX = WX, BZ = WZ;
	MoveOnGround(CX, Dummy, CZ, AX, AZ, Dt, Girth, HalfW - 6.f, FieldZ0 + 6.f, FieldZ1 - 6.f, Open); MoveOnGround(QX, Dummy, QZ, BX, BZ, Dt, Girth, HalfW - 6.f, FieldZ0 + 6.f, FieldZ1 - 6.f, Open);
	NX = (CX + QX) / 2; NZ = (CZ + QZ) / 2; const float Moved = ((NX - X) * std::sin(Yaw) + (NZ - Z) * std::cos(Yaw)) / Dt; bBlocked = std::fabs(Speed) > .5f && Moved * (Speed > 0 ? 1.f : -1.f) < std::fabs(Speed) * .55f;
	if (std::hypot(CX - QX, CZ - QZ) > .3f) { const float To = std::atan2(CX - QX, CZ - QZ); Yaw = Wrap(Yaw + std::clamp(Wrap(To - Yaw), -2.2f * Dt, 2.2f * Dt)); }
	const float Height = HeightAt(NX, NZ);
	if (bBlocked) { if (Speed > 6.f && Free()) Start(EHorseMove::Stop); Speed = Near0(Speed, std::max(0.f, Moved), 14.f * Dt); }
	X = NX; Z = NZ;
	if (Move == EHorseMove::Jump)
	{      // the clip leaves the ground at .28 and lands at .74 of its length; the arc is the ground's business
		const float Seconds = Clip(Move).Seconds, U = (At - .28f) / .46f; Up = U > 0.f && U < 1.f ? 4 * .62f * U * (1 - U) : 0.f; (void)Seconds;
	}
	else Up = 0.f;
	(void)NY; Y += std::clamp(Height - Y, -9.f * Dt, 9.f * Dt); if (std::fabs(Height - Y) > 1.f) Y = Height;

	// which clip shows, and its pace: strides are as long as the ground they cover, so hooves stay planted
	if (Free())
	{
		EHorseMove Next = Move; const float V = Speed;
		if (V < -.08f) Next = EHorseMove::Back;
		else if (V < .22f) Next = std::fabs(Spin) > .30f ? (Spin > 0 ? EHorseMove::TurnL : EHorseMove::TurnR) : EHorseMove::Idle;
		else
		{
			static constexpr float Border[3] = {2.45f, 5.0f, 8.6f}; int G = Move >= EHorseMove::Walk && Move <= EHorseMove::Gallop ? int(Move) - 1 : V < 2.45f ? 0 : V < 5.f ? 1 : V < 8.6f ? 2 : 3;
			while (G < 3 && V > Border[G] + .25f) ++G;
			while (G > 0 && V < Border[G - 1] - .25f) --G;
			Next = EHorseMove(G + 1);
		}
		Turn(Next, Next == EHorseMove::Idle ? .35f : .28f);
	}
	const FHorseClip& C = Clip(Move); float Pace = 1.f;
	if (C.Speed != 0.f) Pace = std::clamp(Speed / C.Speed, .35f, 1.5f); else if (Move == EHorseMove::TurnL || Move == EHorseMove::TurnR) Pace = std::clamp(std::fabs(Spin) / 1.35f, .4f, 1.4f);
	At += Dt * Pace / C.Seconds;
	if (C.bLoop) At -= std::floor(At); else if (At >= 1.f) { At = 1.f; if (!IsDown()) { const float Keep = Speed; Turn(Keep > .3f ? EHorseMove::Canter : EHorseMove::Idle, .25f); if (Keep > .3f) At = .0f; } }
	if (Mix < 1.f) { Mix = std::min(1.f, Mix + Dt / Fade); const FHorseClip& W = Clip(Was); if (W.bLoop) { WasAt += Dt * (W.Speed != 0.f ? std::clamp(Speed / W.Speed, .35f, 1.5f) : 1.f) / W.Seconds; WasAt -= std::floor(WasAt); } }
}

// ---- the squadrons
void FCavalry::Tell(ERideEvent Type, int I) { const FHorse& H = Riders[I].Horse; Events.push_back({Type, I, H.X, H.Y + 1.2f, H.Z, H.VX(), H.VZ()}); }

void FCavalry::Muster(int EachSide, uint32_t Seed)
{
	Riders.clear(); Squadrons.clear(); Events.clear(); Rand = FRandom(Seed); Time = 0;
	const int Per = std::max(1, EachSide / Squad);
	for (int S = 0; S < 2; ++S) for (int Q = 0; Q < Per; ++Q)
	{
		FSquadron U; U.Side = S; U.First = int(Riders.size()); U.Men = U.Alive = std::min(Squad, EachSide - Q * Squad); if (U.Men <= 0) break;
		U.HomeX = (S == Attacker ? 72.f : 10.f) + (Q % 2 ? 1.f : -1.f) * ((S == Attacker ? 272.f : 205.f) - 30.f * (Q / 2 % 2)); U.HomeZ = S == Attacker ? 385.f - 32.f * (Q / 2) : 515.f + 34.f * (Q / 2);      // on the wings, clear of the lines of foot
		U.X = U.GoalX = U.HomeX; U.Z = U.GoalZ = U.HomeZ; U.Yaw = S == Attacker ? 0.f : Pi; U.Clock = 26.f + 5.f * Q + 4.f * Rand.Next();      // the foot go first
		 const int Id = int(Squadrons.size()); Squadrons.push_back(U);
		for (int M = 0; M < U.Men; ++M) { FRider R; R.Squad = Id; R.Slot = M; R.Side = uint8_t(S); R.Seed = Rand.Next(); R.bLeader = M == 0; R.Coat = R.bLeader ? (S == Attacker ? 2 : 4) : int(Rand.Next() * 5.99f); Riders.push_back(R); }
	}
	for (int I = 0; I < int(Riders.size()); ++I)
	{
		FRider& R = Riders[I]; const FSquadron& U = Squadrons[R.Squad]; const int Row = R.Slot / 5, Col = R.Slot % 5; const float A = (Col - 2) * 2.4f, D = -Row * 3.6f, S = std::sin(U.Yaw), C = std::cos(U.Yaw);
		R.Horse.Place(U.X + A * C + D * S, U.Z - A * S + D * C, U.Yaw); R.Horse.At = R.Seed;
	}
}

int FCavalry::GiveOrder(EOrder Order, int ForSide, float AtX, float AtZ, float Radius, float Until)
{
	int N = 0; for (FSquadron& U : Squadrons) if (U.Side == ForSide && U.State != ESquad::Broken && std::hypot(U.X - AtX, U.Z - AtZ) < Radius) { U.Order = Order; U.OrderUntil = Until; if (Order != EOrder::Charge) { U.State = ESquad::Form; U.Foe = -1; } U.Clock = 0; ++N; }
	return N;
}

int FCavalry::Nearest(float X, float Z, int NotSide, float Radius) const
{
	int Best = -1; float D = Radius * Radius; for (int I = 0; I < int(Riders.size()); ++I) { const FRider& R = Riders[I]; if (R.Side == NotSide || !R.Fights()) continue; const float A = R.Horse.X - X, B = R.Horse.Z - Z, E = A * A + B * B; if (E < D) { D = E; Best = I; } } return Best;
}

void FCavalry::Command(FSquadron& U, const FBattle& B, float Dt)
{
	float SX = 0, SZ = 0; int N = 0; for (int M = 0; M < U.Men; ++M) { const FRider& R = Riders[U.First + M]; if (R.Fights()) { SX += R.Horse.X; SZ += R.Horse.Z; ++N; } }
	U.Alive = N; if (!N) return; U.X = SX / N; U.Z = SZ / N; U.Clock -= Dt; if (U.Order != EOrder::None && Time > U.OrderUntil) U.Order = EOrder::None;
	if (U.State != ESquad::Broken && N <= U.Men * 2 / 5) { U.State = ESquad::Broken; U.GoalX = U.HomeX; U.GoalZ = U.HomeZ; U.Foe = -1; }
	if (U.State == ESquad::Broken) return;
	const auto Heading = [&](float X, float Z) { return std::atan2(X - U.X, Z - U.Z); };
	switch (U.State)
	{
	case ESquad::Form:
		if (U.Order == EOrder::Follow || U.Order == EOrder::Hold) { if (U.Order == EOrder::Follow && B.Count) { U.GoalX = B.X[B.Player]; U.GoalZ = B.Z[B.Player]; } else { U.GoalX = U.X; U.GoalZ = U.Z; } break; }
		if (U.Clock <= 0.f)
		{
			U.Clock = 2.5f; float Best = U.Order == EOrder::Charge ? 420.f : 300.f; U.Foe = -1;
			for (int K = 0; K < int(B.Companies.size()); ++K)
			{      // ride at what is close, loose or shooting; keep away from a hedge of spears that faces you
				const FCompany& E = B.Companies[K]; if (E.Side == U.Side || E.Alive < 12 || E.State == EState::Gone) continue; const float D = std::hypot(E.X - U.X, E.Z - U.Z); if (D > 420.f || !B.Reachable(U.X, U.Z, E.X, E.Z)) continue;
				const float Facing = std::cos(Wrap(E.Yaw - std::atan2(U.X - E.X, U.Z - E.Z))); float Cost = D * (E.Arm == Bow ? .6f : 1.f) * (E.State == EState::Rout ? .7f : E.State == EState::Melee ? .8f : 1.f); if (E.Arm == Spear && E.State == EState::Form && Facing > .3f) Cost += 260.f;
				if (Town::Within(E.X, E.Z)) Cost += 80.f;
				if (Cost < Best) { Best = Cost; U.Foe = K; }
			}
			if (U.Foe >= 0) { U.State = ESquad::Charge; U.Clock = 26.f; for (int M = 0; M < U.Men; ++M) if (Riders[U.First + M].Fights()) { Tell(ERideEvent::Charge, U.First + M); break; } }
			else { U.GoalX = U.HomeX; U.GoalZ = U.HomeZ; }
		}
		break;
	case ESquad::Charge:
	{
		const FCompany& E = B.Companies[U.Foe]; U.GoalX = E.X; U.GoalZ = E.Z; const float D = std::hypot(E.X - U.X, E.Z - U.Z);
		if (E.Alive < 8 || E.State == EState::Gone || U.Clock <= 0.f) { U.State = ESquad::Wheel; U.Clock = 3.f; }
		else if (D < 9.f) { const float A = Heading(E.X, E.Z); U.State = ESquad::Through; U.Clock = 5.5f; U.GoalX = E.X + std::sin(A) * 60.f; U.GoalZ = E.Z + std::cos(A) * 60.f; }
		break;
	}
	case ESquad::Through: if (U.Clock <= 0.f || std::hypot(U.GoalX - U.X, U.GoalZ - U.Z) < 12.f) { U.State = ESquad::Wheel; U.Clock = 5.f; U.GoalX = U.X; U.GoalZ = U.Z; } break;
	case ESquad::Wheel: if (U.Clock <= 0.f) { U.State = ESquad::Form; U.Clock = 0.f; } break;
	default: break;
	}
	const float D = std::hypot(U.GoalX - U.X, U.GoalZ - U.Z); if (D > 6.f) U.Yaw += Wrap(Heading(U.GoalX, U.GoalZ) - U.Yaw) * std::min(1.f, 2.f * Dt);
}

void FCavalry::Wound(int I, float Damage, float WX, float WZ)
{
	FRider& R = Riders[I]; if (!R.Fights()) return; (void)WX; (void)WZ;
	if (Rand.Next() < .55f) { R.Horse.Health -= Damage * .5f; if (R.Horse.Health <= 0.f) { R.Horse.Start(R.Horse.Speed > 4.5f ? EHorseMove::Fall : EHorseMove::Death); R.Gone = .001f; R.Health = 0; Tell(ERideEvent::HorseDown, I); return; } }
	else { R.Health -= Damage * .8f; if (R.Health <= 0.f) { R.Gone = .001f; Tell(ERideEvent::RiderDown, I); return; } }
	if (R.Horse.Free() && Damage > .25f) R.Horse.Start(EHorseMove::Hit);
}

FHits FCavalry::Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide)
{
	FHits H; const float S = std::sin(Facing), C = std::cos(Facing), Edge = std::cos(std::min(Pi, HalfAngle)); const int Most = HalfAngle > 3.f ? 99 : HalfAngle < .55f ? 1 : 2;
	for (int I = 0; I < int(Riders.size()) && H.Struck < Most; ++I)
	{
		FRider& R = Riders[I]; if (R.Side == BySide || !R.Fights()) continue; const float A = R.Horse.X - AtX, B = R.Horse.Z - AtZ, L = std::hypot(A, B); if (L > Range + .9f) continue;      // a horse is long: the blow only has to reach its side
		if (L > .9f && (A * S + B * C) / L < Edge) continue;
		Wound(I, Damage, S * 3, C * 3); ++H.Struck; if (!R.Fights()) ++H.Killed;
	}
	return H;
}

void FCavalry::Ride(int I, FBattle& B, float Dt)
{
	FRider& R = Riders[I]; if (R.bAway) return; FHorse& H = R.Horse; const FSquadron& U = Squadrons[R.Squad]; FHorseAsk Ask;
	if (H.IsDown()) { H.Step(Ask, Dt, B.Open()); R.Gone += Dt; return; }
	const float S = std::sin(H.Yaw), C = std::cos(H.Yaw);
	if (R.Gone > 0.f)
	{      // a loose horse runs home and away from the noise
		R.Gone += Dt; const float D = std::hypot(U.HomeX - H.X, U.HomeZ - H.Z); if (D > 30.f) { Ask.WayX = (U.HomeX - H.X) / D; Ask.WayZ = (U.HomeZ - H.Z) / D; Ask.bUrge = R.Gone < 9.f; } H.Step(Ask, Dt, B.Open()); return;
	}
	const bool bRun = U.State == ESquad::Charge || U.State == ESquad::Through || U.State == ESquad::Broken; const int Row = R.Slot / 5, Col = R.Slot % 5;
	// in the line, knee to knee; at the charge each picks a line of his own through the enemy
	const float Gap = bRun ? 2.9f : 2.4f, A = (Col - 2) * Gap + (R.Seed - .5f) * .7f, D = (Row ? -Row * (bRun ? 5.2f : 3.6f) : 0.f) - (R.bLeader ? -2.f : std::abs(Col - 2) * .8f), YS = std::sin(U.Yaw), YC = std::cos(U.Yaw);
	const float FarGoal = std::hypot(U.GoalX - U.X, U.GoalZ - U.Z); float TX, TZ;
	if (FarGoal > 14.f || bRun)
	{
		const float Lead = std::min(FarGoal, bRun ? 26.f : 10.f); float DX = YS, DZ = YC; const float L = std::max(.01f, FarGoal); DX = (U.GoalX - U.X) / L; DZ = (U.GoalZ - U.Z) / L;
		TX = U.X + DX * Lead + A * DZ + D * DX; TZ = U.Z + DZ * Lead - A * DX + D * DZ;
	}
	else { TX = U.GoalX + A * YC + D * YS; TZ = U.GoalZ - A * YS + D * YC; }
	float WX = TX - H.X, WZ = TZ - H.Z; const float L = std::hypot(WX, WZ);
	if (L > 1.6f)
	{
		// horses keep off one another
		for (int M = 0; M < U.Men; ++M) { const int K = U.First + M; if (K == I || !Riders[K].Fights()) continue; const float PX = H.X - Riders[K].Horse.X, PZ = H.Z - Riders[K].Horse.Z, Q = PX * PX + PZ * PZ; if (Q < 6.2f && Q > .001f) { const float P = (6.2f - Q) / 6.2f * L * .55f / std::sqrt(Q); WX += PX * P; WZ += PZ * P; } }
		float SX = 0, SZ = 0; const float Look = 7.f, Q = std::max(.01f, std::hypot(WX, WZ)); if (Wet(H.X + WX / Q * Look, H.Z + WZ / Q * Look, B.Tide)) { SX = -WZ / Q; SZ = WX / Q; if (Wet(H.X + SX * Look, H.Z + SZ * Look, B.Tide)) { SX = -SX; SZ = -SZ; } WX = SX * Q; WZ = SZ * Q; }
		const float Way = std::max(.01f, std::hypot(WX, WZ)), Hard = bRun ? 1.f : L > 18.f ? 1.f : L > 6.f ? .7f : .35f; Ask.WayX = WX / Way * Hard; Ask.WayZ = WZ / Way * Hard; const float Reach = U.Foe >= 0 ? std::hypot(U.GoalX - H.X, U.GoalZ - H.Z) : 0.f; Ask.bUrge = U.State == ESquad::Broken || U.State == ESquad::Through || (U.State == ESquad::Charge && Reach < 95.f) || L > 40.f;
	}
	else if (std::fabs(Wrap(U.Yaw - H.Yaw)) > .3f) { Ask.WayX = std::sin(U.Yaw) * .14f; Ask.WayZ = std::cos(U.Yaw) * .14f; }

	// a braced spear stops a horse; it does not matter how brave it is
	R.Cool = std::max(0.f, R.Cool - Dt); R.Strike = std::max(0.f, R.Strike - Dt / .75f); R.Hooves -= Dt; int Foes = 0, Points = 0; float FX = 0, FZ = 0, FD = 99.f;
	B.Near(H.X + S * .9f, H.Z + C * .9f, 3.1f, [&](int K, float Q)
	{
		if (K == B.Player || B.Side[K] == R.Side || B.Act[K] == EAct::Down) return;
		++Foes; if (Q < FD) { FD = Q; FX = B.X[K]; FZ = B.Z[K]; }
		if (B.Arm[K] == Spear && !B.Busy(K) && std::cos(Wrap(B.Yaw[K] - H.Yaw - Pi)) > .75f && (B.X[K] - H.X) * S + (B.Z[K] - H.Z) * C > 0.f) ++Points;
	});
	if (Points >= 2 && H.Speed > 4.f && H.Free()) { Wound(I, .22f * Points * H.Speed / 12.f, S, C); if (H.Free() || H.Move == EHorseMove::Hit) { H.Start(EHorseMove::Rear); Tell(ERideEvent::Rear, I); } H.Speed *= .35f; }
	else if (Foes && R.Hooves <= 0.f && H.Speed > 3.2f && !H.IsDown())
	{
		const FHits Hit = B.Arc(H.X, H.Z, H.Yaw, 1.75f, .95f, .10f + H.Speed * .055f, R.Side, H.Speed * .55f); R.Hooves = .30f;
		if (Hit.Struck) { H.Speed = std::max(2.5f, H.Speed * (1.f - .07f * Hit.Struck)); Tell(ERideEvent::Trample, I); }
	}
	// the rider's own arm, to whichever side the enemy is
	if (Foes && R.Cool <= 0.f && R.Fights()) { const float To = Wrap(std::atan2(FX - H.X, FZ - H.Z)), Side = Wrap(To - H.Yaw); R.bLeft = Side > 0; R.Strike = 1; R.Cool = 1.15f + .7f * R.Seed; B.Arc(H.X, H.Z, To, 2.7f, .5f, .55f + .05f * H.Speed, R.Side, 2.5f + .2f * H.Speed); Tell(ERideEvent::Lance, I); }
	else if (R.Cool <= 0.f) { const int K = Nearest(H.X, H.Z, R.Side, 2.9f); if (K >= 0) { const FHorse& E = Riders[K].Horse; R.bLeft = Wrap(std::atan2(E.X - H.X, E.Z - H.Z) - H.Yaw) > 0; R.Strike = 1; R.Cool = 1.3f + .7f * R.Seed; Wound(K, .30f + .25f * Rand.Next(), S, C); Tell(ERideEvent::Lance, I); } }
	// the player, on foot or in the saddle: ridden down, or struck at
	if (!B.Out[B.Player] && B.Side[B.Player] != R.Side && B.OnPlayerHit && R.Fights())
	{
		const float PX = B.X[B.Player] - H.X, PZ = B.Z[B.Player] - H.Z, Far = std::hypot(PX, PZ), Ahead = Far > .01f ? (PX * S + PZ * C) / Far : 0.f;
		if (R.Knock <= 0.f && Far < 1.5f && Ahead > .5f && H.Speed > 4.f) { R.Knock = 1.2f; B.OnPlayerHit(.10f + .022f * H.Speed, S, C); Tell(ERideEvent::Trample, I); }
		else if (R.Cool <= 0.f && Far < 2.9f && Far > .01f) { R.bLeft = Wrap(std::atan2(PX, PZ) - H.Yaw) > 0; R.Strike = 1; R.Cool = 1.5f + .8f * R.Seed; B.OnPlayerHit(.20f + .012f * H.Speed, PX / Far, PZ / Far); Tell(ERideEvent::Lance, I); }
	}
	R.Knock -= Dt;
	// men on foot stab at a horse that has stopped among them
	if (Foes && R.Fights() && Rand.Next() < Foes * Dt * (H.Speed < 2.5f ? .34f : .07f)) Wound(I, .35f + .3f * Rand.Next(), -S, -C);
	H.Step(Ask, Dt, B.Open());
}

int FCavalry::Burn(float X, float Z, float Radius, float Damage, int BySide)
{
	int N = 0; for (int I = 0; I < int(Riders.size()); ++I) { FRider& R = Riders[I]; if (R.Side == BySide || !R.Fights()) continue; const float A = R.Horse.X - X, C = R.Horse.Z - Z; if (A * A + C * C > Radius * Radius) continue; Wound(I, Damage, 0, 0); if (R.Fights()) { if (R.Horse.Free() && Rand.Next() < .06f) { R.Horse.Start(EHorseMove::Rear); Tell(ERideEvent::Rear, I); } } else ++N; }
	return N;
}

void FCavalry::Step(FBattle& B, float Dt)
{
	const int Kills = B.PlayerKills; Time += Dt; for (FSquadron& U : Squadrons) Command(U, B, Dt);
	// companies see them come: spears brace, bowmen give ground
	for (int S = 0; S < int(Squadrons.size()) && S < 12; ++S)
	{
		const FSquadron& U = Squadrons[S]; if (!U.Alive) continue; float VX = 0, VZ = 0; for (int M = 0; M < U.Men; ++M) { const FRider& R = Riders[U.First + M]; if (R.Fights()) { VX += R.Horse.VX(); VZ += R.Horse.VZ(); } }
		FDanger D; D.X = U.X; D.Z = U.Z; D.VX = VX / U.Alive; D.VZ = VZ / U.Alive; D.Weight = float(U.Alive) / U.Men; D.Side = U.Side; D.bHorse = true; B.Warn(4 + S, D);
	}
	for (int I = 0; I < int(Riders.size()); ++I) Ride(I, B, Dt);
	B.PlayerKills = Kills;      // FBattle::Arc counts every blow it is asked for as the player's
	// arrows find horses easily
	auto& R = B.Arrows; for (int K = 0; K < FBattle::MaxArrows; ++K) if (R.On[K]) for (const FSquadron& U : Squadrons)
	{
		if (U.Side == R.Side[K] || !U.Alive || std::fabs(U.X - R.X[K]) > 45.f || std::fabs(U.Z - R.Z[K]) > 45.f) continue;
		for (int M = 0; M < U.Men; ++M) { FRider& T = Riders[U.First + M]; if (!T.Fights()) continue; const float A = R.X[K] - T.Horse.X, C = R.Z[K] - T.Horse.Z, H = R.Y[K] - T.Horse.Y; if (A * A + C * C < .7f && H > .5f && H < 2.6f) { R.On[K] = 0; Wound(U.First + M, R.Damage[K] * .55f, R.VX[K], R.VZ[K]); break; } }
		if (!R.On[K]) break;
	}
}
}
