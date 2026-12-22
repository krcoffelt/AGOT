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
void Settle(FView& V, float Tide) { if (V.Eye.Y < HeightAt(V.Eye.X, V.Eye.Z) + 10.f) PierPush(V.Eye.X, V.Eye.Z, 0.5f); V.Eye.Y = std::max({V.Eye.Y, HeightAt(V.Eye.X, V.Eye.Z) + 0.35f, Tide + 0.35f}); }
// the view from over the river that opens the battle and closes it: the town on the left, the field on the right
FView OverRiver(float T) { return Aimed(Mix(FVec{-58.f, 64.f, 436.f}, FVec{-100.f, 47.f, 372.f}, T), {-172.f, -6.f, 20.f}, Mix(76.f, 80.f, T)); }
}

void FDirector::Reset() { *this = FDirector(); }
void FDirector::Open(bool bShort) { Reset(); Scene = EScene::Opening; Clock = bShort ? HeroAt : 0.f; Bars = 1.f; Dark = bShort ? 0.f : 1.f; }
void FDirector::Skip()
{
	if (Scene == EScene::Opening) { bHorn = Clock < HornAt; Scene = EScene::None; Clock = 0; Shot = -1; bCut = true; Line = ELine::None; }
	else if (HasCamera()) bOver = true;
}
bool FDirector::Fire(EMoment What, const FVec& At, int Side, ELine Words) { bMoment = true; Moment = What; MomentAt = At; MomentSide = Side; Done[size_t(What)] = true; Say(Words); return true; }

void FDirector::Update(float Dt, const FBattle& B, const FWing& Wing, const FPlayerView& Me)
{
	const bool bSkipped = bCut && Scene == EScene::None; bMoment = bCut = false; if (!bSkipped) bHorn = false; LineAge += Dt;
	if (B.Winner >= 0 && Scene == EScene::None && !bOver) { Scene = B.Winner == Me.Side ? EScene::Won : EScene::Lost; Clock = !Me.bDown ? 0.f : 4.f;      // there is no one to look at if the player has just fallen
		 Shot = -1; Stand = Me.Pos; StandYaw = Me.Yaw; Widen = Jolt = Hush = 0; }
	if (Scene == EScene::None) { Slow = 1.f; Dark = 0.f; Bars = std::max(0.f, Bars - Dt * 1.4f); Watch(Dt, B, Wing, Me); return; }
	const float Was = Clock; Clock += Dt;
	if (Scene == EScene::Opening)
	{
		if (Was < HornAt && Clock >= HornAt) { bHorn = true; Say(ELine::Horn); }
		if (Clock >= OpeningEnds) { Scene = EScene::None; Clock = 0; Shot = -1; View = Me.Play; return; }      // the last view is the player's own, so there is nothing to cut to
		Opening(B, Wing, Me);
	}
	else Closing(B, Me);
}

