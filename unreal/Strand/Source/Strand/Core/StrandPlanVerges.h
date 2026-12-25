#pragma once

#include "StrandPlanWalk.h"
#include <array>

namespace Strand::Plan
{
enum class EVerge { BankA, BankB, Tuft, Thorn, Roots, Weeds, Count };
struct FVergePiece
{
    EVerge Kind;
    FPoint P;
    float Yaw,Scale,HalfLength,HalfDepth;
    FBed Base;
    // Basis of the asset in east/north coordinates. The front faces local +Z.
    FPoint At(float U,float V) const
    {
        const float C=std::cos(Yaw*PlotDetail::Radians),S=std::sin(Yaw*PlotDetail::Radians);
        return {P.X+C*U-S*V,P.Z-S*U-C*V};
    }
    float Gap(float U,float V) const
    {
        const auto Q=At(U,V);
        return Base.H+Base.DX*(Q.X-P.X)+Base.DZ*(Q.Z-P.Z)-StreetBed(Q.X,Q.Z).H;
    }
};

inline const std::vector<FVergePiece>& Roadside()
{
    static const auto Pieces=[]{
        std::vector<FVergePiece> Result;
        // Fit the whole footprint. A single triangle's normal at the crest
        // can leave the outer edge hanging over the slope.
        auto Set=[&](EVerge Kind,FPoint P,float Yaw,float Scale,float L,float D,float Lip)
        {
            FVergePiece M{Kind,P,Yaw,Scale,L*Scale,D*Scale,StreetBed(P.X,P.Z)};
            const float C=std::cos(Yaw*PlotDetail::Radians),S=std::sin(Yaw*PlotDetail::Radians);
            auto H=[&](float U,float V){ auto Q=M.At(U,V); return StreetBed(Q.X,Q.Z).H; };
            const float A=(H(M.HalfLength,0)-H(-M.HalfLength,0))/(2*M.HalfLength);
            const float B=(H(0,M.HalfDepth)-H(0,-M.HalfDepth))/(2*M.HalfDepth);
            M.Base.DX=A*C-B*S;
            M.Base.DZ=-A*S-B*C;
            float Lift=0;
            for(int I=-3;I<=3;++I) for(int J=-1;J<=1;++J)
            {
                const float U=I*M.HalfLength/3,V=J*M.HalfDepth;
                const auto Q=M.At(U,V);
                if(AtSteps(Q.X,Q.Z) || Lanes(Q.X,Q.Z).Verge()<.04f) return false;
                Lift=std::max(Lift,M.Gap(U,V));
            }
            const float Sink=std::max(.012f,Lift-Lip*Scale+.012f);
            if(Sink>.085f || std::hypot(A,B)>.32f) return false;
            M.Base.H-=Sink;
            Result.push_back(M);
            return true;
        };

        const FBankSite* Previous=nullptr;
        int Index=0;
        for(const auto& Site:BankSites())
        {
            const auto P=Site.Centre,T=Site.Along;
            const float Yaw=std::atan2(-T.Z*Site.Side,T.X*Site.Side)/PlotDetail::Radians;
            const bool Long=(Index++%2)==0;
            const float L=Long?1.14f:.95f;
            const float Scale=Site.Length/(2*L);
            if(!Set(Long?EVerge::BankA:EVerge::BankB,P,Yaw,Scale,L,Long?.395f:.37f,.036f))
            {
                Previous=nullptr;
                continue;
            }
            if(Previous && Previous->Side==Site.Side &&
               std::hypot(P.X-Previous->Centre.X,P.Z-Previous->Centre.Z)<2.05f)
            {
                // Point the tuft into the ditch without covering the wheel tracks.
                const FPoint Joint{(P.X+Previous->Centre.X)*.5f+Site.Side*T.Z*.29f,
                                   (P.Z+Previous->Centre.Z)*.5f-Site.Side*T.X*.29f};
                Set(EVerge::Tuft,Joint,Yaw+34*std::sin(P.X),.76f,.49f,.43f,.01f);
            }
            Previous=&Site;
        }

        for(const auto& T:Thorns)
            Set(EVerge::Thorn,{T.X,T.Z},T.Yaw,T.Scale,1.49f,.60f,.1f);

        // Root collars sit on the trunks themselves. Avoid small, narrow
        // olives and any tree where a collar would spread into the street.
        for(auto P:PlotDetail::Greens)
            if(StreetTree(P) && Lanes(P.X,P.Z).Verge()>1.82f)
                Set(EVerge::Roots,P,P.X*23,.78f,1.28f,1.16f,.04f);

        // Neglected side walls in the lower town. Offset the back edge of
        // each patch from the foundation, leaving the front door unobstructed.
        int House=0;
        for(const auto& B:WalkDetail::Houses())
        {
            ++House;
            if(House%5!=0 || std::abs(B.X)>186 || B.X>100 || std::abs(B.Z)>169) continue;
            const int Side=House%2?1:-1;
            const float S=.68f+.22f*std::abs(std::sin(B.Z));
            const float U=Side*(B.W+.2f*S+.045f),V=B.D*.38f;
            const FPoint P{B.X+U*B.C-V*B.S,B.Z-U*B.S-V*B.C};
            if(!Walkable(P.X,P.Z) || Lanes(P.X,P.Z).Verge()<.61f) continue;
            Set(EVerge::Weeds,P,std::atan2(B.S,B.C)/PlotDetail::Radians-Side*90,S,.94f,.20f,.02f);
        }
        return Result;
    }();
    return Pieces;
}

// A small spatial index keeps the half-million turf samples from
// searching every placement. Preserve tall grass between planted patches.
inline float TurfScale(float X,float Z)
{
    if(std::abs(X)>198 || std::abs(Z)>182) return 1;
    struct FGrid
    {
        std::array<std::vector<const FVergePiece*>,50*46> Cells;
        static int Index(float U,float V)
        {
            return std::clamp(int(U+200)/8,0,49)+50*std::clamp(int(V+184)/8,0,45);
        }
        FGrid()
        {
            for(const auto& M:Roadside())
                for(int I=0;I<2;++I) for(int J=0;J<2;++J)
                {
                    const int K=Index(M.P.X+(I?4:-4),M.P.Z+(J?4:-4));
                    Cells[K].push_back(&M);
                }
        }
    };
    static const FGrid Grid;
    float Scale=1;
    for(const auto* M:Grid.Cells[Grid.Index(X,Z)])
    {
        const float X0=X-M->P.X,Z0=Z-M->P.Z;
        if(std::abs(X0)>2 || std::abs(Z0)>2) continue;
        const float C=std::cos(M->Yaw*PlotDetail::Radians),S=std::sin(M->Yaw*PlotDetail::Radians);
        const float D=std::max(std::abs(C*X0-S*Z0)-M->HalfLength,
                               std::abs(S*X0+C*Z0)-M->HalfDepth);
        Scale=std::min(Scale,Landform::Ease(-.12f,.68f,D));
    }
    return Scale;
}
}
