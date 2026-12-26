#include "StrandSim.h"
#include "StrandWeapon.h"
#include "StrandDragonfire.h"
#include "StrandClimb.h"
#include "StrandSiege.h"
#include "StrandFigure.h"
#include "StrandGround.h"
#include "StrandPlace.h"
#include "StrandPlanWalk.h"
#include <cmath>

namespace Strand
{
namespace
{
constexpr float Pi = 3.14159265f, SwingTime = 0.75f, WoundChance = 0.041f;
constexpr std::array<float, 2> Broken = Holder ? std::array<float, 2>{.28f, .10f} : std::array<float, 2>{.10f, .28f};      // the share of an army still standing at which it gives up. Men with walls behind them hold on longer
constexpr std::array<float, 3> Reach{1.75f, 2.75f, 1.6f}, Period{1.9f, 2.3f, 2.4f};

float Smooth(float A, float B, float V) { const float T = std::clamp((V - A) / (B - A), 0.f, 1.f); return T * T * (3.f - 2.f * T); }
float Wrap(float A) { return std::atan2(std::sin(A), std::cos(A)); }
// The ground is kept on the grids of the meshes that draw it (Land in StrandPlan.cpp): a metre in the town, two metres in the valley
// around it, four in the hills. Where two of them meet, the finer one follows the edge of the coarser.
struct FSheet
{
	float X0, Z0; int Step, NX, NZ; std::vector<float> H;
	bool In(float X, float Z) const { return X >= X0 && Z >= Z0 && X <= X0 + Step * (NX - 1) && Z <= Z0 + Step * (NZ - 1); }
	void Fill()
	{
		H.resize(size_t(NX) * NZ);
		for (int J = 0; J < NZ; ++J) for (int I = 0; I < NX; ++I) H[size_t(J) * NX + I] = RawHeight(X0 + I * Step, Z0 + J * Step);
		if (Step == 4) return;
		for (int J = 1; J < NZ; J += 2) for (int I : {0, NX - 1}) { const size_t K = size_t(J) * NX + I; H[K] = .5f * (H[K - NX] + H[K + NX]); }
		for (int I = 1; I < NX; I += 2) for (int J : {0, NZ - 1}) { const size_t K = size_t(J) * NX + I; H[K] = .5f * (H[K - 1] + H[K + 1]); }
	}
	float At(float X, float Z) const
	{
		const float U = std::clamp((X - X0) / Step, 0.f, float(NX - 1)), V = std::clamp((Z - Z0) / Step, 0.f, float(NZ - 1));
		const int I = std::min(int(U), NX - 2), J = std::min(int(V), NZ - 2); const float A = U - I, B = V - J;
		const float* D = H.data() + size_t(J) * NX + I; const float Right = D[1], Far = D[NX];
		if (A + B <= 1.f) return D[0] + A * (Right - D[0]) + B * (Far - D[0]);
		const float Corner = D[NX + 1]; return Corner + (1.f - A) * (Far - Corner) + (1.f - B) * (Right - Corner);
	}
};
const std::array<FSheet, 3>& Sheets()
{
	auto Build = []
	{
		std::array<FSheet, 3> S{{{Place::X(-200), Place::Z(200), 1, 401, 401, {}}, {Place::X(-600), Place::Z(600), 2, 501, 501, {}}, {Place::X(-1200), Place::Z(800), 4, 601, 401, {}}}};
		for (FSheet& F : S) F.Fill();
		return S;
	};
	if (Town::IsSiege()) { static const auto Siege = Build(); return Siege; }
	static const auto Open = Build(); return Open;
}
}

constexpr float WallVolley = 2.5f;      // the men on the wall have sheaves of arrows stacked beside them
const std::array<FArmy, 2> Armies{{
	{"The Blacks", 12000, 1.f, 1.f, {0.5f, 0.3f, 0.2f}},
	{"The Greens", 9000, -1.f, 1.25f, {0.42f, 0.34f, 0.24f}},
}};

float FRandom::Next()
{
	A += 0x6d2b79f5u; uint32_t T = (A ^ (A >> 15)) * (1u | A); T = (T + (T ^ (T >> 7)) * (61u | T)) ^ T;
	return float((T ^ (T >> 14)) >> 8) / 16777216.f;
}

// ---------------------------------------------------------------- the ground
float RawHeight(float X, float Z) { return Plan::Surface(Place::PlanX(X), Place::PlanZ(Z)) + Place::Lift; }
float EarthAt(float X, float Z)
{
	const auto& S = Sheets(); for (const FSheet& F : S) if (F.In(X, Z)) return F.At(X, Z);
	return S[2].At(X, Z);
}
float HeightAt(float X, float Z)
{
	const float H = EarthAt(X, Z), East = Place::PlanX(X), North = Place::PlanZ(Z);      // the steps beside Castle Street stand on the ground
	return East >= 89.f && East <= 177.f && North >= 10.f && North <= 57.f && Plan::AtSteps(East, North) ? std::max(H, Plan::WalkHeight(East, North) + Place::Lift) : H;
}

// Physical travel after resolving collisions drives both gait and footfall audio.
// Keep sideways momentum along walls, without accumulating speed into them.
void MoveOnGround(float& X, float& Y, float& Z, float& VX, float& VZ, float Dt, float Radius,
                  float MaxX, float MinZ, float MaxZ, unsigned Open)
{
	const float FromX = X, FromZ = Z, ToX = X + VX * Dt, ToZ = Z + VZ * Dt;
	X = std::clamp(ToX, -MaxX, MaxX);
	Z = std::clamp(ToZ, MinZ, MaxZ);
	if (X != ToX) VX = 0;
	if (Z != ToZ) VZ = 0;
	const float BeforeX = X, BeforeZ = Z;
	const bool bStone = Ground::Clear(X, Z, Radius), bWall = Town::Push(X, Z, Radius, Open);
	if (bStone || bWall)
	{
		const float A = X - BeforeX, B = Z - BeforeZ;
		const float Into = std::min(0.f, A * VX + B * VZ) / std::max(1.e-12f, A*A + B*B);
		VX -= Into * A;
		VZ -= Into * B;
	}
	Y = HeightAt(X, Z);
	// Nobody wades out of his depth. He may still go along the bank, and always back.
	if (const float Was = HeightAt(FromX, FromZ); Y < TideLow - WadeMost && Y < Was)
	{
		if (HeightAt(X, FromZ) >= std::min(Was, TideLow - WadeMost)) { Z = FromZ; VZ = 0; }
		else if (HeightAt(FromX, Z) >= std::min(Was, TideLow - WadeMost)) { X = FromX; VX = 0; }
		else { X = FromX; Z = FromZ; VX = VZ = 0; }
		Y = HeightAt(X, Z);
	}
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
FBattle::FBattle(uint32_t InSeed, float Scale) : Points{{{"Northern Camp", 110.f, 265.f, 55.f}, {"North Field", 25.f, 453.f, 60.f}, {"Gate Road", 4.f, 573.f, 48.f}, {"Market Square", -20.f, 825.f, 34.f}, {"The Castle", Town::KeepX, Town::KeepZ, 34.f}}}, Rand(InSeed)
{
	for (int S = 0; S < 2; ++S) { Initial[S] = std::max(1, int(std::lround(Armies[S].Men * Scale / 150.f))) * 150; Count += Initial[S]; }
	Alive = Fielded = Initial; Player = Count; const size_t N = size_t(Count) + 1;
	for (auto* V : {&X, &Y, &Z, &VX, &VZ, &WantX, &WantZ, &Yaw, &Health, &Cooldown, &Dead, &Phase, &Amp, &Ready, &Seed, &ActT, &ActRate, &Poise, &Breath, &Fall, &PlaceRight, &PlaceAhead}) V->assign(N, 0.f);
	TurnRate.assign(N, 0.f);
	LastSwing.assign(N, 255); Alight.assign(N, 0.f); Lifted.assign(N, 0);
	for (auto* V : {&Side, &Arm, &Out, &Struck, &Move, &Pressed, &Swinging}) V->assign(N, 0);
	Act.assign(N, EAct::Ready); Taken.assign(N, FTaken{}); std::fill(Poise.begin(), Poise.end(), 1.f); std::fill(Breath.begin(), Breath.end(), 1.f);
	Legs.assign(N, 1.f); for (int I = 0; I < Count; ++I) Legs[I] = FigureOf(I).Stride;
	Company.assign(N, -1); Slot.assign(N, 0); Target.assign(N, -1); NextIn.assign(N, -1); Head.assign(size_t(GX) * GZ, -1);
	for (FHoldPoint& P : Points) { P.Y = HeightAt(P.X, P.Z); P.Owner = &P == &Points[0] ? Attacker : Holder; P.Hold = P.Owner ? 1.f : -1.f; }
	Muster(InSeed); Storm.Muster(*this); Stamp.assign(N, 0.f); for (int I = 0; I < Count; ++I) Stamp[I] = StampOf(I, Seed[I]);
	Out[Player] = 1; Health[Player] = 1.f; BuildGrid(); Census(); Look();
}
// Where the Blacks draw up: the middle of the main host, and the head of the second force on its hill above the west ford.
static constexpr float FieldX = 77.f, WestX = -652.f, WestZ = 664.f;
static float Facing(const Town::FPortal& G) { return G.Yaw * Pi / 180.f; }      // the way in
// A place before or behind a portal: Right along the wall, Ahead of it inwards.
static void Beside(const Town::FPortal& G, float Right, float Ahead, float& OutX, float& OutZ) { const float S = std::sin(Facing(G)), C = std::cos(Facing(G)); OutX = G.X + C * Right + S * Ahead; OutZ = G.Z - S * Right + C * Ahead; }
static void Measure(const Town::FPortal& G, float X, float Z, float& Right, float& Ahead) { const float S = std::sin(Facing(G)), C = std::cos(Facing(G)); X -= G.X; Z -= G.Z; Right = C * X - S * Z; Ahead = S * X + C * Z; }
void FBattle::Muster(uint32_t InSeed)
{
	int I = 0; FDice Dice(InSeed);
	for (int S = 0; S < 2; ++S)
	{
		const FArmy& A = Armies[S]; const int Total = Initial[S] / 150, Bows = int(std::lround(Total * A.Mix[2])), Foot = Total - Bows, West = S == Attacker ? int(std::lround(Foot * .17f)) : 0, WestBows = S == Attacker ? int(std::lround(Bows * .13f)) : 0, Main = Foot - West, Per = (Main + 2) / 3;
		const int SpearsInFive = Foot > 0 ? int(std::lround(5.f * std::lround(Total * A.Mix[1]) / Foot)) : 0;
		std::vector<int> Sizes = ShareOut(Dice, Foot * 150, Foot); { const std::vector<int> More = ShareOut(Dice, Bows * 150, Bows, S == Holder ? 120 : 70, S == Holder ? 178 : 250); Sizes.insert(Sizes.end(), More.begin(), More.end()); }
		std::vector<FCompany> Drawn; std::vector<FStation> Stations; std::vector<std::vector<FPlace>> Places;
		for (int K = 0; K < Total; ++K)
		{
			const bool bBows = K >= Foot; int Row = 0; bool bFixed = false;
			FCompany U; U.Side = S; U.Arm = bBows ? Bow : K % 5 < SpearsInFive ? Spear : Blade; U.Yaw = A.Dir > 0.f ? 0.f : Pi;
			if (S == Holder)
			{
				// Rather less than half go out to meet them in the north field. The rest already stand where the others will fall back to.
				const float Part = bBows ? (K - Foot + .5f) / Bows : (K + .5f) / Foot;
				Post(U, bBows ? (Part < .28f ? InField : Part < .86f ? AtWalls : InCastle) : Part < .42f ? InField : Part < .57f ? AtDitch : Part < .64f ? AtWalls : Part < .87f ? InMarket : InCastle);
				U.GoalX = U.X = U.PostX; U.GoalZ = U.Z = U.PostZ; U.Yaw = U.PostYaw; U.Delay = Rand.Next() * 3.f; bFixed = U.Line != InField; Row = std::clamp(int((U.PostZ - 500.f) / 22.f), 0, 2);
			}
			else
			{
				// Three lines before their camp, and a second force that comes over the west ford to the side gate.
				U.bWest = bBows ? K >= Total - WestBows : K >= Main && K < Foot;
				if (U.bWest)
				{
					const int N = bBows ? West + K - (Total - WestBows) : K - Main; const float Right = float(N % 4) * 27.f - 40.f + Rand.Next() * 5.f, Back = float(N / 4) * 24.f + Rand.Next() * 5.f; bFixed = true; Row = N / 4; U.Yaw = .38f;      // towards the ford
					U.GoalX = U.X = WestX + std::cos(U.Yaw) * Right - std::sin(U.Yaw) * Back; U.GoalZ = U.Z = WestZ - std::sin(U.Yaw) * Right - std::cos(U.Yaw) * Back; U.Delay = Row * 7.f + Rand.Next() * 4.f;
				}
				else
				{
					const int Line = bBows ? 0 : K / Per, InRow = bBows ? K - Foot : K % Per, Of = bBows ? Bows - WestBows : std::min(Per, Main - Line * Per); Row = bBows ? 1 : Line * 2;
					U.GoalX = U.X = FieldX + ((InRow + 0.5f) / Of - 0.5f) * std::min(495.f, Of * 29.f); U.GoalZ = U.Z = 382.f - Row * 20.f - Rand.Next() * 4.f; U.Delay = Row * 7.f + Rand.Next() * 4.f;
				}
			}
			const uint32_t Own = uint32_t(Dice.Next() * 1e6f); U.Men = U.Alive = Sizes[size_t(K)]; U.Drill = (S ? 0.35f : 0.12f) + 0.3f * Dice.Next(); U.Grit = A.Grit; U.Mind.Temper = TemperOf(Own, U.Drill);
			Places.push_back(StandIn({U.Men, U.Drill, bBows, Own})); U.HalfWide = HalfWidth(Places.back()); Drawn.push_back(U); Stations.push_back({U.X, U.Z, U.Yaw, U.HalfWide + 1.f, U.Men * 1.9f / (2.f * U.HalfWide), Row, bFixed});
		}
		Loosen(Stations, Dice, 0.9f);
		for (int K = 0; K < Total; ++K)
		{
			FCompany U = Drawn[size_t(K)]; const FStation& At = Stations[size_t(K)]; const std::vector<FPlace>& Place = Places[size_t(K)]; U.DestX = U.GoalX = U.X = At.X; U.DestZ = U.GoalZ = U.Z = At.Z; for (const FPlace& Q : Place) U.Front = std::max(U.Front, Q.Ahead); U.Yaw = At.Yaw; U.SinYaw = std::sin(U.Yaw); U.CosYaw = std::cos(U.Yaw); U.First = I;
			if (S == Holder && !At.bFixed) { U.PostX = At.X; U.PostZ = At.Z; U.PostYaw = At.Yaw; }
			if (S == Holder) Mustered[size_t(U.Line)] += U.Men;
			const int Id = int(Companies.size()); Companies.push_back(U);
			for (int M = 0; M < U.Men; ++M, ++I)
			{
				PlaceRight[I] = Place[size_t(M)].Right; PlaceAhead[I] = Place[size_t(M)].Ahead;
				Side[I] = uint8_t(S); Arm[I] = U.Arm == Bow || Dice.Next() > 0.16f ? U.Arm : EArm(1 - U.Arm); Company[I] = Id; Slot[I] = M; Health[I] = 1.f; Seed[I] = Rand.Next(); Phase[I] = Rand.Next() * 6.28f; Cooldown[I] = Rand.Next() * 3.f; Yaw[I] = U.Yaw;
				float PX, PZ; SlotOf(U, I, PX, PZ); X[I] = PX + (Rand.Next() - 0.5f) * 0.4f; Z[I] = PZ + (Rand.Next() - 0.5f) * 0.4f; for (int T = 0; T < 4 && Town::Push(X[I], Z[I], .4f, 0); ++T) {} for (int T = 0; T < 4 && Ground::Clear(X[I], Z[I], .4f); ++T) {} Y[I] = HeightAt(X[I], Z[I]);
			}
		}
	}
}
// A place on one of the lines. Each call takes the next free one, from the middle outward.
void FBattle::Post(FCompany& U, int Line)
{
	const bool bGate = Line == AtWalls && U.Arm != Bow; const int N = bGate ? GateGuard++ : Posted[Line]++; auto Row = [&](int Wide) { const int K = N % Wide; return K ? float((K + 1) / 2) * (K % 2 ? 1.f : -1.f) : 0.f; };
	U.Line = Line; U.bFalling = false; U.bPost = (Line == AtWalls && U.Arm == Bow) || (Line == InCastle && N < 2); U.PostYaw = Armies[Holder].Dir > 0.f ? 0.f : Pi;
	auto Take = [&](const float (*Place)[2], int Many) { U.PostX = Place[N % Many][0] + float(N / Many) * 5.f; U.PostZ = Place[N % Many][1] + float(N / Many) * 8.f; };
	switch (Line)
	{
	case InField: U.PostX = 5.f + Row(11) * 30.f; U.PostZ = 504.f + float(N / 11) * 22.f; U.Leash = U.Arm == Bow ? 30.f : 85.f; if (U.Arm == Bow) U.PostZ = 550.f; break;
	case AtDitch: U.PostX = 4.f + Row(5) * 25.f; U.PostZ = N / 5 == 3 ? 562.f : 578.f + float(N / 5 % 4) * 15.f; U.Leash = 42.f; break;
	case AtWalls:
	{
		if (bGate) { constexpr float Place[4][2]{{-241, 839}, {-240, 817}, {-238, 861}, {-226, 834}}; Take(Place, 4); U.PostYaw = -.5f * Pi; U.Leash = 40.f; break; }      // inside the side gate
		constexpr float Place[4]{27.f, -27.f, 47.f, -47.f}; U.PostX = Place[N % 4]; U.PostZ = Town::WallZ(U.PostX) + (N < 4 ? 5.f : 19.f + float(N / 4) * 5.f); U.Leash = 4.f; break;      // on the bank, and those behind it shoot over their heads
	}
	case InMarket:
	{
		// A reserve in the yard behind the north gate and on the road from it, then across the square and the streets that lead there. Late comers form up behind the others.
		constexpr float Place[14][2]{{0, 662}, {-20, 820}, {-38, 700}, {-52, 820}, {12, 820}, {-12, 698}, {-20, 836}, {-52, 836}, {12, 836}, {0, 770}, {60, 821}, {-62, 854}, {-92, 854}, {90, 821}};
		Take(Place, 14); U.Leash = N < 3 ? 45.f : 60.f; break;
	}
	default:
	{
		constexpr float Yard[4][2]{{160, 769}, {161, 789}, {173, 761}, {176, 791}}, Slope[6][2]{{138, 782}, {140, 765}, {140, 799}, {120, 806}, {122, 772}, {104, 819}};      // few find room inside: the rest hold the hill before the castle gate
		if (N < 4) { Take(Yard, 4); U.Leash = 30.f; } else { U.PostX = Slope[(N - 4) % 6][0]; U.PostZ = Slope[(N - 4) % 6][1]; U.Leash = 40.f; }
		U.PostYaw = -.5f * Pi; break;
	}
	}
}
void FBattle::SlotOf(const FCompany& U, int M, float& OutX, float& OutZ) const
{
	if (Story && Story->Posted(M)) { OutX = Story->Homes[M].X; OutZ = Story->Homes[M].Z; return; }
	if (!Story && U.Side == Holder && U.Line == AtWalls && U.Arm == Bow)
	{      // four deep along the bank, a little out of true
		const int Of = std::max(1, (U.Men + 3) / 4), K = M - U.First; const float R = (float(K % Of) - (Of - 1) * .5f) * 23.f / Of + (Seed[M] - .5f) * .3f, A = 2.f - float(K / Of) * 1.3f + (std::fmod(Seed[M] * 7.f, 1.f) - .5f) * .5f;
		OutX = U.GoalX + U.SinYaw * A + U.CosYaw * R; OutZ = U.GoalZ + U.CosYaw * A - U.SinYaw * R; return;
	}
	const FPlace D = Drift(Seed[M], PlaceRight[M], std::sqrt(U.VX * U.VX + U.VZ * U.VZ), Time, U.Drill); const float A = PlaceAhead[M] * U.Open + D.Ahead, R = PlaceRight[M] * U.Open + D.Right;
	OutX = U.GoalX + U.SinYaw * A + U.CosYaw * R; OutZ = U.GoalZ + U.CosYaw * A - U.SinYaw * R;
}
int FBattle::CellOf(float AtX, float AtZ) const { return std::clamp(int((AtZ - FieldZ0) / Cell), 0, GZ - 1) * GX + std::clamp(int((AtX + HalfW) / Cell), 0, GX - 1); }
void FBattle::BuildGrid()
{
	std::fill(Head.begin(), Head.end(), -1);
	for (int I = 0; I <= Count; ++I) { if (Out[I] || Dead[I] > 0.f || Lifted[size_t(I)]) continue; const int C = CellOf(X[I], Z[I]); NextIn[I] = Head[C]; Head[C] = I; }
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
	else Fall[I] = Wrap(Seed[I] * 611.f);      // nothing pushed him: no two neighbours go down the same way
	FCompany& U = Companies[Company[I]]; --U.Alive; U.Morale -= 1.08f / (U.Men * U.Grit); if (bByPlayer) ++PlayerKills;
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
FHits FBattle::Arc(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push, FWeaponSweep* Sweep)
{
	FHits H; const float S = std::sin(Facing), C = std::cos(Facing), Edge = std::cos(HalfAngle);
	// Find the nearest unoccluded contact along the line of the blow.
	// A thrust stops at one body. A sweeping cut can carry to a neighbour.
	struct FVictim { int Index; float Distance,Score; FWeaponSweep::FImpact Impact; };
	std::vector<FVictim> Candidates;
	const bool Thrust=Sweep ? Sweep->Thrust() : HalfAngle<.55f;
	if (Sweep && Sweep->Stopped) return H;
	Near(AtX, AtZ, Range, [&](int K, float D)
	{
		if (Side[K]==BySide || K==Player || (Story && !Story->CanHit(Player,K))) return;
		const float L=std::max(.01f,std::sqrt(D)), A=(X[K]-AtX)/L, B=(Z[K]-AtZ)/L;
		const float FacingDot=A*S+B*C;
		FWeaponSweep::FImpact Impact;
		if (Sweep)
		{
			if (K==Sweep->Victims[0] || K==Sweep->Victims[1] || FacingDot<.15f) return;
			if (!Sweep->Contact({L*(A*C-B*S),Y[K]-Y[Player],L*FacingDot},BySide,Act[K]==EAct::Down,Impact)) return;
		}
		else if (FacingDot<Edge && (L>.9f || FacingDot<.15f)) return;
		float Enter;
		if (Town::Near(AtX,AtZ) && Town::Blocks(AtX,Y[K]+1.2f,AtZ,X[K]-AtX,0.f,Z[K]-AtZ,OpenNow,Enter)) return;
		bool Covered=false;
		Near(AtX,AtZ,L,[&](int O,float)
		{
			if (K==O || O==Player || Act[O]==EAct::Down) return;
			const float U=X[O]-AtX,V=Z[O]-AtZ, Along=U*A+V*B;
			if (Along>.22f && Along<L-.22f && std::abs(U*B-V*A)<.265f) Covered=true;
		});
		if (!Covered) Candidates.push_back({K,L,L+(Thrust ? 2.f : .65f)*(1.f-FacingDot),Impact});
	});
	if (Candidates.empty() && BySide==Attacker && (!Sweep || (!Sweep->Count && Sweep->First<=48 && Sweep->Last>=48)))
		Batter(AtX+S*1.4f,AtZ+C*1.4f,1.2f,26.f*Damage);
	std::sort(Candidates.begin(),Candidates.end(),[](const FVictim& A,const FVictim& B){
		return A.Impact.Tick!=B.Impact.Tick ? A.Impact.Tick<B.Impact.Tick : A.Score<B.Score;
	});
	for (const FVictim& V : Candidates)
	{
		if (Sweep ? Sweep->Stopped : H.Struck>=(Thrust ? 1 : 2)) break;
		const int K=V.Index;
		const float A=(X[K]-AtX)/V.Distance, B=(Z[K]-AtZ)/V.Distance;
		if (Sweep ? Sweep->Count : H.Struck) { Damage*=.58f; Push*=.58f; }
		if (Sweep)
		{
			Sweep->Victims[Sweep->Count++]=K;
			Sweep->Stopped=Thrust || Sweep->Count==2;
		}
		const float Across=V.Impact.Across;
		const float Inv=1.f/std::hypot(1.f,Across), DX=(A+B*Across)*Inv, DZ=(B-A*Across)*Inv;
		++H.Struck; const bool bFacing = std::cos(Yaw[K]) * B + std::sin(Yaw[K]) * A < -0.3f;
		if (bFacing && Act[K]==EAct::Parry && ActT[K]>.14f && ActT[K]<.79f && Arm[K]!=Bow)
		{
			const float Cost=(Push>4.f ? .72f : .34f)*(Arm[K]==Spear ? 1.2f : 1.f);
			H.Caught=true;
			if (Sweep) Sweep->Stopped=true;
			Mark(K,DX,V.Impact.Up,DZ,V.Impact.High,.4f*Push,Player,Guards(K));
			Tell(EEvent::Blow,K,V.Impact.High,DX,DZ,BySide,Guards(K),.8f);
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
		const float High=Act[K]==EAct::Down ? .25f : V.Impact.High;
		Mark(K,DX,V.Impact.Up,DZ,High,.4f*Push,Player,EMet::Flesh);
		Throw(K,DX,DZ,Push,Damage>1.4f ? 1.f : .55f);
		const bool bKilled=Hurt(K,Damage,true);
		H.Killed+=bKilled;
		Tell(EEvent::Blow,K,High,DX,DZ,BySide,EMet::Flesh,std::min(1.f,Damage*.7f),bKilled);
	}
	return H;
}
FHits FBattle::Fling(float AtX, float AtZ, float Radius, float Speed, float Damage, int BySide, bool bByPlayer, float WayX, float WayZ)
{
	FHits H;
	const float Way = std::hypot(WayX, WayZ), AtY = HeightAt(AtX, AtZ);
	Near(AtX, AtZ, Radius, [&](int K, float D2)
	{
		if (Side[K] == BySide) return;
		// A wall or a pier between them takes the blow.
		float Enter;
		if(Story && (std::abs(AtY-Y[K])>2.5f || Story->Block({AtX,AtY+1,AtZ},{X[K],Y[K]+1,Z[K]},Enter))) return;
        if (Town::Near(AtX, AtZ) && Town::Blocks(AtX, AtY + 1.f, AtZ, X[K] - AtX, Y[K] - AtY, Z[K] - AtZ, OpenNow, Enter)) return;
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
int FBattle::Snatch(const FVec& At, float Radius, int BySide)
{
	int Who = -1; float Best = 1e9f; Near(At.X, At.Z, Radius, [&](int K, float D)
	{
		if (K == Player || Side[K] == BySide || Dead[K] > 0.f || Out[K] || Lifted[size_t(K)] || Climbing(K) || Holding(K) || (Story && Story->Cohort[K] == 3) || std::fabs(Y[K] + 1.f - At.Y) > Radius + 1.2f || D >= Best) return; Best = D; Who = K;
	});
	if (Who < 0) return -1;
	Lifted[size_t(Who)] = 1; Airborne.push_back({Who, BySide, {X[Who], Y[Who] + 1.2f, Z[Who]}, {}, Yaw[Who]}); Act[Who] = EAct::Ready; ActT[Who] = 0.f; Target[Who] = -1; VX[Who] = VZ[Who] = WantX[Who] = WantZ[Who] = 0.f;
	for (int K = 0; K < Count; ++K) if (Target[K] == Who) Target[K] = -1;      // nobody fights a man who is no longer there
	Companies[Company[Who]].Morale -= .03f / Armies[Side[Who]].Grit; Tell(EEvent::Blow, Who, 1.2f, 0.f, 0.f, BySide, EMet::Armour, .8f); return Who;
}
bool FBattle::Carry(int I, const FVec& At, const FVec& Speed, float Facing, float Dt)
{
	for (FCarried& C : Airborne) if (C.Man == I && C.bHeld)
	{      // he is drawn up into the claws, not moved there in one jump
		C.Kept += Dt; const float Near = C.Kept < .3f ? 1.f - std::exp(-22.f * Dt) : 1.f; C.At = C.At + Speed * (Near < 1.f ? Dt : 0.f); C.At = C.At + (At - C.At) * Near; C.Vel = Speed; C.Facing = Facing; X[I] = C.At.X; Y[I] = C.At.Y; Z[I] = C.At.Z; Yaw[I] = Facing; return true;
	}
	return false;
}
void FBattle::Drop(int I, const FVec& Speed, bool bByPlayer) { for (FCarried& C : Airborne) if (C.Man == I && C.bHeld) { C.bHeld = false; C.Vel = Speed; C.bMine = bByPlayer; } }
void FBattle::Plunge(float Dt)
{
	for (size_t N = 0; N < Airborne.size();)
	{
		FCarried& C = Airborne[N]; const int I = C.Man; if (C.bHeld) { ++N; continue; }
		C.Vel.Y -= Gravity * Dt; C.Vel = C.Vel * std::exp(-.05f * Dt); C.Turned += Dt * (2.2f + 2.f * std::fmod(Seed[I] * 31.f, 1.f)); C.At = C.At + C.Vel * Dt; C.At.X = std::clamp(C.At.X, 1.f - HalfW, HalfW - 1.f); C.At.Z = std::clamp(C.At.Z, FieldZ0 + 1.f, FieldZ1 - 1.f); const float Low = HeightAt(C.At.X, C.At.Z);
		if (C.At.Y > Low + .4f) { X[I] = C.At.X; Y[I] = C.At.Y; Z[I] = C.At.Z; ++N; continue; }
		const FCarried Was = C; Airborne[N] = Airborne.back(); Airborne.pop_back(); Lifted[size_t(I)] = 0; X[I] = Was.At.X; Z[I] = Was.At.Z; Ground::Clear(X[I], Z[I], .35f); Town::Push(X[I], Z[I], .35f, OpenNow); Y[I] = HeightAt(X[I], Z[I]);
		const float Hard = Was.Vel.Length(), Flat = std::max(.1f, std::hypot(Was.Vel.X, Was.Vel.Z)), A = Was.Vel.X / Flat, B = Was.Vel.Z / Flat; VX[I] = Was.Vel.X * .25f; VZ[I] = Was.Vel.Z * .25f; Yaw[I] = Was.Facing; Mark(I, A, -.3f, B, 1.f, .35f * Hard, -1, EMet::Armour);
		Poise[I] = 0.f; Throw(I, A, B, 0.f, 2.f); const bool bKilled = Hurt(I, Story || Hard > 9.f ? 99.f : .07f * Hard, Was.bMine); if (bKilled) Dead[I] = .6f;      // he is down already: no time to fall over
		Tell(EEvent::Fall, I, .1f, A, B, Side[I], EMet::Armour, 1.f, bKilled); Fling(X[I], Z[I], 2.6f, std::min(8.f, .4f * Hard), .05f * Hard, Was.By, Was.bMine);
	}
}
// Some drop where they stand. Most run from it first, each his own way and as far as he gets.
void FBattle::Inflame(int I, float From)
{
	const float Luck = Rand.Next(), Way = From + (Rand.Next() - .5f) * 2.6f, Pace = 2.f + 2.6f * Rand.Next();
	Alight[I] = Act[I] == EAct::Down || Act[I] == EAct::Rise || Luck < .22f ? 0.f : .25f + 2.1f * Luck * Luck;
	Yaw[I] += Wrap(Way - Yaw[I]) * (Alight[I] > 0.f ? .5f : 0.f); VX[I] = std::sin(Way) * Pace; VZ[I] = std::cos(Way) * Pace;
}
// A burning arrow. It scorches whoever stands close, goes on burning where it sticks, and eats at timber like any other fire, only less.
void FBattle::Ignite(const FVec& At, int BySide, int Man, bool bMine)
{
	constexpr float Burns = 7.f; constexpr size_t MostEmbers = 12;
	if (Man < 0)
	{
		if (Embers.size() >= MostEmbers) Embers.erase(Embers.begin()); Embers.push_back({At, Time + Burns, Time + .5f, BySide, bMine});
		if (Story) Story->Ignite(At, BySide, .2f); else if (BySide == Attacker) Batter(At.X, At.Z, .6f, 40.f);
	}
	Emit(EEvent::Kindled, At.X, At.Y, At.Z, BySide, Man); Events.back().Strength = Burns;
}
// Men of the other side who stand in it get burnt. It is small: they are hurt by staying, not by crossing it.
void FBattle::Smoulder()
{
	for (size_t E = Embers.size(); E-- > 0;)
	{
		const FEmber Q = Embers[E]; if (Time >= Q.Until) { Embers.erase(Embers.begin() + long(E)); continue; } if (Time < Q.Bite) continue; Embers[E].Bite = Time + .5f;
		Near(Q.At.X, Q.At.Z, 1.1f, [&](int K, float) { if (Side[K] == Q.Side || Y[K] > Q.At.Y + 1.f || Y[K] < Q.At.Y - 2.f) return; if (Hurt(K, K == Player ? .03f : .12f, Q.bMine)) Inflame(K, std::atan2(X[K] - Q.At.X, Z[K] - Q.At.Z)); });
	}
}
int FBattle::Burn(float AtX, float AtZ, float Radius, float Damage, int BySide, bool bByPlayer, float ImpactY)
{
    const float Base = HeightAt(AtX,AtZ);
    const FVec Source{AtX,std::max(Base+.55f,ImpactY),AtZ};
	int Kills = 0; std::vector<int> Shaken;
	Near(AtX, AtZ, Radius, [&](int K, float)
	{
		if (Side[K] == BySide) return;
        float Entry;
        if (std::abs(Y[K]+1.f-Source.Y)>3.f || Dragonfire::Obstructed(*this,Source,{X[K],Y[K]+1.f,Z[K]},Entry)) return;
		if (K != Player && std::find(Shaken.begin(), Shaken.end(), Company[K]) == Shaken.end()) Shaken.push_back(Company[K]);
		if (Hurt(K, K == Player ? Damage * 0.5f : Damage, bByPlayer))
		{
			++Kills; Inflame(K, std::atan2(X[K] - AtX, Z[K] - AtZ));
		}
		else if (K != Player && Act[K] != EAct::Down && Rand.Next() < 0.2f) { const float A = X[K] - AtX, C = Z[K] - AtZ, L = std::max(0.3f, std::hypot(A, C)); Mark(K, A / L, .2f, C / L, 1.f, 1.2f, -1, EMet::Armour); Throw(K, A / L, C / L, 3.f, 0.7f); }
	});
	if (!Story && BySide == Attacker && Source.Y < Base+7.f) Batter(AtX, AtZ, Radius + 1.f, 210.f * Damage);
	for (int U : Shaken) Companies[U].Morale -= 0.006f / Companies[U].Grit;
	return Kills;
}
int FBattle::Maul(float AtX, float AtZ, float Facing, float Range, float HalfAngle, float Damage, int BySide, float Push, bool bByPlayer)
{
	int Kills = 0; std::vector<int> Shaken; const float S = std::sin(Facing), C = std::cos(Facing), Edge = HalfAngle >= 3.14f ? -2.f : std::cos(HalfAngle);
	Near(AtX, AtZ, Range, [&](int K, float D)
	{
		if (Side[K] == BySide) return; const float L = std::max(.3f, std::sqrt(D)), A = (X[K] - AtX) / L, B = (Z[K] - AtZ) / L; if (D > 1.f && A * S + B * C < Edge) return;
		if (K != Player && std::find(Shaken.begin(), Shaken.end(), Company[K]) == Shaken.end()) Shaken.push_back(Company[K]);
		if (Hurt(K, K == Player ? Damage * .35f : Damage * (.6f + .6f * Rand.Next()), bByPlayer)) ++Kills; else if (K != Player && Act[K] != EAct::Down) Throw(K, A, B, Push, 1.f);
	});
	for (int U : Shaken) Companies[U].Morale -= .02f / Armies[Companies[U].Side].Grit;
	return Kills;
}
int FBattle::Shoot(float FromX, float FromY, float FromZ, float VelX, float VelY, float VelZ, int BySide, float Damage, bool bMine, int Keen, bool bFlame)
{
	const int I = Arrows.Next; Arrows.Next = (I + 1) % MaxArrows;
	Arrows.X[I] = FromX; Arrows.Y[I] = FromY; Arrows.Z[I] = FromZ; Arrows.VX[I] = VelX; Arrows.VY[I] = VelY; Arrows.VZ[I] = VelZ; Arrows.Side[I] = uint8_t(BySide); Arrows.Damage[I] = Damage; Arrows.Mine[I] = bMine; Arrows.On[I] = 1;
	Arrows.Keen[I] = uint8_t(Keen); Arrows.Flame[I] = bFlame; Arrows.Told[I] = 0; return I;
}
// The first thing on a straight way: ground, stone or a man of the other side. Below 1 it is how far along, and Hit is the man or -1.
float FBattle::Sweep(FVec From,FVec Way,int BySide,float Thick,int& Hit) const
{
	const float X0=From.X,Y0=From.Y,Z0=From.Z,DX=Way.X,DY=Way.Y,DZ=Way.Z;
	Hit=-1;
	const float Ground=HeightAt(X0+DX,Z0+DZ),Over=Y0+DY-Ground;
	float Best=2.f,Enter;
	if(Story && Story->Block({X0,Y0,Z0},{X0+DX,Y0+DY,Z0+DZ},Enter)) Best=std::min(Best,Enter);
	if (!Story && Town::Near(X0+DX,Z0+DZ) && Town::Blocks(X0,Y0,Z0,DX,DY,DZ,OpenNow,Enter)) Best=std::min(Best,std::max(0.f,Enter));
	if (Over>3.f && Best>1.f) return Best;
	if (Over<=0.f)
	{
		const float Start=std::max(0.f,Y0-HeightAt(X0,Z0));
		Best=std::min(Best,Start/std::max(.00001f,Start-Over));
	}
	const float Span2=DX*DX+DZ*DZ;
	Near(X0+.5f*DX,Z0+.5f*DZ,1.2f,[&](int K,float)
	{
		if (Side[K]==BySide) return;
		const bool Prone=Act[K]==EAct::Down;
		const float Radius=Prone ? .58f : Thick;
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
	return Best;
}
float FBattle::Sight(FVec From,FVec Way,float Far,int BySide) const
{
	constexpr float Hop=2.f;
	for (float At=0.f; At<Far; At+=Hop)
	{
		int Man;
		const float Met=Sweep(From+Way*At,Way*Hop,BySide,.30f,Man);
		if (Met<=1.f) return At+Hop*Met;
	}
	return Far;
}
FVec FBattle::Lob(FVec From,FVec To,float Speed)
{
	const FVec D=To-From;
	const float H=std::max(.01f,std::hypot(D.X,D.Z)), V=Speed*Speed;
	const float Root=V*V-Gravity*(Gravity*H*H+2.f*D.Y*V);
	const float Rise=Root>0.f ? std::atan((V-std::sqrt(Root))/(Gravity*H)) : .7854f;      // too far: as far as it goes
	const float Flat=Speed*std::cos(Rise)/H;
	return {D.X*Flat,Speed*std::sin(Rise),D.Z*Flat};
}
// About one man in five has no shield: more spearmen than swordsmen, and more in some companies than in others. The bowmen are
// another matter, the player carries what his hero carries, and a rider keeps his shield when he is thrown.
bool FBattle::Bare(int I) const
{
	if (I < 0 || I >= Count || I == Player || Arm[I] == Bow || (Story && Story->Cohort[I] == 3)) return false;
	return LotOf(I, 14) < (Arm[I] == Spear ? .30f : .20f) * (.4f + 1.2f * LotOf(Company[I], 15));
}
float FBattle::Aiming(int I) const
{
	if (Act[I]!=EAct::Loose || Dead[I]>0.f) return 0.f;
	const FCompany& V=Companies[Move[I]];
	const float Away=std::max(13.f,std::hypot(V.X-X[I],V.Z-Z[I])), T=Away/36.f, H=Y[I]+1.6f;
	const float Hold=std::clamp((ActT[I]-.2f)/.3f,0.f,1.f)*std::clamp((.93f-ActT[I])/.2f,0.f,1.f);
	return Hold*Hold*(3.f-2.f*Hold)*std::atan2((HeightAt(V.X,V.Z)-H)/T+Gravity*T*.5f,36.f);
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
			if (A.Flame[I] && A.Y[I]<Tide) A.Flame[I]=0;      // the river puts it out
			const float DX=A.X[I]-X0,DY=A.Y[I]-Y0,DZ=A.Z[I]-Z0;
			int Hit;
			const float Best=Sweep({X0,Y0,Z0},{DX,DY,DZ},A.Side[I],A.Mine[I] ? .41f : .34f,Hit);
			if (Best>1.f) continue;
			A.X[I]=X0+Best*DX; A.Y[I]=Y0+Best*DY; A.Z[I]=Z0+Best*DZ;
			A.On[I]=0;
			const FVec At{A.X[I],A.Y[I],A.Z[I]};
			if (Hit<0)
			{
				if (A.Mine[I] && !A.Told[I]) Archery.Miss();
				if (A.Flame[I]) Ignite(At,A.Side[I],-1,A.Mine[I]!=0);
				Emit(EEvent::ArrowStuck,A.X[I],A.Y[I],A.Z[I]);
				Events.back().VX=A.VX[I]; Events.back().VY=A.VY[I]; Events.back().VZ=A.VZ[I];
				break;
			}
			const float L=std::max(1.f,std::hypot(A.VX[I],A.VZ[I])),NX=A.VX[I]/L,NZ=A.VZ[I]/L;
			const float High=A.Y[I]-Y[Hit];
			if (Hit!=Player && Arm[Hit]!=Bow && !Bare(Hit) && Act[Hit]==EAct::Parry && High>.47f && High<1.55f
				&& NX*std::sin(Yaw[Hit])+NZ*std::cos(Yaw[Hit])<-.55f)
			{
				Mark(Hit,NX,-.2f,NZ,High,.4f,-1,EMet::Shield);
				Tell(EEvent::Blow,Hit,High,NX,NZ,A.Side[I],EMet::Shield,.46f);
				if (A.Flame[I]) { Ignite(At,A.Side[I],Hit,A.Mine[I]!=0); A.Flame[I]=0; }
				if (!A.Keen[I]) break;
				A.Damage[I]*=.7f;      // it comes through the board, and most of it is left
			}
			if (Hit!=Player) Mark(Hit,NX,-.2f,NZ,High,A.Mine[I] ? .9f : .55f,-1,EMet::Armour);
			if (Hit!=Player && Rand.Next()<.35f) Throw(Hit,NX,NZ,A.Mine[I] ? 2.4f : 1.2f,.25f);
			bool Killed=false;
			if (A.Mine[I] || Rand.Next()<.07f)
			{
				if (Hit==Player && OnPlayerHit) OnPlayerHit(A.Damage[I],NX,NZ);
				else Killed=Hurt(Hit,A.Damage[I],A.Mine[I]!=0);
			}
			const bool Crown=High>1.52f && Act[Hit]!=EAct::Down;
			if (A.Mine[I] && !A.Told[I]) { Archery.Hit(Crown); A.Told[I]=1; }
			if (A.Flame[I] && Hit!=Player)
			{
				if (Killed) Inflame(Hit,std::atan2(NX,NZ));
				Ignite(At,A.Side[I],Hit,A.Mine[I]!=0);
			}
			Tell(EEvent::ArrowHit,Hit,High,NX,NZ,A.Side[I],Killed ? EMet::Flesh : EMet::Armour,Killed ? 1.f : .5f,Killed);
			if (A.Mine[I]) { Emit(EEvent::PlayerArrow,A.X[I],A.Y[I],A.Z[I]); Events.back().bKilled=Killed; Events.back().Strength=Crown; }
			// At the height of a streak it goes through the man it kills, once.
			if (Killed && A.Keen[I]>1)
			{
				A.On[I]=1; A.Keen[I]=0; A.Flame[I]=0;
				A.VX[I]*=.75f; A.VY[I]*=.75f; A.VZ[I]*=.75f;
			}
		}
	}
}

// ---------------------------------------------------------------- companies
void FBattle::Census()
{
	for (FCompany& U : Companies) { U.VX = U.X; U.VZ = U.Z; U.Counted = 0; U.X = U.Z = 0; }
	for (int I = 0; I < Count; ++I) { if (Dead[I] > 0.f || Out[I]) continue; FCompany& U = Companies[Company[I]]; U.X += X[I]; U.Z += Z[I]; ++U.Counted; }
	Fielded = {0, 0};
	for (FCompany& U : Companies) { if (U.Counted) { U.X /= U.Counted; U.Z /= U.Counted; } else U.State = EState::Gone; U.Zone = !Town::Within(U.X, U.Z + 2.5f) ? 0 : Town::InBailey(U.X, U.Z) ? 2 : 1; U.VX = (U.X - U.VX) * 4.f; U.VZ = (U.Z - U.VZ) * 4.f; if (std::hypot(U.VX, U.VZ) > 9.f) U.VX = U.VZ = 0.f; if (U.State < EState::Rout) Fielded[U.Side] += U.Counted; }
}
void FBattle::Look()
{
	Seen.resize(Companies.size()); for (size_t I = 0; I < Companies.size(); ++I) { const FCompany& U = Companies[I]; Seen[I] = {U.X, U.Z, U.Yaw, U.VX, U.VZ, U.Morale, U.HalfWide * U.Open, U.Side, U.Counted, U.Foe, U.Claims, U.Arm == Bow, U.Arm == Spear, U.NearFoe < 26.f, U.State >= EState::Rout, !U.Counted, U.Zone > 0 || (!Story && U.Z > 596.f)}; }
	if (!Out[Player] && Dead[Player] <= 0.f) Warn(3, {X[Player], Z[Player], 0, 0, Deeds.Renown, int(Side[Player]), false}); Known.clear(); KnownFar.clear(); HeroZone = !Town::Within(X[Player], Z[Player]) ? 0 : Town::InBailey(X[Player], Z[Player]) ? 2 : 1; for (size_t K = 0; K < Dangers.size(); ++K) if (Time < DangerUntil[K]) { Known.push_back(Dangers[K]); if (K != 3) KnownFar.push_back(Dangers[K]); }
}
bool FBattle::UsePower(float AtX, float AtZ)
{
	int Aim = -1; float Best = 60.f; for (int V = 0; V < int(Companies.size()); ++V) { const FCompany& E = Companies[V]; if (E.Side == Deeds.Side || E.State >= EState::Rout || !E.Counted) continue; const float D = std::hypot(E.X - AtX, E.Z - AtZ) - E.HalfWide; if (D < Best) { Best = D; Aim = V; } }
	return Deeds.Use(AtX, AtZ, Aim);
}
void FBattle::Command(int Id, float Dt)
{
	FCompany& U = Companies[Id]; if (U.State == EState::Gone || U.bTold) return;
	const FTouch Hand = U.Hand = Deeds.Touch({U.X, U.Z, U.Side, U.Arm == Bow, Deeds.Hero >= 0 && U.Side == Deeds.Side && int(U.Arm) == Deeds.Hero % 4, U.State == EState::Rout}); const float Grit = U.Grit = Armies[U.Side].Grit + Hand.Skill; U.Volley = Hand.Volley * (U.Side == Holder && U.Line == AtWalls && !U.bFalling ? WallVolley : 1.f);
	if (U.State == EState::Rout)
	{
		if (Hand.bReturn && Winner < 0 && U.Alive > U.Men * 0.3f) { U.Morale = 0.45f; U.State = EState::Form; U.GoalX = U.X; U.GoalZ = U.Z; return; }
		if (U.Side == Attacker && (U.Z < (Story ? 350.f : 335.f) || (U.bWest && U.X < -470.f)) && U.Alive > U.Men * 0.4f && !U.bRallied) { U.bRallied = true; U.Morale = 0.4f; U.State = EState::Form; U.GoalX = U.X; U.GoalZ = U.Z; }
		return;
	}
	if (U.Morale <= 0.f || U.Alive < U.Men * 0.15f)
	{
		U.State = EState::Rout; if (U.Foe >= 0) { --Companies[U.Foe].Claims; U.Foe = -1; } for (FCompany& V : Companies) if (V.Side == U.Side && &V != &U && std::hypot(V.X - U.X, V.Z - U.Z) < 60.f) V.Morale -= 0.025f / Grit;
		Emit(EEvent::Rout, U.X, 0, U.Z, U.Side); return;
	}
	U.Morale = std::min(1.f, U.Morale + (U.State == EState::Form ? 0.012f : 0.002f) * Dt);
	// a hero nearby lifts his own people and shakes the enemy's
	// Dread alone breaks nobody, and those who are not yet in the fight feel little of it, or one man could empty a crowded ford.
	if (Hand.Heart < 0.f) U.Morale = std::max(std::min(U.Morale, .3f), U.Morale + Hand.Heart * (U.State == EState::Melee ? 1.f : .25f) / Grit * Dt); else U.Morale = std::min(1.f, U.Morale + Hand.Heart * Dt); U.Morale = std::max(U.Morale, Hand.Floor);
	if (Time > U.OrderUntil) U.Order = EOrder::None;
	U.NearFoe = 999.f; U.NearId = -1;      // the nearest enemy with no wall between them
	for (int V = 0; V < int(Companies.size()); ++V) { const FCompany& E = Companies[V]; if (E.Side == U.Side || E.State >= EState::Rout || E.Zone != U.Zone || E.bTold) continue; const float D = std::hypot(E.X - U.X, E.Z - U.Z); if (D < U.NearFoe) { U.NearFoe = D; U.NearId = V; } }
	if (U.State == EState::Melee)
	{      // men who see more enemies than friends about them lose heart, and sooner when they are taken from the side or behind
		float Theirs = 0.f, Ours = 0.f; bool bTurned = false;
		for (const FCompany& E : Companies)
		{
			if (E.State >= EState::Rout || E.Arm == Bow || E.Zone != U.Zone) continue; const float A = E.X - U.X, B = E.Z - U.Z, D = std::hypot(A, B); if (D > 36.f) continue;
			if (E.Side == U.Side) Ours += E.Counted; else { Theirs += E.Counted; if (E.State == EState::Melee && A * U.SinYaw + B * U.CosYaw < .1f * D) bTurned = true; }
		}
		const float Odds = Theirs / std::max(1.f, Ours); U.Morale -= (Odds > 1.2f ? .007f * std::min(Odds - 1.f, 2.f) : 0.f) / Grit * Dt; if (bTurned) U.Morale -= .008f / Grit * Dt;
		// and the weight of men behind a line bears it forward, unless the others have set their feet
		U.Weight = Theirs <= 0.f ? 0.f : Odds > 1.25f ? (Hand.bBrace ? 0.f : -std::min(.5f, .3f * (Odds - 1.25f) / Grit)) : Odds < .8f ? std::min(.5f, .3f * (Ours / Theirs - 1.25f)) : 0.f;
		// where a hero fights, his side gains ground and the other gives it
		U.Weight = std::clamp(U.Weight + (Hand.Heart < 0.f ? 9.f * Hand.Heart : .4f * Hand.Skill), -.75f, .75f);
	}
	else U.Weight = 0.f;
	if (Time < U.Delay) { if (U.NearFoe > 45.f) return; U.Delay = Time; }      // those who are waiting still fight when the enemy reaches them
	if (Story) { Story->Order(Id); Stand(Id, Dt, false); } else if (U.Side == Holder) Guard(Id, Dt); else Assault(Id, Dt);
	U.SinYaw = std::sin(U.Yaw); U.CosYaw = std::cos(U.Yaw);
}
bool FBattle::CanCome(int From, int To) const { return ((From == 0) == (To == 0) || OpenNow & Town::Entries) && ((From == 2) == (To == 2) || OpenNow >> Town::CastleGate & 1u); }
bool FBattle::Reachable(float FromX, float FromZ, float ToX, float ToZ) const
{
	const bool bFrom = Town::Within(FromX, FromZ), bTo = Town::Within(ToX, ToZ); if (bFrom != bTo && !(OpenNow & Town::Entries)) return false;
	return Town::InBailey(FromX, FromZ) == Town::InBailey(ToX, ToZ) || OpenNow >> Town::CastleGate & 1u;
}
bool FBattle::Path(float AtX, float AtZ, float ToX, float ToZ, float& DX, float& DZ) const
{
	switch (Ways.Find(AtX, AtZ, ToX, ToZ, OpenNow, DX, DZ)) { case Town::FWays::EAnswer::Go: return true; case Town::FWays::EAnswer::Closed: return false; default: break; }
	DX = ToX - AtX; DZ = ToZ - AtZ; const float L = std::hypot(DX, DZ); if (L < .01f) { DX = DZ = 0; return true; } DX /= L; DZ /= L; return true;
}
// Asks the captain, who only knows of the enemies left in View, and gives back whom he goes for. View is filled in by Guard and Assault.
int FBattle::Consult(int Id, float Dt, FWill& Will)
{
	FCompany& U = Companies[Id]; for (size_t V = 0; V < Companies.size(); ++V) if (Companies[V].Side == U.Side && !CanCome(U.Zone, Companies[V].Zone)) View[V].bGone = true;      // no help from behind a wall
	Will = Decide(Id, View, HeroZone >= 0 && CanCome(U.Zone, HeroZone) ? Known : KnownFar, U.Mind, Time); U.Plan = Will.Plan; U.Morale += Will.Heart * Dt;
	const float Open = U.Hand.bBrace ? .82f : Will.Open * (U.Zone ? .85f : 1.f); U.Open += std::clamp(Open - U.Open, -.35f * Dt, 1.2f * Dt);
	const int Quarry = U.Hand.Quarry; return Quarry >= 0 && !View[size_t(Quarry)].bGone && !View[size_t(Quarry)].bBroken ? Quarry : Will.Foe >= 0 && !View[size_t(Will.Foe)].bGone ? Will.Foe : -1;
}
// Fight an enemy company, or stand ready for it. Leaves the marching to the caller.
void FBattle::Shape(FCompany& U, int Foe, bool bAway)
{
	if (U.Foe != Foe) { if (U.Foe >= 0) --Companies[U.Foe].Claims; U.Foe = Foe; if (Foe >= 0) ++Companies[Foe].Claims; }
	const EState Was = U.State; U.Distance = Foe < 0 ? 999.f : std::max(1.f, std::hypot(Companies[Foe].X - U.X, Companies[Foe].Z - U.Z));
	U.State = Foe >= 0 && !U.bFalling && !bAway && U.NearFoe < (U.Arm == Bow ? 13.f : Was == EState::Melee ? 34.f : 24.f) ? EState::Melee : EState::Form;
	if (U.State == EState::Melee || Was == EState::Melee) { U.GoalX = U.X; U.GoalZ = U.Z; }
	if (U.State == EState::Melee && Was == EState::Form && U.Arm != Bow) Emit(EEvent::Charge, U.X, 0, U.Z, U.Side, int(&U - Companies.data()));
}
void FBattle::March(FCompany& U, float TX, float TZ, float Speed, float Dt, float Slack)
{
	U.DestX = TX; U.DestZ = TZ; U.Speed = Speed; const float Left = std::hypot(TX - U.GoalX, TZ - U.GoalZ); if (Left < .5f) { U.Speed = 0.f; return; }
	// When the men have gone another way round, or ahead of the place they were to form on, they form where they are and go on from there.
	if (const float Gap = std::hypot(U.GoalX - U.X, U.GoalZ - U.Z); Gap > 48.f || (Gap > 20.f && std::hypot(TX - U.X, TZ - U.Z) < Left - 8.f)) { U.GoalX = U.X; U.GoalZ = U.Z; }
	const bool bStreet = Story ? Town::Within(U.X, U.Z + 12.f) || Town::Within(U.GoalX, U.GoalZ + 12.f) || Town::Within(TX, TZ) : Town::Near(U.X, U.Z) || Town::Near(U.GoalX, U.GoalZ) || Town::Within(TX, TZ); float DX = 0, DZ = 0;
	if (bStreet)      // in the streets the men find their own way, so the goal can be the place itself
	{
		if (std::hypot(U.GoalX - U.X, U.GoalZ - U.Z) < 34.f || Left < 40.f) { if (Left < 30.f) { U.GoalX = TX; U.GoalZ = TZ; } else for (float Walk = 0.f; Walk < 14.f && Path(U.GoalX, U.GoalZ, TX, TZ, DX, DZ); Walk += 2.f) { U.GoalX += DX * 2.f; U.GoalZ += DZ * 2.f; } }
	}
	else if (Path(U.GoalX, U.GoalZ, TX, TZ, DX, DZ) && std::hypot(U.GoalX - U.X, U.GoalZ - U.Z) < Slack) { const float Go = std::min(Left, Speed * Dt); U.GoalX += DX * Go; U.GoalZ += DZ * Go; }
	if (U.Plan != EPlan::GiveGround && U.Plan != EPlan::Scatter && !(Story && U.bFalling) && (DX != 0.f || DZ != 0.f)) { const float Want = Wrap(std::atan2(DX, DZ) - U.Yaw); U.Yaw += std::clamp(Want, -.6f * Dt, .6f * Dt); }
}
// The army in the town: stand on the line, meet what comes near, and give ground in good order when the line is lost.
void FBattle::Guard(int Id, float Dt)
{
	FCompany& U = Companies[Id];
	if (U.Line < Front || (U.Line == InField && U.Morale < .32f) || (U.Line == AtDitch && (U.Morale < .55f || U.Alive < U.Men * .57f) && OpenNow & 1u) || (U.Line == InMarket && Front >= InMarket && U.Morale < .45f && OpenNow >> Town::CastleGate & 1u)) { int To = U.Line + 1;
		if (U.Line == InField) To = U.Arm == Bow ? int(Posted[AtWalls] < 8 ? AtWalls : InMarket) : Posted[AtDitch] < 12 && Front <= AtDitch ? int(AtDitch) : int(InMarket);      // the gate is too narrow for them all, so many turn again before the ditch
		else if (U.Line == AtDitch) To = InMarket;
		Post(U, std::min(int(InCastle), std::max(To, U.Arm == Bow && Front <= AtWalls && Posted[AtWalls] < 8 ? int(AtWalls) : Front))); U.bFalling = true; U.Order = EOrder::None;
		if (!U.bPost && U.Line < InCastle) { const float Loose = U.Line == InMarket ? 5.f : 9.f; U.PostX += (Rand.Next() - .5f) * Loose; U.PostZ += (Rand.Next() - .5f) * Loose; U.PostYaw += (Rand.Next() - .5f) * .3f; } }      // they form up again as best they can
	// Men who hold a breach or a street against so many tire, and give way after a minute or two.
	if (Front >= InMarket && U.Line == InMarket && U.State == EState::Melee) U.Morale -= .011f * Dt;
	// Cut off on the way back, with the enemy all round them, they lose heart.
	if (U.bFalling && U.Zone == 1 && U.NearFoe < 12.f) U.Morale -= .025f * Dt;
	// Before the castle there is nowhere left to go back to. Whoever has lost many tires of it first, and a bold captain holds his men longest.
	if (Front >= InCastle && U.Zone == 1 && U.NearFoe < 70.f) U.Morale -= (U.State == EState::Form ? .0145f : .0072f) * (.5f + 1.6f * (1.f - float(U.Alive) / U.Men)) * (1.3f - .6f * U.Mind.Temper.Bold) * Dt;
	const bool bShutOut = (Front >= AtDitch && U.Z > 575.f && U.Line >= AtWalls && !(OpenNow & Town::Entries) && !Town::Within(U.X, U.Z + 2.5f)) || (U.Line == InCastle && !(OpenNow >> Town::CastleGate & 1u) && !Town::InBailey(U.X, U.Z));
	if (bShutOut)
	{
		// Left outside when the gate shut, they turn and fight with their backs to the wall, but not for long.
		if (U.Leash != 46.f) { U.Leash = 46.f; U.PostX = U.GoalX = U.X; U.PostZ = U.GoalZ = Town::Within(U.X, U.Z) ? U.Z : std::min(U.Z, 614.f); U.PostYaw = Armies[Attacker].Dir > 0.f ? Pi : 0.f; }
		U.bFalling = false; const bool bSlope = U.Line == InCastle && Town::Within(U.X, U.Z);      // those before the castle gate have their lord's eyes on them, and hold far longer
		U.Morale = std::min(U.Morale, bSlope ? .8f : .3f) - (bSlope ? .006f : U.State == EState::Form ? .022f : .01f) * Dt;
	}
	Stand(Id, Dt, bShutOut);
}
void FBattle::Stand(int Id, float Dt, bool bShutOut)
{
	FCompany& U = Companies[Id];
	if (U.bFalling && std::hypot(U.X - U.PostX, U.Z - U.PostZ) < 26.f) U.bFalling = false;
	const float Sight = U.Arm == Bow ? 165.f : U.Leash; View = Seen; int Best = -1; float Score = 1e9f;
	for (int V = 0; V < int(Companies.size()); ++V)
	{
		const FCompany& E = Companies[V]; if (E.Side == U.Side || E.State >= EState::Rout) continue;
		const float D = std::hypot(E.X - U.X, E.Z - U.Z);
		if (E.bTold || (D > 34.f && std::hypot(E.X - U.PostX, E.Z - U.PostZ) > Sight && U.Order != EOrder::Charge) || (U.Arm != Bow && !CanCome(U.Zone, E.Zone))) { View[size_t(V)].bGone = true; continue; }
		const float S = D + (U.Arm == Bow ? 0.f : E.Claims * 14.f) + (U.Foe == V ? -12.f : 0.f); if (S < Score) { Score = S; Best = V; }
	}
	// Men on the wall, at the castle gate or falling back have their orders. Everybody else has a captain who thinks for himself.
	const bool bThinks = !U.bPost && !U.bFalling && !bShutOut; FWill Will; if (bThinks) Best = Consult(Id, Dt, Will); else { U.Plan = EPlan::Wait; U.Open += std::clamp((U.bPost ? .85f : 1.f) - U.Open, -.35f * Dt, .35f * Dt); }
	const bool bAway = bThinks && (Will.Plan == EPlan::Scatter || Will.Plan == EPlan::GiveGround);
	Shape(U, Best, bAway); if (U.State == EState::Melee) { if (bThinks) U.Yaw += std::clamp(Wrap(Will.Yaw - U.Yaw), -.6f * Dt, .6f * Dt); return; }
	float TX = U.PostX, TZ = U.PostZ, Speed = U.bFalling ? 3.9f : U.Stride;
	if (U.Order == EOrder::Follow && !U.bFalling) { TX = X[Player]; TZ = Z[Player]; Speed = 4.f; } else if ((U.Order == EOrder::Hold && !U.bFalling) || U.Hand.bBrace) Speed = 0.f;
	else if (bAway) { TX = Will.X; TZ = Will.Z; Speed = U.Zone && Will.Plan == EPlan::Scatter ? 0.f : Will.Pace; }
	else if (Best >= 0 && bThinks && U.Arm != Bow)
	{
		if (Will.Foe != Best || U.Order == EOrder::Charge || U.Hand.bCharge) { TX = Companies[Best].X; TZ = Companies[Best].Z; Speed = 3.7f; }
		else if (Will.Plan == EPlan::Advance && U.Mind.Temper.Bold < .4f && U.NearFoe > 38.f && std::hypot(U.X - U.PostX, U.Z - U.PostZ) < 20.f) Speed = 0.f;      // a careful captain keeps his ground and lets them come
		else { TX = Will.X; TZ = Will.Z; Speed = Will.Pace; }
	}
	if (!Story && !bAway && Best < 0 && Storm.Over > 5 && (Storm.Answer[0] == Id || Storm.Answer[1] == Id)) { TX = Storm.AlarmX; TZ = std::max(650.f, Storm.AlarmZ); Speed = 3.8f; }      // they are over the wall
	Speed *= U.Hand.Haste; if (Speed > 0.f) March(U, TX, TZ, Speed, Dt, bAway ? 18.f : 13.f); else U.Speed = 0.f;
	if (U.Line == AtWalls && U.Arm == Bow && !U.bFalling) U.Yaw = U.PostYaw;
	else if (!U.bFalling && (U.Speed == 0.f || std::hypot(TX - U.X, TZ - U.Z) < 20.f)) { const float Way = Best >= 0 ? std::atan2(Companies[Best].X - U.X, Companies[Best].Z - U.Z) : U.PostYaw; U.Yaw += std::clamp(Wrap(Way - U.Yaw), -.5f * Dt, .5f * Dt); }
}
// The army outside: drive in whoever can be reached, and break the gate or a weak wall when nobody can.
static constexpr float WestWaits = 150.f;
void FBattle::Assault(int Id, float Dt)
{
	FCompany& U = Companies[Id]; View = Seen;
	for (int V = 0; V < int(Companies.size()); ++V)
	{
		const FCompany& E = Companies[V]; if (E.Side == U.Side || E.State >= EState::Rout) continue; FSighting& S = View[size_t(V)];
		const float D = std::hypot(E.X - U.X, E.Z - U.Z); if (U.Arm == Bow ? D > 165.f : U.Zone != E.Zone || (D > 150.f && (E.Line > Front || U.bWest))) S.bGone = true;
		else if (U.Arm != Bow && Front >= AtDitch)
		{      // where there is no room to fight side by side, those behind leave it to those in front and press on to the wall or the square
			int Before = 0; const float Mine = D - (U.Foe == V ? 5.f : 0.f); for (const FCompany& F : Companies) if (F.Side == U.Side && &F != &U && F.State < EState::Rout && F.Arm != Bow && F.Zone == E.Zone && std::hypot(F.X - E.X, F.Z - E.Z) - (F.Foe == V ? 5.f : 0.f) < Mine) ++Before;
			if (Before > 1 + E.Counted / 60) S.bGone = true;
		}
		if (E.bFalling) S.Claims += 3;      // go for the line that matters now, not for those who are leaving it
	}
	// Nobody halts in a way in, or the whole army behind them stands outside: they go through and leave the thinking for the far side.
	bool bGap = false; if (Front >= InMarket && U.NearFoe > 26.f) for (int P = 0; P < Town::Portals && !bGap; ++P) if (OpenNow & Town::Entries & 1u << P) { float Right, Ahead; Measure(Town::Portal[P], U.X, U.Z, Right, Ahead); bGap = Ahead > -75.f && Ahead < 40.f && std::fabs(Right) < (Ahead < 0.f ? 70.f : 24.f); }
	FWill Will; const int Best = Consult(Id, Dt, Will); const bool bAway = !bGap && (Will.Plan == EPlan::Scatter || Will.Plan == EPlan::GiveGround);
	Shape(U, Best, bAway); if (U.State == EState::Melee) { U.Yaw += std::clamp(Wrap(Will.Yaw - U.Yaw), -.6f * Dt, .6f * Dt); return; }
	float TX, TZ, Speed = Front == InField ? 2.1f : 3.3f;      // once the field is won they press on
	if (bAway) { TX = Will.X; TZ = Will.Z; Speed = U.Zone && Will.Plan == EPlan::Scatter ? 0.f : Will.Pace; }
	else if (Best >= 0 && !bGap && U.Arm == Bow) { TX = Companies[Best].X; TZ = Companies[Best].Z; if (U.Distance < (Front >= AtWalls ? 110.f : 145.f)) Speed = 0.f; }
	else if (Best >= 0 && !bGap) { const bool bOwn = Will.Foe == Best; TX = bOwn ? Will.X : Companies[Best].X; TZ = bOwn ? Will.Z : Companies[Best].Z; Speed = !bOwn ? 3.7f : Will.Pace <= 0.f || U.Distance < 75.f ? Will.Pace : std::max(Will.Pace, Front == InField ? 0.f : 3.3f); }
	else if (U.bWest && Front == InField && Time < WestWaits) { TX = U.X; TZ = U.Z; Speed = 0.f; }      // the second force waits for the field to be won, but not for ever
	else if (Front <= AtDitch && !U.bWest) { const FHoldPoint& P = Points[Front == InField ? 1 : 2]; TX = P.X + (U.X - P.X) * (Front == InField ? .75f : .5f); TZ = P.Z; }
	else if (Storm.Post(*this, Id, TX, TZ)) { Speed = 3.2f; U.Open += std::clamp(.85f - U.Open, -.7f * Dt, 0.f); }
	else
	{
		const bool bInside = U.bWest && Front < InMarket ? (OpenNow >> Town::SideGate & 1u) != 0u : (OpenNow & Town::Entries) != 0u;
		// One gap is too narrow for so many, so the men already hewing at another wall go on until it falls.
		const int At = U.Line / 100 - 1; const bool bHews = At >= 0 && Front == InMarket && U.Line % 100 < 6 && U.Arm != Bow && !(OpenNow >> At & 1u) && !Town::Within(U.X, U.Z + 2.5f);
		if (bInside && !bHews) {
			const FHoldPoint& P = Points[Front >= InCastle ? 4 : 3]; TX = P.X; TZ = P.Z;
			// One street is too narrow for an army: two companies in three go round by the lanes to the west or the east, and come into the square from the side.
			if (Front <= InMarket && !U.bWest && !U.bRound && Id % 3)
			{
				const float RoundX = Id % 3 == 1 ? -100.f : 62.f, RoundZ = Id % 3 == 1 ? 742.f : 752.f;
				if (std::hypot(U.X - RoundX, U.Z - RoundZ) < 45.f || U.Z > 790.f) U.bRound = true; else { TX = RoundX; TZ = RoundZ; }
			}
			 if (Front >= InCastle && !(OpenNow >> Town::CastleGate & 1u)) Beside(Town::Portal[Town::CastleGate], float(Id % 5 - 2) * 3.f, -5.f - float(Id % 3) * 5.f, TX, TZ); }
		else if (U.Arm == Bow) { const Town::FPortal& G = Town::Portal[U.bWest ? Town::SideGate : Town::MainGate]; float Right, Ahead; Measure(G, U.X, U.Z, Right, Ahead); Beside(G, std::clamp(Right, -48.f, 48.f), -105.f, TX, TZ); if (Ahead > -133.f && std::fabs(Right) < 60.f) Speed = 0.f; }
		else
		{
			if (U.Line < 100) { int P = 0; float Least = 1e9f; if (U.bWest) P = Town::SideGate; else for (int K = 0; K < 3; ++K) { const float D = Sent[K] * 60.f + std::fabs(Town::Portal[K].X - U.X); if (D < Least) { Least = D; P = K; } } U.Line = 100 + P * 100 + Sent[P]++; }
			const int P = U.Line / 100 - 1, N = U.Line % 100; const Town::FPortal& G = Town::Portal[P];
			// Six companies at a time go up to the wall. The others wait farther out, well apart because of the dragon.
			if (N < 6) { Beside(G, float(N % 2 * 2 - 1) * (P == Town::WestWall || P == Town::EastWall ? 4.f : 1.5f), -2.f - U.Front * U.Open - float(N / 2) * 14.f, TX, TZ); Speed = 3.2f; U.Open += std::clamp(.8f - U.Open, -.7f * Dt, 0.f); }
			else { const int Wait = N - 6; Beside(G, (P == Town::WestWall ? 28.f : P == Town::EastWall ? -28.f : 0.f) + float(Wait % 3 - 1) * 14.f, -68.f - float(Wait / 3) * 27.f, TX, TZ); }
		}
	}
	// what a captain is told comes before what he thinks, but nobody stands under a dragon for it
	if (!bAway)
	{
		if (U.Order == EOrder::Follow) { TX = X[Player]; TZ = Z[Player]; Speed = std::hypot(TX - U.X, TZ - U.Z) < 12.f ? 0.f : 4.f; } else if (U.Order == EOrder::Hold || U.Hand.bBrace) Speed = 0.f;
		else if ((U.Order == EOrder::Charge || U.Hand.bCharge) && U.Arm != Bow) { Speed = 3.7f; if (Best >= 0) { TX = Companies[Best].X; TZ = Companies[Best].Z; } }
	}
	Speed *= U.Hand.Haste; if (Speed > 0.f) March(U, TX, TZ, Speed, Dt, bAway ? 18.f : 13.f); else U.Speed = 0.f;
	if (Best >= 0 && (Speed == 0.f || (U.Distance < 90.f && Will.Plan == EPlan::Advance))) U.Yaw += std::clamp(Wrap(std::atan2(Companies[Best].X - U.X, Companies[Best].Z - U.Z) - U.Yaw), -.5f * Dt, .5f * Dt);
}
void FBattle::Batter(float AtX, float AtZ, float Radius, float Work)
{
	for (int P = 0; P < Town::Portals; ++P)
	{
		const Town::FPortal& G = Town::Portal[P]; if (Portal[P] <= 0.f || OpenNow >> P & 1u) continue;
		float Right, Ahead, FX, FZ; Measure(G, AtX, AtZ, Right, Ahead); if (std::fabs(Right) > G.Half + Radius || std::fabs(Ahead) > 3.f + Radius) continue; Beside(G, 0.f, -3.f, FX, FZ);
		Portal[P] -= Work / G.Work; if (Time - Struck0 > .5f) { Struck0 = Time; Emit(EEvent::GateStruck, G.X, HeightAt(FX, FZ) + 2.f, G.Z, Attacker, P); }
		if (Portal[P] > 0.f) continue;
		Portal[P] = 0.f; OpenNow |= 1u << P; Emit(EEvent::GateFalls, G.X, HeightAt(FX, FZ), G.Z, Attacker, P);
		for (FCompany& U : Companies) if (U.Side == Holder && std::hypot(U.X - G.X, U.Z - G.Z) < 70.f) U.Morale -= .08f / Armies[Holder].Grit;
	}
}
// The course of the siege: which line is lost, when the gates are shut, and the men hewing at them.
void FBattle::Siege(float Dt)
{
	auto Close = [&](int P, float Range, float Room) { if (OpenNow >> P & 1u && Portal[P] > 0.f) { const Town::FPortal& G = Town::Portal[P]; int In = 0, Clear = 0, Foes = 0; float FX, FZ; Beside(G, 0.f, -8.f, FX, FZ); Near(FX, FZ, Range, [&](int K, float) { if (Side[K] == Attacker) ++In; }); Near(G.X, G.Z, Room, [&](int, float) { ++Clear; }); Near(G.X, G.Z, 11.f, [&](int K, float) { Foes += Side[K] == Attacker; }); if (In > 10 && (Clear < 14 || Foes > 3)) { OpenNow &= ~(1u << P); if (P == Town::MainGate) bGateShut = true; Emit(EEvent::GateShut, G.X, HeightAt(G.X, G.Z), G.Z, Holder, P); } } };
	if (Front >= AtDitch) Close(Town::MainGate, 21.f, 3.4f);
	if (Front >= InMarket) Close(Town::CastleGate, 24.f, 3.f);
	if (Front == AtWalls && OpenNow >> Town::MainGate & 1u && Portal[Town::MainGate] > 0.f)
	{      // they came on so close behind the retreat that nobody could shut it, and now they hold the yard behind it: the gate is lost
		const Town::FPortal& G = Town::Portal[Town::MainGate]; int In = 0; Near(G.X, G.Z + 14.f, 13.f, [&](int K, float) { In += Side[K] == Attacker && Z[K] > G.Z + 2.f; });
		if (In > 60) { Portal[Town::MainGate] = 0.f; Emit(EEvent::GateFalls, G.X, HeightAt(G.X, G.Z - 3.f), G.Z, Attacker, Town::MainGate); }
	}
	int Held[5] = {}; for (const FCompany& U : Companies) if (U.Side == Holder && U.State < EState::Rout && !U.bFalling) Held[std::min(U.Line, 4)] += U.Counted;
	const int Was = Front;
	if (Front == InField && ((Points[1].Owner == Attacker && Held[InField] < Mustered[InField] * .6f) || Held[InField] < Mustered[InField] * .2f)) Front = AtDitch;
	else if (Front == AtDitch && ((Points[2].Owner == Attacker && Held[AtDitch] < Mustered[AtDitch] * .6f) || Held[AtDitch] < 160)) Front = AtWalls;
	else if (Front == AtWalls && (Portal[Town::MainGate] <= 0.f || Portal[Town::WestWall] <= 0.f || Portal[Town::EastWall] <= 0.f || Portal[Town::SideGate] <= 0.f)) Front = InMarket;
	else if (Front == InMarket && Points[3].Owner == Attacker) Front = InCastle;
	if (Front != Was) { Emit(EEvent::LineFalls, 0, 0, 0, Holder, Front); for (FCompany& U : Companies) if (U.Side == Attacker) U.Morale = std::min(1.f, U.Morale + .15f); }
	// Whatever has gone before, the men in the castle make their stand, and the besiegers have the prize in sight.
	if (Front == InCastle && Was != InCastle)
	{
		Drained[Holder] -= std::max(0.f, 45.f - Resolve[Holder]); Drained[Attacker] -= std::max(0.f, 30.f - Resolve[Attacker]);
		for (FCompany& U : Companies) if (U.Side == Holder && U.State < EState::Rout && Town::InBailey(U.X, U.Z)) U.Morale = std::max(U.Morale, .85f);
	}
	// Whoever stands nearest takes the next place at each wall, so that gaps are filled.
	if (Front == AtWalls || Front == InMarket) for (int P = 0; P < Town::Portals; ++P)
	{
		std::vector<std::pair<float, int>> Line; for (int I = 0; I < int(Companies.size()); ++I) { const FCompany& U = Companies[I]; if (U.Side == Attacker && U.State < EState::Rout && U.Line / 100 == P + 1) Line.push_back({std::hypot(U.X - Town::Portal[P].X, U.Z - Town::Portal[P].Z) - (U.Line % 100 < 6 ? 15.f : 0.f), I}); }
		std::sort(Line.begin(), Line.end()); for (int N = 0; N < int(Line.size()); ++N) Companies[Line[N].second].Line = 100 * (P + 1) + N; Sent[P] = int(Line.size());
	}
	for (int P = 0; P < Town::Portals; ++P)
	{
		if (Portal[P] <= 0.f || OpenNow >> P & 1u) continue;
		const Town::FPortal& G = Town::Portal[P]; int Hands = 0; float FX, FZ; Beside(G, 0.f, -3.f, FX, FZ); auto Outside = [&](int K) { float Right, Ahead; Measure(G, X[K], Z[K], Right, Ahead); return Ahead < 0.f; };
		Near(FX, FZ, G.Half + 3.f, [&](int K, float) { if (Side[K] == Attacker && K != Player && Arm[K] != Bow && Act[K] == EAct::Ready && Outside(K) && (Target[K] < 0 || !Outside(Target[K]))) ++Hands; });
		if (Hands) Batter(FX, FZ, 1.f, std::min(Hands, 46) * Dt);
	}
}
int FBattle::GiveOrder(EOrder Order, int ForSide, float AtX, float AtZ, float Radius, float Seconds)
{
	if(Story) Story->TellOrder(Order,AtX,AtZ);
    int N = 0; for (FCompany& U : Companies) if (U.Side == ForSide && U.State < EState::Rout && std::hypot(U.X - AtX, U.Z - AtZ) < Radius) { U.Order = Order; U.OrderUntil = Time + Seconds; if (Order == EOrder::Charge) U.Morale = std::min(1.f, U.Morale + 0.12f); ++N; }
	return N;
}
void FBattle::PlacePlayer(float AtX, float AtZ, int OnSide) { X[Player] = AtX; Z[Player] = AtZ; Y[Player] = HeightAt(AtX, AtZ); Side[Player] = uint8_t(OnSide); Out[Player] = 0; Dead[Player] = 0; }
bool FBattle::Climbing(int I) const { return Story ? Story->Climbing(I) : Storm.State[size_t(I)] == FStorm::Climbing; }
bool FBattle::OnRungs(int I, FRungs& At) const
{
	if (!Climbing(I) || Out[I]) return false;
	if (Story) { const FAccess& F = Story->Feet[size_t(I)]; At = {Story->Ladders[size_t(F.File)].X, 11.f, 628.f, LadderLong, F.Rung}; return true; }
	for (const FStorm::FMount& C : Storm.Climbs) if (C.Man == I) return Storm.Hold(C.File, C.Rung, At);
	return false;
}
bool FBattle::Holding(int I) const
{
	int File = 0; float AtX = 0, AtZ = 0; if (Story) return Story->Holding(I, File);
	return Storm.State[size_t(I)] == FStorm::Bearing && Storm.Beside(I, File, AtX, AtZ) && std::hypot(X[I] - AtX, Z[I] - AtZ) < .7f;
}
FVec FBattle::Stands(int I) const { return Story ? Story->Stands(I) : FVec{X[I], Y[I], Z[I]}; }
bool FBattle::PoseClimber(int I, float* M, float Tall) const
{
	if (Aloft(I)) { for (const FCarried& C : Airborne) if (C.Man == I) { FDangle::Pose(M, Time + Seed[I] * 40.f, C.Facing, C.Turned, std::min(1.f, C.Kept * 4.f), !C.bHeld); return true; } return false; }
	FRungs R; if (!OnRungs(I, R)) return false;
	FClimb::Pose(M, std::clamp(R.Rung, 0.f, 1.f), Tall, R.Long); return true;
}
bool FBattle::PoseBearer(int I, float* M, float Tall) const
{
	if (Story) return Story->PoseBearer(I, M, Tall);
	int File = 0; float AtX = 0, AtZ = 0; if (!Holding(I) || !Storm.Beside(I, File, AtX, AtZ)) return false;
	Storm.Ladders[size_t(File)].Hands(M, Storm.Base(File), Storm.Tilt(File), {X[I], Y[I], Z[I]}, Yaw[I], Tall); return true;
}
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
		if (Target[I] == K) Score -= 0.5f;
		// Whoever the player looks in the eye takes it up with him.
		if (K == Player && D < 16.f) { const float L = std::max(.1f, std::sqrt(D)); if (((X[I] - X[K]) * std::sin(Yaw[K]) + (Z[I] - Z[K]) * std::cos(Yaw[K])) > .9f * L) Score -= 1.2f; }
		if (Score < Least && !(Story && !Story->CanHit(I, K))) { Least = Score; Best = K; }
	});
	return Best;
}
// He sees what is in front of him, hears someone running up behind him, and knows who has just struck or shot him. Walls hide everything.
bool FBattle::Notices(int I, float& Far) const
{
	const float A = X[Player] - X[I], B = Z[Player] - Z[I], D = A * A + B * B; Far = std::sqrt(D);
	if (D > 484.f || Out[Player] || Dead[Player] > 0.f || Side[Player] == Side[I] || std::fabs(Y[Player] - Y[I]) > 3.f + .3f * Far) return false;
	const float Loud = 1.5f + 1.1f * std::hypot(VX[Player], VZ[Player]); const bool bHurt = Time - Taken[I].Time < 3.f;
	if (!bHurt && Far > Loud && A * std::sin(Yaw[I]) + B * std::cos(Yaw[I]) < .2f * Far) return false;
	float Enter; return !(Town::Near(X[I], Z[I]) && Town::Blocks(X[I], Y[I] + 1.5f, Z[I], A, Y[Player] - Y[I], B, OpenNow, Enter));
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
	const float A = X[Foe] - X[I], B = Z[Foe] - Z[I], L = std::max(0.01f, std::hypot(A, B)), Grit = Companies[Company[I]].Grit; const bool bTired = Breath[I] < 0.3f; const int T = Arm[I];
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
	const float Skill = (0.47f + 0.07f * (Companies[Company[Foe]].Grit - Grit)) * (Breath[Foe] < 0.3f ? 0.6f : 1.f), R = Rand.Next(); const float Seconds = 1.f / ActRate[I];
	if (R < Skill) { Target[Foe]=I; Begin(Foe, EAct::Parry, Seconds, ParryFor(Move[I], Rand.Next())); TurnRate[Foe]=0.f; Breath[Foe] = std::max(0.f, Breath[Foe] - 0.05f); }
	else if (R < Skill + 0.15f) { Begin(Foe, EAct::Dodge, 0.6f); const float Way = Rand.Next() < 0.5f ? -0.7f : 0.7f; VX[Foe] += (A - B * Way) / L * 2.6f; VZ[Foe] += (B + A * Way) / L * 2.6f; Breath[Foe] = std::max(0.f, Breath[Foe] - 0.08f); }
}
float FBattle::Obstruction(int I,int Foe,float L,float DX,float DZ) const
{
    if(Story && !Story->CanHit(I,Foe)) return 1.f;
	float Enter;
	if (Town::Near(X[I],Z[I]) && Town::Blocks(X[I],Y[I]+1.2f,Z[I],X[Foe]-X[I],Y[Foe]-Y[I],Z[Foe]-Z[I],OpenNow,Enter))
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
	const float Facing = -(std::sin(Yaw[O]) * DirX + std::cos(Yaw[O]) * DirZ);
	const bool Set = Facing > .5f && Breath[O] > .25f && Poise[O] > .5f;
	const float Give = Set ? (Arm[O] == Spear ? .72f : Arm[O] == Blade ? .86f : 1.1f) : 1.22f;
	Mark(O, DirX, .1f, DirZ, 1.2f, .5f * Into * Give, I, Set && Guards(O) == EMet::Shield ? EMet::Shield : EMet::Armour);
	Throw(O, DirX, DirZ, Into * .72f * Give, .25f * Into * Give);
	VX[I] *= .35f; VZ[I] *= .35f;
	if (Rand.Next() >= (Set && Arm[O] == Spear ? .45f : .27f)) return;
	Mark(I, -DirX, .1f, -DirZ, 1.2f, .6f, O, EMet::Armour);
	Throw(I, -DirX, -DirZ, .8f, .3f);
}
// Friends leave the player room to fight in, most of all ahead of him, where their weapons would cross his view. When he walks
// or runs they see him coming and step out of his way to whichever side is nearer, sooner the faster he comes.
bool FBattle::MakeRoom(int I,float& DX,float& DZ) const
{
	if (I==Player || Out[Player] || Dead[Player]>0.f || Side[Player]!=Side[I] || Act[I]!=EAct::Ready || std::abs(Y[I]-Y[Player])>1.8f) return false;
	const float A=X[I]-X[Player], B=Z[I]-Z[Player], D=A*A+B*B;
	if (D>81.f || D<1.e-4f) return false;
	const float L=std::sqrt(D), Sine=std::sin(Yaw[Player]), Cosine=std::cos(Yaw[Player]), Before=(A*Sine+B*Cosine)/L;
	bool Moved=false;
	const float Room=1.25f+(1.15f+.5f*Ready[Player])*Smooth(-.1f,.75f,Before), Short=Room-L;
	if (Short>0.f)
	{
		// Aside rather than straight on, or he would be pushed into the enemy.
		const float Hand=A*Cosine-B*Sine>=0.f ? 1.f : -1.f, Turn=.8f*std::max(0.f,Before), Push=2.6f*std::min(1.f,Short);
		DX+=(A/L*(1.f-Turn)+Hand*Cosine*Turn)*Push; DZ+=(B/L*(1.f-Turn)-Hand*Sine*Turn)*Push;
		Moved=true;
	}
	const float Fast=std::hypot(VX[Player],VZ[Player]);
	if (Fast<.7f) return Moved;
	const float WayX=VX[Player]/Fast, WayZ=VZ[Player]/Fast, Along=A*WayX+B*WayZ, Off=A*WayZ-B*WayX;
	const float See=1.8f+1.05f*Fast, Lane=1.05f;
	if (Along<-.2f || Along>See || std::abs(Off)>Lane) return Moved;
	// A man right in the middle keeps to the side he prefers.
	const float To=std::abs(Off)<.06f ? (Seed[I]<.5f ? -1.f : 1.f) : Off>0.f ? 1.f : -1.f;
	const float Left=std::max(.12f,(Along-.5f)/Fast), Step=std::clamp((Lane-std::abs(Off))/Left,.6f,4.6f)*(1.f-.3f*std::clamp(Along/See,0.f,1.f));
	// Out of his way first; whatever he was about can wait a moment.
	const float Own=DX*WayX+DZ*WayZ, Against=std::min(0.f,Own);
	DX+=WayZ*To*Step-WayX*Against; DZ+=-WayX*To*Step-WayZ*Against;
	return true;
}
void FBattle::Think(int I, float Dt)
{
	const FCompany& U = Companies[Company[I]]; const float PX = X[I], PZ = Z[I]; const int S = Side[I]; const EArm T = EArm(Arm[I]); float DX = 0, DZ = 0;
	const float Wade = Tide - Y[I], Slow = Wade > 0.35f ? std::max(0.35f, 1.f - Wade * 0.55f) : 1.f; if ((Wade > 1.55f && Hurt(I, 0.48f * Dt)) || (Wade > 0.5f && Act[I] == EAct::Down && Hurt(I, 0.12f * Dt))) return;
	Cooldown[I] -= Dt; Poise[I] = std::min(1.f, Poise[I] + Dt * 0.22f); Breath[I] = std::min(1.f, Breath[I] + Dt * 0.055f);
	if (Act[I] == EAct::Down || Act[I] == EAct::Rise || Act[I] == EAct::Stagger) { WantX[I] = WantZ[I] = TurnRate[I] = 0; return; }
	if (U.State == EState::Rout)
	{
		// The attackers run past their camp, the second force back over the ford. Broken defenders leave by the south gate, or along the wall when they are shut out.
		Target[I] = -1; Ready[I] = 0; const float Away = PX + (Seed[I] - .5f) * 120.f < 0.f ? -1.f : 1.f; float ToX = 0.f, ToZ = 0.f; bool bGone = false;
		if (S == Attacker && U.bWest && PX < -200.f) { ToX = WestX + (Seed[I] - .5f) * 60.f; ToZ = WestZ - 40.f; bGone = PX < -590.f; }
		else if (S == Attacker) { ToX = Story ? PX + (Seed[I] - .5f) * 60.f : std::clamp(PX, -40.f, 220.f) + (Seed[I] - .5f) * 60.f; ToZ = Story ? 280.f : 205.f; bGone = PZ < (Story ? 298.f : 238.f); }
		else if (Town::Within(PX, PZ)) { ToX = 18.f; ToZ = 1002.f; bGone = PZ > 984.f && std::fabs(PX - 18.f) < 26.f; }
		else { ToX = Away > 0.f ? 345.f : -300.f; ToZ = (Away > 0.f ? 700.f : 660.f) + (Seed[I] - .5f) * 80.f; bGone = Story ? std::fabs(PX) > 205.f : PX > 320.f || PX < -275.f; }
		if (bGone) { Out[I] = 1; return; }
		if (!Path(PX, PZ, ToX, ToZ, DX, DZ)) { DX = 0.f; DZ = S == Attacker ? -1.f : 1.f; }
		DX *= 4.1f; DZ *= 4.1f;
	}
	else
	{
		int Foe = Target[I]; const bool bOver = !Story && Storm.State[I] == FStorm::Within, bCalled = !Story && Storm.Over > 5 && (Storm.Answer[0] == Company[I] || Storm.Answer[1] == Company[I]), bEngaged = bOver || (!U.bFalling && (bCalled || U.State == EState::Melee || U.Distance < 45.f));
		if (Foe >= 0) { const float A = X[Foe] - PX, B = Z[Foe] - PZ; if (Dead[Foe] > 0.f || Out[Foe] || A * A + B * B > 60.f || U.bFalling) Foe = -1; }
		if (U.Plan == EPlan::Scatter && Pressed[I] == 0) Foe = -1;      // run now, fight later
		else if (Act[I] == EAct::Ready && !U.bFalling && (Foe < 0 ? (bEngaged && (Frame / Slices + I / 3) % 2) || ((Frame + I) & 15) < Slices : (Frame + I * 7) % 40 < Slices)) Foe = PickFoe(I, bEngaged ? 5.5f : 3.f);
		// The player may walk past men who are looking the other way. Those who see him turn to him, and the nearest few go for him.
		float Far = 99.f; const bool bSees = !bEngaged && !U.bFalling && !Out[Player] && Side[Player] != S && Notices(I, Far);
		if (Foe == Player && !bEngaged && !bSees) Foe = -1;
		else if (bSees && Foe < 0 && Act[I] == EAct::Ready && Far < 5.f + 4.f * U.Mind.Temper.Bold && Pressed[Player] < 5) Foe = Player;
		// a man who has just been struck turns on whoever did it, unless he already has his hands full
		if (const int By = Taken[I].By; By >= 0 && Time - Taken[I].Time < .9f && Act[I] == EAct::Ready && !U.bFalling && By != Foe && Side[By] != S && Dead[By] <= 0.f && !Out[By])
		{
			const float A = X[By] - PX, B = Z[By] - PZ; if (A * A + B * B < 20.f && (Foe < 0 || std::hypot(X[Foe] - PX, Z[Foe] - PZ) > 2.6f)) Foe = By;
		}
		Target[I] = Foe; Ready[I] += ((bEngaged || (bSees && Far < 14.f) ? 1.f : 0.f) - Ready[I]) * std::min(1.f, Dt * 3.f);
		int File = 0; float AtX = 0, AtZ = 0;
		if (!Story && Foe < 0 && Storm.State[I] == FStorm::Bearing && Storm.Beside(I, File, AtX, AtZ))
		{      // one of the men who carry a ladder keeps his place beside it
			const FLadder& W = Storm.Ladders[size_t(File)]; const float A = AtX - PX, B = AtZ - PZ, Off = std::hypot(A, B); Ready[I] = 0.f;
			if (Off < 1.5f)
			{
				DX = 3.2f * A + W.Drift; DZ = 3.2f * B + W.Pace; const float L = std::hypot(DX, DZ), K = (L > 4.6f ? 4.6f / L : 1.f) * Slow; WantX[I] = DX * K; WantZ[I] = DZ * K; Face(I, 0.f, Dt * 6.f); return;
			}
			if (!Path(PX, PZ, AtX, AtZ, DX, DZ)) DX = DZ = 0.f; DX *= 4.6f; DZ *= 4.6f; Face(I, std::atan2(DX, DZ), Dt * 6.f);
		}
		else if (Foe >= 0)
		{
			const float A = X[Foe] - PX, B = Z[Foe] - PZ, L = std::max(0.01f, std::hypot(A, B)), R = Reach[T]; Face(I, std::atan2(A, B), Dt * 7.f); const int Others = int(Pressed[Foe]) - 1;
			// a man in the front works at the edge of his reach and steps in to strike. One who is spent or badly hurt gives ground, and one with no room waits behind a friend's shoulder, looking for a gap.
			const bool bGive = Breath[I] < 0.22f || (Health[I] < 0.4f && Pressed[I] > 1), bRoom = L < R || Others < (T == Spear ? 3 : 2);
			const float Hold = bGive ? R * 1.8f : !bRoom ? R + (Foe == Player ? 2.1f : 1.2f) : Cooldown[I] > 0.45f ? R * 0.95f : R * (T==Spear ? .86f : .84f), Off = L - Hold; float V = std::clamp(Off * 2.6f, -1.5f, 2.9f);
			if (T == Bow) V = L < 4.f ? -1.6f : 0.f;
			const float Round = T == Bow || std::fabs(Off) > 1.f || Busy(I) ? 0.f : std::sin(Time * (0.35f + 0.4f * Seed[I]) + Seed[I] * 40.f) * (bRoom ? 0.6f : 1.1f); DX = (A * V - B * Round) / L; DZ = (B * V + A * Round) / L;
			if (U.Plan == EPlan::GiveGround) { DX -= A / L * 1.2f; DZ -= B / L * 1.2f; }      // still facing them, step by step
			if (T != Bow && L < R + 1.2f) { DX += A / L * U.Weight; DZ += B / L * U.Weight; }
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
			if (!Flanking && L<R && (std::sin(Yaw[I])*A+std::cos(Yaw[I])*B)>.76f*L && Cooldown[I]<=0.f && Act[I]==EAct::Ready && Swinging[Foe]<(Foe==Player ? 1 : 2))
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
		else if (bOver)
		{      // over the wall, with his friends still outside: down the bank and along to the gate, to let them in
			if (!Path(PX, PZ, (Seed[I] - .5f) * 6.f, 641.f, DX, DZ)) DX = DZ = 0.f; const float L = std::hypot(PX, PZ - 641.f), V = L < 3.f ? 0.f : 3.6f; DX *= V; DZ *= V; Face(I, L < 3.f ? 0.f : std::atan2(DX, DZ), Dt * 5.f);
		}
		else if (!Story && Storm.State[I] == FStorm::Called)
		{
			float X1 = 0, Z1 = 0; Storm.Foot(PX, X1, Z1); DX = X1 - PX; DZ = Z1 - PZ; const float L = std::max(.01f, std::hypot(DX, DZ)), V = std::min(3.2f, L * 2.f); DX *= V / L; DZ *= V / L; Face(I, std::atan2(DX, DZ), Dt * 6.f);
		}
		else if (U.State == EState::Melee && T != Bow && U.Foe >= 0)
		{
			// those with nobody in front of them lap round the end of the enemy's line, and some of the rear hang back
			const FCompany& V = Companies[U.NearId >= 0 ? U.NearId : U.Foe]; const float Right = PlaceRight[I]; const bool bLap = std::fabs(Right) > V.HalfWide * 0.8f && !Town::Within(PX, PZ);
			const float To = bLap ? std::copysign(V.HalfWide + 3.f, Right) : Right * 0.9f, Deep = bLap ? 5.f : (Seed[I] - 0.5f) * 12.f, Pace = bLap ? 3.2f : PlaceAhead[I] < -2.f && Seed[I] < 0.3f ? 1.2f : 2.3f;
			float A = V.X + U.CosYaw * To + U.SinYaw * Deep - PX, B = V.Z - U.SinYaw * To + U.CosYaw * Deep - PZ; const float L = std::max(1.f, std::hypot(A, B)); A /= L; B /= L; float Enter; if (Town::Within(PX, PZ) && Town::Blocks(PX, Y[I] + 1.f, PZ, V.X - PX, 0.f, V.Z - PZ, OpenNow, Enter)) Path(PX, PZ, V.X, V.Z, A, B); DX = A * Pace; DZ = B * Pace; Face(I, std::atan2(A, B), Dt * 5.f);
		}
		else
		{
			float SX, SZ; SlotOf(U, I, SX, SZ); float A = SX - PX, B = SZ - PZ; const float L = std::hypot(A, B); if (L > 5.f && (Story ? Town::Within(PX, PZ) || Town::Within(SX, SZ) : Town::Near(PX, PZ) || L > 14.f))
			{
				// Close to the rank a man walks straight to his place. Otherwise he goes where the company is bound, round the houses and through the gate.
				const float ToX = U.Speed > 0.f ? U.DestX : U.GoalX, ToZ = U.Speed > 0.f ? U.DestZ : U.GoalZ; float WX, WZ, Enter; if ((L > 18.f || Town::Blocks(PX, Y[I] + 1.f, PZ, A, 0.f, B, OpenNow, Enter)) && std::hypot(ToX - PX, ToZ - PZ) > 9.f && Path(PX, PZ, ToX, ToZ, WX, WZ)) { A = WX * L; B = WZ * L; }      // all of a company ask for one way, or there would be more ways to work out than time to do it
			}
			if (L > 0.35f) { const float V = std::min(L * 1.3f, U.Speed + 1.6f); DX = A / L * V; DZ = B / L * V; }
			Face(I, L > 2.5f ? std::atan2(A, B) : bSees && Far < 10.f + 12.f * Seed[I] ? std::atan2(X[Player] - PX, Z[Player] - PZ) : U.Yaw, Dt * 4.f); if (T == Bow && U.Foe >= 0 && U.Distance < 165.f && U.Distance > 13.f && Cooldown[I] <= 0.f && Act[I] == EAct::Ready && Time >= U.Delay) Loose(I, U);
		}
	}
	const float WayX = DX, WayZ = DZ, WayL = std::sqrt(DX*DX + DZ*DZ); int Ahead = 0;      // Ahead: friends standing close in front of him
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
			if (Side[O] == S && WayL > .3f && -(A*WayX + B*WayZ) > .5f * WayL * L) ++Ahead;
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
	MakeRoom(I,DX,DZ);
	// Nobody shoves on into the backs of his friends: the rear of a press waits for room.
	if (Ahead && U.State == EState::Melee && T != Bow) { const float Wait = std::min(1.f, .55f * Ahead); DX -= WayX * Wait; DZ -= WayZ * Wait; }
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
	Cooldown[I] = (6.5f + Rand.Next() * 4.f) / U.Volley;
	Begin(I, EAct::Loose, 1.2f, U.Foe);
}
void FBattle::ReleaseArrow(int I)
{
	const FCompany& V = Companies[Move[I]];
	Tell(EEvent::Loose, I, 1.5f, std::sin(Yaw[I]), std::cos(Yaw[I]), Side[I], EMet::Air, 0.6f); const bool bOver = Y[I] < 15.f && (Story ? (Z[I] > 641.f) != (V.Z > 633.f) : Town::Within(X[I], Z[I]) != Town::Within(V.X, V.Z));      // high enough to clear the battlements
	const float T = std::max(13.f,std::hypot(V.X-X[I],V.Z-Z[I])) / (bOver ? 21.f : 36.f), TX = V.X + (Rand.Next() - 0.5f) * 24.f, TZ = V.Z + (Rand.Next() - 0.5f) * 26.f, H = Y[I] + 1.6f;
	Shoot(X[I], H, Z[I], (TX - X[I]) / T, (HeightAt(TX, TZ) - H) / T + Gravity * T / 2.f, (TZ - Z[I]) / T, Side[I], 0.55f, false);
}
void FBattle::Strike(int I)
{
	const int T = Target[I]; if (T < 0 || Dead[T] > 0.f || Out[T]) { Tell(EEvent::Blow, I, 1.2f, std::sin(Yaw[I]), std::cos(Yaw[I]), Side[I], EMet::Air, 0.4f); return; } const float A = X[T] - X[I], B = Z[T] - Z[I], L = std::max(0.01f, std::hypot(A, B)), DX = A / L, DZ = B / L, Grit = Companies[Company[I]].Grit; if (L > (Move[I]==7 ? Shove : Reach[Arm[I]]) + .16f || std::sin(Yaw[I])*DX + std::cos(Yaw[I])*DZ < (Arm[I]==Spear ? .88f : .62f) || (T != Player && Act[T] == EAct::Dodge)) { Tell(EEvent::Blow, I, 1.2f, DX, DZ, Side[I], EMet::Air, 0.5f); return; }
	if (Obstruction(I,T,L,DX,DZ)!=0.f)
	{
		Tell(EEvent::Blow,I,1.2f,DX,DZ,Side[I],EMet::Air,.4f);
		return;
	}
	const EMet Guard = Guards(T);
	// Where each attack meets him and which way it is travelling then, measured from the clips: across to the striker's left, up, and height above the feet.
	struct FPath { float Across, Up, High; };
	static constexpr FPath Paths[] = {{.3f, -.7f, 1.32f}, {.9f, -.15f, 1.34f}, {0, 0, 1.36f}, {0, -.9f, .2f}, {.35f, .6f, 1.25f}, {-.8f, -.55f, 1.48f}, {0, 0, 1.07f}, {0, .1f, 1.25f}, {.1f, -.9f, 1.52f}, {.9f, -.05f, .84f}};
	FPath Path = Paths[std::min<int>(9, Move[I])];
	// Keep the crowd's single strike event. Only the three calibrated attacks
	// in the player's immediate vicinity need to test the weapon path.
	if (Move[I]<3 && Arm[I]!=Bow && !Out[Player] &&
		(T==Player || (std::abs(X[I]-X[Player])<10.f && std::abs(Z[I]-Z[Player])<10.f)))
	{
		FWeaponSweep Sweep;
		Sweep.Move=Move[I]+(Arm[I]==Spear ? 3 : 0);
		Sweep.Advance(0.f,1.f);
		FWeaponSweep::FImpact Hit;
		const float S=std::sin(Yaw[I]), C=std::cos(Yaw[I]);
		if (!Sweep.Contact({A*C-B*S,Y[T]-Y[I],A*S+B*C},Side[I],Act[T]==EAct::Down,Hit))
		{
			Tell(EEvent::Blow,I,1.2f,DX,DZ,Side[I],EMet::Air,.5f);
			return;
		}
		Path={Hit.Across,Hit.Up,Hit.High};
	}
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
		const EMet Surface=R==EBlow::Landed ? EMet::Flesh : Guard;
		Met(Surface,Power*(R==EBlow::Turned ? 6.f : 12.f));
		Tell(EEvent::Blow,T,Path.High,PathX*PathL,PathZ*PathL,Side[I],Surface,R==EBlow::Turned ? 1.f : .6f);
		Struck[I]=R==EBlow::Landed ? 3 : 2;
		if (R==EBlow::Blocked) { VX[I]-=.64f*DX; VZ[I]-=.64f*DZ; }
		if (R==EBlow::Turned)
		{
			Mark(I,-DX,.2f,-DZ,Path.High,1.25f,T,EMet::Weapon);
			Throw(I,-DX,-DZ,2.6f,.75f);
		}
		else if (R==EBlow::Blocked) Cooldown[I]+=.3f;
		return;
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
	// Both arms behind a blow make up for the shield he does not have.
	const float Force=std::clamp((1.48f+.26f*Closing+.52f*Rand.Next())*Mass*(Bare(I) ? 1.12f : 1.f),1.f,2.55f);
	Met(EMet::Armour,.62f*Force);
	if (Shoving && !bDown)
	{
		// A shield does not cut, nor does a shaft held across. It moves him, and sometimes puts him on his back.
		Throw(T,DX,DZ,Force*1.15f,.42f+High);
		VX[I]-=DX*Force*.12f; VZ[I]-=DZ*Force*.12f;
		Tell(EEvent::Blow, T, Path.High, DX, DZ, Side[I], Bare(I) ? EMet::Armour : EMet::Shield, .75f);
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
	Dt = std::clamp(Dt, 0.f, 0.05f); if (Dt <= 0.f) return; Time += Dt; ++Frame;  BuildGrid(); Ways.Step();
	if (Story) Story->Step(Dt); else Storm.Step(*this, Dt);
	for (int U = Frame % 15; U < int(Companies.size()); U += 15) Command(U, Dt * 15.f);
	if (Frame % 15 == 0)
	{
		Census();
		if (Deeds.Hero >= 0) { Deeds.Kill(PlayerKills - KillsSeen); KillsSeen = PlayerKills; Deeds.Update(Dt * 15.f, HeroX, HeroZ, HeroWounds, bHeroUp); Drained[1 - Deeds.Side] += Deeds.Pressure() * Dt * 15.f; }
		if (!Story) Siege(Dt * 15.f);
		Look(); if (!Story) ScorePoints(Dt * 15.f);
	}
	if (Frame % Slices == 0)
	{
		std::fill(Pressed.begin(), Pressed.end(), uint8_t(0)); std::fill(Swinging.begin(), Swinging.end(), uint8_t(0));
		for (int I = 0; I < Count; ++I) { const int T = Target[I]; if (T < 0 || Dead[I] > 0.f || Out[I]) continue; if (Pressed[T] < 255) ++Pressed[T]; if (Act[I] == EAct::Swing && !Struck[I] && Swinging[T] < 255) ++Swinging[T]; }
	}
	// Remember only poses that survived a complete step. An incoming hit
	// can cancel a selected attack before the player ever sees it.
	for (int I=0; I<Count; ++I)
		if (Act[I]==EAct::Swing && Move[I]!=3) LastSwing[I]=Move[I];
	for (int I = Frame % Slices; I < Count; I += Slices) if (Dead[I] == 0.f && !Out[I] && !Lifted[size_t(I)] && !(Story ? Story->Cohort[I] >= 0 : Storm.State[I] == FStorm::Climbing)) Think(I, Dt * Slices);
	// a man on his feet can choose where he goes; one who has been knocked off balance slides on until friction stops him
	const float Firm = 1.f - std::exp(-Dt * 7.f), Loosely = 1.f - std::exp(-Dt * 3.2f);
	const float Response = 1.f - std::exp(-Dt * 12.f);
	Plunge(Dt);
	for (int I = 0; I < Count; ++I)
	{
		if (Out[I] || Lifted[size_t(I)]) continue;
		if (Dead[I] > 0.f && Alight[I] > 0.f)
		{
			// Blind with fire he runs on, reeling from side to side, until his legs go.
			Alight[I] = std::max(0.f, Alight[I] - Dt);
			const float Speed = std::hypot(VX[I], VZ[I]), Way = std::atan2(VX[I], VZ[I]) + 3.4f * std::sin(Time * 5.f + Seed[I] * 50.f) * Dt, PX = X[I], PZ = Z[I];
			VX[I] = std::sin(Way) * Speed; VZ[I] = std::cos(Way) * Speed; Yaw[I] += std::clamp(Wrap(Way - Yaw[I]), -8.f * Dt, 8.f * Dt);
			MoveOnGround(X[I], Y[I], Z[I], VX[I], VZ[I], Dt, .35f, HalfW - 1.f, FieldZ0 + 1.f, FieldZ1 - 1.f, OpenNow);
			AdvanceGait(Phase[I], Amp[I], std::hypot(X[I] - PX, Z[I] - PZ), Dt, Response, 0.f, Legs[I]);
			continue;
		}
		if (Dead[I] > 0.f) { if (Dead[I] < 1.f) { const float Was = Dead[I]; Dead[I] = std::min(1.f, Dead[I] + Dt * (.88f + .44f * std::fmod(Seed[I] * 53.f, 1.f))); VX[I] -= VX[I] * Loosely; VZ[I] -= VZ[I] * Loosely; X[I] += VX[I] * Dt; Z[I] += VZ[I] * Dt; Ground::Clear(X[I], Z[I], 0.35f); Town::Push(X[I], Z[I], 0.35f, OpenNow); Y[I] = HeightAt(X[I], Z[I]); if (Was < 0.55f && Dead[I] >= 0.55f) Tell(EEvent::Fall, I, 0.1f, std::sin(Yaw[I] + Fall[I]), std::cos(Yaw[I] + Fall[I]), Side[I], EMet::Armour, 1.f, true); } continue; }
		if (!Story && Storm.State[I] == FStorm::Climbing) continue;      // Storm moves him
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
		if (VX[I]*VX[I] + VZ[I]*VZ[I] > .0025f || (Story && Story->Climbing(I)))
		{
			const float PX = X[I], PY = Y[I], PZ = Z[I], WasX = VX[I], WasZ = VZ[I];
			if(Story) Story->Move(I,X[I],Y[I],Z[I],VX[I],VZ[I],Dt);
            else MoveOnGround(X[I], Y[I], Z[I], VX[I], VZ[I], Dt, .35f, HalfW - 1.f, FieldZ0 + 1.f, FieldZ1 - 1.f, OpenNow);
			if (Act[I] == EAct::Down)
			{
				// Thrown against a wall or a pier, he takes it with his body.
				const float A = VX[I] - WasX, B = VZ[I] - WasZ, Slam = std::hypot(A, B);
				if (Slam > 2.4f)
				{
					Mark(I, A / Slam, .1f, B / Slam, 1.1f, .5f * Slam, -1, EMet::Armour);
					const bool bKilled = Hurt(I, .09f * (Slam - 1.4f));
					Tell(EEvent::Blow, I, 1.1f, A / Slam, B / Slam, Side[I], EMet::Armour, .9f, bKilled);
					if (bKilled) continue;
				}
			}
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
		// Against the player the wind-up is drawn out, so that he can see it coming and answer it.
		if (Act[I]==EAct::Swing && Target[I]==Player && Was<.36f) Pace*=.62f;
		ActT[I]+=Dt*ActRate[I]*Pace; if (Act[I] == EAct::Down && Was < 0.3f && ActT[I] >= 0.3f) Tell(EEvent::Fall, I, 0.1f, std::sin(Yaw[I] + Fall[I]), std::cos(Yaw[I] + Fall[I]), Side[I], EMet::Armour, 0.7f);
		if (Act[I]==EAct::Loose && Was<.64f && ActT[I]>=.64f) ReleaseArrow(I);
		if (Act[I] == EAct::Swing && ActT[I] > 0.5f && !Struck[I]) { Struck[I] = 1; Strike(I); if (Act[I] != EAct::Swing) continue; }
		if (ActT[I] >= 1.f) { if (Act[I] == EAct::Down) { Begin(I, EAct::Rise, 1.f + Rand.Next() * 0.3f); Cooldown[I] = 1.4f; } else { Act[I] = EAct::Ready; ActT[I] = 0.f; } }
	}
	MoveArrows(Dt); Smoulder();
}
void FBattle::ScorePoints(float Dt)
{
	for (int I = 0; I < int(Points.size()); ++I)
	{
		FHoldPoint& P = Points[I]; float C[2] = {0, 0}; const bool bCastle = I == 4;
		if (bCastle && !(Portal[Town::CastleGate] <= 0.f || !(OpenNow >> Town::CastleGate & 1u) == 0u)) continue;
		Near(P.X, P.Z, P.R, [&](int K, float) { if (!bCastle || Town::InBailey(X[K], Z[K])) C[Side[K]] += 1.f; });
		const float Sum = C[0] + C[1]; if (Sum > (bCastle ? 10.f : 20.f)) P.Hold = std::clamp(P.Hold + (C[1] - C[0]) / Sum * Dt * 0.09f, -1.f, 1.f);
		P.bFlooded = Tide - P.Y > 0.9f; const int Was = P.Owner; if (P.Hold < -0.5f) P.Owner = 0; else if (P.Hold > 0.5f) P.Owner = 1; if (P.Owner != Was) Emit(EEvent::PointTaken, P.X, P.Y, P.Z, P.Owner, I);
		if (P.Owner == Attacker && I) Drained[Holder] += Dt * 0.016f;
	}
	for (int S = 0; S < 2; ++S) Resolve[S] = std::clamp((float(Fielded[S]) / Initial[S] - Broken[S]) / (1.f - Broken[S]) * 100.f - Drained[S], 0.f, 100.f);
	if (Winner >= 0) return;
	if (Points[4].Owner == Attacker || Resolve[Holder] <= 0.f) Winner = Attacker;
	else if (Resolve[Attacker] <= 0.f || Time > Nightfall) Winner = Holder;
}
}
