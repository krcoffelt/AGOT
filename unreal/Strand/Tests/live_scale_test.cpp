// Exercise the roster used by Play. The longer battle tests retain their own scales.
#include "StrandHorse.h"
#include "StrandSiege.h"
#include <cmath>
#include <cstdio>
#include <set>

using namespace Strand;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL %s line %d: %s\n",__func__,__LINE__,#c); return false; } } while (0)

static bool Roster(const FBattle& B)
{
    CHECK(B.Initial[Attacker]==12000 && B.Initial[Holder]==9000);
    CHECK(B.Count==21000 && B.Player==B.Count);
    int Next=0;
    for (int Id=0;Id<int(B.Companies.size());++Id)
    {
        const auto& U=B.Companies[Id];
        CHECK(U.First==Next && U.Men>0 && U.First+U.Men<=B.Count);
        for (int I=U.First;I<U.First+U.Men;++I)
        {
            CHECK(B.Company[I]==Id && B.Side[I]==U.Side && U.Side==(I>=B.Initial[Attacker]));
            CHECK(std::isfinite(B.Y[I]) && std::abs(B.X[I])<HalfW);
            CHECK(B.Z[I]>=FieldZ0 && B.Z[I]<=FieldZ1);
        }
        Next+=U.Men;
    }
    CHECK(Next==B.Count);
    return true;
}

static bool OpenBattle(int Seed)
{
    Town::SelectSiege(false);
    FBattle B(Seed,FBattle::PlayScale);
    CHECK(Roster(B));
    int West=0,North=0,Bows=0;
    for (const auto& U:B.Companies) if (U.Side==Attacker)
    {
        if (U.X<-400) { CHECK(U.Z>600 && U.bWest); ++West; }
        else { CHECK(U.Z<500); if (U.Arm==Bow) ++Bows; else ++North; }
    }
    std::printf("Attackers: %d companies in the west, %d of foot and %d of archers in the north\n",West,North,Bows);
    CHECK(West>=10 && North>=40 && Bows>=8);
    // A repeated company cannot carry both loads. The west ford detachment
    // must never be assigned equipment for the assault on the north gate.
    std::set<int> Carriers;
    for (int K=0;K<=FStorm::Ram;++K)
    {
        const int Id=B.Storm.Bearer[K];
        CHECK(Id>=0 && Id<int(B.Companies.size()) && Carriers.insert(Id).second);
        const auto& U=B.Companies[Id];
        CHECK(U.Side==Attacker && U.Arm!=Bow && U.X>-400 && U.Z<500);
        CHECK(B.Storm.Task(Id)==K);
    }
    B.Storm.Step(B,.05f);
    std::set<int> Hands;
    for (int K=0;K<FStorm::Many;++K)
        for (int I:B.Storm.Ladders[K].Bearers)
        {
            CHECK(I>=0 && I<B.Count && B.Company[I]==B.Storm.Bearer[K]);
            CHECK(Hands.insert(I).second);
        }
    FCavalry Cavalry;
    Cavalry.Muster(60,Seed);
    int Riders[2]={};
    for (const auto& R:Cavalry.Riders)
    {
        CHECK(R.Side<2 && R.Squad>=0 && R.Squad<int(Cavalry.Squadrons.size()));
        CHECK(Cavalry.Squadrons[R.Squad].Side==R.Side);
        CHECK(std::isfinite(R.Horse.X) && std::isfinite(R.Horse.Z));
        ++Riders[R.Side];
    }
    CHECK(Riders[0]==60 && Riders[1]==60);
    return true;
}

static bool Siege(int Seed)
{
    Town::SelectSiege(true);
    FBattle B(Seed,FBattle::PlayScale);
    FDragon A(0),R(1);
    FSiege S(B,0,&A,&R);
    CHECK(Roster(B));
    // The fixed story assignments precede the free companies on each side.
    constexpr int Required[]={120,120,60,60,150,120,240,90,120,60,60};
    int Jobs[11]={};
    CHECK(S.Active.size()==1200 && S.Corps.size()==B.Companies.size());
    std::set<int> Active;
    for (int I:S.Active)
    {
        CHECK(I>=0 && I<B.Count && Active.insert(I).second);
        const int Job=S.Cohort[I];
        CHECK(Job>=0 && Job<11 && B.Side[I]==(Job>=7));
        if (Job==5) CHECK(B.Arm[I]==Bow);
        ++Jobs[Job];
    }
    for (int J=0;J<11;++J) CHECK(Jobs[J]==Required[J]);
    // StrandCavalry draws these exact soldier indices on the sixty horses.
    for (int I=300;I<360;++I) CHECK(S.Cohort[I]==3 && Active.count(I));
    int Above=0,Archers=0;
    int Wings[2][2]={},Centre=0,Camp=0,TownGuard=0,Wall=0;
    for (size_t Id=0;Id<B.Companies.size();++Id)
    {
        const auto& U=B.Companies[Id];
        const auto Kind=S.Corps[Id].Kind;
        CHECK(U.bTold==(Kind==ECorps::Told));
        for (int I=U.First;I<U.First+U.Men;++I)
        {
            CHECK(U.bTold==(S.Cohort[I]>=0) && U.bTold==(Active.count(I)!=0));
            if (Kind==ECorps::OnWall)
            {      // whoever finds no room up there waits behind the wall
                CHECK(B.Arm[I]==Bow && (S.Posted(I) || Town::Within(B.X[I],B.Z[I])));
                Above+=S.Posted(I); Archers+=1;
            }
        }
        if (Kind==ECorps::Wing && U.Arm!=Bow) ++Wings[U.Side][U.X>0];
        if (Kind==ECorps::Centre && U.Arm!=Bow) ++Centre;
        if (Kind==ECorps::Camp) ++Camp;
        if (Kind==ECorps::Town) ++TownGuard;
        if (Kind==ECorps::OnWall) ++Wall;
    }
    for (const auto& Side:Wings) CHECK(Side[0] && Side[1]);
    CHECK(Centre && Camp && TownGuard && Wall==2);
    S.Advance(2);
    S.Front(.05f);
    CHECK(S.RamCrew>=12);
    std::set<int> Hands;
    for (int K=0;K<int(S.Ladders.size());++K)
        for (int I:S.Ladders[K].Bearers)
        {
            CHECK(I>=0 && I<B.Count && S.Cohort[I]==K);
            CHECK(Hands.insert(I).second);
        }
    return true;
}

int main()
{
    for (int Seed:{42,321,948,2005})
    {
        std::printf("Testing live scale %.2f, seed %d\n",FBattle::PlayScale,Seed);
        if (!OpenBattle(Seed) || !Siege(Seed)) return 1;
    }
    std::puts("Live roster, free companies, carriers and mounted assignments passed");
}