void FDirector::Opening(const FBattle& B, const FWing& Wing, const FPlayerView& Me)
{
	const int Was = Shot; Slow = 1.f; Bars = Ease((OpeningEnds - Clock) / 1.6f); Dark = std::max(0.f, 1.f - Clock / 1.8f);
	if (Clock < 7.f) { Shot = 0; View = OverRiver(Ease(Clock / 7.f)); }
	else if (Clock < 12.f)
	{      // along the greens' front rank to Lord Ormund's standard
		Shot = 1; const float Z = Mix(-20.f, -32.f, (Clock - 7.f) / 5.f); View = Aimed(OnGround(179.f, Z, 1.45f), OnGround(203.f, -95.f, 3.4f), 46.f);
	}
	else if (Clock < 17.f)
	{      // at the gate, among the last people to come in
		Shot = 2; const float T = (Clock - 12.f) / 5.f; View = Aimed(OnGround(Mix(-300.f, -305.f, T), GateZ - 3.f, 1.65f), OnGround(WallX + 6.f, GateZ + 1.5f, 3.4f), 58.f);
	}
	else if (Clock < HeroAt)
	{      // from the foot of the wall, up at Vermithor and Silverwing as they circle the town
		Shot = 3; const float T = Ease((Clock - 17.f) / 4.f); View = Aimed(OnGround(-236.f, -152.f, Mix(1.6f, 2.6f, T)), Mix(Wing[Vermithor].Pos, Wing[Silverwing].Pos, 0.25f + 0.3f * T), 62.f);
	}
	else
	{      // the player, from the front, then round behind the shoulder and into their own view
		Shot = 4; const float Size = Me.bRider ? 7.f : 1.f, Turn = Ease((Clock - 24.8f) / 5.f), Push = Ease((Clock - HeroAt) / 5.f), Face = Me.Yaw, Round = 0.28f + Turn * 3.f, Back = Mix(3.7f, 3.2f, Push) * Size;
		const FVec Head = Me.Pos + FVec{0, Me.bRider ? 1.f : 1.5f, 0}; const FVec Out = Heading(Face + Round, 0.f); const FView Near = Aimed(Head + Out * Back + FVec{0, Mix(-0.65f, 0.7f, Turn) * Size, 0}, Head + FVec{0, 0.1f * Size, 0}, 46.f);
		View = Mix(Near, Me.Play, Ease((Clock - 27.f) / 3.f));
	}
	constexpr ELine Lines[] = {ELine::Place, ELine::Host, ELine::Town, ELine::Dragons, ELine::Hero}; bCut = Shot != Was; if (bCut) Say(Lines[Shot]);
	Settle(View, B.Tide);
}

void FDirector::Closing(const FBattle& B, const FPlayerView& Me)
{
	const float D = Me.Side ? -1.f : 1.f, Size = Me.bRider ? 7.f : 1.f; const int Was = Shot; const bool bWon = Scene == EScene::Won; Bars = Ease(Clock / 0.8f);
	const FVec Here = Me.bRider ? Me.Pos : Stand, Ahead{D, 0, 0}, River{0, 0, 1};
	if (Clock < 4.f)
	{      // the player, where the last moment found them
		Shot = 0; Slow = Mix(0.3f, 0.75f, Ease(Clock / 4.f)); const float T = Clock / 4.f;
		if (bWon) View = Aimed(Here + Ahead * (2.9f * Size) + River * (Mix(-1.7f, -0.9f, T) * Size) + FVec{0, 0.8f * Size, 0}, Here + FVec{0, 1.55f, 0}, 46.f);
		else View = Aimed(Here - Ahead * (Mix(8.5f, 7.f, T) * Size) - River * (5.5f * Size) + FVec{0, 1.1f * Size, 0}, Here + Ahead * 3.f + FVec{0, 1.6f, 0}, 50.f);      // their own side runs past, towards the camera
	}
	else if (Clock < 9.f) { Shot = 1; Slow = 1.f; const float T = (Clock - 4.f) / 5.f; View = Aimed(OnGround(Mix(-290.f, -298.f, T), GateZ + 4.5f, Mix(1.4f, 2.4f, T)), OnGround(WallX, GateZ - 1.f, 4.4f), 56.f); }      // the main gate, open or held
	else { Shot = 2; Slow = 1.f; View = OverRiver(1.f - 0.7f * Ease((Clock - 9.f) / 7.f)); }
	Dark = std::max({0.f, 1.f - std::fabs(Clock - 9.f) / 0.45f, (Clock - (ClosingEnds - 0.6f)) / 0.6f * 0.6f}); if (Clock >= ClosingEnds) bOver = true;
	bCut = Shot != Was; if (bCut && Shot != 1) Say(Shot == 2 ? (bWon ? ELine::Won : ELine::Lost) : ELine::None);
	Settle(View, B.Tide);
}

