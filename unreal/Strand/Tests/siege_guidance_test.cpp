#include "StrandSiege.h"
#include <cstdio>
#include <cstring>
using namespace Strand;

#define CHECK(c) do { if(!(c)) { std::printf("FAIL line %d: %s\n",__LINE__,#c); return 1; } } while(0)

int main()
{
    Town::SelectSiege(true);
    for(int Hero : {0,4})
    {
        FBattle B(948,FBattle::PlayScale);
        FSiege S(B,Hero);
        FFighter F(B,SiegeHero(Hero));
        FHeroInput In{};
        auto Input=[&](bool Use){ S.Input(F,In,{Use},.05f); };
        S.Assign(EDuty::Horse);
        S.Spawn(F);
        if(S.Side) CHECK(std::strstr(S.DutyName(),"Gate yard"));
        S.Stage=6;
        Input(false);
        CHECK((S.Goal-Market).Length()<.01f);
        S.Stage=7;
        F.Pos=Refuge;
        Input(false);
        CHECK(S.Task==ETask::Warn && (S.Goal-F.Pos).Length()<.01f && !S.Dispersed);
        Input(true);
        CHECK(S.Dispersed && !S.Evacuating);
        int Shouts=S.Shouts;
        Input(true);
        CHECK(S.Mounted==!S.Side && !S.Evacuating && S.Shouts==Shouts);
        Input(false);
        CHECK(S.Task==(S.Side?ETask::Cover:ETask::Mount));
        S.Stage=9;
        Input(false);
        CHECK(S.Safe(S.Goal.X,S.Goal.Z) && S.Goal.Z<595);
        S.RamWork=1;
        F.Pos=RamDoor;
        Input(false);
        CHECK(S.Safe(S.Goal.X,S.Goal.Z) && S.Goal.X<-266);
    }
    FBattle B(948,FBattle::PlayScale);
    FDragon D(0);
    FSiege S(B,3,&D);
    FHeroInput In{};
    auto Air=[&](int Stage){ S.Stage=Stage; S.AirInput(D,In,.05f); };
    Air(5);
    CHECK(S.Goal.X==38);
    S.Timber=0;
    Air(5);
    CHECK(S.Goal.X==0 && S.Goal.Y<19 && S.Goal.Z==633);
    Air(6);
    CHECK((S.Goal-Market).Length()<.01f);
    S.Sky[1].At={21,53,271};
    Air(7);
    CHECK((S.Goal-S.Sky[1].At).Length()<.01f);
    // These flank the original 120 m cover circle. Moving the marker must not move scoring.
    D.Pos={0,60,430};
    Air(9);
    CHECK(S.Goal.Z<550 && S.CoverTime==0);
    D.Pos.Z=680;
    Air(9);
    CHECK(S.CoverTime>0);
    std::puts("Siege guidance passed for both sides and the assault rider.");
}
