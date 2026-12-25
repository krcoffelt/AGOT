// Compile with StrandGround.cpp, StrandHeroes.cpp and StrandSim.cpp.
#include "../Source/Strand/Core/StrandExpressions.h"
#include "../Source/Strand/Core/StrandGroom.h"
#include "../Source/Strand/Core/StrandBearing.h"
#include <cstdio>
#include <cassert>
using namespace Strand;

int main()
{
	FBattle Battle(917);
	Battle.Seed[0]=.47f;
	Battle.Target[0]=Battle.Player;
	Battle.Ready[0]=1;
	Battle.Breath[0]=.28f;
	float FirstJaw=0;
	for (int Hz : {24,30,60,120,144})
	{
		FExpression Face;
		FGroom Hair;
		FBearing Bearing;
		float Jaw=0, Closure=0, Gaze=0, HairTip=0, BeardTip=0;
		for (int I=0; I<8*Hz; ++I)
		{
			Battle.Act[0]=EAct(I/Hz);
			Battle.ActT[0]=float(I%Hz)/Hz;
			Battle.Dead[0]=0;
			Battle.Yaw[0]=.44f*std::sin(4.f*I/Hz);
			float Mat[64*12]={};
			for (int J=0; J<64; ++J)
				for (int K=0; K<3; ++K) Mat[12*J+K*5]=1;
			const float Impact=(Battle.Act[0]==EAct::Stagger && I%Hz==0) ? 1.f : 0.f;
			Bearing.Step(Battle,0,Mat,float(I)/Hz,1.f/Hz,Impact);
			const FGroom::Frame Head(Mat+12*4);
			assert(std::abs(Head.Z.Length()-1.f)<.00001f);
			Face.Step(Mat,1.f/Hz,Battle,0,Impact,float(I)/Hz);
			Hair.Step(Mat,1.f/Hz,Battle,0,Impact,float(I)/Hz);
			for (float X : Mat) assert(std::isfinite(X));
			Jaw=std::max(Jaw,Face.Jaw);
			// Measure local facial motion independently of leaning or tracking.
			const FGroom::Frame Upper(Mat+12*28), Lower(Mat+12*30), Eye(Mat+12*32);
			Closure=std::max(Closure,(Lower.P-Upper.P).Dot(Head.Y));
			Gaze=std::max(Gaze,std::abs((Eye.P-Head.P).Dot(Head.X)));
			HairTip=std::max(HairTip,Hair.State[2].Tip.Angle.Length());
			BeardTip=std::max(BeardTip,Hair.State[8].Tip.Angle.Length());
			const FGroom::Frame Root(Mat+40*12);
			const FVec Pivot{.083f*std::sin(1.39f),1.657f,.088f*std::cos(1.39f)-.012f};
			assert((Root.Point(Pivot)-Head.Point(Pivot)).Length()<1.e-5f);
		}
		std::printf("%d Hz jaw %.4f closure %.6f gaze %.6f tips %.4f %.4f\n",
			Hz,Jaw,Closure,Gaze,HairTip,BeardTip);
		assert(Jaw>.56f && Closure>.0072f && Gaze<.0022f);
		assert(HairTip>.01f && HairTip<.6f && BeardTip>.01f && BeardTip<.5f);
		if (!FirstJaw) FirstJaw=Jaw;
		assert(std::abs(Jaw-FirstJaw)<.01f);
	}
}
