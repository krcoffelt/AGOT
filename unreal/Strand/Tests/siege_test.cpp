#include "StrandSiege.h"
#include <cstdio>
#include <cstdlib>
using namespace Strand;
#define CHECK(x) do {if(!(x)) {std::printf("FAIL line %d %s\n",__LINE__,#x);return 1;}} while(0)
int main(int argc,char** argv)
{
    Town::SelectSiege(true);
    int Seed=argc>1?std::atoi(argv[1]):948;
    FBattle B(Seed);
    FDragon A(0),R(1);
    FSiege S(B,0,&A,&R);
    CHECK(B.Count==21000);
    float V=0,W=5,X=0,Y=11,Z=626,K;
    CHECK(S.Block({0,12,622},{0,12,641},K));
    for(int i=0;i<60;++i){W=5;S.Move(B.Player,X,Y,Z,V,W,.05f);}
    CHECK(Z<633);
    X=-38; Z=628; B.PlacePlayer(X,Z,0);
    S.Ladders[0].Z=628; S.Ladders[0].Raise=1;
    CHECK(S.Climb(B.Player,0));
    for(int i=0;i<100;++i) S.Move(B.Player,X,Y,Z,V,W,.05f);
    CHECK(Y==19 && Z>=633);
    X=-27;Z=640;
    for(int i=0;i<80;++i){W=5;S.Move(B.Player,X,Y,Z,V,W,.05f);}
    CHECK(std::fabs(Y-11)<.2f && Z>=658);
    for(int i=0;i<80;++i){W=-5;S.Move(B.Player,X,Y,Z,V,W,.05f);}
    CHECK(Y==19 && Z<=641);
    CHECK(S.Block({0,13,639},{0,21,639},K));
    S.Ladders[0]={}; S.Ladders[0].X=-38; B.RemovePlayer();S.Feet[B.Player]={};
    if(argc>2 && argv[2][0]=='a')
    {
        S.Trench[1].Safe=true; S.ForceMiss=1; S.Dispersed=true; S.Evacuating=true;
    }
    const int Hz=argc>3 ? std::max(20,std::atoi(argv[3])) : 20;
    float LastZ[1200]={}; int MaxHorse=0, Stalled=0, Deadlock=0, Jam=0;
    int Progress[10]={}, Crossings=0;
    for(int i=0;i<400*Hz && !S.Done;++i)
    {
        int Before=S.Stage;
        if(argc>2 && (argv[2][0]=='b' || argv[2][0]=='c') && S.Stage==6) S.Built=true;
        if(argc>2 && argv[2][0]=='c' && S.Stage==8 && S.Age>12) S.Built=false;
        if(argc>2 && argv[2][0]=='d') S.Watch=1;
        if(argc>2 && argv[2][0]=='k' && i==16*Hz) B.Fling(S.Ram().X,S.Ram().Z,35,1,15,1,false);
        if(argc>2 && argv[2][0]=='k' && S.Stage==4 && !S.Drops && S.Ladders[0].Climbers>0) S.Drop(0);
        if(argc>2 && argv[2][0]=='g') S.Trench[1].Safe=true;
        if(argc>2 && argv[2][0]=='f' && S.Stage==4 && !S.Drops && S.Ladders[0].Climbers>0 && S.Ladders[1].Climbers>0)
        { S.Drop(0); S.Drop(1); }
        B.Step(1.f/Hz);B.Events.clear();
        if(i%Hz==0)
        {
            int Waiting=0, Count=0, Now=0;
            for(int j=0;j<1200;++j)
            {
                if(B.Out[j] || B.Dead[j]>0) continue;
                if(j>=300 && j<360 && B.Z[j]>641) ++Count;
                if(B.Z[j]>632 && S.Stage<6 && std::abs(B.X[j])<3 && S.Feet[j].Deck==EDeck::Ground && j<870 && !S.Broken) ++Crossings;
                if(S.Stage==6 && S.Age>15 && j>=300 && j<360 && B.Z[j]<641)
                {
                    ++Now;
                    if(std::abs(B.Z[j]-LastZ[j])<.15f) ++Waiting;
                }
                LastZ[j]=B.Z[j];
            }
            MaxHorse=std::max(MaxHorse,Count);
            Stalled=std::max(Stalled,Waiting);
            if(Now && Now==Waiting) ++Jam; else Jam=0;
            Deadlock=std::max(Deadlock,Jam);
            ++Progress[S.Stage];
        }
        if(i%(15*Hz)==0 || Before!=S.Stage || S.Done)
        {
            std::printf("%.1f stage %d crew %d / %d z %.1f/%.1f crest %d/%d beam %.2f ram %.2f wood %.2f doors %.2f flag %.2f saved %d lost %d companies %d\n",B.Time,S.Stage,S.Ladders[0].Crew,S.Ladders[1].Crew,S.Ladders[0].Z,S.Ladders[1].Z,S.Ladders[0].Over,S.Ladders[1].Over,S.Lift,S.RamWork,S.Timber,S.BurnDoor,S.Flag,S.Saved,S.Lost,S.Recovered);
            std::fflush(stdout);
        }
    }
    std::printf("Hz=%d horses past arch=%d max stationary horse=%d longest no progress=%d s premature centre=%d drops=%d replacements=%d\n",Hz,MaxHorse,Stalled,Deadlock,Crossings,S.Drops,S.Reinforcements);
    CHECK(MaxHorse>0 && !Crossings);
    if(argc>2 && argv[2][0]=='f') CHECK(S.Drops>=2);
    std::printf("wolves=%d escorts=%d saved IDs",S.ReturnedWolves,S.Escorts);
    for(int i=0;i<72;++i) if(S.Rescued[i]) std::printf(" %d",i);
    std::printf("\n");
    for(auto& P:S.People) if(P.Status<2) std::printf("waiting group=%d leg=%d x=%.2f z=%.2f\n",P.Group,P.Leg,P.P.X,P.P.Z);
    if(argc>2 && argv[2][0]=='k') CHECK(S.Reinforcements>0 && S.Drops && S.RamWork>=1);
    CHECK(S.Done && S.Stage==9 && S.Broken && S.Charge && S.Camp && S.Relief && S.Saved>0);
    CHECK(S.Exits>=1 && S.Saved+S.Lost<=72);
    X=0;Z=642;Y=11;
    for(int i=0;i<70;++i){W=-5;S.Move(B.Player,X,Y,Z,V,W,.05f);}
    CHECK(Z<630);
    return 0;
}
