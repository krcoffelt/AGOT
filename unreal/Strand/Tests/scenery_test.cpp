// The country round the town: the camp, the trees, the ram's road and the trodden ground.
#include "StrandGround.h"
#include "StrandPlanGround.h"
#include "StrandSiege.h"
#include "StrandTown.h"
#include <cstdio>
#include <memory>
using namespace Strand;
#define CHECK(x) do { if (!(x)) { std::printf("FAIL line %d: %s\n",__LINE__,#x);return 1; } } while(0)

int main(int ArgC,char**)
{
    Town::SelectSiege(ArgC<2);      // any argument checks the open battle
    int Counts[int(Ground::ECamp::Count)]={};
    for (const auto& T:Ground::Camp())
    {
        ++Counts[int(T.Kind)];
        CHECK(Ground::Lane(T.X,T.Z)>T.Radius+2.49f);
        CHECK(HeightAt(T.X,T.Z)>TideLow+1.f);
        CHECK(T.Z<290.f);      // the armies draw up before it
        for (const auto& U:Ground::Camp()) if (&T!=&U)
            CHECK(std::hypot(U.X-T.X,U.Z-T.Z)>T.Radius+U.Radius+1.2f);
        float X=T.X+.1f,Z=T.Z;
        CHECK(Ground::Clear(X,Z,.35f) && std::hypot(X-T.X,Z-T.Z)>=T.Radius+.35f);
    }
    std::printf("%d pavilions, %d wedge tents, %d bell tents, %d wagons, %d fires, %d stores\n",Counts[0],Counts[1],Counts[2],Counts[3],Counts[4],Counts[5]);
    for (int N:Counts) CHECK(N>0);

    CHECK(Ground::Landmarks().size()>4000);
    for (const auto& T:Ground::Landmarks())
    {
        CHECK(HeightAt(T.X,T.Z)>TideLow && Ground::Lane(T.X,T.Z)>T.Radius+2.f && !Town::Within(T.X,T.Z));
        CHECK(std::fabs(T.X)>140.f || T.Z<290.f || T.Z>620.f);      // the field between the camp and the town stays open
    }

    // The ram's road, a metre at a time: dry, gentle, open for the ram's whole width, outside the wall until it stands before the side gate.
    float Steep=0,Turn=0,Was=Ground::AlongRamRoad(0).Yaw;
    const float Long=Ground::RamLength(); const Town::FPortal& Gate=Town::Portal[Town::SideGate];
    for (float M=0;M<=Long;M+=1.f)
    {
        const auto R=Ground::AlongRamRoad(M);
        Steep=std::max(Steep,std::fabs(R.Grade)); Turn=std::max(Turn,std::fabs(std::remainder(R.Yaw-Was,6.2831853f))); Was=R.Yaw;
        CHECK(HeightAt(R.X,R.Z)>TideLow+2.f && Ground::Lane(R.X,R.Z)<.6f);
        if (M<Long-24.f) CHECK(!Town::Within(R.X,R.Z) && Plan::WallGap(Place::PlanX(R.X),Place::PlanZ(R.Z))<-15.f);
        float X=R.X,Z=R.Z; CHECK(!Ground::Clear(X,Z,2.2f)); if (M<Long-6.f) CHECK(!Town::Push(X,Z,2.f,0));
    }
    const auto End=Ground::RamRoad().back();
    std::printf("the ram's road: %.0f m, steepest %.1f%%, at most %.1f degrees a metre, ends %.1f m from the side gate\n",Long,100*Steep,57.3f*Turn,std::hypot(End.X-Gate.X,End.Z-Gate.Z));
    CHECK(Long>380.f && Long<410.f && Steep<.13f && Turn<.2f && std::hypot(End.X-Gate.X,End.Z-Gate.Z)<3.f);
    CHECK(std::fabs(std::remainder(Ground::AlongRamRoad(Long-5.f).Yaw*57.29578f-Gate.Yaw,360.f))<8.f);

    // Worn where men walk, and turf where nobody does.
    for (float Z=400;Z<625;Z+=5) { const float Bend=(6.f*std::sin(.023f*Z+1.f)+2.f*std::sin(.057f*Z)); if (Z>560) CHECK(Ground::Trodden(38.f,Z)>.5f && Ground::Trodden(-38.f,Z)>.5f); else CHECK(Ground::LadderWay(-38.f-Bend,Z)<8.f); }
    CHECK(Ground::Trodden(End.X,End.Z)>.8f && Ground::Trodden(0,600)>.3f && Ground::Trodden(700,1100)<.05f && Ground::Trodden(-700,900)<.05f);
    CHECK(Ground::Paved(-20.f,825.f) && !Ground::Paved(0.f,500.f));

    FBattle B(948); int Inside=0;
    FDragon Black(0),Green(1); std::unique_ptr<FSiege> Siege;
    if (Town::IsSiege()) Siege=std::make_unique<FSiege>(B,0,&Black,&Green);      // draws the men up for the storm
    for (int I=0;I<B.Count;++I) { float X=B.X[I],Z=B.Z[I]; Inside+=Ground::Clear(X,Z,.2f); }
    std::printf("%d of %d men drawn up in a tent or a tree\n",Inside,B.Count);
    CHECK(Inside==0);
    return 0;
}
