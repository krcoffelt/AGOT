// Secondary motion for the portrait palette. Bind space is metres, Y up.
// Each clump has a hinged root and a following tip. Store only the dynamic
// state. Bind pivots and spring rates are common to all of the soldiers.
#pragma once
#include "StrandHeroes.h"
#include <algorithm>
#include <array>

namespace Strand
{
struct FGroom
{
	struct Spring
	{
		FVec Angle{}, Rate{};
		void Integrate(FVec Goal, float Frequency, float Dt)
		{
			// Small angles in the head's XZ plane. Positive Z swings forward.
			Rate=Rate+((Goal-Angle)*Frequency-Rate*1.29f)*(Dt*Frequency);
			Angle=Angle+Rate*Dt;
		}
	};
	struct Lock
	{
		FVec Offset{}, Velocity{};
		Spring Root, Tip;
	};
	std::array<Lock,13> State{};
	bool Active=false;
	float LastImpact=0.f;

	struct Frame
	{
		FVec X,Y,Z,P;
		explicit Frame(const float* M)
			: X{M[0],M[4],M[8]}, Y{M[1],M[5],M[9]}, Z{M[2],M[6],M[10]}, P{M[3],M[7],M[11]} {}
		FVec Rotate(FVec V) const { return X*V.X+Y*V.Y+Z*V.Z; }
		FVec Point(FVec V) const { return P+Rotate(V); }
		void Write(float* M) const
		{
			M[0]=X.X; M[1]=Y.X; M[2]=Z.X; M[3]=P.X;
			M[4]=X.Y; M[5]=Y.Y; M[6]=Z.Y; M[7]=P.Y;
			M[8]=X.Z; M[9]=Y.Z; M[10]=Z.Z; M[11]=P.Z;
		}
		Frame Hinge(FVec Pivot, FVec Angle) const
		{
			// Shortest rotation taking down to the new lock direction.
			// Preserve the exact pivot even on a blended animation frame.
			const FVec D=FVec{Angle.X,-1.f,Angle.Z}.Unit();
			const float K=1.f/(1.f-D.Y);
			Frame Out=*this;
			Out.X=Rotate({1.f-D.X*D.X*K,D.X,-D.X*D.Z*K});
			Out.Y=Rotate(D*(-1.f));
			Out.Z=Rotate({-D.Z*D.X*K,D.Z,1.f-D.Z*D.Z*K});
			Out.P=Point(Pivot)-Out.Rotate(Pivot);
			return Out;
		}
	};

