#include "StrandSiege.h"
#include <cstdio>
#include <cmath>
using namespace Strand;
#define CHECK(c) do{if(!(c)){std::printf("FAIL line %d %s\n",__LINE__,#c);return 1;}}while(0)
int main()
{
    Town::SelectSiege(true);
    for(int I=0;I<8;++I)
    {
        FBattle B(948);
        FDragon A(0), R(1);
        FSiege S(B,I,&A,&R);
        FHeroInput In;
        if(I==3)
        {
            CHECK(S.Sky[0].Player && !S.Sky[1].Player && !S.Sky[2].Flying);
            In.bAttack=true; S.AirInput(A,In,.05f); CHECK(!In.bAttack);
            S.Stage=5; S.Cleared=true;
            S.Ignite({0,14,633},0); CHECK(!S.BurnDoor);
            for(int J=0;J<5;++J) S.Ignite({38,19,633},0);
            CHECK(S.Timber==0 && !S.Broken);
            for(int J=0;J<5;++J) S.Ignite({0,14,633},0);
            CHECK(S.Broken && (B.Open()&1));
            S.Stage=8; S.Sky[1].At=A.Pos+FVec{0,0,30};
            A.Aim={0,0,1}; In.bAttack=true;
            S.AirInput(A,In,.05f); CHECK(S.Passed && S.Sky[0].Player);
            std::puts("assault rider fire locks, two targets and interception passed");
            continue;
        }
        FFighter F(B,SiegeHero(I));
        CHECK(F.Hero.Side==I/4 && F.Hero.Kind!=EHeroKind::Rider);
        auto Use=[&](bool Press=true, bool Stop=false, bool Next=false, bool Alt=false, bool Shoot=false){
            S.Input(F,In,{Press,Stop,Next,Alt,Shoot},.05f);};
        auto Place=[&](float X,float Y,float Z,EDeck Deck=EDeck::Ground){
            F.Pos={X,Y,Z}; B.PlacePlayer(X,Z,I/4); B.Y[B.Player]=Y;S.Feet[B.Player].Deck=Deck;};
        Use(false,false,true); CHECK(S.Duty==(I%4==2?EDuty::Ram:EDuty::Arrows));
        if(I<3)
        {
            while(S.Duty!=EDuty::Horse) Use(false,false,true);
            CHECK(S.Mounted); Use(); CHECK(!S.Mounted); Use(false); Use(); CHECK(S.Mounted);
            Use(false,false,true); CHECK(!S.Mounted && S.Duty==EDuty::Wolves);
            S.Stage=4; Place(0,19,639,EDeck::Walk);
            for(int J=0;J<24;++J) Use();
            CHECK(S.Lift>0 && S.Lift<1);
            B.OnPlayerHit(.1f,0,1); Use(); CHECK(S.Lift==0);
            F.SinceHit=3;
            for(int J=0;J<70;++J) Use();
            S.Front(.05f);
            CHECK(S.Gap && (B.Open()&2) && !(B.Open()&1));
            Place(-38,11,628); S.Ladders[0].Z=628; S.Ladders[0].Raise=1;
            Use();CHECK(S.Climbing(B.Player));Use(false,true);CHECK(S.Feet[B.Player].Descend);
            S.Drop(0);Use(false);CHECK(!S.Climbing(B.Player) && S.Ladders[0].Raise==0);
            S.Stage=6; Place(Barrier.X,11,Barrier.Z+3);
            for(int J=0;J<41;++J) Use();
            CHECK(S.Built);Use(false);
            for(int J=0;J<35;++J) Use();
            CHECK(!S.Built && S.ClearedStreet);
        }
        else
        {
            S.Stage=2; Place(50,19,635,EDeck::Walk);
            Use();CHECK(S.Engine);
            Use(false,false,true,false,true);CHECK(S.Bolts==13 && S.EngineTarget==1);
            Use(false,true);CHECK(!S.Engine);
            Place(30,19,635,EDeck::Walk);B.Time=2;
            Use(true,false,false,true);CHECK(S.Oil==2);
            B.Time=4;Use();CHECK(S.Stones==7);
            S.Stage=6;Place(Refuge.X,Refuge.Y,Refuge.Z);Use();CHECK(S.Evacuating);
        }
        Place(0,19,639,EDeck::Walk);
        B.X[0]=0;B.Z[0]=639;B.Y[0]=11;CHECK(!S.CanHit(B.Player,0));
        S.Trench[1].Safe=true;
        B.OnPlayerHit(1000,0,1);CHECK(F.IsDown());
        for(int J=0;J<110;++J) F.Update(.05f,{},R);
        CHECK(!F.IsDown() && F.Falls==1 && F.Pos.Z>640 && S.Trench[1].Safe && S.Stage==6);
        S.Stage=9;S.Age=171;S.InControl=true; S.Step(.05f);CHECK(!S.Done);
        Place(RamDoor.X+2,RamDoor.Y,RamDoor.Z);
        for(int J=0;J<145;++J) Use();
        CHECK((B.Open()>>Town::SideGate&1) && S.RamWork>=1);
        Place(1,11,642);for(int J=0;J<250;++J) Use();
        S.Step(.05f);CHECK(S.Done && S.Rearguard);
        std::printf("role %d %s OK\n",I,F.Hero.Role);
    }
    return 0;
}
