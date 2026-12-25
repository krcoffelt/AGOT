// Decides what is heard, as plain C++17: watches the battle and turns it into single sounds and continuous beds. No engine types.
// StrandSound.cpp plays the result; Tests/sound_test.cpp runs it on its own.
#pragma once
#include "StrandHeroes.h"

namespace Strand
{
// single sounds. The names of their files are in SoundInfo.
enum class ESound : uint8_t { Clash, ClashHeavy, Shield, Armor, Flesh, Swing, SwingHeavy, Fall, Mail, Bow, ArrowBy, ArrowGround, ArrowWood, StepGrass, StepStone, StepMud, StepWater, Shout, Cry, Grunt, HornBlacks, HornGreens, HornWolves, RoarPale, RoarRust, FlapPale, FlapRust, FireStartPale, FireStartRust, Won, Lost,
	Pawl, ScorpionAim, ScorpionLock, ScorpionLoose, BoltBy, BoltStrike, BoltEarth, ScorpionRuin,
	Hoof, Snort, Neigh, Tack, Whistle,
	Bell, Gate, Collapse, Ram, Hew, LadderRaised, LadderDown, Rung, Stones, Quench, Drum, DragonLand, DragonStep, DragonSnap, DragonBite, Count };
// sounds that never stop: only their loudness and place change
enum class EBed : uint8_t { Wind, Meadow, River, Ford, Wading, TownFire, Bells, CrowdFar, Fight1, Fight2, Fight3, March, BreathPale, BreathRust, Burn1, Burn2, Burn3, Calm, Battle, Peak, Count };
enum class EBus : uint8_t { Effects, Voices, Music, Count };

struct FSoundInfo { const char* File; int Variants; float Gain; float Inner, Falloff; EBus Bus; int Most; float PerSecond; };      // metres; Most and PerSecond hold back sounds that come in crowds
struct FBedInfo { const char* File; float Inner, Falloff; EBus Bus; bool bPlaced; };
extern const std::array<FSoundInfo, size_t(ESound::Count)> SoundInfo;
extern const std::array<FBedInfo, size_t(EBed::Count)> BedInfo;

struct FCue { ESound Sound; FVec At; float Loud, Pitch, Delay; bool bMine; };      // bMine: the player's own, played without a place in the world
struct FBedState { FVec At; float Loud = 0; };

struct FEars
{
	FVec Pos; bool bField = false;      // false in the menu
	const FFighter* Fighter = nullptr; int Riding = -1, Mine = 0;      // Riding is the side of the dragon under the player
	float TownFire = 0;      // how much of the town is burning, 0 to 1
};

class FSoundscape
{
public:
	FSoundscape() : Rand(4177u) {}
	void Reset();
	// call once after each step, before the battle's events are cleared
	void Update(float Dt, const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FEars& Ears);
	std::vector<FCue> Asked;     // put sounds here from outside. The next Update plays them
	std::vector<FCue> Cues;      // new this update, the closest first
	std::array<FBedState, size_t(EBed::Count)> Beds;
	float Heat = 0;              // how hard the fighting is round the listener, 0 to 1
private:
	void Add(ESound S, const FVec& At, float Loud = 1.f, float Delay = 0.f, bool bMine = false);
	void Soldiers(const FBattle& B); void Arrows(const FBattle& B, float Dt); void Events(const FBattle& B); void Player(const FBattle& B); void Dragons(const FBattle& B, const FDragon* const D[2], float Dt); void Crowds(const FBattle& B, float Dt); void Land(const FBattle& B, const FDragon* const D[2], float Dt); void Town(const FBattle& B, float Dt); void Storm(const FBattle& B); void Siege(const FBattle& B, float Dt);
	void Crowd(ESound Kind, const FVec& At, int Many, float Wide, float Loud, float From, float Over); void Kindle(const FVec& At, float Seconds); void Music(const FBattle& B, float Dt);
	void Ease(EBed Bed, float To, float Rate, float Dt);
	FBedState& Bed(EBed B) { return Beds[size_t(B)]; }
	ESound StepOn(const FBattle& B, float X, float Y, float Z) const;
	FEars Ears; FRandom Rand; float Clock = 0, Duck = 0; int LastCount = -1;
	std::vector<float> WasPhase, WasAct; std::vector<uint8_t> Passed; int NextArrow = 0;
	std::array<float, size_t(ESound::Count)> Tokens{}; std::array<int, 3> Knot{{-1, -1, -1}}; int Marching = -1; std::array<float, 2> HornRest{}, RoarRest{}, WasFlap{}; std::array<bool, 2> WasBreathing{}, WasDown{};
	struct FFire { FVec At; float Left = 0; }; std::array<FFire, 3> Fires; float PlayerPhase = 0, PlayerAttack = 0; bool bWasOver = false;
	float Alight = 0, Toll = 0, AlarmUntil = 0, RamClock = 0, WasSiegeRam = 0; std::array<float, 4> WasRaise{}; std::array<int, 4> WasDrops{};      // Alight: how much of the town is heard burning
	int WasStage = -1, WasStones = 0, WasOil = 0; float WasDrum = -1; bool bWasGap = false, bWasRubble = false; std::array<bool, 9> WasSafe{};      // the siege as it was a moment ago
};
}
