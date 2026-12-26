#include "StrandTown.h"
#include "StrandSim.h"
#include "StrandGround.h"
#include "StrandPlace.h"
#include "StrandPlanWalk.h"
#include "StrandPlanPorches.h"
#include <cmath>
#include <cstring>

namespace Strand::Town
{
namespace
{
thread_local bool Campaign=false;
constexpr float Radians = 3.14159265f / 180.f, GateZ = 633.f, GateY = 11.f, GateScale = 1.14f;
constexpr float CurtainTall = 1.17f, TowerTall = 1.21f, WallTop = 8.f;

// A turned box or, with R above zero, a round tower. Top is a height above the sea.
struct FSolid { float X, Z, C, S, HX, HZ, R, Top; int Portal; };
void Local(const FSolid& B, float X, float Z, float& U, float& V) { const float A = X - B.X, D = Z - B.Z; U = A * B.C + D * B.S; V = D * B.C - A * B.S; }

// Everything is read from the plan (StrandPlan*.h) and moved into the battle's axes by StrandPlace.h. Nothing is placed here by hand
// except the pieces of the north front, which the storm of the wall is written around.
struct FTown
{
	static constexpr float X0 = -300.f, X1 = 270.f, Z0 = 590.f, Z1 = 1034.f;
	static constexpr int Cell = 6, NX = int(X1 - X0) / Cell, NZ = int(Z1 - Z0) / Cell;
	std::vector<FPiece> Pieces;
	std::vector<FSolid> Solids;
	std::vector<std::vector<int>> Cells = std::vector<std::vector<int>>(NX * NZ);
	static int Col(float X) { return std::clamp(int((X - X0) / Cell), 0, NX - 1); }
	static int Row(float Z) { return std::clamp(int((Z - Z0) / Cell), 0, NZ - 1); }
	static float Level(float X, float Z) { return Plan::Height(Place::PlanX(X), Place::PlanZ(Z)) + Place::Lift; }

	// Part of a piece, in the piece's own metres (the mesh's x and z)
	void Box(const FPiece& P, float LX, float LZ, float HX, float HZ, float High, float Round = 0, int Door = -1)
	{
		const float C = std::cos(P.Yaw * Radians), S = std::sin(P.Yaw * Radians), K = P.Scale, W = K * P.Wide;
		Solids.push_back({P.X + W * LX * C - K * LZ * S, P.Z + W * LX * S + K * LZ * C, C, S, HX * W, HZ * K, Round * K, P.Y + High * K * P.Tall, Door});
	}
	// The same for a building of the plan, whose front looks along (sin yaw, cos yaw) in the battle's axes. Metres as they stand.
	void House(float East, float North, float Yaw, float HX, float HZ, float High)
	{
		const float X = Place::X(East), Z = Place::Z(North); Solids.push_back({X, Z, std::cos(Yaw * Radians), std::sin(Yaw * Radians), HX, HZ, 0, Ground(X, Z) + High, -1});
	}
	void Round(float East, float North, float R, float High) { const float X = Place::X(East), Z = Place::Z(North); Solids.push_back({X, Z, 1, 0, 0, 0, R, Ground(X, Z) + High, -1}); }
	static float Ground(float X, float Z) { return Plan::Surface(Place::PlanX(X), Place::PlanZ(Z)) + Place::Lift; }
	FPiece& Put(int Kind, float X, float Z, float Yaw, float Scale, float Y, int Door = -1) { Pieces.push_back({Kind, X, Y, Z, Yaw, Scale, Door}); return Pieces.back(); }

