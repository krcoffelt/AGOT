#pragma once
#include "StrandAssets.h"
#include "Core/StrandCrest.h"
#include "Core/StrandViewMotion.h"
#include "Engine/Texture2D.h"

// Subframe sampling of the same bone rows used by the vertex material.
struct FStrandSample
{
	const float *Lo, *Hi;
	float Alpha;
	FStrandSample(const FStrandRig& Rig, float Row)
	{
		Row=FMath::Clamp(Row,0.f,float(Rig.Rows-1));
		const int32 I=int32(Row), Stride=Rig.Joints*12;
		Lo=Rig.Poses.GetData()+Stride*I;
		Hi=I+1<Rig.Rows ? Lo+Stride : Lo;
		Alpha=Row-I;
	}
	float operator[](int32 I) const { return FMath::Lerp(Lo[I],Hi[I],Alpha); }

	// Preserve the blended position of a joint while interpolating its
	// orientation on the short arc. Linear matrix blends collapse a limb
	// when a high guard crosses into the opposite side of a cut.
	static void Orient(float* Out,FQuat Q,FVector Pivot)
	{
		const FVector Columns[]={Q.GetAxisX(),Q.GetAxisY(),Q.GetAxisZ()};
		for (int Row=0; Row<3; ++Row)
		{
			float* R=Out+Row*4;
			for (int Col=0; Col<3; ++Col)
			{
				R[3]+=float((R[Col]-Columns[Col][Row])*Pivot[Col]);
				R[Col]=float(Columns[Col][Row]);
			}
		}
	}
	void Rigid(const FStrandSample& Other,float Mix,int32 J,float* Out,FVector Pivot) const
	{
		const int32 K=J*12;
		auto Orientation=[K](const FStrandSample& Sample)
		{
			return FRotationMatrix::MakeFromXY(FVector(Sample[K],Sample[K+4],Sample[K+8]),
				FVector(Sample[K+1],Sample[K+5],Sample[K+9])).ToQuat();
		};
		Orient(Out+K,FQuat::Slerp(Orientation(*this),Orientation(Other),Mix),Pivot);
	}
	void Body(const FStrandSample& Other,float Mix,float* Out) const
	{
		const FVector Rest[]={{0,1,0},{0,1.12,0},{0,1.28,0},{0,1.5,0},{0,1.59,.01},
			{.195,1.445,-.005},{.35929313,1.2184327,-.02},{.49083725,1.0131373,.015},
			{.1,.95,0},{.115,.52,.015},{.12,.095,-.02}};
		for (int J=0; J<17; ++J)
		{
			FVector Pivot=Rest[J>=11 ? J-6 : J];
			if (J>=11) Pivot.X=-Pivot.X;
			Rigid(Other,Mix,J,Out,Pivot);
		}
	}
};

struct FStrandNeck
{
	TArray<FStrandVertex> Vertices;
	TArray<int32> Triangles;
	TArray<Strand::FVec> Points;
	TArray<float> Pose;
	Strand::FCrest Surface;

	void Collect(const TArray<FStrandVertex>& V, const TArray<uint32>& Indices)
	{
		TArray<int32> Map;
		Map.Init(-1,V.Num());
		// Broad bind-space bounds enclose the swept neck, shoulders and the back as far as the player's hands
		// on both mounts. Keep whole faces, including their outer vertices.
		for (int32 T=0; T+2<Indices.Num(); T+=3)
		{
			FBox3f Bounds(ForceInit);
			for (int K=0; K<3; ++K) Bounds+=V[Indices[T+K]].P;
			if (Bounds.Min.X>2.6f || Bounds.Max.X< -2.6f || Bounds.Max.Y<4.4f ||
				Bounds.Max.Z<-.1f || Bounds.Min.Z>8.25f) continue;
			for (int K=0; K<3; ++K)
			{
				const uint32 I=Indices[T+K];
				if (Map[I]<0) Map[I]=Vertices.Add(V[I]);
				Triangles.Add(Map[I]);
			}
		}
		Points.SetNumUninitialized(Vertices.Num());
	}

