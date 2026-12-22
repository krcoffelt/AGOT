#include "StrandHeroes.h"

namespace Strand
{
namespace
{
float WrapAngle(float A) { return std::atan2(std::sin(A), std::cos(A)); }
float Toward(float A, float B, float Rate, float Dt) { return A + (B - A) * (1.f - std::exp(-Rate * Dt)); }
constexpr float HalfPi = 1.5707963f;
}

const std::array<FHero, 8> Heroes{{
	{"Lord Roderick Dustin", "Leader of the Winter Wolves", "Sword and shield. Old, scarred and hard to move. Leads six hundred northmen out of the postern.", 0, EHeroKind::Blade, 130, 0.95f, 5.6f, 2.7f, 1.05f, 0.5f, -1, EUnit::Wolves},
	{"Ser Pate of Longleaf", "Knight of the riverlands", "Long spear. The longest reach on the field.", 0, EHeroKind::Spear, 105, 1.15f, 5.9f, 4.3f, 0.34f, 0.58f, -1, EUnit::Rivermen},
	{"Red Robb Rivers", "The Bowman of Raventree", "Longbow. Kills from two hundred metres. Fragile up close.", 0, EHeroKind::Bow, 85, 1.2f, 6.1f, 2.2f, 0.8f, 0.6f, -1, EUnit::Bowmen},
	{"Hugh Hammer", "Rider of Vermithor", "The largest dragon here. Slow to turn, hard to hurt, and burns the longest. His loyalty is his own.", 0, EHeroKind::Rider, 0, 0, 0, 0, 0, 0, Vermithor},
	{"Lord Ormund Hightower", "Commander of the host", "Vigilance, a Valyrian steel sword, and a shield. Clears a circle in the press.", 1, EHeroKind::Blade, 125, 1.1f, 5.4f, 2.8f, 1.35f, 0.6f, -1, EUnit::House},
	{"Ser Bryndon Hightower", "Foremost knight of Oldtown", "Longaxe. Quick feet and heavy blows.", 1, EHeroKind::Spear, 110, 1.1f, 5.9f, 3.6f, 0.5f, 0.5f, -1, EUnit::Heavy},
	{"Harlon Vyne", "Captain of archers", "Longbow. Draws faster than anyone here.", 1, EHeroKind::Bow, 85, 1.f, 6.2f, 2.2f, 0.8f, 0.45f, -1, EUnit::Archers},
	{"Prince Daeron", "Rider of Tessarion", "The smallest dragon and the quickest. Turns inside anything in the sky.", 1, EHeroKind::Rider, 0, 0, 0, 0, 0, 0, Tessarion},
}};
const std::array<FBreed, DragonCount> Breeds{{
	{"Tessarion", "Prince Daeron", 1, 13.f, 90.f, 1.18f, 1.3f, 1.f, 3.8f, 880.f, -60.f},
	{"Vermithor", "Hugh Hammer", 0, 38.f, 210.f, 0.95f, 0.72f, 1.6f, 6.4f, -600.f, 60.f},
	{"Silverwing", "Ulf White", 0, 34.f, 170.f, 1.02f, 0.85f, 1.35f, 5.8f, -640.f, -120.f},
}};

FVec Heading(float Yaw, float Pitch) { return {std::sin(Yaw) * std::cos(Pitch), std::sin(Pitch), std::cos(Yaw) * std::cos(Pitch)}; }

// ---------------------------------------------------------------- dragons
void FDragon::Reset()
{
	const float D = Side ? 1.f : -1.f; Pos = {Breed().HomeX, 95.f + 12.f * Id, Breed().HomeZ}; Vel = {}; Goal = Pos; Yaw = -D * HalfPi; Pitch = Roll = YawRate = 0; Speed = 30; Health = MaxHealth = Breed().Health;
	Fuel = 1; Down = Clock = FireTick = 0; bBreathing = bScorching = false; Mode = EMode::Wait; Prey = -1; TownLeft = 0; bJoined = false; Aim = Heading(Yaw, 0);
}
void FDragon::Harm(float Amount) { if (Down > 0.f) return; Health -= Amount; if (Health <= 0.f) { Health = 0; Down = 14.f; } }
FVec FDragon::Mouth() const { return Pos + Heading(Yaw, Pitch) * (Breed().Length * 0.44f); }      // measured from the baked flight clips
void FDragon::Fly(FBattle& Battle, float Dt, float WantYaw, float WantPitch, float Throttle, bool bBreathe, bool bByPlayer)
{
	const FBreed& Spec = Breed();
	if (Down > 0.f)
	{
		Down -= Dt; Yaw += Dt * 0.5f; Pitch += ((Pos.Y > 190.f ? 0.f : 0.32f) - Pitch) * std::min(1.f, Dt); Throttle = 1.f; bBreathe = false; if (Down <= 0.f) { Down = 0; Health = MaxHealth * 0.7f; }
	}
	else
	{
		const float Rate = 0.95f * Spec.Turn, Want = std::clamp(WrapAngle(WantYaw - Yaw) * 2.2f, -Rate, Rate); YawRate += (Want - YawRate) * std::min(1.f, Dt * 3.2f); Yaw += YawRate * Dt;
		Pitch += (std::clamp(WantPitch, -0.95f, 0.8f) - Pitch) * std::min(1.f, Dt * 2.f * Spec.Turn);
	}
	Speed += ((17.f + Throttle * 34.f) * Spec.Speed - std::sin(Pitch) * 15.f - Speed) * std::min(1.f, Dt * 0.9f); Roll += (-YawRate * 0.95f - Roll) * std::min(1.f, Dt * 3.5f);
	Vel = Heading(Yaw, Pitch) * Speed; Pos = Pos + Vel * Dt;
	float Floor = std::max(HeightAt(Pos.X, Pos.Z), Battle.Tide) + 3.f + Spec.Length * 0.22f; if (std::fabs(Pos.X) < 9.f && Pos.Z > BridgeZ0 && Pos.Z < BridgeZ1) Floor = std::max(Floor, BridgeDeck + 5.f);
	if (Pos.Y < Floor) { Pos.Y += (Floor - Pos.Y) * std::min(1.f, Dt * 9.f); if (Pitch < 0.f) Pitch *= 1.f - std::min(1.f, Dt * 6.f); }
	Pos.Y = std::min(Pos.Y, 330.f); Pos.X = std::clamp(Pos.X, -HalfW + 60.f, HalfW - 60.f); Pos.Z = std::clamp(Pos.Z, -HalfD + 40.f, HalfD + 200.f);
	const float Beat = std::max(0.f, Pitch) * 2.6f + Throttle * 0.75f + 0.18f; Flap = std::fmod(Flap + Dt * (2.f + Beat * 2.9f), 6.2831853f); FlapAmount += (std::min(1.f, 0.26f + Beat * 0.52f) - FlapAmount) * std::min(1.f, Dt * 2.f);
	bBreathing = bBreathe && Fuel > (bBreathing ? 0.f : 0.12f); Fuel = std::clamp(Fuel + (bBreathing ? -0.21f / Spec.Breath : 0.095f) * Dt, 0.f, 1.f); Glow += ((bBreathing ? 1.f : 0.f) - Glow) * std::min(1.f, Dt * 7.f); bScorching = false;
	if (bBreathing)
	{
		const FVec M = Mouth(); float Reach = 95.f;
		for (float S = 4.f; S <= 95.f; S += 3.f) if (M.Y + Aim.Y * S - 0.0016f * S * S < std::max(Battle.Tide, HeightAt(M.X + Aim.X * S, M.Z + Aim.Z * S)) + 0.4f) { Reach = S; bScorching = true; break; }
		Hit = M + Aim * Reach; if (bScorching) Hit.Y = std::max(Battle.Tide, HeightAt(Hit.X, Hit.Z)); FireTick -= Dt;
		if (bScorching && FireTick <= 0.f) { FireTick = 0.09f; Battle.Burn(Hit.X + Aim.X * 2.f, Hit.Z + Aim.Z * 2.f, Spec.Fire, 0.45f, Side, bByPlayer); }
	}
	if (Down <= 0.f && Pos.Y - HeightAt(Pos.X, Pos.Z) < 62.f) { int Archers = 0; Battle.Near(Pos.X, Pos.Z, 50.f, [&](int K, float) { if (Battle.Side[K] != Side && Battle.Arm[K] == Bow) ++Archers; }); if (Archers) Harm(Archers * 0.011f * Dt); }
}
bool FDragon::Scald(FWing& Wing, float Dt) const
{
	if (!bBreathing) return false; bool bAny = false;
	for (FDragon& Foe : Wing)
	{
		if (Foe.Side == Side || Foe.Down > 0.f) continue; const FVec To = Foe.Pos - Mouth(); const float D = To.Length(); if (D > 85.f || To.Dot(Aim) < D * 0.965f) continue; Foe.Harm(5.f * Breed().Fire * Dt); bAny = true;
	}
	return bAny;
}
// circles, picks a company, makes one burning pass and climbs away
void FDragon::Pilot(FBattle& Battle, float Dt, FWing& Wing, int Ridden)
{
	const float Low = 10.f + Breed().Length * 0.32f; Clock -= Dt; bool bAway = false;
	FDragon* Foe = nullptr; float Near = 1e9f; for (FDragon& Q : Wing) if (Q.Side != Side && Q.bJoined && Q.Down <= 0.f) { const float D = (Q.Pos - Pos).Length() * (Q.Id == Ridden ? 0.6f : 1.f); if (D < Near) { Near = D; Foe = &Q; } }
	const float Flat = std::hypot(Goal.X - Pos.X, Goal.Z - Pos.Z);
	if (Mode == EMode::Wait) { const float A = Battle.Time * 0.13f + float(Id) * 2.1f; Goal = {Breed().HomeX + std::sin(A) * 150.f, 100.f + 14.f * Id, Breed().HomeZ + std::cos(A) * 170.f}; if (bJoined) { Mode = bSalute ? EMode::Pass : EMode::Climb; Clock = bSalute ? 30.f : 0.f; } }
	else if (Mode == EMode::Climb)
	{
		if (Clock <= 0.f || Flat < 40.f)
		{
			std::vector<int> Marks; for (int I = 0; I < int(Battle.Companies.size()); ++I) { const FCompany& U = Battle.Companies[I]; if (U.Side != Side && U.State < EState::Rout && U.Alive > 50 && U.Counted) Marks.push_back(I); }
			if (TownLeft > 0) { --TownLeft; Mode = EMode::Town; Clock = 20.f; const float A = Rand.Next(), B = Rand.Next(); Goal = {TownX - 50.f - 200.f * A, 0.f, WallEndZ + 40.f + 420.f * B}; Goal.Y = HeightAt(Goal.X, Goal.Z) + 14.f + Low; }
			else if (Foe && Rand.Next() < (Foe->Id == Ridden ? 0.35f : 0.2f)) { Mode = EMode::Duel; Clock = 11.f; } else if (Marks.empty()) Clock = 5.f; else { Prey = Marks[size_t(Rand.Next() * Marks.size()) % Marks.size()]; Mode = EMode::Dive; Clock = 15.f; }
		}
	}
	else if (Mode == EMode::Dive) { const FCompany& U = Battle.Companies[Prey]; Goal = {U.X, HeightAt(U.X, U.Z) + Low, U.Z}; bAway = std::hypot(Goal.X - Pos.X, Goal.Z - Pos.Z) < 24.f || Clock <= 0.f; }
	else if (Mode == EMode::Town) bAway = Flat < 24.f || Clock <= 0.f;
	else if (Mode == EMode::Pass) { Goal = {Friend.X, HeightAt(Friend.X, Friend.Z) + Low, Friend.Z}; if (std::hypot(Goal.X - Pos.X, Goal.Z - Pos.Z) < 14.f || Clock <= 0.f) { Mode = EMode::Climb; Clock = 5.f; Goal = Pos + Heading(Yaw, 0.f) * 220.f + FVec{0, 70.f, 0}; } }
	else if (Foe) { Goal = Foe->Pos + Foe->Vel * 0.4f; bAway = Clock <= 0.f; } else bAway = true;
	if (bAway)
	{
		const float A = Rand.Next() * 6.2831853f; Goal = {std::clamp(Pos.X + std::sin(A) * 260.f, -600.f, 600.f), 95.f + Rand.Next() * 50.f, std::clamp(Pos.Z + std::cos(A) * 260.f, -420.f, 420.f)}; if (TownLeft > 0) Goal = {TownX - 420.f + 200.f * Rand.Next(), 90.f, -200.f + 400.f * Rand.Next()}; Mode = EMode::Climb; Clock = 8.f;
	}
	const FVec To = Goal - Pos; const float D = std::max(0.01f, To.Length()), Ahead = Heading(Yaw, Pitch).Dot(To) / D; bool bFire = false; Aim = Heading(Yaw, Pitch);
	if (Mode == EMode::Dive || Mode == EMode::Town) { bFire = D < 88.f && Ahead > 0.72f; Aim = (FVec{Goal.X, Goal.Y - Low + 2.f, Goal.Z} - Mouth()).Unit(); } else if (Mode == EMode::Duel && Foe) { bFire = D < 75.f && Ahead > 0.9f; Aim = (Foe->Pos - Mouth()).Unit(); }
	Fly(Battle, Dt, std::atan2(To.X, To.Z), std::atan2(To.Y, std::hypot(To.X, To.Z)), Mode == EMode::Dive || Mode == EMode::Town ? 0.75f : 0.55f, bFire, false); Scald(Wing, Dt);
}

// ---------------------------------------------------------------- on foot
FFighter::FFighter(FBattle& InBattle, const FHero& InHero) : Hero(InHero), Battle(InBattle)
{
	LookYaw = Yaw = Hero.Side ? -HalfPi : HalfPi; Battle.PlayerKills = 0; Battle.OnPlayerHit = [this](float Damage, float DirX, float DirZ) { if (DirX != 0.f || DirZ != 0.f) HitFrom = std::atan2(-DirX, -DirZ); return Struck(Damage); }; Spawn();
}
void FFighter::Spawn()
{
	const float D = Hero.Side ? 1.f : -1.f; const FCompany* Best = nullptr; float Score = 1e9f;      // step out in front of his own people if any still stand, near the centre of the front line
	for (const FCompany& U : Battle.Companies) if (U.Side == Hero.Side && U.State < EState::Rout && U.Alive > 40) { const float S = (U.Unit == Hero.Unit ? 0.f : 5000.f) + (U.Unit == EUnit::Heavy ? std::fabs(U.Z - StandardZ) : U.X * D * 3.f + std::fabs(U.Z)); if (S < Score) { Score = S; Best = &U; } }
	Pos.X = Best ? (Best->Counted ? Best->X - D * 11.f : TownX + 12.f) : D * 200.f; Pos.Z = Best ? Best->Z : 0.f; Health = Hero.Health; Dead = Attack = Draw = Dodge = VX = VZ = 0; SinceHit = 9; Wait = 0; Sync();
}
void FFighter::Sync() { Pos.Y = HeightAt(Pos.X, Pos.Z); Battle.PlacePlayer(Pos.X, Pos.Z, Hero.Side); }
EBlow FFighter::Struck(float Damage)
{
	if (Dead > 0.f || Dodge > 0.25f) return EBlow::Landed;
	if (GuardFor > 0.f && GuardFor < 0.22f && Hero.Kind != EHeroKind::Bow) { bRang = true; ++Turned; Shake = std::max(Shake, 0.18f); Stamina = std::min(1.f, Stamina + 0.12f); Rest = 0.f; return EBlow::Turned; }      // guard raised at the last moment
	EBlow Result = EBlow::Landed;
	if (Guard > 0.5f && Stamina > 0.05f && Hero.Kind != EHeroKind::Bow) { Stamina = std::max(0.f, Stamina - 0.075f); Damage *= Hero.Kind == EHeroKind::Blade ? 0.08f : 0.35f; bRang = true; ++Blocks; Result = EBlow::Blocked; Shake = std::max(Shake, 0.12f); }
	Health -= Damage * 100.f; SinceHit = 0; Hurt = std::min(1.f, Hurt + Damage * 4.f); Shake = std::max(Shake, Damage * 2.f);
	if (Health <= 0.f) { Health = 0; Dead = 0.001f; Wait = 5.f; ++Falls; Battle.RemovePlayer(); Battle.Drain(Hero.Side, 2.5f); }
	return Result;
}
void FFighter::Update(float Dt, const FHeroInput& In, FWing& Wing)
{
	bLanded = bLoosed = false; bBlocked = bRang; bRang = false; Shake = std::max(0.f, Shake - Dt * 1.6f); Hurt = std::max(0.f, Hurt - Dt * 1.3f); LookYaw = WrapAngle(LookYaw + In.LookYaw); LookPitch = std::clamp(LookPitch + In.LookPitch, -1.2f, 0.75f);
	if (Dead > 0.f) { Dead = std::min(1.f, Dead + Dt * 1.5f); Wait -= Dt; if (Wait <= 0.f) Spawn(); return; }
	const bool bBow = Hero.Kind == EHeroKind::Bow, bMoving = In.Forward != 0.f || In.Right != 0.f, bBlock = In.bGuard && !bBow && Attack == 0.f, bRun = In.bRun && bMoving && Stamina > 0.02f && !bBlock && Draw == 0.f;
	GuardFor = bBlock ? GuardFor + Dt : 0.f; SinceHit += Dt; if (SinceHit > 6.f) Health = std::min(Hero.Health, Health + Dt * 7.f); Guard = Toward(Guard, bBlock || (bBow && Draw > 0.f) ? 1.f : 0.f, 14.f, Dt); Stamina = std::clamp(Stamina + Dt * (bRun ? -0.13f : bBlock ? 0.05f : 0.24f), 0.f, 1.f);
	const float S = std::sin(LookYaw), C = std::cos(LookYaw); float WX = S * In.Forward - C * In.Right, WZ = C * In.Forward + S * In.Right; const float L = std::max(1e-3f, std::hypot(WX, WZ)); WX /= L; WZ /= L;
	if (In.bDodge && Dodge <= 0.f && Stamina > 0.2f) { Dodge = 0.5f; Stamina -= 0.2f; DodgeX = bMoving ? WX : -S; DodgeZ = bMoving ? WZ : -C; }
	float Speed = bMoving ? Hero.Speed * (bRun ? 1.45f : bBlock || Draw > 0.f ? 0.45f : Attack > 0.f ? 0.5f : 0.85f) : 0.f; const float Wade = Battle.Tide - Pos.Y; if (Wade > 0.3f) Speed *= std::max(0.35f, 1.f - (Wade - 0.3f) * 0.5f); if (Wade > 1.6f) Struck(Dt * 0.15f); if (Dead > 0.f) return;
	float TX = WX * Speed, TZ = WZ * Speed; if (Dodge > 0.f) { Dodge -= Dt; TX = DodgeX * 9.5f; TZ = DodgeZ * 9.5f; }
	VX = Toward(VX, TX, 11.f, Dt); VZ = Toward(VZ, TZ, 11.f, Dt); Pos.X += VX * Dt; Pos.Z += VZ * Dt; const float AtX = Pos.X, AtZ = Pos.Z; float OutX = 0, OutZ = 0;
	Battle.Near(AtX, AtZ, 0.75f, [&](int K, float D) { if (K == Battle.Player || D < 1e-5f) return; const float Q = std::sqrt(D), P = (0.75f - Q) / Q, A = (AtX - Battle.X[K]) * P, B = (AtZ - Battle.Z[K]) * P; OutX += A * 0.35f; OutZ += B * 0.35f; Battle.VX[K] -= A * 2.f; Battle.VZ[K] -= B * 2.f; });
	const float Out = std::hypot(OutX, OutZ), Most = 6.f * Dt; if (Out > Most) { OutX *= Most / Out; OutZ *= Most / Out; } Pos.X += OutX; Pos.Z += OutZ;
	PierPush(Pos.X, Pos.Z, 0.4f); Pos.X = std::clamp(Pos.X, -HalfW + 90.f, HalfW - 90.f); Pos.Z = std::clamp(Pos.Z, -HalfD + 150.f, 560.f); Sync();
	const float V = std::hypot(VX, VZ); Phase = std::fmod(Phase + V * Dt * 2.15f, 6.2831853f); Amp = Toward(Amp, std::min(1.f, V / 5.f), 10.f, Dt); const float Face = Attack > 0.f || bBlock || Draw > 0.f || (bBow && In.bGuard) ? LookYaw : V > 0.5f ? std::atan2(VX, VZ) : Yaw; Yaw += WrapAngle(Face - Yaw) * (1.f - std::exp(-13.f * Dt));
	auto Strike = [&](auto&& Reached, float Harm) { for (FDragon& Q : Wing) if (Q.Side != Hero.Side && Reached(Q.Pos - Pos, Q.Breed().Length)) Q.Harm(Harm); };
	if (bBow)
	{
		Wait -= Dt; if (In.bAttack && Wait <= 0.f) { Draw = std::min(1.f, Draw + Dt / Hero.Swing); return; } if (Draw <= 0.f) return;
		const float P = Draw; Draw = 0; if (P < 0.25f) return; Wait = 0.25f; bLoosed = true; const FVec D = Heading(LookYaw, LookPitch), From = Pos + FVec{S * 0.7f, 1.55f, C * 0.7f}; const float Fast = 34.f + P * 56.f;
		float R = 120.f; for (float Q = 6.f; Q < 220.f; Q += 3.f) if (From.Y + D.Y * Q < HeightAt(From.X + D.X * Q, From.Z + D.Z * Q) + 0.6f) { R = Q; break; }      // lift the shot so that it falls where the eye is
		Battle.Shoot(From.X, From.Y, From.Z, D.X * Fast, D.Y * Fast + Gravity * R / Fast * 0.5f, D.Z * Fast, Hero.Side, Hero.Damage * (0.4f + 0.6f * P), true); Strike([&](const FVec& To, float Long) { const float Far = To.Length(); return Far < 190.f && To.Dot(D) > Far * std::cos(std::min(0.25f, Long * 0.25f / std::max(1.f, Far))); }, 9.f * P); return;
	}
	if (Attack > 0.f)
	{
		const float Was = Attack; Attack += Dt / Hero.Swing;
		if (Was < 0.48f && Attack >= 0.48f) { const bool bHeavy = Combo == 2; LastHits = Battle.Arc(Pos.X, Pos.Z, LookYaw, Hero.Range * (bHeavy ? 1.12f : 1.f), Hero.ArcHalf * (bHeavy && Hero.Kind == EHeroKind::Blade ? 1.35f : 1.f), Hero.Damage * (bHeavy ? 1.5f : 1.f), Hero.Side, bHeavy ? 4.5f : 3.f); bLanded = LastHits.Struck > 0; if (bLanded) Shake = std::max(Shake, 0.1f + 0.05f * std::min(6, LastHits.Struck)); Strike([](const FVec& To, float Long) { return std::hypot(To.X, To.Z) < 1.f + Long * 0.35f && To.Y < 3.f + Long * 0.25f; }, 7.f); }
		if (Attack >= 1.f) { Attack = 0; Rest = 0.45f; } return;
	}
	Rest -= Dt; if (In.bAttack && Stamina > 0.06f && Dodge <= 0.f) { Combo = Rest > 0.f ? (Combo + 1) % 3 : 0; Attack = 0.001f; Stamina -= 0.055f; VX += S * 3.f; VZ += C * 3.f; }
}
}
