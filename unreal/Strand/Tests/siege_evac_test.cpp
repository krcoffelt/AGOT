// Play-scale circulation through the furnished market and the north barricade.
#include "StrandSiege.h"
#include <cstdio>
using namespace Strand;

// Start at the two original contact points, without a dragon pass masking a stall.
static bool Contacts()
{
    FBattle B(948,FBattle::PlayScale);
    FSiege S(B,0);
    S.Stage=5;
    S.Timber=0;
    S.Cleared=true;
    for(int I=0;I<5;++I) S.Ignite({0,14,633},0);
    S.Stage=9;
    S.Built=S.Rubble=true;
    S.People.resize(2);
    S.People[0].P={-2.32f,11,676.04f};
    S.People[1].P={-39,11,818.66f};
    S.People[1].Group=1;
    for(int I=0;I<2200 && S.Saved<2;++I)
    {
        S.Age+=.05f;
        S.PeopleStep(.05f);
    }
    std::printf("Contact points, %d of 2 safe in %.1fs\n",S.Saved,S.Age);
    return S.Saved==2;
}

static bool Evacuate(bool Clear)
{
    FBattle B(948,FBattle::PlayScale);
    FDragon A(0),R(1);
    FSiege S(B,0,&A,&R);
    B.RemovePlayer();
    for(int I=0;I<8000 && !S.Done;++I)
    {
        if(S.Stage==6) S.Built=true;
        if(Clear && S.Stage==8 && S.Age>12) S.Built=false;
        B.Step(.05f);
        B.Events.clear();
    }
    std::printf("948 %c, %d troops, %.1fs, stage %d, %d safe, %d lost\n",
        Clear?'c':'b',B.Count,B.Time,S.Stage,S.Saved,S.Lost);
    for(const auto& P:S.People) if(P.Status<2)
        std::printf("waiting group=%d x=%.2f z=%.2f\n",P.Group,P.P.X,P.P.Z);
    return S.Done && S.Stage==9 && S.Saved>0 && S.Saved+S.Lost==int(S.People.size());
}

int main()
{
    Town::SelectSiege(true);
    if(!Contacts()) return 1;
    const bool Built=Evacuate(false);
    const bool Cleared=Evacuate(true);
    return Built && Cleared ? 0:1;
}
