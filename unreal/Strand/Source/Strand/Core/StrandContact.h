#pragma once
#include "StrandHeroes.h"
#include <algorithm>
#include <array>

namespace Strand
{
// Mat contains the current pose, BEFORE correction. Pos is the origin of
// the mesh, which for a view weapon is offset from the player's feet.
struct FCombatant
{
	int Id, Role, Side;
	FVec Pos;
	float Yaw, Scale;
	float* Mat;
	bool Player=false;
	float Pitch=0, Impact=0;
	bool Bare=false;      // no shield: both hands on the weapon
};

struct FContact
{
	static constexpr int MaxCount=37;
	struct FDelta { FVec Shift{}, Turn{}; };
	struct FHistory
	{
		int Id=-1;
		FDelta Blade{}, Shield{};
		FVec Tip{}, Base{};
		FVec GuardAt{}, GuardNormal{}, GuardX{}, GuardY{};
	};
	std::array<FHistory,MaxCount> History{};

	static FVec Cross(FVec A,FVec B)
	{
		return {A.Y*B.Z-A.Z*B.Y,A.Z*B.X-A.X*B.Z,A.X*B.Y-A.Y*B.X};
	}
	static float Square(FVec A) { return A.Dot(A); }
	static FVec Limit(FVec V, float L)
	{
		const float Q=Square(V);
		return Q>L*L ? V*(L/std::sqrt(Q)) : V;
	}
	static FVec Rotate(FVec V,FVec W)
	{
		// Cayley rotation. The same orthogonal map is used on equipment,
		// articulated fingers and normal vectors, with no change in length.
		const FVec C=Cross(W,V);
		return V+(C+Cross(W,C)*.5f)*(1.f/(1.f+.25f*Square(W)));
	}
	struct FBasis
	{
		FVec X,Y,Z,Origin;
		float Scale;
		explicit FBasis(const FCombatant& A):Origin(A.Pos),Scale(A.Scale)
		{
			const float S=std::sin(A.Yaw), C=std::cos(A.Yaw);
			const float P=std::sin(A.Pitch), Q=std::cos(A.Pitch);
			X={C,0,-S}; Y={-S*P,Q,-C*P}; Z={S*Q,P,C*Q};
		}
		FVec Dir(FVec V) const { return X*V.X+Y*V.Y+Z*V.Z; }
		FVec World(FVec V) const { return Origin+Dir(V)*Scale; }
		FVec Local(FVec V) const { return {X.Dot(V),Y.Dot(V),Z.Dot(V)}; }
	};
	static FVec Joint(const float* Mat,int J,FVec V)
	{
		const float* M=Mat+J*12;
		return {M[0]*V.X+M[1]*V.Y+M[2]*V.Z+M[3],
			M[4]*V.X+M[5]*V.Y+M[6]*V.Z+M[7],
			M[8]*V.X+M[9]*V.Y+M[10]*V.Z+M[11]};
	}

	// Fit a rigid segment to two pivots. Keep the roll from the authored
	// clip, including forearm pronation, and rotate about the proximal end.
	static void Fit(float* M,int J,FVec A,FVec B,FVec Root,FVec End)
	{
		const FVec Axis=(Joint(M,J,B)-Joint(M,J,A)).Unit();
		const FVec To=(End-Root).Unit();
		const float Cos=Axis.Dot(To);
		const FVec Turn=Cross(Axis,To)*(2.f/std::max(1.e-6f,1.f+Cos));
		const FVec Half=Cross(Axis,std::abs(Axis.Y)<.8f ? FVec{0,1,0} : FVec{1,0,0}).Unit();
		float* R=M+J*12;
		for (int K=0; K<3; ++K)
		{
			FVec V{R[K],R[K+4],R[K+8]};
			V=Cos<-.99999f ? Half*(2.f*Half.Dot(V))-V : Rotate(V,Turn);
			R[K]=V.X; R[K+4]=V.Y; R[K+8]=V.Z;
		}
		const FVec Move=Root-Joint(M,J,A);
		R[3]+=Move.X; R[7]+=Move.Y; R[11]+=Move.Z;
	}

