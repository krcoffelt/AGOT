#include "StrandSim.h"
#include <cmath>

namespace Strand
{
namespace
{
constexpr float Pi = 3.14159265f, Slope = 0.0075f, Mid = 2.2f, GridCell = 4.f, StartX = 190.f, BreakAt = 0.35f, SwingTime = 0.75f;
constexpr int HX = int(FieldW / GridCell) + 1, HZ = int(FieldD / GridCell) + 1;
constexpr std::array<float, 3> Reach{1.75f, 2.75f, 1.6f}, Period{1.9f, 2.3f, 2.4f};

float Smooth(float A, float B, float V) { const float T = std::clamp((V - A) / (B - A), 0.f, 1.f); return T * T * (3.f - 2.f * T); }
float Wrap(float A) { return std::atan2(std::sin(A), std::cos(A)); }
float Hash(int I, int J)
{
	uint32_t H = uint32_t(I) * 374761393u + uint32_t(J) * 668265263u;
	H = (H ^ uint32_t(int32_t(H) >> 13)) * 1274126177u;
	return float(H ^ uint32_t(int32_t(H) >> 16)) / 4294967296.f;
}
float Noise(float X, float Z)
{
	const float FX = std::floor(X), FZ = std::floor(Z); const int I = int(FX), J = int(FZ);
	const float U = X - FX, V = Z - FZ, A = U * U * (3.f - 2.f * U), B = V * V * (3.f - 2.f * V);
	return (Hash(I, J) * (1 - A) + Hash(I + 1, J) * A) * (1 - B) + (Hash(I, J + 1) * (1 - A) + Hash(I + 1, J + 1) * A) * B;
}
float Fbm(float X, float Z, int Octaves)
{
	float S = 0, A = 0.5f;
	for (int K = 0; K < Octaves; ++K) { S += A * Noise(X, Z); X = X * 2.03f + 17.1f; Z = Z * 2.03f + 9.7f; A *= 0.5f; }
	return S;
}
const std::vector<float>& HeightGrid()
{
	static const std::vector<float> Grid = [] { std::vector<float> G(size_t(HX) * HZ); for (int J = 0; J < HZ; ++J) for (int I = 0; I < HX; ++I) G[size_t(J) * HX + I] = RawHeight(I * GridCell - HalfW, J * GridCell - HalfD); return G; }();
	return Grid;
}
}

const std::array<FArmy, 2> Armies{{
	{"The Merrow Wardens", 9000, 1.f, 2.07f, {0.42f, 0.34f, 0.24f}},
	{"The Harrow Levy", 12000, -1.f, 1.f, {0.5f, 0.3f, 0.2f}},
}};

float FRandom::Next()
{
	A += 0x6d2b79f5u; uint32_t T = (A ^ (A >> 15)) * (1u | A); T = (T + (T ^ (T >> 7)) * (61u | T)) ^ T;
	return float((T ^ (T >> 14)) >> 8) / 16777216.f;
}

// ---------------------------------------------------------------- the ground
float RawHeight(float X, float Z)
{
	float H = Mid - Z * Slope + (Fbm(X * 0.012f, Z * 0.012f, 3) - 0.44f) * 1.1f;
	constexpr float Creeks[4][3] = {{-175.f, 38.f, 0.4f}, {190.f, 46.f, 2.1f}, {-560.f, 60.f, 1.2f}, {610.f, 52.f, 3.3f}};
	for (const auto& C : Creeks)
	{
		const float D = std::fabs(X - C[0] - std::sin(Z * 0.011f + C[2]) * C[1] - std::sin(Z * 0.031f) * 9.f);
		H -= (1.f - Smooth(4.f, 20.f, D)) * Smooth(-260.f, 60.f, Z);
	}
	H += 6.5f * (1.f - Smooth(8.f, 85.f, std::hypot(X + 55.f, Z + 230.f)));      // Bell Mound
	H += Smooth(-400.f, -560.f, Z) * (5.f + 26.f * std::pow(Fbm(X * 0.0065f + 3.f, Z * 0.009f, 4), 1.5f));
	H += Smooth(880.f, 1180.f, std::fabs(X)) * (6.f + 46.f * Fbm(X * 0.006f, Z * 0.006f + 40.f, 4)) * Smooth(520.f, 200.f, Z);
	return H - Smooth(540.f, 780.f, Z) * 9.f;
}
float HeightAt(float X, float Z)
{
	const float U = std::clamp((X + HalfW) / GridCell, 0.f, HX - 1.001f), V = std::clamp((Z + HalfD) / GridCell, 0.f, HZ - 1.001f);
	const int I = int(U), J = int(V); const float A = U - I, B = V - J; const float* D = HeightGrid().data() + size_t(J) * HX + I;
	return (D[0] * (1 - A) + D[1] * A) * (1 - B) + (D[HX] * (1 - A) + D[HX + 1] * A) * B;
}
float TideAt(float Time) { return TideLow + (TideHigh - TideLow) * Smooth(TideStart, TideFull, Time); }
float ShoreZ(float Tide) { return (Mid - Tide + 0.45f) / Slope; }
bool PierExists(int K) { const float Z = K * BridgeStep; return Z >= BridgeZ0 && Z <= BridgeZ1; }
bool PierPush(float& X, float& Z, float Radius)
{
	if (X > 7.f || X < -7.f) return false;
	const int K = int(std::lround(Z / BridgeStep)); if (!PierExists(K)) return false;
	const float DZ = Z - K * BridgeStep, OX = 5.4f + Radius - std::fabs(X), OZ = 3.2f + Radius - std::fabs(DZ);
	if (OX <= 0 || OZ <= 0) return false;
	if (OX < OZ) X += X < 0 ? -OX : OX; else Z += DZ < 0 ? -OZ : OZ;
	return true;
}

// ---------------------------------------------------------------- mustering
FBattle::FBattle(uint32_t InSeed, float Scale) : Points{{{"Bell Mound", -10.f, -230.f, 55.f}, {"Broken Span", 0.f, 0.f, 50.f}, {"The Wrecks", 30.f, 215.f, 55.f}}}, Rand(InSeed)
{
	for (int S = 0; S < 2; ++S) { Initial[S] = std::max(1, int(std::lround(Armies[S].Men * Scale / 150.f))) * 150; Count += Initial[S]; }
	Alive = Fielded = Initial; Player = Count; const size_t N = size_t(Count) + 1;
	for (auto* V : {&X, &Y, &Z, &VX, &VZ, &WantX, &WantZ, &Yaw, &Health, &Cooldown, &Attack, &Dead, &Phase, &Amp, &Ready, &Seed}) V->assign(N, 0.f);
	for (auto* V : {&Side, &Arm, &Out, &Struck}) V->assign(N, 0);
	Company.assign(N, -1); Slot.assign(N, 0); Target.assign(N, -1); NextIn.assign(N, -1); Head.assign(size_t(GX) * GZ, -1);
	for (FHoldPoint& P : Points) P.Y = HeightAt(P.X, P.Z);
	Muster(); Out[Player] = 1; Health[Player] = 1.f; BuildGrid(); Census();
}
void FBattle::Muster()
{
	int I = 0;
	for (int S = 0; S < 2; ++S)
	{
		const FArmy& A = Armies[S]; const int Total = Initial[S] / 150, Bows = int(std::lround(Total * A.Mix[2])), Foot = Total - Bows, Per = (Total + 2) / 3;
		const int SpearsInFive = Foot > 0 ? int(std::lround(5.f * std::lround(Total * A.Mix[1]) / Foot)) : 0;
		for (int K = 0; K < Total; ++K)
		{
			const bool bBows = K >= Foot; const int Line = bBows ? 0 : K / Per, Row = bBows ? 1 : Line * 2, InRow = bBows ? K - Foot : K % Per, Of = bBows ? Bows : std::min(Per, Foot - Line * Per);
			FCompany U; U.Side = S; U.Arm = bBows ? Bow : K % 5 < SpearsInFive ? Spear : Blade; U.Yaw = A.Dir * Pi / 2;
			U.GoalZ = U.Z = ((InRow + 0.5f) / Of - 0.5f) * std::min(680.f, Of * 29.f) - 15.f; U.GoalX = U.X = -A.Dir * (StartX + Row * 24.f + Rand.Next() * 4.f); U.Delay = Row * 9.f + Rand.Next() * 4.f;
			const int Id = int(Companies.size()); Companies.push_back(U);
			for (int M = 0; M < 150; ++M, ++I)
			{
				Side[I] = uint8_t(S); Arm[I] = U.Arm; Company[I] = Id; Slot[I] = M; Health[I] = 1.f; Seed[I] = Rand.Next(); Phase[I] = Rand.Next() * 6.28f; Cooldown[I] = Rand.Next() * 3.f; Yaw[I] = U.Yaw;
				float PX, PZ; SlotOf(U, M, PX, PZ); X[I] = PX + (Rand.Next() - 0.5f) * 0.4f; Z[I] = PZ + (Rand.Next() - 0.5f) * 0.4f; Y[I] = HeightAt(X[I], Z[I]);
			}
		}
	}
}
void FBattle::SlotOf(const FCompany& U, int M, float& OutX, float& OutZ) const
{
	const float F = float(M / 15) * 1.5f - 6.5f, L = (float(M % 15) - 7.f) * 1.45f, S = std::sin(U.Yaw), C = std::cos(U.Yaw);
	OutX = U.GoalX - S * F + C * L; OutZ = U.GoalZ - C * F - S * L;
}
int FBattle::CellOf(float AtX, float AtZ) const { return std::clamp(int((AtZ + HalfD) / Cell), 0, GZ - 1) * GX + std::clamp(int((AtX + HalfW) / Cell), 0, GX - 1); }
void FBattle::BuildGrid()
{
	std::fill(Head.begin(), Head.end(), -1);
	for (int I = 0; I <= Count; ++I) { if (Out[I] || Dead[I] > 0.f) continue; const int C = CellOf(X[I], Z[I]); NextIn[I] = Head[C]; Head[C] = I; }
}
int FBattle::NearestFoe(float AtX, float AtZ, int ForSide, float Radius) const
{
	int Best = -1; float BestD = 1e9f; Near(AtX, AtZ, Radius, [&](int K, float D) { if (Side[K] != ForSide && D < BestD) { BestD = D; Best = K; } }); return Best;
}
void FBattle::Emit(EEvent Type, float AtX, float AtY, float AtZ, int BySide, int Index) { Events.push_back({Type, AtX, AtY, AtZ, 0, 0, 0, BySide, false, Index}); }

// ---------------------------------------------------------------- harm
bool FBattle::Hurt(int I, float Damage, bool bByPlayer)
{
	if (Dead[I] > 0.f || Out[I]) return false;
	if (I == Player) { if (OnPlayerHit) OnPlayerHit(Damage); return false; }
	Health[I] -= Damage; if (Health[I] > 0.f) return false;
	Dead[I] = 0.001f; Attack[I] = 0; VX[I] *= 0.3f; VZ[I] *= 0.3f; --Alive[Side[I]];
	FCompany& U = Companies[Company[I]]; --U.Alive; U.Morale -= 0.0072f / Armies[U.Side].Grit; if (bByPlayer) ++PlayerKills;
	return true;
}
FHits FBattle::Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push)
{
	FHits H; const float S = std::sin(Facing), C = std::cos(Facing), Edge = std::cos(HalfAngle);
	Near(AtX, AtZ, Range, [&](int K, float D)
	{
		if (Side[K] == BySide || K == Player) return;
		const float L = std::max(0.01f, std::sqrt(D)), A = (X[K] - AtX) / L, B = (Z[K] - AtZ) / L; if (A * S + B * C < Edge && L > 0.9f) return;
		++H.Struck; VX[K] += A * Push; VZ[K] += B * Push; Cooldown[K] = std::max(Cooldown[K], 0.8f); Attack[K] = 0; if (Hurt(K, Damage, true)) ++H.Killed;
	});
	return H;
}
int FBattle::Burn(float AtX, float AtZ, float Radius, float Damage, int BySide, bool bByPlayer)
{
	int Kills = 0; std::vector<int> Shaken;
	Near(AtX, AtZ, Radius, [&](int K, float)
	{
		if (Side[K] == BySide) return;
		if (K != Player && std::find(Shaken.begin(), Shaken.end(), Company[K]) == Shaken.end()) Shaken.push_back(Company[K]);
		if (Hurt(K, K == Player ? Damage * 0.5f : Damage, bByPlayer)) ++Kills;
	});
	for (int U : Shaken) Companies[U].Morale -= 0.006f / Armies[Companies[U].Side].Grit;
	return Kills;
}
void FBattle::Shoot(float FromX, float FromY, float FromZ, float VelX, float VelY, float VelZ, int BySide, float Damage, bool bMine)
{
	const int I = Arrows.Next; Arrows.Next = (I + 1) % MaxArrows;
	Arrows.X[I] = FromX; Arrows.Y[I] = FromY; Arrows.Z[I] = FromZ; Arrows.VX[I] = VelX; Arrows.VY[I] = VelY; Arrows.VZ[I] = VelZ; Arrows.Side[I] = uint8_t(BySide); Arrows.Damage[I] = Damage; Arrows.Mine[I] = bMine; Arrows.On[I] = 1;
}
void FBattle::MoveArrows(float Dt)
{
	FArrows& A = Arrows;
	for (int I = 0; I < MaxArrows; ++I)
	{
		if (!A.On[I]) continue;
		// a fast arrow is walked in short hops so that it cannot pass through a rank between frames
		const float Speed = std::sqrt(A.VX[I] * A.VX[I] + A.VY[I] * A.VY[I] + A.VZ[I] * A.VZ[I]); const int Hops = A.Mine[I] ? std::max(1, int(std::ceil(Speed * Dt / 0.7f))) : 1; const float H = Dt / Hops;
		for (int S = 0; S < Hops && A.On[I]; ++S)
		{
			A.VY[I] -= Gravity * H; A.X[I] += A.VX[I] * H; A.Y[I] += A.VY[I] * H; A.Z[I] += A.VZ[I] * H;
			const float Ground = HeightAt(A.X[I], A.Z[I]), Over = A.Y[I] - Ground; if (Over > 2.f) continue;
			int Hit = -1; float Best = A.Mine[I] ? 0.75f : 0.5f; Near(A.X[I], A.Z[I], 1.1f, [&](int K, float D) { if (Side[K] != A.Side[I] && D < Best) { Best = D; Hit = K; } });
			if (Hit >= 0)
			{
				A.On[I] = 0; const bool bKilled = (A.Mine[I] || Rand.Next() < 0.07f) && Hurt(Hit, A.Damage[I], A.Mine[I] != 0);
				if (A.Mine[I]) { Emit(EEvent::PlayerArrow, A.X[I], A.Y[I], A.Z[I]); Events.back().bKilled = bKilled; }
			}
			else if (Over <= 0.f) { A.On[I] = 0; Emit(EEvent::ArrowStuck, A.X[I], Ground, A.Z[I]); Events.back().VX = A.VX[I]; Events.back().VY = A.VY[I]; Events.back().VZ = A.VZ[I]; }
		}
	}
}

