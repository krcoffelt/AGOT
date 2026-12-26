#pragma once
#include "StrandContact.h"

namespace Strand
{
// A body that falls. Thirteen jointed limbs take over from the clip with the
// speed they already had, are carried on by the blow, and land on the slope
// that is really there. The clip stays as the aim of tiring muscles, so a man
// still goes down the way he was struck, and never twice in the same way.
//
//   Watch   every frame while he stands: remembers where each limb is and how fast it moves
//   Start   on the frame he is killed or knocked down
//   Step    afterwards, in place of the clip. The clip's pose goes in, the fallen one comes out
//   Rejoin  while he gets up: the fallen pose gives way to the clip
struct FTumble
{
	struct FQ
	{
		float X=0,Y=0,Z=0,W=1;
		FQ operator*(const FQ& B) const
		{
			return {W*B.X+X*B.W+Y*B.Z-Z*B.Y, W*B.Y-X*B.Z+Y*B.W+Z*B.X,
				W*B.Z+X*B.Y-Y*B.X+Z*B.W, W*B.W-X*B.X-Y*B.Y-Z*B.Z};
		}
		FQ Inverse() const { return {-X,-Y,-Z,W}; }
		FVec Turn(FVec V) const
		{
			const FVec U{X,Y,Z}, T=FContact::Cross(U,V)*2.f;
			return V+T*W+FContact::Cross(U,T);
		}
		FQ Unit() const
		{
			const float L=1.f/std::sqrt(std::max(1.e-12f,X*X+Y*Y+Z*Z+W*W));
			return {X*L,Y*L,Z*L,W*L};
		}
		static FQ Of(FVec R)
		{
			const float A=R.Length();
			if (A<1.e-6f) return FQ{R.X*.5f,R.Y*.5f,R.Z*.5f,1.f}.Unit();
			const float S=std::sin(A*.5f)/A;
			return {R.X*S,R.Y*S,R.Z*S,std::cos(A*.5f)};
		}
		// The shorter way round, as an axis times an angle.
		FVec Angle() const
		{
			const float S=W<0.f ? -1.f : 1.f, L=std::sqrt(X*X+Y*Y+Z*Z);
			const float A=L<1.e-6f ? 2.f*S : 2.f*S*std::atan2(L,W*S)/L;
			return {X*A,Y*A,Z*A};
		}
		static FQ Axes(FVec A,FVec B,FVec C)
		{
			const float T=A.X+B.Y+C.Z;
			FQ Q;
			if (T>0.f)
			{
				const float S=2.f*std::sqrt(T+1.f);
				Q={(B.Z-C.Y)/S,(C.X-A.Z)/S,(A.Y-B.X)/S,.25f*S};
			}
			else if (A.X>B.Y && A.X>C.Z)
			{
				const float S=2.f*std::sqrt(std::max(1.e-9f,1.f+A.X-B.Y-C.Z));
				Q={.25f*S,(B.X+A.Y)/S,(C.X+A.Z)/S,(B.Z-C.Y)/S};
			}
			else if (B.Y>C.Z)
			{
				const float S=2.f*std::sqrt(std::max(1.e-9f,1.f+B.Y-A.X-C.Z));
				Q={(B.X+A.Y)/S,.25f*S,(C.Y+B.Z)/S,(C.X-A.Z)/S};
			}
			else
			{
				const float S=2.f*std::sqrt(std::max(1.e-9f,1.f+C.Z-A.X-B.Y));
				Q={(C.X+A.Z)/S,(C.Y+B.Z)/S,.25f*S,(A.Y-B.X)/S};
			}
			return Q.Unit();
		}
		static FQ Mix(FQ A,FQ B,float T) { return A*Of((A.Inverse()*B).Angle()*T); }
	};
	struct FPlace { FVec P{}; FQ Q{}; };
	enum EPart { Pelvis, Chest, Skull, ArmL, HandL, ArmR, HandR, ThighL, CalfL, FootL, ThighR, CalfR, FootR, Parts };
	static constexpr int Bones=17;

