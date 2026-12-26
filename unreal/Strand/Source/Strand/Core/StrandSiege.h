#pragma once
#include "StrandHeroes.h"
#include "StrandGround.h"
#include <array>
#include <vector>

namespace Strand {
enum class EDeck : uint8_t { Ground, Walk, Stair, Ladder, Post };      // Post: the roof of a wall tower, which nobody leaves
enum class ECorps : uint8_t { Told, Wing, Centre, Camp, OnWall, UnderWall, Town };
enum class EDuty : uint8_t { Wolves, Arrows, Ram, Horse };
enum class ETask : uint8_t { None, Signal, Carry, Raise, Climb, Tip, Beam, Shoot, Stone, Oil, Quench, Postern, Drive, Mount, Banner, Family, Cover, Warn, Barricade, Clear, Rally, Halt, Escort, Brace, Guard };
enum class EFlight : uint8_t { Assault, Rogue, Grounded, Relief };
struct FMountState { EFlight Identity; int Allegiance; bool Flying, Player; FVec At{}; float Heading=0; };
struct FAccess { EDeck Deck=EDeck::Ground; int File=-1; float Rung=0; bool Descend=false; };
struct FFireLane { float Heat=0; bool Safe=false; };
struct FEvac {
    FVec P{}; int Group=0, Status=0; // waiting, moving, saved, lost
    bool Helped=false, Within=false;      // Within: behind the sept's stone walls
};
struct FSiegeKey { bool Use=false,Cancel=false,Next=false,Alt=false,Fire=false; };
struct FSiege {
    FBattle& B;
    int Stage=1,Side=0,Hero=0;
    float Age=0, Signal=0, RamAt=0, RamWork=0, Lift=0, BurnDoor=0, ClearTime=0, Timber=1, Flag=0;
    float LastVolley=-8, LastEngine=-8, Drum=-1, LastHit=-99, LastWarn=-99, Hold=0, Counter=0, Smoke=0;
    // RamAt: metres that the ram has come along its road, Ground::RamRoad
    float Pass=0, FireClock=0, Regroup=0, Halt=0, Alarm=0, CoverTime=0, LastPush=0;
    float Flank=0, EvacClock=0, PromptTime=0, Rear=0, Ready=0, Mission=0, SafeTime=0;
    int Stones=8, Oil=3, Bolts=14, RamCrew=0, Attempts=0, Passes=0, Scattered=0;
    int Saved=0, Lost=0, Recovered=0, Exits=0, Help=0, Drops=0, Reinforcements=0, RouteFailures=0;
    int EngineTarget=0, Column=0, ForceMiss=0, Watch=0;
    bool ClearedFront=false, ClearedStreet=false; bool HelpedBlock[6]{};
    bool Mounted=false, Engine=false, Carrying=false, HasLifted=false, Gap=false, Diverted=false;
    bool Dispersed=false, Family=false, Built=false, Rubble=false, Broken=false, Shock=false;
    bool Cleared=false, Relief=false, Camp=false, Braced=false, Done=false, Rearguard=false, Evacuating=false;
    bool FireNow=false, Passed=false, Charge=false, Suppressed=false, FirstWave=false, Lifting=false;
    bool InControl=false, Demo=false;
    EDuty Duty=EDuty::Wolves;
    ETask Task=ETask::None;
    EOrder Orders=EOrder::None;
    FVec Goal{}, Aim{}, HoldAt{}, Pilot{}, Rider{}, Standard{}, FireAt{}, Bolt{}, BoltV{};
    float BoltLife=0;
    const char* Call="";
    const char* Banner="";
    std::array<FLadder,2> Ladders{};
    std::array<FFireLane,9> Trench{};
    std::array<float,6> District{};
    std::array<FMountState,4> Sky{{{EFlight::Assault,0,true,false},{EFlight::Rogue,0,false,false},{EFlight::Grounded,1,false,false},{EFlight::Relief,0,false,false}}};
    std::vector<FAccess> Feet;
    std::vector<int> Active, Cohort, Route, Start, Return;
    std::vector<FEvac> People;
    std::vector<FVec> Homes;
    std::array<float,10> Reached{};
    FDragon* Mount[2]{};
    int Shouts=0, LastPhase=0;
    int Squad=-1, Escorts=0, ReturnedWolves=0;
    float OrderedUntil=0;
    bool LostGrip=false, WestOpen=false;
    std::array<bool,72> Rescued{};
    std::vector<int> Crossed;
    explicit FSiege(FBattle& Battle,int Index,FDragon* A=nullptr,FDragon* R=nullptr);
    // Everybody who has no job in the story fights under his own captain. The story only says where each company should stand.
    struct FCorps { ECorps Kind=ECorps::Told; float X=0,Z=0; int Row=0; };
    std::vector<FCorps> Corps;
    mutable Town::FWays Streets;      // the ways to the few places where the people of the story go
    std::array<int,4> Afield{};      // men still fighting before the walls: west and east of the Blacks, then of the Greens
    void Array();
    void Order(int Id);
    void Hearten(int To);
    bool Posted(int I) const { return Feet[I].Deck==EDeck::Post || (Feet[I].Deck==EDeck::Walk && Cohort[I]<0 && B.Side[I]); }      // a bowman with a place of his own on the wall
    void Step(float Dt);
    void Spawn(FFighter& F);
    void Input(FFighter& F,FHeroInput& In,FSiegeKey Keys,float Dt);
    void AirInput(FDragon& D,FHeroInput& In,float Dt);
    void Advance(int To);
    void Move(int I,float& X,float& Y,float& Z,float& VX,float& VZ,float Dt);
    bool Climb(int I,int File,bool Descend=false);
    void Drop(int File);
    int BearerOf(int I,int& File) const;      // his place on a ladder, or -1
    void Bear(int File);
    FVec Foot(const FLadder& L) const;      // where it stands, or is carried
    float Tilt(const FLadder& L) const;      // its angle; carried, it follows the ground
    bool Holding(int I,int& File) const;      // has reached his place beside it
    bool PoseClimber(int I,float* M,float Tall) const;      // both write a soldier's matrices; false if he isn't one
    bool PoseBearer(int I,float* M,float Tall) const;
    FVec Stands(int I) const;      // where he is drawn, also on a rung
    bool Climbing(int I) const { return Feet[I].Deck==EDeck::Ladder; }
    bool Block(FVec A,FVec End,float& Entry) const;
    bool CanHit(int I,int K) const;
    bool NearFire(float X,float Z) const;
    void Shout(const char* What);
    void Ignite(FVec Hit,int By,float Heat=1);      // Heat: 1 for a breath of dragonfire, less for a burning arrow
    void Guide(int I,float Dt);
    void Front(float Dt);
    void PeopleStep(float Dt);
    void Flight(float Dt);
    void Assign(EDuty Which);
    void RunTo(int StageWanted);
    bool Safe(float X,float Z) const;
    Ground::FOnRoad Ram(float Ahead=0) const;      // where the ram is, or a place so many metres before it on its road
    FVec Lead(FVec P,FVec T,FVec Rally) const;      // the next few steps to T by the streets. Everybody bound for one Rally shares one map of the way
    const char* Objective() const;
    const char* Action() const;
    const char* Title() const;
    const char* DutyName() const;
    int SavedBlocks() const;
    int Lane(float X) const;
    void TellOrder(EOrder Which,float X,float Z);
    void Volley();
    void Artillery();
};
const FHero& SiegeHero(int Index);
constexpr float Ditch=571.f;
constexpr FVec Market{-20,11,825};
constexpr FVec Refuge{-62,11.4f,784};      // before the door of the sept
constexpr FVec EngineSite{50,19,635};
constexpr FVec RamDoor{-259.4f,9.1f,839};      // the side gate
constexpr FVec Barrier{-4,11.9f,688}, Frontage{-14.5f,11.2f,768};      // both in the High Street: the barricade, and what came down of a house. A man can pass on the east side
constexpr FVec Hearths[]={{-27,11,819},{-5,11,818},{-90,11,873},{10,11,836},{60,12,860},{-46,11,836}};      // along the market, and in the two inns (2 and 4)
}
