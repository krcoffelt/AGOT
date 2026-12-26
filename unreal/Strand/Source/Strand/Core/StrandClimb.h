// A man on a ladder, and men who carry one. Both write a soldier's matrices directly, so that hands and boots stay on the wood
// wherever the ladder is. The 17 joints and the rest pose are those of tools/battle/soldier_combat.py: x left, y up, z ahead, metres.
#pragma once
#include "StrandContact.h"
#include <algorithm>
#include <cmath>

namespace Strand
{
struct FClimb
{
	// The siege ladder: length up to the walk, its lean, and the space between rungs. See ladder in tools/battlefield/siege_works.py.
	static constexpr float Reach=8.73f, Rise=.9165f, Run=.399f, Step=.36f, Half=.51f;
	using F=FContact;
	static float Ease(float A,float B,float T) { const float U=std::clamp((T-A)/(B-A),0.f,1.f); return U*U*(3.f-2.f*U); }
	static FVec Mix(FVec A,FVec B,float T) { return A+(B-A)*T; }

	struct FTurn
	{
		FVec X{1,0,0},Y{0,1,0},Z{0,0,1};      // where the three axes go
		static FTurn Lean(float Pitch,float Yaw,float Roll)
		{
			auto Go=[&](FVec V)
			{
				const float A=std::cos(Roll),B=std::sin(Roll),C=std::cos(Pitch),D=std::sin(Pitch),E=std::cos(Yaw),G=std::sin(Yaw);
				V={V.X*A-V.Y*B,V.X*B+V.Y*A,V.Z};
				V={V.X,V.Y*C-V.Z*D,V.Y*D+V.Z*C};
				return FVec{V.X*E+V.Z*G,V.Y,-V.X*G+V.Z*E};
			};
			return {Go({1,0,0}),Go({0,1,0}),Go({0,0,1})};
		}
		// The turn that takes one pair of directions to another.
		static FTurn Between(FVec A,FVec B,FVec To,FVec Beside)
		{
			auto Frame=[](FVec P,FVec Q,FVec* Out){ Out[0]=P.Unit(); Out[1]=(Q-Out[0]*Q.Dot(Out[0])).Unit(); Out[2]=F::Cross(Out[0],Out[1]); };
			FVec S[3],T[3]; Frame(A,B,S); Frame(To,Beside,T);
			auto Go=[&](FVec V){ return T[0]*S[0].Dot(V)+T[1]*S[1].Dot(V)+T[2]*S[2].Dot(V); };
			return {Go({1,0,0}),Go({0,1,0}),Go({0,0,1})};
		}
		FVec operator()(FVec V) const { return X*V.X+Y*V.Y+Z*V.Z; }
	};
	static void Put(float* M,int J,FVec Pivot,FVec To,const FTurn& R)
	{
		const FVec T=To-R(Pivot);
		const float Out[]={R.X.X,R.Y.X,R.Z.X,T.X, R.X.Y,R.Y.Y,R.Z.Y,T.Y, R.X.Z,R.Y.Z,R.Z.Z,T.Z};
		std::copy(Out,Out+12,M+12*J);
	}
	static FVec Side(FVec V,int S) { return {V.X*S,V.Y,V.Z}; }
	static constexpr FVec Shoulder{.195f,1.445f,-.005f}, Elbow{.35929313f,1.2184327f,-.02f}, Wrist{.49083725f,1.0131373f,.015f};
	static constexpr FVec Hip{.1f,.95f,0}, Knee{.115f,.52f,.015f}, Ankle{.12f,.095f,-.02f}, Palm{.54f,.965f,.025f};

