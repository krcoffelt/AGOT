// The scene before a battle, the few seconds inside it that deserve more, and the scene after it, as plain C++17.
// It only watches the battle, in the siege as well as in the open field. StrandStory.cpp and AStrandHUD::Scene show what it decides,
// and Tests/director_test.cpp runs it on its own.
#pragma once
#include "StrandSiege.h"

namespace Strand
{
enum class EScene : uint8_t { None, Opening, Won, Lost };
// Contact   the lines meet beside the player;   Break   a company runs near him;   Breach   a gate or a wall falls near him
// Trap      the ditch before the wall catches fire;   Flame   a dragon breathes close by;   Betrayal   the dragon that came as a friend turns
enum class EMoment : uint8_t { Contact, Break, Breach, Trap, Flame, Betrayal, Count };
// What is written under a scene. The words are in Content/StrandData/story.csv. During the fight the battle's own calls are enough.
enum class EWords : uint8_t { None, Place, Attack, Defence, Dragon, Hero, Won, Lost, Count };

struct FView { FVec Eye, Look{0, 0, 1}; float Fov = 72.f; };      // Look is a direction, Fov is in degrees across the picture

// What the director needs to know about the player. Play: where the camera would be if there were no scene
struct FPlayerView { FVec Pos; float Yaw = 0; int Side = 0; bool bRider = false, bDown = false; FView Play; };

class FDirector
{
public:
	void Reset() { *this = FDirector(); }
	void Open(bool bShort = false);      // the scene before the horn. Short: only the player, for another try
	void Skip();                         // leaves the opening at once, or ends the last scene
	// Dt in real seconds. After the battle is stepped and before its events are cleared. Holding and Slow then apply to the next frame
	void Update(float Dt, const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me);
	// While the battle is held it steps no dragon. They circle over their own side; at HornAt they are where the fight can take over
	static void Fly(FDragon& D, bool bRidden, float When);

	EScene Scene = EScene::None; float Clock = 0;      // seconds into the scene
	bool Holding() const { return Scene == EScene::Opening && Clock < HornAt; }
	float Into() const { return Clock - Began; }      // seconds that this scene has been on the screen
	bool HasCamera() const { return Scene != EScene::None; }
	bool bOff = false;                   // no scenes and no moments, for runs that measure
	bool bOver = false;                  // the last scene is done and the result can be shown
	bool bCut = false;                   // the view jumped this update
	bool bHorn = false;                  // the horn sounds this update
	float Slow = 1.f;                    // multiply the battle's time by this
	float Bars = 0.f, Dark = 0.f;        // the dark bands above and below; 1 is a black screen
	float Widen = 0.f, Jolt = 0.f;       // during a moment: degrees to add to the player's view, and shake
	FView View;
	EWords Words = EWords::None; float WordsAge = 0;
	bool bMoment = false; EMoment Moment = EMoment::Contact; FVec MomentAt;      // set for the one update in which a moment begins

	static constexpr float HornAt = 26.f, OpeningEnds = 30.f, ClosingEnds = 16.f;
	static constexpr float HeroAt = 21.f;      // where a second try begins

private:
	void Opening(const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me);
	void Closing(const FBattle& B, const FPlayerView& Me);
	void Watch(float Dt, const FBattle& B, const FDragon& Pale, const FDragon& Rust, const FPlayerView& Me);
	void Begin(EMoment What, const FVec& At, float Slowly, float Open, float Shake);
	void Cut(int To, EWords What) { Shot = To; bCut = true; Words = What; WordsAge = 0; }
	int Shot = -1; float Began = 0, SlowLeft = 0, Armed = 0, Aside = 0, Round = 0.3f, StandYaw = 0; FVec Stand;
	std::array<float, size_t(EMoment::Count)> Rest{};      // seconds until it can happen again
	int Gates = -1; bool bSkipped = false, bWasShock = false, bWasTrap = false;
};
}
