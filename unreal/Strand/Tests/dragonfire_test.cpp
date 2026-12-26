// Build with the core sources. Test the same sight and impact routines as the rider.
#include "StrandDragonfire.h"
#include <cstdio>
#include <memory>
using namespace Strand;
#define CHECK(c) do { if(!(c)){ std::printf("FAIL %d %s\n",__LINE__,#c); return 1; } } while(0)

int main()
{
    for(bool Siege : {false,true})
    {
        Town::SelectSiege(Siege);
        FBattle B(948);
        FDragon A(0), D(1);
        std::unique_ptr<FSiege> S;
        if(Siege) S=std::make_unique<FSiege>(B,3,&A,&D);
        const FVec Mouth{38,25,580}, Aim{38,17,633};
        FVec Hit;
        CHECK(Dragonfire::Trace(B,Mouth,Dragonfire::Direction(Mouth,Aim),95,Dragonfire::Sag,Hit));
        CHECK(Hit.Z>630 && Hit.Z<633 && Hit.Y>16);
        const FVec Floor{38,HeightAt(38,480),480}, From{38,43,412};
        CHECK(Dragonfire::Trace(B,From,Dragonfire::Direction(From,Floor),95,Dragonfire::Sag,Hit));
        CHECK((Hit-Floor).Length()<.05f);
        CHECK(!Dragonfire::Trace(B,From,{0,1,0},95,Dragonfire::Sag,Hit));
        for(int Hz:{30,60,144})
        {
            A.Reset(); A.Pos=Mouth; A.bPosed=true; A.Jaws={};
            A.Aim=Dragonfire::Direction(Mouth,Aim);
            A.Breathe(B,1.f/Hz,true,true);
            CHECK(A.bBreathing && A.bScorching && A.Hit.Z<633);
            D.Pos={38,16,643}; const float Hp=D.Health;
            CHECK(!A.Scald(D,1.f/Hz) && D.Health==Hp);
            for(int I=1;I<Hz;++I) A.Breathe(B,1.f/Hz,true,true);
            CHECK(A.Fuel>.78f && A.Fuel<.8f);
            A.Breathe(B,1.f/Hz,false,true);
            CHECK(!A.bScorching && !A.bBreathing);
        }
        if(!Siege) {
            // Two enemies the same distance from the blast, on opposite sides of the wall.
            int I=B.Initial[0], J=I+1;
            for(int K=0;K<B.Count;++K) B.Out[K]=1;
            for(int K:{I,J}) {
                B.Out[K]=0; B.X[K]=38; B.Z[K]=K==I?628.f:635.f;
                B.Y[K]=HeightAt(B.X[K],B.Z[K]); B.Health[K]=1;
            }
            B.Step(.001f);
            B.Burn(38,631.3f,5,.4f,0,true,12.f);
            CHECK(B.Health[I]<1 && B.Health[J]==1);
        }
    }
    std::puts("Both modes: accurate ground and wall impacts, cover, fuel and release passed.");
}
