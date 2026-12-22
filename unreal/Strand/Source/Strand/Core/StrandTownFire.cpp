#include "StrandTownFire.h"
#include <algorithm>
#include <cmath>

namespace Strand
{
namespace
{
// Real houses burn for an hour. A battle lasts minutes, so these are about twenty times faster, and keep the order right: thatch goes up at once, stone holds out.
struct FKind { float Catch, Grow, Last; };      // seconds of dragonfire until it catches, seconds until it is all alight, seconds until it is burnt out
constexpr FKind Kinds[] = {{0.25f, 7.f, 80.f}, {0.7f, 14.f, 130.f}, {1.3f, 20.f, 150.f}, {0.f, 1.f, 1.f}};
constexpr float SpreadGap = 24.f, EmberGap = 45.f, FallsAt = 0.5f;
const FKind& KindOf(const FHouse& H) { return Kinds[size_t(H.Built)]; }
}
FVec FHouse::Out(float Along, float Up, float Across) const { const float S = std::sin(Yaw), C = std::cos(Yaw); return At + FVec{Along * C + Across * S, Up, Across * C - Along * S}; }
FVec FHouse::In(const FVec& P) const { const float S = std::sin(Yaw), C = std::cos(Yaw); const FVec D = P - At; return {D.X * C - D.Z * S, D.Y, D.X * S + D.Z * C}; }

void FTownFire::Build(std::vector<FHouse> InHouses)
{
	Houses = std::move(InHouses); Near.assign(Houses.size(), {}); Reset();
	for (size_t I = 0; I < Houses.size(); ++I) for (size_t K = 0; K < Houses.size(); ++K)
	{
		if (I == K || Houses[I].Built == EBuilt::Rampart || Houses[K].Built == EBuilt::Rampart) continue;
		const FHouse &A = Houses[I], &B = Houses[K]; FVec Way = B.At - A.At; Way.Y = 0; const float Gap = std::max(0.5f, Way.Length() - (A.HalfX + A.HalfZ + B.HalfX + B.HalfZ) * 0.5f); if (Gap < EmberGap) Near[I].push_back({int(K), Gap, Way.Unit()});
	}
}
void FTownFire::Reset() { State.assign(Houses.size(), {}); Events.clear(); Alight = 0; }

float FTownFire::Stop(const FVec& From, const FVec& Aim, float Reach, int& House, FVec& Face) const
{
	House = -1;
	for (size_t I = 0; I < Houses.size(); ++I)
	{
		const FHouse& H = Houses[I]; const FVec To = H.At - From; const float Round = H.HalfX + H.HalfZ + H.Ridge, Along = To.Dot(Aim); if (Along < -Round || Along > Reach + Round || To.Dot(To) - Along * Along > Round * Round) continue;
		// a box as high as the middle of the roof; once the roof has fallen in, only the walls stand
		const float Top = State[I].bFallen ? H.Eaves * 0.8f : (H.Eaves + H.Ridge) * 0.5f; const FVec P = H.In(From), D = H.In(H.At + Aim); const float O[3] = {P.X, P.Y, P.Z}, V[3] = {D.X, D.Y, D.Z}, Lo[3] = {-H.HalfX, -2.f, -H.HalfZ}, Hi[3] = {H.HalfX, Top, H.HalfZ};
		float In = 0, Out = Reach; int Side = -1; bool bMiss = false;
		for (int K = 0; K < 3 && !bMiss; ++K)
		{
			if (std::fabs(V[K]) < 1e-5f) { bMiss = O[K] < Lo[K] || O[K] > Hi[K]; continue; }
			float A = (Lo[K] - O[K]) / V[K], B = (Hi[K] - O[K]) / V[K]; if (A > B) std::swap(A, B); if (A > In) { In = A; Side = K; } Out = std::min(Out, B); bMiss = In > Out;
		}
		if (bMiss || Side < 0) continue;      // Side < 0: the mouth is inside it, so nothing is in the way
		Reach = In; House = int(I); const float S = V[Side] > 0.f ? -1.f : 1.f; Face = H.Out(Side == 0 ? S : 0.f, Side == 1 ? S : 0.f, Side == 2 ? S : 0.f) - H.At;
	}
	return Reach;
}
void FTownFire::Warm(int I, float Amount, const FVec& At)
{
	const FHouse& H = Houses[size_t(I)]; FHouseFire& F = State[size_t(I)]; if (H.Built == EBuilt::Rampart || F.bAlight || F.Burnt > 0.f) return;
	F.Heat += Amount; if (F.Heat < 1.f) return;
	F.bAlight = true; F.Fire = 0.05f; F.From = std::clamp(H.In(At).X, -H.HalfX, H.HalfX); F.Reach = 1.f; Events.push_back({false, I, H.Out(F.From, H.Eaves, 0)});
}
void FTownFire::Scorch(const FVec& At, float Radius, float Dt)
{
	for (size_t I = 0; I < Houses.size(); ++I)
	{
		const FHouse& H = Houses[I]; const FVec P = H.In(At); const float X = std::max(0.f, std::fabs(P.X) - H.HalfX), Z = std::max(0.f, std::fabs(P.Z) - H.HalfZ), Y = std::max(0.f, P.Y - H.Ridge), D = std::sqrt(X * X + Y * Y + Z * Z); if (D > Radius) continue;
		const float Near01 = 1.f - 0.7f * D / Radius; FHouseFire& F = State[I]; F.Soot = std::min(1.f, F.Soot + Dt * Near01 * (H.Built == EBuilt::Rampart ? 0.5f : 0.8f));
		if (H.Built == EBuilt::Rampart) continue;
		if (F.bAlight) { F.Fire = std::min(1.f, F.Fire + Dt * 0.8f * Near01); F.Reach += Dt * 6.f; } else Warm(int(I), Dt * Near01 / KindOf(H).Catch, At);
	}
}
void FTownFire::Step(float Dt)
{
	Alight = 0; const float Blow = Wind.Length(); const FVec Lee = Wind.Unit();
	for (size_t I = 0; I < Houses.size(); ++I)
	{
		FHouseFire& F = State[I]; if (!F.bAlight) { F.Heat = std::max(0.f, F.Heat - Dt * 0.02f); continue; }
		const FHouse& H = Houses[I]; const FKind& K = KindOf(H); ++Alight; F.Reach = std::min(H.HalfX * 2.f, F.Reach + Dt * H.HalfX * 2.f / K.Grow);
		const float Want = std::clamp((1.f - F.Burnt) * 3.f, 0.f, 1.f); F.Fire += std::clamp(Want - F.Fire, -Dt / 12.f, Dt / K.Grow); F.Burnt = std::min(1.f, F.Burnt + Dt * (0.25f + 0.75f * F.Fire) / K.Last); F.Soot = std::max(F.Soot, std::min(1.f, F.Burnt * 2.5f));
		if (!F.bFallen && F.Burnt > FallsAt) { F.bFallen = true; Events.push_back({true, int(I), H.Out(0, H.Eaves, 0)}); }
		if (F.Burnt >= 1.f && F.Fire < 0.03f) { F.bAlight = false; F.Fire = 0; continue; }
		if (F.Fire < 0.35f) continue;
		// flames lean on the next house, most of all downwind, and now and then burning straw is carried farther
		for (const FNear& N : Near[I])
		{
			const float Down = 0.5f + 0.5f * N.Way.Dot(Lee) * std::min(1.f, Blow); const FVec Edge = H.At + N.Way * N.Gap; const bool bThatch = Houses[size_t(N.To)].Built == EBuilt::Thatch;
			if (N.Gap < SpreadGap) { const float Fade = 1.f - N.Gap / SpreadGap; Warm(N.To, Dt * F.Fire * Fade * Fade * (0.15f + 0.85f * Down) * (bThatch ? 0.22f : 0.09f), Edge); }
			else if (bThatch && Down > 0.8f && Rand.Next() < Dt * F.Fire * 0.004f) Warm(N.To, 1.f, Houses[size_t(N.To)].At);
		}
	}
}
}
