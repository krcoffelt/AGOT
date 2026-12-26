// Compile with StrandSim.cpp, StrandGround.cpp and StrandHeroes.cpp, same flags as sim_test.cpp.
#include "StrandHeroes.h"
#include "StrandGround.h"
#include "StrandFootwork.h"
#include "StrandResponse.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace Strand;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED %d: %s\n", __LINE__, #C); std::exit(1); } } while (0)

float DodgeDistance(int Hz)
{
	FBattle B(5, .01f);
	FDragon D(1);
	FFighter F(B, Heroes[0]);
	F.Pos = {15.f, HeightAt(15.f, 405.f), 405.f};
	F.LookYaw = F.Yaw = 1.5707963f;
	FHeroInput In;
	In.Forward = 1.f;
	for (int N = 0; N < Hz; ++N)
	{
		In.bDodge = N == 0;
		if (N) In.Forward = 0.f;
		F.Update(1.f / Hz, In, D);
		CHECK(F.Pos.Y == HeightAt(F.Pos.X, F.Pos.Z));
	}
	CHECK(F.Dodging() == 0.f && F.Amp < .02f);
	return F.Pos.X - 15.f;
}

float WalkDistance(float Forward, float Right)
{
	FBattle B(5, .01f);
	FDragon D(1);
	FFighter F(B, Heroes[0]);
	const FVec Start = {15.f, HeightAt(15.f, 405.f), 405.f};
	F.Pos = Start; F.LookYaw = F.Yaw = 0.f;
	FHeroInput In;
	In.Forward = Forward; In.Right = Right;
	for (int N = 0; N < 60; ++N) F.Update(1.f / 60, In, D);
	return (F.Pos - Start).Length();
}

static void TestFrontRank()
{
	// The same target behind a soldier or a friendly guard must be screened.
	for (int Mode=0; Mode<4; ++Mode)
	{
		FBattle B(81,.01f);
		for (int K=0; K<3; ++K)
		{
			B.X[K]=-90.f; B.Z[K]=65.f+1.1f+.71f*K;
			B.Side[K]=1; B.Yaw[K]=0.f;
		}
		if (Mode==1) B.Side[0]=0;
		if (Mode>=2)
		{
			B.X[1]+=.51f; B.Z[1]=66.6f;
			B.X[2]-=.51f; B.Z[2]=66.6f;
		}
		B.Step(.001f);
		const auto H=B.Arc(-90.f,65.f,0.f,3.f,Mode==2 ? .42f : 1.f,2.f,0,2.f);
		CHECK(H.Struck==(Mode==1 ? 0 : Mode==3 ? 2 : 1));
	}
}

static void PlantTest(int Hz,float Yaw,float Size)
{
	float Pose[19*12]={};
	FCombatant Soldier{7,Bow,0,{},Yaw,Size,Pose};
	FFootwork Feet;
	FVec Start[2], Sole[2][2];
	for (int I=0; I<=Hz; ++I)
	{
		for (int K=0; K<19; ++K)
		{
			float* M=Pose+12*K;
			std::fill_n(M,12,0.f);
			M[0]=M[5]=M[10]=1;
		}
		const float T=float(I)/Hz;
		Pose[7]=-.077f+.013f*std::sin(6.2831853f*T);
		Soldier.Pos={-125.f+.06f*T,0,230.f+.032f*T};
		Soldier.Pos.Y=HeightAt(Soldier.Pos.X,Soldier.Pos.Z);
		Soldier.Yaw=std::remainder(Yaw+.37f*T,6.2831853f);
		Feet.Step(Soldier,1.f/Hz);
		const FContact::FBasis Space(Soldier);
		for (int Side=0; Side<2; ++Side)
		{
			const int J=8+Side*6;
			const float S=Side ? -1.f : 1.f;
			const FVec A{.1f*S,.95f,0}, B{.115f*S,.52f,.015f}, C{.12f*S,.095f,-.02f};
			auto Point=[&](int K,FVec V){ return FContact::Joint(Pose,K,V); };
			CHECK((Point(0,A)-Point(J,A)).Length()<.00001f);
			CHECK((Point(J,B)-Point(J+1,B)).Length()<.00001f);
			CHECK((Point(J+1,C)-Point(J+2,C)).Length()<.00001f);
			CHECK(std::abs((Point(0,A)-Point(J,B)).Length()-(A-B).Length())<.00001f);
			CHECK(std::abs((Point(J,B)-Point(J+2,C)).Length()-(B-C).Length())<.00001f);
			const FVec Boot=Space.World(Point(J+2,C));
			if (!I) Start[Side]=Boot;
			CHECK(std::hypot(Boot.X-Start[Side].X,Boot.Z-Start[Side].Z)<.0001f);
			for (int End=0; End<2; ++End)
			{
				const float Z=End ? .178f : -.067f;
				const FVec P=Space.World(Point(J+2,C+FVec{0,-.095f,Z}));
				CHECK(std::abs(P.Y-HeightAt(P.X,P.Z))<.003f);
				// A fixed ankle alone still permits the toe to slide
				// several centimetres on a modest turn.
				if (!I) Sole[Side][End]=P;
				CHECK((P-Sole[Side][End]).Length()<.0005f);
			}
		}
	}
}

