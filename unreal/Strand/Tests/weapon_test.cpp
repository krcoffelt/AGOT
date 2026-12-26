#include "../Source/Strand/Core/StrandHeroes.h"
#include <cstdio>
#include <cstdlib>
using namespace Strand;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED %d: %s\n",__LINE__,#C); std::exit(1); } } while (0)

static void Geometry()
{
	for (int Side:{0,1}) for (int Move=0;Move<6;++Move)
	{
		FWeaponSweep W;
		W.Move=Move;
		CHECK(W.Advance(0.f,1.f));
		FWeaponSweep::FImpact H;
		const float Far=Move<3 ? 1.55f : 2.65f;
		CHECK(W.Contact({0,0,Far},Side,false,H));
		if (Move==0) CHECK(H.Up<-.4f && H.High>1.4f);
		if (Move==1) CHECK(H.Across>.65f);
		CHECK(!W.Contact({0,3,Far},Side,false,H));
		CHECK(!W.Contact({1.3f,0,Far},Side,false,H));
		if (Move!=1) CHECK(!W.Contact({.68f,0,Far},Side,false,H));
		CHECK(!W.Contact({0,0,-Far},Side,false,H));
		CHECK(W.Contact({-.94f,0,1.24f},Side,false,H)==(Move==1));
	}
}

static void Cut(int Hz,bool Parry)
{
	FBattle B(13,.01f);
	B.PlacePlayer(-95,55,0);
	const int K=B.Initial[0];
	for (int I:{K,K+1})
	{
		B.X[I]=-95.f+(I==K ? -.78f : .5f);
		B.Z[I]=56.35f;
		B.Y[I]=B.Y[B.Player];
		B.Arm[I]=Blade;
	}
	B.Step(.001f);
	B.Act[K]=Parry ? EAct::Parry : EAct::Ready;
	B.Yaw[K]=3.14159f; B.ActT[K]=.4f;
	FWeaponSweep W;
	W.Move=1;
	const int Frames=Hz/2;
	for (int I=0;I<Frames;++I)
		if (W.Advance(float(I)/Frames,float(I+1)/Frames))
			B.Arc(-95,55,0,1.95f,1.05f,.5f,0,3.f,&W);
	CHECK(W.Stopped && W.Count==(Parry ? 1 : 2));
	CHECK(W.Victims[0]==K);
	CHECK(std::abs(B.Health[K]-(Parry ? 1.f : .5f))<.001f);
	CHECK(std::abs(B.Health[K+1]-(Parry ? 1.f : .71f))<.001f);
	CHECK(B.Taken[K].By==B.Player);
	if (!Parry) CHECK(B.Taken[K+1].DirX>.5f);
}

static void Thrust(int Hz,float Offset,bool Screen)
{
	FBattle B(23,.01f);
	FFighter F(B,Heroes[1]);
	F.Pos={-95,HeightAt(-95,55),55};
	F.LookYaw=F.Yaw=0.f;
	B.PlacePlayer(-95,55,0);
	const int K=B.Initial[0];
	for (int I:{K,0})
	{
		B.X[I]=-95+Offset;
		B.Z[I]=I==K ? 57.65f : Screen ? 56.55f : 65.f;
		B.Y[I]=F.Pos.Y;
		B.Yaw[I]=0.f;
	}
	B.Step(.001f);
	FDragon D(1);
	FHeroInput Input;
	int Landed=0;
	for (int I=0;I<Hz;++I)
	{
		Input.bAttack=I==0;
		F.Update(1.f/Hz,Input,D);
		Landed+=F.bLanded;
	}
	CHECK(Landed==int(!Screen && Offset==0.f));
	CHECK(F.LastHits.Struck==Landed && B.Health[0]==1.f);
}

static void Incoming(bool Parry,bool Sidestep)
{
	FBattle B(8,.01f);
	FFighter F(B,Heroes[4]);
	FDragon D(0);
	F.Pos={-95,HeightAt(-95,55),55};
	F.LookYaw=F.Yaw=3.14159f;
	FHeroInput Input;
	Input.bGuard=Parry;
	F.Update(1.f/60.f,Input,D);
	B.X[0]=F.Pos.X+(Sidestep ? .8f : 0.f);
	B.Z[0]=F.Pos.Z-2.6f;
	B.Y[0]=F.Pos.Y;
	B.Yaw[0]=0.f;
	B.Act[0]=EAct::Swing;
	B.Arm[0]=Spear;
	B.Move[0]=0;
	B.Target[0]=B.Player;
	B.ActT[0]=.49f;
	B.ActRate[0]=1.5f;
	B.Step(1.f/60.f);
	const FTaken& Hit=B.Taken[B.Player];
	if (Sidestep) CHECK(Hit.By==-1 && F.Health==F.Hero.Health);
	else if (Parry)
	{
		CHECK(Hit.Met==EMet::Shield && F.Health==F.Hero.Health && F.RiposteTime()>0.f);
		CHECK(B.Taken[0].Met==EMet::Weapon && B.Taken[0].By==B.Player && B.VZ[0]<0.f);
	}
	else CHECK(Hit.By==0 && Hit.Met==EMet::Flesh && Hit.DirZ>.9f && F.Health<F.Hero.Health);
}

static void Exhaust(int Hz)
{
	FBattle B(4,.01f);
	FFighter F(B,Heroes[0]);
	FDragon D(1);
	FHeroInput Input;
	Input.bGuard=true;
	F.LookYaw=0.f;
	for (int I=0;I<Hz/2;++I) F.Update(1.f/Hz,Input,D);
	F.Stamina=.08f;
	CHECK(B.OnPlayerHit(.05f,0,-1)==EBlow::Blocked);
	CHECK(B.OnPlayerHit(.12f,0,-1)==EBlow::Landed);
	CHECK(F.GuardBreak>0.f && !F.bBlocked && F.RiposteTime()==0.f);
	for (int I=0;I<Hz/3;++I) F.Update(1.f/Hz,Input,D);
	CHECK(F.Guard==0.f && F.GuardBreak>0.f);
	for (int I=0;I<Hz/3;++I) F.Update(1.f/Hz,Input,D);
	CHECK(F.GuardBreak==0.f && B.OnPlayerHit(.1f,0,-1)==EBlow::Blocked);
}

int main()
{
	Geometry();
	Incoming(false,false); Incoming(true,false); Incoming(false,true);
	for (int Hz:{20,30,60,144})
	{
		Cut(Hz,false); Cut(Hz,true);
		Thrust(Hz,0,false); Thrust(Hz,.68f,false); Thrust(Hz,0,true);
		Exhaust(Hz);
		std::printf("%d Hz passed weapon contact, guard stops, interception and recovery\n",Hz);
	}
}
