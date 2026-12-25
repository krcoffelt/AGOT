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
		Strand::FCarriage Carriage;
		Strand::FFootwork Feet;
		FStrandMotion Motion;
		float LastSeen=-1.f, Pressure=0.f;
	};

	FStrandRig Palette, MiddlePalette;
	TArray<float> MiddleMatrices;
	int32 MiddleCount=0;
	TArray<float> Matrices;
	TMap<int32,FReaction> Reactions;
	TMap<int32,float> Blows;
	// Kept apart from the reactions: a body lies where it fell even after the camera has been elsewhere.
	struct FFallen { Strand::FTumble Body; float LastSeen=-1.f, Landed=-99.f; };
	TMap<int32,FFallen> Fallen;
	static constexpr int32 MostFallen=384;
	TArray<Strand::FCombatant> Actors;
	Strand::FContact Contact;
	int32 Count=0;
	bool HasViewHands=false;
	Strand::FFootwork PlayerFeet;
	int32 FighterIds[Capacity+1]={};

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
		Make(Palette,Bones,Capacity+1); // reserve the last available row for the player's hands
		Make(MiddlePalette,MiddleBones,MiddleCapacity);
		Matrices.SetNumZeroed(Palette.Rows*Stride);
		MiddleMatrices.SetNumZeroed(MiddleCapacity*MiddleStride);
		Actors.Reserve(Palette.Rows);
	}
	void Reset()
	{
		Reactions.Reset();
		Blows.Reset();
		Fallen.Reset();
		Actors.Reset();
		Contact=Strand::FContact{};
		HasViewHands=false;
		PlayerFeet={};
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
		float A,float C,float Mix,float Dt,float Time,float Yaw)
	{
		FReaction& State=Reactions.FindOrAdd(Id);
		if (Time-State.LastSeen>.12f) State=FReaction{};
		State.LastSeen=Time;
		float Base[19*12];
		const bool MovingAction=Legs.Action==1 || Legs.Action==2;
		if (MovingAction)
			FMemory::Memcpy(Base,Sample(Rig,Legs.A,Legs.C,Legs.Mix,Row),12*Rig.Joints*sizeof(float));
		float* M=Sample(Rig,A,C,MovingAction ? 1.f : Mix,Row);
		State.Motion.Step(M,MovingAction ? Base : nullptr,Legs,Mix,Dt,Yaw,Rig.Joints==19);
		return M;
	}
	// A man who is killed or knocked down stops following the clip and falls with the speed he had. The clip
	// remains as the way he tries to fall. While he gets up the clip takes him back, bit by bit.
	void Tumble(const Strand::FBattle& B,Strand::FCombatant& A,float Dt,float Time)
	{
		using namespace Strand;
		const int I=A.Id;
		const bool Dead=B.Dead[I]>0.f, Down=Dead || B.Act[I]==EAct::Down;
		FFallen* F=Fallen.Find(I);
		if (!F) return;
		FTumble& T=F->Body;
		T.Open=B.Open();
		const float Away=Time-F->LastSeen;
		F->LastSeen=Time;
		if (!Down && B.Act[I]!=EAct::Rise) { T.Active=false; return; }
		// He went down while nobody was looking: the clip already has him lying there.
		if (!T.Active && (!Down || Away>.12f)) return;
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
	int32 MiddleSoldier(const FStrandRig& Rig,float A,float C,float Mix)
	{
		check(MiddleCount<MiddleCapacity && Rig.Joints<=MiddleBones);
		float* M=MiddleMatrices.GetData()+MiddleCount*MiddleStride;
		const FStrandSample First(Rig,A), Second(Rig,C);
		for (int32 K=0; K<12*Rig.Joints; ++K) M[K]=FMath::Lerp(First[K],Second[K],Mix);
		return MiddleCount++;
	}
	static void Send(UTexture2D* To,const float* From,int32 Joints,int32 Rows)
	{
		if (!Rows) return;
		const uint32 Pitch=Joints*12*sizeof(float);
		const FUpdateTextureRegion2D* Region=new FUpdateTextureRegion2D(0,0,0,0,Joints*3,Rows);
		uint8* Upload=static_cast<uint8*>(FMemory::Malloc(Rows*Pitch));
		FMemory::Memcpy(Upload,From,Rows*Pitch);
		To->UpdateTextureRegions(0,1,Region,Pitch,16,Upload,
			[](uint8* Data,const FUpdateTextureRegion2D* Area){FMemory::Free(Data); delete Area;});
	}
	// The near rig and ordinary crowd sample exactly the same base clips.
	int32 Soldier(const Strand::FBattle& B,int32 I,const FStrandRig& Rig,float A,float C,float Mix,
		const FStrandStride& Legs,float Dt,float Time)
	{
		check(Count<Capacity && Rig.Joints>=17 && Rig.Joints<=19);
		const int32 Row=Count++;
		FighterIds[Row]=I;
		float* M=Layer(I,Rig,Row,Legs,A,C,Mix,Dt,Time,B.Yaw[I]);
		const float Size=Strand::DrawnTall(I,B.Seed[I]);
		Strand::FCombatant Lying{I,int(B.Arm[I]),int(B.Side[I]),{B.X[I],B.Y[I],B.Z[I]},B.Yaw[I],Size,M};
		Tumble(B,Lying,Dt,Time);
		if (B.Dead[I]<=0.f && B.Act[I]!=Strand::EAct::Down && !(B.Act[I]==Strand::EAct::Rise && B.ActT[I]<.84f))
		{
			Actors.Add(Strand::FCombatant{I,int(B.Arm[I]),int(B.Side[I]),{B.X[I],B.Y[I],B.Z[I]},B.Yaw[I],Size,M});
		}
		return Row;
	}
	int32 ThirdPerson(const Strand::FBattle& B,const Strand::FFighter& F,const FStrandRig& Rig,
		float A,float C,float Mix,const FStrandStride& Legs,float Dt,float Time)
	{
		const int32 Row=Count++;
		FighterIds[Row]=B.Player;
		float* M=Layer(B.Player,Rig,Row,Legs,A,C,Mix,Dt,Time,F.Yaw);
		if (!F.IsDown())
		{
			Strand::FCombatant Actor{B.Player,int(F.Hero.Kind),F.Hero.Side,F.Pos,F.Yaw,1.05f,M};
			PlayerFeet.Step(Actor,Dt,F.Dodging()<=0.f,F.Velocity(),F.Amp,F.Phase);
			Actors.Add(Actor);
		}
		else PlayerFeet={};
		return Row;
	}
	void Player(const Strand::FBattle& B, const Strand::FFighter& F, FStrandGrip& Grip, float* Pose,
		float Dt,float Left,float Right,const FVector& Origin,const FVector& Forward)
	{
		const int32 Row=Count++;
		check(Row<=Capacity);
		HasViewHands=true;
		PlayerFeet={};
		float* M=Matrices.GetData()+Row*Stride;
		const Strand::FVec At{float(Origin.X*.01),float(Origin.Z*.01),float(Origin.Y*.01)};
		const float Heading=float(FMath::Atan2(Forward.X,Forward.Y));
		const float Pitch=float(FMath::Asin(FMath::Clamp(Forward.Z,-1.,1.)));
		if (Dt>.16f) Grip.Reset();
		Grip.Sample(Pose,Dt,Left,Right,M,F);
		Grip.Motion.Step(M,F,Dt,Heading,Pitch);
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
			R.Carriage.Step(B,I,Actor.Mat,Dt);
			R.Recoil.Step(B,I,Actor.Mat,Dt);
			R.Feet.Step(Actor,Dt,B.Act[I]!=Strand::EAct::Dodge,{B.VX[I],0,B.VZ[I]},B.Amp[I],B.Phase[I]);
			R.Bearing.Step(B,Actor.Id,Actor.Mat,Time,Dt,.25f*Blows.FindRef(Actor.Id));
		}
		Contact.Solve(Actors.GetData(),Actors.Num(),Dt);
		Effects.Touches(Actors.GetData(),Actors.Num());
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
		Send(Palette.Bones,Matrices.GetData(),Bones,Count);
		Send(MiddlePalette.Bones,MiddleMatrices.GetData(),MiddleBones,MiddleCount);
		Actors.Reset();
		HasViewHands=false;
		Blows.Reset();
		Count=MiddleCount=0;
	}
};
