#pragma once
#include "StrandBearing.h"

namespace Strand
{
// What a blow does to a man who keeps his feet. It travels from where it landed through the arm, the back, the hips and last
// the head, each on a spring of its own, on top of whatever clip is playing. A cut to the head snaps it round, one to the belly
// folds him, and a shield gives before the shoulder behind it does. Directions are his own: X is his left, Y up, Z ahead.
struct FRecoil
{
	// Solved exactly for every step, so that it looks the same at 30 frames a second as at 144.
	struct FSpring
	{
		FVec At{}, Speed{};
		void Step(FVec Rest,float Hertz,float Damping,float Dt)
		{
			const float W=6.2831853f*Hertz, D=W*std::sqrt(1.f-Damping*Damping);
			const float E=std::exp(-Damping*W*Dt), C=std::cos(D*Dt), S=std::sin(D*Dt);
			const FVec A=At-Rest, B=(Speed+A*(Damping*W))*(1.f/D), Now=(A*C+B*S)*E;
			Speed=((B*C-A*S)*D)*E-Now*(Damping*W);
			At=Rest+Now;
		}
		void Limit(float Most)
		{
			const float L=At.Length();
			if (L>Most) { At=At*(Most/L); Speed=Speed*.5f; }
		}
	};
	// Hips and Shield are shifts in metres. The others are turns, as an axis times an angle.
	FSpring Hips, Back, Chest, Head, Shield, Sword;
	FVec Was{};
	float Seen=-99.f, Meet=0.f;
	bool Started=false;

	static float Rise(float V,float From,float To)
	{
		const float U=std::clamp((V-From)/(To-From),0.f,1.f);
		return U*U*(3.f-2.f*U);
	}
	static FVec Tilt(FVec Way,float Angle) { return {Way.Z*Angle,0,-Way.X*Angle}; }

	void Hit(FVec Way,float High,float Force,EMet Met,bool Board)
	{
		const float Up=Way.Y;
		Way.Y=0.f;
		if (FContact::Square(Way)<1.e-6f) return;
		Way=Way.Unit();
		const float Push=std::min(Force,2.2f);
		const float Top=Rise(High,1.2f,1.55f), Low=1.f-Rise(High,.5f,.95f), Mid=std::max(0.f,1.f-Top-Low);
		// A weapon that comes across him turns him with it.
		const float Spin=Way.X*Push;
		if (Met==EMet::Shield && Board)
		{
			Shield.Speed=Shield.Speed+(Way*1.7f+FVec{0,Up*.8f-.2f,0})*Push;
			Hips.Speed=Hips.Speed+(Way*.42f+FVec{0,-.32f,0})*Push;
			Back.Speed=Back.Speed+Tilt(Way,.8f*Push);
			// The shield is on his left, so a push on it opens that shoulder backwards.
			Chest.Speed=Chest.Speed+Tilt(Way,1.1f*Push)+FVec{0,(Way.Z<0.f ? 1.6f : -.6f)*Push,0};
			Head.Speed=Head.Speed+Tilt(Way,-1.f*Push);
		}
		else if (Met==EMet::Weapon || Met==EMet::Shield)
		{
			Sword.Speed=Sword.Speed+Tilt(Way,2.6f*Push)+FVec{0,2.f*Spin,0};
			Hips.Speed=Hips.Speed+(Way*.22f+FVec{0,-.16f,0})*Push;
			Back.Speed=Back.Speed+Tilt(Way,.45f*Push);
			Chest.Speed=Chest.Speed+Tilt(Way,.8f*Push)+FVec{0,(Way.Z<0.f ? -1.3f : .5f)*Push,0};
		}
		else
		{
			Hips.Speed=Hips.Speed+(Way*(.34f+.3f*Low+.25f*Mid)+FVec{0,-.2f-.6f*Low,0})*Push;
			// Knocked at the legs he leaves his trunk behind. Struck in the belly he folds over the blow.
			Back.Speed=Back.Speed+Tilt(Way,(1.7f*Top+.8f*Mid-1.3f*Low)*Push);
			Chest.Speed=Chest.Speed+Tilt(Way,(3.1f*Top-2.6f*Mid-.6f*Low)*Push)+FVec{0,2.2f*Spin*(Top+Mid),0};
			Head.Speed=Head.Speed+Tilt(Way,(4.4f*Top-1.6f*Mid)*Push)+FVec{0,2.8f*Spin*Top,0};
			Shield.Speed=Shield.Speed+FVec{.5f,.3f,.2f}*Push;
			Sword.Speed=Sword.Speed+FVec{-1.4f,0,-1.1f}*Push;
		}
	}