	static FVec Bend(FVec Root,FVec End,FVec Pole,float A,float B)
	{
		const FVec N=(End-Root).Unit();
		const float R=std::clamp((End-Root).Length(),std::abs(A-B)+.0001f,A+B);
		const float Along=(R*R+A*A-B*B)/(2.f*R);
		FVec Side=Pole-N*Pole.Dot(N);
		if (Square(Side)<1.e-10f)
			Side=Cross(N,std::abs(N.Y)<.8f ? FVec{0,1,0} : FVec{1,0,0});
		return Root+N*Along+Side.Unit()*std::sqrt(std::max(0.f,A*A-Along*Along));
	}

	struct FPart
	{
		FVec Pivot, Start, End, Face, Across;
		FVec A,B,N,X,Y;
		float Width=0,Height=0,Radius=0,Weight=1;
		bool Board=false;
		FVec Roll{};
		FDelta D;
		FCombatant* Actor=nullptr;
		void Update()
		{
			A=Pivot+D.Shift+Rotate(Start-Pivot,D.Turn);
			B=Pivot+D.Shift+Rotate(End-Pivot,D.Turn);
			if (Board)
			{
				N=Rotate(Face,D.Turn);
				X=Rotate(Across,D.Turn);
				Y=Cross(X,N);
			}
		}
		void Apply(const FBasis& Space,int First,int Last) const
		{
			if (Square(D.Shift)+Square(D.Turn)<1.e-11f) return;
			const FVec Turn=Space.Local(D.Turn);
			const FVec Offset=Space.Local(D.Shift)*(1.f/Space.Scale);
			const FVec P=Space.Local(Pivot-Space.Origin)*(1.f/Space.Scale);
			for (int K=First; K<=Last; ++K)
			{
				float* M=Actor->Mat+12*K;
				for (int J=0; J<4; ++J)
				{
					FVec V{M[J],M[4+J],M[8+J]};
					V=J==3 ? P+Offset+Rotate(V-P,Turn) : Rotate(V,Turn);
					M[J]=V.X; M[4+J]=V.Y; M[8+J]=V.Z;
				}
			}
		}
		FVec SolveArm(FVec Root,FVec Hand,FVec& Elbow,float Upper,float Lower,float Scale) const
		{
			if (Board) return Elbow+(Root-Elbow).Unit()*Upper;
			// Ease into full extension. Let the shoulder absorb the last
			// centimetres instead of snapping the elbow to a hard stop.
			const float Max=(Upper+Lower)*.999f, Soft=.013f*Scale;
			const float Raw=std::max((Hand-Root).Length(),.129f*Scale);
			const float U=std::clamp(Max+Soft-Raw,0.f,2.f*Soft);
			const float Reach=Raw<Max-Soft ? Raw : Max-U*U/(4.f*Soft);
			const FVec Socket=Hand-(Hand-Root).Unit()*Reach;
			Elbow=Bend(Socket,Hand,Elbow-Socket,Upper,Lower);
			return Socket;
		}
		// Keep the resolved hand and weapon together. A strapped shield
		// controls the forearm as well. Allow the shoulder girdle to
		// follow the bind instead of scaling either arm bone.
		void Arm(const FBasis& Space,int Shoulder) const
		{
			float* M=Actor->Mat;
			const float S=Shoulder==5 ? 1.f : -1.f;
			const FVec BindShoulder{.195f*S,1.445f,-.005f}, BindElbow{.35929313f*S,1.2184327f,-.02f}, BindWrist{.49083725f*S,1.0131373f,.015f};
			const FVec Root=Joint(M,Shoulder,BindShoulder);
			if (Square(Roll)>0.f)
			{
				// Rotate the whole glove around the handle's centre line
				// before applying the deflection. Both endpoints stay put.
				FPart Grip;
				Grip.Pivot=Start;
				Grip.D.Turn=Roll;
				Grip.Actor=Actor;
				Grip.Apply(Space,Shoulder+2,Shoulder+2);
			}
			Apply(Space,Shoulder+1,Shoulder+2);
			const FVec Hand=Joint(M,Shoulder+2,BindWrist);
			FVec Elbow=Joint(M,Shoulder+1,BindElbow);
			const float Upper=(BindElbow-BindShoulder).Length(), Lower=(BindWrist-BindElbow).Length();
			const FVec Socket=SolveArm(Root,Hand,Elbow,Upper,Lower,1.f);
			if (!Board)
			{
				// The cuff pronates with the corrected grip. Use the palm
				// frame as the roll reference, then remove wrist flexion
				// by fitting the forearm back onto its two pivots.
				if (!Actor->Player && Actor->Role!=Bow)
					std::copy_n(M+12*(Shoulder+2),12,M+12*(Shoulder+1));
				Fit(M,Shoulder+1,BindElbow,BindWrist,Elbow,Hand);
			}
			else
			{
				// Independent wrist and elbow blends can pull the glove off
				// the handle. Keep the shield strapped to the forearm.
				const FVec Offset=Joint(M,Shoulder+1,BindWrist)-Hand;
				const auto Shift=[&](int J)
				{
					float* T=M+12*J;
					T[3]+=Offset.X; T[7]+=Offset.Y; T[11]+=Offset.Z;
				};
				Shift(Shoulder+2);
				if (Actor->Player)
					for (int J=32; J<=46; ++J) Shift(J);
			}
			Fit(M,Shoulder,BindShoulder,BindElbow,Socket,Elbow);
		}
		void Move(FVec Axis,FVec At,float Amount)
		{
			const FVec Lever=Cross(At-(Pivot+D.Shift),Axis);
			const float Soft=Board ? .12f : .054f;
			const float Lambda=Amount/(Square(Lever)+Soft);
			const float Reach=Actor->Player ? .075f : .115f;
			D.Shift=Limit(D.Shift+Axis*(Lambda*Soft),Reach);
			D.Turn=Limit(D.Turn+Lever*Lambda,Board ? .52f : .82f);
			Update();
		}
		float Support(FVec U) const
		{
			const float W=Width*U.Dot(X), H=Height*U.Dot(Y);
			return std::sqrt(W*W+H*H)+Radius*std::abs(U.Dot(N));
		}
	};