	Strand::FReinField Skin(const FStrandRig& R, const FTransform& Seat, const float* V)
	{
		if (R.Poses.IsEmpty() || Points.IsEmpty()) return {};
		const FStrandSample A(R,V[0]), B(R,V[1]), OpenA(R,V[0]+V[4]), OpenB(R,V[1]+V[4]);
		Pose.SetNumUninitialized(12*R.Joints);
		for (int32 I=0; I<Pose.Num(); ++I)
			Pose[I]=FMath::Lerp(FMath::Lerp(A[I],B[I],V[2]),FMath::Lerp(OpenA[I],OpenB[I],V[2]),V[3]);

		for (int32 I=0; I<Vertices.Num(); ++I)
		{
			const auto& P=Vertices[I];
			FVector3f Q=FVector3f::ZeroVector;
			for (int K=0; K<4; ++K)
			{
				// Mirror FSkin::Pose's influence cutoff, including its unconditional first weight.
				if (K && P.Weight[K]<=.004f) continue;
				const float* M=Pose.GetData()+12*int32(P.Joint[K]);
				for (int J=0; J<3; ++J,M+=4)
					Q[J]+=P.Weight[K]*(M[0]*P.P.X+M[1]*P.P.Y+M[2]*P.P.Z+M[3]);
			}
			const FVector Local=Seat.InverseTransformPosition(ToUnreal(Q.X,Q.Y,Q.Z))*.01;
			Points[I]={float(Local.X),float(Local.Z),float(Local.Y)};
		}
		Surface.Clear();
		for (int32 T=0; T<Triangles.Num(); T+=3)
			Surface.Add(Points[Triangles[T]],Points[Triangles[T+1]],Points[Triangles[T+2]]);
		return Surface.Field();
	}
};

// Each animation sample contains 32 body and equipment joints, two sets
// of 30 finger joints at matching times. Only the visible pair of hands is
// evaluated. This keeps both wrists, the string and the arrow on one clock.
struct FStrandGrip
{
	static constexpr int Body=32, Fingers=30, Count=Body+Fingers;
	FStrandRig Bank;
	Strand::FViewMotion Motion;
	Strand::FResponse Pressure[2];
	struct FCarry
	{
		FQuat Rotation=FQuat::Identity;
		FVector Position=FVector::ZeroVector;
	} Carry[2];

	void Reset()
	{
		Motion={};
		for (auto& P : Pressure) P={};
	}