static void TurnTest(int Hz)
{
	FFootwork Feet;
	float M[19*12]={};
	FCombatant A{2,Bow,0,{-125,HeightAt(-125,-100),-100},0,1,M};
	bool Lifted=false;
	FVec Last[2];
	for (int I=0; I<=2*Hz; ++I)
	{
		A.Yaw=std::min(1.f,float(I)/Hz)*3.14f;
		for (int J=0; J<19; ++J)
		{
			std::fill_n(M+12*J,12,0.f);
			M[12*J]=M[12*J+5]=M[12*J+10]=1.f;
		}
		M[7]=-.085f;
		Feet.Step(A,1.f/Hz);
		CHECK(Feet.Feet[0].Pivot==0 || Feet.Feet[1].Pivot==0);
		for (int K=0; K<2; ++K)
		{
			const FVec Boot=FContact::FBasis(A).World(FContact::Joint(M,10+K*6,{K ? -.12f : .12f,.095f,-.02f}));
			if (I) CHECK((Boot-Last[K]).Length()*Hz<3.8f);
			const float Height=Boot.Y-HeightAt(Boot.X,Boot.Z);
			CHECK(Height>.08f);
			if (Height>.125f) Lifted=true;
			if (I==2*Hz) CHECK(Height<.105f);
			Last[K]=Boot;
		}
	}
	CHECK(Lifted);
}

static void ResponseTest(int Hz)
{
	FResponse A,B;
	for (float Goal : {1.f,-1.f,.65f,0.f})
	{
		for (int I=0; I<Hz/4; ++I) A.Follow(Goal,8.8f,1.f/Hz);
		B.Follow(Goal,8.8f,.25f);
		CHECK(std::abs(A.Position-B.Position)<1.e-5f);
		CHECK(std::abs(A.Speed-B.Speed)<1.e-4f);
	}
	float Previous=0.f;
	for (int I=1; I<=100; ++I)
	{
		float Phase=0, Amp=I*.01f;
		AdvanceGait(Phase,Amp,3.9f*Amp/Hz,1.f/Hz,0.f,.52f);
		CHECK(Phase*Hz<=2.45f*6.284f);
		CHECK(std::abs(Phase-Previous)*Hz<1.3f);
		Previous=Phase;
	}
}

static void TestAttackVariety()
{
	FBattle B(948, .25f);
	std::vector<int> Previous(B.Count,-1);
	std::vector<EAct> Last(B.Count,EAct::Ready);
	int Used[10]={}, Guards[4]={}, Heavy=0, Light=0;
	for (int Step=0; Step<360*30; ++Step)
	{
		B.Step(1.f/30.f);
		B.Events.clear();
		for (int I=0; I<B.Count; ++I)
		{
			if (Last[I]==B.Act[I]) continue;
			Last[I]=B.Act[I];
			const int Move=B.Move[I];
			if (B.Act[I]==EAct::Stagger)
			{
				if (Move) ++Heavy; else ++Light;
			}
			if (B.Act[I]==EAct::Parry) { CHECK(Move<4); ++Guards[Move]; }
			if (B.Act[I]!=EAct::Swing || Move==3) continue;
			CHECK(Move<10 && Previous[I]!=Move);
			Previous[I]=Move;
			++Used[Move];
		}
	}
	for (int Index : {0,1,2,4,5,6,7,8,9}) CHECK(Used[Index]>0);
	for (int Count : Guards) CHECK(Count>0);
	CHECK(Light && Heavy);
	std::printf("Standing attacks %d %d %d %d %d %d, shove %d, chop %d, thigh %d, guards %d %d %d %d, stagger light %d heavy %d\n",
		Used[0],Used[1],Used[2],Used[4],Used[5],Used[6],Used[7],Used[8],Used[9],Guards[0],Guards[1],Guards[2],Guards[3],Light,Heavy);
}