	struct FBody
	{
		FPart Rod, Guard;
		FVec Skull{},Chest{};
		FVec Shoulder[2]{}, Elbow[2]{}, Wrist[2]{};
		const FHistory* Last=nullptr;
		void Init(FCombatant& C,const FHistory* Prev,float Decay)
		{
			Last=Prev;
			const FBasis Space(C);
			auto Point=[&](int J,FVec V){return Space.World(Joint(C.Mat,J,V));};
			const FVec E{.35929313f,1.2184327f,-.020f}, W{.49083725f,1.0131373f,.015f};
			const FVec Z{0,0,1};
			Rod.Actor=Guard.Actor=&C;
			if (!C.Player)
			{
				Skull=Point(4,{0,1.665f,.015f});
				Chest=Point(3,{0,1.33f,0});
				for (int Side=0; Side<2; ++Side)
				{
					const int JointId=Side ? 11 : 5;
					const float Sign=Side ? -1.f : 1.f;
					Shoulder[Side]=Point(JointId,{.195f*Sign,1.445f,-.005f});
					Elbow[Side]=Point(JointId+1,{E.X*Sign,E.Y,E.Z});
					Wrist[Side]=Point(JointId+((Side || C.Role==Bow || C.Bare) ? 2 : 1),{W.X*Sign,W.Y,W.Z});
				}
			}
			Rod.Weight=C.Player ? .52f : 1.f;
			Guard.Weight=C.Player ? .15f : .34f;
			if (Prev)
			{
				Rod.D={Prev->Blade.Shift*Decay,Prev->Blade.Turn*Decay};
				Guard.D={Prev->Shield.Shift*Decay,Prev->Shield.Turn*Decay};
			}
			if (C.Role==Bow)
			{
				const float H=C.Side ? .62f : .74f;
				const FVec G=W+FVec{.044f,-.070f,.024f};
				const float T=C.Side ? .79f : .872f;
				Rod.Pivot=C.Player ? Point(17,{}) : Point(7,G);
				Rod.Start=C.Player ? Point(28,{0,-T,0}) : Point(7,G+Z*(-H));
				Rod.End=C.Player ? Point(24,{0,T,0}) : Point(7,G+Z*H);
				Rod.Radius=.029f*C.Scale;
				Rod.Weight*=.65f;
			}
			else
			{
				// Match the bases in close_weapons.shield and close_spear.build.
				const FVec Axis=(W-E).Unit(), Normal=Cross(Z,Axis).Unit();
				const FVec Centre=E+(W-E)*.72f+FVec{.075f,0,0}+Normal*.035f;
				Guard.Pivot=Point(6,E);
				Guard.Start=Guard.End=Point(6,Centre);
				Guard.Across=(Point(6,Centre+Axis)-Guard.Start).Unit();
				Guard.Face=(Point(6,Centre+Normal)-Guard.Start).Unit();
				Guard.Width=(C.Side ? .372f : .275f)*C.Scale;
				Guard.Height=(C.Side ? .372f : .415f)*C.Scale;
				Guard.Radius=.069f*C.Scale;
				Guard.Board=!C.Bare;
				if (!C.Side)
					Guard.Start=Guard.End=Guard.Start-Cross(Guard.Across,Guard.Face)*(.105f*C.Scale);
				Guard.Update();
				const bool Pike=C.Role==Spear;
				const FVec Grip=FVec{-W.X,W.Y,W.Z} + (Pike ?
					FVec{-Axis.X,Axis.Y,0}.Unit()*.092f : FVec{-.04466f,-.06993f,.024f});
				const FVec Along=Pike ? Z : FVec{0,.22f,1}.Unit();
				Rod.Pivot=Point(12,{-E.X,E.Y,E.Z});
				Rod.Start=Point(13,Grip+Along*(Pike ? -1.04f : .048f));
				Rod.End=Point(13,Grip+Along*(Pike ? 2.019f : (C.Side ? .82f : .94f)+(C.Bare ? .12f : 0.f)));
				Rod.Radius=(Pike ? .031f : .035f)*C.Scale;
				if (!C.Player)
				{
					// A high guard or a backhand can fold the palm back
					// over the sleeve. Roll the grip around the haft to
					// share that effort with the forearm. The sine of the
					// azimuth error stays continuous across the wrap.
					const FVec Knuckle=W+(W-E);
					const FVec Palm=(Point(13,{-Knuckle.X,Knuckle.Y,Knuckle.Z})-Wrist[1]).Unit();
					const FVec Arm=(Wrist[1]-Elbow[1]).Unit();
					const FVec Shaft=(Rod.End-Rod.Start).Unit();
					const float Alignment=Palm.Dot(Arm);
					const float Weight=std::clamp((.69f-Alignment)*1.63f,0.f,1.f);
					const float Twist=Cross(Palm,Arm).Dot(Shaft);
					// Near opposition the cross product alone loses the
					// turn direction. Carry the overhand spear grip through
					// on the thumb side rather than reversing mid-thrust.
					const float Over=Pike ? std::clamp((.42f-Alignment)*.92f,0.f,1.f) : 0.f;
					const float Carry=5.f*Over*Over*std::clamp(1.3f+2.f*Twist,0.f,1.f);
					Rod.Roll=Shaft*(Twist*Weight*(Pike ? 1.12f : 1.25f)+Carry);
					Wrist[1]=Rod.Start+Rotate(Wrist[1]-Rod.Start,Rod.Roll);
				}
			}
			Rod.Update();
		}
		void Commit()
		{
			FCombatant& C=*Rod.Actor;
			const FBasis Space(C);
			if (C.Role==Bow)
			{
				if (C.Player) Rod.Apply(Space,17,61);
				else
				{
					Rod.Arm(Space,5);
					Rod.Arm(Space,11);
					Rod.Apply(Space,17,18);
				}
				return;
			}
			Rod.Arm(Space,11);
			if (C.Player)
			{
				Guard.Apply(Space,32,46);
				Rod.Apply(Space,47,61);
			}
			if (Guard.Board) Guard.Arm(Space,5);
		}
	};
	static void Separate(FPart& L,FPart& R,FVec U,float Depth,FVec P)
	{
		const float Amount=std::min(.145f,Depth+.00035f)/(L.Weight+R.Weight);
		L.Move(U,P,Amount*L.Weight);
		R.Move(U,P,-Amount*R.Weight);
		if (Depth>.002f && L.Actor!=R.Actor && L.Actor->Side!=R.Actor->Side)
		{
			const float Strength=std::min(1.f,Depth*11.f);
			L.Actor->Impact=std::max(L.Actor->Impact,Strength);
			R.Actor->Impact=std::max(R.Actor->Impact,Strength);
		}
	}
	// A long haft may be clear of the shield but cross the head of
	// the soldier one file back. Deflect it around the animated head
	// and breastplate before giving the shield the final say.
	static void Avoid(FPart& Rod,const FBody& Other)
	{
		if (Other.Rod.Actor->Player) return;
		// Reject files out of reach before checking the animated sleeves.
		const FVec Axis0=Rod.B-Rod.A;
		const FVec ToChest=Other.Chest-Rod.A;
		const float U=std::clamp(ToChest.Dot(Axis0)/std::max(1.e-6f,Square(Axis0)),0.f,1.f);
		if (Square(ToChest-Axis0*U)>1.21f) return;
		const float Size=Other.Rod.Actor->Scale;
		// Closest points on the shaft and a capsule. Recompute the
		// elbow/wrist from the current guard correction each iteration.
		auto Sleeve=[&](FVec Start,FVec End,float Radius)
		{
			const FVec A=Rod.B-Rod.A, B=End-Start, D=Rod.A-Start;
			const float AA=Square(A), BB=Square(B), AB=A.Dot(B), AD=A.Dot(D), BD=B.Dot(D);
			if (AA<1.e-7f || BB<1.e-7f) return;
			const float Det=AA*BB-AB*AB;
			float S=Det>1.e-7f ? std::clamp((AB*BD-AD*BB)/Det,0.f,1.f) : 0.f;
			const float T=std::clamp((BD+S*AB)/BB,0.f,1.f);
			S=std::clamp((T*AB-AD)/AA,0.f,1.f);
			const FVec P=Rod.A+A*S, Delta=P-(Start+B*T);
			const float Gap=Radius*Size+Rod.Radius;
			if (Square(Delta)>=Gap*Gap) return;
			const float Dist=Delta.Length();
			const FVec Normal=Dist>1.e-6f ? Delta*(1.f/Dist) : Cross(A,B).Unit();
			Rod.Move(Normal,P,std::min(.1f,Gap-Dist)*.87f);
		};
		for (int Arm=0; Arm<2; ++Arm)
		{
			const auto& Tool=Arm || !Other.Guard.Board ? Other.Rod : Other.Guard;
			FVec Elbow=Tool.Pivot+Tool.D.Shift+Rotate(Other.Elbow[Arm]-Tool.Pivot,Tool.D.Turn);
			const FVec Wrist=Elbow+Rotate(Other.Wrist[Arm]-Other.Elbow[Arm],Tool.D.Turn);
			const FVec Root=Other.Shoulder[Arm];
			// Use bind lengths here too. The free wrist can move relative
			// to the elbow while the glove turns around the haft.
			constexpr FVec Shoulder{.195f,1.445f,-.005f}, Hinge{.35929313f,1.2184327f,-.02f};
			constexpr FVec Hand{.49083725f,1.0131373f,.015f};
			const float Upper=(Hinge-Shoulder).Length()*Size;
			const float Lower=(Hand-Hinge).Length()*Size;
			const FVec Socket=Tool.SolveArm(Root,Wrist,Elbow,Upper,Lower,Size);
			Sleeve(Elbow,Wrist,.076f);
			Sleeve(Socket,Elbow,.115f);
		}
		auto Clear=[&](FVec Centre,float Radius)
		{
			const FVec Shaft=Rod.B-Rod.A;
			const float T=std::clamp((Centre-Rod.A).Dot(Shaft)/std::max(1.e-6f,Square(Shaft)),0.f,1.f);
			const FVec P=Rod.A+Shaft*T, Offset=P-Centre;
			const float Reach=Size*Radius+Rod.Radius, D2=Square(Offset);
			if (D2>=Reach*Reach) return;
			const float D=std::sqrt(D2);
			const FVec Axis=D>.00001f ? Offset*(1.f/D) : FVec{0,1,0};
			Rod.Move(Axis,P,std::min(.105f,Reach-D)*.85f);
		};
		Clear(Other.Chest,.204f);
		Clear(Other.Skull,.145f);
	}
	static void ClearGuard(FPart& Guard,const FBody& Other)
	{
		if (!Guard.Board || Other.Rod.Actor->Player) return;
		// Closest point on the projected shield. The curved rim leaves
		// room to slide off sideways as a soldier passes the guard.
		auto Clear=[&](FVec Centre,float Radius)
		{
			const FVec Q=Centre-Guard.A;
			if (Square(Q)>.52f) return;
			const float X=Q.Dot(Guard.X), Y=Q.Dot(Guard.Y);
			const float Extent=std::hypot(X/Guard.Width,Y/Guard.Height);
			const FVec P=Guard.A+(Guard.X*X+Guard.Y*Y)*(1.f/std::max(Extent,1.f));
			const FVec Delta=P-Centre;
			const float Gap=Guard.Radius+Radius*Other.Rod.Actor->Scale;
			if (Square(Delta)>=Gap*Gap) return;
			const float Dist=Delta.Length();
			if (Dist>.00001f) Guard.Move(Delta*(1.f/Dist),P,.78f*(Gap-Dist));
		};
		Clear(Other.Chest,.22f);
		Clear(Other.Skull,.15f);
	}
	static void Boards(FPart& L,FPart& R)
	{
		const FVec D=L.A-R.A;
		if (Square(D)>.93f) return;
		float Best=1.f;
		FVec Axis;
		for (const FVec& U : {L.N,R.N,D.Unit(),Cross(L.N,R.N).Unit(),
			(D-L.N*D.Dot(L.N)).Unit(),(D-R.N*D.Dot(R.N)).Unit()})
		{
			const float Gap=L.Support(U)+R.Support(U)-std::abs(D.Dot(U));
			if (Gap<=0) return;
			if (Gap<Best) { Best=Gap; Axis=U*(D.Dot(U)<0 ? -1.f : 1.f); }
		}
		Separate(L,R,Axis,Best,(L.A+R.A)*.5f);
	}
	static void RodBoard(FPart& L,FPart& R,const FHistory* OldRod=nullptr,const FHistory* OldGuard=nullptr)
	{
		// Clip the complete blade segment to the projected shield ellipse.
		// An endpoint-only test misses a haft running through a rim.
		const FVec D=L.B-L.A, Q=L.A-R.A;
		const float W=R.Width+L.Radius, H=R.Height+L.Radius;
		const float X=Q.Dot(R.X)/W,Y=Q.Dot(R.Y)/H, DX=D.Dot(R.X)/W,DY=D.Dot(R.Y)/H;
		const float A=DX*DX+DY*DY, B=X*DX+Y*DY, C=X*X+Y*Y-1.f;
		const float Disc=B*B-A*C;
		if (Disc<0 || (A<1.e-9f && C>0)) return;
		const float S=std::sqrt(Disc);
		const float Lo=A<1.e-9f ? 0.f : std::max(0.f,(-B-S)/A);
		const float Hi=A<1.e-9f ? 1.f : std::min(1.f,(-B+S)/A);
		if (Hi<Lo) return;
		const float Z=Q.Dot(R.N), DZ=D.Dot(R.N);
		const float P=Z+DZ*Lo,T=Z+DZ*Hi;
		const float Pad=L.Radius+R.Radius+.002f;
		// A thrust within 30 degrees of the normal has very little projected
		// length. Use its actual crossing point to choose the deflection side.
		const bool Through=DZ*DZ>.75f*Square(D) && P*T<0.f;
		const float U=Through ? -Z/DZ : std::clamp(-B/std::max(A,1.e-9f),Lo,Hi);
		// Work in the old and new shield frames. Catch a fast blade even
		// if it crosses the entire thickness while the guard is turning.
		if (OldRod && OldGuard && OldGuard->GuardNormal.Dot(R.N)>.75f)
		{
			for (const float Along : {Lo,Hi,U})
			{
				const float Now=Z+DZ*Along;
				if (std::abs(Now)>.48f) continue;
				const FVec Prior=OldRod->Base+(OldRod->Tip-OldRod->Base)*Along-OldGuard->GuardAt;
				const float Was=Prior.Dot(OldGuard->GuardNormal);
				if (Now*Was>=0.f || std::abs(Was)<.5f*Pad || std::abs(Was-Now)>.6f) continue;
				const float Frac=Was/(Was-Now);
				const float AtX=(1-Frac)*Prior.Dot(OldGuard->GuardX)/W+Frac*(X+DX*Along);
				const float AtY=(1-Frac)*Prior.Dot(OldGuard->GuardY)/H+Frac*(Y+DY*Along);
				if (AtX*AtX+AtY*AtY>.99f) continue;
				Separate(L,R,R.N*(Was>0.f ? 1.f : -1.f),Pad+std::abs(Now),L.A+D*Along);
				return;
			}
		}
		if (std::min(P,T)>=Pad)
		{
			// The forged boss rises 60 mm above the curved wooden face.
			// Its centre on a heater sits above the centre of the disk.
			const FVec Centre=R.A+(R.N*.04f+R.Y*(R.Actor->Side ? 0.f : .105f))*R.Actor->Scale;
			const float Along=std::clamp((Centre-L.A).Dot(D)/std::max(Square(D),1.e-8f),Lo,Hi);
			const FVec Point=L.A+D*Along, Delta=Point-Centre;
			const float Reach=.069f*R.Actor->Scale+L.Radius;
			if (Square(Delta)<Reach*Reach)
				Separate(L,R,Delta.Unit(),Reach-Delta.Length(),Point);
			return;
		}
		if (std::max(P,T)<=-Pad) return;
		// Choose the nearer free face or slide the steel around the edge
		// if the full span is already too deep for a direct recoil.
		const float Sign=P+T>=0 ? 1.f : -1.f;
		const float Plane=Pad-std::min(P*Sign,T*Sign);
		const FVec V=R.X*((X+U*DX)/W)+R.Y*((Y+U*DY)/H);
		const FVec Side=Square(V)>1.e-7f ? V.Unit() : R.X;
		const float Slide=R.Support(Side)+L.Radius-Side.Dot(Q+D*U);
		if (Slide<Plane && Slide>0.f) Separate(L,R,Side,Slide,L.A+D*U);
		else Separate(L,R,R.N*Sign,Plane,L.A+D*(P*Sign<T*Sign ? Lo : Hi));
	}
	static void Rods(FPart& L,FPart& R,const FHistory* PrevL=nullptr,const FHistory* PrevR=nullptr)
	{
		const FVec A=L.B-L.A,B=R.B-R.A,D=L.A-R.A;
		const float AA=Square(A), BB=Square(B), AB=A.Dot(B), AD=A.Dot(D), BD=B.Dot(D);
		if (AA<1.e-8f || BB<1.e-8f) return;
		auto Clamp=[](float T){return std::clamp(T,0.f,1.f);};
		const float Det=AA*BB-AB*AB;
		float S=Det>1.e-7f ? Clamp((AB*BD-AD*BB)/Det) : 0.f;
		const float T=Clamp((BD+S*AB)/BB);
		S=Clamp((T*AB-AD)/AA);
		const FVec P=L.A+A*S, Q=R.A+B*T, U=P-Q;
		const float Gap=L.Radius+R.Radius+.002f;
		// If the nearest points swapped sides between frames, sweep
		// their relative path rather than letting two thin blades tunnel.
		if (PrevL && PrevR && Square(U)<.16f)
		{
			const FVec Past=PrevL->Base+(PrevL->Tip-PrevL->Base)*S
				-PrevR->Base-(PrevR->Tip-PrevR->Base)*T;
			const FVec Motion=U-Past;
			if (Past.Dot(U)<0.f && Square(Motion)<.36f && Square(Motion)>1.e-8f)
			{
				const FVec Mid=Past+Motion*Clamp(-Past.Dot(Motion)/Square(Motion));
				if (Square(Mid)<Gap*Gap && Square(Past)>1.e-6f)
				{
					Separate(L,R,Past.Unit(),Gap-U.Dot(Past.Unit()),(P+Q)*.5f);
					return;
				}
			}
		}
		if (Square(U)>=Gap*Gap) return;
		const float Dist=U.Length();
		const FVec N=Dist>1.e-6f ? U*(1.f/Dist) : Cross(A,B).Unit();
		Separate(L,R,N,Gap-Dist,(P+Q)*.5f);
	}

