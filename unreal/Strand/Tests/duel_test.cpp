// Compile with StrandHeroes.cpp, StrandSim.cpp and StrandGround.cpp, C++17 -O2.
#include "../Source/Strand/Core/StrandHeroes.h"
#include <cstdio>
#include <cstdlib>
using namespace Strand;

#define CHECK(C) do { if (!(C)) { std::printf("FAILED %d: %s\n",__LINE__,#C); std::exit(1); } } while (0)

static void Defend(int Hz)
{
	const float Dt=1.f/Hz;
	FBattle B(1,.01f);
	FFighter F(B,Heroes[0]);
	F.LookYaw=F.Yaw=Heroes[0].Side ? -1.570796f : 1.570796f;      // these checks were laid out along x
	FDragon D(1);
	FHeroInput Input;
	F.Pos={-95.f,HeightAt(-95.f,55.f),55.f};
	Input.bGuard=true;
	F.Update(Dt,Input,D);
	CHECK(B.OnPlayerHit(.1f,-1.f,0.f)==EBlow::Turned);
	CHECK(F.Health==F.Hero.Health);
	Input.bAttack=true;
	F.Update(Dt,Input,D);
	CHECK(F.Combo==1 && F.Attack>0.f);
	Input={};
	float Time=0.f;
	while (F.Attack<.48f)
	{
		F.Update(Dt,Input,D);
		Time+=Dt;
		CHECK(Time<.24f);
	}
	CHECK(Time>=.18f && Time<.183f+Dt);
	while (F.Attack<.85f) F.Update(Dt,Input,D);
	Input.bDodge=true;
	F.Update(Dt,Input,D);
	Input={};
	for (int N=0;N<Hz/6 && F.Dodging()==0.f;++N) F.Update(Dt,Input,D);
	CHECK(F.Dodging()>0.f && B.OnPlayerHit(.1f,1.f,0.f)==EBlow::Evaded);
	for (int N=0;N<Hz;++N) F.Update(Dt,Input,D);
	Input.bGuard=true;
	for (int N=0;N<Hz/2;++N) F.Update(Dt,Input,D);
	CHECK(B.OnPlayerHit(.1f,-1.f,0.f)==EBlow::Blocked);
	const float Was=F.Health;
	CHECK(B.OnPlayerHit(.1f,1.f,0.f)==EBlow::Landed);
	CHECK(std::abs(Was-F.Health-10.f)<.01f);
	CHECK(B.OnPlayerHit(.1f,0.f,0.f)==EBlow::Landed);
	Input.bGuard=false;
	F.Update(Dt,Input,D);
	Input.bGuard=true;
	F.Update(Dt,Input,D);
	// A tap, release and immediate re-press cannot chain perfect parries.
	CHECK(B.OnPlayerHit(.1f,-1.f,0.f)==EBlow::Turned);
	Input.bGuard=false;
	F.Update(Dt,Input,D);
	Input.bGuard=true;
	F.Update(Dt,Input,D);
	CHECK(B.OnPlayerHit(.1f,-1.f,0.f)==EBlow::Blocked);
}

static void Duel()
{
	FBattle B(13,.01f);
	B.PlacePlayer(-95.f,55.f,0);
	const int K=B.Initial[0];
	B.X[K]=-93.4f; B.Z[K]=55.f; B.Y[K]=HeightAt(B.X[K],B.Z[K]); B.Arm[K]=Blade;
	B.Step(.001f);
	B.Yaw[K]=1.570796f;
	for (int N=0;N<64;++N) B.Telegraph(1.570796f,1.95f,1.f,0,.16f);
	CHECK(B.Act[K]==EAct::Ready);
	B.Yaw[K]=-1.570796f;
	B.Target[K]=B.Player;
	int Dodges=0,Parries=0,Missed=0;
	for (int N=0;N<128;++N)
	{
		B.Act[K]=EAct::Ready; B.Breath[K]=1.f;
		B.Telegraph(1.570796f,1.95f,1.f,0,.16f);
		Dodges+=B.Act[K]==EAct::Dodge;
		Parries+=B.Act[K]==EAct::Parry;
		Missed+=B.Act[K]==EAct::Ready;
	}
	CHECK(Dodges>0 && Parries>0 && Missed>0);
	B.Act[K]=EAct::Parry; B.ActT[K]=.4f;
	auto Strike=[&](float Push){ return B.Arc(-95.f,55.f,1.570796f,1.95f,1.f,1.1f,0,Push); };
	CHECK(Strike(3.f).Caught && B.Health[K]==1.f && B.Poise[K]<.7f);
	CHECK(Strike(4.5f).Caught && B.Act[K]==EAct::Down);
	CHECK(Strike(3.f).Killed==1);
}

