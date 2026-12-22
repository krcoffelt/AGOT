#include "StrandSim.h"
#include <cmath>

namespace Strand
{
namespace
{
constexpr float Pi = 3.14159265f, StartX = 190.f, BreakAt = 0.35f, SwingTime = 0.75f, WoundChance = 0.041f, Never = 1e9f, LeaderHealth = 2.6f, PosternFlow = 20.f;      // PosternFlow: men a second
constexpr std::array<float, 3> Reach{1.75f, 2.75f, 1.6f}, Period{1.9f, 2.3f, 2.4f};
constexpr std::array<float, 7> UnitGrit{1.f, 1.6f, 1.f, 1.f, 1.7f, 1.8f, 1.f};      // in the order of EUnit

float Wrap(float A) { return std::atan2(std::sin(A), std::cos(A)); }
}

const std::array<FArmy, 2> Armies{{
	{"The Blacks", 9000, 1.f, 1.83f, {0.42f, 0.32f, 0.26f}},
	{"The Greens", 12000, -1.f, 1.f, {0.5f, 0.3f, 0.2f}},
}};

float FRandom::Next()
{
	A += 0x6d2b79f5u; uint32_t T = (A ^ (A >> 15)) * (1u | A); T = (T + (T ^ (T >> 7)) * (61u | T)) ^ T;
	return float((T ^ (T >> 14)) >> 8) / 16777216.f;
}

// ---------------------------------------------------------------- mustering
FBattle::FBattle(uint32_t InSeed, float Scale, int PlayedHero) : Points{{{"Windmill Rise", -10.f, -230.f, 55.f}, {"The Cart Road", 0.f, 0.f, 50.f}, {"The Ford", 30.f, 215.f, 55.f}}}, Rand(InSeed)
{
	Leaders = {{{"Lord Roderick Dustin", 0, 0}, {"Ser Garibald Grey", 0, -1}, {"Ser Pate of Longleaf", 0, 1}, {"Red Robb Rivers", 0, 2}, {"Lord Ormund Hightower", 1, 4}, {"Ser Bryndon Hightower", 1, 5}, {"Harlon Vyne", 1, 6}, {"Ser Jon Roxton", 1, -1}}};
	for (FLeader& L : Leaders) L.bPlayed = L.Hero >= 0 && L.Hero == PlayedHero;
	for (int S = 0; S < 2; ++S) { Initial[S] = std::max(1, int(std::lround(Armies[S].Men * Scale / 150.f))) * 150; Count += Initial[S]; }
	Alive = Fielded = Initial; Player = Count; const size_t N = size_t(Count) + 1;
	for (auto* V : {&X, &Y, &Z, &VX, &VZ, &WantX, &WantZ, &Yaw, &Health, &Cooldown, &Dead, &Phase, &Amp, &Ready, &Seed, &ActT, &ActRate, &Poise, &Breath, &Fall}) V->assign(N, 0.f);
	for (auto* V : {&Side, &Arm, &Out, &Struck, &Move, &Pressed, &Swinging, &Named}) V->assign(N, 0);
	Act.assign(N, EAct::Ready); std::fill(Poise.begin(), Poise.end(), 1.f); std::fill(Breath.begin(), Breath.end(), 1.f);
	Company.assign(N, -1); Slot.assign(N, 0); Target.assign(N, -1); NextIn.assign(N, -1); Head.assign(size_t(GX) * GZ, -1);
	for (FHoldPoint& P : Points) P.Y = HeightAt(P.X, P.Z);
	Muster(); Out[Player] = 1; Health[Player] = 1.f; BuildGrid(); Census();
}
void FBattle::Muster()
{
	int I = 0;
	for (int S = 0; S < 2; ++S)
	{
		// the last companies are always the archers, and those before them the ones who wait: the Winter Wolves, or the heavy foot and Lord Ormund's own household
		const FArmy& A = Armies[S]; const int Total = Initial[S] / 150, Bows = int(std::lround(Total * A.Mix[2])), Kept = Total < 4 ? 0 : S ? 1 + int(std::lround(Total * 0.1f)) : std::max(1, int(std::lround(Total / 15.f))), Foot = Total - Bows - Kept;
		const int Lines = std::max(1, (Foot + 27) / 28), Per = std::max(1, (Foot + Lines - 1) / Lines), SpearsInFive = Foot > 0 ? int(std::lround(5.f * std::lround(Total * A.Mix[1]) / Foot)) : 0;
		if (S == 0) { FirstWolf = Foot * 150; WolvesEnd = FirstWolf + Kept * 150; NextOut = FirstWolf; }
		for (int K = 0; K < Total; ++K)
		{
			const bool bBows = K >= Foot + Kept, bKept = K >= Foot && !bBows; const int Line = bBows || bKept ? 0 : K / Per, Row = bBows ? 1 : Line * 2, InRow = bBows ? K - Foot - Kept : K % Per, Of = bBows ? Bows : std::min(Per, Foot - Line * Per);
			FCompany U; U.Side = S; U.Arm = bBows ? Bow : !bKept && K % 5 < SpearsInFive ? Spear : Blade; U.Yaw = A.Dir * Pi / 2; U.Unit = S ? (bBows ? EUnit::Archers : EUnit::Foot) : (bBows ? EUnit::Bowmen : EUnit::Rivermen); U.First = I;
			U.GoalZ = U.Z = ((InRow + 0.5f) / Of - 0.5f) * std::min(680.f, Of * 29.f) - 15.f; U.GoalX = U.X = -A.Dir * (StartX + Row * 24.f + Rand.Next() * 4.f); U.Delay = Row * 9.f + Rand.Next() * 4.f;
			if (bKept)
			{
				const int N = K - Foot; U.Delay = Never;
				if (S == 0) { U.Unit = EUnit::Wolves; U.GoalX = U.X = TownX + 20.f; U.GoalZ = U.Z = PosternZ + (N - (Kept - 1) * 0.5f) * 26.f; U.Within = 150; }
				else if (N == Kept - 1) { U.Unit = EUnit::House; U.GoalX = U.X = StandardX; U.GoalZ = U.Z = StandardZ; }
				else { U.Unit = EUnit::Heavy; U.GoalX = U.X = StandardX - 28.f; U.GoalZ = U.Z = (N - (Kept - 2) * 0.5f) * 40.f - 15.f; }
			}
			U.Grit = A.Grit * UnitGrit[size_t(U.Unit)]; const int Id = int(Companies.size()); Companies.push_back(U);
			for (int M = 0; M < 150; ++M, ++I)
			{
				Side[I] = uint8_t(S); Arm[I] = U.Arm; Company[I] = Id; Slot[I] = M; Health[I] = 1.f; Seed[I] = Rand.Next(); Phase[I] = Rand.Next() * 6.28f; Cooldown[I] = Rand.Next() * 3.f; Yaw[I] = U.Yaw;
				float PX, PZ; if (U.Within) { PX = TownX - 4.f; PZ = PosternZ; Out[I] = 1; } else SlotOf(U, M, PX, PZ); X[I] = PX + (Rand.Next() - 0.5f) * 0.4f; Z[I] = PZ + (Rand.Next() - 0.5f) * 0.4f; Y[I] = HeightAt(X[I], Z[I]);
			}
		}
	}
	// the named men take their places: Slot 7 is the middle of a company's front rank
	auto Middle = [&](EUnit Unit, float NearZ) { int Best = -1; for (int U = 0; U < int(Companies.size()); ++U) if (Companies[U].Unit == Unit && (Best < 0 || std::fabs(Companies[U].X) < std::fabs(Companies[Best].X) - 12.f || (std::fabs(Companies[U].X) < std::fabs(Companies[Best].X) + 12.f && std::fabs(Companies[U].Z - NearZ) < std::fabs(Companies[Best].Z - NearZ)))) Best = U; return Best; };
	auto Put = [&](ELeader Who, EUnit Unit, float NearZ, int At) { FLeader& L = Leaders[Who]; const int U = L.bPlayed ? -1 : Middle(Unit, NearZ); if (U < 0) return; const int M = Companies[U].First + At; if (Named[M]) return; L.Man = M; Named[M] = uint8_t(Who + 1); Health[M] = LeaderHealth; };
	Put(Dustin, EUnit::Wolves, PosternZ, 7); Put(Grey, EUnit::Rivermen, 0.f, 7); Put(Pate, EUnit::Rivermen, 120.f, 7); Put(Rivers, EUnit::Bowmen, -60.f, 7); Put(Ormund, EUnit::House, 0.f, 22); Put(Bryndon, EUnit::House, 0.f, 8); Put(Vyne, EUnit::Archers, 0.f, 7); Put(Roxton, EUnit::Foot, 60.f, 7);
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
void FBattle::Tell(EEvent Type, int Who, float High, float DirX, float DirZ, int BySide, EMet Met, float Strength, bool bKilled) { if (Heard(Who)) Events.push_back({Type, X[Who] - DirX * 0.3f, Y[Who] + High, Z[Who] - DirZ * 0.3f, DirX, 0, DirZ, BySide, bKilled, Who, Met, Strength}); }

// ---------------------------------------------------------------- harm
bool FBattle::Hurt(int I, float Damage, bool bByPlayer)
{
	if (Dead[I] > 0.f || Out[I]) return false;
	if (I == Player) { if (OnPlayerHit) (void)OnPlayerHit(Damage, 0.f, 0.f); return false; }
	Health[I] -= Damage; if (Health[I] > 0.f) return false; if (Named[I] && Leaders[Named[I] - 1].bSpared) { Health[I] = 1.f; return false; }
	Dead[I] = 0.001f; Act[I] = EAct::Ready; ActT[I] = 0; --Alive[Side[I]];
	FCompany& U = Companies[Company[I]]; --U.Alive; U.Morale -= 0.0072f / U.Grit; if (bByPlayer) ++PlayerKills; if (Named[I]) Mourn(ELeader(Named[I] - 1));
	return true;
}
FHits FBattle::Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push)
{
	FHits H; const float S = std::sin(Facing), C = std::cos(Facing), Edge = std::cos(HalfAngle);
	Near(AtX, AtZ, Range, [&](int K, float D)
	{
		if (Side[K] == BySide || K == Player) return;
		const float L = std::max(0.01f, std::sqrt(D)), A = (X[K] - AtX) / L, B = (Z[K] - AtZ) / L; if (A * S + B * C < Edge && L > 0.9f) return;
		++H.Struck; const bool bFacing = std::cos(Yaw[K]) * B + std::sin(Yaw[K]) * A < -0.3f;
		if (bFacing && Act[K] == EAct::Ready && Arm[K] != Bow && Damage < 1.4f && Rand.Next() < 0.22f * Poise[K]) { Begin(K, EAct::Parry, 0.6f, K & 1); VX[K] += A * Push * 0.4f; VZ[K] += B * Push * 0.4f; Poise[K] -= 0.3f; Tell(EEvent::Blow, K, 1.35f, A, B, BySide, Arm[K] == Blade ? EMet::Shield : EMet::Weapon, 0.8f); return; }
		Throw(K, A, B, Push, Damage > 1.4f ? 1.f : 0.55f); const bool bKilled = Hurt(K, Damage, true); H.Killed += bKilled; Tell(EEvent::Blow, K, 1.2f, A, B, BySide, EMet::Flesh, std::min(1.f, Damage * 0.7f), bKilled);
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
		if (Hurt(K, K == Player ? Damage * 0.5f : Damage, bByPlayer)) ++Kills; else if (K != Player && Act[K] != EAct::Down && Rand.Next() < 0.2f) { const float A = X[K] - AtX, C = Z[K] - AtZ, L = std::max(0.3f, std::hypot(A, C)); Throw(K, A / L, C / L, 3.f, 0.7f); }
	});
	for (int U : Shaken) Companies[U].Morale -= 0.006f / Companies[U].Grit;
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
				if (Hit != Player && Rand.Next() < 0.35f) { const float L = std::max(1.f, std::hypot(A.VX[I], A.VZ[I])); Throw(Hit, A.VX[I] / L, A.VZ[I] / L, A.Mine[I] ? 2.4f : 1.2f, 0.25f); }
				A.On[I] = 0; const bool bKilled = (A.Mine[I] || Rand.Next() < 0.07f) && Hurt(Hit, A.Damage[I], A.Mine[I] != 0);
				{ const float L = std::max(1.f, std::hypot(A.VX[I], A.VZ[I])); Tell(EEvent::ArrowHit, Hit, std::clamp(Over, 0.2f, 1.7f), A.VX[I] / L, A.VZ[I] / L, A.Side[I], bKilled ? EMet::Flesh : EMet::Armour, bKilled ? 1.f : 0.5f, bKilled); }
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
	for (FCompany& U : Companies) { if (U.Counted) { U.X /= U.Counted; U.Z /= U.Counted; } else if (U.Within) { U.X = TownX; U.Z = PosternZ; } else U.State = EState::Gone; if (U.State < EState::Rout) Fielded[U.Side] += U.Counted + U.Within; }
}
void FBattle::Command(int Id, float Dt)
{
	FCompany& U = Companies[Id]; if (U.State == EState::Gone || !U.Counted) return; const float Grit = U.Grit;
	auto LetGo = [&] { if (U.Foe >= 0) { --Companies[U.Foe].Claims; U.Foe = -1; } };
	if (U.State == EState::Rout)
	{
		if (Winner < 0 && (U.Side ? U.X > 520.f : U.X < TownX + 70.f) && U.Alive > 60 && !U.bRallied) { U.bRallied = true; U.Morale = 0.4f; U.State = EState::Form; U.GoalX = U.X; U.GoalZ = U.Z; }
		return;
	}
	if (Winner == 1 - U.Side && Time > WonAt + float(Id * 37 % 60) * 0.1f) U.Morale = 0;      // the beaten side breaks, a company at a time, over six seconds
	if (U.Morale <= 0.f || U.Alive < 22)
	{
		U.State = EState::Rout; LetGo(); for (FCompany& V : Companies) if (V.Side == U.Side && &V != &U && std::hypot(V.X - U.X, V.Z - U.Z) < 60.f) V.Morale -= 0.025f / Grit;
		Emit(EEvent::Rout, U.X, 0, U.Z, U.Side); return;
	}
	U.Morale = std::min(1.f, U.Morale + (U.State == EState::Form ? 0.012f : 0.002f) * Dt); if (Time > U.OrderUntil) U.Order = EOrder::None;
	int Best = -1, House = -1; float Score = 1e9f;
	for (int V = 0; V < int(Companies.size()); ++V)
	{
		const FCompany& E = Companies[V]; if (E.Side == U.Side || E.State >= EState::Rout || !E.Counted) continue; if (E.Unit == EUnit::House) House = V;
		const float S = std::hypot(E.X - U.X, E.Z - U.Z) + std::fabs(E.Z - U.Z) * 0.9f + (U.Arm == Bow ? 0.f : E.Claims * 14.f) + (U.Foe == V ? -12.f : 0.f); if (S < Score) { Score = S; Best = V; }
	}
	if (Best < 0) { LetGo(); U.State = EState::Form; return; }
	if (Time < U.Delay) { if (std::hypot(Companies[Best].X - U.X, Companies[Best].Z - U.Z) > 45.f) return; U.Delay = Time; }      // those who are waiting still fight when the enemy reaches them
	if (U.Unit == EUnit::Wolves && House >= 0 && std::hypot(Companies[Best].X - U.X, Companies[Best].Z - U.Z) > 15.f) Best = House;      // the Wolves want only one man
	if (U.Foe != Best) { LetGo(); U.Foe = Best; ++Companies[Best].Claims; }
	const FCompany& E = Companies[Best]; const float DX = E.X - U.X, DZ = E.Z - U.Z, D = U.Distance = std::max(1.f, std::hypot(DX, DZ)); const EState Was = U.State;
	U.State = D < (U.Arm == Bow ? 13.f : Was == EState::Melee ? 34.f : 24.f) ? EState::Melee : EState::Form;
	if (U.State == EState::Melee) { U.GoalX = U.X; U.GoalZ = U.Z; if (Was == EState::Form && U.Arm != Bow) Emit(EEvent::Charge, U.X, 0, U.Z, U.Side); return; }
	float TX = E.X, TZ = E.Z; U.Speed = D < 75.f || U.Order == EOrder::Charge ? 3.7f : 2.f;
	if (U.Unit == EUnit::Wolves) U.Speed = 4.2f;
	if (U.Unit == EUnit::House && D > 60.f)
	{      // Lord Ormund comes on behind his heavy foot
		float SX = 0; int N = 0; for (const FCompany& V : Companies) if (V.Unit == EUnit::Heavy && V.State < EState::Rout) { SX += V.X; ++N; } if (N) { TX = SX / N + 45.f; TZ = StandardZ; if (std::hypot(TX - U.GoalX, TZ - U.GoalZ) < 4.f) U.Speed = 0.f; }
	}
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

// ---------------------------------------------------------------- what the day brings
void FBattle::OpenPostern()
{
	if (bSallied) return; bSallied = true; SallyAt = Time; Emit(EEvent::PosternOpens, TownX, HeightAt(TownX, PosternZ), PosternZ);
	for (FCompany& U : Companies) if (U.Unit == EUnit::Wolves) U.Delay = Time + float(U.First + 150 - FirstWolf) / PosternFlow + 1.f;
}
void FBattle::Emerge()
{
	for (const int Until = std::min(WolvesEnd, FirstWolf + int((Time - SallyAt) * PosternFlow)); NextOut < Until; ++NextOut)
	{
		const int I = NextOut; --Companies[Company[I]].Within; if (Dead[I] > 0.f) continue; Out[I] = 0; X[I] = TownX + 2.f; Z[I] = PosternZ + float(I % 4) * 0.9f - 1.35f; Y[I] = HeightAt(X[I], Z[I]); VX[I] = 4.f; VZ[I] = 0;
	}
}
void FBattle::Send(EUnit Unit, float Hearten) { for (FCompany& U : Companies) if (U.Unit == Unit && U.State < EState::Rout) { U.Delay = std::min(U.Delay, Time); U.Order = EOrder::Charge; U.OrderUntil = Time + 60.f; U.Morale = std::min(1.3f, U.Morale + Hearten); } }
void FBattle::Cheer(int ForSide, float Amount, float AtX, float AtZ, float Radius) { for (FCompany& U : Companies) if (U.Side == ForSide && U.State < EState::Rout && std::hypot(U.X - AtX, U.Z - AtZ) < Radius) U.Morale = std::min(1.3f, U.Morale + (Amount < 0.f ? Amount / U.Grit : Amount)); }
void FBattle::Fell(ELeader Who) { FLeader& L = Leaders[Who]; if (L.bDown) return; L.bSpared = false; if (L.bPlayed) Mourn(Who); else if (L.Man >= 0) { if (Out[L.Man]) Mourn(Who); else Hurt(L.Man, 99.f); } }      // a man who has run off the field is lost to his side all the same
void FBattle::Mourn(ELeader Who)
{
	FLeader& L = Leaders[Who]; const int I = L.bPlayed ? Player : L.Man; L.bDown = true; Emit(EEvent::LeaderDown, X[I], Y[I] + 1.f, Z[I], L.Side, Who);
	const float Loss = Who == Ormund || Who == Dustin ? 0.2f : 0.1f; Cheer(L.Side, -Loss, X[I], Z[I], 120.f); Cheer(1 - L.Side, Loss * 0.5f, X[I], Z[I], 120.f); Drained[L.Side] += Who == Ormund ? 4.f : 1.5f;
}

// ---------------------------------------------------------------- soldiers
void FBattle::Face(int I, float To, float K) { Yaw[I] += Wrap(To - Yaw[I]) * std::min(1.f, K); }
void FBattle::Begin(int I, EAct What, float Seconds, int Which) { Act[I] = What; ActT[I] = 0.f; ActRate[I] = 1.f / Seconds; Move[I] = uint8_t(Which); }
void FBattle::Throw(int I, float DirX, float DirZ, float Force, float Balance)
{
	if (I == Player || Dead[I] > 0.f) return;
	VX[I] += DirX * Force; VZ[I] += DirZ * Force; Fall[I] = Wrap(std::atan2(DirX, DirZ) - Yaw[I]); Cooldown[I] = std::max(Cooldown[I], 0.7f);
	if (Act[I] == EAct::Down) return;
	Poise[I] -= Balance; if (Poise[I] <= 0.f) { Poise[I] = 0.6f; VX[I] += DirX * Force * 0.5f; VZ[I] += DirZ * Force * 0.5f; Begin(I, EAct::Down, 1.5f + Rand.Next() * 0.9f); }
	else Begin(I, EAct::Stagger, 0.45f + 0.2f * Rand.Next());
}
// The nearest enemy is not always the one to fight: a man goes for whoever is after him, helps a friend who is down, and leaves alone those who already have their hands full.
int FBattle::PickFoe(int I, float Radius) const
{
	int Best = -1; float Least = 1e9f; const int S = Side[I], Room = Arm[I] == Spear ? 2 : 1;
	Near(X[I], Z[I], Radius, [&](int K, float D)
	{
		if (Side[K] == S) return; float Score = std::sqrt(D) + 1.5f * std::max(0, int(Pressed[K]) - (Target[I] == K) - Room);
		if (K < Count) { const int His = Target[K]; if (His == I) Score -= 1.f; else if (His >= 0 && His < Count && Act[His] == EAct::Down) Score -= 1.3f; if (Act[K] == EAct::Down) Score -= 0.5f; }
		if (Target[I] == K) Score -= 0.5f; if (Score < Least) { Least = Score; Best = K; }
	});
	return Best;
}
void FBattle::Swing(int I, int Foe)
{
	const float A = X[Foe] - X[I], B = Z[Foe] - Z[I], L = std::max(0.01f, std::hypot(A, B)), Grit = Companies[Company[I]].Grit; const bool bTired = Breath[I] < 0.3f; const int T = Arm[I];
	const bool bLow = Foe != Player && Act[Foe] == EAct::Down; Begin(I, EAct::Swing, SwingTime * (0.92f + Rand.Next() * 0.2f + (bTired ? 0.15f : 0.f)), bLow ? 3 : int(Rand.Next() * 2.999f)); Struck[I] = 0; if (Swinging[Foe] < 255) ++Swinging[Foe];
	Breath[I] = std::max(0.f, Breath[I] - 0.13f); Cooldown[I] = Period[T] * (0.75f + Rand.Next() * 0.6f) * (bTired ? 1.5f : 1.f); VX[I] += A / L * 1.3f; VZ[I] += B / L * 1.3f;      // the step that goes with the blow
	if (Foe == Player || Busy(Foe) || Arm[Foe] == Bow) return;
	// the man being struck at sees it coming, if he is looking that way
	if (std::sin(Yaw[Foe]) * -A + std::cos(Yaw[Foe]) * -B < 0.1f * L) return;
	const float Skill = (0.47f + 0.07f * (Companies[Company[Foe]].Grit - Grit) + (Named[Foe] ? 0.12f : 0.f)) * (Breath[Foe] < 0.3f ? 0.6f : 1.f), R = Rand.Next(); const float Seconds = 1.f / ActRate[I];
	if (R < Skill) { Begin(Foe, EAct::Parry, Seconds, int(Rand.Next() * 1.999f)); Yaw[Foe] += Wrap(std::atan2(-A, -B) - Yaw[Foe]) * 0.6f; Breath[Foe] = std::max(0.f, Breath[Foe] - 0.05f); }
	else if (R < Skill + 0.15f) { Begin(Foe, EAct::Dodge, 0.6f); const float Way = Rand.Next() < 0.5f ? -0.7f : 0.7f; VX[Foe] += (A - B * Way) / L * 2.6f; VZ[Foe] += (B + A * Way) / L * 2.6f; Breath[Foe] = std::max(0.f, Breath[Foe] - 0.08f); }
}
void FBattle::Think(int I, float Dt)
{
	const FCompany& U = Companies[Company[I]]; const float PX = X[I], PZ = Z[I]; const int S = Side[I]; const EArm T = EArm(Arm[I]); float DX = 0, DZ = 0;
	const float Wade = WaterAt(PX, PZ, Tide) - Y[I], Slow = Wade > 0.35f ? std::max(0.35f, 1.f - Wade * 0.55f) : 1.f; if ((Wade > 1.55f && Hurt(I, 0.48f * Dt)) || (Wade > 0.5f && Act[I] == EAct::Down && Hurt(I, 0.12f * Dt))) return;
	Cooldown[I] -= Dt; Poise[I] = std::min(1.f, Poise[I] + Dt * 0.22f); Breath[I] = std::min(1.f, Breath[I] + Dt * 0.055f);
	if (Act[I] == EAct::Down || Act[I] == EAct::Rise || Act[I] == EAct::Stagger) { WantX[I] = WantZ[I] = 0; return; }
	if (U.State == EState::Rout)
	{
		Target[I] = -1; Ready[I] = 0; if (std::fabs(PX) > 860.f) { Out[I] = 1; return; }
		if (S == 0 && PX > TownX)
		{      // the blacks run for the main gate, or round the north end of the wall, whichever is nearer
			const bool bRound = PZ < (WallEndZ + GateZ) * 0.5f; const float A = TownX - 2.f - PX, B = (bRound ? WallEndZ - 14.f - 20.f * Seed[I] : GateZ) - PZ, L = std::max(1.f, std::hypot(A, B)); if (!bRound && PX < TownX + 9.f && std::fabs(B) < 14.f) { Out[I] = 1; return; }
			DX = A / L * 4.1f; DZ = B / L * 4.1f + Seed[I] - 0.5f;
		}
		else { DX = -Armies[S].Dir * 4.1f; DZ = (PZ > 100.f ? -1.2f : 0.f) + Seed[I] - 0.5f; }
	}
	else
	{
		int Foe = Target[I]; const bool bEngaged = U.State == EState::Melee || U.Distance < 45.f;
		if (Foe >= 0) { const float A = X[Foe] - PX, B = Z[Foe] - PZ; if (Dead[Foe] > 0.f || Out[Foe] || A * A + B * B > 60.f) Foe = -1; }
		if (Act[I] == EAct::Ready && (Foe < 0 ? bEngaged || ((Frame + I) & 15) < Slices : (Frame + I * 7) % 40 < Slices)) Foe = PickFoe(I, bEngaged ? 5.5f : 3.f);
		Target[I] = Foe; Ready[I] += ((bEngaged ? 1.f : 0.f) - Ready[I]) * std::min(1.f, Dt * 3.f);
		if (Foe >= 0)
		{
			const float A = X[Foe] - PX, B = Z[Foe] - PZ, L = std::max(0.01f, std::hypot(A, B)), R = Reach[T]; Face(I, std::atan2(A, B), Dt * 7.f); const int Others = int(Pressed[Foe]) - 1;
			// a man in the front works at the edge of his reach and steps in to strike. One who is spent or badly hurt gives ground, and one with no room waits behind a friend's shoulder, looking for a gap.
			const bool bGive = Breath[I] < 0.22f || (Health[I] < 0.4f && Pressed[I] > 1), bRoom = L < R || Others < (T == Spear ? 3 : 2);
			const float Hold = bGive ? R * 1.8f : !bRoom ? R + 1.2f : Cooldown[I] > 0.45f ? R * 0.95f : R * 0.72f, Off = L - Hold; float V = std::clamp(Off * 2.6f, -1.5f, 2.9f);
			if (T == Bow) V = L < 4.f ? -1.6f : 0.f;
			const float Round = T == Bow || std::fabs(Off) > 1.f || Busy(I) ? 0.f : std::sin(Time * (0.35f + 0.4f * Seed[I]) + Seed[I] * 40.f) * (bRoom ? 0.6f : 1.1f); DX = (A * V - B * Round) / L; DZ = (B * V + A * Round) / L;
			if (L < R && Cooldown[I] <= 0.f && Act[I] == EAct::Ready && Swinging[Foe] < 2) Swing(I, Foe);
		}
		else if (U.State == EState::Melee && T != Bow && U.Foe >= 0)
		{
			const FCompany& V = Companies[U.Foe]; const float A = V.X + (Seed[I] - 0.5f) * 22.f - PX, B = V.Z + float(Slot[I] % 15 - 7) * 1.4f - PZ, L = std::max(1.f, std::hypot(A, B)); DX = A / L * 2.3f; DZ = B / L * 2.3f; Face(I, std::atan2(A, B), Dt * 5.f);
		}
		else
		{
			float SX, SZ; SlotOf(U, Slot[I], SX, SZ); const float A = SX - PX, B = SZ - PZ, L = std::hypot(A, B); if (L > 0.35f) { const float V = std::min(L * 1.3f, U.Speed + 1.6f); DX = A / L * V; DZ = B / L * V; }
			Face(I, L > 2.5f ? std::atan2(A, B) : U.Yaw, Dt * 4.f); if (T == Bow && U.Foe >= 0 && U.Distance < 165.f && U.Distance > 13.f && Cooldown[I] <= 0.f && Act[I] == EAct::Ready && Time >= U.Delay) Loose(I, U);
		}
	}
	const int C = CellOf(PX, PZ);      // nobody stands inside anybody else, and running into someone hurts
	for (int J = -1; J <= 1; ++J) for (int K = -1; K <= 1; ++K)
	{
		const int CC = C + J * GX + K; if (CC < 0 || CC >= GX * GZ) continue;
		for (int O = Head[CC]; O >= 0; O = NextIn[O])
		{
			if (O == I) continue; const float A = PX - X[O], B = PZ - Z[O], D = A * A + B * B; if (D > 0.8f || D == 0.f) continue; const float L = std::sqrt(D), F = (0.9f - L) * 3.4f / L; DX += A * F; DZ += B * F;
			if (O == Player || Act[O] != EAct::Ready || Act[I] != EAct::Ready) continue; const float Into = -((VX[I] - VX[O]) * A + (VZ[I] - VZ[O]) * B) / L;
			if (Side[O] != S && Into > 2.6f && Rand.Next() < 0.5f) { Throw(O, -A / L, -B / L, Into * 0.7f, 0.25f * Into); VX[I] *= 0.35f; VZ[I] *= 0.35f; if (Rand.Next() < 0.3f) Throw(I, A / L, B / L, 0.8f, 0.3f); }      // the shock of a charge
		}
	}
	if (Act[I] == EAct::Ready || Act[I] == EAct::Swing || Act[I] == EAct::Loose) { const float L = std::hypot(DX, DZ), M = 4.6f * Slow, K0 = L > M ? M / L : Slow, Climb = L > 0.6f ? HeightAt(PX + DX / L * 1.5f, PZ + DZ / L * 1.5f) - Y[I] : 0.f, K = K0 * std::clamp(1.f - Climb * 0.55f, 0.35f, 1.12f); WantX[I] = DX * K; WantZ[I] = DZ * K; } else WantX[I] = WantZ[I] = 0;
	if (U.State == EState::Rout) Face(I, std::atan2(DX, DZ), Dt * 6.f);
}
void FBattle::Loose(int I, const FCompany& U)
{
	const FCompany& V = Companies[U.Foe]; Cooldown[I] = 6.5f + Rand.Next() * 4.f; Begin(I, EAct::Loose, SwingTime); Tell(EEvent::Loose, I, 1.5f, std::sin(Yaw[I]), std::cos(Yaw[I]), Side[I], EMet::Air, 0.6f); const float T = U.Distance / 36.f, TX = V.X + (Rand.Next() - 0.5f) * 24.f, TZ = V.Z + (Rand.Next() - 0.5f) * 26.f, H = Y[I] + 1.6f;
	Shoot(X[I], H, Z[I], (TX - X[I]) / T, (HeightAt(TX, TZ) - H) / T + Gravity * T / 2.f, (TZ - Z[I]) / T, Side[I], 0.55f, false);
}
void FBattle::Strike(int I)
{
	const int T = Target[I]; if (T < 0 || Dead[T] > 0.f || Out[T]) { Tell(EEvent::Blow, I, 1.2f, std::sin(Yaw[I]), std::cos(Yaw[I]), Side[I], EMet::Air, 0.4f); return; } const float A = X[T] - X[I], B = Z[T] - Z[I], L = std::max(0.01f, std::hypot(A, B)), DX = A / L, DZ = B / L, Grit = Companies[Company[I]].Grit; if (L > Reach[Arm[I]] * 1.25f || (T != Player && Act[T] == EAct::Dodge)) { Tell(EEvent::Blow, I, 1.2f, DX, DZ, Side[I], EMet::Air, 0.5f); return; }
	const EMet Guard = T != Player && Arm[T] == Blade ? EMet::Shield : EMet::Weapon;
	if (T == Player)
	{
		if (Rand.Next() > 0.7f || !OnPlayerHit) return; const EBlow R = OnPlayerHit(0.09f + Rand.Next() * 0.05f, DX, DZ); Tell(EEvent::Blow, T, 1.3f, DX, DZ, Side[I], R == EBlow::Landed ? EMet::Flesh : Guard, R == EBlow::Turned ? 1.f : 0.6f);
		if (R == EBlow::Turned) Throw(I, -DX, -DZ, 2.6f, 0.75f); else if (R == EBlow::Blocked) Cooldown[I] += 0.3f; return;
	}
	if (Act[T] == EAct::Parry)
	{
		Tell(EEvent::Blow, T, 1.35f, DX, DZ, Side[I], Guard, 0.4f + 0.5f * Rand.Next()); VX[T] += DX * 0.7f; VZ[T] += DZ * 0.7f; Cooldown[I] += 0.25f;
		if (Rand.Next() < 0.12f) { Throw(T, DX, DZ, 1.4f, 0.35f); return; }                                          // beaten through the guard
		if (Rand.Next() < 0.4f) { Target[T] = I; Cooldown[T] = 0.f; } if (Rand.Next() < 0.12f) Throw(I, -DX, -DZ, 1.f, 0.3f); return;      // the answer comes straight back
	}
	// most of what gets through is taken on mail and padding: it knocks a man about rather than killing him
	const bool bDown = Act[T] == EAct::Down;
	const float High = (Y[I] - Y[T]) * 0.25f;      // a blow from higher ground carries more
	if (!bDown && Rand.Next() < 0.7f) Throw(T, DX, DZ, 1.f + Rand.Next() * 1.3f, std::max(0.1f, (Arm[I] == Spear ? 0.26f : 0.34f) + High));
	const bool bWound = Rand.Next() < WoundChance * Grit * (bDown ? 4.f : 1.f) * (Named[T] ? 7.f : 1.f), bKilled = bWound && Hurt(T, 0.3f + Rand.Next() * 0.45f); Tell(EEvent::Blow, T, bDown ? 0.3f : 1.2f, DX, DZ, Side[I], bWound ? EMet::Flesh : EMet::Armour, bWound ? 0.9f : 0.5f, bKilled);
}
void FBattle::Step(float Dt)
{
	Dt = std::clamp(Dt, 0.f, 0.05f); if (Dt <= 0.f) return; Time += Dt; ++Frame; Tide = TideAt(Time); if (NextOut < WolvesEnd && bSallied) Emerge(); BuildGrid();
	for (int U = Frame % 15; U < int(Companies.size()); U += 15) Command(U, Dt * 15.f);
	if (Frame % 15 == 0) { Census(); ScorePoints(Dt * 15.f); }
	if (Frame % Slices == 0)
	{
		std::fill(Pressed.begin(), Pressed.end(), uint8_t(0)); std::fill(Swinging.begin(), Swinging.end(), uint8_t(0));
		for (int I = 0; I < Count; ++I) { const int T = Target[I]; if (T < 0 || Dead[I] > 0.f || Out[I]) continue; if (Pressed[T] < 255) ++Pressed[T]; if (Act[I] == EAct::Swing && !Struck[I] && Swinging[T] < 255) ++Swinging[T]; }
	}
	for (int I = Frame % Slices; I < Count; I += Slices) if (Dead[I] == 0.f && !Out[I]) Think(I, Dt * Slices);
	// a man on his feet can choose where he goes; one who has been knocked off balance slides on until friction stops him
	const float Firm = 1.f - std::exp(-Dt * 7.f), Loosely = 1.f - std::exp(-Dt * 3.2f);
	for (int I = 0; I < Count; ++I)
	{
		if (Out[I]) continue;
		if (Dead[I] > 0.f) { if (Dead[I] < 1.f) { const float Was = Dead[I]; Dead[I] = std::min(1.f, Dead[I] + Dt * 1.1f); VX[I] -= VX[I] * Loosely; VZ[I] -= VZ[I] * Loosely; X[I] += VX[I] * Dt; Z[I] += VZ[I] * Dt; PierPush(X[I], Z[I], 0.35f); Y[I] = HeightAt(X[I], Z[I]); if (Was < 0.55f && Dead[I] >= 0.55f) Tell(EEvent::Fall, I, 0.1f, std::sin(Yaw[I] + Fall[I]), std::cos(Yaw[I] + Fall[I]), Side[I], EMet::Armour, 1.f, true); } continue; }
		const float K = Act[I] == EAct::Ready || Act[I] == EAct::Swing || Act[I] == EAct::Loose || Act[I] == EAct::Rise ? Firm : Loosely;
		VX[I] += (WantX[I] - VX[I]) * K; VZ[I] += (WantZ[I] - VZ[I]) * K; const float V = std::hypot(VX[I], VZ[I]);
		if (V > 0.05f) { X[I] = std::clamp(X[I] + VX[I] * Dt, -HalfW + 1.f, HalfW - 1.f); Z[I] = std::clamp(Z[I] + VZ[I] * Dt, -HalfD + 1.f, HalfD - 1.f); PierPush(X[I], Z[I], 0.35f); Y[I] = HeightAt(X[I], Z[I]); Phase[I] = std::fmod(Phase[I] + V * Dt * 2.5f, 6.2831853f); }
		Amp[I] += (std::min(1.f, V / 3.4f) - Amp[I]) * std::min(1.f, Dt * 8.f); if (Act[I] == EAct::Ready) continue;
		const float Was = ActT[I]; ActT[I] += Dt * ActRate[I]; if (Act[I] == EAct::Down && Was < 0.3f && ActT[I] >= 0.3f) Tell(EEvent::Fall, I, 0.1f, std::sin(Yaw[I] + Fall[I]), std::cos(Yaw[I] + Fall[I]), Side[I], EMet::Armour, 0.7f);
		if (Act[I] == EAct::Swing && ActT[I] > 0.5f && !Struck[I]) { Struck[I] = 1; Strike(I); if (Act[I] != EAct::Swing) continue; }
		if (ActT[I] >= 1.f) { if (Act[I] == EAct::Down) { Begin(I, EAct::Rise, 1.f + Rand.Next() * 0.3f); Cooldown[I] = 1.4f; } else { Act[I] = EAct::Ready; ActT[I] = 0.f; } }
	}
	MoveArrows(Dt);
}
void FBattle::ScorePoints(float Dt)
{
	for (int I = 0; I < 3; ++I)
	{
		FHoldPoint& P = Points[I]; float C[2] = {0, 0}; Near(P.X, P.Z, P.R, [&](int K, float) { C[Side[K]] += 1.f; }); const float Sum = C[0] + C[1]; if (I == 2 && Sum > 1100.f && !bCrossing) { bCrossing = true; Emit(EEvent::CrossingFills, P.X, P.Y, P.Z); } if (Sum > 20.f) P.Hold = std::clamp(P.Hold + (C[1] - C[0]) / Sum * Dt * 0.09f, -1.f, 1.f);
		P.bFlooded = Tide - P.Y > 0.7f; const int Was = P.Owner; if (P.Hold < -0.5f) P.Owner = 0; else if (P.Hold > 0.5f) P.Owner = 1; if (P.Owner != Was) Emit(EEvent::PointTaken, P.X, P.Y, P.Z, P.Owner, I);
		if (P.Owner >= 0 && !P.bFlooded) Drained[1 - P.Owner] += Dt * 0.022f;
	}
	for (int S = 0; S < 2; ++S) Resolve[S] = std::clamp((float(Fielded[S]) / Initial[S] - BreakAt) / (1.f - BreakAt) * 100.f - Drained[S], 0.f, 100.f);
	if (!bFated && (Resolve[0] <= 0.f || Resolve[1] <= 0.f || Time > TimeLimit)) Decide(Resolve[0] >= Resolve[1] ? 0 : 1);
}
}
