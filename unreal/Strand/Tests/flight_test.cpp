// Build as C++17 with StrandSim.cpp, StrandHeroes.cpp, StrandGround.cpp and StrandTown.cpp.
// No renderer required. These checks exercise the flight envelope, not skinned vertices.
#include "../Source/Strand/Core/StrandHeroes.h"
#include "../Source/Strand/Core/StrandGround.h"
#include <cstdio>
#include <cstdlib>
using namespace Strand;
static int Rate,Side;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED %d, %d Hz, side %d: %s\n",__LINE__,Rate,Side,#C); std::exit(1); } } while (0)
static constexpr float HalfPi=1.570796327f;

static float Floor(const FBattle& B,float X,float Z)
{
	const bool Bridge=std::abs(X)<9.f && Z>BridgeZ0 && Z<BridgeZ1;
	return std::max({B.Tide,HeightAt(X,Z),Ground::Canopy(X,Z),Bridge ? BridgeDeck : B.Tide});
}

struct FStats
{
	int Crowns=0,Bridge=0;
	float MinBody=1000.f,MinWing=1000.f,MaxCorrection=0.f;
	void Check(const FBattle& B,const FDragon& D,float PrevY)
	{
		CHECK(std::isfinite(D.Speed) && std::isfinite(D.Pos.Length()) && std::isfinite(D.Roll));
		CHECK(D.Speed>0.f && D.FlapAmount>=0.f && D.FlapAmount<=1.f);
		MinBody=std::min(MinBody,D.Pos.Y-Floor(B,D.Pos.X,D.Pos.Z));
		MaxCorrection=std::max(MaxCorrection,D.Pos.Y-PrevY-D.Vel.Y/Rate);
		if (std::abs(D.Pos.X)<9.f && D.Pos.Z>BridgeZ0 && D.Pos.Z<BridgeZ1) ++Bridge;
		if (Ground::Canopy(D.Pos.X,D.Pos.Z)>HeightAt(D.Pos.X,D.Pos.Z)+4.f) ++Crowns;
		const float Travel=(Side ? 14.7f : 12.5f)*std::clamp((D.FlapAmount-.28f)*2.5f,.72f,1.f);
		const FVec Lateral=Heading(D.Yaw+HalfPi,0.f);
		for (float Offset:{-1.f,-.5f,.5f,1.f})
		{
			const float Reach=Offset*(Side ? 27.8f : 23.6f);
			const FVec Sample=D.Pos+Lateral*(Reach*std::cos(D.Roll));
			const float Low=Sample.Y-std::abs(Reach*std::sin(D.Roll))-Travel*(std::abs(Offset)==1.f ? 1.f : .78f);
			MinWing=std::min(MinWing,Low-Floor(B,Sample.X,Sample.Z));
		}
	}
};

static void Terrain(FBattle& B)
{
	const float Dt=1.f/Rate;
	FStats Stats;
	for (int Run=0;Run<4;++Run)
	{
		FDragon D(Side);
		// Bridge, isolated grove, hillside forest, and high tide.
		const FVec Start[]={{-165,75,-12},{-260,60,-256},{-860,140,-590},{-230,55,504}};
		D.Pos=Start[Run]; D.Yaw=HalfPi; D.Speed=51.f;
		D.Pitch=-.8f;
		B.Tide=Run==3 ? TideHigh : TideLow;
		float MinY=D.Pos.Y;
		for (int N=0;N<8*Rate;++N)
		{
			const float PrevY=D.Pos.Y;
			const float T=N*Dt;
			const float Turn=Run==2 ? std::sin(T*1.65f)*1.16f : 0.f;
			D.Fly(B,Dt,HalfPi+Turn,T<5.5f ? -.94f : .72f,1.f,false,true);
			Stats.Check(B,D,PrevY);
			MinY=std::min(MinY,D.Pos.Y);
		}
		CHECK(MinY<Start[Run].Y-16.f);
		CHECK(D.Pitch>.5f && D.Vel.Y>10.f && D.Pos.Y>MinY+30.f);
	}
	std::printf("%3d Hz side %d: keel %.3fm, wing margin %.4fm, largest lift correction %.3fm, %d crown samples\n",
		Rate,Side,Stats.MinBody,Stats.MinWing,Stats.MaxCorrection,Stats.Crowns);
	CHECK(Stats.Crowns>Rate && Stats.Bridge>0);
	CHECK(Stats.MinBody>=8.999f && Stats.MinWing>-.001f);
	CHECK(Stats.MaxCorrection<.05f);
}

