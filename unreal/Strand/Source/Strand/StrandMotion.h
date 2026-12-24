#pragma once

#include "StrandSkinning.h"
#include "Core/StrandBearing.h"

// Keep both subframe samples of the gait, even when a third clip is playing.
struct FStrandStride
{
	float A=0, C=0, Mix=0, Moving=0;
	// Action identifies the layer. A change of attack line or a parry
	// can interrupt another move even when both use the same layer.
	int32 Direction=0, Action=0, Variation=0;
};

struct FStrandMotion
{
	struct FPose
	{
		FQuat Q=FQuat::Identity;
		FVector P=FVector::ZeroVector;
		static FPose Read(const float* M,FVector Rest)
		{
			const FVector X(M[0],M[4],M[8]), Y(M[1],M[5],M[9]), Z(M[2],M[6],M[10]);
			return {FRotationMatrix::MakeFromXY(X,Y).ToQuat(),
				FVector(M[3],M[7],M[11])+X*Rest.X+Y*Rest.Y+Z*Rest.Z};
		}
		static FPose Blend(const FPose& A,const FPose& B,float Weight)
		{
			return {FQuat::Slerp(A.Q,B.Q,Weight),FMath::Lerp(A.P,B.P,double(Weight))};
		}
		void Write(float* M,FVector Rest) const
		{
			const FVector X=Q.GetAxisX(),Y=Q.GetAxisY(),Z=Q.GetAxisZ(),T=P-Q.RotateVector(Rest);
			for (int I=0; I<3; ++I)
			{
				M[I*4]=float(X[I]); M[I*4+1]=float(Y[I]); M[I*4+2]=float(Z[I]); M[I*4+3]=float(T[I]);
			}
		}
	};
	struct FJoint
	{
		FPose Previous, Outgoing;
		FVector Velocity=FVector::ZeroVector, Spin=FVector::ZeroVector;
		FVector Momentum=FVector::ZeroVector, Angular=FVector::ZeroVector;
		void Capture()
		{
			Outgoing=Previous;
			Momentum=Velocity.GetClampedToMaxSize(3.5);
			Angular=Spin.GetClampedToMaxSize(10.);
		}
		FPose Continue(float Time) const
		{
			const double Travel=.045*(1.-FMath::Exp(-Time/.045));
			return {FQuat::MakeFromRotationVector(Angular*Travel)*Outgoing.Q,Outgoing.P+Momentum*Travel};
		}
		void Remember(const FPose& Pose,float Dt,bool Fresh)
		{
			if (Fresh) Velocity=Spin=FVector::ZeroVector;
			else if (Dt>1.e-5f)
			{
				Velocity=(Pose.P-Previous.P)/Dt;
				FQuat D=Pose.Q*Previous.Q.Inverse();
				if (D.W<0) D=D*(-1.);
				Spin=D.ToRotationVector()/Dt;
			}
			Previous=Pose;
		}
	};
	FJoint Joints[17];
	float LegTime=1, BodyTime=1, LastYaw=0, Twist=0;
	int32 Direction=-1, Action=-1, Variation=-1;

