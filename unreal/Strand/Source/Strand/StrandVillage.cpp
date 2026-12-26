#include "StrandBattle.h"
#include "Core/StrandPlanVillage.h"
#include "Core/StrandTown.h"
#include "Core/StrandPlace.h"
#include "StrandTownKit.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"

using namespace Strand;

void AStrandBattle::OpenVillage()
{
    if(!StrandAssets::LoadRig(this,TEXT("wardens_archer.sanim"),VillageRig)) return;
    Keep.Add(VillageRig.Bones);
    auto* Cloth=Skinned(TEXT("Village"),VillageRig,false);
    auto Bind=[&](FStrandPool& Pool,const FString& File,UMaterialInstanceDynamic* Skin)
    {
        auto* Mesh=StrandAssets::LoadMesh(this,{File},Skin);
        if(!Mesh) { UE_LOG(LogTemp,Error,TEXT("Missing village mesh %s"),*File); return false; }
        Keep.Add(Mesh);
        StrandAssets::Contain(Mesh,FBox(FVector(-105,-105,-12),FVector(105,105,212)));
        MakePool(Pool,Mesh,Skin,24,true,7);
        return true;
    };
    for(int32 I=0;I<4;++I)
        if(!Bind(Neighbours[I],FString::Printf(TEXT("walker_%d.smesh"),I),Cloth)) return;
    // The light heads use neck and skull only. Full portraits require
    // facial joints outside this seventeen-joint palette.
    const int32 Styles[]={0,2,9,11,20,21,22,23};
    for(int32 I=0;I<8;++I)
    {
        auto* Skin=Skinned(FString::Printf(TEXT("Face%02d"),Styles[I]),VillageRig,false);
        if(!Bind(FacesInTown[I],FString::Printf(TEXT("head_%02d_mid.smesh"),Styles[I]),Skin)) return;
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
    auto Person=[&](int32 I,const FVector& Spot,const FStrandClip& Clip,float Pace,float HeadingAngle)
    {
        const float Seed=FMath::Frac(.618034f*I);
        const float Row=Clip.Row(FMath::Frac(Seconds*Pace/Clip.Seconds+Seed));
        const float Data[]={Row,Row,0,HeadingAngle,Seed,0,1};
        const int32 Style=4*(I%2)+(I/4+I/2)%4;
        if(Neighbours[I%4].Add(Spot,Data)) FacesInTown[Style].Add(Spot,Data);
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
        for(auto& P:Plan::Workers)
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
    for(auto& P:WorkersInTown) P.Flush();
    for(auto& P:Neighbours) P.Flush();
    for(auto& P:FacesInTown) P.Flush();
}
