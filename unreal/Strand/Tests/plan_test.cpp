#include "StrandPlanVerges.h"
#include "StrandPlanStreets.h"
#include "StrandPlanVillage.h"
#include <cstdio>

using namespace Strand::Plan;
#define CHECK(x) do { if (!(x)) { std::printf("FAIL line %d: %s\n",__LINE__,#x);return 1; } } while(0)

static bool Traverse(FPoint A,FPoint B,bool OnStreet)
{
    const int Count=int(std::hypot(B.X-A.X,B.Z-A.Z)*10)+1;
    for (int I=0;I<=Count;++I)
    {
        float T=float(I)/Count, X=A.X+(B.X-A.X)*T, Z=A.Z+(B.Z-A.Z)*T;
        if (!Walkable(X,Z) || (OnStreet && Street(X,Z)>.001f))
        {
            std::printf("Blocked at %.3f, %.3f\n",X,Z);
            return false;
        }
    }
    return true;
}

int main()
{
    const auto Lots=Plots();
    std::printf("Lots %zu\n",Lots.size());
    CHECK(Lots.size()==353 && Roads().size()==21 && CourtWays().size()==9);
    int Neighbours=0,Walkers=0;
    for(const auto& R:Errands())
    {
        Walkers+=R.Count;
        for(float D=0;D<R.Distance.back();D+=.18f)
        {
            auto P=R.Sample(D);
            for(auto Q:{FPoint{.28f,0},FPoint{-.28f,0},FPoint{0,.28f},FPoint{0,-.28f}})
                if(!Walkable(P.X+Q.X,P.Z+Q.Z))
                { std::printf("Obstructed errand %.2f %.2f\n",P.X,P.Z); return 1; }
        }
    }
    CHECK(Walkers==60);
    int Trades[3]={};
    for(auto P:Porches())
    {
        CHECK(P.House>=0 && P.House<int(Lots.size()) && P.Kind>=0 && P.Kind<3);
        ++Trades[P.Kind];
        auto B=PorchDetail::Body(P,PlotDetail::FBounds(Lots[P.House]));
        CHECK(!Walkable(B.X,B.Z));
        for(int I=0;I<int(Lots.size());++I) if(I!=P.House)
            CHECK(PlotDetail::Gap(B,PlotDetail::FBounds(Lots[I]))>=.43f);
    }
    for(int N:Trades) CHECK(N>=6);
    int ConeCount=0,Lofts=0,Shops=0;
    for(const auto& P:Lots) if(auto* F=DistrictHouse(P.Kind,P.Look,P.X,P.Z))
    {
        ConeCount+=F==&ConeRow; Lofts+=F==&Lodging; Shops+=F==&Loggia;
        for(const auto& Q:Porches()) CHECK(&Lots[Q.House]!=&P);
    }
    std::printf("Upper ward %d cone houses, %d lodgings, %d loggias\n",ConeCount,Lofts,Shops);
    CHECK(ConeCount>=5 && Lofts>=3 && Shops>=4);
    for(int I=12;I<72;++I)
    {
        auto P=Meeting(I);
        CHECK(Walkable(P.X,P.Z) && std::abs(P.Z)>1.4f);
        for(int J=12;J<I;++J)
        {
            auto Q=Meeting(J);
            CHECK(std::hypot(P.X-Q.X,P.Z-Q.Z)>.8f);
        }
    }
    for(auto P:Workers)
        if(!Walkable(P.X,P.Z)) {std::printf("Worker blocked %.2f %.2f\n",P.X,P.Z);return 1;}
    std::printf("Errands %d, workers %zu, shops %zu\n",Walkers,std::size(Workers),Porches().size());
    float Gap=999.f;
    int Counts[6][2]={};
    for (const auto& P:Lots)
    {
        CHECK(P.Kind>=0 && P.Kind<6 && P.Look>=0 && P.Look<2);
        ++Counts[P.Kind][P.Look];
        const PlotDetail::FBounds B(P);
        CHECK(!Walkable(P.X,P.Z));
        CHECK(!Walkable(P.X+.97f*(B.C*B.W+B.S*B.D),P.Z+.97f*(B.C*B.D-B.S*B.W)));
        CHECK(!PlotDetail::Reserved(B));
        CHECK(std::hypot((P.X+5)/171.f,(P.Z+3)/137.f)<=1.f);
        float Near=1.e6f;
        for (const auto& Q:Lots) if (&Q!=&P)
        {
            const float D=PlotDetail::Gap(B,PlotDetail::FBounds(Q));
            if (D<Gap) Gap=D;
            Near=std::min(Near,D);
        }
        if(Near<1.35f) ++Neighbours;
    }
    std::printf("Homes within 1.35 m of neighbour %d\n",Neighbours);
    CHECK(Gap>=.55f && Neighbours>200);
    for (const auto& Pair:Counts) CHECK(Pair[0] && Pair[1]);
    for (int I=0;I<5;++I)
    {
        const auto& R=Roads()[I];
        for (std::size_t J=1;J<R.size();++J) CHECK(Traverse(R[J-1],R[J],true));
        if (I==4) continue;
        const FPoint A=R.front();
        const float T=std::atan2(A.Z/192.5f,A.X/240.f);
        const float C=std::cos(T),S=std::sin(T), L=std::hypot(240*S,192.5f*C);
        const float X=240*C,Z=192.5f*S;
        CHECK(Traverse({X*1.04f,Z*1.04f},A,false));
        for (int Side:{-1,1})
        {
            const float W=I==3 ? 2.f : 3.2f;
            for (float D:{W-.05f,W+.05f})
                CHECK(Walkable(X-Side*D*240*S/L,Z+Side*D*192.5f*C/L)==(D<W));
        }
    }
    // All mapped streets must meet their intended surface. Sample both the
    // centre and the working width so the routes can actually be used.
    int Streets=0;
    for(const auto& R:Roads())
    {
        const bool Main=Streets<2 || Streets==4;
        const bool Cart=Streets==2 || (Streets>=5 && Streets<=9);
        const float Width=Main?1.8f:Cart?1.36f:.62f;
        for(std::size_t J=1;J<R.size();++J)
        {
            FPoint A=R[J-1],B=R[J];
            float X=B.X-A.X,Z=B.Z-A.Z,L=std::hypot(X,Z);
            const int N=int(std::ceil(4*L));
            for(int I=0;I<=N;++I)
            {
                float T=float(I)/N,U=A.X+X*T,V=A.Z+Z*T;
                auto D=Lanes(U,V);
                CHECK((Main?D.High:Cart?D.Cart:D.Foot)<.001f);
                for(int S:{-1,0,1}) if(!Walkable(U+S*Width*Z/L,V-S*Width*X/L)) {std::printf("Blocked shoulder %d at %f %f\n",Streets,U,V);return 1;}
            }
        }
        ++Streets;
    }
    int Banks[2]={};
    for(const auto& B:BankSites())
    {
        ++Banks[B.Side>0];
        auto P=B.Centre;
        auto Bed=StreetBed(P.X,P.Z);
        CHECK(std::abs(Bed.H-WalkHeight(P.X,P.Z))<.001f);
        CHECK(std::hypot(Bed.DX,Bed.DZ)<.3f);
        for(int I=-10;I<=10;++I)
            CHECK(Lanes(P.X+B.Length*B.Along.X*I/20,P.Z+B.Length*B.Along.Z*I/20).Verge()>.5f);
    }
    CHECK(Banks[0]>0 && Banks[1]>0);
    std::printf("River bank sites %d and %d, path clearance and ground contact passed.\n",Banks[0],Banks[1]);
    int Pieces[int(EVerge::Count)]={};
    for(const auto& M:Roadside())
    {
        ++Pieces[int(M.Kind)];
        CHECK(TurfScale(M.P.X,M.P.Z)==0);
        CHECK(M.Scale>0 && std::isfinite(M.Base.H));
        if(M.Kind==EVerge::Thorn || M.Kind==EVerge::Roots) CHECK(!Walkable(M.P.X,M.P.Z));
        if(M.Kind==EVerge::BankA || M.Kind==EVerge::BankB || M.Kind==EVerge::Tuft)
        {
            CHECK(Walkable(M.P.X,M.P.Z));
            auto Front=M.At(0,.3f);
            CHECK(Lanes(Front.X,Front.Z).Cart<Lanes(M.P.X,M.P.Z).Cart);
        }
        for(int I=-10;I<=10;++I) for(int J=-5;J<=5;++J)
        {
            const float U=M.HalfLength*I/10,V=M.HalfDepth*J/5;
            auto P=M.At(U,V);
            CHECK(!AtSteps(P.X,P.Z) && Lanes(P.X,P.Z).Verge()>0);
            CHECK(M.Gap(U,V)<.059f*M.Scale);
        }
    }
    for(int N:Pieces) CHECK(N>0);
    CHECK(Pieces[int(EVerge::Thorn)]==int(sizeof(Thorns)/sizeof(Thorns[0])));
    std::printf("All six verge types, %zu placements checked for clearance and contact.\n",Roadside().size());
    int Connected=0;
    for(const auto& House:Lots)
    {
        const PlotDetail::FBounds B(House);
        if(Lanes(B.X-B.S*B.D,B.Z-B.C*B.D).Verge()<=.01f) ++Connected;
    }
    std::printf("%d streets, %d doorstep links, %zu court routes\n",Streets,Connected,CourtWays().size());
    CHECK(Connected==int(Lots.size()));
    for(const auto& R:CourtWays()) for(std::size_t J=1;J<R.size();++J)
    {
        const auto A=R[J-1],B=R[J];
        const float U=B.X-A.X,V=B.Z-A.Z,L=std::hypot(U,V);
        for(float S:{-.5f,0.f,.5f})
        {
            const float X=V*S/L,Z=-U*S/L;
            CHECK(Traverse({A.X+X,A.Z+Z},{B.X+X,B.Z+Z},false));
        }
        CHECK(Lanes(R[J].X,R[J].Z).Verge()<=-.8f);
    }
    // Keep the ascent fit for a cart, including the last bend at the door.
    const auto& StreetUp=Roads()[4];
    float Grade=0;
    for(std::size_t I=1;I<StreetUp.size();++I)
    {
        const FPoint A=StreetUp[I-1], B=StreetUp[I];
        const float Run=std::hypot(B.X-A.X,B.Z-A.Z);
        const int N=int(std::ceil(Run*4));
        float Last=Surface(A.X,A.Z);
        for (int J=1;J<=N;++J)
        {
            float H=Surface(A.X+(B.X-A.X)*J/N,A.Z+(B.Z-A.Z)*J/N);
            Grade=std::max(Grade,std::abs(H-Last)*N/Run);
            Last=H;
        }
    }
    CHECK(Grade<.14f);
    CHECK(WatchTowers().size()==22);
    for(const auto& T:WatchTowers())
    {
        CHECK(!Walkable(T.X,T.Z));
        CHECK(!Walkable(T.X+3.8f,T.Z) && !Walkable(T.X-3.8f,T.Z));
    }
    for(const auto& T:Scarps) CHECK(!Walkable(T.X,T.Z));
    for(float Offset:{-5.3f,-3.f,-1.2f,0.f,1.2f,3.f,5.3f})
    {
        float Last=KeepLevel+.032f;
        for(int I=0;I<336;++I)
        {
            const float D=I*.05f;
            const float X=Apron::TopX-D*Apron::S+Offset*Apron::C;
            const float Z=Apron::TopZ-D*Apron::C-Offset*Apron::S;
            CHECK(Apron::Covers(X,Z) && Walkable(X,Z));
            float H=WalkHeight(X,Z);
            CHECK(H>=StreetBed(X,Z).H-.01f && H<=Last+.002f);
            CHECK(Last-H<=(std::abs(Offset)<1.67f?.007f:.131f));
            Last=H;
        }
    }
    std::printf("Keep apron, seven tracks, %zu watchtowers and %zu ledges checked.\n",
        WatchTowers().size(),std::size(Scarps));
    for(float X:{-24.f,24.f}) for(float Z:{-20.f,20.f})
        CHECK(std::abs(Surface(192+X,48+Z)-KeepLevel)<.02f);
    for(const auto& T:Footway())
    {
        CHECK(Traverse(T.A,T.B,false));
        const float Rise=Height(T.B.X,T.B.Z)-Height(T.A.X,T.A.Z);
        CHECK(Rise>.35f && Rise<1.1f);
    }
    // The army now sees the north gate across a gently graded field.
    for(int X=-120;X<=120;X+=20) for(int Z=220;Z<=480;Z+=10)
        CHECK(Height(X,Z)<GateLevel+7 && std::abs(Height(X,Z)-Height(X,Z+1))<.25f);
    CHECK(Height(304,-265)-Height(200,-440)>9.f);
    std::printf("Keep %.1f m above square, steepest grade %.1f%%, %zu stair sections\n",
                KeepLevel-Height(0,0),Grade*100,Footway().size());
    // Count transitions around the complete wall, including the far side of each gate.
    int Openings=0;
    bool Prev=false;
    for (int K=0;K<20000;++K)
    {
        const float T=6.283185307f*K/20000;
        bool Here=Walkable(240*std::cos(T),192.5f*std::sin(T));
        if (Here && !Prev) ++Openings;
        Prev=Here;
    }
    CHECK(Openings==4);
    CHECK(!Walkable(241.59f,0) && Walkable(241.61f,0));
    CHECK(!Walkable(238.41f,0) && Walkable(238.39f,0));
    CHECK(!Walkable(192,48) && !Walkable(177,48) && !Walkable(175,48) && Walkable(173,48));
    CHECK(Traverse(StreetUp.back(),{180,45.7f},false));
    CHECK(!Walkable(182,46) && !Walkable(176,49));
    for(auto P:PlotDetail::Greens) if(StreetTree(P)) CHECK(!Walkable(P.X,P.Z));
    for (auto P:{FPoint{-42,46},FPoint{-70,-48},FPoint{80,-35},FPoint{147.5f,79},FPoint{135,71},BadgerSign,CaltropsSign})
        CHECK(!Walkable(P.X,P.Z));
    // The angled inn protrudes outside its old square near the corners.
    CHECK(!Walkable(85.38f,-32) && Walkable(75.5f,-30.5f));
    for(const auto& R:RetainingWalls())
        CHECK(!Walkable((R.A.X+R.B.X)/2,(R.A.Z+R.B.Z)/2));
    for(float X:{-1.f,0.f,1.f}) CHECK(Traverse({X,-138},{X,-150},false));
    for(float S:{-1.f,1.f})
    {
        CHECK(!Walkable(3*S,-140) && !Walkable(5.6f*S,-146) && !Walkable(4*S,-151));
        CHECK(WalkStep({3*S,-139.1f},{0,-2}).Z>-140);
        CHECK(!Walkable(2*S,-146) && !Walkable(2*S,-141.4f));
        CHECK(Traverse({1.65f*S,-139},{1.65f*S,-150.8f},false));
    }
    CHECK(!Walkable(0,-151.4f) && Walkable(0,-146));
    CHECK(Traverse(CourtWays()[2].back(),{76.25f,-34},false));
    CHECK(!Walkable(76.6f,-34.1f) && !Walkable(76,-35.2f));
    CHECK(WalkStep({0,-139},{0,-7}).Z<-145.95f);
    CHECK(WalkStep({-73,-41},{0,-2}).Z>-42);
    const auto Smith=CourtWays()[7].back();
    CHECK(ForgeSite.Margin(Smith.X,Smith.Z)>.25f && ForgeSite.Margin(Smith.X,Smith.Z)<.65f);
    CHECK(std::abs(Surface(Smith.X,Smith.Z)-Surface(ForgeSite.X,ForgeSite.Z))<.02f);
    for(int E:{-1,1}) for(int N:{-1,1})
    {
        CHECK(SiteBlocks(SeptSite.X+E*2.94f,SeptSite.Z+N*2.94f));
        CHECK(!SiteBlocks(SeptSite.X+E*3.78f,SeptSite.Z+N*3.78f));
        CHECK(SiteBlocks(SeptSite.X+E*4.02f,SeptSite.Z+N*1.9f));
    }
    int Court=0;
    for(auto P:{&SeptSite,&BadgerSite,&CaltropsSite,&StableSite})
    {
        auto A=CourtWays()[Court++].back();
        CHECK(std::abs(Surface(A.X,A.Z)-Surface(P->X,P->Z))<.02f);
    }
    std::printf("All streets and courts clear on centre and both sides. Stable aisle, walls, steps and thresholds passed.\n");
    for (int X=-46;X<=46;++X) for (int Z=-12;Z<=12;++Z)
        CHECK(Street(float(X),float(Z))==0 && Walkable(float(X),float(Z))!=(MarketObstacle(float(X),float(Z)) || Strand::Furnishing::Blocks(float(X),float(Z))));
    for(const auto& P:Strand::Furnishing::Survey) CHECK(!Walkable(P.X,P.Z));
    CHECK(!Walkable(6,-7) && !Walkable(-40,6.7f) && Walkable(0,0));
    CHECK(!Walkable(-272,190) && Walkable(-272,181));
    CHECK(RiverX(131)==-318 && RiverX(190)==-326);
    CHECK(Walkable(-560,-25) && Walkable(-205,520));
    CHECK(!Walkable(-326,190) && !Walkable(-318,131));
    CHECK(!Walkable(-333,126.9f) && !Walkable(-303,135.1f));
    CHECK(Traverse({-378,131},{-330,131},false) && Traverse({-306,131},{-258,131},false));
    CHECK(WalkHeight(-330,127)==4 && WalkHeight(-306,135)==4);
    CHECK(!Walkable(-329.9f,131) && !Walkable(-306.1f,131));
    std::printf("%zu houses, %.3f m minimum gap, %d entrances, all five walks clear\n",Lots.size(),Gap,Openings);
    return 0;
}
