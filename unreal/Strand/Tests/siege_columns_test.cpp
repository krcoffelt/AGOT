// Continuous role checks at 20 Hz. Jobs are assigned at muster only.
// The pilot may steer and use interactions, never write to the world.
#include "StrandSiege.h"
#include <cstdio>
#include <cstdlib>
#include <cmath>
using namespace Strand;
int main(int argc,char** argv)
{
    Town::SelectSiege(true);
    const int Hero=argc>1?std::atoi(argv[1]):1;
    const int Duty=argc>2?std::atoi(argv[2]):3;
    if(Hero<0 || Hero>7 || Hero==3 || Duty<0 || Duty>3) return 1;
    FBattle B(948);
    FDragon A(0),R(1);
    FSiege S(B,Hero,&A,&R);
    S.Assign(EDuty(Duty));
    FFighter F(B,SiegeHero(Hero));
    const float Dt=.05f;
    Town::FWays Ways;
    int Last=0;
    bool Entered=false, Rode=false, Dismounted=false, Worked=false, Defended=false;
    for(int I=0;I<8000 && !S.Done;++I)
    {
        B.Step(Dt);
        B.Events.clear();
        FHeroInput In;
        FSiegeKey Key;
        FVec P=F.Pos,T=P;
        if(S.Stage!=Last || I%500==0)
        {
            std::printf("t %.1f phase %d x %.2f y %.2f z %.2f falls %d\n",B.Time,S.Stage,P.X,P.Y,P.Z,F.Falls);
            Last=S.Stage;
        }
        if(S.Side)
        {
            if(S.Stage==1 && Duty==2) Key.Use=true;
            if(S.Stage>=2 && S.Stage<=4 && Duty==1)
            {
                Key.Use=true; Key.Fire=I%20==0; Key.Next=I%100==0;
                Defended|=S.Engine;
            }
            if(S.Stage==5 && S.Engine) Key.Cancel=true;
            if(S.Stage>=5 && Duty!=2)
            {
                const auto D=S.Feet[B.Player].Deck;
                if(D==EDeck::Walk) T={27,19,std::abs(P.X-27)>1.4f?639.f:662.f};
                else if(D==EDeck::Stair) T={27,11,661};
                else if(P.Z<670 && std::abs(P.X)>4) T={0,11,660};
                else T=Market;
            }
            if(Duty==2 && S.Stage<9) {T={RamDoor.X+9,11,RamDoor.Z};Key.Use=S.Stage==5;}
        }
        else if(Duty==3)
        {
            if(S.Charge)
            {
                T=P.Z<652?FVec{0,11,654}:FVec{0,11,687};
                if(P.Z>642 && S.Mounted) Rode=true;
                Key.Use=S.Mounted && P.Z>658;
                Dismounted|=Rode && !S.Mounted;
            }
        }
        else if(Duty==2)
        {
            { const auto At=S.Ram(); T={At.X,11,At.Z}; }
            Key.Use=S.Stage>=2 && S.RamWork<1;
            Worked|=S.Carrying && S.RamAt>40;
            if(S.RamWork>=1) T={RamDoor.X+9,11,RamDoor.Z};
        }
        else
        {
            if(S.Stage>=2 && S.Stage<6)
            {
                T={-42,2,569};
                Key.Use=S.Stage==3;
                In.bAttack=S.Stage==3 && I%50<40;
            }
            if(S.Stage>=6)
                T=std::abs(P.X)>2?FVec{0,11,605}:FVec{0,11,687};
        }
        if(S.Stage==7) Key.Use=true;
        if(S.Stage==9)
        {
            T=P.X<-120?FVec{-280,11,RamDoor.Z}:FVec{0,1,580};
            if(std::abs(P.X)>4 && P.X>-120 && P.Z>645) T={0,11,650};
            Key.Use=std::abs(P.Z-633)<18 || (P.X<RamDoor.X+12 && S.RamWork<1);
        }
        auto V=T-P;
        if(V.X*V.X+V.Z*V.Z>.5f)
        {
            // round the houses, as a player would go
            float DX=0,DZ=0;
            Ways.Step();
            if(S.Feet[B.Player].Deck==EDeck::Ground && Town::Within(P.X,P.Z) && std::hypot(V.X,V.Z)>8 && Ways.Find(P.X,P.Z,T.X,T.Z,B.Open(),DX,DZ)==Town::FWays::EAnswer::Go) V={DX,0,DZ};
            In.LookYaw=std::atan2(V.X,V.Z)-F.LookYaw;
            In.Forward=1; In.bRun=true;
        }
        if(F.Hero.Kind==EHeroKind::Bow) In.LookPitch=.18f-F.LookPitch;
        S.Input(F,In,Key,Dt);
        F.Update(Dt,In,S.Side?A:R);
        Entered|=P.Z>642 && P.X>RamDoor.X+4;
    }
    std::printf("hero=%d job=%d entered=%d mounted entry=%d dismounted=%d ram=%d engine=%d stage=%d done=%d saved=%d rearguard=%d\n",
        Hero,Duty,int(Entered),int(Rode),int(Dismounted),int(Worked),int(Defended),S.Stage,int(S.Done),S.Saved,int(S.Rearguard));
    if(!S.Done || !Entered || !S.Charge) return 2;
    if(!S.Side && Duty==3 && !(Rode && Dismounted)) return 3;
    if(!S.Side && Duty==2 && !Worked) return 4;
    if(S.Side && Duty==1 && !Defended) return 5;
    return 0;
}
