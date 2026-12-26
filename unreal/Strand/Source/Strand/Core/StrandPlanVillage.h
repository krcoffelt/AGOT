#pragma once
#include "StrandPlanWalk.h"

namespace Strand::Plan
{
// Each circuit stays on the travelled portion of a street. Turn around a
// narrow island at the end, with a little room for people passing opposite.
struct FErrand
{
    FRoad Path;
    std::vector<float> Distance;
    float Speed;
    int Count;
    FErrand(FRoad Road,float W,float Pace,int Number):Speed(Pace),Count(Number)
    {
        auto Append=[&](FPoint P)
        {
            float D=Path.empty()?0:Distance.back()+std::hypot(Path.back().X-P.X,Path.back().Z-P.Z);
            Path.push_back(P);
            Distance.push_back(D);
        };
        for(int Side=0;Side<2;++Side)
        {
            for(std::size_t I=0;I<Road.size();++I)
            {
                auto A=Road[I?I-1:I],B=Road[I+1<Road.size()?I+1:I];
                float Angle=std::atan2(B.Z-A.Z,B.X-A.X);
                for(int K=0;K<=(I+1==Road.size()?7:0);++K)
                {
                    float T=Angle+K*(3.14159265f/8);
                    Append({Road[I].X+W*std::sin(T),Road[I].Z-W*std::cos(T)});
                }
            }
            std::reverse(Road.begin(),Road.end());
        }
        Append(Path.front());
    }
    FPoint Sample(float D) const
    {
        D=std::fmod(D,Distance.back());
        if(D<0) D+=Distance.back();
        const auto J=std::upper_bound(Distance.begin(),Distance.end(),D)-Distance.begin();
        if(J>=int(Path.size())) return Path.front();
        const float T=(D-Distance[J-1])/(Distance[J]-Distance[J-1]);
        return {Path[J-1].X+T*(Path[J].X-Path[J-1].X),Path[J-1].Z+T*(Path[J].Z-Path[J-1].Z)};
    }
};
inline const std::vector<FErrand>& Errands()
{
    static const std::vector<FErrand> Routes={
        {{{-46,1},{-31,0},{-14,0},{0,0},{18,1},{39,2.4f},{61,3.8f}},.92f,1.17f,17},
        {{{1,5},{4,21},{7,56},{11,97},{14,122}},.72f,1.32f,13},
        {{{-17,-9},{-20,-21},{-23,-39},{-27,-65},{-32,-94}},.68f,1.24f,7},
        {{{-49,3},{-65,12},{-92,30},{-124,52}},.65f,1.08f,6},
        {{{-34,6},{-36,17},{-42,31},{-42,39}},.58f,1.03f,5},
        {{{-65,-12},{-67,-26},{-70,-39}},.57f,1.14f,4},
        {{{64,4},{89,8},{110,13},{129,26},{148,40}},.83f,1.1f,8}
    };
    return Routes;
}
// Five groups, each made up of three households. Keep the centre
// of the market free for movement between the gate and the sept.
inline FPoint Meeting(int I)
{
    constexpr FPoint Knots[]={{-32,2.7f},{-27,-2.7f},{-31,-2.45f},
        {-21,2.7f},{-17,-2.45f},{-24,2.45f},
        {-13,2.45f},{-10,-2.7f},{-9,2.8f},
        {6,3.15f},{10,-2.52f},{14,3.25f},
        {16,-2.62f},{27,-2.8f},{31,3.07f}};
    auto P=Knots[(I-12)/4];
    float Angle=1.57079633f*(I%4)+.73f*(I/4);
    float R=.83f+.13f*std::sin(7.f*I);
    return {P.X+R*std::cos(Angle),P.Z+R*std::sin(Angle)};
}
struct FWorker {int Kind; float X,Z,Yaw,Size;};
inline constexpr FWorker Workers[]={
    {1,-10,-5.78f,50,1},{0,-11.18f,-4.84f,-42,.96f},{2,-16,4.37f,-29,1},
    {0,-26.7f,5.48f,158,1.04f},{3,-19.2f,7.98f,24,.93f},{1,12.7f,-4.18f,36,.95f},
    {0,10.1f,5.52f,-168,.98f},{2,26.8f,-4.27f,197,.96f},{0,37.6f,4.38f,-140,1},
    {2,-58.2f,-46.05f,-12,1.02f},{1,-60.12f,-46.12f,187,1.01f},
    {0,-71.43f,-40.8f,135,.98f},{2,-45.2f,41.64f,3,.97f},
    {3,6.91f,-142.38f,-34,1.03f},{0,78.52f,-29.64f,162,1},
    {3,141.65f,74,-129,.99f}
};
}
