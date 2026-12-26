#include "StrandSaddle.h"

namespace Strand
{
namespace
{
constexpr float Pi = 3.14159265f;
float Wrap(float A) { while (A > Pi) A -= 2 * Pi; while (A < -Pi) A += 2 * Pi; return A; }
float Near0(float V, float To, float Step) { return V < To ? std::min(To, V + Step) : std::max(To, V - Step); }
float Ease(float V) { V = std::clamp(V, 0.f, 1.f); return V * V * (3 - 2 * V); }
constexpr float ReachFor = .38f, UpFor = 1.25f, OffFor = .95f, ThrownFor = 1.7f, StrikeFor = .72f;      // seconds
FVec StandBy(const FHorse& H) { const float S = std::sin(H.Yaw), C = std::cos(H.Yaw); FVec P{H.X + .66f * C - .02f * S, 0, H.Z - .66f * S - .02f * C}; P.Y = HeightAt(P.X, P.Z); return P; }
}

FVec FSaddle::Stirrup() const { return StandBy(Horse); }

void FSaddle::Muster(const FFighter& F, uint32_t Seed)
{
	OnFoot = nullptr; *this = FSaddle{}; Rand = FRandom(Seed); bHorse = true; Coat = F.Hero.Side == Attacker ? 2 : 4;
	// it waits a few steps to the right, turned the same way
	const float S = std::sin(F.LookYaw), C = std::cos(F.LookYaw); float X = F.Pos.X - C * 4.2f - S * 1.5f, Z = F.Pos.Z + S * 4.2f - C * 1.5f; PierPush(X, Z, .8f); Horse.Place(X, Z, F.LookYaw);
}

void FSaddle::Leave(FBattle& B) { if (bTaken) { B.OnPlayerHit = OnFoot; OnFoot = nullptr; bTaken = false; } State = EMount::Foot; }

FSeat FSaddle::Seat(const FFighter& F) const
{
	FSeat S; S.bShield = F.Hero.Kind != EHeroKind::Bow; S.Look = Wrap(F.LookYaw - Horse.Yaw); S.Tilt = F.LookPitch; S.Hurt = F.Hurt * .5f; S.bLeft = bLeft;
	S.Mount = State == EMount::Reach ? 0.f : State == EMount::Up || State == EMount::Off ? T : 1.f; if (S.Mount < 1.f) { S.Look = 0; return S; }
	if (F.Hero.Kind == EHeroKind::Bow) { S.Arms = EArms::Draw; S.At = F.Draw; S.Weight = Ease(Aiming); }
	else if (Strike > 0.f) { S.Arms = F.Hero.Kind == EHeroKind::Spear ? EArms::Couch : EArms::Strike; S.At = Strike; S.Weight = Ease(std::min(1.f, std::min(Strike, 1.f - Strike) * 9.f)); if (bCouched) S.Weight = 1.f; }
	else if (F.Guard > .02f) { S.Arms = EArms::Guard; S.Weight = Ease(F.Guard); }
	else { S.Arms = bCouched ? EArms::Couch : EArms::Carry; S.Weight = Ease(Aiming); }
	return S;
}

void FSaddle::ToFoot(FBattle& B, FFighter& F, bool bDead)
{
	if (bTaken) { B.OnPlayerHit = OnFoot; OnFoot = nullptr; bTaken = false; }
	State = EMount::Foot; T = 0; Strike = Aiming = Urge = 0; bCouched = bLeave = false; F.Attack = F.Draw = F.Guard = F.Phase = F.Amp = 0; WasAttack = 0; if (!bDead) { F.Pos.Y = HeightAt(F.Pos.X, F.Pos.Z); B.PlacePlayer(F.Pos.X, F.Pos.Z, F.Hero.Side); }
}

// A blow that reaches someone in the saddle lands on the horse as often as on the rider.
EBlow FSaddle::Struck(FFighter& F, float Damage, float DirX, float DirZ)
{
	if (F.Dead > 0.f || State == EMount::Thrown) return EBlow::Evaded;
	const bool bAimed = DirX != 0.f || DirZ != 0.f; if (bAimed) F.HitFrom = std::atan2(-DirX, -DirZ);
	if (!bAimed || Rand.Next() < .42f)
	{
		Horse.Health -= Damage * .24f; bHurtHorse = true; F.Shake = std::max(F.Shake, .1f + Damage * .5f); if (Horse.Free() && Damage > .3f && Horse.Speed < 6.f) Horse.Start(EHorseMove::Hit); if (bAimed) return EBlow::Landed;
	}
	EBlow Result = EBlow::Landed; const float Facing = -(DirX * std::sin(F.LookYaw) + DirZ * std::cos(F.LookYaw));
	if (bAimed && F.Guard > .5f && Facing > .1f && F.Stamina > .05f && F.Hero.Kind != EHeroKind::Bow) { F.Stamina = std::max(0.f, F.Stamina - .08f); Damage *= F.Hero.Kind == EHeroKind::Blade ? .08f : .35f; bGuarded = true; Result = EBlow::Blocked; F.Shake = std::max(F.Shake, .12f); F.GuardRecoil = 1.f; }
	F.Health -= Damage * 82.f; F.SinceHit = 0; F.Hurt = std::min(1.f, F.Hurt + Damage * 4.f); F.Shake = std::max(F.Shake, Damage * 2.f); return Result;      // the height is worth something
}

void FSaddle::Step(FBattle& B, FFighter& F, FCavalry& C, FDragon& Foe, const FHeroInput& In, const FSaddleAsk& Ask, float Dt)
{
	bWhistled = bThrown = bKilled = false; Call = std::max(0.f, Call - Dt);
	if (State == EMount::Foot)
	{
		bHurtHorse = false; F.Update(Dt, In, Foe);
		if (WasDead > 0.f && F.Dead == 0.f && (!bHorse || Horse.IsDown() || std::hypot(Horse.X - F.Pos.X, Horse.Z - F.Pos.Z) > 40.f)) { const int Keep = Coat; const uint32_t Next = uint32_t(1 + Rand.Next() * 1e6f); Muster(F, Next); Coat = Keep; }      // a fresh horse with the fresh fighter
		WasDead = F.Dead;
		// Keep a fighter on foot outside the solid body and neck of nearby mounts.
		// Slide along the flank and leave the stirrup within reach.
		if (!F.IsDown() && !B.Story && !B.Climbing(B.Player) && Dt > 0.f)
		{
			bool Moved = false;
			auto Separate = [&](const FHorse& H)
			{
				const float X = F.Pos.X - H.X, Z = F.Pos.Z - H.Z;
				if (X*X + Z*Z > 6.25f || std::abs(F.Pos.Y - H.Y) > 1.6f || H.IsDown()) return;
				const float S = std::sin(H.Yaw), C = std::cos(H.Yaw);
				const float Along = std::clamp(X*S + Z*C, -.78f, 1.25f);
				float NX = X - Along*S, NZ = Z - Along*C;
				const float D = std::hypot(NX,NZ);
				if (D >= .93f) return;
				if (D < .001f) { NX = C; NZ = -S; }
				else { NX /= D; NZ /= D; }
				const float Push = std::min(11.f, (.93f - D)/Dt);
				float VX = NX*Push, VZ = NZ*Push;
				MoveOnGround(F.Pos.X,F.Pos.Y,F.Pos.Z,VX,VZ,Dt,.4f,HalfW-90.f,MinZWorld+12.f,MaxZWorld-8.f,B.Open());
				Moved = true;
			};
			if (bHorse) Separate(Horse);
			for (const FRider& R : C.Riders) if (!R.bAway) Separate(R.Horse);
			if (Moved)
			{
				B.PlacePlayer(F.Pos.X, F.Pos.Z, F.Hero.Side);
				B.Presence(F.Pos.X, F.Pos.Z, 1.f - F.Health / F.Hero.Health, true);
			}
		}
		// the same blow that strikes the men on foot can reach a rider
		if (F.Hero.Kind != EHeroKind::Bow && WasAttack < .48f && F.Attack >= .48f)
		{
			const FHits H = C.Arc(F.Pos.X, F.Pos.Z, F.LookYaw, std::min(F.Hero.Range, F.Hero.Kind == EHeroKind::Blade ? 1.95f : 3.02f), F.Hero.ArcHalf, F.Hero.Damage, F.Hero.Side);
			if (H.Struck) { F.bLanded = true; F.LastHits.Struck += H.Struck; F.LastHits.Killed += H.Killed; B.PlayerKills += H.Killed; F.Shake = std::max(F.Shake, .15f); }
		}
		WasAttack = F.Attack;
		Offer = -1; Loose = -1;
		if (!F.IsDown() && F.Attack == 0.f && F.Dodging() <= 0.f)
		{
			float Best = Reach; const auto Try = [&](const FHorse& H, int What, int Which) { if (H.IsDown() || std::fabs(H.Speed) > 3.f || !H.Free()) return; const FVec P = StandBy(H); const float D = std::min(std::hypot(P.X - F.Pos.X, P.Z - F.Pos.Z), std::hypot(H.X - F.Pos.X, H.Z - F.Pos.Z)); if (D < Best) { Best = D; Offer = What; Loose = Which; } };
			if (bHorse) Try(Horse, 0, -1);
			for (int I = 0; I < int(C.Riders.size()); ++I) if (C.Riders[I].Gone > 0.f && !C.Riders[I].bAway) Try(C.Riders[I].Horse, 1, I);
		}
		if (Ask.bMount && Offer >= 0)
		{
			if (Offer == 1)
			{      // the loose one becomes the player's, and the one left behind goes loose in its place
				FRider& R = C.Riders[Loose]; std::swap(R.Horse, Horse); std::swap(R.Coat, Coat); if (!bHorse) R.bAway = true; bHorse = true; R.Gone = std::max(R.Gone, 20.f); Horse.Health = std::max(Horse.Health, .6f);
			}
			State = EMount::Reach; T = 0; FromX = F.Pos.X; FromZ = F.Pos.Z; Call = 0; Offer = -1; Horse.Speed = 0; F.Guard = F.Draw = 0;
			OnFoot = B.OnPlayerHit; bTaken = true; FFighter* Who = &F; B.OnPlayerHit = [this, Who](float Damage, float DirX, float DirZ) { return Struck(*Who, Damage, DirX, DirZ); };
			return;
		}
		if (Ask.bWhistle && !F.IsDown())
		{
			bWhistled = true; Call = 14.f;
			if (!bHorse || Horse.IsDown() || std::hypot(Horse.X - F.Pos.X, Horse.Z - F.Pos.Z) > 130.f)
			{      // too far to hear, or dead: one is sent up from behind
				const float A = F.LookYaw + Pi + .5f * (Rand.Next() - .5f); float X = std::clamp(F.Pos.X + std::sin(A) * 42.f, -HalfW + 20.f, HalfW - 20.f), Z = std::clamp(F.Pos.Z + std::cos(A) * 42.f, MinZWorld + 20.f, MaxZWorld - 20.f);
				if (HeightAt(X, Z) < B.Tide - .8f || !B.Reachable(X, Z, F.Pos.X, F.Pos.Z)) { X = F.Pos.X + std::sin(A) * 9.f; Z = F.Pos.Z + std::cos(A) * 9.f; }
				PierPush(X, Z, .8f); Horse.Place(X, Z, A - Pi); bHorse = true;
			}
		}
		if (bHorse)
		{      // it waits, or comes when it is called
			FHorseAsk H; const float DX = F.Pos.X - Horse.X, DZ = F.Pos.Z - Horse.Z, D = std::hypot(DX, DZ); if (Call > 0.f && D > 2.3f) { const float Hard = D > 14.f ? 1.f : D > 7.f ? .7f : .38f; H.WayX = DX / D * Hard; H.WayZ = DZ / D * Hard; H.bUrge = D > 30.f; } else if (Call > 0.f) Call = 0;
			Horse.Step(H, Dt, B.Open());
		}
		return;
	}
	Offer = -1; F.bBlocked = bGuarded; bGuarded = false; F.bLanded = F.bLoosed = false; F.Shake = std::max(0.f, F.Shake - Dt * 1.6f); F.Hurt = std::max(0.f, F.Hurt - Dt * 1.3f); F.GuardRecoil *= std::exp(-12.f * Dt); F.SinceHit += Dt;
	if (F.SinceHit > 6.f) F.Health = std::min(F.Hero.Health, F.Health + Dt * 7.f);
	F.Stamina = std::clamp(F.Stamina + Dt * (F.Guard > .5f ? .05f : .24f), 0.f, 1.f); F.LookPitch = std::clamp(F.LookPitch + In.LookPitch, -1.2f, .75f); F.LookYaw = Wrap(F.LookYaw + In.LookYaw); F.Phase = 0; F.Amp = 0;
	if (F.Health <= 0.f)
	{      // out of the saddle for good; the horse goes on without its rider
		F.Health = 0; F.Dead = .001f; F.Wait = 5.f; ++F.Falls; B.Presence(F.Pos.X, F.Pos.Z, 1.f, false); B.RemovePlayer(); B.Drain(F.Hero.Side, 2.5f); bKilled = true; const FVec P = Stirrup(); F.Pos = P; F.Yaw = Horse.Yaw; ToFoot(B, F, true); WasDead = F.Dead; return;
	}
	if (Horse.Health <= 0.f && !Horse.IsDown())
	{
		Horse.Health = 0; Fly = std::max(1.5f, Horse.Speed * .75f); Horse.Start(Horse.Speed > 4.5f ? EHorseMove::Fall : EHorseMove::Death); State = EMount::Thrown; T = 0; bThrown = true; F.Health = std::max(1.f, F.Health - (Fly > 4.f ? 24.f : 10.f)); F.Hurt = 1; F.Shake = 1; F.SinceHit = 0; F.Attack = F.Draw = F.Guard = 0; Strike = Aiming = 0; bCouched = false;
	}
	switch (State)
	{
	case EMount::Reach:
	{
		T = std::min(1.f, T + Dt / ReachFor); const FVec P = Stirrup(); const float K = Ease(T); F.Pos.X = FromX + (P.X - FromX) * K; F.Pos.Z = FromZ + (P.Z - FromZ) * K; F.Yaw = Wrap(F.Yaw + Wrap(Horse.Yaw - F.Yaw) * K); F.Amp = .5f * (1 - K); F.Phase = T * 3.f; Horse.Step({}, Dt, B.Open()); if (T >= 1.f) { State = EMount::Up; T = 0; } break;
	}
	case EMount::Up: case EMount::Off:
	{
		const float Was = T; T = State == EMount::Up ? std::min(1.f, T + Dt / UpFor) : std::max(0.f, T - Dt / OffFor); Horse.Step({}, Dt, B.Open()); F.LookYaw = Wrap(F.LookYaw + Horse.Spin * Dt);
		// while the leg swings over, the view comes round to the horse's heading unless the player turns it away
		if (State == EMount::Up) { if (std::fabs(In.LookYaw) < .002f) F.LookYaw = Wrap(F.LookYaw + Wrap(Horse.Yaw - F.LookYaw) * (1 - std::exp(-3.2f * Dt))); if (T >= 1.f) { State = EMount::Riding; Rest = .2f; Back = 0; } }
		else if (Was > 0.f && T <= 0.f) { const FVec P = Stirrup(); F.Pos = P; F.Yaw = Horse.Yaw; ToFoot(B, F, false); return; }
		break;
	}
	case EMount::Riding: Ride(B, F, C, Foe, In, Ask, Dt); break;
	case EMount::Thrown:
	{      // thrown clear over the shoulder, then up on one knee
		T = std::min(1.f, T + Dt / ThrownFor); Horse.Step({}, Dt, B.Open()); Fly = Near0(Fly, 0.f, 7.f * Dt); float X = F.Pos.X, Y = F.Pos.Y, Z = F.Pos.Z, VX = std::sin(Horse.Yaw + .5f) * Fly, VZ = std::cos(Horse.Yaw + .5f) * Fly; MoveOnGround(X, Y, Z, VX, VZ, Dt, .4f, HalfW - 90.f, MinZWorld + 12.f, MaxZWorld - 8.f, B.Open()); F.Pos = {X, HeightAt(X, Z), Z}; B.PlacePlayer(X, Z, F.Hero.Side); if (T >= 1.f) { F.Yaw = F.LookYaw; ToFoot(B, F, false); } return;
	}
	default: break;
	}
	if (State == EMount::Up || State == EMount::Riding || State == EMount::Off) F.Pos = {Horse.X, Horse.Y, Horse.Z};
	B.PlacePlayer(F.Pos.X, F.Pos.Z, F.Hero.Side); B.Presence(F.Pos.X, F.Pos.Z, 1.f - F.Health / F.Hero.Health, true); B.Yaw[B.Player] = F.LookYaw; B.VX[B.Player] = Horse.VX(); B.VZ[B.Player] = Horse.VZ(); B.Ready[B.Player] = F.Guard;
}

void FSaddle::Ride(FBattle& B, FFighter& F, FCavalry& C, FDragon& Foe, const FHeroInput& In, const FSaddleAsk& Ask, float Dt)
{
	FHorseAsk Way; const float Push = std::min(1.f, std::hypot(In.Forward, In.Right)), Off = Wrap(F.LookYaw - Horse.Yaw); const bool bArmed = In.bAttack || In.bGuard || Strike > 0.f;
	// each press urges the horse on, holding the key keeps it going, and it settles back by itself
	Held = In.bRun ? Held + Dt : 0.f; if (In.bRun && (!bRan || Held > .4f)) { bLeave = false; Urge = std::min(1.f, Urge + (bRan ? .32f : .42f)); Held = 0; } bRan = In.bRun; Urge = std::max(0.f, Urge - Dt * (Push > .2f ? .11f : .5f));
	const bool bPull = In.Forward < -.45f && std::fabs(In.Right) < .55f, bBrake = Ask.bBrake || bPull || bLeave;
	if (bBrake)
	{
		Way.bBrake = true; Urge = 0; if (Horse.Speed < .4f && bPull && !bLeave) { Back += Dt; if (Back > .35f) { Way.WayX = -std::sin(Horse.Yaw); Way.WayZ = -std::cos(Horse.Yaw); } } else Back = 0;
		if (Ask.bBrake && !bBraked && Horse.Speed < .8f) Way.bRear = true;
	}
	else
	{
		Back = 0; float To = Horse.Yaw, Hard = 0;
		if (Ask.bAhead || bArmed)
		{      // reins: ahead is where the horse looks
			const float Turn = -std::clamp(In.Right, -1.f, 1.f); To = Horse.Yaw + Turn * (Horse.Speed > 1.f ? .95f : 1.35f); Hard = In.Forward > .15f ? Push : std::fabs(Turn) > .15f ? (Horse.Speed > 1.f ? .42f : .15f) : 0.f;
		}
		else if (Push > .12f) { const float S = std::sin(F.LookYaw), K = std::cos(F.LookYaw); To = std::atan2(S * In.Forward - K * In.Right, K * In.Forward + S * In.Right); Hard = Push; }
		if (Hard > .2f) Hard = Hard < .6f ? .36f : Urge > .12f ? 1.f : .7f;
		Way.WayX = std::sin(To) * Hard; Way.WayZ = std::cos(To) * Hard; Way.bUrge = Hard >= 1.f && Urge > .5f;
	}
	bBraked = Ask.bBrake; Way.bJump = In.bDodge;
	Horse.Step(Way, Dt, B.Open()); Horse.Health = std::min(1.f, Horse.Health + .006f * Dt);
	// from the saddle the view is carried round with the horse; the player looks about from there
	if (Ask.bAhead) F.LookYaw = Wrap(F.LookYaw + Horse.Spin * Dt);
	(void)Off; F.Yaw = Horse.Yaw; const float Wade = B.Tide - Horse.Y; if (Wade > 2.1f) F.Health -= Dt * 15.f;

	// what the hooves meet
	Hooves -= Dt; const float S = std::sin(Horse.Yaw), K = std::cos(Horse.Yaw); int Foes = 0, Points = 0;
	if (Horse.Speed > 3.f && !Horse.IsDown()) B.Near(Horse.X + S * .9f, Horse.Z + K * .9f, 3.f, [&](int I, float)
	{
		if (I == B.Player || B.Side[I] == F.Hero.Side || B.Act[I] == EAct::Down) return;
		++Foes; if (B.Arm[I] == Spear && !B.Busy(I) && std::cos(Wrap(B.Yaw[I] - Horse.Yaw - Pi)) > .75f && (B.X[I] - Horse.X) * S + (B.Z[I] - Horse.Z) * K > 0.f) ++Points;
	});
	if (Points >= 3 && Horse.Speed > 4.f && Horse.Free()) { Horse.Health -= .05f * Points * Horse.Speed / 12.f; bHurtHorse = true; Horse.Start(EHorseMove::Rear); Horse.Speed *= .3f; Urge = 0; F.Shake = std::max(F.Shake, .4f); }
	else if (Foes && Hooves <= 0.f && Horse.Up <= .05f)
	{
		const FHits H = B.Arc(Horse.X, Horse.Z, Horse.Yaw, 1.75f, .95f, .10f + Horse.Speed * .055f, F.Hero.Side, Horse.Speed * .55f); Hooves = .30f;
		if (H.Struck) { Horse.Speed = std::max(2.5f, Horse.Speed * (1.f - .05f * H.Struck)); F.Shake = std::max(F.Shake, .12f + .02f * Horse.Speed); F.LastHits = H; F.bLanded = true; }
	}
	Fight(B, F, C, Foe, In, Dt);
	if (Ask.bMount && Horse.Up <= 0.f) bLeave = true;
	if (bLeave && std::fabs(Horse.Speed) < 1.2f && Horse.Free()) { State = EMount::Off; T = 1; bLeave = false; Strike = Aiming = Horse.Speed = 0; bCouched = false; F.Guard = F.Draw = 0; }
}

void FSaddle::Fight(FBattle& B, FFighter& F, FCavalry& C, FDragon& Foe, const FHeroInput& In, float Dt)
{
	const FHero& H = F.Hero; const float Look = F.LookYaw, S = std::sin(Look), K = std::cos(Look), Off = Wrap(Look - Horse.Yaw); Rest = std::max(0.f, Rest - Dt); const bool bCan = Horse.Free() || Horse.Move == EHorseMove::Jump;
	if (H.Kind == EHeroKind::Bow)
	{
		const bool bDraw = In.bAttack && Rest <= 0.f && bCan; Aiming = Near0(Aiming, bDraw || In.bGuard || F.Draw > 0.f || Rest > 0.f ? 1.f : 0.f, 4.f * Dt); F.Guard = Near0(F.Guard, bDraw ? 1.f : 0.f, 6.f * Dt); F.HoldBow(In, Dt);
		if (bDraw) { F.Draw = std::min(1.f, F.Draw + Dt / (H.Swing * 1.1f)); return; } if (F.Draw <= 0.f) return;
		const float P = F.Draw; F.Draw = 0; if (P < .25f) return; Rest = .3f; F.bLoosed = true; const FVec D = Heading(Look, F.LookPitch), From{Horse.X + S * .8f, Horse.Y + 2.45f, Horse.Z + K * .8f}; const float Fast = 34.f + P * 56.f; float R = 120.f; for (float Q = 6.f; Q < 220.f; Q += 3.f) if (From.Y + D.Y * Q < HeightAt(From.X + D.X * Q, From.Z + D.Z * Q) + .6f) { R = Q; break; }
		F.LooseBow(From, {D.X * Fast, D.Y * Fast + Gravity * R / Fast * .5f, D.Z * Fast}, D, P, Foe); return;
	}
	const bool bLance = H.Kind == EHeroKind::Spear; bCouched = bLance && (Strike > 0.f || (Horse.Speed > 5.f && std::fabs(Off) < 1.f && !In.bGuard)); const bool bReady = bCouched || In.bGuard || Strike > 0.f || Rest > 0.f || Horse.Speed < 9.f;
	Aiming = Near0(Aiming, bReady ? 1.f : .35f, 3.f * Dt); F.Guard = Near0(F.Guard, In.bGuard && Strike <= 0.f ? 1.f : 0.f, 9.f * Dt);
	if (Strike <= 0.f)
	{
		if (!In.bAttack || Rest > 0.f || F.Stamina < .06f || !bCan) return;
		// to the side the player looks to. Straight ahead, to the side where somebody stands.
		bLeft = Off > 0.f; if (std::fabs(Off) < .30f) { const int I = B.NearestFoe(Horse.X + std::sin(Horse.Yaw) * 1.8f, Horse.Z + std::cos(Horse.Yaw) * 1.8f, H.Side, 4.f); bLeft = I >= 0 && Wrap(std::atan2(B.X[I] - Horse.X, B.Z[I] - Horse.Z) - Horse.Yaw) > 0.f; }
		Strike = .001f; F.Stamina -= .05f; return;
	}
	const float Was = Strike; Strike += Dt / (bLance ? .62f : StrikeFor);
	if (Was < .45f && Strike >= .45f)
	{
		const float Fast = std::max(0.f, Horse.Speed), To = Horse.Yaw + (bLance ? std::clamp(Off, -1.3f, 1.1f) : std::fabs(Off) < .30f ? (bLeft ? .75f : -.75f) : std::clamp(Off, -2.5f, 2.5f)), Far = bLance ? 3.9f : 2.95f, Damage = H.Damage * (1.f + (bLance ? .11f : .06f) * Fast), Arc = bLance ? .50f : .85f;
		F.LastHits = B.Arc(Horse.X, Horse.Z, To, Far, Arc, Damage, H.Side, 3.f + .28f * Fast); const FHits R = C.Arc(Horse.X, Horse.Z, To, Far, Arc, Damage * .8f, H.Side); F.LastHits.Struck += R.Struck; F.LastHits.Killed += R.Killed; B.PlayerKills += R.Killed;
		if (F.LastHits.Struck) { F.bLanded = true; F.Shake = std::max(F.Shake, .16f + .012f * Fast); } const FVec Up = Foe.Pos - F.Pos; if (std::hypot(Up.X, Up.Z) < 9.f && Up.Y < 8.f) Foe.Harm(8.f);
	}
	if (Strike >= 1.f) { Strike = 0; Rest = .12f; }
}
}
