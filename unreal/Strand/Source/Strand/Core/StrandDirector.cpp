#include "StrandDirector.h"

namespace Strand
{
namespace
{
constexpr float HalfTurn = 3.1415927f;
float Ease(float T) { T = std::clamp(T, 0.f, 1.f); return T * T * (3.f - 2.f * T); }
float Mix(float A, float B, float T) { return A + (B - A) * T; }
FVec Mix(const FVec& A, const FVec& B, float T) { return A + (B - A) * T; }
FView Mix(const FView& A, const FView& B, float T) { return {Mix(A.Eye, B.Eye, T), Mix(A.Look, B.Look, T).Unit(), Mix(A.Fov, B.Fov, T)}; }
FView Aimed(const FVec& Eye, const FVec& At, float Fov) { return {Eye, (At - Eye).Unit(), Fov}; }
FVec OnGround(float X, float Z, float Up) { return {X, HeightAt(X, Z) + Up, Z}; }
float Apart(const FVec& A, const FVec& B) { return std::hypot(A.X - B.X, A.Z - B.Z); }
bool Standing(const FBattle& B, int I) { return !B.Out[size_t(I)] && B.Dead[size_t(I)] <= 0.f; }

// Out of the ground, the water, the tents and the trees.
void Settle(FView& V, float Tide)
{
	if (V.Eye.Y < HeightAt(V.Eye.X, V.Eye.Z) + 9.f) Ground::Clear(V.Eye.X, V.Eye.Z, .5f);
	V.Eye.Y = std::max({V.Eye.Y, HeightAt(V.Eye.X, V.Eye.Z) + .35f, Tide + .35f});
}
// From the northern camp over the Blacks, low and fast, toward the north gate.
FView OverField(float T)
{
	if (Town::IsSiege()) return Aimed(Mix(FVec{-95.f, 46.f, 250.f}, FVec{-65.f, 32.f, 393.f}, T), {14.f, 15.f, 662.f}, Mix(54.f, 60.f, T));
	return Aimed(Mix(FVec{-110.f, 50.f, 135.f}, FVec{-70.f, 34.f, 285.f}, T), {24.f, 16.f, 662.f}, Mix(56.f, 50.f, T));
}
// The last picture draws back from the town, where the fighting ended.
FView Leaving(float T)
{
	if (Town::IsSiege()) return OverField(1.f - .8f * T);
	return Aimed(Mix(FVec{-88.f, 50.f, 372.f}, FVec{-116.f, 64.f, 262.f}, T), {24.f, 22.f, 672.f}, 58.f);
}
// How many men stand in the way of a picture. Those within a stride of the lens count most.
float Crowd(const FBattle& B, const FVec& Eye, const FVec& At)
{
	const FVec Way = At - Eye; const float L = std::max(.1f, std::hypot(Way.X, Way.Z)), DX = Way.X / L, DZ = Way.Z / L; float Sum = 0.f;
	for (int I = 0; I < B.Count; ++I)
	{
		const float X = B.X[size_t(I)] - Eye.X, Z = B.Z[size_t(I)] - Eye.Z; if (X * X + Z * Z > 400.f || !Standing(B, I)) continue;
		const float Along = X * DX + Z * DZ, Off = std::fabs(X * DZ - Z * DX), Rise = B.Y[size_t(I)] + 1.8f - (Eye.Y + Way.Y * std::clamp(Along / L, 0.f, 1.f));
		if (Along < -.4f || Along > L - .8f || Off > .45f + .16f * std::max(0.f, Along) || Rise < 0.f || Rise > 4.f) continue;
		Sum += Along < 1.6f ? 4.f : 1.f;
	}
	return Sum;
}
// The way beside a place that has the clearest view of what is to be seen.
float StepAside(const FBattle& B, const FVec& Eye, const FVec& At, float Most)
{
	const FVec Way = (At - Eye).Unit(); float Best = 1e9f, Side = 0.f;
	for (int K = 0; K <= 8; ++K)
	{
		const float S = (K & 1 ? .5f : -.5f) * float((K + 1) / 2) * .5f * Most, X = Eye.X - Way.Z * S, Z = Eye.Z + Way.X * S;
		const float Score = Crowd(B, {X, HeightAt(X, Z) + Eye.Y - HeightAt(Eye.X, Eye.Z), Z}, At) + .1f * std::fabs(S);
		if (Score < Best) { Best = Score; Side = S; }
	}
	return Side;
}
FView Shifted(FView V, float S) { V.Eye = V.Eye + FVec{-V.Look.Z * S, 0.f, V.Look.X * S}; return V; }
// The foremost of the attackers near a line toward the town
float FrontOf(const FBattle& B, float X, float Wide)
{
	std::vector<float> Z; for (int I = 0; I < B.Count; ++I) if (B.Side[size_t(I)] == Attacker && Standing(B, I) && std::fabs(B.X[size_t(I)] - X) < Wide) Z.push_back(B.Z[size_t(I)]);
	if (Z.empty()) return 385.f;      // where their first rank is drawn up
	const size_t K = Z.size() - 1 - Z.size() / 200; std::nth_element(Z.begin(), Z.begin() + std::ptrdiff_t(K), Z.end()); return Z[K];
}
// Where the first rank of the attackers runs straightest beside a camera that walks along it
float AlongFront(const FBattle& B)
{
	float Best = 1e9f, At = 48.f;
	for (float X = -40.f; X <= 120.f; X += 8.f)
	{
		const float A = FrontOf(B, X + 6.f, 4.f), C = FrontOf(B, X + 16.f, 5.f), D = FrontOf(B, X + 28.f, 6.f);
		const float Score = std::fabs(A - C) + .6f * std::fabs(C - D) + .01f * std::fabs(X - 48.f); if (Score < Best) { Best = Score; At = X; }
	}
	return At;
}
// Round the player, from before him to behind his shoulder
FView AtHero(const FPlayerView& Me, float Round, float T, float Turn)
{
	const float Size = Me.bRider ? 6.5f : 1.f; const FVec Head = Me.Pos + FVec{0.f, Me.bRider ? 1.f : 1.5f, 0.f};
	const float Way = Me.Yaw + Mix(Round, Round < 0.f ? -HalfTurn : HalfTurn, Turn), Back = Mix(3.5f, 3.f, T) * Size;
	return Aimed(Head + Heading(Way, 0.f) * Back + FVec{0.f, Mix(-.45f, .65f, Turn) * Size, 0.f}, Head + FVec{0.f, .1f * Size, 0.f}, 50.f);
}
// The side from which a man in the ranks is seen best
float Clearest(const FBattle& B, const FPlayerView& Me)
{
	if (Me.bRider) return .5f;
	float Best = 1e9f, Round = .3f;
	for (const float R : {.3f, -.3f, .65f, -.65f, 1.05f, -1.05f, 1.45f, -1.45f})
	{
		float Score = .25f * std::fabs(R);
		for (int K = 0; K < 8; ++K)
		{
			const FView V = AtHero(Me, R, std::min(1.f, float(K) / 4.f), float(K) / 8.f); const FVec Head = Me.Pos + FVec{0.f, 1.5f, 0.f}, Way = Head - V.Eye; float Hit;
			Score += Crowd(B, V.Eye, Head) / (1.f + .5f * float(K));
			if (V.Eye.Y < HeightAt(V.Eye.X, V.Eye.Z) || (B.Story ? B.Story->Block(V.Eye, Head, Hit) && Hit < 1.f : Town::Blocks(V.Eye.X, V.Eye.Y, V.Eye.Z, Way.X, Way.Y, Way.Z, B.Open(), Hit) && Hit < 1.f)) Score += 6.f;
			float X = V.Eye.X, Z = V.Eye.Z; if (V.Eye.Y < HeightAt(X, Z) + 9.f && Ground::Clear(X, Z, .6f)) Score += 12.f;      // a tent or a tree
		}
		if (Score < Best) { Best = Score; Round = R; }
	}
	return Round;
}
}

void FDirector::Open(bool bShort)
{
	const bool Off = bOff; Reset(); bOff = Off; if (Off) return;
	Scene = EScene::Opening; Began = Clock = bShort ? HeroAt : 0.f; Bars = Dark = 1.f;
}
void FDirector::Skip()
{
	if (Scene == EScene::Opening) { bHorn = Clock < HornAt; Scene = EScene::None; Clock = 0.f; Shot = -1; bSkipped = true; Words = EWords::None; Dark = 0.f; }
	else if (HasCamera()) Clock = std::max(Clock, ClosingEnds - .35f);      // it still fades
}

// A ring over their own side. Its last quarter brings them round to face the enemy as the horn sounds.
void FDirector::Fly(FDragon& D, bool bRidden, float When)
{
	const bool bSiege = Town::IsSiege(); const float Left = HornAt - When; float X, Z, R, Up, A, Rate;
	if (bSiege && D.Side == Attacker && !bRidden) { X = 0.f; Z = 535.f; R = 172.f; Up = 88.f; Rate = .14f; A = -Rate * Left; }      // where FSiege::Flight begins
	else if (bSiege && D.Side == Holder) { D.Pos = {-710.f, 44.f, 300.f}; D.bBreathing = D.bScorching = false; return; }      // he has not come yet: far off, as FSiege::Flight keeps him
	else
	{
		Rate = -.24f; R = 122.f; const bool bHome = D.Side == Holder;
		X = bSiege ? 77.f : bHome ? -12.f : 80.f; Z = bSiege ? 430.f : bHome ? 668.f : 345.f; Up = bSiege ? 58.f : bHome ? 112.f : 66.f;
		A = (bHome ? -.5f : .5f) * HalfTurn - Rate * Left;
	}
	const float Turn = Rate < 0.f ? -1.f : 1.f;
	D.Pos = {X + R * std::sin(A), Up + 3.f * std::sin(A * 2.f), Z + R * std::cos(A)}; D.Yaw = std::atan2(Turn * std::cos(A), -Turn * std::sin(A));
	D.Speed = std::fabs(Rate) * R; D.YawRate = Rate; D.Roll = -std::atan(Rate * D.Speed / 23.f); D.Pitch = 0.f; D.Vel = Heading(D.Yaw, 0.f) * D.Speed; D.Aim = Heading(D.Yaw, 0.f);
	D.FlapAmount = .5f; D.bBreathing = D.bScorching = false; D.Glow = 0.f;
}

void FDirector::Begin(EMoment What, const FVec& At, float Slowly, float Open, float Shake)
{
	bMoment = true; Moment = What; MomentAt = At; SlowLeft = std::max(SlowLeft, Slowly); Widen = std::max(Widen, Open); Jolt = std::max(Jolt, Shake);
}

void FDirector::Update(float Dt, const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me)
{
	bMoment = false; bCut = bSkipped; if (!bSkipped) bHorn = false; bSkipped = false;
	WordsAge += Dt;
	if (B.Winner >= 0 && Scene != EScene::Won && Scene != EScene::Lost)
	{
		if (bOff) { bOver = true; return; }
		if (bOver) return;
		Scene = B.Winner == Me.Side ? EScene::Won : EScene::Lost; Began = Clock = Me.bDown ? 4.f : 0.f;      // nobody to look at if he has just fallen
		Shot = -1; Words = EWords::None; Stand = Me.Pos; StandYaw = Me.Yaw; Widen = Jolt = 0.f;
	}
	if (Scene == EScene::None)
	{
		Slow = 1.f; Dark = 0.f; Bars = std::max(0.f, Bars - Dt * 1.4f); if (!bOff) Watch(Dt, B, Pale, Rust, Me);
		return;
	}
	const float Was = Clock; Clock += Dt;
	if (Scene == EScene::Opening)
	{
		if (Was < HornAt && Clock >= HornAt) bHorn = true;
		if (Clock >= OpeningEnds) { Scene = EScene::None; Clock = 0.f; Shot = -1; View = Me.Play; bCut = true; Words = EWords::None; return; }      // the last picture was the player's own
		Opening(B, Pale, Rust, Me);
	}
	else Closing(B, Me);
	Settle(View, B.Tide);
}

void FDirector::Opening(const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me)
{
	const bool bSiege = Town::IsSiege();
	Slow = 1.f; Bars = Ease((OpeningEnds - Clock) / 1.6f); Dark = std::max(0.f, 1.f - (Clock - Began) / (Began > 0.f ? .6f : 1.8f));
	if (Clock < 7.f)
	{
		if (Shot != 0) Cut(0, EWords::Place);
		View = OverField(Ease(Clock / 7.f));
	}
	else if (Clock < 12.f)
	{      // along the first rank of the attackers
		const bool bNew = Shot != 1; const float X = bSiege ? -13.f : bNew ? AlongFront(B) : Stand.X, T = (Clock - 7.f) / 5.f;
		if (bNew) { Cut(1, EWords::Attack); Stand = {X, 0.f, FrontOf(B, X + (bSiege ? 13.f : 9.f), bSiege ? 4.f : 8.f) + 2.4f}; }
		const float Along = Mix(0.f, 5.f, T); View = Aimed(OnGround(X + Along, Stand.Z, 1.55f), OnGround(X + (bSiege ? 14.f : 30.f) + Along, Stand.Z - (bSiege ? 13.f : 11.f), bSiege ? 2.3f : 2.f), 50.f);
		if (bNew) Aside = StepAside(B, View.Eye, View.Eye + View.Look * 9.f, 3.f);
		View = Shifted(View, Aside);
	}
	else if (Clock < 17.f)
	{      // over the heads of the men on the wall, at what is coming
		const float T = (Clock - 12.f) / 5.f, X = Mix(-56.f, -51.f, T); if (Shot != 2) Cut(2, EWords::Defence);
		float Up = Town::WalkY; for (float A = -56.f; A <= -51.f; A += .5f) Up = std::max(Up, std::max(HeightAt(A, 646.f), Town::RoofAt(A, 646.f)));      // clear of every roof on the way, at one height
		Up += 5.f;      // and over the battlements
		View = Aimed({X, Up, 646.f}, bSiege ? FVec{-44.f, 5.f, 520.f} : FVec{-38.f, 9.f, 470.f}, bSiege ? 62.f : 54.f);
	}
	else if (Clock < HeroAt)
	{      // the dragon over its own side, from among the men below. In the siege there is only the one
		const float T = Ease((Clock - 17.f) / 4.f); const bool bHome = !bSiege && Me.Side == Holder, bWall = bSiege && !Me.bRider; const FDragon& D = bHome ? Rust : Pale;
		const FVec Eye = bHome ? OnGround(-26.f, 540.f, 2.5f) : bSiege && Me.bRider ? OnGround(22.f, 492.f, 1.7f) : bWall ? FVec{-15.f, Town::WalkY + 2.3f, 643.f} : OnGround(-52.f, FrontOf(B, -40.f, 40.f) + 9.f, 1.7f);
		const bool bNew = Shot != 3; if (bNew) Cut(3, EWords::Dragon);
		const float Low = Apart(D.Pos, Eye) * (bWall ? .28f : bHome ? .24f : bSiege ? .11f : .125f); View = Aimed(Eye + FVec{0.f, .5f * T, 0.f}, D.Pos + D.Vel * .35f - FVec{0.f, Low, 0.f}, bWall ? 72.f : bHome ? 66.f : Mix(46.f, 42.f, T));      // low enough to keep the men in the picture
		if (bNew) Aside = bWall ? 0.f : StepAside(B, View.Eye, View.Eye + View.Look * 9.f, 3.f);
		View = Shifted(View, Aside);
	}
	else
	{      // the player, from the front, then round behind the shoulder and into their own view
		if (Shot != 4) { Cut(4, EWords::Hero); Round = Clearest(B, Me); }
		View = Mix(AtHero(Me, Round, Ease((Clock - HeroAt) / 5.f), Ease((Clock - 24.8f) / 4.6f)), Me.Play, Ease((Clock - 27.f) / 3.f));
	}
}

void FDirector::Closing(const FBattle& B, const FPlayerView& Me)
{
	const bool bWon = Scene == EScene::Won, bSiege = Town::IsSiege(); Bars = Ease(Clock / .8f);
	if (Clock < 4.f)
	{      // the player, where the last moment found them
		const float T = Clock / 4.f; FPlayerView There = Me; There.Yaw = StandYaw; if (!Me.bRider) There.Pos = Stand;
		if (Shot != 0) { Cut(0, EWords::None); Round = Clearest(B, There); }
		Slow = Mix(.3f, .8f, Ease(T)); View = AtHero(There, Round, bWon ? T : 1.f - T, bWon ? .12f * T : .55f + .1f * T);      // the beaten are seen from behind, looking at what they lost
		if (!bWon) View.Eye = View.Eye - View.Look * (1.6f * T * (Me.bRider ? 5.f : 1.f));
	}
	else if (Clock < 9.f)
	{      // the castle, or in the siege the gate through which the living came out
		const float T = (Clock - 4.f) / 5.f; Slow = 1.f; if (Shot != 1) Cut(1, EWords::None);
		if (bSiege) View = Aimed(OnGround(Mix(-15.f, -12.f, T), Mix(588.f, 583.f, T), Mix(3.2f, 4.2f, T)), {1.f, 17.f, 634.f}, 60.f);
		else
		{      // over the roofs of Castle Street, from the side of the market
			const FVec Hall{Town::KeepX, Town::KeepY + 11.f, Town::KeepZ}, Way = FVec{B.Points[3].X - Hall.X, 0.f, B.Points[3].Z - Hall.Z}.Unit();
			View = Aimed(Hall + Way * Mix(126.f, 112.f, Ease(T)) + FVec{0.f, Mix(14.f, 18.f, Ease(T)), 0.f}, Hall, 56.f);
		}
	}
	else { Slow = 1.f; if (Shot != 2) Cut(2, bWon ? EWords::Won : EWords::Lost); View = Leaving(Ease((Clock - 9.f) / 7.f)); }
	Dark = std::max({0.f, 1.f - std::fabs(Clock - 9.f) / .45f, std::min(.6f, Clock - (ClosingEnds - .6f))});
	if (Clock >= ClosingEnds) bOver = true;
}

void FDirector::Watch(float Dt, const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me)
{
	SlowLeft = std::max(0.f, SlowLeft - Dt); Widen = std::max(0.f, Widen - Dt * 7.f); Jolt = std::max(0.f, Jolt - Dt * .35f);
	Slow = SlowLeft > 0.f ? Mix(1.f, .45f, Ease(std::min(SlowLeft / .35f, (1.1f - SlowLeft) / .12f))) : 1.f;
	for (float& R : Rest) R = std::max(0.f, R - Dt);
	int Fallen = 0; for (const float P : B.Portal) Fallen += P <= 0.f; const int WasFallen = Gates; Gates = Fallen;
	const FSiege* S = B.Story; const bool bShock = S && S->Shock, bNewShock = bShock && !bWasShock; bWasShock = bShock;
	bool bTrap = false; if (S) for (const FFireLane& L : S->Trench) bTrap |= L.Heat > .3f;
	const bool bNewTrap = bTrap && !bWasTrap; bWasTrap = bTrap;
	if (Me.bDown || WasFallen < 0) return;
	auto Free = [&](EMoment M, float Again) { float& R = Rest[size_t(M)]; if (R > 0.f || bMoment) return false; R = Again; return true; };
	const float Still = Me.bRider ? 0.f : 1.1f;      // a rider's time is never stretched: it would take the wind out of the flight

	// one at a time, the greatest first
	if (bNewShock && Free(EMoment::Betrayal, 1e6f)) Begin(EMoment::Betrayal, Rust.Pos, Still, 9.f, .25f);
	if (WasFallen >= 0 && Fallen > WasFallen)
	{
		for (const FBattleEvent& E : B.Events) if (E.Type == EEvent::GateFalls && Apart({E.X, E.Y, E.Z}, Me.Pos) < 75.f && Free(EMoment::Breach, 8.f)) Begin(EMoment::Breach, {E.X, E.Y, E.Z}, Still, 7.f, .3f);
	}
	if (bNewTrap && std::fabs(Me.Pos.Z - Ditch) < 45.f && Free(EMoment::Trap, 1e6f)) Begin(EMoment::Trap, {Me.Pos.X, HeightAt(Me.Pos.X, Ditch), Ditch}, Still, 7.f, .15f);
	for (const FDragon* D : {&Pale, &Rust})
	{
		if (!D->bBreathing || !D->bScorching || (Me.bRider && D->Side == Me.Side) || Apart(D->Hit, Me.Pos) > 17.f || !Free(EMoment::Flame, 14.f)) continue;
		Begin(EMoment::Flame, D->Hit, 0.f, 6.f, .3f);
	}
	for (const FBattleEvent& E : B.Events)
	{
		const float Far = Apart({E.X, 0.f, E.Z}, Me.Pos);
		if (E.Type == EEvent::Charge && !S && Rest[size_t(EMoment::Contact)] <= 0.f && Armed <= 0.f && Far < 60.f) Armed = 4.f;      // they have broken into a run. The moment itself is when they meet
		if (E.Type == EEvent::Rout && Far < 60.f && Free(EMoment::Break, 40.f)) Begin(EMoment::Break, {E.X, HeightAt(E.X, E.Z), E.Z}, 0.f, 4.f, 0.f);
	}
	if (S && S->Charge && !Me.bRider && Rest[size_t(EMoment::Contact)] <= 0.f && Armed <= 0.f) Armed = 6.f;      // in the siege it is the horse going in through the arch
	if (Armed <= 0.f) return;
	Armed -= Dt; const bool bMet = B.NearestFoe(Me.Pos.X, Me.Pos.Z, Me.Side, 6.f) >= 0;
	if (bMet && !Me.bRider && Free(EMoment::Contact, 1e6f)) { Armed = 0.f; Begin(EMoment::Contact, Me.Pos, Still, 8.f, .22f); }
}
}
