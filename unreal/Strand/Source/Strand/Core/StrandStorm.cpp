#include "StrandSim.h"
#include <cmath>

namespace Strand
{
namespace
{
constexpr float Rate = .205f, Spacing = .215f;      // how much of the ladder a man climbs in a second, and what he leaves free before him
constexpr float Places[FStorm::Many] = {-38.f, 38.f, -92.f, 92.f};
constexpr float Carried = 3.9f;
}

void FStorm::Muster(const FBattle& B)
{
	State.assign(size_t(B.Count) + 1, Afoot); Bearer.fill(-1);
	for (int K = 0; K < Many; ++K)
	{
		const size_t N = size_t(K); FLadder& L = Ladders[N]; L = {}; L.X = Places[K]; const float Wall = Town::WallZ(L.X), Top = RawHeight(L.X, Wall) + 8.f; FootZ[N] = Wall - 4.9f;
		for (int T = 0; T < 3; ++T) { FootY[N] = HeightAt(L.X, FootZ[N]); Rise[N] = Top - FootY[N]; FootZ[N] = Wall - 1.45f - Rise[N] * LadderIn / LadderUp; }
	}
	// Companies of the third line carry them, so that they reach the wall behind the men who clear the way.
	std::vector<int> Foot; for (int I = 0; I < int(B.Companies.size()); ++I) if (B.Companies[size_t(I)].Side == Attacker && B.Companies[size_t(I)].Arm != Bow) Foot.push_back(I);
	if (Foot.size() < 10) return;
	const size_t Third = Foot.size() * 2 / 3, Left = Foot.size() - Third; const float Share[Many + 1] = {.36f, .64f, .15f, .85f, .5f};
	for (int K = 0; K <= Many; ++K) Bearer[size_t(K)] = Foot[Third + size_t(float(Left) * Share[K])];
	for (int K = 0; K < Many; ++K) { const FCompany& U = B.Companies[size_t(Bearer[size_t(K)])]; Ladders[size_t(K)].X = U.X; Ladders[size_t(K)].Z = U.Z; }
	const FCompany& U = B.Companies[size_t(Bearer[Ram])]; RamX = U.X; RamZ = U.Z;
}
bool FStorm::Post(const FBattle& B, int Id, float& X, float& Z) const
{
	const int K = Task(Id); if (K < 0 || B.Front < AtWalls || B.Open() & 7u) return false;
	const FCompany& U = B.Companies[size_t(Id)];
	if (K == Ram) { X = 0.f; Z = Town::Portal[Town::MainGate].Z - 9.f - U.Front * U.Open; return true; }
	X = Places[K]; Z = FootZ[size_t(K)] - 1.5f - U.Front * U.Open; return true;
}
void FStorm::Place(int File, float Rung, float& X, float& Y, float& Z) const
{
	const size_t N = size_t(File); const float Up = std::min(1.f, Rung / LadderCrest), On = std::max(0.f, (Rung - LadderCrest) / (1.f - LadderCrest)), Crest = FootZ[N] + Rise[N] * LadderIn / LadderUp, Land = Town::WallZ(Places[File]) + 2.6f;
	X = Places[File]; Z = FootZ[N] + (Crest - FootZ[N]) * Up + (Land - Crest) * On; Y = FootY[N] + Rise[N] * Up; if (On > 0.f) Y += (HeightAt(X, Land) - Y) * On;
}
void FStorm::Foot(float AtX, float& X, float& Z) const
{
	int Best = 0; for (int K = 1; K < Many; ++K) if (std::fabs(Places[K] - AtX) < std::fabs(Places[Best] - AtX)) Best = K;
	X = Places[Best]; Z = FootZ[size_t(Best)];
}
bool FStorm::Hold(int File, float Rung, FRungs& Out) const { Out = {Places[File], FootY[size_t(File)], FootZ[size_t(File)], Long(File), Rung}; return true; }
bool FStorm::Climb(FBattle& B, int I, int File)
{
	FLadder& L = Ladders[size_t(File)]; if (L.Raise < 1.f || State[size_t(I)] == Climbing) return false;
	for (const FClimb& C : Climbs) if (C.File == File && C.Rung < Spacing) return false;
	Climbs.push_back({I, File, 0.f}); State[size_t(I)] = Climbing; ++L.Climbers; if (I != B.Player) { B.Target[I] = -1; B.TurnRate[I] = 0.f; } return true;
}
void FStorm::Drop(FBattle& B, int File)
{
	FLadder& L = Ladders[size_t(File)]; L.Raise = L.Lean = 0.f; L.Recover = 12.f; ++L.Drops; ++Drops; B.Emit(EEvent::GateStruck, Places[File], FootY[size_t(File)] + 1.f, FootZ[size_t(File)], Holder, Town::MainGate);
	const std::vector<FClimb> Falling = Climbs; Climbs.clear();
	for (const FClimb& C : Falling)
	{
		if (C.File != File) { Climbs.push_back(C); continue; }
		State[size_t(C.Man)] = Afoot; float X, Y, Z; Place(File, C.Rung, X, Y, Z); B.X[C.Man] = X; B.Z[C.Man] = std::min(Z, FootZ[size_t(File)] + 2.f); B.Y[C.Man] = HeightAt(B.X[C.Man], B.Z[C.Man]);
		if (!B.Hurt(C.Man, C.Rung * .85f) && C.Man != B.Player) B.Throw(C.Man, 0.f, -1.f, 2.5f, 1.f);
	}
	L.Climbers = 0;
}
// The gear goes where its bearers go. When a company breaks, the nearest one that is still in order takes over.
void FStorm::Carry(FBattle& B, float Dt)
{
	for (int K = 0; K <= Many; ++K)
	{
		int& Id = Bearer[size_t(K)]; if (Id < 0) continue; const float AtX = K == Ram ? RamX : Ladders[size_t(K)].X, AtZ = K == Ram ? RamZ : Ladders[size_t(K)].Z;
		if (const FCompany& U = B.Companies[size_t(Id)]; U.State >= EState::Rout || U.Counted < 24)
		{
			int Best = -1; float Least = 1e9f; for (int V = 0; V < int(B.Companies.size()); ++V) { const FCompany& E = B.Companies[size_t(V)]; if (E.Side != Attacker || E.Arm == Bow || E.State >= EState::Rout || E.Counted < 60 || E.Zone || Task(V) >= 0) continue; const float D = std::hypot(E.X - AtX, E.Z - AtZ) + (E.State == EState::Melee ? 60.f : 0.f); if (D < Least) { Least = D; Best = V; } }
			if (Best < 0) continue; Id = Best;
		}
		const FCompany& U = B.Companies[size_t(Id)]; const bool bWall = B.Front >= AtWalls && !(B.Open() & 7u);
		if (K < Many)
		{
			FLadder& L = Ladders[size_t(K)]; if (L.Raise > 0.f) continue;
			float X = U.X, Z = U.Z - 4.f; if (bWall && std::hypot(U.X - Places[K], U.Z - FootZ[size_t(K)]) < 30.f) { X = Places[K]; Z = FootZ[size_t(K)]; }
			const float A = X - L.X, C = Z - L.Z, D = std::hypot(A, C); if (D > .01f) { const float Go = std::min(D, Carried * Dt * std::min(1.f, .3f + D * .3f)); L.X += A / D * Go; L.Z += C / D * Go; }
		}
		else
		{
			// It is too wide for the arches, so it goes beside the bridge until it is past the last pier.
			float X = std::fabs(U.X) < 14.f && RamZ < 588.f ? std::copysign(14.f, RamX) : U.X, Z = U.Z; const bool bNear = bWall && RamZ > 470.f;
			if (bNear) { X = RamZ < 588.f ? std::copysign(14.f, RamX) : 0.f; Z = RamZ < 588.f ? 590.f : Town::Portal[Town::MainGate].Z - 6.6f; if (std::hypot(U.X - RamX, U.Z - RamZ) > 34.f) Z = RamZ; }
			const float A = X - RamX, C = Z - RamZ, D = std::hypot(A, C), Go = std::min(D, 3.4f * Dt * std::min(1.f, .3f + D * .3f)); if (D > .05f) { RamX += A / D * Go; RamZ += C / D * Go; PierPush(RamX, RamZ, 1.7f); }
			const float Way = D > 2.f ? std::atan2(A, C) : 0.f; RamYaw += std::clamp(std::remainder(Way - RamYaw, 6.2831853f), -.7f * Dt, .7f * Dt);
		}
	}
}
void FStorm::Step(FBattle& B, float Dt)
{
	Carry(B, Dt); const bool bEntry = (B.Open() & 7u) != 0u, bWall = B.Front >= AtWalls && !bEntry;
	// up the rungs, one behind the other
	for (size_t N = 0; N < Climbs.size();)
	{
		FClimb& C = Climbs[N]; const int I = C.Man; FLadder& L = Ladders[size_t(C.File)];
		if (B.Out[I] || B.Dead[I] > 0.f || State[size_t(I)] != Climbing)
		{
			State[size_t(I)] = Afoot; --L.Climbers; if (I != B.Player) { B.Z[I] = std::min(B.Z[I], FootZ[size_t(C.File)] + 1.f); B.Y[I] = HeightAt(B.X[I], B.Z[I]); } Climbs[N] = Climbs.back(); Climbs.pop_back(); continue;
		}
		if (I != B.Player)
		{
			float Next = C.Rung + Dt * Rate; for (const FClimb& O : Climbs) if (O.File == C.File && O.Rung > C.Rung) Next = std::min(Next, std::max(C.Rung, O.Rung - Spacing)); C.Rung = Next;
			Place(C.File, C.Rung, B.X[I], B.Y[I], B.Z[I]); B.Yaw[I] = 0.f; B.VX[I] = B.VZ[I] = B.WantX[I] = B.WantZ[I] = 0.f; B.Act[I] = EAct::Ready; B.Phase[I] = std::fmod(B.Phase[I] + 4.f * Dt, 6.2831853f); B.Amp[I] = .3f;
			if (C.Rung >= 1.f) { State[size_t(I)] = Within; ++L.Over; --L.Climbers; B.VZ[I] = 1.5f; Climbs[N] = Climbs.back(); Climbs.pop_back(); continue; }
		}
		++N;
	}
	if (B.Frame % 5) return;
	for (unsigned char& W : State) if (W == Called) W = Afoot;
	const float Tick = Dt * 5.f; Over = 0; RamCrew = 0; float SumX = 0, SumZ = 0; int Hands = 0;
	if (B.Front >= AtWalls) for (int I = 0; I < B.Count; ++I) if (State[size_t(I)] == Within)
	{
		if (B.Out[I] || B.Dead[I] > 0.f || bEntry) { State[size_t(I)] = Afoot; continue; } 
		++Over; SumX += B.X[I]; SumZ += B.Z[I]; Hands += std::hypot(B.X[I], B.Z[I] - 641.f) < 6.5f;
	}
	Answer = {{-1, -1}};
	if (Over > 5)
	{
		AlarmX = SumX / Over; AlarmZ = SumZ / Over; float Least[2] = {1e9f, 1e9f};
		for (int V = 0; V < int(B.Companies.size()); ++V)
		{
			const FCompany& U = B.Companies[size_t(V)]; if (U.Side != Holder || U.Line != InMarket || U.State >= EState::Rout || U.bFalling || U.Zone != 1) continue; const float D = std::hypot(U.X - AlarmX, U.Z - AlarmZ);
			if (D < Least[0]) { Least[1] = Least[0]; Answer[1] = Answer[0]; Least[0] = D; Answer[0] = V; } else if (D < Least[1]) { Least[1] = D; Answer[1] = V; }
		}
		if (Over < 40) Answer[1] = -1;
	}
	if (!bWall)
	{
		Lift = 0.f; return;
	}
	for (int K = 0; K < Many; ++K)
	{
		FLadder& L = Ladders[size_t(K)]; const float X = Places[K], Foot = FootZ[size_t(K)], Top = Town::WallZ(X) + 3.5f; L.Crew = 0; std::array<int, 6> Turn; Turn.fill(-1); std::array<float, 6> Far; Far.fill(1e9f);      // the men nearest to the foot of it go next
		B.Near(X, Foot, 8.f, [&](int I, float D) { if (I == B.Player || B.Side[I] != Attacker || B.Arm[I] == Bow || State[size_t(I)] != Afoot || B.Z[I] > Foot + 1.5f) return; ++L.Crew; if (B.Act[I] != EAct::Ready) return; int Who = I; for (size_t N = 0; N < Turn.size(); ++N) if (D < Far[N]) { std::swap(D, Far[N]); std::swap(Who, Turn[N]); } });
		L.Recover -= Tick; if (L.Recover > 0.f) continue;
		if (L.Raise < 1.f) { if (std::hypot(L.X - X, L.Z - Foot) < .4f && L.Crew >= 4) { L.X = X; L.Z = Foot; L.Raise = std::min(1.f, L.Raise + .21f * Tick); } continue; }
		// Whoever still holds the wall there sets poles to it.
		int Mine = 0, His = 0; B.Near(X, Top, 3.6f, [&](int I, float) { if (B.Y[I] < HeightAt(X, Top) - 1.5f || (I != B.Player && State[size_t(I)] == Climbing)) return; ++(B.Side[I] == Attacker ? Mine : His); });
		L.Lean = std::clamp(L.Lean + (His > Mine ? .022f * std::min(4, His - Mine) : -.12f) * Tick, 0.f, 1.f); if (L.Lean >= 1.f) { Drop(B, K); continue; }
		for (int I : Turn) if (I >= 0) State[size_t(I)] = Called;
		if (Turn[0] >= 0 && Far[0] < 3.f) Climb(B, Turn[0], K);
	}
	const Town::FPortal& G = Town::Portal[Town::MainGate];
	if (B.Portal[Town::MainGate] <= 0.f) return;
	// The ram strikes as fast as there are hands to swing it.
	if (std::fabs(RamX) < 1.f && RamZ > G.Z - 8.f)
	{
		B.Near(RamX, RamZ - 1.f, 6.f, [&](int I, float) { RamCrew += I != B.Player && B.Side[I] == Attacker && B.Arm[I] != Bow && B.Z[I] < G.Z - 1.f; });
		if (RamCrew >= 6) { Swing += Tick * std::min(1.f, RamCrew / 16.f) / 3.2f; if (Swing >= 1.f) { Swing -= 1.f; B.Emit(EEvent::GateStruck, G.X, HeightAt(G.X, G.Z - 3.f) + 1.4f, G.Z, Attacker, Town::MainGate); B.Batter(G.X, G.Z - 2.f, 1.f, 78.f); } }
	}
	// Men who are over the wall go for the bar of the gate.
	int Guards = 0; if (Hands) B.Near(0.f, 641.f, 6.5f, [&](int I, float) { Guards += B.Side[I] == Holder; });
	Lift = std::clamp(Lift + (Hands >= 6 && Hands > Guards ? .09f : -.05f) * Tick, 0.f, 1.f);
	if (Lift >= 1.f && B.Portal[Town::MainGate] > 0.f) B.Batter(G.X, G.Z - 2.f, 1.f, G.Work * 2.f);
}
bool FStorm::Player(FBattle& B, float Forward, float Facing, float Dt, float& X, float& Y, float& Z)
{
	const int I = B.Player; if (State.empty()) return false;
	if (State[size_t(I)] != Climbing)
	{
		if (B.Side[I] != Attacker || Forward < .1f || std::cos(Facing) < .5f) return false;
		for (int K = 0; K < Many; ++K) if (std::hypot(X - Places[K], Z - FootZ[size_t(K)]) < 1.3f && Climb(B, I, K)) return true;
		return false;
	}
	for (size_t N = 0; N < Climbs.size(); ++N)
	{
		FClimb& C = Climbs[N]; if (C.Man != I) continue; float Next = C.Rung + Forward * .27f * Dt;
		for (const FClimb& O : Climbs) if (O.File == C.File && &O != &C) { if (Forward > 0.f && O.Rung > C.Rung) Next = std::min(Next, std::max(C.Rung, O.Rung - Spacing)); if (Forward < 0.f && O.Rung < C.Rung) Next = std::max(Next, std::min(C.Rung, O.Rung + Spacing)); }
		C.Rung = Next; Place(C.File, std::clamp(Next, 0.f, 1.f), X, Y, Z); if (Next < 1.f && Next > -.01f) return true;
		if (Next <= 0.f) Z -= 1.6f;
		State[size_t(I)] = Afoot; --Ladders[size_t(C.File)].Climbers; Climbs[N] = Climbs.back(); Climbs.pop_back(); return true;
	}
	State[size_t(I)] = Afoot; return false;
}
}
