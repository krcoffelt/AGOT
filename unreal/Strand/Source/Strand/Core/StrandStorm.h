// The storm of the wall in the open battle: scaling ladders and a covered ram, carried from the camp by companies of the attackers.
// The nine-phase siege uses the same ladders and ram, with an order of events of its own (StrandSiege.h).
#pragma once
#include <array>
#include <vector>

namespace Strand
{
class FBattle;
struct FLadder {
    float X=0,Z=484, Raise=0, Recover=0, Lean=0;
    int Crew=0, Climbers=0, Over=0, Drops=0;
};
constexpr float LadderLong=8.73f, LadderUp=.9165f, LadderIn=.399f, LadderCrest=.88f;      // a raised ladder: its length, and how far it goes up and in for each metre. Above the crest a man climbs over the wall
struct FRungs { float X=0,Y=0,Z=0,Long=LadderLong,Rung=0; };      // the foot of a ladder, its length, and how far up it a man is, 0 to 1

struct FStorm
{
	static constexpr int Many = 4, Ram = Many;               // the bearers of the ram come after those of the ladders
	enum : unsigned char { Afoot, Climbing, Within, Called };      // where a man is: on the ground, on a ladder, over the wall before any gate is open, or on his way to the foot of a ladder
	struct FClimb { int Man, File; float Rung; };

	std::array<FLadder, Many> Ladders{};
	std::array<float, Many> FootZ{}, FootY{}, Rise{};        // where each ladder will stand, and how high the wall is above that
	std::array<int, Many + 1> Bearer{};                      // the company that carries each, -1 for none
	std::vector<FClimb> Climbs;
	std::vector<unsigned char> State;
	float RamX = 0, RamZ = 0, RamYaw = 0, Swing = 0;         // Swing runs 0 to 1 between two blows of the ram
	int RamCrew = 0, Over = 0, Drops = 0;                    // Over: attackers alive behind the wall
	float Lift = 0, AlarmX = 0, AlarmZ = 0;                  // Lift: how far the men inside have got with the bar of the gate
	std::array<int, 2> Answer{{-1, -1}};                     // the companies called to throw them back

	void Muster(const FBattle& B);
	void Step(FBattle& B, float Dt);
	int Task(int Id) const { for (int K = 0; K <= Many; ++K) if (Bearer[size_t(K)] == Id) return K; return -1; }
	bool Post(const FBattle& B, int Id, float& X, float& Z) const;      // where a company of bearers goes once the fight has come to the wall
	bool Hold(int File, float Rung, FRungs& Out) const;
	float Long(int File) const { return Rise[size_t(File)] / LadderUp; }
	void Place(int File, float Rung, float& X, float& Y, float& Z) const;
	void Foot(float AtX, float& X, float& Z) const;          // of the ladder nearest to him
	bool Climb(FBattle& B, int I, int File);
	void Drop(FBattle& B, int File);
	bool Player(FBattle& B, float Forward, float Facing, float Dt, float& X, float& Y, float& Z);      // true while the player is on a ladder
private:
	void Carry(FBattle& B, float Dt);
};
}
