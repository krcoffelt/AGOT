#pragma once
#include "StrandBearing.h"
#include "StrandResponse.h"

namespace Strand
{
// Camera-space motion, in the same metre/Y-up coordinates as the close rigs.
// Apply one rigid correction per grip before contact so weapons, fingers and
// bow strings stay registered even during recoil.
struct FViewMotion
{
	FResponse Yaw,Pitch,Shock,Block,Flinch;
	float LastYaw=0, LastPitch=0, Time=0;
	bool Started=false;

	static float Ease(float A,float B,float T)
	{
		const float U=std::clamp((T-A)/(B-A),0.f,1.f);
		return U*U*(3.f-2.f*U);
	}
	static FVec Mix(FVec A,FVec B,float T) { return A+(B-A)*T; }
	static void Move(float* M,int J,FVec Pivot,FVec Angle,FVec Shift)
	{
		FBearing::Turn(M,J,Pivot,Angle);
		float* R=M+J*12;
		R[3]+=Shift.X; R[7]+=Shift.Y; R[11]+=Shift.Z;
	}
	static constexpr FVec Shoulder{-.195f,1.445f,-.005f}, Elbow{-.35929313f,1.2184327f,-.02f}, Wrist{-.49083725f,1.0131373f,.015f};

	// The original overhead cut crossed almost its entire arc in two frames.
	// Lead with the shoulder, then the hand, then the blade. The two half-arcs
	// share a tangent at the game's damage instant, t=.48.
	static void Cut(float* M,int Combo,float T)
	{
		const bool Rising=Combo==1, Heavy=Combo==2;
		const float Hold=Ease(0,.29f,T)*(1-Ease(.63f,1,T));
		const float Drive=Ease(.21f,.47f,T)*(1-Ease(.49f,.79f,T));
		const float Pass=Ease(.25f,.65f,T);
		const FVec Chamber=Rising ? FVec{-.395f,1.20f,.19f} :
			Heavy ? FVec{-.300f,1.62f,.24f} : FVec{-.436f,1.47f,.202f};
		const FVec Through=Rising ? FVec{-.045f,1.57f,.352f} :
			Heavy ? FVec{-.075f,1.227f,.38f} : FVec{.012f,1.195f,.304f};
		const FVec Reach=Rising ? FVec{-.149f,1.365f,.501f} :
			Heavy ? FVec{-.122f,1.409f,.522f} : FVec{-.126f,1.393f,.501f};
		const FVec Old=FContact::Joint(M,13,Wrist);
		const FVec Root=Mix(FContact::Joint(M,11,Shoulder),
			FVec{-.194f+.036f*Drive,1.444f+(Heavy ? .054f : .018f)*(1-Pass),.008f+.075f*Drive},Hold);
		// Sweep forward when lifting from the low point of a running stride.
		// A straight path here would fold the elbow back onto the shoulder.
		const FVec Clear=FVec{-.025f,0,.124f}*(4.f*Hold*(1-Hold));
		const FVec Target=Mix(Old,Mix(Mix(Chamber,Through,Pass),Reach,Drive),Hold)+Clear;
		const float Upper=(Elbow-Shoulder).Length(), Lower=(Wrist-Elbow).Length();
		const FVec Hand=Root+FContact::Limit(Target-Root,Upper+Lower-.006f);
		const FVec Pole=Mix(FContact::Joint(M,12,Elbow)-Root,
			FVec{-1.f,-.32f-.33f*Pass,.05f},Hold);
		const FVec Hinge=FContact::Bend(Root,Hand,Pole,Upper,Lower);
		FContact::Fit(M,11,Shoulder,Elbow,Root,Hinge);
		FContact::Fit(M,12,Elbow,Wrist,Hinge,Hand);

		const float Stroke=2.f*Ease(.28f,.68f,T)-1.f;
		const float Y=(Rising ? .245f : Heavy ? .219f : .142f)+(Heavy ? .23f : Rising ? .706f : .895f)*Stroke;
		const float P=.113f+(Heavy ? -.894f : Rising ? .575f : -.508f)*Stroke;
		const FVec Aim{std::sin(Y)*std::cos(P),std::sin(P),std::cos(Y)*std::cos(P)};
		const FVec Axis=(FContact::Joint(M,13,Wrist+FVec{0,.22f,1})-Old).Unit();
		const FVec Normal=FContact::Cross(Axis,Aim);
		const float Angle=std::atan2(Normal.Length(),Axis.Dot(Aim));
		const float Extend=Ease(.015f,.305f,T)*(1-Ease(.604f,1,T));
		const FVec Turn=Normal.Unit()*(2.f*std::tan(.5f*Angle*Extend));
		const float RollAngle=(Rising ? 1.48f : Heavy ? 1.76f : 1.86f)*Hold
			+ (Rising ? -.65f : Heavy ? .86f : .92f)*Ease(.385f,.61f,T)*(1-Ease(.605f,.91f,T));
		const FVec Roll=FContact::Rotate(Axis,Turn)*(2.f*std::tan(.5f*RollAngle));
		// A sword near parallel to the radius can otherwise force the palm
		// backwards. Soften the last part of wrist extension into a cone.
		const FVec Knuckles=FContact::Joint(M,13,Wrist+(Wrist-Elbow))-Old;
		const FVec Palm=FContact::Rotate(FContact::Rotate(Knuckles.Unit(),Turn),Roll);
		const FVec Forearm=(Hand-Hinge).Unit();
		const FVec HingeAxis=FContact::Cross(Palm,Forearm);
		const float Excess=std::max(0.f,std::atan2(HingeAxis.Length(),Palm.Dot(Forearm))-.76f);
		const float Limit=Excess-.32f*std::tanh(Excess/.32f);
		const FVec Flex=HingeAxis.Unit()*(2.f*std::tan(.5f*Limit));
		auto Swing=[&](int J)
		{
			Move(M,J,Old,Turn,Hand-Old);
			FBearing::Turn(M,J,Hand,Roll);
			FBearing::Turn(M,J,Hand,Flex);
		};
		Swing(13);
		for (int J=47; J<=61; ++J) Swing(J);
		// Carry pronation down the bracer. Compare both frames with wrist
		// flexion removed, so twisting the arm never displaces the sword.
		const FVec Radial=FContact::Cross(Wrist-Elbow,{0,0,1}).Unit();
		const FVec Sleeve=FContact::Joint(M,12,Elbow+Radial)-Hinge;
		const FVec Glove=FContact::Joint(M,13,Wrist+Radial)-Hand;
		const FVec Straight=FContact::Rotate(Palm,Flex);
		const FVec Edge=FContact::Rotate(Glove,FContact::Cross(Straight,Forearm)*(2.f/(1.f+Straight.Dot(Forearm))));
		const float Twist=std::atan2(FContact::Cross(Sleeve,Edge).Dot(Forearm),Sleeve.Dot(Edge));
		FBearing::Turn(M,12,Hinge,Forearm*(2.f*std::tan(.45f*Twist*Extend)));
	}

