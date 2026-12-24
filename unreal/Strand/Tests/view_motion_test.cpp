// C++17 with StrandSim, StrandHeroes and StrandGround. Pass the StrandData/ directory.
#include "../Source/Strand/Core/StrandViewMotion.h"
#include <cassert>
#include <cstdio>
#include <fstream>
#include <memory>
#include <string>
#include <vector>
using namespace Strand;
using Pose=std::array<float,92*12>;
using V=FViewMotion;

struct FClip { char Name[16]; unsigned A,B; float Duration; };
struct FBank
{
	std::vector<FClip> Clips;
	std::vector<Pose> Frames;
	explicit FBank(const std::string& File)
	{
		std::ifstream S(File,std::ios::binary);
		unsigned H[4];
		S.read(reinterpret_cast<char*>(H),16);
		assert(S && H[1]==92);
		Clips.resize(H[2]); Frames.resize(H[3]);
		S.read(reinterpret_cast<char*>(Clips.data()),Clips.size()*sizeof(FClip));
		S.read(reinterpret_cast<char*>(Frames.data()),Frames.size()*sizeof(Pose));
		assert(S);
	}
};

static void CheckCuts(const FBank& Bank,FFighter& F)
{
	const FVec Tip=V::Wrist+FVec{-.04466f,-.06993f,.024f}+FVec{0,.22f,1}.Unit()*(F.Hero.Side ? .82f : .94f);
	for (int Combo=0; Combo<3; ++Combo)
	{
		float MaxSpeed=0, MaxElbow=0, MaxOffset=0;
		for (auto& Clip:Bank.Clips)
		{
			const std::string Name=Clip.Name;
			if (Name!="Run" && Name!="Walk" && Name!="Idle") continue;
			for (unsigned Row=Clip.A; Row<=Clip.B; ++Row)
			{
				const auto& Base=Bank.Frames[Row];
				const auto W=FContact::Joint(Base.data(),13,V::Wrist);
				const float Finger=(FContact::Joint(Base.data(),51,V::Wrist)-W).Length();
				FVec Prev{}, El{};
				for (int I=0; I<=200; ++I)
				{
					auto M=Base;
					V::Cut(M.data(),Combo,I/200.f);
					const auto Hand=FContact::Joint(M.data(),13,V::Wrist);
					const auto End=FContact::Joint(M.data(),13,Tip);
					const auto E=FContact::Joint(M.data(),12,V::Elbow);
					const auto Palm=FContact::Joint(M.data(),13,V::Wrist+(V::Wrist-V::Elbow))-Hand;
					assert(Palm.Unit().Dot((Hand-E).Unit())>std::cos(1.081f));
					assert((Hand-FContact::Joint(M.data(),12,V::Wrist)).Length()<.0001f);
					assert((E-FContact::Joint(M.data(),11,V::Elbow)).Length()<.0001f);
					assert(std::abs((FContact::Joint(M.data(),51,V::Wrist)-Hand).Length()-Finger)<.0001f);
					// Fit an independent forearm from the palm frame. Most
					// pronation should already be in the sleeve.
					auto R=M;
					std::copy_n(R.data()+13*12,12,R.data()+12*12);
					FContact::Fit(R.data(),12,V::Elbow,V::Wrist,E,Hand);
					const auto Outer=V::Elbow+FContact::Cross(V::Wrist-V::Elbow,{0,0,1}).Unit();
					assert((FContact::Joint(R.data(),12,Outer)-E).Dot(FContact::Joint(M.data(),12,Outer)-E)>.84f);
					if (I==96)
					{
						MaxOffset=std::max(MaxOffset,std::abs(End.X));
						assert(End.Z>1.2f && End.Y>1.32f && End.Y<1.68f);
					}
					if (I>0)
					{
						MaxSpeed=std::max(MaxSpeed,(End-Prev).Length()*200/F.Hero.Swing);
						MaxElbow=std::max(MaxElbow,(E-El).Length()*200/F.Hero.Swing);
					}
					Prev=End;
					El=E;
				}
			}
		}
		std::printf("side %d cut %d peak tip %.1f m/s elbow %.1f m/s offset %.3f m\n",F.Hero.Side,Combo,MaxSpeed,MaxElbow,MaxOffset);
		assert(MaxSpeed>5.f && MaxSpeed<23.f && MaxElbow<8.f && MaxOffset<.065f);
	}
}

int main(int Argc,char** Argv)
{
	std::setbuf(stdout,nullptr);
	assert(Argc==2);
	auto Battle=std::make_unique<FBattle>();
	for (int I : {0,1,2,4,5,6})
	{
		FFighter F(*Battle,Heroes[I]);
		const bool Arch=F.Hero.Kind==EHeroKind::Bow, Sword=F.Hero.Kind==EHeroKind::Blade;
		const FBank Bank(std::string(Argv[1])+(F.Hero.Side ? "levy_" : "wardens_")+
			(Arch ? "archer" : Sword ? "swordsman" : "spearman")+"_close.sanim");
		if (Sword) CheckCuts(Bank,F);
		for (int Hz : {30,60,144})
		{
			V Motion;
			const int Hand=Arch ? 17 : 13, Other=Arch ? 29 : 47;
			const FVec At=Arch ? FVec{} : V::Wrist;
			for (const auto& Row:Bank.Frames)
			{
				auto M=Row;
				auto Distance=[&](){return (FContact::Joint(M.data(),Hand,At)-FContact::Joint(M.data(),Other,At)).Length();};
				const float Before=Distance();
				F.bLanded=!Arch;
				F.bLoosed=Arch;
				F.bBlocked=!Arch;
				Motion.Step(M.data(),F,1.f/Hz,std::remainder(Motion.Time*3.f,6.2831853f),.1f);
				assert(std::abs(Distance()-Before)<.0001f);
				assert(std::abs(Motion.Yaw.Position)<.12f);
			}
		}
	}
}
