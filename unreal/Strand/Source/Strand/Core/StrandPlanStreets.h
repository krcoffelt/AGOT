#pragma once
#include "StrandPlanPlots.h"
#include <algorithm>
#include <array>

namespace Strand::Plan
{
// Keep the building setbacks in Street() separate from the actual travelled
// widths. At a crossroads the paving carries on across the mouth of the lane.
struct FLanes
{
    float High=12, Cart=12, Foot=12, Square=12;
    float Side=12;      // as Cart, but negative on one side of the way
    float Verge() const { return std::min({High-2.96f,Cart-1.91f,Foot-.87f,Square}); }
};
namespace StreetDetail
{
enum class EWay { High, Cart, Foot };
struct FLink { FPoint A,B; EWay Kind; };
inline FPoint Project(FPoint P,FPoint A,FPoint B)
{
    const float U=B.X-A.X,V=B.Z-A.Z;
    const float T=std::clamp(((P.X-A.X)*U+(P.Z-A.Z)*V)/(U*U+V*V),0.f,1.f);
    return {A.X+T*U,A.Z+T*V};
}
struct FNetwork
{
    // A metre of interpolated distance beyond the widest visible shoulder
    // would suffice. Extend to twelve to give distant verges continuous values.
    std::array<std::vector<FLink>,32*26> Cells;
    static int Col(float X){ return std::clamp(int((X+256)/16),0,31); }
    static int Row(float Z){ return std::clamp(int((Z+208)/16),0,25); }
    void Insert(const FLink& L)
    {
        for(int J=Row(std::min(L.A.Z,L.B.Z)-12);J<=Row(std::max(L.A.Z,L.B.Z)+12);++J)
            for(int I=Col(std::min(L.A.X,L.B.X)-12);I<=Col(std::max(L.A.X,L.B.X)+12);++I)
                Cells[J*32+I].push_back(L);
    }
    FNetwork()
    {
        std::vector<FLink> Links;
        auto Connect=[&](const FRoad& R,EWay Kind){
            for(std::size_t I=1;I<R.size();++I) Links.push_back({R[I-1],R[I],Kind});
        };
        for(std::size_t I=0;I<Roads().size();++I)
            Connect(Roads()[I],I==0 || I==1 || I==4 ? EWay::High :
                    I==2 || (I>=5 && I<=9) ? EWay::Cart : EWay::Foot);
        // Gap between the booths, sept door, inn forecourts and stable yard.
        for(std::size_t I=0;I<CourtWays().size();++I)
            Connect(CourtWays()[I],I<5?EWay::Cart:EWay::Foot);
        for(const auto& L:Links) Insert(L);
        // The last few metres between each threshold and the way it faces.
        // Project to the *original* streets only, never to a neighbour's path.
        for(const auto& P:Plots())
        {
            const PlotDetail::FBounds B(P);
            FPoint Door{P.X-B.S*B.D,P.Z-B.C*B.D},End{};
            float Best=19*19;
            auto Candidate=[&](FPoint T){
                const float X=T.X-Door.X,Z=T.Z-Door.Z;
                if(-B.S*X-B.C*Z<.71f*PlotDetail::Length(X,Z)) return;
                const float Side=B.C*X-B.S*Z,Cost=X*X+Z*Z+2*Side*Side;
                if(Cost<Best){ Best=Cost; End=T; }
            };
            Candidate({std::clamp(Door.X,-45.f,45.f),std::clamp(Door.Z,-11.f,11.f)});
            const float R=184.5f/(192.5f-PlotDetail::Wall(Door.X,Door.Z));
            Candidate({Door.X*R,Door.Z*R});
            for(const auto& L:Links) Candidate(Project(Door,L.A,L.B));
            if(Best>.01f && Best<19*19) Insert({Door,End,EWay::Foot});
        }
    }
};
}
inline FLanes Lanes(float X,float Z)
{
    FLanes D;
    if(std::abs(X)>252 || std::abs(Z)>205) return D;
    static const StreetDetail::FNetwork Net;
    const float R=std::abs(PlotDetail::Wall(X,Z)-8);
    float H=144,C=144,F=std::min(144.f,R*R);
    for(const auto& L:Net.Cells[Net.Row(Z)*32+Net.Col(X)])
    {
        float& W=L.Kind==StreetDetail::EWay::High?H:L.Kind==StreetDetail::EWay::Cart?C:F;
        const float Sq=PlotDetail::SegmentSq(X,Z,L.A,L.B);
        if(Sq>=W) continue;
        W=Sq;
        if(L.Kind==StreetDetail::EWay::Cart)
            D.Side=(X-L.A.X)*(L.B.Z-L.A.Z)-(Z-L.A.Z)*(L.B.X-L.A.X)<0.f?-1.f:1.f;
    }
    D.High=std::sqrt(H); D.Cart=std::sqrt(C); D.Side=std::copysign(D.Cart,D.Side); D.Foot=std::sqrt(F);
    // The temporary south shelter opens into a packed-earth working yard.
    D.Foot=std::min(D.Foot,PlotDetail::Length(PlotDetail::Positive(std::abs(X)-5.9f),
                                              PlotDetail::Positive(std::abs(Z+146)-6.4f)));
    // Rounded corners and a slight pinch toward the castle end of the market.
    const float U=std::abs(X)-39,V=std::abs(Z+.016f*X)-5+.036f*X;
    D.Square=std::min(12.f,PlotDetail::Length(PlotDetail::Positive(U),PlotDetail::Positive(V))
                     +std::min(0.f,std::max(U,V))-6);
    // Under the market trees the earth breaks through. Leave the cart
    // crossing continuous, including its mouths at each end of the square.
    if(std::abs(X)<50 && std::abs(Z)<17)
    {
        D.Square+=.69f*std::sin(.39f*X+.22f*Z)+.31f*std::sin(.86f*X-.37f*Z);
        for(auto P:MarketTrees)
            D.Square=std::max(D.Square,1.65f-std::hypot(X-P.X,Z-P.Z));
    }
    return D;
}
}