	void Step(float* M,const FFighter& F,float Dt,float Heading,float Elevation)
	{
		const bool Archer=F.Hero.Kind==EHeroKind::Bow, Pike=F.Hero.Kind==EHeroKind::Spear;
		const float T=F.Attack;
		if (Started && Dt>0.f)
		{
			// An unwrapped view change displaces the hands. Critically damped
			// return carries them through the end of the turn without ringing.
			const float Delta=std::remainder(Heading-LastYaw,6.2831853f);
			Yaw.Position=std::clamp(Yaw.Position-.24f*Delta,-.115f,.115f);
			Pitch.Position=std::clamp(Pitch.Position+.22f*(Elevation-LastPitch),-.084f,.084f);
		}
		LastYaw=Heading;
		LastPitch=Elevation;
		Started=true;
		Time+=Dt;
		if (F.bLoosed) Shock.Speed=61.f;
		else if (F.bLanded) Shock.Speed=F.LastHits.Caught ? 72.f : F.Combo==2 ? 67.f : 51.f;
		if (F.bBlocked) Block.Speed=46.f+14.f*F.GuardRecoil;
		const float Kick=Shock.Follow(0,25.f,Dt), Parry=Block.Follow(0,21.f,Dt);
		const float Hurt=Flinch.Follow(F.Hurt,26.f,Dt);
		const float Breath=std::sin(Time*2.31f)+.22f*std::sin(Time*3.87f);
		const float Duck=Ease(0,.34f,1-F.Dodging())*Ease(0,.61f,F.Dodging());
		const float Effort=Ease(0,.32f,T)*(1-Ease(.65f,1,T));
		const float Rest=1-.88f*std::max(Effort,F.Draw);
		const float Pan=Yaw.Follow(0,19.f,Dt)*Rest, Tilt=Pitch.Follow(0,20.f,Dt)*Rest;
		const FVec Drift{Pan*.29f,.006f*Breath*Rest-Tilt*.23f-.068f*Duck-.034f*Hurt,-.057f*Duck};
		const FVec Sway{Tilt+.11f*Duck+.042f*Hurt,Pan,-.39f*Pan+.094f*Duck};
		if (Archer)
		{
			const FVec Grip=FContact::Joint(M,17,{});
			const FVec Turn=Sway+FVec{-.027f*Kick,.007f*Breath*Rest,-.043f*Kick};
			for (int J=17; J<=61; ++J)
				Move(M,J,Grip,Turn,Drift+FVec{0,0,.013f*Kick});
			return;
		}
		if (!Pike && T>0.f) Cut(M,F.Combo,T);
		// Between blocks the shield hangs low and turned aside, and the weapon waits at the lower right, so that the middle of the
		// view belongs to the man in front. The guard brings the shield back up, just far enough to look over its rim.
		const float Open=1.f-F.Guard, Wait=Open*(1.f-Effort);
		const FVec Hang=Pike ? FVec{.075f*Open+.03f*F.Guard,-.115f*Open-.03f*F.Guard,-.02f*Open} : FVec{.075f*Open+.055f*F.Guard,-.150f*Open-.05f*F.Guard,-.02f*Open};
		const FVec Aside=FVec{.10f*Open,.10f*Open,-.10f*Open};
		const FVec L=FContact::Joint(M,5,{.195f,1.445f,-.005f});
		auto Brace=[&](int J)
		{
			const FVec Offset{.045f*Effort,-.030f*Effort,-.064f*Parry-.047f*Effort};
			Move(M,J,L,Sway*.74f+Aside+FVec{-.14f*Effort,.124f*Parry,.114f*Parry},Drift*.78f+Offset+Hang);
		};
		for (int J : {5,6,7}) Brace(J);
		for (int J=32; J<=46; ++J) Brace(J);

		const FVec R=FContact::Joint(M,11,Shoulder);
		const float Line=F.Combo==1 ? 1.f : F.Combo==2 ? -.73f : .26f;
		const float Load=Ease(0,.23f,T)*(1-Ease(.23f,.48f,T));
		const float Trail=Ease(.445f,.68f,T)*(1-Ease(.68f,1,T));
		const FVec Wind=Pike ? FVec{-.064f*Load,.11f*Line*(Trail-Load),-.079f*Line*Effort} : FVec{};
		const FVec Low=Pike ? FVec{-.07f,-.12f,0}*Wait : FVec{-.045f,-.055f,0}*Wait;
		const FVec Shift=Drift+Low+FVec{0,0,-.037f*Kick};
		const FVec JointTurn=Sway+Wind+FVec{0,0,(Pike ? .22f : .07f)*Wait};
		for (int J : {11,12}) Move(M,J,R,JointTurn,Shift);
		const FVec W=FContact::Joint(M,12,Wrist);
		const FVec Flex{.052f*Kick-.012f*Breath*Rest,.037f*Line*Kick,.066f*Kick+.019f*Breath*Rest+(Pike ? .34f : .16f)*Wait};
		auto Grasp=[&](int J)
		{
			Move(M,J,R,JointTurn,Shift);
			FBearing::Turn(M,J,W,Flex);
		};
		Grasp(13);
		for (int J=47; J<=61; ++J) Grasp(J);
	}
};
}
