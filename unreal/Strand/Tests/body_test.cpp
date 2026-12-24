// How men are built, how they take a blow, and how the battle throws them.
// Compile with StrandGround.cpp, StrandHeroes.cpp, StrandSim.cpp and StrandTown.cpp, C++17 -O2.
#include "StrandRecoil.h"
#include "StrandCarriage.h"
#include <cstdio>
#include <cstdlib>

using namespace Strand;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED %d: %s\n",__LINE__,#C); std::exit(1); } } while (0)

static void Figures()
{
	float Low=9.f, High=0.f, Sum=0.f, Lean=9.f, Heavy=0.f, Men=0.f, Women=0.f, OldStoop=0.f, YoungStoop=0.f;
	int M=0, W=0, Old=0, Young=0, Same=0, Lame=0;
	constexpr int Count=21000;
	for (int I=0; I<Count; ++I)
	{
		const FFigure F=FigureOf(I), Next=FigureOf(I+1);
		const FFace& Face=Faces[FaceOf(I)];
		Low=std::min(Low,F.Tall); High=std::max(High,F.Tall); Sum+=F.Tall;
		Lean=std::min(Lean,F.Build); Heavy=std::max(Heavy,F.Build);
		if (Face.Woman) { Women+=F.Tall; ++W; } else { Men+=F.Tall; ++M; }
		if (Face.Age>.6f) { OldStoop+=F.Stoop; ++Old; }
		if (Face.Age<.2f) { YoungStoop+=F.Stoop; ++Young; }
		Same+=TallStep(F)==TallStep(Next) && BuildStep(F)==BuildStep(Next);
		Lame+=F.Limp!=0.f;
		// What the graphics card gets must come apart into the same height and build.
		const float Seed=LotOf(I,77);
		const float Stamp=StampOf(I,Seed);
		if (Seed>0.f)
		{
			CHECK(Stamp>0.f && Stamp<1.f);
			const int Code=int(std::floor(Stamp*256.f));
			CHECK(Code/16==TallStep(F) && Code%16==BuildStep(F));
			CHECK(std::abs(DrawnTall(I,Seed)-F.Tall)<.0055f);
		}
	}
	std::printf("height %.3f to %.3f, mean %.3f, men %.3f women %.3f; build %.2f to %.2f; stoop old %.2f young %.2f; %.1f%% limp; %.1f%% like the next man\n",
		Low,High,Sum/Count,Men/M,Women/W,Lean,Heavy,OldStoop/Old,YoungStoop/Young,100.f*Lame/Count,100.f*Same/Count);
	CHECK(High-Low>.12f && std::abs(Sum/Count-1.f)<.015f && Men/M>Women/W && OldStoop/Old>YoungStoop/Young+.2f && Same<Count/20);
	CHECK(StampOf(5,0.f)==0.f);
}

static void Identity(float* M) { for (int I=0; I<19*12; ++I) M[I]=I%12==0 || I%12==5 || I%12==10 ? 1.f : 0.f; }

// Where the head goes when he is struck, in his own frame, at the moment it is furthest out.
static FVec Jolt(FVec Way,float High,EMet Met,int Hz,float* Left=nullptr)
{
	FBattle B(3,.01f);
	const int I=0;
	B.Yaw[I]=.9f;
	FRecoil R;
	float M[19*12];
	FVec Best{};
	const float Dt=1.f/Hz, S=std::sin(B.Yaw[I]), C=std::cos(B.Yaw[I]);
	const FVec Rest{0,1.7f,0};
	for (int N=0; N<3*Hz; ++N)
	{
		B.Time=N*Dt;
		B.VX[I]=B.VZ[I]=0.f; B.Act[I]=EAct::Ready;
		if (N==Hz/2) B.Taken[I]={B.Time,Way.X*C+Way.Z*S,Way.Y,-Way.X*S+Way.Z*C,High,1.f,-1,Met};
		Identity(M);
		R.Step(B,I,M,Dt);
		const FVec Off=FContact::Joint(M,4,Rest)-Rest;
		if (FVec{Off.X,0,Off.Z}.Length()>FVec{Best.X,0,Best.Z}.Length()) Best=Off;
		if (N==3*Hz-1 && Left) *Left=Off.Length();
	}
	return Best;
}

static void Recoils()
{
	float Left=1.f;
	const FVec Back=Jolt({0,0,-1},1.45f,EMet::Armour,60,&Left), Side=Jolt({1,0,0},1.45f,EMet::Armour,60);
	const FVec Belly=Jolt({0,0,-1},1.07f,EMet::Armour,60), Guard=Jolt({0,0,-1},1.3f,EMet::Shield,60);
	std::printf("head: struck high %.3f back, from the right %.3f to the left, in the belly %.3f, on the shield %.3f; %.4f left after 2.5 s\n",Back.Z,Side.X,Belly.Z,Guard.Z,Left);
	CHECK(Back.Z<-.05f && Back.Z>-.5f && Side.X>.05f && Left<.004f);
	CHECK(Belly.Z>Back.Z+.05f);                       // he folds over it instead of being thrown back
	CHECK(std::abs(Guard.Z)<std::abs(Back.Z));        // the shield takes most of it
	for (int Hz : {30,120,144}) CHECK((Jolt({0,0,-1},1.45f,EMet::Armour,Hz)-Back).Length()<.03f);
}