	void Sample(const float* Pose,float Dt,float Left,float Right,float* Values,const Strand::FFighter& F)
	{
		if (Bank.Poses.IsEmpty()) return;
		const bool Bow=F.Hero.Kind==Strand::EHeroKind::Bow;
		const bool Cut=F.Hero.Kind==Strand::EHeroKind::Blade && F.Attack>0.f;
		const float Mix=Cut ? 0.f : Pose[2];
		for (int I=0; I<2; ++I)
		{
			const float Target=FMath::SmoothStep(0.f,1.f,I ? Right : Left);
			auto& P=Pressure[I];
			P.Follow(Target,Bow && I && Target<P.Position ? 92.f : Target>P.Position ? 49.f : 21.f,Dt);
		}
		const FStrandSample A(Bank,Pose[0]), B(Bank,Mix>0.f ? Pose[1] : Pose[0]);
		for (int I=0; I<Body*12; ++I) Values[I]=FMath::Lerp(A[I],B[I],Mix);
		A.Body(B,Mix,Values);
		if (Bow) for (int J : {17,18,20,31}) A.Rigid(B,Mix,J,Values,FVector::ZeroVector);
		auto Column=[](const float* P,int I){return FVector(P[I],P[4+I],P[8+I]);};
		auto Rotation=[&](const float* P){return FRotationMatrix::MakeFromXY(Column(P,0),Column(P,1)).ToQuat();};
		// Blend curls relative to each sampled hand. A finger cannot cut
		// through the grip when two world orientations differ by a large arc.
		for (int Side=0; Side<2; ++Side)
		{
			const int Hand=Bow ? 17+Side : Side ? 13 : 7;
			const float* H=Values+Hand*12;
			const FQuat Q=Rotation(H);
			const float Weight=FMath::Clamp(Pressure[Side].Position,0.f,1.f);
			auto Local=[&](const float* Row,int J,int C)
			{
				const float* G=Row+Hand*12;
				const float* D=Row+J*12;
				FVector V=FMath::Lerp(Column(D,C),Column(D+Fingers*12,C),Weight);
				if (C==3) V-=Column(G,3);
				return FVector(V|Column(G,0),V|Column(G,1),V|Column(G,2));
			};
			for (int J=Body+Side*15; J<Body+(Side+1)*15; ++J)
			{
				float* P=Values+J*12;
				for (int C=0; C<4; ++C)
				{
					auto Curl=[&](const FStrandSample& S){return FMath::Lerp(Local(S.Lo,J,C),Local(S.Hi,J,C),S.Alpha);};
					FVector V=Q.RotateVector(FMath::Lerp(Curl(A),Curl(B),Mix));
					if (C==3) V+=Column(H,3);
					P[C]=float(V.X); P[C+4]=float(V.Y); P[C+8]=float(V.Z);
				}
				const FVector Wrist=Bow ? FVector::ZeroVector : FVector(Side ? -.49083725 : .49083725,1.0131373,.015);
				FStrandSample::Orient(P,Rotation(P),Wrist);
			}
		}
		// Let the guard and weapon trail changes in the underlying carry.
		// Apply the same delta to the entire bow, including scaled string rows.
		for (int Side=0; Side<(Bow ? 1 : 2); ++Side)
		{
			auto& C=Carry[Side];
			const int Joint=Bow ? 17 : Side ? 13 : 6;
			const Strand::FVec Bind=Bow ? Strand::FVec{} : Side ? Strand::FViewMotion::Wrist : Strand::FVec{.35929313f,1.2184327f,-.02f};
			const auto P=Strand::FContact::Joint(Values,Joint,Bind);
			const FVector Origin(P.X,P.Y,P.Z);
			const FQuat Q=Rotation(Values+Joint*12);
			const float Thrust=F.Hero.Kind==Strand::EHeroKind::Spear ? FMath::SmoothStep(0.f,.4f,F.Attack) : 0.f;
			const float Rate=Bow ? 46.f+55.f*F.Draw : Side ? 32.f+93.f*Thrust : 29.f;
			const float Alpha=Motion.Started ? 1.f-FMath::Exp(-Rate*Dt) : 1.f;
			C.Rotation=FQuat::Slerp(C.Rotation,Q,Alpha);
			C.Position=FMath::Lerp(C.Position,Origin,Alpha);
			const FVector D=C.Position-Origin;
			const FQuat Delta=C.Rotation*Q.Inverse();
			const Strand::FVec Turn=Strand::FVec{float(Delta.X),float(Delta.Y),float(Delta.Z)}*
				(2.f/FMath::Max(.001f,float(FMath::Abs(Delta.W)))*(Delta.W<0. ? -1.f : 1.f));
			auto Apply=[&](int J){Strand::FViewMotion::Move(Values,J,P,Turn,{float(D.X),float(D.Y),float(D.Z)});};
			if (Bow) for (int J=17; J<Count; ++J) Apply(J);
			else
			{
				for (int J=Side ? 11 : 5; J<=(Side ? 13 : 7); ++J) Apply(J);
				for (int J=Body+Side*15; J<Body+(Side+1)*15; ++J) Apply(J);
			}
		}
	}
};
