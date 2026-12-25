#pragma once

#include "StrandPlanStreets.h"
#include "StrandPlanGround.h"

namespace Strand::Plan
{
// All three new landmarks face local +Z. Share placement with the walker.
struct FSitePlan
{
    float X,Z,Yaw,Scale,W,D,C,S;
    FSitePlan(float East,float North,float Turn,float Size,float HalfWidth,float HalfDepth)
        : X(East),Z(North),Yaw(Turn),Scale(Size),W(HalfWidth*Size),D(HalfDepth*Size),
          C(std::cos(Turn*PlotDetail::Radians)),S(std::sin(Turn*PlotDetail::Radians)) {}
    float Margin(float U,float V) const
    {
        const float DX=U-X,DZ=V-Z;
        return std::max(std::abs(C*DX-S*DZ)-W,std::abs(S*DX+C*DZ)-D);
    }
};
inline const FSitePlan SeptSite(-42,46,0,1,4,4), BadgerSite(-70,-48,180,1,5,5),
    CaltropsSite(80,-35,105,.92f,5,5), StableSite(0,-146,180,1,6,6),
    ForgeSite(147.5f,79,-15,.96f,5,6), ForgeWagon(135,71,17,.8f,1.3f,2.6f);
inline constexpr FPoint BadgerSign{-73,-42}, CaltropsSign{73.4f,-30.2f};

struct FReturn { FPoint A,B; float Size,Lift; bool End; };
inline const std::vector<FReturn>& RetainingWalls()
{
    static const auto Walls=[]{
        std::vector<FReturn> R={
            {{111,8},{132,22},.8f,-.16f,false},{{132,22},{144,30},.8f,-.16f,true},
            {{104,55},{135,64},.86f,0,false},{{135,64},{157,66},.9f,0,true}};
        for(int S:{-1,1})
        {
            FPoint A{140.f-2*S,34.f+S*5.9f},B{148.f-1*S,40.f+S*5.9f};
            FPoint C{157.f-S,41.6f+S*6.5f},D{168.f-S,43.6f+S*7.3f};
            R.push_back({A,B,1,0,true});
            R.push_back({B,C,1,0,false});
            R.push_back({C,D,1,0,false});
            R.push_back({D,{D.X-2.f,S>0?65.f:21.f},1,0,true});
        }
        return R;
    }();
    return Walls;
}

// Local metres of PlanKeep in StrandTownKit.cpp. The lane enters
// through the 5.8 m arch and ends at the separate closed hall door.
inline bool KeepBlocks(float X,float Z)
{
    if(std::abs(X-192)>29 || std::abs(Z-48)>31) return false;
    static const FSitePlan Keep(192,48,79,.79f,26,20);
    const float DX=(X-Keep.X)/Keep.Scale,DZ=(Z-Keep.Z)/Keep.Scale;
    const float U=std::abs(DX*Keep.C-DZ*Keep.S),V=-DX*Keep.S-DZ*Keep.C;
    if(U<12.7f && std::abs(V)<14.2f) return true;
    if(std::abs(U-12)<4.82f && (std::abs(V-10)<4.25f || std::abs(V+12)<4.82f)) return true;
    if(std::hypot(U-26,std::abs(V)-20)<5.2f) return true;
    if(std::abs(U-26)<1.55f && std::abs(V)<20) return true;
    if(U<26 && std::abs(V+20)<1.55f) return true;
    return (U>2.72f && U<26 && std::abs(V-20)<1.55f)
        || (std::abs(U-5)<.82f && std::abs(V-21.4f)<1.1f);
}

inline bool StreetTree(FPoint P)
{
    return P.X!=145 && Lanes(P.X,P.Z).Verge()>=1.6f;
}

// Local x runs west at yaw 180. Keep the tie rails, stalls, tack and
// ladder distinct so that both the central aisle and the apron stay open.
inline bool StableBlocks(float X,float Z)
{
    const float U=StableSite.X-X,V=Z-StableSite.Z;
    if(std::abs(U)>6.3f || std::abs(V)>6.3f) return false;
    struct FBox {float Left,Right,Back,Front;};
    constexpr FBox Solid[]={
        {-5.6f,5.6f,-5.75f,-5.1f}, {-5.75f,-5,-5.75f,5.05f}, {5,5.75f,-5.75f,5.05f},
        {-5.75f,-1.93f,4.35f,5.05f}, {1.93f,5.75f,4.35f,5.05f},
        {-5.4f,-1.93f,-5.4f,2.95f}, {1.93f,5.4f,-5.4f,2.95f},
        {-5.4f,-3.3f,2.6f,4.7f}, {3,5.4f,2.6f,4.7f},
        {-2.3f,-1.93f,2.5f,3}, {1.93f,3.05f,2.6f,3.6f},
        {-5.55f,-2.45f,5.5f,5.92f}, {2.45f,5.55f,5.1f,5.95f}
    };
    constexpr float Pad=.21f;
    for(auto B:Solid)
        if(U>B.Left-Pad && U<B.Right+Pad && V>B.Back-Pad && V<B.Front+Pad) return true;
    return false;
}

// Short hedge returns at the sept garden, inn yards and stable.
inline const FSitePlan Thorns[]={
    {-47.8f,36,4,.76f,1.49f,.60f},{-36.2f,36.2f,-6,.8f,1.49f,.60f},
    {-76,-34,167,.8f,1.49f,.60f},{-61,-35,74,.86f,1.49f,.60f},
    {73,-25,-12,.79f,1.49f,.60f},{64,-39,91,.73f,1.49f,.60f},
    {-10,-141,173,.75f,1.49f,.60f},{10,-141.4f,-174,.79f,1.49f,.60f}
};

inline bool SiteBlocks(float X,float Z)
{
    for(auto P:{&SeptSite,&BadgerSite,&ForgeSite,&ForgeWagon})
        if(P->Margin(X,Z)<-.0001f) return true;
    for(auto P:PlotDetail::Greens)
        if(std::abs(X-P.X)<.48f && std::abs(Z-P.Z)<.48f && StreetTree(P)) return true;
    for(auto P:{BadgerSign,CaltropsSign})
        if(std::hypot(X-P.X,Z-P.Z)<.36f) return true;
    if(X>-80 && X<76 && Z>-144 && Z<39)
        for(const auto& T:Thorns)
            if(T.Margin(X,Z)<.12f) return true;
    if(StableBlocks(X,Z)) return true;
    const auto& Inn=CaltropsSite;
    if(Inn.Margin(X,Z)<0)
    {
        const float U=(X-Inn.X)*Inn.C-(Z-Inn.Z)*Inn.S;
        const float V=-(X-Inn.X)*Inn.S-(Z-Inn.Z)*Inn.C;
        // The vaulted porch is open up to the recessed door.
        if(std::abs(U)>1.18f*Inn.Scale-.21f || V<3.7f*Inn.Scale+.22f) return true;
    }
    if(X>103 && X<171 && Z>6 && Z<68)
        for(const auto& R:RetainingWalls())
            if(PlotDetail::SegmentSq(X,Z,R.A,R.B)<.25f*R.Size*R.Size) return true;
    return false;
}

// A low, intermittent earthen lip along the river approach. Fade across
// crossing streets, footpaths and the gate apron. Never lift wheel tracks.
inline float RiverBank(float X,float Z)
{
    if(X<=-196 || X>=-58 || Z<5 || Z>96) return 0;
    const auto& R=Roads()[2];
    float D=16;
    for(std::size_t I=1;I<R.size();++I)
        D=std::min(D,PlotDetail::SegmentSq(X,Z,R[I-1],R[I]));
    if(D>=16 || D<3.61f) return 0;
    const float Rim=Landform::Ease(1.9f,2.65f,std::sqrt(D))*Landform::Ease(4,2.65f,std::sqrt(D));
    const float Drift=.12f+.065f*std::sin(.31f*X+.22f*Z)+.045f*std::sin(.7f*Z-.28f*X);
    return Drift*Rim*Landform::Ease(-196,-182,X)*Landform::Ease(-58,-76,X)
        *Landform::Ease(.08f,.65f,Lanes(X,Z).Verge());
}
}
