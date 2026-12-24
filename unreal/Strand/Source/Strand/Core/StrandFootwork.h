#pragma once
#include "StrandContact.h"

namespace Strand
{
// The boots are solved in model space after the gait/action blend. Store
// planted points in field coordinates, independent of yaw and camera order.
struct FFootwork
{
	struct FPlant
	{
		FVec At{}, Residual{}, Forward{};
		float Clearance=0.f, Pivot=0.f, Duration=.16f, Twist=0.f;
		bool Holding=false;
	};
	FPlant Feet[2]{};
	float Lower=0.f, Recovery=0.f;
	FVec Travel{};

	static void Shift(float* M,int J,FVec V)
	{
		float* P=M+12*J;
		P[3]+=V.X; P[7]+=V.Y; P[11]+=V.Z;
	}
	void Step(FCombatant& Actor,float Dt,bool Lock=true,FVec Velocity={},float Amp=0.f,float Phase=0.f)
	{
		using F=FContact;
		const F::FBasis Space(Actor);
		float* M=Actor.Mat;
		const float Inv=1.f/Actor.Scale;
		struct FLeg { FVec Hip,Knee,Ankle,Root,Goal; };
		FLeg Legs[2];
		float Drop=0.f;
		const FVec Local=Space.Local(Velocity);
		const float Speed=Local.Length();
		const FVec Direction=Speed>.3f ? Local*(1.f/Speed) : FVec{0,0,1};
		Travel=Travel+(Direction-Travel)*(1.f-std::exp(-Dt*19.f));
		const float Steering=Lock ? std::clamp((Amp-.29f)*5.f,0.f,1.f) : 0.f;
		for (int Side=0; Side<2; ++Side)
		{
			const int I=8+6*Side;
			const float S=Side ? -1.f : 1.f;
			FLeg& L=Legs[Side];
			L.Hip={S*.1f,.95f,0};
			L.Knee={S*.115f,.52f,.015f};
			L.Ankle={S*.12f,.095f,-.02f};
			L.Root=F::Joint(M,0,L.Hip);
			const FVec P=F::Joint(M,I+2,L.Ankle);
			const FVec Toe=F::Joint(M,I+2,L.Ankle+FVec{0,-.095f,.178f})-P;
			const FVec Heel=F::Joint(M,I+2,L.Ankle+FVec{0,-.095f,-.067f})-P;
			const float Clearance=P.Y+std::min(Toe.Y,Heel.Y);
			const float Contact=std::clamp(1.f-(Clearance-.008f)*18.f,0.f,1.f);
			FVec Target=P;
			// At a fast backpedal or strafe the walk clip supplies the lift,
			// but the contact stroke has to run opposite the actual velocity.
			if (Steering>0.f && Travel.Z<.998f)
			{
				const float Run=std::clamp((Amp-.6f)/.35f,0.f,1.f);
				const float Cycle=Phase*.159154943f+Side*.5f;
				const float T=Cycle-std::floor(Cycle), Duty=.53f-.225f*Run;
				const float U=std::clamp((T-Duty)/(1.f-Duty),0.f,1.f);
				const float Offset=(Duty*.5f-T+U*U*(3.f-2.f*U))*(1.5225f+1.2075f*Run);
				const float Sideways=std::abs(Travel.X);
				const float Weight=Steering*std::clamp((1.f-Travel.Z)*5.f,0.f,1.f);
				const float Across=S*(.145f+.074f*Sideways)+std::clamp(Travel.X*Offset,-.235f,.235f);
				Target.X+=(Across-P.X)*Weight;
				Target.Z+=(S*.112f*Sideways+Travel.Z*Offset-.022f-P.Z)*Weight;
			}
			FVec At=Space.World(Target);
			auto& Plant=Feet[Side];
			// Lock the heading of the sole as well as the ankle. Otherwise
			// both ends of a stationary boot skate as the hips turn. Work
			// with the actual toe line to include the clip's stance width.
			const FVec Forward=Space.Dir(Toe-Heel);
			const bool Lifting=Clearance>Plant.Clearance+.04f*Dt;
			Plant.Clearance=Clearance;
			float Rise=0.f, Twist=0.f;
			if (!Lock || Dt>.12f) Plant=FPlant{};
			else if (Plant.Pivot>0.f)
			{
				// A planted foot that has run out of reach takes a short
				// replacement step. Only one foot may initiate it at a time.
				Plant.Pivot=std::max(0.f,Plant.Pivot-Dt);
				const float U=Plant.Pivot/Plant.Duration;
				const float Arc=4.f*U*(1.f-U);
				const float Remaining=U*U*(3.f-2.f*U);
				At=At+Plant.Residual*Remaining;
				Twist=Plant.Twist*Remaining;
				Rise=.059f*Arc*Arc;
				if (Plant.Pivot<=0.f) { Plant.Residual={}; Plant.Twist=0.f; }
			}
			else
			{
				if (Contact<.05f || (Lifting && Clearance>.019f)) Plant.Holding=false;
				if (!Plant.Holding && !Lifting && Contact>.84f)
				{
					Plant.At=At+Plant.Residual;
					Plant.Forward=F::Rotate(Forward,{0,Plant.Twist,0});
					Plant.Holding=true;
				}
				if (Plant.Holding)
				{
					FVec Delta=Plant.At-At;
					Delta.Y=0.f;
					Plant.Residual=F::Limit(Delta,.17f);
					const FVec Ref=Plant.Forward;
					const float Dot=Forward.X*Ref.X+Forward.Z*Ref.Z;
					const float Det=Forward.Z*Ref.X-Forward.X*Ref.Z;
					// Cayley parameter 2*tan(angle/2). Bound the supporting
					// ankle even if the other foot has yet to land.
					Plant.Twist=std::clamp(2.f*Det/std::max(.0001f,Dot+std::hypot(Dot,Det)),-.94f,.94f);
					if ((F::Square(Delta)>.0196f || std::abs(Plant.Twist)>.48f) && Feet[1-Side].Pivot<=0.f)
					{
						Plant.Holding=false;
						Plant.Duration=Contact>.85f ? .15f : .1f;
						Plant.Pivot=Plant.Duration;
					}
				}
				else
				{
					const float Fade=std::exp(-Dt*24.f);
					Plant.Residual=Plant.Residual*Fade;
					Plant.Twist*=Fade;
				}
				At=At+Plant.Residual;
				Twist=Plant.Twist;
			}
			L.Goal=Space.Local(At-Actor.Pos)*Inv;
			// Fit a plane through the heel, toe and outside edge in the
			// sole frame. Rotating the probes with the hips would change
			// the support plane even while the boot is planted.
			const FVec Facing=F::Rotate(Forward,{0,Twist,0});
			const FVec Front=FVec{Facing.X,0,Facing.Z}.Unit(), Right{Front.Z,0,-Front.X};
			const auto Ground=[&](FVec Offset)
			{
				const FVec P0=At+Offset*Actor.Scale;
				return (HeightAt(P0.X,P0.Z)-Actor.Pos.Y)*Inv;
			};
			const float Rear=Ground(Front*(-.067f));
			const float Pitch=std::clamp((Ground(Front*.178f)-Rear)/.245f,-.5f,.5f);
			const float Floor=Rear+.067f*Pitch;
			const float Bank=std::clamp((Ground(Right*(S*.076f))-Floor)*S/.076f,-.42f,.42f);
			const FVec Slope=Space.Local(Front*Pitch+Right*Bank);
			const float Across=Slope.X, Along=Slope.Z;
			const FVec Up{0,1,0}, Normal=FVec{-Across,1,-Along}.Unit();
			const FVec Axis=F::Cross(Up,Normal)*(2.f*Contact/(1.f+Normal.Y));
			const auto Sole=[&](FVec V){ return F::Rotate(F::Rotate(V,{0,Twist,0}),Axis); };
			float* Boot=M+12*(I+2);
			for (int K=0; K<3; ++K)
			{
				const FVec V=Sole({Boot[K],Boot[K+4],Boot[K+8]});
				Boot[K]=V.X; Boot[K+4]=V.Y; Boot[K+8]=V.Z;
			}
			auto Support=[&](FVec Offset)
			{
				const FVec V=Sole(Offset);
				return Across*V.X+Along*V.Z-V.Y;
			};
			L.Goal.Y=std::clamp(Floor,-.22f,.22f)+std::max(Support(Heel),Support(Toe))
				+std::max(Rise,std::max(0.f,Clearance-.004f));
			const float Reach=.998f*((L.Knee-L.Hip).Length()+(L.Ankle-L.Knee).Length());
			const FVec D=L.Root-L.Goal;
			// Feed load into the pelvis gradually over the last few cm.
			// Near extension a tiny change in reach causes a large change
			// in knee angle. The eased maximum is never below the hard limit.
			const float Need=D.Y-std::sqrt(std::max(0.f,Reach*Reach-D.X*D.X-D.Z*D.Z));
			const float Soft=std::clamp(Need+.031f,0.f,.062f);
			Drop=std::max(Drop,Need>.031f ? Need : Soft*Soft/.124f);
		}
		// The pelvis must reach the supporting foot. Release the load with
		// continuous velocity so the head does not hop on alternate steps.
		const float Decay=std::exp(-22.f*Dt);
		const float V=Recovery+22.f*(Lower-Drop);
		Lower=Drop+(Lower-Drop+V*Dt)*Decay;
		Recovery=(Recovery-22.f*V*Dt)*Decay;
		if (Lower<Drop) { Lower=Drop; Recovery=0.f; }
		Lower=std::min(.145f,Lower);
		const FVec Sink{0,-Lower,0};
		for (int J=0; J<(Actor.Role==Bow ? 19 : 17); ++J) Shift(M,J,Sink);
		for (int Side=0; Side<2; ++Side)
		{
			const int I=8+6*Side;
			const FLeg& L=Legs[Side];
			const float A=(L.Knee-L.Hip).Length(), B=(L.Ankle-L.Knee).Length();
			const FVec Root=L.Root+Sink;
			const FVec End=Root+F::Limit(L.Goal-Root,.998f*(A+B));
			// The matrices already contain the pelvis adjustment.
			const FVec Authored=F::Joint(M,I+1,L.Knee);
			const FVec Axis=(End-Root).Unit(), Bend=Authored-Root;
			const float* Boot=M+12*(I+2);
			const FVec Pole=FVec{(Side ? -.055f : .055f)+.13f*Boot[2],0,.11f+.13f*Boot[10]}
				+F::Limit(Bend-Axis*Axis.Dot(Bend),.18f);
			const FVec Knee=F::Bend(Root,End,Pole,A,B);
			F::Fit(M,I,L.Hip,L.Knee,Root,Knee);
			F::Fit(M,I+1,L.Knee,L.Ankle,Knee,End);
			Shift(M,I+2,End-F::Joint(M,I+2,L.Ankle));
		}
	}
};
}
