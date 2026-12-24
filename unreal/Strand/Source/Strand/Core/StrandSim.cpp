#include "StrandSim.h"
#include "StrandFigure.h"
#include "StrandGround.h"
#include <cmath>

namespace Strand
{
namespace
{
constexpr float Pi = 3.14159265f, Slope = 0.0075f, Mid = 2.2f, GridCell = Ground::CellSize, StartX = 190.f, BreakAt = 0.35f, SwingTime = 0.75f, WoundChance = 0.041f;
constexpr int HX = int(FieldW / GridCell) + 1, HZ = int(FieldD / GridCell) + 1;
constexpr std::array<float, 3> Reach{1.75f, 2.75f, 1.6f}, Period{1.9f, 2.3f, 2.4f};

// Intersect a short segment with one pier. A melee stroke or a single
// arrow step is always shorter than the clear gap between two piers.
bool PierContact(float X,float Z,float DX,float DZ,float& Enter)
{
	if (std::abs(X)>5.4f+std::abs(DX)) return false;
	const int K=int(std::lround((Z+.5f*DZ)/BridgeStep));
	if (!PierExists(K)) return false;
	float Exit=1.f;
	Enter=0.f;
	auto Clip=[&](float P,float V,float R)
	{
		if (std::abs(V)<1.e-6f) return std::abs(P)<R;
		const float A=(-R-P)/V,B=(R-P)/V;
		Enter=std::max(Enter,std::min(A,B));
		Exit=std::min(Exit,std::max(A,B));
		return Enter<=Exit;
	};
	return Clip(X,DX,5.4f) && Clip(Z-K*BridgeStep,DZ,3.2f);
}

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
	static const std::vector<float> Grid = []
	{
		std::vector<float> G(size_t(HX) * HZ);
		for (int J = 0; J < HZ; ++J) for (int I = 0; I < HX; ++I)
		{
			const float X = I * GridCell - HalfW, Z = J * GridCell - HalfD;
			if (((I | J) & 1) && !Ground::InnerField(X, Z)) continue;
			G[size_t(J) * HX + I] = RawHeight(X, Z);
		}
		// Midpoints on the fine side of a shared edge lie exactly on the coarse triangle.
		constexpr int R = Ground::TileSize / Ground::CellSize;
		for (int K = 1 - R; K < R; K += 2) for (int S : {-R, R})
		{
			const int A = (HZ / 2 + S) * HX + HX / 2 + K, B = (HZ / 2 + K) * HX + HX / 2 + S;
			G[A] = .5f * (G[A - 1] + G[A + 1]);
			G[B] = .5f * (G[B - HX] + G[B + HX]);
		}
		return G;
	}();
	return Grid;
}
}