	// Use the actual previous output, including any unfinished blend. The
	// outgoing momentum decays while the new clip plays at combat speed.
	void Step(float* M,const float* Gait,const FStrandStride& Stride,float Weight,
		float Dt,float Yaw,bool IsBow)
	{
		const bool Fresh=Action<0 || Dt>.12f;
		const bool Change=!Fresh && (Action!=Stride.Action || Variation!=Stride.Variation);
		Variation=Stride.Variation;
		const bool FootChange=Change || (!Fresh && Direction!=Stride.Direction);
		const bool TravelChange=FootChange && !Stride.Action;
		if (Change || TravelChange) BodyTime=0;
		if (FootChange) LegTime=0;
		BodyTime+=Dt; LegTime+=Dt;
		const float Rate=Fresh ? 0.f : FMath::Clamp(FMath::UnwindRadians(Yaw-LastYaw)/FMath::Max(.001f,Dt),-6.f,6.f);
		Twist=Fresh ? 0.f : FMath::Lerp(Twist,Rate*.027f,1.f-FMath::Exp(-14.f*Dt));
		LastYaw=Yaw;
		Direction=Stride.Direction;
		Action=Stride.Action;
		const FVector Rest[]={{0,1,0},{0,1.12,0},{0,1.28,0},{0,1.5,0},{0,1.59,.01},
			{.195,1.445,-.005},{.35929313,1.2184327,-.02},{.49083725,1.0131373,.015},
			{.1,.95,0},{.115,.52,.015},{.12,.095,-.02}};
		const int Parent[]={-1,0,1,2,3,2,5,6,0,8,9,2,11,12,0,14,15};
		FVector Shift=FVector::ZeroVector;
		for (int J=0; J<17; ++J)
		{
			const bool Leg=(J>=8 && J<=10) || J>=14;
			FVector Pivot=Rest[J>=11 ? J-6 : J];
			if (J>=11) Pivot.X=-Pivot.X;
			FJoint& H=Joints[J];
			if (Change || TravelChange || (Leg && FootChange)) H.Capture();
			FPose Target=FPose::Read(M+12*J,Pivot);
			if (Gait)
			{
				const FPose Base=FPose::Read(Gait+12*J,Pivot);
				const float Layer=Weight*(Leg ? 1.f-Stride.Moving : J==0 ? 1.f-.46f*Stride.Moving : 1.f);
				const FPose Mixed=FPose::Blend(Base,Target,Layer);
				if (J==0) Shift=Mixed.P-FMath::Lerp(Base.P,Target.P,double(Weight));
				Target=Mixed;
				if (J && !Leg) Target.P+=Shift;
			}
			const float Time=Leg ? LegTime : BodyTime;
			const float Duration=Leg ? .15f : Action ? .095f : .16f;
			// The archer's string and nock are two extra, variable-scale tracks.
			// Keep the entire release on the same clock, including the wrists.
			const bool Exact=IsBow && !Leg && (Action==2 || Action==4);
			if (Time<Duration && !Exact)
				Target=FPose::Blend(H.Continue(Time),Target,FMath::SmoothStep(0.f,Duration,Time));
			// Reconnect the spine and shoulder chain after independent rotations.
			// The foot and contact passes use the ankles and wrists as IK goals.
			if (J && !Leg && !Exact && J!=7 && J!=13)
			{
				const FPose& P=Joints[Parent[J]].Previous;
				FVector Anchor=Rest[Parent[J]>=11 ? Parent[J]-6 : Parent[J]];
				if (Parent[J]>=11) Anchor.X=-Anchor.X;
				Target.P=P.P+P.Q.RotateVector(Pivot-Anchor);
			}
			H.Remember(Target,Dt,Fresh);
			Target.Write(M+12*J,Pivot);
		}
		if (IsBow && Gait)
			for (int J=17; J<=18; ++J)
			{
				for (int K=12*J; K<12*J+12; ++K) M[K]=FMath::Lerp(Gait[K],M[K],Weight);
				for (int K=0; K<3; ++K) M[12*J+4*K+3]+=float(Shift[K]);
			}
		if ((Action<3 || Action==4) && FMath::Abs(Twist)>.0001f)
		{
			// Let the waist trail a change of heading. The eyes keep tracking.
			using namespace Strand;
			const FVec Waist=FContact::Joint(M,1,{0,1.12f,0});
			const FVec Turn{0,-Twist,.33f*Twist};
			for (int J : {1,2,3,4,5,6,7,11,12,13}) FBearing::Turn(M,J,Waist,Turn*(J==1 ? .55f : 1.f));
			if (IsBow) for (int J : {17,18}) FBearing::Turn(M,J,Waist,Turn);
			FBearing::Turn(M,4,FContact::Joint(M,4,{0,1.59f,.01f}),Turn*(-.85f));
		}
	}
};
