// The two armies around the siege. FSiege gives some 1,200 men their parts by name: the ladders, the ram, the mounted centre, the gate yard.
// Everybody else stands here. The story tells each company where to go as the day turns, and its captain does the rest by the rules of the open battle.
#include "StrandSiege.h"
#include <algorithm>
#include <cmath>

namespace Strand {
namespace {
constexpr float HalfTurn=3.14159265f, RampartZ=633, TowerDeck=12.1f;
// Free ground in the town, in the order in which it is filled: along the High Street to the market, then the gardens and courts farther out.
constexpr float Yards[][2]={{-46,693},{22,705},{-30,705},{22,789},{-46,753},{-46,773},{38,693},{-66,705},{58,701},{-78,845},{-50,857},{30,877},{-78,761},{-94,697},{98,745},{-118,665},{-166,789},{90,657},{-158,809},{106,841}};
FVec Stood(float X,float Z) { return {X,HeightAt(X,Z),Z}; }
float Lanes(int N,int Of,float Lo,float Hi) { return Of<2 ? (Lo+Hi)*.5f : Lo+(Hi-Lo)*(N+.5f)/Of; }
}

// Draws up everybody who has no part in the story.
void FSiege::Array()
{
    Corps.assign(B.Companies.size(),{});
    FDice Dice(uint32_t(B.Rand.Next()*1e6f)+1u);
    const int From[2]={870,B.Initial[0]+330};
    // The last company with men in the story keeps only those. The others join the next one.
    for(int S=0;S<2;++S)
    {
        const int K=B.Company[From[S]]; FCompany& U=B.Companies[K]; FCompany& Next=B.Companies[K+1];
        if(const int Told=From[S]-U.First; Told>0)
        {
            for(int I=From[S];I<U.First+U.Men;++I) B.Company[I]=K+1;
            Next.Men+=U.Men-Told; Next.Alive=Next.Men; Next.First=From[S]; U.Men=U.Alive=Told;
            for(int M=0;M<Next.Men;++M) B.Slot[Next.First+M]=M;
        }
        for(int I=0;I<int(B.Companies.size());++I) if(B.Companies[I].Side==S && B.Companies[I].First<From[S]) B.Companies[I].bTold=true;
    }
    // Who goes where. Foot come first in each army, then the bowmen.
    std::array<std::vector<int>,2> Foot, Bows;
    for(int I=0;I<int(B.Companies.size());++I) if(!B.Companies[I].bTold) (B.Companies[I].Arm==Bow?Bows:Foot)[B.Companies[I].Side].push_back(I);
    auto Send=[&](int Id,ECorps Kind,float X,float Z,int Row){ Corps[Id]={Kind,X,Z,Row}; };
    const int Hosts=int(Foot[0].size()), West=Hosts*24/100, East=Hosts*34/100, Held=Hosts/12;
    for(int N=0;N<Hosts;++N)
    {
        const int Id=Foot[0][N];
        if(N<West) Send(Id,ECorps::Wing,Lanes(N%3,3,-166,-82),450-float(N/3)*23,N/3);
        else if(N<West+East) { const int K=N-West; Send(Id,ECorps::Wing,Lanes(K%5,5,92,206),462-float(K/5)*23,K/5); }
        else if(N<Hosts-Held) { const int K=N-West-East; Send(Id,ECorps::Centre,Lanes(K%6,6,-84,84),384-float(K/6)*22,K/6); }
        else Send(Id,ECorps::Camp,Lanes(N-Hosts+Held,Held,8,96),404,0);
    }
    for(int N=0;N<int(Bows[0].size());++N)
        if(N%3==2) Send(Bows[0][N],ECorps::Centre,Lanes(N/3%5,5,-70,70),302+float(N/15)*12,4);
        else Send(Bows[0][N],ECorps::Wing,N%3 ? Lanes(N/3%4,4,100,200) : Lanes(N/3%3,3,-190,-90),330-float(N/12)*20,5);
    const int Green=int(Foot[1].size()), Out=Green*58/100, Left=Out*44/100;
    for(int N=0;N<Green;++N)
    {
        const int Id=Foot[1][N];
        if(N<Left) Send(Id,ECorps::Wing,Lanes(N%3,3,-168,-80),552+float(N/3)*17,N/3);
        else if(N<Out) { const int K=N-Left; Send(Id,ECorps::Wing,Lanes(K%5,5,86,206),556+float(K/5)*17,K/5); }
        else { const auto& P=Yards[(N-Out)%std::size(Yards)]; Send(Id,ECorps::Town,P[0],P[1],(N-Out)/int(std::size(Yards))); }
    }
    for(int N=0;N<int(Bows[1].size());++N)
        if(N<2) Send(Bows[1][N],ECorps::OnWall,N ? 72.f : -72.f,RampartZ,0);
        else if(N<6) Send(Bows[1][N],ECorps::Wing,N%2 ? (N<4 ? 110.f : 175.f) : (N<4 ? -96.f : -144.f),616,4);
        else { const int K=N-6; const float X=(K%2?1.f:-1.f)*(48.f+27.f*float(K/2)); Send(Bows[1][N],ECorps::UnderWall,X,std::max(651.f,Town::WallZ(X)+18),0); }

    std::vector<FVec> Moved;
    for(int S=0;S<2;++S)
    {
        std::vector<FStation> Stand; std::vector<int> Who; std::vector<std::vector<FPlace>> Places;
        for(int Id=0;Id<int(B.Companies.size());++Id)
        {
            FCompany& U=B.Companies[Id]; if(U.Side!=S || U.bTold) continue;
            const FCorps& C=Corps[Id]; const bool bField=C.Kind==ECorps::Wing || C.Kind==ECorps::Centre;
            Places.push_back(StandIn({U.Men,U.Drill,U.Arm==Bow,uint32_t(Dice.Next()*1e6f)})); U.HalfWide=HalfWidth(Places.back());
            Stand.push_back({C.X,C.Z,S?HalfTurn:0.f,U.HalfWide+.5f,U.Men*1.8f/(2*U.HalfWide),C.Row,!bField}); Who.push_back(Id);
        }
        Loosen(Stand,Dice,.55f);
        for(size_t K=0;K<Who.size();++K)
        {
            const int Id=Who[K]; FCompany& U=B.Companies[Id]; FCorps& C=Corps[Id];
            // The wings keep clear of the ladder lanes, and in the west of the road that the ram takes.
            C.X=std::clamp(Stand[K].X,-204.f,204.f); C.Z=std::max(300.f,Stand[K].Z);
            if(C.Kind==ECorps::Wing) C.X=std::copysign(std::max(std::abs(C.X),70.f+U.HalfWide),C.X);
            if(C.Kind==ECorps::Wing && C.X<0) C.X=std::max(C.X,U.HalfWide-172.f);
            U.Yaw=Stand[K].Yaw; U.SinYaw=std::sin(U.Yaw); U.CosYaw=std::cos(U.Yaw);
            U.X=U.GoalX=U.DestX=U.PostX=C.X; U.Z=U.GoalZ=U.DestZ=U.PostZ=C.Z; U.PostYaw=U.Yaw; U.Delay=Dice.Next()*2;
            U.Line=C.Kind==ECorps::OnWall || C.Kind==ECorps::UnderWall ? AtWalls : S ? InMarket : InField;
            U.Front=7; for(const auto& Q:Places[K]) U.Front=std::max(U.Front,Q.Ahead);
            for(int M=0;M<U.Men;++M)
            {
                const int I=U.First+M; B.PlaceRight[I]=Places[K][M].Right; B.PlaceAhead[I]=Places[K][M].Ahead;
                float X,Z; B.SlotOf(U,I,X,Z);
                // A tent, a house or a tree stands where he would: he takes the nearest free ground that nobody has taken.
                for(int T=0;T<240;++T)
                {
                    const float Far=.42f*std::sqrt(float(T)), Way=2.39996f*T, TryX=X+Far*std::cos(Way), TryZ=Z+Far*std::sin(Way);
                    float GoX=TryX, GoZ=TryZ;
                    if(Ground::Clear(GoX,GoZ,.4f) || Town::Push(GoX,GoZ,.45f,0)) continue;
                    if(T && std::any_of(Moved.begin(),Moved.end(),[&](const FVec& P){ return std::hypot(P.X-TryX,P.Z-TryZ)<.55f; })) continue;
                    if(T) { X=TryX; Z=TryZ; Moved.push_back({X,0,Z}); }
                    break;
                }
                X=std::clamp(X,-232.f,232.f); Z=std::max(Z,291.f+B.Seed[I]*3);
                Homes[I]=Stood(X,Z); B.X[I]=X; B.Z[I]=Z; B.Y[I]=Homes[I].Y; B.Yaw[I]=U.Yaw+(B.Seed[I]-.5f)*.3f;
            }
        }
    }
    // Two companies of bowmen stand on the walk and on the roofs of the towers, clear of the ladders and of the engine.
    std::vector<FVec> Spots[2];
    for(const Town::FPiece& T:Town::Pieces())
    {      // the scorpions have the two towers nearest to the gate
        if(T.Kind!=Town::Tower || T.Look || std::abs(T.X)<80 || (T.Z>710 && std::abs(T.X-RamDoor.X)>8)) continue;
        const float Deck=T.Y+TowerDeck*T.Tall; auto& P=Spots[T.X>0]; P.push_back({T.X,Deck,T.Z});
        for(int K=0;K<13;++K) { const float A=K*2*HalfTurn/13+Dice.Next()*.3f; P.push_back({T.X+3.1f*std::sin(A),Deck,T.Z+3.1f*std::cos(A)}); }
    }
    for(int S:{-1,1}) for(int Row=0;Row<3;++Row) for(float X=16;X<70;X+=1.05f)
    {
        const float A=S*(X+Dice.Around(.25f)+(Row&1)*.5f), Z=634.1f+Row*1.25f+Dice.Around(.3f);
        if(std::abs(X-38)<4.5f || (S>0 && std::abs(X-50)<5) || (S<0 && X<22) || (Row==2 && std::abs(X-27)<4)) continue;
        Spots[S>0].push_back({A,Town::WalkY,Z});
    }
    for(int Id=0;Id<int(Corps.size());++Id) if(Corps[Id].Kind==ECorps::OnWall)
    {
        const FCompany& U=B.Companies[Id]; const auto& P=Spots[U.PostX>0];
        for(int M=0;M<U.Men && M<int(P.size());++M)
        {
            const int I=U.First+M; Homes[I]=P[M]; B.X[I]=P[M].X; B.Y[I]=P[M].Y; B.Z[I]=P[M].Z;
            Feet[I].Deck=std::abs(P[M].X)>75 ? EDeck::Post : EDeck::Walk;
        }
        for(int M=int(P.size());M<U.Men;++M)
        {      // the rest stand ready behind the wall
            const int I=U.First+M,K=M-int(P.size()); float X=(U.PostX>0?1.f:-1.f)*(44+(K%14)*1.5f)+Dice.Around(.3f),Z=644.f+float(K/14)*1.6f+Dice.Around(.3f);
            for(int T=0;T<4 && Town::Push(X,Z,.4f,0);++T) {}
            B.X[I]=X; B.Z[I]=Z; B.Y[I]=HeightAt(X,Z); Homes[I]={X,B.Y[I],Z};
        }
    }
}

// Where a company should be now. Its captain goes there, and fights whoever comes within Leash of it.
void FSiege::Order(int Id)
{
    FCompany& U=B.Companies[Id]; const FCorps& C=Corps[Id]; const bool bWest=C.X<0;
    U.Stride=U.Side ? 2.3f : 3.1f; U.PostYaw=U.Side ? HalfTurn : 0; U.PostX=C.X; U.PostZ=C.Z; U.bPost=false;
    if(Id%15==0 || !Afield[0]) { Afield={}; for(const FCompany& V:B.Companies) if(!V.bTold && V.State<EState::Rout && !V.Zone && std::abs(V.X)>62) Afield[V.Side*2+(V.X>0)]+=V.Counted; }
    const bool bEntry=Broken && (Stage>6 || Age>9);
    if(C.Kind==ECorps::OnWall || C.Kind==ECorps::UnderWall) { U.bPost=true; U.Leash=4; return; }
    if(U.Side)
    {
        if(C.Kind==ECorps::Town)
        {      // once the doors are down they close in on the square
            U.Leash=Stage<6 ? 20 : Stage<8 ? 48 : 75;
            if(Stage>=6) { U.PostX=C.X+(Market.X-C.X)*.3f; U.PostZ=C.Z+(Market.Z-C.Z)*.3f; }
            return;
        }
        // the wings keep the attackers off the walls, and press after them when they turn for home
        U.Leash=Stage<3 ? 46 : 72; if(Stage==9 && Age>4) { U.PostZ=std::max(470.f,C.Z-90); U.Leash=90; }
        return;
    }
    if(Stage==9)
    {
        if(U.PostZ!=C.Z || !U.bFalling) U.bFalling=std::hypot(U.X-C.X,U.Z-C.Z)>30;
        U.Leash=26; return;
    }
    if(Stage==1) { U.Leash=30; return; }
    if(C.Kind==ECorps::Camp) { U.Leash=40; if(Stage>=8) { U.PostZ=470; U.PostX=C.X*.8f; } return; }
    const bool bClear=Afield[2+!bWest]<260;      // nobody left to fight on his side of the field
    if(U.Arm==Bow)
    {
        U.Leash=30; U.PostZ=C.Kind==ECorps::Wing ? 505.f-C.Row*3 : 520.f; if(C.Kind==ECorps::Centre) U.PostX=C.X*.8f;
        return;
    }
    if(bEntry && (C.Kind==ECorps::Centre || bClear))
    {      // through the arch and out into the streets on both sides of the square
        const auto& P=Yards[(Id*5)%12]; U.PostX=P[0]; U.PostZ=P[1]; U.Leash=60; U.Stride=3.9f; return;
    }
    if(C.Kind==ECorps::Wing) { U.PostZ=bClear ? 588.f-C.Row*14 : 560; U.Leash=95; return; }
    // the centre waits behind the burning ditch, clear of the lane that the horse will take
    U.Leash=40; U.PostZ=540-C.Row*21.f; U.PostX=std::copysign(std::max(std::abs(C.X),11.f+U.HalfWide),C.X);
}

// What the turns of the day do to people's hearts.
void FSiege::Hearten(int To)
{
    const float Blacks=To==6?.2f:To==8?-.22f:To==9?-.12f:0.f, Greens=To==6?-.05f:To==8?.14f:0.f;
    for(FCompany& U:B.Companies) if(!U.bTold && U.State<EState::Rout) U.Morale=std::clamp(U.Morale+(U.Side?Greens:Blacks),.12f,1.f);
}
}