// ---------------------------------------------------------------- companies
void FBattle::Census()
{
	for (FCompany& U : Companies) { U.Counted = 0; U.X = U.Z = 0; }
	for (int I = 0; I < Count; ++I) { if (Dead[I] > 0.f || Out[I]) continue; FCompany& U = Companies[Company[I]]; U.X += X[I]; U.Z += Z[I]; ++U.Counted; }
	Fielded = {0, 0};
	for (FCompany& U : Companies) { if (U.Counted) { U.X /= U.Counted; U.Z /= U.Counted; } else U.State = EState::Gone; if (U.State < EState::Rout) Fielded[U.Side] += U.Counted; }
}
void FBattle::Command(int Id, float Dt)
{
	FCompany& U = Companies[Id]; if (U.State == EState::Gone) return; const float Grit = Armies[U.Side].Grit;
	auto LetGo = [&] { if (U.Foe >= 0) { --Companies[U.Foe].Claims; U.Foe = -1; } };
	if (U.State == EState::Rout)
	{
		if (std::fabs(U.X) > 520.f && U.Alive > 60 && !U.bRallied) { U.bRallied = true; U.Morale = 0.4f; U.State = EState::Form; U.GoalX = U.X; U.GoalZ = U.Z; }
		return;
	}
	if (U.Morale <= 0.f || U.Alive < 22)
	{
		U.State = EState::Rout; LetGo(); for (FCompany& V : Companies) if (V.Side == U.Side && &V != &U && std::hypot(V.X - U.X, V.Z - U.Z) < 60.f) V.Morale -= 0.025f / Grit;
		Emit(EEvent::Rout, U.X, 0, U.Z, U.Side); return;
	}
	U.Morale = std::min(1.f, U.Morale + (U.State == EState::Form ? 0.012f : 0.002f) * Dt); if (Time < U.Delay) return; if (Time > U.OrderUntil) U.Order = EOrder::None;
	int Best = -1; float Score = 1e9f;
	for (int V = 0; V < int(Companies.size()); ++V)
	{
		const FCompany& E = Companies[V]; if (E.Side == U.Side || E.State >= EState::Rout) continue;
		const float S = std::hypot(E.X - U.X, E.Z - U.Z) + std::fabs(E.Z - U.Z) * 0.9f + (U.Arm == Bow ? 0.f : E.Claims * 14.f) + (U.Foe == V ? -12.f : 0.f); if (S < Score) { Score = S; Best = V; }
	}
	if (Best < 0) { LetGo(); U.State = EState::Form; return; }
	if (U.Foe != Best) { LetGo(); U.Foe = Best; ++Companies[Best].Claims; }
	const FCompany& E = Companies[Best]; const float DX = E.X - U.X, DZ = E.Z - U.Z, D = U.Distance = std::max(1.f, std::hypot(DX, DZ)); const EState Was = U.State;
	U.State = D < (U.Arm == Bow ? 13.f : Was == EState::Melee ? 34.f : 24.f) ? EState::Melee : EState::Form;
	if (U.State == EState::Melee) { U.GoalX = U.X; U.GoalZ = U.Z; if (Was == EState::Form && U.Arm != Bow) Emit(EEvent::Charge, U.X, 0, U.Z, U.Side); return; }
	float TX = E.X, TZ = E.Z; U.Speed = D < 75.f || U.Order == EOrder::Charge ? 3.7f : 2.f;
	if (U.Order == EOrder::Follow) { TX = X[Player]; TZ = Z[Player]; U.Speed = std::hypot(TX - U.GoalX, TZ - U.GoalZ) < 14.f ? 0.f : 4.f; } else if (U.Order == EOrder::Hold || (U.Arm == Bow && D < 145.f)) U.Speed = 0.f;
	U.Yaw += std::clamp(Wrap(std::atan2(DX, DZ) - U.Yaw), -0.5f * Dt, 0.5f * Dt);
	if (U.Speed > 0.f && (U.Order == EOrder::Follow || std::hypot(U.GoalX - U.X, U.GoalZ - U.Z) < 13.f)) { const float L = std::max(1.f, std::hypot(TX - U.GoalX, TZ - U.GoalZ)); U.GoalX += (TX - U.GoalX) / L * U.Speed * Dt; U.GoalZ += (TZ - U.GoalZ) / L * U.Speed * Dt; }
	U.GoalZ = std::min(U.GoalZ, ShoreZ(Tide) - 10.f);
}
int FBattle::GiveOrder(EOrder Order, int ForSide, float AtX, float AtZ, float Radius, float Seconds)
{
	int N = 0; for (FCompany& U : Companies) if (U.Side == ForSide && U.State < EState::Rout && std::hypot(U.X - AtX, U.Z - AtZ) < Radius) { U.Order = Order; U.OrderUntil = Time + Seconds; if (Order == EOrder::Charge) U.Morale = std::min(1.f, U.Morale + 0.12f); ++N; }
	return N;
}
void FBattle::PlacePlayer(float AtX, float AtZ, int OnSide) { X[Player] = AtX; Z[Player] = AtZ; Y[Player] = HeightAt(AtX, AtZ); Side[Player] = uint8_t(OnSide); Out[Player] = 0; Dead[Player] = 0; }
void FBattle::RemovePlayer() { Out[Player] = 1; }

