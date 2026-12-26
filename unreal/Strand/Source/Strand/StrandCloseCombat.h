#pragma once

#include "StrandMotion.h"
#include "StrandEffects.h"
#include "Core/StrandContact.h"
#include "Core/StrandExpressions.h"
#include "Core/StrandGroom.h"
#include "Core/StrandBearing.h"
#include "Core/StrandFootwork.h"
#include "Core/StrandRecoil.h"
#include "Core/StrandTumble.h"
#include "Core/StrandCarriage.h"
#include "Core/StrandGrasp.h"
#include "Core/StrandTrail.h"
#include "Core/StrandSiege.h"

// One row per fighter, shared by all material groups. An actor's simulation
// state follows its battle id even when the near list changes order.
struct FStrandCloseCombat
{
	static constexpr int32 Capacity=36;
	static constexpr int32 Bones=64;
	static constexpr int32 Stride=Bones*12;
	// Soldiers of the middle distance only need the joints of the ordinary clips.
	static constexpr int32 MiddleCapacity=200;
	static constexpr int32 MiddleBones=19;
	static constexpr int32 MiddleStride=MiddleBones*12;
	struct FReaction
	{
		Strand::FExpression Face;
		Strand::FGroom Hair;
		Strand::FBearing Bearing;
		Strand::FRecoil Recoil;
		Strand::FFootwork Feet;
		FStrandMotion Motion;
		Strand::FGrasp Grasp;
		float LastSeen=-1.f, Pressure=0.f;
	};

	FStrandRig Palette, MiddlePalette;
	TArray<float> MiddleMatrices;
	int32 MiddleCount=0;
	TArray<float> Matrices;
	TMap<int32,FReaction> Reactions;
	TArray<Strand::FCarriage> Carriages;      // of every man, so that his gait is the same in both of the finer models
	TMap<int32,float> Blows;
	// Kept apart from the reactions: a body lies where it fell even after the camera has been elsewhere.
	struct FFallen { Strand::FTumble Body; float LastSeen=-1.f, Landed=-99.f; };
	TMap<int32,FFallen> Fallen;
	static constexpr int32 MostFallen=1200;
	TArray<Strand::FCombatant> Actors;
	Strand::FVec ArrowTip;
	bool Nocked=false;
	Strand::FContact Contact;
	int32 Count=0;
	bool HasViewHands=false;
	float Aim=0.f;      // how far the player has raised his bow
	Strand::FFootwork PlayerFeet;
	Strand::FRecoil PlayerRecoil;
	int32 FighterIds[Capacity+1]={};
	// Below the poses of this frame each palette holds the same men's poses of the frame before, for the motion vectors.
	struct FStood { FVector4f At=FVector4f(0,0,0,0); bool Known=false; };
	struct FTrail
	{
		struct FRow { int32 Id=-1; FVector4f At=FVector4f(0,0,0,0); float Tall=1.f; };
		TArray<FRow> Now, Last;
		TArray<float> Final;
		TMap<int32,int32> Rows;
		void Note(int32 Id,const FVector4f& At,float Tall) { Now.Add({Id,At,Tall}); }
		void Reset() { Now.Reset(); Last.Reset(); Rows.Reset(); }
		// Fill the lower half. Whoever was not in this palette a frame ago takes his present pose to where he stood.
		void Write(float* Poses,int32 Width,int32 Half,const TArray<FStood>& Stood)
		{
			for (int32 Row=0; Row<Now.Num(); ++Row)
			{
				const FRow& Man=Now[Row];
				const float* Mine=Poses+Row*Width;
				const int32* Old=Rows.Find(Man.Id);
				FVector4f Was=Man.At;
				if (Old) Was=Last[*Old].At;
				else if (Stood.IsValidIndex(Man.Id) && Stood[Man.Id].Known) Was=Stood[Man.Id].At;
				FVector4f Step=Was-Man.At;
				// He was put somewhere else; he did not travel there.
				const bool Moved=FMath::Square(Step.X)+FMath::Square(Step.Y)+FMath::Square(Step.Z)<2.25f;
				if (!Moved) Step=FVector4f(0,0,0,0);
				Strand::TrailPose(Old && Moved ? Final.GetData()+*Old*Width : Mine,Poses+(Half+Row)*Width,Width/12,
					Step.X,Step.Y,Step.Z,Man.At.W,Step.W,Man.Tall);
			}
			Final.SetNumUninitialized(Now.Num()*Width,EAllowShrinking::No);
			if (Now.Num()) FMemory::Memcpy(Final.GetData(),Poses,Now.Num()*Width*sizeof(float));
			Swap(Now,Last);
			Now.Reset();
			Rows.Reset();
			for (int32 Row=0; Row<Last.Num(); ++Row) Rows.Add(Last[Row].Id,Row);
		}
	};
	static constexpr int32 HandsId=-2;
	// The ladders. A climber's whole pose follows the rungs; a man who carries one keeps his legs and takes hold of it.
	static bool Climb(const Strand::FBattle& B,int32 I,float* M,int32 Joints,float Tall)
	{
		if (!B.PoseClimber(I,M,Tall)) return false;
		for (int32 K=17; K<Joints; ++K) FMemory::Memcpy(M+12*K,M+48,12*sizeof(float));
		return true;
	}
	static bool Bear(const Strand::FBattle& B,int32 I,float* M,float Tall)
	{
		return B.PoseBearer(I,M,Tall);
	}
	static Strand::FVec Stands(const Strand::FBattle& B,int32 I)
	{
		return B.Stands(I);
	}
	FTrail Trail, MiddleTrail;
	TArray<FStood> Stood;
	// How far a man of the distant crowd has come since the last frame, in Unreal's axes and centimetres, backwards.
	FVector3f Back(const Strand::FBattle& B,int32 I) const
	{
		if (!Stood.IsValidIndex(I) || !Stood[I].Known) return FVector3f::ZeroVector;
		const FVector4f& W=Stood[I].At;
		const FVector3f D(W.X-B.X[I],W.Z-B.Z[I],W.Y-B.Y[I]);
		return D.SizeSquared()<2.25f ? D*100.f : FVector3f::ZeroVector;
	}

