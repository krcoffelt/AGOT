#include "StrandTown.h"
#include "StrandPlanWalk.h"
#include "StrandSim.h"
#include "StrandGround.h"
#include <cmath>
#include <cstring>
#include <queue>

namespace Strand::Town
{
namespace
{
thread_local bool Campaign=false;
constexpr float Radians = 3.14159265f / 180.f, GateZ=633.f;
float CastleScale() { return KeepScale; }

// A turned box or, with R above zero, a round tower. Top is a height above the sea.
struct FSolid { float X, Z, C, S, HX, HZ, R, Top; int Portal; };
void Local(const FSolid& B, float X, float Z, float& U, float& V) { const float A = X - B.X, D = Z - B.Z; U = A * B.C + D * B.S; V = D * B.C - A * B.S; }

struct FTown
{
	static constexpr int Cell = 6, NX = 576 / Cell, NZ = 456 / Cell;
	std::vector<FPiece> Pieces;
	std::vector<FSolid> Solids;
	std::vector<std::vector<int>> Cells = std::vector<std::vector<int>>(NX * NZ);
	static int Col(float X) { return std::clamp(int((X + ReachX) / Cell), 0, NX - 1); }
	static int Row(float Z) { return std::clamp(int((Z - 590.f) / Cell), 0, NZ - 1); }

