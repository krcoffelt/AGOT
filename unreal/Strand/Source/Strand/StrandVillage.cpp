#include "StrandBattle.h"
#include "Core/StrandPlanVillage.h"
#include "Core/StrandTown.h"
#include "Core/StrandPlace.h"
#include "StrandTownKit.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Camera/CameraComponent.h"
#include "HAL/IConsoleManager.h"

using namespace Strand;

namespace
{
TAutoConsoleVariable<int32> VillageDetail(TEXT("Strand.VillageDetail"),1,TEXT("1 draws townspeople with lighter models from 9 m on, leaves out those behind the camera, and lets birds and standing workers cost nothing extra. 0 is as before."));
constexpr float VillageRange[]={9.f,28.f,80.f};      // metres; see VillageLevels
}

void AStrandBattle::OpenVillage()
{
    // A bird at roof height casts no shadow that anybody sees, but its flight made shadows and bounced light be worked out again every frame.
    if(VillageDetail.GetValueOnGameThread()!=0)
        for(auto& Pose:Flock.Poses) if(auto* Bird=Pose.Get())
        {
            Bird->SetCastShadow(false);
            Bird->SetAffectDynamicIndirectLighting(false);
            Bird->SetAffectDistanceFieldLighting(false);
        }
    if(!StrandAssets::LoadRig(this,TEXT("wardens_archer.sanim"),VillageRig)) return;
    Keep.Add(VillageRig.Bones);
    auto* Cloth=Skinned(TEXT("Village"),VillageRig,false);
    auto Bind=[&](FStrandPool& Pool,const FString& File,UMaterialInstanceDynamic* Skin,bool bShadow)
    {
        auto* Mesh=StrandAssets::LoadMesh(this,{File},Skin);
        if(!Mesh) { UE_LOG(LogTemp,Error,TEXT("Missing village mesh %s"),*File); return false; }
        Keep.Add(Mesh);
        StrandAssets::Contain(Mesh,FBox(FVector(-105,-105,-12),FVector(105,105,212)));
        MakePool(Pool,Mesh,Skin,24,bShadow,7);
        return true;
    };
    // tools/faces/walkers.py makes the lighter ones
    const TCHAR* Kinds[VillageLevels]={TEXT(""),TEXT("_mid"),TEXT("_far"),TEXT("_far")};
    for(int32 L=0;L<VillageLevels;++L) for(int32 I=0;I<4;++I)
        if(!Bind(Neighbours[L][I],FString::Printf(TEXT("walker_%d%s.smesh"),I,Kinds[L]),Cloth,L<3)) return;
    // The light heads use neck and skull only. Full portraits require
    // facial joints outside this seventeen-joint palette.
    const int32 Styles[]={0,2,9,11,20,21,22,23};
    for(int32 I=0;I<8;++I)
    {
        auto* Skin=Skinned(FString::Printf(TEXT("Face%02d"),Styles[I]),VillageRig,false);
        for(int32 Q=0;Q<2;++Q)
            if(!Bind(FacesInTown[Q][I],FString::Printf(TEXT("head_%02d_mid.smesh"),Styles[I]),Skin,Q==0)) return;
    }
    const TCHAR* Trades[]={TEXT("folk_basket"),TEXT("folk_baker"),TEXT("folk_sweeper"),TEXT("folk_smith")};
    for(int32 I=0;I<4;++I)
    {
        auto* Model=StrandField::TownPiece(Trades[I]);
        if(!Model) { UE_LOG(LogTemp,Error,TEXT("Missing worker %s"),Trades[I]); continue; }
        Keep.Add(Model);
        MakePool(WorkersInTown[I],Model,nullptr,8,true,1);
    }
    VillageReady=true;
    UE_LOG(LogTemp,Display,TEXT("VILLAGE errands=%d workers=%d workshops=%d"),
        int(Plan::Errands().size()),int(std::size(Plan::Workers)),int(Plan::Porches().size()));
}

