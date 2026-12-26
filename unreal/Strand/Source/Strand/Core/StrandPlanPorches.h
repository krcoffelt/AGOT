#pragma once
#include "StrandPlanStreets.h"
#include "StrandSiteProps.h"

namespace Strand::Plan
{
// Like the meshes, X/Z locate the back sill at ground level. The working
// front faces down the same local +Z axis as the house (south at yaw zero).
struct FPorch { float X,Z,Yaw,Scale; int Kind,House; };

namespace PorchDetail
{
using PlotDetail::FBounds;
constexpr float HalfWidth=1.60f,HalfDepth=.87f;

inline FBounds Body(const FPorch& P,FBounds B)
{
    B.W=HalfWidth*P.Scale;
    B.D=HalfDepth*P.Scale;
    B.X=P.X-B.S*B.D;
    B.Z=P.Z-B.C*B.D;
    return B;
}

// Test the full roof rectangle against an expanded segment. The two box
// axes protect lane ends, and the segment normal protects angled crossings.
inline bool TooClose(const FBounds& B,FPoint A,FPoint End,float Clearance)
{
    const float X=A.X-B.X,Z=A.Z-B.Z,DX=End.X-A.X,DZ=End.Z-A.Z;
    const float U=X*B.C-Z*B.S,V=X*B.S+Z*B.C;
    const float DU=DX*B.C-DZ*B.S,DV=DX*B.S+DZ*B.C;
    if(std::abs(U+DU*.5f)>B.W+Clearance+std::abs(DU)*.5f ||
       std::abs(V+DV*.5f)>B.D+Clearance+std::abs(DV)*.5f) return false;
    return std::abs(U*DV-V*DU)<=B.W*std::abs(DV)+B.D*std::abs(DU)+Clearance*std::hypot(DU,DV);
}

inline bool Clear(const FBounds& B,const StreetDetail::FNetwork& Net)
{
    using namespace PlotDetail;
    const float X=B.X,Z=B.Z,R=Length(B.W,B.D);
    // Keep off the terraced hill, the ring track and the wall stair yards.
    if(X>89 || std::abs(Z)>145 || Wall(X,Z)<19+R || Plaza(X,Z)<R+.26f) return false;
    for(const auto& L:Net.Cells[Net.Row(Z)*32+Net.Col(X)])
    {
        using StreetDetail::EWay;
        if(TooClose(B,L.A,L.B,L.Kind==EWay::High?2.07f:L.Kind==EWay::Cart?1.57f:.9f)) return false;
    }
    for(const auto& Route:CourtWays())
        for(std::size_t J=1;J<Route.size();++J)
            if(TooClose(B,Route[J-1],Route[J],1.4f)) return false;
    // The loading apron includes the counters, painted carts and market trees.
    for(auto P:Booths) if(Length(X-P.X,Z-P.Z)<R+4) return false;
    for(auto P:Stalls) if(Length(X-P.X,Z-P.Z)<R+2.4f) return false;
    for(auto P:Greens) if(Length(X-P.X,Z-P.Z)<R+2.1f) return false;
    for(auto P:{FPoint{-42,46},FPoint{-70,-48},FPoint{80,-35},FPoint{0,-146}})
        if(Length(X-P.X,Z-P.Z)<R+13) return false;
    for(const auto& P:Furnishing::Survey)
        if(Length(X-P.X,Z-P.Z)<R+Length(P.HalfWidth,P.HalfDepth)*P.Scale+.35f) return false;
    return true;
}
}

inline const std::vector<FPorch>& Porches()
{
    static const auto All=[]{
        using namespace PorchDetail;
        const auto Lots=Plots();
        const StreetDetail::FNetwork Net;
        std::vector<FBounds> Homes,Occupied;
        std::vector<FPorch> Result;
        for(const auto& P:Lots) Homes.emplace_back(P);
        // Prefer the market and the inner streets, then the outer workshops.
        for(float Reach:{65.f,112.f,205.f}) for(int I=0;I<int(Lots.size());++I)
        {
            const auto& P=Lots[I];
            const auto& H=Homes[I];
            const float Distance=std::hypot(H.X,H.Z);
            if(Distance>Reach || (Reach>65 && Distance<=(Reach==112?65:112))) continue;
            // Match siege_town.home. Barrel stacks occupy both flanks of
            // 0a/1b/3a/5a. 0b and 2b have a left door and a right sign.
            const int Type=2*P.Kind+P.Look;
            if(Type==0 || Type==1 || Type==3 || Type==5 || Type==6 || Type==10) continue;
            const int Jetties=Type==2?0:Type==4 || Type==7?2:1;
            const float Scale=P.Scale*.94f;
            const float Depth=H.D-(.19f*Jetties-.012f)*P.Scale;
            const float Inside=(Type==8 || Type==11?1.34f:1.11f)*P.Scale;
            const int First=I%2?1:-1;
            for(int Side:{First,-First})
            {
                // 2a/3b have right-offset doors. 5b carries a sign at right.
                // The stone doorway on 4b is shifted towards the left.
                if((Side>0 && (Type==4 || Type==7 || Type==11)) ||
                   (Side<0 && Type==9)) continue;
                const float U=Side*(Inside+HalfWidth*Scale);
                FPorch Shop{H.X+H.C*U-H.S*Depth,H.Z-H.S*U-H.C*Depth,
                            P.Yaw,Scale,int(Result.size()%3),I};
                const auto B=Body(Shop,H);
                if(!Clear(B,Net)) continue;
                bool Fits=true;
                for(int J=0;J<int(Homes.size());++J)
                    if(J!=I && PlotDetail::Gap(B,Homes[J])<.43f) { Fits=false; break; }
                if(!Fits) continue;
                for(const auto& Other:Occupied)
                    if(PlotDetail::Gap(B,Other)<1.25f) { Fits=false; break; }
                if(!Fits) continue;
                Occupied.push_back(B);
                Result.push_back(Shop);
                if(Result.size()==36) return Result;
                break;
            }
        }
        return Result;
    }();
    return All;
}

inline bool PorchBlocks(float X,float Z)
{
    static const auto Bodies=[]{
        const auto Lots=Plots();
        std::vector<PlotDetail::FBounds> Result;
        for(const auto& P:Porches())
            Result.push_back(PorchDetail::Body(P,PlotDetail::FBounds(Lots[P.House])));
        return Result;
    }();
    for(const auto& B:Bodies)
    {
        const float DX=X-B.X,DZ=Z-B.Z;
        if(std::abs(DX)>2 || std::abs(DZ)>2) continue;
        if(std::abs(DX*B.C-DZ*B.S)<B.W && std::abs(DX*B.S+DZ*B.C)<B.D) return true;
    }
    return false;
}
}
