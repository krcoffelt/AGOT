#pragma once
#include "StrandHeroes.h"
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
struct FLadder {
    float X=0,Z=484, Raise=0, Recover=0, Lean=0;
    int Crew=0, Climbers=0, Over=0, Drops=0;
    float Pace=0;      // how fast it is being carried
    std::array<int,10> Bearers{{-1,-1,-1,-1,-1,-1,-1,-1,-1,-1}};      // in pairs, from the foot to the head
    static constexpr float Pivot=1.1605f, Rail=.51f, Beside=.88f;
    float Height() const { return (1-Raise)*(Recover>0 ? .15f : .90f); }      // of its foot above the ground
    int Pairs() const { return Recover>0 ? 0 : Raise<=0 ? 5 : Raise<.35f ? 4 : Raise<.5f ? 3 : Raise<1 ? 2 : 1; }
    // It is walked up: its head must stay clear of the wall, so the foot comes in as it rises.
    static constexpr float Tall=10.2f, Face=632.2f, Stand=628.f;
    float Limit() const { return std::min(Stand,Face-Tall*std::cos(Raise*Pivot)); }
    float Place(int Pair) const;      // how far ahead of its foot a pair walks
};
struct FFireLane { float Heat=0; bool Safe=false; };
struct FEvac {
    FVec P{}; int Group=0, Status=0; // waiting, moving, saved, lost
    bool Helped=false; int Leg=0;
};
struct FSiegeKey { bool Use=false,Cancel=false,Next=false,Alt=false,Fire=false; };
struct FSiege {
    FBattle& B;
    int Stage=1,Side=0,Hero=0;
    float Age=0, Signal=0, RamZ=465, RamWork=0, Lift=0, BurnDoor=0, ClearTime=0, Timber=1, Flag=0;
    float LastVolley=-8, LastEngine=-8, Drum=-1, LastHit=-99, LastWarn=-99, Hold=0, Counter=0, Smoke=0;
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
    void Ignite(FVec Hit,int By);
    void Guide(int I,float Dt);
    void Front(float Dt);
    void PeopleStep(float Dt);
    void Flight(float Dt);
    void Assign(EDuty Which);
    void RunTo(int StageWanted);
    bool Safe(float X,float Z) const;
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
constexpr FVec Refuge{-40,11,688};
constexpr FVec Market{0,11,688};
constexpr FVec EngineSite{50,19,635};
constexpr FVec RamDoor{166,11,735};
constexpr FVec Hearths[]={{-11,11,670},{11,11,677},{-25,11,701},{11,11,697},{27,11,680},{-11,11,704}};
}
