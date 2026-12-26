#pragma once
#include "StrandPlanCamp.h"

#include "StrandPlanSites.h"

namespace Strand::Plan
{
namespace WalkDetail
{
inline bool Deck(float X,float Z)
{
    return std::abs(Z-131.f)<=4.f && ((X>=-378.f && X<=-330.f) || (X>=-306.f && X<=-258.f));
}

struct FOpening
{
    FPoint Center, Tangent;
    float Half;

    FOpening(FPoint Anchor,float Width) : Half(Width)
    {
        if(Anchor.Z>150.f) { Center={Anchor.X,FrontZ}; Tangent={-1,0}; return; }      // the straight length before the north gate
        const float Angle=std::atan2(Anchor.Z/192.5f,Anchor.X/240.f);
        const float S=std::sin(Angle), C=std::cos(Angle);
        Center={240*C,192.5f*S};
        const float L=std::hypot(240*S,192.5f*C);
        Tangent={-240*S/L,192.5f*C/L};
    }
};

inline bool WallBlocks(float X,float Z)
{
    if (std::abs(WallGap(X,Z))>1.6f) return false;
    static const FOpening Gates[]={
        {Roads()[0].front(),3.2f},{Roads()[1].front(),3.2f},
        {Roads()[2].front(),3.2f},{Roads()[3].front(),2.f}
    };
    for (const auto& G:Gates)
    {
        const float DX=X-G.Center.X,DZ=Z-G.Center.Z;
        // The same tangent coordinate occurs on the opposite wall.
        if (DX*DX+DZ*DZ<25.f && std::abs(DX*G.Tangent.X+DZ*G.Tangent.Z)<=G.Half) return false;
    }
    return true;
}

inline const std::vector<PlotDetail::FBounds>& Houses()
{
    static const auto Bounds=[] {
        std::vector<PlotDetail::FBounds> Result;
        for (const auto& P:Plots()) Result.emplace_back(P);
        return Result;
    }();
    return Bounds;
}
}

// What the garrison has dug before this battle. In the siege a fire ditch 60 m before the north front, 1.7 m deep, whose bottom and
// lips lie on lines of the height grid, with the spoil thrown up on the town's side. The two field ways that the ladders come by
// still cross it on banked earth: down in the ditch the bearers would lose hold of the rails. In the open battle a bank behind the
// front, from which archers shoot over the wall, left out behind the gate and the two weak lengths.
enum class EWorks { None, Ditch, Bank };
inline thread_local EWorks Digging=EWorks::None;
inline float Works(float X,float Z)
{
    const float Wide=std::abs(X-20.f), Out=Z-FrontZ;
    if (Digging==EWorks::Ditch && Wide<66.f && Out>49.f && Out<67.f)
    {
        const float Ends=Landform::Sat((66.f-Wide)*.25f)*Landform::Sat((std::abs(Wide-38.f)-2.f)*.25f);
        return Ends*(.55f*std::max(0.f,1.f-std::abs(Out-54.f)*.25f)-1.7f*std::max(0.f,1.f-std::abs(Out-62.f)*.25f));
    }
    if (Digging==EWorks::Bank && Wide>16.f && Wide<78.f && Out<-1.1f && Out>-14.f)
        return 6.1f*Landform::Ease(7.f,12.f,std::abs(Wide-64.f))*Landform::Ease(16.f,21.f,Wide)*Landform::Ease(78.f,74.f,Wide)*Landform::Sat((14.f+Out)/6.5f);
    return 0.f;
}

// Cut small level plots into the keep hill. Blend the bank back into the
// slope outside the walls of each house, on the same surface as the walker.
inline float Surface(float X,float Z)
{
    const float Natural=Height(X,Z)+RiverBank(X,Z);
    const float Dug=Z>150.f && Z<270.f ? Works(X,Z) : 0.f;
    if (std::abs(X)>232 || std::abs(Z)>184) return Natural+Dug;
    float Weight=0.f,Delta=0.f;
    for (const auto& H:WalkDetail::Houses())
    {
        const float DX=X-H.X,DZ=Z-H.Z;
        if(std::abs(DX)>10 || std::abs(DZ)>10) continue;
        const float A=std::abs(DX*H.C-DZ*H.S)-H.W, B=std::abs(DX*H.S+DZ*H.C)-H.D;
        const float D=A>B?A:B;
        if(D<2.65f) { const float W=Landform::Ease(2.65f,-.2f,D); Weight+=W; Delta+=(Height(H.X,H.Z)-Natural)*W; }
    }
    float Grade=Natural+Delta/std::max(1.f,Weight);
    // Level the entire foundation through the first metre of each approach.
    // Split the cut and fill between the entrance and the centre on hills.
    for(auto P:{&SeptSite,&BadgerSite,&CaltropsSite,&StableSite,&ForgeSite,&ForgeWagon})
    {
        const float D=P->Margin(X,Z);
        if(D>=8.f) continue;
        const float Inset=P==&ForgeWagon || P==&StableSite?0.f:.55f*P->D;
        const float Pad=Height(P->X-Inset*P->S,P->Z-Inset*P->C);
        Grade=Landform::Blend(Grade,Pad,Landform::Ease(8.f,1.35f,D));
    }
    return Grade+Dug;
}

struct FFlight { FPoint A,B; };
inline const std::vector<FFlight>& Footway()
{
    static const std::vector<FFlight> Steps=[]{
        const FPoint P[]={{91,12.4f},{108.5f,17.25f},{126.5f,29.4f},{138.4f,38.1f}};
        std::vector<FFlight> Result;
        for(int I=0;I<3;++I)
        {
            FPoint A=P[I],B=P[I+1]; int N=I==0?3:I==1?4:3;
            auto At=[&](int J){ return FPoint{A.X+(B.X-A.X)*J/N,A.Z+(B.Z-A.Z)*J/N}; };
            for(int J=0;J<N;++J) Result.push_back({At(J),At(J+1)});
        }
        return Result;
    }();
    return Steps;
}

inline bool AtSteps(float X,float Z)
{
    if(Apron::Covers(X,Z,.35f)) return true;
    if(X>=89 && X<=141 && Z>=10 && Z<=41)
        for(const auto& F:Footway())
            if(PlotDetail::SegmentSq(X,Z,F.A,F.B)<2.56f) return true;
    return false;
}

// Sample the same diagonal as the one-metre terrain grid. On broken
// ground a curved height function can hover above the rendered triangle.
struct FBed {float H,DX,DZ;};
inline FBed StreetBed(float X,float Z)
{
    float I=std::floor(X),J=std::ceil(Z);
    const bool Other=(X-I)+(J-Z)>1;
    if(Other){ I+=1; J-=1; }
    const float Sign=Other?-1.f:1.f;
    const float H=Surface(I,J);
    const float DX=Sign*(Surface(I+Sign,J)-H),DZ=Sign*(H-Surface(I,J-Sign));
    return {H+DX*(X-I)+DZ*(Z-J),DX,DZ};
}

inline float WalkHeight(float X,float Z)
{
    if(Apron::Covers(X,Z)) return Apron::Tread(X,Z);
    if(X>=90 && X<=140 && Z>10 && Z<40) for(const auto& F:Footway())
    {
        const float DX=F.B.X-F.A.X,DZ=F.B.Z-F.A.Z,L=DX*DX+DZ*DZ;
        const float Along=((X-F.A.X)*DX+(Z-F.A.Z)*DZ)/L;
        if(Along>=0 && Along<=1 && PlotDetail::SegmentSq(X,Z,F.A,F.B)<.98f)
            return .135f+Landform::Blend(Height(F.A.X,F.A.Z),Height(F.B.X,F.B.Z),Along);
    }
    if(X>-198 && X<-56 && Z>3 && Z<98) return StreetBed(X,Z).H;
    return WalkDetail::Deck(X,Z) ? 4.f : Surface(X,Z);
}

inline bool Walkable(float X,float Z)
{
    if (CampBlocks(X,Z) || Furnishing::Blocks(X,Z) || WalkHeight(X,Z)<-.65f || WalkDetail::WallBlocks(X,Z)) return false;
    if (std::abs(X+272)<5.5f && std::abs(Z-190)<5.5f) return false;
    if (std::abs(X)>240 || std::abs(Z)>193.f) return true;
    if (MarketObstacle(X,Z) || SiteBlocks(X,Z)) return false;
    if (KeepBlocks(X,Z)) return false;
    for (const auto& H:WalkDetail::Houses())
    {
        const float DX=X-H.X,DZ=Z-H.Z;
        if (std::abs(DX)>H.W+H.D || std::abs(DZ)>H.W+H.D) continue;
        if (std::abs(DX*H.C-DZ*H.S)<=H.W && std::abs(DX*H.S+DZ*H.C)<=H.D) return false;
    }
    return true;
}

// Walk in small increments so running diagonally at a low frame rate
// cannot skip a narrow wall or signpost. Preserve sliding along facades.
inline FPoint WalkStep(FPoint From,FPoint Delta)
{
    const int N=1+int(std::hypot(Delta.X,Delta.Z)/.14f);
    for(int I=0;I<N;++I)
    {
        if(Walkable(From.X+Delta.X/N,From.Z)) From.X+=Delta.X/N;
        if(Walkable(From.X,From.Z+Delta.Z/N)) From.Z+=Delta.Z/N;
    }
    return From;
}

// Road-facing coordinates for two broken banks. Sample both ends and
// the centre so even a narrow crossing or a doorway interrupts the bank.
struct FBankSite
{
    FPoint Centre,Along;
    int Side;
    float Length;
};
inline const std::vector<FBankSite>& BankSites()
{
    static const auto Sites=[]{
        std::vector<FBankSite> Result;
        const auto& R=Roads()[2];
        for(std::size_t I=1;I<R.size();++I)
        {
            const auto A=R[I-1],B=R[I];
            const float L=std::hypot(B.X-A.X,B.Z-A.Z);
            const FPoint T{(B.X-A.X)/L,(B.Z-A.Z)/L};
            for(int S:{-1,1})
                for(float D=S>0?1.7f:2.5f;D<L-1.25f;D+=1.85f)
                {
                    const float W=S*(2.73f+.14f*std::sin(.62f*D+S));
                    const FPoint P{A.X+D*T.X-W*T.Z,A.Z+D*T.Z+W*T.X};
                    if(RiverBank(P.X,P.Z)<.08f) continue;
                    const float Len=2.08f+.10f*std::cos(.56f*P.X+S);
                    bool Free=true;
                    for(float J:{-.5f,-.25f,0.f,.25f,.5f})
                    {
                        const float X=P.X+J*Len*T.X,Z=P.Z+J*Len*T.Z;
                        if(Lanes(X,Z).Verge()<.55f || !Walkable(X,Z)) Free=false;
                    }
                    if(Free) Result.push_back({P,T,S,Len});
                }
        }
        return Result;
    }();
    return Sites;
}
}