// ---------------------------------------------------------------- soldiers
void FBattle::Face(int I, float To, float K) { Yaw[I] += Wrap(To - Yaw[I]) * std::min(1.f, K); }
void FBattle::Think(int I, float Dt)
{
	const FCompany& U = Companies[Company[I]]; const float PX = X[I], PZ = Z[I]; const int S = Side[I]; const EArm T = EArm(Arm[I]); float DX = 0, DZ = 0;
	const float Wade = Tide - Y[I], Slow = Wade > 0.35f ? std::max(0.35f, 1.f - Wade * 0.55f) : 1.f; if (Wade > 1.55f && Hurt(I, 0.48f * Dt)) return;
	Cooldown[I] -= Dt;
	if (U.State == EState::Rout)
	{
		DX = -Armies[S].Dir * 4.1f; DZ = (PZ > 100.f ? -1.2f : 0.f) + Seed[I] - 0.5f; Target[I] = -1; Ready[I] = 0; if (std::fabs(PX) > 860.f) { Out[I] = 1; return; }
	}
	else
	{
		int Foe = Target[I]; const bool bEngaged = U.State == EState::Melee || U.Distance < 45.f;
		if (Foe >= 0) { const float A = X[Foe] - PX, B = Z[Foe] - PZ; if (Dead[Foe] > 0.f || Out[Foe] || A * A + B * B > 60.f) Foe = -1; }
		if (Foe < 0 && (bEngaged || ((Frame + I) & 15) < Slices)) Foe = NearestFoe(PX, PZ, S, bEngaged ? 5.5f : 3.f);
		Target[I] = Foe; Ready[I] += ((bEngaged ? 1.f : 0.f) - Ready[I]) * std::min(1.f, Dt * 3.f);
		if (Foe >= 0)
		{
			const float A = X[Foe] - PX, B = Z[Foe] - PZ, L = std::max(0.01f, std::hypot(A, B)), R = Reach[T]; Face(I, std::atan2(A, B), Dt * 7.f);
			if (L > R * 0.85f) { const float V = T == Bow ? 0.f : std::min(2.9f, (L - R * 0.7f) * 3.f); DX = A / L * V; DZ = B / L * V; } else if (L < R * 0.45f) { DX = -A / L * 0.7f; DZ = -B / L * 0.7f; }
			if (L < R && Cooldown[I] <= 0.f && Attack[I] == 0.f) { Attack[I] = 0.001f; Struck[I] = 0; Cooldown[I] = Period[T] * (0.75f + Rand.Next() * 0.6f); }
		}
		else if (U.State == EState::Melee && T != Bow && U.Foe >= 0)
		{
			const FCompany& V = Companies[U.Foe]; const float A = V.X + (Seed[I] - 0.5f) * 22.f - PX, B = V.Z + float(Slot[I] % 15 - 7) * 1.4f - PZ, L = std::max(1.f, std::hypot(A, B)); DX = A / L * 2.3f; DZ = B / L * 2.3f; Face(I, std::atan2(A, B), Dt * 5.f);
		}
		else
		{
			float SX, SZ; SlotOf(U, Slot[I], SX, SZ); const float A = SX - PX, B = SZ - PZ, L = std::hypot(A, B); if (L > 0.35f) { const float V = std::min(L * 1.3f, U.Speed + 1.6f); DX = A / L * V; DZ = B / L * V; }
			Face(I, L > 2.5f ? std::atan2(A, B) : U.Yaw, Dt * 4.f); if (T == Bow && U.Foe >= 0 && U.Distance < 165.f && U.Distance > 13.f && Cooldown[I] <= 0.f && Time >= U.Delay) Loose(I, U);
		}
	}
	const int C = CellOf(PX, PZ);      // nobody stands inside anybody else
	for (int J = -1; J <= 1; ++J) for (int K = -1; K <= 1; ++K)
	{
		const int CC = C + J * GX + K; if (CC < 0 || CC >= GX * GZ) continue;
		for (int O = Head[CC]; O >= 0; O = NextIn[O]) { if (O == I) continue; const float A = PX - X[O], B = PZ - Z[O], D = A * A + B * B; if (D > 0.8f || D == 0.f) continue; const float L = std::sqrt(D), F = (0.9f - L) * 3.4f / L; DX += A * F; DZ += B * F; }
	}
	const float L = std::hypot(DX, DZ), M = 4.6f * Slow, K = L > M ? M / L : Slow; WantX[I] = DX * K; WantZ[I] = DZ * K; if (U.State == EState::Rout) Face(I, std::atan2(DX, DZ), Dt * 6.f);
}
void FBattle::Loose(int I, const FCompany& U)
{
	const FCompany& V = Companies[U.Foe]; Cooldown[I] = 6.5f + Rand.Next() * 4.f; Attack[I] = 0.001f; Struck[I] = 1; const float T = U.Distance / 36.f, TX = V.X + (Rand.Next() - 0.5f) * 24.f, TZ = V.Z + (Rand.Next() - 0.5f) * 26.f, H = Y[I] + 1.6f;
	Shoot(X[I], H, Z[I], (TX - X[I]) / T, (HeightAt(TX, TZ) - H) / T + Gravity * T / 2.f, (TZ - Z[I]) / T, Side[I], 0.55f, false);
}
void FBattle::Strike(int I)
{
	const int T = Target[I]; if (T < 0 || Dead[T] > 0.f || Out[T] || std::hypot(X[T] - X[I], Z[T] - Z[I]) > Reach[Arm[I]] * 1.25f) return;
	if (Rand.Next() < 0.03f) Emit(EEvent::Clash, X[T], Y[T] + 1.3f, Z[T]);
	if (T == Player) { if (Rand.Next() < 0.6f) Hurt(T, 0.09f + Rand.Next() * 0.05f); return; }
	if (Rand.Next() < 0.015f * Armies[Side[I]].Grit) Hurt(T, 0.3f + Rand.Next() * 0.45f);
}
void FBattle::Step(float Dt)
{
	Dt = std::clamp(Dt, 0.f, 0.05f); if (Dt <= 0.f) return; Time += Dt; ++Frame; Tide = TideAt(Time); BuildGrid();
	for (int U = Frame % 15; U < int(Companies.size()); U += 15) Command(U, Dt * 15.f);
	if (Frame % 15 == 0) { Census(); ScorePoints(Dt * 15.f); }
	for (int I = Frame % Slices; I < Count; I += Slices) if (Dead[I] == 0.f && !Out[I]) Think(I, Dt * Slices);
	const float K = 1.f - std::exp(-Dt * 7.f);
	for (int I = 0; I < Count; ++I)
	{
		if (Out[I]) continue;
		if (Dead[I] > 0.f) { Dead[I] = std::min(1.f, Dead[I] + Dt * 1.6f); continue; }
		VX[I] += (WantX[I] - VX[I]) * K; VZ[I] += (WantZ[I] - VZ[I]) * K; const float V = std::hypot(VX[I], VZ[I]);
		if (V > 0.05f) { X[I] += VX[I] * Dt; Z[I] += VZ[I] * Dt; PierPush(X[I], Z[I], 0.35f); Y[I] = HeightAt(X[I], Z[I]); Phase[I] = std::fmod(Phase[I] + V * Dt * 2.5f, 6.2831853f); }
		Amp[I] += (std::min(1.f, V / 3.4f) - Amp[I]) * std::min(1.f, Dt * 8.f);
		if (Attack[I] > 0.f) { Attack[I] += Dt / SwingTime; if (Attack[I] > 0.5f && !Struck[I]) { Struck[I] = 1; Strike(I); } if (Attack[I] >= 1.f) Attack[I] = 0.f; }
	}
	MoveArrows(Dt);
}
void FBattle::ScorePoints(float Dt)
{
	for (int I = 0; I < 3; ++I)
	{
		FHoldPoint& P = Points[I]; float C[2] = {0, 0}; Near(P.X, P.Z, P.R, [&](int K, float) { C[Side[K]] += 1.f; }); const float Sum = C[0] + C[1]; if (Sum > 20.f) P.Hold = std::clamp(P.Hold + (C[1] - C[0]) / Sum * Dt * 0.09f, -1.f, 1.f);
		P.bFlooded = Tide - P.Y > 0.7f; const int Was = P.Owner; if (P.Hold < -0.5f) P.Owner = 0; else if (P.Hold > 0.5f) P.Owner = 1; if (P.Owner != Was) Emit(EEvent::PointTaken, P.X, P.Y, P.Z, P.Owner, I);
		if (P.Owner >= 0 && !P.bFlooded) Drained[1 - P.Owner] += Dt * 0.022f;
	}
	for (int S = 0; S < 2; ++S) Resolve[S] = std::clamp((float(Fielded[S]) / Initial[S] - BreakAt) / (1.f - BreakAt) * 100.f - Drained[S], 0.f, 100.f);
	if (Winner < 0 && (Resolve[0] <= 0.f || Resolve[1] <= 0.f || Time > TideFull + 60.f)) Winner = Resolve[0] >= Resolve[1] ? 0 : 1;
}
}
