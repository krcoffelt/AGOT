#pragma once
#include "StrandSiteProps.h"

#include "StrandPlanStreets.h"
#include "StrandPlanPorches.h"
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
// The octagonal sept keeps a square foundation for grading. Cross the two
// long walls and two diagonals for the solid footprint used in both modes.
inline const FSitePlan SeptWalls[]={
    {SeptSite.X,SeptSite.Z,0,1,4.14f,2.17f},
    // Stop the north/south solid at the door leaf so the stone
    // threshold remains walkable across the full court approach.
    {SeptSite.X,SeptSite.Z,90,1,4.f,2.17f},
    {SeptSite.X,SeptSite.Z,45,1,4.27f,1.62f},
    {SeptSite.X,SeptSite.Z,-45,1,4.27f,1.62f}
};
inline constexpr FPoint BadgerSign{-73,-42}, CaltropsSign{73.4f,-30.2f};

// Masonry below the keep follows the last bend, clear of the ramp,
// the forge wagon and the walk along the curtain wall.
inline const FSitePlan Scarps[]={
    {150,30,16,.83f,3.65f,1.46f},{156,31,11,1.12f,3.65f,1.46f},
    {163,32,9,1.02f,3.65f,1.46f},{165,26,78,1.16f,3.65f,1.46f},
    {171,21,23,1.17f,3.65f,1.46f},{178.5f,19,3,1.24f,3.65f,1.46f},
    {186,18,3,.95f,3.65f,1.46f},{194,19,-8,1.25f,3.65f,1.46f},
    {201,20,9,.91f,3.65f,1.46f},{151,50,196,.86f,3.65f,1.46f},
    {157,52,201,.89f,3.65f,1.46f},{164,54,186,1.04f,3.65f,1.46f},
    {164,60,97,1.08f,3.65f,1.46f},{169,66,226,1.16f,3.65f,1.46f}
};
struct FCurtainGate { float X,Z,Half; };
inline constexpr FCurtainGate CurtainGates[]={{20,192,11.7f},{-208,95,10.45f},{-239,-14,2.1f},{-40,-190,11.7f}};
inline float GateAngle(FCurtainGate P){return std::atan2(P.Z/192.5f,P.X/240.f);}
struct FWallArc
{
    float Start,End;
    int Count;
    explicit FWallArc(int G)
    {
        auto Rate=[](float T){return std::hypot(240.f*std::sin(T),192.5f*std::cos(T));};
        auto A=CurtainGates[G],B=CurtainGates[(G+1)%4];
        Start=GateAngle(A); End=GateAngle(B);
        if(End<Start) End+=6.283185307f;
        Start+=A.Half/Rate(Start); End-=B.Half/Rate(End);
        Count=std::max(1,int(std::round((End-Start)*Rate((Start+End)*.5f)/12)));
    }
    float Angle(int J) const { return Start+(End-Start)*float(J)/Count; }
};
struct FWatch { float X,Z,Yaw; bool Roof; };
inline const std::vector<FWatch>& WatchTowers()
{
    static const auto Positions=[]{
        std::vector<FWatch> T;
        // Omit the straight section reserved for the north gate ladders.
        for(int G=0;G<4;++G)
        {
            const FWallArc Arc(G);
            for(int J=2;J<Arc.Count-1;J+=4)
            {
                auto At=[&](int K){
                    float A=Arc.Angle(K);
                    return FPoint{240*std::cos(A),192.5f*std::sin(A)};
                };
                auto A=At(J),B=At(J+1);
                if(A.Z>150 && std::abs(A.X-20)<75) continue;
                T.push_back({A.X,A.Z,std::atan2(A.Z-B.Z,B.X-A.X)/PlotDetail::Radians,J%3!=0});
            }
        }
        return T;
    }();
    return Positions;
}
struct FReturn { FPoint A,B; float Size,Lift; bool End; };
inline const std::vector<FReturn>& RetainingWalls()
{
    static const auto Walls=[]{
        std::vector<FReturn> R={
            {{111,8},{132,22},.8f,-.16f,false},{{132,22},{144,30},.8f,-.16f,true},
            {{104,55},{135,64},.86f,0,false},{{135,64},{157,66},.9f,0,true}};
        for(int S:{-1,1})
        {
            FPoint A{140.f-2*S,34.f+S*5.9f},B{148.f-1*S,40.f+S*6.43f};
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
    constexpr float Pad=.21f;
    for(auto B:Furnishing::Stable)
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
    if(PorchBlocks(X,Z)) return true;
    if(SeptSite.Margin(X,Z)<.6f)
        for(const auto& T:SeptWalls)
            if(T.Margin(X,Z)<0) return true;
    for(auto P:{&BadgerSite,&ForgeSite,&ForgeWagon})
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
    if(X>143 && X<209 && Z>11 && Z<74) for(const auto& B:Scarps) if(B.Margin(X,Z)<0) return true;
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