void FDirector::Watch(float Dt, const FBattle& B, const FWing& Wing, const FPlayerView& Me)
{
	SlowLeft = std::max(0.f, SlowLeft - Dt); BreakRest = std::max(0.f, BreakRest - Dt); Slow = SlowLeft > 0.f ? Mix(1.f, 0.45f, Ease(std::min(SlowLeft / 0.35f, (1.1f - SlowLeft) / 0.12f))) : 1.f;
	Widen = std::max(0.f, Widen - Dt * 7.f); Jolt = std::max(0.f, Jolt - Dt * 0.35f); HushLeft = std::max(0.f, HushLeft - Dt); Hush = Ease(std::min(HushLeft / 0.5f, (2.2f - HushLeft) / 0.25f));
	auto Far = [&](float X, float Z) { return std::hypot(X - Me.Pos.X, Z - Me.Pos.Z); };
	auto Is = [&](EMoment M) { return Done[size_t(M)]; };
	auto Drag = [&](float Open, float Shake) { if (!Me.bRider) { SlowLeft = 1.1f; Widen = Open; Jolt = Shake; } };
	for (const FBattleEvent& E : B.Events)
	{      // what the rules report. It is told when there is room for it
		auto Tell = [&](EMoment M) { if (!Is(M) && !Told[size_t(M)].bNew) Told[size_t(M)] = {{E.X, HeightAt(E.X, E.Z), E.Z}, E.Side, E.Index, true}; };
		if (E.Type == EEvent::PosternOpens) Tell(EMoment::Postern); else if (E.Type == EEvent::CrossingFills) Tell(EMoment::Crossing);
		else if (E.Type == EEvent::LeaderDown && E.Index == Ormund) Tell(EMoment::Ormund); else if (E.Type == EEvent::LeaderDown && E.Index == Dustin) Tell(EMoment::Dustin);
		else if (E.Type == EEvent::DragonComes && E.Index == Tessarion && Me.Ridden != Tessarion) Tell(EMoment::Tessarion);
		else if (E.Type == EEvent::Betrayal && E.Index != Me.Ridden) Tell(EMoment::Betrayal);
	}
	// one at a time, so that each is heard. The betrayal goes before anything else
	constexpr EMoment Order[] = {EMoment::Betrayal, EMoment::Ormund, EMoment::Dustin, EMoment::Postern, EMoment::Tessarion, EMoment::Crossing}; constexpr ELine Words[] = {ELine::Betrayal, ELine::Ormund, ELine::Dustin, ELine::Postern, ELine::Tessarion, ELine::Crossing};
	Rest = std::max(0.f, Rest - Dt);
	for (size_t I = 0; I < std::size(Order) && !bMoment; ++I)
	{
		FTold& T = Told[size_t(Order[I])]; if (!T.bNew || (Rest > 0.f && I > 0)) continue; T.bNew = false; Fire(Order[I], T.At, T.Side, Words[I]); MomentDragon = T.Dragon; Rest = 3.f;
		if (I == 0) { Drag(9.f, 0.3f); HushLeft = 2.2f; } else if ((I == 1 || I == 2) && Far(T.At.X, T.At.Z) < 60.f) Drag(6.f, 0.12f); else if (Order[I] == EMoment::Tessarion) { Widen = 5.f; Jolt = 0.1f; }
	}
	if (bMoment) return;
	for (const FBattleEvent& E : B.Events)
	{
		if (E.Type == EEvent::Charge && !Is(EMoment::Contact) && Armed <= 0.f && Far(E.X, E.Z) < 60.f) Armed = 4.f;      // they have broken into a run. The moment itself is when they meet
		if (E.Type == EEvent::Rout && BreakRest <= 0.f && Far(E.X, E.Z) < 90.f) { Fire(EMoment::Break, {E.X, HeightAt(E.X, E.Z), E.Z}, E.Side, E.Side == Me.Side ? ELine::OursBreak : ELine::TheirsBreak); BreakRest = 40.f; Widen = std::max(Widen, 4.f); }
	}
	if (Armed > 0.f && !Is(EMoment::Contact) && ((Armed -= Dt) <= 0.f || B.NearestFoe(Me.Pos.X, Me.Pos.Z, Me.Side, 6.f) >= 0)) { Fire(EMoment::Contact, Me.Pos, Me.Side, ELine::Contact); Drag(8.f, 0.22f); }
}
}