	// Close a fist round a bar. S is 1 for the left hand. Bar is its direction, Fore the way the hand points from the wrist, and
	// Weight blends from the pose that is there.
	static void Grasp(float* M,int S,FVec Hold,FVec Bar,FVec Fore,FVec Pole,float Weight=1.f)
	{
		if (Weight<=0.f) return;
		const int U=S>0 ? 5 : 11;
		const FVec Sh=Side(Shoulder,S),El=Side(Elbow,S),Wr=Side(Wrist,S);
		const FVec Root=F::Joint(M,U,Sh), Was=F::Joint(M,U+2,Wr), WasElbow=F::Joint(M,U+1,El);
		const FTurn R=FTurn::Between({0,0,1},Wr-El,Bar,Fore);
		const float A=(El-Sh).Length(),B=(Wr-El).Length();
		const FVec Want=Hold+R(Wr-Side(Palm,S));
		const FVec End=Root+F::Limit(Mix(Was,Want,Weight)-Root,A+B-.004f);
		const FVec Hinge=F::Bend(Root,End,Mix(WasElbow-Root,Pole,Weight),A,B);
		F::Fit(M,U,Sh,El,Root,Hinge);
		F::Fit(M,U+1,El,Wr,Hinge,End);
		float Old[12]; std::copy(M+12*(U+2),M+12*(U+3),Old);
		if (Weight>=1.f) { Put(M,U+2,Wr,End,R); return; }
		// Short of the bar the fist turns towards it.
		auto Col=[&](int K){ return FVec{Old[K],Old[4+K],Old[8+K]}; };
		FVec X=Mix(Col(0),R.X,Weight).Unit(), Z=Mix(Col(2),R.Z,Weight); Z=(Z-X*Z.Dot(X)).Unit();
		Put(M,U+2,Wr,End,FTurn{X,F::Cross(Z,X),Z});
	}
	static void Leg(float* M,int S,FVec Foot,float Pitch,FVec Pole)
	{
		const int U=S>0 ? 8 : 14;
		const FVec Hi=Side(Hip,S),Kn=Side(Knee,S),An=Side(Ankle,S);
		const FVec Root=F::Joint(M,0,Hi);
		const float A=(Kn-Hi).Length(),B=(An-Kn).Length();
		const FVec End=Root+F::Limit(Foot-Root,A+B-.004f), Hinge=F::Bend(Root,End,Pole,A,B);
		for (int J=U; J<U+2; ++J) Put(M,J,{},{},FTurn{});
		F::Fit(M,U,Hi,Kn,Root,Hinge);
		F::Fit(M,U+1,Kn,An,Hinge,End);
		Put(M,U+2,An,End,FTurn::Lean(Pitch,.10f*S,0));
	}

