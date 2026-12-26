#include "StrandStorm.h"
#include "StrandClimb.h"
#include <algorithm>
#include <cmath>

namespace Strand
{
namespace
{
constexpr float Rate = .205f, Spacing = .215f;      // how much of the ladder a man climbs in a second, and what he leaves free before him
constexpr float Places[FStorm::Many] = {-30.f, 30.f, -52.f, 52.f};
static_assert(LadderLong == FClimb::Reach && LadderUp == FClimb::Rise && LadderIn == FClimb::Run, "Men climb the ladder that is drawn");
constexpr float Carried = 3.9f;
// The King's Road, down which the ram comes: x for each z from the camp to the gate.
float RoadX(float Z)
{
	constexpr float Bend[5][2] = {{374.f, 92.f}, {411.f, 58.f}, {484.f, 48.f}, {562.f, 14.f}, {633.f, 0.f}};
	if (Z <= Bend[0][0]) return Bend[0][1];
	for (int I = 1; I < 5; ++I) if (Z < Bend[I][0]) { const float T = (Z - Bend[I - 1][0]) / (Bend[I][0] - Bend[I - 1][0]); return Bend[I - 1][1] + T * (Bend[I][1] - Bend[I - 1][1]); }
	return 0.f;
}
}

float FLadder::Place(int Pair) const
{
    const float Out=.9f+2.f*Pair, Angle=Raise*Pivot;
    if(Angle<.02f) return Out;
    float At=0;
    for(int K=0;K<=Pair;++K)
    {
        const float Along=std::min(.9f+2.f*K,(1.05f+.14f*K-Height())/std::sin(Angle));
        At=std::max(Along*std::cos(Angle),K?At+.74f:.36f);
    }
    return At;
}
void FLadder::Hands(float* M,FVec Base,float Angle,FVec Me,float Yaw,float Size) const
{
    const float Cosine=std::cos(Angle), Sine=std::sin(Angle), Along=std::clamp((Me.Z-Base.Z)/std::max(Cosine,.1f)+.06f,.12f,9.8f);
    for(int Hand:{1,-1})
    {
        // The rail on his side for the near hand. The other hand crosses to it once the ladder is going up.
        const float Side=Me.X>X?Rail:-Rail;
        const bool Near=(Side-(Me.X-X))*Hand>0;
        if(!Near && Raise<=0) { FClimb::Hang(M,Hand); continue; }
        const float Reach=Along+(Near?0:.34f);
        const FVec To=Base+FVec{Side,Reach*Sine,Reach*Cosine}-Me;
        const FVec Grip=FVec{To.X*std::cos(Yaw)-To.Z*std::sin(Yaw),To.Y,To.X*std::sin(Yaw)+To.Z*std::cos(Yaw)}*(1/Size);
        FClimb::Bear(M,Hand,Grip,Near?1:std::min(1.f,Raise*6));
    }
}
FVec FStorm::Base(int File) const
{
	const size_t N = size_t(File); const FLadder& L = Ladders[N]; return {L.X, HeightAt(L.X, L.Z) + (1.f - L.Raise) * (.15f + .75f * Held[N]), L.Z};
}
float FStorm::Tilt(int File) const
{
	const FLadder& L = Ladders[size_t(File)]; const float Far = std::max(1.f, std::min(L.Z + 9.f, L.Z < FootZ[size_t(File)] + 1.f ? Town::WallZ(L.X) - 2.f : 1e9f) - L.Z);
	return L.Raise * FLadder::Pivot + (1.f - L.Raise) * std::atan2(HeightAt(L.X, L.Z + Far) - HeightAt(L.X, L.Z), Far) - .16f * L.Lean * L.Raise;
}
bool FStorm::Beside(int I, int& File, float& X, float& Z) const
{
	for (File = 0; File < Many; ++File) { const FLadder& L = Ladders[size_t(File)]; if (const int Seat = L.Post(I); Seat >= 0) { X = L.X + (Seat & 1 ? FLadder::Beside : -FLadder::Beside); Z = L.Z + L.Place(Seat / 2); return true; } }
	return false;
}
// The nearest men of the company take hold of it, five pairs to carry it and fewer as it goes up. Whoever is attacked lets go.
void FStorm::Bear(FBattle& B)
{
	for (int K = 0; K < Many; ++K)
	{
		FLadder& L = Ladders[size_t(K)]; const int Id = Bearer[size_t(K)], Room = Id < 0 || B.Front >= InMarket ? 0 : 2 * L.Pairs(); int Hands = 0;
		auto Fit = [&](int I) { return !B.Out[I] && B.Dead[I] <= 0.f && !B.Aloft(I) && B.Company[I] == Id && B.Act[I] == EAct::Ready && B.Target[I] < 0; };
		for (int S = 0; S < int(L.Bearers.size()); ++S)
		{
			int& Man = L.Bearers[size_t(S)]; const float X = L.X + (S & 1 ? FLadder::Beside : -FLadder::Beside), Z = L.Z + L.Place(S / 2); float Best = 250.f;
			if (Man >= 0 && (S >= Room || State[size_t(Man)] != Bearing || !Fit(Man) || std::hypot(B.X[Man] - X, B.Z[Man] - Z) > 260.f)) { if (State[size_t(Man)] == Bearing) State[size_t(Man)] = Afoot; Man = -1; }
			if (Man < 0 && S < Room)
			{
				const FCompany& U = B.Companies[size_t(Id)];
				for (int I = U.First; I < U.First + U.Men; ++I) if (Fit(I) && State[size_t(I)] == Afoot) if (const float D = std::hypot(B.X[I] - X, B.Z[I] - Z); D < Best) { Best = D; Man = I; }
				if (Man >= 0) State[size_t(Man)] = Bearing;
			}
			Hands += Man >= 0 && std::hypot(B.X[Man] - X, B.Z[Man] - Z) < 1.2f;
		}
		// Men who are kept from it by a corner or a crowd for too long squeeze through, or it would never arrive.
		const bool bEnough = Room > 0 && Hands * 5 >= Room * 2; Stuck[size_t(K)] = bEnough || Room == 0 ? 0 : Stuck[size_t(K)] + 1; Lifted[size_t(K)] = bEnough || Stuck[size_t(K)] > 30;
	}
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
	std::vector<int> Foot; for (int I = 0; I < int(B.Companies.size()); ++I) if (B.Companies[size_t(I)].Side == Attacker && B.Companies[size_t(I)].Arm != Bow && !B.Companies[size_t(I)].bWest) Foot.push_back(I);
	if (Foot.size() < 10) return;
	const size_t Third = Foot.size() * 2 / 3, Left = Foot.size() - Third; const float Share[Many + 1] = {.36f, .64f, .15f, .85f, .5f};
	for (int K = 0; K <= Many; ++K) Bearer[size_t(K)] = Foot[Third + size_t(float(Left) * Share[K])];
	for (int K = 0; K < Many; ++K) { const FCompany& U = B.Companies[size_t(Bearer[size_t(K)])]; Ladders[size_t(K)].X = U.X; Ladders[size_t(K)].Z = U.Z; }
	const FCompany& U = B.Companies[size_t(Bearer[Ram])]; RamZ = U.Z; RamX = RoadX(RamZ);
}
bool FStorm::Post(const FBattle& B, int Id, float& X, float& Z) const
{
	const int K = Task(Id); if (K < 0 || B.Front < AtWalls || B.Open() & Town::Entries) return false;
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
	for (const FMount& C : Climbs) if (C.File == File && C.Rung < Spacing) return false;
	Climbs.push_back({I, File, 0.f}); State[size_t(I)] = Climbing; ++L.Climbers; if (I != B.Player) { B.Target[I] = -1; B.TurnRate[I] = 0.f; } return true;
}
void FStorm::Drop(FBattle& B, int File)
{
	FLadder& L = Ladders[size_t(File)]; L.Raise = L.Lean = 0.f; L.Recover = 12.f; ++L.Drops; ++Drops; B.Emit(EEvent::GateStruck, Places[File], FootY[size_t(File)] + 1.f, FootZ[size_t(File)], Holder, Town::MainGate);
	const std::vector<FMount> Falling = Climbs; Climbs.clear();
	for (const FMount& C : Falling)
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
			int Best = -1; float Least = 1e9f; for (int V = 0; V < int(B.Companies.size()); ++V) { const FCompany& E = B.Companies[size_t(V)]; if (E.Side != Attacker || E.Arm == Bow || E.State >= EState::Rout || E.Counted < 60 || E.Zone || E.bWest || Task(V) >= 0) continue; const float D = std::hypot(E.X - AtX, E.Z - AtZ) + (E.State == EState::Melee ? 60.f : 0.f); if (D < Least) { Least = D; Best = V; } }
			if (Best < 0) continue; Id = Best;
		}
		const FCompany& U = B.Companies[size_t(Id)]; const bool bWall = B.Front >= AtWalls && !(B.Open() & Town::Entries);
		if (K < Many)
		{
			FLadder& L = Ladders[size_t(K)]; L.Pace = L.Drift = 0.f; Held[size_t(K)] = std::clamp(Held[size_t(K)] + (Lifted[size_t(K)] ? 2.4f : -2.4f) * Dt, 0.f, 1.f);
			if (L.Raise > 0.f && L.Raise < 1.f && bWall && L.Recover <= 0.f && Held[size_t(K)] >= 1.f)
			{      // up it goes, and its foot comes in as it rises
				const float Was = L.Z; L.Raise = std::min(1.f, L.Raise + .21f * Dt); L.Z = L.Limit(Town::WallZ(Places[K]) - .8f, FootZ[size_t(K)], FLadder::Tall + Extra(K)); if (L.Raise >= 1.f) L.Z = FootZ[size_t(K)]; L.Pace = (L.Z - Was) / Dt;
			}
			if (L.Raise > 0.f || Held[size_t(K)] < 1.f) continue;
			float X = U.X, Z = U.Z - 4.f; if (bWall && std::hypot(U.X - Places[K], U.Z - FootZ[size_t(K)]) < 55.f) { X = Places[K]; Z = L.Limit(Town::WallZ(X) - .8f, FootZ[size_t(K)], FLadder::Tall + Extra(K)); }
			const float A = X - L.X, C = Z - L.Z, D = std::hypot(A, C); if (D > .01f) { const float Go = std::min(D, Carried * Dt * std::min(1.f, .3f + D * .3f)); L.X += A / D * Go; L.Z += C / D * Go; L.Drift = A / D * Go / Dt; L.Pace = C / D * Go / Dt; }
		}
		else
		{
			// It keeps to the King's Road, level with its company, and goes on to the gate once the fight is at the wall.
			const bool bNear = bWall && RamZ > 470.f && std::hypot(U.X - RamX, U.Z - RamZ) < 34.f; float Z = bNear ? Town::Portal[Town::MainGate].Z - 6.6f : std::min(U.Z, 596.f), X = bNear && RamZ > 600.f ? 0.f : RoadX(std::clamp(Z, RamZ - 8.f, RamZ + 8.f));
			if (bWall && !bNear) Z = RamZ;
			const float A = X - RamX, C = Z - RamZ, D = std::hypot(A, C), Go = std::min(D, 3.4f * Dt * std::min(1.f, .3f + D * .3f)); if (D > .05f)
			{
				RamX += A / D * Go; RamZ += C / D * Go; float RX = RamX, RZ = RamZ;
				if (Ground::Clear(RX, RZ, 1.7f)) { const float Off = std::hypot(RX - RamX, RZ - RamZ), Part = std::min(1.f, 5.f * Dt / std::max(.001f, Off)); RamX += (RX - RamX) * Part; RamZ += (RZ - RamZ) * Part; }      // aside, and not in one jump
			}
			const float Way = D > 2.f ? std::atan2(A, C) : 0.f; RamYaw += std::clamp(std::remainder(Way - RamYaw, 6.2831853f), -.7f * Dt, .7f * Dt);
		}
	}
}
void FStorm::Step(FBattle& B, float Dt)
{
	Carry(B, Dt); const bool bEntry = (B.Open() & Town::Entries) != 0u, bWall = B.Front >= AtWalls && !bEntry;
	// up the rungs, one behind the other
	for (size_t N = 0; N < Climbs.size();)
	{
		FMount& C = Climbs[N]; const int I = C.Man; FLadder& L = Ladders[size_t(C.File)];
		if (B.Out[I] || B.Dead[I] > 0.f || State[size_t(I)] != Climbing)
		{
			State[size_t(I)] = Afoot; --L.Climbers; if (I != B.Player) { B.Z[I] = std::min(B.Z[I], FootZ[size_t(C.File)] + 1.f); B.Y[I] = HeightAt(B.X[I], B.Z[I]); } Climbs[N] = Climbs.back(); Climbs.pop_back(); continue;
		}
		if (I != B.Player)
		{
			float Next = C.Rung + Dt * Rate * (C.Rung > LadderCrest ? .6f : 1.f); for (const FMount& O : Climbs) if (O.File == C.File && O.Rung > C.Rung) Next = std::min(Next, std::max(C.Rung, O.Rung - Spacing)); C.Rung = Next;
			Place(C.File, C.Rung, B.X[I], B.Y[I], B.Z[I]); B.Yaw[I] = 0.f; B.VX[I] = B.VZ[I] = B.WantX[I] = B.WantZ[I] = 0.f; B.Act[I] = EAct::Ready; B.Phase[I] = std::fmod(B.Phase[I] + 4.f * Dt, 6.2831853f); B.Amp[I] = .3f;
			if (C.Rung >= 1.f) { State[size_t(I)] = Within; ++L.Over; --L.Climbers; B.VZ[I] = 1.5f; Climbs[N] = Climbs.back(); Climbs.pop_back(); continue; }
		}
		++N;
	}
	if (B.Frame % 5) return;
	Bear(B);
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
		B.Near(X, Foot, 8.f, [&](int I, float D) { if (I == B.Player || B.Side[I] != Attacker || B.Arm[I] == Bow || (State[size_t(I)] != Afoot && State[size_t(I)] != Bearing) || (State[size_t(I)] == Afoot && B.Z[I] > Foot + 1.5f)) return; ++L.Crew; if (B.Act[I] != EAct::Ready || State[size_t(I)] == Bearing) return; int Who = I; for (size_t N = 0; N < Turn.size(); ++N) if (D < Far[N]) { std::swap(D, Far[N]); std::swap(Who, Turn[N]); } });
		L.Recover -= Tick; if (L.Recover > 0.f) continue;
		if (L.Raise < 1.f)
		{
			if (L.Raise <= 0.f && L.Crew >= 4 && Held[size_t(K)] >= 1.f && std::hypot(L.X - X, L.Z - L.Limit(Town::WallZ(X) - .8f, Foot, FLadder::Tall + Extra(K))) < .4f) { L.X = X; L.Raise = .001f; }
			continue;
		}
		// Whoever still holds the wall there sets poles to it.
		int Mine = 0, His = 0; B.Near(X, Top, 3.6f, [&](int I, float) { if (B.Y[I] < HeightAt(X, Top) - 1.5f || (I != B.Player && State[size_t(I)] == Climbing)) return; ++(B.Side[I] == Attacker ? Mine : His); });
		L.Lean = std::clamp(L.Lean + (His > Mine ? .022f * std::min(4, His - Mine) : -.12f) * Tick, 0.f, 1.f); if (L.Lean >= 1.f) { Drop(B, K); continue; }
		for (int I : Turn) if (I >= 0) State[size_t(I)] = Called;
		if (Turn[0] >= 0 && Far[0] < 3.f && (Wait != K || B.Time > WaitUntil)) Climb(B, Turn[0], K);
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
		for (int K = 0; K < Many; ++K) if (Ladders[size_t(K)].Raise >= 1.f && std::hypot(X - Places[K], Z - FootZ[size_t(K)]) < 1.3f)
		{
			Wait = K; WaitUntil = B.Time + .3f; Climb(B, I, K); return true;      // the next place on it is his
		}
		return false;
	}
	for (size_t N = 0; N < Climbs.size(); ++N)
	{
		FMount& C = Climbs[N]; if (C.Man != I) continue; float Next = C.Rung + Forward * .27f * Dt;
		for (const FMount& O : Climbs) if (O.File == C.File && &O != &C) { if (Forward > 0.f && O.Rung > C.Rung) Next = std::min(Next, std::max(C.Rung, O.Rung - Spacing)); if (Forward < 0.f && O.Rung < C.Rung) Next = std::max(Next, std::min(C.Rung, O.Rung + Spacing)); }
		C.Rung = Next; Place(C.File, std::clamp(Next, 0.f, 1.f), X, Y, Z); if (Next < 1.f && Next > -.01f) return true;
		if (Next <= 0.f) Z -= 1.6f;
		State[size_t(I)] = Afoot; --Ladders[size_t(C.File)].Climbers; Climbs[N] = Climbs.back(); Climbs.pop_back(); return true;
	}
	State[size_t(I)] = Afoot; return false;
}
}