	// Lengths of wall from A to B, all as long as each other, with a tower at every fourth joint
	void Run(const std::vector<Plan::FPoint>& Line, bool bFirstTower)
	{
		std::vector<float> Along(1, 0.f); for (size_t I = 1; I < Line.size(); ++I) Along.push_back(Along.back() + std::hypot(Line[I].X - Line[I - 1].X, Line[I].Z - Line[I - 1].Z));
		auto At = [&](float D) { size_t I = 1; while (I + 1 < Line.size() && Along[I] < D) ++I; const float T = std::clamp((D - Along[I - 1]) / std::max(.01f, Along[I] - Along[I - 1]), 0.f, 1.f); return Plan::FPoint{Place::X(Line[I - 1].X + T * (Line[I].X - Line[I - 1].X)), Place::Z(Line[I - 1].Z + T * (Line[I].Z - Line[I - 1].Z))}; };
		const int Many = std::max(1, int(std::lround(Along.back() / 12.f)));
		for (int J = 0; J < Many; ++J)
		{
			const Plan::FPoint A = At(Along.back() * J / Many), B = At(Along.back() * (J + 1) / Many); const float YA = Level(A.X, A.Z), YB = Level(B.X, B.Z), DX = B.X - A.X, DZ = B.Z - A.Z, Flat = std::hypot(DX, DZ);
			const float X = (A.X + B.X) * .5f, Z = (A.Z + B.Z) * .5f, In = (Place::X(0) - X) * -DZ + (Place::Z(0) - Z) * DX;      // the battlements look outwards
			FPiece& P = Put(Wall, X, Z, std::atan2(In > 0 ? DZ : -DZ, In > 0 ? DX : -DX) / Radians, 1.f, (YA + YB) * .5f - .12f);
			P.Wide = std::hypot(Flat, YB - YA) / 11.8f; P.Tall = CurtainTall; P.Pitch = std::atan2(YB - YA, Flat) / Radians * (In > 0 ? 1.f : -1.f); P.Look = J % 2;
			Box(P, 0, 0, 6.f, 1.47f, WallTop - .5f * std::abs(YB - YA) / CurtainTall);
			if ((J % 4 == 2 && J < Many - 1) || (J == 0 && bFirstTower)) { FPiece& T = Put(Tower, A.X, A.Z, P.Yaw, 1.1f, YA - .28f); T.Tall = 1.1f; T.Look = J % 3 ? 1 : 0; Box(T, 0, 0, 0, 0, 11.f, 4.1f); }
		}
	}
	void Gateway(float East, float North, float Scale, float Tall)
	{
		const float X = Place::X(East), Z = Place::Z(North), OX = East / (240.f * 240.f), OZ = North / (192.5f * 192.5f);
		FPiece& P = Put(Gate, X, Z, std::atan2(-OX, -OZ) / Radians, Scale, Level(X, Z) - .08f); P.Tall = Tall; Jambs(P);
		Box(Put(GateDoors, X, Z, P.Yaw, Scale, P.Y), 0, 0, 3.2f, .35f, 7.f);      // barred for good before the battle
	}
	void Jambs(const FPiece& P)
	{
		for (int S : {-1, 1})
		{
			Box(P, S * 8.f, 0, 0, 0, 13.f, 4.85f);
			Box(P, S * 5.7f, 0, 2.5f, 3.45f, 11.f);
			Box(P, S * 3.6f, 6.5f, .3f, 2.6f, .8f);
		}
	}
	void Walls()
	{
		using Plan::FPoint;
		// The front before which the armies meet: 158 m of level wall, a tower at either end.
		Jambs(Put(Gate, 0, GateZ, 180, GateScale, GateY));
		Box(Put(GateDoors, 0, GateZ, 180, GateScale, GateY, MainGate), 0, 0, 3.2f, .35f, 7.f, 0, MainGate);
		auto Curtain = [&](float X, int Door = -1, float Wide = 1.f) { FPiece& P = Put(Wall, X, GateZ, 0, 1.f, GateY, Door); P.Wide = Wide; P.Look = int(std::abs(X) / 12.f) % 2; Box(P, 0, 0, 6.1f, 1.37f, WallTop, 0, Door); };
		for (int S : {-1, 1})
		{
			for (int I = 0; I < 5; ++I) Curtain(S * (28.f + 12 * I), !Campaign && I == 3 ? (S < 0 ? int(WestWall) : int(EastWall)) : -1);
			Box(Put(Tower, S * 79.f, GateZ, 0, 1.1f, GateY), 0, 0, 0, 0, 12.f, 4.2f);
		}
		Curtain(16);
		if (Campaign)
		{
			// The wicket beside the gate, with short lengths of masonry on both sides of it.
			Curtain(-13, -1, .57f); Curtain(-21, -1, .24f);
			Box(Put(GateDoors, -18, GateZ, 180, .54f, GateY, WestWall), 0, 0, 3.22f, .4f, 7.f, 0, WestWall);
		}
		else Curtain(-16);
		// The rest of the ring, from gate to gate: the river gate in the west, the side gate, the south gate.
		struct FEntry { float X, Z, Half; }; constexpr FEntry River{-208, 95, 10.45f}, Side{-239, -14, 2.1f}, South{-40, -190, 11.7f};
		auto Angle = [](float X, float Z) { return std::atan2(Z / 192.5f, X / 240.f); };
		auto Rate = [](float A) { return std::hypot(240.f * std::sin(A), 192.5f * std::cos(A)); };
		auto Arc = [&](std::vector<FPoint> Line, float A, float B) { if (B < A) B += 6.2831853f; for (int I = 0; I <= 60; ++I) { const float T = A + (B - A) * I / 60; Line.push_back({240.f * std::cos(T), 192.5f * std::sin(T)}); } return Line; };
		const float AR = Angle(River.X, River.Z), AS = Angle(Side.X, Side.Z), AO = Angle(South.X, South.Z), HR = River.Half / Rate(AR), HS = Side.Half / Rate(AS), HO = South.Half / Rate(AO);
		Run({{Plan::FrontWest, Plan::FrontZ}, {Plan::JoinWestX, Plan::JoinWestZ}}, false);
		Run(Arc({}, Angle(Plan::JoinWestX, Plan::JoinWestZ), AR - HR), true);
		Run(Arc({}, AR + HR, AS - HS + 6.2831853f), false);
		Run(Arc({}, AS + HS, AO - HO), false);
		Run(Arc({}, AO + HO, Angle(Plan::JoinEastX, Plan::JoinEastZ)), false);
		Run({{Plan::JoinEastX, Plan::JoinEastZ}, {Plan::FrontEast, Plan::FrontZ}}, true);
		Gateway(River.X, River.Z, River.Half / 11.7f, 1.12f); Gateway(South.X, South.Z, 1.f, 1.12f);
		// The side gate: a door in a short length of wall, whose masonry goes on above it.
		const FPortal& D = Portal[SideGate]; const float Yaw = 180.f - D.Yaw, Y = Level(D.X, D.Z);
		FPiece& Over = Put(Wall, D.X, D.Z, Yaw + 180.f, 1.f, Y + 4.7f); Over.Wide = .46f; Over.Tall = .58f;
		Box(Put(GateDoors, D.X, D.Z, Yaw, .68f, Y, SideGate), 0, 0, 3.22f, .4f, 7.f, 0, SideGate);
	}
	void Castle()
	{
		// Curtain walls with the way in on the side of the market, a tower on each corner and Footly's hall in the middle.
		const FPiece K = Put(Keep, KeepX, KeepZ, KeepYaw, KeepScale, KeepY);
		for (int S : {-1, 1})
		{
			Box(K, S * 26.f, 0, 1.4f, 20.f, 11.4f);
			Box(K, S * 14.5f, 20.f, 11.6f, 1.4f, 11.4f);
			for (int T : {-1, 1}) Box(K, S * 26.f, T * 20.f, 0, 0, 18.f, 5.2f);
			Box(K, S * 12.f, -12.f, 4.62f, 4.62f, S > 0 ? 29.9f : 24.f);
			Box(K, S * 12.f, 10.f, 4.f, 4.f, 23.5f);
		}
		Box(K, 0, -20.f, 26.f, 1.4f, 11.4f);
		Box(K, 0, 0, 12.5f, 14.f, 25.f);
		Box(Put(KeepDoors, KeepX, KeepZ, KeepYaw, KeepScale, KeepY, CastleGate), 0, 20.f, 2.95f, .4f, 7.f, 0, CastleGate);
	}
	void Homes()
	{
		using namespace Plan;
		constexpr float High[] = {8.f, 6.f, 10.f, 9.f, 8.f, 7.f};
		for (const FPlot& P : Plots())
		{
			const float X = Place::X(P.X), Z = Place::Z(P.Z); const PlotDetail::FBounds B(P);
			Put(P.Kind, X, Z, P.Yaw, P.Scale, Ground(X, Z) - .11f).Look = P.Look;
			const auto* Form = DistrictHouse(P.Kind, P.Look, P.X, P.Z);
			House(P.X, P.Z, P.Yaw, B.W, B.D, (Form ? Form->Ridge : High[P.Kind]) * P.Scale);
		}
		struct FHall { const FSitePlan* P; float High; };
		for (const FHall& H : {FHall{&BadgerSite, 9.f}, FHall{&CaltropsSite, 9.f}, FHall{&ForgeSite, 7.f}, FHall{&ForgeWagon, 1.7f}}) House(H.P->X, H.P->Z, H.P->Yaw, H.P->W, H.P->D, H.High);
		for (const auto& B : Furnishing::Stable) House(StableSite.X - (B.Left + B.Right) * .5f, StableSite.Z + (B.Back + B.Front) * .5f, 0, (B.Right - B.Left) * .5f, (B.Front - B.Back) * .5f, 5.f);
		for (const FSitePlan& P : SeptWalls) House(P.X, P.Z, P.Yaw, P.W, P.D, 10.f);      // eight-sided, from four crossed boxes
		for (const FPorch& P : Porches())
		{
			const float A = P.Yaw * Radians, D = PorchDetail::HalfDepth * P.Scale;
			House(P.X - std::sin(A) * D, P.Z - std::cos(A) * D, P.Yaw, PorchDetail::HalfWidth * P.Scale, D, 3.f);
		}
		for (const auto& P : Furnishing::Survey) if (Near(Place::X(P.X), Place::Z(P.Z))) House(P.X, P.Z, P.Yaw, P.HalfWidth * P.Scale, P.HalfDepth * P.Scale, P.Top * P.Scale + P.Lift);
		for (const FSitePlan& P : Scarps) House(P.X, P.Z, P.Yaw, P.W, P.D, 1.36f * P.Scale);      // the ledges below the castle
		for (FPoint P : Booths) House(P.X, P.Z, 0, 2.75f, 1.4f, 2.8f);
		for (FPoint P : Stalls) House(P.X, P.Z, 0, 1.6f, 1.05f, 2.4f);
		for (int S : {-1, 1}) House(21.f * S, 5.f * S, 67.f * S, .68f, .92f, 1.2f);
		Round(6, -7, 1.35f, 2.4f); Round(-7, 6, 1.5f, 4.6f);      // the well and the market cross
		for (FPoint P : MarketTrees) Round(P.X, P.Z, .3f, 2.4f);
		for (FPoint P : PlotDetail::Greens) if (StreetTree(P)) Round(P.X, P.Z, .33f, 2.6f);
		for (const FSitePlan& T : Thorns) House(T.X, T.Z, T.Yaw, T.W, T.D, 1.f);
		for (const FReturn& R : RetainingWalls())
			House((R.A.X + R.B.X) * .5f, (R.A.Z + R.B.Z) * .5f, std::atan2(R.A.Z - R.B.Z, R.B.X - R.A.X) / Radians, std::hypot(R.B.X - R.A.X, R.B.Z - R.A.Z) * .5f, .4f * R.Size, 1.1f);
	}
	FTown()
	{
		Walls(); Castle(); Homes();
		for (int I = 0; I < int(Solids.size()); ++I)
		{
			const FSolid& B = Solids[I]; const float Out = (B.R > 0 ? B.R : std::hypot(B.HX, B.HZ)) + 1.2f;
			for (int J = Row(B.Z - Out); J <= Row(B.Z + Out); ++J) for (int K = Col(B.X - Out); K <= Col(B.X + Out); ++K) Cells[J * NX + K].push_back(I);
		}
	}
};
const FTown& All() { if (Campaign) { static const FTown TownSiege; return TownSiege; } static const FTown T; return T; }
}

void SelectSiege(bool Enabled) { Campaign = Enabled; Plan::Digging = Enabled ? Plan::EWorks::Ditch : Plan::EWorks::Bank; }
bool IsSiege() { return Campaign; }
float StairHeight(float Z) { return GateY + WallTop * std::clamp((StairEnd - Z) / 17.f, 0.f, 1.f); }
bool OnWalk(float X, float Z) { return std::abs(X) <= 71.f && Z >= ((std::abs(X) < 14 || (X < -16 && X > -21)) ? 637.f : 632.6f) && Z <= 641.f; }
const FPortal Portal[Portals]{
	{"the town gate", 0.f, GateZ, 0.f, 3.4f, 7000.f},
	{"the west wall", -64.f, GateZ, 0.f, 5.6f, 9520.f},
	{"the east wall", 64.f, GateZ, 0.f, 5.6f, 9520.f},
	{"the castle gate", 156.49f, 780.01f, 101.f, 2.3f, 5880.f},
	{"the side gate", -259.4f, 839.f, 95.2f, 2.2f, 5000.f},
};
const std::vector<FPiece>& Pieces() { return All().Pieces; }
float WallZ(float X)
{
	const float East = std::clamp(Place::PlanX(X), -239.f, 239.f); float North = 192.5f * std::sqrt(1.f - East * East / 57600.f);
	if (East > Plan::JoinWestX && East < Plan::JoinEastX) { North = 1e9f; for (int I = 0; I < 3; ++I) { const Plan::FRimLine& L = Plan::RimLines()[I]; North = std::min(North, (L.D - L.NX * East) / L.NZ); } }
	return Place::Z(North);
}
bool Within(float X, float Z) { return Near(X, Z) && Plan::Rim(Place::PlanX(X), Place::PlanZ(Z)) < 1.f; }
bool InBailey(float X, float Z)
{
	const float A = X - KeepX, B = Z - KeepZ, C = std::cos(KeepYaw * Radians), S = std::sin(KeepYaw * Radians);
	return std::abs(A * C + B * S) < 24.6f * KeepScale && std::abs(B * C - A * S) < 18.6f * KeepScale;
}

bool Push(float& X, float& Z, float Radius, unsigned Open)
{
	if (!Near(X, Z)) return false;
	const FTown& T = All(); bool bMoved = false;
	for (int I : T.Cells[FTown::Row(Z) * FTown::NX + FTown::Col(X)])
	{
		const FSolid& B = T.Solids[I]; if (B.Portal >= 0 && Open >> B.Portal & 1u) continue;
		if (B.R > 0)
		{
			const float A = X - B.X, D = Z - B.Z, R = B.R + Radius, L2 = A * A + D * D; if (L2 >= R * R) continue;
			const float L = std::sqrt(std::max(L2, 1e-6f)); X = B.X + A / L * (R + 1e-3f); Z = B.Z + D / L * (R + 1e-3f); bMoved = true; continue;
		}
		float U, V; Local(B, X, Z, U, V); const float OU = B.HX + Radius - std::abs(U), OV = B.HZ + Radius - std::abs(V); if (OU <= 0 || OV <= 0) continue;
		if (OU < OV) U += U < 0 ? -OU - 1e-3f : OU + 1e-3f; else V += V < 0 ? -OV - 1e-3f : OV + 1e-3f;
		X = B.X + U * B.C - V * B.S; Z = B.Z + U * B.S + V * B.C; bMoved = true;
	}
	return bMoved;
}
bool Blocks(float X, float Y, float Z, float DX, float DY, float DZ, unsigned Open, float& Enter)
{
	const float X1 = X + DX, Z1 = Z + DZ; if (std::max(Z, Z1) < FTown::Z0 || std::max(X, X1) < FTown::X0 || std::min(X, X1) > FTown::X1 || std::min(Z, Z1) > FTown::Z1) return false;
	const FTown& T = All(); Enter = 2.f;
    if(Campaign && std::abs(DY)>.0001f)
    {
        const float K=(WalkY-Y)/DY;
        if(K>=0 && K<=1 && OnWalk(X+K*DX,Z+K*DZ)) Enter=K;
    }
	for (int J = FTown::Row(std::min(Z, Z1)); J <= FTown::Row(std::max(Z, Z1)); ++J) for (int K = FTown::Col(std::min(X, X1)); K <= FTown::Col(std::max(X, X1)); ++K) for (int I : T.Cells[J * FTown::NX + K])
	{
		const FSolid& B = T.Solids[I]; if (B.Portal >= 0 && Open >> B.Portal & 1u) continue;
		float A = 0.f, E = 1.f;
		if (B.R > 0)
		{
			const float U = X - B.X, V = Z - B.Z, Q = DX * DX + DZ * DZ, M = U * DX + V * DZ, C = U * U + V * V - B.R * B.R; if (Q < 1e-8f) { if (C > 0) continue; }
			else { const float Disc = M * M - Q * C; if (Disc < 0) continue; const float Root = std::sqrt(Disc); A = std::max(0.f, (-M - Root) / Q); E = std::min(1.f, (-M + Root) / Q); }
		}
		else
		{
			float U, V; Local(B, X, Z, U, V); const float DU = DX * B.C + DZ * B.S, DV = DZ * B.C - DX * B.S;
			auto Clip = [&](float P, float D, float H) { if (std::abs(D) < 1e-7f) { if (std::abs(P) > H) A = 2.f; return; } const float S0 = (-H - P) / D, S1 = (H - P) / D; A = std::max(A, std::min(S0, S1)); E = std::min(E, std::max(S0, S1)); };
			Clip(U, DU, B.HX); Clip(V, DV, B.HZ);
		}
		if (A > E) continue;
		if (std::min(Y + DY * A, Y + DY * E) > B.Top) continue;
		if (Y + DY * A > B.Top) A = (B.Top - Y) / DY;      // comes down onto the top
		Enter = std::min(Enter, A);
	}
	return Enter <= 1.f;
}
float RoofAt(float X, float Z)
{
	if (!Near(X, Z)) return -1000.f;
	const FTown& T = All(); float Top = -1000.f;
	for (int I : T.Cells[FTown::Row(Z) * FTown::NX + FTown::Col(X)])
	{
		const FSolid& B = T.Solids[I]; float U, V; Local(B, X, Z, U, V);
		if (B.R > 0 ? U * U + V * V < B.R * B.R : std::abs(U) < B.HX && std::abs(V) < B.HZ) Top = std::max(Top, B.Top + (B.R > 0 ? 8.f : 3.f));
	}
	return Top;
}
}