	// Rung: 0 at the foot of the ladder, .88 with his boots level with the walk, 1 on the walk. His origin lies at Origin(Rung),
	// measured from the foot, and he faces the wall. Tall is how much his figure is scaled when it is drawn.
	// Long is the length of the ladder up to the walk.
	static FVec Origin(float Rung,float Long=Reach)
	{
		const float U=std::min(1.f,Rung/.88f)*Long;
		return {0,Rise*U,Run*U+1.72f*std::clamp((Rung-.88f)/.12f,0.f,1.f)};
	}
	static void Pose(float* M,float Rung,float Tall,float Long=Reach)
	{
		const float U=std::min(1.f,Rung/.88f)*Long, Over=std::clamp((Rung-.88f)/.12f,0.f,1.f);
		const FVec Zero=Origin(Rung,Long);
		auto Local=[&](FVec World){ return (World-Zero)*(1.f/Tall); };
		auto At=[&](float Along,float Out=0.f){ return FVec{0,Rise*Along+Run*Out,Run*Along-Rise*Out}; };
		// Opposite hand and foot move together, each over two rungs, while the other two bear him.
		const float Phase=U/(2*Step), Swing=std::sin(6.2831853f*(Phase-.44f));
		const float Up=Ease(0,.55f,Over), Straight=Ease(.35f,1.f,Over);
		const FVec Ladder=Local(At(U+.88f*Tall,.40f)+FVec{.028f*Swing,0,0}), Crouch{0,.70f+.24f*Straight,-.10f*(1-Straight)};
		const FVec Seat=Mix(Ladder,Crouch,Up);
		const float Lean=.27f+.42f*Up*(1-Straight)-.20f*Straight, Roll=.055f*Swing*(1-Up);
		const FTurn Pelvis=FTurn::Lean(Lean*.8f,.05f*Swing*(1-Up),-Roll), Spine=FTurn::Lean(Lean,0,-.3f*Roll), Chest=FTurn::Lean(Lean*1.1f,-.07f*Swing*(1-Up),.5f*Roll);
		const float Gaze=(-.42f+.50f*Up);
		Put(M,0,{0,1,0},Seat,Pelvis);
		Put(M,1,{0,1.12f,0},F::Joint(M,0,{0,1.12f,0}),Spine);
		Put(M,2,{0,1.28f,0},F::Joint(M,1,{0,1.28f,0}),Chest);
		Put(M,3,{0,1.5f,0},F::Joint(M,2,{0,1.5f,0}),FTurn::Lean(.5f*Gaze+.1f,0,0));
		Put(M,4,{0,1.59f,.01f},F::Joint(M,3,{0,1.59f,.01f}),FTurn::Lean(Gaze,.10f*Swing*(1-Up),0));
		for (int S:{1,-1})
		{
			for (int Arm=0; Arm<2; ++Arm)
			{
				const float Shift=((S==1)!=(Arm==1)) ? Step : 0.f, N=(U+Shift)/(2*Step), Whole=std::floor(N);
				const float W=Ease(.42f,.96f,N-Whole), Air=std::sin(W*3.14159265f), Index=(Whole+W)*2*Step-Shift+(Arm ? 1.80f : .36f);
				if (Arm)
				{
					// Off the last rung he plants his hands on the stone in front of him, pushes, and lets them drop.
					const FVec Rail=Local(At(Index,.035f+.13f*Air)+FVec{.20f*S,0,0});
					const float Free=Ease(.45f,.95f,Over);
					const FVec Stone=Mix(FVec{.27f*S,.62f,.30f},FVec{.36f*S,.80f,.14f},Free);
					for (int J=0; J<3; ++J) Put(M,(S>0 ? 5 : 11)+J,Side(Shoulder,S),F::Joint(M,2,Side(Shoulder,S)),FTurn{});
					Grasp(M,S,Mix(Rail,Stone,Up),Mix(FVec{float(S),0,0},FVec{.2f*S,0,1},Up),Mix(FVec{.10f*S,.62f,.78f},FVec{.15f*S,-.9f,.35f},Up),Mix(FVec{.75f*S,-.70f,-.25f},FVec{.8f*S,-.2f,-.6f},Up));
				}
				else
				{
					const FVec Wood=Local(At(Index,.12f*Air)+FVec{.165f*S,0,0})+FVec{0,.145f,-.105f};
					// The left boot goes over first.
					const float Late=S>0 ? 0.f : .38f, Cross=Ease(Late,Late+.60f,Over);
					const FVec Floor{.13f*S,.095f,.06f*S};
					Leg(M,S,Mix(Wood,Floor,Cross)+FVec{0,.34f*std::sin(3.14159265f*Cross),0},Mix({-.10f-.35f*Air,0,0},{.45f*std::sin(3.14159265f*Cross),0,0},Cross).X,{.42f*S,.15f,1.f});
				}
			}
		}
	}
	// Between his eyes, measured like Origin.
	static FVec Eye(float Rung,float Tall,float Long=Reach)
	{
		float M[17*12]; Pose(M,Rung,Tall,Long);
		return Origin(Rung,Long)+F::Joint(M,4,{0,1.665f,.09f})*Tall;
	}
	// The other hand has nothing to hold: down from its guard to his side, with half of its swing left.
	static void Hang(float* M,int S)
	{
		const FVec Root=F::Joint(M,S>0 ? 5 : 11,Side(Shoulder,S));
		Grasp(M,S,Root+FVec{.13f*S,-.56f,.08f},{.15f*S,0,1},{.08f*S,-1,.16f},{.35f*S,-.1f,-1},.72f);
	}
	// One hand on a rail at Hold, in his own frame. The hand hooks over it from outside; above his chest he pushes from beneath.
	static void Bear(float* M,int S,FVec Hold,float Weight)
	{
		const FVec Root=F::Joint(M,S>0 ? 5 : 11,Side(Shoulder,S));
		const float Far=(Hold-Root).Length();
		Weight*=1.f-Ease(.58f,.80f,Far);
		const float High=Ease(-.15f,.25f,Hold.Y-Root.Y);
		Grasp(M,S,Hold,{0,0,1},Mix(FVec{.20f*S,-1,.05f},FVec{.05f*S,1,.12f},High),Mix(FVec{.55f*S,-.35f,-.8f},FVec{.8f*S,-.6f,.1f},High),Weight);
	}
};

// A man in a dragon's claws, or falling out of them. The middle of his chest is at the origin. In the claws he hangs doubled over and kicks;
// falling he goes head over heels with his arms and legs thrown out. Taken: 0 as he is snatched from his feet, 1 once he hangs.
struct FDangle
{
	static void Pose(float* M,float Time,float Yaw,float Turned,float Taken,bool Falls)
	{
		using C=FClimb; using F=FContact;
		const float Kick=Time*(Falls ? 9.f : 7.f), Sway=std::sin(Time*2.3f), Tip=Falls ? .45f+Turned : Taken*(.95f+.10f*Sway);
		auto Turn=[&](float Pitch,float Roll=0){ return C::FTurn::Lean(Pitch,Yaw,Roll); };
		C::Put(M,1,{0,1.2f,0},{},Turn(Tip,.10f*Sway));
		C::Put(M,0,{0,1.12f,0},F::Joint(M,1,{0,1.12f,0}),Turn(Tip-(Falls ? .15f : .50f*Taken),.16f*Sway));
		C::Put(M,2,{0,1.28f,0},F::Joint(M,1,{0,1.28f,0}),Turn(Tip+(Falls ? -.20f : .25f*Taken),.05f*Sway));
		C::Put(M,3,{0,1.5f,0},F::Joint(M,2,{0,1.5f,0}),Turn(Tip-.10f));
		C::Put(M,4,{0,1.59f,.01f},F::Joint(M,3,{0,1.59f,.01f}),Turn(Tip-(Falls ? .30f : .55f*Taken)+.12f*std::sin(Kick*.6f),.15f*std::sin(Kick*.37f)));
		for (int S:{1,-1})
		{
			const int U=S>0 ? 5 : 11, L=S>0 ? 8 : 14;
			const float Wave=std::sin(Kick*.8f+S*1.4f), Late=std::sin(Kick*.8f+S*1.4f-.8f);
			// The arm swings forward and up from his side; the elbow only bends one way.
			const float Arm=Tip-(Falls ? 1.5f : .9f*Taken)-.55f*Wave, Out=S*(Falls ? .75f : .25f)*Taken;
			C::Put(M,U,C::Side(C::Shoulder,S),F::Joint(M,2,C::Side(C::Shoulder,S)),Turn(Arm,Out));
			C::Put(M,U+1,C::Side(C::Elbow,S),F::Joint(M,U,C::Side(C::Elbow,S)),Turn(Arm-.55f-.35f*Late,Out));
			C::Put(M,U+2,C::Side(C::Wrist,S),F::Joint(M,U+1,C::Side(C::Wrist,S)),Turn(Arm-.65f-.45f*Late,Out));
			const float Step=std::sin(Kick+(S>0 ? 0.f : 3.0f)), After=std::sin(Kick+(S>0 ? 0.f : 3.0f)-1.1f);
			const float Thigh=(Falls ? Tip : .10f)-.30f-.55f*Step*Taken, Shin=Thigh+.75f+.55f*After*Taken, Wide=S*(Falls ? .28f : .08f);
			C::Put(M,L,C::Side(C::Hip,S),F::Joint(M,0,C::Side(C::Hip,S)),Turn(Thigh,Wide));
			C::Put(M,L+1,C::Side(C::Knee,S),F::Joint(M,L,C::Side(C::Knee,S)),Turn(Shin,Wide));
			C::Put(M,L+2,C::Side(C::Ankle,S),F::Joint(M,L+1,C::Side(C::Ankle,S)),Turn(Shin+.45f,Wide));
		}
	}
};
}