const std::array<FArmy, 2> Armies{{
	{"The Blacks", 9000, 1.f, 1.72f, {0.42f, 0.34f, 0.24f}},
	{"The Greens", 12000, -1.f, 1.f, {0.5f, 0.3f, 0.2f}},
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
	H += 6.5f * (1.f - Smooth(8.f, 85.f, std::hypot(X + 55.f, Z + 230.f)));      // Sept Hill
	H += Smooth(-400.f, -560.f, Z) * (5.f + 26.f * std::pow(Fbm(X * 0.0065f + 3.f, Z * 0.009f, 4), 1.5f));
	H += Smooth(880.f, 1180.f, std::fabs(X)) * (6.f + 46.f * Fbm(X * 0.006f, Z * 0.006f + 40.f, 4)) * Smooth(520.f, 200.f, Z);
	return Ground::RiverBank(X, Z, H + Ground::Foothills(X, Z) - Smooth(540.f, 780.f, Z) * 9.f);
}
float HeightAt(float X, float Z)
{
	// Match the actual two rendered triangles, including their diagonal, at both spacings.
	const int Step = Ground::InnerField(X, Z) ? 1 : 2;
	const float Inv = Step == 1 ? 1.f / GridCell : .5f / GridCell;
	const float U = std::clamp(X + HalfW, 0.f, FieldW) * Inv, V = std::clamp(Z + HalfD, 0.f, FieldD) * Inv;
	const int I = std::min(int(U), (HX - 1) / Step - 1), J = std::min(int(V), (HZ - 1) / Step - 1);
	const float A = U - I, B = V - J;
	const float* D = HeightGrid().data() + (size_t(J) * HX + I) * Step;
	const float Right = D[Step], Far = D[HX * Step];
	if (A + B <= 1.f) return D[0] + A * (Right - D[0]) + B * (Far - D[0]);
	const float Corner = D[(HX + 1) * Step];
	return Corner + (1.f - A) * (Far - Corner) + (1.f - B) * (Right - Corner);
}
float TideAt(float Time) { return TideLow + (TideHigh - TideLow) * Smooth(TideStart, TideFull, Time); }
float ShoreZ(float Tide) { return (Mid - Tide + 0.45f) / Slope; }
bool PierExists(int K) { const float Z = K * BridgeStep; return Z >= BridgeZ0 && Z <= BridgeZ1; }
bool PierPush(float& X, float& Z, float Radius)
{
	if (X > 7.f || X < -7.f) return Ground::Clear(X, Z, Radius);
	const int K = int(std::lround(Z / BridgeStep)); if (!PierExists(K)) return false;
	const float DZ = Z - K * BridgeStep, OX = 5.4f + Radius - std::fabs(X), OZ = 3.2f + Radius - std::fabs(DZ);
	if (OX <= 0 || OZ <= 0) return false;
	if (OX < OZ) X += X < 0 ? -OX : OX; else Z += DZ < 0 ? -OZ : OZ;
	return true;
}

// Physical travel after resolving collisions drives both gait and footfall audio.
// Keep sideways momentum along walls, without accumulating speed into them.
void MoveOnGround(float& X, float& Y, float& Z, float& VX, float& VZ, float Dt, float Radius,
                  float MaxX, float MinZ, float MaxZ)
{
	const float ToX = X + VX * Dt, ToZ = Z + VZ * Dt;
	X = std::clamp(ToX, -MaxX, MaxX);
	Z = std::clamp(ToZ, MinZ, MaxZ);
	if (X != ToX) VX = 0;
	if (Z != ToZ) VZ = 0;
	const float BeforeX = X, BeforeZ = Z;
	if (PierPush(X, Z, Radius))
	{
		const float A = X - BeforeX, B = Z - BeforeZ;
		const float Into = std::min(0.f, A * VX + B * VZ) / std::max(1.e-12f, A*A + B*B);
		VX -= Into * A;
		VZ -= Into * B;
	}
	Y = HeightAt(X, Z);
}

void AdvanceGait(float& Phase, float& Amp, float Distance, float Dt, float Response, float ShortStep, float Legs)
{
	if (Dt <= 0.f) return;
	Amp += (std::min(1.f, Distance / (3.9f * Dt)) - Amp) * Response;
	if (Distance < .02f * Dt) return;
	// The soldier kit's planted walk and run cycles cover 1.45*1.05 and 3.9*.70 metres.
	// Mirror the renderer's idle/walk/run blends when shortening a step.
	const float Run = std::clamp((Amp - .6f) / .35f, 0.f, 1.f);
	float Stride=1.5225f*std::clamp(Amp/.35f,.46f,1.f)+1.2075f*Run;
	if (ShortStep>0.f)
	{
		const float U=std::clamp((Amp-.24f)/.39f,0.f,1.f);
		const float Guard=ShortStep*std::clamp(Amp*3.4f,.42f,1.f);
		Stride=Guard+(Stride-Guard)*U*U*(3.f-2.f*U);
	}
	// A shove on the first frame of a stride must not spin through a
	// complete walk cycle while the actor is still at idle amplitude.
	Stride=std::max(Stride*Legs,Distance/(Dt*2.45f));
	Phase = std::fmod(Phase + 2.f * Pi * Distance / Stride, 2.f * Pi);
}

float SlopeSpeed(float Rise)
{
	// Vertical change across a 1.5 m lookahead. Steep descents need braking too.
	const float Grade = Rise / 1.5f;
	return std::clamp(1.f - .82f * Grade - 1.4f * Grade * Grade, .35f, 1.08f);
}

// ---------------------------------------------------------------- mustering
FBattle::FBattle(uint32_t InSeed, float Scale) : Points{{{"Sept Hill", -10.f, -230.f, 55.f}, {"Stone Bridge", 0.f, 0.f, 50.f}, {"Mander Ford", 30.f, 215.f, 55.f}}}, Rand(InSeed)
{
	for (int S = 0; S < 2; ++S) { Initial[S] = std::max(1, int(std::lround(Armies[S].Men * Scale / 150.f))) * 150; Count += Initial[S]; }
	Alive = Fielded = Initial; Player = Count; const size_t N = size_t(Count) + 1;
	for (auto* V : {&X, &Y, &Z, &VX, &VZ, &WantX, &WantZ, &Yaw, &Health, &Cooldown, &Dead, &Phase, &Amp, &Ready, &Seed, &ActT, &ActRate, &Poise, &Breath, &Fall}) V->assign(N, 0.f);
	TurnRate.assign(N, 0.f);
	LastSwing.assign(N, 255);
	for (auto* V : {&Side, &Arm, &Out, &Struck, &Move, &Pressed, &Swinging}) V->assign(N, 0);
	Act.assign(N, EAct::Ready); Taken.assign(N, FTaken{}); std::fill(Poise.begin(), Poise.end(), 1.f); std::fill(Breath.begin(), Breath.end(), 1.f);
	Legs.assign(N, 1.f); for (int I = 0; I < Count; ++I) Legs[I] = FigureOf(I).Stride;
	Company.assign(N, -1); Slot.assign(N, 0); Target.assign(N, -1); NextIn.assign(N, -1); Head.assign(size_t(GX) * GZ, -1);
	for (FHoldPoint& P : Points) P.Y = HeightAt(P.X, P.Z);
	Muster(); Stamp.assign(N, 0.f); for (int I = 0; I < Count; ++I) Stamp[I] = StampOf(I, Seed[I]);
	Out[Player] = 1; Health[Player] = 1.f; BuildGrid(); Census();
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
void FBattle::Tell(EEvent Type, int Who, float High, float DirX, float DirZ, int BySide, EMet Met, float Strength, bool bKilled) { if (Heard(Who)) Events.push_back({Type, X[Who] - DirX * 0.3f, Y[Who] + High, Z[Who] - DirZ * 0.3f, DirX, 0, DirZ, BySide, bKilled, Who, Met, Strength}); }

// ---------------------------------------------------------------- harm
bool FBattle::Hurt(int I, float Damage, bool bByPlayer)
{
	if (Dead[I] > 0.f || Out[I]) return false;
	if (I == Player) { if (OnPlayerHit) (void)OnPlayerHit(Damage, 0.f, 0.f); return false; }
	Health[I] -= Damage; if (Health[I] > 0.f) return false;
	Dead[I] = 0.001f; Act[I] = EAct::Ready; ActT[I] = 0; --Alive[Side[I]];
	// He falls the way the last blow sent him, whether or not it also knocked him off his feet.
	if (Time - Taken[I].Time < 0.05f) Fall[I] = Wrap(std::atan2(Taken[I].DirX, Taken[I].DirZ) - Yaw[I]);
	FCompany& U = Companies[Company[I]]; --U.Alive; U.Morale -= 0.0072f / Armies[U.Side].Grit; if (bByPlayer) ++PlayerKills;
	return true;
}
void FBattle::Telegraph(float Facing,float Range,float HalfAngle,int Combo,float UntilImpact)
{
	// React to the visible wind-up. A preoccupied or exhausted opponent
	// cannot conjure a new defence on the frame the weapon arrives.
	const float S=std::sin(Facing),C=std::cos(Facing),Edge=std::cos(HalfAngle+.18f);
	Near(X[Player],Z[Player],Range+.48f,[&](int K,float D)
	{
		if (Side[K]==Side[Player] || Busy(K) || Arm[K]==Bow || Breath[K]<.16f || Poise[K]<.23f) return;
		const float L=std::max(.01f,std::sqrt(D)),A=(X[K]-X[Player])/L,B=(Z[K]-Z[Player])/L;
		const float Attention=-A*std::sin(Yaw[K])-B*std::cos(Yaw[K]);
		if (A*S+B*C<Edge || Attention<.38f || Obstruction(K,Player,L,-A,-B)!=0.f) return;
		const float Alert=(Target[K]==Player ? .85f : .54f)*Attention*(.5f+.5f*Breath[K]);
		const float Read=Rand.Next();
		if (Read>Alert) return;
		Target[K]=Player;
		TurnRate[K]=0.f;
		if (Read<Alert*(Combo==2 ? .5f : .78f))
		{
			Begin(K,EAct::Parry,std::max(.34f,UntilImpact*2.2f),Combo&1);
			Breath[K]-=.06f;
		}
		else
		{
			Begin(K,EAct::Dodge,.56f);
			const float SideStep=(A*C-B*S>0.f ? 1.f : -1.f)*(HalfAngle<.55f ? 3.9f : 1.6f);
			VX[K]+=A*2.7f+B*SideStep; VZ[K]+=B*2.7f-A*SideStep;
			Breath[K]-=.11f;
		}
	});
}
FHits FBattle::Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push)
{
	FHits H; const float S = std::sin(Facing), C = std::cos(Facing), Edge = std::cos(HalfAngle);
	// Find the nearest unoccluded contact along the line of the blow.
	// A thrust stops at one body. A sweeping cut can carry to a neighbour.
	struct FVictim { int Index; float Distance,Score; };
	std::vector<FVictim> Candidates;
	const bool Thrust=HalfAngle<.55f;
	Near(AtX, AtZ, Range, [&](int K, float D)
	{
		if (Side[K]==BySide || K==Player) return;
		const float L=std::max(.01f,std::sqrt(D)), A=(X[K]-AtX)/L, B=(Z[K]-AtZ)/L;
		const float FacingDot=A*S+B*C;
		if (FacingDot<Edge && (L>.9f || FacingDot<.15f)) return;
		float Enter;
		if (PierContact(AtX,AtZ,X[K]-AtX,Z[K]-AtZ,Enter)) return;
		bool Covered=false;
		Near(AtX,AtZ,L,[&](int O,float)
		{
			if (K==O || O==Player || Act[O]==EAct::Down) return;
			const float U=X[O]-AtX,V=Z[O]-AtZ, Along=U*A+V*B;
			if (Along>.22f && Along<L-.22f && std::abs(U*B-V*A)<.265f) Covered=true;
		});
		if (!Covered) Candidates.push_back({K,L,L+(Thrust ? 2.f : .65f)*(1.f-FacingDot)});
	});
	std::sort(Candidates.begin(),Candidates.end(),[](const FVictim& A,const FVictim& B){return A.Score<B.Score;});
	for (const FVictim& V : Candidates)
	{
		if (H.Struck>=(Thrust ? 1 : 2)) break;
		const int K=V.Index;
		const float A=(X[K]-AtX)/V.Distance, B=(Z[K]-AtZ)/V.Distance;
		if (H.Struck) { Damage*=.58f; Push*=.58f; }
		++H.Struck; const bool bFacing = std::cos(Yaw[K]) * B + std::sin(Yaw[K]) * A < -0.3f;
		if (bFacing && Act[K]==EAct::Parry && ActT[K]>.14f && ActT[K]<.79f && Arm[K]!=Bow)
		{
			const float Cost=(Push>4.f ? .72f : .34f)*(Arm[K]==Spear ? 1.2f : 1.f);
			H.Caught=true;
			Mark(K,A,-.15f,B,1.35f,.4f*Push,Player,Arm[K]==Blade ? EMet::Shield : EMet::Weapon);
			Tell(EEvent::Blow,K,1.35f,A,B,BySide,Arm[K]==Blade ? EMet::Shield : EMet::Weapon,.8f);
			if (Poise[K]<=Cost) Throw(K,A,B,Push*.75f,Cost);
			else
			{
				Poise[K]-=Cost;
				Target[K]=Player;
				VX[K]+=A*Push*.4f; VZ[K]+=B*Push*.4f;
				Cooldown[K]=0.f;
			}
			break;
		}
		Mark(K,A,-.15f,B,Act[K]==EAct::Down ? .25f : 1.3f,.4f*Push,Player,EMet::Flesh);
		Throw(K, A, B, Push, Damage > 1.4f ? 1.f : 0.55f); const bool bKilled = Hurt(K, Damage, true); H.Killed += bKilled; Tell(EEvent::Blow, K, 1.2f, A, B, BySide, EMet::Flesh, std::min(1.f, Damage * 0.7f), bKilled);
	}
	return H;
}
FHits FBattle::Fling(float AtX, float AtZ, float Radius, float Speed, float Damage, int BySide, bool bByPlayer, float WayX, float WayZ)
{
	FHits H;
	const float Way = std::hypot(WayX, WayZ);
	Near(AtX, AtZ, Radius, [&](int K, float D2)
	{
		if (Side[K] == BySide) return;
		const float L = std::sqrt(D2), Share = 1.f - .7f * L / Radius;
		float A = X[K] - AtX, B = Z[K] - AtZ;
		// A man right under it goes any way. The rest are thrown outwards, or along with the sweep.
		if (L < .15f) { const float Any = Rand.Next() * 6.2831853f; A = std::sin(Any); B = std::cos(Any); }
		else { A /= L; B /= L; }
		if (Way > .001f) { A = .4f * A + WayX / Way; B = .4f * B + WayZ / Way; const float N = std::max(.01f, std::hypot(A, B)); A /= N; B /= N; }
		++H.Struck;
		if (K == Player) { if (OnPlayerHit) OnPlayerHit(Damage * Share * .5f, A, B); return; }
		Mark(K, A, .55f, B, .8f, .75f * Speed * Share, -1, EMet::Armour);
		// Throw adds half as much again to a man who goes down.
		Throw(K, A, B, Speed * Share / 1.5f, 2.f * Share);
		const bool bKilled = Hurt(K, Damage * Share, bByPlayer);
		H.Killed += bKilled;
		Tell(EEvent::Blow, K, .9f, A, B, BySide, EMet::Armour, 1.f, bKilled);
	});
	return H;
}
void FBattle::Unseat(int I, float AtX, float AtZ, float Facing, float SpeedX, float SpeedZ, float Damage)
{
	if (I == Player || Out[I] || Dead[I] > 0.f) return;
	X[I] = AtX; Z[I] = AtZ; Y[I] = HeightAt(AtX, AtZ); Yaw[I] = Facing; VX[I] = SpeedX; VZ[I] = SpeedZ;
	const float L = std::hypot(SpeedX, SpeedZ), A = L > .2f ? SpeedX / L : std::sin(Facing), B = L > .2f ? SpeedZ / L : std::cos(Facing);
	// A blow a moment ago says better which way he goes.
	if (Time - Taken[I].Time > .1f) Mark(I, A, .1f, B, 1.4f, .3f, -1, EMet::Armour);
	Throw(I, A, B, 0.f, 2.f);
	Hurt(I, Damage);
}
int FBattle::Burn(float AtX, float AtZ, float Radius, float Damage, int BySide, bool bByPlayer)
{
	int Kills = 0; std::vector<int> Shaken;
	Near(AtX, AtZ, Radius, [&](int K, float)
	{
		if (Side[K] == BySide) return;
		if (K != Player && std::find(Shaken.begin(), Shaken.end(), Company[K]) == Shaken.end()) Shaken.push_back(Company[K]);
		if (Hurt(K, K == Player ? Damage * 0.5f : Damage, bByPlayer)) ++Kills; else if (K != Player && Act[K] != EAct::Down && Rand.Next() < 0.2f) { const float A = X[K] - AtX, C = Z[K] - AtZ, L = std::max(0.3f, std::hypot(A, C)); Mark(K, A / L, .2f, C / L, 1.f, 1.2f, -1, EMet::Armour); Throw(K, A / L, C / L, 3.f, 0.7f); }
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
		// Short chords approximate gravity near a ridge. Sweep each chord
		// continuously so even a glancing contact between samples registers.
		const float Speed = std::sqrt(A.VX[I] * A.VX[I] + A.VY[I] * A.VY[I] + A.VZ[I] * A.VZ[I]);
		const int Hops = std::max(1, int(std::ceil(Speed * Dt / .65f)));
		const float H = Dt / Hops;
		for (int S = 0; S < Hops && A.On[I]; ++S)
		{
			const float X0=A.X[I],Y0=A.Y[I],Z0=A.Z[I];
			A.X[I] += A.VX[I] * H; A.Y[I] += (A.VY[I] - .5f * Gravity * H) * H; A.Z[I] += A.VZ[I] * H;
			A.VY[I] -= Gravity * H;
			const float DX=A.X[I]-X0,DY=A.Y[I]-Y0,DZ=A.Z[I]-Z0;
			const float Ground=HeightAt(A.X[I],A.Z[I]),Over=A.Y[I]-Ground;
			float Best=2.f,Enter;
			if (std::min(Y0,A.Y[I])<=BridgeDeck && PierContact(X0,Z0,DX,DZ,Enter)
				&& Y0+DY*Enter<=BridgeDeck) Best=Enter;
			if (Over>3.f && Best>1.f) continue;
			if (Over<=0.f)
			{
				const float Start=std::max(0.f,Y0-HeightAt(X0,Z0));
				Best=std::min(Best,Start/std::max(.00001f,Start-Over));
			}
			int Hit=-1;
			const float Span2=DX*DX+DZ*DZ;
			Near(X0+.5f*DX,Z0+.5f*DZ,1.2f,[&](int K,float)
			{
				if (Side[K]==A.Side[I]) return;
				const bool Prone=Act[K]==EAct::Down;
				const float Radius=Prone ? .58f : A.Mine[I] ? .41f : .34f;
				const float U=X0-X[K],V=Z0-Z[K],C=U*U+V*V-Radius*Radius;
				float First=0.f,Last=std::min(1.f,Best);
				if (Span2<1.e-9f) { if (C>0.f) return; }
				else
				{
					const float B=U*DX+V*DZ,Disc=B*B-Span2*C;
					if (Disc<0.f) return;
					const float Root=std::sqrt(Disc);
					First=std::max(0.f,(-B-Root)/Span2);
					Last=std::min(Last,(-B+Root)/Span2);
				}
				if (First>Last) return;
				const float Feet=Y[K]-Y0,HeadY=Feet+(Prone ? .48f : 1.94f);
				if (std::abs(DY)<1.e-6f) { if (Feet>0.f || HeadY<0.f) return; }
				else
				{
					const float T0=Feet/DY,T1=HeadY/DY;
					First=std::max(First,std::min(T0,T1));
					Last=std::min(Last,std::max(T0,T1));
				}
				if (First<=Last && First<Best) { Best=First; Hit=K; }
			});
			if (Best>1.f) continue;
			A.X[I]=X0+Best*DX; A.Y[I]=Y0+Best*DY; A.Z[I]=Z0+Best*DZ;
			A.On[I]=0;
			if (Hit<0)
			{
				Emit(EEvent::ArrowStuck,A.X[I],A.Y[I],A.Z[I]);
				Events.back().VX=A.VX[I]; Events.back().VY=A.VY[I]; Events.back().VZ=A.VZ[I];
				break;
			}
			const float L=std::max(1.f,std::hypot(A.VX[I],A.VZ[I])),NX=A.VX[I]/L,NZ=A.VZ[I]/L;
			const float High=A.Y[I]-Y[Hit];
			if (Hit!=Player && Arm[Hit]!=Bow && Act[Hit]==EAct::Parry && High>.47f && High<1.55f
				&& NX*std::sin(Yaw[Hit])+NZ*std::cos(Yaw[Hit])<-.55f)
			{
				Mark(Hit,NX,-.2f,NZ,High,.4f,-1,EMet::Shield);
				Tell(EEvent::Blow,Hit,High,NX,NZ,A.Side[I],EMet::Shield,.46f);
				break;
			}
			if (Hit!=Player) Mark(Hit,NX,-.2f,NZ,High,A.Mine[I] ? .9f : .55f,-1,EMet::Armour);
			if (Hit!=Player && Rand.Next()<.35f) Throw(Hit,NX,NZ,A.Mine[I] ? 2.4f : 1.2f,.25f);
			bool Killed=false;
			if (A.Mine[I] || Rand.Next()<.07f)
			{
				if (Hit==Player && OnPlayerHit) OnPlayerHit(A.Damage[I],NX,NZ);
				else Killed=Hurt(Hit,A.Damage[I],A.Mine[I]!=0);
			}
			Tell(EEvent::ArrowHit,Hit,High,NX,NZ,A.Side[I],Killed ? EMet::Flesh : EMet::Armour,Killed ? 1.f : .5f,Killed);
			if (A.Mine[I]) { Emit(EEvent::PlayerArrow,A.X[I],A.Y[I],A.Z[I]); Events.back().bKilled=Killed; }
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
	if (U.State == EState::Melee) { U.GoalX = U.X; U.GoalZ = U.Z; if (Was == EState::Form && U.Arm != Bow) Emit(EEvent::Charge, U.X, 0, U.Z, U.Side, Id); return; }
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
void FBattle::Face(int I, float To, float K)
{
	// Steering is sliced across frames, but the visible turn must be continuous.
	TurnRate[I] = Wrap(To - Yaw[I]) * std::min(1.f, K) / Slices;
}
void FBattle::Begin(int I, EAct What, float Seconds, int Which)
{
	Act[I] = What; ActT[I] = 0.f; ActRate[I] = 1.f / Seconds; Move[I] = uint8_t(Which);
	if (What != EAct::Swing) WantX[I] = WantZ[I] = 0.f;
	if (What == EAct::Stagger || What == EAct::Down || What == EAct::Rise) TurnRate[I] = 0.f;
}
void FBattle::Mark(int I, float DirX, float Up, float DirZ, float High, float Force, int By, EMet Met) { Taken[I] = {Time, DirX, Up, DirZ, High, Force, By, Met}; }
void FBattle::Throw(int I, float DirX, float DirZ, float Force, float Balance)
{
	if (I == Player || Dead[I] > 0.f) return;
	VX[I] += DirX * Force; VZ[I] += DirZ * Force; Fall[I] = Wrap(std::atan2(DirX, DirZ) - Yaw[I]); Cooldown[I] = std::max(Cooldown[I], 0.7f);
	if (Act[I] == EAct::Down) return;
	Poise[I] -= Balance; if (Poise[I] <= 0.f) { Poise[I] = 0.6f; VX[I] += DirX * Force * 0.5f; VZ[I] += DirZ * Force * 0.5f; Begin(I, EAct::Down, 1.5f + Rand.Next() * 0.9f); }
	else
	{
		const bool Heavy=Force>1.92f || Balance>.45f || Poise[I]<.23f;
		Begin(I,EAct::Stagger,(Heavy ? .70f : .43f)+.17f*Rand.Next(),Heavy ? 1 : 0);
	}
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
// The guard that answers each attack: 0 in front of him, 1 over his head, 2 down by his legs, 3 with his own weapon.
// Now and then a man beats a cut aside with the blade, but nobody stops a shove or a chop from overhead that way.
static int ParryFor(int Attack, float Luck)
{
	static constexpr int Answer[] = {1, 0, 0, 2, 2, 1, 2, 0, 1, 2};
	return Attack != 7 && Attack != 8 && Luck < .3f ? 3 : Answer[std::min(9, Attack)];
}
static constexpr float Shove = 1.2f;      // how close he has to be to reach with the shield
void FBattle::Swing(int I, int Foe)
{
	const float A = X[Foe] - X[I], B = Z[Foe] - Z[I], L = std::max(0.01f, std::hypot(A, B)), Grit = Armies[Side[I]].Grit; const bool bTired = Breath[I] < 0.3f; const int T = Arm[I];
	const bool Low=Foe!=Player && Act[Foe]==EAct::Down;
	// Favour a point attack at full extension and a rising cut or
	// a backhand in close quarters. Never repeat an upright attack.
	const float SideStep=(VX[Foe]*B-VZ[Foe]*A)/L;
	const bool Shield=Foe==Player ? Ready[Player]>.5f : Arm[Foe]!=Bow && Poise[Foe]>.53f;
	const int Options[]={0,1,2,4,5,6,8,9};
	const int Start=std::min(7,int(Rand.Next()*8.f));
	int Choice=Options[Start];
	// Bias a third of attacks without eliminating the basic cuts against shields.
	if (Rand.Next()<.34f)
	{
		if (L>.9f*Reach[T]) Choice=Shield ? 6 : 2;
		else if (SideStep>.3f || L<.68f*Reach[T]) Choice=5;
		else if (SideStep<-.3f || Shield) Choice=4;
	}
	if (Choice==LastSwing[I])
	{
		for (int J=1; J<8 && Choice==LastSwing[I]; ++J) Choice=Options[(Start+J)%8];
	}
	// Pressed chest to chest there is no room to cut, so he puts his shield into the other man and makes some.
	if (T!=Bow && L<Shove && LastSwing[I]!=7 && Rand.Next()<(L<.95f ? .42f : .2f)) Choice=7;
	if (Low) Choice=3;
	constexpr float Length[]={SwingTime,.79f,.68f,.82f,.78f,.88f,.92f,.74f,1.02f,.86f};
	Begin(I,EAct::Swing,Length[Choice]*(.93f+Rand.Next()*.14f+(bTired ? .17f : 0.f)),Choice);
	Struck[I]=0;
	if (Swinging[Foe]<255) ++Swinging[Foe];
	Breath[I] = std::max(0.f, Breath[I] - 0.13f); Cooldown[I] = Period[T] * (0.75f + Rand.Next() * 0.6f) * (bTired ? 1.5f : 1.f); const float StepIn=std::clamp((L-.68f*Reach[T])*2.7f,0.f,1.38f);
	VX[I] += A / L * StepIn; VZ[I] += B / L * StepIn;      // the step that goes with the blow
	if (Foe == Player || Busy(Foe) || Arm[Foe] == Bow) return;
	// the man being struck at sees it coming, if he is looking that way
	if (std::sin(Yaw[Foe]) * -A + std::cos(Yaw[Foe]) * -B < 0.1f * L) return;
	const float Skill = (0.47f + 0.07f * (Armies[Side[Foe]].Grit - Grit)) * (Breath[Foe] < 0.3f ? 0.6f : 1.f), R = Rand.Next(); const float Seconds = 1.f / ActRate[I];
	if (R < Skill) { Target[Foe]=I; Begin(Foe, EAct::Parry, Seconds, ParryFor(Move[I], Rand.Next())); TurnRate[Foe]=0.f; Breath[Foe] = std::max(0.f, Breath[Foe] - 0.05f); }
	else if (R < Skill + 0.15f) { Begin(Foe, EAct::Dodge, 0.6f); const float Way = Rand.Next() < 0.5f ? -0.7f : 0.7f; VX[Foe] += (A - B * Way) / L * 2.6f; VZ[Foe] += (B + A * Way) / L * 2.6f; Breath[Foe] = std::max(0.f, Breath[Foe] - 0.08f); }
}
float FBattle::Obstruction(int I,int Foe,float L,float DX,float DZ) const
{
	float Enter;
	if (PierContact(X[I],Z[I],X[Foe]-X[I],Z[Foe]-Z[I],Enter))
		return Z[I]>Z[Foe] ? 1.f : -1.f;
	float Way=0.f,Nearest=L-.26f;
	Near(X[I],Z[I],L,[&](int O,float)
	{
		if (O==I || O==Foe || Act[O]==EAct::Down) return;
		const float U=X[O]-X[I],W=Z[O]-Z[I];
		const float Along=U*DX+W*DZ,Sideways=W*DX-U*DZ;
		if (Along>.18f && Along<Nearest && std::abs(Sideways)<(Arm[I]==Spear ? .235f : .32f))
		{
			Nearest=Along;
			Way=Sideways>0.f ? -1.f : 1.f;
		}
	});
	return Way;
}
// The shock of a charge. Weight and speed carry into the man who is run into. One who has seen it coming and set his feet
// gives less than one who is caught from the side, and a spear held low can stop the runner instead.
void FBattle::Shock(int I, int O, float DirX, float DirZ, float Into)
{
	const float Front = -(std::sin(Yaw[O]) * DirX + std::cos(Yaw[O]) * DirZ);
	const bool Set = Front > .5f && Breath[O] > .25f && Poise[O] > .5f;
	const float Give = Set ? (Arm[O] == Spear ? .72f : Arm[O] == Blade ? .86f : 1.1f) : 1.22f;
	Mark(O, DirX, .1f, DirZ, 1.2f, .5f * Into * Give, I, Set && Arm[O] == Blade ? EMet::Shield : EMet::Armour);
	Throw(O, DirX, DirZ, Into * .72f * Give, .25f * Into * Give);
	VX[I] *= .35f; VZ[I] *= .35f;
	if (Rand.Next() >= (Set && Arm[O] == Spear ? .45f : .27f)) return;
	Mark(I, -DirX, .1f, -DirZ, 1.2f, .6f, O, EMet::Armour);
	Throw(I, -DirX, -DirZ, .8f, .3f);
}
void FBattle::Think(int I, float Dt)
{
	const FCompany& U = Companies[Company[I]]; const float PX = X[I], PZ = Z[I]; const int S = Side[I]; const EArm T = EArm(Arm[I]); float DX = 0, DZ = 0;
	const float Wade = Tide - Y[I], Slow = Wade > 0.35f ? std::max(0.35f, 1.f - Wade * 0.55f) : 1.f; if ((Wade > 1.55f && Hurt(I, 0.48f * Dt)) || (Wade > 0.5f && Act[I] == EAct::Down && Hurt(I, 0.12f * Dt))) return;
	Cooldown[I] -= Dt; Poise[I] = std::min(1.f, Poise[I] + Dt * 0.22f); Breath[I] = std::min(1.f, Breath[I] + Dt * 0.055f);
	if (Act[I] == EAct::Down || Act[I] == EAct::Rise || Act[I] == EAct::Stagger) { WantX[I] = WantZ[I] = TurnRate[I] = 0; return; }
	if (U.State == EState::Rout)
	{
		DX = -Armies[S].Dir * 4.1f; DZ = (PZ > 100.f ? -1.2f : 0.f) + Seed[I] - 0.5f; Target[I] = -1; Ready[I] = 0; if (std::fabs(PX) > 860.f) { Out[I] = 1; return; }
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
			const float Hold = bGive ? R * 1.8f : !bRoom ? R + 1.2f : Cooldown[I] > 0.45f ? R * 0.95f : R * (T==Spear ? .86f : .84f), Off = L - Hold; float V = std::clamp(Off * 2.6f, -1.5f, 2.9f);
			if (T == Bow) V = L < 4.f ? -1.6f : 0.f;
			const float Round = T == Bow || std::fabs(Off) > 1.f || Busy(I) ? 0.f : std::sin(Time * (0.35f + 0.4f * Seed[I]) + Seed[I] * 40.f) * (bRoom ? 0.6f : 1.1f); DX = (A * V - B * Round) / L; DZ = (B * V + A * Round) / L;
			// Against a raised shield a second attacker circles toward
			// the exposed flank instead of crowding the first attacker.
			bool Flanking=false;
			if (Foe==Player && T!=Bow && Ready[Player]>.5f && Others>0 && !Busy(I) && L<R+1.f)
			{
				const float Sine=std::sin(Yaw[Player]),Cosine=std::cos(Yaw[Player]);
				if (-(A*Sine+B*Cosine)>.24f*L && (Swinging[Player] || Cooldown[I]>.2f))
				{
					const float Way=(A*Cosine-B*Sine>0.f ? 1.85f : -1.85f)/L;
					DX+=B*Way; DZ-=A*Way;
					Flanking=true;
				}
			}
			// Commit only when the weapon can come around to the target.
			if (!Flanking && L<R && (std::sin(Yaw[I])*A+std::cos(Yaw[I])*B)>.76f*L && Cooldown[I]<=0.f && Act[I]==EAct::Ready && Swinging[Foe]<2)
			{
				// A blocked fighter works round the intervening shoulder.
				// The narrower corridor still permits a point thrust between allies.
				const float Way=Obstruction(I,Foe,L,A/L,B/L);
				if (Way!=0.f)
				{
					DX-=B*Way/L; DZ+=A*Way/L;
				}
				else Swing(I,Foe);
			}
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
	// Feed approaching ranks through the gaps between piers before the centre
	// of a formation reaches the wall. Keep the lateral choice stable at Z=0.
	if (std::fabs(PX) < 17.f && PX * DX < 0.f)
	{
		const int Pier = int(std::lround(PZ / BridgeStep));
		const float Offset = PZ - Pier * BridgeStep;
		if (PierExists(Pier) && std::fabs(Offset) < 4.6f)
		{
			const float Sign = Offset < 0.f || (Offset == 0.f && Seed[I] < .5f) ? -1.f : 1.f;
			const float Urgency = 1.f - Smooth(6.f, 17.f, std::fabs(PX));
			DZ += Sign * std::min(3.5f, (4.6f - std::fabs(Offset)) * 2.f) * Urgency;
			DX *= 1.f - .72f * Urgency;
		}
	}
	const int C = CellOf(PX, PZ);
	for (int J = -1; J <= 1; ++J) for (int K = -1; K <= 1; ++K)
	{
		const int CC = C + J * GX + K; if (CC < 0 || CC >= GX * GZ) continue;
		for (int O = Head[CC]; O >= 0; O = NextIn[O])
		{
			if (O == I || Out[O] || Dead[O] > 0.f || Act[O] == EAct::Down) continue;
			float A = PX - X[O], B = PZ - Z[O], D = A*A + B*B;
			if (D > 1.69f) continue;
			if (D < 1.e-6f) { A = I < O ? -.001f : .001f; B = 0.f; D = 1.e-6f; }
			const float L = std::sqrt(D), Into = -((VX[I] - VX[O]) * A + (VZ[I] - VZ[O]) * B) / L;
			// A rank brakes as the man ahead slows. Preserve a charging enemy's impact.
			const float Lead = Side[O] == S ? std::clamp(.16f * Into, 0.f, .36f) : 0.f;
			// Leave space for the projection of the two shields. Only the
			// forward arcs contribute, so crossing a file stays possible.
			float GuardGap=0.f;
			if (Side[O]!=S && O!=Player && T!=Bow && Arm[O]!=Bow)
			{
				const float TowardI=-(A*std::sin(Yaw[I])+B*std::cos(Yaw[I]))/L;
				const float TowardO= (A*std::sin(Yaw[O])+B*std::cos(Yaw[O]))/L;
				GuardGap=.195f*(std::max(0.f,TowardI)+std::max(0.f,TowardO));
			}
			const float Gap = .92f + Lead + GuardGap - L;
			if (Gap <= 0.f) continue;
			const float Push = (3.1f * Gap + 6.f * std::max(0.f, .7f + GuardGap - L)) / L;
			DX += A * Push; DZ += B * Push;
			if (O == Player || Act[O] != EAct::Ready || Act[I] != EAct::Ready) continue;
			if (Side[O] != S && Into > 2.6f && Rand.Next() < 0.5f) Shock(I, O, -A / L, -B / L, Into);
		}
	}
	if (Act[I] == EAct::Ready || Act[I] == EAct::Swing || Act[I] == EAct::Loose)
	{
		const float L = std::sqrt(DX*DX + DZ*DZ);
		const float Climb = L > .6f ? HeightAt(PX + DX / L * 1.5f, PZ + DZ / L * 1.5f) - Y[I] : 0.f;
		const float K = (L > 4.6f ? 4.6f / L : 1.f) * Slow * SlopeSpeed(Climb);
		WantX[I] = DX * K; WantZ[I] = DZ * K;
	}
	else WantX[I] = WantZ[I] = 0;
	if (U.State == EState::Rout) Face(I, std::atan2(DX, DZ), Dt * 6.f);
}
void FBattle::Loose(int I, const FCompany& U)
{
	// Commit to the company being aimed at, then spawn the projectile
	// only if the bowman survives the draw without being interrupted.
	Cooldown[I] = 6.5f + Rand.Next() * 4.f;
	Begin(I, EAct::Loose, 1.2f, U.Foe);
}
void FBattle::ReleaseArrow(int I)
{
	const FCompany& V = Companies[Move[I]];
	Tell(EEvent::Loose, I, 1.5f, std::sin(Yaw[I]), std::cos(Yaw[I]), Side[I], EMet::Air, 0.6f); const float T = std::max(13.f,std::hypot(V.X-X[I],V.Z-Z[I])) / 36.f, TX = V.X + (Rand.Next() - 0.5f) * 24.f, TZ = V.Z + (Rand.Next() - 0.5f) * 26.f, H = Y[I] + 1.6f;
	Shoot(X[I], H, Z[I], (TX - X[I]) / T, (HeightAt(TX, TZ) - H) / T + Gravity * T / 2.f, (TZ - Z[I]) / T, Side[I], 0.55f, false);
}
void FBattle::Strike(int I)
{
	const int T = Target[I]; if (T < 0 || Dead[T] > 0.f || Out[T]) { Tell(EEvent::Blow, I, 1.2f, std::sin(Yaw[I]), std::cos(Yaw[I]), Side[I], EMet::Air, 0.4f); return; } const float A = X[T] - X[I], B = Z[T] - Z[I], L = std::max(0.01f, std::hypot(A, B)), DX = A / L, DZ = B / L, Grit = Armies[Side[I]].Grit; if (L > (Move[I]==7 ? Shove : Reach[Arm[I]]) + .16f || std::sin(Yaw[I])*DX + std::cos(Yaw[I])*DZ < (Arm[I]==Spear ? .88f : .62f) || (T != Player && Act[T] == EAct::Dodge)) { Tell(EEvent::Blow, I, 1.2f, DX, DZ, Side[I], EMet::Air, 0.5f); return; }
	if (Obstruction(I,T,L,DX,DZ)!=0.f)
	{
		Tell(EEvent::Blow,I,1.2f,DX,DZ,Side[I],EMet::Air,.4f);
		return;
	}
	const EMet Guard = Arm[T] == Blade ? EMet::Shield : EMet::Weapon;
	// Where each attack meets him and which way it is travelling then, measured from the clips: across to the striker's left, up, and height above the feet.
	struct FPath { float Across, Up, High; };
	static constexpr FPath Paths[] = {{.3f, -.7f, 1.32f}, {.9f, -.15f, 1.34f}, {0, 0, 1.36f}, {0, -.9f, .2f}, {.35f, .6f, 1.25f}, {-.8f, -.55f, 1.48f}, {0, 0, 1.07f}, {0, .1f, 1.25f}, {.1f, -.9f, 1.52f}, {.9f, -.05f, .84f}};
	const FPath& Path = Paths[std::min<int>(9, Move[I])];
	const bool Shoving = Move[I]==7;
	const float Across = Path.Across * (Arm[I] == Spear ? .35f : 1.f), PathX = DX + DZ * Across, PathZ = DZ - DX * Across, PathL = 1.f / std::hypot(PathX, PathZ);
	const auto Met = [&](EMet What, float Force) { Mark(T, PathX * PathL, Path.Up, PathZ * PathL, Path.High, Force, I, What); };
	if (T == Player)
	{
		if (!OnPlayerHit) return;
		const float Closing=std::clamp((VX[I]-VX[T])*DX+(VZ[I]-VZ[T])*DZ,-1.f,2.f);
		const float Power=Shoving ? .045f : Move[I]==8 ? .115f : Move[I]==5 || Move[I]==0 ? .103f : Move[I]==2 ? .073f : .088f;
		const EBlow R=OnPlayerHit(Power*(1.f+.08f*Closing),DX,DZ);
		if (R==EBlow::Evaded) { Tell(EEvent::Blow,I,1.2f,DX,DZ,Side[I],EMet::Air,.5f); return; }
		Tell(EEvent::Blow, T, 1.3f, DX, DZ, Side[I], R == EBlow::Landed ? EMet::Flesh : Guard, R == EBlow::Turned ? 1.f : 0.6f);
		Struck[I]=R==EBlow::Landed ? 3 : 2;
		if (R==EBlow::Blocked) { VX[I]-=.64f*DX; VZ[I]-=.64f*DZ; }
		if (R == EBlow::Turned) Throw(I, -DX, -DZ, 2.6f, 0.75f); else if (R == EBlow::Blocked) Cooldown[I] += 0.3f; return;
	}
	if (Act[T]==EAct::Parry && -DX*std::sin(Yaw[T])-DZ*std::cos(Yaw[T])>.29f)
	{
		Struck[I]=2;
		VX[I]-=.62f*DX; VZ[I]-=.62f*DZ;
		Met(Guard,Shoving || Move[I]==8 ? 1.4f : Move[I]==5 || Move[I]==0 ? 1.1f : .8f);
		Tell(EEvent::Blow, T, Path.High, DX, DZ, Side[I], Guard, 0.4f + 0.5f * Rand.Next()); VX[T] += DX * 0.7f; VZ[T] += DZ * 0.7f; Cooldown[I] += 0.25f;
		if (Rand.Next() < 0.12f) { Throw(T, DX, DZ, 1.4f, 0.35f); return; }                                          // beaten through the guard
		if (Rand.Next() < 0.4f) { Target[T] = I; Cooldown[T] = 0.f; } if (Rand.Next() < 0.12f) Throw(I, -DX, -DZ, 1.f, 0.3f); return;      // the answer comes straight back
	}
	// most of what gets through is taken on mail and padding: it knocks a man about rather than killing him
	const bool bDown = Act[T] == EAct::Down;
	const float High = (Y[I] - Y[T]) * 0.25f;      // a blow from higher ground carries more
	Struck[I]=3;
	const float Closing=std::clamp((VX[I]-VX[T])*DX+(VZ[I]-VZ[T])*DZ,-1.f,2.f);
	const float Mass=Shoving || Move[I]==8 ? 1.24f : Move[I]==5 || Move[I]==0 ? 1.13f : Move[I]==2 ? .86f : 1.f;
	const float Force=std::clamp((1.48f+.26f*Closing+.52f*Rand.Next())*Mass,1.f,2.55f);
	Met(EMet::Armour,.62f*Force);
	if (Shoving && !bDown)
	{
		// A shield does not cut. It moves him, and sometimes puts him on his back.
		Throw(T,DX,DZ,Force*1.15f,.42f+High);
		VX[I]-=DX*Force*.12f; VZ[I]-=DZ*Force*.12f;
		Tell(EEvent::Blow, T, Path.High, DX, DZ, Side[I], EMet::Shield, .75f);
		return;
	}
	if (!bDown && Rand.Next()<.71f)
		Throw(T,DX,DZ,Force,std::max(.1f,(Arm[I]==Spear ? .26f : .34f)*Mass+High));
	else if (!bDown)
	{
		VX[T]+=DX*Force*.32f; VZ[T]+=DZ*Force*.32f;
	}
	VX[I]-=DX*Force*.19f; VZ[I]-=DZ*Force*.19f;
	const bool bWound = Rand.Next() < WoundChance * Grit * (bDown ? 4.f : 1.f), bKilled = bWound && Hurt(T, 0.3f + Rand.Next() * 0.45f); Tell(EEvent::Blow, T, bDown ? 0.3f : Path.High, DX, DZ, Side[I], bWound ? EMet::Flesh : EMet::Armour, bWound ? 0.9f : 0.5f, bKilled);
}
void FBattle::Step(float Dt)
{
	Dt = std::clamp(Dt, 0.f, 0.05f); if (Dt <= 0.f) return; Time += Dt; ++Frame; Tide = TideAt(Time); BuildGrid();
	for (int U = Frame % 15; U < int(Companies.size()); U += 15) Command(U, Dt * 15.f);
	if (Frame % 15 == 0) { Census(); ScorePoints(Dt * 15.f); }
	if (Frame % Slices == 0)
	{
		std::fill(Pressed.begin(), Pressed.end(), uint8_t(0)); std::fill(Swinging.begin(), Swinging.end(), uint8_t(0));
		for (int I = 0; I < Count; ++I) { const int T = Target[I]; if (T < 0 || Dead[I] > 0.f || Out[I]) continue; if (Pressed[T] < 255) ++Pressed[T]; if (Act[I] == EAct::Swing && !Struck[I] && Swinging[T] < 255) ++Swinging[T]; }
	}
	// Remember only poses that survived a complete step. An incoming hit
	// can cancel a selected attack before the player ever sees it.
	for (int I=0; I<Count; ++I)
		if (Act[I]==EAct::Swing && Move[I]!=3) LastSwing[I]=Move[I];
	for (int I = Frame % Slices; I < Count; I += Slices) if (Dead[I] == 0.f && !Out[I]) Think(I, Dt * Slices);
	// a man on his feet can choose where he goes; one who has been knocked off balance slides on until friction stops him
	const float Firm = 1.f - std::exp(-Dt * 7.f), Loosely = 1.f - std::exp(-Dt * 3.2f);
	const float Response = 1.f - std::exp(-Dt * 12.f);
	for (int I = 0; I < Count; ++I)
	{
		if (Out[I]) continue;
		if (Dead[I] > 0.f) { if (Dead[I] < 1.f) { const float Was = Dead[I]; Dead[I] = std::min(1.f, Dead[I] + Dt * 1.1f); VX[I] -= VX[I] * Loosely; VZ[I] -= VZ[I] * Loosely; X[I] += VX[I] * Dt; Z[I] += VZ[I] * Dt; PierPush(X[I], Z[I], 0.35f); Y[I] = HeightAt(X[I], Z[I]); if (Was < 0.55f && Dead[I] >= 0.55f) Tell(EEvent::Fall, I, 0.1f, std::sin(Yaw[I] + Fall[I]), std::cos(Yaw[I] + Fall[I]), Side[I], EMet::Armour, 1.f, true); } continue; }
		const float K = Act[I] == EAct::Ready || Act[I] == EAct::Swing || Act[I] == EAct::Loose || Act[I] == EAct::Rise ? Firm : Loosely;
		if ((Act[I]==EAct::Swing || Act[I]==EAct::Parry) && Target[I]>=0 && ActT[I]<.54f)
		{
			const int T=Target[I];
			const float Angle=std::atan2(X[T]-X[I],Z[T]-Z[I]);
			Yaw[I]+=std::clamp(Wrap(Angle-Yaw[I]),-Dt*5.f,Dt*5.f);
		}
		else Yaw[I] += TurnRate[I];
		VX[I] += (WantX[I] - VX[I]) * K; VZ[I] += (WantZ[I] - VZ[I]) * K;
		float Distance = 0.f;
		if (VX[I]*VX[I] + VZ[I]*VZ[I] > .0025f)
		{
			const float PX = X[I], PY = Y[I], PZ = Z[I];
			MoveOnGround(X[I], Y[I], Z[I], VX[I], VZ[I], Dt, .35f, HalfW - 1.f, 1.f - HalfD, HalfD - 1.f);
			const float A = X[I] - PX, B = Y[I] - PY, C = Z[I] - PZ;
			if (Act[I]==EAct::Ready || Act[I]==EAct::Swing || Act[I]==EAct::Parry || Act[I]==EAct::Loose) Distance = std::sqrt(A*A + B*B + C*C);
		}
		float ShortStep=0.f;
		if (Distance>0.f && Target[I]>=0 && Ready[I]>.5f)
		{
			const float S=std::sin(Yaw[I]), C=std::cos(Yaw[I]);
			const float Across=std::abs(VX[I]*C-VZ[I]*S), Along=std::abs(VX[I]*S+VZ[I]*C);
			ShortStep=.68f-.16f*Across/(Across+Along+.0001f);
		}
		AdvanceGait(Phase[I], Amp[I], Distance, Dt, Response, ShortStep, Legs[I]);
		if (Act[I] == EAct::Ready) continue;
		// Brief compression after contact. A missed swing runs through.
		const float Was=ActT[I];
		float Pace=1.f;
		if (Act[I]==EAct::Swing && Struck[I]>=2 && Was<.605f)
			Pace=1.f-(Struck[I]==2 ? .57f : .38f)*std::clamp((.605f-Was)/.095f,0.f,1.f);
		ActT[I]+=Dt*ActRate[I]*Pace; if (Act[I] == EAct::Down && Was < 0.3f && ActT[I] >= 0.3f) Tell(EEvent::Fall, I, 0.1f, std::sin(Yaw[I] + Fall[I]), std::cos(Yaw[I] + Fall[I]), Side[I], EMet::Armour, 0.7f);
		if (Act[I]==EAct::Loose && Was<.64f && ActT[I]>=.64f) ReleaseArrow(I);
		if (Act[I] == EAct::Swing && ActT[I] > 0.5f && !Struck[I]) { Struck[I] = 1; Strike(I); if (Act[I] != EAct::Swing) continue; }
		if (ActT[I] >= 1.f) { if (Act[I] == EAct::Down) { Begin(I, EAct::Rise, 1.f + Rand.Next() * 0.3f); Cooldown[I] = 1.4f; } else { Act[I] = EAct::Ready; ActT[I] = 0.f; } }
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