int main()
{
	TestAttackVariety();
	for (int Hz : {24,60,144}) { TurnTest(Hz); ResponseTest(Hz); }
	for (int Hz : {24,60,144})
		for (float Yaw : {0.f,1.4f,-2.6f,3.02f}) for (float Size : {.95f,1.05f}) PlantTest(Hz,Yaw,Size);
	TestFrontRank();
	CHECK(SlopeSpeed(.3f) < 1.f && SlopeSpeed(-.2f) > 1.f && SlopeSpeed(-2.f) < 1.f);
	float P = 0, A = 1;
	for (int N = 0; N < 42; ++N) AdvanceGait(P, A, 3.9f / 60, 1.f / 60, .2f);
	CHECK(std::abs(std::sin(P)) < .0001f && std::cos(P) > .99f);
	const float Short = DodgeDistance(30), Long = DodgeDistance(120);
	CHECK(Short > 3.f && Short < 4.5f && std::abs(Short - Long) < .18f);
	const float Walk = WalkDistance(1.f, 0.f); std::printf("Travel %.2f m straight, %.2f m diagonal, %.2f m at half stick.\n", Walk,WalkDistance(1.f,1.f),WalkDistance(.5f,0.f));
	CHECK(std::abs(WalkDistance(.5f, 0.f) / Walk - .5f) < .04f);
	CHECK(std::abs(WalkDistance(1.f, 1.f) / Walk - 1.f) < .09f);
	std::printf("Dodge travel at 30 and 120 Hz: %.3f, %.3f m\n", Short, Long);
	FBattle B(31, .01f);
	FDragon D(1);
	FFighter F(B, Heroes[0]);
	// a wagon or a tent of the camp with open ground to the west of it
	Ground::FCampItem Thing{};
	for (const auto& T : Ground::Camp())
	{
		bool bClear = T.Radius > 1.2f;
		for (float Off = T.Radius + .45f; Off < T.Radius + 3.f; Off += .1f) { float X = T.X - Off, Z = T.Z; bClear = bClear && Ground::Clear(X, Z, .35f); }
		if (bClear) { Thing = T; break; }
	}
	CHECK(Thing.Radius > 1.2f);
	F.Pos = {Thing.X - Thing.Radius - 2.6f, HeightAt(Thing.X - Thing.Radius - 2.6f, Thing.Z), Thing.Z};
	F.LookYaw = F.Yaw = 1.5707963f;
	FHeroInput In; In.Forward = 1.f;
	for (int I = 0; I < 80; ++I) F.Update(.02f, In, D);
	const float Stopped = F.Phase;
	for (int I = 0; I < 30; ++I) F.Update(.02f, In, D);
	CHECK(std::abs(Thing.X - F.Pos.X - Thing.Radius - .4f) < .06f && std::abs(F.Pos.Z - Thing.Z) < .06f && F.Phase == Stopped && F.Amp < .01f);
	In.Forward = 0.f; In.bGuard = true;
	F.Update(.02f, In, D);
	CHECK(B.OnPlayerHit(.12f, -1.f, 0.f) == EBlow::Turned);
	In.bGuard = false;
	// A parry can arrive between player updates. Consume it once even if
	// the shield button was released before the view samples the impact.
	F.Update(.02f, In, D);
	CHECK(F.bBlocked && F.GuardRecoil > 0.f);
	F.Update(.02f, In, D);
	CHECK(!F.bBlocked);
	for (int I = 2; I < 30; ++I) F.Update(.02f, In, D);
	CHECK(B.OnPlayerHit(.12f, -1.f, 0.f) == EBlow::Landed);
	F.Update(.02f, In, D);
	CHECK(F.Pos.X < -5.81f);
	// Two soldiers spawn on exactly the same point. Keep their separation finite.
	B.X[0] = B.X[1]; B.Z[0] = B.Z[1]; B.Y[0] = B.Y[1];
	for (int I = 0; I < 35; ++I) B.Step(.02f);
	CHECK(std::hypot(B.X[0]-B.X[1], B.Z[0]-B.Z[1]) > .5f);
	// Exact constant-gravity trajectory, even when the engine caps the timestep.
	B.Shoot(-100, 80, 100, 80, 8, 0, 0, 1.f, false);
	for (int I = 0; I < 20; ++I) B.Step(.05f);
	CHECK(std::abs(B.Arrows.Y[0] - (88.f - .5f * Gravity)) < .001f);
	// A crossing made at full throttle while the pilot keeps pressing down.
	D.Pos = {-100.f, 65.f, 633.f}; D.Yaw = 1.5707963f; D.Speed = 50.f;
	bool Crossed = false;
	for (int I = 0; I < 100; ++I)
	{
		D.Fly(B, .03f, D.Yaw, -.85f, 1.f, false, true);
		CHECK(D.Pos.Y >= HeightAt(D.Pos.X, D.Pos.Z) + 7.f);
		if (std::abs(D.Pos.X) < 8.f) { CHECK(D.Pos.Y >= Town::WalkY + 7.f); Crossed = true; }
	}
	CHECK(Crossed);
	std::puts("Movement, stance, contact, projectile and flight checks passed.");
}
