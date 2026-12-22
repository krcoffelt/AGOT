#include "StrandDirector.h"

namespace Strand
{
namespace
{
constexpr float HalfPi = 1.5707963f;
float Ease(float T) { T = std::clamp(T, 0.f, 1.f); return T * T * (3.f - 2.f * T); }
float Mix(float A, float B, float T) { return A + (B - A) * T; }
FVec Mix(const FVec& A, const FVec& B, float T) { return A + (B - A) * T; }
FVec OnGround(float X, float Z, float Up) { return {X, HeightAt(X, Z) + Up, Z}; }
FView Aimed(const FVec& Eye, const FVec& At, float Fov) { return {Eye, (At - Eye).Unit(), Fov}; }
FView Mix(const FView& A, const FView& B, float T) { return {Mix(A.Eye, B.Eye, T), Mix(A.Look, B.Look, T).Unit(), Mix(A.Fov, B.Fov, T)}; }
// clear of the ground, the water and the bridge's piers
void Settle(FView& V, float Tide) { PierPush(V.Eye.X, V.Eye.Z, 0.5f); V.Eye.Y = std::max({V.Eye.Y, HeightAt(V.Eye.X, V.Eye.Z) + 0.35f, Tide + 0.35f}); }
// the view from the dunes that opens the battle and closes it
FView Dunes(float D, float T) { return Aimed(Mix(OnGround(D * -78.f, -436.f, 36.f), OnGround(D * -70.f, -404.f, 29.f), T), {D * 8.f, 0.f, 60.f}, Mix(66.f, 62.f, T)); }
}

void FDirector::Reset() { *this = FDirector(); }
void FDirector::Open(bool bShort) { Reset(); Scene = EScene::Opening; Clock = bShort ? 20.f : 0.f; Bars = 1.f; Dark = bShort ? 0.f : 1.f; }
void FDirector::Skip()
{
	if (Scene == EScene::Opening) { bHorn = Clock < HornAt; Scene = EScene::None; Clock = 0; Shot = -1; bCut = true; Line = ELine::None; }
	else if (HasCamera()) bOver = true;
}
bool FDirector::Fire(EMoment What, const FVec& At, int Side, ELine Words) { bMoment = true; Moment = What; MomentAt = At; MomentSide = Side; Done[size_t(What)] = true; Say(Words); return true; }

FVec FDirector::Light(int Of, int I)
{
	if (Of == 0) return {0.f, BridgeDeck + 1.6f, BridgeZ0 + I * BridgeStep};
	const float X = -440.f + I * 20.f; return OnGround(X, 96.f + std::sin(X * 0.006f + 0.7f) * 14.f, 2.2f);      // along the old causeway
}

void FDirector::Update(float Dt, const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me)
{
	const FDragon* const D[2] = {&Pale, &Rust}; const bool bSkipped = bCut && Scene == EScene::None; bMoment = bCut = false; if (!bSkipped) bHorn = false; LineAge += Dt;
	if (B.Winner >= 0 && Scene == EScene::None && !bOver) { Scene = B.Winner == Me.Side ? EScene::Won : EScene::Lost; Clock = !Me.bDown ? 0.f : Scene == EScene::Won ? 4.f : 5.f;      // there is no one to look at if the player has just fallen
		 Shot = -1; Stand = Me.Pos; StandYaw = Me.Yaw; Widen = Jolt = 0; }
	if (Scene == EScene::None) { Slow = 1.f; Dark = 0.f; Bars = std::max(0.f, Bars - Dt * 1.4f); Watch(Dt, B, D, Me); return; }
	const float Was = Clock; Clock += Dt;
	if (Scene == EScene::Opening)
	{
		if (Was < HornAt && Clock >= HornAt) { bHorn = true; Say(ELine::Horn); }
		if (Clock >= OpeningEnds) { Scene = EScene::None; Clock = 0; Shot = -1; View = Me.Play; return; }      // the last view is the player's own, so there is nothing to cut to
		Opening(B, Me);
	}
	else Closing(B, Me);
}

void FDirector::Opening(const FBattle& B, const FPlayerView& Me)
{
	const float D = Me.Side ? -1.f : 1.f, Front = 183.f; const int Was = Shot; Slow = 1.f; Bars = Ease((OpeningEnds - Clock) / 1.6f); Dark = std::max(0.f, 1.f - Clock / 1.8f);
	if (Clock < 8.f) { Shot = 0; View = Dunes(D, Ease(Clock / 8.f)); }
	else if (Clock < 14.f)
	{      // along the enemy's front rank
		Shot = 1; const float Z = Mix(-44.f, -32.f, (Clock - 8.f) / 6.f); View = Aimed(OnGround(D * (Front - 3.f), Z, 1.35f), OnGround(D * (Front + 4.5f), Z + 24.f, 1.9f), 44.f);
	}
	else if (Clock < 20.f)
	{      // over the heads of the player's own ranks
		Shot = 2; const float T = Ease((Clock - 14.f) / 6.f); View = Aimed(OnGround(-D * 204.f, -34.f, Mix(2.4f, 5.f, T)), OnGround(-D * 120.f, 96.f, 3.f), 52.f);
	}
	else
	{      // the player, from the front, then round behind the shoulder and into their own view
		Shot = 3; const float Size = Me.bRider ? 7.f : 1.f, Turn = Ease((Clock - 24.6f) / 5.2f), Push = Ease((Clock - 20.f) / 5.f), Face = Me.Yaw, Round = 0.28f + Turn * 3.f, Back = Mix(3.7f, 3.2f, Push) * Size;
		const FVec Head = Me.Pos + FVec{0, Me.bRider ? 1.f : 1.5f, 0}; const FVec Out = Heading(Face + Round, 0.f); const FView Near = Aimed(Head + Out * Back + FVec{0, Mix(-0.65f, 0.7f, Turn) * Size, 0}, Head + FVec{0, 0.1f * Size, 0}, 46.f);
		View = Mix(Near, Me.Play, Ease((Clock - 27.f) / 3.f));
	}
	bCut = Shot != Was; if (bCut) Say(Shot == 0 ? ELine::Place : Shot == 3 ? ELine::Hero : ELine::None);
	Settle(View, B.Tide);
}

void FDirector::Closing(const FBattle& B, const FPlayerView& Me)
{
	const float D = Me.Side ? -1.f : 1.f, Size = Me.bRider ? 7.f : 1.f; const int Was = Shot; const bool bWon = Scene == EScene::Won; Bars = Ease(Clock / 0.8f); LightsOf = B.Winner;
	const FVec Here = Me.bRider ? Me.Pos : Stand, Ahead{D, 0, 0}, Sea{0, 0, 1};
	if (Clock < (bWon ? 4.f : 5.f))
	{
		Shot = 0; Slow = Mix(0.3f, 0.75f, Ease(Clock / 4.f)); const float T = Clock / 5.f;
		if (bWon) View = Aimed(Here + Ahead * (2.9f * Size) + Sea * (Mix(-1.7f, -0.9f, T) * Size) + FVec{0, 0.8f * Size, 0}, Here + FVec{0, 1.55f, 0}, 46.f);
		else View = Aimed(Here - Ahead * (Mix(8.5f, 6.5f, T) * Size) - Sea * (5.5f * Size) + FVec{0, 1.1f * Size, 0}, Here + Ahead * 3.f + FVec{0, 1.6f, 0}, 50.f);      // their own side runs past, towards the camera
	}
	else if (Clock < 10.f)
	{
		Shot = 1; Slow = 1.f;
		if (bWon) { const float T = Ease((Clock - 4.f) / 6.f); View = Aimed(Here - Ahead * (Mix(4.5f, 13.f, T) * Size) - Sea * (Mix(1.f, 7.f, T) * Size) + FVec{0, Mix(2.4f, 11.f, T) * Size, 0}, Here + Ahead * 60.f + Sea * 34.f + FVec{0, -3.f, 0}, 62.f); }
		else
		{      // low over the flood, looking out to sea. The shore is found where the water is half a metre deep
			float Z = 120.f; while (Z < 540.f && HeightAt(D * 24.f, Z) > B.Tide - 0.5f) Z += 4.f; const float T = (Clock - 5.f) / 5.f; View = Aimed({D * 24.f, B.Tide + 0.55f, Z + T * 3.f}, {D * 52.f, B.Tide + 1.4f, Z + 104.f}, 50.f);
		}
	}
	else { Shot = 2; Slow = 1.f; const float T = (Clock - 10.f) / 6.f; View = Dunes(D, 1.f - 0.6f * Ease(T)); Lights = std::clamp(T * 1.25f, 0.f, 1.f); Dusk = 1.f; }
	Dark = std::max(0.f, 1.f - std::fabs(Clock - 10.f) / 0.45f); if (Clock >= ClosingEnds) bOver = true;
	bCut = Shot != Was; if (bCut && Shot != 1) Say(Shot == 2 ? (bWon ? ELine::Won : ELine::Lost) : ELine::None);
	Settle(View, B.Tide);
}

void FDirector::Watch(float Dt, const FBattle& B, const FDragon* const D[2], const FPlayerView& Me)
{
	SlowLeft = std::max(0.f, SlowLeft - Dt); BreakRest = std::max(0.f, BreakRest - Dt); Slow = SlowLeft > 0.f ? Mix(1.f, 0.45f, Ease(std::min(SlowLeft / 0.35f, (1.1f - SlowLeft) / 0.12f))) : 1.f;
	Widen = std::max(0.f, Widen - Dt * 7.f); Jolt = std::max(0.f, Jolt - Dt * 0.35f);
	auto Far = [&](float X, float Z) { return std::hypot(X - Me.Pos.X, Z - Me.Pos.Z); };
	auto Is = [&](EMoment M) { return Done[size_t(M)]; };
	for (int P = 0; P < 3; ++P)
	{
		const bool bNow = B.Points[P].bFlooded; if (bNow && !WasFlooded[P] && !Is(EMoment::Tide)) Fire(EMoment::Tide, {B.Points[P].X, B.Tide, B.Points[P].Z}, -1, ELine::Tide); WasFlooded[P] = bNow;
	}
	if (!Is(EMoment::Dragons)) for (int S = 0; S < 2; ++S)
	{
		if (Me.bRider && S == Me.Side) continue; const FDragon& Q = *D[S];
		if (!bMoment && Q.Down <= 0.f && Q.Pos.Y - HeightAt(Q.Pos.X, Q.Pos.Z) < 60.f && Far(Q.Pos.X, Q.Pos.Z) < (Me.bRider ? 160.f : 110.f)) { Fire(EMoment::Dragons, Q.Pos, S, ELine::Dragons); Widen = 5.f; Jolt = 0.1f; }
	}
	for (const FBattleEvent& E : B.Events)
	{
		if (E.Type == EEvent::Charge && !Is(EMoment::Contact) && Armed <= 0.f && Far(E.X, E.Z) < 60.f) Armed = 4.f;      // they have broken into a run. The moment itself is when they meet
		if (E.Type == EEvent::Rout && BreakRest <= 0.f && Far(E.X, E.Z) < 90.f) { Fire(EMoment::Break, {E.X, HeightAt(E.X, E.Z), E.Z}, E.Side, E.Side == Me.Side ? ELine::OursBreak : ELine::TheirsBreak); BreakRest = 40.f; Widen = std::max(Widen, 4.f); }
	}
	if (Armed > 0.f && !Is(EMoment::Contact) && ((Armed -= Dt) <= 0.f || B.NearestFoe(Me.Pos.X, Me.Pos.Z, Me.Side, 6.f) >= 0)) { Fire(EMoment::Contact, Me.Pos, Me.Side, ELine::Contact); if (!Me.bRider) { SlowLeft = 1.1f; Widen = 8.f; Jolt = 0.22f; } }
}
}
