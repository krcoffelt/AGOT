// Tells the battle as a story, in plain C++17: the scene before the horn, the big moments during the fight and the scene after it.
// It only watches the battle. StrandStory.cpp shows what it decides, and Tests/director_test.cpp runs it on its own.
#pragma once
#include "StrandHeroes.h"

namespace Strand
{
enum class EScene : uint8_t { None, Opening, Won, Lost };
// what can happen around the player during the fight. Contact, Break and Tessarion are seen here; the battle's rules report the rest through Happen
//   Contact   the lines meet near the player;   Break      a company runs, near the player;   Postern  Lord Dustin's men come out of the small gate
//   Leader    a commander falls;                Tessarion  she comes over the field;          Betrayal the two great dragons turn on the town
//   Gate      it is opened from inside;         Crossing   the townspeople reach the ford
enum class EMoment : uint8_t { Contact, Break, Postern, Leader, Tessarion, Betrayal, Gate, Crossing, Count };
// what is being said. The words are in Content/StrandData/story.csv, so that they can be changed without touching code.
enum class ELine : uint8_t { None, Place, Host, Town, Dragons, Hero, Horn, Won, Lost, Contact, OursBreak, TheirsBreak, Postern, Leader, Tessarion, Betrayal, Gate, Crossing, Count };

struct FView { FVec Eye, Look{0, 0, 1}; float Fov = 62.f; };      // Look is a direction, Fov is in degrees across

// what the director needs to know about the player
struct FPlayerView { FVec Pos; float Yaw = 0; int Side = 0; bool bRider = false, bDown = false; FView Play; };      // Play: where the camera would be if there were no scene

class FDirector
{
public:
	void Reset();
	void Open(bool bShort = false);      // the scene before the horn. Short: only the player and the horn, for another try
	void Skip();                         // leaves the opening at once, or ends the last scene
	void Update(float Dt, const FBattle& B, const FDragon& Tessarion, const FPlayerView& Me);      // Dt in real seconds. Call it after the battle is stepped and before its events are cleared; Holding and Slow then apply to the next frame

	// something the rules decided, seen at the next update. Side: whose postern or commander; the greens for the betrayal and the gate
	void Happen(EMoment What, const FVec& At, int Side) { if (!Done[size_t(What)] && !HasCamera()) Told[size_t(What)] = {At, Side, true}; }

	EScene Scene = EScene::None; float Clock = 0;      // seconds into the scene
	bool Holding() const { return Scene == EScene::Opening && Clock < HornAt; }      // the battle waits for the horn
	bool HasCamera() const { return Scene != EScene::None; }
	bool bOver = false;                  // the last scene is done and the result can be shown
	bool bCut = false;                   // the view jumped this update
	bool bHorn = false;                  // the horn sounds this update
	float Slow = 1.f;                    // multiply the battle's time by this
	float Bars = 0.f;                    // the dark bands above and below, 0 to 1
	float Dark = 0.f;                    // 1 is a black screen
	float Widen = 0.f, Jolt = 0.f;       // during a moment: degrees to add to the player's view, and shake
	float Hush = 0.f;                    // 1 is silence: the sound drops away for a moment when the dragons turn
	FView View;
	ELine Line = ELine::None; float LineAge = 0;
	bool bMoment = false; EMoment Moment = EMoment::Contact; FVec MomentAt; int MomentSide = 0;      // set for the one update in which a moment begins

	static constexpr float HornAt = 26.f, OpeningEnds = 30.f, ClosingEnds = 16.f;
	static constexpr float HeroAt = 21.f;      // where a second try begins
	// the places the scenes are filmed at, from the ground plan in TEAM.md
	static constexpr float WallX = -330.f, GateZ = 0.f, PosternZ = -190.f, StandardX = 300.f, StandardZ = -90.f;

private:
	void Opening(const FBattle& B, const FPlayerView& Me);
	void Closing(const FBattle& B, const FPlayerView& Me);
	void Watch(float Dt, const FBattle& B, const FDragon& Tessarion, const FPlayerView& Me);
	void Say(ELine What) { Line = What; LineAge = 0; }
	bool Fire(EMoment What, const FVec& At, int Side, ELine Words);
	int Shot = -1; float SlowLeft = 0, BreakRest = 0, Armed = 0; std::array<bool, size_t(EMoment::Count)> Done{}; struct FTold { FVec At; int Side = 0; bool bNew = false; }; std::array<FTold, size_t(EMoment::Count)> Told{}; float HushLeft = 0, Rest = 0; FVec Stand; float StandYaw = 0;
};
}