	void Solve(FCombatant* Actors,int Count,float Dt)
	{
		Count=std::min(MaxCount,Count);
		std::array<FBody,MaxCount> Body{};
		const float Decay=std::exp(-12.f*std::clamp(Dt,0.f,.2f));
		for (int I=0; I<Count; ++I)
		{
			const FHistory* Last=nullptr;
			for (const auto& Item : History) if (Item.Id>=0 && Item.Id==Actors[I].Id && Dt<.14f) { Last=&Item; break; }
			Body[I].Init(Actors[I],Last,Decay);
		}
		// Camera distance changes the incoming draw order. Keep constraints
		// in stable battle order so a turn of the head cannot reorder binds.
		std::sort(Body.begin(),Body.begin()+Count,[](const FBody& A,const FBody& B)
			{ return A.Rod.Actor->Id < B.Rod.Actor->Id; });
		// Build a stable candidate list once for all 16 passes. Deflections
		// rotate about fixed pivots with at most .115 m of translation.
		// Reserve .2 m per weapon for the .4 m sweep, .515 m per shield
		// for board contact, and .91 m for the 1.1 m chest rejection.
		struct FReach { float Rod, Guard, Chest, Head; } Bounds[MaxCount];
		struct FPair
		{
			uint8_t Other;
			bool LeftCut, RightCut, Boards, Blades, LeftArm, RightArm, LeftGuard, RightGuard;
		};
		FPair Pairs[MaxCount*(MaxCount-1)/2];
		int Ends[MaxCount], Entries=0;
		for (int I=0; I<Count; ++I)
		{
			const auto& C=Body[I];
			const FVec P=C.Rod.Pivot;
			// Absent volumes are outside even the original 6 m cutoff.
			Bounds[I]={std::max((C.Rod.Start-P).Length(),(C.Rod.End-P).Length())+.32f,
				C.Guard.Board ? (C.Guard.Pivot-P).Length()+(C.Guard.Start-C.Guard.Pivot).Length()+.63f : -10.f,
				C.Rod.Actor->Player ? -10.f : (C.Chest-P).Length()+.91f,
				C.Rod.Actor->Player ? -10.f : std::max((C.Skull-P).Length(),(C.Chest-P).Length())+.25f};
		}
		for (int I=0; I<Count; ++I)
		{
			for (int J=I+1; J<Count; ++J)
			{
				const float D=(Body[I].Rod.Pivot-Body[J].Rod.Pivot).Length();
				if (D>6.f) continue;
				const auto& A=Bounds[I];
				const auto& B=Bounds[J];
				const FPair P{uint8_t(J),D<=A.Rod+B.Guard,D<=A.Guard+B.Rod,D<=A.Guard+B.Guard,
					D<=A.Rod+B.Rod,D<=A.Rod+B.Chest,D<=A.Chest+B.Rod,D<=A.Guard+B.Head,D<=A.Head+B.Guard};
				if (P.LeftCut || P.RightCut || P.Boards || P.Blades || P.LeftArm || P.RightArm || P.LeftGuard || P.RightGuard)
					Pairs[Entries++]=P;
			}
			Ends[I]=Entries;
		}
		// The last iterations resolve blade and guard constraints after
		// the body and the swept paths have been accounted for.
		for (int Pass=0; Pass<16; ++Pass)
		for (int I=0; I<Count; ++I)
		{
			auto& L=Body[I];
			if (L.Guard.Board) RodBoard(L.Rod,L.Guard);
			for (int K=I ? Ends[I-1] : 0; K<Ends[I]; ++K)
			{
				const FPair& P=Pairs[K];
				auto& R=Body[P.Other];
				if (Pass<11)
				{
					if (P.LeftArm) Avoid(L.Rod,R);
					if (P.RightArm) Avoid(R.Rod,L);
					if (P.LeftGuard) ClearGuard(L.Guard,R);
					if (P.RightGuard) ClearGuard(R.Guard,L);
				}
				const FHistory* PrevL=Pass<2 ? L.Last : nullptr;
				const FHistory* PrevR=Pass<2 ? R.Last : nullptr;
				if (P.Blades) Rods(L.Rod,R.Rod,PrevL,PrevR);
				if (P.LeftCut) RodBoard(L.Rod,R.Guard,PrevL,PrevR);
				if (P.RightCut) RodBoard(R.Rod,L.Guard,PrevR,PrevL);
				if (P.Boards) Boards(L.Guard,R.Guard);
			}
		}
		for (int I=0; I<Count; ++I)
		{
			auto& L=Body[I];
			L.Commit();
			History[I]={L.Rod.Actor->Id,L.Rod.D,L.Guard.D,L.Rod.B,L.Rod.A,
				L.Guard.A,L.Guard.N,L.Guard.X,L.Guard.Y};
		}
		for (int I=Count; I<MaxCount; ++I) History[I].Id=-1;
	}
};
}

