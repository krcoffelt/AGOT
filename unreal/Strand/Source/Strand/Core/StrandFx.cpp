#include "StrandFx.h"
#include "StrandDragonfire.h"
#include "StrandSiege.h"
#include "StrandPlanSites.h"
#include "StrandScorpion.h"
#include "StrandClaws.h"
#include <algorithm>
#include <cmath>
#if __has_include("StrandGround.h")
#include "StrandGround.h"
#endif
#ifndef STRAND_GROUND_HAS_WATER  // The landmark grid alone doesn't provide water or wetness queries.
namespace Strand { static float WaterAt(float, float, float Tide) { return Tide; } static float GroundWet(float X, float Z, float Tide) { const float T = std::clamp((Tide + 2.6f - HeightAt(X, Z)) / 2.35f, 0.f, 1.f); return T * T * (3.f - 2.f * T); } }
#endif

namespace Strand
{
namespace
{
constexpr size_t MaxBeds = 110;
float Ramp(float A, float B, float V) { const float T = std::clamp((V - A) / (B - A), 0.f, 1.f); return T * T * (3.f - 2.f * T); }
float Surface(const FBattle& B, float X, float Z) { return std::max(HeightAt(X, Z), WaterAt(X, Z, B.Tide)); }
bool Afloat(const FBattle& B, float X, float Z, float Deep) { return WaterAt(X, Z, B.Tide) - HeightAt(X, Z) > Deep; }
}

FVec FCard::Where(float T) const
{
	const float A = std::max(0.f, T - Birth), K = Drag > 0.01f ? (1.f - std::exp(-Drag * A)) / Drag : A; FVec P = At + Vel * K; P.Y += 0.5f * Lift * A * A;
	P.Y = std::max(P.Y, Floor + Size(T) * (Look == ELook::Burst ? 0.22f : 0.f)); return P;
}
float FCard::Size(float T) const { return Size0 + (Size1 - Size0) * std::sqrt(std::clamp((T - Birth) / Life, 0.f, 1.f)); }

void FFx::Reset()
{
	Timber.clear();
	SeenBreaches = -1;
	for (auto& N : New) N.clear(); Marks.clear(); Glows.clear(); Burning.clear(); WasPhase.clear(); WasDead.clear(); Fires.clear(); NextFire = OwedDust = OwedVeil = 0; OwedCamp.clear(); OwedHaze = OwedMist = 0; bFirstMist = true; OwedPall = 0; OwedTown.clear(); Town.Reset(); OwedSmoke = OwedWind = Heat = WasFlap = NextBed = {}; Jets = {}; SiegeDue = {}; Hearth.clear();
}
int FFx::Place(size_t Sheet, const FCard& C)
{
	std::vector<float>& E = Ends[Sheet]; const int N = Room[Sheet]; E.resize(size_t(N), 0.f); const int Low = Sheet == size_t(ESheet::Fire) ? JetSlots : 0; int At = std::max(Low, NextSlot[Sheet]);
	for (int Try = 0; Try < 200 && E[size_t(At)] > Now; ++Try) At = At + 1 < N ? At + 1 : Low;
	E[size_t(At)] = C.Birth + C.Life; NextSlot[Sheet] = (At + 1) % N; return At;
}
FVec FFx::Ball(float R) { FVec V; do V = {Roll(-1, 1), Roll(-1, 1), Roll(-1, 1)}; while (V.Dot(V) > 1.f); return V * R; }

// ---------------------------------------------------------------- dragonfire
// The jet is laid anew in every frame along the curve from the jaws to where the breath hits, so that it is one stream at any speed and in any turn.
// Its cards run along the curve in a circle: one that arrives starts again at the jaws. Each also carries its true speed, so that it stays in place
// on the curve when the graphics card gets it a frame late.
void FFx::Stream(const FBattle& B, const FDragon& D, int S, float Dt)
{
	constexpr float Swell = 0.14f, Fade = 0.16f;      // seconds in which the breath gathers its full strength, and in which it dies down at the jaws
	FJet& J = Jets[S]; const FVec M = D.Mouth(), Want = D.Hit - M; const float Wide = S ? 1.2f : 1.f;
	if (D.bBreathing)
	{
		if (!J.bBlowing && (!J.bOn || Now - J.End > Fade)) { J.Start = Now; J.Run = Want; J.Aim = D.Aim; J.Bow = {}; }      // caught again before it has died down, it goes on
		if (Dt > 0.f) { FVec Swing = (D.Aim - J.Aim) * (1.f / Dt); if (const float L = Swing.Length(); L > 1.5f) Swing = Swing * (1.5f / L); J.Bow = J.Bow + (Swing - J.Bow) * std::min(1.f, Dt * 5.f); J.Aim = D.Aim; }
		J.Run = Want; J.End = 1e9f; J.bOn = true; J.Force = 0.72f + 0.28f * std::clamp(D.Fuel * 4.f, 0.f, 1.f);      // the last of the fire comes out weaker
	}
	else if (J.bBlowing) J.End = Now;
	J.bBlowing = D.bBreathing; if (J.bOn && Now - J.End > Fade + 1.2f * J.Flight) J.bOn = false;
	for (FCard& C : J.Cards) { C = {}; C.Look = ELook::Burst; C.Birth = -1e6f; } if (!J.bOn) return;
	if (Now - J.End < Fade) { J.From = M; J.Vel = D.Vel; } else J.From = J.From + J.Vel * Dt;      // once it has died down, the last of it flies on
	const float Reach = J.Run.Length(), Full = std::clamp(Reach / 60.f, 0.45f, 1.1f) * Wide; J.Flight = Dragonfire::Travel(Reach); J.Flow = std::fmod(J.Flow + Dt / J.Flight, 4096.f);
	const auto Hash = [](int K, int N) { const float V = std::sin(float(K) * 12.9898f + float(N % 4096) * 78.233f) * 43758.547f; return V - std::floor(V); };
	struct FLayer { int Count; float First, Length, Loose, Size0, Size1, Life, Power; };
	// a bright, close-packed throat at the jaws, the white hot core, and rolling fire around it that opens a little way out
	const FLayer Layers[] = {{30, 0.f, 0.125f, 0.36f, 1.18f, 3.35f, 1.85f, 1.12f}, {58, 0.f, 1.f, 0.39f, 2.65f, 9.4f * Full, 1.18f, 1.f}, {30, 0.14f, 0.86f, 2.4f * Full, 2.2f, 13.f * Full, 1.08f, 0.66f}};
	int Slot = 0;
	for (const FLayer& L : Layers) for (int I = 0; I < L.Count; ++I, ++Slot)
	{
		const float Phase = float(I) / float(L.Count) + J.Flow / L.Length; const int Round = int(std::floor(Phase)); const float Past = (Phase - float(Round)) * L.Length, Q = L.First + Past;
		const float Left = Now - Q * J.Flight, Power = J.Force * Ramp(0.f, Swell, Left - J.Start) * (1.f - Ramp(0.f, Fade, Left - J.End)); if (Power < 0.03f) continue;      // as strong as the breath was when this part of it left the jaws
		const float Lot = Hash(Slot, Round), Lot2 = Hash(Slot + 151, Round), Lot3 = Hash(Slot + 307, Round), Loose = L.Loose * Q; const FVec Off{(Lot * 2.f - 1.f) * Loose, (Lot2 * 2.f - 1.f) * Loose + (L.First > 0.f ? 2.f * Past * Past : 0.f), (Lot3 * 2.f - 1.f) * Loose};
		const float Arc = Q*(1.f-Q);
        const float Bend = Dragonfire::Sag*std::min(J.Run.Dot(J.Run),Dragonfire::Range*Dragonfire::Range);
        const FVec Across{J.Aim.Z,0,-J.Aim.X};
        const float Roll = std::sin(21.f*Q-Now*16.f) + .45f*std::sin(44.f*Q-Now*23.f);
        const FVec P = J.From + J.Run*Q + FVec{0,Bend*Arc,0} + Across*(Arc*Full*Roll*2.f)
            - J.Bow*(Reach*J.Flight*.28f*Arc) + Off;      // it lags behind a turning head in the middle, but both ends are held
		const float Grown = 0.4f + 0.6f * Power, Age = Past * J.Flight; FCard& C = J.Cards[size_t(Slot)]; C.Life = J.Flight * L.Length * L.Life; C.Birth = Now - Age; C.Vel = J.Run * (1.f / J.Flight) + J.Vel; C.At = P - C.Vel * Age;
		C.Size0 = L.Size0 * (0.85f + 0.3f * Lot2) * Grown; C.Size1 = L.Size1 * (0.8f + 0.4f * Lot3) * Grown; C.Seed = Lot; C.Tint = float(S); C.Strength = L.Power * (0.88f + 0.24f * Lot2) * std::sqrt(Power); C.Floor = Surface(B, P.X, P.Z);
	}
}
void FFx::Breath(const FBattle& B, const FDragon& D, int S, float Dt)
{
	const FVec M = D.Mouth(); Stream(B, D, S, Dt);
	Heat[S] = std::clamp(Heat[S] + (D.bBreathing ? Dt * 6.f : -Dt * 3.f), 0.f, 1.f); if (!D.bBreathing) return;
	const float Tint = float(S), Reach = (D.Hit - M).Length(); const FVec Side = FVec{D.Aim.Z, 0, -D.Aim.X}.Unit();
	if (Rand.Next() < Dt * 60.f) { FCard C; C.Look = ELook::Burst; C.Birth = Now; C.At = M + D.Aim * 0.4f; C.Vel = D.Vel + D.Aim * 16.f; C.Life = 0.14f; C.Size0 = 1.1f; C.Size1 = 2.2f; C.Seed = Rand.Next(); C.Tint = Tint; C.Strength = 1.4f; Add(C); }
	// the fire burns out into dark smoke, which slows down and stays behind in the air
	for (OwedSmoke[S] += Dt * 22.f; OwedSmoke[S] >= 1.f; OwedSmoke[S] -= 1.f)
	{
		const float Q = Roll(.52f, 1.f); if (Now-Jets[S].Start<Q*Jets[S].Flight) continue; FCard C; C.Look = ELook::Smoke; C.Birth = Now; C.At = M + (D.Hit-M)*Q + Ball(1.45f) + FVec{0, 1.5f + 2.f * Q, 0}; C.Vel = D.Vel * 0.24f + D.Aim * 11.f + FVec{0, 3.f, 0} + Ball(2.f); C.Drag = 1.3f; C.Lift = 0.5f; C.Life = Roll(1.6f, 3.2f); C.Size0 = 2.4f + 1.5f * Q; C.Size1 = Roll(7.f, 12.f); C.Seed = Rand.Next(); C.Strength = 0.42f; Add(C);
	}
	if (!D.bScorching || Now - Jets[size_t(S)].Start < Jets[size_t(S)].Flight * 0.9f) return;      // the fire is still in the air
	if (!Town.Houses.empty()) Town.Scorch(D.Hit, 5.f);
	if (D.Hit.Y > Surface(B, D.Hit.X, D.Hit.Z) + 2.5f)      // a wall or a roof stopped it: the fire breaks over it, clings there and climbs, and none of it appears on the ground below
	{
		const FVec Out = FVec{-D.Aim.X, 0, -D.Aim.Z}.Unit();
		for (int I = 0, N = int(Dt * 46.f + Rand.Next()); I < N; ++I) { FCard C; C.Look = ELook::Burst; C.Birth = Now; C.At = D.Hit + Out * 0.6f + Ball(1.2f); C.Vel = Side * Roll(-15.f, 15.f) + Out * Roll(1.f, 6.f) + FVec{0, Roll(-3.f, 9.f), 0}; C.Drag = 2.6f; C.Lift = 4.f; C.Life = Roll(0.45f, 0.95f); C.Size0 = Roll(2.f, 3.4f); C.Size1 = Roll(4.5f, 8.f); C.Floor = Surface(B, D.Hit.X, D.Hit.Z); C.Seed = Rand.Next(); C.Tint = Tint; C.Strength = Roll(0.7f, 1.f); Add(C); }
		if (Now >= NextBed[S]) { NextBed[S] = Now + 0.16f; FCard C; C.Look = ELook::Flame; C.Birth = Now; C.Life = Roll(3.f, 6.f); C.At = D.Hit + Out * 0.4f + Side * Roll(-4.f, 4.f) + FVec{0, Roll(-0.8f, 0.2f), 0}; C.Size0 = Roll(2.f, 3.4f); C.Size1 = 0.8f; C.Seed = Rand.Next(); C.Tint = 1.f; C.Strength = 0.9f; Add(C); }
		if (Rand.Next() < Dt * 6.f) { FCard C; C.Look = ELook::Smoke; C.Birth = Now; C.At = D.Hit + Ball(2.f) + FVec{0, 2.f, 0}; C.Vel = {Roll(1.f, 2.f), Roll(3.f, 5.f), Roll(-0.8f, 0.f)}; C.Drag = 0.12f; C.Life = Roll(8.f, 12.f); C.Size0 = 3.5f; C.Size1 = Roll(15.f, 22.f); C.Seed = Rand.Next(); C.Strength = 0.6f; New[size_t(ESheet::Pall)].push_back(C); }
		return;
	}
	const float G = Surface(B, D.Hit.X, D.Hit.Z), Wet = GroundWet(D.Hit.X, D.Hit.Z, B.Tide); const bool bSea = Afloat(B, D.Hit.X, D.Hit.Z, 0.05f); const FVec Flat = FVec{D.Aim.X, 0, D.Aim.Z}.Unit();
	// where it lands the fire bursts forward and to both sides, along the ground
	for (int I = 0, N = int(Dt * 58.f + Rand.Next()); I < N; ++I)
	{
		const float A = Roll(-1.f, 1.f); FCard C; C.Look = ELook::Burst; C.Birth = Now; C.At = {D.Hit.X + Roll(-1.5f, 1.5f), G + 0.8f, D.Hit.Z + Roll(-1.5f, 1.5f)}; C.Vel = Flat * Roll(8.f, 32.f) + Side * (A * 21.f) + FVec{0, Roll(1.f, 8.f), 0}; C.Drag = 2.4f; C.Lift = 5.f; C.Life = Roll(0.7f, 1.5f); C.Size0 = Roll(3.f, 5.f); C.Size1 = Roll(8.f, 14.f); C.Floor = G; C.Seed = Rand.Next(); C.Tint = Tint; Add(C);
	}
	if (Rand.Next() < Dt * (Wet > 0.6f ? 26.f : 9.f)) { FCard C; C.Look = Wet > 0.6f ? ELook::Steam : ELook::Smoke; C.Birth = Now; C.At = D.Hit + Flat * Roll(-2.f, 8.f) + Side * Roll(-5.f, 5.f) + FVec{0, 2.f, 0}; C.Vel = {Roll(0.5f, 2.f), Roll(4.f, 8.f), Roll(-1.f, 1.f)}; C.Drag = 0.6f; C.Lift = 0.4f; C.Life = Roll(4.f, 7.f); C.Size0 = 4.f; C.Size1 = Roll(13.f, 21.f); C.Seed = Rand.Next(); C.Strength = Wet > 0.6f ? 0.5f : 0.8f; Add(C); }
	for (int I = 0, N = int(Dt * 90.f + Rand.Next()); I < N; ++I) { FCard C; C.Birth = Now; C.At = D.Hit + Ball(2.5f) + FVec{0, 1.f, 0}; C.Vel = Flat * Roll(2.f, 16.f) + Ball(9.f) + FVec{0, Roll(5.f, 14.f), 0}; C.Drag = 1.3f; C.Lift = Roll(-4.f, 1.5f); C.Life = Roll(0.8f, 2.6f); C.Size0 = Roll(0.05f, 0.11f); C.Size1 = 0.02f; C.Floor = G; C.Seed = Rand.Next(); C.Tint = Tint; New[size_t(ESheet::Spark)].push_back(C); }
	if (bSea) { if (Rand.Next() < Dt * 14.f) Splash(B, D.Hit, Flat, 2.4f); return; }      // nothing goes on burning on water
	if (Now >= NextBed[S])
	{
		NextBed[S] = Now + 0.045f; const FVec P{D.Hit.X + Flat.X * 2.f + Roll(-4.f, 4.f), 0, D.Hit.Z + Flat.Z * 2.f + Roll(-4.f, 4.f)}; int Close = 0; for (const FBed& Q : Burning) Close += std::hypot(Q.At.X - P.X, Q.At.Z - P.Z) < 1.9f; if (Close >= 2) return;
		FBed Q; Q.At = {P.X, HeightAt(P.X, P.Z), P.Z}; Q.Size = Roll(3.4f, 6.6f); Q.Birth = Now; Q.Life = Roll(7.f, 15.f) * (1.f - 0.6f * Wet); Q.Tint = Tint; Q.NextFlame = Now; Q.NextSmoke = Now + Roll(0.3f, 2.f); Q.NextCreep = Roll(0.7f, 1.6f); Q.Creeps = Wet > 0.5f ? 0 : 2; if (Burning.size() >= MaxBeds) Burning.erase(Burning.begin()); Burning.push_back(Q);
		Kindle(B, Q.At, Roll(120.f, 200.f), Roll(0.7f, 1.f));
		if (Close == 0) Marks.push_back({Q.At, Roll(5.5f, 8.f), Roll(0.f, 6.283f), Now, Tint, false});
	}
}
void FFx::Beds(const FBattle& B, const FVec& Eye)
{
	for (size_t I = Burning.size(); I-- > 0;)
	{
		FBed Q = Burning[I]; const float Age = (Now - Q.Birth) / Q.Life; if (Age >= 1.f || Afloat(B, Q.At.X, Q.At.Z, 0.05f)) { Burning.erase(Burning.begin() + long(I)); continue; }
		const float Far = (Q.At - Eye).Length(), Vigour = Ramp(-0.4f, 1.f, Now - Q.Birth) * (1.f - Age * Age);      // it takes a moment to catch and a long time to die
		if (Q.Creeps > 0 && Now - Q.Birth > Q.NextCreep)      // the fire eats into the grass around it, farthest where the wind drives it
		{
			--Q.Creeps; Q.NextCreep += Roll(0.8f, 1.8f); const float A = Roll(0.f, 6.2831853f); const FVec P{Q.At.X + std::cos(A) * Roll(2.f, 3.4f) + Roll(0.3f, 1.8f), 0, Q.At.Z + std::sin(A) * Roll(2.f, 3.4f) - Roll(0.f, 0.8f)}; bool bFree = Burning.size() < MaxBeds && GroundWet(P.X, P.Z, B.Tide) < 0.5f && !Afloat(B, P.X, P.Z, 0.f);
			for (const FBed& O : Burning) bFree &= std::hypot(O.At.X - P.X, O.At.Z - P.Z) > 1.7f; if (bFree) { FBed N = Q; N.At = {P.X, HeightAt(P.X, P.Z), P.Z}; N.Size = Q.Size * Roll(0.55f, 0.8f); N.Birth = Now; N.Life = Q.Life * Roll(0.55f, 0.85f); N.NextFlame = Now; N.NextSmoke = Now + Roll(1.f, 4.f); N.NextCreep = Roll(1.f, 2.2f); N.Creeps = std::max(0, Q.Creeps - 1); Burning.push_back(N); }
		}
		if (Now >= Q.NextFlame)      // each card burns for a while and is relit before it goes out
		{
			FCard C; C.Look = ELook::Flame; C.Birth = Now; C.Life = Roll(1.6f, 2.6f); C.Size0 = C.Size1 = Q.Size * (0.35f + 0.85f * Vigour) * Roll(0.75f, 1.25f); C.At = Q.At + FVec{Roll(-0.9f, 0.9f), 0, Roll(-0.9f, 0.9f)} * std::min(1.f, Q.Size / 3.f); C.Seed = Rand.Next(); C.Tint = Q.Tint; C.Strength = 0.5f + 0.5f * Vigour; Add(C); Q.NextFlame = Now + C.Life * 0.6f;
		}
		if (Now >= Q.NextSmoke)      // few and large, so that they join into one drifting bank and not into a row of balls
		{
			FCard C; C.Look = ELook::Smoke; C.Birth = Now; C.At = Q.At + FVec{0, Q.Size * 0.6f, 0}; C.Vel = {Roll(1.f, 2.f), Roll(1.4f, 2.8f), Roll(-0.9f, -0.1f)}; C.Drag = 0.1f; C.Life = Roll(8.f, 13.f); C.Size0 = 2.5f; C.Size1 = Roll(13.f, 21.f) * std::min(1.f, Q.Size / 1.8f); C.Seed = Rand.Next(); C.Strength = 0.4f * (0.4f + 0.6f * Vigour); New[size_t(ESheet::Pall)].push_back(C); Q.NextSmoke = Now + Roll(3.f, 5.5f) * (Far > 180.f ? 1.5f : 1.f);
		}
		Burning[I] = Q;
	}
}
// fire over an area: standing flames of mixed height, tongues that leap off them, sparks near the eye, and smoke that joins into one bank
void FFx::Blaze(FBlaze& Due, const FVec& At, float HalfX, float HalfZ, float High, float Fierce, float Flames, const FVec& Eye, float Dt,
                bool Grounded, FVec Along)
{
	if (Fierce <= 0.03f) return;
	const FVec Centre = Grounded ? At + FVec{0, HeightAt(At.X, At.Z), 0} : At;
	const float Far = (Centre - Eye).Length(), Big = 0.45f + 0.55f * Fierce;
	const auto Spot = [&](float Up) {
		const float U = Roll(-HalfX, HalfX), V = Roll(-HalfZ, HalfZ);
		const float X = At.X + Along.X*U - Along.Z*V, Z = At.Z + Along.Z*U + Along.X*V;
		return FVec{X, At.Y + Up + (Grounded ? HeightAt(X, Z) : 0.f), Z};
	};
	for (Due[0] += Dt * Flames * Big; Due[0] >= 1.f; Due[0] -= 1.f) { FCard C; C.Look = ELook::Flame; C.Birth = Now; C.Life = Roll(1.4f, 2.3f); C.At = Spot(-0.15f); C.Size0 = High * Roll(0.9f, 1.8f) * Big; C.Size1 = C.Size0 * Roll(0.85f, 1.25f); C.Seed = Rand.Next(); C.Tint = 1.f; C.Strength = 0.7f + 0.3f * Fierce; Add(C); }
	for (Due[1] += Dt * Flames * 0.25f * Big; Due[1] >= 1.f; Due[1] -= 1.f) { FCard C; C.Look = ELook::Burst; C.Birth = Now; C.Life = Roll(0.35f, 0.6f); C.At = Spot(High * Roll(0.1f, 0.3f)); C.Vel = {Roll(0.6f, 2.f), Roll(1.6f, 3.2f), Roll(-0.9f, 0.f)}; C.Drag = 0.3f; C.Lift = 1.8f; C.Size0 = High * Roll(0.3f, 0.45f) * Big; C.Size1 = High * Roll(0.55f, 0.9f) * Big; C.Seed = Rand.Next(); C.Tint = 1.f; C.Strength = 0.6f + 0.3f * Fierce; Add(C); }
	for (Due[2] += Dt * Flames * 0.22f * Big; Due[2] >= 1.f; Due[2] -= 1.f) { FCard C; C.Look = ELook::Smoke; C.Birth = Now; C.Life = Roll(9.f, 13.f); C.At = Spot(High * 0.6f); C.Vel = {Roll(1.5f, 2.6f), Roll(2.2f, 3.8f), Roll(-1.1f, -0.3f)}; C.Drag = 0.07f; C.Size0 = High * 1.3f; C.Size1 = Roll(17.f, 27.f) * Big; C.Seed = Rand.Next(); C.Strength = 0.4f * Big; New[size_t(ESheet::Pall)].push_back(C); }
	if (Far < 90.f) for (Due[3] += Dt * 7.f * Fierce; Due[3] >= 1.f; Due[3] -= 1.f) { FCard C; C.Birth = Now; C.At = Spot(1.f); C.Vel = FVec{Roll(0.8f, 3.f), Roll(2.5f, 6.5f), Roll(-1.5f, 0.3f)} + Ball(1.3f); C.Drag = 0.5f; C.Lift = Roll(-1.f, 0.8f); C.Life = Roll(1.4f, 3.4f); C.Size0 = Roll(0.04f, 0.09f); C.Size1 = 0.015f; C.Seed = Rand.Next(); C.Tint = 1.f; New[size_t(ESheet::Spark)].push_back(C); }
	if (Far < 160.f) Hearth.push_back({Centre + FVec{0, High * 0.5f, 0}, 26.f, 0.32f * Fierce * (0.86f + 0.14f * std::sin(Now * 11.f + At.X) * std::sin(Now * 17.f + At.Z)), 1.f});
}

FVec FFx::FTimber::Position(float Age) const
{
	FVec P = Origin + Velocity * Age;
	P.Y -= 4.905f * Age * Age;
	return P;
}

void FFx::Breach(int Portal, const FVec& Eye)
{
	const auto& Gate = Town::Portal[Portal];
	const bool Hot = Portal == Town::MainGate;
	const FVec In = Hot ? FVec{0,0,1} : FVec{1,0,0};
	const FVec Across{In.Z, 0, -In.X};
	const FVec Base{Gate.X, HeightAt(Gate.X, Gate.Z), Gate.Z};
	const float Far = (Eye - Base).Length();
	if (Far > 320.f) return;

	// The ram drives the smaller door inward. The burnt gate sheds embers on both sides.
	const float Scale = Hot ? 1.f : .72f;
	for (int I = 0; I < (Hot ? 10 : 6); ++I)
	{
		const float Side = I % 3 == 0 ? -1.f : 1.f;
		FCard C;
		C.Look = ELook::Dust;
		C.Birth = Now;
		C.At = Base + Across * Roll(-Gate.Half*.8f, Gate.Half*.8f) + FVec{0, Scale*Roll(.3f, 2.6f), 0};
		C.Vel = In * (Side*Roll(2.f, 6.f)) + FVec{0, Roll(.5f, 2.f), 0};
		C.Life = Roll(.75f, 1.65f);
		C.Drag = 1.8f;
		C.Size0 = .48f*Scale;
		C.Size1 = Roll(2.4f, 4.4f)*Scale;
		C.Seed = Rand.Next();
		C.Strength = .46f;
		Add(C);
		if (Hot && I < 4 && Far < 120.f) Sparks(C.At, In*Side + FVec{0,.6f,0}, 8, 9.f);
	}
	if (Far > 130.f) return;
	for (int I = 0; I < (Hot ? 16 : 12); ++I)
	{
		const float U = Roll(-.78f, .78f), Side = I % 4 == 0 ? -1.f : 1.f;
		FTimber T{};
		T.Birth = Now;
		T.Origin = Base + Across*(U*Gate.Half) + FVec{0, Scale*Roll(.9f, 4.6f), 0};
		T.Velocity = In*(Side*Roll(2.5f, 7.5f)) + Across*(U*1.5f) + FVec{0, Roll(.4f, 3.5f), 0};
		T.Length = Scale*Roll(.35f, 1.55f);
		T.Width = Roll(.08f, .18f);
		T.Yaw = Gate.Yaw + Roll(-28.f, 28.f);
		T.Spin = Roll(240.f, 680.f) * Side;
		// Estimate ground contact twice along the trajectory to follow the postern slope.
		T.Life = 0.f;
		for (int Pass = 0; Pass < 2; ++Pass)
		{
			const FVec P = T.Position(T.Life);
			const float Drop = std::max(0.f, T.Origin.Y - HeightAt(P.X, P.Z));
			T.Life = (T.Velocity.Y + std::sqrt(T.Velocity.Y*T.Velocity.Y + 19.62f*Drop)) / 9.81f;
		}
		Timber.push_back(T);
	}
}
// what the nine-phase siege has set alight: the ditch, the lanes of the town, the camp and the splintered gate
void FFx::SiegeFires(const FBattle& B, const FVec& Eye, float Dt)
{
	Hearth.clear();
	Timber.erase(std::remove_if(Timber.begin(), Timber.end(), [&](const FTimber& T){ return Now - T.Birth >= T.Life; }), Timber.end());
	if (!B.Story) return;
	const FSiege& T = *B.Story;
	const int Broken = (T.Broken ? 1 : 0) | (T.RamWork >= 1.f ? 2 : 0);
	// Both doors are permanent. Snapshot a late start without replaying old destruction.
	if (SeenBreaches < 0) SeenBreaches = Broken;
	if (Broken & ~SeenBreaches & 1) Breach(Town::MainGate, Eye);
	if (Broken & ~SeenBreaches & 2) Breach(Town::SideGate, Eye);
	SeenBreaches |= Broken;

	size_t K = 0;
	for (size_t J = 0; J < T.Trench.size(); ++J, ++K)
		Blaze(SiegeDue[K], {14.f * float(J) - 56.f, 0, Ditch}, 7.f, 1.1f, 3.6f, T.Trench[J].Heat, 6.5f, Eye, Dt, true);
	for (size_t J = 0; J < T.District.size(); ++J, ++K)
	{
		if (T.District[J] <= 0.f)
		{
			SiegeDue[K] = {};
			if (J == 2 || J == 4) SiegeDue[J == 2 ? 17 : 18] = {};
			continue;
		}
		const float High = 4.f + 2.5f*T.District[J], Fierce = .3f + .7f*T.District[J];
		const FVec P = Hearths[J];
		// The two inns enclose their hearths. Use the actual eaves of town_landmarks.py,
		// rotated with the survey, so smoke rises outside the walls and doors stay readable.
		if (J == 2 || J == 4)
		{
			const auto& Site = J == 2 ? Plan::BadgerSite : Plan::CaltropsSite;
			const FVec Along = J == 2 ? FVec{Site.C,0,Site.S} : FVec{-Site.S,0,Site.C};
			const FVec Out{-Along.Z, 0, Along.X};
			const float Roof = (J == 2 ? 5.9f : 7.6f)*Site.Scale;
			const FVec Centre{P.X, HeightAt(P.X,P.Z)+Roof, P.Z};
			const FVec Offset = Out*((J == 2 ? 6.1f : 5.3f)*Site.Scale);
			Blaze(SiegeDue[K], Centre+Offset, 3.6f, .32f, High*.78f, Fierce, 3.4f, Eye, Dt, false, Along);
			Blaze(SiegeDue[J == 2 ? 17 : 18], Centre-Offset, 3.6f, .32f, High*.78f, Fierce, 2.6f, Eye, Dt, false, Along);
		}
		else Blaze(SiegeDue[K], {P.X,1.f,P.Z}, 3.f, 2.f, High, Fierce, 6.f, Eye, Dt, true);
	}
	if (T.Camp) Blaze(SiegeDue[K], {38.f, 0, 408.f}, 34.f, 11.f, 4.2f, 1.f, 16.f, Eye, Dt, true);
	++K;
	if (T.Broken && T.Stage < 7) Blaze(SiegeDue[K], {0, 11.f, 633.f}, 3.2f, 0.7f, 1.7f, 0.6f, 4.f, Eye, Dt);
	std::sort(Hearth.begin(), Hearth.end(), [&](const FGlow& P, const FGlow& Q) { const FVec A = P.At - Eye, C = Q.At - Eye; return A.Dot(A) < C.Dot(C); }); if (Hearth.size() > 3) Hearth.resize(3);
}

// ---------------------------------------------------------------- the burning town
void FFx::TownFires(const FVec& Eye, float Dt)
{
	if (Town.Houses.empty()) return; Town.Step(Dt); OwedTown.resize(Town.Houses.size()); if (!Town.Alight) return;
	constexpr float FlameLife = 2.2f, SmokeLife = 26.f, PallLife = 28.f; const FVec Wind{2.3f, 0, -1.1f}; auto& Hang = New[size_t(ESheet::Pall)];
	const float Few = std::min(1.f, float(FTownFire::Later) / float(Town.Alight)), Big = 1.f / std::sqrt(Few);      // when a whole quarter burns, each house gets fewer and larger cards, so that the cost stays level
	for (size_t I = 0; I < Town.Houses.size(); ++I)
	{
		const FHouse& H = Town.Houses[I]; const float F = Town.Fire[I]; if (F <= 0.f) continue; std::array<float, 3>& Due = OwedTown[I]; const float Far = (H.At - Eye).Length();
		for (Due[0] += Dt * (3.f + 5.f * F) * Few / FlameLife; Due[0] >= 1.f; Due[0] -= 1.f)
		{
			const float Q = Roll(-1.f, 1.f), X = Roll(-0.85f, 0.85f) * H.HalfX * (0.4f + 0.6f * F); FCard C; C.Look = ELook::Flame; C.Birth = Now; C.Life = FlameLife * Roll(0.75f, 1.25f); C.Seed = Rand.Next(); C.Tint = 1.f; C.Strength = 0.7f + 0.3f * F;
			C.At = H.Out(X, H.Eaves + (H.Ridge - H.Eaves) * (1.f - std::fabs(Q)) - 0.3f, Q * H.HalfZ * 0.9f); C.Size0 = Roll(3.2f, 6.f) * (0.5f + 0.6f * F) * Big; C.Size1 = C.Size0 * Roll(0.9f, 1.25f); Add(C);
			FCard U; U.Look = ELook::Burst; U.Birth = Now + Roll(0.f, 0.9f) * C.Life; U.At = C.At + FVec{0, 1.f, 0}; U.Vel = Wind * Roll(0.4f, 1.f) + FVec{0, Roll(2.f, 4.5f), 0}; U.Drag = 0.3f; U.Lift = 2.f; U.Life = Roll(0.8f, 1.5f); U.Size0 = Roll(1.8f, 3.f) * Big; U.Size1 = Roll(4.f, 7.f) * (0.5f + 0.5f * F) * Big; U.Floor = H.At.Y; U.Seed = Rand.Next(); U.Tint = 1.f; U.Strength = 0.55f + 0.4f * F; Add(U);
		}
		// a column that leans with the wind, widens and joins its neighbours
		for (Due[1] += Dt * (6.f + 10.f * F) * Few / SmokeLife; Due[1] >= 1.f; Due[1] -= 1.f)
		{
			FCard C; C.Look = ELook::Smoke; C.Life = SmokeLife * Roll(0.8f, 1.2f); C.Vel = Wind * Roll(0.8f, 1.5f) + FVec{0, Roll(3.f, 5.5f) * (0.5f + 0.5f * F), 0} + Ball(0.5f); C.Drag = 0.05f; C.Size0 = 8.f * Big; C.Size1 = Roll(40.f, 64.f) * (0.6f + 0.4f * F) * Big; C.Seed = Rand.Next(); C.Strength = 0.65f + 0.3f * F;
			C.Birth = Now - C.Life * 0.08f; C.At = H.Out(Roll(-0.6f, 0.6f) * H.HalfX, H.Ridge - 1.f, 0) - C.Vel * (C.Life * 0.08f); Hang.push_back(C);      // born a little while ago and lower down, so that it is already thick where it leaves the roof
		}
		if (Far < 140.f) for (Due[2] += Dt * 7.f * F; Due[2] >= 1.f; Due[2] -= 1.f) { FCard C; C.Birth = Now; C.At = H.Out(Roll(-1.f, 1.f) * H.HalfX, H.Eaves + 1.f, Roll(-1.f, 1.f) * H.HalfZ); C.Vel = Wind * Roll(0.6f, 1.6f) + Ball(1.6f) + FVec{0, Roll(3.f, 7.f), 0}; C.Drag = 0.5f; C.Lift = Roll(-1.f, 0.8f); C.Life = Roll(1.6f, 4.f); C.Size0 = Roll(0.05f, 0.11f); C.Size1 = 0.02f; C.Floor = H.At.Y; C.Seed = Rand.Next(); C.Tint = 1.f; New[size_t(ESheet::Spark)].push_back(C); }
	}
	// and a pall that lies among the roofs and drifts down to the river, so that streets come and go in it
	if (Thick > 0.f) for (OwedPall += Dt * 3.f * float(std::min(Town.Alight, 27)) / PallLife; OwedPall >= 1.f; OwedPall -= 1.f)
	{
		const size_t Near = std::min(Town.Houses.size() - 1, size_t(Rand.Next() * float(Town.Houses.size()))); size_t Lit = Near; while (Town.Fire[Lit] <= 0.f) Lit = (Lit + 1) % Town.Houses.size(); const FHouse& H = Town.Houses[Rand.Next() < std::min(0.6f, 0.03f * float(Town.Alight)) ? Near : Lit]; FCard C; C.Look = ELook::Smoke; C.Life = PallLife * Roll(0.8f, 1.1f); C.Birth = Now; C.Vel = Wind * Roll(0.5f, 1.1f) + FVec{0, Roll(0.1f, 0.5f), 0};
		C.Size0 = Roll(34.f, 50.f); C.Size1 = C.Size0 * Roll(1.4f, 1.9f); C.At = H.At + FVec{Roll(-6.f, 6.f), Roll(6.f, 16.f), Roll(-6.f, 6.f)}; C.Seed = Rand.Next(); C.Strength = std::min(0.5f, 0.3f * Thick); if ((C.At - Eye).Length() > 40.f) Hang.push_back(C);
	}
}
// the three nearest groups of burning houses light the streets around them
void FFx::TownGlows(const FVec& Eye)
{
	std::vector<std::pair<float, size_t>> Near; for (size_t I = 0; I < Town.Houses.size(); ++I) if (Town.Fire[I] > 0.f) if (const float Far = (Town.Houses[I].At - Eye).Length(); Far < 260.f) Near.push_back({Far, I}); std::sort(Near.begin(), Near.end());
	const size_t Start = Glows.size();
	for (const auto& [Far, I] : Near)
	{
		const FVec At = Town.Houses[I].Out(0, Town.Houses[I].Ridge + 1.5f, 0); const float Power = 0.6f * Town.Fire[I] * std::min(1.f, (260.f - Far) * 0.02f) * (0.88f + 0.12f * std::sin(Now * 11.f + float(I) * 2.4f) * std::sin(Now * 17.f + float(I))); bool bHave = false;
		for (size_t G = Start; G < Glows.size() && !bHave; ++G) if ((Glows[G].At - At).Length() < 18.f) { Glows[G].Power = std::min(1.3f, Glows[G].Power + Power * 0.4f); bHave = true; }
		if (!bHave && Glows.size() < Start + 3 && Glows.size() + 1 < size_t(MaxGlows)) Glows.push_back({At, 42.f, Power, 1.f});
	}
}

// ---------------------------------------------------------------- blows
void FFx::Sparks(const FVec& At, const FVec& Way, int N, float Speed)
{
	for (int I = 0; I < N; ++I) { FCard C; C.Birth = Now; C.At = At; C.Vel = Way * (Speed * Roll(0.1f, 1.f)) + Ball(Speed * 0.75f); C.Drag = 2.2f; C.Lift = -9.8f; C.Life = Roll(0.12f, 0.45f); C.Size0 = Roll(0.012f, 0.026f); C.Size1 = 0.006f; C.Seed = Rand.Next(); C.Tint = 1.f; New[size_t(ESheet::Spark)].push_back(C); }
}
void FFx::Blood(const FVec& At, const FVec& Way, bool bKilled, float Far)
{
	const int N = Far < 14.f ? (bKilled ? 9 : 5) : bKilled ? 3 : 2;
	// near the eye, drops that fly off on their own, beyond the spray
	if (Far < 9.f) for (int I = 0; I < (bKilled ? 7 : 4); ++I) { FCard C; C.Look = ELook::Blood; C.Birth = Now; C.At = At; C.Vel = Way * Roll(1.5f, 5.f) + Ball(1.6f) + FVec{0, Roll(0.8f, 2.8f), 0}; C.Drag = 0.4f; C.Lift = -9.8f; C.Life = Roll(0.5f, 0.85f); C.Size0 = Roll(0.05f, 0.09f); C.Size1 = Roll(0.12f, 0.24f); C.Floor = HeightAt(At.X, At.Z); C.Seed = Rand.Next(); C.Strength = 1.f; Add(C); }
	for (int I = 0; I < N; ++I) { FCard C; C.Look = ELook::Blood; C.Birth = Now; C.At = At; C.Vel = Way * Roll(0.8f, 3.6f) + Ball(0.9f) + FVec{0, Roll(0.2f, 1.6f), 0}; C.Drag = 1.2f; C.Lift = -9.f; C.Life = Roll(0.3f, 0.6f); C.Size0 = Roll(0.12f, 0.22f); C.Size1 = Roll(0.5f, bKilled ? 1.1f : 0.75f); C.Floor = HeightAt(At.X, At.Z); C.Seed = Rand.Next(); C.Strength = 0.9f; Add(C); }
	if ((bKilled ? Far < 45.f : Far < 12.f && Rand.Next() < 0.45f)) { const float X = At.X + Way.X * 0.8f, Z = At.Z + Way.Z * 0.8f; Marks.push_back({{X, HeightAt(X, Z), Z}, bKilled ? Roll(0.9f, 1.9f) : Roll(0.35f, 0.7f), Roll(0.f, 6.283f), Now, 0, true}); }
}
// dust and paint knocked off a shield
void FFx::Chips(const FVec& At, const FVec& Way) { FCard C; C.Look = ELook::Dust; C.Birth = Now; C.At = At; C.Vel = Way * 1.2f + Ball(0.4f); C.Drag = 3.f; C.Life = Roll(0.35f, 0.7f); C.Size0 = 0.12f; C.Size1 = Roll(0.4f, 0.7f); C.Seed = Rand.Next(); C.Strength = 0.35f; Add(C); }
void FFx::Splash(const FBattle& B, const FVec& At, const FVec& Way, float Force)
{
	const float Wet = GroundWet(At.X, At.Z, B.Tide); const bool bSea = Afloat(B, At.X, At.Z, 0.04f); const float G = Surface(B, At.X, At.Z);
	if (bSea || Wet > 0.35f) { FCard C; C.Look = bSea ? ELook::Water : ELook::Mud; C.Birth = Now; C.At = {At.X, G + 0.04f, At.Z}; C.Vel = Way * (Force * 0.8f) + FVec{0, Force * Roll(1.2f, 2.2f), 0} + Ball(Force * 0.3f); C.Drag = 0.7f; C.Lift = -9.8f; C.Life = Roll(0.35f, 0.6f) * std::sqrt(std::max(0.6f, Force)); C.Size0 = 0.16f * Force; C.Size1 = Roll(0.55f, 0.95f) * Force; C.Floor = G - 0.05f; C.Seed = Rand.Next(); C.Strength = bSea ? 0.75f : 0.95f; Add(C); }
	else { FCard C; C.Look = ELook::Dust; C.Birth = Now; C.At = {At.X, G + 0.1f, At.Z}; C.Vel = Way * (Force * 0.4f) + FVec{0.3f, Force * 0.25f, 0}; C.Drag = 1.4f; C.Life = Roll(0.9f, 1.9f); C.Size0 = 0.3f * Force; C.Size1 = Roll(1.1f, 2.f) * Force; C.Seed = Rand.Next(); C.Strength = 0.16f; Add(C); }
}
void FFx::Claw(const FBattle& B, const FClawNote& Note, float Length)
{
	const float Big = Length / 30.f; auto Ring = [&](int N, float Power, float Wide)
	{      // earth or water thrown out all round
		const float Wet = GroundWet(Note.At.X, Note.At.Z, B.Tide); const bool bSea = Afloat(B, Note.At.X, Note.At.Z, 0.05f);
		for (int I = 0; I < N; ++I) { const float A = (I + Rand.Next()) * 6.2832f / N; const FVec Way{std::sin(A), 0, std::cos(A)}; FCard C; C.Look = bSea ? ELook::Steam : ELook::Dust; C.Birth = Now; C.At = Note.At + Way * (Wide * Roll(0.3f, 1.f)); C.At.Y = Surface(B, C.At.X, C.At.Z) + 0.4f; C.Vel = Way * (Power * Roll(0.5f, 1.1f)) + FVec{0, Power * Roll(0.08f, 0.3f), 0}; C.Drag = 1.6f; C.Life = Roll(1.4f, 3.f); C.Size0 = 1.1f * Big; C.Size1 = Roll(4.f, 8.f) * Big; C.Seed = Rand.Next(); C.Strength = (bSea ? 0.4f : 0.55f - 0.35f * Wet) * std::min(1.f, 0.4f + Power / 14.f); Add(C); }
		if (bSea || Wet > 0.3f) for (int I = 0; I < N / 2; ++I) { const float A = Roll(0.f, 6.2832f); Splash(B, Note.At + FVec{std::sin(A), 0, std::cos(A)} * Wide, {std::sin(A), 0, std::cos(A)}, Power * 0.22f); }
	};
	switch (Note.What)
	{
	case EClawEvent::Touchdown: Ring(26, 13.f * Note.Force + 5.f, 5.f * Big); break;
	case EClawEvent::Leap: Ring(18, 13.f, 4.f * Big); break;
	case EClawEvent::Step: Ring(3 + int(3.f * Note.Force), 2.5f + 3.f * Note.Force, 1.f * Big); break;
	case EClawEvent::Seize: Ring(5, 4.f, 1.f * Big); break;
	case EClawEvent::Bite: case EClawEvent::Rake: case EClawEvent::Pierced: for (int I = 0; I < 12; ++I) { FCard C; C.Look = ELook::Blood; C.Birth = Now; C.At = Note.At + Ball(0.5f); C.Vel = Ball(7.f) + FVec{0, 1.5f, 0}; C.Drag = 1.1f; C.Lift = -9.f; C.Life = Roll(0.6f, 1.2f); C.Size0 = Roll(0.3f, 0.6f); C.Size1 = Roll(1.2f, 2.6f); C.Floor = HeightAt(C.At.X, C.At.Z); C.Seed = Rand.Next(); C.Strength = 0.9f; Add(C); } break;
	default: break;
	}
}
void FFx::Hoof(const FBattle& B, const FVec& At, const FVec& Ahead, float Speed)
{
	const float Hard = std::clamp(Speed / 12.f, 0.1f, 1.f); Splash(B, At, Ahead * -1.f, 0.5f + 1.1f * Hard); if (Hard < 0.45f || Afloat(B, At.X, At.Z, 0.05f)) return;
	if (Rand.Next() < Hard * (1.f - GroundWet(At.X, At.Z, B.Tide))) { FCard C; C.Look = ELook::Dust; C.Birth = Now; C.At = At + FVec{0, 0.25f, 0}; C.Vel = Ahead * (Speed * 0.16f) + FVec{Roll(-0.6f, 0.6f), Roll(0.3f, 0.9f), Roll(-0.6f, 0.6f)}; C.Drag = 1.7f; C.Life = Roll(1.f, 2.4f); C.Size0 = 0.4f; C.Size1 = Roll(1.6f, 3.2f) * (0.5f + 0.5f * Hard); C.Seed = Rand.Next(); C.Strength = 0.22f * Hard; Add(C); }
	if (Rand.Next() < 0.6f * Hard) for (int I = 0; I < 3; ++I) { FCard C; C.Look = ELook::Mud; C.Birth = Now; C.At = At + FVec{0, 0.1f, 0}; C.Vel = Ahead * (-Speed * Roll(0.05f, 0.3f)) + FVec{Roll(-1.2f, 1.2f), Roll(1.5f, 4.f), Roll(-1.2f, 1.2f)}; C.Drag = 0.5f; C.Lift = -9.8f; C.Life = Roll(0.4f, 0.9f); C.Size0 = Roll(0.04f, 0.10f); C.Size1 = C.Size0; C.Seed = Rand.Next(); C.Floor = At.Y; Add(C); }      // clods
}
// ---------------------------------------------------------------- the scorpions on the castle
void FFx::Shot(const FBattle& B, const FShotEvent& E)
{
	auto Puff = [&](const FVec& At, const FVec& Vel, float Size, float Life, float Strength) { FCard C; C.Look = ELook::Dust; C.Birth = Now; C.At = At; C.Vel = Vel; C.Drag = 2.2f; C.Life = Life; C.Size0 = Size * 0.25f; C.Size1 = Size; C.Seed = Rand.Next(); C.Strength = Strength; Add(C); };
	auto Splinters = [&](const FVec& At, const FVec& Way, int N, float Speed) { for (int I = 0; I < N; ++I) { FCard C; C.Look = ELook::Mud; C.Birth = Now; C.At = At; C.Vel = Way * (Speed * Roll(0.2f, 1.f)) + Ball(Speed * 0.6f); C.Drag = 0.9f; C.Lift = -9.8f; C.Life = Roll(0.5f, 1.1f); C.Size0 = Roll(0.05f, 0.12f); C.Size1 = Roll(0.15f, 0.4f); C.Seed = Rand.Next(); C.Strength = 0.8f; Add(C); } };
	switch (E.Type)
	{
	case EShot::Loose:
		// Dust jumps from the frame and off the stones as the bow comes round, and a little hangs where the string stopped.
		for (int I = 0; I < 5; ++I) Puff(E.At - E.Way * Roll(0.3f, 2.4f) + Ball(0.3f), E.Way * Roll(1.f, 6.f) + Ball(0.8f), Roll(0.7f, 1.5f), Roll(0.7f, 1.4f), 0.3f);
		for (int I = 0; I < 8; ++I) { const float A = (I + Rand.Next()) * 0.785f; const FVec Way{std::sin(A), 0, std::cos(A)}; Puff(E.At - E.Way * 2.9f + FVec{0, -1.9f, 0} + Way * 0.9f, Way * Roll(1.5f, 3.f) + FVec{0, 0.4f, 0}, Roll(1.f, 1.8f), Roll(0.9f, 1.8f), 0.22f); }
		break;
	case EShot::Hit:
		for (int I = 0; I < (E.bWing ? 7 : 16); ++I) { FCard C; C.Look = ELook::Blood; C.Birth = Now; C.At = E.At + Ball(0.3f); C.Vel = E.Way * (E.bWing ? Roll(4.f, 16.f) : Roll(-9.f, 3.f)) + Ball(4.f) + FVec{0, 1.f, 0}; C.Drag = 1.1f; C.Lift = -9.f; C.Life = Roll(0.5f, 1.1f); C.Size0 = Roll(0.2f, 0.5f); C.Size1 = Roll(0.9f, 2.4f); C.Floor = HeightAt(E.At.X, E.At.Z); C.Seed = Rand.Next(); C.Strength = 0.9f; Add(C); }
		if (!E.bWing) { Sparks(E.At, E.Way * -1.f, 16, 12.f); Splinters(E.At, E.Way * -1.f, 6, 9.f); } Puff(E.At, E.Way * -3.f, 3.f, 0.8f, 0.4f);
		break;
	case EShot::Miss:
	{
		const FVec Back = FVec{-E.Way.X, 0, -E.Way.Z}; for (int I = 0; I < 5; ++I) Splash(B, E.At + Ball(0.3f), Back * Roll(0.f, 0.8f) + Ball(0.3f), Roll(1.6f, 3.6f)); if (!Afloat(B, E.At.X, E.At.Z, 0.05f)) Splinters(E.At, (Back + FVec{0, 1.2f, 0}).Unit(), 9, 7.f);
		break;
	}
	case EShot::Wreck:
		for (int I = 0; I < 16; ++I) { FCard C; C.Look = ELook::Burst; C.Birth = Now; C.At = E.At + Ball(1.3f); C.Vel = Ball(4.f) + FVec{0, Roll(1.f, 5.f), 0}; C.Drag = 1.8f; C.Lift = 3.f; C.Life = Roll(0.6f, 1.3f); C.Size0 = Roll(1.f, 2.f); C.Size1 = Roll(3.f, 6.f); C.Seed = Rand.Next(); C.Tint = float(1 - B.Engines->Holder); Add(C); }
		Splinters(E.At, {0, 1, 0}, 22, 9.f); Sparks(E.At, {0, 1, 0}, 40, 9.f);
		for (int I = 0; I < 5; ++I) { FBed Q; Q.At = E.At + FVec{Roll(-1.6f, 1.6f), I < 3 ? -2.05f : -0.6f, Roll(-1.6f, 1.6f)}; Q.Size = Roll(1.7f, 3.2f); Q.Birth = Now; Q.Life = Roll(16.f, 34.f); Q.Tint = float(1 - B.Engines->Holder); Q.NextFlame = Now; Q.NextSmoke = Now + Roll(0.2f, 1.f); if (Burning.size() >= MaxBeds) Burning.erase(Burning.begin()); Burning.push_back(Q); }
		break;
	default: break;
	}
}
void FFx::Wake(const FVec& From, const FVec& To)
{
	const FVec Way = To - From; const float Far = Way.Length();
	for (float Q = Rand.Next() * 2.2f; Q < Far; Q += 2.2f) { FCard C; C.Look = ELook::Steam; C.Birth = Now; C.At = From + Way * (Q / Far); C.Vel = Way * (1.5f / Far) + Ball(0.25f); C.Drag = 1.f; C.Life = Roll(0.45f, 0.8f); C.Size0 = 0.22f; C.Size1 = Roll(0.7f, 1.1f); C.Seed = Rand.Next(); C.Strength = 0.16f; Add(C); }
}
void FFx::Smoulder(const FVec& At, float Vigour)
{
	FCard C; C.Look = ELook::Smoke; C.Birth = Now; C.At = At + Ball(0.7f); C.Vel = {Roll(0.6f, 1.5f), Roll(1.2f, 2.6f), Roll(-0.4f, 0.4f)}; C.Drag = 0.12f; C.Life = Roll(4.f, 8.f); C.Size0 = 0.8f; C.Size1 = Roll(4.f, 8.f); C.Seed = Rand.Next(); C.Strength = 0.4f * Vigour; Add(C);
}
// feet that brace and slip under a blow tear up the ground
void FFx::Scuff(const FBattle& B, const FVec& At, const FVec& Way, float Far)
{
	if (Far > 28.f) return; const FVec Foot{At.X, HeightAt(At.X, At.Z), At.Z}; for (int I = 0; I < (Far < 10.f ? 3 : 1); ++I) Splash(B, Foot + FVec{Roll(-0.4f, 0.4f), 0, Roll(-0.4f, 0.4f)}, Way * Roll(0.3f, 1.4f) + Ball(0.5f), Roll(0.7f, 1.2f));
	if (Far < 10.f) for (int I = 0; I < 3; ++I) { FCard C; C.Look = ELook::Mud; C.Birth = Now; C.At = Foot + FVec{Roll(-0.3f, 0.3f), 0.05f, Roll(-0.3f, 0.3f)}; C.Vel = Way * Roll(0.4f, 2.2f) + Ball(0.7f) + FVec{0, Roll(1.4f, 3.2f), 0}; C.Drag = 0.6f; C.Lift = -9.8f; C.Life = Roll(0.35f, 0.6f); C.Size0 = Roll(0.06f, 0.1f); C.Size1 = Roll(0.2f, 0.42f); C.Floor = Foot.Y - 0.05f; C.Seed = Rand.Next(); C.Strength = 0.9f; Add(C); }
}
void FFx::Guard(const FVec& At, const FVec& Facing) { Sparks(At, Facing * -1.f, 14, 5.f); }
void FFx::Event(const FBattle& B, const FBattleEvent& E, const FVec& Eye)
{
	const FVec At{E.X, E.Y, E.Z}; const float Far = (At - Eye).Length(); FVec Way{E.VX, E.VY, E.VZ}; if (Way.Length() < 0.01f) Way = Ball(1.f); Way = Way.Unit();
	switch (E.Type)
	{
	case EEvent::Blow:
		if (E.Met != EMet::Air) Scuff(B, At, Way, Far);
		if (E.Met == EMet::Weapon) { if (Far < 60.f) Sparks(At, Way, int((Far < 15.f ? 18 : Far < 30.f ? 9 : 4) * (0.4f + 0.8f * E.Strength)), 5.5f); }
		else if (E.Met == EMet::Armour) { if (Far < 45.f) Sparks(At, Way * -1.f, Far < 15.f ? 9 : 3, 4.f); }
		else if (E.Met == EMet::Shield) { if (Far < 30.f) Chips(At, Way * -1.f); if (Far < 30.f && Rand.Next() < 0.35f) Sparks(At, Way * -1.f, 4, 3.5f); }
		else if (E.Met == EMet::Flesh && Far < 70.f) Blood(At, Way, E.bKilled, Far);
		break;
	case EEvent::Fall: if (Far < 45.f) Splash(B, At, Way, 1.3f); break;
	case EEvent::ArrowHit: if (Far < 45.f) Blood(At, Way, false, Far); break;
	case EEvent::ArrowStuck: if (Far < 40.f) Splash(B, At, FVec{-Way.X, 0, -Way.Z}, 0.55f); break;
	case EEvent::PlayerArrow: if (Far > 80.f && Far < 130.f) Blood(At, Way, E.bKilled, Far); break;      // nearer ones come as ArrowHit
	case EEvent::Kindled:
	{
		// It bursts where it strikes. In the ground or in timber it then burns as a small bed of the same fire that dragons leave.
		for (int I = 0, N = Far < 60.f ? 4 : 2; I < N; ++I) { FCard C; C.Look = ELook::Burst; C.Birth = Now; C.At = At + Ball(0.15f); C.Vel = Ball(0.8f) + FVec{0, Roll(0.6f, 1.8f), 0}; C.Drag = 1.8f; C.Lift = 1.5f; C.Life = Roll(0.35f, 0.65f); C.Size0 = Roll(0.3f, 0.5f); C.Size1 = Roll(0.9f, 1.5f); C.Floor = At.Y - 1.f; C.Seed = Rand.Next(); C.Tint = 1.f; C.Strength = 0.9f; Add(C); }
		if (Far < 60.f) Sparks(At, {0, 1.f, 0}, 9, 3.f);
		if (E.Index >= 0) break;
		if (Burning.size() < MaxBeds) { FBed Q; Q.At = {At.X, At.Y - 0.1f, At.Z}; Q.Size = 1.15f; Q.Birth = Now; Q.Life = E.Strength; Q.Tint = 1.f; Q.NextFlame = Now; Q.NextSmoke = Now + 1.f; Burning.push_back(Q); }
		Town.Scorch(At, 0.3f);      // thatch and shingle take it
		break;
	}
	default: break;
	}
}
// a small tongue of fire that streams back from the head, with a light of its own
void FFx::Torch(const FVec& Tip, float Vigour, float Dt)
{
	const FVec Gone = Tip - WasTip; WasTip = Tip; if (Vigour <= 0.02f || Dt <= 0.f) return;
	const FVec Along = Gone.Length() < 12.f * Dt ? Gone * (0.92f / Dt) : FVec{};      // the flame goes with the hand that carries it
	for (OwedTorch += Dt * 70.f; OwedTorch >= 1.f; OwedTorch -= 1.f) { FCard C; C.Look = ELook::Burst; C.Birth = Now; C.At = Tip + Ball(0.012f); C.Vel = Along + Ball(0.05f) + FVec{0.06f, Roll(0.15f, 0.55f), 0}; C.Lift = 0.5f; C.Life = Roll(0.1f, 0.2f); C.Size0 = Roll(0.075f, 0.1f) * (0.5f + 0.5f * Vigour); C.Size1 = Roll(0.015f, 0.03f); C.Seed = Rand.Next(); C.Tint = 1.f; C.Strength = 0.9f * Vigour; Add(C); }
	if (Rand.Next() < Dt * 7.f) Sparks(Tip, {0, 1.f, 0}, 1, 0.8f);
	Tongue = {Tip + FVec{0, 0.12f, 0}, 7.f, 0.035f * Vigour * (0.85f + 0.15f * std::sin(Now * 23.f)), 1.f};
}
void FFx::Brands(const FBattle& B, const FVec& Eye, float Dt)
{
	const FBattle::FArrows& A = B.Arrows; int Lights = 2;
	for (int I = 0; I < FBattle::MaxArrows; ++I)
	{
		if (!A.On[I] || (!A.Flame[I] && !(A.Mine[I] && A.Keen[I]))) continue;
		if (!A.Flame[I]) { const FVec To{A.X[I], A.Y[I], A.Z[I]}; if ((To - Eye).Length() > 3.f) Wake(To - FVec{A.VX[I], A.VY[I], A.VZ[I]} * Dt, To); continue; }      // a shot of a streak leaves a thin trace in the air
		const FVec At{A.X[I], A.Y[I], A.Z[I]}, V{A.VX[I], A.VY[I], A.VZ[I]}, Way = V.Unit(); const float Far = (At - Eye).Length(), Step = V.Length() * Dt; if (Far < 2.2f) continue;
		// beads of flame along the way of this step, close enough together to read as one streak from any distance
		const float Big = std::clamp(Far * 0.006f, 0.16f, 0.9f); const int N = std::clamp(int(Step / (Big * 1.6f)) + 1, 1, 5);
		for (int K = 0; K < N; ++K) { FCard C; C.Look = ELook::Burst; C.Birth = Now; C.At = At + Way * (0.4f - Step * (float(K) + Rand.Next()) / float(N)); C.Vel = V * 0.06f + FVec{0, 0.3f, 0}; C.Drag = 3.f; C.Lift = 0.8f; C.Life = Roll(0.12f, 0.24f); C.Size0 = Big * Roll(1.f, 1.4f); C.Size1 = Big * 0.4f; C.Seed = Rand.Next(); C.Tint = 1.f; C.Strength = 0.95f; Add(C); }
		if (Rand.Next() < Dt * 14.f) { FCard C; C.Look = ELook::Smoke; C.Birth = Now; C.At = At; C.Vel = {Roll(0.2f, 0.7f), Roll(0.2f, 0.6f), 0}; C.Drag = 0.5f; C.Life = Roll(0.8f, 1.5f); C.Size0 = 0.2f; C.Size1 = Roll(0.7f, 1.2f); C.Seed = Rand.Next(); C.Strength = 0.22f; Add(C); }
		if (Lights-- > 0 && Glows.size() < size_t(MaxGlows)) Glows.push_back({At, 12.f, 0.09f, 1.f});
	}
	if (Tongue.Power > 0.f) { if (Glows.size() < size_t(MaxGlows)) Glows.push_back(Tongue); Tongue.Power = 0; }
}

// ---------------------------------------------------------------- feet, bodies and wings
void FFx::Feet(const FBattle& B, const FVec& Eye, const FVec& Look)
{
	const size_t N = size_t(B.Count) + 1; if (WasPhase.size() != N) { WasPhase = B.Phase; WasDead.assign(N, 0); for (size_t I = 0; I < N; ++I) WasDead[I] = B.Dead[I] > 0.f; return; }
	int Left = 26;      // the most footfalls drawn in one step
	const auto Fire = [&](int I) { for (const FBed& Q : Burning) if (Now - Q.Birth < 1.5f && std::hypot(Q.At.X - B.X[I], Q.At.Z - B.Z[I]) < 5.f) return int(Q.Tint); return -1; };
	for (int I = 0; I < B.Count; ++I)
	{
		const float A = B.X[I] - Eye.X, C = B.Z[I] - Eye.Z, D = A * A + C * C; const float Was = WasPhase[I]; WasPhase[I] = B.Phase[I]; const bool bFell = B.Dead[I] > 0.f && !WasDead[I]; WasDead[I] = B.Dead[I] > 0.f;
		if (B.Out[I] || D > 260.f * 260.f) continue;
		const FVec Spot{B.X[I], B.Y[I], B.Z[I]}, Face = Heading(B.Yaw[I], 0);
		if (bFell)
		{
			const int Burnt = Burning.empty() ? -1 : Fire(I);
			if (Burnt >= 0) { FCard F; F.Look = ELook::Flame; F.Birth = Now; F.At = Spot; F.Life = Roll(3.f, 6.f); F.Size0 = Roll(1.7f, 2.4f); F.Size1 = 0.9f; F.Seed = Rand.Next(); F.Tint = float(Burnt); F.Strength = 0.9f; Add(F); }      // he burns where he falls
			continue;
		}
		if (D > 34.f * 34.f || Left <= 0 || B.Dead[I] > 0.f || B.Amp[I] < 0.3f || A * Look.X + C * Look.Z < -4.f) continue;
		if ((Was < 3.14159f) == (B.Phase[I] < 3.14159f)) continue;      // no foot has come down
		if (Rand.Next() > 1.25f - std::sqrt(D) / 34.f) continue;
		const float Foot = B.Phase[I] < 3.14159f ? 0.12f : -0.12f; --Left; Splash(B, Spot + FVec{Face.Z * Foot, 0, -Face.X * Foot}, Face * -1.f, 0.35f + 0.55f * B.Amp[I]);
	}
}
// how far the day has worn on, 0 to 1 over eight minutes: smoke and dust gather over the field
static float Late(const FBattle& B) { return std::clamp(B.Time / 480.f, 0.f, 1.f); }
void FFx::Kindle(const FBattle& B, const FVec& At, float Life, float Power)
{
	if (Afloat(B, At.X, At.Z, 0.05f)) return; for (FColumn& Q : Fires) if (std::hypot(Q.At.X - At.X, Q.At.Z - At.Z) < 24.f) { Q.Life = std::max(Q.Life, Now - Q.Birth + 0.6f * Life); return; }
	if (Fires.size() >= 14) Fires.erase(Fires.begin()); Fires.push_back({{At.X, HeightAt(At.X, At.Z), At.Z}, Now, Life, Power, 0, Now});
}
// smoke columns that can be seen from anywhere on the field: where dragonfire fell, and gear and dry brush that burns along the lines
void FFx::Columns(const FBattle& B, float Dt)
{
	if (Thick <= 0.f) return;
	if (B.Time >= NextFire && !B.Companies.empty())
	{
		NextFire = B.Time + (B.Time < 1.f ? 0.1f : Roll(25.f, 45.f));      // several from the first second, then one more now and then
		const FCompany& U = B.Companies[size_t(Rand.Next() * float(B.Companies.size())) % B.Companies.size()]; const float Back = U.Side == Attacker ? -1.f : 1.f;
		const FVec At{U.X + Back * Roll(18.f, 55.f), 0, U.Z + Roll(-30.f, 30.f)}; if (U.State != EState::Gone && At.Z < 560.f && std::fabs(At.X) < HalfW - 40.f) Kindle(B, At, Roll(140.f, 260.f), Roll(0.5f, 0.85f));      // not among the houses, which burn by their own rules
	}
	const FVec Wind{2.1f, 0, -0.9f};
	for (size_t I = Fires.size(); I-- > 0;)
	{
		FColumn& Q = Fires[I]; const float Age = (Now - Q.Birth) / Q.Life; if (Age >= 1.f) { Fires.erase(Fires.begin() + long(I)); continue; }
		const float Power = Q.Power * Ramp(0.f, 6.f, Now - Q.Birth) * (1.f - Ramp(0.75f, 1.f, Age));
		if (Now >= Q.NextFlame) { FCard C; C.Look = ELook::Flame; C.Birth = Now; C.Life = Roll(1.6f, 2.4f); C.Size0 = C.Size1 = Roll(2.4f, 4.2f) * (0.4f + 0.6f * Power); C.At = Q.At + FVec{Roll(-1.4f, 1.4f), 0, Roll(-1.4f, 1.4f)}; C.Seed = Rand.Next(); C.Tint = 1.f; C.Strength = 0.5f + 0.5f * Power; Add(C); Q.NextFlame = Now + 0.5f; }
		for (Q.Owed += Dt * 0.75f; Q.Owed >= 1.f; Q.Owed -= 1.f)
		{
			FCard C; C.Look = ELook::Smoke; C.Birth = Now; C.Life = Roll(20.f, 27.f); C.At = Q.At + FVec{Roll(-1.f, 1.f), 1.5f, Roll(-1.f, 1.f)}; C.Vel = Wind * Roll(0.8f, 1.3f) + FVec{0, Roll(3.4f, 4.8f) * (0.6f + 0.4f * Power), 0}; C.Drag = 0.03f; C.Size0 = 3.f; C.Size1 = Roll(38.f, 58.f) * (0.6f + 0.4f * Power); C.Seed = Rand.Next(); C.Strength = std::min(0.95f, (0.45f + 0.4f * Power) * std::min(1.2f, 0.6f + 0.4f * Thick)); New[size_t(ESheet::Pall)].push_back(C);
		}
	}
}
// the cooking fires of the attackers' camp: a small flame and a thin pale thread of smoke that leans with the wind
void FFx::CampFires(const FVec& Eye, float Dt)
{
	const std::vector<Ground::FCampItem>& Items = Ground::Camp(); if (OwedCamp.size() != Items.size()) { OwedCamp.resize(Items.size()); for (auto& Due : OwedCamp) Due = {1.f, Rand.Next()}; }
	int Lit = 0;
	for (size_t I = 0; I < Items.size(); ++I)
	{
		const Ground::FCampItem& Q = Items[I]; if (Q.Kind != Ground::ECamp::Fire) continue; const FVec At{Q.X, HeightAt(Q.X, Q.Z), Q.Z}; const float Far = (At - Eye).Length(), Wide = std::clamp(Q.Radius, 0.5f, 1.2f);
		for (OwedCamp[I][0] += Dt * (Far < 250.f ? 1.6f : 0.8f); OwedCamp[I][0] >= 1.f; OwedCamp[I][0] -= 1.f) { FCard C; C.Look = ELook::Flame; C.Birth = Now; C.Life = Roll(1.4f, 2.2f); C.Size0 = C.Size1 = Wide * Roll(0.8f, 1.3f); C.At = At + FVec{Roll(-0.2f, 0.2f), 0.1f, Roll(-0.2f, 0.2f)}; C.Seed = Rand.Next(); C.Tint = 0.6f; C.Strength = 0.8f; Add(C); }
		if (Thick > 0.f) for (OwedCamp[I][1] += Dt * 1.3f; OwedCamp[I][1] >= 1.f; OwedCamp[I][1] -= 1.f) { FCard C; C.Look = ELook::Steam; C.Birth = Now; C.Life = Roll(10.f, 14.f); C.At = At + FVec{0, 0.8f, 0}; C.Vel = {Roll(0.7f, 1.f), Roll(1.7f, 2.1f), Roll(-0.5f, -0.3f)}; C.Drag = 0.04f; C.Size0 = 1.2f; C.Size1 = Roll(8.f, 12.f); C.Seed = Rand.Next(); C.Strength = std::min(0.4f, 0.24f * Thick); New[size_t(ESheet::Pall)].push_back(C); }
		if (Far < 70.f && Lit < 2 && Glows.size() + 2 < size_t(MaxGlows)) { ++Lit; Glows.push_back({At + FVec{0, 1.f, 0}, 13.f, 0.05f * (0.85f + 0.15f * std::sin(Now * 12.f + Q.X) * std::sin(Now * 19.f)), 1.f}); }
	}
}
// what a watcher on the hill sees: dust that marching men raise, and a veil over the fighting that grows with the day
void FFx::Pall(const FBattle& B, const FVec& Eye, float Dt)
{
	if (B.Companies.empty() || B.Count < 1 || Thick <= 0.f) return; auto& Hang = New[size_t(ESheet::Pall)];
	for (OwedDust += Dt * 40.f; OwedDust >= 1.f; OwedDust -= 1.f)
	{
		const size_t I = size_t(Rand.Next() * float(B.Count)) % size_t(B.Count); const float Pace = std::hypot(B.VX[I], B.VZ[I]), Far = std::hypot(B.X[I] - Eye.X, B.Z[I] - Eye.Z); if (B.Out[I] || B.Dead[I] > 0.f || Pace < 1.f || Far < 55.f || Far > 1100.f || B.Y[I] > 200.f) continue;
		const float Dry = 1.f - GroundWet(B.X[I], B.Z[I], B.Tide); if (Dry < 0.2f) continue;
		FCard C; C.Look = ELook::Dust; C.Birth = Now; C.At = {B.X[I], B.Y[I] + 0.8f, B.Z[I]}; C.Vel = {B.VX[I] * 0.25f + 0.9f, 0.35f, B.VZ[I] * 0.25f - 0.4f}; C.Life = Roll(7.f, 11.f); C.Size0 = 3.5f; C.Size1 = Roll(10.f, 17.f); C.Seed = Rand.Next(); C.Strength = std::min(0.5f, Thick * Dry * (0.16f + 0.05f * std::min(3.f, Pace)) * (0.5f + 0.5f * Ramp(55.f, 120.f, Far))); Hang.push_back(C);
	}
	for (OwedVeil += Dt * 5.f; OwedVeil >= 1.f; OwedVeil -= 1.f)
	{
		const FCompany& U = B.Companies[size_t(Rand.Next() * float(B.Companies.size())) % B.Companies.size()]; const bool bFight = U.State == EState::Melee; if (U.State == EState::Gone || (!bFight && Rand.Next() < 0.6f)) continue; const float X = U.X + Roll(-20.f, 20.f), Z = U.Z + Roll(-20.f, 20.f), Far = std::hypot(X - Eye.X, Z - Eye.Z); if (Far < 80.f) continue;
		FCard C; C.Look = Rand.Next() < 0.5f ? ELook::Smoke : ELook::Dust; C.Birth = Now; C.Life = Roll(18.f, 26.f); C.At = {X, Surface(B, X, Z) + 4.f, Z}; C.Vel = {1.3f, Roll(0.25f, 0.6f), -0.5f}; C.Size0 = Roll(14.f, 20.f); C.Size1 = Roll(30.f, 44.f); C.Seed = Rand.Next(); C.Strength = std::min(0.4f, Thick * (0.1f + 0.2f * Late(B)) * (bFight ? 1.f : 0.5f) * (0.5f + 0.5f * Ramp(80.f, 160.f, Far))); Hang.push_back(C);
	}
}
// dust and smoke hang over the companies that are fighting, thin close to the eye so that the next man can always be seen
void FFx::Haze(const FBattle& B, const FVec& Eye, float Dt)
{
	if (B.Companies.empty() || Thick <= 0.f) return;
	for (OwedHaze += Dt * 70.f; OwedHaze >= 1.f; OwedHaze -= 1.f)
	{
		const FCompany& U = B.Companies[size_t(Rand.Next() * float(B.Companies.size())) % B.Companies.size()]; if (U.State != EState::Melee) continue;
		const float X = U.X + Roll(-11.f, 11.f), Z = U.Z + Roll(-11.f, 11.f), Far = std::hypot(X - Eye.X, Z - Eye.Z); if (Far < 32.f || Far > 480.f) continue;
		const float Clear = Ramp(20.f, 70.f, Far), Wet = GroundWet(X, Z, B.Tide); const bool bSmoke = Rand.Next() < 0.22f; FCard C; C.Look = bSmoke ? ELook::Smoke : Wet > 0.9f ? ELook::Steam : ELook::Dust; C.Birth = Now; C.At = {X, Surface(B, X, Z) + (bSmoke ? 2.5f : 1.f), Z}; C.Vel = {Roll(0.5f, 1.4f), bSmoke ? 0.6f : 0.3f, Roll(-0.3f, 0.3f)}; C.Life = Roll(5.f, 8.f); C.Size0 = 2.f; C.Size1 = Roll(8.f, 14.f); C.Seed = Rand.Next(); C.Strength = std::min(0.75f, Thick * (0.34f - 0.12f * Wet) * (0.45f + 0.55f * Clear) * (1.f + 0.9f * Clear * Late(B))); Add(C);
	}
}
// banks of ground mist drift over the field, thickest in the hollows and by the water. They stay low, under about 12 m: what is higher is cloud, and belongs to the sky.
void FFx::Mist(const FBattle& B, const FVec& Eye, const FVec& Look, float Dt)
{
	if (Thick <= 0.f || Eye.Y - Surface(B, Eye.X, Eye.Z) > 220.f) return; constexpr float Life = 17.f, Alive = 34.f; const float Above = 1.f - 0.75f * Ramp(12.f, 60.f, Eye.Y - Surface(B, Eye.X, Eye.Z)), Face = std::atan2(Look.X, Look.Z);
	if (bFirstMist) { OwedMist = Alive; bFirstMist = false; }      // the field is misty from the first frame, not only after a while
	for (OwedMist += Dt * Alive / Life; OwedMist >= 1.f; OwedMist -= 1.f)
	{
		const float Turn = Face + Roll(-1.f, 1.f) * (Rand.Next() < 0.75f ? 0.9f : 3.14f), Far = 62.f + 240.f * std::pow(Rand.Next(), 0.8f), X = Eye.X + std::sin(Turn) * Far, Z = Eye.Z + std::cos(Turn) * Far; if (std::fabs(X) > HalfW || std::fabs(Z) > HalfD) continue;
		const float G = Surface(B, X, Z), Round = 0.25f * (Surface(B, X + 30.f, Z) + Surface(B, X - 30.f, Z) + Surface(B, X, Z + 30.f) + Surface(B, X, Z - 30.f)), Low = Ramp(-1.5f, 1.5f, Round - G), Wet = GroundWet(X, Z, B.Tide);
		FCard C; C.Look = ELook::Steam; C.Life = Life * Roll(0.8f, 1.2f); C.Birth = Now - (Dt > 0.f && OwedMist > 3.f ? Rand.Next() * 0.6f * C.Life : 0.f); C.Size0 = Roll(22.f, 34.f) * (0.6f + 0.4f * Ramp(40.f, 140.f, Far)); C.Size1 = C.Size0 * Roll(1.3f, 1.7f); C.At = {X, G - C.Size0 * 0.06f, Z}; C.Vel = {Roll(0.5f, 1.3f), 0.02f, Roll(-0.25f, 0.35f)}; C.Seed = Rand.Next(); C.Strength = std::min(0.4f, Thick * Above * (0.11f + 0.09f * Low + 0.05f * Wet)); New[size_t(ESheet::Pall)].push_back(C);
	}
}
// each downbeat close to the ground drives a ring of sand or spray outward
void FFx::Wind(const FBattle& B, const FDragon& D, int S, float Dt)
{
	const float G = Surface(B, D.Pos.X, D.Pos.Z), High = D.Pos.Y - G, Near = 1.f - Ramp(9.f, 30.f, High); const float Was = WasFlap[S]; WasFlap[S] = D.Flap; if (Near <= 0.f) return;
	const float Wet = GroundWet(D.Pos.X, D.Pos.Z, B.Tide); const bool bSea = Afloat(B, D.Pos.X, D.Pos.Z, 0.f); const FVec Along = FVec{D.Vel.X, 0, D.Vel.Z}.Unit(), Side{Along.Z, 0, -Along.X};
	auto Gust = [&](float Angle, float Out, float Power)
	{
		const FVec Way = Along * std::cos(Angle) + Side * std::sin(Angle); FCard C; C.Look = bSea ? ELook::Steam : ELook::Dust; C.Birth = Now; C.At = {D.Pos.X + Way.X * Out, 0, D.Pos.Z + Way.Z * Out}; C.At.Y = Surface(B, C.At.X, C.At.Z) + 0.8f; C.Vel = Way * (17.f * Power) + Along * 5.f + FVec{0, Roll(1.f, 3.f), 0}; C.Drag = 1.5f; C.Life = Roll(1.6f, 3.2f); C.Size0 = 2.2f; C.Size1 = Roll(7.f, 12.f); C.Seed = Rand.Next(); C.Strength = Near * Power * (bSea ? 0.4f : 0.5f - 0.33f * Wet); Add(C);
		if (Wet > 0.3f) { FCard W; W.Look = bSea ? ELook::Water : ELook::Mud; W.Birth = Now; W.At = C.At; W.Vel = Way * Roll(8.f, 15.f) + FVec{0, Roll(3.f, 6.f), 0}; W.Drag = 0.8f; W.Lift = -9.8f; W.Life = Roll(0.7f, 1.2f); W.Size0 = 0.7f; W.Size1 = Roll(2.5f, 4.5f); W.Floor = C.At.Y - 1.f; W.Seed = Rand.Next(); W.Strength = 0.6f * Near; Add(W); }
	};
	if (D.Flap < Was) for (int I = 0; I < 14; ++I) Gust(I * 0.4488f + Roll(-0.2f, 0.2f), Roll(3.f, 6.f), 1.f);
	for (OwedWind[S] += Dt * 16.f * Near; OwedWind[S] >= 1.f; OwedWind[S] -= 1.f) Gust((Rand.Next() < 0.5f ? 1.f : -1.f) * Roll(1.9f, 2.7f), Roll(5.f, 9.f), 0.55f);      // the wake behind each wing tip
}

void FFx::Step(const FBattle& B, const FDragon* const Dragons[2], const FVec& Eye, const FVec& Look, float Dt)
{
	Now += Dt; Glows.clear();
	SiegeFires(B, Eye, Dt); Feet(B, Eye, Look); Beds(B, Eye); Haze(B, Eye, Dt); Columns(B, Dt); CampFires(Eye, Dt); Pall(B, Eye, Dt); Mist(B, Eye, Look, Dt); TownFires(Eye, Dt);
	for (int S = 0; S < 2; ++S)
	{
		const FDragon& D = *Dragons[S]; Breath(B, D, S, Dt); Wind(B, D, S, Dt); if (Heat[S] <= 0.01f) continue; const float Waver = Heat[S] * (0.85f + 0.15f * std::sin(Now * 31.f) * std::sin(Now * 47.f + S)); const FVec M = D.Mouth(); const float Reach = D.bBreathing ? (D.Hit - M).Length() : 10.f;
		Glows.push_back({M + D.Aim * (Reach * 0.35f), 45.f, 1.f * Waver, float(S)}); if (D.bScorching && Now - Jets[size_t(S)].Start > Jets[size_t(S)].Flight * 0.9f) Glows.push_back({D.Hit + FVec{0, 3.5f, 0}, 55.f, 1.4f * Waver, float(S)});
	}
	Brands(B, Eye, Dt);
	for (const FGlow& G : Hearth) if (Glows.size() < size_t(MaxGlows)) Glows.push_back(G);
	TownGlows(Eye);
	// one light stands for each cluster of burning patches, nearest first
	std::vector<const FBed*> Order; for (const FBed& Q : Burning) Order.push_back(&Q); std::sort(Order.begin(), Order.end(), [&](const FBed* P, const FBed* Q) { const FVec A = P->At - Eye, C = Q->At - Eye; return A.Dot(A) < C.Dot(C); });
	const size_t First = Glows.size();
	for (const FBed* Q : Order)
	{
		bool bHave = false; for (size_t I = First; I < Glows.size(); ++I) if ((Glows[I].At - Q->At).Length() < 9.f) { Glows[I].Power = std::min(0.5f, Glows[I].Power + 0.05f); bHave = true; break; }
		if (!bHave && Glows.size() < size_t(MaxGlows)) Glows.push_back({Q->At + FVec{0, 1.6f, 0}, 22.f, 0.16f * (0.85f + 0.15f * std::sin(Now * 13.f + Q->Size * 40.f)) * std::min(1.f, (Q->Life - (Now - Q->Birth)) * 0.5f), Q->Tint});
	}
}
}
