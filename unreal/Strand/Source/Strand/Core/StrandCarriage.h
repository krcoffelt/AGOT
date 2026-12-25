#pragma once
#include "StrandBearing.h"
#include "StrandFigure.h"

namespace Strand
{
// A man's own way of standing and walking, laid over the shared clips: a stoop, a roll of the hips, a spring in the step, feet
// turned out, shoulders that swing, a leg he favours. It fades while he fights for his life and is gone when he falls.
struct FCarriage
{
	float Share=0.f;
	FFigure Figure;
	int Man=-1;

	void Step(const FBattle& B,int I,float* M,float Dt)
	{
		if (Man!=I) { Figure=FigureOf(I); Man=I; Share=1.f; }
		const EAct Act=B.Act[I];
		const float Want=Act==EAct::Ready ? 1.f : Act==EAct::Loose || Act==EAct::Rise ? .35f : .2f;
		Share+=(Want-Share)*(1.f-std::exp(-7.f*Dt));
		// Phase runs once for two steps. The left foot is in the middle of its stance a quarter of the way through.
		const float Amp=std::clamp(B.Amp[I],0.f,1.f), Walk=std::clamp(Amp*2.4f,0.f,1.f)*Share, Run=std::clamp((Amp-.6f)*2.8f,0.f,1.f);
		const float P=B.Phase[I]-1.5707963f, Beat=std::cos(P), Lag=std::cos(P-.55f), Twice=std::cos(2.f*P);
		const FFigure& F=Figure;
		const int Last=B.Arm[I]==Bow ? 19 : 17;

		// Weight goes over the standing leg. A lame leg is left again as soon as it can be, and the body dips on to it.
		const float Lame=std::abs(F.Limp), On=std::max(0.f,F.Limp>0.f ? Beat : -Beat);
		const FVec Shift{(.008f+.026f*F.Sway)*Beat*Walk*(1.f-.5f*Run), ((.004f+.013f*F.Spring)*(1.f+.7f*Run)*Twice-.026f*Lame*On)*Walk-.012f*F.Stoop*Share, 0};
		for (int J=0; J<Last; ++J) { float* R=M+12*J; R[3]+=Shift.X; R[7]+=Shift.Y; R[11]+=Shift.Z; }

		// The hips roll and turn. The legs stay under them: footwork plants the boots again afterwards.
		const FVec Belt=FContact::Joint(M,0,{0,1.f,0});
		const FVec Hips{0,.07f*F.Swagger*std::sin(P)*Walk,((.02f+.055f*F.Sway)*Beat+.05f*F.Limp*On)*Walk};
		FBearing::Turn(M,0,Belt,Hips);
		const FVec Waist=FContact::Joint(M,1,{0,1.09f,0});
		// Into a run each leans his own way, and further as his breath goes.
		const float Bent=(.16f*F.Stoop-.045f*F.Swagger+Run*(.19f*(F.Bow-.45f)+.10f*(1.f-std::clamp(B.Breath[I],0.f,1.f))))*Share;
		const FVec Back{Bent,-(.03f+.13f*F.Swagger)*std::sin(P-.3f)*Walk,-((.012f+.04f*F.Sway)*Lag+.045f*F.Limp*On)*Walk};
		FBearing::Turn(M,1,Waist,Back*.5f);
		for (int J=2; J<Last; ++J) if (J<8 || (J>10 && J<14) || J>16) FBearing::Turn(M,J,Waist,Back);
		// He still looks where he is going.
		FBearing::Turn(M,4,FContact::Joint(M,4,{0,1.545f,-.009f}),FVec{-Bent*.8f,-Back.Y*.85f,-Back.Z*.6f});

		// Feet turned out from the hip.
		const float Out=(.02f+.2f*F.Splay)*Share*(1.f-.6f*Run);
		for (int S=0; S<2; ++S)
		{
			const int J=S ? 14 : 8;
			const FVec Hip=FContact::Joint(M,J,{S ? -.1f : .1f,.95f,0}), Ankle=FContact::Joint(M,J+2,{S ? -.12f : .12f,.095f,-.02f});
			const FVec Leg=(Hip-Ankle).Unit()*(S ? -Out : Out);
			for (int K=J; K<=J+2; ++K) FBearing::Turn(M,K,Hip,Leg);
		}
		if (B.Arm[I]==Bow) return;
		// The arms swing from the shoulder, the weapon arm more freely than the one under the shield.
		const float Swing=(.04f+.16f*F.Swagger+.26f*F.Pump*Run)*Walk*std::sin(P-.2f)*(B.Ready[I]>.5f ? .35f : 1.f);
		const FVec L=FContact::Joint(M,5,{.195f,1.445f,-.005f}), R=FContact::Joint(M,11,{-.195f,1.445f,-.005f});
		for (int J=5; J<=7; ++J) FBearing::Turn(M,J,L,{-.45f*Swing,0,0});
		for (int J=11; J<=13; ++J) FBearing::Turn(M,J,R,{Swing,0,0});
	}
};
}
