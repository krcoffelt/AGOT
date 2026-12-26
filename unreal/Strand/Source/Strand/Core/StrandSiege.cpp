#include "StrandSiege.h"
#include "StrandGround.h"
#include "StrandPlace.h"
#include "StrandPlanVillage.h"
#include "StrandClimb.h"
#include <algorithm>
#include <cmath>
#include <cstdio>

namespace Strand {
namespace {
float Sat(float V) { return std::clamp(V,0.f,1.f); }
float Dist(float X,float Z,float A,float C) { return std::hypot(A-X,C-Z); }
float Range(FVec A,FVec D) { return Dist(A.X,A.Z,D.X,D.Z); }
FVec At(const FBattle& B,int I) { return {B.X[I],B.Y[I],B.Z[I]}; }
FVec Floor(float X,float Z) { return {X,HeightAt(X,Z),Z}; }
bool Live(const FBattle& B,int I) { return !B.Out[I] && B.Dead[I]<=0 && !B.Aloft(I); }
float WallFront(float X) { return Town::OnWalk(X,633) ? 633.f : 637.f; }
bool Inside(float X,float Z,float A,float C,float W,float D) { return std::abs(X-A)<W && std::abs(Z-C)<D; }
struct FBox {float X,Z,W,D,Low,High;};
constexpr FBox CoverBoxes[]={
    {-33,538,3,.38f,0,2.4f},{33,550,3,.38f,0,2.55f},
    {0,634,3.6f,3.2f,19,24},{-18,633,2,1.3f,14.8f,19},{RamDoor.X,RamDoor.Z,1.4f,2.3f,13.8f,19}
};
constexpr FBox Barricade{Barrier.X,Barrier.Z,3,.65f,11,14}, Heap{Frontage.X,Frontage.Z,3,2,11,14.2f};
bool Slab(const FBox& Box,FVec P,FVec V,float& Hit)
{
    float T=0, End=1;
    auto Cut=[&](float X,float D,float A,float Z)
    {
        if(std::abs(D)<.00001f) return X>=A && X<=Z;
        float U=(A-X)/D,W=(Z-X)/D;
        T=std::max(T,std::min(U,W)); End=std::min(End,std::max(U,W));
        return T<=End;
    };
    if(Cut(P.X,V.X,Box.X-Box.W,Box.X+Box.W) && Cut(P.Z,V.Z,Box.Z-Box.D,Box.Z+Box.D)
        && Cut(P.Y,V.Y,Box.Low,Box.High)) { Hit=std::min(Hit,T); return true; }
    return false;
}
void PushBox(float& X,float& Z,const FBox& A)
{
    float U=X-A.X,V=Z-A.Z, DX=A.W+.39f-std::abs(U),DZ=A.D+.39f-std::abs(V);
    if(DX<=0 || DZ<=0) return;
    if(DX<DZ) X+=std::copysign(DX,U); else Z+=std::copysign(DZ,V);
}
}
const FHero& SiegeHero(int Index)
{
    static const auto Cast=[](){
        auto H=Heroes;
        H[0].Text="Lead the Winter Wolves up the west ladder. Find another way out when the streets burn.";
        H[1].Text="Protect the ram or ride with the centre when the main doors fall.";
        H[2].Text="Suppress the fire crews and keep a gap open for the second wave.";
        H[3].Text="Scout the walls, burn the timber and breach the doors. Cover the return through the smoke.";
        H[4].Text="Hold the parapet, delay the gate crew and evacuate the square.";
        H[5].Text="Hold the side gate or brace against the mounted charge.";
        H[6].Text="Fire from the walk or take the engine and ration its bolts.";
        H[7]=H[4]; H[7].Name=Heroes[7].Name; H[7].Role="Grounded rider";
        H[7].Text="Fight on foot. Take up a shield and guide the families to the sept.";
        return H;
    }();
    return Cast[Index];
}
FSiege::FSiege(FBattle& Battle,int Index,FDragon* A,FDragon* R) : B(Battle),Side(Index/4),Hero(Index)
{
    B.Story=this; B.OpenNow=0; B.bGateShut=true;
    Mount[0]=A; Mount[1]=R; Sky[0].Player=Index==3;
    Sky[2].At=Floor(-182,788); Sky[2].At.Y+=3;      // the resting dragon lies in the open under the west wall, clear of every roof
    Ladders[0].X=-38; Ladders[1].X=38;
    B.Points={{{"Wolf ladders",-38,628,10},{"Gate",0,633,8},{"Side gate",RamDoor.X,RamDoor.Z,8},{"Market",Market.X,Market.Z,12},{"Sept",Refuge.X,Refuge.Z,8}}};
    for(auto& P:B.Points) { P.Owner=1; P.Y=HeightAt(P.X,P.Z); }
    Crossed.resize(B.Count); Feet.resize(B.Count+1); Cohort.resize(B.Count,-1); Route.resize(B.Count); Homes.resize(B.Count);
    Start.resize(B.Companies.size(),-1); Return.resize(B.Companies.size());
    for(int I=0;I<B.Count;++I)
    {
        int Company=B.Company[I], N=I-(B.Side[I] ? B.Initial[0] : 0);
        if(Start[Company]<0) Start[Company]=I;
        float X=0,Z=0;
        int Job=-1;
        if(!B.Side[I])
        {
            if(N<240)
            {
                Job=N/120; int K=N%120;
                X=(Job ? 38.f : -38.f)+(K%10-4.5f)*1.32f; Z=482-(K/10)*1.45f;
            }
            else if(N<300) {Job=2; const auto Yard=Ram(-1.f-((N-240)/6)*1.6f); X=Yard.X+(N%6-2.5f)*1.4f;Z=Yard.Z;}
            else if(N<360) {Job=3; X=(N%4-1.5f)*1.32f;Z=470-((N-300)/4)*3.45f;}
            else if(N<510) {Job=4;X=107+(N%15)*1.5f;Z=486-((N-360)/15)*1.55f;}
            else if(N<630) {Job=5;X=-76+(N%20)*2.25f; Z=455-((N-510)/20)*1.53f; B.Arm[I]=Bow;}
            else if(N<870) {Job=6;X=30+(N%20)*1.35f;Z=411-((N-630)/20)*1.35f;}
        }
        else
        {
            if(N<90) {Job=7;X=(N%45-22)*2.9f;Z=638+(N/45)*1.45f;Feet[I].Deck=EDeck::Walk;}
            else if(N<210) {Job=8;X=(N%12-5.5f)*1.12f;Z=669+((N-90)/12)*1.32f;}
            else if(N<270) {Job=9;X=-250+N%10*1.4f;Z=833.5f+((N-210)/10)*1.5f;}
            else if(N<330) {Job=10;X=-124+N%10*1.4f;Z=661+((N-270)/10)*1.4f;}
        }
        if(Job<0) continue;      // the rest have captains, see Array
        Active.push_back(I);
        Cohort[I]=Job;
        if(Job!=3 && !(Job<2 && N%120<20)) { X+=(B.Seed[I]-.5f)*.9f; Z+=(std::fmod(B.Seed[I]*17,1.f)-.5f)*(Job==7?.5f:1.1f); }      // nobody stands in line with a ruler
        if(Job!=7) { Ground::Clear(X,Z,.4f); Town::Push(X,Z,.4f,0); }
        Homes[I]=Floor(X,Z);
        B.X[I]=X; B.Z[I]=Z; B.Y[I]=Job==7 ? Town::WalkY : Homes[I].Y;
        B.Yaw[I]=B.Side[I]?3.14159f:0;
    }
    for(int I=0;I<72;++I)
    {
        FEvac P; P.Group=I/12;
        if(P.Group) { const auto Spot=Plan::Meeting(I); P.P=Floor(Place::X(Spot.X),Place::Z(Spot.Z)); }
        if(P.Group==0) P.P=Floor((I%4-1.5f)*1.07f,645+I/4);
        People.push_back(P);
    }
    Assign(Index%4==2?EDuty::Arrows:EDuty::Wolves);
    Rider=Floor(-32,825);
    Pilot=Floor(-45,430); Pilot.Y=58;
    if(Index==3 && A){A->Pos=Pilot; A->Yaw=0; A->Pitch=-.12f; Sky[0].At=Pilot;}
    Array(); B.BuildGrid(); B.Census(); B.Look(); Shout("Scout: Children on the wall. Keep the dragon back until they are clear.");
}
void FSiege::Assign(EDuty Which)
{
    Duty=Which;
    if(Side) Standard=Which==EDuty::Ram?RamDoor:Which==EDuty::Arrows?EngineSite:Which==EDuty::Horse?Market:FVec{-38,19,635};
    else Standard=Which==EDuty::Ram?Floor(Ram().X,Ram().Z):Which==EDuty::Horse?Floor(-2,469):Which==EDuty::Arrows?Floor(-51,455):Floor(-38,Ladders[0].Z);
}
void FSiege::Spawn(FFighter& F)
{
    const int P=B.Player;
    if(Climbing(P)) --Ladders[Feet[P].File].Climbers;
    Feet[P]={}; Engine=Mounted=Carrying=LostGrip=false;
    F.Pos=Standard;
    if(Stage>=6) F.Pos=Stage>=8 ? Floor(Side?-3.f:3.f,650) : Side ? Floor(-16,800) : Floor(-3,672);
    else if(Side && Duty==EDuty::Ram) F.Pos=Floor(-250,838);
    else if(Stage>=2 && !Side) F.Pos=Duty==EDuty::Ram ? Floor(Ram(-5).X+2,Ram(-5).Z) : Floor(-42,std::min(619.f,Ladders[0].Z-4));
    else if(Side && Duty!=EDuty::Ram && Duty!=EDuty::Horse) { Feet[P].Deck=EDeck::Walk; F.Pos.Z=638; F.Pos.Y=19; }
    else if(!Side) F.Pos.X-=1.25f;
    if(!Side && Stage==1 && Duty==EDuty::Horse) Mounted=true;
    F.Yaw=F.LookYaw=Side?3.14159f:0; F.LookPitch=-.09f;
    B.PlacePlayer(F.Pos.X,F.Pos.Z,Side); B.Y[P]=F.Pos.Y;
}
bool FSiege::Block(FVec A,FVec End,float& Entry) const
{
    const FVec V=End-A;
    float K=2; Entry=2;
    if(Town::Blocks(A.X,A.Y,A.Z,V.X,V.Y,V.Z,B.Open(),K)) Entry=K;
    for(const auto& Box:CoverBoxes) Slab(Box,A,V,Entry);
    // Intersect the pitched stair surface in the same coordinates as Move.
    if(std::max(A.Z,End.Z)>641 && std::min(A.Z,End.Z)<658)
    {
        const float D=V.Y+V.Z*8/17;
        if(std::abs(D)>.0001f)
        {
            const float H=(19-A.Y-(A.Z-641)*8/17)/D;
            const FVec P=A+V*H;
            if(H>=0 && H<=1 && P.Z>=641 && P.Z<=658 && std::abs(std::abs(P.X)-27)<2)
                Entry=std::min(Entry,H);
        }
    }
    if(Built) Slab(Barricade,A,V,Entry);
    if(Rubble) Slab(Heap,A,V,Entry);
    return Entry<=1;
}
bool FSiege::CanHit(int I,int K) const
{
    if(std::abs(B.Y[I]-B.Y[K])>1.65f || Climbing(I)) return false;
    if(std::max(B.Z[I],B.Z[K])<588 && (std::abs(B.X[I])>44 || B.Z[I]<530 || B.Z[I]>556)) return true;      // nothing stands on the open ground but two shelters
    float Entry;
    return !Block(At(B,I)+FVec{0,1.25f,0},At(B,K)+FVec{0,1.15f,0},Entry);
}
void FSiege::Move(int I,float& X,float& Y,float& Z,float& VX,float& VZ,float Dt)
{
    auto& F=Feet[I];
    if(F.Deck==EDeck::Ladder)
    {
        auto& L=Ladders[F.File]; VX=VZ=0;
        const float Dir=F.Descend?-1.f:1.f;
        float Next=Sat(F.Rung+Dir*Dt*.205f);
        for(int J:Active) if(I!=J && Climbing(J) && Feet[J].File==F.File && (Feet[J].Rung-F.Rung)*Dir>0 && (Feet[J].Rung-Next)*Dir<.215f) Next=F.Rung;
        F.Rung=Next; X=L.X;
        const float Up=Sat(Next/.88f);
        Z=628+3.48f*Up+1.72f*Sat((Next-.88f)/.12f); Y=11+8*Up;
        if(Next>=1 || Next<=0)
        {
            F.Deck=Next>=1 ? EDeck::Walk:EDeck::Ground; --L.Climbers;
            if(Next>=1) ++L.Over;
        }
        return;
    }
    if(F.Deck==EDeck::Post) { VX=VZ=0; return; }
    const float A=X+VX*Dt,C=Z+VZ*Dt;
    if(F.Deck==EDeck::Walk)
    {
        X=std::clamp(A,-70.5f,70.5f);
        if(C>641 && std::abs(std::abs(X)-27)<1.95f) { F.Deck=EDeck::Stair; F.File=X>0?1:0; }
        else { Z=std::clamp(C,WallFront(X),641.f);Y=19;return; }
    }
    if(F.Deck==EDeck::Ground && Z>=657.6f && C<658 && std::abs(std::abs(A)-27)<1.95f)
    { F.Deck=EDeck::Stair; F.File=A>0?1:0; }
    if(F.Deck==EDeck::Stair)
    {
        X=std::clamp(A,(F.File?27.f:-27.f)-1.92f,(F.File?27.f:-27.f)+1.92f);
        Z=std::clamp(C,641.f,658.f); Y=Town::StairHeight(Z);
        if(C>=658) F.Deck=EDeck::Ground;
        if(C<=641) F.Deck=EDeck::Walk;
        return;
    }
    const float OldX=X,OldZ=Z; const bool WasIn=Town::Within(X,Z);
    MoveOnGround(X,Y,Z,VX,VZ,Dt,.38f,340,200,1040,B.Open());
    // No diagonal corner cutting, even under knockback.
    if(Town::Within(X,Z)!=WasIn && !((std::abs(X)<3.3f && Broken && Z<638) || (std::abs(X+18)<1.32f && Gap && Z<638) || (RamWork>=1 && Dist(X,Z,RamDoor.X,RamDoor.Z)<2.6f)))
    { X=OldX; Z=OldZ; VX=VZ=0; }
    for(const auto& Box:CoverBoxes) if(Box.Low<=Y+1.4f && Box.High>Y) PushBox(X,Z,Box);
    if(Built) PushBox(X,Z,Barricade);
    if(Rubble) PushBox(X,Z,Heap);
    if(std::abs(std::abs(X)-27)<2.25f && Z>641 && Z<657.65f) X=std::copysign(27.f+std::copysign(2.26f,std::abs(X)-27),X);
    Y=HeightAt(X,Z);
}
// On the march the pairs are spread along the rails. While it goes up each pair walks in under it, so that the wood stays between
// waist and shoulder. Two stay at the foot and steady it.
int FSiege::BearerOf(int I,int& File) const
{
    if(I<0 || I>=int(Cohort.size()) || (I!=B.Player && Cohort[I]>1)) return -1;
    File=I==B.Player ? Column : Cohort[I];
    if(File<0 || File>1) return -1;
    return Ladders[File].Post(I);
}
FVec FSiege::Foot(const FLadder& L) const { return {L.X,HeightAt(L.X,L.Z)+L.Height(),L.Z}; }
float FSiege::Tilt(const FLadder& L) const
{
    const float Low=Foot(L).Y, High=HeightAt(L.X,std::min(L.Z+9,630.f))+L.Height();
    return L.Raise*FLadder::Pivot+(1-L.Raise)*(L.Recover>0?0:std::atan2(High-Low,std::min(9.f,630.f-L.Z)));
}
bool FSiege::Holding(int I,int& File) const
{
    const int Post=BearerOf(I,File);
    if(Post<0 || !Live(B,I)) return false;
    const auto& L=Ladders[File];
    return Dist(B.X[I],B.Z[I],L.X+(Post&1?L.Beside:-L.Beside),L.Z+L.Place(Post/2))<.7f;
}
FVec FSiege::Stands(int I) const
{
    if(!Climbing(I)) return At(B,I);
    const auto& F=Feet[I];
    return FVec{Ladders[F.File].X,11,628}+FClimb::Origin(F.Rung);
}
bool FSiege::PoseClimber(int I,float* M,float Tall) const
{
    if(!Climbing(I)) return false;
    FClimb::Pose(M,Feet[I].Rung,Tall);
    return true;
}
bool FSiege::PoseBearer(int I,float* M,float Tall) const
{
    int File=0;
    if(!Holding(I,File)) return false;
    const auto& L=Ladders[File];
    L.Hands(M,Foot(L),Tilt(L),At(B,I),B.Yaw[I],Tall);
    return true;
}
void FSiege::Bear(int File)
{
    auto& L=Ladders[File];
    const int Room=Stage<6?2*L.Pairs():0;
    auto Fit=[&](int I){ return I>=0 && I!=B.Player && Live(B,I) && Cohort[I]==File && Feet[I].Deck==EDeck::Ground && B.Z[I]<632 && B.Act[I]!=EAct::Down; };
    // The player lends a hand wherever he stands beside it.
    int Mine=-1;
    if(Carrying && Column==File && Duty!=EDuty::Ram && Live(B,B.Player))
    {
        float Best=1.6f;
        for(int K=0;K<Room;++K)
            if(const float D=Dist(B.X[B.Player],B.Z[B.Player],L.X+(K&1?L.Beside:-L.Beside),L.Z+L.Place(K/2)); D<Best) { Best=D; Mine=K; }
    }
    for(int K=0;K<int(L.Bearers.size());++K)
    {
        int& Man=L.Bearers[K];
        if(K==Mine) { Man=B.Player; continue; }
        if(K>=Room) { Man=-1; continue; }
        // Whoever is nearest takes the place of a man who has fallen, or was held up.
        const float X=L.X+(K&1?L.Beside:-L.Beside), Z=L.Z+L.Place(K/2);
        if(!Fit(Man) || Dist(B.X[Man],B.Z[Man],X,Z)>14) Man=-1;
        if(Man>=0) continue;
        float Best=30;
        for(int I:Active) if(Fit(I) && std::find(L.Bearers.begin(),L.Bearers.end(),I)==L.Bearers.end())
            if(const float D=Dist(B.X[I],B.Z[I],X,Z); D<Best) { Best=D; Man=I; }
    }
}
bool FSiege::Climb(int I,int File,bool Descend)
{
    auto& L=Ladders[File]; auto& F=Feet[I];
    if(L.Raise<1 || L.Climbers>=3 || F.Deck!=(Descend?EDeck::Walk:EDeck::Ground) ||
        Dist(B.X[I],B.Z[I],L.X,Descend?633.2f:628)>2.35f) return false;
    for(int J:Active) if(Climbing(J) && Feet[J].File==File && (Feet[J].Descend!=Descend || std::abs(Feet[J].Rung-(Descend?1.f:0.f))<.23f)) return false;
    if(I!=B.Player && Climbing(B.Player) && Feet[B.Player].File==File) return false;
    F={EDeck::Ladder,File,Descend?.999f:.001f,Descend}; ++L.Climbers;
    return true;
}
void FSiege::Drop(int File)
{
    auto& L=Ladders[File]; L.Raise=0; L.Recover=6; ++L.Drops; ++Drops;
    auto Fall=[&](int I){
        if(!Climbing(I) || Feet[I].File!=File) return;
        float T=Feet[I].Rung; if(I==B.Player) LostGrip=true; Feet[I]={}; B.Z[I]=628; B.Y[I]=11;
        B.Hurt(I,T*.83f);
    };
    for(int I:Active) Fall(I);
    Fall(B.Player); L.Climbers=0;
    Shout("Ladder down! Bring up the spare hooks.");
}

void FSiege::Shout(const char* What) { Call=What; PromptTime=5.5f; ++Shouts; }
void FSiege::Advance(int To)
{
    if(To!=Stage+1) return;
    Stage=To; Age=0; Reached[To]=B.Time; Signal=0;
    switch(To)
    {
    case 2: Shout("Horns! Wolves forward. Horse and reserve, wait for the gate.");break;
    case 3: Shout("Fire bows on the walk! Stop the archers before the ditch catches."); break;
    case 4: Shout("Hooks up! Take the walk and find the stair behind the tower."); break;
    case 5: Shout("No guard behind us. A stranger overhead! Clear the gate yard."); break;
    case 6: Shout("The arch is clear! Horse through the centre. Foot by the side lanes."); break;
    case 7: Shout("Our guard returns! Signal the reserve. Spread out under his wings."); break;
    case 8: Shout("He burned our camp! Get off the walls. He is turning on us all."); break;
    case 9: Shout("Two wings have turned him back. Withdraw! Lead the wounded OUT."); break;
    }
    B.Emit(EEvent::Charge,B.EarX,HeightAt(B.EarX,B.EarZ)+1.65f,B.EarZ,Side);
    Hearten(To);
}
int FSiege::Lane(float X) const { return std::clamp(int(std::floor((X+63)/14)),0,8); }
bool FSiege::NearFire(float X,float Z) const
{
    if(std::abs(Z-Ditch)<2 && std::abs(X)<63 && Trench[Lane(X)].Heat>.4f) return true;
    for(int J=0;J<6;++J) if(District[J]>.34f && Range(Floor(X,Z),Hearths[J])<5) return true;
    return false;
}
bool FSiege::Safe(float X,float Z) const { return (Z<595 && std::abs(X)<155) || (X<-270 && std::abs(Z-RamDoor.Z)<60); }
Ground::FOnRoad FSiege::Ram(float Ahead) const
{
    const float D=RamAt+Ahead; auto R=Ground::AlongRamRoad(std::max(0.f,D));
    if(D<0) { R.X+=D*std::sin(R.Yaw); R.Z+=D*std::cos(R.Yaw); }      // still drawn up in the yard, behind where the road begins
    return R;
}
FVec FSiege::Lead(FVec P,FVec T,FVec Rally) const
{
    const float Far=Range(P,Rally);
    if(Far>13)
    {
        float DX=0,DZ=0;
        const auto Way=Streets.Find(P.X,P.Z,Rally.X,Rally.Z,B.OpenNow,DX,DZ);
        if(Way==Town::FWays::EAnswer::Closed) return P;
        if(Way==Town::FWays::EAnswer::Direct) { DX=(Rally.X-P.X)/Far; DZ=(Rally.Z-P.Z)/Far; }
        const float Beside=std::clamp((T.X-Rally.X)*.4f,-1.6f,1.6f);      // the file he keeps to in the street
        FVec Step{P.X+(DX*6+DZ*Beside)*.3f,0,P.Z+(DZ*6-DX*Beside)*.3f};
        const bool Tight=Town::Push(Step.X,Step.Z,.5f,B.Open());      // at a corner he takes the middle of the way
        T={P.X+DX*6+(Tight?0:DZ*Beside),0,P.Z+DZ*6-(Tight?0:DX*Beside)};
    }
    // The barricade and the fallen house block all but the east side of the High Street.
    for(const FBox* Box:{Built?&Barricade:nullptr,Rubble?&Heap:nullptr})
        if(Box && std::abs(P.X-Box->X)<Box->W+3 && std::abs(P.Z-Box->Z)<Box->D+2.4f && (P.Z-Box->Z)*(T.Z-P.Z)<0 && std::abs(P.X-Box->X-Box->W-1)>.7f && P.X<Box->X+Box->W+1)
            T={Box->X+Box->W+1.2f,0,P.Z+std::copysign(1.2f,T.Z-P.Z)};
    return T;
}
void FSiege::TellOrder(EOrder Which,float X,float Z)
{
    Orders=Which; HoldAt=Floor(X,Z); OrderedUntil=B.Time+25;
    float Best=60;
    for(int I:Active) if(Live(B,I) && B.Side[I]==Side && Cohort[I]!=6)
    {
        float D=Dist(X,Z,B.X[I],B.Z[I]);
        if(D<Best) { Best=D; Squad=I/12; }
    }
    Shout(Which==EOrder::Hold?"Hold this line!":Which==EOrder::Charge?"Push to the next crossing!":"Stay with me. Use my stair.");
}
void FSiege::Guide(int I,float Dt)
{
    const int J=Cohort[I], N=I%120;
    const FVec P=At(B,I); auto& F=Feet[I];
    if(Climbing(I)) { B.WantX[I]=B.WantZ[I]=B.VX[I]=B.VZ[I]=B.Yaw[I]=0; B.Act[I]=EAct::Ready; B.Target[I]=-1; return; }
    float Speed=3.75f;
    FVec T=Homes[I];
    const float Row=(I%7-3)*.82f;
    const float OwnX=J==3 || (J<2 && N<20) ? 0 : (B.Seed[I]-.5f)*1.1f, OwnZ=J==3 || (J<2 && N<20) ? 0 : (std::fmod(B.Seed[I]*17,1.f)-.5f)*1.5f;      // his own idea of where his place is
    const bool Wall=F.Deck==EDeck::Walk, Stair=F.Deck==EDeck::Stair;
    if(Stage==1)
    {
        B.Ready[I]=.4f+.48f*std::sin(B.Time*5.4f-P.X*.16f);
        B.Amp[I]=.1f;
        return;
    }
    if(J<2)
    {
        auto& L=Ladders[J];
        if(Wall) T={L.X>0?27.f:-27.f,19,639};
        else if(P.Z<632)
        {
            Speed=4.35f;
            T={L.X+(N%10-4.5f)*1.18f,0,std::min(628.f,L.Z+6.5f-(N/10)*1.30f)};
            if(N>=90 && Stage<3) T.Z=std::min(T.Z,548.f);
            if(N>=90 && Stage==3 && Age<6) T.Z=548.f;
            int Rails; if(L.Raise>=1 && BearerOf(I,Rails)<0 && N<52 && L.Over<42)
            {
                T={L.X,0,628};
                if(!Climbing(B.Player) && Climb(I,J)) return;
            }
            if(Gap && J==0 && N>54) T=P.Z<626?Floor(-18,627):Floor(-18,652);
            if(Broken && N>=38) T=Floor(Row*.7f,626);
        }
        else T=Lead(P,Floor(-4+Row,694),{-4,0,694});
    }
    else if(J==2)
    {
        const auto R=Ram(-2.f-(I%60)/8); T=Floor(R.X+Row*std::cos(R.Yaw),R.Z-Row*std::sin(R.Yaw)); Speed=4.9f;
        if(RamAt>=Ground::RamLength()-1) T=RamWork>=1 ? Lead(P,Floor(-244,837+Row*.6f),{-252,0,838.4f}) : Floor(RamDoor.X-4-I%5,RamDoor.Z+Row);
    }
    else if(J==3) { if(Charge && Age>(I-300)/4*.39f) T=P.Z<655 ? Floor(Row*.66f,658) : Lead(P,Floor(Market.X+Row*4,Market.Z-3+I%7),Market);Speed=P.Z<655 ? 10.8f : P.Z<790 ? 7.6f : 4.1f; }
    else if(J==4) T=Floor(121+Row*4,512-(I-360)/14);      // behind the men who fight before the east wall
    else if(J==5) T=Floor(T.X,544-Row*2);
    else if(J==6 && (Stage>=7 || Reinforcements>0)) T=Floor(Dispersed?Homes[I].X+Row*9:Homes[I].X,Stage>=7?365+I%47:520);
    else if(J==7) T=Floor(Stage>=4?(P.X>0?38.f:-38.f)+Row:Homes[I].X,638+I%2);
    else if(J==8)      // the watch in the gate yard. Half of them fall back on the market when the doors go
    {
        T=Floor(Row*1.8f,Stage<4?650+I%6:646+I%6);
        if(Stage>=6 && Stage<9) T=I%2 ? Lead(P,Floor(Market.X+Row*5,Market.Z-4+I%9),Market) : Lead(P,Floor(-5+Row,697+I%5),{-5,0,698});
    }
    else if(J==9) T=Lead(P,Floor(-249+Row,836.5f+I%4),{-249,0,838});
    else if(J==10 && Diverted) T=Lead(P,Floor(-62+Row*2,646+I%4),{-62,0,648});
    if(Stage>=6 && J<=5 && J!=2 && (J!=5 || I%2==0) && !Wall && !Stair)
    {
        if(J==3 && P.Z<510 && Stage==6 && Age<((I-300)/4)*.39f) T=Homes[I];
        else if(P.Z<623) T=Floor(Row*.75f,625);
        else if(P.Z<652) T=Floor(Row*.67f,656);
        else T=Lead(P,Floor(Market.X+(float(I*7%30)-14.5f)*2.4f,Market.Z+(float(I*3%9)-4)*1.5f),Market);
        if(J==3 && P.Z>655) Speed=P.Z<790 ? 7.6f : 4.1f;
        if(J==3 && P.Z<623 && Age>5 && Stage==6) T=Floor((I%4-1.5f)*1.25f,625);
    }
    if(Stage==9 || (Stage==8 && J==7))
    {
        Speed=J==3?6.7f:3.4f;
        if(Wall) T=Floor(P.X<0?-27.f:27.f,639);
        else if(P.X<-250 || (Town::Within(P.X,P.Z) && RamWork>=1 && (J==2 || J==9 || P.X<-120)))
        {      // out by the side gate, those who are nearest to it
            const bool Through=P.X<RamDoor.X+3.f && std::abs(P.Z-RamDoor.Z)<3;
            T=RamWork>=1 && (Through || !Town::Within(P.X,P.Z)) ? Floor(-276,RamDoor.Z+Row) : Lead(P,Floor(RamDoor.X+2,RamDoor.Z),{RamDoor.X+5,0,RamDoor.Z-.4f});
            if(P.X>-257 && P.X<-252 && std::abs(P.Z-RamDoor.Z)<3) T=Floor(-262,RamDoor.Z);
        }
        else if(P.Z>653) T=Lead(P,Floor(Row*.67f,650),{0,0,650});
        else if(P.Z>624) T=Floor(Row*.71f,621);
        else T=Floor(19+Row*3,579);
        if(J==6 && Halt<=0 && Age<17 && !Dispersed) T=Floor(7,619);
        if(Stage==9 && Safe(P.X,P.Z) && Route[I]>0)
        {
            if(J<2) ++ReturnedWolves;
            if(++Return[B.Company[I]]==10) ++Recovered;
            B.Out[I]=1; return;
        }
    }
    if(P.Z>638 && J!=6) Route[I]=1;
    if(J<2 && N>=90 && Stage>=3 && P.Z>578 && !Crossed[I])
    {
        Crossed[I]=1;
        if(Stage<5 && J==0 && Trench[1].Safe) { ++Escorts; WestOpen=true; }
    }
    if(I/12==Squad && B.Side[I]==Side && B.Time<OrderedUntil && Orders!=EOrder::None)
    {
        if(Orders==EOrder::Hold) T=HoldAt;
        if(Orders==EOrder::Follow && Live(B,B.Player)) T=At(B,B.Player);
        if(Orders==EOrder::Charge) Speed+=1.2f;
        if(Wall && T.Z>642) T=Floor(P.X<0?-27.f:27.f,648);
        if(!Wall && P.Z<632 && T.Z>633)
        {
            if(Broken) T=Floor(Row*.5f,637);
            else if(Gap) T=Floor(-18,642);
            else if(J<2) {T=Floor(Ladders[J].X,628); if(Climb(I,J)) return;}
        }
        if(!Wall && P.Z>=641 && T.Z<633 && Broken) T=Floor(Row*.6f,627);
    }
    if(Wall)
    {
        if((J<2 || Stage>=8 || T.Z>641) && std::abs(P.X-T.X)<1.6f) T.Z=657;
        else if((P.X>14 && T.X<14) || (P.X<-14 && T.X>-14)) T.Z=639;
    }
    if(Stair) T=Floor(F.File?27.f:-27.f,660);
    if(NearFire(P.X,P.Z+2) && T.Z>P.Z)
    {
        if(std::abs(P.Z-Ditch)<6) {
            T.X=std::copysign(67.f,P.X);
            if(P.X<0 && Trench[1].Safe) T.X=-42;
            T.Z=P.Z-1;
        }
    }
    if(!Wall && !Stair && P.Z<625) { T.X+=OwnX; T.Z=P.Z<622 ? std::min(T.Z+OwnZ,628.f) : T.Z; }
    else if(P.Z>660 && !Stair) { T.X+=OwnX; T.Z+=OwnZ; }
    int Rails=0;
    const int Post=Stage<6 && !(I/12==Squad && B.Time<OrderedUntil) ? BearerOf(I,Rails) : -1;
    if(Post>=0) { const auto& L=Ladders[Rails]; T=Floor(L.X+(Post&1?L.Beside:-L.Beside),L.Z+L.Place(Post/2)); Speed=5.f; }
    float DX=T.X-P.X,DZ=T.Z-P.Z;
    B.Cooldown[I]-=Dt;
    B.Poise[I]=Sat(B.Poise[I]+Dt*.23f); B.Breath[I]=Sat(B.Breath[I]+Dt*.05f);
    if(Post<0 && !Stair && Stage>=3 && Stage<9 && (P.Z>620 || Range(P,At(B,B.Player))<6))
    {
        int K=B.PickFoe(I,3.6f);
        if(K>=0 && CanHit(I,K))
        {
            DX=B.X[K]-P.X; DZ=B.Z[K]-P.Z;
            B.Target[I]=K;
            if(std::hypot(DX,DZ)<(B.Arm[I]==Spear?2.16f:1.56f))
            {
                Speed=0;
                if(B.Cooldown[I]<=0 && !B.Busy(I)) B.Swing(I,K);
            }
        }
    }
    const float L=std::hypot(DX,DZ);
    if(L>.25f) B.Yaw[I]=std::atan2(DX,DZ);
    const float K=std::min(3.f,Speed/std::max(.001f,L));
    B.WantX[I]=DX*K; B.WantZ[I]=DZ*K;
    if(Post>=0)
    {
        // In step with the ladder, and with his face to the wall once he has hold of it.
        if(L<2) { B.WantZ[I]+=Ladders[Rails].Pace; B.Yaw[I]=0; B.Target[I]=-1; B.Ready[I]=0; }
        return;
    }
    if(P.Z>610 && !Stair)
    {
        // Keep the files distinct in a crowd, even when their goals coincide.
        B.Near(P.X,P.Z,1.f,[&](int Other,float D){
            if(Other==I || D>=.82f || D<.00001f || std::abs(B.Y[Other]-P.Y)>1.5f) return;
            const float R=std::sqrt(D), Force=(.91f-R)*2.75f/R;
            B.WantX[I]+=(P.X-B.X[Other])*Force;
            B.WantZ[I]+=(P.Z-B.Z[Other])*Force;
        });
    }
    if(!Stair) B.MakeRoom(I,B.WantX[I],B.WantZ[I]);
    if(B.Act[I]==EAct::Down || B.Act[I]==EAct::Stagger) B.WantX[I]=B.WantZ[I]=0;
    if(NearFire(P.X,P.Z) && B.Time-B.Taken[I].Time>.3f) B.Hurt(I,.32f*Dt);
    if(J==3 && Charge && P.Z>629 && Stage<8 && B.Cooldown[I]<=0)
    {
        B.Fling(P.X,P.Z+1.25f,1.45f,5,.62f,0,false,0,1);
        B.Cooldown[I]=.85f;
    }
}
void FSiege::Volley()
{
    for(int I:Active)
    {
        int J=Cohort[I];
        if(!Live(B,I) || (J!=5 && J!=7) || (I%3!=B.Frame%3)) continue;
        int S=J==7, File=I%2;
        if(S && Suppressed && I%4) continue;
        const FVec P=At(B,I), T=S?Floor(Ladders[File].X+B.Rand.Next()*15-7,Ladders[File].Z-B.Rand.Next()*14)
                                :FVec{(B.Rand.Next()-.5f)*125,19.8f,637};
        const float Time=std::max(.54f,Range(P,T)/40);
        B.Shoot(P.X,P.Y+1.65f,P.Z,(T.X-P.X)/Time,(T.Y+.6f-P.Y-1.65f)/Time+Gravity*Time*.5f,(T.Z-P.Z)/Time,S,.34f,false);
        if(I%5==0) B.Tell(EEvent::Loose,I,1.45f,0,S?-1.f:1.f,S,EMet::Air,.9f);
    }
}
void FSiege::Artillery()
{
    if(Bolts<=0 || BoltLife>0 || LastEngine+3>B.Time) return;
    const int J=EngineTarget%4;
    Aim=J<2 ? Floor(Ladders[J].X,Ladders[J].Z-2) : J==2 ? Floor(Ram().X,Ram().Z):Sky[0].At;
    Bolt=EngineSite+FVec{0,2,0}; BoltV=(Aim-Bolt).Unit()*68; BoltLife=(Aim-Bolt).Length()/68;
    LastEngine=B.Time; --Bolts; B.Emit(EEvent::Loose,50,21,635,1);
}
void FSiege::Front(float Dt)
{
    if(Stage==1)
    {
        if(int(Age*2)>Drum) { Drum=float(int(Age*2)); }      // heard by the soundscape
        Signal+=Dt*(Ready>0?2.2f:1.f);
        if(Signal>=11) Advance(2);
        return;
    }
    if(Stage<=5 && B.Time-LastVolley>4.6f) { LastVolley=B.Time; Volley(); }
    if(!Engine && Stage<5 && !Suppressed && LastEngine+7<B.Time) { EngineTarget=(EngineTarget+1)%(Ram().Z<600?3:2); Artillery(); }
    if(BoltLife>0)
    {
        float Entry; FVec End=Bolt+BoltV*Dt;
        if(Block(Bolt,End,Entry)) { End=Bolt+(End-Bolt)*Entry; BoltLife=0; }
        Bolt=End; BoltLife-=Dt;
        if(BoltLife<=0)
        {
            if((Bolt-Sky[0].At).Length()<12 && Mount[0]) Mount[0]->Pierce(18,Bolt,BoltV,true);
            else B.Fling(Bolt.X,Bolt.Z,3.1f,6,.68f,1,Engine);
        }
    }
    for(auto& L:Ladders) L.Crew=0;
    RamCrew=0; const auto Cart=Ram();
    for(int I:Active) if(Live(B,I))
    {
        int J=Cohort[I];
        if(J<2 && Dist(B.X[I],B.Z[I],Ladders[J].X,Ladders[J].Z)<15) ++Ladders[J].Crew;
        if(J==2 && Dist(B.X[I],B.Z[I],Cart.X,Cart.Z)<14) ++RamCrew;
    }
    if(Stage<6)
    {
        for(int J=0;J<2;++J)
        {
            auto& L=Ladders[J]; L.Recover-=Dt; L.Pace=0;
            Bear(J);
            if(L.Recover>0) continue;
            if(L.Crew>=2 || (Carrying && J==Column && L.Crew>=1))
            {
                const float Was=L.Z;
                L.Z=std::max(L.Z,std::min(L.Limit(),L.Z+Dt*(Carrying && J==Column?4.22f:3.84f)));
                L.Pace=(L.Z-Was)/Dt;
            }
            if(L.Z>=L.Limit()-.02f && L.Crew>=2 && Stage>=3)
                L.Raise=Sat(L.Raise+Dt*(Carrying && J==Column?.46f:.21f));
            if(L.Z>586) FirstWave=true;
        }
        if(Stage==2 && FirstWave) Advance(3);
        if(Stage==3)
        {
            if(Age>4 && Age<4+Dt) Shout("Flaming shafts! Save the crossing at your back.");
            for(int J=0;J<9;++J) if(Age>7+std::abs(J-4)*.86f && !Trench[J].Safe)
            {
                if(Suppressed && J==1) Trench[J].Safe=true;
                else Trench[J].Heat=Sat(Trench[J].Heat+Dt*.95f);
            }
            if(Age>11 && (Ladders[0].Raise>0 || Ladders[1].Raise>0)) Advance(4);
        }
        if(Stage>=4 && Stage<6)
        {
            auto& East=Ladders[1];
            if(!Diverted && !Suppressed && East.Over>=1 && East.Drops==0 && East.Climbers>0) Drop(1);
            if(Ladders[0].Over+East.Over>2 && !Gap && !Lifting && B.Time-LastHit>3)
                Lift=Sat(Lift+Dt*(Diverted?.083f:.037f));
            if(Lift>=1 && !Gap) { Gap=true; B.OpenNow|=2; Shout("Beam clear. Send a file through the wicket!"); }
            if(Stage==4 && ((Ladders[0].Over+East.Over>=5 && Age>22) || (Gap && Age>14))) Advance(5);
        }
    }
    Flank=Sat(Flank+Dt/38);
    if(Flank>=1 && Watch!=1) Diverted=true;
    if(Stage>=4 && Watch==1 && !Gap && !Lifting && Ladders[0].Over>3) Lift=Sat(Lift+Dt*.048f);
    if(RamCrew>1 && RamWork<1)
    {
        float Push=Sat(RamCrew/12.f)*((Duty==EDuty::Ram && Carrying)?1.4f:1);
        RamAt=std::min(Ground::RamLength(),RamAt+Dt*3.9f*Push);
        if(RamAt>=Ground::RamLength()) RamWork=Sat(RamWork+Dt*Push*(Diverted?.063f:.033f));
        if(RamWork>=1) { B.OpenNow|=1u<<Town::SideGate; B.Portal[Town::SideGate]=0; Shout("The side gate is down. Take the west street to the market!"); }
    }
    if(((Stage<5 && (Ladders[0].Crew<2 || Ladders[1].Crew<2)) || (Stage<7 && RamCrew<2 && RamWork<1)) && B.Time>Regroup)
    {
        int Target=RamCrew<2 ? 2 : Ladders[0].Crew<2?0:1,Sent=0;
        for(int I:Active) if(Cohort[I]==6 && Live(B,I))
        {
            Cohort[I]=Target;
            if(++Sent>=12) break;
        }
        if(Sent>0) { Reinforcements+=Sent;Shout("Reserve hands forward. Recover the abandoned gear."); }
        Regroup=B.Time+22;
    }
    if(Stage>=4)
    {
        for(auto& T:Trench) if(T.Heat>0) T.Heat=std::max(0.f,T.Heat-Dt*.014f);
    }
}

void FSiege::Ignite(FVec Hit,int By,float Heat)
{
    if(Heat>=1) FireAt=Hit;
    if(By==0 && Stage==5)
    {
        if(Hit.Y>16 && std::abs(Hit.Z-633)<10 && std::abs(Hit.X)<68 && std::abs(Hit.X)>13)
            Timber=std::max(0.f,Timber-.32f*Heat);
        if(Timber<=0 && Cleared && std::abs(Hit.X)<4 && std::abs(Hit.Z-633)<4 && Hit.Y<19)
        {
            BurnDoor=Sat(BurnDoor+.31f*Heat);
            if(BurnDoor>=1 && !Broken)
            {
                Broken=true; B.Portal[0]=0; B.OpenNow|=1; B.bGateShut=false;
                B.Emit(EEvent::GateFalls,0,12,633,0,0);
                Shout("The doors have split. Get the debris out of the arch!");
            }
        }
    }
    if(By==1 && Heat>=1)
    {
        for(int J=0;J<6;++J) if(Range(Hit,Hearths[J])<9) District[J]=std::max(.6f,District[J]);
        if(Hit.Z<450) Camp=true;
    }
}
// the middle of the street from the north gate to the market, as far as the gate and the market and straight on beyond them
static float HighStreet(float Z)
{
    constexpr float Line[][2]={{0,633},{-2,668},{-6,703},{-9,728},{-13,769},{-16,804},{-20,825}};
    for(int I=0;I<6;++I) if(Z<Line[I+1][1]) return Line[I][0]+(Line[I+1][0]-Line[I][0])*std::max(0.f,Z-Line[I][1])/(Line[I+1][1]-Line[I][1]);
    return Line[6][0];
}
void FSiege::Flight(float Dt)
{
    FireNow=false;FireClock-=Dt;
    auto Fly=[&](int Id,FVec Pos,FVec Dir,bool Flame,FVec Target)
    {
        // The courses below are drawn on the map alone. Rise over whatever stands under the wings, and begin early enough.
        {
            const float L=std::max(.01f,std::hypot(Dir.X,Dir.Z)),X=Dir.X/L,Z=Dir.Z/L;
            float Floor=-1000;
            for(int S=-60;S<=60;S+=4) for(int W=-27;W<=27;W+=6)
            {
                const float PX=Pos.X+X*S+Z*W,PZ=Pos.Z+Z*S-X*W;
                Floor=std::max(Floor,std::max(Town::RoofAt(PX,PZ),Ground::Canopy(PX,PZ))+9-.45f*std::max(0,std::abs(S)-6));
            }
            if(Pos.Y<Floor) { const auto& Was=Sky[Id].At; const bool On=Sky[Id].Flying && std::hypot(Pos.X-Was.X,Pos.Z-Was.Z)<4 && Dt>0; Pos.Y=Floor; if(On) Dir.Y=L*std::clamp((Pos.Y-Was.Y)/(31*Dt),-.45f,.45f); }
        }
        auto& M=Sky[Id]; M.At=Pos; M.Flying=true; M.Heading=std::atan2(Dir.X,Dir.Z);
        FDragon* D=Mount[Id];
        FVec Jaw=Pos+Dir.Unit()*9.f;
        if(Pos.Y<60) { const FVec Way=Dir.Unit()*31; B.Warn(Id,{Pos.X,Pos.Z,Way.X,Way.Z,1.f,Id && !Shock?1:Id?-1:0,true}); }
        if(D)
        {
            // It leans into its turns and eases from one course to the next. A new pass begins somewhere else, so nothing is carried over.
            const float Climb=std::atan2(Dir.Y,std::hypot(Dir.X,Dir.Z)), Off=std::atan2(std::sin(M.Heading-D->Yaw),std::cos(M.Heading-D->Yaw));
            const bool Fresh=(Pos-D->Pos).Length()>12.f || Dt<=0.f; const float Ease=Fresh?1.f:1.f-std::exp(-3.5f*Dt);
            D->YawRate=Fresh?0.f:D->YawRate+(std::clamp(Off/Dt,-.6f,.6f)-D->YawRate)*(1.f-std::exp(-3.f*Dt));
            D->Pos=Pos; D->Yaw=M.Heading; D->Pitch+=(Climb-D->Pitch)*Ease;
            const float Lean=.05f*std::sin(B.Time*.44f)-std::atan(D->YawRate*31/23.f);
            D->Vel=Dir.Unit()*31; D->Speed=31; D->Roll+=(Lean-D->Roll)*Ease;
            D->Flap+=Dt*3.5f; D->FlapAmount=.55f; D->bGrounded=false;
            D->bBreathing=D->bScorching=Flame; D->Glow=Flame?1.f:0.f; D->Down=std::max(0.f,D->Down-Dt);
            Jaw=D->Mouth();
        }
        if(!Flame) return;
        float T;
        if(Block(Jaw,Target,T)) Target=Jaw+(Target-Jaw)*T;
        if(D) { D->Aim=(Target-Jaw).Unit(); D->Hit=Target; }
        FireNow=true;
        if(FireClock<=0)
        {
            FireClock=.115f;
            Ignite(Target,Id);
            if(Id==1)
            {
                B.Near(Target.X,Target.Z,5.5f,[&](int K,float){
                    float Enter;
                    if(std::abs(B.Y[K]-Target.Y)>5 || Block(Target+FVec{0,1,0},At(B,K)+FVec{0,1,0},Enter)) return;
                    B.Hurt(K,K==B.Player?.18f:.52f);
                });
            }
        }
    };
    if(!Sky[0].Player)
    {
        if(Stage==5 && !Broken)
        {
            const float T=std::fmod(Age,13.f);
            const bool Strip=Age<13 || Timber>0;
            const float X=Strip?Ladders[1].X:B.Points[1].X;
            const bool Attack=T>=5 && T<=7.7f && (Strip || Cleared) && ForceMiss<=0;
            const float Z=440+T*26;
            Fly(0,{X,39,Z},{0,-.12f,1},Attack,{X,Strip?18.9f:14.f,633});
            if(T<Dt && Age>1) { ++Attempts; if(ForceMiss>0) --ForceMiss; }
        }
        else
        {
            float A=B.Time*.14f; Fly(0,{172*std::sin(A),88,535+172*std::cos(A)},{std::cos(A),0,-std::sin(A)},false,{});
        }
    }
    else if(Mount[0]) Sky[0].At=Mount[0]->Pos;
    if(Stage==5)
    {
        if(!Cleared)
        {
            bool Empty=true;
            for(auto& E:People) if(E.Group==0 && E.P.Z<658) {
                Empty=false; E.P.Z+=Dt*2.6f;
            }
            if(Empty && Age>3) Cleared=true;
        }
        if(Age>11 && Timber>0 && Sky[0].Player && PromptTime<=-4) Shout("Pass low. Burn the timber above the ladder heads first.");
        if(Broken)
        {
            ClearTime+=Dt;
            if(ClearTime>3.5f) { Charge=true; B.Points[1].Owner=0; Advance(6); }
        }
    }
    if(Stage<7)
    {
        Sky[1].Flying=Stage==5 && Age<9;
        if(Sky[1].Flying) Fly(1,{148-Age*34,85,586},{-1,0,0},false,{});
        else if(Mount[1]) { Mount[1]->Pos={-710,44,300};Mount[1]->bBreathing=Mount[1]->bScorching=false; }
        return;
    }
    if(Stage==7)
    {
        if(Age>=4.8f && !Shock) { Shock=true; Sky[1].Allegiance=-1; Shout("Back! He is lining up on the tents! Break ranks!"); }
        // along the reserve, wherever it stands, from west to east
        FVec Tents; int Men=0;
        for(int I:Active) if(Cohort[I]==6) { Tents=Tents+Homes[I]; ++Men; }
        Tents=Tents*(1.f/std::max(1,Men));
        const float X=Tents.X-188+Age*20,Z=Tents.Z-8;
        Fly(1,{X,HeightAt(X,Z)+33,Z},{1,-.05f,0},Age>6 && Age<11,Floor(X+26,Z-6));
        if(Age>=12 && Camp)
        {
            for(int I:Active) if(Cohort[I]==6 && Live(B,I))
            {
                if(!Dispersed && B.Seed[I]<.50f) B.Hurt(I,2);
                else ++Scattered;
            }
            Advance(8);
        }
    }
    else if(Stage==8)
    {
        int N=int(Age/13);
        const float T=Age-N*13;
        if(N>=4)
        {
            Relief=true; Sky[3].Flying=true;
            Sky[3].At={-240+(Age-52)*38,65,616}; Sky[3].Heading=1.57f;
            // he comes out of his last pass in a wide turn to the east, and is gone
            const float Way=(Age-52)*34,Turn=std::min(.09f+Way/60,1.5708f),On=std::max(0.f,Way-60*1.4808f);
            Fly(1,{85-60*std::cos(Turn)+On,47+(Age-52)*7,674-60*std::sin(Turn)},{std::sin(Turn),.2f,-std::cos(Turn)},false,{});
            if(Age>=60) Advance(9);
            return;
        }
        if(Passes<=N)
        {
            ++Passes; Passed=false;
            Shout(N==0?"Shadow west! Clear the walk.":N==1?"From the north! Clear the east stalls.":N==2?"From the river! Cover in the west lane.":"Low over the workshops! Into stone cover.");
            B.Emit(EEvent::Charge,B.EarX,HeightAt(B.EarX,B.EarZ)+1.65f,B.EarZ,1);
        }
        const bool Flame=T>4.2f && T<9.f && !Passed;
        // Along the wall walk, down the east side of the High Street, across the lanes by the market from the river, and back north over the workshops.
        auto Pass=[&](auto Way,float Far,float Mark)
        {
            const FVec P=Way(Far),Burn=Way(Far+24),Dir=(Way(Far+18)-Way(Far-18)).Unit();      // round the bends of the wall and the street, not from one length to the next
            Fly(1,{P.X,Mark+31,P.Z},{Dir.X,-.06f,Dir.Z},Flame,{Burn.X,N==0?Town::WalkY:HeightAt(Burn.X,Burn.Z),Burn.Z});
        };
        if(N==0) Pass([](float S){ return FVec{-170+S,0,Town::WallZ(-170+S)}; },T*23,14);
        else if(N==1) Pass([](float S){ return FVec{HighStreet(524+S)+10,0,524+S}; },T*22,13);
        else if(N==2) Pass([](float S){ return FVec{-205+S,0,806}; },T*25,13);
        else Pass([](float S){ return FVec{HighStreet(955-S)+27,0,955-S}; },T*22,13);
        if(Age>24 && !ClearedFront) { Rubble=true; ClearedFront=true; Shout("The west frontage is down! Use the other lane or clear the beams."); }
    }
    else if(Stage==9)
    {
        Sky[1].Flying=false; Sky[3].At.X+=Dt*30.f; if(Age>8) Sky[3].Flying=false;
        if(Mount[1]) Mount[1]->bBreathing=Mount[1]->bScorching=false;
    }
}
void FSiege::PeopleStep(float Dt)
{
    if(Stage<5) return;
    if(Stage==6)
    {
        Rider.X=std::max(-54.f,Rider.X-Dt*1.4f); if(Rider.X<-50) Rider.Z=std::max(810.f,Rider.Z-Dt*1.2f);
        bool Taken=false; B.Near(Market.X,Market.Z,13,[&](int I,float){ Taken|=!B.Side[I] && I!=B.Player; });
        if(Taken) Flag=Sat(Flag+Dt*.09f);
        if(Age>26 && Flag>=1) { B.Points[3].Owner=0; Advance(7); }
    }
    for(int J=0;J<6;++J) if(District[J]>0)
    {
        District[J]=Sat(District[J]+Dt*.025f);
        if(District[J]>.82f && J<4 && District[J+2]==0 && !HelpedBlock[J+2]) District[J+2]=.02f;
    }
    for(auto& P:People)
    {
        if(P.Status>=2) continue;
        if(WestOpen && P.Group==2 && Escorts>P.Group && P.P.X<Market.X) P.Helped=true;
        if(P.Status==0 && (Stage>=8 || Evacuating || (Family && P.Group==0))) P.Status=1;
        if(!P.Status) continue;
        const bool West=RamWork>=1 && (P.Group==5 || (P.Group==4 && Built) || P.P.X<-150);
        const bool Shelter=Stage<9 && (Evacuating || P.Group==0 || P.Helped);
        const int Id=int(&P-People.data()); const float Own=float(Id%5)-2;
        FVec T;
        if(P.Within)
        {      // They come out again by twos and threes.
            if(Shelter || Age<1+(Id%36)*.3f) continue;
            P.Within=false; P.P=Refuge;
        }
        if(Shelter)
        {
            if(Range(P.P,Refuge)<2.2f) { P.Within=true; continue; }
            T=Lead(P.P,Refuge,Refuge);
        }
        else if(West) T=P.P.X<RamDoor.X+4 ? Floor(-276,RamDoor.Z+Own*.5f) : Lead(P.P,Floor(RamDoor.X+2,RamDoor.Z),{RamDoor.X+5,0,RamDoor.Z-.4f});
        else if(P.P.Z>648) T=Lead(P.P,Floor(Own*.6f,646),{0,0,650});
        else T=Floor(Own*.65f,589);
        if(West && P.P.X<RamDoor.X+7 && P.P.X>RamDoor.X-3) T.Z=RamDoor.Z;
        const float Speed=2.28f+.16f*P.Group+(P.Helped?.75f:0);
        T.Y=P.P.Y;
        FVec V=(T-P.P).Unit()*Speed;
        if(Stage==9 && Halt<=0 && Age<12 && P.P.Z<653) V=V*.44f;
        float X=P.P.X+V.X*Dt,Z=P.P.Z+V.Z*Dt;
        auto Keep=[&]{
            Town::Push(X,Z,.26f,B.Open());
            for(auto& Box:CoverBoxes) if(Box.Low<=11) PushBox(X,Z,Box);
            if(Built) PushBox(X,Z,Barricade);
            if(Rubble) PushBox(X,Z,Heap);
        };
        Keep();
        // Someone who walks into a wall goes along it at a walk, and does not creep.
        const float Wish=std::hypot(V.X,V.Z)*Dt,DX=X-P.P.X,DZ=Z-P.P.Z,Went=std::hypot(DX,DZ);
        if(Went<.6f*Wish)
        {
            float U=DX,W=DZ;
            if(Went<.05f*Wish) { const float Turn=(Id+int(Age/5))&1?1.f:-1.f; U=V.Z*Turn; W=-V.X*Turn; }
            const float More=(Wish-Went)/std::max(.0001f,std::hypot(U,W));
            X+=U*More; Z+=W*More; Keep();
        }
        P.P=Floor(X,Z);
        if(Safe(X,Z)) { ++Saved;P.Status=2; Rescued[Id]=true; }
        else if(Stage==8 && !P.Helped && Range(P.P,Refuge)>5 &&
          ((FireNow && Range(FireAt,P.P)<4.5f) || (Rubble && P.Group==2 && Range(P.P,Frontage)<9 && Age>27))) { ++Lost; P.Status=3; }
    }
}
void FSiege::Step(float Dt)
{
    Age+=Dt; Alarm-=Dt; Halt-=Dt; PromptTime-=Dt;
    Streets.Step(); Front(Dt); Flight(Dt); PeopleStep(Dt);
    if(Stage==9)
    {
        const FVec P=At(B,B.Player);
        const bool Outside=Hero==3 ? (Sky[0].At.Z<550 || CoverTime>=10) : Live(B,B.Player) && Safe(P.X,P.Z);
        Exits=int(Broken)+int(Gap)+int(RamWork>=1);

        if(Age>15 && (Saved+Lost>=int(People.size()) || Age>170) && (Outside || Rearguard || !InControl))
        { Done=true; B.Winner=Side; }
    }
    for(int I:Active)
    {
        if(!Live(B,I))
        {
            if(Climbing(I)) { --Ladders[Feet[I].File].Climbers; Feet[I]={}; }
            continue;
        }
        if((I+B.Frame)%4==0) Guide(I,4*Dt);
    }
}
int FSiege::SavedBlocks() const { int N=0; for(float D:District) N+=D<.6f; return N; }

const char* FSiege::Title() const
{
    constexpr const char* Names[]={"","I   The muster","II   The charge","III   The trap","IV   The battlements","V   The breach","VI   Apparent victory","VII   The betrayal","VIII   The inferno","IX   The retreat"};
    return Names[Stage];
}
const char* FSiege::DutyName() const
{
    constexpr const char* Posts[]={"Wolf ladders","Archers","Ram escort","Mounted centre","West stair","Wall engine","Side gate","Gate yard"};
    return Hero==3?"Assault rider":Posts[int(Duty)+4*Side];
}
const char* FSiege::Objective() const
{
    constexpr const char* Tasks[2][9]={
        {"Choose your file and signal the advance","Protect the carriers. Close on the wall","Stop a fire crew or cross before ignition","Raise the ladders. Cross the wall to the beam","Clear the gate yard for the horse","Raise the standard in the square or find the family","Sound the warning here. Break ranks!","Lead families to stone or clear the fallen frontage","Escort survivors outside or hold the gate for 12 seconds"},
        {"Inspect the depleted posts and send a squad","Fire from the engine or guard the stair","Guard the fire bows. Keep the enemy isolated","Tip ladders or reinforce the side gate","Move people out of the gate yard","Fortify the market or open the sept","Sound the warning here. Break ranks!","Bring the wounded to stone. Watch for shadows","Get out through either gate or cover the column"}};
    if(Hero==3)
    {
        if(Stage<=2) return "Scout the parapet. Escort the Wolves. Hold your fire.";
        if(Stage<=4) return "Watch the fire bows. Protect the ladder teams.";
        if(Stage==5) return Broken?"Cover the gate":Timber>0?"Burn the timber above either ladder head":Cleared?"Burn the gate doors below the arch":"Hold fire. Wait for the passage to clear.";
        if(Stage==6) return "Cover the advance to the market square";
        if(Stage==7) return "Watch the rider over the camp";
        return Stage==9?"Cover the column for 10 seconds or fly north beyond the camp":"Protect the column. Intercept the rogue on his next pass.";
    }
    if(Stage==5 && Duty==EDuty::Ram && RamWork<1) return Side?"Reinforce the side gate":"Push the ram to the side gate";
    if(Stage==7 && Dispersed) return "Warning sounded. Stay clear of the tents";
    if(Stage==9 && Rearguard) return "Rearguard complete. Wait for the survivors";
    if(Stage==9 && Task==ETask::Guard) return "Guard the gate for 12 seconds or head north";
    return Tasks[Side][Stage-1];
}
const char* FSiege::Action() const
{
    constexpr const char* Words[]={"","Sound the advance","Take a carrier's place","Steady and raise","Climb ladder","Lean and push","Lift beam","Take engine","Drop stones","Pour oil","Quench this section","Work the side gate","Push ram","Mount","Raise the banner","Help the rider's family","Send families to shelter","Sound the warning","Build barricade","Clear obstruction","Rally survivors","Halt incoming column","Help the wounded","Brace spear","Stand as rearguard"};
    return Engine?"Loose":Task==ETask::Signal && Side?"Send the squad":Task==ETask::Mount && Mounted?"Dismount":Words[int(Task)];
}
void FSiege::Input(FFighter& F,FHeroInput& In,FSiegeKey Keys,float Dt)
{
    InControl=true;
    const FVec P=F.Pos;
    const int I=B.Player;
    const bool Top=Feet[I].Deck==EDeck::Walk;
    int J=P.X>0; auto& L=Ladders[J];
    FVec Foot=Floor(L.X,L.Z);
    if(F.Dead>0) { Engine=Mounted=Lifting=Carrying=false; return; }
    if(LostGrip) { F.Pos=Floor(B.X[I],628);LostGrip=false;return; }
    if(Stage==1 && Keys.Next) { Assign(EDuty((int(Duty)+1)%4)); Mounted=Engine=Carrying=false; Spawn(F); Shout(DutyName()); }
    const auto Cart=Ram();
    Goal=Stage==1 ? Standard:Stage<5 ? (Side?FVec{L.X,19,635}:Foot) : Stage==5 ? Floor(0,643) :
        Stage==6?Market:Stage==7?P:Stage==8?Refuge:Floor(1,589);
    if(Duty==EDuty::Ram && Stage<6 && Stage>1) Goal=Side?RamDoor:Floor(Cart.X,Cart.Z);
    if(Stage==4 && Top) Goal=Side?FVec{L.X,19,634}:FVec{0,19,639};
    if(Stage==9 && P.X<-120 && RamWork>=1) Goal=Floor(-276,RamDoor.Z);
    ETask Next=ETask::None;
    if(Stage==1) Next=ETask::Signal;
    if(Stage==3 && !Side && std::abs(P.Z-Ditch)<14) Next=ETask::Quench;
    if(Stage==3 && Side && Top && Keys.Alt) Next=ETask::Oil;
    if(!Side && !Top && Stage>=2 && Stage<=5 && Range(P,Foot)<6)
        Next=L.Raise>=1?ETask::Climb:L.Z>=L.Limit()-.5f?ETask::Raise:ETask::Carry;
    if(Top && std::abs(P.X-L.X)<3 && P.Z<635.5f && L.Raise>=1) Next=Side?ETask::Tip:ETask::Climb;
    if(Side && Top && Stage<=5 && Range(P,EngineSite)<4) Next=ETask::Shoot;
    else if(Top && Side && Stage>=2 && Stage<6 && Next==ETask::None) Next=Keys.Alt?ETask::Oil:ETask::Stone;
    if(Top && !Gap && std::abs(P.X)<5 && Stage>=4 && Stage<6) Next=ETask::Beam;
    if(!Side && Dist(P.X,P.Z,Cart.X,Cart.Z)<10 && Stage<7) Next=ETask::Drive;
    if(Range(P,RamDoor)<6 && RamWork<1) Next=ETask::Postern;
    if(!Side && (Mounted || (Duty==EDuty::Horse && Stage==1) || Dist(P.X,P.Z,0,467)<11 || Dist(P.X,P.Z,2,664)<4)) Next=ETask::Mount;
    if(Side && Stage>=5 && !Top && F.Hero.Kind==EHeroKind::Spear) Next=ETask::Brace;
    if(Stage==5 && !Top && Dist(P.X,P.Z,0,645)<12) Next=ETask::Rally;
    if(Stage==6 && Range(P,Market)<8) Next=Side?ETask::Cover:ETask::Banner;
    if(Stage>=6 && !Family && Range(P,Rider)<6) Next=ETask::Family;
    if(Stage>=6 && !ClearedStreet && Range(P,Barrier)<6) Next=Built?ETask::Clear:ETask::Barricade;
    if(Stage>=6 && Range(P,Refuge)<13) Next=ETask::Cover;
    if(Stage==8 && Next==ETask::None) Next=ETask::Escort;
    if(Stage==9 && !Top && std::abs(P.X)<17 && std::abs(P.Z-633)<19) Next=Keys.Alt?ETask::Halt:ETask::Guard;
    if(Stage>=8 && Rubble && Range(P,Frontage)<6) Next=ETask::Clear;
    if(Stage==9 && RamWork<1 && Range(P,RamDoor)<10) Next=ETask::Postern;
    if(Mounted) Next=ETask::Mount;
    // Keep the warning press from also dismounting the rider or opening the shelter.
    if(Stage==7 && (!Dispersed || (Task==ETask::Warn && Keys.Use))) Next=ETask::Warn;
    if(Task!=Next) { Task=Next; Hold=0; }
    if(Keys.Cancel) { Engine=Carrying=Lifting=Braced=false; Hold=0; Keys.Use=false; if(Climbing(I)) Feet[I].Descend=true; }
    if(Stage>=6) Engine=false;
    if(Next==ETask::Warn && Keys.Use && !Dispersed)
    {
        Dispersed=true;
        Shout("Break ranks! Away from the tents!");
    }
    if(Engine)
    {
        if(Keys.Next) EngineTarget=(EngineTarget+1)%4;
        Aim=EngineTarget<2?Floor(Ladders[EngineTarget].X,Ladders[EngineTarget].Z):EngineTarget==2?Floor(Cart.X,Cart.Z):Sky[0].At;
        if(Keys.Fire) Artillery();
        In.bAttack=false;In.Forward=In.Right=0;
        return;
    }
    if(Climbing(I))
    {
        if(Keys.Cancel) In.Forward=0;
        if(In.Forward<-.1f) Feet[I].Descend=true;
        if(In.Forward>.1f) Feet[I].Descend=false;
        In.bAttack=In.bGuard=In.bDodge=false; In.Right=0;
        F.Attack=F.Draw=0; F.Yaw=0;
        return;
    }
    if(Carrying && Range(P,Goal)>10) Carrying=false;
    Lifting=false; Braced=false;
    if(Keys.Use && Next!=ETask::None)
    {
        Hold+=Dt;
        switch(Next)
        {
        case ETask::Signal: Ready=1; if(Side) Watch=int(Duty)==2?1:2;break;
        case ETask::Drive: case ETask::Carry: case ETask::Raise: Carrying=true;Column=J;break;
        case ETask::Climb: if(Hold<=Dt && Climb(I,J,Top)) Carrying=false;break;
        case ETask::Tip: if(Hold>1.15f) Drop(J);break;
        case ETask::Beam:
            Lifting=true;
            if(F.SinceHit<.6f) { Lift=0; LastHit=B.Time; Shout("Hit! Lift interrupted."); }
            else if(!Side) Lift=Sat(Lift+Dt*.33f); else Lift=Sat(Lift-Dt*.16f);
            break;
        case ETask::Shoot:Engine=true;break;
        case ETask::Stone: case ETask::Oil:
            if(LastPush+1.45f<B.Time && (Next==ETask::Stone?Stones:Oil)>0)
            {
                if(Next==ETask::Stone) --Stones; else --Oil;
                B.Fling(P.X,628,Next==ETask::Stone?3:6,5,.82f,1,true);
                LastPush=B.Time;
            }break;
        case ETask::Quench: if(Hold>.75f) {Trench[Lane(P.X)]={0,true};Shout("A way through! Bring the next file.");}break;
        case ETask::Mount: if(Hold<1.5f*Dt && !Top) Mounted=!Mounted;break;
        case ETask::Brace: Braced=true;In.bGuard=true;break;
        case ETask::Banner: Flag=Sat(Flag+Dt*.43f);break;
        case ETask::Cover: Evacuating=true;break;
        case ETask::Family: if(!Family){ Family=true;Help+=12;Shout("The family is together. Take them to the sept.");}break;
        case ETask::Barricade: if(Hold>2 && !ClearedStreet) { Built=true;Hold=0; }break;
        case ETask::Clear: if(Hold>1.6f){ if(Rubble && Range(P,Frontage)<7) Rubble=false; else Built=false;ClearedStreet=true;}break;
        case ETask::Rally: for(auto& E:People) if(E.Group==0 && E.P.Z<658) E.P.Z+=Dt*3; break;
        case ETask::Halt: Halt=16;break;
        case ETask::Escort:
            for(auto& E:People) if(E.Status<2 && !E.Helped && Range(E.P,P)<5){E.Helped=true;++Help;}
            for(int K=0;K<6;++K) if(Range(Hearths[K],P)<11 && Hold>1.25f) { District[K]=0; HelpedBlock[K]=true; }
            break;
        case ETask::Postern:
            if(Stage>=8 && RamWork<1) {
                RamWork=Sat(RamWork+.15f*Dt);
                if(RamWork>=1){B.OpenNow|=1u<<Town::SideGate; B.Portal[Town::SideGate]=0; Shout("The side gate is open. Follow the west road.");}
            }
            else if(Side && RamWork<1) RamWork=std::max(0.f,RamWork-.03f*Dt);
            break;
        case ETask::Guard: Rear+=Dt; if(Rear>=12) Rearguard=true;break;
        default:break;
        }
    }
    else Hold=0;
    if(In.bAttack && Stage==3 && !Side && F.Hero.Kind==EHeroKind::Bow && std::abs(std::sin(F.LookYaw))<.48f && F.LookPitch>-.05f) Suppressed=true;
    if(Mounted && F.Amp>.2f && LastPush+1<B.Time)
    {
        B.Fling(P.X+std::sin(F.Yaw)*2,P.Z+std::cos(F.Yaw)*2,1.7f,6,.86f,0,true); LastPush=B.Time;
    }
    if(Braced && Charge && LastPush+.7f<B.Time) {B.Fling(P.X,P.Z-1,2,3,1,1,true);LastPush=B.Time;}
    if(NearFire(P.X,P.Z) && F.SinceHit>.4f) B.Hurt(I,.11f);
}
void FSiege::AirInput(FDragon& D,FHeroInput& In,float Dt)
{
    InControl=true;
    Goal=Stage<=4?Floor(-38,628):Stage==5?(Timber>0?FVec{38,19,633}:FVec{0,14,633}):Stage==6?Market:Stage<9?Sky[1].At:Floor(0,545);
    if(Stage<5) { In.bAttack=false; if(Range(D.Pos,Goal)<88) Mission=1; }
    if(Stage==8 && In.bAttack && (D.Pos-Sky[1].At).Length()<99 && D.Aim.Dot((Sky[1].At-D.Pos).Unit())>.88f) Passed=true;
    // The marker lies beyond the exit. Cover is still measured over the column.
    if(Stage==9 && Dist(D.Pos.X,D.Pos.Z,0,565)<120) CoverTime+=Dt;
}
void FSiege::RunTo(int StageWanted)
{
    const bool Player=Sky[0].Player;
    Sky[0].Player=false;
    for(int K=0;Stage<StageWanted && K<9000;++K) { B.Step(.05f);B.Events.clear(); }
    Sky[0].Player=Player;
}
}