void AStrandBattle::DrawVillage(float Seconds)
{
    if(!VillageReady) return;
    auto GroundSpot=[&](float X,float Z)
    {
        float H=Plan::WalkHeight(X,Z);
        return ToUnreal(Place::X(X),H+Place::Lift,Place::Z(Z));
    };
    const auto& Walk=VillageRig.Clip(TEXT("Walk"));
    const auto& Idle=VillageRig.Clip(TEXT("Idle"));
    const auto& Run=VillageRig.Clip(TEXT("Run"));
    const bool bLighter=VillageDetail.GetValueOnGameThread()!=0;
    const FVector From=Camera->GetComponentLocation(),Forward=Camera->GetForwardVector();
    const float CosHalf=FMath::Cos(FMath::DegreesToRadians(FMath::Min(80.f,Camera->FieldOfView*.5f+12.f)));
    // Looking through a drawn bow brings people nearer without moving the eye.
    const float Zoom=FMath::Clamp(FMath::Tan(FMath::DegreesToRadians(35.f))/FMath::Tan(FMath::DegreesToRadians(Camera->FieldOfView*.5f)),1.f,3.f);
    auto Person=[&](int32 I,const FVector& Spot,const FStrandClip& Clip,float Pace,float HeadingAngle)
    {
        int32 Level=0;
        if(bLighter)
        {
            const FVector To=Spot-From;
            const float Far=float(To.Size())*.01f;
            // Close behind the camera he may still throw a shadow into the picture.
            if(Far>11.f && float(FVector::DotProduct(To,Forward))*.01f+2.8f<Far*CosHalf) return;
            while(Level<VillageLevels-1 && Far>VillageRange[Level]*Zoom) ++Level;
        }
        const float Seed=FMath::Frac(.618034f*I);
        const float Row=Clip.Row(FMath::Frac(Seconds*Pace/Clip.Seconds+Seed));
        const float Data[]={Row,Row,0,HeadingAngle,Seed,0,1};
        const int32 Style=4*(I%2)+(I/4+I/2)%4;
        if(Neighbours[Level][I%4].Add(Spot,Data)) FacesInTown[Level==VillageLevels-1][Style].Add(Spot,Data);
    };
    // Until the rally the market families have no simulation duties. At
    // the alarm each visible body belongs to a specific evacuation record.
    const bool Trading=!Story || (Story->Stage<5 && !Story->Evacuating);
    if(Trading)
    {
        int32 I=12;
        for(const auto& R:Plan::Errands())
        {
            for(int K=0;K<R.Count;++K,++I)
            {
                const float D=Seconds*R.Speed+R.Distance.back()*(K+.5f+.28f*std::sin(I*4.2f))/R.Count;
                auto P=R.Sample(D),A=R.Sample(D-.37f),B=R.Sample(D+.37f);
                Person(I,GroundSpot(P.X,P.Z),Walk,R.Speed/1.24f,FMath::Atan2(B.X-A.X,A.Z-B.Z));
            }
        }
        const float Data[]={1};
        if(!bLighter || WorkersShown!=1) for(auto& P:Plan::Workers)
            WorkersInTown[P.Kind].Add(GroundSpot(P.X,P.Z),Data,FRotator(0,P.Yaw,0).Quaternion(),FVector(P.Size));
    }
    if(Story)
    {
        const int32 Count=int32(Story->People.size());
        if(LastEvac.Num()!=Count) { LastEvac.SetNumZeroed(Count); EvacYaw.Init(0,Count); }
        for(int32 I=0;I<Count;++I)
        {
            const auto& E=Story->People[I];
            if(E.Status>=2 || E.Within || (Trading && E.Group!=0)) continue;
            const bool Moving=E.Status==1;
            const auto Delta=E.P-LastEvac[I];
            LastEvac[I]=E.P;
            if(!Moving) EvacYaw[I]=I<12?I*2.4f:-(1.57079633f*(I%4)+.73f*(I/4)+1.57079633f);
            else if(std::abs(Delta.X)+std::abs(Delta.Z)>.001f) EvacYaw[I]=FMath::Atan2(Delta.X,Delta.Z);
            Person(I,ToUnreal(E.P.X,E.P.Y,E.P.Z),Moving?Run:Idle,1,EvacYaw[I]);
        }
    }
    // The workers stand still. Sending them again every frame made their shadows be drawn again every frame.
    if(!bLighter || WorkersShown!=int32(Trading)) for(auto& P:WorkersInTown) P.Flush();
    WorkersShown=int32(Trading);
    for(auto& Level:Neighbours) for(auto& P:Level) P.Flush();
    for(auto& Kind:FacesInTown) for(auto& P:Kind) P.Flush();
}
