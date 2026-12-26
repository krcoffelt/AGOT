#pragma once

#include "Core/StrandGround.h"
#include "Core/StrandSiege.h"
#include "StrandFlock.h"

// Additional cameras for -SiegeScenery -KitReview. Only observe live objects.
// Pick each uniform by its actual arm and allegiance, since companies mix arms.
namespace Strand::KitReview
{
inline int Pick(FSiege& S,int Kind)
{
    auto& B=S.B;
    int Picked=-1;
    float Best=-1.e6f;
    for(int I=0;I<B.Count;++I)
    {
        if(B.Out[I] || B.Dead[I]>0 || B.Climbing(I) || B.Holding(I)) continue;
        const int Corps=S.Cohort[I];
        if(Kind==6)
        {
            if(Corps!=3) continue;
        }
        else if(Corps==3 || I==4 || I==124 || I==B.Initial[0]+39 ||
            3*int(B.Side[I])+int(B.Arm[I])!=Kind || (Kind%3==0 && B.Bare(I))) continue;
        const float Yaw=B.Yaw[I]+(Kind==6?1.06f:.32f);
        const float Dx=FMath::Sin(Yaw),Dz=FMath::Cos(Yaw);
        const int Preferred[]={4,4,5,8,8,-1,3};
        float Score=Preferred[Kind]==Corps?10.f:0.f;
        // Avoid looking through the timber rails along the wall walk.
        if(Kind==3 && Corps==7) Score-=80.f;
        if(Kind==3 && Corps<0 && B.Z[I]<593) Score+=8.f;
        if(Kind==5 && B.Z[I]>575 && B.Z[I]<628) Score+=5.f;
        if(Kind==6 && I==303) Score+=6.f;
        if(Corps<0 && S.Posted(I)) Score-=15.f;
        const float Range=Kind==6?6.7f:4.5f;
        B.Near(B.X[I]+Dx*Range*.5f,B.Z[I]+Dz*Range*.5f,Range*.65f,[&](int J,float)
        {
            if(J==I) return;
            const float X=B.X[J]-B.X[I],Z=B.Z[J]-B.Z[I];
            const float Along=X*Dx+Z*Dz,Across=FMath::Abs(X*Dz-Z*Dx);
            if(Along>.12f && Along<Range && Across<(Kind==6?1.32f:.8f)) Score-=30.f;
        });
        if(Score>Best) { Picked=I; Best=Score; }
    }
    return Picked;
}

inline bool Shot(FSiege& S,FStrandFlock& Flock,int Index,bool Cut,FVec& Want,FVec& Target,float& Fov,const TCHAR*& Title)
{
    if(Index<7)
    {
        constexpr const TCHAR* Names[]={TEXT("S01"),TEXT("S02"),TEXT("S03"),TEXT("S04"),TEXT("S05"),TEXT("S06"),TEXT("D05")};
        static int I=-1;
        if(Cut)
        {
            I=Pick(S,Index);
            if(I>=0) UE_LOG(LogTemp,Display,TEXT("KIT_SUBJECT %s index=%d cohort=%d side=%d arm=%d"),Names[Index],I,S.Cohort[I],int(S.B.Side[I]),int(S.B.Arm[I]));
        }
        if(I<0 || I>=S.B.Count) return false;
        const bool Horse=Index==6;
        Title=Names[Index];
        Target={S.B.X[I],S.B.Y[I]+(Horse?1.42f:1.06f),S.B.Z[I]};
        Want=Target+Heading(S.B.Yaw[I]+(Horse?1.06f:.32f),0)*(Horse?6.1f:3.92f)+FVec{0,.24f,0};
        Fov=Horse?56.f:54.f;
    }
    else if(Index==7) { Title=TEXT("P01"); Want={-50,HeightAt(-38,489)+8.7f,495}; Target={-38,HeightAt(-38,489)+.95f,490.5f}; Fov=70; }
    else if(Index==8) { Title=TEXT("P04"); Want={.5f,13.45f,643}; Target={0,12.8f,636}; Fov=62; }
    else if(Index==9) { Title=TEXT("P06"); Want={38,17.5f,661}; Target={27,15,649.5f}; Fov=72; }
    else if(Index==10) { Title=TEXT("P13"); Want={53.6f,22.4f,637.1f}; Target={50,20.15f,635}; Fov=62; }
    else if(Index==11) { Title=TEXT("Loaded"); Want={51.85f,21.7f,635.7f}; Target={50,20.535f,634.55f}; Fov=65; }
    else if(Index==12 || Index==13)
    {
        // The three poses share a pivot, so the first one tracks even while hidden.
        auto* Pose=Flock.Poses[Index==12?0:3].Get();
        FTransform T;
        if(!Pose || !Pose->GetInstanceTransform(0,T,true)) return false;
        const auto P=T.GetLocation()*.01;
        Target={float(P.X),float(P.Z),float(P.Y)};
        const FVector Offset=T.GetRotation().RotateVector(FVector(1.34,1.21,.62));
        Want=Target+FVec{float(Offset.X),float(Offset.Z),float(Offset.Y)};
        Fov=54;
        Title=Index==12?TEXT("B01"):TEXT("B02");
    }
    else return false;
    return true;
}
}
