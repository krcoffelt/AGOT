#include "StrandGround.h"
#include "StrandSiege.h"
#include <cstdio>
#include <set>
#include <utility>
using namespace Strand;
#define CHECK(x) do { if (!(x)) { std::printf("FAIL line %d: %s\n",__LINE__,#x);return 1; } } while(0)

int main()
{
    Town::SelectSiege(true);
    int counts[int(Ground::ECamp::Count)]={}, houses=0, cones=0;
    for (const auto& P:Town::Pieces()) if (P.Kind<=Town::Home5)
    {
        ++houses;
        if (!P.Look && (P.Kind==Town::Home1 || P.Kind==Town::Home5)) ++cones;
        CHECK(std::abs(P.Y-HeightAt(P.X,P.Z))<.05f);
    }
    for (const auto& T:Ground::Camp())
    {
        ++counts[int(T.Kind)];
        CHECK(Ground::Lane(T.X,T.Z)>T.Radius+2.49f);
        CHECK(HeightAt(T.X,T.Z)>TideLow+1.f);
        CHECK(T.X<26 || T.X>61 || T.Z>=415);
        for (const auto& U:Ground::Camp()) if (&T!=&U)
            CHECK(std::hypot(U.X-T.X,U.Z-T.Z)>T.Radius+U.Radius+1.2f);
    }
    std::printf("%d houses (%d cone roofs), %d pavilions, %d wedge tents, %d bell tents, %d wagons, %d fires, %d stores\n",
        houses,cones,counts[0],counts[1],counts[2],counts[3],counts[4],counts[5]);
    CHECK(houses>=80 && cones>=12);
    for (int N:counts) CHECK(N>0);
    for (int Z=325;Z<=798;++Z)
    {
        const float X=Ground::ChannelX(float(Z));
        CHECK(EarthAt(X,float(Z))<TideLow-.35f);
        for(int S:{-1,1}) CHECK(EarthAt(X+40*S,float(Z))>TideLow);
        CHECK(HeightAt(179.f,float(Z))>TideLow+1.f);
        CHECK(HeightAt(0,float(Z))>TideLow+1.f);
    }
    for (int X=-1200;X<=-364;X+=2)
        CHECK(EarthAt(float(X),Ground::DownstreamZ(float(X)))<TideLow-.35f);
    for (int I=0;I<=90;++I)
    {
        const float A=I*.017453293f;
        CHECK(EarthAt(-364.f+60.f*std::cos(A),340.f-60.f*std::sin(A))<TideLow-.35f);
    }
    // Sweep the civilian route from the square around the far corner.
    for (int K=0;K<=600;++K)
    {
        float X=2.f+.25f*K, Z=659.f;
        CHECK(!Town::Push(X,Z,.6f,0));
        X=152.f; Z=659.f+76.f*K/600.f;
        CHECK(!Town::Push(X,Z,.6f,0));
    }
    FBattle B(948);
    FDragon A(0),R(1);
    FSiege Siege(B,0,&A,&R);
    std::set<std::pair<int,int>> slots;
    for(int I=B.Initial[0]+330;I<B.Count;++I)
    {
        const float X=B.X[I], Z=B.Z[I];
        CHECK(slots.emplace(int(std::round(X*100)),int(std::round(Z*100))).second);
        CHECK(HeightAt(X,Z)<13.4f || Town::InBailey(X,Z));      // at the foot of the castle mound at most
    }
    std::printf("%zu distinct rear posts, clear approaches and continuous channel\n",slots.size());
    return 0;
}