	// Centre of mass in the bind pose, the bone that carries it, its mass and
	// how hard it is to spin. One number is enough for the spin of a limb.
	struct FMade { int Bone; FVec At; float Mass, Spin; };
	static const FMade& Made(int I)
	{
		static const FMade L[Parts]={
			{0,{0,1.02f,0},15.f,.24f},{2,{0,1.35f,0},27.f,.62f},{4,{0,1.66f,.015f},6.f,.05f},
			{5,{.277f,1.332f,-.012f},3.f,.03f},{6,{.44f,1.09f,0},3.f,.05f},
			{11,{-.277f,1.332f,-.012f},3.f,.03f},{12,{-.44f,1.09f,0},3.f,.05f},
			{8,{.108f,.75f,.007f},9.f,.15f},{9,{.118f,.31f,0},4.f,.07f},{10,{.12f,.05f,.05f},1.6f,.014f},
			{14,{-.108f,.75f,.007f},9.f,.15f},{15,{-.118f,.31f,0},4.f,.07f},{16,{-.12f,.05f,.05f},1.6f,.014f}};
		return L[I];
	}
	enum EKind { Back, Neck, Shoulder, Elbow, Hip, Knee, Ankle };
	struct FHinge { int A,B; EKind Kind; FVec At; float Side; };
	static const FHinge& Hinge(int I)
	{
		static const FHinge L[Parts-1]={
			{Pelvis,Chest,Back,{0,1.12f,0},0},{Chest,Skull,Neck,{0,1.54f,0},0},
			{Chest,ArmL,Shoulder,{.195f,1.445f,-.005f},1},{ArmL,HandL,Elbow,{.35929313f,1.2184327f,-.02f},1},
			{Chest,ArmR,Shoulder,{-.195f,1.445f,-.005f},-1},{ArmR,HandR,Elbow,{-.35929313f,1.2184327f,-.02f},-1},
			{Pelvis,ThighL,Hip,{.1f,.95f,0},1},{ThighL,CalfL,Knee,{.115f,.52f,.015f},1},{CalfL,FootL,Ankle,{.12f,.095f,-.02f},1},
			{Pelvis,ThighR,Hip,{-.1f,.95f,0},-1},{ThighR,CalfR,Knee,{-.115f,.52f,.015f},-1},{CalfR,FootR,Ankle,{-.12f,.095f,-.02f},-1}};
		return L[I];
	}
	struct FTouch { int Part; FVec At; float Radius; };
	static constexpr int Touches=27;
	static const FTouch& Touch(int I)
	{
		static const FTouch L[Touches]={
			{Pelvis,{.085f,1.f,-.01f},.115f},{Pelvis,{-.085f,1.f,-.01f},.115f},
			{Chest,{.1f,1.24f,0},.115f},{Chest,{-.1f,1.24f,0},.115f},{Chest,{.13f,1.41f,0},.115f},{Chest,{-.13f,1.41f,0},.115f},
			{Skull,{0,1.67f,.02f},.115f},{Skull,{0,1.75f,-.02f},.09f},
			{ArmL,{.35f,1.23f,-.02f},.052f},{ArmR,{-.35f,1.23f,-.02f},.052f},
			{HandL,{.49f,1.013f,.015f},.045f},{HandR,{-.49f,1.013f,.015f},.045f},{HandL,{.53f,.94f,.02f},.045f},{HandR,{-.53f,.94f,.02f},.045f},
			{ThighL,{.115f,.53f,.02f},.068f},{ThighR,{-.115f,.53f,.02f},.068f},{ThighL,{.105f,.78f,0},.09f},{ThighR,{-.105f,.78f,0},.09f},
			{CalfL,{.118f,.36f,-.005f},.062f},{CalfR,{-.118f,.36f,-.005f},.062f},{CalfL,{.12f,.13f,-.02f},.048f},{CalfR,{-.12f,.13f,-.02f},.048f},
			{FootL,{.12f,.03f,-.075f},.03f},{FootR,{-.12f,.03f,-.075f},.03f},{FootL,{.125f,.025f,.14f},.025f},{FootR,{-.125f,.025f,.14f},.025f},
			{Chest,{0,1.33f,-.03f},.125f}};
		return L[I];
	}

	FPlace Body[Parts]{};
	FVec Speed[Parts]{}, Turning[Parts]{};
	bool Known=false, Active=false, Asleep=false, ForGood=false;
	float Age=0.f, Still=0.f, Scale=1.f;
	int Role=0, Side=0;
	bool Bare=false;
	unsigned Open=0;      // FBattle::Open(): which gates and breaches let a body through

