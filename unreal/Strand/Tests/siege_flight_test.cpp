// Fly the player path continuously, including a deliberate wave-off. This
// exercises core flight and breath tracing without the live Unreal rig.
#include "StrandSiege.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
using namespace Strand;
int main()
{
    Town::SelectSiege(true);
    FBattle B(948);
    FDragon D(0),R(1);
    FSiege S(B,3,&D,&R);
    constexpr float Step=.05f;
    int Leg=0, Attempts=0, Previous=0;
    bool WavedOff=false, Burned=false;
    float LastTimber=1, LastDoor=0;
    for(int I=0;I<10000 && !S.Done;++I)
    {
        B.Step(Step);
        B.Events.clear();
        if(S.Stage!=Previous)
        {
            std::printf("stage %d time %.1f  xyz %.1f %.1f %.1f\n",S.Stage,B.Time,D.Pos.X,D.Pos.Y,D.Pos.Z);
            Previous=S.Stage;
        }
        const float Lane=S.Timber>0 ? 38.f:0.f;
        const FVec Circuit[]={{Lane,50,727},{-174,79,743},{-174,60,339},{Lane,50,343},{Lane,43,505}};
        auto Way=Circuit[Leg];
        if(S.Stage==9) Way={0,65,407};
        auto Delta=Way-D.Pos;
        float Yaw=std::atan2(Delta.X,Delta.Z);
        float Pitch=std::clamp((Way.Y-D.Pos.Y)/72.f,-.35f,.4f);
        if(S.Stage!=9 && (std::hypot(Delta.X,Delta.Z)<36 || (Leg==0 && D.Pos.Z>712)))
        {
            if(Leg==0 && S.Stage==5)
            {
                if(!Attempts) WavedOff=S.Timber==1 && !S.Broken;
                ++Attempts;
            }
            Leg=(Leg+1)%5;
        }
        const FVec Target{Lane,S.Timber>0?18.45f:14.5f,632.9f};
        FVec Jet=Target-D.Mouth();
        FHeroInput In;
        In.bAttack=S.Stage==5 && Attempts>0 && Leg==0 && Jet.Length()<89 &&
            Jet.Dot(Heading(D.Yaw,D.Pitch))>15 && Jet.Z>13 && std::abs(Jet.X)<16;
        Jet.Y+=.0016f*std::min(95.f*95.f,Jet.Dot(Jet));
        D.Aim=Jet.Unit();
        S.AirInput(D,In,Step);
        const auto Old=D.Pos;
        D.Fly(B,Step,Yaw,Pitch,.30f,In.bAttack,true);
        if(!S.Sky[0].Player || (D.Pos-Old).Length()>5 || !std::isfinite(D.Pos.Y)) return 2;
        if(LastTimber!=S.Timber || LastDoor!=S.BurnDoor)
        {
            Burned|=S.Timber==0;
            LastTimber=S.Timber; LastDoor=S.BurnDoor;
            std::printf("hit %.1f %.1f %.1f  timber %.2f door %.2f at %.1f\n",D.Hit.X,D.Hit.Y,D.Hit.Z,S.Timber,S.BurnDoor,B.Time);
        }
    }
    std::printf("wave-off %d attempts %d breach %d evacuated %d done %d\n",int(WavedOff),Attempts,int(S.Broken),S.Saved,int(S.Done));
    return WavedOff && Burned && S.Broken && S.Camp && S.Done ? 0:1;
}
