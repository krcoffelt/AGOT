#include "StrandClaws.h"

namespace Strand
{
FClawTuning ClawTuning;
namespace
{
float Wrap(float A) { return std::atan2(std::sin(A), std::cos(A)); }
float Sat(float V) { return std::clamp(V, 0.f, 1.f); }
float Near(float Rate, float Dt) { return 1.f - std::exp(-Rate * Dt); }
void Ease(float& V, float Goal, float Rate, float Dt) { V += (Goal - V) * Near(Rate, Dt); }
void Slide(float& V, float Goal, float Most) { V += std::clamp(Goal - V, -Most, Most); }
constexpr float CoilFor = 0.28f, StrikeFor = 0.17f, RecoverFor = 0.45f;      // the three parts of a lunge on the ground, in seconds for a dragon of 20 m
}

void FClaws::Bind(FDragon* InDragon, const FBeastRig* Rig, float InLength)
{
	Dragon = InDragon; Length = InLength; Body.Reset(Rig, InLength); Stance = EStance::Air; Notes.clear(); Fold = GroundAmount = BiteWait = GroundSpeed = Clock = Hold = RollSpin = Whirl = LeapUp = Crouch = Bump = Stay = Stagger = 0.f; bAimed = bStoop = bWantUp = bLed = bOut = false; BiteClock = -1.f; Prey = Holder = nullptr; Knock = {}; bSnapped = bGoing = bByPlayer = false; Idea = 6.f + 5.f * Rand.Next();
}
FBeastWorld FieldOf(FBattle& B)
{
	FBeastWorld W; FBattle* const Battle = &B;
	W.Ground = [](float X, float Z) { return HeightAt(X, Z); };
	W.Water = [Battle](float, float) { return Battle->Tide; };
	W.Block = [Battle](float& X, float& Z, float Radius) { bool bHit = false; for (int Pass = 0; Pass < 3; ++Pass) { const bool bStone = PierPush(X, Z, Radius), bWall = Town::Push(X, Z, Radius, Battle->Open()); if (!bStone && !bWall) break; bHit = true; } return bHit; };
	W.Roof = [](float X, float Z) { return Town::RoofAt(X, Z); };
	W.Strike = [Battle](float X, float Z, float Facing, float Range, float HalfAngle, float Damage, float Push, bool bByPlayer, int Side) { return Battle->Maul(X, Z, Facing, Range, HalfAngle, Damage, Side, Push, bByPlayer); };
	W.Press = [Battle](float X, float Z, float Radius, int Side) { int N = 0; Battle->Near(X, Z, Radius, [&](int K, float) { N += Battle->Side[size_t(K)] != Side && Battle->Act[size_t(K)] != EAct::Down; }); return N; };
	W.Man = [Battle](const FVec& Spot, float Radius, int Side, FVec& At) { float Best = Radius * Radius; bool bFound = false; Battle->Near(Spot.X, Spot.Z, Radius, [&](int K, float Far) { const size_t I = size_t(K); if (Battle->Side[I] == Side || Battle->Dead[I] > 0.f || Far >= Best) return; Best = Far; bFound = true; At = {Battle->X[I], Battle->Y[I] + 1.1f, Battle->Z[I]}; }); return bFound; };
	return W;
}

// ---------------------------------------------------------------- choosing where to come down
bool FClaws::Fits(const FBeastWorld& World, float X, float Z) const
{
	if (!World.Ground) return false; const float R = Length * 0.24f, G = World.Ground(X, Z); if (World.Water && World.Water(X, Z) - G > ClawTuning.WadeMost * Length) return false;
	for (int I = 0; I < 8; ++I) { const float A = I * 0.7853982f, Px = X + std::sin(A) * R, Pz = Z + std::cos(A) * R; if (std::fabs(World.Ground(Px, Pz) - G) > R * ClawTuning.SteepMost) return false; if (World.Block) { float Qx = Px, Qz = Pz; if (World.Block(Qx, Qz, Length * 0.10f)) return false; } if (World.Roof) for (const float Out : {0.5f, 1.f, 1.4f}) if (World.Roof(X + std::sin(A) * R * Out, Z + std::cos(A) * R * Out) > G + 1.f) return false; }
	if (World.Block) { float Qx = X, Qz = Z; if (World.Block(Qx, Qz, Length * 0.16f)) return false; } return true;
}
bool FClaws::CanLand(const FBeastWorld& World, FVec& Out) const
{
	if (!World.Ground) return false; const FDragon& D = *Dragon; const float Up = D.Pos.Y - World.Ground(D.Pos.X, D.Pos.Z); if (Up > ClawTuning.LandFrom) return false;
	const float Ahead = std::max(Length * 0.8f, Up * 1.1f + D.Speed * 0.7f), S = std::sin(D.Yaw), C = std::cos(D.Yaw); float Best = 1e9f;
	for (int Ring = 0; Ring < 6; ++Ring) for (int I = 0; I < (Ring ? 12 : 1); ++I)
	{      // the nearest room to where it would come down by itself
		const float A = I * 0.5235988f, R = Ring * Length * 0.55f, X = D.Pos.X + S * Ahead + std::sin(A) * R, Z = D.Pos.Z + C * Ahead + std::cos(A) * R, Front = (X - D.Pos.X) * S + (Z - D.Pos.Z) * C, Cost = R - Front * 0.1f; if (Front < Length * 0.3f || Cost >= Best || !Fits(World, X, Z)) continue; Best = Cost; Out = {X, World.Ground(X, Z), Z};
	}
	return Best < 1e8f;
}

// ---------------------------------------------------------------- one frame
void FClaws::Step(float Dt, const FClawInput& In, const FBeastWorld& World, const std::vector<FClaws*>& Everyone, const std::function<void(const FClawInput&)>& Fly, const std::function<void(bool)>& Breathe)
{
	FDragon& D = *Dragon; Notes.clear(); if (D.Blow.Length() > 0.f || D.BlowSpin != 0.f) { Thrown(D.Blow, D.BlowSpin); Note(EClawEvent::Pierced, D.Pos, 1.f); D.Blow = {}; D.BlowSpin = 0.f; }
	Clock += Dt; BiteWait = std::max(0.f, BiteWait - Dt); Stagger = std::max(0.f, Stagger - Dt); bByPlayer = In.bPlayer; Seen = In; Others = Everyone; const float Ride = Body.Rig->Stand * Body.Size;
	if (D.Down > 0.f) { if (Stance == EStance::Ground) { Stance = EStance::Leap; Clock = 0.f; } if (Stance == EStance::Holding) LetGo(true); BiteClock = -1.f; }
	switch (Stance)
	{
	case EStance::Air:
	{
		if (In.bLand && D.Down <= 0.f) { FVec Where; if (CanLand(World, Where)) { Spot = Where; Stance = EStance::Landing; Clock = 0.f; BiteClock = -1.f; Land(Dt, In, World, Breathe); break; } Note(EClawEvent::NoRoom, D.Pos, 0.f); }
		if (In.bBite && BiteWait <= 0.f && BiteClock < 0.f && D.Down <= 0.f && Stagger <= 0.f) StartBite(Everyone, World);
		FClawInput Out = In; if (Stagger > 0.f) { Out.bOwn = true; Out.WantYaw = D.Yaw + D.YawRate * 0.3f; Out.WantPitch = -0.15f; Out.Throttle = 0.4f; Out.bFire = false; }
		else if (BiteClock >= 0.f && Prey) { const FVec To = Prey->Dragon->Pos + (Prey->Dragon->Vel - D.Vel) * 0.25f - D.Pos; Out.bOwn = true; Out.WantYaw = std::atan2(To.X, To.Z); Out.WantPitch = std::atan2(To.Y, std::hypot(To.X, To.Z)); Out.Throttle = std::max(Out.Throttle, 1.35f); }
		else if (BiteClock >= 0.f && bStoop && !bSnapped)
		{      // down at a man: low enough for the neck to reach him, wings held up out of the way
			const FVec To = BiteAt - D.Pos; const float Far = std::hypot(To.X, To.Z), Hang = Body.Rig->Stand * Body.Size + 0.6f; Out.bOwn = true; Out.WantYaw = std::atan2(To.X, To.Z); Out.WantPitch = std::clamp(1.3f * std::atan2(To.Y + Hang, std::max(5.f, Far - Length * 0.75f)), -0.9f, 0.3f); Out.Throttle = 0.2f; Ease(D.Speed, 27.f, 1.1f, Dt); Out.bFire = false;
		}
		Slide(D.Stoop, BiteClock >= 0.f && bStoop && !bSnapped ? 1.f : 0.f, Dt * (bStoop && !bSnapped ? 2.5f : 0.9f));
		Fly(Out); if (BiteClock >= 0.f) Bite(Dt, In, World, true); if (Stance != EStance::Air) break;
		D.Pos = D.Pos + Knock * Dt; if (Knock.Length() > 0.1f) D.Vel = D.Vel + Knock; D.Roll += RollSpin * Dt; Knock = Knock * std::exp(-1.7f * Dt); RollSpin *= std::exp(-2.2f * Dt); if (World.Ground) D.Pos.Y = std::max(D.Pos.Y, World.Ground(D.Pos.X, D.Pos.Z) + Ride * 1.05f); break;
	}
	case EStance::Landing: Land(Dt, In, World, Breathe); break;
	case EStance::Ground: Tread(Dt, In, World, Everyone, Breathe); break;
	case EStance::Leap: Leap(Dt, World); break;
	case EStance::Holding: Tumble(Dt, World); break;
	case EStance::Held: if (!Holder || Holder->Prey != this || Holder->Stance != EStance::Holding) { Stance = EStance::Air; Holder = nullptr; } break;      // the one that holds it moves it
	}
	if (Stance != EStance::Air) D.Stoop = 0.f;
	if (Stance != EStance::Air) { D.Flap = std::fmod(D.Flap + Dt * (Stance == EStance::Ground ? 0.5f : 7.f), 6.2831853f); Ease(D.FlapAmount, Stance == EStance::Ground ? 0.26f : 1.35f, 5.f, Dt); }
	if (Stance == EStance::Holding || Stance == EStance::Held || Stance == EStance::Leap) { Breathe(false); }
	// what the body is doing follows from the stance
	D.bGrounded = Stance == EStance::Ground || (Stance == EStance::Leap && LeapUp <= 0.f); const bool bDown = Stance == EStance::Ground || (Stance == EStance::Leap && LeapUp <= 0.f); Slide(GroundAmount, bDown ? 1.f : 0.f, Dt * (bDown ? 5.f : 4.f));
	// Set the weight on the hind legs before folding. Open during the whole
	// crouch, giving larger dragons longer to sweep the wings clear.
	const bool Folding=Stance==EStance::Ground && Clock>.35f;
	const float TargetFold=Body.Rig->bWingWalk ? 1.f : BiteClock>=0.f ? .62f : GroundSpeed>Length*.4f ? .85f : 1.f;
	const float Scale=std::sqrt(Length/20.f);
	Slide(Fold,Folding ? TargetFold : 0.f,Dt*(Folding ? 1.32f : 2.9f)/Scale);
}

void FClaws::Land(float Dt, const FClawInput& In, const FBeastWorld& World, const std::function<void(bool)>& Breathe)
{
	FDragon& D = *Dragon; const float Ride = Body.Rig->Stand * Body.Size; if (Clock > 16.f || (In.bLand && Clock > 0.4f) || D.Down > 0.f) { Stance = EStance::Air; D.Speed = std::max(16.f, D.Vel.Length()); Breathe(false); return; }
	const float X = Spot.X - D.Pos.X, Z = Spot.Z - D.Pos.Z, Far = std::hypot(X, Z), High = D.Pos.Y - (World.Ground(D.Pos.X, D.Pos.Z) + Ride), Close = Sat(1.f - (Far + std::max(0.f, High)) / (Length * 2.6f)), Brake = 8.f + Length * 0.12f;
	const float Pace = std::clamp(std::sqrt(2.f * Brake * Far), Length * 0.10f, std::max(18.f, D.Speed)), Glide = Far * 0.62f; const FVec Way = Far > 0.05f ? FVec{X / Far, 0, Z / Far} : Heading(D.Yaw, 0.f);
	float Over = 0.f; if (World.Roof) { const float Ready = std::min(Far, Length * 1.1f); for (const float Along : {-0.2f, 0.f, 0.35f, 0.7f, 1.f}) { const float S = Along < 0.f ? Along * Length : Along * Ready; Over = std::max(Over, World.Roof(D.Pos.X + Way.X * S, D.Pos.Z + Way.Z * S) + Ride * 0.8f - D.Pos.Y); } }      // over the houses first, and only then down
	if (Over > 0.f) { const float Wait = std::exp(-2.6f * Dt); D.Vel.X *= Wait; D.Vel.Z *= Wait; }
	const float Sink = Over > 0.f ? std::min(11.f, 3.f + Over * 2.f) : std::clamp((Glide - High) * 1.5f - Pace * 0.62f, -20.f, 6.f), Softest = -(1.6f + std::max(0.f, High) * 1.25f); const float Go = Over > 1.5f ? 0.25f : 1.f; Ease(D.Vel.X, Way.X * Pace * Go, 3.2f, Dt); Ease(D.Vel.Z, Way.Z * Pace * Go, 3.2f, Dt); Ease(D.Vel.Y, std::max(Sink, Softest), 4.f, Dt); D.Pos = D.Pos + D.Vel * Dt; D.Speed = D.Vel.Length();
	const float Turn = Far > Length * 0.35f ? std::clamp(Wrap(std::atan2(X, Z) - D.Yaw) * 2.4f, -1.4f, 1.4f) : 0.f; Ease(D.YawRate, Turn, 4.f, Dt); D.Yaw += D.YawRate * Dt; Ease(D.Pitch, High < Length * 0.12f ? 0.12f : -0.22f + 0.80f * std::sin(Close * 1.5707963f), 3.2f, Dt); Ease(D.Roll, -D.YawRate * 0.7f * (1.f - Close), 4.f, Dt); Breathe(In.bFire);
	if (World.Block) { float Bx = D.Pos.X, Bz = D.Pos.Z; if (High < Length * 0.3f && World.Block(Bx, Bz, Length * 0.16f)) { D.Pos.X = Bx; D.Pos.Z = Bz; } }
	if (D.Pos.Y - (World.Ground(D.Pos.X, D.Pos.Z) + Ride) < Length * 0.012f)
	{
		const float Hard = Sat(-D.Vel.Y / 8.f); Stance = EStance::Ground; Clock = 0.f; bWantUp = false; GroundSpeed = std::min(std::hypot(D.Vel.X, D.Vel.Z), Length * ClawTuning.RunSpeed); BiteClock = -1.f; Knock = {}; RollSpin = 0.f; Body.Jolt({0, -5.f - 5.f * Hard, 0}); const int Kills = World.Strike ? World.Strike(D.Pos.X, D.Pos.Z, D.Yaw, Length * 0.22f, 3.2f, 2.f, 6.f, bByPlayer, D.Side) : 0; Note(EClawEvent::Touchdown, {D.Pos.X, World.Ground(D.Pos.X, D.Pos.Z), D.Pos.Z}, 0.5f + 0.5f * Hard, Kills);
	}
}

// lets the body lie along the ground it stands on
void FClaws::Rest(const FBeastWorld& World, float Dt, float Rate)
{
	FDragon& D = *Dragon; const float A = Length * 0.17f, B = Length * 0.09f, S = std::sin(D.Yaw), C = std::cos(D.Yaw), Front = World.Ground(D.Pos.X + S * A, D.Pos.Z + C * A), Rear = World.Ground(D.Pos.X - S * A, D.Pos.Z - C * A), Left = World.Ground(D.Pos.X + C * B, D.Pos.Z - S * B), Right = World.Ground(D.Pos.X - C * B, D.Pos.Z + S * B);
	Ease(D.Pitch, std::atan2(Front - Rear, 2.f * A) * 0.85f, 5.f, Dt); Ease(D.Roll, std::atan2(Left - Right, 2.f * B) * 0.6f, 5.f, Dt); Ease(D.Pos.Y, (Front + Rear + Left + Right) * 0.25f + Body.Rig->Stand * Body.Size, Rate, Dt);
	D.Pos.Y = std::max(D.Pos.Y, World.Ground(D.Pos.X, D.Pos.Z) + Body.Rig->Stand * Body.Size * 0.7f);      // running up a bank that steepens, the belly clears it
}
void FClaws::Tread(float Dt, const FClawInput& In, const FBeastWorld& World, const std::vector<FClaws*>& Everyone, const std::function<void(bool)>& Breathe)
{
	FDragon& D = *Dragon; const float Slow = std::sqrt(Length / 20.f), Turn = ClawTuning.TurnRate / Slow, Ask = std::min(1.f, std::hypot(In.Forward, In.Right)); bWantUp |= In.bLand; if (bWantUp && Clock > 0.5f) { bWantUp = false; Stance = EStance::Leap; Clock = LeapUp = 0.f; BiteClock = -1.f; return; }
	if (In.bBite && BiteWait <= 0.f && BiteClock < 0.f) StartBite(Everyone, World);
	if (BiteClock >= 0.f && !bSnapped) Follow(World);
	const bool bBiting = BiteClock >= 0.f, bStriking = bBiting && !bSnapped && BiteClock > CoilFor * Slow; const float Way = bBiting && bAimed && !bSnapped ? std::atan2(BiteAt.X - D.Pos.X, BiteAt.Z - D.Pos.Z) : Ask > 0.1f ? In.WantYaw - std::atan2(In.Right, In.Forward) : In.WantYaw, Off = Wrap(Way - D.Yaw), Eager = Ask > 0.1f ? 1.f : bBiting || In.bFire ? Sat((std::fabs(Off) - 0.35f) * 3.f) : Sat((std::fabs(Off) - 1.3f) * 3.f);
	Ease(D.YawRate, std::clamp(Off * 2.4f, -Turn, Turn) * Eager * (bStriking ? 0.2f : 1.f), 5.f, Dt); D.Yaw += D.YawRate * Dt;
	const float Pace = Ask * Length * (In.bRun ? ClawTuning.RunSpeed : ClawTuning.WalkSpeed) * std::max(0.2f, std::cos(Off)) * (1.f - 0.5f * Sat(D.Pitch * 1.4f)); if (bStriking) Ease(GroundSpeed, bAimed ? std::clamp((std::hypot(BiteAt.X - D.Pos.X, BiteAt.Z - D.Pos.Z) - Arm()) / (0.6f * StrikeFor * Slow), 0.f, Length * 0.95f) : Length * 0.95f, 16.f / Slow, Dt); else Ease(GroundSpeed, bBiting && BiteClock < CoilFor * Slow ? Pace * 0.35f : Pace, Pace > GroundSpeed ? 1.8f / Slow : 3.2f / Slow, Dt);
	FVec Go = Heading(D.Yaw, 0.f) * GroundSpeed + FVec{Knock.X, 0, Knock.Z}; Knock = Knock * std::exp(-4.f * Dt); const float Was[2] = {D.Pos.X, D.Pos.Z}; auto Open = [&](float X, float Z)
	{      // not into deep water, not up a cliff and not under a roof
		const FVec H = Heading(D.Yaw, 0.f); const float Fx = X + H.X * Length * 0.2f, Fz = Z + H.Z * Length * 0.2f, G = World.Ground(Fx, Fz); return !(World.Roof && World.Roof(Fx, Fz) > G + 1.f) && !(World.Water && World.Water(Fx, Fz) - G > ClawTuning.WadeMost * Length) && G - World.Ground(X, Z) < Length * 0.2f * (ClawTuning.SteepMost + 0.15f);
	};
	const float Nx = D.Pos.X + Go.X * Dt, Nz = D.Pos.Z + Go.Z * Dt; if (Open(Nx, Nz) || !Open(D.Pos.X, D.Pos.Z)) { D.Pos.X = Nx; D.Pos.Z = Nz; } else GroundSpeed *= std::exp(-8.f * Dt);
	if (World.Block) for (const float Along : {0.20f, -0.16f, 0.f, 0.20f, -0.16f, 0.f}) { const FVec H = Heading(D.Yaw, 0.f) * (Length * Along); const float Px = D.Pos.X + H.X, Pz = D.Pos.Z + H.Z; float X = Px, Z = Pz; if (World.Block(X, Z, Length * (Along == 0.f ? 0.11f : 0.085f))) { D.Pos.X += X - Px; D.Pos.Z += Z - Pz; } }
	for (FClaws* Q : Everyone) if (Q != this && Q->Dragon && Q->Stance == EStance::Ground) { const float A = D.Pos.X - Q->Dragon->Pos.X, B = D.Pos.Z - Q->Dragon->Pos.Z, R = std::max(0.01f, std::hypot(A, B)), Room = 0.24f * (Length + Q->Length) - R; if (Room > 0.f) { const float Mine = Q->Mass() / (Mass() + Q->Mass()) * Room * Near(12.f, Dt) / R; D.Pos.X += A * Mine; D.Pos.Z += B * Mine; } }
	const float Moved = Dt > 0.f ? std::hypot(D.Pos.X - Was[0], D.Pos.Z - Was[1]) / Dt : 0.f; if (Moved < GroundSpeed * 0.5f && !bStriking) Ease(GroundSpeed, Moved, 6.f, Dt); D.Speed = GroundSpeed; const float WasY = D.Pos.Y; Rest(World, Dt, 9.f); D.Vel = Dt > 0.f ? FVec{(D.Pos.X - Was[0]) / Dt, (D.Pos.Y - WasY) / Dt, (D.Pos.Z - Was[1]) / Dt} : FVec{};
	Breathe(In.bFire && !bBiting); if (bBiting) Bite(Dt, In, World, false);
	Bump -= Dt; if (World.Strike && GroundSpeed > Length * 0.3f && Bump <= 0.f) { Bump = 0.16f; const FVec H = Heading(D.Yaw, 0.f) * (Length * 0.18f); World.Strike(D.Pos.X + H.X, D.Pos.Z + H.Z, D.Yaw, Length * 0.15f, 1.4f, 0.35f, 6.f, bByPlayer, D.Side); }      // the running body throws men aside
	if (World.Press) if (const int N = World.Press(D.Pos.X, D.Pos.Z, Length * ClawTuning.PressRadius, D.Side)) D.Harm(std::min(ClawTuning.PressMost, N * ClawTuning.PressHarm) * Dt);
}
void FClaws::Leap(float Dt, const FBeastWorld& World)
{
	FDragon& D = *Dragon; const float Slow = std::sqrt(Length / 20.f), Gather = 0.34f * Slow; Crouch = Clock < Gather ? std::sin(Clock / Gather * 1.5707963f) : 0.f;
	if (Clock < Gather) { GroundSpeed *= std::exp(-1.5f * Dt); const float Y = D.Pos.Y; D.Pos = D.Pos + Heading(D.Yaw, 0.f) * (GroundSpeed * Dt); Rest(World, Dt, 9.f); D.Vel = Heading(D.Yaw, 0.f) * GroundSpeed; D.Vel.Y = (D.Pos.Y - Y) / std::max(Dt, 1e-4f); Ease(D.YawRate, 0.f, 6.f, Dt); return; }
	float Over = 0.f; const FVec To = Heading(D.Yaw, 0.f); if (World.Roof) for (const float Along : {-0.2f, 0.f, 0.35f, 0.7f, 1.1f, 1.5f}) Over = std::max(Over, World.Roof(D.Pos.X + To.X * Length * Along, D.Pos.Z + To.Z * Length * Along) + Body.Rig->Stand * Body.Size - D.Pos.Y);      // houses in the way: straight up between them, and forward only once above
	if (LeapUp <= 0.f) { LeapUp = 0.001f; D.Vel = Heading(D.Yaw, 0.f) * (Over > 0.f ? 1.f : std::max(GroundSpeed, 7.f * Slow)) + FVec{0, 9.5f * Slow, 0}; Note(EClawEvent::Leap, {D.Pos.X, World.Ground(D.Pos.X, D.Pos.Z), D.Pos.Z}, 1.f); Body.Jolt({0, 3.f, 0}); }
	LeapUp += Dt; const FVec H = Heading(D.Yaw, 0.f); const float Beat = 0.5f + 0.5f * std::sin(LeapUp * 9.f / Slow - 1.f); D.Vel = D.Vel + H * ((Over > 0.f ? 0.f : 13.f) * Dt) + FVec{0, (Beat * 15.f - (Over > 0.f ? 1.f : 5.f)) * Dt, 0}; if (Over > 0.f) { D.Vel.X *= std::exp(-3.f * Dt); D.Vel.Z *= std::exp(-3.f * Dt); D.Vel.Y = std::min(D.Vel.Y, 15.f); } D.Pos = D.Pos + D.Vel * Dt; if (World.Block && World.Roof && World.Roof(D.Pos.X, D.Pos.Z) > D.Pos.Y - Body.Rig->Stand * Body.Size * 0.6f) { float X = D.Pos.X, Z = D.Pos.Z; if (World.Block(X, Z, Length * 0.1f)) { D.Pos.X = X; D.Pos.Z = Z; } } Ease(D.Pitch, 0.42f, 4.f / Slow, Dt); Ease(D.Roll, 0.f, 4.f, Dt); D.Pos.Y = std::max(D.Pos.Y, World.Ground(D.Pos.X, D.Pos.Z) + Body.Rig->Stand * Body.Size);
	if (LeapUp > 0.95f * Slow && (Over <= 0.f || LeapUp > 5.f)) { Stance = EStance::Air; Clock = LeapUp = 0.f; D.Speed = std::max(14.f, D.Vel.Length()); D.Pitch = std::clamp(D.Pitch, 0.2f, 0.7f); }
}

// ---------------------------------------------------------------- biting
FVec FClaws::Nearest(const FVec& To, float& Far, int* Which) const
{
	Far = 1e9f; float Least = 1e9f; FVec Best = Dragon->Pos; const FBeastRig& R = *Body.Rig; auto Try = [&](int I, float Thick, bool bNeck = false) { const FVec P = Body.Joint(I); const float L = std::max(0.f, (P - To).Length() - Thick * Length), Cost = L - (bNeck ? ClawTuning.NeckFirst * Length : 0.f); if (Cost < Least) { Least = Cost; Far = L; Best = P; if (Which) *Which = I; } };      // Far is to the skin, not to the bone
	Try(R.Hips, 0.05f); Try(R.Chest, 0.06f); for (const int I : R.Neck) Try(I, 0.03f, true); for (size_t I = 0; I < R.Tail.size() / 2; ++I) Try(R.Tail[I], 0.025f); for (const FBeastRig::FWingBones& W : R.Wings) { Try(W.Arm, 0.025f); Try(W.Fore, 0.015f); } return Best;
}
bool FClaws::Choose(FClaws* Q) const { return Q != this && Q->Dragon && !Q->bOut && Q->Dragon->Side != Dragon->Side && Q->Dragon->Down <= 0.f && Q->Stance != EStance::Held && Q->Stance != EStance::Holding; }
// The bite goes for what the player looks at: first a dragon near the line of sight, then the man nearest to the place the eye rests on.
void FClaws::StartBite(const std::vector<FClaws*>& Everyone, const FBeastWorld& World)
{
	FDragon& D = *Dragon; BiteClock = 0.f; bSnapped = bAimed = bStoop = false; Prey = nullptr; float Best = 1e9f; const bool bAir = Stance == EStance::Air; const FVec Nose = Seen.bPlayer ? Heading(Seen.WantYaw, bAir ? Seen.WantPitch : 0.f) : Heading(bAir ? D.Yaw : Seen.WantYaw, bAir ? D.Pitch : 0.f);
	for (FClaws* Q : Everyone) if (Choose(Q))
	{
		const FVec To = Q->Dragon->Pos - D.Pos; const float L = std::max(0.01f, To.Length()), Along = To.Dot(Nose) / L; float Far; Q->Nearest(Body.Mouth(), Far, nullptr); const float Reach = bAir ? ClawTuning.SeekRange * Length * 0.5f + Q->Length + 12.f - L : Length * 0.45f - Far;
		if (Reach > 0.f && Along > std::cos(ClawTuning.SeekAngle) && L * (3.f - 2.f * Along) < Best) { Best = L * (3.f - 2.f * Along); Prey = Q; }
	}
	if (Prey) { Follow(World); return; } if (!World.Ground) return;
	const float High = D.Pos.Y - World.Ground(D.Pos.X, D.Pos.Z), Most = bAir ? ClawTuning.SwoopRange : ClawTuning.MenReach * Length, Least = bAir ? Length * 0.7f : Length * 0.3f; if (bAir && (High > ClawTuning.SwoopFrom || !Seen.bPlayer)) return;
	FVec Eye = Seen.bAt ? Seen.At - D.Pos : Heading(Seen.WantYaw, 0.f) * (bAir ? High * 1.6f + Length : Length * 0.45f); const float L = std::hypot(Eye.X, Eye.Z); FVec Way = L > 1.f ? FVec{Eye.X / L, 0, Eye.Z / L} : Heading(D.Yaw, 0.f); if (Way.Dot(Heading(D.Yaw, 0.f)) < (bAir ? 0.5f : -0.2f)) return;
	const float Far = std::clamp(L, Least, Most); if (bAir && L > Most * 1.4f) return; FVec At{D.Pos.X + Way.X * Far, 0, D.Pos.Z + Way.Z * Far}, Him; At.Y = World.Ground(At.X, At.Z) + 0.9f;
	const bool bMan = World.Man && World.Man(At, bAir ? 11.f : Length * 0.2f, D.Side, Him); if (bAir && !bMan) return; BiteAt = bMan ? Him : At; bAimed = true; bStoop = bAir;
}
// what is bitten at does not stand still
void FClaws::Follow(const FBeastWorld& World)
{
	if (Prey) { float Far; BiteAt = Prey->Nearest(Body.Mouth(), Far, nullptr); bAimed = true; return; } FVec Him; if (bAimed && World.Man && World.Man(BiteAt, 2.5f, Dragon->Side, Him)) BiteAt = Him;
}
void FClaws::Bite(float Dt, const FClawInput&, const FBeastWorld& World, bool bAir)
{
	FDragon& D = *Dragon; const float Slow = std::sqrt(Length / 20.f); BiteClock += Dt; const FVec Mouth = Body.Mouth(); auto Finish = [&] { BiteClock = -1.f; Prey = nullptr; bAimed = bStoop = false; };
	auto Take = [&](float Harm)
	{      // men are caught only where the jaws are, and only if those are down among them
		const float Low = World.Ground ? World.Ground(Mouth.X, Mouth.Z) : -1e9f, Wide = ClawTuning.MenRadius * Length; FVec Him; const bool bDown = Mouth.Y < Low + 2.f + 0.03f * Length || (World.Man && World.Man(Mouth, Wide, D.Side, Him) && std::fabs(Him.Y - Mouth.Y) < 2.f + 0.03f * Length); return bDown && World.Strike ? World.Strike(Mouth.X, Mouth.Z, D.Yaw, Wide, 3.2f, Harm, 5.f, bByPlayer, D.Side) : 0;
	};
	if (bAir)
	{
		if (Prey && (Prey->Dragon->Down > 0.f || Prey->Stance == EStance::Held)) Prey = nullptr;
		if (bStoop && !bSnapped)
		{
			Follow(World); const FVec To = BiteAt - Mouth; const bool bPast = FVec{BiteAt.X - D.Pos.X, 0, BiteAt.Z - D.Pos.Z}.Dot(Heading(D.Yaw, 0.f)) < Length * 0.12f; if (To.Length() > 1.2f + 0.02f * Length && !bPast && BiteClock < ClawTuning.SwoopFor) return;
			const int Kills = Take(ClawTuning.MenDamage); bSnapped = true; SnapAt = BiteClock; BiteWait = 0.5f; Note(Kills ? EClawEvent::Bite : EClawEvent::Snap, Mouth, Kills ? 0.6f : 0.4f, Kills); if (Kills) Body.Jolt(Heading(D.Yaw, 0.f) * -4.f); return;
		}
		if (Prey && !bSnapped)
		{
			float Far; int Which = Prey->Body.Rig->Chest; const FVec Flesh = Prey->Nearest(Mouth, Far, &Which); GripJoint = Which; const FVec To = Flesh - Mouth; const float Burst = std::min(ClawTuning.SeekSpeed, Far * 3.f); D.Pos = D.Pos + To.Unit() * (Burst * Dt); D.Vel = D.Vel + To.Unit() * Burst;
			if (BiteClock > 0.12f && Far < ClawTuning.JawRadius * Length + 0.4f)
			{
				if (Prey->bLed)
				{      // it cannot be held, only torn in passing
					FClaws& Q = *Prey; const FVec Clash = (D.Vel - Q.Dragon->Vel).Unit(); Q.Dragon->Harm(ClawTuning.BiteAir * std::clamp(Length / Q.Length, ClawTuning.SizeLeast, ClawTuning.SizeMost)); Q.Body.Jolt(Clash * 12.f); Body.Jolt(Clash * -10.f); D.Vel = D.Vel * 0.8f; D.Speed *= 0.8f; bSnapped = true; SnapAt = BiteClock; BiteWait = ClawTuning.BiteRest; Note(EClawEvent::Bite, Flesh, 0.9f); return;
				}
				FClaws& Q = *Prey; FDragon& E = *Q.Dragon; const float Share = Mass() / (Mass() + Q.Mass()), Bigger = std::clamp(Length / Q.Length, ClawTuning.SizeLeast, ClawTuning.SizeMost); bSnapped = true; Stance = EStance::Holding; Q.Stance = EStance::Held; Q.Holder = this; Q.BiteClock = -1.f; Q.Prey = nullptr; Clock = Q.Clock = 0.f; Hold = ClawTuning.HoldFor;
				const FVec Both = (D.Vel * Share + E.Vel * (1.f - Share)) * 0.85f, Clash = D.Vel - E.Vel; const float Force = Sat(Clash.Length() / 45.f); Whirl = (Clash.X * (E.Pos.Z - D.Pos.Z) - Clash.Z * (E.Pos.X - D.Pos.X) > 0.f ? 1.f : -1.f) * (0.8f + 0.9f * Force); Q.Body.Jolt(Clash.Unit() * (10.f + 14.f * Force) * Share); Body.Jolt(Clash.Unit() * (-8.f - 10.f * Force) * (1.f - Share)); Q.RollSpin = Whirl * 1.5f; RollSpin = -Whirl * 0.7f; D.Vel = E.Vel = Both;
				E.Harm(ClawTuning.BiteAir * Bigger); Note(EClawEvent::Bite, Flesh, 0.6f + 0.4f * Force); return;
			}
		}
		if (!bSnapped && BiteClock > (Prey ? ClawTuning.ReachFor : 0.34f) * Slow) { bSnapped = true; BiteWait = ClawTuning.BiteRest * 0.4f; SnapAt = BiteClock; Note(EClawEvent::Snap, Mouth, 0.4f); } if (bSnapped && BiteClock > SnapAt + 0.3f) Finish(); return;
	}
	const bool bThere = bAimed && (BiteAt - Mouth).Length() < 0.8f + 0.02f * Length;      // the jaws shut when they are there, or when they have reached long enough
	if (!bSnapped && BiteClock >= (CoilFor + (bThere ? 0.5f : bAimed ? 2.4f : 1.f) * StrikeFor) * Slow)
	{
		bSnapped = true; SnapAt = BiteClock; BiteWait = 0.35f; const FVec H = Heading(D.Yaw, 0.f); const int Kills = Take(ClawTuning.MenDamage); bool bHit = false;
		for (FClaws* Q : Others) if (Choose(Q)) { float Far; const FVec Flesh = Q->Nearest(Mouth, Far, nullptr); if (Far > ClawTuning.JawRadius * Length + 0.4f) continue; const float Share = Mass() / (Mass() + Q->Mass()); Q->Dragon->Harm(ClawTuning.BiteGround * std::clamp(Length / Q->Length, ClawTuning.SizeLeast, ClawTuning.SizeMost)); Q->Thrown((H + FVec{0, 0.25f, 0}) * (22.f * Share), (Flesh.X - Q->Dragon->Pos.X) * 0.1f); Body.Jolt(H * -8.f); BiteWait = ClawTuning.BiteRest * 0.5f; bHit = true; Note(EClawEvent::Bite, Flesh, 0.9f, Kills); break; }
		if (!bHit) Note(Kills ? EClawEvent::Bite : EClawEvent::Snap, Mouth, Kills ? 0.6f : 0.4f, Kills);
	}
	if (BiteClock > (CoilFor + StrikeFor + RecoverFor) * Slow) Finish();
}
// two dragons locked together: they share one fall, swing round each other and pull each other about by weight
void FClaws::Tumble(float Dt, const FBeastWorld& World)
{
	if (!Prey || Prey->Holder != this) { Stance = EStance::Air; Prey = nullptr; return; } FClaws& Q = *Prey; FDragon &D = *Dragon, &E = *Q.Dragon; const float Share = Mass() / (Mass() + Q.Mass()); Hold -= Dt; E.Harm(ClawTuning.HoldDamage * std::clamp(Length / Q.Length, ClawTuning.SizeLeast, ClawTuning.SizeMost) * Dt);
	FVec Both = D.Vel * Share + E.Vel * (1.f - Share); const float Drag = std::exp(-0.55f * Dt); Both.X *= Drag; Both.Z *= Drag; Both.Y = std::max(-17.f, Both.Y - 9.f * Dt);
	const FVec Centre = D.Pos * Share + E.Pos * (1.f - Share) + Both * Dt; FVec Apart = E.Pos - D.Pos; const float S = std::sin(Whirl * Dt), C = std::cos(Whirl * Dt); Apart = {Apart.X * C + Apart.Z * S, Apart.Y, Apart.Z * C - Apart.X * S};
	const FVec Flesh = Q.Body.Joint(GripJoint), ToGrip = Flesh - D.Pos; const float Stretch = ToGrip.Length() - (Body.Mouth() - D.Pos).Length(); Apart = Apart - ToGrip.Unit() * (std::clamp(Stretch, -Length * 0.2f, Length * 0.4f) * Near(9.f, Dt)); D.Pos = Centre - Apart * (1.f - Share); E.Pos = Centre + Apart * Share;
	const float Floor = World.Ground ? std::max(World.Ground(Centre.X, Centre.Z), World.Roof ? World.Roof(Centre.X, Centre.Z) : -1e9f) + 0.35f * std::max(Length, Q.Length) + 3.f : -1e9f; D.Pos.Y = std::max(D.Pos.Y, Floor - 2.f); E.Pos.Y = std::max(E.Pos.Y, Floor - 2.f); D.Vel = E.Vel = Both; D.Speed = E.Speed = std::max(12.f, Both.Length());
	const float Yaw = std::atan2(ToGrip.X, ToGrip.Z), Tilt = std::atan2(ToGrip.Y, std::hypot(ToGrip.X, ToGrip.Z)); D.YawRate = std::clamp(Wrap(Yaw - D.Yaw) * 5.f, -2.2f, 2.2f); D.Yaw += D.YawRate * Dt; Ease(D.Pitch, std::clamp(Tilt + 0.12f, -0.8f, 0.9f), 4.f, Dt); D.Roll += (RollSpin - D.Roll * 1.8f) * Dt; RollSpin *= std::exp(-1.2f * Dt);
	Ease(E.YawRate, Whirl * 1.15f, 3.f, Dt); E.Yaw += E.YawRate * Dt; Ease(E.Pitch, 0.35f * std::sin(Clock * 3.1f), 3.f, Dt); E.Roll += (Q.RollSpin - E.Roll * 1.2f + 1.6f * std::sin(Clock * 7.f) * (1.f - 0.5f * Share)) * Dt; Q.RollSpin *= std::exp(-1.2f * Dt); D.Glow *= std::exp(-7.f * Dt); E.Glow *= std::exp(-7.f * Dt);
	if (Hold <= 0.f || E.Down > 0.f || Centre.Y < Floor + 2.f) LetGo(E.Down > 0.f);
}
void FClaws::LetGo(bool bTorn)
{
	FClaws* Q = Prey; Stance = EStance::Air; Clock = 0.f; BiteClock = -1.f; BiteWait = ClawTuning.BiteRest; Prey = nullptr; if (!Q || Q->Holder != this) return; Q->Holder = nullptr; Q->Stance = EStance::Air; Q->Clock = 0.f; Q->BiteWait = std::max(Q->BiteWait, 0.8f); const float Share = Mass() / (Mass() + Q->Mass()); const FVec Way = (Q->Dragon->Pos - Dragon->Pos + FVec{0, 0.5f, 0}).Unit();
	Q->Thrown(Way * (26.f * Share + (bTorn ? 5.f : 0.f)), Whirl * 1.9f); Thrown(Way * (-20.f * (1.f - Share)), -Whirl * 0.8f); Q->Stagger = 0.75f; Stagger = 0.3f; Note(EClawEvent::LetGo, Body.Mouth(), 0.6f);
}

// ---------------------------------------------------------------- a dragon's own ideas
FClawInput FClaws::Think(float Dt, const FBeastWorld& World, const std::vector<FClaws*>& Everyone, const std::function<bool(FVec&)>& MenAt, bool bBusy)
{
	FClawInput In; FDragon& D = *Dragon; In.WantYaw = D.Yaw; In.WantPitch = 0.f; Idea -= Dt; FVec Men; const bool bMen = MenAt && MenAt(Men); if (!World.Ground) return In;
	FClaws* Foe = nullptr; float Near1 = 1e9f; for (FClaws* Q : Everyone) if (Q != this && Q->Dragon && Q->Dragon->Side != D.Side && Q->Dragon->Down <= 0.f) { const float L = (Q->Dragon->Pos - D.Pos).Length(); if (L < Near1) { Near1 = L; Foe = Q; } }
	if (Stance == EStance::Air)
	{
		if (Foe && Foe->Flies() && BiteWait <= 0.f && BiteClock < 0.f && Near1 < Length * 0.8f + Foe->Length && (Foe->Dragon->Pos - D.Pos).Dot(Heading(D.Yaw, D.Pitch)) > Near1 * 0.72f && Rand.Next() < 1.8f * Dt) In.bBite = true;
		if (!bGoing && Idea <= 0.f) { Idea = 14.f + 16.f * Rand.Next(); if (!bBusy && bMen && D.Health > D.MaxHealth * 0.55f && Rand.Next() < 0.6f) { bGoing = true; Quarry = Men; Stay = 0.f; Clock = 0.f; } }
		if (bGoing)
		{      // comes round and down beside the crowd it picked
			if (Clock > 22.f || bBusy) { bGoing = false; return In; } const FVec To = Quarry - D.Pos; const float Far = std::hypot(To.X, To.Z), Up = D.Pos.Y - World.Ground(D.Pos.X, D.Pos.Z), Off = std::fabs(Wrap(std::atan2(To.X, To.Z) - D.Yaw)); In.bOwn = true; In.WantYaw = std::atan2(To.X, To.Z); In.WantPitch = Far > 60.f ? std::atan2(28.f + Length * 0.5f - Up, std::max(60.f, Far)) : 0.f; In.Throttle = 0.45f; if (Off > 1.6f && Far < 110.f) In.WantYaw = D.Yaw;
			if (Up < ClawTuning.LandFrom && Off < 0.5f && Far < Up * 1.1f + D.Speed * 0.7f + Length * 1.6f) { FVec Where; if (CanLand(World, Where)) { In.bLand = true; Stay = 9.f + 7.f * Rand.Next(); } else if (Far < Length) bGoing = false; }
		}
		return In;
	}
	In.bOwn = true; if (Stance != EStance::Ground) return In;
	bGoing = false; Stay -= Dt; FVec Goal = bMen ? Men : D.Pos; bool bDragon = false; if (Foe && Foe->Stance == EStance::Ground && Near1 < 90.f) { Goal = Foe->Dragon->Pos; bDragon = true; } const float X = Goal.X - D.Pos.X, Z = Goal.Z - D.Pos.Z, Far = std::hypot(X, Z), Off = std::fabs(Wrap(std::atan2(X, Z) - D.Yaw)), Bite = Length * (bDragon ? 0.70f : 0.58f); In.bAt = true; In.At = {Goal.X, World.Ground(Goal.X, Goal.Z) + 1.f, Goal.Z};
	if (Stay <= 0.f || (!bMen && !bDragon) || bBusy || D.Health < D.MaxHealth * 0.3f) { In.bLand = true; return In; }
	In.WantYaw = std::atan2(X, Z); In.Forward = Far > Bite * 0.8f ? 1.f : 0.f; In.bRun = Far > Length * 1.4f; In.bBite = Far < Bite && Off < 0.55f; In.bFire = !In.bBite && Far > Length * 0.6f && Far < 60.f && Off < 0.45f && std::fmod(Clock, 5.f) < 1.6f; D.Aim = (FVec{Goal.X, World.Ground(Goal.X, Goal.Z) + 1.f, Goal.Z} - Body.Mouth()).Unit(); return In;
}

// ---------------------------------------------------------------- the body
void FClaws::Show(float Dt, const FBeastWorld& World)
{
	FDragon& D = *Dragon; const float Slow = std::sqrt(Length / 20.f); FBeastWish W; W.Pos = D.Pos; W.Vel = D.Vel; W.Yaw = D.Yaw; W.Pitch = D.Pitch; W.Roll = D.Roll; W.YawRate = D.YawRate; W.FlapAmount = D.FlapAmount * (1.f - 0.75f * D.Stoop); W.Flap = D.Flap; W.GroundAt = World.Ground; W.Ridden = bRidden ? 1.f : 0.f; W.Ground = GroundAmount; W.Fold = Fold; W.Fire = D.bBreathing ? 1.f : D.Glow * 0.5f; W.Limp = D.Down > 0.f ? 0.7f : 0.f;
	const FVec Nose = Heading(D.Yaw, D.Pitch); W.Look = Nose; const bool bHands = Stance == EStance::Holding || Stance == EStance::Held;
	if (Seen.bPlayer && !bHands) W.Look = (Nose * (Stance == EStance::Ground ? 0.15f : 0.8f) + Heading(Seen.WantYaw, Seen.WantPitch)).Unit(); else if (Stance == EStance::Ground && Seen.bOwn) W.Look = (Nose * 0.3f + Heading(Seen.WantYaw, -0.1f)).Unit(); if (D.bBreathing) W.Look = D.Aim;
	if (Stance == EStance::Landing) { const float High = D.Pos.Y - (World.Ground(D.Pos.X, D.Pos.Z) + Body.Rig->Stand * Body.Size); W.Reach = Sat(1.3f - High / (Length * 1.1f)); W.Beat = Sat(1.5f - High / (Length * 1.6f)); W.Look = (Spot + FVec{0, 1.f, 0} - D.Pos + Nose * (Length * 0.8f)).Unit(); }
	if (Stance == EStance::Leap) { W.Crouch = Crouch; W.Beat = LeapUp > 0.f ? 1.f : 0.3f; } else Crouch = 0.f;
	if (BiteClock >= 0.f && Stance == EStance::Air)
	{
		const float T = BiteClock / Slow; W.Coil = bSnapped ? 0.f : T < 0.16f ? -T / 0.16f : std::min(1.f, -1.f + (T - 0.16f) / 0.10f); W.Jaw = bSnapped ? 0.f : 1.f; W.Beat = bStoop ? 0.f : 0.6f; if (bStoop) { W.Coil = std::max(0.f, W.Coil); const float Far = (BiteAt - Body.Mouth()).Length(); W.Look = (BiteAt - D.Pos).Unit(); if (!bSnapped && Far < Length * 0.7f) { W.bGrip = true; W.Grip = BiteAt; W.GripPull = 0.9f; } } else if (Prey) { float Far; const FVec P = Prey->Nearest(Body.Mouth(), Far, nullptr); W.Look = (P - D.Pos).Unit(); if (Far < Length * 0.45f) { W.bGrip = true; W.Grip = P; W.GripPull = 0.8f; } }
	}
	else if (BiteClock >= 0.f)
	{
		const float T = BiteClock / Slow, A = CoilFor, B = CoilFor + StrikeFor; W.Coil = T < A ? -std::sin(T / A * 1.5707963f) : T < B ? -1.f + 2.f * (T - A) / StrikeFor : std::max(0.f, 1.f - (T - B) / (RecoverFor * 0.8f)); W.Crouch = T < A ? 0.45f * std::sin(T / A * 1.5707963f) : bAimed && !bSnapped && !Prey ? 0.8f : 0.1f; W.Jaw = bSnapped ? 0.f : Sat(T / (A * 0.7f)); if (T > A * 0.6f && (T < B + 0.12f || !bSnapped)) { if (bAimed) { W.Look = (BiteAt - D.Pos).Unit(); W.bGrip = T > A * 0.7f; W.Grip = BiteAt; W.GripPull = bSnapped ? 0.6f : 1.f; } else W.Look = (Heading(D.Yaw, 0.f) + FVec{0, -0.42f, 0}).Unit(); } if (bSnapped && T < B + 0.3f) W.Thrash = 0.5f * (1.f - (T - B) / 0.3f);
	}
	if (Stance == EStance::Holding && Prey) { W.bGrip = true; W.Grip = Prey->Body.Joint(GripJoint); W.GripPull = 1.f; W.Look = (W.Grip - D.Pos).Unit(); W.Jaw = 0.32f; W.Thrash = 0.8f; W.Beat = 1.f; W.Reach = 0.5f; }
	if (Stance == EStance::Held && Holder) { W.Look = (Holder->Dragon->Pos - D.Pos).Unit(); W.Jaw = 0.7f; W.Thrash = 0.6f; W.Beat = 1.f; W.Reach = 0.45f; }
	Body.Step(Dt, W); D.Jaws = Body.Mouth() - D.Pos; D.bPosed = true;
	for (const FFootfall& F : Body.Footfalls) { const int Kills = World.Strike ? World.Strike(F.At.X, F.At.Z, D.Yaw, Length * ClawTuning.TreadRadius, 3.2f, ClawTuning.TreadDamage, 3.f, bByPlayer, D.Side) : 0; Note(EClawEvent::Step, F.At, F.Weight, Kills); }
}
}
