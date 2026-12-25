// The storm of the wall in the open battle: scaling ladders and a covered ram, carried from the camp by companies of the attackers.
// The nine-phase siege uses the same ladders and ram, with an order of events of its own (StrandSiege.h).
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

namespace Strand
{
class FBattle;
struct FVec;
struct FLadder {
    float X=0,Z=484, Raise=0, Recover=0, Lean=0;
    int Crew=0, Climbers=0, Over=0, Drops=0;
    float Pace=0, Drift=0;      // how fast it is being carried, ahead and sideways
    std::array<int,10> Bearers{{-1,-1,-1,-1,-1,-1,-1,-1,-1,-1}};      // in pairs, from the foot to the head
    static constexpr float Pivot=1.1605f, Rail=.51f, Beside=.88f;
    float Height() const { return (1-Raise)*(Recover>0 ? .15f : .90f); }      // of its foot above the ground
    int Pairs() const { return Recover>0 ? 0 : Raise<=0 ? 5 : Raise<.35f ? 4 : Raise<.5f ? 3 : Raise<1 ? 2 : 1; }
    // It is walked up: its head must stay clear of the wall, so the foot comes in as it rises.
    static constexpr float Tall=10.2f, Face=632.2f, Stand=628.f;
    float Limit(float Wall=Face,float Foot=Stand,float Length=Tall) const { return std::min(Foot,Wall-Length*std::cos(Raise*Pivot)); }
    float Place(int Pair) const;      // how far ahead of its foot a pair walks
    int Post(int I) const { for(int K=0;K<2*Pairs();++K) if(Bearers[size_t(K)]==I) return K; return -1; }      // his place beside it, or -1
    // Both hands of a man who carries it: Base is its foot, Angle its lean, Me where he stands.
    void Hands(float* M,FVec Base,float Angle,FVec Me,float Yaw,float Size) const;
};
constexpr float LadderLong=8.73f, LadderUp=.9165f, LadderIn=.399f, LadderCrest=.88f;      // a raised ladder: its length up to the wall, and how far it goes up and in for each metre. Above the crest a man climbs over the wall
struct FRungs { float X=0,Y=0,Z=0,Long=LadderLong,Rung=0; };      // the foot of a ladder, its length, and how far up it a man is, 0 to 1

struct FStorm
{
	static constexpr int Many = 4, Ram = Many;               // the bearers of the ram come after those of the ladders
	enum : unsigned char { Afoot, Climbing, Within, Called, Bearing };      // where a man is: on the ground, on a ladder, over the wall before any gate is open, on his way to the foot of a ladder, or carrying one
	struct FMount { int Man, File; float Rung; };

	std::array<FLadder, Many> Ladders{};
	std::array<float, Many> FootZ{}, FootY{}, Rise{};        // where each ladder will stand, and how high the wall is above that
	std::array<float, Many> Held{};                          // 0 on the ground, 1 at the hips of its bearers
	std::array<int, Many> Stuck{};                           // how long they have been kept from it
	std::array<bool, Many> Lifted{};
	std::array<int, Many + 1> Bearer{};                      // the company that carries each, -1 for none
	std::vector<FMount> Climbs;
	std::vector<unsigned char> State;
	float RamX = 0, RamZ = 0, RamYaw = 0, Swing = 0;         // Swing runs 0 to 1 between two blows of the ram
	int RamCrew = 0, Over = 0, Drops = 0;                    // Over: attackers alive behind the wall
	float Lift = 0, AlarmX = 0, AlarmZ = 0;                  // Lift: how far the men inside have got with the bar of the gate
	int Wait = -1; float WaitUntil = 0;                      // the ladder at whose foot the player stands
	std::array<int, 2> Answer{{-1, -1}};                     // the companies called to throw them back

	void Muster(const FBattle& B);
	void Step(FBattle& B, float Dt);
	int Task(int Id) const { for (int K = 0; K <= Many; ++K) if (Bearer[size_t(K)] == Id) return K; return -1; }
	bool Post(const FBattle& B, int Id, float& X, float& Z) const;      // where a company of bearers goes once the fight has come to the wall
	bool Hold(int File, float Rung, FRungs& Out) const;
	float Long(int File) const { return Rise[size_t(File)] / LadderUp; }
	float Extra(int File) const { return std::max(0.f, std::ceil((Long(File) - LadderLong - .2f) / .36f) * .36f); }      // how much further up a second length reaches, in whole rungs
	void Place(int File, float Rung, float& X, float& Y, float& Z) const;
	FVec Base(int File) const;                               // where a ladder stands, or is carried
	float Tilt(int File) const;
	bool Beside(int I, int& File, float& X, float& Z) const;      // where he walks with it, if he is one of its bearers
	void Foot(float AtX, float& X, float& Z) const;          // of the ladder nearest to him
	bool Climb(FBattle& B, int I, int File);
	void Drop(FBattle& B, int File);
	bool Player(FBattle& B, float Forward, float Facing, float Dt, float& X, float& Y, float& Z);      // true while the player is on a ladder
private:
	void Carry(FBattle& B, float Dt);
	void Bear(FBattle& B);
};
}
