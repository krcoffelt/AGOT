#include "StrandGround.h"
#include "StrandPlanCamp.h"
#include "StrandPlanPlots.h"
#include <cstring>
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
    // Test the plan the renderer consumes. Ground::Camp is a runtime list of
    // fire emitters, populated by Unreal only after building the field.
    for(const auto& T:Plan::CampSpots())
    {
        auto Is=[&](const char* Name){return std::strcmp(Name,T.Mesh)==0;};
        int Kind=Is("striped_pavilion") || Is("tent_a") ? 0 : Is("tent_b") || Is("ridge_canvas") ? 1 :
            Is("tent_c") ? 2 : Is("wagon") ? 3 : Is("campfire") ? 4 : Is("logs") || Is("heap_a") || Is("heap_b") ? 5 : -1;
        if(Kind>=0) ++counts[Kind];
        CHECK(Plan::Road(T.X,T.Z)>T.Radius+2.49f);
        CHECK(HeightAt(T.X+Town::MarketX,Town::North(T.Z))>Town::WaterY+1.f);
        CHECK(Plan::CampBlocks(T.X,T.Z));
        if(T.Radius>.3f) CHECK(Plan::CampWear(T.X,T.Z)>.99f);
        CHECK(Plan::CampWear(T.X,0)==0);
        for(const auto& U:Plan::CampSpots()) if(&T!=&U)
            CHECK(std::hypot(U.X-T.X,U.Z-T.Z)>T.Radius+U.Radius+1.2f);
    }
    std::printf("%d houses (%d cone roofs), %d pavilions, %d wedge tents, %d bell tents, %d wagons, %d fires, %d stores\n",
        houses,cones,counts[0],counts[1],counts[2],counts[3],counts[4],counts[5]);
    CHECK(houses>=80 && cones>=12);
    for (int N:counts) CHECK(N>0);
    for(int North=-230;North<=790;++North)
    {
        const float X=Plan::RiverX(float(North)),Z=Town::North(float(North));
        CHECK(EarthAt(X+Town::MarketX,Z)<Town::WaterY-.35f);
        const float Width=Plan::RiverWidth(float(North));
        for(int S:{-1,1}) CHECK(EarthAt(X+Town::MarketX+S*(Width+30),Z)>Town::WaterY);
    }
    CHECK(std::abs(EarthAt(-580,850)-Town::WaterY+.44f)<.05f);
    CHECK(std::abs(EarthAt(-225,305)-Town::WaterY+.44f)<.05f);
    CHECK(EarthAt(-346,635)<Town::WaterY-2.5f);
    // The two evacuation routes now leave through the north gate and west postern.
    for(int Road:{0,3})
    {
        const auto& Path=Plan::Roads()[Road];
        for(size_t J=1;J<Path.size();++J)
        {
            const auto A=Path[J-1],B=Path[J];
            const int N=int(std::hypot(B.X-A.X,B.Z-A.Z)*4)+1;
            for(int I=0;I<=N;++I)
            {
                const float T=float(I)/N;
                float X=A.X+T*(B.X-A.X)+Town::MarketX, Z=Town::North(A.Z+T*(B.Z-A.Z));
                if(Town::Push(X,Z,.6f,7)) {std::printf("Blocked %d at %f %f\n",Road,X,Z);return 1;}
            }
        }
    }
    FBattle B(948,FBattle::PlayScale);
    FDragon A(0),R(1);
    FSiege Siege(B,0,&A,&R);
    std::set<std::pair<int,int>> slots;
    for(int I=B.Initial[0]+330;I<B.Count;++I)
    {
        const float X=B.X[I], Z=B.Z[I];
        CHECK(slots.emplace(int(std::round(X*100)),int(std::round(Z*100))).second);
        float U=X,V=Z;
        // The hill rises through the eastern district. Check the floor the
        // soldier actually stands on, including the two wall companies.
        if(Siege.Posted(I)) CHECK(std::abs(B.Y[I]-Town::WalkY)<.05f);
        else
        {
            CHECK(!Town::Push(U,V,.32f,0));
            CHECK(std::abs(B.Y[I]-HeightAt(X,Z))<.05f);
            CHECK(!Town::InBailey(X,Z));
        }
    }
    std::printf("%zu distinct rear posts, clear approaches and continuous channel\n",slots.size());
    return 0;
}