	// Before the feet are planted, so that the knees take up what the hips do.
	void Step(const FBattle& B,int I,float* M,float Dt)
	{
		Dt=std::clamp(Dt,0.f,.1f);
		if (Dt<=0.f) return;
		const float S=std::sin(B.Yaw[I]), C=std::cos(B.Yaw[I]);
		auto Own=[&](float X,float Y,float Z) { return FVec{X*C-Z*S,Y,X*S+Z*C}; };
		const FTaken& Blow=B.Taken[I];
		if (Blow.Time>Seen)
		{
			if (Started || B.Time-Blow.Time<.1f)
				Hit(Own(Blow.DirX,Blow.Up,Blow.DirZ),Blow.High,Blow.Force,Blow.Met,B.Arm[I]!=Bow);
			Seen=Blow.Time;
		}
		// His own blow stops short on a shield, and runs up his arm.
		const bool Checked=B.Act[I]==EAct::Swing && B.WasChecked(I);
		if (Checked && !Jarred)
		{
			Sword.Speed=Sword.Speed+FVec{-2.6f,0,0};
			Chest.Speed=Chest.Speed+FVec{-.7f,-.8f,0};
			Hips.Speed=Hips.Speed+FVec{0,-.1f,-.16f};
		}
		Jarred=Checked;
		// The body lags when the feet start, stop or change direction, and leans into a run.
		const FVec Pace=Own(B.VX[I],0,B.VZ[I]);
		const FVec Surge=Started ? FContact::Limit((Pace-Was)*(1.f/Dt),14.f) : FVec{};
		Was=Pace;
		Started=true;
		const bool Upright=B.Act[I]!=EAct::Down && B.Act[I]!=EAct::Rise;
		const FVec Lean=Upright ? FVec{(Surge.Z*.0075f+Pace.Z*.011f),0,-(Surge.X*.0075f+Pace.X*.006f)} : FVec{};
		Hips.Step({},1.9f,.62f,Dt);
		Back.Step(Lean,2.f,.6f,Dt);
		const FVec Before=Chest.Speed;
		Chest.Step(Lean*.6f,2.5f,.54f,Dt);
		// The head is the last to follow.
		Head.Speed=Head.Speed-(Chest.Speed-Before)*.3f;
		Head.Step(Lean*-.8f,3.f,.5f,Dt);
		Shield.Step({},2.6f,.56f,Dt);
		Sword.Step({},3.f,.5f,Dt);
		Hips.Limit(.13f); Back.Limit(.34f); Chest.Limit(.42f); Head.Limit(.5f); Shield.Limit(.17f); Sword.Limit(.5f);

		const int Last=B.Arm[I]==Bow ? 19 : 17;
		for (int J=0; J<Last; ++J) { float* R=M+12*J; R[3]+=Hips.At.X; R[7]+=Hips.At.Y; R[11]+=Hips.At.Z; }
		const FVec Waist=FContact::Joint(M,1,{0,1.09f,0});
		FBearing::Turn(M,1,Waist,Back.At*.55f);
		auto Trunk=[&](FVec P,FVec A)
		{
			for (int J : {3,4,5,6,7,11,12,13}) FBearing::Turn(M,J,P,A);
			for (int J=17; J<Last; ++J) FBearing::Turn(M,J,P,A);
		};
		FBearing::Turn(M,2,Waist,Back.At);
		Trunk(Waist,Back.At);
		const FVec Ribs=FContact::Joint(M,2,{0,1.28f,0});
		FBearing::Turn(M,2,Ribs,Chest.At*.5f);
		Trunk(Ribs,Chest.At);
		FBearing::Turn(M,4,FContact::Joint(M,4,{0,1.545f,-.009f}),Head.At);
		if (B.Arm[I]==Bow) return;

		const FVec Elbow=FContact::Joint(M,12,{-.35929313f,1.2184327f,-.02f});
		for (int J=12; J<=13; ++J) FBearing::Turn(M,J,Elbow,Sword.At);
		if (B.Bare(I)) return;      // his other hand goes with the weapon: StrandGrasp.h

		// A guard goes to meet the weapon that is coming, high or low, left or right, instead of always the same place.
		const FVec Shoulder=FContact::Joint(M,5,{.195f,1.445f,-.005f}), Fist=FContact::Joint(M,6,{.46f,1.07f,.03f});
		FVec Goal{};
		float Ready=0.f;
		if (B.Act[I]==EAct::Parry && B.Target[I]>=0)
		{
			const int Foe=B.Target[I];
			// Across is seen from the man who strikes, so his left is the right of the man who guards.
			static constexpr float From[]={-.16f,-.3f,0,0,-.18f,.3f,0,0,-.05f,-.3f}, High[]={1.42f,1.33f,1.3f,.6f,1.12f,1.52f,1.02f,1.25f,1.56f,.88f};
			const int Kind=Foe<B.Count && B.Act[Foe]==EAct::Swing ? std::min<int>(9,B.Move[Foe]) : 0;
			Goal={-From[Kind],High[Kind],0};
			// Guarding with the blade, he keeps the shield by him.
			Ready=B.Move[I]==3 ? 0.f : Rise(B.ActT[I],.12f,.42f)*(1.f-Rise(B.ActT[I],.62f,.95f));
		}
		const float K=1.f-std::exp(-18.f*Dt);
		Meet+=(Ready-Meet)*K;
		if (Ready>0.f) Where=Where+(Goal-Where)*(Meet<.05f ? 1.f : K);
		FVec Shift=Shield.At;
		if (Meet>.01f) Shift=Shift+FContact::Limit({(Where.X-Fist.X)*.55f,Where.Y-Fist.Y,0},.3f)*Meet;
		// Swing the whole arm about the shoulder far enough to carry the fist by Shift.
		const FVec Arm=Fist-Shoulder;
		const FVec Turn=FContact::Cross(Arm,Shift)*(1.f/std::max(.05f,FContact::Square(Arm)));
		for (int J=5; J<=7; ++J) FBearing::Turn(M,J,Shoulder,FContact::Limit(Turn,.75f));
	}
private:
	bool Jarred=false;
	FVec Where{};
};
}