static void Turn(FBattle& B)
{
	FDragon Fast(Side),Slow(Side),Straight(Side);
	for (FDragon* D:{&Fast,&Slow,&Straight}) { D->Yaw=0.f; D->Pos={0.f,120.f,-100.f}; D->Speed=55.f; }
	Slow.Speed=18.f;
	for (int N=0;N<Rate;++N)
	{
		Fast.Fly(B,1.f/Rate,Fast.Yaw+1.5f,0.f,1.f,false,true);
		Slow.Fly(B,1.f/Rate,Slow.Yaw+1.5f,0.f,0.f,false,true);
		Straight.Fly(B,1.f/Rate,0.f,0.f,1.f,false,true);
	}
	CHECK(Fast.YawRate<Slow.YawRate && Fast.Yaw<Slow.Yaw);
	CHECK(Fast.Roll<Slow.Roll && Slow.Roll<0.f);
	CHECK(Fast.Speed<Straight.Speed-1.f && Straight.Roll==0.f);
	for (int N=0;N<2*Rate;++N) Fast.Fly(B,1.f/Rate,Fast.Yaw,0.f,1.f,false,true);
	CHECK(std::abs(Fast.Roll)<.03f);
}

static void Pilot(bool Duel)
{
	// Preserve the actual battle grid and damage rules. Hold the companies
	// still so both pilots face the same target at every refresh rate.
	FBattle B(1,.01f);
	B.Time=65.f;
	const FCompany& U=B.Companies[1-Side];
	FDragon D(Side),Other(1-Side);
	D.Yaw=Side ? -HalfPi : HalfPi;
	D.Pos={U.X+(Side ? 195.f : -195.f),82.f,U.Z};
	if (Duel) D.Pos={Side ? 5.f : -5.f,82.f,-15.f};      // over open ground, whatever the armies are doing
	Other.Pos=Duel ? D.Pos+Heading(D.Yaw,0.f)*90.f : FVec{0,200,600};
	Other.Vel=Duel ? FVec{0,0,5.f} : FVec{};
	Other.bBreathing=Duel;
	const float Dt=1.f/Rate;
	bool Fired=false,Climbed=false,Scorched=false,BrokeOff=false;
	for (int N=0;N<9*Rate;++N)
	{
		B.Time+=Dt;
		Other.Pos=Other.Pos+Other.Vel*Dt;
		D.Pilot(B,Dt,Other,true);
		Fired|=D.bBreathing && D.Fuel<1.f;
		Scorched|=D.bScorching;
		Climbed|=Fired && !D.bBreathing && D.Pitch>.12f;
		BrokeOff|=Fired && !D.bBreathing && (Other.Pos-D.Pos).Length()>80.f;
		CHECK(D.Fuel>=0.f && D.Fuel<=1.f && D.Pos.Y>Floor(B,D.Pos.X,D.Pos.Z));
	}
	CHECK(Fired);
	if (Duel) CHECK(Other.Health<Other.MaxHealth && !Scorched && BrokeOff);
	else CHECK(Scorched && D.FireKills>0 && Climbed && B.PlayerKills==0);
}

int main()
{
	FBattle B(21,.01f);
	for (const auto& P:Ground::Landmarks())
	{
		const float Height=P.Kind==Ground::EKind::Pine ? 10.3f : P.Kind==Ground::EKind::Lean ? 7.6f :
			P.Kind==Ground::EKind::Snag ? 6.7f : 2.f;
		const float Top=HeightAt(P.X,P.Z)+P.Scale*Height;
		const float Spread=7.f+P.Scale*(P.Kind==Ground::EKind::Lean ? 3.f : 1.8f);
		for (float U:{-Spread,0.f,Spread})
			for (float V:{-Spread,0.f,Spread})
				CHECK(Ground::Canopy(P.X+U,P.Z+V)>=Top-.001f);
	}
	// Check both sides of every grid boundary for discontinuities.
	for (int Z=-800;Z<=800;Z+=10)
		for (int X=-1200;X<=1200;X+=10)
		{
			CHECK(std::abs(Ground::Canopy(X+.01f,Z)-Ground::Canopy(X-.01f,Z))<.01f);
			CHECK(std::abs(Ground::Canopy(X,Z+.01f)-Ground::Canopy(X,Z-.01f))<.01f);
		}
	for (int Hz:{20,24,30,60,90,120,144})
		for (Side=0;Side<2;++Side)
		{
			Rate=Hz;
			Terrain(B); Turn(B); Pilot(false); Pilot(true);
		}
	std::puts("Flight clearance, dive recovery, bank loading, AI strike and air duel checks passed.");
}