	void Step(float* Mat,float Dt,const FBattle& B,int I,float Impact,float Time)
	{
		const bool Reset=!Active || Dt>.15f;
		if (Reset) State={};
		const float Delta=std::clamp(Dt,0.f,.10f);
		const int Steps=std::max(1,int(std::ceil(Delta*120.f)));
		const float H=Delta/Steps;
		const float C=std::cos(B.Yaw[I]), S=std::sin(B.Yaw[I]);
		auto World=[&](FVec V){return FVec{C*V.X+S*V.Z,V.Y,C*V.Z-S*V.X};};
		const float Phase=.096f*B.X[I]+.031f*B.Z[I];
		const float Gust=std::sin(Time*2.8f+Phase)+.36f*std::sin(Time*5.7f+Phase*2.3f);
		const FVec Wind={1.6f+.93f*Gust,0.f,-.75f+.61f*std::sin(Time*2.f+Phase)};
		const FVec Travel={B.VX[I],0.f,B.VZ[I]};
		const float Kick=Reset ? 0.f : std::max(0.f,Impact-LastImpact);
		const Frame Head(Mat+4*12), Jaw(Mat+19*12), Lip(Mat+20*12);
		for (int K=0; K<13; ++K)
		{
			auto& L=State[K];
			const bool Hair=K<6, LipHair=K>=11;
			const float A=Hair ? 1.39f+.700f*K : LipHair ? (K==11 ? -.21f : .21f) : (K-8)*.58f;
			const FVec Normal{std::sin(A),0.f,std::cos(A)};
			const float JawMix=Hair ? 0.f : (K==6 || K==10) ? .15f : 1.f;
			Frame Parent=LipHair ? Lip : Head;
			if (!Hair && !LipHair)
			{
				// The centre moves with the chin. Sideburns hinge from the
				// cheek so they do not slide off the skin when the mouth opens.
				auto Blend=[&](FVec V,FVec W){return V+(W-V)*JawMix;};
				Parent.X=Blend(Head.X,Jaw.X);
				Parent.Y=Blend(Head.Y,Jaw.Y);
				Parent.Z=Blend(Head.Z,Jaw.Z);
				Parent.P=Blend(Head.P,Jaw.P);
			}
			const FVec Pivot=Hair ? FVec{.083f*Normal.X,1.657f,.088f*Normal.Z-.012f}
				: LipHair ? FVec{.06f*Normal.X,1.624f,.104f}
				: FVec{.064f*Normal.X,1.598f+.042f*(1.f-Normal.Z),.098f*Normal.Z};
			const FVec Offset=World(Parent.Point(Pivot));
			// Differentiate the head-relative point separately from travel
			// to avoid subtracting metre-scale poses from large map positions.
			FVec Inertia{};
			if (Reset) L.Velocity=Travel;
			else if (Delta>.00001f)
			{
				const FVec Velocity=Travel+(Offset-L.Offset)*(1.f/Delta);
				const FVec Change=(Velocity-L.Velocity)*(1.f-std::exp(-24.f*Delta));
				L.Velocity=L.Velocity+Change;
				Inertia=Change*(-1.f/Delta);
			}
			L.Offset=Offset;
			const FVec Relative=Wind-L.Velocity;
			const FVec Force=FVec{0.f,-9.81f,0.f}+Inertia+Relative*(1.3f+.11f*Relative.Length());
			const float PhaseK=K*1.77f+B.Seed[I]*4.f;
			const float Rate=(Hair ? 20.f : LipHair ? 38.f : 24.f)+2.f*std::sin(PhaseK);
			const float GustScale=1.f+.12f*std::sin(Time*10.5f+PhaseK);
			const float Gain=GustScale*(Hair ? .021f : LipHair ? .009f : .016f);
			FVec Goal={Force.Dot(World(Parent.X))*Gain,0.f,Force.Dot(World(Parent.Z))*Gain};
			// A lock can lift away from the face but must not swing through it.
			// Remove inward acceleration and attenuate large pose discontinuities.
			Goal=Goal+Normal*std::max(0.f,-.039f-Goal.Dot(Normal));
			const float Limit=Hair ? .45f : LipHair ? .20f : .32f;
			Goal=Goal*(Limit/std::max(Limit,Goal.Length()));
			L.Tip.Rate=L.Tip.Rate+Normal*(Kick*(Hair ? 4.8f : 3.6f));
			for (int J=0; J<Steps; ++J)
			{
				L.Root.Integrate(Goal*.64f,Rate,H);
				L.Tip.Integrate(L.Root.Angle*.47f+Goal*.23f,Rate*.79f,H);
			}
			const Frame Root=Parent.Hinge(Pivot,L.Root.Angle);
			const int Bone=Hair || !LipHair ? 40+K*2 : 62+K-11;
			if (LipHair) Parent.Hinge(Pivot,L.Root.Angle+L.Tip.Angle).Write(Mat+12*Bone);
			else
			{
				Root.Write(Mat+12*Bone);
				const FVec Mid=Pivot+FVec{0.f,Hair ? -.055f : -.032f,0.f};
				Root.Hinge(Mid,L.Tip.Angle).Write(Mat+12*(Bone+1));
			}
		}
		LastImpact=Impact;
		Active=true;
	}
};
}
