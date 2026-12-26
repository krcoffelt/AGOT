// The ladders of the siege: whoever carries one walks beside it with a hand on the rail, whoever climbs it has boots and hands on the wood.
#include "StrandSiege.h"
#include "StrandClimb.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <vector>
using namespace Strand;
#define CHECK(x) do {if(!(x)) {std::printf("FAIL line %d %s\n",__LINE__,#x);return 1;}} while(0)
int main(int argc,char** argv)
{
    // A walking pose from a soldier's own clips, to put the hands of the carriers on.
    CHECK(argc>1);
    std::ifstream In(std::string(argv[1])+"wardens_swordsman_combat.sanim",std::ios::binary);
    std::vector<char> Raw((std::istreambuf_iterator<char>(In)),{});
    CHECK(Raw.size()>16);
    std::uint32_t Head[4]; std::memcpy(Head,Raw.data(),16);
    const int Joints=int(Head[1]);
    CHECK(Joints>=17 && Joints<=19 && Raw.size()>=16+28*Head[2]+std::size_t(Joints)*48);
    float Walk[19*12]{}; std::memcpy(Walk,Raw.data()+16+28*Head[2],std::size_t(Joints)*48);

    Town::SelectSiege(true);
    FBattle B(948);
    FDragon Black(0),Green(1);
    FSiege S(B,0,&Black,&Green);
    int Frames=0, Held=0, Places=0, On=0, Close=0, Rungs=0, Raising=0, Lifted=0, Closest=0;
    float Worst=0;
    std::FILE* Out=argc>2?std::fopen(argv[2],"wb"):nullptr;
    const float Shots[]={40,-.02f,-.25f,-.6f,-1.f}; int Shot=0;
    for(int I=0;I<20*200 && S.Stage<6;++I)
    {
        B.Step(.05f); B.Events.clear();
        for(int J=0;J<2;++J)
        {
            const auto& L=S.Ladders[J];
            const bool Moving=L.Raise<=0 && L.Pace>0 && B.Time>20, Up=L.Raise>0 && L.Raise<1;
            Frames+=Moving; Raising+=Up;
            for(int K=0;K<2*L.Pairs();++K)
            {
                if(Moving) ++Places;
                if(Up) ++Lifted;
                const int Man=L.Bearers[K]; int File=0;
                if(Man<0) continue;
                for(int O=0;O<K;++O) CHECK(L.Bearers[O]!=Man);
                if(!S.Holding(Man,File)) continue;
                float M[19*12]; std::memcpy(M,Walk,sizeof M);
                CHECK(S.PoseBearer(Man,M,1));
                if(Moving) ++Held;
                if(!Moving && !Up) continue;
                // His near palm, in the world, against the line of the rail.
                const int Hand=K&1?-1:1;
                const float Yaw=B.Yaw[Man];
                const FVec P=FContact::Joint(M,Hand>0?7:13,FClimb::Side(FClimb::Palm,Hand));
                const FVec W=FVec{P.X*std::cos(Yaw)+P.Z*std::sin(Yaw),P.Y,-P.X*std::sin(Yaw)+P.Z*std::cos(Yaw)}+FVec{B.X[Man],B.Y[Man],B.Z[Man]};
                const FVec A=S.Foot(L)+FVec{K&1?L.Rail:-L.Rail,0,0}, D{0,std::sin(S.Tilt(L)),std::cos(S.Tilt(L))};
                const FVec Off=(W-A)-D*(W-A).Dot(D);
                (Moving?On:Closest)+=Off.Length()<.09f;
            }
        }
        for(int Man:S.Active) if(S.Climbing(Man))
        {
            const float Rung=S.Feet[Man].Rung;
            float M[19*12]; S.PoseClimber(Man,M,1);
            for(int N=0; N<17*12; ++N) CHECK(std::isfinite(M[N]) && std::abs(M[N])<4);
            const FVec Off=S.Stands(Man)-FVec{B.X[Man],B.Y[Man],B.Z[Man]};
            Worst=std::max(Worst,Off.Length());
            if(Rung>.85f || Rung<.03f) continue;
            ++Close; int Good=0;
            for(int Hand:{1,-1})
            {
                const FVec P=FContact::Joint(M,Hand>0?7:13,FClimb::Side(FClimb::Palm,Hand))+FClimb::Origin(Rung);
                const float Up=P.Y*FClimb::Rise+P.Z*FClimb::Run, Clear=P.Y*FClimb::Run-P.Z*FClimb::Rise;
                Good+=std::abs(Up/FClimb::Step-std::round(Up/FClimb::Step))*FClimb::Step<.05f && std::abs(Clear)<.08f;
            }
            Rungs+=Good>0;
        }
        const float Want=Shots[Shot];
        if(Out && Shot<5 && (Want>0?B.Time>=Want:S.Ladders[0].Raise>=-Want))
        {
            ++Shot;
            const auto& L=S.Ladders[0]; const FVec F=S.Foot(L); float H[4]={F.Y,S.Tilt(L),0,float(HeightAt(L.X,L.Z))};
            for(int K=0;K<10;++K) H[2]+=L.Bearers[K]>=0;
            std::fwrite(H,4,4,Out);
            for(int Man:L.Bearers) if(Man>=0)
            {
                float M[19*12]; std::memcpy(M,Walk,sizeof M); S.PoseBearer(Man,M,1);
                float P[5]={B.X[Man]-L.X,B.Y[Man],B.Z[Man]-L.Z,B.Yaw[Man],float(Man)};
                std::fwrite(P,4,5,Out); std::fwrite(M,4,17*12,Out);
            }
        }
    }
    if(Out) std::fclose(Out);
    std::printf("carrying: %.0f%% of places filled, %.0f%% of those with the hand on the rail; raising: %.0f%%; climbers %d, a hand on a rung %.1f%%; furthest from his place %.2f m\n",
        100.*Held/std::max(1,Places),100.*On/std::max(1,Held),100.*Closest/std::max(1,Lifted),Close,100.*Rungs/std::max(1,Close),Worst);
    CHECK(Frames>50 && Raising>10 && Close>200);
    CHECK(Held>.9f*Places && On>.95f*Held && Closest>.7f*Lifted);
    CHECK(Rungs>.99f*Close && Worst<.1f);
    return 0;
}
