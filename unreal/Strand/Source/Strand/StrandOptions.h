// What the player has chosen in the settings. Kept with the player's own Unreal settings, not in the project.
#pragma once
#include "CoreMinimal.h"

struct FStrandOptions
{
	int32 Quality = 3, FrameRate = 60;               // 0 to 3; frames a second, 0 for no limit
	float Sharpness = 50.f, Brightness = 50.f;       // the least share of full resolution, in percent; 50 is the picture as made
	float View = 76.f;                               // degrees across, on foot
	bool bShowRate = false, bInvert = false;
	bool bWritten = false;                           // the battle follows the book's events and outcome
	float Loud = 1.f, Effects = 1.f, Voices = 1.f, Music = 0.8f;
	float Mouse = 1.f, Shake = 1.f, Words = 1.f;     // multipliers

	static FStrandOptions& Get();
	void Load();
	void Save() const;
	void Apply() const;      // the picture. The sound is set by StrandScreens, the rest is read where it is used
};

// A question to the player in the middle of the fight. The battle opens it and reads the answer; the screens show it and take the keys.
struct FStrandAsk { bool bOpen = false; float Left = 0; int32 Answer = -1; };      // seconds left; 0 turn your cloak, 1 stay loyal
