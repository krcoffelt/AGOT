// The left hand of a man who fights without a shield. Everything that is laid over his clip moves the weapon with the right arm:
// recoil, a second rank lifting its spears, blades that meet. This closes his other fist round the shaft again afterwards.
#pragma once
#include "StrandClimb.h"

namespace Strand
{
struct FGrasp
{
	using F=FContact;
	float Way[12]={1,0,0,0, 0,1,0,0, 0,0,1,0};      // the left glove as the right one sees it
	float Hold=0.f;                                  // 0 lets the arm hang, 1 is a closed fist on the shaft

	static FVec Shaft(int Role) { return Role==Spear ? FVec{0,0,1} : FVec{0,.21486f,.97665f}; }
	static FVec Fist(int Role) { return Role==Spear ? FVec{-.54f,.936f,.015f} : FVec{-.5357f,.9431f,.0463f}; }
	// How far the middle of the left fist is from the line of the shaft, and how far along it from the right one.
	static float Off(const float* M,int Role,float* Along=nullptr)
	{
		const FVec R=Fist(Role), D=F::Joint(M,7,{-R.X,R.Y,R.Z})-F::Joint(M,13,R), N=Axis(M,Role);
		const float A=D.Dot(N);
		if (Along) *Along=A;
		return (D-N*A).Length();
	}
	static FVec Axis(const float* M,int Role) { return (F::Joint(M,13,Shaft(Role))-F::Joint(M,13,{})).Unit(); }

	// Look at the clip's own pose, before anything is laid over it. Dt 0 takes it as it is.
	void Read(const float* M,int Role,float Dt,bool Free=false)
	{
		const float* L=M+12*7; const float* R=M+12*13;
		const float U=std::clamp((.13f-Off(M,Role))/.09f,0.f,1.f), Want=Free ? 0.f : U*U*(3.f-2.f*U);
		const float K=Dt>0.f && Hold>.001f ? 1.f-std::exp(-26.f*Dt) : 1.f;
		for (int C=0; C<4; ++C)
		{
			const float Point=C==3 ? 1.f : 0.f;
			const FVec D{L[C]-Point*R[3],L[4+C]-Point*R[7],L[8+C]-Point*R[11]};
			for (int A=0; A<3; ++A) { float& W=Way[4*A+C]; W+=(R[A]*D.X+R[4+A]*D.Y+R[8+A]*D.Z-W)*K; }
		}
		Hold=Dt>0.f ? Hold+(Want-Hold)*(1.f-std::exp(-15.f*Dt)) : Want;
	}
	// Put the fist back where it belongs on the shaft and let the arm follow. A spear slides through a hand that cannot reach.
	void Keep(float* M,int Role) const
	{
		if (Hold<.004f) return;
		const float* R=M+12*13;
		FVec Col[4];
		for (int C=0; C<4; ++C)
		{
			const FVec V{Way[C],Way[4+C],Way[8+C]};
			const float Point=C==3 ? 1.f : 0.f;
			Col[C]={R[0]*V.X+R[1]*V.Y+R[2]*V.Z+Point*R[3],R[4]*V.X+R[5]*V.Y+R[6]*V.Z+Point*R[7],R[8]*V.X+R[9]*V.Y+R[10]*V.Z+Point*R[11]};
		}
		const float* Now=M+12*7;
		for (int C=0; C<3; ++C) Col[C]=FClimb::Mix({Now[C],Now[4+C],Now[8+C]},Col[C],Hold);
		FClimb::FTurn Turn;
		Turn.X=Col[0].Unit(); Turn.Z=(Col[2]-Turn.X*Col[2].Dot(Turn.X)).Unit(); Turn.Y=F::Cross(Turn.Z,Turn.X);
		const FVec Sh=FClimb::Shoulder,El=FClimb::Elbow,Wr=FClimb::Wrist;
		const FVec Was=F::Joint(M,7,Wr), Bent=F::Joint(M,6,El), Root=F::Joint(M,2,Sh);
		const FVec Rest{Way[0]*Wr.X+Way[1]*Wr.Y+Way[2]*Wr.Z+Way[3],Way[4]*Wr.X+Way[5]*Wr.Y+Way[6]*Wr.Z+Way[7],Way[8]*Wr.X+Way[9]*Wr.Y+Way[10]*Wr.Z+Way[11]};
		FVec Goal=F::Joint(M,13,Rest);
		const float A=(El-Sh).Length(),B=(Wr-El).Length(),Reach=A+B-.004f;
		if (Role==Spear && F::Square(Goal-Root)>Reach*Reach)
		{
			// The nearest place on the shaft within his reach, but not through his other hand.
			const FVec N=Axis(M,Role), D=Goal-Root;
			const float Half=D.Dot(N), Deep=Half*Half-F::Square(D)+Reach*Reach;
			float Along; Off(M,Role,&Along);
			const float Back=Half-std::sqrt(std::max(0.f,Deep));
			if (Half>0.f) Goal=Goal-N*std::clamp(Back,0.f,std::max(0.f,Along-.11f));
		}
		Goal=Root+F::Limit(FClimb::Mix(Was,Goal,Hold)-Root,Reach);
		const FVec Hinge=F::Bend(Root,Goal,Bent-Root,A,B);
		F::Fit(M,5,Sh,El,Root,Hinge);
		F::Fit(M,6,El,Wr,Hinge,Goal);
		FClimb::Put(M,7,Wr,Goal,Turn);
	}
};
}
