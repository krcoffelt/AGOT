#pragma once
#include "StrandSiege.h"

namespace Strand::Dragonfire
{
constexpr float Range = 95.f, Sag = .0016f;
inline float Travel(float Distance) { return std::clamp(Distance / 275.f, .06f, .36f); }
inline bool Obstructed(const FBattle& B, FVec Start, FVec End, float& Enter)
{
    if (B.Story) return B.Story->Block(Start, End, Enter);
    const FVec D = End - Start;
    return Town::Blocks(Start.X, Start.Y, Start.Z, D.X, D.Y, D.Z, B.Open(), Enter);
}

// The sight line and the falling stream both stop at the first surface.
inline bool Trace(const FBattle& B, FVec From, FVec Way, float Far, float Drop, FVec& Hit)
{
    const auto Point = [&](float T) { return From + Way*T - FVec{0, Drop*T*T, 0}; };
    const auto Above = [&](FVec P) { return P.Y > std::max(B.Tide, HeightAt(P.X,P.Z)); };
    FVec Last = From;
    for (float T=0; T<Far; )
    {
        float Next = std::min(T+2.f, Far), Enter;
        FVec End = Point(Next);
        const bool Solid = Obstructed(B,Last,End,Enter);
        if (Solid) { Next = T + (Next-T)*Enter; End = Last+(End-Last)*Enter; }
        if (!Above(End))
        {
            for (int I=0; I<7; ++I)
            {
                const float Mid = .5f*(T+Next);
                if (Above(Point(Mid))) T=Mid; else Next=Mid;
            }
            Hit=Point(Next);
            Hit.Y=std::max(B.Tide,HeightAt(Hit.X,Hit.Z));
            return true;
        }
        if (Solid) { Hit=End; return true; }
        Last=End; T=Next;
    }
    Hit=Last;
    return false;
}

inline FVec Direction(FVec Mouth, FVec Target)
{
    const FVec Delta=Target-Mouth;
    FVec Jet=Delta;
    // Solve for distance along the initial direction, including gravity.
    for (int I=0; I<5; ++I) Jet.Y = Delta.Y + Sag*std::min(Range*Range,Jet.Dot(Jet));
    return Jet.Unit();
}
}