static void Walks()
{
	// Every man's own walk stays small enough for the boots to be planted afterwards.
	FBattle B(3,.05f);
	float M[19*12], Most=0.f, Apart=0.f;
	FVec First{};
	for (int I=0; I<std::min(400,B.Count); ++I)
	{
		FCarriage C;
		B.Amp[I]=.4f; B.Act[I]=EAct::Ready;
		for (int N=0; N<60; ++N)
		{
			B.Phase[I]=N*.10472f;
			Identity(M);
			C.Step(B,I,M,1.f/60.f);
			for (int J : {10,16}) { const FVec P{J==10 ? .12f : -.12f,.095f,-.02f}; Most=std::max(Most,(FContact::Joint(M,J,P)-P).Length()); }
			const FVec Head=FContact::Joint(M,4,{0,1.7f,0});
			if (N==15) { if (!I) First=Head; Apart=std::max(Apart,(Head-First).Length()); }
		}
	}
	std::printf("walks: boots moved up to %.3f m, heads up to %.3f m apart at the same step\n",Most,Apart);
	CHECK(Most<.1f && Apart>.04f && Apart<.35f);
}

static void Thrown()
{
	FBattle B(11,.05f);
	const int Side=1, Me=int(std::find(B.Side.begin(),B.Side.end(),Side)-B.Side.begin());
	const float X=B.X[Me]+.8f, Z=B.Z[Me]+.6f;
	const FHits H=B.Fling(X,Z,6.f,8.f,.1f,0,false);
	int Out=0;
	for (int I=0; I<B.Count; ++I)
	{
		if (B.Taken[I].Force<=0.f) continue;
		CHECK(B.Side[I]==Side);
		const float A=B.X[I]-X, C=B.Z[I]-Z, L=std::hypot(A,C);
		CHECK((B.VX[I]*A+B.VZ[I]*C)>.7f*L*std::hypot(B.VX[I],B.VZ[I]));
		if (L<2.5f) CHECK(B.Act[I]==EAct::Down || B.Dead[I]>0.f);
		++Out;
	}
	std::printf("flung %d of %d struck\n",Out,H.Struck);
	CHECK(H.Struck>3 && Out==H.Struck);
	// off a horse at a gallop
	const int Rider=0;
	const float Before=B.X[Rider];
	B.Unseat(Rider,Before,B.Z[Rider],1.5707963f,9.f,0.f);
	CHECK(B.Act[Rider]==EAct::Down);
	for (int N=0; N<60; ++N) B.Step(1.f/60.f);
	std::printf("a rider slid %.2f m\n",B.X[Rider]-Before);
	CHECK(B.X[Rider]-Before>1.f && B.X[Rider]-Before<5.f);
}

// A man is thrown at the river wall, and another stands behind it.
static void Walled()
{
	FBattle B(11,.05f);
	const int Me=0, Other=1;
	float Wall=0.f, Enter=1.f;
	const float X=100.f, From=Town::WallZ(X)-12.f;
	const bool Solid=Town::Blocks(X,HeightAt(X,From)+1.2f,From,0.f,0.f,24.f,B.Open(),Enter);
	CHECK(Solid);
	Wall=From+24.f*Enter;
	auto Put=[&](int I,float Z){ B.X[I]=X; B.Z[I]=Z; B.Y[I]=HeightAt(X,Z); B.VX[I]=B.VZ[I]=0.f; B.Act[I]=EAct::Ready; };
	Put(Me,Wall-2.2f); Put(Other,Wall+4.f);
	const float Whole=B.Health[Other], Mine=B.Health[Me];
	B.Step(1.e-4f);
	B.Fling(X,Wall-3.f,9.f,10.f,.05f,1-B.Side[Me],false);
	CHECK(B.Health[Other]==Whole && B.Taken[Other].Force<=0.f);
	bool Slammed=false;
	for (int N=0; N<90; ++N)
	{
		B.Step(1.f/60.f);
		CHECK(B.Z[Me]<Wall);
		Slammed|=B.Taken[Me].DirZ<-.7f;      // the wall strikes him back
		B.Events.clear();
	}
	std::printf("thrown at a wall: stopped %.2f m from it, health %.2f to %.2f\n",Wall-B.Z[Me],Mine,B.Health[Me]);
	CHECK(Slammed && B.Health[Me]<Mine-.06f);
}

int main()
{
	Walled();
	Figures();
	Recoils();
	Walks();
	Thrown();
	std::printf("Bodies, blows, walks and throws passed.\n");
}