	void Open()
	{
		auto Make=[](FStrandRig& Rig,int32 Joints,int32 Rows)
		{
			Rig.Rows=Rows;
			Rig.Joints=Joints;
			auto* T=UTexture2D::CreateTransient(Joints*3,Rows,PF_A32B32G32R32F);
			T->SRGB=false;
			T->NeverStream=true;
			T->Filter=TF_Nearest;
			T->AddressX=T->AddressY=TA_Clamp;
			T->CompressionSettings=TC_HDR_F32;
			T->UpdateResource();
			Rig.Bones=T;
		};
		Make(Palette,Bones,2*(Capacity+1)); // reserve the last available row for the player's hands
		Make(MiddlePalette,MiddleBones,2*MiddleCapacity);
		Matrices.SetNumZeroed(Palette.Rows*Stride);
		MiddleMatrices.SetNumZeroed(MiddlePalette.Rows*MiddleStride);
		Actors.Reserve(Palette.Rows);
	}
	void Reset()
	{
		Reactions.Reset();
		Carriages.Reset();
		Blows.Reset();
		Fallen.Reset();
		Actors.Reset();
		Contact=Strand::FContact{};
		HasViewHands=false;
		PlayerFeet={};
		PlayerRecoil={};
		Trail.Reset();
		MiddleTrail.Reset();
		Stood.Reset();
		Count=MiddleCount=0;
	}
	void Event(const Strand::FBattleEvent& E)
	{
		using namespace Strand;
		const bool Hit=E.Type==EEvent::Blow && E.Met!=EMet::Air;
		if (!Hit && E.Type!=EEvent::ArrowHit && E.Type!=EEvent::Fall) return;
		const bool Blocked=Hit && (E.Met==EMet::Shield || E.Met==EMet::Weapon);
		const float Force=Hit ? FMath::Clamp(E.Strength,.35f,1.f) : .88f;
		float& Impact=Blows.FindOrAdd(E.Index);
		Impact=FMath::Max(Impact,Force*(Blocked ? .65f : 1.f));
	}
	float* Sample(const FStrandRig& Rig,float A,float C,float Mix,int32 Row)
	{
		float* M=Matrices.GetData()+Row*Stride;
		const FStrandSample First(Rig,A), Second(Rig,C);
		for (int32 K=0; K<12*Rig.Joints; ++K) M[K]=FMath::Lerp(First[K],Second[K],Mix);
		First.Body(Second,Mix,M);
		for (int32 K=Rig.Joints; K<Bones; ++K) FMemory::Memcpy(M+12*K,M+48,12*sizeof(float));
		return M;
	}
	float* Layer(int32 Id,const FStrandRig& Rig,int32 Row,const FStrandStride& Legs,
		float A,float C,float Mix,float Dt,float Time,float Yaw,int32 Both=INDEX_NONE,bool Falls=false)
	{
		FReaction& State=Reactions.FindOrAdd(Id);
		if (Time-State.LastSeen>.12f) State=FReaction{};
		State.LastSeen=Time;
		float Base[19*12];
		const bool MovingAction=Legs.Action==1 || Legs.Action==2;
		if (MovingAction)
			FMemory::Memcpy(Base,Sample(Rig,Legs.A,Legs.C,Legs.Mix,Row),12*Rig.Joints*sizeof(float));
		float* M=Sample(Rig,A,C,MovingAction ? 1.f : Mix,Row);
		// Both is the weapon of a man without a shield. Note how he holds it before anything moves his arms.
		if (Both!=INDEX_NONE) State.Grasp.Read(M,Both,Dt,Falls);
		State.Motion.Step(M,MovingAction ? Base : nullptr,Legs,Mix,Dt,Yaw,Rig.Joints==19);
		return M;
	}
	// A man who is killed or knocked down stops following the clip and falls with the speed he had. The clip
	// remains as the way he tries to fall. While he gets up the clip takes him back, bit by bit.
	void Tumble(const Strand::FBattle& B,Strand::FCombatant& A,float Dt,float Time)
	{
		using namespace Strand;
		const int I=A.Id;
		const bool Dead=B.Falling(I), Down=Dead || B.Act[I]==EAct::Down;
		FFallen* F=Fallen.Find(I);
		if (!F) return;
		FTumble& T=F->Body;
		T.Open=B.Open();
		const float Away=Time-F->LastSeen;
		F->LastSeen=Time;
		if (Away>.12f) T.Unseen();
		if (!Down && B.Act[I]!=EAct::Rise) { T.Active=false; return; }
		// He went down while nobody was looking: the clip already has him lying there.
		if (!T.Active && (!Down || !T.Known)) return;
		const FTaken& Blow=B.Taken[I];
		if (!T.Active)
		{
			const bool Struck=B.Time-Blow.Time<.2f;
			const FVec Push=Struck ? FVec{Blow.DirX,FMath::Max(-.35f,Blow.Up)*.6f,Blow.DirZ}*(48.f*FMath::Min(Blow.Force,7.f)) : FVec{};
			T.Start({B.VX[I],0,B.VZ[I]},Push,Struck ? Blow.High : 1.2f);
			F->Landed=Blow.Time;
		}
		else if (Blow.Time>F->Landed)
		{
			// Struck again on the ground, or on the way to it.
			T.Strike(FVec{Blow.DirX,.15f,Blow.DirZ}*(34.f*FMath::Min(Blow.Force,7.f)),Blow.High);
			F->Landed=Blow.Time;
		}
		if (!Down)
		{
			T.Rejoin(A,B.ActT[I]*1.9f,Dt);
			return;
		}
		// Whoever already lies here is something to land on.
		FTumble::FLump Lumps[FTumble::LumpsEach*4];
		int Lumped=0;
		if (!T.Asleep) for (const auto& Other : Fallen)
		{
			if (Lumped>=FTumble::LumpsEach*4) break;
			const FTumble& O=Other.Value.Body;
			if (Other.Key==I || !O.Active || !O.ForGood || (O.Body[0].P-T.Body[0].P).Length()>1.4f) continue;
			// Of two who are falling at once, one gives way.
			if (!O.Asleep && Other.Key>I) continue;
			Lumped+=O.Lumps(Lumps+Lumped);
		}
		T.Step(A,Dt,Dead,Lumps,Lumped);
	}
	void Forget(float Time)
	{
		if (Fallen.Num()<=MostFallen) return;
		Fallen.ValueSort([](const FFallen& L,const FFallen& R){return L.LastSeen>R.LastSeen;});
		int32 Kept=0;
		for (auto It=Fallen.CreateIterator(); It; ++It)
			if (++Kept>MostFallen*3/4 && It.Value().LastSeen<Time) It.RemoveCurrent();
	}
	// A row for a soldier of the middle distance: the crowd's own pose, so
	// that he does not move when the crowd's mesh takes over behind him.
	int32 MiddleSoldier(const Strand::FBattle& B,int32 I,const FStrandRig& Rig,float A,float C,float Mix,float Heading,float Dt,float Time)
	{
		check(MiddleCount<MiddleCapacity && Rig.Joints<=MiddleBones);
		if (Carriages.Num()!=B.Count) Carriages.SetNum(B.Count);
		float* M=MiddleMatrices.GetData()+MiddleCount*MiddleStride;
		const FStrandSample First(Rig,A), Second(Rig,C);
		for (int32 K=0; K<12*Rig.Joints; ++K) M[K]=FMath::Lerp(First[K],Second[K],Mix);
		const float Tall=Strand::DrawnTall(I,B.Seed[I]);
		if (!Climb(B,I,M,Rig.Joints,Tall) && !Bear(B,I,M,Tall))
		{
			Strand::FBearing::Raise(M,Rig.Joints,B.Aiming(I));
			if (!B.Falling(I) && B.Act[I]!=Strand::EAct::Down && B.Act[I]!=Strand::EAct::Rise)
			{
				Strand::FGrasp Grasp;
				const bool Bare=B.Bare(I);
				if (Bare) Grasp.Read(M,B.Arm[I],0.f);
				Carriages[I].Step(B,I,M,Dt);
				if (Bare) Grasp.Keep(M,B.Arm[I]);
			}
		}
		// Whoever fell close by goes on lying exactly as he did there when the lighter model takes over.
		if (const FFallen* F=Fallen.Find(I); F && F->Body.Active)
		{
			Strand::FCombatant Lying{I,int(B.Arm[I]),int(B.Side[I]),{B.X[I],B.Y[I],B.Z[I]},Heading,Tall,M};
			Tumble(B,Lying,Dt,Time);
		}
		const Strand::FVec P=Stands(B,I);
		MiddleTrail.Note(I,FVector4f(P.X,P.Y,P.Z,Heading),Tall);
		return MiddleCount++;
	}
	static void Send(UTexture2D* To,const float* From,int32 Joints,int32 First,int32 Rows)
	{
		if (!Rows) return;
		const uint32 Pitch=Joints*12*sizeof(float);
		const FUpdateTextureRegion2D* Region=new FUpdateTextureRegion2D(0,First,0,0,Joints*3,Rows);
		uint8* Upload=static_cast<uint8*>(FMemory::Malloc(Rows*Pitch));
		FMemory::Memcpy(Upload,From+First*Joints*12,Rows*Pitch);
		To->UpdateTextureRegions(0,1,Region,Pitch,16,Upload,
			[](uint8* Data,const FUpdateTextureRegion2D* Area){FMemory::Free(Data); delete Area;});
	}
	// The near rig and ordinary crowd sample exactly the same base clips.
	int32 Soldier(const Strand::FBattle& B,int32 I,const FStrandRig& Rig,float A,float C,float Mix,
		const FStrandStride& Legs,float Dt,float Time)
	{
		check(Count<Capacity && Rig.Joints>=17 && Rig.Joints<=19);
		if (Carriages.Num()!=B.Count) Carriages.SetNum(B.Count);
		const int32 Row=Count++;
		FighterIds[Row]=I;
		const bool Bare=B.Bare(I), Falls=B.Falling(I) || B.Act[I]==Strand::EAct::Down || (B.Act[I]==Strand::EAct::Rise && B.ActT[I]<.84f);
		float* M=Layer(I,Rig,Row,Legs,A,C,Mix,Dt,Time,B.Yaw[I],Bare ? int32(B.Arm[I]) : INDEX_NONE,Falls);
		const float Size=Strand::DrawnTall(I,B.Seed[I]);
		Strand::FCombatant Lying{I,int(B.Arm[I]),int(B.Side[I]),{B.X[I],B.Y[I],B.Z[I]},B.Yaw[I],Size,M};
		const Strand::FVec P=Stands(B,I);
		const bool Climbing=Climb(B,I,M,Bones,Size);
		Trail.Note(I,FVector4f(P.X,P.Y,P.Z,Climbing ? 0.f : B.Yaw[I]),Size);
		// His weapon is slung and both hands are busy: nothing for the fighting to touch.
		if (Climbing || Bear(B,I,M,Size)) return Row;
		Strand::FBearing::Raise(M,Rig.Joints,B.Aiming(I));
		Tumble(B,Lying,Dt,Time);
		if (!B.Falling(I) && B.Act[I]!=Strand::EAct::Down && !(B.Act[I]==Strand::EAct::Rise && B.ActT[I]<.84f))
		{
			Actors.Add(Strand::FCombatant{I,int(B.Arm[I]),int(B.Side[I]),{B.X[I],B.Y[I],B.Z[I]},B.Yaw[I],Size,M,false,0.f,0.f,Bare});
		}
		return Row;
	}
	int32 ThirdPerson(const Strand::FBattle& B,const Strand::FFighter& F,const FStrandRig& Rig,
		float A,float C,float Mix,const FStrandStride& Legs,float Dt,float Time)
	{
		const int32 Row=Count++;
		FighterIds[Row]=B.Player;
		float* M=Layer(B.Player,Rig,Row,Legs,A,C,Mix,Dt,Time,F.Yaw);
		if (Climb(B,B.Player,M,Bones,1.05f))
		{
			const Strand::FVec P=Stands(B,B.Player);
			Trail.Note(B.Player,FVector4f(P.X,P.Y,P.Z,0.f),1.05f);
			PlayerFeet={};
			return Row;
		}
		const bool Carries=Bear(B,B.Player,M,1.05f);
		if (F.Hero.Kind==Strand::EHeroKind::Bow && !F.IsDown())
		{
			// The bow follows his eyes while he draws, and sinks after the shot.
			Aim=F.Draw>0.f ? FMath::Max(Aim,FMath::SmoothStep(.12f,.55f,F.Draw)) : FMath::Max(0.f,Aim-Dt*2.6f);
			if (!Carries) Strand::FBearing::Raise(M,Rig.Joints,F.LookPitch*Aim);
		}
		Trail.Note(B.Player,FVector4f(F.Pos.X,F.Pos.Y,F.Pos.Z,F.Yaw),1.05f);
		if (!F.IsDown() && !Carries)
		{
			Strand::FCombatant Actor{B.Player,int(F.Hero.Kind),F.Hero.Side,F.Pos,F.Yaw,1.05f,M};
			PlayerRecoil.Step(B,B.Player,M,Dt);
			PlayerFeet.Step(Actor,Dt,F.Dodging()<=0.f,F.Velocity(),F.Amp,F.Phase);
			Actors.Add(Actor);
		}
		else { PlayerFeet={}; PlayerRecoil={}; }
		return Row;
	}
	void Player(const Strand::FBattle& B, const Strand::FFighter& F, FStrandGrip& Grip, float* Pose,
		float Dt,float Left,float Right,const FVector& Origin,const FVector& Forward)
	{
		const int32 Row=Count++;
		check(Row<=Capacity);
		HasViewHands=true;
		PlayerFeet={};
		PlayerRecoil={};
		float* M=Matrices.GetData()+Row*Stride;
		const Strand::FVec At{float(Origin.X*.01),float(Origin.Z*.01),float(Origin.Y*.01)};
		const float Heading=float(FMath::Atan2(Forward.X,Forward.Y));
		const float Pitch=float(FMath::Asin(FMath::Clamp(Forward.Z,-1.,1.)));
		if (Dt>.16f) Grip.Reset();
		Grip.Sample(Pose,Dt,Left,Right,M,F);
		Grip.Motion.Step(M,F,Dt,Heading,Pitch);
		// The hands move with their component, and Unreal knows where that was.
		Trail.Note(HandsId,FVector4f(0,0,0,0),1.f);
		Actors.Add(Strand::FCombatant{B.Player,int(F.Hero.Kind),F.Hero.Side,At,Heading,1.05f,M,true,Pitch});
		Pose[0]=Pose[1]=float(Row);
		Pose[2]=0.f;
	}
	void Finish(const Strand::FBattle& B,float Dt,float Time,FStrandEffects& Effects)
	{
		// Only live actors take part in contact. A falling head and its hair
		// continue following the death clip after the weapon has gone slack.
		for (auto& Actor : Actors)
		{
			if (Actor.Id==B.Player) continue;
			FReaction& R=Reactions.FindOrAdd(Actor.Id);
			if (Time-R.LastSeen>.12f) R=FReaction{};
			R.LastSeen=Time;
			const int I=Actor.Id;
			Carriages[I].Step(B,I,Actor.Mat,Dt);
			R.Recoil.Step(B,I,Actor.Mat,Dt);
			R.Feet.Step(Actor,Dt,B.Act[I]!=Strand::EAct::Dodge,{B.VX[I],0,B.VZ[I]},B.Amp[I],B.Phase[I]);
			R.Bearing.Step(B,Actor.Id,Actor.Mat,Time,Dt,.25f*Blows.FindRef(Actor.Id));
			if (Actor.Bare) R.Grasp.Keep(Actor.Mat,Actor.Role);
		}
		Contact.Solve(Actors.GetData(),Actors.Num(),Dt);
		// Where blades met, the other hand goes along with them.
		for (auto& Actor : Actors)
			if (Actor.Bare) Reactions.FindChecked(Actor.Id).Grasp.Keep(Actor.Mat,Actor.Role);
		Effects.Touches(Actors.GetData(),Actors.Num());
		// Where the point of the player's nocked arrow is on the screen. While there is none its joint is shrunk to nothing.
		Nocked=false;
		for (const auto& Actor : Actors)
		{
			if (Actor.Id!=B.Player || Actor.Role!=int(Strand::Bow)) continue;
			const int32 Joint=Actor.Player ? 19 : 18;      // the hands of the first person carry two more joints before it
			const float* M=Actor.Mat+Joint*12;
			if (M[2]*M[2]+M[6]*M[6]+M[10]*M[10]<.5f) break;
			Strand::FCombatant Drawn=Actor;
			if (Actor.Player) Drawn.Scale=1.f;
			ArrowTip=Strand::FContact::FBasis(Drawn).World(Strand::FContact::Joint(Actor.Mat,Joint,{0,0,.8f}));
			Nocked=true;
			break;
		}
		// Remember the finished pose, so that a fall can start from what was on the screen.
		for (const auto& Actor : Actors)
		{
			if (Actor.Id==B.Player) continue;
			FFallen& F=Fallen.FindOrAdd(Actor.Id);
			if (F.Body.Active) continue;
			F.Body.Watch(Actor,Time-F.LastSeen>.12f ? 0.f : Dt);
			F.LastSeen=Time;
		}
		Forget(Time);
		float Impact[Capacity+1]={};
		const int32 Soldiers=Count-int32(HasViewHands);
		for (const auto& Actor : Actors)
		{
			const int32 Row=int32((Actor.Mat-Matrices.GetData())/Stride);
			Impact[Row]=Actor.Impact;
		}
		for (int32 Row=0; Row<Soldiers; ++Row)
		{
			const int32 Id=FighterIds[Row];
			float* M=Matrices.GetData()+Row*Stride;
			FReaction& State=Reactions.FindOrAdd(Id);
			if (Time-State.LastSeen>.12f) State=FReaction{};
			State.LastSeen=Time;
			// A blade resting on a rim should give a single startle.
			// Keep combat events authoritative even during a prolonged bind.
			const float Strike=FMath::Max(0.f,Impact[Row]-State.Pressure);
			State.Pressure=FMath::Max(Impact[Row],State.Pressure*FMath::Exp(-7.f*Dt));
			const float Force=FMath::Max(.7f*Strike,Blows.FindRef(Id));
			State.Face.Step(M,Dt,B,Id,Force,Time);
			State.Hair.Step(M,Dt,B,Id,Force,Time);
		}
		for (auto It=Reactions.CreateIterator(); It; ++It)
			if (Time-It.Value().LastSeen>.25f) It.RemoveCurrent();
		check(Trail.Now.Num()==Count && MiddleTrail.Now.Num()==MiddleCount);
		Trail.Write(Matrices.GetData(),Stride,Capacity+1,Stood);
		MiddleTrail.Write(MiddleMatrices.GetData(),MiddleStride,MiddleCapacity,Stood);
		Send(Palette.Bones,Matrices.GetData(),Bones,0,Count);
		Send(Palette.Bones,Matrices.GetData(),Bones,Capacity+1,Count);
		Send(MiddlePalette.Bones,MiddleMatrices.GetData(),MiddleBones,0,MiddleCount);
		Send(MiddlePalette.Bones,MiddleMatrices.GetData(),MiddleBones,MiddleCapacity,MiddleCount);
		Stood.SetNum(B.Count);
		for (int32 I=0; I<B.Count; ++I)
		{
			const Strand::FVec P=Stands(B,I);
			Stood[I]={FVector4f(P.X,P.Y,P.Z,B.Yaw[I]),!B.Out[I]};
		}
		Actors.Reset();
		HasViewHands=false;
		Blows.Reset();
		Count=MiddleCount=0;
	}
};
