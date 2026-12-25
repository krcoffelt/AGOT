#pragma once
#include "StrandContact.h"

namespace Strand
{
// Posture is relative to the sampled clip. The feet stay planted and the
// corrected weapon, shield and hand poses enter contact together.
struct FBearing
{
	float Look=0.f, Nod=0.f, Brace=0.f, Recoil=0.f, Lean=0.f, Carry=0.f;
	static void Turn(float* M,int Bone,FVec P,FVec Angle)
	{
		float* Row=M+12*Bone;
		for (int C=0; C<4; ++C)
		{
			FVec V{Row[C],Row[4+C],Row[8+C]};
			if (C==3) V=V-P;
			V=FContact::Rotate(V,Angle);
			if (C==3) V=V+P;
			Row[C]=V.X; Row[4+C]=V.Y; Row[8+C]=V.Z;
		}
	}
	// An archer aims with his whole upper body, from the waist. Rise is in radians above the horizon.
	static void Raise(float* M,int Joints,float Rise)
	{
		if (std::abs(Rise)<.002f) return;
		const FVec Waist=FContact::Joint(M,1,{0,1.12f,0});
		const float Angle=std::clamp(Rise,-.8f,.8f);
		Turn(M,1,Waist,{-2.f*std::tan(.25f*Angle),0,0});
		const FVec All{-2.f*std::tan(.5f*Angle),0,0};
		for (int J:{2,3,4,5,6,7,11,12,13}) Turn(M,J,Waist,All);
		for (int J=17; J<Joints; ++J) Turn(M,J,Waist,All);
	}
	void Step(const FBattle& B,int I,float* M,float Time,float Dt,float Blow)
	{
		const float Seed=B.Seed[I], T=B.ActT[I], S=std::sin(B.Yaw[I]), C=std::cos(B.Yaw[I]);
		const float Breathing=std::sin(Time*(2.2f+Seed)+36.f*Seed);
		const float Beat=std::sin(Time*(1.42f+Seed*.68f)+I*1.71f);
		const float Rest=B.Act[I]==EAct::Ready ? 1.f : 0.f;
		const int Foe=B.Target[I];
		float Yaw=0.f, Pitch=.028f*Breathing, Threat=0.f;
		if (Foe>=0 && Foe<=B.Count && !B.Out[Foe] && !B.Dead[Foe])
		{
			const float A=B.X[Foe]-B.X[I], D=B.Z[Foe]-B.Z[I];
			const float L=std::max(.3f,std::hypot(A,D));
			Yaw=std::clamp(std::atan2(A*C-D*S,A*S+D*C),-.57f,.57f);
			Pitch+=std::clamp((B.Y[I]-B.Y[Foe]+.04f)/L,-.23f,.24f);
			if (Foe<B.Count && B.Act[Foe]==EAct::Swing && B.Target[Foe]==I)
				Threat=std::clamp((.69f-B.ActT[Foe])*4.f,0.f,1.f);
		}
		const float Across=B.VX[I]*C-B.VZ[I]*S;
		auto Follow=[Dt](float& X,float Goal,float Rate){ X+=(Goal-X)*(1.f-std::exp(-Rate*Dt)); };
		Follow(Look,Yaw+.032f*Beat*Rest,13.f);
		Follow(Nod,Pitch,9.f);
		Follow(Lean,std::clamp(Across*.061f,-.105f,.105f),8.f);
		Follow(Brace,Rest*(.4f+.28f*Beat+.26f*Seed+.63f*Threat),Threat>0.f ? 19.f : 9.f);
		Recoil=std::max(Recoil*std::exp(-11.f*Dt),Blow);
		const float Bind=B.Act[I]==EAct::Swing && B.WasChecked(I) ?
			std::max(0.f,1.f-std::abs(T-.57f)*8.f) : 0.f;
		const float Height=.046f*(1.f-B.Breath[I])+.016f*Breathing;
		const float Tilt=Height-.077f*Recoil-.037f*Bind;
		const float Twist=.22f*Look+.065f*Rest*Beat;
		const FVec Hinge=FContact::Joint(M,1,{0,1.065f,0});
		const FVec Torso{Tilt,Twist,-Lean+.025f*Beat};
		Turn(M,1,Hinge,Torso*.55f);
		for (int J : {2,3,4,5,6,7,11,12,13}) Turn(M,J,Hinge,Torso);
		if (B.Arm[I]==Bow)
		{
			Turn(M,17,Hinge,Torso);
			Turn(M,18,Hinge,Torso);
		}
		else
		{
			const FVec Shoulder=FContact::Joint(M,5,{.195f,1.445f,-.005f});
			const FVec Lift{-.29f*Brace,-.18f*Brace,.039f*Beat*Brace};
			for (int J=5; J<=7; ++J) Turn(M,J,Shoulder,Lift);
			const FVec Elbow=FContact::Joint(M,12,{-.35929313f,1.2184327f,-.02f});
			const FVec Wrist{(.13f*Beat+.24f*(Seed-.5f))*Brace,.14f*Brace*Breathing,.047f*Brace};
			for (int J=12; J<=13; ++J) Turn(M,J,Elbow,Wrist);
			if (B.Arm[I]==Spear)
			{
				// In the second rank, lift the point above nearby shoulders
				// until the line opens. Lower the haft during the wind-up.
				float Crowd=0.f;
				if (Rest>0.f) B.Near(B.X[I],B.Z[I],2.38f,[&](int Other,float)
				{
					if (I==Other || B.Side[Other]!=B.Side[I] || B.Act[Other]==EAct::Down) return;
					const float DX=B.X[Other]-B.X[I], DZ=B.Z[Other]-B.Z[I];
					const float Forward=DX*S+DZ*C, Lateral=DX*C-DZ*S+.29f;
					if (Forward<.15f) return;
					const float Obstacle=std::clamp((.68f-std::abs(Lateral))*3.3f,0.f,1.f);
					Crowd=std::max(Crowd,Obstacle*std::clamp((2.38f-Forward)*1.55f,0.f,1.f));
				});
				Follow(Carry,Crowd,Rest>0.f ? 7.f : 16.f);
				const FVec Raise{-.16f*Carry,0,0};
				for (int J=12; J<=13; ++J) Turn(M,J,Elbow,Raise);
				const FVec Hand=FContact::Joint(M,13,{-.49083725f,1.0131373f,.015f});
				Turn(M,13,Hand,{-(.61f+.19f*Seed)*Carry,0.f,.085f*Carry});
			}
		}
		const FVec Neck=FContact::Joint(M,4,{0,1.545f,-.009f});
		Turn(M,4,Neck,{Nod-.113f*Recoil-.45f*Tilt,Look-Twist,.58f*Lean+.064f*Recoil});
	}
};
}

