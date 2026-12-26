#pragma once

#include <cmath>
#include <cstdint>
#include "StrandPlanGround.h"
#include <vector>

// Market-centred survey in metres. Positive Z is north. Both the siege
// and the walking survey use these plots, in their own coordinate frames.
namespace Strand::Plan
{
struct FPlot { float X,Z,Yaw; int Kind,Look; float Scale; };
// Small tiled shops run around the market. The uphill district has groups
// of conical limestone roofs and arcaded lodgings. Keep the original lot
// dimensions and avoid any wall face already occupied by a workshop.
struct FHouseForm
{
    const char* Mesh;
    float Eaves,Ridge;
    bool Crosswise;
};
inline constexpr FHouseForm ConeRow{"hill_cones",5.68f,9.53f,false};
inline constexpr FHouseForm Lodging{"hill_lodging",6.23f,7.6f,true};
inline constexpr FHouseForm Loggia{"market_loggia",6.06f,7.34f,false};
inline const FHouseForm* DistrictHouse(int Kind,int Look,float X,float Z)
{
    if(Kind==2 && !Look && X>90 && Z>0 && Z<54) return &ConeRow;
    if(Kind==0 && Look && X>55 && std::abs(Z)<53) return &Lodging;
    if(Kind==2 && Look && X>-56 && X<68 && std::abs(Z)<42) return &Loggia;
    return nullptr;
}
struct FPoint { float X,Z; };
using FRoad = std::vector<FPoint>;

// First four walks run gate to cross. The fifth continues to the castle.
inline const std::vector<FRoad>& Roads()
{
    static const std::vector<FRoad> Routes = {
        {{20,192},{18,157},{14,122},{11,97},{7,56},{4,21},{0,0}},
        {{-40,-190},{-39,-156},{-36,-128},{-32,-94},{-27,-65},{-23,-39},{-20,-21},{-18,-11},{-14,-3},{0,0}},
        {{-208,95},{-181,83},{-154,69},{-124,52},{-92,30},{-65,12},{-46,1},{0,0}},
        {{-239,-14},{-211,-9},{-191,-6},{-168,-10},{-142,-15},{-116,-20},{-88,-16},{-65,-10},{-46,-1},{0,0}},
        {{0,0},{64,4},{89,8},{110,13},{129,26},{148,40},{175.5f,44.8f}},
        // Cross streets and lanes between the river quarter and eastern hill.
        {{-159,119},{-131,111},{-98,102},{-61,97},{-30,96},{11,97},{54,99},{90,102},{122,111},{148,123}},
        {{-137,142},{-131,111},{-124,78},{-119,48},{-114,15},{-113,-18},{-116,-53},{-121,-84},{-128,-130}},
        {{-199,20},{-176,10},{-147,-5},{-116,-20},{-98,-38},{-85,-56},{-57,-61},{-27,-65},{7,-70},{49,-73},{83,-76},{124,-81},{166,-85}},
        {{-170,-100},{-141,-109},{-101,-116},{-66,-123},{-36,-128},{13,-131},{57,-130},{94,-128},{132,-122}},
        {{90,102},{87,76},{85,51},{85,24},{89,8},{100,-12},{98,-40},{90,-62},{83,-76},{69,-99},{57,-130},{62,-156}},
        {{-113,-18},{-113,8},{-92,30}},
        {{7,56},{35,58},{63,59},{85,51}},
        {{-20,-21},{2,-29},{26,-32},{54,-31},{64,-22},{89,8}},
        {{132,-122},{151,-104},{166,-85},{179,-65},{187,-43},{192,-19}},
        {{-195,45},{-199,20},{-191,-6},{-185,-35},{-174,-66},{-153,-105}},
        {{-40,-190},{-39,-156},{-78,-149},{-110,-138},{-128,-130}},
        {{-137,142},{-90,151},{-54,154},{-16,156},{18,157},{59,155},{94,146},{125,131},{148,123}},
        {{-121,-84},{-142,-65},{-162,-49},{-185,-35}},
        {{98,-40},{135,-42},{159,-43},{187,-43}},
        {{-98,102},{-86,84},{-79,56},{-74,33},{-65,12}},
        {{49,-73},{40,-99},{36,-131}}
    };
    return Routes;
}

// Leave gaps in the house rows for the sept, two inns, stable and forge.
inline const std::vector<FRoad>& CourtWays()
{
    static const std::vector<FRoad> Ways={
        {{-34,5},{-36,17},{-42,31},{-42,42}},
        {{-66,-10},{-67,-26},{-70,-39},{-70,-43}},
        {{64,-22},{69,-30},{75,-34}},
        {{-36,-128},{-19,-135},{-6,-136},{0,-140}},
        {{0,-140},{4,-135},{13,-131}},
        {{-70,-39},{-76,-41},{-78,-45},{-85,-56}},
        {{69,-30},{68,-42},{74,-48},{86,-47},{98,-40}},
        {{122,111},{133,96},{137,81},{143,71},{147,70.6f},{148.1f,72.7f}},
        {{-46,-7},{-57,-14},{-67,-26}}
    };
    return Ways;
}

// Positions double as blockers for the walker. Keep loading gaps on
// both sides of the square at the gate and inn approaches.
inline constexpr FPoint Booths[]={{-40,6.7f},{-15,6.7f},{14,6.7f},{26,6.7f},{39,6.7f},
    {-40,-6.7f},{-28,-6.7f},{14,-6.7f},{26,-6.7f},{39,-6.7f}};
inline constexpr FPoint Stalls[]={{-10,10.6f},{11,10.6f},{31,10.6f},{-26,-10.6f},{31,-10.6f}};
inline constexpr FPoint MarketTrees[]={{-24,8},{-32,-8},{33,-8},{20,10}};
inline bool MarketObstacle(float X,float Z)
{
    if(std::abs(X)>46 || std::abs(Z)>13) return false;
    auto Box=[&](FPoint P,float W,float D){return std::abs(X-P.X)<W && std::abs(Z-P.Z)<D;};
    if(Box({6,-7},2,2) || Box({-7,6},.85f,.85f)) return true;
    for(auto P:MarketTrees) if(Box(P,.43f,.43f)) return true;
    for(auto P:Booths) if(Box(P,3.04f,1.69f)) return true;
    for(auto P:Stalls) if(Box(P,1.89f,1.34f)) return true;
    for(int S:{-1,1}) if(Box({21.f*S,5.f*S},1.56f,1.16f)) return true;
    return false;
}

namespace PlotDetail
{
inline float Length(float X,float Z) { return std::sqrt(X*X+Z*Z); }
inline float Positive(float A) { return A>0 ? A : 0; }
inline float SegmentSq(float X,float Z,FPoint A,FPoint B)
{
    float U=B.X-A.X,V=B.Z-A.Z;
    X-=A.X; Z-=A.Z;
    float T=(X*U+Z*V)/(U*U+V*V);
    T=T<0 ? 0 : T>1 ? 1 : T;
    X-=T*U; Z-=T*V;
    return X*X+Z*Z;
}
inline float Plaza(float X,float Z)
{
    return Length(Positive(std::abs(X)-46),Positive(std::abs(Z)-12));
}
inline float Wall(float X,float Z)
{
    // Conservative distance bound to the wall, exact on the short axis.
    return 192.5f*(1.f-Rim(X,Z));
}
}

// The ring track runs through the middle of the reserved wall strip.
inline float Street(float X,float Z)
{
    using namespace PlotDetail;
    float D=Plaza(X,Z);
    if(D==0) return 0;
    float Ring=std::abs(Wall(X,Z)-8);
    float Best=Ring<D ? Ring*Ring : D*D;
    for(const auto& R:Roads())
        for(std::size_t I=1;I<R.size();++I)
        {
            float V=SegmentSq(X,Z,R[I-1],R[I]);
            if(V<Best) Best=V;
        }
    return std::sqrt(Best);
}

namespace PlotDetail
{
constexpr float Width[]={6.2f,7.8f,5.8f,8.6f,6.6f,7.2f};
constexpr float Depth[]={9.2f,8.2f,8.8f,8.4f,9.6f,7.6f};
constexpr float Radians=.01745329252f;
struct FBounds
{
    float X,Z,C,S,W,D;
    explicit FBounds(const FPlot& P): X(P.X),Z(P.Z),C(std::cos(P.Yaw*Radians)),
        S(std::sin(P.Yaw*Radians)),W(Width[P.Kind]*P.Scale*.5f),D(Depth[P.Kind]*P.Scale*.5f) {}
};

// Maximum separating gap over both sets of rectangle axes. The frontage
// tangent is (cos yaw,-sin yaw) and the depth axis is (sin yaw,cos yaw).
inline float Gap(const FBounds& A,const FBounds& B)
{
    float X=B.X-A.X,Z=B.Z-A.Z;
    float C=std::abs(A.C*B.C+A.S*B.S),S=std::abs(A.S*B.C-A.C*B.S);
    float Best=std::abs(X*A.C-Z*A.S)-A.W-C*B.W-S*B.D;
    auto Test=[&](float D){if(D>Best) Best=D;};
    Test(std::abs(X*A.S+Z*A.C)-A.D-S*B.W-C*B.D);
    Test(std::abs(X*B.C-Z*B.S)-B.W-C*A.W-S*A.D);
    Test(std::abs(X*B.S+Z*B.C)-B.D-S*A.W-C*A.D);
    return Best;
}
// Shade at the north fork, river bend, sept, forge and cart turnouts.
inline constexpr FPoint Greens[]={
    {21,129},{1,87},{-2,44},{-27,-35},{-43,-85},{-26,-114},{-54,-138},
    {-143,54},{-100,49},{-49,28},{-31,38},{-56,-43},{-80,-37},
    {-165,-21},{-144,-97},{-106,-77},{-92,112},{-72,86},{-34,108},
    {49,88},{67,70},{47,48},{75,25},{107,2},{119,37},{145,78},
    {61,-47},{103,-69},{22,-61},{46,-114},{140,-54},{165,-30}};
inline bool Reserved(const FBounds& B)
{
    const float X=B.X,Z=B.Z,Radius=Length(B.W,B.D);
    if(Wall(X,Z)<17+Radius || Plaza(X,Z)<Radius+1) return true;
    for(auto P : {FPoint{192,48},FPoint{-42,46},FPoint{-70,-48},FPoint{80,-35},FPoint{0,-146}})
    {
        float R=P.X==192 ? 44.f : P.X==-42 ? 18.f : 15.f;
        if(Length(X-P.X,Z-P.Z)<R+Radius) return true;
    }
    for(auto G:Greens)
        if(Length(X-G.X,Z-G.Z)<Radius+(G.X==145?8.f:3.8f)) return true;
    // Test each frontage on its own axes so a deep, narrow house doesn't
    // need a full diagonal's setback from the lane. Keep clearance at bends.
    auto Conflicts=[&](const FRoad& R,float Clear){
        for(std::size_t I=1;I<R.size();++I)
        {
            auto A=R[I-1],T=R[I];
            const float D=SegmentSq(X,Z,A,T);
            if(D>=(Clear+Radius)*(Clear+Radius)) continue;
            const float U=T.X-A.X,V=T.Z-A.Z,L=Length(U,V);
            const float Span=(std::abs(B.C*V+B.S*U)*B.W+std::abs(B.S*V-B.C*U)*B.D)/L;
            if(std::abs((X-A.X)*V-(Z-A.Z)*U)<L*(Clear+Span)) return true;
        }
        return false;
    };
    std::size_t Index=0;
    for(const auto& R:Roads())
    {
        const float Clear=Index==4?4.35f:Index<2?2.39f:Index==2?2.27f:Index>=5 && Index<=9?1.97f:1.51f;
        if(Conflicts(R,Clear)) return true;
        ++Index;
    }
    for(const auto& R:CourtWays()) if(Conflicts(R,2.15f)) return true;
    return false;
}
}

inline std::vector<FPlot> Plots()
{
    using namespace PlotDetail;
    std::vector<FPlot> Result;
    std::vector<FBounds> Bounds;
    std::uint32_t Seed=710033u;
    auto Rand=[&](){Seed=Seed*1664525u+1013904223u; return float(Seed>>8)/16777216.f;};
    // Compact burgh within the defences. Outer tracks serve crofts and orchards.
    // Every fifth lot has room to work under a projecting pentice.
    auto Row=[&](const FRoad& R,int Side,float Offset)
    {
        float At=Rand()*4;
        for(std::size_t I=1;I<R.size();++I)
        {
            float U=R[I].X-R[I-1].X,V=R[I].Z-R[I-1].Z,L=Length(U,V);
            U/=L; V/=L;
            for(;At<L;)
            {
                int Kind=int(Rand()*6);
                float Scale=.89f+Rand()*.17f;
                float Setback=Depth[Kind]*Scale*.5f+Offset+Rand()*.38f+(Result.size()%5==2 ? 1.55f : 0.f);
                float X=R[I-1].X+U*At-Side*V*Setback;
                float Z=R[I-1].Z+V*At+Side*U*Setback;
                float Yaw=std::atan2(-Side*V,Side*U)/Radians + (Rand()-.5f)*4;
                FPlot P{X,Z,Yaw,Kind,int(Rand()*2),Scale};
                FBounds B(P);
                bool Fits=!Reserved(B);
                if(Length((X+5)/171.f,(Z+3)/137.f)>1.f) Fits=false;
                if(Fits) for(const auto& Other:Bounds)
                    if(Gap(B,Other)<.56f) { Fits=false; break; }
                if(Fits)
                {
                    Result.push_back(P);
                    Bounds.push_back(B);
                    At+=B.W+3.63f+Rand()*.54f;
                }
                else At+=.65f;
            }
            At-=L;
        }
    };
    Row({{-46,12},{46,12}},1,2.9f);
    Row({{-46,-12},{46,-12}},-1,2.9f);
    for(std::size_t I=0;I<Roads().size();++I)
        for(int Side:{1,-1}) Row(Roads()[I],Side,I==4?4.56f:I<2?2.52f:I==2?2.53f:I>=5 && I<=9?2.11f:1.64f);
    for(const auto& R:CourtWays()) for(int Side:{1,-1}) Row(R,Side,2.28f);
    // Taken out last, so that every other house keeps its place: the yard in
    // which the garrison meets a ram at the north gate, and the ground at the
    // feet of the two wall stairs, which come down 26 m east and west of it.
    std::erase_if(Result,[](const FPlot& P){
        const float R=Length(Width[P.Kind],Depth[P.Kind])*P.Scale*.5f;
        auto In=[&](float X0,float X1,float Z0){return P.X+R>X0 && P.X-R<X1 && P.Z+R>Z0 && P.Z<192;};
        return In(5,35,163) || In(-11,-3,164) || In(43,51,160);
    });
    return Result;
}
}
