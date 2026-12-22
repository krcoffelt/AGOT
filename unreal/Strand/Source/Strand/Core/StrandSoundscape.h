// Decides what is heard, as plain C++17: watches the battle and turns it into single sounds and continuous beds. No engine types.
// StrandSound.cpp plays the result; Tests/sound_test.cpp runs it on its own.
#pragma once
#include "StrandHeroes.h"

namespace Strand
{
// single sounds. The names of their files are in SoundInfo.
enum class ESound : uint8_t { Clash, ClashHeavy, Shield, Armor, Flesh, Swing, SwingHeavy, Fall, Mail, Bow, ArrowBy, ArrowGround, ArrowWood, StepGrass, StepMud, StepWater, Shout, Cry, Grunt, HornBlacks, HornGreens, HornDustin, Bell, Postern, Gate, Collapse, RoarTessarion, RoarVermithor, RoarSilverwing, FlapTessarion, FlapVermithor, FlapSilverwing, FireStartTessarion, FireStartVermithor, FireStartSilverwing, Won, Lost, Count };
// sounds that never stop: only their loudness and place change
enum class EBed : uint8_t { Wind, Meadow, River, Ford, Wading, TownFire, Bells, CrowdFar, Fight1, Fight2, Fight3, March, BreathTessarion, BreathVermithor, BreathSilverwing, Burn1, Burn2, Burn3, Calm, Battle, Peak, Count };
// the great moments of the battle, told by whoever runs them
enum class EHappening : uint8_t { PosternOpens, LeaderDown, Betrayal, GateOpens };
enum class EBus : uint8_t { Effects, Voices, Music, Count };

struct FSoundInfo { const char* File; int Variants; float Gain; float Inner, Falloff; EBus Bus; int Most; float PerSecond; };      // metres; Most and PerSecond hold back sounds that come in crowds
struct FBedInfo { const char* File; float Inner, Falloff; EBus Bus; bool bPlaced; };
extern const std::array<FSoundInfo, size_t(ESound::Count)> SoundInfo;
extern const std::array<FBedInfo, size_t(EBed::Count)> BedInfo;

// the dragons in the order of their voices: Tessarion, Vermithor, Silverwing. A missing one is null
using FDragons = std::array<const FDragon*, 3>;

struct FCue { ESound Sound; FVec At; float Loud, Pitch, Delay; bool bMine; };      // bMine: the player's own, played without a place in the world
struct FBedState { FVec At; float Loud = 0; };

struct FEars
{
	FVec Pos; bool bField = false;      // false in the menu
	const FFighter* Fighter = nullptr; int Riding = -1, Mine = 0;      // Riding is the place in FDragons of the dragon under the player
};

class FSoundscape
{
public:
	FSoundscape() : Rand(4177u) {}
	void Reset();
	// call once after each step, before the battle's events are cleared
	void Update(float Dt, const FBattle& B, const FDragons& Dragons, const FEars& Ears);
	void Happens(EHappening Scene, const FVec& At) { Scenes.push_back({Scene, At}); }      // heard at the next update
	std::vector<FCue> Cues;      // new this update, the closest first
	std::array<FBedState, size_t(EBed::Count)> Beds;
	float Heat = 0;              // how hard the fighting is round the listener, 0 to 1
private:
	void Add(ESound S, const FVec& At, float Loud = 1.f, float Delay = 0.f, bool bMine = false);
	void Soldiers(const FBattle& B); void Arrows(const FBattle& B, float Dt); void Events(const FBattle& B); void Player(const FBattle& B); void Scene(EHappening What, const FVec& At); void Beasts(const FDragons& D, float Dt); void Crowds(const FBattle& B, float Dt); void Land(const FBattle& B, const FDragons& D, float Dt); void Town(const FBattle& B, float Dt); void Music(const FBattle& B, float Dt);
	void Ease(EBed Bed, float To, float Rate, float Dt);
	FBedState& Bed(EBed B) { return Beds[size_t(B)]; }
	ESound StepOn(const FBattle& B, float X, float Y, float Z) const;
	struct FHappening { EHappening What; FVec At; }; std::vector<FHappening> Scenes; float Alight = 0, Toll = 0; bool bBetrayed = false, bOpened = false; FVec Blaze;      // Alight: how much of the town burns, 0 to 1, and Blaze where
	FEars Ears; FRandom Rand; float Clock = 0, Duck = 0; int LastCount = -1;
	std::vector<float> WasPhase, WasAct; std::vector<uint8_t> Passed; int NextArrow = 0;
	std::array<float, size_t(ESound::Count)> Tokens{}; std::array<int, 3> Knot{{-1, -1, -1}}; int Marching = -1; std::array<float, 2> HornRest{}; std::array<float, 3> RoarRest{}, WasFlap{}; std::array<bool, 3> WasBreathing{}, WasDown{};
	struct FFire { FVec At; float Left = 0; }; std::array<FFire, 3> Fires; float PlayerPhase = 0, PlayerAttack = 0; bool bWasOver = false;
};
}