	// Part of a piece, in the piece's own metres (the mesh's x and z)
	void Box(const FPiece& P, float LX, float LZ, float HX, float HZ, float High, float Round = 0, int Door = -1)
	{
		const float C = std::cos(P.Yaw * Radians), S = std::sin(P.Yaw * Radians), K = P.Scale;
		Solids.push_back({P.X + K * (LX * C - LZ * S), P.Z + K * (LX * S + LZ * C), C, S, HX * K, HZ * K, Round * K, P.Y + High * K, Door});
	}
	FPiece& Put(int Kind, float X, float Z, float Yaw, float Scale, float Y, int Door = -1) { Pieces.push_back({Kind, X, Y, Z, Yaw, Scale, Door}); return Pieces.back(); }
	FTown()
	{
        using namespace Plan;
        const FPiece Castle=Put(Keep,KeepX,KeepZ,KeepYaw,KeepScale,KeepY);
        for(int S:{-1,1}) {
            Box(Castle,S*26.f,0,1.4f,20,11.4f);
            Box(Castle,S*14.5f,20,11.6f,1.4f,11.4f);
            for(int T:{-1,1}) Box(Castle,S*26.f,T*20.f,0,0,18,5.2f);
            Box(Castle,S*12.f,-12,4.62f,4.62f,28);
            Box(Castle,S*12.f,10,4,4,24);
        }
        Box(Castle,0,-20,26,1.4f,11.4f);
        Box(Castle,0,0,12.5f,14,25);
        Box(Put(KeepDoors,KeepX,KeepZ,KeepYaw,KeepScale,KeepY,CastleGate),0,20,2.95f,.4f,7,0,CastleGate);
        for(auto P:Plots()) {
            auto& H=Put(P.Kind,P.X+MarketX,North(P.Z),P.Yaw,P.Scale,WaterY+Surface(P.X,P.Z));
            H.Look=P.Look;
            const auto* Form=DistrictHouse(P.Kind,P.Look,P.X,P.Z);
            Box(H,0,0,PlotDetail::Width[P.Kind]/2,PlotDetail::Depth[P.Kind]/2,Form?Form->Ridge:P.Kind==3?12:10);
        }
        for(const auto& P:Porches())
            Box({Cart,P.X+MarketX,WaterY+Surface(P.X,P.Z),North(P.Z),P.Yaw,P.Scale},0,
                PorchDetail::HalfDepth,PorchDetail::HalfWidth,PorchDetail::HalfDepth,3);
        auto Site=[&](float X,float Z,float Turn,float W,float D,float H){
            Box({Cart,X+MarketX,WaterY+Surface(X,Z),North(Z),Turn,1},0,0,W,D,H);
        };
        for(const auto& P:Scarps) Site(P.X,P.Z,P.Yaw,P.W,P.D,1.36f*P.Scale);
        // Preserve flight clearance above the shorter slate finials. The siege
        // uses this envelope for aerial avoidance as well as ground blocking.
        for(const auto& P:WatchTowers())
            Box({Tower,P.X+MarketX,WaterY+Height(P.X,P.Z),North(P.Z),P.Yaw,1},0,0,0,0,P.Roof?24.f:15.f,4.62f);
        for(const auto& P:SeptWalls) Site(P.X,P.Z,P.Yaw,P.W,P.D,11.22f);
        for(auto P:{BadgerSite,CaltropsSite,ForgeSite,ForgeWagon}) Site(P.X,P.Z,P.Yaw,P.W,P.D,12);
        for(auto P:Booths) Site(P.X,P.Z,0,2,1.4f,3);
        for(auto P:Stalls) Site(P.X,P.Z,0,1.7f,1.1f,3);
        for(auto P:MarketTrees) Site(P.X,P.Z,0,.4f,.4f,7);
        Site(-7,6,0,1,1,5);
        Site(6,-7,0,1.42f,1.42f,3);
        for(const auto& P:Furnishing::Survey)
            if(Near(P.X+MarketX,North(P.Z)))
                Site(P.X,P.Z,P.Yaw,P.HalfWidth*P.Scale,P.HalfDepth*P.Scale,P.Top*P.Scale+P.Lift);
        for(auto B:Furnishing::Stable)
            Site(StableSite.X-(B.Left+B.Right)*.5f,StableSite.Z+(B.Back+B.Front)*.5f,0,
                 (B.Right-B.Left)*.5f,(B.Front-B.Back)*.5f,6);
        // The straight fighting platform joins the oval beyond the two ladder heads.
        for(int I=0;I<480;++I) {
            auto Edge=[](int K){
                const float A=K*360.f/480*Radians,X=240*std::cos(A)+MarketX;
                return FPoint{X,K<=240?WallZ(X):2*MarketZ-WallZ(X)};
            };
            auto A=Edge(I),B=Edge(I+1);
            const float X=(A.X+B.X)/2,Z=(A.Z+B.Z)/2;
            if((Z<645 && (std::abs(X)<4 || std::abs(X+18)<2.1f)) ||
               (X<-250 && std::abs(Z-PostZ)<2.45f) ||
               (Z>1000 && std::abs(X+60)<3.6f) ||
               (std::abs(X+228)<5 && std::abs(Z-730)<3.8f)) continue;
            Box(Put(Wall,X,Z,std::atan2(B.Z-A.Z,B.X-A.X)/Radians,1,RawHeight(X,Z)),0,0,
                .5f*std::hypot(B.X-A.X,B.Z-A.Z)+.06f,1.35f,8);
        }
        const auto House=Put(Gate,0,GateZ,180,1,11);
        for(int S:{-1,1}) Box(House,S*8.f,0,0,0,14,4.8f);
        Box(Put(GateDoors,0,GateZ,180,1,11,MainGate),0,0,3.4f,.35f,7,0,MainGate);
        Box(Put(GateDoors,-18,GateZ,180,.61f,11,WestWall),0,0,3.5f,.65f,7,0,WestWall);
        Box(Put(GateDoors,PostX,PostZ,94,.72f,RawHeight(PostX,PostZ),EastWall),0,0,3.55f,.65f,7,0,EastWall);
		for (int I = 0; I < int(Solids.size()); ++I)
		{
			const FSolid& B = Solids[I]; const float Wide = (B.R > 0 ? B.R : std::hypot(B.HX, B.HZ)) + 1.2f;
			for (int J = Row(B.Z - Wide); J <= Row(B.Z + Wide); ++J) for (int K = Col(B.X - Wide); K <= Col(B.X + Wide); ++K) Cells[J * NX + K].push_back(I);
		}
	}
};
const FTown& All() { if(Campaign) { static const FTown TownSiege; return TownSiege; } static const FTown T; return T; }
}

void SelectSiege(bool Enabled) { Campaign=Enabled; }
bool IsSiege() { return Campaign; }
float StairHeight(float Z) { return 11.f+8.f*std::clamp((StairEnd-Z)/17.f,0.f,1.f); }
bool OnWalk(float X,float Z) { return std::abs(X)<=71.f && Z>=((std::abs(X)<14 || (X<-16 && X>-21)) ? 637.f : 632.6f) && Z<=641.f; }
const FPortal Portal[Portals]{
    {"the north gate",0,GateZ,0,3.4f,7000},
    {"the wicket",-18,GateZ,0,1.9f,5500},
    {"the west postern",PostX,PostZ,94,2.2f,4600},
    {"the castle gate",156.49f,780.02f,79,2.3f,5880}
};
const std::vector<FPiece>& Pieces() { return All().Pieces; }
float WallZ(float X)
{
    float U=East(X)/240.f;
    float Z=MarketZ-192.5f*std::sqrt(std::max(0.f,1-U*U));
    return GateZ+(Z-GateZ)*std::clamp((std::abs(X)-48)/40,0.f,1.f);
}
float Shape(float X,float Z,float) { return WaterY+Plan::WalkHeight(East(X),North(Z)); }
float Deck(float X,float Z) { return Plan::WalkDetail::Deck(East(X),North(Z)) ? 9.f : -1000.f; }
bool InBailey(float X, float Z)
{
	const float A = X - KeepX, B = Z - KeepZ, C = std::cos(KeepYaw * Radians), S = std::sin(KeepYaw * Radians);
	return std::abs(A * C + B * S) < 24.6f * CastleScale() && std::abs(B * C - A * S) < 18.6f * CastleScale();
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
	const float X1 = X + DX, Z1 = Z + DZ; if (std::max(Z, Z1) < 590.f || std::max(X, X1) < -ReachX || std::min(X, X1) > ReachX) return false;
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

// ---------------------------------------------------------------- the streets
const std::vector<unsigned char>& FWays::Ground(unsigned Open)
{
	std::vector<unsigned char>& F = Free[Open]; if (!F.empty()) return F;
	F.assign(size_t(NX) * NZ, 1);
	for (int J = 0; J < NZ; ++J) for (int I = 0; I < NX; ++I)
	{
		float X = (I + .5f) * Cell - ReachX, Z = NearZ + (J + .5f) * Cell; const float X0 = X, Z0 = Z;
		if (HeightAt(X, Z) < WaterY-1.f) F[J * NX + I] = 0;
		else if (Push(X, Z, .5f, Open) && std::hypot(X - X0, Z - Z0) > .55f) F[J * NX + I] = 0;
		else if (X = X0, Z = Z0, Push(X, Z, .05f, Open)) F[J * NX + I] = 0;      // just inside a face, or where two lengths of wall push different ways

	}
	return F;
}
const FWays::FMap* FWays::Get(float ToX, float ToZ, unsigned Open)
{
	constexpr int Coarse = 8; ++Clock;
	const int KX = std::clamp(int((ToX + ReachX) / Coarse), 0, int(2 * ReachX) / Coarse - 1), KZ = std::clamp(int((ToZ - NearZ) / Coarse), 0, int(FarZ - NearZ) / Coarse - 1), Key = (KZ * 128 + KX) * 16 + int(Open);
	for (FMap& M : Maps) if (M.Key == Key) { M.Used = Clock; return &M; }
	if (Budget <= 0) return nullptr;
	--Budget;
	if (Maps.size() < 64) Maps.emplace_back();
	FMap& M = Maps.back().Key < 0 ? Maps.back() : *std::min_element(Maps.begin(), Maps.end(), [](const FMap& A, const FMap& B) { return A.Used < B.Used; });
	M.Key = Key; M.Used = Clock; M.Far.assign(size_t(NX) * NZ, 1e9f);
	const auto& F = Ground(Open);
	int From = -1; float Least = 1e9f; const float AtX = (KX + .5f) * Coarse - ReachX, AtZ = NearZ + (KZ + .5f) * Coarse;      // the nearest free ground to the place asked for
	for (int J = std::max(0, (KZ - 1) * Coarse / Cell); J < std::min(NZ, (KZ + 2) * Coarse / Cell); ++J) for (int I = std::max(0, (KX - 1) * Coarse / Cell); I < std::min(NX, (KX + 2) * Coarse / Cell); ++I)
		if (F[J * NX + I]) { const float D = std::hypot((I + .5f) * Cell - ReachX - AtX, NearZ + (J + .5f) * Cell - AtZ); if (D < Least) { Least = D; From = J * NX + I; } }
	if (From < 0) return &M;
	std::priority_queue<std::pair<float, int>, std::vector<std::pair<float, int>>, std::greater<>> Next; M.Far[From] = 0; Next.push({0.f, From});
	while (!Next.empty())
	{
		const auto [D, At] = Next.top(); Next.pop(); if (D > M.Far[At]) continue;
		const int I = At % NX, J = At / NX;
		for (int B = -1; B <= 1; ++B) for (int A = -1; A <= 1; ++A)
		{
			if ((!A && !B) || I + A < 0 || I + A >= NX || J + B < 0 || J + B >= NZ) continue;
			const int To = At + B * NX + A; if (!F[To] || (A && B && (!F[At + A] || !F[At + B * NX]))) continue;
			const float Go = D + Cell * (A && B ? 1.414f : 1.f); if (Go < M.Far[To]) { M.Far[To] = Go; Next.push({Go, To}); }
		}
	}
	return &M;
}
FWays::EAnswer FWays::Find(float X, float Z, float ToX, float ToZ, unsigned Open, float& DX, float& DZ)
{
	auto In = [](float A, float B) { return B > NearZ && B < FarZ && std::abs(A) < ReachX; };
	if (!In(X, Z) || (ToZ < NearZ && Z < 596.f)) return EAnswer::Direct;
	if (std::hypot(ToX - X, ToZ - Z) < 9.f) { float Enter; if (!Blocks(X, HeightAt(X, Z) + 1.f, Z, ToX - X, 0.f, ToZ - Z, Open, Enter)) return EAnswer::Direct; }
	if (ToZ < NearZ + 6.f) { const float Half = ReachX - 20.f; ToX = std::clamp(ToX, -Half, Half); ToZ = NearZ + 6.f; }
	const FMap* M = Get(ToX, ToZ, Open); if (!M) return EAnswer::Direct;
	const int I = std::clamp(int((X + ReachX) / Cell), 0, NX - 1), J = std::clamp(int((Z - NearZ) / Cell), 0, NZ - 1);
	float Best = M->Far[J * NX + I]; int BI = I, BJ = J; const bool bLost = Best > 1e8f;      // pressed into a wall: any open neighbour will do
	const int Look = bLost ? 2 : 1;
	for (int B = -Look; B <= Look; ++B) for (int A = -Look; A <= Look; ++A)
	{
		if (I + A < 0 || I + A >= NX || J + B < 0 || J + B >= NZ) continue;
		const float D = M->Far[(J + B) * NX + I + A] + (bLost ? 0.f : (A && B ? .414f * Cell : 0.f) * .99f); if (D < Best) { if (!bLost && A && B && (M->Far[J * NX + I + A] > 1e8f || M->Far[(J + B) * NX + I] > 1e8f)) continue; Best = D; BI = I + A; BJ = J + B; }
	}
	if (Best > 1e8f) return EAnswer::Closed;
	if (BI == I && BJ == J) return EAnswer::Direct;
	DX = (BI + .5f) * Cell - ReachX - X; DZ = NearZ + (BJ + .5f) * Cell - Z; const float L = std::max(.01f, std::hypot(DX, DZ)); DX /= L; DZ /= L;
	return EAnswer::Go;
}
}
