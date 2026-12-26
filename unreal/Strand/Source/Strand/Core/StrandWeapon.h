#pragma once
#include "StrandSim.h"

namespace Strand
{
// Clip space, X left, Y up, Z forward. Grip and point in cm at player scale,
// sampled on joint 13 of the combat rigs at 32%, 36%, ... 64% of Attack1-3.
// The simulation can run without the renderer or the full skeletons.
struct FWeaponSweep
{
	struct FSample { FVec Grip, Tip; };
	inline static constexpr FSample Paths[6][9]={
		{ // swordsman Attack1
			{{-31,176,28},{-22,253,-33}},
			{{-28,169,44},{-27,267,35}},
			{{-24,160,61},{-24,243,114}},
			{{-22,155,67},{-18,217,144}},
			{{-18,146,74},{-4,160,171}},
			{{-14,134,74},{8,114,168}},
			{{-9,121,69},{20,78,153}},
			{{-6,115,66},{25,64,144}},
			{{-3,108,59},{31,48,129}}
		},
		{ // swordsman Attack2
			{{-55,138,23},{-136,176,65}},
			{{-48,137,40},{-115,167,105}},
			{{-38,135,57},{-80,158,143}},
			{{-32,135,64},{-59,153,157}},
			{{-22,133,73},{-16,145,171}},
			{{-12,131,74},{23,136,166}},
			{{-2,128,72},{58,127,150}},
			{{2,127,70},{72,123,140}},
			{{6,125,66},{89,118,120}}
		},
		{ // swordsman Attack3
			{{-31,132,24},{-27,140,122}},
			{{-26,133,45},{-20,141,143}},
			{{-20,133,66},{-10,142,164}},
			{{-17,133,74},{-6,143,172}},
			{{-13,133,84},{0,144,181}},
			{{-12,133,86},{1,146,183}},
			{{-12,134,85},{2,147,182}},
			{{-12,134,85},{2,147,182}},
			{{-12,134,82},{2,149,179}}
		},
		{ // spearman Attack1
			{{-34,156,18},{-14,173,229}},
			{{-32,155,36},{-10,164,247}},
			{{-30,155,53},{-5,156,264}},
			{{-29,154,61},{-3,152,271}},
			{{-27,154,69},{1,144,279}},
			{{-27,152,70},{4,137,280}},
			{{-27,150,68},{7,130,276}},
			{{-27,148,67},{9,126,274}},
			{{-27,145,62},{11,120,269}}
		},
		{ // spearman Attack2
			{{-40,112,20},{-78,107,228}},
			{{-37,113,36},{-61,113,247}},
			{{-34,114,52},{-38,121,264}},
			{{-31,114,59},{-27,124,271}},
			{{-27,116,67},{-6,131,278}},
			{{-25,118,69},{11,135,277}},
			{{-22,121,66},{26,139,272}},
			{{-20,123,64},{33,141,269}},
			{{-19,124,60},{42,144,262}}
		},
		{ // spearman Attack3
			{{-34,138,20},{-21,142,232}},
			{{-32,137,41},{-16,137,252}},
			{{-29,135,61},{-9,131,272}},
			{{-28,134,69},{-6,129,280}},
			{{-25,132,79},{-1,125,289}},
			{{-24,131,80},{2,121,290}},
			{{-23,129,79},{3,118,289}},
			{{-23,128,78},{4,117,288}},
			{{-22,127,74},{5,115,284}}
		},
	};
	struct FImpact { int Tick=0; float High=1.3f, Across=0.f, Up=-.15f; };

	int Move=0, First=0, Last=0, Count=0, Victims[2]={-1,-1};
	bool Stopped=false;
	bool Thrust() const { return Move>=2; }
	bool Advance(float Was,float Now)
	{
		// Always visit the same intermediate poses, even on a long frame.
		First=std::max(Move==1 ? 32 : 36,int(Was*100.f)+1);
		Last=std::min(Thrust() ? 56 : 64,int(Now*100.f));
		return !Stopped && First<=Last;
	}

	bool Contact(FVec Feet,int Side,bool Down,FImpact& Hit) const
	{
		const float Low=Feet.Y+(Down ? .18f : .42f), High=Feet.Y+(Down ? .28f : 1.52f);
		const float LengthScale=Side==1 && Move<3 ? .82f/.94f : 1.f;
		for (int T=First; T<=Last; ++T)
		{
			const int J=std::min(7,(T-32)/4);
			const FSample& A=Paths[Move][J];
			const FSample& B=Paths[Move][J+1];
			const float U=(T-32)*.25f-J;
			const FVec Grip=(A.Grip+(B.Grip-A.Grip)*U)*.01f;
			const FVec Edge=((A.Tip+(B.Tip-A.Tip)*U)*.01f-Grip)*LengthScale;
			// Closest point on the blade to a vertical capsule. Include either
			// rounded end when the blade passes above or below the axis.
			const FVec Gap=Feet-Grip;
			float Along=(Gap.X*Edge.X+Gap.Z*Edge.Z)/std::max(.00001f,Edge.X*Edge.X+Edge.Z*Edge.Z);
			const float Y=Grip.Y+Along*Edge.Y;
			if (Y<Low || Y>High)
				Along=(Gap.X*Edge.X+Gap.Z*Edge.Z+(std::clamp(Y,Low,High)-Grip.Y)*Edge.Y)/Edge.Dot(Edge);
			Along=std::clamp(Along,0.f,1.f);
			const FVec P=Grip+Edge*Along;
			const FVec Delta=P-FVec{Feet.X,std::clamp(P.Y,Low,High),Feet.Z};
			if (Delta.Dot(Delta)>.37f*.37f) continue;
			const FVec Travel=(B.Grip-A.Grip)*(1.f-Along)+(B.Tip-A.Tip)*Along;
			const FVec Way=Travel.Unit();
			Hit={T,std::clamp(P.Y-Feet.Y,.16f,1.8f),Thrust() ? 0.f : Way.X,Way.Y};
			return true;
		}
		return false;
	}
};
}
