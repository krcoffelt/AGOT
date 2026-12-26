// The armies around the siege: everybody who has no part in the story must fight, on both sides, without getting in its way.
#include "StrandSiege.h"
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
using namespace Strand;
#define CHECK(x) do {if(!(x)) {std::printf("FAIL line %d %s\n",__LINE__,#x);return 1;}} while(0)
int main(int Argc,char** Argv)
{
    Town::SelectSiege(true);
    FBattle B(Argc>1?std::atoi(Argv[1]):948); FDragon A(0),R(1); FSiege S(B,0,&A,&R);
    // Each man belongs to the company that counts him, and stands on something.
    int Roofs=0, Walk=0;
    for(int Id=0;Id<int(B.Companies.size());++Id)
    {
        const FCompany& U=B.Companies[Id];
        for(int I=U.First;I<U.First+U.Men;++I) CHECK(B.Company[I]==Id && (S.Cohort[I]>=0)==U.bTold);
    }
    for(int I=0;I<B.Count;++I)
    {
        const EDeck Deck=S.Feet[I].Deck; Roofs+=Deck==EDeck::Post; Walk+=Deck==EDeck::Walk;
        CHECK(std::isfinite(B.X[I]));
        if(Deck==EDeck::Post) CHECK(B.Y[I]>HeightAt(B.X[I],B.Z[I])+9.f && B.Y[I]<HeightAt(B.X[I],B.Z[I])+16.f);
        else CHECK(std::abs(B.Y[I]-(Deck==EDeck::Walk?Town::WalkY:HeightAt(B.X[I],B.Z[I])))<.01f);
    }
    // Two bow companies hold the walk and the tower tops. Whoever finds no room waits inside the wall.
    int Posted=0;
    for(int I=0; I<B.Count; ++I) if(S.Posted(I)) {
        ++Posted;
        CHECK((S.Feet[I].Deck==EDeck::Post || Town::OnWalk(B.X[I],B.Z[I])) && B.Arm[I]==Bow);
    }
    std::printf("%d on the towers, %d on the walk, %d of the bow companies up there\n",Roofs,Walk,Posted);
    CHECK(Roofs>=30 && Walk>=250 && Posted>=240);
    for(size_t Id=0; Id<S.Corps.size(); ++Id) if(S.Corps[Id].Kind==ECorps::OnWall) {
        const auto& U=B.Companies[Id];
        for(int I=U.First; I<U.First+U.Men; ++I) CHECK(S.Posted(I) || Town::Within(B.X[I],B.Z[I]));
    }
    constexpr int Hz=30; int Peak=0; double Sum=0; int Steps=0, Wall=0;
    for(int K=0;K<400*Hz && !S.Done;++K)
    {
        const auto T=std::chrono::steady_clock::now(); B.Step(1.f/Hz); Sum+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-T).count(); ++Steps;
        for(const auto& E:B.Events) Wall+=E.Type==EEvent::ArrowHit; B.Events.clear();
        if(K%Hz) continue;
        int Now=0; for(int I=0;I<B.Count;++I)
        {
            if(B.Out[I] || B.Dead[I]>0) continue;
            Now+=B.Target[I]>=0 && S.Cohort[I]<0; CHECK(std::isfinite(B.X[I]) && std::abs(B.X[I])<HalfW && B.Z[I]>=FieldZ0 && B.Z[I]<=FieldZ1);
            if(!S.Broken && !S.Gap && S.RamWork<1 && S.Cohort[I]<0 && !B.Side[I]) CHECK(!(Town::Within(B.X[I],B.Z[I]-3)));      // nobody walks through a shut gate
        }
        Peak=std::max(Peak,Now);
    }
    int Lost[2]={}; for(int I=0;I<B.Count;++I) Lost[B.Side[I]]+=B.Dead[I]>0;
    std::printf("%d on the roofs, %d on the walk, at most %d hand to hand, dead %d and %d, saved %d, %.2f ms a step, done %d\n",Roofs,Walk,Peak,Lost[0],Lost[1],S.Saved,Sum/Steps,int(S.Done));
    CHECK(S.Done && S.Stage==9 && Peak>3000 && Lost[0]>700 && Lost[1]>700 && S.Saved>20);
    return 0;
}