	static FQ Rotation(const float* M,int J)
	{
		const float* R=M+12*J;
		return FQ::Axes({R[0],R[4],R[8]},{R[1],R[5],R[9]},{R[2],R[6],R[10]});
	}
	static FQ Facing(float Yaw) { return {0.f,std::sin(Yaw*.5f),0.f,std::cos(Yaw*.5f)}; }
	static void Read(const FCombatant& A,FPlace* Out)
	{
		const FQ Turned=Facing(A.Yaw);
		for (int I=0; I<Parts; ++I)
		{
			const FMade& L=Made(I);
			Out[I]={A.Pos+Turned.Turn(FContact::Joint(A.Mat,L.Bone,L.At))*A.Scale,(Turned*Rotation(A.Mat,L.Bone)).Unit()};
		}
	}
	FVec World(int Part,FVec Bind) const { return Body[Part].P+Body[Part].Q.Turn(Bind-Made(Part).At)*Scale; }

	void Watch(const FCombatant& A,float Dt)
	{
		FPlace Now[Parts];
		Read(A,Now);
		const bool Fresh=!Known || Dt<1.e-4f || Dt>.12f;
		for (int I=0; I<Parts; ++I)
		{
			// Averaged over a few frames, so a single corrected frame does not become a throw.
			const float K=1.f-std::exp(-30.f*Dt);
			Speed[I]=Fresh ? FVec{} : Speed[I]+(FContact::Limit((Now[I].P-Body[I].P)*(1.f/Dt),7.f)-Speed[I])*K;
			Turning[I]=Fresh ? FVec{} : Turning[I]+(FContact::Limit((Now[I].Q*Body[I].Q.Inverse()).Angle()*(1.f/Dt),14.f)-Turning[I])*K;
			Body[I]=Now[I];
		}
		Scale=A.Scale; Role=A.Role; Side=A.Side; Bare=A.Bare;
		Known=true; Active=Asleep=false;
		for (FVec& G : Give) G={};
		Age=Still=0.f;
	}

	// Nobody drew him for a while. The dead lie where they fell. Anyone else has moved on since, so the pose he was last seen in
	// must not be where his next fall starts: he would stand up for a moment and drop again.
	void Unseen()
	{
		if (Active && ForGood) return;
		Active=Known=false;
	}

	// Carried is how fast the battle moves him, Push the blow in newton
	// seconds, and High where on his body it landed, in metres above his feet.
	void Start(FVec Carried,FVec Push,float High)
	{
		if (!Known) return;
		Active=true; Asleep=false; Age=Still=0.f;
		FVec Mean{};
		float Mass=0.f;
		for (int I=0; I<Parts; ++I) { Mean=Mean+Speed[I]*Made(I).Mass; Mass+=Made(I).Mass; }
		Mean=Mean*(1.f/Mass);
		const FVec Catch=FVec{Carried.X-Mean.X,0,Carried.Z-Mean.Z}*.8f;
		for (int I=0; I<Parts; ++I) Speed[I]=Speed[I]+Catch;
		// What the clip's shoulders and hips are out of joint by, eased away instead of snapped shut.
		for (int I=0; I<Parts-1; ++I)
		{
			const FHinge& H=Hinge(I);
			Give[I]=FContact::Limit(Body[H.A].Q.Inverse().Turn(World(H.B,H.At)-World(H.A,H.At)),.16f);
		}
		Strike(Push,High);
	}
	void Strike(FVec Push,float High)
	{
		if (!Active || FContact::Square(Push)<1.e-4f) return;
		Asleep=false; Still=0.f;
		const float Feet=std::min(Body[FootL].P.Y,Body[FootR].P.Y)-.05f*Scale;
		float Weight[Parts], Sum=0.f;
		for (int I=0; I<Parts; ++I)
		{
			const float D=(Body[I].P.Y-Feet-High)/.24f;
			const bool Limb=I==HandL || I==HandR || I==ArmL || I==ArmR || I==FootL || I==FootR;
			Sum+=Weight[I]=(Limb ? .06f : 1.f)*Made(I).Mass*std::exp(-D*D);
		}
		if (Sum<1.e-3f) { Weight[Chest]=Sum=1.f; }
		for (int I=0; I<Parts; ++I)
		{
			const FVec J=Push*(Weight[I]/Sum);
			Speed[I]=FContact::Limit(Speed[I]+J*(1.f/Made(I).Mass),16.f);
			const FVec Arm{0,std::clamp(Feet+High-Body[I].P.Y,-.2f,.2f),0};
			Turning[I]=FContact::Limit(Turning[I]+FContact::Cross(Arm,J)*(1.f/Made(I).Spin),16.f);
		}
	}

