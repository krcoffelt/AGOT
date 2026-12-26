#pragma once
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Core/StrandTown.h"
#include "GameFramework/Actor.h"

// Two small circling groups and a pair following the water. Poses share
// their shoulder pivot. Keep both the flight and the wing cycle in seconds.
struct FStrandFlock
{
    TWeakObjectPtr<UInstancedStaticMeshComponent> Poses[6];
    float Seconds=0;
    void Open(AActor* Owner)
    {
        const TCHAR* Names[]={TEXT("blackbird_glide"),TEXT("blackbird_up"),TEXT("blackbird_down"),
                              TEXT("pigeon_glide"),TEXT("pigeon_up"),TEXT("pigeon_down")};
        for(int I=0;I<6;++I)
        {
            auto* Mesh=LoadObject<UStaticMesh>(nullptr,*FString::Printf(TEXT("/Game/Strand/Town/SM_%s.SM_%s"),Names[I],Names[I]));
            if(!Mesh) continue;
            auto* C=NewObject<UInstancedStaticMeshComponent>(Owner);
            C->SetupAttachment(Owner->GetRootComponent());
            C->SetMobility(EComponentMobility::Movable);
            C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C->SetCanEverAffectNavigation(false);
            C->SetStaticMesh(Mesh);
            C->RegisterComponent();
            for(int J=0;J<4;++J) C->AddInstance(FTransform::Identity);
            Poses[I]=C;
        }
    }
    void Fly(float Dt,bool Survey)
    {
        if(!Poses[0].IsValid()) return;
        Seconds+=FMath::Min(Dt,.08f);
        constexpr int Cycle[]={1,0,2,0};
        TArray<FTransform> Flights;
        Flights.Reserve(4);
        for(int Species=0;Species<2;++Species)
        {
            int Wing[4];
            Flights.Reset();
            for(int J=0;J<4;++J)
            {
                const bool Water=!Species && J>=2;
                FVector Centre=Water?FVector(-320,-154,13):Species?FVector(-18,-10,23):FVector(137,-560,26);
                if(!Survey) Centre+=FVector(Strand::Town::MarketX,Strand::Town::MarketZ,Strand::Town::WaterY);
                const float Radius=(Species?31.f:48.f)+2.1f*J;
                const float Rate=(Species?10.5f:11.8f)/Radius;
                const float T=Rate*Seconds+.25f*J+.032f*J*J;
                const float Phase=T*2+.84f*J;
                const float X=FMath::Cos(T),Y=FMath::Sin(T);
                const FVector P=Centre+FVector(Radius*X,Radius*.78f*Y,1.65f*FMath::Sin(Phase)+J*.71f);
                const FVector Travel(-Radius*Y,.78f*Radius*X,3.3f*FMath::Cos(Phase));
                const FQuat Bank(FVector::RightVector,-.29f-.1f*X);
                const FQuat Turn=FRotationMatrix::MakeFromYZ(Travel,FVector::UpVector).ToQuat()*Bank;
                Flights.Emplace(Turn,P*100.);
                const float Beat=Seconds*(Species?5.f:3.1f)+J*.38f;
                Wing[J]=FMath::Sin(Phase+.65f)> (Species?.74f:.29f) ? 0 : Cycle[int(Beat*4)%4];
            }
            for(int K=0;K<3;++K)
            {
                auto* C=Poses[Species*3+K].Get();
                if(!C) continue;
                for(int J=0;J<4;++J) Flights[J].SetScale3D(Wing[J]==K?FVector::OneVector:FVector::ZeroVector);
                C->BatchUpdateInstancesTransforms(0,Flights,true,true,true);
            }
        }
    }
};
