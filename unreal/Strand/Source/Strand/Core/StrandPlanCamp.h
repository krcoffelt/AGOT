#pragma once
#include "StrandPlanGround.h"
#include <cmath>
#include <vector>

namespace Strand::Plan
{
struct FCampSpot
{
    const char* Mesh;
    float X,Z,Yaw,Radius,Scale;
};
// North of the field. Keep the service road, two fence lines and the sutler's
// work area open. Survey and battle both draw these same measured footprints.
inline const std::vector<FCampSpot>& CampSpots()
{
    static const auto Sites=[]{
        std::vector<FCampSpot> Result;
        auto Place=[&](const char* Mesh,float X,float Z,float Yaw,float Radius,float Scale=1.f){
            if(Road(X,Z)<Radius+2.5f || std::hypot(X-130,Z-560)<Radius+3.f) return false;
            if((X>149-Radius && X<173+Radius && std::abs(Z-573.5f)<Radius+2) ||
               (X>130-Radius && X<153+Radius && std::abs(Z-552.5f)<Radius+2)) return false;
            for(const auto& P:Result)
                if(std::hypot(X-P.X,Z-P.Z)<Radius+P.Radius+1.21f) return false;
            Result.push_back({Mesh,X,Z,Yaw,Radius,Scale});
            return true;
        };
        // Wagon train, command and a fire circle take priority over canvas.
        for(int K=0;K<5;++K) Place("wagon",208+K*7.4f,543+K%2*2,164-K*5,3);
        Place("wagon",137,542,167,3);
        Place("cart",131,578,-54,1.9f);
        Place("campfire",120,561,12,1.5f,.86f);
        Place("logs",116,558,87,1.5f);
        unsigned Seed=1729;
        auto Drift=[&](){Seed=Seed*1664525u+1013904223u;return float(Seed>>8)*(2.f/16777216.f)-1.f;};
        for(int Pass=0;Pass<2;++Pass)
        for(int J=-4;J<=4;++J) for(int K=-7;K<=7;++K)
        {
            const bool Command=(K==1 && J==3) || (K==-2 && J==-2) || (K==4 && J==-3);
            if(Command!=(Pass==0) || (J==0 && K<2)) continue;
            const float X=130+K*9.6f+Drift()*1.6f;
            const float Z=560+J*11.3f+Drift()*1.4f;
            const float Yaw=(J>0?0.f:180.f)+Drift()*18.f;
            if(Command)
            {
                if(!Place(K==1?"tent_a":"striped_pavilion",X,Z,Yaw,4)) continue;
                Place("flag_black",X+5.55f,Z,Yaw,.24f);
                Place("heap_b",X-7,Z+3,76,2.1f,.78f);
                continue;
            }
            const bool Ridge=(K+J+12)%3==0;
            const bool Bell=!Ridge && J%3==0;
            if(!Place(Ridge?"ridge_canvas":Bell?"tent_c":"tent_b",X,Z,Yaw,Bell?2.25f:3.7f)) continue;
            if((J+4)%2==1 && K%2==0) Place("campfire",X+2,Z+(J>0?-6.f:6.f),Yaw,1.35f,.78f);
            if((J+6)%3==2 && K%2==0) Place("logs",X-6.6f,Z,86,1.5f);
            if((K+9)%3==1) Place("heap_a",X+6.7f,Z,31,1.65f,.75f);
        }
        // Water and supplies sit on the inside of the service track. Small
        // companies share a fire, with their bedrolls upwind and carts behind.
        // The lane stays open for the army and remains the main sightline.
        for(auto Side:{-1,1})
        {
            for(int K=0;K<9;++K)
            {
                const float X=76+K*15.f;
                const float Track=K<4?564.f-(X-81)*.149f:K<7?557.f+(X-128)*.2f:566.f-(X-173)*.19f;
                const float Z=Track+Side*(8.f+Drift()*1.1f);
                if(K%3==1) Place("tent_c",X,Z,Side>0?12.f:167.f,2.25f);
                if(K%3==2) Place("cart",X,Z,Side*72.f,2.32f,.93f);
                Place(K%2?"wash_trough":"fire_buckets",X+4,Z-Side*2,Side>0?7.f:186.f,1.39f,.92f);
                Place("heap_b",X-5,Z+Side,Drift()*47,2.29f,.66f);
            }
        }
        const auto Main=Result;
        for(const auto& P:Main)
        {
            if(P.Radius<1.3f || P.X>198) continue;
            if(P.Radius>=3.7f)
            {
                const float Side=P.Z>560?-1.f:1.f;
                Place("tent_c",P.X+5.2f,P.Z+Side*5.4f,P.Yaw+Drift()*32,2.21f,.94f);
                if(P.Radius>=4)
                {
                    Place("campfire",P.X-1.2f,P.Z+Side*6.9f,21,1.55f,.79f);
                    Place("cart",P.X+6.4f,P.Z+Side*4.5f,46,2.3f,.9f);
                }
            }
            if(P.Radius>=1.3f && P.Radius<=1.55f)
            {
                const float Facing=Drift()*3.14f;
                const float DX=std::cos(Facing),DZ=std::sin(Facing);
                Place("logs",P.X+4.26f*DX,P.Z+4.26f*DZ,90-Facing*57.296f,1.32f,.85f);
                Place("heap_a",P.X-4.89f*DZ,P.Z+4.89f*DX,Drift()*90,2.1f,.66f);
            }
        }
        return Result;
    }();
    return Sites;
}
// Tread between paired tent rows, with a wider apron by the sutler and
// individual bare patches under canvas, around fires and at the wagon line.
inline float CampWear(float X,float Z)
{
    if(Z<496 || Z>626 || X<51 || X>252) return 0;
    using Landform::Ease;
    const float Axis=Z+.91f*std::sin(X*.23f)+.57f*std::sin(X*.67f);
    const float Course=std::min(std::abs(std::abs(Axis-560)-16.95f),
                                std::abs(std::abs(Axis-560)-39.55f));
    float W=.79f*Ease(3.2f,.45f,Course)*Ease(71,53,std::abs(X-130));
    W=std::max(W,Ease(7,2,std::hypot(X-130,Z-560)));
    for(const auto& P:CampSpots())
    {
        const float DX=X-P.X,DZ=Z-P.Z;
        if(std::abs(DX)>7 || std::abs(DZ)>7 || P.Radius<.3f) continue;
        const float D=std::sqrt(DX*DX+DZ*DZ);
        W=std::max(W,Ease(P.Radius+2.1f,P.Radius*.53f,D));
    }
    return W;
}
inline bool CampBlocks(float X,float Z)
{
    if(Z<496 || Z>626 || X<51 || X>247) return false;
    for(const auto& P:CampSpots())
    {
        const float R=std::min(2.f,P.Radius)+.21f;
        if((X-P.X)*(X-P.X)+(Z-P.Z)*(Z-P.Z)<R*R) return true;
    }
    return false;
}
}