	// Things a falling man lands on: the round parts of those already lying there.
	struct FLump { FVec At; float Radius; };
	int Lumps(FLump* Out) const
	{
		static const int From[]={0,1,2,3,16,17};
		int N=0;
		for (int I : From) { const FTouch& T=Touch(I); Out[N++]={World(T.Part,T.At),(T.Radius+.02f)*Scale}; }
		return N;
	}
	static constexpr int LumpsEach=6;

	// Aim is the clip's pose. Tether is how firmly he is drawn to where the battle has him,
	// for a man who will get up again.
	void Step(FCombatant& A,float Dt,bool Dead,const FLump* Around=nullptr,int Count=0)
	{
		if (!Active) return;
		ForGood=Dead;
		if (!Asleep && Dt>0.f)
		{
			FPlace Aim[Parts];
			Read(A,Aim);
			Dt=std::min(Dt,.1f);
			// The ground as a plane under him, taken afresh as he slides.
			const FVec Mid=(Body[Pelvis].P+Body[Chest].P)*.5f;
			const float E=.45f, H0=HeightAt(Mid.X,Mid.Z);
			const float GX=(HeightAt(Mid.X+E,Mid.Z)-HeightAt(Mid.X-E,Mid.Z))/(2.f*E);
			const float GZ=(HeightAt(Mid.X,Mid.Z+E)-HeightAt(Mid.X,Mid.Z-E))/(2.f*E);
			const FVec Normal=FVec{-GX,1.f,-GZ}.Unit();
			const FGround Ground{{Mid.X,H0,Mid.Z},Normal};
			const int Steps=std::clamp(int(std::ceil(Dt*240.f)),1,24);
			for (int S=0; S<Steps; ++S) Substep(Dt/Steps,Aim,Ground,Dead,Around,Count);
			float Fast=0.f;
			for (int I=0; I<Parts; ++I) Fast=std::max(Fast,Speed[I].Length()+.12f*Turning[I].Length());
			Still=Fast<.16f ? Still+Dt : 0.f;
			// Only the dead are left to lie. Someone who will get up keeps breathing.
			if (Dead && Age>.8f && (Still>.35f || Age>7.f)) { Asleep=true; Halt(); }
			Age+=Dt;
		}
		else if (!Dead) Asleep=false;
		Write(A);
	}
	void Halt() { for (int I=0; I<Parts; ++I) Speed[I]=Turning[I]={}; }

	// T runs from 0 to 1 while he gathers himself and the clip takes over.
	void Rejoin(FCombatant& A,float T,float Dt)
	{
		if (!Active) return;
		T=std::clamp(T,0.f,1.f);
		if (T>=1.f) { Watch(A,Dt); return; }
		const float W=T*T*(3.f-2.f*T);
		float Old[12*19];
		const int Used=12*(A.Role==Bow ? 19 : Bones);
		FCombatant Lying=A;
		std::copy_n(A.Mat,Used,Old);
		Lying.Mat=Old;
		Write(Lying);
		for (int J=0; J<Bones; ++J)
		{
			const FVec Pivot=Rest(J);
			const FQ Q=FQ::Mix(Rotation(Old,J),Rotation(A.Mat,J),W);
			const FVec P=FContact::Joint(Old,J,Pivot)*(1.f-W)+FContact::Joint(A.Mat,J,Pivot)*W;
			Put(A.Mat,J,Q,P,Pivot);
		}
	}

private:
	struct FGround
	{
		FVec At,N;
		float Above(FVec P) const { return (P-At).Dot(N); }
	};
	FVec Give[Parts-1]{};