static void Projectile(int Hz)
{
	FBattle B(2,.01f);
	// At 20 Hz the first body is grazed halfway between two .643 m samples.
	const float X=-95.f,Z=55.f,Y=HeightAt(X,Z);
	const int K=B.Initial[0];
	for (int N=0;N<2;++N)
	{
		B.X[K+N]=X+1.607f+N*1.1f; B.Y[K+N]=Y; B.Z[K+N]=Z+(N ? 0.f : .4f);
		B.Act[K+N]=EAct::Stagger;
	}
	B.Shoot(X,Y+1.5f,Z,90.f,0,0,0,2.f,true);
	// The live terrain has no piers. Check a swept ground impact and a
	// clear flight across the former bridge footprint.
	const float Ground=HeightAt(-7.f,0.f);
	B.Shoot(-7.f,Ground+2.f,0,0,-90.f,0,0,2.f,true);
	B.Shoot(-7.f,Ground+15.f,0,90.f,0,0,0,2.f,true);
	for (int N=0;N<Hz/8;++N) B.Step(1.f/Hz);
	CHECK(B.Dead[K]>0.f && B.Dead[K+1]==0.f);
	CHECK(std::abs(B.Arrows.X[0]-(X+1.517f))<.002f);
	CHECK(!B.Arrows.On[1] && std::abs(B.Arrows.Y[1]-Ground)<.001f);
	CHECK(B.Arrows.On[2] && B.Arrows.X[2]>0.f);
}

// A defender can step into the line after a spear has committed. A
// soldier already on the ground cannot provide that cover.
static void Intercept(bool Prone)
{
	FBattle B(8,.01f);
	B.PlacePlayer(-95.f,55.f,1);
	int Contacts=0;
	B.OnPlayerHit=[&](float,float,float){++Contacts;return EBlow::Landed;};
	for (int K:{0,2})
	{
		B.X[K]=-95.f; B.Z[K]=K==0 ? 52.4f : 53.7f;
		B.Y[K]=HeightAt(B.X[K],B.Z[K]);
		B.Yaw[K]=0.f;
	}
	B.Act[2]=Prone ? EAct::Down : EAct::Ready;
	B.Act[0]=EAct::Swing;
	B.Arm[0]=Spear;
	B.Target[0]=B.Player;
	B.ActT[0]=.49f; B.ActRate[0]=1.5f;
	B.Step(1.f/60.f);
	CHECK(Contacts==(Prone ? 1 : 0));
}

static void BufferedCut(bool Press)
{
	FBattle B(18,.01f);
	FFighter F(B,Heroes[0]);
	F.LookYaw=F.Yaw=Heroes[0].Side ? -1.570796f : 1.570796f;      // these checks were laid out along x
	FDragon D(1);
	FHeroInput Input;
	F.Attack=.9f;
	Input.bAttack=Press;
	F.Update(1.f/60.f,Input,D);
	Input={};
	for (int N=0;N<6;++N) F.Update(1.f/60.f,Input,D);
	CHECK((F.Attack>0.f)==Press && F.Combo==int(Press));
}

int main()
{
	for (int Hz:{20,30,60,144}) { Defend(Hz); Projectile(Hz); }
	for (bool Active:{false,true}) { Intercept(Active); BufferedCut(Active); }
	Duel();
	std::puts("Directional guards, ripostes, buffered dodge, AI defences and swept arrows passed.");
}
