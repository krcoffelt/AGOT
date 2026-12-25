// The arrow goes where the player looks, from either camera, and the archer's bow points the way the arrow goes.
#include "StrandHeroes.h"
#include "StrandBearing.h"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>
using namespace Strand;
#define CHECK(x) do {if(!(x)) {std::printf("FAIL line %d %s\n",__LINE__,#x);return 1;}} while(0)
int main(int argc,char** argv)
{
	int Archer=-1;
	for (int I=0; I<7; ++I) if (Heroes[I].Kind==EHeroKind::Bow && Archer<0) Archer=I;
	CHECK(Archer>=0);
	int Shots=0, Good=0; float Worst=0, Sum=0;
	for (int Third=0; Third<2; ++Third) for (float Pitch : {-.30f,-.12f,-.05f,-.015f}) for (float Turn : {-.6f,0.f,.5f})
	{
		FBattle B(5,.02f);
		FFighter F(B,Heroes[Archer]);
		FDragon Foe(1-Heroes[Archer].Side);
		Foe.Pos={0,900,-2000};
		FHeroInput In; In.LookPitch=Pitch-F.LookPitch; In.LookYaw=Turn;
		F.Update(.016f,In,Foe);
		In.LookPitch=In.LookYaw=0; In.bAttack=true;
		for (int I=0; I<200; ++I) F.Update(.016f,In,Foe);
		CHECK(F.Draw>=1.f);
		const FVec D=Heading(F.LookYaw,F.LookPitch);
		const float S=std::sin(F.LookYaw), C=std::cos(F.LookYaw);
		In.View=D; In.bEye=true;
		In.Eye=Third ? F.Pos-D*4.7f+FVec{-C*.62f,1.79f,S*.62f} : F.Pos+FVec{0,1.65f,0};
		const float Past=std::max(0.f,(F.Pos-In.Eye).Dot(D))+.5f;
		const FVec Spot=In.Eye+D*(Past+B.Sight(In.Eye+D*Past,D,240.f,F.Hero.Side));
		if ((Spot-In.Eye).Length()>200.f) continue;      // looking at the sky
		In.bAttack=false;
		const int Which=B.Arrows.Next;
		B.Events.clear();
		F.Update(.016f,In,Foe);
		CHECK(F.bLoosed && B.Arrows.On[Which]);
		const FVec Way=FVec{B.Arrows.VX[Which],B.Arrows.VY[Which],B.Arrows.VZ[Which]};
		for (int I=0; I<400 && B.Arrows.On[Which]; ++I) B.Step(1.f/60);
		const FVec End{B.Arrows.X[Which],B.Arrows.Y[Which],B.Arrows.Z[Which]};
		// Along a grazing slope a hand's breadth of height is metres of ground, so measure across the line of sight.
		const FVec Off=(End-In.Eye)-D*(End-In.Eye).Dot(D);
		const float Miss=Off.Length();
		++Shots; Sum+=Miss; Worst=std::max(Worst,Miss); Good+=Miss<.25f;
		if (Miss>=.25f) std::printf("third %d pitch %.3f turn %.1f at %.0f m: %.2f m off\n",Third,Pitch,Turn,(Spot-In.Eye).Length(),Miss);
		CHECK(Way.Length()>80.f);
	}
	std::printf("%d shots, %d within 25 cm of the reticle, mean %.3f, worst %.2f m\n",Shots,Good,Sum/Shots,Worst);
	CHECK(Shots>=16 && Good>=Shots*9/10);

	// The baked draw: straight ahead when it is full, and tilted by the angle he looks up or down.
	CHECK(argc>1);
	for (const char* Name : {"wardens","levy"})
	{
		std::ifstream File(std::string(argv[1])+Name+"_archer_combat.sanim",std::ios::binary);
		std::vector<char> Raw((std::istreambuf_iterator<char>(File)),{});
		std::uint32_t Head[4]; std::memcpy(Head,Raw.data(),16);
		int First=-1, Last=-1;
		for (std::uint32_t I=0; I<Head[2]; ++I)
		{
			char Clip[17]={}; std::uint32_t Rows[2];
			std::memcpy(Clip,Raw.data()+16+28*I,16); std::memcpy(Rows,Raw.data()+32+28*I,8);
			if (std::string(Clip)=="Shoot") { First=int(Rows[0]); Last=int(Rows[1]); }
		}
		CHECK(First>=0 && Head[1]==19);
		const auto* Poses=reinterpret_cast<const float*>(Raw.data()+16+28*Head[2]);
		float M[19*12];
		for (float Rise : {0.f,.4f,-.4f})
		{
			std::memcpy(M,Poses+std::size_t(First+int(.6f*(Last-First)))*19*12,sizeof M);
			FBearing::Raise(M,19,Rise);
			const FVec Shaft{M[18*12+2],M[18*12+6],M[18*12+10]};
			CHECK(std::abs(std::atan2(Shaft.Y,Shaft.Z)-Rise)<.04f && std::abs(Shaft.X)<.03f);
		}
		// The drawing arm keeps out of the chest from the first frame to the last.
		float Near=9;
		for (int Row=First; Row<=Last; ++Row)
		{
			std::memcpy(M,Poses+std::size_t(Row)*19*12,sizeof M);
			const FVec E=FContact::Joint(M,12,{-.35929313f,1.2184327f,-.02f}), W=FContact::Joint(M,13,{-.49083725f,1.0131373f,.015f});
			for (float T : {.35f,.7f,1.f})
			{
				const FVec P=E+(W-E)*T-FVec{M[2*12+3],M[2*12+7],M[2*12+11]};
				const FVec L{P.X*M[24]+P.Y*M[28]+P.Z*M[32],P.X*M[25]+P.Y*M[29]+P.Z*M[33],P.X*M[26]+P.Y*M[30]+P.Z*M[34]};
				if (L.Y>.93f && L.Y<1.46f) Near=std::min(Near,std::hypot(L.X/.235f,L.Z/.185f));
			}
		}
		std::printf("%s: the arm stays %.2f body radii from the middle of the chest\n",Name,Near);
		CHECK(Near>.97f);
	}
	return 0;
}