	static FVec Rest(int J)
	{
		static const FVec L[]={{0,1,0},{0,1.12f,0},{0,1.28f,0},{0,1.5f,0},{0,1.59f,.01f},
			{.195f,1.445f,-.005f},{.35929313f,1.2184327f,-.02f},{.49083725f,1.0131373f,.015f},
			{.1f,.95f,0},{.115f,.52f,.015f},{.12f,.095f,-.02f}};
		FVec V=L[J>=11 ? J-6 : J];
		if (J>=11) V.X=-V.X;
		return V;
	}
	static void Put(float* M,int J,FQ Q,FVec At,FVec Pivot)
	{
		const FVec X=Q.Turn({1,0,0}), Y=Q.Turn({0,1,0}), Z=Q.Turn({0,0,1}), T=At-Q.Turn(Pivot);
		float* R=M+12*J;
		R[0]=X.X; R[4]=X.Y; R[8]=X.Z; R[1]=Y.X; R[5]=Y.Y; R[9]=Y.Z;
		R[2]=Z.X; R[6]=Z.Y; R[10]=Z.Z; R[3]=T.X; R[7]=T.Y; R[11]=T.Z;
	}
	void Nudge(int I,FVec At,FVec D)
	{
		const FMade& L=Made(I);
		Body[I].Q=(FQ::Of(FContact::Cross(At-Body[I].P,D)*(1.f/L.Spin))*Body[I].Q).Unit();
		Body[I].P=Body[I].P+D*(1.f/L.Mass);
	}
	float Ease(int I,FVec At,FVec N) const { return 1.f/Made(I).Mass+FContact::Square(FContact::Cross(At-Body[I].P,N))/Made(I).Spin; }
	void Join(int A,FVec PA,int B,FVec PB)
	{
		const FVec D=PB-PA;
		const float L=D.Length();
		if (L<1.e-6f) return;
		const FVec N=D*(1.f/L), J=N*(L/(Ease(A,PA,N)+Ease(B,PB,N)));
		Nudge(A,PA,J);
		Nudge(B,PB,J*-1.f);
	}
	// Turn B against A by the world rotation vector R, shared by how easily each one spins.
	void Twist(int A,int B,FVec R)
	{
		const float IA=1.f/Made(A).Spin, IB=1.f/Made(B).Spin, S=1.f/(IA+IB);
		Body[A].Q=(FQ::Of(R*(-IA*S))*Body[A].Q).Unit();
		Body[B].Q=(FQ::Of(R*(IB*S))*Body[B].Q).Unit();
	}
	static FVec Limited(FVec R,const FHinge& H,FQ Rel)
	{
		// R is the bend of the joint from the bind pose, in the frame of the upper limb. Return the bend that is allowed.
		switch (H.Kind)
		{
		case Back: return FContact::Limit(R,.85f);
		case Neck: return FContact::Limit(R,.8f);
		case Ankle: return {std::clamp(R.X,-.45f,.8f),std::clamp(R.Y,-.3f,.3f),std::clamp(R.Z,-.3f,.3f)};
		case Knee: return {std::clamp(R.X,.02f,2.45f),std::clamp(R.Y,-.12f,.12f),std::clamp(R.Z,-.08f,.08f)};
		case Elbow:
		{
			// Bending brings the wrist forward and up. The forearm may also roll about its own length.
			const FVec Along=FVec{.13154f*H.Side,-.2053f,.035f}.Unit(), Axis=FContact::Cross(Along,{0,0,1}).Unit(), Other=FContact::Cross(Axis,Along);
			return Axis*std::clamp(R.Dot(Axis),-.05f,2.35f)+Along*std::clamp(R.Dot(Along),-1.5f,1.5f)+Other*std::clamp(R.Dot(Other),-.14f,.14f);
		}
		case Shoulder: case Hip:
		{
			// A cone for where the limb points, and a limit on its roll.
			const bool Arm=H.Kind==Shoulder;
			const FVec Along=Arm ? FVec{.16429f*H.Side,-.2266f,-.015f}.Unit() : FVec{.015f*H.Side,-.43f,.015f}.Unit();
			const FVec Centre=Arm ? FVec{.55f*H.Side,-.45f,.6f}.Unit() : FVec{.24f*H.Side,-.8f,.55f}.Unit();
			const float Wide=Arm ? 1.75f : 1.08f, Roll=Arm ? 1.3f : .6f;
			FVec To=Rel.Turn(Along);
			const float Off=std::acos(std::clamp(To.Dot(Centre),-1.f,1.f));
			if (Off>Wide)
			{
				const FVec Side=FContact::Cross(Centre,To);
				const FVec Fixed=FQ::Of(Side.Unit()*Wide).Turn(Centre);
				To=Fixed;
			}
			// swing first, then what is left is roll
			const FVec C=FContact::Cross(Along,To);
			const float Cos=std::clamp(Along.Dot(To),-1.f,1.f), S=C.Length();
			const FQ Swing=FQ::Of(S>1.e-5f ? C*(std::atan2(S,Cos)/S) : FVec{});
			const float Rolled=std::clamp((Swing.Inverse()*Rel).Angle().Dot(Along),-Roll,Roll);
			return (Swing*FQ::Of(Along*Rolled)).Angle();
		}
		}
		return R;
	}
	void Substep(float H,const FPlace* Aim,const FGround& Ground,bool Dead,const FLump* Around,int Count)
	{
		FPlace Was[Parts];
		const float Time=Age;
		for (int I=0; I<Parts; ++I)
		{
			Was[I]=Body[I];
			Speed[I].Y-=Gravity*H;
			Body[I].P=Body[I].P+Speed[I]*H;
			Body[I].Q=(FQ::Of(Turning[I]*H)*Body[I].Q).Unit();
		}
		// Muscles. He fights the fall for a moment, then only a little stiffness is left.
		// Someone who is alive braces, and draws himself together before he gets up.
		const float Fight=std::exp(-Time*(Dead ? 3.4f : 1.5f));
		const float Tone=Dead ? 13.f*Fight+1.1f*std::exp(-Time*.8f) : 14.f*Fight+3.5f+5.f*std::clamp((Time-.7f)*1.4f,0.f,1.f);
		const float Pull=1.f-std::exp(-Tone*H);
		const float Ajar=std::exp(-7.f*Time);
		for (int I=0; I<Parts-1; ++I)
		{
			const FHinge& J=Hinge(I);
			const FQ Rel=(Body[J.A].Q.Inverse()*Body[J.B].Q).Unit(), Want=(Aim[J.A].Q.Inverse()*Aim[J.B].Q).Unit();
			Twist(J.A,J.B,Body[J.A].Q.Turn((Want*Rel.Inverse()).Angle())*Pull);
		}
		// The clip also says which way he goes over. That hold on the trunk lets go within half a second.
		const float Lead=1.f-std::exp(-(Dead ? 5.f : 6.f)*std::max(0.f,1.f-Time*1.7f)*H);
		if (Lead>0.f) for (int I : {int(Pelvis),int(Chest)})
			Body[I].Q=(FQ::Of((Aim[I].Q*Body[I].Q.Inverse()).Angle()*Lead)*Body[I].Q).Unit();
		if (!Dead)
		{
			// The battle knows where he is. Draw him there along the ground, gently enough not to show.
			const FVec Off=(Aim[Pelvis].P-Body[Pelvis].P)*(1.f-std::exp(-2.6f*std::clamp(Time*2.f,0.f,1.f)*H));
			for (int I=0; I<Parts; ++I) { Body[I].P.X+=Off.X; Body[I].P.Z+=Off.Z; }
		}
		for (int Pass=0; Pass<3; ++Pass)
		{
			for (int I=0; I<Parts-1; ++I)
			{
				const FHinge& J=Hinge(I);
				const FQ Rel=(Body[J.A].Q.Inverse()*Body[J.B].Q).Unit();
				const FVec R=Rel.Angle(), Ok=Limited(R,J,Rel);
				if (FContact::Square(R-Ok)>1.e-7f)
					Twist(J.A,J.B,Body[J.A].Q.Turn((FQ::Of(Ok)*Rel.Inverse()).Angle())*.3f);
				Join(J.A,World(J.A,J.At)+Body[J.A].Q.Turn(Give[I]*Ajar),J.B,World(J.B,J.At));
			}
			// Arms lie on the body and not inside it, and the legs lie beside each other.
			const FVec Low=World(Pelvis,{0,.98f,0}), Top=World(Chest,{0,1.42f,0}), Spine=Top-Low;
			for (int I : {10,11,8,9})
			{
				const FTouch& T=Touch(I);
				const FVec P=World(T.Part,T.At), D=P-Low-Spine*std::clamp((P-Low).Dot(Spine)/std::max(.01f,FContact::Square(Spine)),0.f,1.f);
				const float L=D.Length(), Gap=(I>=10 ? .185f : .175f)*Scale;
				if (L<Gap && L>1.e-4f) Part(T.Part,P,Chest,P-D,D*(1.f/L),Gap-L);
			}
			for (int I : {14,18,20})
			{
				const FTouch &L=Touch(I), &R=Touch(I+1);
				const FVec P=World(L.Part,L.At), Q=World(R.Part,R.At), D=P-Q;
				const float Far=D.Length(), Gap=(L.Radius+R.Radius)*.92f*Scale;
				if (Far<Gap && Far>1.e-4f) Part(L.Part,P,R.Part,Q,D*(1.f/Far),Gap-Far);
			}
			// The ground, and whoever is lying on it already.
			for (int I=0; I<Touches; ++I)
			{
				const FTouch& T=Touch(I);
				const FVec P=World(T.Part,T.At);
				Land(T.Part,P,Ground.Above(P)-T.Radius*Scale,Ground.N,Was);
				for (int K=0; K<Count; ++K)
				{
					const FVec D=P-Around[K].At;
					const float Gap=T.Radius*Scale+Around[K].Radius, Q=FContact::Square(D);
					if (Q<Gap*Gap && Q>1.e-6f) { const float L=std::sqrt(Q); Land(T.Part,P,L-Gap,D*(1.f/L),Was); }
				}
			}
			// A strapped shield lands on its rim or its face.
			if (Role!=Bow && !Bare)
			{
				const FVec Crook{.35929313f,1.2184327f,-.02f}, Wrist{.49083725f,1.0131373f,.015f};
				const FVec Axis=(Wrist-Crook).Unit(), Out=FContact::Cross({0,0,1},Axis).Unit(), Up=FContact::Cross(Axis,Out);
				const FVec Centre=Crook+(Wrist-Crook)*.72f+FVec{.075f,0,0}+Out*.035f;
				const float W=Side ? .372f : .275f, Tall=Side ? .372f : .415f;
				for (int K=0; K<8; ++K)
				{
					const float Angle=K*.78539816f;
					const FVec P=World(HandL,Centre+Axis*(W*std::cos(Angle))+Up*(Tall*std::sin(Angle)));
					Land(HandL,P,Ground.Above(P)-.012f,Ground.N,Was);
				}
			}
			for (int I : {int(Pelvis),int(Chest),int(Skull)})
			{
				float X=Body[I].P.X, Z=Body[I].P.Z;
				const bool Stone=Ground::Clear(X,Z,.16f), Wall=Town::Near(X,Z) && Town::Push(X,Z,.16f,Open);
				if (Stone || Wall) { Body[I].P.X=X; Body[I].P.Z=Z; }
			}
		}
		const float Air=std::exp(-.2f*H), Stiff=std::exp(-(Dead ? 2.2f+4.f*std::clamp(Time-1.f,0.f,1.5f) : 3.f)*H);
		for (int I=0; I<Parts; ++I)
		{
			Speed[I]=FContact::Limit((Body[I].P-Was[I].P)*(Air/H),18.f);
			Turning[I]=FContact::Limit((Body[I].Q*Was[I].Q.Inverse()).Angle()*(Stiff/H),22.f);
		}
	}
	void Part(int A,FVec PA,int B,FVec PB,FVec N,float Depth)
	{
		const FVec J=N*(.6f*Depth/(Ease(A,PA,N)+Ease(B,PB,N)));
		Nudge(A,PA,J);
		Nudge(B,PB,J*-1.f);
	}
	void Land(int I,FVec P,float Above,FVec N,const FPlace* Was)
	{
		if (Above>=0.f) return;
		// What starts out below the ground is lifted out over a few frames instead of being thrown out.
		const float Depth=std::min(-Above,.012f);
		const FVec J=N*(Depth/Ease(I,P,N));
		Nudge(I,P,J);
		// Cloth and mail on grass hold well. Undo the slide as far as the weight on this point allows.
		const FVec Bind=Was[I].Q.Turn(Body[I].Q.Inverse().Turn(P-Body[I].P))+Was[I].P;
		FVec Slide=P-Bind;
		Slide=Slide-N*Slide.Dot(N);
		const float L=Slide.Length();
		if (L<1.e-6f) return;
		const FVec T=Slide*(1.f/L);
		Nudge(I,P,T*(-std::min(L,.62f*Depth)/Ease(I,P,T)));
	}
	void Write(FCombatant& A) const
	{
		const FQ Turned=Facing(A.Yaw), Un=Turned.Inverse();
		const float Inv=1.f/A.Scale;
		auto Local=[&](FVec P) { return Un.Turn(P-A.Pos)*Inv; };
		// Hands, waist and collar have no limb of their own. They keep the bend they
		// have in the clip against the limb they hang from.
		const FQ Wrist[]={(Rotation(A.Mat,6).Inverse()*Rotation(A.Mat,7)).Unit(),(Rotation(A.Mat,12).Inverse()*Rotation(A.Mat,13)).Unit()};
		const FQ Stave=Rotation(A.Mat,7).Inverse();
		const FVec Nock=FContact::Joint(A.Mat,7,Rest(7));
		float Held[2][12];
		if (A.Role==Bow) std::copy_n(A.Mat+17*12,24,&Held[0][0]);
		for (int I=0; I<Parts; ++I) Put(A.Mat,Made(I).Bone,(Un*Body[I].Q).Unit(),Local(Body[I].P),Made(I).At);
		const FQ Hips=(Un*Body[Pelvis].Q).Unit(), Ribs=(Un*Body[Chest].Q).Unit();
		Put(A.Mat,1,FQ::Mix(Hips,Ribs,.45f),Local(World(Pelvis,{0,1.12f,0})),{0,1.12f,0});
		Put(A.Mat,3,FQ::Mix(Ribs,(Un*Body[Skull].Q).Unit(),.18f),Local(World(Chest,{0,1.5f,0})),{0,1.5f,0});
		for (int S=0; S<2; ++S)
		{
			const int Arm=S ? HandR : HandL, J=S ? 13 : 7;
			const FQ Lower=(Un*Body[Arm].Q).Unit();
			FQ Q=(Lower*Wrist[S]).Unit();
			const FVec At=Local(World(Arm,Rest(J)));
			if (S && A.Role!=Bow) Q=Level(A,Q,At);
			Put(A.Mat,J,Q,At,Rest(J));
		}
		if (A.Role==Bow)
		{
			// The bow and its string move with the left hand as one piece.
			const FQ Now=Rotation(A.Mat,7), By=(Now*Stave).Unit();
			const FVec To=FContact::Joint(A.Mat,7,Rest(7));
			for (int K=0; K<2; ++K) for (int C=0; C<4; ++C)
			{
				FVec V{Held[K][C],Held[K][4+C],Held[K][8+C]};
				V=C==3 ? To+By.Turn(V-Nock) : By.Turn(V);
				float* R=A.Mat+12*(17+K);
				R[C]=V.X; R[4+C]=V.Y; R[8+C]=V.Z;
			}
		}
	}
	// The fist lets a sword or a spear tip until it lies on the ground, and never through it.
	FQ Level(const FCombatant& A,FQ Q,FVec At) const
	{
		const bool Pike=A.Role==Spear;
		const FVec Along=Pike ? FVec{0,0,1} : FVec{0,.22f,1}.Unit();
		const float Ahead=Pike ? 2.02f : .92f, Behind=Pike ? 1.04f : .1f;
		const FQ Turned=Facing(A.Yaw);
		const FVec Hand=A.Pos+Turned.Turn(At)*A.Scale;
		const FVec D=Turned.Turn(Q.Turn(Along));
		const float Drop=std::clamp(Age*1.6f,0.f,1.f)*(ForGood ? 1.f : .55f);
		if (D.X*D.X+D.Z*D.Z<.01f) return Q;
		const FVec Flat=FVec{D.X,0,D.Z}.Unit();
		// How far the fist is above the ground under each end sets the steepest dip and the steepest rise.
		auto Over=[&](float Reach) { const FVec P=Hand+Flat*(Reach*A.Scale); return Hand.Y-HeightAt(P.X,P.Z)-.035f; };
		const float Low=-std::asin(std::clamp(Over(Ahead)/(Ahead*A.Scale),-.95f,.95f));
		const float High=std::asin(std::clamp(Over(-Behind)/(Behind*A.Scale),-.95f,.95f));
		const float Now=std::asin(std::clamp(D.Y,-1.f,1.f));
		const float Want=std::clamp(Now+(Low-Now)*Drop,Low,std::max(Low,High));
		const FVec To=Flat*std::cos(Want)+FVec{0,std::sin(Want),0};
		const FVec C=FContact::Cross(D,To);
		const float S=C.Length();
		if (S<1.e-5f) return Q;
		const FQ By=FQ::Of(C*(std::atan2(S,D.Dot(To))/S));
		return (Turned.Inverse()*By*Turned*Q).Unit();
	}
};
}
