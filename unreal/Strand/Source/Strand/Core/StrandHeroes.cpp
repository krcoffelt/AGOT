#include "StrandHeroes.h"
#include "StrandDragonfire.h"
#include "StrandSiege.h"
#include "StrandCloud.h"
#include "StrandGround.h"
#include "StrandScorpion.h"

namespace Strand
{
namespace
{
float WrapAngle(float A) { return std::atan2(std::sin(A), std::cos(A)); }
float Toward(float A, float B, float Rate, float Dt) { return A + (B - A) * (1.f - std::exp(-Rate * Dt)); }
constexpr float HalfPi = 1.5707963f;
// Where a dragon that flies itself may turn: from the edge of the north wood, past the camp and the town, to the landing field in the south.
constexpr float RoamX = 600.f, RoamZ0 = 190.f, RoamZ1 = 1310.f;
constexpr float CampX = 100.f, CampZ = 300.f, TownX = -15.f, TownZ = 800.f;      // what each side's dragon keeps watch over
}

const std::array<FHero, 8> Heroes{{
	{"Jeyne Flowers", "Footly sworn sword", "Break the gate with a heavy shield and a longsword.", 0, EHeroKind::Blade, 130, 0.95f, 5.6f, 2.7f, 1.05f, 0.5f, 0, 0},
	{"Pate of Longtable", "Merryweather spearman", "Keep the Oldtown men at bay with a long ash spear.", 0, EHeroKind::Spear, 105, 1.15f, 5.9f, 4.3f, 0.34f, 0.58f, 0, 0},
	{"Ellyn Rivers", "Riverlands archer", "Pick men off the walls with a longbow. Avoid close combat.", 0, EHeroKind::Bow, 85, 1.2f, 6.1f, 2.2f, 0.8f, 0.6f, 0, 0},
	{"Gaemon Waters", "Rider of Ashwing", "A swift, tight-turning dragon. Keep clear of the scorpions on the castle.", 0, EHeroKind::Rider, 100, 0, 1.12f, 0, 0, 0, 1.25f, 1.f},
	{"Alys of Oldtown", "Hightower guard", "Hold the breach with a broad blade and a round shield.", 1, EHeroKind::Blade, 125, 1.1f, 5.4f, 2.8f, 1.35f, 0.6f, 0, 0},
	{"Wat the Pike", "Honeywine levy", "A short boar spear and a quick thrust for the press at the gate.", 1, EHeroKind::Spear, 100, 1.f, 6.2f, 3.9f, 0.4f, 0.46f, 0, 0},
	{"Meg of Ashford", "Reach bowyer", "Loose quick volleys from the wall with a yew bow.", 1, EHeroKind::Bow, 85, 1.f, 6.2f, 2.2f, 0.8f, 0.45f, 0, 0},
	{"Aethan Flowers", "Rider of Cindermaw", "A great copper-winged dragon. Wide turns and sustained fire.", 1, EHeroKind::Rider, 135, 0, 0.95f, 0, 0, 0, 0.85f, 1.5f},
}};
const std::array<const char*, 2> DragonNames{{"Ashwing", "Cindermaw"}};

FVec Heading(float Yaw, float Pitch) { return {std::sin(Yaw) * std::cos(Pitch), std::sin(Pitch), std::cos(Yaw) * std::cos(Pitch)}; }

// ---------------------------------------------------------------- dragons
void FDragon::Reset()
{
	const bool bHome = Side == Holder;      // over the town, or behind the attack
	Pos = bHome ? FVec{TownX - 75.f, 135.f, TownZ - 80.f} : FVec{CampX - 10.f, 130.f, CampZ - 240.f}; Vel = {}; Goal = Pos; Yaw = bHome ? 2.f * HalfPi : 0.f;
	Pitch = Roll = YawRate = 0; Speed = 30; Health = MaxHealth = Heroes[Side * 4 + 3].Health;
	FireKills = 0; Fuel = 1; Down = Clock = FireTick = 0; bBreathing = bScorching = false; Mode = EMode::Wait; Prey = -1; Aim = Heading(Yaw, 0);
	bGrounded = bPosed = false; Blow = {}; BlowSpin = Lost = Stoop = MarkClock = 0; Stung = 0; Work = -1; Mark = {};
}
void FDragon::Harm(float Amount) { if (Down > 0.f) return; Health -= Amount; if (Health <= 0.f) { Health = 0; Down = 14.f; } }
void FDragon::Pierce(float Amount, const FVec& At, const FVec& Way, bool bWing)
{
	Harm(Amount); ++Stung; Blow = Blow + Way.Unit() * (bWing ? 5.f : 8.f);
	// a bolt in the wing turns the dragon over that wing; one in the body only shakes it
	const FVec Left{std::cos(Yaw), 0.f, -std::sin(Yaw)}; const float Across = (At - Pos).Dot(Left); BlowSpin += std::clamp(Across * 0.2f, -1.f, 1.f) * (bWing ? 1.7f : 0.7f); Speed *= bWing ? 0.86f : 0.92f;
}
FVec FDragon::Mouth() const { return bPosed ? Pos + Jaws : Pos + Heading(Yaw, Pitch) * (Side ? 11.1f : 9.5f) + FVec{0, Side ? .28f : .24f, 0}; }      // measured from the baked flight clips
void FDragon::Fly(FBattle& Battle, float Dt, float WantYaw, float WantPitch, float Throttle, bool bBreathe, bool bByPlayer)
{
	const FHero& Spec = Heroes[Side * 4 + 3];
	if (Down > 0.f)
	{
		Down -= Dt; Yaw += Dt * 0.5f; Pitch += ((Pos.Y > 190.f ? 0.f : 0.32f) - Pitch) * std::min(1.f, Dt); Throttle = 1.f; bBreathe = false; if (Down <= 0.f) { Down = 0; Health = MaxHealth * 0.7f; }
	}
	else
	{
		// Limit lateral acceleration in a dive. A hard turn at speed needs
		// more room, and loading the wing costs some forward energy.
		const float Rate = Spec.Turn * std::min(1.02f, 38.f/std::max(Speed,1.f));
		const float Want = std::clamp(WrapAngle(WantYaw - Yaw) * 2.2f, -Rate, Rate);
		YawRate = Toward(YawRate, Want, 3.2f, Dt);
		Yaw += YawRate * Dt;
		Pitch = Toward(Pitch, std::clamp(WantPitch, -.95f, .8f), 2.f * Spec.Turn, Dt);
	}
	const float Load = std::clamp(std::abs(YawRate)*Speed/38.f,0.f,1.f);
	const float Cruise = (17.f + Throttle * 34.f) * Spec.Speed;
	Speed = Toward(Speed, std::max(13.f,Cruise - std::sin(Pitch)*15.f - 5.5f*Load*Load), .9f, Dt);
	Roll = Toward(Roll, -std::atan(YawRate*Speed/23.f), 3.5f, Dt);
	// Check the projected path before pulling out of a dive. Allow extra room
	// under the banked wing and start climbing before it is needed.
	auto Clearance = [&](float X, float Z) {
		float H = std::max({HeightAt(X, Z), Battle.Tide, Ground::Canopy(X,Z)});      // the town's roofs are part of the canopy
		return H;
	};
	// Half spans and lowest tip positions from the mounted flight clips. Check
	// under the bent elbow too, so a ridge between the tip and keel counts.
	const float Wing = Side ? 27.8f : 23.6f;
	const float Stroke = (Side ? 14.7f : 12.5f) * std::clamp((FlapAmount-.28f)*2.5f,.72f,1.f) * (1.f-.85f*Stoop), Keel = 9.f-3.1f*Stoop;
	auto FloorAt = [&](float X, float Z, float Way, float Lean) {
		const FVec Forward = Heading(Way, 0.f); const float Span = Wing * std::cos(Lean), Drop = Wing * std::fabs(std::sin(Lean));
		const float Left = Clearance(X + Span * Forward.Z, Z - Span * Forward.X);
		const float Right = Clearance(X - Span * Forward.Z, Z + Span * Forward.X);
		const float Elbow = std::max(Clearance(X + Span*.5f*Forward.Z, Z - Span*.5f*Forward.X),
		                             Clearance(X - Span*.5f*Forward.Z, Z + Span*.5f*Forward.X));
		return std::max({Clearance(X,Z) + Keel, Elbow + .5f*Drop + .78f*Stroke,
		                 std::max(Left,Right) + Drop + Stroke});
	};
	float SafePitch = -.95f;
	// Allow room for the pitch controller to respond while the rider
	// holds a dive. Banking also lowers the tip faster than the keel.
	const float Reserve=std::max(20.f,Speed)*(.08f+.045f*std::abs(YawRate))*(1.f-.85f*Stoop);
	for (int K = 1; K <= 10; ++K)
	{
		const float Reach = K * std::max(3.f, Speed * .15f) * (1.f - .55f * Stoop);      // reaching down for a man it flattens out late
		// Straight on, and along the turn it is in, with the wings turned and leaning as they will be by then.
		const float Bend = std::clamp(YawRate * Reach / std::max(Speed, 1.f), -1.5f, 1.5f), Lean = -std::atan(YawRate * Speed / 23.f); const FVec On = Heading(Yaw, 0.f), Round = Heading(Yaw + .5f * Bend, 0.f);
		const float Rise = std::max(FloorAt(Pos.X + Reach * On.X, Pos.Z + Reach * On.Z, Yaw, Roll), FloorAt(Pos.X + Reach * Round.X, Pos.Z + Reach * Round.Z, Yaw + Bend, std::fabs(Lean) > std::fabs(Roll) ? Lean : Roll)) + Reserve - Pos.Y;
		SafePitch = std::max(SafePitch, std::atan2(Rise, Reach));
	}
	if (Pitch < SafePitch) Pitch = Toward(Pitch, std::min(.85f, SafePitch), 9.f, Dt);
	if (!bGrounded) Speed += 6.5f * Dt * FlapAmount * std::cos(Flap - 5.03f);      // each downstroke drives it on, and between strokes the air slows it again
	Vel = Heading(Yaw, Pitch) * Speed; Pos = Pos + Vel * Dt;
	if (Down <= 0.f && Pos.Y - HeightAt(Pos.X, Pos.Z) < 55.f) Battle.Warn(Side, {Pos.X, Pos.Z, Vel.X, Vel.Z, 1.f, Side, true});
	if (bByPlayer) { Battle.Champion(Side * 4 + 3, Side); Battle.Presence(Pos.X, Pos.Z, 1.f - Health / MaxHealth, Down <= 0.f); }
	const float Floor = FloorAt(Pos.X, Pos.Z, Yaw, Roll);
	if (Pos.Y < Floor) { Pos.Y = std::min(Floor, Pos.Y + 16.f * Dt); Pitch = std::max(Pitch, 0.f); Vel.Y = std::max(Vel.Y, 0.f); }      // up from a leap or a stoop it climbs clear, not in one jump
	Pos.Y = std::min(Pos.Y, SkyCeiling); Pos.X = std::clamp(Pos.X, -HalfW + 60.f, HalfW - 60.f); Pos.Z = std::clamp(Pos.Z, FieldZ0 - 200.f, FieldZ1 + 200.f);
	const float Beat = std::max(0.f, Pitch)*2.6f + Throttle*.75f + .18f + .34f*Load*Load;
	Flap = std::fmod(Flap + Dt * (2.f + Beat * 2.9f), 6.2831853f);
	FlapAmount = Toward(FlapAmount,std::min(1.f,.26f + Beat*.52f),2.f,Dt);
	Breathe(Battle, Dt, bBreathe, bByPlayer);
	if (Down <= 0.f && Pos.Y - HeightAt(Pos.X, Pos.Z) < 62.f) { int Archers = 0; Battle.Near(Pos.X, Pos.Z, 50.f, [&](int K, float) { if (Battle.Side[K] != Side && Battle.Arm[K] == Bow) ++Archers; }); if (Archers) Harm(Archers * 0.011f * Dt); }
}
void FDragon::Breathe(FBattle& Battle, float Dt, bool bBreathe, bool bByPlayer)
{
	const FHero& Spec = Heroes[Side * 4 + 3];
    const bool WasBreathing = bBreathing;
    bBreathing = bBreathe && Down <= 0 && Fuel > (WasBreathing ? 0.f : .12f);
    Fuel = std::clamp(Fuel + (bBreathing ? -.21f / Spec.Breath : .095f) * Dt, 0.f, 1.f);
    Glow = Toward(Glow, bBreathing ? 1.f : 0.f, 10.f, Dt);
    bScorching = false;
    if (!bBreathing) { FireTick=0; return; }

    const FVec M = Mouth();
    bScorching = Dragonfire::Trace(Battle,M,Aim,Dragonfire::Range,Dragonfire::Sag,Hit);
    if (!WasBreathing) FireTick = Dragonfire::Travel((Hit-M).Length())*.9f;
    FireTick = std::max(-Dt, FireTick-Dt);
    if (!bScorching || FireTick>0) return;
    FireTick += .09f;
    if (Battle.Story) Battle.Story->Ignite(Hit,Side);
    // Start the blast just outside the struck surface, on the exposed side.
    const FVec Source = Hit - Aim*.32f;
    FireKills += Battle.Burn(Source.X,Source.Z,4.6f,bByPlayer?.45f:.3f,Side,bByPlayer,Source.Y);
}
bool FDragon::Scald(FDragon& Foe, float Dt) const
{
	if (!bBreathing) return false;
	const FVec To = Foe.Pos - Mouth(); const float D = To.Length(); if ((bScorching && D > (Hit-Mouth()).Length()+2.f) || D > 85.f || To.Dot(Aim) < D * 0.965f) return false; Foe.Harm(21.f * Dt); return true;
}
// circles, picks a company, makes one burning pass and climbs away. Badly hurt, it hides in the cloud; what it cannot see it looks for where it saw it last
void FDragon::Pilot(FBattle& Battle, float Dt, FDragon& Foe, bool bFoeIsPlayer)
{
	Clock -= Dt; const float Flat = std::hypot(Goal.X - Pos.X, Goal.Z - Pos.Z); bool bAway = false;
	const float FoeFar = (Foe.Pos - Pos).Length(); const bool bSees = FoeFar < 30.f || (FoeFar < 700.f && std::exp(-CloudBetween(Pos, Foe.Pos, Battle.Time)) > .12f);
	if (bSees) { SeenAt = Foe.Pos + Foe.Vel; Lost = 0.f; } else Lost += Dt;
	if (Mode != EMode::Hide && Mode != EMode::Wait && Down <= 0.f && Foe.Down <= 0.f && Health < MaxHealth * .4f && bSees && FoeFar < 170.f)
	{
		const FVec Off = (Pos - Foe.Pos).Unit(); Mode = EMode::Hide; Clock = 16.f; Goal = {std::clamp(Pos.X + Off.X * 220.f, -RoamX, RoamX), .5f * (CloudBase + CloudTop), std::clamp(Pos.Z + Off.Z * 220.f, RoamZ0, RoamZ1)};
	}
	if (Mode == EMode::Wait) { const bool bHome = Side == Holder; Goal = {(bHome ? TownX : CampX) + std::sin(Battle.Time * 0.18f) * 170.f, bHome ? 125.f : 110.f, (bHome ? TownZ : CampZ) + std::cos(Battle.Time * 0.18f) * 150.f}; if (Battle.Time > 48.f + Side * 9.f) Mode = EMode::Climb; }
	else if (Mode == EMode::Climb)
	{
		if (Clock > 0.f && Flat < 40.f)
		{
			const float A = Yaw + 1.9f; Goal = {std::clamp(Pos.X + std::sin(A) * 220.f, -RoamX, RoamX), Goal.Y, std::clamp(Pos.Z + std::cos(A) * 220.f, RoamZ0, RoamZ1)};
		}
		else if (Clock <= 0.f)
		{
			// Prefer an approach with room to descend, priority targets near
			// a crossing, and a clear exit instead of firing into our own line.
			float Best=-1e6f;
			const FVec Nose=Heading(Yaw,0.f);
			Prey=Work=-1;
			for (int I=0; I<int(Battle.Companies.size()); ++I)
			{
				const FCompany& U=Battle.Companies[I];
				if (U.Side==Side || U.State>=EState::Rout || U.Alive<24) continue;
				const FVec Line{U.X-Pos.X,0,U.Z-Pos.Z};
				const float Range=Line.Length();
				float Score=U.Alive*.004f + .75f*Nose.Dot(Line.Unit()) - std::abs(Range-210.f)*.003f;
				if (Range<Pos.Y*.85f) Score-=1.35f;
				if (U.Arm==Bow) Score+=.32f;
				for (const auto& Point : Battle.Points)
					if (!Point.bFlooded && std::hypot(Point.X-U.X,Point.Z-U.Z)<Point.R+28.f) Score+=.62f;
				for (const auto& Ally : Battle.Companies)
					if (Ally.Side==Side && Ally.Alive>0 && std::hypot(Ally.X-U.X,Ally.Z-U.Z)<18.f) Score-=1.6f;
				Score+=Rand.Next()*.22f;
				if (Score>Best) { Prey=I; Best=Score; }
			}
			// Now and then it goes for one of the scorpions instead, while it is well enough to face them.
			if (Battle.Engines && Side!=Battle.Engines->Holder && Health>MaxHealth*.6f && Fuel>.5f && Rand.Next()<.3f)
			{
				float Nearest=620.f;
				for (int I=0; I<int(Battle.Engines->All.size()); ++I)
				{
					const FScorpion& S=Battle.Engines->All[I]; const float Range=(S.Deck-Pos).Length();
					if (S.State!=EEngine::Wrecked && Range>90.f && Range<Nearest) { Nearest=Range; Work=I; }
				}
			}
			// It goes up after a rider who fights from the clouds, though not every time.
			const bool bHigh=Foe.Pos.Y>200.f && !Foe.bGrounded && bFoeIsPlayer && FoeFar<460.f && Rand.Next()<.4f;
			if (Foe.Down<=0.f && Health>MaxHealth*.4f && bSees && (bHigh || (FoeFar<225.f && (Foe.bBreathing || Rand.Next()<(bFoeIsPlayer ? .5f : .3f)))))
				{ Mode=EMode::Duel; Clock=bHigh ? 24.f : 12.f; }
			else if ((Prey>=0 || Work>=0) && Fuel>.28f) { Mode=EMode::Dive; Clock=15.f+.05f*Pos.Y; MarkClock=0.f; }
			else Clock=3.f;
		}
	}
	else if (Mode == EMode::Dive)
	{
		if (Work>=0)
		{
			const FScorpion& S=Battle.Engines->All[Work];
			Mark=S.Deck+FVec{0,1.7f,0}; Goal=S.Deck+FVec{0,19.f,0};
			bAway=S.State==EEngine::Wrecked || Fuel<.045f || std::hypot(Mark.X-Pos.X,Mark.Z-Pos.Z)<26.f || Clock<=0.f;
		}
		else
		{
			// It looks at a man of the company, not at the empty middle of it.
			const FCompany& U=Battle.Companies[Prey]; MarkClock-=Dt;
			if (MarkClock<=0.f)
			{
				MarkClock=.35f; float Least=1e9f; Mark={U.X,HeightAt(U.X,U.Z)+1.f,U.Z};
				for (int I=U.First; I<U.First+U.Men; ++I) if (Battle.Dead[I]<=0.f && !Battle.Out[I])
				{
					const float Off=(Battle.X[I]-U.X)*(Battle.X[I]-U.X)+(Battle.Z[I]-U.Z)*(Battle.Z[I]-U.Z);
					if (Off<Least) { Least=Off; Mark={Battle.X[I]+.4f*Battle.VX[I],Battle.Y[I]+1.f,Battle.Z[I]+.4f*Battle.VZ[I]}; }
				}
			}
			Goal={Mark.X,HeightAt(Mark.X,Mark.Z)+17.f,Mark.Z};
			bAway=U.State>=EState::Rout || U.Alive<12 || Fuel<.045f || std::hypot(Mark.X-Pos.X,Mark.Z-Pos.Z)<24.f || Clock<=0.f;
		}
	}
	else if (Mode == EMode::Hide)
	{
		if (Flat < 50.f) { const float A = Rand.Next() * 6.2831853f; Goal.X = std::clamp(Pos.X + std::sin(A) * 190.f, -RoamX, RoamX); Goal.Z = std::clamp(Pos.Z + std::cos(A) * 190.f, RoamZ0, RoamZ1); }
		Health = std::min(MaxHealth * .62f, Health + 1.6f * Dt); if (Clock <= 0.f || Foe.Down > 0.f) { Mode = EMode::Climb; Clock = 1.f; }
	}
	else
	{
		const float Range=FoeFar;
		if (bSees) Goal=Foe.Pos+Foe.Vel*std::clamp(Range/(Speed+25.f),.15f,1.55f); else Goal=SeenAt;
		bAway=Range<15.f || Clock<=0.f || Foe.Down>0.f || Fuel<.02f || Lost>6.f;
	}
	if (bAway) { const float A = Rand.Next() * 6.2831853f; Goal = {std::clamp(Pos.X + std::sin(A) * 260.f, -RoamX, RoamX), 95.f + Rand.Next() * 50.f, std::clamp(Pos.Z + std::cos(A) * 260.f, RoamZ0, RoamZ1)}; Mode = EMode::Climb; Clock = 14.f + Rand.Next() * 6.f; if (Rand.Next() < .4f) { Goal.Y = CloudBase + 30.f + Rand.Next() * (CloudTop - CloudBase); Clock += 5.f; } }      // a long turn between passes, so that the men below decide the day
	const FVec To = Goal - Pos; const float D = std::max(0.01f, To.Length()), Ahead = Heading(Yaw, Pitch).Dot(To) / D; bool bFire = false; Aim = Heading(Yaw, Pitch);
	if (Mode == EMode::Dive)
	{
		// The stream sags on its way, so it is thrown higher than the mark. It is kept back while a rise or a house would take it.
		const FVec M = Mouth(); const float Far = (Mark - M).Length(); FVec Jet = Mark - M; Jet.Y += .0016f * std::min(95.f * 95.f, Far * Far); Aim = Jet.Unit();
		bFire = Far < 88.f && Aim.Dot(Heading(Yaw, Pitch)) > 0.72f;
		for (float S = 6.f; bFire && S < Far - (Work >= 0 ? 14.f : 6.f); S += 5.f) { const FVec P = M + Aim * S - FVec{0, .0016f * S * S, 0}; if (P.Y < std::max(HeightAt(P.X, P.Z), Town::RoofAt(P.X, P.Z) - 3.f)) bFire = false; }
	}
	else if (Mode == EMode::Duel) { bFire = bSees && D < 75.f && Ahead > 0.9f; Aim = (Foe.Pos - Mouth()).Unit(); }
	float WantYaw = std::atan2(To.X, To.Z), WantPitch = std::atan2(To.Y, std::hypot(To.X, To.Z)), Throttle = Mode == EMode::Dive ? 0.75f : Mode == EMode::Hide ? 1.1f : 0.55f;
	if (Battle.Engines && Battle.Engines->Evade(*this, WantYaw, WantPitch)) Throttle = std::max(Throttle, 1.f);      // a bolt is coming
	Fly(Battle, Dt, WantYaw, WantPitch, Throttle, bFire, false); Scald(Foe, Dt);
}

// ---------------------------------------------------------------- on foot
FFighter::FFighter(FBattle& InBattle, const FHero& InHero) : Hero(InHero), Battle(InBattle)
{
	Battle.PlayerKills = 0; Battle.Archery = FArchery{}; Battle.Champion(Hero.Side * 4 + int(Hero.Kind), Hero.Side);      // the siege has a cast of its own, so it goes by side and arm
	Battle.OnPlayerHit = [this](float Damage, float DirX, float DirZ) {
		if (DirX != 0.f || DirZ != 0.f) HitFrom = std::atan2(-DirX, -DirZ);
		const float Facing=-(DirX*std::sin(LookYaw)+DirZ*std::cos(LookYaw));
		const EBlow Result = Struck(Damage,Facing);
		if (Result==EBlow::Evaded) return Result;
		if (Result!=EBlow::Landed) { PendingGuard=true; GuardRecoil=Result==EBlow::Turned ? .85f : 1.f; }
		if (Result != EBlow::Turned && Dodge <= .25f && Dead == 0.f)
		{
			const float Impulse = std::clamp(Damage * 9.f, 0.f, 3.f) * (Result == EBlow::Blocked ? .28f : 1.f);
			VX += DirX * Impulse; VZ += DirZ * Impulse;
		}
		return Result;
	};
	Spawn();
}
void FFighter::Spawn()
{
	GuardBreak=Riposte=ParryRest=BufferedCut=BufferedDodge=0.f; Battle.Archery.Fallen();
	Sweep={}; LastHits={}; Battle.Taken[Battle.Player]={};
	FreshGuard=Counter=HeldAttack=false;
	Battle.Arm[Battle.Player]=Hero.Kind==EHeroKind::Bow ? Bow : Hero.Kind==EHeroKind::Spear ? Spear : Blade;
	// Step out in front of a company where the fighting is or will be, looking the way it looks.
	const FCompany* Best = nullptr; float Score = 1e9f;
	for (const FCompany& U : Battle.Companies) if (U.Side == Hero.Side && U.State < EState::Rout && U.Alive > 40 && !U.bFalling) { const float S = std::min(U.Distance, 400.f) + std::fabs(U.X) * .5f - U.Z * Armies[U.Side].Dir * .4f + (U.State == EState::Melee ? 25.f : 0.f); if (S < Score) { Score = S; Best = &U; } }
	const float Way = Best ? Best->Yaw : Armies[Hero.Side].Dir > 0.f ? 0.f : 2.f * HalfPi, Ahead = Best && Best->State == EState::Melee ? -9.f : 9.5f;
	Pos.X = (Best ? Best->X : 0.f) + std::sin(Way) * Ahead; Pos.Z = (Best ? Best->Z : Hero.Side == Holder ? 540.f : 370.f) + std::cos(Way) * Ahead; LookYaw = Yaw = Way; LookPitch = -.1f;
	for (int I = 0; I < 6 && Town::Push(Pos.X, Pos.Z, .5f, Battle.Open()); ++I) {}
	Ground::Clear(Pos.X, Pos.Z, .4f);
	PendingGuard=false; StrikeBrake=GuardRecoil=0.f; Health = Hero.Health; Stamina = 1.f; Dead = Attack = Draw = Dodge = VX = VZ = 0;
	Guard = GuardFor = Rest = Phase = Amp = 0.f; SinceHit = 9; Wait = 0; Sync();
    if(Battle.Story) Battle.Story->Spawn(*this);
}
void FFighter::Sync() { Battle.Presence(Pos.X, Pos.Z, 1.f - Health / Hero.Health, Dead <= 0.f); Pos.Y = HeightAt(Pos.X, Pos.Z); Battle.PlacePlayer(Pos.X, Pos.Z, Hero.Side); }
EBlow FFighter::Struck(float Damage,float Facing)
{
	if (Dead > 0.f || Dodge > 0.25f) return EBlow::Evaded;
	// A board covers a wider arc than a haft. Undirected hazards like
	// fire and drowning have no incoming blade to turn aside.
	const bool Cover=GuardFor>0.f && Hero.Kind!=EHeroKind::Bow && Facing>(Hero.Kind==EHeroKind::Blade ? .23f : .42f);
	if (Cover && FreshGuard && GuardFor<.19f && Facing>.53f && Stamina>.05f)
	{
		FreshGuard=false;
		bBlocked=true;
		Shake=std::max(Shake,.18f);
		Stamina=std::min(1.f,Stamina+.12f);
		Riposte=.46f;
		return EBlow::Turned;
	}
	EBlow Result = EBlow::Landed;
	if (Cover && Guard>.5f)
	{
		const bool Shield=Hero.Kind==EHeroKind::Blade;
		const float Cost=(Shield ? .075f : .105f)*std::clamp(Damage*10.f,.5f,2.f)*(1.f+.5f*(1.f-Facing));
		if (Stamina>=Cost)
		{
			Stamina-=Cost;
			Damage*=Shield ? .08f : .35f;
			bBlocked=true;
			Result=EBlow::Blocked;
			Shake=std::max(Shake,.12f);
		}
		else
		{
			Stamina=Guard=GuardFor=Riposte=Battle.Ready[Battle.Player]=0.f;
			bBlocked=PendingGuard=FreshGuard=false;
			GuardBreak=.48f;
			ParryRest=GuardBreak+.2f;
			GuardRecoil=1.f;
			Shake=std::max(Shake,.28f);
		}
	}
	else Riposte=0.f;
	Health -= Damage * 100.f; SinceHit = 0; Hurt = std::min(1.f, Hurt + Damage * 4.f); Shake = std::max(Shake, Damage * 2.f);
	if (Health <= 0.f) { Health = 0; Dead = 0.001f; Wait = 5.f; ++Falls; Battle.Presence(Pos.X, Pos.Z, 1.f, false); Battle.RemovePlayer(); Battle.Drain(Hero.Side, 2.5f / (1.f + .35f * float(Falls - 1))); }      // the first fall shocks them most: a long siege is not lost by one man falling often
	return Result;
}
void FFighter::HoldBow(const FHeroInput& In, float Dt, bool bCan)
{
	FArchery& Bow = Battle.Archery; if (In.bFlame && bCan) Bow.Press(); Bow.Step(Dt);
	if (!In.bAttack) return;      // the frame in which he lets go is aimed as it was seen
	Bow.Hold(bCan && Draw >= 1.f, In.Sway, Dt, LookYaw, LookPitch); LookYaw = WrapAngle(LookYaw); LookPitch = std::clamp(LookPitch, -1.2f, .75f);
}
void FFighter::LooseBow(const FVec& From, const FVec& Way, const FVec& Look, float Pull, FDragon& EnemyDragon)
{
	FArchery& Bow = Battle.Archery; const float Might = Bow.Might(); const int Keen = Bow.Level();
	const int Which = Battle.Shoot(From.X, From.Y, From.Z, Way.X, Way.Y, Way.Z, Hero.Side, Hero.Damage * (.4f + .6f * Pull) * Might, true, Keen, Bow.Loosed());
	// A dragon is as good as hit when he looks at it: the arrow itself would pass through the drawing of it.
	const bool bThere = EnemyDragon.Down <= 0.f && !(Battle.Story && !Battle.Story->Sky[size_t(EnemyDragon.Side)].Flying);
	const FVec To = EnemyDragon.Pos - Pos; const float Far = To.Length();
	if (bThere && Far < 190.f && To.Dot(Look) > Far * std::cos(std::min(.2f, 5.f / std::max(1.f, Far)))) { EnemyDragon.Harm(9.f * Pull * Might); Bow.Hit(false); Battle.Arrows.Told[size_t(Which)] = 1; }
}
void FFighter::Update(float Dt, const FHeroInput& In, FDragon& EnemyDragon)
{
	GuardRecoil*=std::exp(-12.f*Dt);
	bBlocked=PendingGuard; PendingGuard=false; bLanded=bLoosed=false; Shake = std::max(0.f, Shake - Dt * 1.6f); Hurt = std::max(0.f, Hurt - Dt * 1.3f); LookYaw = WrapAngle(LookYaw + In.LookYaw); LookPitch = std::clamp(LookPitch + In.LookPitch, -1.2f, 0.75f);
	if (Dead > 0.f) { Dead = std::min(1.f, Dead + Dt * 1.5f); Wait -= Dt; if (Wait <= 0.f) Spawn(); return; }
	const float Strength = std::min(1.f, std::hypot(In.Forward, In.Right));
	const bool bBow = Hero.Kind == EHeroKind::Bow, bMoving = Strength > .001f;
	GuardBreak=std::max(0.f,GuardBreak-Dt);
	const bool bBlock = In.bGuard && !bBow && Attack == 0.f && Dodge <= 0.f && GuardBreak==0.f;
	ParryRest=std::max(0.f,ParryRest-Dt);
	Riposte=std::max(0.f,Riposte-Dt);
	if (bBlock && GuardFor==0.f)
	{
		FreshGuard=ParryRest<=0.f;
		ParryRest=.36f;
	}
	// Remember a press during the very end of a recovery. A release
	// after holding to repeat attacks should never queue another cut.
	BufferedCut=In.bAttack && !HeldAttack && !bBow ? .125f : std::max(0.f,BufferedCut-Dt);
	HeldAttack=In.bAttack;
	BufferedDodge=In.bDodge && Draw<=0.f ? .14f : std::max(0.f,BufferedDodge-Dt);
	const bool bRun = In.bRun && bMoving && !bBlock && Draw == 0.f && Attack == 0.f && Dodge <= 0.f;
	// Ease out of a sprint as stamina runs low, without toggling gait every frame.
    const float Reserve=std::clamp((Stamina-.03f)/.19f,0.f,1.f);
    const float Sprint=bRun ? Reserve*Reserve*(3.f-2.f*Reserve) : 0.f;
    GuardFor = bBlock ? GuardFor + Dt : 0.f; SinceHit += Dt; if (SinceHit > 6.f) Health = std::min(Hero.Health, Health + Dt * 7.f); Guard = Toward(Guard, bBlock || (bBow && Draw > 0.f) ? 1.f : 0.f, 14.f, Dt); Stamina = std::clamp(Stamina + Dt * (bRun ? .055f-.185f*Sprint : bBlock ? 0.05f : 0.24f), 0.f, 1.f);
	const float S = std::sin(LookYaw), C = std::cos(LookYaw); float WX = S * In.Forward - C * In.Right, WZ = C * In.Forward + S * In.Right; const float L = std::max(1e-3f, std::hypot(WX, WZ)); WX /= L; WZ /= L;
	if (BufferedDodge>0.f && Dodge <= 0.f && Stamina > 0.2f && Attack == 0.f && Draw == 0.f)
	{
		BufferedDodge=BufferedCut=Riposte=GuardFor=0.f;
		Dodge = 0.5f; Stamina -= 0.2f; DodgeX = bMoving ? WX : -S; DodgeZ = bMoving ? WZ : -C;
	}
	float Speed = bMoving ? Hero.Speed * (bRun ? .85f+.60f*Sprint : bBlock || Draw > 0.f ? 0.45f : Attack > 0.f ? 0.5f : 0.85f) : 0.f; const float Wade = Battle.Tide - Pos.Y; if (Wade > 0.3f) Speed *= std::max(0.35f, 1.f - (Wade - 0.3f) * 0.5f); if (Wade > 1.6f) Struck(Dt * 0.15f); if (Dead > 0.f) return;
	// Preserve analogue stick magnitude while capping diagonal keyboard travel.
	Speed *= Strength;
	const bool bDodging = Dodge > 0.f;
	if (bDodging)
	{
		// Push off, travel, then plant the trailing foot before control returns.
		const float T = std::clamp(1.f - Dodge * 2.f + Dt, 0.f, 1.f);
		Dodge = std::max(0.f, Dodge - Dt);
		WX = DodgeX; WZ = DodgeZ;
		Speed = 11.5f * std::sin(T * 3.14159265f) / (1.f + std::max(0.f, Wade) * .7f);
	}
	if(Battle.Story && Battle.Story->Mounted) Speed*=2.05f;
    if(!Battle.Story || Battle.Story->Feet[Battle.Player].Deck==EDeck::Ground) Speed *= SlopeSpeed(HeightAt(Pos.X + WX * 1.5f, Pos.Z + WZ * 1.5f) - Pos.Y);
	const float AlongInput=WX*VX+WZ*VZ;
    const float Drive = bDodging ? 27.f : !bMoving ? 16.f : AlongInput<0.f ? 13.f : 10.f;
    // Plant before a sharp change of direction, instead of sliding sideways at full pace.
    if (bMoving && !bDodging && AlongInput<0.f) Speed*=std::clamp(1.f+.11f*AlongInput,.38f,1.f);
	VX = Toward(VX, WX * Speed, Drive, Dt); VZ = Toward(VZ, WZ * Speed, Drive, Dt);
	const FVec Old = Pos;
	// Contact impulses are per second, independent of display refresh rate.
	const float AtX = Pos.X + VX * Dt, AtZ = Pos.Z + VZ * Dt;
	float OutX = 0.f, OutZ = 0.f;
	// A shield projects beyond a fighter's body. Allow shoulder-to-
	// shoulder allies but leave room for both guards in a frontal duel.
	Battle.Near(AtX, AtZ, 1.62f, [&](int K, float D) {
		if (K == Battle.Player || Battle.Act[K] == EAct::Down || (Battle.Story && std::abs(Battle.Y[K]-Pos.Y)>1.6f)) return;
		const float Q=std::sqrt(D);
		float Gap=.8f;
		if (Battle.Side[K]!=Hero.Side && Battle.Arm[K]!=Bow)
		{
			const float Front=(std::sin(Battle.Yaw[K])*(AtX-Battle.X[K])
				+std::cos(Battle.Yaw[K])*(AtZ-Battle.Z[K]))/std::max(Q,.001f);
			Gap+=(Hero.Kind==EHeroKind::Bow ? .29f : .54f)*std::clamp(Front,0.f,1.f);
		}
		// Someone crossing our guard side can walk through the board
		// without ever facing us. Include our own forward arc and brake
		// the approaching pair along the normal, keeping tangential speed.
		if (!bBow && Q>.001f)
		{
			const float NX=(Battle.X[K]-AtX)/Q, NZ=(Battle.Z[K]-AtZ)/Q;
			const float Facing=NX*S+NZ*C, Left=NX*C-NZ*S;
			const float Cover=std::clamp((Facing+.24f*Left-.2f)*1.55f,0.f,1.f);
			Gap=std::max(Gap,.8f+Cover*(.54f+.08f*Guard));
			const float Approach=(VX-Battle.VX[K])*NX+(VZ-Battle.VZ[K])*NZ;
			const float Stop=std::clamp(1.f+(Gap-Q)/.20f,0.f,1.f);
			const float Brake=std::max(0.f,Approach)*Stop*Cover*(1.f-std::exp(-22.f*Dt));
			Battle.VX[K]+=NX*Brake*.54f;
			Battle.VZ[K]+=NZ*Brake*.54f;
			OutX-=NX*Brake*.46f/std::max(.01f,95.f*Dt);
			OutZ-=NZ*Brake*.46f/std::max(.01f,95.f*Dt);
		}
		if (Q>=Gap) return;
		const float P=(Gap-Q)/std::max(Q,.001f);
		const float A = Q < .001f ? (K & 1 ? .8f : -.8f) : (AtX - Battle.X[K]) * P;
		const float B = (AtZ - Battle.Z[K]) * P;
		OutX += A; OutZ += B;
		Battle.VX[K] -= A * 55.f * Dt; Battle.VZ[K] -= B * 55.f * Dt;
	});
	const float Contact = std::min(95.f * Dt, 3.f / std::max(.001f, std::hypot(OutX, OutZ)));
	VX += OutX * Contact; VZ += OutZ * Contact;
	if(Battle.Story) Battle.Story->Move(Battle.Player,Pos.X,Pos.Y,Pos.Z,VX,VZ,Dt);
	else if (Battle.Storm.Player(Battle, In.Forward, LookYaw, Dt, Pos.X, Pos.Y, Pos.Z)) { VX = VZ = Attack = Draw = 0.f; }
    else MoveOnGround(Pos.X, Pos.Y, Pos.Z, VX, VZ, Dt, .4f, HalfW - 90.f, FieldZ0 + 8.f, FieldZ1 - 8.f, Battle.Open());
	Battle.PlacePlayer(Pos.X, Pos.Z, Hero.Side);
    if(Battle.Story || Battle.Climbing(Battle.Player)) Battle.Y[Battle.Player]=Pos.Y;
	Battle.Presence(Pos.X, Pos.Z, 1.f - Health / Hero.Health, true);
	const float Across=std::abs(VX*C-VZ*S), Along=std::abs(VX*S+VZ*C);
	const float GuardStride=(Guard>.05f || Attack>0.f || Draw>0.f) ? .68f-.16f*Across/(Along+Across+.0001f) : 0.f;
	AdvanceGait(Phase,Amp,bDodging ? 0.f : (Pos-Old).Length(),Dt,1.f-std::exp(-Dt*12.f),GuardStride);
	const float Face = Attack > 0.f || bDodging || bBlock || Draw > 0.f || (bBow && In.bGuard) ? LookYaw :
		bMoving && VX*VX + VZ*VZ > .25f ? std::atan2(VX, VZ) : Yaw;
	const float TurnLimit=(Attack>0.f || bBlock || bDodging || Draw>0.f ? 15.f : 8.2f)*Dt;
    Yaw += std::clamp(WrapAngle(Face-Yaw)*(1.f-std::exp(-13.f*Dt)),-TurnLimit,TurnLimit);
	Battle.Yaw[Battle.Player]=LookYaw;
	Battle.VX[Battle.Player]=VX;
	Battle.VZ[Battle.Player]=VZ;
	Battle.Ready[Battle.Player]=bBlock && !bDodging ? Guard : 0.f;
	const FVec ToDragon = EnemyDragon.Pos - Pos;
	if (bBow) HoldBow(In, Dt, !Battle.Climbing(Battle.Player));
	if (bDodging) return;
	if (bBow)
	{
		Wait -= Dt; if (In.bAttack && Wait <= 0.f) { Draw = std::min(1.f, Draw + Dt / Hero.Swing); return; } if (Draw <= 0.f) return;
		const float P = Draw; Draw = 0; if (P < 0.25f) return; Wait = 0.25f; bLoosed = true; const float Fast = 34.f + P * 56.f;
		// The middle of the screen picks the spot, wherever the camera stands. The shaft leaves the bow that is drawn there and is
		// lifted just enough to come down on it.
		const FVec D = In.bEye ? In.View : Heading(LookYaw, LookPitch), Eye = In.bEye ? In.Eye : Pos + FVec{0, 1.65f, 0}, Up = Heading(LookYaw, LookPitch + 1.5707963f), Left{C, 0, -S};
		const float Past = std::max(0.f, (Pos - Eye).Dot(D)) + .5f;      // nothing between the camera and his back counts
		const FVec Spot = Eye + D * (Past + Battle.Sight(Eye + D * Past, D, 240.f, Hero.Side));
		const bool bOwnEyes = std::hypot(Eye.X - Pos.X, Eye.Z - Pos.Z) < .5f;
		const FVec From = bOwnEyes ? Eye + D * .8f + Left * .034f - Up * .083f : Pos + FVec{0, 1.18f, 0} + D * .75f + Up * .43f;
		const FVec V = FBattle::Lob(From, Spot, Fast);
		LooseBow(From, V, D, P, EnemyDragon); return;
	}
	if (Attack > 0.f)
	{
		const float Was=Attack;
		const float Tempo=Counter ? 1.32f : Combo==1 ? 1.09f : Combo==2 ? .83f : 1.f;
		const float Load=std::min(StrikeBrake,Dt);
		StrikeBrake-=Load;
		Attack+=(Dt-.79f*Load)*Tempo/Hero.Swing;
		const bool bHeavy=Combo==2, BladeAttack=Hero.Kind==EHeroKind::Blade;
		const float Range=std::min(Hero.Range,BladeAttack ? 1.95f : 3.02f)*(bHeavy ? 1.08f : 1.f);
		const float Arc=Hero.ArcHalf*(bHeavy && BladeAttack ? 1.35f : 1.f);
		if (Was<.19f && Attack>=.19f) Battle.Telegraph(LookYaw,Range,Arc,Combo,(.48f-Attack)*Hero.Swing/Tempo);
		if (Sweep.Advance(Was,Attack))
		{
			const FHits Hits=Battle.Arc(Pos.X,Pos.Z,Yaw,Range,Arc,Hero.Damage*(bHeavy ? 1.5f : Counter ? 1.24f : 1.f),Hero.Side,bHeavy ? 4.5f : 3.f,&Sweep);
			LastHits.Struck+=Hits.Struck;
			LastHits.Killed+=Hits.Killed;
			LastHits.Caught|=Hits.Caught;
			bLanded=Hits.Struck>0;
			if (bLanded)
			{
				StrikeBrake=LastHits.Caught ? .078f : bHeavy ? .061f : .044f;
				const float Kick=LastHits.Caught ? .98f : .48f;
				VX-=S*Kick; VZ-=C*Kick;
				Shake=std::max(Shake,.1f+.05f*LastHits.Struck);
			}
		}
		if (Was<.48f && Attack>=.48f && !Sweep.Stopped && std::hypot(ToDragon.X,ToDragon.Z)<8.5f && ToDragon.Y<7.f && ToDragon.X*S+ToDragon.Z*C>0.f)
			EnemyDragon.Harm(7.f);
		if (Attack >= 1.f) { Attack = 0; Rest = 0.45f; } return;
	}
	Rest -= Dt;
	if ((In.bAttack || BufferedCut>0.f) && Stamina>.06f && Dodge<=0.f && GuardBreak==0.f)
	{
		Counter=Riposte>0.f;
		Combo=Counter ? 1 : Rest>0.f ? (Combo+1)%3 : 0;
		Sweep={};
		Sweep.Move=Combo+(Hero.Kind==EHeroKind::Spear ? 3 : 0);
		LastHits={};
		Riposte=GuardFor=BufferedCut=Battle.Ready[Battle.Player]=0.f;
		Attack=.001f;
		Stamina-=.055f;
		VX+=S*3.f; VZ+=C*3.f;
	}
}
}
